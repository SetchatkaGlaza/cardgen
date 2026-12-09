from sqlalchemy import select

from app.db import sessionmaker
from app.models import CreditEntry
from app.plans import MARKETPLACES
from app.services import seo
from app.twin.writer import write_description

from .conftest import login, sse_events

PRODUCT = {"title": "Плед вязаный крупной вязки 150x200", "features": "Материал: акрил 70%, шерсть 30%\nРазмер: 150x200 см\nЦвет: графит",
           "keywords": ["плед вязаный", "плед на диван"], "marketplace": "wb", "tone": "selling"}


async def _ledger(uid):
    async with sessionmaker()() as s:
        return [(e.kind, e.amount) for e in (await s.scalars(select(CreditEntry).where(CreditEntry.user_id == uid)
                                                             .order_by(CreditEntry.id))).all()]


async def test_generate_streams_and_charges(c):
    user = await login(c)
    r = await c.post("/api/generate", json=PRODUCT)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    ev = sse_events(r.text)
    assert ev[0]["type"] == "start" and ev[-1]["type"] == "done"
    deltas = [e["text"] for e in ev if e["type"] == "delta"]
    assert len(deltas) > 20
    g = ev[-1]["generation"]
    assert g["status"] == "ok" and ev[-1]["balance"] == 4
    assert g["seo"]["score"] >= 80 and all(k["count"] >= 1 for k in g["seo"]["keywords"])
    assert await _ledger(user["id"]) == [("grant", 5), ("hold", -1), ("release", 1), ("charge", -1)]


async def test_llm_error_refunds_credit(c):
    user = await login(c)
    r = await c.post("/api/generate", json={**PRODUCT, "features": "сбой-нейросети"})
    ev = sse_events(r.text)
    assert ev[-1]["type"] == "error" and ev[-1]["balance"] == 5
    assert await _ledger(user["id"]) == [("grant", 5), ("hold", -1), ("release", 1)]
    hist = (await c.get("/api/generations")).json()
    assert hist["items"][0]["status"] == "error"


async def test_no_credits_402(c):
    await login(c)
    for _ in range(5):
        await c.post("/api/generate", json=PRODUCT)
    r = await c.post("/api/generate", json=PRODUCT)
    assert r.status_code == 402 and r.json()["detail"]["balance"] == 0


async def test_regenerate_costs_credit_and_shorten_is_free(c):
    await login(c)
    g = sse_events((await c.post("/api/generate", json=PRODUCT)).text)[-1]["generation"]
    ev = sse_events((await c.post(f"/api/generations/{g['id']}/regenerate")).text)
    assert ev[-1]["balance"] == 3 and ev[-1]["generation"]["parent_id"] == g["id"]
    ev = sse_events((await c.post(f"/api/generations/{g['id']}/shorten")).text)
    short = ev[-1]["generation"]
    assert ev[-1]["balance"] == 3 and short["kind"] == "shorten" and len(short["result"]) <= 1000 and short["credits"] == 0


async def test_shorten_free_only_twice(c):
    await login(c)
    g = sse_events((await c.post("/api/generate", json=PRODUCT)).text)[-1]["generation"]
    for _ in range(2):
        await c.post(f"/api/generations/{g['id']}/shorten")
    ev = sse_events((await c.post(f"/api/generations/{g['id']}/shorten")).text)
    assert ev[0]["credits"] == 1 and ev[-1]["balance"] == 3


async def test_foreign_generation_404(c):
    await login(c)
    g = sse_events((await c.post("/api/generate", json=PRODUCT)).text)[-1]["generation"]
    from .conftest import client

    async with client() as other:
        await login(other, "other@example.ru")
        assert (await other.post(f"/api/generations/{g['id']}/regenerate")).status_code == 404


async def test_history_search_and_export(c):
    await login(c)
    await c.post("/api/generate", json=PRODUCT)
    await c.post("/api/generate", json={**PRODUCT, "title": "Сковорода чугунная 26 см", "keywords": ["сковорода"]})
    assert (await c.get("/api/generations", params={"q": "чугунная"})).json()["total"] == 1
    assert (await c.get("/api/generations")).json()["total"] == 2
    r = await c.get("/api/generations/export")
    assert r.status_code == 200 and r.content[:2] == b"PK"


async def test_validation_message_in_russian(c):
    await login(c)
    r = await c.post("/api/generate", json={**PRODUCT, "title": "x"})
    assert r.status_code == 422 and "Название" in r.json()["detail"]


def test_seo_check_finds_forbidden_and_contacts():
    text = "Лучший плед вязаный! Скидка 50%. Пишите в ватсап +7 999 123-45-67 или на Ozon. " * 3
    res = seo.check(text, ["плед вязаный", "плед на диван"], "wb")
    reasons = " ".join(i["text"] for i in res["issues"])
    assert "Лучший" in reasons and "Скидка" in reasons and "телефон" in reasons and "другой площадки" in reasons
    assert "Нет ключевого слова «плед на диван»" in reasons
    assert res["score"] < 40
    assert any(m["kind"] == "keyword" for m in res["marks"]) and any(m["kind"] == "forbidden" for m in res["marks"])


def test_seo_keyword_word_forms():
    res = seo.check("Вязаный плед согреет. Пледы вязаные крупной вязки. Плед для дивана.", ["плед вязаный", "плед на диван"], "wb")
    counts = {k["keyword"]: k["count"] for k in res["keywords"]}
    assert counts["плед вязаный"] >= 1 and counts["плед на диван"] >= 1


def test_writer_respects_marketplace_length_and_keywords():
    for mp, title in (("wb", "Wildberries"), ("ozon", "Ozon"), ("ym", "Яндекс Маркет")):
        text = write_description({"название": PRODUCT["title"], "характеристики": PRODUCT["features"],
                                  "ключевые_слова": PRODUCT["keywords"], "маркетплейс": title, "тон": "Продающий"})
        lim = MARKETPLACES[mp]
        assert lim["rec_min"] * 0.8 <= len(text) <= lim["max_len"]
        res = seo.check(text, PRODUCT["keywords"], mp)
        assert all(k["count"] >= 1 for k in res["keywords"]), res["keywords"]
        assert not [i for i in res["issues"] if i["level"] == "error"], res["issues"]


async def test_parallel_requests_never_overspend(c):
    """8 одновременных генераций при балансе 5: ровно 5 проходят, остальные — 402, баланс не уходит в минус.
    На PostgreSQL (TEST_DATABASE_URL) проверяет и отсутствие deadlock между FK-блокировкой и блокировкой баланса."""
    import asyncio

    user = await login(c)
    rs = await asyncio.gather(*(c.post("/api/generate", json=PRODUCT) for _ in range(8)))
    codes = sorted(r.status_code for r in rs)
    assert codes == [200] * 5 + [402] * 3, codes
    led = await _ledger(user["id"])
    assert sum(a for _, a in led) == 0
    assert [k for k, _ in led].count("charge") == 5
