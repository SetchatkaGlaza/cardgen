import asyncio
import io

from openpyxl import Workbook, load_workbook

from app.services import excel

from .conftest import client, login


def _xlsx(rows):
    wb = Workbook()
    ws = wb.active
    ws.append(["Артикул", "Название", "Характеристики", "Ключевые слова"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def _wait(c, bid):
    for _ in range(200):
        b = (await c.get(f"/api/batches/{bid}")).json()
        if b["status"] in ("done", "failed"):
            return b
        await asyncio.sleep(0.05)
    raise AssertionError("пакет не завершился")


async def test_template_parses():
    rows = excel.parse(excel.template())
    assert len(rows) == 3 and rows[0]["keywords"] and rows[2]["marketplace"] == "ozon"


async def test_batch_with_failed_row_refunds(c):
    await login(c)
    data = _xlsx([("A1", "Плед вязаный", "Материал: шерсть", "плед вязаный"),
                  ("A2", "Сковорода 28 см", "сбой-нейросети", "сковорода"),
                  ("A3", "Худи оверсайз", "Состав: хлопок", "худи оверсайз, худи женское")])
    pv = (await c.post("/api/batches/preview", files={"file": ("t.xlsx", data)})).json()
    assert pv["count"] == 3 and pv["balance"] == 5
    b = (await c.post("/api/batches", files={"file": ("товары.xlsx", data)}, data={"marketplace": "ozon"})).json()
    b = await _wait(c, b["id"])
    assert b["status"] == "done" and b["done"] == 2 and b["failed"] == 1
    assert (await c.get("/api/me")).json()["balance"] == 3  # 5 − 2 успешных
    r = await c.get(f"/api/batches/{b['id']}/result")
    ws = load_workbook(io.BytesIO(r.content)).active
    vals = [[c.value for c in row] for row in ws.iter_rows(min_row=2)]
    assert len(vals) == 3 and vals[0][3] and vals[1][8].startswith("Ошибка") and vals[2][8] == "Готово"


async def test_batch_not_enough_credits(c):
    await login(c)
    data = _xlsx([(f"S{i}", f"Товар номер {i}", "", "") for i in range(6)])
    r = await c.post("/api/batches", files={"file": ("t.xlsx", data)})
    assert r.status_code == 402 and r.json()["detail"]["need"] == 6


async def test_batch_rejects_bad_file(c):
    await login(c)
    r = await c.post("/api/batches", files={"file": ("t.xlsx", b"not excel")})
    assert r.status_code == 400 and "xlsx" in r.json()["detail"]
    wb = Workbook()
    wb.active.append(["что-то", "другое"])
    buf = io.BytesIO()
    wb.save(buf)
    r = await c.post("/api/batches", files={"file": ("t.xlsx", buf.getvalue())})
    assert r.status_code == 400 and "Название" in r.json()["detail"]


async def test_batch_limit_100(c):
    rows = [(f"S{i}", f"Товар {i}", "", "") for i in range(101)]
    try:
        excel.parse(_xlsx(rows))
    except ValueError as e:
        assert "до 100" in str(e)
    else:
        raise AssertionError


async def test_admin_only_for_admins(c):
    await login(c)
    assert (await c.get("/api/admin/stats")).status_code == 403


async def test_admin_stats_margin_and_credits(c):
    await login(c)
    await c.post("/api/generate", json={"title": "Плед вязаный", "keywords": ["плед"]})
    async with client() as adm:
        await login(adm, "boss@cardgen.ru")
        st = (await adm.get("/api/admin/stats")).json()
        assert st["kpi"]["generations"] == 1 and st["kpi"]["llm_cost"] > 0
        pro = next(p for p in st["plans"] if p["code"] == "pro")
        assert pro["price_per_credit"] == 3.3 and 0 < pro["margin_pct"] < 100
        users = (await adm.get("/api/admin/users")).json()["items"]
        seller = next(u for u in users if u["email"] == "seller@example.ru")
        assert seller["balance"] == 4 and seller["generations"] == 1
        r = await adm.post(f"/api/admin/users/{seller['id']}/credits", json={"amount": 10, "note": "Компенсация"})
        assert r.json()["balance"] == 14
        r = await adm.post(f"/api/admin/users/{seller['id']}/credits", json={"amount": -100})
        assert r.status_code == 400
        await adm.post(f"/api/admin/users/{seller['id']}/block", json={"blocked": True})
    assert (await c.get("/api/me")).status_code == 401
    assert len((await c.get("/api/demo/inbox", params={"email": "seller@example.ru"})).json()) == 1


async def test_seed_is_consistent():
    from sqlalchemy import func, select

    from app.db import sessionmaker
    from app.models import CreditEntry, Generation, User
    from app.seed import seed

    await seed()
    async with sessionmaker()() as s:
        assert await s.scalar(select(func.count()).select_from(User)) > 30
        assert await s.scalar(select(func.count()).select_from(Generation)) > 100
        balances = (await s.execute(select(CreditEntry.user_id, func.sum(CreditEntry.amount)).group_by(CreditEntry.user_id))).all()
        assert all(b >= 0 for _, b in balances)


def test_exports_never_contain_formulas():
    """Название «=HYPERLINK(…)» из чужого файла должно остаться текстом, а не стать формулой у открывшего выгрузку."""
    evil = '=HYPERLINK("http://evil.example","Нажми")'
    data = excel.batch_result([{"sku": "=1+1", "title": evil, "keywords": []}],
                              {0: {"status": "ok", "result": "=SUM(A1:A9)", "seo": {"score": 90, "length": 11,
                                                                                    "keywords": [], "issues": []},
                                   "error": "", "marketplace": "wb"}})
    ws = load_workbook(io.BytesIO(data)).active
    cells = [c for c in ws[2] if isinstance(c.value, str) and c.value.startswith("=")]
    assert len(cells) == 3 and all(c.data_type == "s" for c in cells)
    assert ws["B2"].value == evil


async def test_stale_running_batch_is_refunded(c):
    """Воркер упал посреди пакета: после восстановления необработанные строки возвращаются на баланс."""
    from datetime import timedelta

    from app.db import sessionmaker
    from app.models import Batch
    from app.services import batch as batch_svc
    from app.services.ledger import balance

    user = await login(c)
    async with sessionmaker()() as s:
        b = await batch_svc.create(s, user["id"], "lost.xlsx", [{"title": f"Товар {i}"} for i in range(4)], "wb", "selling")
        b.status, b.started_at, b.done = "running", batch_svc.now() - timedelta(hours=2), 1
        batch_svc.ledger.settle(s, user["id"], 1, f"batch:{b.id}", success=True)  # одна строка успела обработаться
        await s.commit()
        bid = b.id
        assert await balance(s, user["id"]) == 1
    assert await batch_svc.recover_stale(35) == 1
    async with sessionmaker()() as s:
        assert await balance(s, user["id"]) == 4  # 5 − 1 обработанная строка
        assert (await s.get(Batch, bid)).status == "failed"
    assert await batch_svc.recover_stale(35) == 0  # повторный запуск ничего не делает
