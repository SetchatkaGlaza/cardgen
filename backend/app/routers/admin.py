"""Админка: выручка, себестоимость нейросети, маржа по тарифам, пользователи, платежи, письма."""

from collections import defaultdict
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import http
from ..config import get_settings
from ..db import get_session, now
from ..models import Batch, CreditEntry, Generation, OutboxEmail, Payment, User, WebhookEvent
from ..plans import PLANS
from ..security import admin_user
from ..services import ledger
from .billing import payment_dict

router = APIRouter(prefix="/api/admin", tags=["админка"], dependencies=[Depends(admin_user)])


def _day(dt, tz) -> str:
    return dt.astimezone(tz).strftime("%Y-%m-%d")


@router.get("/stats")
async def stats(days: int = Query(30, ge=1, le=365), s: AsyncSession = Depends(get_session)):
    st = get_settings()
    tz = st.tz
    since = now() - timedelta(days=days)
    fee = st.yookassa_fee_pct / 100

    pays = (await s.scalars(select(Payment).where(Payment.status == "succeeded", Payment.paid_at >= since))).all()
    gens = (await s.execute(select(Generation.user_id, Generation.status, Generation.cost_rub, Generation.tokens_in,
                                   Generation.tokens_out, Generation.created_at, Generation.latency_ms)
                            .where(Generation.created_at >= since))).all()
    users_total = await s.scalar(select(func.count()).select_from(User))
    users_new = await s.scalar(select(func.count()).select_from(User).where(User.created_at >= since))
    paying = await s.scalar(select(func.count(func.distinct(Payment.user_id))).where(Payment.status == "succeeded"))
    user_plan = dict((await s.execute(select(User.id, User.plan))).all())

    revenue = sum(p.amount_kop for p in pays) / 100
    ok = [g for g in gens if g.status == "ok"]
    cost = sum(g.cost_rub for g in gens)
    avg_cost = (sum(g.cost_rub for g in ok) / len(ok)) if ok else 0.0
    fees = revenue * fee

    series = defaultdict(lambda: {"revenue": 0.0, "generations": 0, "cost": 0.0, "errors": 0})
    for i in range(days):
        series[_day(now() - timedelta(days=days - 1 - i), tz)]
    for p in pays:
        series[_day(p.paid_at, tz)]["revenue"] += p.amount_kop / 100
    for g in gens:
        d = series[_day(g.created_at, tz)]
        d["cost"] += g.cost_rub
        if g.status == "ok":
            d["generations"] += 1
        elif g.status == "error":
            d["errors"] += 1

    plans = []
    for code, plan in PLANS.items():
        price_credit = plan.credit_price_rub
        unit_fee = price_credit * fee
        unit_margin = price_credit - unit_fee - avg_cost
        p_rev = sum(p.amount_kop for p in pays if p.plan == code) / 100
        p_cost = sum(g.cost_rub for g in gens if user_plan.get(g.user_id) == code)
        p_gens = sum(1 for g in ok if user_plan.get(g.user_id) == code)
        p_margin = p_rev * (1 - fee) - p_cost
        plans.append({
            "code": code, "title": plan.title, "price": plan.price_rub, "credits": plan.credits,
            "price_per_credit": round(price_credit, 2), "cost_per_credit": round(avg_cost, 4),
            "fee_per_credit": round(unit_fee, 3), "margin_per_credit": round(unit_margin, 3),
            "margin_pct": round(unit_margin / price_credit * 100, 1) if price_credit else None,
            "sold": sum(1 for p in pays if p.plan == code), "revenue": round(p_rev, 2), "generations": p_gens,
            "llm_cost": round(p_cost, 2), "margin": round(p_margin, 2),
        })

    return {
        "days": days,
        "kpi": {
            "revenue": round(revenue, 2), "payments": len(pays), "fees": round(fees, 2), "llm_cost": round(cost, 2),
            "margin": round(revenue - fees - cost, 2),
            "margin_pct": round((revenue - fees - cost) / revenue * 100, 1) if revenue else None,
            "generations": len(ok), "errors": sum(1 for g in gens if g.status == "error"),
            "tokens_in": sum(g.tokens_in for g in gens), "tokens_out": sum(g.tokens_out for g in gens),
            "avg_cost": round(avg_cost, 4), "avg_latency_ms": int(sum(g.latency_ms for g in ok) / len(ok)) if ok else 0,
            "users_total": users_total, "users_new": users_new, "paying_users": paying,
            "conversion_pct": round(paying / users_total * 100, 1) if users_total else 0,
            "arppu": round(revenue / len({p.user_id for p in pays}), 2) if pays else 0,
        },
        "series": [{"day": k, **{kk: round(vv, 2) if isinstance(vv, float) else vv for kk, vv in v.items()}}
                   for k, v in sorted(series.items())][-days:],
        "plans": plans,
        "model": {"name": st.llm_model if not st.llm_is_demo else "демо-двойник", "price_in": st.llm_price_in,
                  "price_out": st.llm_price_out, "fee_pct": st.yookassa_fee_pct},
        "mode": {"llm": "demo" if st.llm_is_demo else "live", "yookassa": "emulator" if not st.yookassa_shop_id else "live",
                 "telegram": "emulator" if not st.telegram_bot_token else "live", "mail": "demo" if not st.smtp_host else "smtp"},
    }


@router.get("/users")
async def users(q: str = "", page: int = Query(1, ge=1), s: AsyncSession = Depends(get_session)):
    stmt = select(User)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.name.ilike(like), User.tg_username.ilike(like)))
    total = await s.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = (await s.scalars(stmt.order_by(User.id.desc()).offset((page - 1) * 50).limit(50))).all()
    ids = [u.id for u in rows]
    bal = dict((await s.execute(select(CreditEntry.user_id, func.sum(CreditEntry.amount))
                                .where(CreditEntry.user_id.in_(ids)).group_by(CreditEntry.user_id))).all())
    gstat = {r[0]: r[1:] for r in (await s.execute(
        select(Generation.user_id, func.count(), func.coalesce(func.sum(Generation.cost_rub), 0.0))
        .where(Generation.user_id.in_(ids), Generation.status == "ok").group_by(Generation.user_id))).all()}
    rev = dict((await s.execute(select(Payment.user_id, func.sum(Payment.amount_kop))
                                .where(Payment.user_id.in_(ids), Payment.status == "succeeded")
                                .group_by(Payment.user_id))).all())
    return {"total": total, "items": [{
        "id": u.id, "email": u.email, "name": u.name, "tg_username": u.tg_username, "role": u.role, "plan": u.plan,
        "plan_title": PLANS[u.plan].title, "is_blocked": u.is_blocked, "balance": int(bal.get(u.id) or 0),
        "generations": gstat.get(u.id, (0, 0))[0], "llm_cost": round(gstat.get(u.id, (0, 0.0))[1], 2),
        "revenue": (rev.get(u.id) or 0) / 100, "created_at": u.created_at.isoformat(),
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None} for u in rows]}


class CreditsIn(BaseModel):
    amount: int = Field(ge=-1000, le=1000)
    note: str = Field("", max_length=200)


@router.post("/users/{uid}/credits")
async def adjust_credits(uid: int, body: CreditsIn, admin: User = Depends(admin_user), s: AsyncSession = Depends(get_session)):
    u = await s.get(User, uid)
    if not u or body.amount == 0:
        raise HTTPException(400, "Неверный запрос")
    if body.amount < 0 and await ledger.balance(s, uid) + body.amount < 0:
        raise HTTPException(400, "Баланс не может стать отрицательным")
    s.add(CreditEntry(user_id=uid, amount=body.amount, kind="admin", ref=f"admin:{admin.id}",
                      note=body.note or "Ручная корректировка"))
    await s.commit()
    return {"balance": await ledger.balance(s, uid)}


class BlockIn(BaseModel):
    blocked: bool


@router.post("/users/{uid}/block")
async def block(uid: int, body: BlockIn, admin: User = Depends(admin_user), s: AsyncSession = Depends(get_session)):
    u = await s.get(User, uid)
    if not u or u.id == admin.id:
        raise HTTPException(400, "Нельзя")
    u.is_blocked = body.blocked
    await s.commit()
    return {"ok": True}


@router.get("/payments")
async def payments(status: str = "", s: AsyncSession = Depends(get_session)):
    stmt = select(Payment, User.email, User.tg_username).join(User, User.id == Payment.user_id)
    if status:
        stmt = stmt.where(Payment.status == status)
    rows = (await s.execute(stmt.order_by(Payment.created_at.desc(), Payment.id.desc()).limit(200))).all()
    return [{**payment_dict(p), "user_email": e, "user_tg": t, "user_id": p.user_id} for p, e, t in rows]


@router.post("/payments/{pid}/resend-webhook")
async def resend_webhook(pid: int, s: AsyncSession = Depends(get_session)):
    """Только в режиме эмулятора: касса повторяет уведомление — кредиты не должны начислиться второй раз."""
    st = get_settings()
    if st.yookassa_shop_id:
        raise HTTPException(400, "Доступно только с эмулятором кассы")
    p = await s.get(Payment, pid)
    if not p or not p.provider_id:
        raise HTTPException(404, "Платёж не найден")
    uid, provider_id = p.user_id, p.provider_id
    before = await ledger.balance(s, uid)
    async with http.client(timeout=20, auth=st.yookassa_auth) as c:
        r = await c.post(f"{st.yookassa_url}/payments/{p.provider_id}/resend-webhook")
    if r.status_code >= 400:
        raise HTTPException(400, "Эмулятор отказал: у платежа нет итогового статуса")
    s.expire_all()
    shop = r.json().get("shop_response") or {}
    return {"balance_before": before, "balance_after": await ledger.balance(s, uid),
            "events": await s.scalar(select(func.count()).select_from(WebhookEvent)
                                     .where(WebhookEvent.object_id == provider_id)),
            "last_result": shop.get("result", "")}


@router.get("/generations")
async def generations(s: AsyncSession = Depends(get_session), status: str = ""):
    stmt = select(Generation, User.email, User.tg_username).join(User, User.id == Generation.user_id)
    if status:
        stmt = stmt.where(Generation.status == status)
    rows = (await s.execute(stmt.order_by(Generation.created_at.desc(), Generation.id.desc()).limit(200))).all()
    return [{"id": g.id, "user": e or (f"@{t}" if t else ""), "kind": g.kind, "title": g.title, "marketplace": g.marketplace,
             "status": g.status, "error": g.error, "model": g.model, "tokens_in": g.tokens_in, "tokens_out": g.tokens_out,
             "cost_rub": round(g.cost_rub, 4), "latency_ms": g.latency_ms, "credits": g.credits,
             "score": (g.seo or {}).get("score"), "created_at": g.created_at.isoformat()} for g, e, t in rows]


@router.get("/batches")
async def batches(s: AsyncSession = Depends(get_session)):
    rows = (await s.execute(select(Batch, User.email).join(User, User.id == Batch.user_id)
                            .order_by(Batch.created_at.desc(), Batch.id.desc()).limit(100))).all()
    return [{"id": b.id, "user": e, "filename": b.filename, "status": b.status, "total": b.total, "done": b.done,
             "failed": b.failed, "created_at": b.created_at.isoformat()} for b, e in rows]


@router.get("/emails")
async def emails(s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(select(OutboxEmail).order_by(OutboxEmail.id.desc()).limit(100))).all()
    return [{"id": m.id, "to": m.to, "subject": m.subject, "status": m.status, "html": m.html,
             "created_at": m.created_at.isoformat()} for m in rows]


@router.get("/webhooks")
async def webhooks(s: AsyncSession = Depends(get_session)):
    rows = (await s.scalars(select(WebhookEvent).order_by(WebhookEvent.id.desc()).limit(100))).all()
    return [{"id": w.id, "event": w.event, "object_id": w.object_id, "result": w.result,
             "received_at": w.received_at.isoformat()} for w in rows]
