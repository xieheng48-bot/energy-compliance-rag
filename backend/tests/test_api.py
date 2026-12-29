from fastapi.testclient import TestClient

from backend.app.main import app


def _client():
    return TestClient(app)


def _auth_headers(client):
    resp = client.post("/api/auth/login", json={"username": "admin", "password": "Admin@12345"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_guard():
    with _client() as client:
        assert client.get("/api/health").json()["status"] == "ok"
        assert client.get("/api/stats").status_code == 401
        bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
        assert bad.status_code == 401


def test_qa_api_and_feedback():
    with _client() as client:
        headers = _auth_headers(client)
        resp = client.post(
            "/api/qa/ask",
            headers=headers,
            json={"question": "储能电池舱出现热失控征兆怎么处置？", "site": "储能"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["mode"] in {"extractive", "llm"}
        assert data["citations"]
        trace_id = data["trace_id"]
        fb = client.post(
            f"/api/qa/{trace_id}/feedback",
            headers=headers,
            json={"rating": "helpful", "comment": "测试反馈"},
        )
        assert fb.status_code == 200


def test_documents_and_eval_api():
    with _client() as client:
        headers = _auth_headers(client)
        docs = client.get("/api/documents", headers=headers).json()["items"]
        assert any(d["doc_id"] == "ENERGY-SAFE-001" for d in docs)
        detail = client.get("/api/documents/ENERGY-SAFE-001", headers=headers).json()
        assert detail["clauses"]
        eval_resp = client.post("/api/eval/run", headers=headers, json={})
        assert eval_resp.status_code == 200, eval_resp.text
        assert eval_resp.json()["metrics"]["e2e_accuracy"] == 1.0
        stats = client.get("/api/stats", headers=headers).json()
        assert stats["documents"] >= 7
        assert stats["latest_eval"]["e2e_accuracy"] == 1.0
