"""Pydantic schemas for n8n Cloud AI automation, voice commands, documents, notifications & error recovery."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class N8nWorkflowType(str, Enum):
    VOICE_COMMAND = "voice_command"
    DOCUMENT_UPLOAD = "document_upload"
    SHIPMENT_UPDATE = "shipment_update"
    ERROR_NOTIFICATION = "error_notification"


class N8nExecutionStatus(str, Enum):
    PENDING_APPROVAL = "pending_approval"
    NEEDS_CLARIFICATION = "needs_clarification"
    QUEUED = "queued"
    DISPATCHED = "dispatched"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED_VALIDATION = "blocked_validation"
    RECOVERED = "recovered"


class N8nErrorCategory(str, Enum):
    MISSING_SHIPMENT_ID = "missing_shipment_id"
    SHIPMENT_NOT_FOUND = "shipment_not_found"
    INVALID_CUSTOMER_DETAILS = "invalid_customer_details"
    MISSING_DELIVERY_DATE = "missing_delivery_date"
    INCORRECT_DOCUMENT_DATA = "incorrect_document_data"
    DUPLICATE_RECORD = "duplicate_record"
    INVALID_FILE_FORMAT = "invalid_file_format"
    DATABASE_FAILURE = "database_failure"
    BACKEND_API_FAILURE = "backend_api_failure"
    GMAIL_FAILURE = "gmail_failure"
    WHATSAPP_FAILURE = "whatsapp_failure"
    N8N_WORKFLOW_FAILURE = "n8n_workflow_failure"
    UNAUTHORIZED_ACTION = "unauthorized_action"


class N8nErrorReport(BaseModel):
    """Structured error report forwarded to n8n error workflow and in-app notifications."""

    model_config = ConfigDict(extra="forbid")

    error_id: str
    category: N8nErrorCategory
    severity: Literal["warning", "error", "critical"] = "error"
    shipment_id: Optional[str] = None
    document_id: Optional[str] = None
    workflow_type: N8nWorkflowType
    summary: str
    detail: str
    recoverable: bool = True
    suggested_fix: str
    failed_channel: Optional[Literal["gmail", "whatsapp", "n8n", "database", "validation"]] = None
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class N8nExecutionRecord(BaseModel):
    """Persisted audit & retry record for an n8n Cloud workflow invocation."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    workflow_type: N8nWorkflowType
    actor_id: str
    actor_role: Optional[str] = None
    shipment_id: Optional[str] = None
    document_id: Optional[str] = None
    idempotency_key: str
    status: N8nExecutionStatus
    requires_human_approval: bool = False
    approved_by: Optional[str] = None
    approval_note: Optional[str] = None
    attempt_count: int = 1
    max_attempts: int = 3
    payload_summary: Dict[str, Any] = Field(default_factory=dict)
    n8n_response: Optional[Dict[str, Any]] = None
    error_report: Optional[N8nErrorReport] = None
    notification_channels_requested: List[str] = Field(default_factory=list)
    notification_delivery_status: Dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VoiceCommandRequest(BaseModel):
    """Natural-language speech transcript submitted by the authenticated user."""

    model_config = ConfigDict(extra="forbid")

    transcript: str = Field(..., min_length=1, max_length=2000)
    shipment_id: Optional[str] = Field(default=None, max_length=64)
    confirmed: bool = False
    execution_id: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    channels: List[Literal["in_app", "gmail", "whatsapp"]] = Field(
        default_factory=lambda: ["in_app"]
    )
    idempotency_key: Optional[str] = Field(default=None, max_length=128)

    @field_validator("transcript", "shipment_id", "execution_id", mode="before")
    @classmethod
    def strip_text(cls, value: Optional[str]) -> Optional[str]:
        if isinstance(value, str):
            s = value.strip()
            return s or None
        return value


class ParsedVoiceCommand(BaseModel):
    """Structured intent & entities extracted from speech using Gemini."""

    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "check_status",
        "notify_customer",
        "track_shipment",
        "check_documents",
        "check_blockers",
        "escalate_delay",
        "clarify",
    ]
    shipment_id: Optional[str] = None
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    delivery_query: Optional[str] = None
    notify_customer: bool = False
    needs_clarification: bool = False
    clarification_question: Optional[str] = None
    requires_human_approval: bool = False
    confidence: float = 0.9


class VoiceCommandResponse(BaseModel):
    """Result returned to the frontend voice assistant panel."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    status: N8nExecutionStatus
    parsed: ParsedVoiceCommand
    shipment_snapshot: Optional[Dict[str, Any]] = None
    n8n_dispatched: bool = False
    n8n_response: Optional[Dict[str, Any]] = None
    error_report: Optional[N8nErrorReport] = None
    message: str
    warnings: List[str] = Field(default_factory=list)


class DocumentAutomationTriggerRequest(BaseModel):
    """Trigger n8n AI validation & notification workflow for an already-stored document."""

    model_config = ConfigDict(extra="forbid")

    notify_channels: List[Literal["in_app", "gmail", "whatsapp"]] = Field(
        default_factory=lambda: ["in_app"]
    )
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    idempotency_key: Optional[str] = None


class DocumentAutomationResponse(BaseModel):
    """Response summarizing local validation + n8n Cloud dispatch for a document."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str
    document_id: str
    shipment_id: str
    status: N8nExecutionStatus
    validation_passed: bool
    missing_fields: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    duplicate_detected: bool = False
    signed_document_url: str
    n8n_dispatched: bool = False
    error_report: Optional[N8nErrorReport] = None
    message: str


class ShipmentNotificationTriggerRequest(BaseModel):
    """Send shipment update notification across Gmail, WhatsApp Business, and In-App channels."""

    model_config = ConfigDict(extra="forbid")

    channels: List[Literal["in_app", "gmail", "whatsapp"]] = Field(
        default_factory=lambda: ["in_app", "gmail"]
    )
    event_summary: str = Field(..., min_length=3, max_length=1000)
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    whatsapp_template_name: str = "shipment_status_update"
    requires_approval: bool = False
    idempotency_key: Optional[str] = None


class ShipmentAutomationTriggerRequest(BaseModel):
    """Trigger n8n Cloud shipment-update workflow with required tracking & audit fields."""

    model_config = ConfigDict(extra="forbid")

    shipmentId: Optional[str] = None
    userId: Optional[str] = None
    eventId: Optional[str] = None
    action: Optional[str] = None
    module: Optional[str] = None
    category: Optional[str] = None
    timestamp: Optional[str] = None
    event_summary: Optional[str] = None
    channels: List[Literal["in_app", "gmail", "whatsapp"]] = Field(
        default_factory=lambda: ["in_app", "gmail"]
    )
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AutomationErrorForwardRequest(BaseModel):
    """Report a frontend/shipment validation error to backend for n8n Gmail notification."""

    model_config = ConfigDict(extra="forbid")

    shipmentId: Optional[str] = None
    userId: Optional[str] = None
    module: str = "shipments"
    category: str = "validation_error"
    action: str = "error_notification"
    summary: str = Field(..., min_length=2, max_length=500)
    detail: str = Field(default="", max_length=2000)
    suggested_fix: str = Field(
        default="Review required shipment fields and retry.", max_length=500
    )
    recipient_email: Optional[str] = None


class N8nCallbackPayload(BaseModel):
    """Signed webhook payload sent back from n8n Cloud after AI extraction / notification delivery."""

    model_config = ConfigDict(extra="forbid")

    execution_id: str = Field(..., min_length=1, max_length=128)
    workflow_type: N8nWorkflowType
    shipment_id: Optional[str] = None
    document_id: Optional[str] = None
    status: N8nExecutionStatus
    validation_passed: Optional[bool] = None
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    missing_fields: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    gmail_status: Optional[Literal["sent", "failed", "skipped"]] = None
    whatsapp_status: Optional[Literal["sent", "failed", "skipped"]] = None
    gmail_error: Optional[str] = None
    whatsapp_error: Optional[str] = None
    requires_human_approval: bool = False
    note: Optional[str] = None


class ApprovalDecisionRequest(BaseModel):
    """Human-in-the-loop approval or correction for a pending/failed automation execution."""

    model_config = ConfigDict(extra="forbid")

    approved: bool
    note: Optional[str] = Field(default=None, max_length=500)
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    delivery_date: Optional[str] = None
    corrected_fields: Dict[str, Any] = Field(default_factory=dict)
