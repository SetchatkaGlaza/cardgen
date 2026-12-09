# Публикация на GitHub

Репозиторий: **github.com/SetchatkaGlaza/cardgen**. Если его ещё нет, создайте пустой: github.com → **New repository** → имя `cardgen`, **Public**, без README, .gitignore и лицензии (они уже есть в архиве) → **Create repository**.

## 1. Залить код (Git Bash)

1. Распакуйте архив `B2_cardgen.zip`, например в `C:\Projects`. Получится папка `C:\Projects\cardgen`.
2. Откройте папку `cardgen`, кликните правой кнопкой по пустому месту → **Open Git Bash here**.
3. Вставьте команды по одной (вставка в Git Bash: `Shift + Insert`):

```bash
git init
git add .
git commit -m "CardGen AI: AI-сервис с кабинетом, тарифами и оплатой ЮKassa"
git branch -M main
git remote add origin https://github.com/SetchatkaGlaza/cardgen.git
git push -u origin main
```

Если Git попросит войти, откроется окно браузера: нажмите **Sign in with your browser** и подтвердите.

Проверка: откройте страницу репозитория, должен показаться README со скриншотами. Через 6–8 минут во вкладке **Actions** у запуска CI появится зелёная галочка (три задачи: backend, web, docker).

Дальнейшие правки заливаются тремя командами:

```bash
git add .
git commit -m "что поменяли"
git push
```

## 2. Оформить страницу репозитория

**Описание и темы.** На странице репозитория справа, у блока **About**, нажмите шестерёнку и заполните:

- **Description:**
  ```text
  AI-сервис с личным кабинетом, тарифами и оплатой ЮKassa: генератор описаний карточек WB и Ozon. Next.js + FastAPI, потоковая генерация, SEO-проверка, пакет Excel, вебхуки и чеки 54-ФЗ, админка с маржой.
  ```
- **Website:** если включите страницу кейса (пункт 3) — `https://setchatkaglaza.github.io/cardgen/`.
- **Topics** (вводите по одной, после каждой Enter):
  ```text
  saas nextjs fastapi python typescript postgresql redis arq yookassa openai llm ai sse wildberries ozon marketplace seo tailwindcss docker
  ```
- Галочки **Releases**, **Packages** и **Deployments** можно снять.
- **Save changes**.

**Картинка для ссылок.** **Settings** → блок **Social preview** → **Edit** → **Upload an image** → `docs/github/social-preview.jpg`.

**Закрепить в профиле.** github.com/SetchatkaGlaza → **Customize your pins** → отметьте `cardgen` → **Save pins**.

## 3. Страница кейса (GitHub Pages)

В `docs/index.html` лежит лендинг кейса со скриншотами, схемой кредитов и расчётом маржи. Чтобы он открывался по ссылке:

**Settings** → **Pages** → **Source:** Deploy from a branch → **Branch:** `main`, папка `/docs` → **Save**. Через минуту страница будет по адресу `https://setchatkaglaza.github.io/cardgen/`.

Это статическая витрина кейса. Сам сервис на GitHub Pages не работает: ему нужен сервер с Python и базой (см. пункт 6).

## 4. Что не попадёт в репозиторий

`.gitignore` уже настроен: не заливаются `.env` (пароли и ключи), `node_modules`, `.next`, `__pycache__`, виртуальные окружения, база SQLite и файлы пакетов `backend/data/`, а также `_gen/raw/` — исходные снимки экрана вместе с cookie входа, которые сохраняет скрипт съёмки.

Перед первым `git push` проверьте командой `git status`, что в списке нет `.env`.

**Попадают специально:**

- `docs/screenshots` (WebP), `docs/kwork`, `docs/github` — картинки для README, лендинга и портфолио;
- `docs/sample/products-sample.xlsx` — пример файла для пакетной обработки на 12 товаров;
- `docs/assets/fonts` и `_gen/fonts` — шрифт Manrope (лицензия OFL) для лендинга и слайдов;
- `web/src/lib/sample.json` — пример «было / стало» для лендинга.

## 5. Автотесты на GitHub (CI)

`.github/workflows/ci.yml` запускается сам при каждом `git push`:

- **backend:** 43 теста на Python 3.13 — сначала на SQLite, затем те же тесты на PostgreSQL 17 (там проверяются блокировки баланса при параллельных запросах). Потом запуск API на PostgreSQL и проверка тарифов;
- **web:** проверка типов TypeScript, 20 тестов vitest, сборка Next.js;
- **docker:** `docker compose up --build` всего сервиса (nginx, web, api, worker, postgres, redis), проверка `/api/health`, лендинга и API через nginx.

Ключи и токены для CI не нужны: работают демо-двойники нейросети, ЮKassa, Telegram и почты. Значок статуса уже стоит в README под заголовком.

## 6. Если захотите живое демо

Нужен VPS от 2 ГБ памяти с Docker и домен или поддомен (например, `cardgen.ваш-домен.ru`). Порядок — в [DEPLOY.md](DEPLOY.md).

Для публичного демо оставьте `DEMO_MODE=true` и не задавайте `LLM_API_KEY`, `YOOKASSA_SHOP_ID`, `TELEGRAM_BOT_TOKEN` и `SMTP_HOST`. Иначе посетители будут тратить ваши деньги на нейросеть, а коды входа уйдут на чужие адреса. Демо-данные можно сбрасывать раз в сутки через cron: `docker compose down -v && docker compose up -d`.
