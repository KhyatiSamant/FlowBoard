import logging
from datetime import datetime, timedelta, timezone
from app.core.db import get_db_session, set_rls_context
from app.models import Comment, Organization, Task
from app.tasks.celery_app import celery_app

logger = logging.getLogger("flowboard.tasks")


@celery_app.task(name="app.tasks.jobs.send_invite_email")
def send_invite_email(email: str, org_id: str, token: str) -> dict:
    msg = f"[INVITE EMAIL] to={email} org_id={org_id} token={token}"
    print(msg)
    logger.info(msg)
    return {"email": email, "org_id": org_id}


@celery_app.task(name="app.tasks.jobs.due_date_reminders")
def due_date_reminders() -> int:
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(hours=24)
    count = 0
    with get_db_session() as db:
        orgs = db.query(Organization).all()
        for org in orgs:
            set_rls_context(db, org_id=org.id)
            tasks = (
                db.query(Task)
                .filter(Task.status != "done", Task.due_date.is_not(None), Task.due_date <= cutoff, Task.due_date >= now)
                .all()
            )
            for t in tasks:
                print(f"[DUE REMINDER] org={org.slug} task={t.title} due={t.due_date.isoformat()}")
                count += 1
    return count


@celery_app.task(name="app.tasks.jobs.activity_digest")
def activity_digest() -> int:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    digests = 0
    with get_db_session() as db:
        orgs = db.query(Organization).all()
        for org in orgs:
            set_rls_context(db, org_id=org.id)
            task_count = db.query(Task).filter(Task.created_at >= since).count()
            comment_count = db.query(Comment).filter(Comment.created_at >= since).count()
            print(f"[ACTIVITY DIGEST] org={org.slug} new_tasks={task_count} new_comments={comment_count}")
            digests += 1
    return digests
