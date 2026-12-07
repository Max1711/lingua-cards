"""ARQ Worker: выполняет фоновые задачи из Redis.

Запуск: arq app.tasks.worker.WorkerSettings
"""
from arq.connections import RedisSettings
from app.core.config import settings
from app.tasks.scheduler import cron_jobs
from app.tasks.notifications import send_reminder, send_daily_summary
from app.tasks.scheduler import purge_deleted_accounts


def redis_settings_from_url() -> RedisSettings:
    # Простой парсинг redis://host:port/db
    url = settings.redis_url
    if url.startswith("redis://"):
        url = url[len("redis://"):]
    if "/" in url:
        host_port, db = url.rsplit("/", 1)
        db = int(db)
    else:
        host_port = url
        db = 0
    if ":" in host_port:
        host, port = host_port.split(":")
        port = int(port)
    else:
        host, port = host_port, 6379
    return RedisSettings(host=host, port=port, database=db)


class WorkerSettings:
    functions = [send_reminder, send_daily_summary, purge_deleted_accounts]
    cron_jobs = cron_jobs
    redis_settings = redis_settings_from_url()
    max_tries = 3