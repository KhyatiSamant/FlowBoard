def _setup_org_with_roles(client):
    r_owner = client.post("/api/auth/register", json={"email": "owner@org.io", "password": "Password123!", "full_name": "Owner", "org_name": "OrgOne"})
    owner_token = r_owner.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {owner_token}"}).json()
    org_id = me["memberships"][0]["org_id"]

    inv_member = client.post("/api/orgs/invites", json={"email": "member@org.io", "role": "member"}, headers={"Authorization": f"Bearer {owner_token}", "X-Org-Id": org_id}).json()
    inv_viewer = client.post("/api/orgs/invites", json={"email": "viewer@org.io", "role": "viewer"}, headers={"Authorization": f"Bearer {owner_token}", "X-Org-Id": org_id}).json()

    member_token = client.post("/api/auth/accept-invite", json={"token": inv_member["token"], "password": "Password123!", "full_name": "Member"}).json()["access_token"]
    viewer_token = client.post("/api/auth/accept-invite", json={"token": inv_viewer["token"], "password": "Password123!", "full_name": "Viewer"}).json()["access_token"]

    return org_id, owner_token, member_token, viewer_token


def test_rbac_enforcement(client):
    org_id, owner_tok, member_tok, viewer_tok = _setup_org_with_roles(client)

    v_create = client.post("/api/projects", json={"name": "Blocked"}, headers={"Authorization": f"Bearer {viewer_tok}", "X-Org-Id": org_id})
    assert v_create.status_code == 403

    m_create = client.post("/api/projects", json={"name": "Allowed"}, headers={"Authorization": f"Bearer {member_tok}", "X-Org-Id": org_id})
    assert m_create.status_code == 201
    proj_id = m_create.json()["id"]

    v_list = client.get("/api/projects", headers={"Authorization": f"Bearer {viewer_tok}", "X-Org-Id": org_id})
    assert v_list.status_code == 200
    assert len(v_list.json()) == 1

    v_task = client.post(f"/api/projects/{proj_id}/tasks", json={"title": "No"}, headers={"Authorization": f"Bearer {viewer_tok}", "X-Org-Id": org_id})
    assert v_task.status_code == 403

    m_invite = client.post("/api/orgs/invites", json={"email": "x@org.io", "role": "viewer"}, headers={"Authorization": f"Bearer {member_tok}", "X-Org-Id": org_id})
    assert m_invite.status_code == 403

    m_delete = client.delete(f"/api/projects/{proj_id}", headers={"Authorization": f"Bearer {member_tok}", "X-Org-Id": org_id})
    assert m_delete.status_code == 403

    o_delete = client.delete(f"/api/projects/{proj_id}", headers={"Authorization": f"Bearer {owner_tok}", "X-Org-Id": org_id})
    assert o_delete.status_code == 204
