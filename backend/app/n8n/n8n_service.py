"""Reusable n8n Cloud HTTP client, webhook auth, error recovery & automation orchestrator."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from dotenv import load_dotenv
import httpx
from pydantic import BaseModel, ConfigDict

from app.data_loader import LogisticsDataLoader, RecordNotFoundError
from app.document_service import DocumentService
from app.event_service import EventService
from app.n8n.n8n_schemas import (
    ApprovalDecisionRequest,
    AutomationErrorForwardRequest,
    DocumentAutomationResponse,
    DocumentAutomationTriggerRequest,
    N8nCallbackPayload,
    N8nErrorCategory,
    N8nErrorReport,
    N8nExecutionRecord,
    N8nExecutionStatus,
    N8nWorkflowType,
    ParsedVoiceCommand,
    ShipmentAutomationTriggerRequest,
    ShipmentNotificationTriggerRequest,
    VoiceCommandRequest,
    VoiceCommandResponse,
)
from app.n8n.voice_parser import parse_voice_command_with_gemini
from app.schemas import (
    ActivityAction,
    ActivityLogRecord,
    AgentEvent,
    AgentEventPayload,
    AgentEventType,
    AgentName,
    CollaborationStatus,
    StakeholderRole,
    UpdateCategory,
    UpdateSeverity,
)
from app.update_message_builder import BuiltUpdateMessages
from app.update_service import ResolvedRecipient, UpdateService

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")
_PLACEHOLDER_MARKERS = ("YOUR_INSTANCE", "YOUR_SECURE_WEBHOOK_SECRET", "example.invalid")
_BACKEND_ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"


def _ensure_n8n_env_loaded() -> None:
    """Load backend/.env once outside pytest runs without overriding existing process env."""
    if not os.getenv("PYTEST_CURRENT_TEST") and _BACKEND_ENV_PATH.exists():
        load_dotenv(_BACKEND_ENV_PATH, override=False)


class N8nConfigurationError(RuntimeError):
    """Raised when required n8n Cloud environment variables are missing or unconfigured placeholders."""


class N8nWebhookAuthError(PermissionError):
    """Raised when incoming n8n webhook authentication fails."""


class N8nWebhookDeliveryError(RuntimeError):
    """Raised when outbound HTTP delivery to an n8n Cloud webhook fails."""


class N8nConfig(BaseModel):
    """Typed n8n Cloud configuration read exclusively from environment variables."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    base_url: str = ""
    voice_webhook_url: str = ""
    document_webhook_url: str = ""
    shipment_webhook_url: str = ""
    error_webhook_url: str = ""
    webhook_secret: str = ""
    timeout_ms: int = 30000

    @classmethod
    def from_env(cls) -> "N8nConfig":
        _ensure_n8n_env_loaded()
        return cls(
            enabled=os.getenv("N8N_ENABLED", "false").strip().lower() == "true",
            base_url=os.getenv("N8N_BASE_URL", "").strip(),
            voice_webhook_url=os.getenv("N8N_VOICE_WEBHOOK_URL", "").strip(),
            document_webhook_url=os.getenv("N8N_DOCUMENT_WEBHOOK_URL", "").strip(),
            shipment_webhook_url=os.getenv("N8N_SHIPMENT_WEBHOOK_URL", "").strip(),
            error_webhook_url=os.getenv("N8N_ERROR_WEBHOOK_URL", "").strip(),
            webhook_secret=os.getenv("N8N_WEBHOOK_SECRET", "").strip(),
            timeout_ms=int(os.getenv("N8N_REQUEST_TIMEOUT", "30000").strip() or "30000"),
        )

    @property
    def timeout_seconds(self) -> float:
        return max(1.0, min(self.timeout_ms / 1000.0, 120.0))

    def webhook_url_for(self, workflow_type: N8nWorkflowType) -> str:
        mapping = {
            N8nWorkflowType.VOICE_COMMAND: self.voice_webhook_url,
            N8nWorkflowType.DOCUMENT_UPLOAD: self.document_webhook_url,
            N8nWorkflowType.SHIPMENT_UPDATE: self.shipment_webhook_url,
            N8nWorkflowType.ERROR_NOTIFICATION: self.error_webhook_url,
        }
        return mapping[workflow_type]

    @staticmethod
    def _is_placeholder(val: str) -> bool:
        return not val or any(marker in val for marker in _PLACEHOLDER_MARKERS)

    def validate_for_dispatch(self, workflow_type: N8nWorkflowType) -> str:
        """Ensure n8n is enabled and the target URL + shared secret are real configured values."""
        if not self.enabled:
            raise N8nConfigurationError(
                "n8n Cloud automation is disabled (set N8N_ENABLED=true and real webhook URLs in backend/.env)."
            )
        url = self.webhook_url_for(workflow_type)
        if self._is_placeholder(url) or not (url.startswith("https://") or url.startswith("http://")):
            raise N8nConfigurationError(
                f"n8n webhook URL for '{workflow_type.value}' is not configured in backend/.env."
            )
        if self._is_placeholder(self.webhook_secret):
            raise N8nConfigurationError(
                "N8N_WEBHOOK_SECRET is missing or still set to a placeholder value in backend/.env."
            )
        return url


def dispatch_n8n_webhook_payload(
    *,
    workflow_type: N8nWorkflowType,
    payload: Dict[str, Any],
    idempotency_key: str,
    http_client: Optional[httpx.Client] = None,
) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
    """Send authenticated JSON payload to configured n8n Cloud webhook URL."""
    cfg = N8nConfig.from_env()
    try:
        target_url = cfg.validate_for_dispatch(workflow_type)
    except N8nConfigurationError as exc:
        return False, None, str(exc)

    body_bytes = json.dumps(payload, separators=(",", ":"), default=str).encode("utf-8")
    signature = (
        "sha256="
        + hmac.new(cfg.webhook_secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    )
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Secret": cfg.webhook_secret,
        "X-N8N-Webhook-Secret": cfg.webhook_secret,
        "X-Webhook-Signature": signature,
        "X-Idempotency-Key": idempotency_key,
    }

    try:
        if http_client is not None:
            resp = http_client.post(target_url, content=body_bytes, headers=headers)
        else:
            with httpx.Client(timeout=cfg.timeout_seconds) as client:
                resp = client.post(target_url, content=body_bytes, headers=headers)

        if resp.status_code in (401, 403):
            return (
                False,
                None,
                f"n8n Cloud webhook authentication failed (HTTP {resp.status_code}). Verify X-Webhook-Secret.",
            )
        if resp.status_code >= 500:
            return (
                False,
                None,
                f"n8n Cloud server error (HTTP {resp.status_code}).",
            )
        if resp.status_code >= 400:
            return (
                False,
                None,
                f"n8n Cloud webhook returned HTTP {resp.status_code}.",
            )
        try:
            resp_json = resp.json() if resp.content else {"accepted": True}
        except Exception:
            resp_json = {"accepted": True, "raw_status": resp.status_code}
        return True, resp_json, None
    except httpx.TimeoutException:
        return False, None, f"n8n Cloud webhook timed out after {cfg.timeout_seconds}s."
    except httpx.HTTPError as exc:
        return False, None, f"n8n Cloud network error ({type(exc).__name__})."


class N8nAutomationService:
    """Orchestrates authenticated n8n Cloud webhooks, Gemini voice commands, validation & recovery."""

    def __init__(
        self,
        *,
        data_loader: LogisticsDataLoader,
        document_service: DocumentService,
        update_service: UpdateService,
        event_service: EventService,
        http_client: Optional[httpx.Client] = None,
        gemini_voice_fn: Optional[Callable[[str, Optional[str]], ParsedVoiceCommand]] = None,
        executions_store_path: Optional[Path] = None,
    ) -> None:
        self.data_loader = data_loader
        self.document_service = document_service
        self.update_service = update_service
        self.event_service = event_service
        self._http_client = http_client
        self._gemini_voice_fn = gemini_voice_fn
        self._lock = threading.RLock()
        self._executions: Dict[str, N8nExecutionRecord] = {}
        self._idempotency_index: Dict[str, str] = {}

        if executions_store_path is not None:
            self._store_path = executions_store_path
        elif getattr(data_loader, "state_dir", None) is not None:
            self._store_path = Path(data_loader.state_dir) / "n8n_executions.json"
        else:
            self._store_path = None
        self._load_persisted_executions()

    def _load_persisted_executions(self) -> None:
        if self._store_path is None or not self._store_path.exists():
            return
        try:
            raw = json.loads(self._store_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for eid, rec in raw.items():
                    parsed = N8nExecutionRecord(**rec)
                    self._executions[eid] = parsed
                    self._idempotency_index[parsed.idempotency_key] = eid
        except Exception as exc:
            logger.warning("Failed loading n8n execution log (%s)", type(exc).__name__)

    def _persist_executions(self) -> None:
        if self._store_path is None:
            return
        try:
            self._store_path.parent.mkdir(parents=True, exist_ok=True)
            serialized = {
                eid: rec.model_dump(mode="json") for eid, rec in self._executions.items()
            }
            self._store_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.warning("Failed writing n8n execution log (%s)", type(exc).__name__)

    def _save_execution(self, record: N8nExecutionRecord) -> N8nExecutionRecord:
        with self._lock:
            updated = record.model_copy(update={"updated_at": datetime.now(timezone.utc)})
            self._executions[updated.execution_id] = updated
            self._idempotency_index[updated.idempotency_key] = updated.execution_id
            self._persist_executions()
            return updated

    def list_executions(
        self,
        *,
        actor_id: Optional[str] = None,
        shipment_id: Optional[str] = None,
    ) -> List[N8nExecutionRecord]:
        with self._lock:
            items = list(self._executions.values())
        if shipment_id:
            items = [i for i in items if i.shipment_id == shipment_id]
        if actor_id:
            items = [
                i
                for i in items
                if i.actor_id == actor_id or (i.shipment_id and self._can_actor_view(actor_id, i.shipment_id))
            ]
        items.sort(key=lambda r: r.updated_at, reverse=True)
        return items

    def get_execution(self, execution_id: str) -> N8nExecutionRecord:
        with self._lock:
            rec = self._executions.get(execution_id)
        if rec is None:
            raise RecordNotFoundError(f"Automation execution '{execution_id}' not found.")
        return rec

    # ------------------------------------------------------------------
    # Authorization & Signed Webhook Auth Helpers
    # ------------------------------------------------------------------

    def _can_actor_view(self, actor_id: str, shipment_id: str) -> bool:
        plan = self.data_loader.get_plan(shipment_id)
        if plan is not None:
            if plan.exporter_id == actor_id:
                return True
            collabs = self.data_loader.list_collaborations(shipment_id=shipment_id)
            if any(
                c.status == CollaborationStatus.ACCEPTED
                and c.partner_user_id is not None
                and c.partner_user_id == actor_id
                for c in collabs
            ):
                return True

        from app.ecosystem.ecosystem_service import (
            EcosystemAccessError,
            EcosystemNotFoundError,
            EcosystemService,
        )

        eco = EcosystemService(data_loader=self.data_loader)
        try:
            eco_state = eco._load_state()
            eco_shp = eco._find_shipment(eco_state, shipment_id)
            eco._require_shipment_participant(eco_state, eco_shp, actor_id, None)
            return True
        except (EcosystemAccessError, EcosystemNotFoundError):
            return False

    def _require_actor_shipment_access(self, actor_id: str, shipment_id: str) -> None:
        plan = self.data_loader.get_plan(shipment_id)
        if plan is None:
            from app.ecosystem.ecosystem_service import (
                EcosystemAccessError,
                EcosystemNotFoundError,
                EcosystemService,
            )

            eco = EcosystemService(data_loader=self.data_loader)
            try:
                eco_state = eco._load_state()
                eco_shp = eco._find_shipment(eco_state, shipment_id)
                eco._require_shipment_participant(eco_state, eco_shp, actor_id, None)
                return
            except EcosystemAccessError as exc:
                raise PermissionError(str(exc)) from exc
            except EcosystemNotFoundError as exc:
                raise RecordNotFoundError(f"Shipment '{shipment_id}' not found.") from exc
        if not self._can_actor_view(actor_id, shipment_id):
            raise PermissionError(
                f"Actor '{actor_id}' is not authorized to access shipment '{shipment_id}'."
            )

    @staticmethod
    def verify_incoming_webhook(
        *,
        supplied_secret: str,
        raw_body: Optional[bytes] = None,
        supplied_signature: str = "",
    ) -> None:
        """Constant-time verification of incoming n8n Cloud callbacks."""
        cfg = N8nConfig.from_env()
        expected = cfg.webhook_secret
        if not expected or N8nConfig._is_placeholder(expected):
            raise N8nWebhookAuthError("N8N_WEBHOOK_SECRET is not configured on the backend.")

        secret_ok = bool(supplied_secret) and hmac.compare_digest(supplied_secret.strip(), expected)
        sig_ok = False
        if raw_body is not None and supplied_signature.startswith("sha256="):
            expected_sig = (
                "sha256="
                + hmac.new(expected.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
            )
            sig_ok = hmac.compare_digest(supplied_signature.strip(), expected_sig)

        if not (secret_ok or sig_ok):
            raise N8nWebhookAuthError("Invalid n8n webhook secret or HMAC signature.")

    def _emit_in_app_notification(
        self,
        *,
        shipment_id: str,
        actor_id: str,
        category: UpdateCategory,
        severity: UpdateSeverity,
        title: str,
        message: str,
        idempotency_key: str,
    ) -> None:
        """Reuse existing UpdateService + NotificationRecord storage for in-app alerts."""
        if self.data_loader.get_plan(shipment_id) is None:
            return
        now = datetime.now(timezone.utc)
        evt = AgentEvent(
            event_id=f"EVT-{uuid.uuid4().hex[:12].upper()}",
            shipment_id=shipment_id,
            event_type=AgentEventType.BLOCKER_DETECTED
            if severity in (UpdateSeverity.CRITICAL, UpdateSeverity.ACTION_REQUIRED)
            else AgentEventType.STAKEHOLDER_UPDATE_REQUIRED,
            source_agent=AgentName.COORDINATOR_AGENT,
            correlation_id=f"COR-N8N-{uuid.uuid4().hex[:8].upper()}",
            idempotency_key=f"n8n-evt:{idempotency_key}:{uuid.uuid4().hex[:6]}",
            payload=AgentEventPayload(
                summary=message[:400],
                data_source="system",
                status="automation",
            ),
            timestamp=now,
            updated_at=now,
        )
        recipients: List[ResolvedRecipient] = []
        plan = self.data_loader.get_plan(shipment_id)
        if plan is not None:
            recipients.append(
                ResolvedRecipient(recipient_user_id=plan.exporter_id, recipient_role=StakeholderRole.EXPORTER)
            )
        if actor_id and (plan is None or actor_id != plan.exporter_id):
            recipients.append(
                ResolvedRecipient(recipient_user_id=actor_id, recipient_role=StakeholderRole.FREIGHT_FORWARDER)
            )
        built = BuiltUpdateMessages(
            category=category,
            severity=severity,
            title=title[:240],
            message=message[:1100],
            stakeholder_roles=[r.recipient_role for r in recipients],
            stakeholder_messages={r.recipient_role.value: message[:1100] for r in recipients},
            metadata={"source": "n8n_automation"},
            generated_by="deterministic",
        )
        try:
            self.update_service.record_event_update(
                event=evt,
                built=built,
                recipients=recipients,
                idempotency_key=f"n8n-upd:{idempotency_key}:{uuid.uuid4().hex[:6]}",
            )
        except Exception as exc:
            logger.warning("In-app notification persistence skipped (%s)", type(exc).__name__)

    def _log_activity(
        self, *, shipment_id: str, actor_id: str, description: str, related_id: str
    ) -> None:
        if self.data_loader.get_plan(shipment_id) is None:
            return
        self.data_loader.save_activity(
            ActivityLogRecord(
                activity_id=f"ACT-{uuid.uuid4().hex[:12].upper()}",
                shipment_id=shipment_id,
                actor_id=actor_id,
                action=ActivityAction.COORDINATION_UPDATED,
                description=description,
                related_record_id=related_id,
                timestamp=datetime.now(timezone.utc),
            )
        )

    # ------------------------------------------------------------------
    # Outbound Authenticated HTTP Dispatcher + Error Trigger
    # ------------------------------------------------------------------

    def _post_to_n8n(
        self,
        *,
        workflow_type: N8nWorkflowType,
        payload: Dict[str, Any],
        idempotency_key: str,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """Send authenticated JSON payload to configured n8n Cloud webhook URL."""
        return dispatch_n8n_webhook_payload(
            workflow_type=workflow_type,
            payload=payload,
            idempotency_key=idempotency_key,
            http_client=self._http_client,
        )

    def _trigger_error_workflow(
        self,
        *,
        actor_id: str,
        report: N8nErrorReport,
        record: Optional[N8nExecutionRecord] = None,
    ) -> N8nErrorReport:
        """Stop affected operation safely, notify n8n error workflow & create in-app alert."""
        if report.shipment_id:
            self._emit_in_app_notification(
                shipment_id=report.shipment_id,
                actor_id=actor_id,
                category=UpdateCategory.BLOCKER,
                severity=UpdateSeverity.CRITICAL if report.severity == "critical" else UpdateSeverity.ACTION_REQUIRED,
                title=f"Automation Alert: {report.summary}",
                message=f"{report.detail} — Suggested fix: {report.suggested_fix}",
                idempotency_key=report.error_id,
            )
            self._log_activity(
                shipment_id=report.shipment_id,
                actor_id=actor_id,
                description=f"[Error Handling] {report.category.value}: {report.summary}",
                related_id=report.error_id,
            )

        # Avoid infinite error recursion if N8N_ERROR_WEBHOOK_URL itself fails
        if report.workflow_type != N8nWorkflowType.ERROR_NOTIFICATION:
            err_payload = {
                **report.model_dump(mode="json"),
                "shipmentId": report.shipment_id or "",
                "userId": actor_id,
                "eventId": report.error_id,
                "action": "error_notification",
                "module": report.workflow_type.value,
                "category": report.category.value,
                "timestamp": report.occurred_at.isoformat(),
            }
            ok, _, err = self._post_to_n8n(
                workflow_type=N8nWorkflowType.ERROR_NOTIFICATION,
                payload=err_payload,
                idempotency_key=f"err:{report.error_id}",
            )
            if not ok and err:
                logger.info("Error workflow dispatch skipped/failed: %s", err)

        is_validation_block = report.failed_channel == "validation" or report.category in (
            N8nErrorCategory.MISSING_SHIPMENT_ID,
            N8nErrorCategory.SHIPMENT_NOT_FOUND,
            N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
            N8nErrorCategory.MISSING_DELIVERY_DATE,
            N8nErrorCategory.INCORRECT_DOCUMENT_DATA,
            N8nErrorCategory.DUPLICATE_RECORD,
            N8nErrorCategory.INVALID_FILE_FORMAT,
        )
        if record is not None:
            self._save_execution(
                record.model_copy(
                    update={
                        "status": (
                            N8nExecutionStatus.BLOCKED_VALIDATION
                            if is_validation_block
                            else N8nExecutionStatus.FAILED
                        ),
                        "error_report": report,
                    }
                )
            )
        return report

    # ------------------------------------------------------------------
    # PHASE 3: Voice Command Automation
    # ------------------------------------------------------------------

    def handle_voice_command(
        self,
        *,
        actor_id: str,
        actor_role: Optional[str],
        request: VoiceCommandRequest,
    ) -> VoiceCommandResponse:
        idem = request.idempotency_key or f"voice:{actor_id}:{hashlib.sha256(request.transcript.encode()).hexdigest()[:16]}"

        # Replay existing confirmed/completed execution safely if identical idempotency key & not confirming pending
        if not request.confirmed and not request.execution_id:
            with self._lock:
                existing_id = self._idempotency_index.get(idem)
                if existing_id and existing_id in self._executions:
                    existing = self._executions[existing_id]
                    if existing.status in (N8nExecutionStatus.DISPATCHED, N8nExecutionStatus.COMPLETED):
                        return VoiceCommandResponse(
                            execution_id=existing.execution_id,
                            status=existing.status,
                            parsed=ParsedVoiceCommand(
                                action="check_status",
                                shipment_id=existing.shipment_id,
                                requires_human_approval=existing.requires_human_approval,
                            ),
                            n8n_dispatched=True,
                            n8n_response=existing.n8n_response,
                            message="Replayed idempotent voice automation execution.",
                        )

        # Resume pending confirmation execution if execution_id supplied
        if request.execution_id and request.confirmed:
            pending_rec = self.get_execution(request.execution_id)
            if pending_rec.actor_id != actor_id:
                raise PermissionError("Cannot confirm another user's automation execution.")
            parsed = ParsedVoiceCommand(
                action=str(pending_rec.payload_summary.get("action", "notify_customer")),  # type: ignore[arg-type]
                shipment_id=pending_rec.shipment_id,
                customer_email=request.customer_email or pending_rec.payload_summary.get("customer_email"),
                customer_phone=request.customer_phone or pending_rec.payload_summary.get("customer_phone"),
                notify_customer=True,
                requires_human_approval=False,
            )
            exec_id = pending_rec.execution_id
        else:
            parsed = parse_voice_command_with_gemini(
                request.transcript,
                default_shipment_id=request.shipment_id,
                gemini_parser_fn=self._gemini_voice_fn,
            )
            if request.customer_email and not parsed.customer_email:
                parsed = parsed.model_copy(update={"customer_email": request.customer_email})
            if request.customer_phone and not parsed.customer_phone:
                parsed = parsed.model_copy(update={"customer_phone": request.customer_phone})
            exec_id = f"N8N-V-{uuid.uuid4().hex[:10].upper()}"

        # Missing shipment ID or ambiguous command -> ask user instead of guessing
        if parsed.needs_clarification or not parsed.shipment_id:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.MISSING_SHIPMENT_ID,
                severity="warning",
                workflow_type=N8nWorkflowType.VOICE_COMMAND,
                summary="Clarification required for voice command",
                detail=parsed.clarification_question or "Shipment ID or command action was missing.",
                suggested_fix="Provide a valid shipment ID and clear action.",
                failed_channel="validation",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.VOICE_COMMAND,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.NEEDS_CLARIFICATION,
                    payload_summary={"transcript": request.transcript[:300]},
                    error_report=err,
                )
            )
            return VoiceCommandResponse(
                execution_id=rec.execution_id,
                status=rec.status,
                parsed=parsed,
                error_report=err,
                message=parsed.clarification_question or err.detail,
            )

        # Verify shipment exists & actor is authorized (planning store OR ecosystem store)
        plan = self.data_loader.get_plan(parsed.shipment_id)
        eco_shp = None
        if plan is None:
            from app.ecosystem.ecosystem_service import (
                EcosystemAccessError,
                EcosystemNotFoundError,
                EcosystemService,
            )

            eco = EcosystemService(data_loader=self.data_loader)
            try:
                eco_state = eco._load_state()
                eco_shp = eco._find_shipment(eco_state, parsed.shipment_id)
                eco._require_shipment_participant(eco_state, eco_shp, actor_id, actor_role)
            except EcosystemAccessError as exc:
                raise PermissionError(str(exc)) from exc
            except EcosystemNotFoundError:
                eco_shp = None

        if plan is None and eco_shp is None:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.SHIPMENT_NOT_FOUND,
                shipment_id=parsed.shipment_id,
                workflow_type=N8nWorkflowType.VOICE_COMMAND,
                summary=f"Shipment '{parsed.shipment_id}' not found",
                detail=f"Voice command referenced '{parsed.shipment_id}', which does not exist in backend records.",
                suggested_fix="Verify the shipment reference ID and retry.",
                failed_channel="validation",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.VOICE_COMMAND,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=parsed.shipment_id,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return VoiceCommandResponse(
                execution_id=exec_id,
                status=N8nExecutionStatus.BLOCKED_VALIDATION,
                parsed=parsed,
                error_report=err,
                message=err.detail,
            )

        if plan is not None and not self._can_actor_view(actor_id, parsed.shipment_id):
            raise PermissionError(
                f"Actor '{actor_id}' is not authorized to access shipment '{parsed.shipment_id}'."
            )

        # Validate customer contact details when external notification is requested
        if ("gmail" in request.channels and parsed.customer_email and not _EMAIL_RE.match(parsed.customer_email)) or (
            "whatsapp" in request.channels and parsed.customer_phone and not _PHONE_RE.match(parsed.customer_phone)
        ):
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
                shipment_id=parsed.shipment_id,
                workflow_type=N8nWorkflowType.VOICE_COMMAND,
                summary="Invalid customer email or WhatsApp phone number",
                detail="Provided customer email or phone number failed format validation.",
                suggested_fix="Correct the customer contact details and retry.",
                failed_channel="validation",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.VOICE_COMMAND,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=parsed.shipment_id,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return VoiceCommandResponse(
                execution_id=exec_id,
                status=N8nExecutionStatus.BLOCKED_VALIDATION,
                parsed=parsed,
                error_report=err,
                message=err.detail,
            )

        if plan is not None:
            coord = self.data_loader.get_coordination_state(parsed.shipment_id)
            blockers = self.data_loader.list_blockers(shipment_id=parsed.shipment_id)
            snapshot = {
                "shipment_id": plan.shipment_id,
                "planning_status": str(getattr(plan.planning_status, "value", plan.planning_status)),
                "cargo_type": plan.shipment_analysis.cargo_type,
                "recommended_mode": str(getattr(plan.shipment_analysis.recommended_mode, "value", plan.shipment_analysis.recommended_mode)),
                "readiness_status": (
                    str(getattr(coord.coordination_phase, "value", coord.coordination_phase))
                    if coord
                    else None
                ),
                "active_blockers": len(blockers),
                "origin_port": plan.origin_port_recommendations[0].port_name if plan.origin_port_recommendations else None,
                "destination_port": plan.destination_port_recommendations[0].port_name if plan.destination_port_recommendations else None,
            }
        else:
            assert eco_shp is not None
            snapshot = {
                "shipment_id": eco_shp.shipment_id,
                "planning_status": str(getattr(eco_shp.current_milestone, "value", eco_shp.current_milestone)),
                "cargo_type": eco_shp.cargo_type,
                "recommended_mode": str(getattr(eco_shp.transport_mode, "value", eco_shp.transport_mode)),
                "readiness_status": str(getattr(eco_shp.current_milestone, "value", eco_shp.current_milestone)),
                "active_blockers": 0,
                "origin_port": eco_shp.origin_port or eco_shp.origin,
                "destination_port": eco_shp.destination_port or eco_shp.destination,
            }

        # Human approval checkpoint for external customer notification / escalation
        if parsed.requires_human_approval and not request.confirmed:
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.VOICE_COMMAND,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=parsed.shipment_id,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.PENDING_APPROVAL,
                    requires_human_approval=True,
                    notification_channels_requested=list(request.channels),
                    payload_summary={
                        "action": parsed.action,
                        "customer_email": parsed.customer_email,
                        "customer_phone": parsed.customer_phone,
                        "channels": list(request.channels),
                    },
                )
            )
            self._emit_in_app_notification(
                shipment_id=parsed.shipment_id,
                actor_id=actor_id,
                category=UpdateCategory.SHIPMENT_STATUS,
                severity=UpdateSeverity.ACTION_REQUIRED,
                title=f"Approval Needed: Voice automation on {parsed.shipment_id}",
                message=f"Confirm '{parsed.action}' and external notifications ({', '.join(request.channels)}).",
                idempotency_key=exec_id,
            )
            return VoiceCommandResponse(
                execution_id=exec_id,
                status=N8nExecutionStatus.PENDING_APPROVAL,
                parsed=parsed,
                shipment_snapshot=snapshot,
                message=f"Shipment {parsed.shipment_id} verified ({snapshot['planning_status']}). Confirm to trigger n8n workflow.",
            )

        # Dispatch authenticated payload to n8n Cloud voice webhook
        outbound_payload = {
            "execution_id": exec_id,
            "actor_id": actor_id,
            "actor_role": actor_role,
            "shipment_id": parsed.shipment_id,
            "action": parsed.action,
            "shipment": snapshot,
            "customer_email": parsed.customer_email,
            "customer_phone": parsed.customer_phone,
            "channels": list(request.channels),
            "confirmed": request.confirmed,
        }
        rec = self._save_execution(
            N8nExecutionRecord(
                execution_id=exec_id,
                workflow_type=N8nWorkflowType.VOICE_COMMAND,
                actor_id=actor_id,
                actor_role=actor_role,
                shipment_id=parsed.shipment_id,
                idempotency_key=idem,
                status=N8nExecutionStatus.QUEUED,
                requires_human_approval=parsed.requires_human_approval,
                approved_by=actor_id if request.confirmed else None,
                notification_channels_requested=list(request.channels),
                payload_summary=outbound_payload,
            )
        )

        ok, n8n_resp, err_msg = self._post_to_n8n(
            workflow_type=N8nWorkflowType.VOICE_COMMAND,
            payload=outbound_payload,
            idempotency_key=idem,
        )

        if not ok:
            err_report = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.N8N_WORKFLOW_FAILURE,
                shipment_id=parsed.shipment_id,
                workflow_type=N8nWorkflowType.VOICE_COMMAND,
                summary="n8n Cloud voice webhook dispatch failed",
                detail=err_msg or "Failed calling N8N_VOICE_WEBHOOK_URL.",
                suggested_fix="Check N8N_ENABLED, N8N_VOICE_WEBHOOK_URL, and N8N_WEBHOOK_SECRET in backend/.env, then retry.",
                failed_channel="n8n",
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err_report, record=rec)
            return VoiceCommandResponse(
                execution_id=exec_id,
                status=N8nExecutionStatus.FAILED,
                parsed=parsed,
                shipment_snapshot=snapshot,
                n8n_dispatched=False,
                error_report=err_report,
                message=err_report.detail,
            )

        self._save_execution(
            rec.model_copy(
                update={
                    "status": N8nExecutionStatus.DISPATCHED,
                    "n8n_response": n8n_resp,
                }
            )
        )
        self._log_activity(
            shipment_id=parsed.shipment_id,
            actor_id=actor_id,
            description=f"Dispatched voice automation ({parsed.action}) to n8n Cloud [{exec_id}].",
            related_id=exec_id,
        )
        self._emit_in_app_notification(
            shipment_id=parsed.shipment_id,
            actor_id=actor_id,
            category=UpdateCategory.SHIPMENT_STATUS,
            severity=UpdateSeverity.INFO,
            title=f"Voice Automation Dispatched ({parsed.shipment_id})",
            message=f"Executed '{parsed.action}' via n8n Cloud workflow [{exec_id}].",
            idempotency_key=exec_id,
        )
        return VoiceCommandResponse(
            execution_id=exec_id,
            status=N8nExecutionStatus.DISPATCHED,
            parsed=parsed,
            shipment_snapshot=snapshot,
            n8n_dispatched=True,
            n8n_response=n8n_resp,
            message=f"Executed '{parsed.action}' for shipment {parsed.shipment_id} via n8n Cloud.",
        )

    # ------------------------------------------------------------------
    # PHASE 4: Document Processing & Validation Automation
    # ------------------------------------------------------------------

    def trigger_document_automation(
        self,
        *,
        document_id: str,
        actor_id: str,
        actor_role: Optional[str],
        request: DocumentAutomationTriggerRequest,
        signed_download_url: str,
    ) -> DocumentAutomationResponse:
        doc = self.document_service.get_document(document_id)
        self._require_actor_shipment_access(actor_id, doc.shipment_id)

        idem = request.idempotency_key or f"doc-n8n:{document_id}:{doc.checksum_sha256[:12]}"
        exec_id = f"N8N-D-{uuid.uuid4().hex[:10].upper()}"

        # Duplicate detection (matching SHA-256 checksum on another document in same shipment)
        siblings = self.document_service.list_shipment_documents(doc.shipment_id).documents
        duplicate = any(
            s.document_id != doc.document_id and s.checksum_sha256 == doc.checksum_sha256
            for s in siblings
        )

        missing_fields: List[str] = []
        errors: List[str] = []
        extracted_fields: Dict[str, Any] = {}
        try:
            ext = self.document_service.get_extraction(doc.document_id)
            for k, v in ext.fields.items():
                if v.value is None or str(v.value).strip() == "":
                    missing_fields.append(k)
                else:
                    extracted_fields[k] = v.value
        except RecordNotFoundError:
            pass

        try:
            val = self.document_service.get_validation(doc.document_id)
            errors.extend(e.message for e in val.errors)
        except RecordNotFoundError:
            pass

        validation_passed = len(errors) == 0 and not duplicate

        if duplicate:
            errors.append(
                f"Duplicate document content detected (SHA-256 matches an existing document on {doc.shipment_id})."
            )

        rec = self._save_execution(
            N8nExecutionRecord(
                execution_id=exec_id,
                workflow_type=N8nWorkflowType.DOCUMENT_UPLOAD,
                actor_id=actor_id,
                actor_role=actor_role,
                shipment_id=doc.shipment_id,
                document_id=doc.document_id,
                idempotency_key=idem,
                status=N8nExecutionStatus.QUEUED,
                notification_channels_requested=list(request.notify_channels),
                payload_summary={
                    "document_id": doc.document_id,
                    "filename": doc.original_filename,
                    "signed_document_url": signed_download_url,
                    "validation_passed": validation_passed,
                },
            )
        )

        # Send ONLY secure signed URL reference + extracted metadata (never large raw binary payloads)
        outbound = {
            "execution_id": exec_id,
            "shipment_id": doc.shipment_id,
            "document_id": doc.document_id,
            "filename": doc.original_filename,
            "document_type": str(getattr(doc.document_type, "value", doc.document_type)),
            "file_format": doc.file_format,
            "checksum_sha256": doc.checksum_sha256,
            "signed_document_url": signed_download_url,
            "extracted_fields": extracted_fields,
            "missing_fields": missing_fields,
            "validation_errors": errors,
            "duplicate_detected": duplicate,
            "notify_channels": list(request.notify_channels),
            "customer_email": request.customer_email,
            "customer_phone": request.customer_phone,
        }

        ok, _, err_msg = self._post_to_n8n(
            workflow_type=N8nWorkflowType.DOCUMENT_UPLOAD,
            payload=outbound,
            idempotency_key=idem,
        )

        if not validation_passed:
            err_rep = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=(
                    N8nErrorCategory.DUPLICATE_RECORD
                    if duplicate
                    else N8nErrorCategory.INCORRECT_DOCUMENT_DATA
                ),
                shipment_id=doc.shipment_id,
                document_id=doc.document_id,
                workflow_type=N8nWorkflowType.DOCUMENT_UPLOAD,
                summary=f"Document validation issues on '{doc.original_filename}'",
                detail="; ".join(errors),
                suggested_fix="Upload corrected document fields or remove duplicate submission, then retry.",
                failed_channel="validation",
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err_rep, record=rec)
            return DocumentAutomationResponse(
                execution_id=exec_id,
                document_id=doc.document_id,
                shipment_id=doc.shipment_id,
                status=N8nExecutionStatus.BLOCKED_VALIDATION,
                validation_passed=False,
                missing_fields=missing_fields,
                errors=errors,
                duplicate_detected=duplicate,
                signed_document_url=signed_download_url,
                n8n_dispatched=ok,
                error_report=err_rep,
                message="Validation stopped downstream update: " + "; ".join(errors),
            )

        if not ok:
            err_rep = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.N8N_WORKFLOW_FAILURE,
                shipment_id=doc.shipment_id,
                document_id=doc.document_id,
                workflow_type=N8nWorkflowType.DOCUMENT_UPLOAD,
                summary="n8n Cloud document webhook delivery failed",
                detail=err_msg or "Unable to reach N8N_DOCUMENT_WEBHOOK_URL.",
                suggested_fix="Verify n8n Cloud document webhook URL and retry.",
                failed_channel="n8n",
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err_rep, record=rec)
            return DocumentAutomationResponse(
                execution_id=exec_id,
                document_id=doc.document_id,
                shipment_id=doc.shipment_id,
                status=N8nExecutionStatus.FAILED,
                validation_passed=True,
                missing_fields=missing_fields,
                signed_document_url=signed_download_url,
                n8n_dispatched=False,
                error_report=err_rep,
                message=err_rep.detail,
            )

        self._save_execution(rec.model_copy(update={"status": N8nExecutionStatus.DISPATCHED}))
        self._emit_in_app_notification(
            shipment_id=doc.shipment_id,
            actor_id=actor_id,
            category=UpdateCategory.DOCUMENT,
            severity=UpdateSeverity.INFO,
            title=f"Document AI Workflow Started: {doc.original_filename}",
            message=f"Sent signed document reference for '{doc.original_filename}' to n8n Cloud [{exec_id}].",
            idempotency_key=exec_id,
        )
        return DocumentAutomationResponse(
            execution_id=exec_id,
            document_id=doc.document_id,
            shipment_id=doc.shipment_id,
            status=N8nExecutionStatus.DISPATCHED,
            validation_passed=True,
            missing_fields=missing_fields,
            signed_document_url=signed_download_url,
            n8n_dispatched=True,
            message=f"Document '{doc.original_filename}' dispatched to n8n Cloud [{exec_id}].",
        )

    # ------------------------------------------------------------------
    # PHASE 6: Shipment Status & Multi-Channel Notification Trigger
    # ------------------------------------------------------------------

    def trigger_shipment_notification(
        self,
        *,
        shipment_id: str,
        actor_id: str,
        actor_role: Optional[str],
        request: ShipmentNotificationTriggerRequest,
    ) -> N8nExecutionRecord:
        self._require_actor_shipment_access(actor_id, shipment_id)
        exec_id = f"N8N-S-{uuid.uuid4().hex[:10].upper()}"
        idem = request.idempotency_key or f"shp-notify:{shipment_id}:{uuid.uuid4().hex[:8]}"

        # Validate recipient channels safely before calling external gateways
        if "gmail" in request.channels and (
            not request.customer_email or not _EMAIL_RE.match(request.customer_email)
        ):
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
                shipment_id=shipment_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary="Gmail notification blocked: missing or invalid recipient email",
                detail="Cannot trigger Gmail delivery without a valid customer_email.",
                suggested_fix="Supply a valid customer_email and retry.",
                failed_channel="gmail",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=shipment_id,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                    notification_channels_requested=list(request.channels),
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        if "whatsapp" in request.channels and (
            not request.customer_phone or not _PHONE_RE.match(request.customer_phone)
        ):
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
                shipment_id=shipment_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary="WhatsApp Business notification blocked: invalid E.164 phone number",
                detail="Official WhatsApp Business API requires a valid international phone number.",
                suggested_fix="Provide an E.164 phone number (+countrycode...) and retry.",
                failed_channel="whatsapp",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=shipment_id,
                    idempotency_key=idem,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                    notification_channels_requested=list(request.channels),
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        now_iso = datetime.now(timezone.utc).isoformat()
        outbound = {
            "shipmentId": shipment_id,
            "userId": actor_id,
            "eventId": exec_id,
            "action": "shipment_notification",
            "module": "shipments",
            "category": "shipment_update",
            "timestamp": now_iso,
            "execution_id": exec_id,
            "shipment_id": shipment_id,
            "actor_id": actor_id,
            "event_summary": request.event_summary,
            "channels": list(request.channels),
            "customer_name": request.customer_name,
            "customer_email": request.customer_email,
            "customer_phone": request.customer_phone,
            "whatsapp_template_name": request.whatsapp_template_name,
        }
        rec = self._save_execution(
            N8nExecutionRecord(
                execution_id=exec_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                actor_id=actor_id,
                actor_role=actor_role,
                shipment_id=shipment_id,
                idempotency_key=idem,
                status=(
                    N8nExecutionStatus.PENDING_APPROVAL
                    if request.requires_approval
                    else N8nExecutionStatus.QUEUED
                ),
                requires_human_approval=request.requires_approval,
                notification_channels_requested=list(request.channels),
                payload_summary=outbound,
            )
        )

        if "in_app" in request.channels:
            self._emit_in_app_notification(
                shipment_id=shipment_id,
                actor_id=actor_id,
                category=UpdateCategory.SHIPMENT_STATUS,
                severity=UpdateSeverity.INFO,
                title=f"Shipment Notification ({shipment_id})",
                message=request.event_summary,
                idempotency_key=exec_id,
            )

        if request.requires_approval:
            return rec

        needs_external = any(ch in ("gmail", "whatsapp") for ch in request.channels)
        if not needs_external:
            return self._save_execution(
                rec.model_copy(
                    update={
                        "status": N8nExecutionStatus.COMPLETED,
                        "notification_delivery_status": {"in_app": "sent"},
                    }
                )
            )

        ok, n8n_resp, err_msg = self._post_to_n8n(
            workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
            payload=outbound,
            idempotency_key=idem,
        )
        if not ok:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.N8N_WORKFLOW_FAILURE,
                shipment_id=shipment_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary="Failed dispatching shipment notification to n8n Cloud",
                detail=err_msg or "n8n shipment webhook call failed.",
                suggested_fix="Verify N8N_SHIPMENT_WEBHOOK_URL and retry execution.",
                failed_channel="n8n",
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        return self._save_execution(
            rec.model_copy(
                update={
                    "status": N8nExecutionStatus.DISPATCHED,
                    "n8n_response": n8n_resp,
                }
            )
        )

    def trigger_shipment_automation(
        self,
        *,
        actor_id: str,
        actor_role: Optional[str],
        request: ShipmentAutomationTriggerRequest,
    ) -> N8nExecutionRecord:
        """Validate required shipment automation fields, dispatch to n8n shipment-update webhook, and await response."""
        exec_id = f"N8N-S-{uuid.uuid4().hex[:10].upper()}"
        shipment_id = (request.shipmentId or "").strip()
        user_id = (request.userId or actor_id or "").strip()
        event_id = (request.eventId or f"EVT-{uuid.uuid4().hex[:10].upper()}").strip()
        action = (request.action or "").strip()
        module = (request.module or "").strip()
        category = (request.category or "").strip()
        timestamp = (request.timestamp or datetime.now(timezone.utc).isoformat()).strip()

        missing_fields: List[str] = []
        if not shipment_id:
            missing_fields.append("shipmentId")
        if not user_id:
            missing_fields.append("userId")
        if not action:
            missing_fields.append("action")
        if not module:
            missing_fields.append("module")
        if not category:
            missing_fields.append("category")

        if missing_fields:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.MISSING_SHIPMENT_ID
                if "shipmentId" in missing_fields
                else N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
                shipment_id=shipment_id or None,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary=f"Shipment automation stopped: missing required field(s): {', '.join(missing_fields)}",
                detail=f"Required fields missing for n8n shipment-update workflow: {', '.join(missing_fields)}.",
                suggested_fix=f"Provide {', '.join(missing_fields)} and retry.",
                failed_channel="validation",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=shipment_id or None,
                    idempotency_key=event_id,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                    notification_channels_requested=list(request.channels),
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        # Verify shipment exists in either planning store or ecosystem store
        shipment_exists = self.data_loader.get_plan(shipment_id) is not None
        if not shipment_exists:
            from app.ecosystem.ecosystem_service import EcosystemNotFoundError, EcosystemService

            eco = EcosystemService(data_loader=self.data_loader)
            try:
                eco._find_shipment(eco._load_state(), shipment_id)
                shipment_exists = True
            except EcosystemNotFoundError:
                shipment_exists = False

        if not shipment_exists:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.SHIPMENT_NOT_FOUND,
                shipment_id=shipment_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary=f"Shipment automation stopped: shipment '{shipment_id}' not found",
                detail=f"Shipment '{shipment_id}' does not exist in PostgreSQL/backend records.",
                suggested_fix="Create or select a valid shipment before triggering automation.",
                failed_channel="validation",
            )
            rec = self._save_execution(
                N8nExecutionRecord(
                    execution_id=exec_id,
                    workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                    actor_id=actor_id,
                    actor_role=actor_role,
                    shipment_id=shipment_id,
                    idempotency_key=event_id,
                    status=N8nExecutionStatus.BLOCKED_VALIDATION,
                    notification_channels_requested=list(request.channels),
                )
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        outbound = {
            "shipmentId": shipment_id,
            "userId": user_id,
            "eventId": event_id,
            "action": action,
            "module": module,
            "category": category,
            "timestamp": timestamp,
            "execution_id": exec_id,
            "event_summary": request.event_summary or f"{action} on {shipment_id}",
            "channels": list(request.channels),
            "customer_name": request.customer_name,
            "customer_email": request.customer_email,
            "customer_phone": request.customer_phone,
            "metadata": request.metadata,
        }
        rec = self._save_execution(
            N8nExecutionRecord(
                execution_id=exec_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                actor_id=actor_id,
                actor_role=actor_role,
                shipment_id=shipment_id,
                idempotency_key=event_id,
                status=N8nExecutionStatus.QUEUED,
                notification_channels_requested=list(request.channels),
                payload_summary=outbound,
            )
        )

        ok, n8n_resp, err_msg = self._post_to_n8n(
            workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
            payload=outbound,
            idempotency_key=event_id,
        )
        if not ok:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.N8N_WORKFLOW_FAILURE,
                shipment_id=shipment_id,
                workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
                summary="n8n shipment automation failed",
                detail=err_msg or "n8n shipment webhook call failed.",
                suggested_fix="Check N8N_SHIPMENT_WEBHOOK_URL, X-Webhook-Secret, or n8n Cloud workflow status.",
                failed_channel="n8n",
            )
            self._trigger_error_workflow(actor_id=actor_id, report=err, record=rec)
            return self.get_execution(exec_id)

        self._emit_in_app_notification(
            shipment_id=shipment_id,
            actor_id=actor_id,
            category=UpdateCategory.SHIPMENT_STATUS,
            severity=UpdateSeverity.INFO,
            title=f"n8n Automation Completed ({shipment_id})",
            message=outbound["event_summary"],
            idempotency_key=exec_id,
        )
        return self._save_execution(
            rec.model_copy(
                update={
                    "status": N8nExecutionStatus.COMPLETED,
                    "n8n_response": n8n_resp,
                    "notification_delivery_status": {"n8n": "sent"},
                }
            )
        )

    def report_frontend_error(
        self,
        *,
        actor_id: str,
        request: AutomationErrorForwardRequest,
    ) -> N8nErrorReport:
        """Forward a frontend/shipment validation error to the n8n error workflow for Gmail notification."""
        err = N8nErrorReport(
            error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
            category=N8nErrorCategory.INVALID_CUSTOMER_DETAILS,
            shipment_id=(request.shipmentId or "").strip() or None,
            workflow_type=N8nWorkflowType.SHIPMENT_UPDATE,
            summary=request.summary,
            detail=request.detail or request.summary,
            suggested_fix=request.suggested_fix,
            failed_channel="validation",
        )
        return self._trigger_error_workflow(actor_id=actor_id, report=err, record=None)

    # ------------------------------------------------------------------
    # Inbound n8n Callback + Error Recovery + Human Approval + Retry
    # ------------------------------------------------------------------

    def handle_n8n_callback(self, payload: N8nCallbackPayload) -> N8nExecutionRecord:
        """Process verified callback from n8n Cloud; never mutates records on failed validation."""
        rec = self.get_execution(payload.execution_id)
        delivery_status = dict(rec.notification_delivery_status)
        if payload.gmail_status:
            delivery_status["gmail"] = payload.gmail_status
        if payload.whatsapp_status:
            delivery_status["whatsapp"] = payload.whatsapp_status

        if payload.gmail_status == "failed":
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.GMAIL_FAILURE,
                shipment_id=payload.shipment_id or rec.shipment_id,
                workflow_type=payload.workflow_type,
                summary="Gmail delivery failed inside n8n Cloud workflow",
                detail=payload.gmail_error or "Gmail node reported delivery error.",
                suggested_fix="Verify recipient email and Gmail OAuth token in n8n Cloud, then retry.",
                failed_channel="gmail",
            )
            self._trigger_error_workflow(actor_id=rec.actor_id, report=err, record=rec)
            return self._save_execution(
                self.get_execution(rec.execution_id).model_copy(
                    update={"notification_delivery_status": delivery_status}
                )
            )

        if payload.whatsapp_status == "failed":
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.WHATSAPP_FAILURE,
                shipment_id=payload.shipment_id or rec.shipment_id,
                workflow_type=payload.workflow_type,
                summary="WhatsApp Business API delivery failed inside n8n Cloud workflow",
                detail=payload.whatsapp_error or "WhatsApp Business node reported template/opt-in failure.",
                suggested_fix="Check approved WhatsApp template parameters and opt-in phone format, then retry.",
                failed_channel="whatsapp",
            )
            self._trigger_error_workflow(actor_id=rec.actor_id, report=err, record=rec)
            return self._save_execution(
                self.get_execution(rec.execution_id).model_copy(
                    update={"notification_delivery_status": delivery_status}
                )
            )

        # Reject invalid validation updates cleanly
        if payload.validation_passed is False or payload.errors:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.INCORRECT_DOCUMENT_DATA,
                shipment_id=payload.shipment_id or rec.shipment_id,
                document_id=payload.document_id or rec.document_id,
                workflow_type=payload.workflow_type,
                summary="n8n AI document validation rejected record updates",
                detail="; ".join(payload.errors) or f"Missing fields: {', '.join(payload.missing_fields)}",
                suggested_fix="Correct missing or inconsistent fields and re-run automation.",
                failed_channel="validation",
            )
            self._trigger_error_workflow(actor_id=rec.actor_id, report=err, record=rec)
            return self.get_execution(rec.execution_id)

        next_status = (
            N8nExecutionStatus.PENDING_APPROVAL
            if payload.requires_human_approval
            else payload.status
        )
        saved = self._save_execution(
            rec.model_copy(
                update={
                    "status": next_status,
                    "notification_delivery_status": delivery_status,
                    "n8n_response": {
                        **(rec.n8n_response or {}),
                        "callback_note": payload.note,
                        "extracted_fields": payload.extracted_fields,
                    },
                }
            )
        )
        if saved.shipment_id:
            self._emit_in_app_notification(
                shipment_id=saved.shipment_id,
                actor_id=saved.actor_id,
                category=UpdateCategory.SHIPMENT_STATUS,
                severity=UpdateSeverity.INFO,
                title=f"n8n Workflow Update ({saved.execution_id})",
                message=payload.note or f"Workflow transitioned to '{next_status.value}'.",
                idempotency_key=f"cb:{saved.execution_id}:{next_status.value}",
            )
        return saved

    def approve_or_correct_and_retry(
        self,
        *,
        execution_id: str,
        actor_id: str,
        decision: ApprovalDecisionRequest,
    ) -> N8nExecutionRecord:
        """Apply human approval / corrected fields and safely retry the stopped workflow."""
        rec = self.get_execution(execution_id)
        if rec.shipment_id:
            self._require_actor_shipment_access(actor_id, rec.shipment_id)
        elif rec.actor_id != actor_id:
            raise PermissionError("Not authorized to approve or recover this execution.")

        if not decision.approved:
            cancelled = self._save_execution(
                rec.model_copy(
                    update={
                        "status": N8nExecutionStatus.BLOCKED_VALIDATION,
                        "approved_by": actor_id,
                        "approval_note": decision.note or "Rejected by human reviewer.",
                    }
                )
            )
            return cancelled

        if rec.attempt_count >= rec.max_attempts:
            raise ValueError(
                f"Execution '{execution_id}' reached maximum retry limit ({rec.max_attempts})."
            )

        updated_payload = dict(rec.payload_summary)
        if decision.customer_email:
            if not _EMAIL_RE.match(decision.customer_email):
                raise ValueError("Corrected customer_email is still invalid.")
            updated_payload["customer_email"] = decision.customer_email
        if decision.customer_phone:
            if not _PHONE_RE.match(decision.customer_phone):
                raise ValueError("Corrected customer_phone must be valid E.164 format.")
            updated_payload["customer_phone"] = decision.customer_phone
        if decision.delivery_date:
            updated_payload["delivery_date"] = decision.delivery_date
        if decision.corrected_fields:
            updated_payload["corrected_fields"] = decision.corrected_fields

        ok, n8n_resp, err_msg = self._post_to_n8n(
            workflow_type=rec.workflow_type,
            payload=updated_payload,
            idempotency_key=f"{rec.idempotency_key}:retry:{rec.attempt_count + 1}",
        )
        next_attempts = rec.attempt_count + 1
        if not ok:
            err = N8nErrorReport(
                error_id=f"ERR-{uuid.uuid4().hex[:8].upper()}",
                category=N8nErrorCategory.N8N_WORKFLOW_FAILURE,
                shipment_id=rec.shipment_id,
                document_id=rec.document_id,
                workflow_type=rec.workflow_type,
                summary="Recovery retry failed to reach n8n Cloud",
                detail=err_msg or "Retry dispatch failed.",
                suggested_fix="Verify n8n Cloud availability and credentials.",
                failed_channel="n8n",
            )
            return self._save_execution(
                rec.model_copy(
                    update={
                        "attempt_count": next_attempts,
                        "payload_summary": updated_payload,
                        "status": N8nExecutionStatus.FAILED,
                        "error_report": err,
                    }
                )
            )

        recovered = self._save_execution(
            rec.model_copy(
                update={
                    "attempt_count": next_attempts,
                    "approved_by": actor_id,
                    "approval_note": decision.note,
                    "payload_summary": updated_payload,
                    "status": N8nExecutionStatus.RECOVERED,
                    "n8n_response": n8n_resp,
                    "error_report": None,
                }
            )
        )
        if recovered.shipment_id:
            self._emit_in_app_notification(
                shipment_id=recovered.shipment_id,
                actor_id=actor_id,
                category=UpdateCategory.SHIPMENT_STATUS,
                severity=UpdateSeverity.INFO,
                title=f"Workflow Recovered ({recovered.execution_id})",
                message="Corrections validated and automation workflow retried successfully.",
                idempotency_key=f"rec:{recovered.execution_id}:{next_attempts}",
            )
        return recovered


def call_n8n(
    url: Optional[str],
    payload: Dict[str, Any],
    *,
    timeout_ms: Optional[int] = None,
) -> Dict[str, Any]:
    """Non-throwing webhook helper reusing N8nConfig (dotenv-loaded, X-N8N-Webhook-Secret, bounded timeout)."""
    try:
        cfg = N8nConfig.from_env()
        if not cfg.enabled:
            return {"skipped": True}

        target_url = (url or cfg.shipment_webhook_url or "").strip()
        if N8nConfig._is_placeholder(target_url) or not (
            target_url.startswith("https://") or target_url.startswith("http://")
        ):
            return {"ok": False, "error": "Invalid or unconfigured n8n webhook URL."}
        if N8nConfig._is_placeholder(cfg.webhook_secret):
            return {"ok": False, "error": "N8N_WEBHOOK_SECRET is missing or unconfigured."}

        effective_timeout_ms = timeout_ms if timeout_ms is not None else cfg.timeout_ms
        timeout_sec = max(1.0, min(float(effective_timeout_ms) / 1000.0, 120.0))
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Secret": cfg.webhook_secret,
            "X-N8N-Webhook-Secret": cfg.webhook_secret,
        }
        with httpx.Client(timeout=timeout_sec) as client:
            resp = client.post(target_url, json=payload, headers=headers)

        if resp.status_code >= 400:
            return {"ok": False, "error": f"n8n webhook returned HTTP {resp.status_code}."}
        try:
            body = resp.json() if resp.content else {"accepted": True}
        except Exception:
            body = {"accepted": True}
        return {"ok": True, "status_code": resp.status_code, "data": body}
    except httpx.TimeoutException:
        return {"ok": False, "error": "n8n webhook request timed out."}
    except Exception as exc:
        return {"ok": False, "error": f"n8n webhook failed ({type(exc).__name__})."}


def dispatch_n8n_nonblocking(url: Optional[str], payload: Dict[str, Any]) -> None:
    """Fire call_n8n in a background daemon thread without awaiting or raising."""
    try:
        if not N8nConfig.from_env().enabled:
            return
        thread = threading.Thread(target=call_n8n, args=(url, payload), daemon=True)
        thread.start()
    except Exception:
        return
