"""Настройки CardGen AI. Всё задаётся переменными окружения (см. .env.example в корне проекта)."""

from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- база и очередь ---
    database_url: str = "sqlite+aiosqlite:///./data/cardgen.db"
    redis_url: str = "redis://localhost:6379/0"
    # без Redis пакетная обработка выполняется прямо в процессе API (удобно для тестов и разработки)
    inline_jobs: bool = False

    # --- адреса ---
    public_url: str = "http://localhost:3000"  # как сервис открывается в браузере (фронтенд)
    api_internal_url: str = "http://localhost:8000"  # адрес API для самого себя: двойники, вебхуки в демо

    # --- безопасность ---
    jwt_secret: str = "change-me-please-at-least-32-characters-long"
    access_ttl_min: int = 15
    refresh_ttl_days: int = 30
    cookie_secure: bool = False
    admin_emails: str = "admin@cardgen.ru"  # через запятую: эти e-mail получают роль администратора

    # --- нейросеть (любой OpenAI-совместимый API: Polza AI, OpenAI, DeepSeek, OpenRouter, Ollama) ---
    llm_base_url: str = ""  # пусто — демо-двойник /v1 внутри API
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_price_in: float = 15.0  # ₽ за 1 млн входных токенов — для себестоимости и маржи в админке
    llm_price_out: float = 60.0  # ₽ за 1 млн выходных токенов
    llm_timeout: float = 60.0
    batch_concurrency: int = 4

    # --- ЮKassa ---
    yookassa_shop_id: str = ""  # пусто — эмулятор кассы /yookassa-emu
    yookassa_secret_key: str = ""
    yookassa_api_url: str = "https://api.yookassa.ru/v3"
    yookassa_fee_pct: float = 3.5  # комиссия кассы, % — для расчёта маржи в админке
    receipt_vat_code: int = 1  # 1 — без НДС (УСН); см. коды ставок в документации ЮKassa
    receipt_tax_system_code: int = 0  # 0 — не передавать; 2 — УСН доход и т.д.

    # --- вход ---
    telegram_bot_token: str = ""  # пусто — эмуляция Telegram Login Widget
    telegram_bot_username: str = "CardGenDemoBot"
    login_code_ttl_min: int = 10

    # --- почта ---
    smtp_host: str = ""  # пусто — письма складываются в демо-ящик (админка → Письма)
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = True
    mail_from: str = "CardGen AI <noreply@cardgen.ru>"

    # --- демо ---
    demo_mode: bool = True
    demo_seed: bool = True
    free_credits: int = 5

    timezone: str = "Europe/Moscow"
    data_dir: str = "./data"

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def admins(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def llm_url(self) -> str:
        return (self.llm_base_url or f"{self.api_internal_url}/v1").rstrip("/")

    @property
    def llm_is_demo(self) -> bool:
        return not self.llm_base_url

    @property
    def yookassa_url(self) -> str:
        return self.yookassa_api_url.rstrip("/") if self.yookassa_shop_id else f"{self.api_internal_url}/yookassa-emu/v3"

    @property
    def yookassa_auth(self) -> tuple[str, str]:
        if self.yookassa_shop_id:
            return self.yookassa_shop_id, self.yookassa_secret_key
        return "100500", "test_demo_secret"

    @property
    def tg_token(self) -> str:
        return self.telegram_bot_token or "123456:DEMO-telegram-login-token"


@lru_cache
def get_settings() -> Settings:
    return Settings()
