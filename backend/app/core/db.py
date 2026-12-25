import uuid
from contextlib import contextmanager
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def set_rls_context(db: Session, org_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None) -> None:
    if org_id is not None:
        db.execute(text("SELECT set_config('app.current_org', :org_id, true)"), {"org_id": str(org_id)})
    else:
        db.execute(text("SELECT set_config('app.current_org', '', true)"))
    if user_id is not None:
        db.execute(text("SELECT set_config('app.current_user', :user_id, true)"), {"user_id": str(user_id)})
    else:
        db.execute(text("SELECT set_config('app.current_user', '', true)"))


@contextmanager
def get_db_session(org_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None):
    db = SessionLocal()
    try:
        set_rls_context(db, org_id=org_id, user_id=user_id)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
