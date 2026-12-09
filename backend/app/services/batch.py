"""Пакетная обработка Excel: фоновая задача arq (или в процессе API, если INLINE_JOBS=true).

При запуске пакета блокируется столько кредитов, сколько строк. По каждой строке блокировка
закрывается: успех — списание, ошибка — возврат. Прогресс пишется в таблицу batches после каждой
строки, браузер опрашивает его раз в секунду.
"""

import secrets

import asyncio
import logging
import os

from sqlalchemy import update

from ..config import get_settings
from ..db import now, sessionmaker
from ..models import Batch, Generation
from . import excel, ledger, llm, prompt, seo

log = logging.getLogger("cardgen.batch")


async def process_row(batch_id: int, user_id: int, i: int, row: dict, mp: str, tone: str, sem: asyncio.Semaphore) -> dict:
    async with sem:
        async with sessionmaker()() as s:
            g = Generation(user_id=user_id, batch_id=batch_id, kind="batch", marketplace=row.get("marketplace") or mp,
                           tone=tone, title=row["title"], features=row["features"], keywords=row["keywords"], credits=1)
            s.add(g)
            await s.commit()
            usage = None
            try:
                msgs = prompt.generation_messages(title=g.title, features=g.features, keywords=g.keywords,
                                                  marketplace=g.marketplace, tone=tone)
                usage = await llm.complete(msgs)
                text = llm.clean_text(usage.text)
                g.result, g.status, g.seo = text, "ok", seo.check(text, g.keywords, g.marketplace)
                g.model, g.tokens_in, g.tokens_out = usage.model[:64], usage.tokens_in, usage.tokens_out
                g.cost_rub, g.latency_ms = usage.cost_rub, usage.latency_ms
            except llm.LLMError as e:
                g.status, g.error = "error", str(e)[:300]
            except Exception as e:  # строка не должна ронять весь пакет
                log.exception("batch %s row %s", batch_id, i)
                g.status, g.error = "error", f"Внутренняя ошибка: {e.__class__.__name__}"
            ledger.settle(s, user_id, 1, f"batch:{batch_id}", success=g.status == "ok", note=f"строка {i + 1}")
            col = Batch.done if g.status == "ok" else Batch.failed
            await s.execute(update(Batch).where(Batch.id == batch_id).values({col: col + 1}))
            await s.commit()
            return {"status": g.status, "result": g.result, "seo": g.seo, "error": g.error, "marketplace": g.marketplace}


async def run_batch(ctx: dict | None, batch_id: int) -> str:
    st = get_settings()
    async with sessionmaker()() as s:
        b = await s.get(Batch, batch_id)
        if not b or b.status not in ("queued",):
            return "skip"
        b.status, b.started_at = "running", now()
        await s.commit()
        rows, user_id, mp, tone = b.rows, b.user_id, b.marketplace, b.tone
    sem = asyncio.Semaphore(max(1, st.batch_concurrency))
    try:
        results = await asyncio.gather(*(process_row(batch_id, user_id, i, r, mp, tone, sem) for i, r in enumerate(rows)))
        data = excel.batch_result(rows, dict(enumerate(results)))
        path = os.path.join(st.data_dir, "batches", f"batch-{batch_id}.xlsx")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        async with sessionmaker()() as s:
            b = await s.get(Batch, batch_id)
            b.status, b.result_file, b.finished_at = "done", path, now()
            await s.commit()
        return "done"
    except Exception as e:
        log.exception("batch %s failed", batch_id)
        async with sessionmaker()() as s:
            b = await s.get(Batch, batch_id)
            # строки, до которых не дошли, возвращаем
            left = b.total - b.done - b.failed
            if left > 0:
                ledger.settle(s, user_id, left, f"batch:{batch_id}", success=False, note="пакет прерван")
            b.status, b.error, b.finished_at = "failed", str(e)[:300], now()
            await s.commit()
        return "failed"


async def recover_stale(older_than_min: int) -> int:
    """Закрыть пакеты, которые остались «в работе» после падения воркера или API: необработанные строки — возврат.

    Строки, которые успели обработаться, уже закрыли свои удержания сами. Возвращает число закрытых пакетов.
    """
    from datetime import timedelta

    from sqlalchemy import select

    border = now() - timedelta(minutes=older_than_min)
    closed = 0
    async with sessionmaker()() as s:
        stale = (await s.scalars(select(Batch).where(Batch.status == "running", Batch.started_at <= border)
                                 .with_for_update(skip_locked=True))).all()
        for b in stale:
            left = b.total - b.done - b.failed
            if left > 0:
                ledger.settle(s, b.user_id, left, f"batch:{b.id}", success=False, note="пакет прерван, кредиты возвращены")
            b.status, b.error, b.finished_at = "failed", "Обработка прервалась, необработанные строки не списаны", now()
            closed += 1
        await s.commit()
    if closed:
        log.warning("закрыто зависших пакетов: %s", closed)
    return closed


async def create(s, user_id: int, filename: str, rows: list[dict], marketplace: str, tone: str) -> Batch:
    b = Batch(user_id=user_id, filename=filename[:200], rows=rows, total=len(rows), marketplace=marketplace, tone=tone)
    s.add(b)
    await s.flush()
    await ledger.hold(s, user_id, len(rows), f"batch:{b.id}", f"Пакет «{filename[:60]}»")
    await s.commit()
    return b


_inline_tasks: set[asyncio.Task] = set()


async def enqueue(batch_id: int) -> None:
    st = get_settings()
    if st.inline_jobs:
        t = asyncio.create_task(run_batch(None, batch_id))
        _inline_tasks.add(t)
        t.add_done_callback(_inline_tasks.discard)
        return
    from arq import create_pool
    from arq.connections import RedisSettings

    pool = await create_pool(RedisSettings.from_dsn(st.redis_url))
    try:
        job = await pool.enqueue_job("run_batch", batch_id, _job_id=f"batch-{batch_id}-{secrets.token_hex(4)}")
        if job is None:  # arq вернул None — задача с таким id уже есть; не теряем пакет молча
            raise RuntimeError(f"batch {batch_id}: не удалось поставить задачу в очередь")
    finally:
        await pool.aclose()
