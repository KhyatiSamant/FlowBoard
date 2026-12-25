import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from alembic import command
from alembic.config import Config
from app.core.config import settings
from app.core.redis import get_redis
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def run_migrations():
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", settings.MIGRATION_DATABASE_URL)
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
def clean_state():
    eng = create_engine(settings.MIGRATION_DATABASE_URL)
    with eng.begin() as conn:
        conn.execute(text("TRUNCATE comments, tasks, projects, invites, memberships, users, organizations CASCADE"))
    get_redis().flushdb()


@pytest.fixture()
def client():
    return TestClient(app)
