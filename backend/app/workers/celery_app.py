"""
workers/celery_app.py

Celery application factory with Redis as broker and backend.
Celery Beat periodic tasks are also configured here.
"""
from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "restaurantos",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=[
        "app.workers.message_tasks",
        "app.workers.reminder_tasks",
    ],
)

celery_app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    # Timezone
    timezone="UTC",
    enable_utc=True,
    # Retry behaviour
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_max_retries=3,
    # Result expiry
    result_expires=3600,
    # Worker concurrency
    worker_prefetch_multiplier=1,
)

# ─── Celery Beat periodic tasks ───────────────────────────────────────────────
celery_app.conf.beat_schedule = {
    # Poll all tenant email inboxes every 5 minutes
    "poll-reservation-emails": {
        "task": "app.workers.reminder_tasks.poll_reservation_emails",
        "schedule": 300.0,  # 300 seconds = 5 minutes
    },
    # Cleanup expired reminder tasks once per hour
    "cleanup-old-tasks": {
        "task": "app.workers.reminder_tasks.cleanup_completed_tasks",
        "schedule": crontab(minute=0),  # Top of every hour
    },
}
