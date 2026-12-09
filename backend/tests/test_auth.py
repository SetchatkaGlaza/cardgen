import time
from urllib.parse import urlencode

from app.config import get_settings
from app.twin.telegram_emu import sign

from .conftest import client, login


async def test_email_code_login_gives_free_credits(c):
    user = await login(c)
    assert user["balance"] == 5 and user["plan"] == "free" and user["role"] == "user"
    me = (await c.get("/api/me")).json()
    assert me["email"] == "seller@example.ru"


async def test_admin_email_gets_admin_role(c):
    user = await login(c, "boss@cardgen.ru")
    assert user["role"] == "admin"


async def test_wrong_code_counts_attempts(c):
    await c.post("/api/auth/email/request", json={"email": "x@example.ru"})
    r = await c.post("/api/auth/email/verify", json={"email": "x@example.ru", "code": "000000"})
    if r.status_code == 200:  # один шанс из миллиона
        return
    assert r.status_code == 400 and "Осталось попыток: 4" in r.json()["detail"]


async def test_code_rate_limit(c):
    for _ in range(3):
        assert (await c.post("/api/auth/email/request", json={"email": "y@example.ru"})).status_code == 200
    assert (await c.post("/api/auth/email/request", json={"email": "y@example.ru"})).status_code == 429


async def test_requires_login():
    async with client() as c:
        assert (await c.get("/api/me")).status_code == 401


async def test_refresh_rotation_and_reuse_detection(c):
    await login(c)
    old_refresh = c.cookies.get("cg_refresh")
    r = await c.post("/api/auth/refresh")
    assert r.status_code == 200
    assert c.cookies.get("cg_refresh") != old_refresh
    # кто-то предъявил старый токен — вся цепочка гасится
    async with client() as thief:
        thief.cookies.set("cg_refresh", old_refresh, domain="test.local", path="/api/auth")
        r = await thief.post("/api/auth/refresh", cookies={"cg_refresh": old_refresh})
        assert r.status_code == 401
    r = await c.post("/api/auth/refresh")
    assert r.status_code == 401


async def test_logout(c):
    await login(c)
    await c.post("/api/auth/logout")
    c.cookies.clear()
    assert (await c.get("/api/me")).status_code == 401


async def test_telegram_login_valid_signature(c):
    data = {"id": 5550001, "first_name": "Марина", "username": "marina_shop", "auth_date": int(time.time())}
    data["hash"] = sign(data, get_settings().tg_token)
    r = await c.get("/api/auth/telegram/callback?" + urlencode(data))
    assert r.status_code == 303 and r.headers["location"].endswith("/app")
    me = (await c.get("/api/me")).json()
    assert me["tg_username"] == "marina_shop" and me["balance"] == 5 and me["email"] is None


async def test_telegram_login_forged_signature(c):
    data = {"id": 5550002, "first_name": "Хакер", "auth_date": int(time.time())}
    data["hash"] = sign(data, "другой-токен")
    r = await c.get("/api/auth/telegram/callback?" + urlencode(data))
    assert r.status_code == 303 and "/login?error=" in r.headers["location"]


async def test_telegram_emulator_flow(c):
    r = await c.post("/tg-emu/auth", data={"account": "1"})
    assert r.status_code == 303
    r = await c.get(r.headers["location"])
    assert r.headers["location"].endswith("/app")
    assert (await c.get("/api/me")).json()["tg_username"] == "artem_ozon"


async def test_telegram_links_to_email_account(c):
    await login(c)
    data = {"id": 5550003, "first_name": "Марина", "username": "linked", "auth_date": int(time.time())}
    data["hash"] = sign(data, get_settings().tg_token)
    await c.get("/api/auth/telegram/callback?" + urlencode(data))
    me = (await c.get("/api/me")).json()
    assert me["email"] == "seller@example.ru" and me["has_telegram"] and me["balance"] == 5


async def test_emulators_are_closed_when_real_services_configured(c, monkeypatch):
    """С боевым токеном бота эмулятор Telegram не должен выдавать подписанный вход — иначе вход под любым id."""
    assert (await c.get("/tg-emu/auth")).status_code == 200
    st = get_settings()
    monkeypatch.setattr(st, "telegram_bot_token", "123:REAL")
    monkeypatch.setattr(st, "yookassa_shop_id", "555")
    monkeypatch.setattr(st, "llm_base_url", "https://api.example.com/v1")
    assert (await c.get("/tg-emu/auth")).status_code == 404
    assert (await c.post("/tg-emu/auth", data={"account": 0})).status_code == 404
    assert (await c.post("/yookassa-emu/v3/payments", json={})).status_code == 404
    assert (await c.post("/v1/chat/completions", json={})).status_code == 404
    # демо-ящик с кодами входа закрыт без DEMO_MODE
    monkeypatch.setattr(st, "demo_mode", False)
    assert (await c.get("/api/demo/inbox", params={"email": "a@b.ru"})).status_code == 404
