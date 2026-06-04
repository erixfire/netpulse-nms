from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "netpulse",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.core.tasks.polling",
        "app.core.tasks.discovery",
        "app.core.tasks.alerting",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Manila",
    enable_utc=True,
    task_track_started=True,
    worker_prefetch_multiplier=4,
)

celery_app.conf.beat_schedule = {
    "poll-all-devices": {
        "task": "app.core.tasks.polling.poll_all_devices",
        "schedule": settings.POLL_INTERVAL,
    },
    "check-alerts": {
        "task": "app.core.tasks.alerting.evaluate_all_alerts",
        "schedule": settings.POLL_INTERVAL,
    },
    "auto-discovery-hourly": {
        "task": "app.core.tasks.discovery.run_scheduled_discovery",
        "schedule": crontab(minute=0),  # every hour
    },
}
