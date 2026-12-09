"""Генерация описания: блокировка кредита → потоковый ответ нейросети → SEO-проверка → списание или возврат."""

import asyncio
import json
from collections.abc import AsyncIterator

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import sessionmaker
from ..models import Generation
from ..plans import SHORT_LIMIT
from . import ledger, llm, prompt, seo

MAX_SHORTEN_PER_GEN = 2


def gen_dict(g: Generation) -> dict:
    return {
        "id": g.id, "kind": g.kind, "parent_id": g.parent_id, "batch_id": g.batch_id, "marketplace": g.marketplace,
        "tone": g.tone, "title": g.title, "features": g.features, "keywords": g.keywords, "result": g.result,
        "seo": g.seo, "status": g.status, "error": g.error, "credits": g.credits, "latency_ms": g.latency_ms,
        "created_at": g.created_at.isoformat() if g.created_at else None,
    }


def sse(obj: dict) -> str:
    return "data: " + json.dumps(obj, ensure_ascii=False) + "\n\n"


async def prepare(s: AsyncSession, user_id: int, *, kind: str, title: str, features: str, keywords: list[str],
                  marketplace: str, tone: str, parent: Generation | None = None) -> tuple[Generation, list[dict]]:
    """Создать запись и заблокировать кредит. Сокращение текста — бесплатно, до двух раз на описание."""
    credits = 0 if kind == "shorten" else 1
    if kind == "shorten":
        used = await s.scalar(select(func.count()).select_from(Generation).where(
            Generation.parent_id == parent.id, Generation.kind == "shorten", Generation.status == "ok"))
        if used >= MAX_SHORTEN_PER_GEN:
            credits = 1  # дальше — как обычная генерация
    g = Generation(user_id=user_id, kind=kind, title=title[:300], features=features, keywords=keywords,
                   marketplace=marketplace, tone=tone, parent_id=parent.id if parent else None, credits=credits)
    s.add(g)
    await s.flush()
    if credits:
        await ledger.hold(s, user_id, credits, f"generation:{g.id}", title[:100])
    await s.commit()
    if kind == "shorten":
        msgs = prompt.shorten_messages(text=parent.result, keywords=keywords, marketplace=marketplace, limit=SHORT_LIMIT)
    else:
        msgs = prompt.generation_messages(title=title, features=features, keywords=keywords, marketplace=marketplace, tone=tone)
    return g, msgs


async def finish(s: AsyncSession, g: Generation, usage: llm.Usage | None, error: str | None) -> Generation:
    g = await s.get(Generation, g.id)
    if g.status != "running":
        return g
    if error is None and usage is not None:
        text = llm.clean_text(usage.text)
        if g.kind == "shorten" and len(text) > SHORT_LIMIT:
            text = text[: SHORT_LIMIT - 1].rsplit(" ", 1)[0] + "…"
        g.result, g.status = text, "ok"
        g.seo = seo.check(text, g.keywords, g.marketplace)
        g.model, g.tokens_in, g.tokens_out = usage.model[:64], usage.tokens_in, usage.tokens_out
        g.cost_rub, g.latency_ms = usage.cost_rub, usage.latency_ms
    else:
        g.status, g.error = "error", (error or "Прервано")[:300]
        if usage is not None:  # токены могли быть потрачены до сбоя — учитываем в себестоимости
            g.tokens_in, g.tokens_out, g.cost_rub = usage.tokens_in, usage.tokens_out, usage.cost_rub
    if g.credits:
        ledger.settle(s, g.user_id, g.credits, f"generation:{g.id}", success=g.status == "ok", note=g.title[:100])
    await s.commit()
    return g


async def stream(user_id: int, g: Generation, msgs: list[dict]) -> AsyncIterator[str]:
    """SSE-поток для браузера: start → delta… → done | error. Если браузер ушёл посреди ответа, кредит возвращается."""
    usage = llm.Usage()
    settled = False
    async with sessionmaker()() as s:
        try:
            yield sse({"type": "start", "generation_id": g.id, "credits": g.credits,
                       "balance": await ledger.balance(s, user_id)})
            async for delta in llm.stream_chat(msgs, usage):
                yield sse({"type": "delta", "text": delta})
            g2 = await finish(s, g, usage, None)
            settled = True
            yield sse({"type": "done", "generation": gen_dict(g2), "balance": await ledger.balance(s, user_id)})
        except llm.LLMError as e:
            await finish(s, g, usage, str(e))
            settled = True
            yield sse({"type": "error", "message": "Нейросеть не ответила, кредит возвращён. Попробуйте ещё раз.",
                       "detail": str(e)[:200], "balance": await ledger.balance(s, user_id)})
        finally:
            if not settled:
                async with sessionmaker()() as s2:
                    await asyncio.shield(finish(s2, g, None, "Соединение с браузером прервано"))
