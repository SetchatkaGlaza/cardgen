import base64

from sqlalchemy import func, select

from app.db import sessionmaker
from app.models import CreditEntry, Payment, WebhookEvent

from .conftest import client, login

AUTH = "Basic " + base64.b64encode(b"100500:test_demo_secret").decode()


async def _pay(c, plan="start", card="5555 5555 5555 4477"):
    r = await c.post("/api/billing/checkout", json={"plan": plan})
    assert r.status_code == 200, r.text
    url = r.json()["confirmation_url"]
    pid = url.rsplit("/", 1)[-1]
    page = await c.get(f"/yookassa-emu/checkout/{pid}")
    assert "Заплатить 299" in page.text or "Заплатить 990" in page.text
    r2 = await c.post(f"/yookassa-emu/checkout/{pid}", data={"action": "pay", "card": card})
    assert r2.status_code == 303 and "/app/billing?payment=" in r2.headers["location"]
    return r.json()["payment_id"], pid


async def test_plans_public(c):
    plans = (await c.get("/api/plans")).json()
    assert [(p["code"], p["price"], p["credits"]) for p in plans] == [("free", 0, 5), ("start", 299, 50), ("pro", 990, 300)]


async def test_successful_payment_credits_once(c):
    await login(c)
    pay_id, provider_id = await _pay(c)
    st = (await c.get(f"/api/billing/payments/{pay_id}")).json()
    assert st["status"] == "succeeded" and st["balance"] == 55 and st["receipt_email"] == "seller@example.ru"
    me = (await c.get("/api/me")).json()
    assert me["plan"] == "start"
    # касса повторила уведомление — повтор не начисляет
    body = {"type": "notification", "event": "payment.succeeded", "object": {"id": provider_id, "status": "succeeded"}}
    r = await c.post("/api/billing/webhook", json=body)
    assert "повтор" in r.json()["result"]
    assert (await c.get("/api/me")).json()["balance"] == 55
    async with sessionmaker()() as s:
        n = await s.scalar(select(func.count()).select_from(CreditEntry).where(CreditEntry.kind == "purchase"))
        assert n == 1


async def test_canceled_payment(c):
    await login(c)
    pay_id, _ = await _pay(c, "pro", card="4111 1111 1111 0002")
    st = (await c.get(f"/api/billing/payments/{pay_id}")).json()
    assert st["status"] == "canceled" and st["cancel_reason"] == "insufficient_funds" and st["balance"] == 5


async def test_forged_webhook_is_not_trusted(c):
    """Злоумышленник шлёт succeeded по неоплаченному платежу — API кассы говорит pending, кредиты не начисляются."""
    await login(c)
    r = await c.post("/api/billing/checkout", json={"plan": "pro"})
    provider_id = r.json()["confirmation_url"].rsplit("/", 1)[-1]
    body = {"type": "notification", "event": "payment.succeeded", "object": {"id": provider_id, "status": "succeeded"}}
    res = (await c.post("/api/billing/webhook", json=body)).json()
    assert res["result"] == "статус pending"
    assert (await c.get("/api/me")).json()["balance"] == 5


async def test_admin_resend_webhook_is_idempotent(c):
    await login(c)
    pay_id, _ = await _pay(c)
    async with client() as adm:
        await login(adm, "boss@cardgen.ru")
        r = (await adm.post(f"/api/admin/payments/{pay_id}/resend-webhook")).json()
        assert r["balance_before"] == r["balance_after"] == 55
        assert "повтор" in r["last_result"] and r["events"] == 1
    async with sessionmaker()() as s:
        assert await s.scalar(select(func.count()).select_from(WebhookEvent)) == 1


async def test_receipt_54fz_contents(c):
    await login(c)
    await c.post("/api/billing/checkout", json={"plan": "pro"})
    async with sessionmaker()() as s:
        p = await s.scalar(select(Payment))
        item = p.receipt["items"][0]
        assert p.receipt["customer"]["email"] == "seller@example.ru"
        assert item["amount"]["value"] == "990.00" and item["payment_subject"] == "service"
        assert item["payment_mode"] == "full_payment" and item["vat_code"] == 1


async def test_telegram_user_must_give_email_for_receipt(c):
    await c.post("/tg-emu/auth", data={"account": "0"})
    r = await c.post("/tg-emu/auth", data={"account": "0"})
    await c.get(r.headers["location"])
    r = await c.post("/api/billing/checkout", json={"plan": "start"})
    assert r.status_code == 400 and r.json()["detail"]["need_email"]
    r = await c.post("/api/billing/checkout", json={"plan": "start", "email": "marina@example.ru"})
    assert r.status_code == 200


async def test_emulator_checks_auth_and_receipt_sum(c):
    r = await c.post("/yookassa-emu/v3/payments", json={}, headers={"Idempotence-Key": "k1"})
    assert r.status_code == 401
    body = {"amount": {"value": "299.00", "currency": "RUB"}, "confirmation": {"type": "redirect", "return_url": "http://x"},
            "receipt": {"customer": {"email": "a@b.ru"}, "items": [{"description": "x", "quantity": "1.00",
                                                                   "amount": {"value": "100.00", "currency": "RUB"},
                                                                   "vat_code": 1}]}}
    r = await c.post("/yookassa-emu/v3/payments", json=body, headers={"Idempotence-Key": "k2", "Authorization": AUTH})
    assert r.status_code == 400 and r.json()["parameter"] == "receipt.items"


async def test_emulator_idempotence_key(c):
    body = {"amount": {"value": "299.00", "currency": "RUB"}, "confirmation": {"type": "redirect", "return_url": "http://x"}}
    h = {"Idempotence-Key": "same-key", "Authorization": AUTH}
    a = (await c.post("/yookassa-emu/v3/payments", json=body, headers=h)).json()
    b = (await c.post("/yookassa-emu/v3/payments", json=body, headers=h)).json()
    assert a["id"] == b["id"] and a["status"] == "pending"
