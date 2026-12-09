"""Тарифы и справочники. Один кредит — одна генерация описания (в том числе строка пакета)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Plan:
    code: str
    title: str
    price_kop: int
    credits: int
    features: tuple[str, ...]
    badge: str = ""

    @property
    def price_rub(self) -> int:
        return self.price_kop // 100

    @property
    def credit_price_rub(self) -> float:
        return self.price_kop / 100 / self.credits if self.credits else 0.0


PLANS: dict[str, Plan] = {
    "free": Plan("free", "Free", 0, 5, ("5 генераций при регистрации", "SEO-проверка и стоп-слова", "Без карты и подписки")),
    "start": Plan("start", "Старт", 29900, 50, ("50 генераций", "SEO-проверка и стоп-слова", "История и экспорт в Excel",
                                                "Пакетная обработка до 100 товаров")),
    "pro": Plan("pro", "Про", 99000, 300, ("300 генераций", "Всё из «Старт»", "Цена генерации 3,30 ₽ вместо 5,98 ₽"), badge="Выгодно"),
}
PAID_PLANS = ("start", "pro")

MARKETPLACES = {
    "wb": {"title": "Wildberries", "short": "WB", "max_len": 5000, "rec_min": 800, "rec_max": 2000},
    "ozon": {"title": "Ozon", "short": "Ozon", "max_len": 6000, "rec_min": 800, "rec_max": 3000},
    "ym": {"title": "Яндекс Маркет", "short": "ЯМ", "max_len": 6000, "rec_min": 600, "rec_max": 3000},
}

TONES = {
    "selling": "Продающий",
    "neutral": "Нейтральный",
    "premium": "Премиальный",
    "friendly": "Дружелюбный",
}

SHORT_LIMIT = 1000
