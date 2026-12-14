import uuid


def new_user(client, name="Test User", pw="Sup3rSecret99"):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/signup", json={"full_name": name, "email": email, "password": pw})
    return email, pw, r


def bearer(tok):
    return {"Authorization": f"Bearer {tok}"}


def login_admin(client):
    r = client.post("/api/v1/auth/login", json={"email": "admin@test.dev", "password": "TestAdmin12345"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_signup_creates_tier1_and_ignores_tier_field(client):
    email = f"{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/v1/auth/signup", json={"full_name": "Eve", "email": email.upper(), "password": "Sup3rSecret99", "tier": 4, "role": "admin"})
    assert r.status_code == 201
    u = r.json()["user"]
    assert u["tier"] == 1 and u["role"] == "viewer" and u["email"] == email
    assert "password" not in str(r.json()).lower().replace("password_hash", "")
    me = client.get("/api/v1/auth/me", headers=bearer(r.json()["access_token"])).json()
    assert me["tier"] == 1


def test_signup_validation_and_duplicates(client):
    email, pw, r = new_user(client)
    assert client.post("/api/v1/auth/signup", json={"full_name": "X Y", "email": email, "password": pw}).status_code == 409
    base = {"full_name": "Ok Name", "email": f"{uuid.uuid4().hex[:6]}@example.com"}
    assert client.post("/api/v1/auth/signup", json={**base, "password": "short1"}).status_code == 422
    assert client.post("/api/v1/auth/signup", json={**base, "password": "onlyletterslong"}).status_code == 422
    assert client.post("/api/v1/auth/signup", json={**base, "email": "not-an-email", "password": "Sup3rSecret99"}).status_code == 422


def test_login_generic_errors_and_lockout(client):
    email, pw, _ = new_user(client)
    ok = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert ok.status_code == 200 and ok.json()["access_token"]
    wrong = client.post("/api/v1/auth/login", json={"email": email, "password": "Wrong-pass-1"})
    ghost = client.post("/api/v1/auth/login", json={"email": "ghost@example.com", "password": "Wrong-pass-1"})
    assert wrong.status_code == ghost.status_code == 401 and wrong.json() == ghost.json()
    for _ in range(5):
        client.post("/api/v1/auth/login", json={"email": email, "password": "Wrong-pass-1"})
    locked = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert locked.status_code == 429


def test_token_security(client):
    _, _, r = new_user(client)
    tok = r.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(tok + "x")).status_code == 401
    body, sig = tok.split(".")
    assert client.get("/api/v1/auth/me", headers=bearer(body + "." + sig[::-1])).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/logout", headers=bearer(tok)).status_code == 204
    assert client.get("/api/v1/auth/me", headers=bearer(tok)).status_code == 401  # revoked


def test_user_token_enforces_tiers_and_admin_promotion(client, samples):
    _, _, r = new_user(client)
    tok, uid = r.json()["access_token"], r.json()["user"]["id"]
    with open(samples / "sales_q3.csv", "rb") as f:
        assert client.post("/api/v1/documents/upload", headers=bearer(tok), files=[("files", ("s.csv", f))]).status_code == 403
    assert client.get("/api/v1/users", headers=bearer(tok)).status_code == 403
    adm = login_admin(client)
    assert any(u["id"] == uid for u in client.get("/api/v1/users", headers=bearer(adm)).json())
    p = client.patch(f"/api/v1/users/{uid}", headers=bearer(adm), json={"tier": 3})
    assert p.status_code == 200 and p.json()["role"] == "manager"
    with open(samples / "sales_q3.csv", "rb") as f:  # same token, now allowed: tier read from the DB, not the token
        r2 = client.post("/api/v1/documents/upload", headers=bearer(tok), files=[("files", ("s.csv", f))], data={"access_tier": "3", "department": "sales"})
    assert r2.status_code == 202
    me_id = client.get("/api/v1/auth/me", headers=bearer(adm)).json()["id"]
    assert client.patch(f"/api/v1/users/{me_id}", headers=bearer(adm), json={"tier": 1}).status_code == 400
    client.patch(f"/api/v1/users/{uid}", headers=bearer(adm), json={"is_active": False})
    assert client.get("/api/v1/auth/me", headers=bearer(tok)).status_code == 401  # disabled -> instantly out


def test_change_and_reset_password(client):
    email, pw, r = new_user(client)
    tok = r.json()["access_token"]
    assert client.post("/api/v1/auth/change-password", headers=bearer(tok), json={"current_password": "nope", "new_password": "Brand-new-pass1"}).status_code == 400
    assert client.post("/api/v1/auth/change-password", headers=bearer(tok), json={"current_password": pw, "new_password": "Brand-new-pass1"}).status_code == 204
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "Brand-new-pass1"}).status_code == 200
    adm = login_admin(client)
    assert client.post(f"/api/v1/users/{r.json()['user']['id']}/reset-password", headers=bearer(adm), json={"new_password": "Admin-reset-pass2"}).status_code == 204
    assert client.post("/api/v1/auth/login", json={"email": email, "password": "Admin-reset-pass2"}).status_code == 200


def test_pipeline_endpoints_and_tier_filtering(client, headers, tmp_path):
    for name, tier, word in (("pub.md", "1", "pelicanmark"), ("sec.md", "4", "pelicanmark")):
        p = tmp_path / name
        p.write_text(f"# Doc {name}\n\nThe {word} section describes pipeline mapping for {name} in detail. " * 6)
        with open(p, "rb") as f:
            client.post("/api/v1/documents/upload", headers=headers["admin"], files=[("files", (name, f))],
                        data={"access_tier": tier, "department": "ops"})
    g = client.get("/api/v1/pipeline/graph", headers=headers["viewer"]).json()
    ids = [n["id"] for n in g["nodes"]]
    assert ids == ["upload", "extract", "clean", "chunk", "embed", "store"] and len(g["edges"]) == 5
    assert g["system"]["ram_total_gb"] > 0
    assert any(n["status"] == "ok" for n in g["nodes"])
    # chunk preview + map respect tier
    pv = client.get("/api/v1/pipeline/chunk-preview", headers=headers["viewer"]).json()
    assert pv["dimensions"] == 384 and len(pv["vector_head"]) == 12 and pv["metadata"]["access_tier"] == 1
    adm_map = client.get("/api/v1/pipeline/embedding-map", headers=headers["admin"]).json()
    view_map = client.get("/api/v1/pipeline/embedding-map", headers=headers["viewer"]).json()
    assert view_map["count"] <= adm_map["count"]
    assert all(pt["access_tier"] <= 1 for pt in view_map["points"])
    assert any(pt["access_tier"] == 4 for pt in adm_map["points"])
    assert client.get("/api/v1/pipeline/graph").status_code == 401
