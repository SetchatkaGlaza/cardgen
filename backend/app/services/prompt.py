"""Промпты для нейросети. Правила маркетплейсов и тон — в системном сообщении, данные товара — JSON."""

import json

from ..plans import MARKETPLACES, SHORT_LIMIT, TONES
from .seo import FORBIDDEN_COMMON

TONE_HINTS = {
    "selling": "продающий: выгоды для покупателя, живые формулировки, без восклицательных знаков подряд",
    "neutral": "нейтральный и информативный: факты, характеристики, сценарии использования",
    "premium": "премиальный: сдержанно, акцент на материалах, качестве исполнения и деталях",
    "friendly": "дружелюбный: просто и тепло, как совет подруги или друга, без фамильярности",
}

SYSTEM = """Ты копирайтер карточек товаров для маркетплейса {mp}. Напиши описание товара на русском языке.

Требования:
- Длина {rec_min}–{rec_max} знаков, не больше {max_len}.
- Тон: {tone}.
- Структура: вводный абзац о главной выгоде; 3–5 коротких абзацев или пунктов о свойствах и сценариях; абзац об уходе, комплектации или размерах, если это есть в характеристиках.
- Естественно используй каждое ключевое слово хотя бы один раз, без переспама.
- Используй только факты из характеристик. Не выдумывай материалы, размеры, сертификаты и гарантии.
- Запрещено: контакты, ссылки, упоминание других магазинов и маркетплейсов, слова {forbidden}, призывы купить у продавца, сравнение с конкурентами, эмодзи, текст капслоком.
- Без заголовка «Описание» и без markdown-разметки: только обычный текст с абзацами; пункты списка начинай с «— ».
Ответь только текстом описания."""


def generation_messages(*, title: str, features: str, keywords: list[str], marketplace: str, tone: str) -> list[dict]:
    mp = MARKETPLACES.get(marketplace, MARKETPLACES["wb"])
    system = SYSTEM.format(mp=mp["title"], rec_min=mp["rec_min"], rec_max=mp["rec_max"], max_len=mp["max_len"],
                           tone=TONE_HINTS.get(tone, TONE_HINTS["selling"]),
                           forbidden=", ".join(f"«{w}»" for w in FORBIDDEN_COMMON[:8]))
    product = {"название": title, "характеристики": features, "ключевые_слова": keywords,
               "маркетплейс": mp["title"], "тон": TONES.get(tone, tone)}
    return [{"role": "system", "content": system},
            {"role": "user", "content": "Товар:\n" + json.dumps(product, ensure_ascii=False, indent=2)}]


def shorten_messages(*, text: str, keywords: list[str], marketplace: str, limit: int = SHORT_LIMIT) -> list[dict]:
    mp = MARKETPLACES.get(marketplace, MARKETPLACES["wb"])
    system = (f"Ты редактор карточек товаров для {mp['title']}. Сократи описание до {limit} знаков с пробелами. "
              "Сохрани главные выгоды, факты и все ключевые слова, убери повторы. Ответь только новым текстом.")
    user = json.dumps({"задача": "сократить", "лимит": limit, "ключевые_слова": keywords, "текст": text},
                      ensure_ascii=False, indent=2)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
