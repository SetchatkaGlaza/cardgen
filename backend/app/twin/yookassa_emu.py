"""Эмулятор ЮKassa API v3: создание и получение платежа, страница оплаты, уведомления (вебхуки).

Форматы запросов и ответов как у настоящей кассы (https://yookassa.ru/developers/api), поэтому
боевой код в services/yookassa.py один и тот же: для перехода на реальный магазин достаточно задать
YOOKASSA_SHOP_ID и YOOKASSA_SECRET_KEY.

Карты на странице оплаты: любая — успех; номер, оканчивающийся на 0002, — отказ банка.
"""

import asyncio
import base64
import html
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from fastapi import APIRouter, Depends, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import http
from ..config import get_settings
from ..db import get_session, sessionmaker
from ..models import EmuPayment, OutboxEmail

router = APIRouter(prefix="/yookassa-emu", tags=["демо: эмулятор ЮKassa"])
SHOP_ID, SECRET = "100500", "test_demo_secret"


def _err(code: int, text: str, param: str | None = None):
    body = {"type": "error", "id": str(uuid.uuid4()), "code": "invalid_request" if code == 400 else "invalid_credentials",
            "description": text}
    if param:
        body["parameter"] = param
    return JSONResponse(body, status_code=code)


def _auth_ok(authorization: str | None) -> bool:
    if not authorization or not authorization.lower().startswith("basic "):
        return False
    try:
        user, pwd = base64.b64decode(authorization[6:]).decode().split(":", 1)
    except Exception:
        return False
    return user == SHOP_ID and pwd == SECRET


def _iso(dt: datetime | None = None) -> str:
    return (dt or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


@router.post("/v3/payments")
async def create_payment(request: Request, idempotence_key: str | None = Header(None, alias="Idempotence-Key"),
                         authorization: str | None = Header(None), s: AsyncSession = Depends(get_session)):
    if not _auth_ok(authorization):
        return _err(401, "Login and password are incorrect")
    if not idempotence_key:
        return _err(400, "Idempotence key is missing", "Idempotence-Key")
    old = await s.scalar(select(EmuPayment).where(EmuPayment.idem_key == idempotence_key))
    if old:  # тот же ключ — тот же платёж, как в настоящей кассе
        return old.data
    body = await request.json()
    amount = body.get("amount") or {}
    try:
        value = Decimal(str(amount.get("value")))
    except Exception:
        return _err(400, "Invalid amount", "amount.value")
    receipt = body.get("receipt")
    if receipt:
        if not (receipt.get("customer") or {}).get("email") and not (receipt.get("customer") or {}).get("phone"):
            return _err(400, "Receipt customer contact is missing", "receipt.customer")
        total = sum(Decimal(str(i["amount"]["value"])) * Decimal(str(i["quantity"])) for i in receipt.get("items", []))
        if total != value:
            return _err(400, "Sum of receipt items doesn't match payment amount", "receipt.items")
    pid = f"{uuid.uuid4().hex[:8]}-000f-5000-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:12]}"
    st = get_settings()
    data = {
        "id": pid, "status": "pending", "paid": False,
        "amount": {"value": f"{value:.2f}", "currency": amount.get("currency", "RUB")},
        "confirmation": {"type": "redirect", "confirmation_url": f"{st.public_url}/yookassa-emu/checkout/{pid}",
                         "return_url": (body.get("confirmation") or {}).get("return_url", st.public_url)},
        "created_at": _iso(), "description": body.get("description", ""), "metadata": body.get("metadata") or {},
        "recipient": {"account_id": SHOP_ID, "gateway_id": "1000001"}, "refundable": False, "test": True,
        "receipt": receipt or {},
    }
    s.add(EmuPayment(id=pid, idem_key=idempotence_key, data=data))
    await s.commit()
    return {k: v for k, v in data.items() if k != "receipt"}


@router.get("/v3/payments/{pid}")
async def get_payment(pid: str, authorization: str | None = Header(None), s: AsyncSession = Depends(get_session)):
    if not _auth_ok(authorization):
        return _err(401, "Login and password are incorrect")
    p = await s.get(EmuPayment, pid)
    if not p:
        return JSONResponse({"type": "error", "code": "not_found", "description": "Payment not found"}, status_code=404)
    return {k: v for k, v in p.data.items() if k != "receipt"}


async def _send_webhook(data: dict, event: str) -> dict:
    st = get_settings()
    payload = {"type": "notification", "event": event, "object": {k: v for k, v in data.items() if k != "receipt"}}
    async with http.client(timeout=10) as c:
        for attempt in range(3):
            try:
                r = await c.post(f"{st.api_internal_url}/api/billing/webhook", json=payload)
                if r.status_code < 500:
                    try:
                        return r.json()
                    except ValueError:
                        return {"status": r.status_code}
            except httpx.HTTPError:
                pass
            await asyncio.sleep(1 + attempt)
    return {"error": "магазин не ответил"}


async def _receipt_email(data: dict) -> None:
    r = data.get("receipt") or {}
    to = (r.get("customer") or {}).get("email")
    if not to:
        return
    rows = "".join(f"<tr><td>{html.escape(i['description'])}</td><td>{i['quantity']}</td><td>{i['amount']['value']} ₽</td>"
                   f"<td>{'без НДС' if i.get('vat_code') == 1 else 'НДС, код ' + str(i.get('vat_code'))}</td></tr>"
                   for i in r.get("items", []))
    body = (f"<h2>Кассовый чек (эмулятор ЮKassa)</h2><p>Приход · {datetime.now().strftime('%d.%m.%Y %H:%M')}<br>"
            f"Платёж {data['id']}</p><table border=1 cellpadding=6 style='border-collapse:collapse'>"
            f"<tr><th>Предмет расчёта</th><th>Кол-во</th><th>Сумма</th><th>НДС</th></tr>{rows}</table>"
            f"<p><b>Итого: {data['amount']['value']} ₽</b> · способ расчёта: полная оплата · признак: услуга</p>"
            "<p style='color:#888'>В боевом режиме чек формирует ЮKassa через онлайн-кассу и ОФД, письмо приходит от них.</p>")
    async with sessionmaker()() as s:
        s.add(OutboxEmail(to=to, subject=f"Кассовый чек на {data['amount']['value']} ₽", html=body, status="demo"))
        await s.commit()


PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Оплата · эмулятор ЮKassa</title><style>
*{{box-sizing:border-box}}body{{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f2f3f5;color:#1b1d21}}
.top{{background:#fff;border-bottom:1px solid #e3e5e8;padding:14px 24px;display:flex;justify-content:space-between;align-items:center}}
.logo{{font-weight:800;font-size:18px}}.logo b{{color:#0070f0}}.demo{{font-size:12px;background:#fff4d6;color:#7a5600;padding:4px 10px;border-radius:99px}}
.wrap{{max-width:880px;margin:32px auto;display:grid;grid-template-columns:1.2fr 1fr;gap:20px;padding:0 16px}}
.card{{background:#fff;border-radius:16px;padding:24px;box-shadow:0 1px 2px #0000000d}}
h1{{font-size:22px;margin:0 0 4px}}.muted{{color:#6b7280;font-size:13px}}
label{{display:block;font-size:13px;color:#6b7280;margin:14px 0 6px}}
input{{width:100%;padding:12px 14px;border:1px solid #d6d9de;border-radius:10px;font:inherit}}
.row{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.pay{{width:100%;margin-top:20px;padding:14px;border:0;border-radius:10px;background:#0070f0;color:#fff;font:600 16px system-ui;cursor:pointer}}
.cancel{{background:none;border:0;color:#6b7280;margin-top:10px;width:100%;cursor:pointer;font:inherit}}
.sum{{font-size:30px;font-weight:800;margin:6px 0 14px}}.li{{display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid #eef0f2;font-size:14px}}
.hint{{font-size:12px;color:#6b7280;margin-top:14px;background:#f6f7f9;border-radius:10px;padding:10px 12px}}
@media(max-width:720px){{.wrap{{grid-template-columns:1fr}}}}
</style></head><body><div class="top"><div class="logo">ю<b>Kassa</b></div><span class="demo">Эмулятор · деньги не списываются</span></div>
<div class="wrap"><form class="card" method="post"><h1>Банковская карта</h1><div class="muted">Магазин CardGen AI · платёж {pid_short}</div>
<label>Номер карты</label><input name="card" value="5555 5555 5555 4477" inputmode="numeric" autocomplete="off">
<div class="row"><div><label>Срок</label><input value="12/30"></div><div><label>CVC</label><input value="123"></div></div>
<button class="pay" name="action" value="pay">Заплатить {amount} ₽</button>
<button class="cancel" name="action" value="cancel">Вернуться в магазин без оплаты</button>
<div class="hint">Тестовая карта: любая — успешная оплата, номер на …0002 — отказ банка.</div></form>
<div class="card"><div class="muted">К оплате</div><div class="sum">{amount} ₽</div><div>{desc}</div>{items}
<div class="hint">Чек по 54-ФЗ: {receipt_to}</div></div></div></body></html>"""


@router.get("/checkout/{pid}", response_class=HTMLResponse)
async def checkout(pid: str, s: AsyncSession = Depends(get_session)):
    p = await s.get(EmuPayment, pid)
    if not p:
        raise HTTPException(404, "Платёж не найден")
    d = p.data
    if d["status"] != "pending":
        return RedirectResponse(d["confirmation"]["return_url"], status_code=303)
    r = d.get("receipt") or {}
    items = "".join(f"<div class='li'><span>{html.escape(i['description'])}</span><span style='white-space:nowrap'>{i['amount']['value']} ₽</span></div>"
                    for i in r.get("items", []))
    to = (r.get("customer") or {}).get("email") or "не передан"
    return PAGE.format(pid_short=pid[:8], amount=d["amount"]["value"].replace(".00", ""), desc=html.escape(d["description"]),
                       items=items, receipt_to=html.escape(to))


@router.post("/checkout/{pid}")
async def checkout_submit(pid: str, action: str = Form("pay"), card: str = Form(""), s: AsyncSession = Depends(get_session)):
    p = await s.get(EmuPayment, pid)
    if not p:
        raise HTTPException(404, "Платёж не найден")
    d = dict(p.data)
    if d["status"] == "pending":
        if action == "pay" and not card.replace(" ", "").endswith("0002"):
            digits = card.replace(" ", "") or "5555555555554477"
            d.update(status="succeeded", paid=True, captured_at=_iso(),
                     payment_method={"type": "bank_card", "id": d["id"], "saved": False, "title": f"Bank card *{digits[-4:]}",
                                     "card": {"first6": digits[:6], "last4": digits[-4:], "card_type": "MasterCard"}},
                     income_amount={"value": f"{Decimal(d['amount']['value']) * Decimal('0.965'):.2f}", "currency": "RUB"},
                     receipt_registration="succeeded" if d.get("receipt") else None)
            event = "payment.succeeded"
        else:
            reason = "insufficient_funds" if action == "pay" else "expired_on_confirmation"
            d.update(status="canceled", cancellation_details={"party": "payment_network" if action == "pay" else "merchant",
                                                               "reason": reason})
            event = "payment.canceled"
        p.data = d
        await s.commit()
        await _send_webhook(d, event)
        if event == "payment.succeeded":
            await _receipt_email(d)
    return RedirectResponse(d["confirmation"]["return_url"], status_code=303)


@router.post("/v3/payments/{pid}/resend-webhook", include_in_schema=False)
async def resend(pid: str, authorization: str | None = Header(None), s: AsyncSession = Depends(get_session)):
    """Только эмулятор: повторить уведомление, как это делает касса, если не получила 200. Для проверки идемпотентности."""
    if not _auth_ok(authorization):
        return _err(401, "Login and password are incorrect")
    p = await s.get(EmuPayment, pid)
    if not p or p.data["status"] == "pending":
        raise HTTPException(400, "Нет итогового статуса")
    return {"ok": True, "shop_response": await _send_webhook(p.data, f"payment.{p.data['status']}")}
