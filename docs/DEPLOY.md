# Запуск на сервере

## Что нужно

- VPS с Ubuntu 22.04 / 24.04, от 2 ГБ памяти и 20 ГБ диска (400–700 ₽ в месяц у российских хостингов).
- Домен, A-запись которого указывает на IP сервера.
- Docker и Docker Compose: `curl -fsSL https://get.docker.com | sh`.

## Первый запуск

```bash
git clone https://github.com/SetchatkaGlaza/cardgen.git && cd cardgen
cp .env.example .env
nano .env
```

Обязательно заполните:

```env
PUBLIC_URL=https://ваш-домен
JWT_SECRET=...            # openssl rand -hex 32
POSTGRES_PASSWORD=...     # openssl rand -hex 16
```

```bash
docker compose up -d --build
docker compose ps          # все сервисы Up, api — healthy
curl -s localhost/api/health
```

Сборка фронтенда занимает 2–4 минуты. Сервис отвечает на 80-м порту.

## HTTPS

Проще всего поставить перед nginx [Caddy](https://caddyserver.com/) — он сам получает и продлевает сертификат Let's Encrypt.

1. В `.env` перенесите nginx на внутренний порт и включите secure-cookie:

```env
HTTP_PORT=8080
COOKIE_SECURE=true
```

2. Установите Caddy (`apt install caddy`) и замените `/etc/caddy/Caddyfile`:

```
ваш-домен {
    reverse_proxy 127.0.0.1:8080 {
        flush_interval -1
    }
}
```

`flush_interval -1` нужен для потоковой генерации: без него текст придёт целиком в конце, а не по словам.

3. `systemctl reload caddy && docker compose up -d`.

Вместо Caddy подойдёт certbot с nginx на хосте или Traefik. Главное — не буферизовать ответы `text/event-stream`.

## Боевой режим

Подключите нейросеть, ЮKassa, Telegram и почту по [INTEGRATIONS.md](INTEGRATIONS.md), затем:

```env
DEMO_MODE=false
DEMO_SEED=false
ADMIN_EMAILS=you@ваш-домен
```

```bash
docker compose down -v    # только при первом переходе: удалит демо-данные вместе с базой
docker compose up -d
```

В кабинете ЮKassa укажите адрес уведомлений `https://ваш-домен/api/billing/webhook`.

## Бэкапы

База — в томе `pgdata`, файлы пакетов Excel — в томе `appdata`. Ежедневный дамп базы через cron:

```bash
mkdir -p /root/backups
crontab -e
```

```
30 3 * * * cd /root/cardgen && docker compose exec -T postgres pg_dump -U cardgen cardgen | gzip > /root/backups/cardgen-$(date +\%F).sql.gz && find /root/backups -name '*.sql.gz' -mtime +14 -delete
```

Восстановление:

```bash
gunzip -c /root/backups/cardgen-2026-12-01.sql.gz | docker compose exec -T postgres psql -U cardgen cardgen
```

Журнал кредитов и платежи — источник правды для денег. Храните копии бэкапов вне сервера.

## Обновление

```bash
git pull
docker compose up -d --build
```

Таблицы, которых ещё нет, создаются при старте API. Перед обновлением с изменением схемы сделайте дамп базы.

## Логи и проверка

```bash
docker compose logs -f api worker      # генерации, платежи, вебхуки, пакеты
docker compose logs --tail 100 nginx
```

Что проверить после запуска:

1. Вход по коду: письмо приходит, код подходит.
2. Генерация: текст печатается по словам, а не появляется целиком.
3. Покупка тарифа тестовой картой: генерации начислены, письмо с чеком пришло.
4. «Админка → Вебхуки ЮKassa»: уведомление записано, статус «обработан».
5. «Пакет Excel»: шаблон скачивается, файл на 3–5 строк обрабатывается.

## Масштабирование

- **Больше пакетов одновременно:** `docker compose up -d --scale worker=3` и `BATCH_CONCURRENCY` (строк параллельно в одном пакете). Упирается в лимиты API нейросети.
- **Больше пользователей:** API без состояния, его можно запустить в нескольких копиях за nginx. Сессии в cookie, очередь в Redis, данные в PostgreSQL.
- **Внешний PostgreSQL** (managed): в `docker-compose.yml` замените строку `DATABASE_URL` в блоке `x-backend-env` на адрес вашей базы (`postgresql+asyncpg://…`), уберите сервис `postgres` и зависимости от него.
