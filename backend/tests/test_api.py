from __future__ import annotations

import base64
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _test_settings(tmp_path: Path) -> Settings:
    return Settings(
        server_name="hryalabs",
        admin_user="operator",
        admin_pass="s3cret-pass",
        session_secret="unit-test-secret",
        session_ttl_seconds=3600,
        cookie_secure=False,
        poll_interval_seconds=3.0,
        host_proc_path=str(tmp_path / "proc"),
        host_sys_path=str(tmp_path / "sys"),
        nas_mount_path=str(tmp_path),
        nas_host_label="/srv/nas",
        docker_base_url="unix:///nonexistent-docker.sock",
        telegram_bot_token="",
        telegram_chat_id="",
        alert_ram_threshold=90.0,
        alert_cooldown_seconds=300,
        alert_ignore_containers=frozenset(),
        static_dir=tmp_path / "static",
    )


def test_health_endpoint_is_public(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path), start_poller=False)
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "server_name": "hryalabs"}


def test_metrics_requires_authentication(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path), start_poller=False)
    with TestClient(app) as client:
        assert client.get("/api/metrics").status_code == 401
        assert client.get("/api/auth/me").status_code == 401


def test_cookie_login_flow_and_metrics_snapshot(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path), start_poller=False)
    with TestClient(app) as client:
        bad = client.post("/api/auth/login", json={"username": "operator", "password": "wrong"})
        assert bad.status_code == 401

        ok = client.post("/api/auth/login", json={"username": "operator", "password": "s3cret-pass"})
        assert ok.status_code == 200
        assert ok.json() == {"authenticated": True, "username": "operator"}

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["username"] == "operator"

        metrics = client.get("/api/metrics")
        assert metrics.status_code == 200
        body = metrics.json()
        assert body["hostname"] == "hryalabs"
        assert "1m" in body["host"]["cpu"]["load_avg"]
        assert body["storage"]["host_path"] == "/srv/nas"
        assert len(body["history"]) >= 1

        logout = client.post("/api/auth/logout")
        assert logout.status_code == 200
        assert client.get("/api/auth/me").status_code == 401


def test_basic_auth_fallback_and_sse_stream(tmp_path: Path) -> None:
    app = create_app(_test_settings(tmp_path), start_poller=False)
    token = base64.b64encode(b"operator:s3cret-pass").decode("ascii")
    headers = {"Authorization": f"Basic {token}"}

    with TestClient(app) as client:
        resp = client.get("/api/metrics", headers=headers)
        assert resp.status_code == 200

        with client.stream("GET", "/api/stream", headers=headers) as stream:
            assert stream.status_code == 200
            assert stream.headers["content-type"].startswith("text/event-stream")
            assert stream.headers["x-accel-buffering"] == "no"
            lines = []
            for line in stream.iter_lines():
                lines.append(line)
                if line.startswith("data: "):
                    break
            assert any(line == "event: metrics" for line in lines)
            assert any('"hostname":"hryalabs"' in line for line in lines)


def test_pwa_manifest_and_service_worker_headers(tmp_path: Path) -> None:
    static_dir = tmp_path / "static"
    static_dir.mkdir(parents=True)
    (static_dir / "manifest.webmanifest").write_text('{"name":"hryawatch"}', encoding="utf-8")
    (static_dir / "sw.js").write_text("self.addEventListener('fetch', () => {});", encoding="utf-8")

    app = create_app(_test_settings(tmp_path), start_poller=False)
    with TestClient(app) as client:
        manifest = client.get("/manifest.webmanifest")
        assert manifest.status_code == 200
        assert "application/manifest+json" in manifest.headers["content-type"]
        assert manifest.headers.get("cache-control") == "no-cache"

        sw = client.get("/sw.js")
        assert sw.status_code == 200
        assert sw.headers.get("cache-control") == "no-cache"

