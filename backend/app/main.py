import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import create_all
from .routers import admin, auth, batches, billing, demo, generations
from .twin import llm_twin, telegram_emu, yookassa_emu

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    st = get_settings()
    await create_all()
    if st.inline_jobs:  # пакеты выполнялись в этом процессе — после перезапуска их уже никто не доделает
        from .services.batch import recover_stale
        await recover_stale(0)
    if st.demo_seed:
        from .seed import seed

        await seed()
    yield


app = FastAPI(title="CardGen AI API", version="1.0.0", lifespan=lifespan,
              description="Генерация описаний карточек для Wildberries, Ozon и Яндекс Маркета: кабинет, тарифы, ЮKassa.")
app.state.settings = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[get_settings().public_url], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(x) for x in first.get("loc", [])[1:])
    names = {"title": "Название", "email": "E-mail", "code": "Код", "features": "Характеристики", "keywords": "Ключевые слова"}
    return JSONResponse({"detail": f"Проверьте поле «{names.get(field, field)}»", "errors": exc.errors()[:3]},
                        status_code=422)


@app.get("/api/health")
async def health():
    st = get_settings()
    return {"ok": True, "llm": "demo" if st.llm_is_demo else "live",
            "yookassa": "emulator" if not st.yookassa_shop_id else "live"}


for r in (auth.router, generations.router, batches.router, billing.router, admin.router, demo.router):
    app.include_router(r)


# Двойники внешних сервисов отвечают, только пока соответствующий сервис не подключён по-настоящему.
# Важно для безопасности: эмулятор Telegram подписывает вход токеном бота — с боевым токеном он позволил бы
# войти под любым аккаунтом, поэтому при заданном TELEGRAM_BOT_TOKEN он отдаёт 404.
def _only_while(is_demo):
    async def guard():
        if not is_demo(get_settings()):
            raise HTTPException(404, "Not Found")
    return Depends(guard)


app.include_router(llm_twin.router, dependencies=[_only_while(lambda st: st.llm_is_demo)])
app.include_router(yookassa_emu.router, dependencies=[_only_while(lambda st: not st.yookassa_shop_id)])
app.include_router(telegram_emu.router, dependencies=[_only_while(lambda st: not st.telegram_bot_token)])
