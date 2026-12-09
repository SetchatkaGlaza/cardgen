import os
import re
import tempfile

_tmp = tempfile.mkdtemp(prefix="cardgen-test-")
os.environ.update({
    # TEST_DATABASE_URL=postgresql+asyncpg://… — прогон на PostgreSQL (блокировки, параллельные запросы)
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_tmp}/test.db",
    "DATA_DIR": _tmp,
    "INLINE_JOBS": "true",
    "DEMO_SEED": "false",
    "API_INTERNAL_URL": "http://test",
    "PUBLIC_URL": "http://test",
    "ADMIN_EMAILS": "boss@cardgen.ru",
    "BATCH_CONCURRENCY": "2",
    "LLM_BASE_URL": "", "YOOKASSA_SHOP_ID": "", "TELEGRAM_BOT_TOKEN": "", "SMTP_HOST": "",
})

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import http  # noqa: E402
from app.db import create_all, engine  # noqa: E402
from app.main import app  # noqa: E402

http.TRANSPORT = httpx.ASGITransport(app=app)


@pytest.fixture(autouse=True)
async def db():
    await create_all()
    yield
    async with engine().begin() as c:
        for t in ("credit_ledger", "generations", "batches", "payments", "webhook_events", "outbox", "emu_payments",
                  "refresh_tokens", "login_codes", "users"):
            await c.execute(text(f"DELETE FROM {t}"))
    await engine().dispose()


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def login(c: httpx.AsyncClient, email: str = "seller@example.ru") -> dict:
    r = await c.post("/api/auth/email/request", json={"email": email})
    assert r.status_code == 200, r.text
    inbox = (await c.get("/api/demo/inbox", params={"email": email})).json()
    code = re.search(r"^(\d{6})", inbox[0]["subject"]).group(1)
    r = await c.post("/api/auth/email/verify", json={"email": email, "code": code})
    assert r.status_code == 200, r.text
    return r.json()["user"]


def sse_events(body: str) -> list[dict]:
    import json

    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


@pytest.fixture
async def c():
    async with client() as cl:
        yield cl
