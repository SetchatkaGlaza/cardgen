"""Единая точка создания HTTP-клиентов.

В тестах сюда подставляется ASGI-транспорт, и обращения API к самому себе (двойник нейросети,
эмулятор кассы, вебхуки эмулятора) идут в приложение без сети.
"""

import httpx

TRANSPORT: httpx.AsyncBaseTransport | None = None


def client(**kw) -> httpx.AsyncClient:
    if TRANSPORT is not None:
        kw["transport"] = TRANSPORT
    return httpx.AsyncClient(**kw)
