"""Демо-данные: 30 дней работы сервиса — пользователи, оплаты, генерации, пакеты.

Запускается при старте API, если база пустая и DEMO_SEED=true. Журнал кредитов заполняется теми же
типами строк, что и в реальной работе, поэтому балансы и отчёты в админке сходятся.
"""

import random
import uuid
from datetime import timedelta

from sqlalchemy import func, select

from .config import get_settings
from .db import now, sessionmaker
from .models import CreditEntry, Generation, OutboxEmail, Payment, User, WebhookEvent
from .plans import PLANS
from .services import seo
from .twin.writer import write_description

PRODUCTS = [
    ("Платье миди из льна с поясом", "Материал: 100% лён\nЦвет: молочный\nПосадка: свободная\nДлина: 115 см\nУход: стирка при 30 градусах",
     ["платье льняное", "платье миди", "летнее платье"], "wb"),
    ("Плед вязаный крупной вязки 150x200", "Материал: акрил 70%, шерсть 30%\nРазмер: 150x200 см\nЦвет: графит\nВес: 1,4 кг",
     ["плед вязаный", "плед на диван", "теплый плед"], "ozon"),
    ("Сковорода с антипригарным покрытием 28 см", "Диаметр: 28 см\nМатериал: литой алюминий\nПокрытие: гранитное, 4 слоя\nПодходит для индукционных плит",
     ["сковорода 28 см", "сковорода антипригарная", "сковорода для индукции"], "wb"),
    ("Худи оверсайз с начёсом унисекс", "Состав: хлопок 80%, полиэстер 20%\nПлотность: 320 г/м²\nЦвет: пыльная роза\nКапюшон с двойным слоем",
     ["худи оверсайз", "толстовка с капюшоном", "худи женское"], "wb"),
    ("Беспроводные наушники с шумоподавлением", "Время работы: до 30 часов с кейсом\nBluetooth 5.3\nАктивное шумоподавление\nВес: 48 г",
     ["беспроводные наушники", "наушники с шумоподавлением", "наушники bluetooth"], "ozon"),
    ("Коврик для йоги нескользящий 6 мм", "Материал: TPE\nРазмер: 183x61 см\nТолщина: 6 мм\nВ комплекте: ремешок для переноски",
     ["коврик для йоги", "коврик для фитнеса", "коврик спортивный"], "wb"),
    ("Сыворотка для лица с витамином C", "Объём: 30 мл\nАктивные компоненты: витамин C 10%, гиалуроновая кислота\nТип кожи: все типы",
     ["сыворотка для лица", "сыворотка с витамином с", "уход за кожей"], "ozon"),
    ("Конструктор деревянный «Город» 120 деталей", "Материал: бук\nКоличество деталей: 120\nВозраст: от 3 лет\nКраски на водной основе",
     ["деревянный конструктор", "развивающие игрушки", "конструктор для детей"], "wb"),
    ("Термокружка с крышкой 450 мл", "Объём: 450 мл\nМатериал: нержавеющая сталь\nДержит тепло: до 6 часов\nКрышка с клапаном",
     ["термокружка", "кружка с крышкой", "термокружка для кофе"], "ym"),
    ("Комплект постельного белья евро сатин", "Материал: сатин, 100% хлопок\nРазмер: евро\nВ наборе: пододеяльник, простыня, 4 наволочки\nЦвет: шалфей",
     ["постельное белье евро", "постельное белье сатин", "комплект постельного белья"], "wb"),
    ("Рюкзак городской с отделением для ноутбука", "Объём: 22 л\nМатериал: водоотталкивающий полиэстер\nОтделение для ноутбука до 15,6\"\nВес: 0,7 кг",
     ["рюкзак городской", "рюкзак для ноутбука", "рюкзак мужской"], "ozon"),
    ("Настольная лампа светодиодная с зарядкой", "Мощность: 10 Вт\n3 режима цвета\nБеспроводная зарядка для телефона\nПитание: USB-C",
     ["настольная лампа", "лампа светодиодная", "лампа с беспроводной зарядкой"], "wb"),
]
FIRST = ["Анна", "Ирина", "Ольга", "Мария", "Екатерина", "Наталья", "Светлана", "Юлия", "Дмитрий", "Алексей", "Сергей",
         "Андрей", "Павел", "Игорь", "Татьяна", "Елена", "Виктория", "Роман", "Михаил", "Ксения"]
DOMAINS = ["mail.ru", "yandex.ru", "gmail.com", "bk.ru", "inbox.ru"]
TONES = ["selling", "selling", "neutral", "premium", "friendly"]


def _gen(rnd, user_id, at, product, kind="generate", batch_id=None, ok=True):
    title, features, kws, mp = product
    tone = rnd.choice(TONES)
    g = Generation(user_id=user_id, kind=kind, marketplace=mp, tone=tone, title=title, features=features, keywords=kws,
                   batch_id=batch_id, created_at=at, credits=1)
    if ok:
        mpt = {"wb": "Wildberries", "ozon": "Ozon", "ym": "Яндекс Маркет"}[mp]
        text = write_description({"название": title, "характеристики": features, "ключевые_слова": kws, "маркетплейс": mpt,
                                  "тон": {"selling": "Продающий", "neutral": "Нейтральный", "premium": "Премиальный",
                                          "friendly": "Дружелюбный"}[tone]}, rnd)
        st = get_settings()
        g.result, g.status, g.seo = text, "ok", seo.check(text, kws, mp)
        g.model = "gpt-4o-mini"
        g.tokens_in = rnd.randint(520, 700)
        g.tokens_out = round(len(text) / 3.5) + rnd.randint(-20, 30)
        g.cost_rub = round(g.tokens_in / 1e6 * st.llm_price_in + g.tokens_out / 1e6 * st.llm_price_out, 6)
        g.latency_ms = rnd.randint(4200, 9800)
    else:
        g.status, g.error = "error", "Нейросеть вернула 503: upstream overloaded"
        g.model, g.latency_ms = "gpt-4o-mini", rnd.randint(800, 30000)
    return g


def _ledger_for_gen(user_id, gen_id, ok, at, title):
    ref = f"generation:{gen_id}"
    rows = [CreditEntry(user_id=user_id, amount=-1, kind="hold", ref=ref, note=title[:100], created_at=at),
            CreditEntry(user_id=user_id, amount=1, kind="release", ref=ref, note=title[:100], created_at=at)]
    if ok:
        rows.append(CreditEntry(user_id=user_id, amount=-1, kind="charge", ref=ref, note=title[:100], created_at=at))
    return rows


async def seed() -> None:
    st = get_settings()
    async with sessionmaker()() as s:
        if await s.scalar(select(func.count()).select_from(User)):
            return
        rnd = random.Random(2026)
        t_end = now()
        admin_email = sorted(st.admins)[0] if st.admins else "admin@cardgen.ru"
        admin = User(email=admin_email, name="Администратор", role="admin", plan="pro", created_at=t_end - timedelta(days=31))
        demo = User(email="demo@cardgen.ru", name="Марина Котова", plan="pro", created_at=t_end - timedelta(days=24))
        s.add_all([admin, demo])
        await s.flush()
        s.add(CreditEntry(user_id=admin.id, amount=1000, kind="admin", ref="seed", note="Служебный баланс",
                          created_at=admin.created_at))

        users = [(demo, 24)]
        n = 0
        for day in range(30, 0, -1):
            for _ in range(rnd.choice([1, 2, 2, 3, 3, 4]) if day < 20 else rnd.choice([0, 1, 2])):
                n += 1
                at = t_end - timedelta(days=day, hours=rnd.randint(0, 20), minutes=rnd.randint(0, 59))
                if rnd.random() < 0.25:
                    nm = rnd.choice(FIRST)
                    u = User(tg_id=700200000 + n, tg_username=f"{nm.lower()}_shop{n}", name=nm, created_at=at)
                else:
                    u = User(email=f"seller{n}@{rnd.choice(DOMAINS)}", name=rnd.choice(FIRST), created_at=at)
                u.last_login_at = at + timedelta(days=rnd.randint(0, day))
                s.add(u)
                users.append((u, day))
        await s.flush()

        for u, day in users:
            s.add(CreditEntry(user_id=u.id, amount=st.free_credits, kind="grant", ref="signup", idem_key=f"signup:{u.id}",
                              note="Бесплатные генерации", created_at=u.created_at))
            balance = st.free_credits
            # покупки
            buys = []
            if u is demo:
                buys = [("start", 1), ("pro", 9)]
            elif rnd.random() < 0.2 and day > 2:
                buys = [("start" if rnd.random() < 0.62 else "pro", rnd.randint(0, max(0, day - 1)))]
                if rnd.random() < 0.25 and day > 8:
                    buys.append(("pro" if buys[0][0] == "pro" else "start", rnd.randint(4, day)))
            events = []
            for plan, offset in buys:
                pat = u.created_at + timedelta(days=offset, hours=rnd.randint(1, 5))
                if pat > t_end:
                    pat = t_end - timedelta(hours=1)
                events.append(("pay", pat, plan))
            # одна брошенная оплата у части пользователей
            if rnd.random() < 0.12:
                events.append(("cancel", u.created_at + timedelta(hours=rnd.randint(1, 30)), rnd.choice(["start", "pro"])))
            events.sort(key=lambda e: e[1])
            used_all = 0
            for kind, at, plan in events:
                p = PLANS[plan]
                pid = f"{uuid.UUID(int=rnd.getrandbits(128)).hex[:8]}-000f-5000-9000-{rnd.getrandbits(48):012x}"
                pay = Payment(user_id=u.id, plan=plan, credits=p.credits, amount_kop=p.price_kop, provider_id=pid,
                              created_at=at, receipt={"customer": {"email": u.email or f"{u.tg_username}@example.ru"}})
                if kind == "pay":
                    pay.status, pay.paid_at, pay.payment_method = "succeeded", at + timedelta(minutes=1), "Bank card *4477"
                    s.add(pay)
                    await s.flush()
                    s.add(CreditEntry(user_id=u.id, amount=p.credits, kind="purchase", ref=f"payment:{pay.id}",
                                      idem_key=f"payment:{pid}", note=f"Тариф «{p.title}»", created_at=pay.paid_at))
                    s.add(WebhookEvent(event="payment.succeeded", object_id=pid, result=f"начислено {p.credits}",
                                       received_at=pay.paid_at, payload={}))
                    u.plan = plan
                    balance += p.credits
                else:
                    pay.status, pay.cancel_reason = "canceled", "expired_on_confirmation"
                    s.add(pay)
            # генерации: бесплатные почти все тратят, платные — 30–70 % пакета
            paid = balance - st.free_credits
            want = (rnd.randint(2, st.free_credits) if not paid else st.free_credits + int(paid * rnd.uniform(0.3, 0.7)))
            if u is demo:
                want = 64
            span = max(1.0, (t_end - u.created_at).total_seconds())
            for k in range(want):
                at = u.created_at + timedelta(seconds=span * (k + 1) / (want + 1) + rnd.randint(-3000, 3000))
                at = min(at, t_end - timedelta(minutes=5 + k))
                ok = rnd.random() > 0.03
                g = _gen(rnd, u.id, at, rnd.choice(PRODUCTS), kind=rnd.choice(["generate"] * 6 + ["regenerate"]), ok=ok)
                s.add(g)
                await s.flush()
                s.add_all(_ledger_for_gen(u.id, g.id, ok, at, g.title))
                used_all += 1 if ok else 0

        # письма с кодами — чтобы раздел «Письма» в админке не был пустым
        for u, _ in users[-6:]:
            if u.email:
                s.add(OutboxEmail(to=u.email, subject=f"{rnd.randint(100000, 999999)} — код для входа в CardGen AI",
                                  html="<p>Код для входа (демо)</p>", created_at=u.created_at))
        await s.commit()
