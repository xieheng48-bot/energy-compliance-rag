from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.users import setup_initial_admin


def _login(client, username, password):
    return client.post("/api/auth/login", json={"username": username, "password": password})


def _admin_headers(client):
    r = _login(client, "admin", "Admin@12345")
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_setup_status_and_guard():
    with TestClient(app) as client:
        status = client.get("/api/auth/setup-status").json()
        assert status["needs_setup"] is False
        assert status["organization_name"]
    # setup is not allowed after initialization
    try:
        setup_initial_admin("another", "StrongPass1")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_user_management_and_rbac():
    with TestClient(app) as client:
        admin = _admin_headers(client)
        created = client.post(
            "/api/users",
            headers=admin,
            json={"username": "editor01", "password": "EditorPass1", "display_name": "安全部编辑", "role": "editor"},
        )
        assert created.status_code == 200, created.text
        uid = created.json()["user"]["id"]

        # editor can login and ask, but cannot manage users
        er = _login(client, "editor01", "EditorPass1")
        assert er.status_code == 200
        editor = {"Authorization": f"Bearer {er.json()['access_token']}"}
        assert client.get("/api/users", headers=editor).status_code == 403
        assert client.post("/api/qa/ask", headers=editor, json={"question": "两票三制是什么？"}).status_code == 200

        # create a viewer and verify read-only
        created_v = client.post(
            "/api/users",
            headers=admin,
            json={"username": "viewer01", "password": "ViewerPass1", "role": "viewer"},
        )
        assert created_v.status_code == 200, created_v.text
        vr = _login(client, "viewer01", "ViewerPass1")
        viewer = {"Authorization": f"Bearer {vr.json()['access_token']}"}
        assert client.post(
            "/api/documents",
            headers=viewer,
            json={
                "doc_id": "DENY-001",
                "title": "权限测试",
                "effective_date": "2026-01-01",
                "content": "### 第一条 测试\n测试内容",
            },
        ).status_code == 403

        # admin updates role and disables the test editor
        upd = client.patch(f"/api/users/{uid}", headers=admin, json={"role": "viewer", "is_active": False})
        assert upd.status_code == 200
        assert upd.json()["user"]["is_active"] is False
        assert _login(client, "editor01", "EditorPass1").status_code == 401


def test_change_password_and_lockout():
    with TestClient(app) as client:
        admin = _admin_headers(client)
        client.post(
            "/api/users",
            headers=admin,
            json={"username": "pwduser", "password": "InitPass123", "role": "viewer"},
        )
        r = _login(client, "pwduser", "InitPass123")
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        ch = client.post(
            "/api/auth/change-password",
            headers=headers,
            json={"old_password": "InitPass123", "new_password": "NewPass456"},
        )
        assert ch.status_code == 200, ch.text
        assert _login(client, "pwduser", "InitPass123").status_code == 401
        assert _login(client, "pwduser", "NewPass456").status_code == 200

        # weak password rejected
        weak = client.post(
            "/api/auth/change-password",
            headers=headers,
            json={"old_password": "NewPass456", "new_password": "12345678"},
        )
        assert weak.status_code == 400

        client.post(
            "/api/users",
            headers=admin,
            json={"username": "lockuser", "password": "LockPass123", "role": "viewer"},
        )
        for _ in range(5):
            assert _login(client, "lockuser", "WrongPass1").status_code == 401
        locked = _login(client, "lockuser", "LockPass123")
        assert locked.status_code == 429


def test_file_upload_ingest():
    with TestClient(app) as client:
        admin = _admin_headers(client)
        content = "## 第一章 总则\n### 第一条 测试条款\n进入生产区域应佩戴安全帽，并遵守现场安全管理制度。\n"
        files = {"file": ("upload-policy.md", content.encode("utf-8"), "text/markdown")}
        data = {
            "doc_id": "UPLOAD-001",
            "title": "上传测试制度",
            "doc_type": "企业制度",
            "version": "1.0",
            "effective_date": "2026-01-01",
            "status": "effective",
            "specialty": "作业安全",
            "sites": "通用",
            "source": "upload-policy.md",
        }
        resp = client.post("/api/documents/upload", headers=admin, data=data, files=files)
        assert resp.status_code == 200, resp.text
        assert resp.json()["clauses"] >= 1
        detail = client.get("/api/documents/UPLOAD-001", headers=admin)
        assert detail.status_code == 200
        assert detail.json()["clauses"][0]["clause_no"] == "第一条"
        assert client.delete("/api/documents/UPLOAD-001", headers=admin).status_code == 200
