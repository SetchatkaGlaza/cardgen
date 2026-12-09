# Разработка

## Запуск без Docker

Нужны Python 3.12+, Node.js 22+ (проверено на 24). PostgreSQL и Redis не обязательны: без них API работает на SQLite и выполняет пакеты в своём процессе.

```bash
# API: http://localhost:8000, документация — /docs
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
INLINE_JOBS=true uvicorn app.main:app --reload --port 8000

# фронтенд: http://localhost:3000 (в другом терминале)
cd web
npm install
npm run dev
```

Next.js проксирует `/api`, `/yookassa-emu` и `/tg-emu` на `API_INTERNAL_URL` (по умолчанию `http://127.0.0.1:8000`), поэтому cookie работают как в продакшене.

С PostgreSQL и Redis, как в Docker:

```bash
export DATABASE_URL=postgresql+asyncpg://postgres:пароль@localhost:5432/cardgen
export REDIS_URL=redis://localhost:6379/0
uvicorn app.main:app --port 8000
arq app.worker.WorkerSettings        # воркер пакетов, отдельный терминал
```

Сбросить демо-данные: удалите `backend/data/` (SQLite) или пересоздайте базу. Тестовые пользователи, платежи и около 900 генераций создаются заново при старте (`DEMO_SEED=true`). Если используете Redis — очистите и его (`redis-cli flushall`), иначе arq не возьмёт пакет с тем же номером.

## Тесты

```bash
cd backend && pytest -q                     # 43 теста, SQLite в памяти, нейросеть и касса — двойники
TEST_DATABASE_URL=postgresql+asyncpg://postgres@localhost:5432/cardgen_test pytest -q   # на PostgreSQL

cd web && npm run typecheck && npm test     # 20 тестов vitest
```

Запуск на PostgreSQL нужен для блокировок: SQLite выполняет запись строго по одной, поэтому гонки и deadlock-и на нём не воспроизводятся. Базу `cardgen_test` создайте заранее, тесты пересоздают таблицы сами.

| Файл | Что проверяет |
|---|---|
| `test_auth.py` | код из письма, роль админа, лимиты кодов и попыток, ротация refresh и отзыв семейства при повторе, выход, Telegram: подпись, подделка, привязка к аккаунту с e-mail, эмуляторы закрыты при боевых ключах |
| `test_generate.py` | потоковый ответ и списание, возврат кредита при сбое нейросети, 402 без кредитов, 8 параллельных запросов при балансе 5, перегенерация, два бесплатных сокращения, SEO: стоп-слова, контакты, словоформы, история и экспорт, чужие данные — 404, двойник соблюдает длину площадки |
| `test_billing.py` | оплата и однократное начисление, отказ банка, поддельный вебхук, повтор вебхука из админки, состав чека 54-ФЗ, e-mail для чека у Telegram-пользователя, эмулятор: авторизация, сумма чека, Idempotence-Key |
| `test_batch_admin.py` | шаблон и разбор Excel, пакет со сбойной строкой, нехватка кредитов, битый файл, лимит 100 строк, формулы в выгрузках, восстановление зависшего пакета, статистика и маржа, права админки, согласованность демо-данных |
| `web/src/lib/*.test.ts` | разбор SSE по кускам, обновление сессии при 401, форматы денег, процентов и чисел |

CI (`.github/workflows/ci.yml`) прогоняет тесты на SQLite и PostgreSQL, сборку фронтенда и `docker compose up` с проверкой лендинга и API.

## Структура

```
backend/app/
  main.py            приложение, /api/health, подключение двойников только в демо
  config.py          настройки из переменных окружения; пустой ключ = двойник
  models.py          таблицы SQLAlchemy
  plans.py           тарифы, площадки, тоны, лимиты длины
  security.py        JWT, cookie, ротация refresh, проверка подписи Telegram
  routers/           auth, generations, batches, billing, admin, demo
  services/
    ledger.py        журнал кредитов: hold / settle / grant, блокировка строки пользователя
    generation.py    генерация с потоком SSE, перегенерация, сокращение
    llm.py           клиент OpenAI-совместимого API, поток и подсчёт токенов
    prompt.py        промпт под площадку и тон
    seo.py           длина, вхождения ключей по основе слова, стоп-слова, подсветка
    yookassa.py      платежи, чеки 54-ФЗ, обработка вебхука
    batch.py         пакет Excel: строки параллельно, прогресс, восстановление после сбоя
    excel.py         шаблон, разбор, выгрузки
    mail.py          SMTP или демо-ящик
  twin/              двойники: нейросеть (/v1), ЮKassa (/yookassa-emu), Telegram (/tg-emu)
  worker.py          воркер arq
  seed.py            демо-данные

web/src/
  app/page.tsx       лендинг
  app/login/         вход по коду и через Telegram
  app/app/           кабинет: генератор, история, пакет, тарифы и оплата, админка
  components/        SEO-панель, подсветка, сессия, UI
  lib/api.ts         запросы, обновление сессии, чтение SSE
  lib/data.ts        тексты тарифов и примеров, форматирование
```

## API

Полная схема — http://localhost:8000/docs (Swagger) после запуска.

| Группа | Методы |
|---|---|
| Вход | `POST /api/auth/email/request`, `/email/verify`, `GET /api/auth/telegram/config`, `POST /api/auth/telegram/callback`, `/refresh`, `/logout` |
| Профиль | `GET /api/me`, `PATCH /api/me` (площадка и тон по умолчанию) |
| Генерация | `POST /api/generate` (SSE), `/api/generations/{id}/regenerate`, `/shorten`, `POST /api/seo/check` |
| История | `GET /api/generations?q=&marketplace=&page=`, `/export` (xlsx), `/{id}` |
| Пакеты | `GET /api/batches/template`, `POST /preview`, `GET`/`POST /api/batches`, `GET /{id}`, `/{id}/result` |
| Оплата | `GET /api/plans`, `POST /api/billing/checkout`, `GET /payments`, `/payments/{id}`, `/ledger`, `POST /api/billing/webhook` |
| Админка | `GET /api/admin/stats`, `/users`, `POST /users/{id}/credits`, `/users/{id}/block`, `GET /payments`, `POST /payments/{id}/resend-webhook`, `GET /generations`, `/batches`, `/emails`, `/webhooks` |
| Демо | `GET /api/demo/status`, `/api/demo/inbox?email=` |

Поток генерации:

```
data: {"type":"start","generation_id":1053,"credits":1,"balance":290}
data: {"type":"delta","text":"…"}
data: {"type":"done","generation":{"id":1053,"result":"…","seo":{"score":100,…}},"balance":290}
data: {"type":"error","message":"Нейросеть не ответила, кредит возвращён. Попробуйте ещё раз.","detail":"…","balance":291}
```

## Скриншоты и слайды

```bash
python _gen/shots.py          # Playwright: сцены в _gen/raw/ (нужен запущенный сервис)
python _gen/make_kwork.py     # слайды docs/kwork/*.jpg и docs/github/social-preview.jpg
```

`_gen/raw/` в git не попадает: там сохраняются cookie входа для повторных съёмок.
