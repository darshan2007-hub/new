"""Tests for n8n Cloud shipment automation trigger, validation blocking, and error handling."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader
from app.data_loader import LogisticsDataLoader


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "n8n-shipment-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("N8N_ENABLED", "true")
    monkeypatch.setenv("N8N_SHIPMENT_WEBHOOK_URL", "https://example.n8n.test/webhook/shipment-update")
    monkeypatch.setenv("N8N_ERROR_WEBHOOK_URL", "https://example.n8n.test/webhook/error-notification")
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "test-webhook-secret-xyz")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def _register_exporter_and_shipment(client: TestClient) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Exporter N8N",
            "company": "Nilgiri Exports",
            "email": "exp-n8n@nilgiri.com",
            "password": "Password123!",
            "role": "exporter",
        },
    )
    assert reg.status_code == 201
    hdrs = {"Authorization": f"Bearer {reg.json()['token']}"}
    shp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=hdrs,
        json={
            "shipment_name": "N8N Test Lot",
            "cargo_name": "Pepper",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
        },
    )
    assert shp.status_code == 201
    return hdrs, shp.json()["shipment_id"]


def test_missing_and_invalid_shipment_stops_operation_and_reports_error(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)
    hdrs, _ = _register_exporter_and_shipment(client)

    called_urls: list[str] = []

    class _FakeResp:
        status_code = 200
        content = b'{"ok":true}'

        def json(self):
            return {"ok": True}

    def _fake_post(self, url, **kwargs):
        called_urls.append(str(url))
        return _FakeResp()

    import httpx

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    # Missing shipmentId -> blocked_validation, error forwarded to error webhook, NOT shipment-update
    res_missing = client.post(
        "/api/v1/automation/shipments/trigger",
        headers=hdrs,
        json={"action": "shipment_update", "module": "shipments", "category": "shipment_update"},
    )
    assert res_missing.status_code == 200
    body = res_missing.json()
    assert body["status"] == "blocked_validation"
    assert body["error_report"]["category"] == "missing_shipment_id"
    assert "https://example.n8n.test/webhook/shipment-update" not in called_urls
    assert "https://example.n8n.test/webhook/error-notification" in called_urls

    # Unknown shipmentId -> blocked_validation (shipment_not_found)
    res_unknown = client.post(
        "/api/v1/automation/shipments/trigger",
        headers=hdrs,
        json={
            "shipmentId": "SHP-DOES-NOT-EXIST",
            "action": "shipment_update",
            "module": "shipments",
            "category": "shipment_update",
        },
    )
    assert res_unknown.status_code == 200
    assert res_unknown.json()["status"] == "blocked_validation"
    assert res_unknown.json()["error_report"]["category"] == "shipment_not_found"


def test_valid_shipment_sends_required_payload_and_x_webhook_secret(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)
    hdrs, shipment_id = _register_exporter_and_shipment(client)

    captured: dict = {}

    class _FakeResp:
        status_code = 200
        content = b'{"workflow":"shipment-update","delivered":true}'

        def json(self):
            return {"workflow": "shipment-update", "delivered": True}

    def _fake_post(self, url, **kwargs):
        captured["url"] = str(url)
        captured["headers"] = dict(kwargs.get("headers") or {})
        captured["content"] = kwargs.get("content")
        return _FakeResp()

    import httpx
    import json

    monkeypatch.setattr(httpx.Client, "post", _fake_post)

    res = client.post(
        "/api/v1/automation/shipments/trigger",
        headers=hdrs,
        json={
            "shipmentId": shipment_id,
            "action": "shipment_update",
            "module": "shipments",
            "category": "shipment_update",
            "event_summary": "Container gated in at Chennai Port",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "completed"
    assert data["n8n_response"]["delivered"] is True
    assert captured["url"] == "https://example.n8n.test/webhook/shipment-update"
    assert captured["headers"]["X-Webhook-Secret"] == "test-webhook-secret-xyz"
    sent = json.loads(captured["content"].decode("utf-8"))
    for key in ("shipmentId", "userId", "eventId", "action", "module", "category", "timestamp"):
        assert sent.get(key), f"Missing {key} in n8n payload"


def test_voice_command_works_for_ecosystem_shipment_and_sensitive_confirmation(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("N8N_VOICE_WEBHOOK_URL", "https://example.n8n.test/webhook/voice-command")
    client = _build_client(tmp_path, monkeypatch)
    hdrs, shipment_id = _register_exporter_and_shipment(client)

    class _FakeResp:
        status_code = 200
        content = b'{"ok":true}'

        def json(self):
            return {"ok": True}

    import httpx

    monkeypatch.setattr(httpx.Client, "post", lambda self, url, **kw: _FakeResp())

    # 1. Read-only status voice command on ecosystem shipment
    r_status = client.post(
        "/api/v1/automation/voice",
        headers=hdrs,
        json={
            "transcript": "Check shipment status",
            "shipment_id": shipment_id,
            "channels": ["in_app"],
        },
    )
    assert r_status.status_code == 200, r_status.text
    assert r_status.json()["shipment_snapshot"]["shipment_id"] == shipment_id

    # 2. Sensitive notification voice command requires explicit confirmation first
    r_sens = client.post(
        "/api/v1/automation/voice",
        headers=hdrs,
        json={
            "transcript": f"Notify customer about {shipment_id}",
            "shipment_id": shipment_id,
            "customer_email": "buyer@de.com",
            "channels": ["in_app", "gmail"],
        },
    )
    assert r_sens.status_code == 200, r_sens.text
    assert r_sens.json()["status"] == "pending_approval", r_sens.json()

    exec_id = r_sens.json()["execution_id"]
    r_confirm = client.post(
        f"/api/v1/automation/executions/{exec_id}/recover",
        headers=hdrs,
        json={"approved": True, "note": "Confirmed by exporter"},
    )
    assert r_confirm.status_code == 200, r_confirm.text
    assert r_confirm.json()["status"] in {"dispatched", "completed", "recovered"}
