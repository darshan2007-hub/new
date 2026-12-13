"""Tests for Customs Broker dashboard scoping, document review, and Record LEO flow."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from fastapi.testclient import TestClient

from app.api import create_app, get_data_loader, get_ecosystem_service
from app.data_loader import LogisticsDataLoader
from app.ecosystem.ecosystem_schemas import (
    AssignedProviderSlot,
    ProviderAccount,
    ProviderCategory,
    RegisteredUserRecord,
    VerificationStatusEnum,
)
from app.ecosystem.ecosystem_service import _hash_password


def _build_client(tmp_path: Path, monkeypatch) -> TestClient:
    monkeypatch.setenv("USER_AUTH_SECRET", "customs-leo-test-secret-0123456789")
    monkeypatch.setenv("APP_ENV", "development")
    loader = LogisticsDataLoader(backend="json", state_dir=tmp_path / "state")
    app = create_app()
    app.dependency_overrides[get_data_loader] = lambda: loader
    return TestClient(app)


def _provision_user(
    client: TestClient,
    *,
    role: str,
    category: ProviderCategory | None,
    email: str,
    company: str,
) -> tuple[Dict[str, str], str]:
    loader = client.app.dependency_overrides[get_data_loader]()
    svc = get_ecosystem_service(data_loader=loader)
    state = svc._load_state()
    pw_hash, pw_salt = _hash_password("Password123!")
    user_id = f"USR-{role[:3].upper()}-{len(state.users)+1}"
    provider_id = None
    if category is not None:
        provider_id = f"PRV-{role[:3].upper()}-{len(state.providers)+1}"
        state.providers.append(
            ProviderAccount(
                provider_id=provider_id,
                user_id=user_id,
                role=role,
                company_name=company,
                logo_initials="LC",
                category=category,
                location="Chennai",
                country="India",
                latitude=13.0827,
                longitude=80.2707,
                services_offered=[category.value],
                supported_modes=["SEA_FREIGHT"],
                operating_regions=["Chennai Port (INMAA)", "Port of Hamburg (DEHAM)"],
                trade_lanes=["INMAA -> DEHAM"],
                supported_cargo_types=["Agricultural & Food Products", "General Cargo"],
                contact_name=company,
                contact_email=email,
                contact_phone="",
                verification_status=VerificationStatusEnum.VERIFIED,
                is_available=True,
            )
        )
    state.users.append(
        RegisteredUserRecord(
            user_id=user_id,
            email=email,
            password_hash=pw_hash,
            password_salt=pw_salt,
            name=company,
            company=company,
            role=role,
            provider_id=provider_id,
        )
    )
    svc._save_state(state)
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['token']}"}, user_id


def test_customs_broker_leo_flow_permissions_and_idempotency(
    tmp_path: Path, monkeypatch
) -> None:
    client = _build_client(tmp_path, monkeypatch)

    exp_h, _ = _provision_user(
        client, role="exporter", category=None, email="exp@leo.com", company="Nilgiri Exports"
    )
    ff_h, ff_id = _provision_user(
        client,
        role="freight_forwarder",
        category=ProviderCategory.FREIGHT_FORWARDER,
        email="ff@leo.com",
        company="Coromandel FF",
    )
    cha_h, cha_id = _provision_user(
        client,
        role="customs_broker",
        category=ProviderCategory.CUSTOMS_BROKER,
        email="cha@leo.com",
        company="Deccan CHA",
    )
    unassigned_cha_h, _ = _provision_user(
        client,
        role="customs_broker",
        category=ProviderCategory.CUSTOMS_BROKER,
        email="cha2@leo.com",
        company="Other CHA",
    )
    tr_h, _ = _provision_user(
        client,
        role="transporter",
        category=ProviderCategory.TRANSPORTER,
        email="tr@leo.com",
        company="Kaveri Transport",
    )

    shp_resp = client.post(
        "/api/v1/ecosystem/shipments",
        headers=exp_h,
        json={
            "shipment_name": "LEO Pepper Lot",
            "cargo_name": "Black Pepper",
            "cargo_type": "Agricultural & Food Products",
            "origin": "Chennai, India",
            "destination": "Hamburg, Germany",
            "origin_port": "Chennai Port (INMAA)",
            "destination_port": "Port of Hamburg (DEHAM)",
            "transport_mode": "SEA_FREIGHT",
            "gross_weight_kg": 4000,
        },
    )
    assert shp_resp.status_code == 201
    shipment_id = shp_resp.json()["shipment_id"]

    # Assign FF and CHA to shipment
    loader = client.app.dependency_overrides[get_data_loader]()
    svc = get_ecosystem_service(data_loader=loader)
    state = svc._load_state()
    shp = svc._find_shipment(state, shipment_id)
    for prv in state.providers:
        if prv.user_id in {ff_id, cha_id}:
            shp.assigned_providers[prv.category.value] = AssignedProviderSlot(
                category=prv.category,
                provider_id=prv.provider_id,
                provider_user_id=prv.user_id,
                company_name=prv.company_name,
                assigned_by=shp.exporter_id,
            )
    svc._save_state(state)

    # Create broker LEO task + dependent forwarder loading task
    t_leo = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={
            "title": "Shipping bill and export clearance (obtain LEO)",
            "assigned_role": "customs_broker",
            "priority": "High",
            "due_date": "2026-12-20",
        },
    )
    assert t_leo.status_code == 201
    leo_task_id = t_leo.json()["task_id"]

    t_load = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        headers=exp_h,
        json={
            "title": "Load, bill of lading, departure",
            "assigned_role": "freight_forwarder",
            "priority": "High",
            "due_date": "2026-12-22",
        },
    )
    assert t_load.status_code == 201
    load_task_id = t_load.json()["task_id"]

    # Unassigned broker cannot see shipment in overview
    ov_unassigned = client.get("/api/v1/ecosystem/overview", headers=unassigned_cha_h)
    assert ov_unassigned.status_code == 200
    assert all(s["shipment_id"] != shipment_id for s in ov_unassigned.json()["shipments"])

    # Exporter uploads packing list; broker approves it
    up = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        headers=exp_h,
        files={"file": ("packing_list.pdf", b"%PDF-1.4 packing list", "application/pdf")},
        data={"document_type": "packing_list"},
    )
    assert up.status_code == 201
    doc_id = up.json()["document_id"]

    rev = client.post(
        f"/api/v1/ecosystem/documents/{doc_id}/review",
        headers=cha_h,
        json={"status": "APPROVED", "review_note": "Packing list verified"},
    )
    assert rev.status_code == 200

    # Non-brokers cannot record LEO
    for bad_h in (ff_h, tr_h, exp_h, unassigned_cha_h):
        bad_leo = client.post(
            f"/api/v1/ecosystem/shipments/{shipment_id}/customs/leo",
            headers=bad_h,
            json={
                "leo_reference_number": "LEO-2026-777",
                "leo_date": "2026-12-18",
                "leo_proof_document_id": doc_id,
            },
        )
        assert bad_leo.status_code == 403

    # Missing reference/proof fails with 422
    bad_payload = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/customs/leo",
        headers=cha_h,
        json={"leo_reference_number": "", "leo_date": "2026-12-18", "leo_proof_document_id": doc_id},
    )
    assert bad_payload.status_code == 422

    # Assigned broker records LEO -> completes LEO task, unlocks loading task, notifies forwarder once
    ok_leo = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/customs/leo",
        headers=cha_h,
        json={
            "leo_reference_number": "LEO-2026-777",
            "leo_date": "2026-12-18",
            "leo_proof_document_id": doc_id,
            "shipping_bill_number": "SB-9911",
        },
    )
    assert ok_leo.status_code == 200, ok_leo.text
    assert ok_leo.json()["leo_reference_number"] == "LEO-2026-777"
    assert ok_leo.json()["status"] == "LEO granted"

    # Recording same LEO twice is idempotent (no duplicate notification)
    ok_leo_2 = client.post(
        f"/api/v1/ecosystem/shipments/{shipment_id}/customs/leo",
        headers=cha_h,
        json={
            "leo_reference_number": "LEO-2026-777",
            "leo_date": "2026-12-18",
            "leo_proof_document_id": doc_id,
        },
    )
    assert ok_leo_2.status_code == 200

    ov_ff = client.get("/api/v1/ecosystem/overview", headers=ff_h).json()
    leo_notifs = [
        n
        for n in ov_ff["notifications"]
        if n["shipment_id"] == shipment_id and n["category"] == "leo_granted"
    ]
    assert len(leo_notifs) == 1

    # Forwarder's loading task is now unlocked and can be completed
    comp_load = client.patch(
        f"/api/v1/ecosystem/tasks/{load_task_id}",
        headers=ff_h,
        json={"status": "Completed"},
    )
    assert comp_load.status_code == 200
