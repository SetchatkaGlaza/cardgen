"""Воркер arq: пакетная обработка Excel. Запуск: arq app.worker.WorkerSettings"""

from arq import cron
from arq.connections import RedisSettings

from .config import get_settings
from .db import create_all
from .services.batch import recover_stale, run_batch

JOB_TIMEOUT_MIN = 30


async def startup(ctx):
    await create_all()
    await recover_stale(JOB_TIMEOUT_MIN + 5)


async def recover(ctx):
    """Раз в 10 минут: пакет «в работе» дольше лимита задачи значит, что воркер упал посреди обработки."""
    return await recover_stale(JOB_TIMEOUT_MIN + 5)


class WorkerSettings:
    functions = [run_batch]
    cron_jobs = [cron(recover, minute=set(range(0, 60, 10)), run_at_startup=False)]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 4
    job_timeout = JOB_TIMEOUT_MIN * 60
    keep_result = 3600
