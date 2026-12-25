from sqlalchemy import text
from app.core.db import SessionLocal, set_rls_context


def test_tenant_isolation_api_and_raw_sql(client):
    tok_a = client.post("/api/auth/register", json={"email": "a@orga.io", "password": "Password123!", "full_name": "User A", "org_name": "Org A"}).json()["access_token"]
    org_a = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_a}"}).json()["memberships"][0]["org_id"]

    tok_b = client.post("/api/auth/register", json={"email": "b@orgb.io", "password": "Password123!", "full_name": "User B", "org_name": "Org B"}).json()["access_token"]
    org_b = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok_b}"}).json()["memberships"][0]["org_id"]

    p_a = client.post("/api/projects", json={"name": "Secret A"}, headers={"Authorization": f"Bearer {tok_a}", "X-Org-Id": org_a}).json()
    p_b = client.post("/api/projects", json={"name": "Secret B"}, headers={"Authorization": f"Bearer {tok_b}", "X-Org-Id": org_b}).json()

    client.post(f"/api/projects/{p_a['id']}/tasks", json={"title": "Task A"}, headers={"Authorization": f"Bearer {tok_a}", "X-Org-Id": org_a})
    client.post(f"/api/projects/{p_b['id']}/tasks", json={"title": "Task B"}, headers={"Authorization": f"Bearer {tok_b}", "X-Org-Id": org_b})

    cross_api = client.get("/api/projects", headers={"Authorization": f"Bearer {tok_a}", "X-Org-Id": org_b})
    assert cross_api.status_code == 403

    db = SessionLocal()
    try:
        set_rls_context(db, org_id=org_a)
        projects_seen = db.execute(text("SELECT id::text, org_id::text, name FROM projects")).fetchall()
        tasks_seen = db.execute(text("SELECT id::text, org_id::text, title FROM tasks")).fetchall()
        assert len(projects_seen) == 1
        assert projects_seen[0].org_id == org_a
        assert projects_seen[0].name == "Secret A"
        assert len(tasks_seen) == 1
        assert tasks_seen[0].org_id == org_a
        assert tasks_seen[0].title == "Task A"

        set_rls_context(db, org_id=None, user_id=None)
        assert db.execute(text("SELECT count(*) FROM projects")).scalar() == 0
        assert db.execute(text("SELECT count(*) FROM tasks")).scalar() == 0
    finally:
        db.close()
