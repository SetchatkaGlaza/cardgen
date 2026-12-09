"""Клиент ЮKassa API v3 и обработка уведомлений.

Один код для эмулятора и боевого магазина: адрес и Basic-авторизация берутся из настроек.
Уведомлениям не доверяем на слово: статус платежа перечитывается из API по его id, а кредиты
начисляются в журнал с ключом payment:<id>, поэтому повторное уведомление ничего не меняет.
"""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .. import http
from ..config import get_settings
from ..db import now
from ..models import Payment, User, WebhookEvent
from ..plans import PLANS
from . import ledger


async def _request(method: str, path: str, *, json: dict | None = None, idem: str | None = None) -> dict:
    st = get_settings()
    headers = {"Idempotence-Key": idem} if idem else {}
    async with http.client(timeout=20, auth=st.yookassa_auth) as c:
        r = await c.request(method, f"{st.yookassa_url}{path}", json=json, headers=headers)
    if r.status_code >= 400:
        try:
            desc = r.json().get("description", r.text)
        except Exception:
            desc = r.text
        raise HTTPException(502, f"ЮKassa: {desc}"[:300])
    return r.json()


def build_receipt(email: str, plan_code: str) -> dict:
    """Чек по 54-ФЗ: предмет расчёта — услуга, полная оплата."""
    st = get_settings()
    plan = PLANS[plan_code]
    receipt = {
        "customer": {"email": email},
        "items": [{
            "description": f"Доступ к CardGen AI, тариф «{plan.title}» ({plan.credits} генераций)"[:128],
            "quantity": "1.00",
            "amount": {"value": f"{plan.price_kop / 100:.2f}", "currency": "RUB"},
            "vat_code": st.receipt_vat_code,
            "payment_mode": "full_payment",
            "payment_subject": "service",
        }],
    }
    if st.receipt_tax_system_code:
        receipt["tax_system_code"] = st.receipt_tax_system_code
    return receipt


async def create_payment(s: AsyncSession, user: User, plan_code: str, email: str) -> Payment:
    st = get_settings()
    plan = PLANS[plan_code]
    p = Payment(user_id=user.id, plan=plan_code, credits=plan.credits, amount_kop=plan.price_kop,
                receipt=build_receipt(email, plan_code))
    s.add(p)
    await s.commit()  # не держим транзакцию открытой, пока ждём ответа кассы
    data = await _request("POST", "/payments", idem=f"cardgen-{p.id}-{uuid.uuid4().hex[:8]}", json={
        "amount": {"value": f"{plan.price_kop / 100:.2f}", "currency": "RUB"},
        "capture": True,
        "confirmation": {"type": "redirect", "return_url": f"{st.public_url}/app/billing?payment={p.id}"},
        "description": f"CardGen AI · тариф «{plan.title}» · заказ {p.id}",
        "metadata": {"payment_id": p.id, "user_id": user.id, "plan": plan_code},
        "receipt": p.receipt,
    })
    p.provider_id = data["id"]
    p.confirmation_url = data["confirmation"]["confirmation_url"]
    await s.commit()
    return p


async def fetch(provider_id: str) -> dict:
    return await _request("GET", f"/payments/{provider_id}")


async def apply_status(s: AsyncSession, data: dict) -> str:
    """Применить статус платежа из API кассы. Возвращает, что произошло (для журнала)."""
    p = await s.scalar(select(Payment).where(Payment.provider_id == data["id"]))
    if not p:
        return "платёж не найден"
    status = data.get("status")
    if status == "succeeded":
        if str(data.get("amount", {}).get("value")) != f"{p.amount_kop / 100:.2f}":
            return "сумма не совпадает — не начисляем"
        credited = await ledger.grant(s, p.user_id, p.credits, "purchase", f"payment:{p.id}", f"payment:{data['id']}",
                                      f"Тариф «{PLANS[p.plan].title}»")
        p = await s.scalar(select(Payment).where(Payment.provider_id == data["id"]))  # после возможного rollback
        if p.status != "succeeded":
            p.status, p.paid_at = "succeeded", now()
            p.payment_method = ((data.get("payment_method") or {}).get("title") or "")[:64]
            user = await s.get(User, p.user_id)
            rank = {"free": 0, "start": 1, "pro": 2}
            if rank[p.plan] >= rank.get(user.plan, 0):  # тариф только повышается: «Старт» после «Про» не понижает
                user.plan = p.plan
        await s.commit()
        return f"начислено {p.credits}" if credited else "уже начислено ранее"
    if status == "canceled" and p.status == "pending":
        p.status = "canceled"
        p.cancel_reason = ((data.get("cancellation_details") or {}).get("reason") or "")[:64]
        await s.commit()
        return "отменён"
    return f"статус {status}"


async def handle_webhook(s: AsyncSession, body: dict) -> str:
    event = body.get("event", "")
    obj = body.get("object") or {}
    pid = obj.get("id")
    if body.get("type") != "notification" or not pid:
        raise HTTPException(400, "Неверное уведомление")
    ev = WebhookEvent(event=event, object_id=pid, payload=body)
    s.add(ev)
    try:
        await s.commit()
    except IntegrityError:
        await s.rollback()
        return "повтор уведомления — пропущено"
    try:
        data = await fetch(pid)  # проверяем статус в самой кассе
        result = await apply_status(s, data)
    except HTTPException as e:
        result = f"ошибка проверки: {e.detail}"
        ev = await s.get(WebhookEvent, ev.id)
        ev.result = result[:120]
        await s.commit()
        raise
    ev = await s.get(WebhookEvent, ev.id)
    ev.result = result[:120]
    await s.commit()
    return result
