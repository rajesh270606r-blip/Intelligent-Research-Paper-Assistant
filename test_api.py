from conftest import register, upload


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/api/v1/health/ready").json()["database"] == "ok"


def test_login_is_required(client):
    assert client.get("/api/v1/papers").status_code == 401
    assert client.get("/api/v1/papers", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_register_login_logout(client):
    headers = register(client)
    duplicate = client.post("/api/v1/auth/register", json={"email": "STUDENT@example.com", "password": "long-test-password"})
    assert duplicate.status_code == 409
    wrong = client.post("/api/v1/auth/login", json={"email": "student@example.com", "password": "bad"})
    unknown = client.post("/api/v1/auth/login", json={"email": "ghost@example.com", "password": "bad"})
    assert wrong.status_code == unknown.status_code == 401 and wrong.json() == unknown.json()
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_login_rate_limit(client):
    codes = [
        client.post("/api/v1/auth/login", json={"email": "a@b.co", "password": "x"}).status_code
        for _ in range(12)
    ]
    assert codes[-1] == 429


def test_full_research_flow(client, sample_pdfs):
    headers = register(client)
    first, second = (upload(client, headers, path) for path in sample_pdfs)
    assert first["status"] == "ready", first["error"]
    ids = [first["id"], second["id"]]

    listing = client.get("/api/v1/papers?q=transformers&sort=title&order=asc", headers=headers).json()
    assert listing["total"] == 1 and listing["items"][0]["id"] == second["id"]
    assert client.get("/api/v1/papers/stats", headers=headers).json()["ready"] == 2

    hits = client.post("/api/v1/search", headers=headers, json={"question": "accuracy macro F1 score"}).json()
    assert hits["results"][0]["page"] == 2

    answer = client.post("/api/v1/chat", headers=headers, json={"question": "What was studied?"}).json()
    assert answer["sufficient_evidence"] and answer["rejected_claims"] == 1
    assert len(answer["statements"]) == 1 and answer["statements"][0]["citations"][0]["page"] >= 1

    summary = client.post("/api/v1/analyses/summary", headers=headers, json={"paper_id": ids[0]}).json()
    assert summary["result"]["sections"]["objective"] and not summary["cached"]
    again = client.post("/api/v1/analyses/summary", headers=headers, json={"paper_id": ids[0]}).json()
    assert again["cached"] and again["id"] == summary["id"]

    comparison = client.post("/api/v1/analyses/comparison", headers=headers, json={"paper_ids": ids}).json()
    assert len(comparison["result"]["papers"]) == 2 and len(comparison["result"]["similarities"]) == 1

    gaps = client.post("/api/v1/analyses/gaps", headers=headers, json={"paper_ids": ids}).json()["result"]
    assert [g["title"] for g in gaps["gaps"]] == ["Field validation"]  # unsupported gap dropped
    assert gaps["gaps"][0]["limitation_ids"] == ["L1", "L2"] and gaps["gaps"][0]["paper_count"] == 2

    saved = client.get("/api/v1/analyses", headers=headers).json()
    assert {row["kind"] for row in saved} == {"summary", "comparison", "gaps"}
    for row in saved:
        report = client.get(f"/api/v1/analyses/{row['id']}/report", headers=headers)
        assert report.status_code == 200 and report.text.startswith("#")

    assert client.delete(f"/api/v1/papers/{ids[0]}", headers=headers).status_code == 204
    left = client.get("/api/v1/analyses", headers=headers).json()
    assert [row["titles"] for row in left] == [[second["title"]]]
    hits = client.post("/api/v1/search", headers=headers, json={"question": "tomato leaves"}).json()
    assert all(h["paper_id"] == ids[1] for h in hits["results"])


def test_users_cannot_see_each_others_data(client, sample_pdfs):
    owner = register(client, "owner@example.com")
    other = register(client, "other@example.com")
    paper = upload(client, owner, sample_pdfs[0])
    summary = client.post("/api/v1/analyses/summary", headers=owner, json={"paper_id": paper["id"]}).json()

    for method, url, body in (
        ("get", f"/api/v1/papers/{paper['id']}", None),
        ("get", f"/api/v1/papers/{paper['id']}/chunks", None),
        ("delete", f"/api/v1/papers/{paper['id']}", None),
        ("post", "/api/v1/analyses/summary", {"paper_id": paper["id"]}),
        ("post", "/api/v1/chat", {"question": "what is it?", "paper_ids": [paper["id"]]}),
        ("get", f"/api/v1/analyses/{summary['id']}", None),
        ("get", f"/api/v1/analyses/{summary['id']}/report", None),
    ):
        response = client.request(method, url, headers=other, **({"json": body} if body else {}))
        assert response.status_code == 404, url
    assert client.post("/api/v1/search", headers=other, json={"question": "tomato"}).json()["results"] == []
    client.fake.calls.clear()
    answer = client.post("/api/v1/chat", headers=other, json={"question": "tomato leaves?"}).json()
    assert not answer["sufficient_evidence"] and client.fake.calls == []  # no evidence, no AI call


def test_upload_validation(client, sample_pdfs):
    headers = register(client)

    def send(name, data):
        return client.post("/api/v1/papers", headers=headers, files={"file": (name, data)}).status_code

    assert send("notes.txt", b"hi") == 422
    assert send("fake.pdf", b"MZ executable") == 422
    assert send("big.pdf", b"%PDF-" + b"0" * (2 * 1024 * 1024 + 10)) == 413
    assert send("huge.pdf", b"%PDF-" + b"0" * (4 * 1024 * 1024)) == 413
    assert send("../../evil.pdf", sample_pdfs[0].read_bytes()) == 202
    assert send("copy.pdf", sample_pdfs[0].read_bytes()) == 409
    assert client.get("/api/v1/papers", headers=headers).json()["items"][0]["filename"] == "evil.pdf"


def test_corrupt_pdf_is_marked_failed_and_can_be_retried(client, tmp_path):
    headers = register(client)
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.7\nnothing useful")
    paper = upload(client, headers, path)
    assert paper["status"] == "failed" and paper["error"]
    assert upload(client, headers, path)["status"] == "failed"
    assert client.post("/api/v1/analyses/summary", headers=headers, json={"paper_id": paper["id"]}).status_code == 404


def test_bad_input_is_rejected(client):
    headers = register(client)
    assert client.post("/api/v1/chat", headers=headers, json={"question": " "}).status_code == 422
    assert client.post("/api/v1/analyses/comparison", headers=headers, json={"paper_ids": []}).status_code == 422
    assert client.get("/api/v1/papers?sort=password_hash", headers=headers).status_code == 422
