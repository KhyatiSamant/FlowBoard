def _register(client, email="owner@acme.io", password="Password123!", full_name="Alice", org_name="Acme"):
    return client.post("/api/auth/register", json={"email": email, "password": password, "full_name": full_name, "org_name": org_name})


def test_register_and_me(client):
    res = _register(client)
    assert res.status_code == 201
    tokens = res.json()
    assert "access_token" in tokens and "refresh_token" in tokens

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    body = me.json()
    assert body["user"]["email"] == "owner@acme.io"
    assert len(body["memberships"]) == 1
    assert body["memberships"][0]["role"] == "owner"


def test_login_refresh_rotation_and_logout(client):
    _register(client)
    login = client.post("/api/auth/login", json={"email": "owner@acme.io", "password": "Password123!"})
    assert login.status_code == 200
    rt1 = login.json()["refresh_token"]

    ref = client.post("/api/auth/refresh", json={"refresh_token": rt1})
    assert ref.status_code == 200
    rt2 = ref.json()["refresh_token"]
    assert rt2 != rt1

    reuse = client.post("/api/auth/refresh", json={"refresh_token": rt1})
    assert reuse.status_code == 401

    out = client.post("/api/auth/logout", json={"refresh_token": rt2})
    assert out.status_code == 204

    after_logout = client.post("/api/auth/refresh", json={"refresh_token": rt2})
    assert after_logout.status_code == 401


def test_login_rate_limit(client):
    _register(client)
    for _ in range(10):
        r = client.post("/api/auth/login", json={"email": "owner@acme.io", "password": "wrong"})
        assert r.status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "owner@acme.io", "password": "wrong"})
    assert blocked.status_code == 429
