"""JWT в httpOnly-cookie: короткий access (15 мин) и refresh (30 дней) с ротацией.

Refresh-токены хранятся в базе. При обновлении старый гасится и выдаётся новый той же «семьи».
Если кто-то предъявит уже погашенный токен (украденная cookie), гасится вся семья — сессия
злоумышленника и владельца завершается, владелец просто входит заново.
"""

import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

import jwt
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .db import get_session, now
from .models import RefreshToken, User

ACCESS_COOKIE = "cg_access"
REFRESH_COOKIE = "cg_refresh"
ALG = "HS256"


def hash_code(code: str) -> str:
    return hmac.new(get_settings().jwt_secret.encode(), code.encode(), hashlib.sha256).hexdigest()


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def make_access(user: User) -> str:
    st = get_settings()
    payload = {"sub": str(user.id), "role": user.role, "exp": now() + timedelta(minutes=st.access_ttl_min), "typ": "access"}
    return jwt.encode(payload, st.jwt_secret, algorithm=ALG)


async def issue_tokens(s: AsyncSession, response: Response, user: User, request: Request, family: str | None = None) -> None:
    st = get_settings()
    jti = str(uuid.uuid4())
    family = family or str(uuid.uuid4())
    exp = now() + timedelta(days=st.refresh_ttl_days)
    s.add(RefreshToken(jti=jti, user_id=user.id, family=family, expires_at=exp,
                       user_agent=(request.headers.get("user-agent") or "")[:300]))
    refresh = jwt.encode({"sub": str(user.id), "jti": jti, "exp": exp, "typ": "refresh"}, st.jwt_secret, algorithm=ALG)
    common = {"httponly": True, "secure": st.cookie_secure, "samesite": "lax"}
    response.set_cookie(ACCESS_COOKIE, make_access(user), max_age=st.access_ttl_min * 60, path="/", **common)
    response.set_cookie(REFRESH_COOKIE, refresh, max_age=st.refresh_ttl_days * 86400, path="/api/auth", **common)


def clear_tokens(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")


async def rotate_refresh(s: AsyncSession, request: Request, response: Response) -> User:
    st = get_settings()
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise HTTPException(401, "Нет сессии")
    try:
        data = jwt.decode(raw, st.jwt_secret, algorithms=[ALG])
    except jwt.PyJWTError:
        raise HTTPException(401, "Сессия истекла")
    if data.get("typ") != "refresh":
        raise HTTPException(401, "Неверный токен")
    tok = await s.get(RefreshToken, data["jti"])
    if not tok:
        raise HTTPException(401, "Сессия не найдена")
    if tok.revoked_at is not None:
        # повторное использование погашенного токена — гасим всю семью
        await s.execute(update(RefreshToken).where(RefreshToken.family == tok.family, RefreshToken.revoked_at.is_(None))
                        .values(revoked_at=now()))
        await s.commit()
        clear_tokens(response)
        raise HTTPException(401, "Сессия завершена из соображений безопасности, войдите снова")
    user = await s.get(User, tok.user_id)
    if not user or user.is_blocked:
        raise HTTPException(401, "Пользователь недоступен")
    tok.revoked_at = now()
    await issue_tokens(s, response, user, request, family=tok.family)
    await s.commit()
    return user


async def revoke_refresh(s: AsyncSession, request: Request) -> None:
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        return
    try:
        data = jwt.decode(raw, get_settings().jwt_secret, algorithms=[ALG], options={"verify_exp": False})
    except jwt.PyJWTError:
        return
    tok = await s.get(RefreshToken, data.get("jti", ""))
    if tok:
        await s.execute(update(RefreshToken).where(RefreshToken.family == tok.family).values(revoked_at=now()))
        await s.commit()


async def current_user(request: Request, s: AsyncSession = Depends(get_session)) -> User:
    raw = request.cookies.get(ACCESS_COOKIE)
    auth = request.headers.get("authorization", "")
    if not raw and auth.lower().startswith("bearer "):
        raw = auth[7:]
    if not raw:
        raise HTTPException(401, "Требуется вход")
    try:
        data = jwt.decode(raw, get_settings().jwt_secret, algorithms=[ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "token_expired")
    except jwt.PyJWTError:
        raise HTTPException(401, "Требуется вход")
    if data.get("typ") != "access":
        raise HTTPException(401, "Требуется вход")
    user = await s.get(User, int(data["sub"]))
    if not user or user.is_blocked:
        raise HTTPException(401, "Пользователь недоступен")
    return user


async def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Только для администратора")
    return user


async def find_or_create_user(s: AsyncSession, *, email: str | None = None, tg: dict | None = None) -> tuple[User, bool]:
    """Пользователь по e-mail или Telegram id. Новому начисляются бесплатные кредиты."""
    from .services import ledger

    st = get_settings()
    user = None
    if email:
        user = await s.scalar(select(User).where(User.email == email))
    elif tg:
        user = await s.scalar(select(User).where(User.tg_id == int(tg["id"])))
    created = False
    if not user:
        name = email.split("@")[0] if email else " ".join(x for x in (tg.get("first_name"), tg.get("last_name")) if x)
        user = User(email=email, name=name[:120], role="admin" if email and email in st.admins else "user")
        if tg:
            user.tg_id, user.tg_username, user.avatar_url = int(tg["id"]), tg.get("username"), tg.get("photo_url")
        s.add(user)
        await s.flush()
        await ledger.grant(s, user.id, st.free_credits, "grant", "signup", f"signup:{user.id}", "Бесплатные генерации")
        created = True
    user.last_login_at = now()
    return user, created
