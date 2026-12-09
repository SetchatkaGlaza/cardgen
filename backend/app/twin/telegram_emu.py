"""Эмуляция Telegram Login Widget.

Настоящий виджет после подтверждения в Telegram перенаправляет браузер на data-auth-url с полями
id, first_name, username, photo_url, auth_date и hash. Подпись: HMAC-SHA256 от строки полей,
отсортированных по ключу, ключ — SHA256(токен бота). Эмулятор показывает экран подтверждения и
подписывает данные демо-токеном точно так же, поэтому проверка подписи в API одна для обоих режимов.
"""

import hashlib
import hmac
import html
import time
from urllib.parse import urlencode

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from ..config import get_settings

router = APIRouter(prefix="/tg-emu", tags=["демо: Telegram Login"])

DEMO_ACCOUNTS = [
    {"id": 700100201, "first_name": "Марина", "last_name": "Котова", "username": "marina_wb_shop"},
    {"id": 700100202, "first_name": "Артём", "last_name": "Лебедев", "username": "artem_ozon"},
]


def sign(data: dict, bot_token: str) -> str:
    check = "\n".join(f"{k}={data[k]}" for k in sorted(data) if k != "hash" and data[k] not in (None, ""))
    secret = hashlib.sha256(bot_token.encode()).digest()
    return hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()


def verify(data: dict, bot_token: str, max_age: int = 86400) -> bool:
    got = data.get("hash", "")
    if not got or not hmac.compare_digest(sign(data, bot_token), got):
        return False
    try:
        return time.time() - int(data.get("auth_date", 0)) < max_age
    except ValueError:
        return False


PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Вход через Telegram · эмулятор</title><style>
body{{margin:0;font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#e7ebf0;display:grid;place-items:center;min-height:100vh}}
.box{{background:#fff;border-radius:14px;width:min(420px,92vw);padding:28px;box-shadow:0 6px 30px #0000001a;text-align:center}}
.tg{{width:56px;height:56px;border-radius:50%;background:#2aabee;display:grid;place-items:center;margin:0 auto 12px}}
h1{{font-size:19px;margin:0 0 6px}}p{{color:#707579;margin:0 0 18px;font-size:14px}}
button{{display:flex;gap:12px;align-items:center;width:100%;border:1px solid #e3e6ea;background:#fff;border-radius:12px;padding:10px 12px;margin:8px 0;cursor:pointer;font:inherit;text-align:left}}
button:hover{{background:#f4f8fc;border-color:#2aabee}}.av{{width:40px;height:40px;border-radius:50%;color:#fff;display:grid;place-items:center;font-weight:700}}
small{{color:#707579;display:block}}.demo{{font-size:12px;color:#8a6d00;background:#fff4d6;border-radius:99px;padding:4px 10px;display:inline-block;margin-top:12px}}
</style></head><body><form class="box" method="post">
<div class="tg"><svg width="30" height="30" viewBox="0 0 24 24" fill="#fff"><path d="M9.8 15.6 9.6 19c.4 0 .6-.2.8-.4l2-1.9 4.1 3c.8.4 1.3.2 1.5-.7l2.7-12.7c.3-1.1-.4-1.6-1.2-1.3L3.6 10.9c-1.1.4-1.1 1-.2 1.3l4.1 1.3 9.6-6c.5-.3.9-.1.5.2"/></svg></div>
<h1>Вход на сайт CardGen AI</h1><p>Бот <b>@{bot}</b> получит ваше имя, username и фото профиля. Номер телефона не передаётся.</p>
{accounts}<div class="demo">Эмулятор Telegram Login Widget · демо-режим</div></form></body></html>"""


@router.get("/auth", response_class=HTMLResponse)
async def auth_page():
    colors = ["#e17076", "#7bc862"]
    acc = "".join(
        f"<button name='account' value='{i}'><span class='av' style='background:{colors[i]}'>{a['first_name'][0]}</span>"
        f"<span><b>{html.escape(a['first_name'] + ' ' + a['last_name'])}</b><small>@{a['username']}</small></span></button>"
        for i, a in enumerate(DEMO_ACCOUNTS))
    return PAGE.format(bot=html.escape(get_settings().telegram_bot_username), accounts=acc)


@router.post("/auth")
async def auth_confirm(account: int = Form(0)):
    a = DEMO_ACCOUNTS[account % len(DEMO_ACCOUNTS)]
    data = {"id": a["id"], "first_name": a["first_name"], "last_name": a["last_name"], "username": a["username"],
            "auth_date": int(time.time())}
    data["hash"] = sign(data, get_settings().tg_token)
    return RedirectResponse("/api/auth/telegram/callback?" + urlencode(data), status_code=303)
