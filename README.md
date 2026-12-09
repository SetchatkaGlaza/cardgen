# CardGen AI

[![CI](https://github.com/SetchatkaGlaza/cardgen/actions/workflows/ci.yml/badge.svg)](https://github.com/SetchatkaGlaza/cardgen/actions/workflows/ci.yml)
![Next.js](https://img.shields.io/badge/Next.js-16-black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.13-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**AI-сервис с личным кабинетом, тарифами и оплатой ЮKassa.** Пользователь вводит название, характеристики и ключевые слова, а нейросеть пишет описание карточки для Wildberries, Ozon или Яндекс Маркета. Текст печатается прямо на глазах, потом проходит SEO-проверку: длина, ключи, стоп-слова.

Это полноценный SaaS: вход по коду из письма и через Telegram, кредиты и тарифы, оплата картой с вебхуками и чеками 54-ФЗ, пакетная обработка Excel фоновой задачей и админка с выручкой, себестоимостью нейросети и маржой по каждому тарифу.

![Генератор: текст печатается в реальном времени](docs/screenshots/generator-streaming.webp)

**Запуск за минуту без ключей.** Нейросеть, ЮKassa, Telegram и почта работают через встроенные двойники с тем же API. Боевые сервисы включаются переменными в `.env`, код менять не нужно.

```bash
cp .env.example .env     # впишите JWT_SECRET и POSTGRES_PASSWORD
docker compose up -d --build
```

Откройте http://localhost. На странице входа нажмите `demo@cardgen.ru` (продавец с историей) или `admin@cardgen.ru` (админка): код придёт в демо-ящик прямо там же.

## Что умеет

| | |
|---|---|
| **Лендинг** | оффер, живой пример «было / стало» с SEO-оценкой 0 и 100, тарифы, FAQ |
| **Вход** | код из письма (3 запроса за 10 минут, 5 попыток), Telegram Login Widget. Сессия в httpOnly-cookie, access-токен на 15 минут, refresh на 30 дней с ротацией |
| **Генератор** | площадка, тон, ключевые слова; потоковый ответ (SSE), первые слова через 0,4 с. Кнопки «Копировать», «Перегенерировать», «Сократить до 1000» (дважды бесплатно), версии описания |
| **SEO-проверка** | длина по правилам площадки, вхождения каждого ключа с учётом словоформ, запрещённые слова («лучший», «скидка», «дешевле чем на…»), телефоны и ссылки — с подсветкой в тексте |
| **История** | поиск, фильтр по площадке, экспорт в Excel |
| **Пакет Excel** | до 100 товаров одним файлом, задача в очереди Redis + arq, прогресс в реальном времени, результат — `.xlsx` с текстами и SEO-баллами |
| **Тарифы** | Free — 5 генераций при регистрации, Старт — 299 ₽ за 50, Про — 990 ₽ за 300. Без подписки, генерации не сгорают |
| **Оплата** | ЮKassa: платёж, вебхук `payment.succeeded`, повторное уведомление не начисляет дважды, статус перепроверяется у кассы, чек 54-ФЗ на e-mail |
| **Админка** | выручка, ARPPU, себестоимость нейросети по токенам, расходы на кассу, маржа по тарифам, график по дням; пользователи (ручное начисление, блокировка), платежи с повтором вебхука, генерации, письма, журнал вебхуков |

<table>
<tr>
<td width="50%"><img src="docs/screenshots/landing-pricing.webp" alt="Тарифы на лендинге"></td>
<td width="50%"><img src="docs/screenshots/landing-before-after.webp" alt="Было / стало"></td>
</tr>
<tr>
<td><img src="docs/screenshots/batch-progress.webp" alt="Пакет Excel: прогресс"></td>
<td><img src="docs/screenshots/yookassa-checkout.webp" alt="Оплата ЮKassa"></td>
</tr>
<tr>
<td><img src="docs/screenshots/admin-overview.webp" alt="Админка: выручка и маржа"></td>
<td><img src="docs/screenshots/admin-margin.webp" alt="Маржа по тарифам"></td>
</tr>
</table>

## Деньги: как устроены кредиты

1 кредит = 1 описание (и 1 строка пакета). Баланс нигде не хранится числом: это сумма записей журнала `credit_ledger`, поэтому его нельзя «потерять» при сбое.

```
генерация:  hold −1  →  нейросеть ответила  →  release +1, charge −1     итог −1
            hold −1  →  нейросеть упала     →  release +1                итог  0
оплата:     вебхук payment.succeeded  →  grant +50 (ключ payment:<id>) — второй вебхук ничего не добавит
```

Перед удержанием строка пользователя блокируется (`SELECT … FOR NO KEY UPDATE`), поэтому 8 одновременных запросов при балансе 5 дают ровно 5 генераций и 3 ответа 402. Это проверяет тест на PostgreSQL в CI. Подробно — в [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Стек

- **Фронтенд:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4. Фронтенд и API на одном домене: cookie без CORS.
- **Бэкенд:** Python 3.13, FastAPI, SQLAlchemy 2 (async), PostgreSQL 17, Redis + arq, openpyxl, PyJWT.
- **Внешние сервисы:** любой OpenAI-совместимый API (Polza AI, OpenAI, DeepSeek, OpenRouter, Ollama), ЮKassa API v3, Telegram Login Widget, SMTP.
- **Запуск:** Docker Compose (nginx, web, api, worker, postgres, redis), GitHub Actions.

## Демо-двойники и боевой режим

| Сервис | Без ключей | Боевой режим |
|---|---|---|
| Нейросеть | `/v1/chat/completions` внутри API: пишет по фактам из характеристик, потоково | `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` |
| ЮKassa | эмулятор `/yookassa-emu`: тот же API v3, страница оплаты, вебхуки. Карта на …0002 — отказ банка | `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY` + адрес уведомлений в кабинете ЮKassa |
| Telegram | эмулятор виджета с двумя тестовыми аккаунтами | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `/setdomain` у @BotFather |
| Почта | демо-ящик: письма видны на странице входа и в «Админка → Письма» | `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` |

Каждый двойник отключается сам, как только задан ключ настоящего сервиса (отвечает 404). Демо-ящик с кодами входа закрыт при `DEMO_MODE=false`. Пошагово — в [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

## Документация

- [Страница кейса](https://setchatkaglaza.github.io/cardgen/) — лендинг со скриншотами и расчётом маржи (`docs/index.html`).
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — схема, кредиты, платежи, потоковая генерация, очередь, безопасность.
- [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) — нейросеть, ЮKassa и чеки, Telegram, SMTP.
- [docs/DEPLOY.md](docs/DEPLOY.md) — сервер, домен, HTTPS, бэкапы, обновление.
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — запуск без Docker, тесты, структура кода, API.

## Тесты

```bash
cd backend && pip install -r requirements-dev.txt && pytest -q          # 43 теста, SQLite
TEST_DATABASE_URL=postgresql+asyncpg://… pytest -q                      # те же тесты на PostgreSQL
cd web && npm install && npm run typecheck && npm test                  # 20 тестов
```

Покрыты вход и лимиты, генерация и возврат кредита при сбое нейросети, параллельные запросы, оплата и идемпотентность вебхука, отказ банка, пакет Excel, админка, закрытие двойников в боевом режиме, разбор потокового ответа и обновление сессии на фронтенде.

## Лицензия

MIT — см. [LICENSE](LICENSE). Шрифт Manrope в `_gen/fonts` — SIL Open Font License.
# cardgen
