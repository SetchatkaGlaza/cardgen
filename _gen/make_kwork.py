"""Слайды CardGen AI для портфолио Kwork (1320x880 JPEG) и social preview для GitHub (1280x640).
Перед запуском: python _gen/shots.py (скриншоты в _gen/raw).
  python _gen/make_kwork.py              все слайды
  python _gen/make_kwork.py 03_generator только перечисленные
"""
import base64
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = f'{ROOT}/_gen/raw'
OUT = f'{ROOT}/docs/kwork'
GH = f'{ROOT}/docs/github'
FONTS = f'{ROOT}/_gen/fonts'
os.makedirs(OUT, exist_ok=True)
os.makedirs(GH, exist_ok=True)

LOGO = ('<span class="logo"><svg width="44" height="44" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" fill="#6d4aff"/>'
        '<rect x="15" y="14" width="26" height="34" rx="5" fill="#fff"/><rect x="20" y="21" width="16" height="3" rx="1.5" fill="#6d4aff"/>'
        '<rect x="20" y="28" width="12" height="3" rx="1.5" fill="#c9bcff"/><rect x="20" y="35" width="14" height="3" rx="1.5" fill="#c9bcff"/>'
        '<path d="M46 30l2.6 6.4L55 39l-6.4 2.6L46 48l-2.6-6.4L37 39l6.4-2.6z" fill="#d4f55c"/></svg></span>')
TESTS = os.environ.get('TESTS', '63 автотеста')


def uri(name, crop=None, maxw=2000, q=90):
    im = Image.open(f'{RAW}/{name}.png').convert('RGB')
    if crop:
        im = im.crop(crop)
    if maxw and im.width > maxw:
        im = im.resize((maxw, round(im.height * maxw / im.width)), Image.LANCZOS)
    b = io.BytesIO()
    im.save(b, 'JPEG', quality=q)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()


FF = ''.join(f"@font-face{{font-family:M;font-weight:{w};src:url(file://{FONTS}/Manrope-{n}.ttf)}}"
             for w, n in ((400, 'Regular'), (600, 'SemiBold'), (700, 'Bold'), (800, 'ExtraBold')))

CSS = FF + """
.pk{color:#a3d81f}
.big{font:800 64px/1 M;letter-spacing:-.03em}
.stat{padding:20px 22px;border-radius:18px;background:#fff;border:1px solid #e3e6f0;box-shadow:0 10px 30px rgba(30,41,90,.06)}
.dark .stat{background:rgba(255,255,255,.06);border-color:rgba(255,255,255,.14);box-shadow:none}
.stat small{display:block;font:600 14px/1.35 M;color:#64748b;margin-top:8px}.dark .stat small{color:#b7bbdc}
.flow{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.flow span{padding:9px 15px;border-radius:12px;font:800 15px M;background:#fff;border:1px solid #e3e6f0;color:#1e293b}
.dark .flow span{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.18);color:#fff}
.flow i{font-style:normal;font:800 18px M;color:#6d4aff}
.dark .flow i{color:#b49cff}

*{box-sizing:border-box;margin:0;padding:0}
body{width:1320px;height:880px;overflow:hidden;position:relative;font:500 17px/1.5 M,sans-serif;-webkit-font-smoothing:antialiased;color:#0f172a;
  background:#f6f7fc}
body.dark{color:#f5f6ff;background:#0d0b1f}
.bg{position:absolute;inset:0;background:
  radial-gradient(760px 520px at 100% -10%,rgba(109,74,255,.20),transparent 70%),
  radial-gradient(640px 460px at -8% 110%,rgba(212,245,92,.16),transparent 70%),
  radial-gradient(520px 380px at 70% 120%,rgba(168,85,247,.12),transparent 70%)}
.dark .bg{background:
  radial-gradient(820px 560px at 100% -10%,rgba(109,74,255,.45),transparent 70%),
  radial-gradient(640px 480px at -10% 110%,rgba(212,245,92,.22),transparent 70%),
  radial-gradient(560px 420px at 60% 120%,rgba(168,85,247,.30),transparent 70%)}
.brand{position:absolute;left:64px;top:52px;display:flex;align-items:center;gap:12px}
.logo{width:44px;height:44px;display:grid;place-items:center}
.brand b{font:800 21px M;letter-spacing:-.01em;display:block;line-height:1.1}
.brand small{display:block;font:600 12.5px M;color:#64748b;margin-top:2px}
.dark .brand small{color:#a5a9c9}
.gt{background:linear-gradient(90deg,#6d4aff,#9b7bff);-webkit-background-clip:text;background-clip:text;color:transparent}
.kick{font:800 13px M;letter-spacing:.16em;text-transform:uppercase;color:#5634f0}
h1{font:800 46px/1.1 M;letter-spacing:-.025em}
.sub{font:500 19px/1.55 M;color:#475569}
.dark .sub{color:#c7cae6}
.chips{display:flex;flex-wrap:wrap;gap:10px}
.chip{padding:8px 15px;border-radius:99px;font:700 15px M;background:#fff;border:1px solid #e3e6f0;color:#1e293b;white-space:nowrap;box-shadow:0 2px 6px rgba(15,23,42,.04)}
.dark .chip{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14);color:#f1edff;box-shadow:none}
.win{position:absolute;border-radius:16px;overflow:hidden;background:#fff;border:1px solid #dfe3ee;
  box-shadow:0 40px 90px rgba(30,41,90,.20),0 8px 24px rgba(30,41,90,.08)}
.dark .win{border-color:rgba(255,255,255,.16);box-shadow:0 40px 100px rgba(0,0,0,.55),0 0 80px rgba(109,74,255,.25)}
.bar{height:32px;display:flex;align-items:center;gap:7px;padding:0 14px;background:#f1f3f9;border-bottom:1px solid #e3e6f0}
.bar i{width:11px;height:11px;border-radius:50%;background:#ff5f57}.bar i:nth-child(2){background:#febc2e}.bar i:nth-child(3){background:#28c840}
.bar span{margin-left:14px;padding:2px 14px;border-radius:7px;background:#fff;font:600 12px M;color:#64748b}
.win img,.card img,.phone img{display:block;width:100%}
.card{position:absolute;border-radius:16px;overflow:hidden;background:#fff;border:1px solid #dfe3ee;box-shadow:0 30px 70px rgba(30,41,90,.25)}
.dark .card{border-color:rgba(255,255,255,.25);box-shadow:0 30px 80px rgba(0,0,0,.6)}
.phone{position:absolute;border-radius:38px;overflow:hidden;border:9px solid #0f1222;background:#0f1222;box-shadow:0 30px 70px rgba(15,23,42,.35)}
.phone img{border-radius:29px}
.txt{position:absolute;left:64px}
ul.ticks{list-style:none;display:grid;gap:14px}
ul.ticks li{display:flex;gap:12px;font:600 18px/1.45 M;color:#334155}
ul.ticks li:before{content:'';flex:none;width:22px;height:22px;margin-top:2px;border-radius:7px;background:linear-gradient(135deg,#b49cff,#6d4aff 55%,#a3d81f)}
ul.ticks li b{color:#0f172a}
.dark ul.ticks li{color:#c7cae6}.dark ul.ticks li b{color:#fff}
/* макет уведомления Telegram */
.tg{position:absolute;border-radius:18px;overflow:hidden;background:#fff;box-shadow:0 30px 80px rgba(30,41,90,.30);border:1px solid #dfe3ee}
.tg .hd{display:flex;align-items:center;gap:12px;padding:14px 18px;background:#fff;border-bottom:1px solid #e8ebf2}
.tg .av{width:40px;height:40px;border-radius:50%;display:grid;place-items:center;color:#fff;font:800 16px M;background:linear-gradient(135deg,#fb923c,#ea580c)}
.tg .hd b{display:block;font:800 16px M}.tg .hd small{display:block;font:600 12.5px M;color:#64748b}
.tg .body{padding:18px 18px 22px;background:#cfe3c4;background:linear-gradient(160deg,#d6e6c8,#b9d3a9)}
.tg .msg{background:#fff;border-radius:16px 16px 16px 6px;padding:12px 14px 8px;font:500 14px/1.45 M;color:#0f172a;box-shadow:0 1px 2px rgba(0,0,0,.12)}
.tg .msg b{font-weight:800}
.tg .msg a{color:#2481cc;text-decoration:none}
.tg .tm{text-align:right;font:600 11px M;color:#94a3b8;margin-top:4px}
.dark .gt{background:linear-gradient(90deg,#d4f55c,#b9f07a);-webkit-background-clip:text;background-clip:text;color:transparent}
.lime{color:#d4f55c}
.price{display:inline-flex;align-items:baseline;gap:6px;padding:10px 16px;border-radius:14px;background:#fff;border:1px solid #e3e6f0;font:800 26px M}
.price small{font:600 14px M;color:#64748b}
.dark .price{background:rgba(255,255,255,.07);border-color:rgba(255,255,255,.14)}.dark .price small{color:#b7bbdc}

"""


def page(body, dark=False, w=1320, h=880):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}body{{width:{w}px;height:{h}px}}</style></head>'
            f'<body class="{"dark" if dark else ""}"><div class="bg"></div>{body}</body></html>')


def brand(sub='AI-сервис с кабинетом и оплатой'):
    return f'<div class="brand">{LOGO}<div><b>CardGen <span style="color:#6d4aff">AI</span></b><small>{sub}</small></div></div>'


def brand_dark(sub='AI-сервис с кабинетом и оплатой'):
    return f'<div class="brand">{LOGO}<div><b>CardGen <span class="lime">AI</span></b><small>{sub}</small></div></div>'


def chips(items):
    return '<div class="chips">' + ''.join(f'<span class="chip">{c}</span>' for c in items) + '</div>'


def win(img, x, y, w, url='cardgen.ru/app'):
    return (f'<div class="win" style="left:{x}px;top:{y}px;width:{w}px"><div class="bar"><i></i><i></i><i></i>'
            f'<span>{url}</span></div><img src="{img}"></div>')


def card(img, x, y, w, r=16):
    return f'<div class="card" style="left:{x}px;top:{y}px;width:{w}px;border-radius:{r}px"><img src="{img}"></div>'


def phone(img, x, y, w):
    return f'<div class="phone" style="left:{x}px;top:{y}px;width:{w}px"><img src="{img}"></div>'


# области на скриншотах _gen/raw (1440x900, мобильные 780x1688)
GEN_RESULT = (725, 140, 1408, 900)      # карточка с готовым текстом
GEN_STREAM = (725, 140, 1408, 520)      # текст печатается
GEN_FORM = (280, 130, 705, 900)         # форма генератора
SEO = (725, 520, 1408, 870)             # кнопки и SEO-проверка
PRICING = (190, 60, 1250, 640)          # тарифы на лендинге
EXAMPLE = (150, 60, 1290, 900)          # было / стало
CHECKOUT = (270, 60, 1170, 560)         # страница оплаты
BILL_OK = (270, 110, 1410, 760)         # «Оплачено: +300 генераций» и история платежей
BATCH = (260, 60, 1440, 720)            # пакет: загрузка и прогресс
ADMIN_KPI = (260, 60, 1440, 900)
MARGIN = (260, 560, 1440, 900)          # таблица маржи (admin-margin)

S = {}

S['01_cover'] = page(brand_dark() + f"""
  <div class="txt" style="top:150px;width:560px">
    <h1 style="font-size:48px">AI-сервис с личным кабинетом, тарифами и оплатой</h1>
    <div style="font:800 22px M;margin:16px 0 18px" class="gt">Описания карточек WB и Ozon за 10 секунд</div>
    <div class="sub" style="margin-bottom:24px">Вход по коду из письма и через Telegram, генерация в реальном времени, пакет Excel на 100 товаров, оплата ЮKassa с чеками и админка с маржой по тарифам.</div>
    {chips(['Next.js', 'FastAPI', 'PostgreSQL', 'Redis + очередь', 'ЮKassa · 54-ФЗ', 'любая нейросеть'])}
  </div>
  {win(uri('landing', (0, 0, 1440, 900), 1440), 640, 110, 620, 'cardgen.ru')}
  {card(uri('gen-done', GEN_RESULT, 1000), 890, 400, 380, 16)}
""", dark=True)

S['02_landing'] = page(brand() + f"""
  <div class="txt" style="top:150px;width:420px"><div class="kick">Лендинг и тарифы</div>
    <h1 style="margin:12px 0 22px;font-size:40px">Продаёт сам: оффер, пример и цены без подписки</h1>
    <ul class="ticks">
      <li><span><b>Было → стало</b>: живой пример с SEO-оценкой 0 и 100</span></li>
      <li><span><b>Free</b>: 5 описаний без карты</span></li>
      <li><span><b>Старт</b> 299 ₽ за 50 и <b>Про</b> 990 ₽ за 300</span></li>
      <li><span>Кнопка тарифа ведёт сразу в оплату после входа</span></li>
    </ul>
  </div>
  {win(uri('landing-pricing', PRICING, 1600), 520, 150, 740, 'cardgen.ru/#pricing')}
""")

S['03_generator'] = page(brand() + f"""
  <div class="txt" style="top:140px;width:1190px"><div class="kick">Генератор</div>
    <h1 style="margin:12px 0 20px">Текст печатается на глазах, а не через минуту ожидания</h1>
    {chips(['потоковый ответ SSE, первые слова за 0,4 с', 'Копировать · Перегенерировать · Сократить до 1000', 'версии описания', 'тон и площадка'])}</div>
  {win(uri('gen-done', GEN_FORM, 900), 64, 330, 400, 'cardgen.ru/app')}
  {card(uri('gen-stream', GEN_STREAM, 1200), 500, 330, 756, 16)}
  {card(uri('gen-seo', (725, 395, 1408, 870), 1200), 800, 560, 456, 16)}
""")

S['04_seo'] = page(brand() + f"""
  <div class="txt" style="top:150px;width:430px"><div class="kick">SEO-проверка</div>
    <h1 style="margin:12px 0 22px;font-size:40px">Карточку не заблокируют за стоп-слова</h1>
    <ul class="ticks">
      <li><span><b>Длина</b> под правила WB, Ozon и Маркета</span></li>
      <li><span><b>Ключи</b>: сколько раз встретился каждый запрос</span></li>
      <li><span><b>Запрещённое</b>: «лучший», «скидка», телефоны, конкуренты</span></li>
      <li><span>Нейросеть пишет <b>только по фактам</b> из характеристик</span></li>
    </ul>
  </div>
  {win(uri('landing-example', EXAMPLE, 1500), 540, 130, 720, 'cardgen.ru · было / стало')}
""")

S['05_batch'] = page(brand() + f"""
  <div class="txt" style="top:140px;width:1190px"><div class="kick">Пакет Excel</div>
    <h1 style="margin:12px 0 20px">100 товаров за пару минут — фоновой задачей</h1>
    {chips(['очередь Redis + arq', 'прогресс в реальном времени', 'кредиты удерживаются и списываются построчно', 'ошибочная строка — кредит возвращается', 'готовый .xlsx с SEO-баллами'])}</div>
  {win(uri('batch-progress', BATCH, 1600), 64, 330, 820, 'cardgen.ru/app/batch')}
  {card(uri('history', (260, 60, 1440, 900), 1200), 830, 420, 426, 16)}
""")

S['06_payments'] = page(brand() + f"""
  <div class="txt" style="top:140px;width:1190px"><div class="kick">ЮKassa</div>
    <h1 style="margin:12px 0 20px">Оплата, вебхуки и чеки 54-ФЗ — без потерянных денег</h1>
    {chips(['вебхук payment.succeeded', 'повторное уведомление не начислит дважды', 'статус перепроверяется у кассы', 'чек на e-mail', 'отказ банка — понятное сообщение'])}</div>
  {win(uri('checkout', CHECKOUT, 1400), 64, 340, 560, 'yookassa.ru · оплата')}
  {win(uri('billing-success', BILL_OK, 1400), 600, 380, 656, 'cardgen.ru/app/billing')}
""")

S['07_admin'] = page(brand_dark() + f"""
  <div class="txt" style="top:140px;width:1190px"><div class="kick" style="color:#d4f55c">Админка</div>
    <h1 style="margin:12px 0 20px">Видно, сколько зарабатывает каждый тариф</h1>
    {chips(['выручка и ARPPU', 'себестоимость нейросети по токенам', 'расходы на кассу', 'маржа по тарифам', 'пользователи, платежи, письма, вебхуки'])}</div>
  {win(uri('admin', ADMIN_KPI, 1500), 64, 330, 640, 'cardgen.ru/app/admin')}
  {card(uri('admin-margin', MARGIN, 1500), 620, 520, 636, 16)}
""", dark=True)

FEAT = [
    ('Кабинет и вход', 'Код из письма или Telegram. Сессия в httpOnly-cookie, обновление токена, защита от перебора'),
    ('Генерация', 'Любой OpenAI-совместимый API: Polza AI, OpenAI, DeepSeek. Потоковый ответ, версии, SEO-проверка'),
    ('Пакеты Excel', 'До 100 товаров фоновой задачей с прогрессом. Результат — таблица с текстами и баллами'),
    ('Биллинг', 'Журнал кредитов двойной записью: удержание, списание, возврат при сбое нейросети'),
    ('ЮKassa', 'Платёж, вебхук, идемпотентность, чек 54-ФЗ. Эмулятор с тем же API для демо и тестов'),
    ('Запуск', f'docker compose up: Next.js, FastAPI, PostgreSQL, Redis, nginx. Демо без ключей, {TESTS}, CI'),
]
cards = ''.join(f"""<div style="padding:26px 24px 28px;border-radius:20px;background:#fff;border:1px solid #e3e6f0;box-shadow:0 10px 30px rgba(30,41,90,.06)">
  <div style="width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:#f1edff;color:#5634f0;font:800 15px M">{i + 1}</div>
  <div style="font:800 21px M;margin:16px 0 8px">{t}</div>
  <div style="font:500 16px/1.5 M;color:#475569">{d}</div></div>""" for i, (t, d) in enumerate(FEAT))
S['08_features'] = page(brand() + f"""
  <div class="txt" style="top:140px;right:64px">
    <div class="kick">Что вы получаете</div>
    <h1 style="margin:12px 0 28px">Готовый SaaS на вашем сервере и под вашим брендом</h1>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18px">{cards}</div>
    <div style="margin-top:28px">{chips(['Next.js', 'React', 'TypeScript', 'Tailwind', 'Python + FastAPI', 'PostgreSQL', 'Redis + arq', 'ЮKassa', 'Docker'])}</div>
  </div>
""")

S['09_mobile'] = page(brand() + f"""
  <div class="txt" style="top:170px;width:560px"><div class="kick">Мобильная версия</div>
    <h1 style="margin:12px 0 22px">Селлер генерирует описание прямо с телефона</h1>
    <ul class="ticks">
      <li><span>Лендинг, вход и кабинет <b>адаптированы под смартфоны</b></span></li>
      <li><span>Копирование в один тап — и в карточку маркетплейса</span></li>
      <li><span>Вход через Telegram без пароля</span></li>
    </ul>
  </div>
  {phone(uri('mobile-landing', (0, 0, 780, 1600), 700), 690, 120, 270)}
  {phone(uri('mobile-gen', (0, 0, 780, 1600), 700), 990, 170, 270)}
""")

SOCIAL = page(brand_dark() + f"""
  <div class="txt" style="top:150px;width:560px">
    <h1 style="font-size:44px">AI-сервис с кабинетом, тарифами и ЮKassa</h1>
    <div style="font:800 21px M;margin:14px 0 22px" class="gt">Описания карточек WB и Ozon · Next.js + FastAPI</div>
    {chips(['Next.js', 'FastAPI', 'PostgreSQL', 'Redis', 'ЮKassa'])}
  </div>
  {win(uri('landing', (0, 0, 1440, 900), 1300), 650, 90, 590, 'cardgen.ru')}
  {card(uri('gen-done', (725, 140, 1408, 560), 900), 880, 330, 360, 16)}
""", dark=True, w=1280, h=640)


def main():
    only = set(sys.argv[1:])
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--disable-gpu', '--disable-dev-shm-usage'])
        jobs = [(n, h, 1320, 880, f'{OUT}/{n}.jpg') for n, h in S.items()]
        jobs.append(('social', SOCIAL, 1280, 640, f'{GH}/social-preview.jpg'))
        for name, html_, w, h, out in jobs:
            if only and name not in only:
                continue
            pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1)
            f = f'/tmp/cardgen_slide_{name}.html'
            open(f, 'w').write(html_)
            pg.goto('file://' + f)
            pg.evaluate('document.fonts.ready')
            pg.wait_for_timeout(300)
            pg.screenshot(path=out, type='jpeg', quality=92)
            pg.close()
            print('ok', name, flush=True)
        b.close()


if __name__ == '__main__':
    main()
