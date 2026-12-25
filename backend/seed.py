import uuid
from datetime import datetime, timedelta, timezone
import bcrypt
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.models import Organization, User, Membership, Project, Task, Comment


def hash_pw(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def seed() -> None:
    engine = create_engine(settings.MIGRATION_DATABASE_URL)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        if db.query(Organization).count() > 0:
            return

        org1 = Organization(id=uuid.uuid4(), name="Acme Corp", slug="acme")
        org2 = Organization(id=uuid.uuid4(), name="Globex Inc", slug="globex")
        db.add_all([org1, org2])
        db.flush()

        pw = hash_pw("Password123!")
        alice = User(id=uuid.uuid4(), email="alice@acme.io", password_hash=pw, full_name="Alice Owner")
        bob = User(id=uuid.uuid4(), email="bob@acme.io", password_hash=pw, full_name="Bob Member")
        carol = User(id=uuid.uuid4(), email="carol@globex.io", password_hash=pw, full_name="Carol Owner")
        dave = User(id=uuid.uuid4(), email="dave@globex.io", password_hash=pw, full_name="Dave Viewer")
        db.add_all([alice, bob, carol, dave])
        db.flush()

        db.execute(text("SELECT set_config('app.current_org', :o, true)"), {"o": str(org1.id)})
        db.add_all([
            Membership(org_id=org1.id, user_id=alice.id, role="owner"),
            Membership(org_id=org1.id, user_id=bob.id, role="member"),
        ])
        p1 = Project(id=uuid.uuid4(), org_id=org1.id, name="Platform Launch", description="Core SaaS rollout", created_by=alice.id)
        p2 = Project(id=uuid.uuid4(), org_id=org1.id, name="Design System", description="UI tokens and components", created_by=alice.id)
        db.add_all([p1, p2])
        db.flush()

        now = datetime.now(timezone.utc)
        t1 = Task(id=uuid.uuid4(), org_id=org1.id, project_id=p1.id, title="Setup PostgreSQL RLS", description="Enforce tenant isolation", status="done", priority="high", assignee_id=alice.id, due_date=now + timedelta(days=1), position=0)
        t2 = Task(id=uuid.uuid4(), org_id=org1.id, project_id=p1.id, title="Build Kanban Board", description="Drag and drop columns", status="in_progress", priority="high", assignee_id=bob.id, due_date=now + timedelta(days=2), position=1)
        t3 = Task(id=uuid.uuid4(), org_id=org1.id, project_id=p2.id, title="Define Tailwind Theme", description="Colors and spacing", status="todo", priority="medium", assignee_id=bob.id, due_date=now + timedelta(days=5), position=0)
        db.add_all([t1, t2, t3])
        db.flush()
        db.add(Comment(org_id=org1.id, task_id=t2.id, user_id=alice.id, body="Make sure status updates invalidate cache."))

        db.execute(text("SELECT set_config('app.current_org', :o, true)"), {"o": str(org2.id)})
        db.add_all([
            Membership(org_id=org2.id, user_id=carol.id, role="owner"),
            Membership(org_id=org2.id, user_id=dave.id, role="viewer"),
        ])
        p3 = Project(id=uuid.uuid4(), org_id=org2.id, name="Globex Portal", description="Customer portal", created_by=carol.id)
        db.add(p3)
        db.flush()
        db.add(Task(org_id=org2.id, project_id=p3.id, title="Audit Security", description="Review RBAC rules", status="todo", priority="high", assignee_id=carol.id, due_date=now + timedelta(days=1), position=0))

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
