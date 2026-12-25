from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery("flowboard", broker=settings.CELERY_BROKER_URL, include=["app.tasks.jobs"])
celery_app.conf.timezone = "UTC"
celery_app.conf.beat_schedule = {
    "due-date-reminders-hourly": {
        "task": "app.tasks.jobs.due_date_reminders",
        "schedule": crontab(minute=0),
    },
    "activity-digest-daily": {
        "task": "app.tasks.jobs.activity_digest",
        "schedule": crontab(hour=8, minute=0),
    },
}
