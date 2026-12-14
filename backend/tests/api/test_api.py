import json


def up(client, headers, path, role="manager", **form):
    with open(path, "rb") as f:
        return client.post("/api/v1/documents/upload", headers=headers[role], data=form,
                           files=[("files", (path.name, f))])


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["vector_store"]["ok"] and r.json()["system_memory_total_gb"] > 0


def test_auth_required(client, headers):
    assert client.get("/api/v1/documents").status_code == 401
    assert client.get("/api/v1/documents", headers={"X-API-Key": "nope"}).status_code == 401
    assert client.post("/api/v1/search", json={"query": "x"}).status_code == 401


def test_upload_role_enforced(client, headers, samples):
    assert up(client, headers, samples / "sales_q3.csv", role="viewer").status_code == 403


def test_upload_sidecar_status_duplicate_and_details(client, headers, samples):
    with open(samples / "metadata.json", "rb") as m, open(samples / "sales_q3.csv", "rb") as f:
        r = client.post("/api/v1/documents/upload", headers=headers["manager"],
                        files=[("files", ("sales_q3.csv", f)), ("metadata_file", ("metadata.json", m))])
    assert r.status_code == 202, r.text
    res = r.json()["results"][0]
    assert res["status"] == "queued"
    doc_id = res["document_id"]
    st = client.get(f"/api/v1/ingestion/status/{doc_id}", headers=headers["analyst"]).json()
    assert st["status"] == "completed" and st["chunk_count"] >= 1
    d = client.get(f"/api/v1/documents/{doc_id}", headers=headers["analyst"]).json()
    assert d["department"] == "sales" and d["access_tier"] == 2 and d["metadata_source"] == "sidecar"
    assert d["chunks"][0]["metadata"]["document_id"] == doc_id
    again = up(client, headers, samples / "sales_q3.csv").json()
    assert again["duplicates"] == 1 and again["accepted"] == 0


def test_rejects_bad_files(client, headers, tmp_path):
    bad = tmp_path / "x.pdf"; bad.write_text("not pdf")
    empty = tmp_path / "e.md"; empty.write_bytes(b"")
    corrupt = tmp_path / "c.pdf"; corrupt.write_bytes(b"%PDF-1.4\n garbage")
    for p, expect_status in ((bad, "rejected"), (empty, "rejected")):
        assert up(client, headers, p).json()["results"][0]["status"] == expect_status
    r = up(client, headers, corrupt).json()["results"][0]
    assert r["status"] == "queued"  # passes magic-byte check; fails at extraction
    st = client.get(f"/api/v1/ingestion/status/{r['document_id']}", headers=headers["manager"]).json()
    assert st["status"] == "failed" and "PDF" in st["error"]


def test_invalid_metadata_rejected_and_tier_above_clearance(client, headers, tmp_path):
    p = tmp_path / "m1.md"; p.write_text("# T\n\nSome content about unique topic zebra crossing.")
    r = up(client, headers, p, access_tier="9").json()["results"][0]
    assert r["status"] == "rejected" and "access_tier" in r["message"]
    r = up(client, headers, p, access_tier="4").json()["results"][0]  # manager clearance is 3
    assert r["status"] == "rejected" and "clearance" in r["message"]


def test_search_tier_enforcement(client, headers, tmp_path):
    secret = tmp_path / "secret.md"; secret.write_text("# Plan\n\nThe zebraquartz acquisition target is confidential.")
    public = tmp_path / "public.md"; public.write_text("# Notice\n\nThe zebraquartz cafeteria menu is public today.")
    up(client, headers, secret, access_tier="3", department="legal", document_date="2025-06-01")
    up(client, headers, public, access_tier="1", department="legal", document_date="2025-06-01")
    body = {"query": "zebraquartz", "top_k": 10}
    viewer = client.post("/api/v1/search", headers=headers["viewer"], json=body).json()
    assert viewer["effective_max_tier"] == 1 and {h["access_tier"] for h in viewer["results"]} == {1}
    # a client asking for a higher tier must NOT widen access
    sneaky = client.post("/api/v1/search", headers=headers["viewer"], json={**body, "max_tier": 4}).json()
    assert sneaky["effective_max_tier"] == 1 and all(h["access_tier"] == 1 for h in sneaky["results"])
    mgr = client.post("/api/v1/search", headers=headers["manager"], json=body).json()
    assert {h["access_tier"] for h in mgr["results"]} >= {1, 3}
    assert all("similarity" in h and h["filename"] for h in mgr["results"])
    lowered = client.post("/api/v1/search", headers=headers["manager"], json={**body, "max_tier": 1}).json()
    assert {h["access_tier"] for h in lowered["results"]} == {1}
    sid = next(h["document_id"] for h in mgr["results"] if h["access_tier"] == 3)
    assert client.get(f"/api/v1/documents/{sid}", headers=headers["viewer"]).status_code == 404
    ids = [d["document_id"] for d in client.get("/api/v1/documents?limit=200", headers=headers["viewer"]).json()["items"]]
    assert sid not in ids


def test_search_filters_and_validation(client, headers):
    base = {"query": "zebraquartz", "top_k": 10}
    r = client.post("/api/v1/search", headers=headers["admin"], json={**base, "departments": ["nonexistent"]}).json()
    assert r["count"] == 0
    r = client.post("/api/v1/search", headers=headers["admin"],
                    json={**base, "departments": ["legal"], "date_from": "2025-05-01", "date_to": "2025-07-01", "top_k": 1}).json()
    assert r["count"] == 1
    r = client.post("/api/v1/search", headers=headers["admin"], json={**base, "date_from": "2026-01-01", "date_to": "2025-01-01"})
    assert r.status_code == 422
    assert client.post("/api/v1/search", headers=headers["admin"], json={"query": ""}).status_code == 422
    assert client.post("/api/v1/search", headers=headers["admin"], json={**base, "top_k": 0}).status_code == 422


def test_metadata_patch_updates_vectors_and_delete(client, headers, tmp_path):
    p = tmp_path / "patch.md"; p.write_text("# Doc\n\nQuokkamarker content for patch testing purposes.")
    doc_id = up(client, headers, p, access_tier="1", department="hr").json()["results"][0]["document_id"]
    r = client.patch(f"/api/v1/documents/{doc_id}/metadata", headers=headers["manager"], json={"department": "finance", "access_tier": 2})
    assert r.status_code == 200 and r.json()["vectors_updated"] >= 1
    assert client.patch(f"/api/v1/documents/{doc_id}/metadata", headers=headers["manager"], json={"access_tier": 4}).status_code == 403
    hits = client.post("/api/v1/search", headers=headers["viewer"], json={"query": "quokkamarker"}).json()["results"]
    assert doc_id not in {h["document_id"] for h in hits}  # now tier 2 -> hidden from viewer
    hits = client.post("/api/v1/search", headers=headers["analyst"], json={"query": "quokkamarker", "departments": ["finance"]}).json()["results"]
    assert doc_id in {h["document_id"] for h in hits}
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=headers["manager"]).status_code == 403
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=headers["admin"]).status_code == 204
    assert client.get(f"/api/v1/documents/{doc_id}", headers=headers["admin"]).status_code == 404
    hits = client.post("/api/v1/search", headers=headers["admin"], json={"query": "quokkamarker"}).json()["results"]
    assert doc_id not in {h["document_id"] for h in hits}


def test_multi_file_batch_and_dashboard(client, headers, samples):
    files = [("files", (n, open(samples / n, "rb"))) for n in ("employee_handbook.md", "security_policy.pdf")]
    r = client.post("/api/v1/documents/upload", headers=headers["admin"], files=files,
                    data={"department": "operations", "access_tier": "2"})
    assert r.json()["accepted"] == 2
    d = client.get("/api/v1/analytics/dashboard", headers=headers["admin"]).json()
    t = d["totals"]
    assert t["completed"] >= 3 and t["chunks"] <= d["vector_db"]["vectors"]
    assert d["vector_db"]["distance_metric"] == "cosine" and d["recent_activity"]
    assert client.get("/api/v1/metadata/summary", headers=headers["viewer"]).json()["your_clearance"] == 1
    assert client.get("/api/v1/system/config", headers=headers["viewer"]).status_code == 200


def test_benchmark_endpoints_auth(client, headers):
    assert client.post("/api/v1/benchmark/run", headers=headers["manager"], json={}).status_code == 403
    assert client.post("/api/v1/benchmark/run", headers=headers["admin"], json={"batch_sizes": [0]}).status_code == 422
    assert client.get("/api/v1/benchmark/results/nope", headers=headers["admin"]).status_code == 404
