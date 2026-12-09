from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session
from ..models import CreditEntry, Payment, User
from ..plans import PAID_PLANS, PLANS
from ..security import current_user
from ..services import ledger, yookassa

router = APIRouter(prefix="/api", tags=["тарифы и оплата"])

KIND_TITLES = {"grant": "Бесплатные при регистрации", "purchase": "Покупка тарифа", "admin": "Изменение администратором",
               "hold": "Блокировка", "release": "Снятие блокировки", "charge": "Списание"}


def payment_dict(p: Payment) -> dict:
    return {"id": p.id, "plan": p.plan, "plan_title": PLANS[p.plan].title, "credits": p.credits,
            "amount": p.amount_kop / 100, "status": p.status, "provider_id": p.provider_id,
            "payment_method": p.payment_method, "cancel_reason": p.cancel_reason,
            "receipt_email": (p.receipt.get("customer") or {}).get("email") if p.receipt else None,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "paid_at": p.paid_at.isoformat() if p.paid_at else None}


@router.get("/plans")
async def plans():
    return [{"code": p.code, "title": p.title, "price": p.price_rub, "credits": p.credits, "features": list(p.features),
             "badge": p.badge, "credit_price": round(p.credit_price_rub, 2)} for p in PLANS.values()]


class CheckoutIn(BaseModel):
    plan: str
    email: EmailStr | None = None  # для чека, если вход был через Telegram


@router.post("/billing/checkout")
async def checkout(body: CheckoutIn, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    if body.plan not in PAID_PLANS:
        raise HTTPException(400, "Неизвестный тариф")
    email = (body.email or user.email or "").lower()
    if not email:
        raise HTTPException(400, {"message": "Укажите e-mail — на него придёт кассовый чек", "need_email": True})
    p = await yookassa.create_payment(s, user, body.plan, email)
    return {"payment_id": p.id, "confirmation_url": p.confirmation_url}


@router.get("/billing/payments")
async def my_payments(user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(select(Payment).where(Payment.user_id == user.id).order_by(Payment.id.desc()).limit(50))).all()
    return [payment_dict(p) for p in rows]


@router.get("/billing/payments/{pid}")
async def payment_status(pid: int, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    p = await s.get(Payment, pid)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Платёж не найден")
    if p.status == "pending" and p.provider_id:
        # уведомление могло задержаться — уточняем статус в кассе сами
        try:
            await yookassa.apply_status(s, await yookassa.fetch(p.provider_id))
            p = await s.get(Payment, pid)
            await s.refresh(p)
        except HTTPException:
            pass
    return {**payment_dict(p), "balance": await ledger.balance(s, user.id)}


@router.get("/billing/ledger")
async def my_ledger(user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(select(CreditEntry).where(CreditEntry.user_id == user.id)
                            .order_by(CreditEntry.id.desc()).limit(100))).all()
    return {"balance": await ledger.balance(s, user.id),
            "items": [{"id": e.id, "amount": e.amount, "kind": e.kind, "kind_title": KIND_TITLES.get(e.kind, e.kind),
                       "ref": e.ref, "note": e.note, "created_at": e.created_at.isoformat()} for e in rows]}


@router.post("/billing/webhook")
async def webhook(request: Request, s: AsyncSession = Depends(get_session)):
    """Уведомления ЮKassa (payment.succeeded / payment.canceled). Адрес указывается в личном кабинете кассы."""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Ожидается JSON")
    result = await yookassa.handle_webhook(s, body)
    return {"ok": True, "result": result, "mode": "emulator" if not get_settings().yookassa_shop_id else "live"}
