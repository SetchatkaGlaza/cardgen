"""Клиент OpenAI-совместимого API: потоковый ответ и обычный.

Подходит Polza AI, OpenAI, DeepSeek, OpenRouter, YandexGPT через шлюз, Ollama — меняются только
LLM_BASE_URL, LLM_API_KEY и LLM_MODEL. Без настроек запросы идут в демо-двойник /v1 этого же API.
"""

import json
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import httpx

from .. import http
from ..config import get_settings


class LLMError(Exception):
    pass


@dataclass
class Usage:
    tokens_in: int = 0
    tokens_out: int = 0
    model: str = ""
    latency_ms: int = 0
    text: str = ""
    finish_reason: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def cost_rub(self) -> float:
        st = get_settings()
        return round(self.tokens_in / 1e6 * st.llm_price_in + self.tokens_out / 1e6 * st.llm_price_out, 6)


def _estimate_tokens(text: str) -> int:
    # для русского текста у моделей семейства GPT-4o около 3,5 символа на токен
    return max(1, round(len(text) / 3.5))


def _headers() -> dict:
    st = get_settings()
    h = {"Content-Type": "application/json"}
    if st.llm_api_key or st.llm_is_demo:
        h["Authorization"] = f"Bearer {st.llm_api_key or 'demo'}"
    return h


def _body(messages: list[dict], stream: bool, max_tokens: int) -> dict:
    st = get_settings()
    b = {"model": st.llm_model, "messages": messages, "temperature": 0.7, "max_tokens": max_tokens, "stream": stream}
    if stream:
        b["stream_options"] = {"include_usage": True}
    return b


async def stream_chat(messages: list[dict], usage: Usage, max_tokens: int = 1600) -> AsyncIterator[str]:
    """Отдаёт текст кусками; по окончании usage заполнен (токены, модель, время)."""
    st = get_settings()
    t0 = time.monotonic()
    parts: list[str] = []
    try:
        async with http.client(timeout=httpx.Timeout(st.llm_timeout, connect=10)) as c:
            async with c.stream("POST", f"{st.llm_url}/chat/completions", headers=_headers(),
                                json=_body(messages, True, max_tokens)) as r:
                if r.status_code >= 400:
                    body = (await r.aread()).decode(errors="replace")[:300]
                    raise LLMError(f"Нейросеть вернула {r.status_code}: {body}")
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("model"):
                        usage.model = chunk["model"]
                    if chunk.get("usage"):
                        usage.tokens_in = chunk["usage"].get("prompt_tokens", 0) or 0
                        usage.tokens_out = chunk["usage"].get("completion_tokens", 0) or 0
                    for ch in chunk.get("choices") or []:
                        delta = (ch.get("delta") or {}).get("content")
                        if ch.get("finish_reason"):
                            usage.finish_reason = ch["finish_reason"]
                        if delta:
                            parts.append(delta)
                            yield delta
    except httpx.HTTPError as e:
        raise LLMError(f"Нейросеть недоступна: {e.__class__.__name__}") from e
    usage.text = "".join(parts)
    usage.latency_ms = int((time.monotonic() - t0) * 1000)
    usage.model = usage.model or st.llm_model
    if not usage.tokens_in:  # провайдер не прислал usage — оцениваем
        usage.tokens_in = sum(_estimate_tokens(m["content"]) for m in messages)
        usage.tokens_out = _estimate_tokens(usage.text)
    if not usage.text.strip():
        raise LLMError("Нейросеть вернула пустой ответ")


async def complete(messages: list[dict], max_tokens: int = 1600) -> Usage:
    usage = Usage()
    async for _ in stream_chat(messages, usage, max_tokens):
        pass
    return usage


def clean_text(text: str) -> str:
    """Убираем то, что модели любят добавлять: markdown, кавычки вокруг ответа, заголовок «Описание:»."""
    t = text.strip().strip("«»\"").strip()
    for prefix in ("Описание:", "Описание товара:"):
        if t.lower().startswith(prefix.lower()):
            t = t[len(prefix):].lstrip()
    t = t.replace("**", "").replace("__", "")
    lines = [ln[2:].strip() if ln.startswith("# ") else ln for ln in t.splitlines()]
    lines = ["— " + ln[2:] if ln.startswith(("- ", "* ", "• ")) else ln for ln in lines]
    return "\n".join(lines).strip()
