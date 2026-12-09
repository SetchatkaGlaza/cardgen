"""Демо-двойник OpenAI-совместимого API: /v1/chat/completions (обычный и stream) и /v1/models.

Формат ответа повторяет OpenAI, включая usage в последнем чанке. Если в тексте товара встречается
слово «сбой-нейросети», двойник отвечает 503 — так в демо и тестах проверяется возврат кредита.
"""

import asyncio
import json
import random
import re
import time
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from .writer import shorten, write_description

router = APIRouter(prefix="/v1", tags=["демо: нейросеть"])
MODEL = "cardgen-demo-writer"


def _tokens(text: str) -> int:
    return max(1, round(len(text) / 3.5))


def _answer(messages: list[dict]) -> str:
    user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
    raw = user.split("\n", 1)[1] if user.startswith("Товар:") else user
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = {"название": raw[:80]}
    if "сбой-нейросети" in raw.lower():
        raise HTTPException(503, "upstream overloaded (демо-сбой)")
    if data.get("задача") == "сократить":
        return shorten(data.get("текст", ""), data.get("ключевые_слова") or [], int(data.get("лимит", 1000)))
    return write_description(data, random.Random())


def _chunks(text: str):
    # по 1–3 слова, как отдают настоящие модели
    words = re.findall(r"\S+\s*", text)
    i = 0
    while i < len(words):
        n = random.randint(1, 3)
        yield "".join(words[i:i + n])
        i += n


@router.get("/models")
async def models():
    return {"object": "list", "data": [{"id": MODEL, "object": "model", "owned_by": "cardgen-demo"}]}


@router.post("/chat/completions")
async def chat(request: Request):
    body = await request.json()
    messages = body.get("messages") or []
    try:
        text = _answer(messages)
    except HTTPException as e:
        return JSONResponse({"error": {"message": e.detail, "type": "server_error"}}, status_code=e.status_code)
    cid = f"chatcmpl-{uuid.uuid4().hex[:24]}"
    created = int(time.time())
    usage = {"prompt_tokens": sum(_tokens(m.get("content", "")) for m in messages), "completion_tokens": _tokens(text)}
    usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
    fast = request.headers.get("x-twin-fast") == "1" or request.app.state.settings.inline_jobs

    if not body.get("stream"):
        return {"id": cid, "object": "chat.completion", "created": created, "model": MODEL,
                "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
                "usage": usage}

    async def gen():
        base = {"id": cid, "object": "chat.completion.chunk", "created": created, "model": MODEL}
        yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {"role": "assistant"}}]}) + "\n\n"
        if not fast:
            await asyncio.sleep(0.35)  # «время до первого токена»
        for part in _chunks(text):
            yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {"content": part}}]},
                                        ensure_ascii=False) + "\n\n"
            if not fast:
                await asyncio.sleep(random.uniform(0.012, 0.03))
        yield "data: " + json.dumps({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}) + "\n\n"
        yield "data: " + json.dumps({**base, "choices": [], "usage": usage}) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
