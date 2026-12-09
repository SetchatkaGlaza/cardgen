"""SEO-проверка описания: длина, вхождение ключевых слов, запрещённые слова и контакты.

Возвращает оценку 0–100, список замечаний и позиции фрагментов для подсветки в тексте.
Списки стоп-слов — по требованиям маркетплейсов к описаниям: без оценочных «лучший», акций,
контактов, ссылок и упоминаний других площадок.
"""

import re

from ..plans import MARKETPLACES

FORBIDDEN_COMMON = [
    "лучший", "самый лучший", "лучшая цена", "дешевле", "самый дешёвый", "скидка", "распродажа", "акция",
    "хит продаж", "№1", "номер один", "оригинал", "реплика", "копия бренда", "гарантия качества",
    "бесплатная доставка", "лечит", "излечивает", "вылечит", "звоните", "пишите в",
]
MARKETPLACE_NAMES = {
    "wb": ["ozon", "озон", "яндекс маркет", "яндекс.маркет", "aliexpress", "алиэкспресс", "авито", "мегамаркет"],
    "ozon": ["wildberries", "вайлдберриз", "валберис", "яндекс маркет", "яндекс.маркет", "aliexpress", "авито", "мегамаркет"],
    "ym": ["wildberries", "вайлдберриз", "валберис", "ozon", "озон", "aliexpress", "авито", "мегамаркет"],
}
CONTACT_PATTERNS = [
    (re.compile(r"(?:\+7|8)[\s\-(]*\d{3}[\s\-)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}"), "телефон"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "e-mail"),
    (re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:ru|com|рф|net|org)\b", re.I), "ссылка"),
    (re.compile(r"\b(?:whatsapp|ватсап|telegram|телеграм|instagram|инстаграм|vk\.com)\b", re.I), "мессенджер"),
]
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
CAPS = re.compile(r"\b[А-ЯЁA-Z]{5,}\b")


PREPOSITIONS = {"на", "в", "во", "с", "со", "для", "и", "к", "ко", "по", "от", "из", "под", "над", "о", "об", "у", "за", "при"}


def zn(n: int) -> str:
    m10, m100 = n % 10, n % 100
    word = "знак" if m10 == 1 and m100 != 11 else "знака" if 2 <= m10 <= 4 and not 12 <= m100 <= 14 else "знаков"
    return f"{n} {word}"


def _stem(word: str) -> str:
    w = word.lower().replace("ё", "е")
    if len(w) <= 4:
        return re.escape(w)
    return re.escape(w[: max(4, len(w) - 2)])


def keyword_pattern(kw: str) -> re.Pattern:
    words = re.findall(r"[\wё-]+", kw.lower())
    words = [w for w in words if w not in PREPOSITIONS] or words  # «плед на диван» находит и «плед для дивана»
    if not words:
        return re.compile(r"(?!x)x")
    # слова фразы в том же порядке, допускается одно слово между ними и любые окончания
    body = r"[\wё-]*(?:\s+[\wё-]+)?\s+".join(_stem(w) for w in words)
    return re.compile(r"(?<![\wё])" + body + r"[\wё-]*", re.I)


def _find_words(text: str, words: list[str], reason: str, kind: str) -> list[dict]:
    out = []
    low = text.lower().replace("ё", "е")
    for w in words:
        wl = w.lower().replace("ё", "е")
        for m in re.finditer(r"(?<![\wё])" + re.escape(wl) + r"[\wё]*", low):
            out.append({"start": m.start(), "end": m.end(), "text": text[m.start():m.end()], "reason": reason, "kind": kind})
    return out


def check(text: str, keywords: list[str], marketplace: str) -> dict:
    mp = MARKETPLACES.get(marketplace, MARKETPLACES["wb"])
    n = len(text)
    issues: list[dict] = []
    marks: list[dict] = []
    score = 100

    if n > mp["max_len"]:
        status = "over"
        score -= 40
        issues.append({"level": "error", "text": f"Длиннее лимита {mp['title']}: {n} из {zn(mp['max_len'])}"})
    elif n < mp["rec_min"]:
        status = "short"
        score -= 15
        issues.append({"level": "warn", "text": f"Коротко: {zn(n)}, рекомендуется от {mp['rec_min']}"})
    elif n > mp["rec_max"]:
        status = "long"
        score -= 5
        issues.append({"level": "info", "text": f"Длинновато: {zn(n)}, обычно читают {mp['rec_min']}–{mp['rec_max']}"})
    else:
        status = "ok"

    kw_out = []
    for kw in [k.strip() for k in keywords if k.strip()]:
        found = list(keyword_pattern(kw).finditer(text))
        kw_out.append({"keyword": kw, "count": len(found)})
        for m in found:
            marks.append({"start": m.start(), "end": m.end(), "text": m.group(0), "reason": f"ключ «{kw}»", "kind": "keyword"})
        if not found:
            score -= 8
            issues.append({"level": "warn", "text": f"Нет ключевого слова «{kw}»"})
        elif len(found) > 4:
            score -= 4
            issues.append({"level": "info", "text": f"«{kw}» встречается {len(found)} раз — похоже на переспам"})

    bad = _find_words(text, FORBIDDEN_COMMON, "запрещено правилами площадки", "forbidden")
    bad += _find_words(text, MARKETPLACE_NAMES.get(marketplace, []), "упоминание другой площадки", "forbidden")
    for rx, label in CONTACT_PATTERNS:
        for m in rx.finditer(text):
            bad.append({"start": m.start(), "end": m.end(), "text": m.group(0), "reason": f"контакты: {label}", "kind": "forbidden"})
    for m in CAPS.finditer(text):
        if not re.fullmatch(r"[A-Z]{2,6}", m.group(0)):  # аббревиатуры латиницей (USB, LED, HDMI) допустимы
            bad.append({"start": m.start(), "end": m.end(), "text": m.group(0), "reason": "капслок", "kind": "style"})
    emojis = EMOJI.findall(text)
    if emojis:
        score -= 5
        issues.append({"level": "warn", "text": f"Эмодзи в описании: {len(emojis)} — многие площадки их вырезают"})
    if "!!" in text:
        score -= 3
        issues.append({"level": "info", "text": "Несколько восклицательных знаков подряд"})

    seen = set()
    for b in sorted(bad, key=lambda x: x["start"]):
        key = (b["start"], b["end"])
        if key in seen:
            continue
        seen.add(key)
        marks.append(b)
        if b["kind"] == "forbidden":
            score -= 25 if b["reason"].startswith("контакты") else 10
            issues.append({"level": "error", "text": f"«{b['text']}» — {b['reason']}"})
        else:
            score -= 3
            issues.append({"level": "info", "text": f"«{b['text']}» — {b['reason']}"})

    if not issues:
        issues.append({"level": "ok", "text": "Замечаний нет"})
    marks.sort(key=lambda x: (x["start"], -x["end"]))
    return {
        "length": n, "max_len": mp["max_len"], "rec_min": mp["rec_min"], "rec_max": mp["rec_max"], "length_status": status,
        "keywords": kw_out, "issues": issues, "marks": marks, "score": max(0, min(100, score)),
    }
