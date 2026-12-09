"""Excel: шаблон для пакетной загрузки, разбор входного файла, файлы результатов и экспорт истории."""

import io
import re
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from ..plans import MARKETPLACES, TONES

MAX_ROWS = 100
HEADER_FILL = PatternFill("solid", fgColor="6D4AFF")
HEADER_FONT = Font(bold=True, color="FFFFFF")
COLS = {
    "title": ("название", "наименование", "товар", "title", "name"),
    "features": ("характеристики", "свойства", "описание товара", "features", "specs"),
    "keywords": ("ключевые слова", "ключи", "keywords", "запросы"),
    "marketplace": ("маркетплейс", "площадка", "marketplace"),
    "sku": ("артикул", "sku", "код"),
}
MP_ALIASES = {"wb": "wb", "wildberries": "wb", "вб": "wb", "ozon": "ozon", "озон": "ozon", "ym": "ym",
              "яндекс маркет": "ym", "ям": "ym", "маркет": "ym"}

EXAMPLES = [
    ("WB-1001", "Платье миди из льна с поясом", "Материал: 100% лён\nЦвет: молочный\nПосадка: свободная\nДлина: 115 см\nУход: стирка при 30 градусах",
     "платье льняное, платье миди, летнее платье"),
    ("WB-1002", "Плед вязаный крупной вязки 150x200", "Материал: акрил 70%, шерсть 30%\nРазмер: 150x200 см\nЦвет: графит\nВес: 1,4 кг",
     "плед вязаный, плед на диван, теплый плед"),
    ("OZ-2001", "Сковорода с антипригарным покрытием 28 см", "Диаметр: 28 см\nМатериал: литой алюминий\nПокрытие: гранитное, 4 слоя\nПодходит для индукционных плит",
     "сковорода 28 см, сковорода антипригарная, сковорода для индукции"),
]


def _append_text(ws, row: list) -> None:
    """Строка в лист без исполнения формул. openpyxl записывает строку с «=» в начале как формулу, поэтому
    название товара «=HYPERLINK(…)» из чужого файла стало бы активной ссылкой у того, кто откроет выгрузку."""
    ws.append(row)
    for c in ws[ws.max_row]:
        if isinstance(c.value, str) and c.value.startswith("="):
            c.data_type = "s"


def _style_header(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, 1):
        c = ws.cell(row=1, column=i)
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"


def template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Товары"
    ws.append(["Артикул", "Название", "Характеристики", "Ключевые слова", "Маркетплейс"])
    for sku, t, f, k in EXAMPLES:
        ws.append([sku, t, f, k, "Ozon" if sku.startswith("OZ") else "Wildberries"])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    _style_header(ws, [12, 40, 50, 40, 16])
    info = wb.create_sheet("Как заполнить")
    for line in [
        "Одна строка — один товар, до 100 строк в файле.",
        "Название — обязательно. Характеристики — по одной на строку в формате «Свойство: значение».",
        "Ключевые слова — через запятую. Маркетплейс — Wildberries, Ozon или Яндекс Маркет (по умолчанию из настроек пакета).",
        "Одна строка расходует один кредит. Если по строке произошла ошибка, кредит возвращается.",
    ]:
        info.append([line])
    info.column_dimensions["A"].width = 120
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse(data: bytes) -> list[dict]:
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise ValueError("Не удалось открыть файл. Нужен Excel в формате .xlsx")
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("Файл пустой")
    header = [str(c or "").strip().lower() for c in rows[0]]
    idx = {}
    for key, names in COLS.items():
        for i, h in enumerate(header):
            if h in names:
                idx[key] = i
                break
    if "title" not in idx:
        raise ValueError("Не найдена колонка «Название». Скачайте шаблон и заполните его")
    out = []
    for r in rows[1:]:
        def get(k):
            i = idx.get(k)
            return str(r[i]).strip() if i is not None and i < len(r) and r[i] is not None else ""
        title = get("title")
        if not title:
            continue
        mp = MP_ALIASES.get(get("marketplace").lower(), "")
        kws = [k.strip() for k in re.split(r"[,;\n]", get("keywords")) if k.strip()][:10]
        out.append({"sku": get("sku")[:60], "title": title[:300], "features": get("features")[:3000], "keywords": kws,
                    "marketplace": mp})
    if not out:
        raise ValueError("В файле нет строк с названием товара")
    if len(out) > MAX_ROWS:
        raise ValueError(f"В файле {len(out)} товаров, за один раз можно до {MAX_ROWS}")
    return out


def batch_result(rows: list[dict], gens: dict[int, dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Описания"
    ws.append(["Артикул", "Название", "Маркетплейс", "Описание", "Знаков", "SEO, баллы", "Ключевые слова: вхождения",
               "Замечания", "Статус"])
    for i, r in enumerate(rows):
        g = gens.get(i) or {}
        seo = g.get("seo") or {}
        kws = ", ".join(f"{k['keyword']} — {k['count']}" for k in seo.get("keywords", []))
        issues = "; ".join(x["text"] for x in seo.get("issues", []) if x["level"] != "ok")
        ok = g.get("status") == "ok"
        _append_text(ws, [r.get("sku", ""), r["title"], MARKETPLACES.get(g.get("marketplace", "wb"), {}).get("title", ""),
                   g.get("result", "") if ok else "", seo.get("length", "") if ok else "", seo.get("score", "") if ok else "",
                   kws, issues if ok else g.get("error", "Не обработано"), "Готово" if ok else "Ошибка, кредит возвращён"])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
        if row[8].value != "Готово":
            row[8].font = Font(color="C0392B")
    _style_header(ws, [12, 34, 14, 90, 9, 10, 32, 40, 16])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def history(gens: list[dict], tz) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "История"
    ws.append(["Дата", "Тип", "Маркетплейс", "Тон", "Название", "Ключевые слова", "Описание", "Знаков", "SEO, баллы", "Статус"])
    kinds = {"generate": "Генерация", "regenerate": "Перегенерация", "shorten": "Сокращение", "batch": "Пакет"}
    for g in gens:
        dt = datetime.fromisoformat(g["created_at"]).astimezone(tz).strftime("%d.%m.%Y %H:%M") if g["created_at"] else ""
        _append_text(ws, [dt, kinds.get(g["kind"], g["kind"]), MARKETPLACES.get(g["marketplace"], {}).get("title", ""),
                   TONES.get(g["tone"], g["tone"]), g["title"], ", ".join(g["keywords"] or []), g["result"],
                   (g["seo"] or {}).get("length", ""), (g["seo"] or {}).get("score", ""),
                   "Готово" if g["status"] == "ok" else g["error"] or g["status"]])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    _style_header(ws, [16, 14, 14, 13, 34, 30, 90, 9, 10, 16])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
