from datetime import timedelta
from urllib.parse import quote

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..db import get_session, now
from ..models import Generation, LoginCode, User
from ..plans import PLANS
from ..security import (ACCESS_COOKIE, ALG, clear_tokens, current_user, find_or_create_user, hash_code, issue_tokens,
                        new_code, revoke_refresh, rotate_refresh)
from ..services import ledger, mail
from ..twin.telegram_emu import verify as tg_verify

router = APIRouter(prefix="/api", tags=["вход"])
MAX_CODES_PER_WINDOW = 3
MAX_ATTEMPTS = 5


class EmailIn(BaseModel):
    email: EmailStr


class CodeIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


async def user_out(s: AsyncSession, u: User) -> dict:
    st = get_settings()
    total = await s.scalar(select(func.count()).select_from(Generation).where(Generation.user_id == u.id,
                                                                            Generation.status == "ok"))
    return {
        "id": u.id, "email": u.email, "name": u.name or (u.email or "").split("@")[0], "tg_username": u.tg_username,
        "avatar_url": u.avatar_url, "role": u.role, "plan": u.plan, "plan_title": PLANS[u.plan].title,
        "balance": await ledger.balance(s, u.id), "generations": total or 0,
        "default_marketplace": u.default_marketplace, "default_tone": u.default_tone,
        "has_telegram": bool(u.tg_id), "created_at": u.created_at.isoformat(),
        "demo": {"llm": st.llm_is_demo, "yookassa": not st.yookassa_shop_id, "telegram": not st.telegram_bot_token,
                 "mail": not st.smtp_host},
    }


@router.post("/auth/email/request")
async def request_code(body: EmailIn, s: AsyncSession = Depends(get_session)):
    st = get_settings()
    email = body.email.lower()
    recent = await s.scalar(select(func.count()).select_from(LoginCode).where(
        LoginCode.email == email, LoginCode.created_at > now() - timedelta(minutes=10)))
    if recent >= MAX_CODES_PER_WINDOW:
        raise HTTPException(429, "Слишком много запросов кода. Попробуйте через 10 минут")
    code = new_code()
    s.add(LoginCode(email=email, code_hash=hash_code(code), expires_at=now() + timedelta(minutes=st.login_code_ttl_min)))
    subject, html = mail.code_email(code, st.login_code_ttl_min)
    rec = await mail.send(s, email, subject, html)
    await s.commit()
    if rec.status == "error":
        raise HTTPException(502, "Не удалось отправить письмо, попробуйте позже")
    return {"ok": True, "demo_inbox": not st.smtp_host and st.demo_mode, "ttl_min": st.login_code_ttl_min}


@router.post("/auth/email/verify")
async def verify_code(body: CodeIn, request: Request, response: Response, s: AsyncSession = Depends(get_session)):
    email = body.email.lower()
    lc = await s.scalar(select(LoginCode).where(LoginCode.email == email, LoginCode.used_at.is_(None))
                        .order_by(LoginCode.id.desc()).limit(1))
    if not lc or lc.expires_at.replace(tzinfo=lc.expires_at.tzinfo or now().tzinfo) < now():
        raise HTTPException(400, "Код истёк, запросите новый")
    if lc.attempts >= MAX_ATTEMPTS:
        raise HTTPException(429, "Слишком много попыток, запросите новый код")
    if lc.code_hash != hash_code(body.code):
        lc.attempts += 1
        await s.commit()
        raise HTTPException(400, f"Неверный код. Осталось попыток: {MAX_ATTEMPTS - lc.attempts}")
    lc.used_at = now()
    user, created = await find_or_create_user(s, email=email)
    if user.is_blocked:
        raise HTTPException(403, "Аккаунт заблокирован")
    await issue_tokens(s, response, user, request)
    await s.commit()
    return {"user": await user_out(s, user), "created": created}


@router.get("/auth/telegram/config")
async def tg_config():
    st = get_settings()
    return {"bot_username": st.telegram_bot_username, "demo": not st.telegram_bot_token,
            "auth_url": "/api/auth/telegram/callback", "emulator_url": "/tg-emu/auth"}


@router.get("/auth/telegram/callback")
async def tg_callback(request: Request, s: AsyncSession = Depends(get_session)):
    st = get_settings()
    data = dict(request.query_params)
    if not tg_verify(data, st.tg_token):
        return RedirectResponse(f"{st.public_url}/login?error={quote('Подпись Telegram не прошла проверку')}", status_code=303)
    tg = {k: data.get(k) for k in ("id", "first_name", "last_name", "username", "photo_url")}
    # если пользователь уже вошёл по e-mail — привязываем Telegram к его аккаунту
    linked = None
    raw = request.cookies.get(ACCESS_COOKIE)
    if raw:
        try:
            uid = int(jwt.decode(raw, st.jwt_secret, algorithms=[ALG])["sub"])
            linked = await s.get(User, uid)
        except Exception:
            linked = None
    exists = await s.scalar(select(User).where(User.tg_id == int(tg["id"])))
    if linked and not linked.tg_id and not exists:
        linked.tg_id, linked.tg_username, linked.avatar_url = int(tg["id"]), tg.get("username"), tg.get("photo_url")
        user = linked
        user.last_login_at = now()
    else:
        user, _ = await find_or_create_user(s, tg=tg)
    if user.is_blocked:
        return RedirectResponse(f"{st.public_url}/login?error={quote('Аккаунт заблокирован')}", status_code=303)
    resp = RedirectResponse(f"{st.public_url}/app", status_code=303)
    await issue_tokens(s, resp, user, request)
    await s.commit()
    return resp


@router.post("/auth/refresh")
async def refresh(request: Request, response: Response, s: AsyncSession = Depends(get_session)):
    user = await rotate_refresh(s, request, response)
    return {"ok": True, "user_id": user.id}


@router.post("/auth/logout")
async def logout(request: Request, response: Response, s: AsyncSession = Depends(get_session)):
    await revoke_refresh(s, request)
    clear_tokens(response)
    return {"ok": True}


@router.get("/me")
async def me(user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    return await user_out(s, user)


class Prefs(BaseModel):
    name: str | None = Field(None, max_length=120)
    default_marketplace: str | None = Field(None, pattern="^(wb|ozon|ym)$")
    default_tone: str | None = Field(None, pattern="^(selling|neutral|premium|friendly)$")


@router.patch("/me")
async def update_me(body: Prefs, user: User = Depends(current_user), s: AsyncSession = Depends(get_session)):
    user = await s.get(User, user.id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    await s.commit()
    return await user_out(s, user)
