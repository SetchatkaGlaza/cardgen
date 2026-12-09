"""Публичные демо-эндпоинты (только при DEMO_MODE=true и без SMTP): письма с кодом входа видны прямо на странице."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session, now
from ..models import OutboxEmail

router = APIRouter(prefix="/api/demo", tags=["демо"])


@router.get("/inbox")
async def inbox(email: str, s: AsyncSession = Depends(get_session)):
    st = get_settings()
    if not st.demo_mode or st.smtp_host:
        raise HTTPException(404, "Демо-ящик выключен")
    rows = (await s.scalars(select(OutboxEmail).where(OutboxEmail.to == email.lower().strip(),
                                                       OutboxEmail.created_at > now() - timedelta(hours=1))
                            .order_by(OutboxEmail.id.desc()).limit(5))).all()
    return [{"id": m.id, "subject": m.subject, "html": m.html, "created_at": m.created_at.isoformat()} for m in rows]


@router.get("/status")
async def status():
    st = get_settings()
    return {"demo_mode": st.demo_mode, "llm": "demo" if st.llm_is_demo else "live",
            "yookassa": "emulator" if not st.yookassa_shop_id else "live",
            "telegram": "emulator" if not st.telegram_bot_token else "live", "mail": "demo" if not st.smtp_host else "smtp",
            "demo_admin": sorted(st.admins)[0] if st.demo_mode and st.admins else None}
