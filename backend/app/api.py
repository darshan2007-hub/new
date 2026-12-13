"""FastAPI application exposing the LogiTHON Logistics Planning Agent."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence, Union
from urllib.parse import quote

from fastapi import (
    Body,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from app import __version__
from app.config import get_settings
import socketio
from app.messaging_service import (
    DirectConversationDetailResponse,
    DirectConversationSummary,
    DirectMessageContact,
    DirectMessageRecord,
    DirectMessageSendRequest,
    DirectMessagingService,
)
from app.socketio_server import (
    create_socketio_server,
    emit_new_message_sync,
    emit_read_receipt_sync,
)
from app.blocker_agent import BlockerAgent
from app.blocker_service import (
    BlockerService,
    BlockerValidationError,
    InvalidBlockerStateError,
)
from app.collaboration_service import (
    CollaborationService,
    CollaborationValidationError,
    DemoCollaborationNotAllowedError,
    DuplicateInvitationError,
    InvalidCollaborationStateError,
    UnauthorizedPartnerActionError,
)
from app.coordinator_agent import CoordinationAuthorizationError, CoordinatorAgent
from app.coordinator_service import CoordinationValidationError, CoordinatorService
from app.demo_users import DemoLoginRequest, DemoLoginResponse, authenticate_demo_user
from app.data_loader import (
    ConcurrentUpdateError,
    DataLoaderError,
    DeliveryAuthorizationError,
    LogisticsDataLoader,
    RecordNotFoundError,
)
from app.document_agent import DocumentQuarantinedError
from app.document_service import DocumentReviewStateError, DocumentService
from app.document_storage import (
    DocumentValidationError,
    OversizedDocumentError,
    StorageAccessError,
    safe_content_disposition_filename,
)
from app.event_delivery_service import DeliveryStateError, EventDeliveryService
from app.event_service import (
    DuplicateEventError,
    EventService,
    InvalidEventStateError,
    UnauthorizedAgentActionError,
)
from app.planning_agent import LogisticsPlanningAgent, PlanningAgentError
from app.route_recommender import InvalidPortReferenceError
from app.workflow_analytics import (
    HistoryAnalyticsRequest,
    WorkflowEvaluatePayload,
    compute_history_analytics,
    evaluate_workflow_dag,
)
from app.chatbot import (
    ChatbotConfigurationError,
    ChatbotLLMError,
    ChatbotService,
    ChatRequest,
    ChatResponse,
    DocumentRetriever,
    UnauthorizedConversationAccessError,
)
from app.n8n import (
    ApprovalDecisionRequest,
    AutomationErrorForwardRequest,
    DocumentAutomationResponse,
    DocumentAutomationTriggerRequest,
    N8nAutomationService,
    N8nCallbackPayload,
    N8nConfig,
    N8nConfigurationError,
    N8nErrorReport,
    N8nExecutionRecord,
    N8nWebhookAuthError,
    N8nWorkflowType,
    ShipmentAutomationTriggerRequest,
    ShipmentNotificationTriggerRequest,
    VoiceCommandRequest,
    VoiceCommandResponse,
)
from app.ecosystem import (
    AdminVerificationDecisionRequest,
    AirBookingRecord,
    AirBookingRequest,
    AirBookingUpdateRequest,
    AssistedIntakeResponse,
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthSessionResponse,
    CarrierAvailabilityCheckRecord,
    CarrierAvailabilityCheckRequest,
    CarrierBookingCreateRequest,
    CarrierBookingRecord,
    CarrierScheduleQueryResponse,
    CarrierSyncResponse,
    CrossDocumentCheckResponse,
    DocumentReviewDecisionRequest,
    DocumentTemplateId,
    DocumentTemplatePrefillResponse,
    DocumentTemplateRenderRequest,
    DocumentTemplateSummary,
    EcosystemAccessError,
    EcosystemContainerAllocationRecord,
    EcosystemContainerAllocationRequest,
    EcosystemCustomsClearanceRecord,
    EcosystemCustomsClearanceRequest,
    EcosystemDocumentPresignedUrlResponse,
    EcosystemDocumentRecord,
    EcosystemDocumentType,
    EcosystemDocumentUpdateRequest,
    EcosystemDocumentUploadRequest,
    EcosystemNotFoundError,
    EcosystemNotificationRecord,
    EcosystemOverviewResponse,
    EcosystemService,
    EcosystemShipmentCreateRequest,
    EcosystemShipmentRecord,
    EcosystemShipmentTaskCreateRequest,
    EcosystemShipmentTaskRecord,
    ShipmentBlockingReasonResponse,
    ShipmentDocumentChecklistResponse,
    ShipmentImportResult,
    EcosystemShipmentTaskUpdateRequest,
    EcosystemValidationError,
    GroundHandlingOperationRecord,
    GroundHandlingOperationRequest,
    IntegrationHealthItem,
    IntegrationStatusResponse,
    InviteByContactRequest,
    InviteByContactResponse,
    MilestoneDocumentEligibility,
    MilestoneUpdateRequest,
    PartnerApiKeyIssueResponse,
    ProviderAccount,
    ProviderCategory,
    ProviderDirectoryResponse,
    ProviderRegisterRequest,
    ProviderReviewCreateRequest,
    ProviderVerificationSubmitRequest,
    PublicTaskLinkNoteRequest,
    PublicTaskLinkViewResponse,
    QuotationComparisonResponse,
    QuotationCreateRequest,
    QuotationRecord,
    QuotationReviseRequest,
    RecordLeoRequest,
    ReminderRunResponse,
    ServiceAssignmentRequest,
    ServiceCategory,
    ServiceRequestCreateRequest,
    ServiceRequestRecord,
    ServiceRequestResponseAction,
    ShipmentCommunicationMessage,
    ShipmentCommunicationRequest,
    ShipmentTransportMode,
    TaskLinkCreateRequest,
    TaskLinkCreateResponse,
    UserProfileUpdateRequest,
    VehicleDetailsConfirmRequest,
    VehicleDetailsRecord,
    VehicleDetailsSubmitRequest,
    VehicleTrackingEventRecord,
    VehicleTrackingUpdateRequest,
    VehicleTrackingViewResponse,
    WarehouseOperationRecord,
    WarehouseOperationRequest,
)
from app.schemas import (
    ActivityListResponse,
    AgentEvent,
    AgentEventCreateRequest,
    AgentEventListResponse,
    AgentEventStatusUpdateRequest,
    AgentEventType,
    AgentName,
    BlockerAnalysisResponse,
    BlockerAssignRequest,
    BlockerCategory,
    BlockerListResponse,
    BlockerRecord,
    BlockerSeverity,
    BlockerStatus,
    BlockerStatusUpdateRequest,
    BlockerSummaryResponse,
    BlockerTaskCreateRequest,
    CollaborationInviteRequest,
    CollaborationRecord,
    CollaborationRespondRequest,
    CollaborationStatus,
    ConfirmDocumentUploadRequest,
    CoordinationRunRequest,
    CoordinatorCycleResponse,
    DeliveryClaimRequest,
    DeliveryStatus,
    DeliveryUpdateRequest,
    DocumentDeleteResponse,
    DocumentExtractionResult,
    DocumentListResponse,
    DocumentMetadata,
    DocumentProcessResponse,
    DocumentReviewRequest,
    DocumentValidationResult,
    DocumentVersionHistoryResponse,
    EventDelivery,
    EventDeliveryListResponse,
    EventDeliveryStatus,
    LeaseRecoveryResponse,
    LogisticsPlanResponse,
    NotificationListResponse,
    NotificationRecord,
    PartnerRecord,
    PartnerServiceType,
    PortRecord,
    PortType,
    PresignDocumentDownloadResponse,
    PresignDocumentUploadRequest,
    PresignDocumentUploadResponse,
    RouteRecord,
    ShipmentCollaborationsResponse,
    ShipmentCoordinationState,
    ShipmentDocumentRequirementsRecord,
    ShipmentDocumentRequirementsRequest,
    ShipmentRequest,
    ShipmentTaskCreateRequest,
    ShipmentTaskRecord,
    ShipmentTasksListResponse,
    ShipmentTaskUpdateRequest,
    ShipmentUpdate,
    ShipmentUpdateListResponse,
    StakeholderRole,
    UpdateCategory,
    UpdateDeliveriesProcessResponse,
    UpdateDeliveryOutcomeItem,
    UserCoordinationRunRequest,
)
from app.shipment_analyzer import ShipmentAnalysisError
from app.update_agent import UpdateAgent
from app.update_service import UnauthorizedNotificationAccessError, UpdateService
from app.workflow_outbox import WorkflowOutboxService


class ErrorResponse(BaseModel):
    """Consistent JSON error envelope returned across all API error handlers."""

    model_config = ConfigDict(extra="forbid")

    error_code: str
    message: str
    details: Optional[Any] = None


class HealthResponse(BaseModel):
    """Service health and runtime configuration status."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    service: str = "LogiTHON Logistics Planning Agent"
    version: str = __version__
    data_backend: str
    llm_enabled: bool


class PortsListResponse(BaseModel):
    """Structured response for GET /api/v1/ports."""

    model_config = ConfigDict(extra="forbid")

    count: int
    data_source: str
    records: List[PortRecord] = Field(default_factory=list)


class PartnersListResponse(BaseModel):
    """Structured response for GET /api/v1/partners with explicit demo/fictional status."""

    model_config = ConfigDict(extra="forbid")

    count: int
    data_source: str
    contains_fictional_demo_records: bool
    disclaimer: str
    records: List[PartnerRecord] = Field(default_factory=list)


class RoutesListResponse(BaseModel):
    """Structured response for GET /api/v1/routes with explicit verification/schedule status."""

    model_config = ConfigDict(extra="forbid")

    count: int
    data_source: str
    has_verified_schedules: bool
    disclaimer: str
    records: List[RouteRecord] = Field(default_factory=list)


@lru_cache(maxsize=1)
def get_data_loader() -> LogisticsDataLoader:
    """Singleton dependency returning the configured LogisticsDataLoader."""
    return LogisticsDataLoader()


def get_planning_agent(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
) -> LogisticsPlanningAgent:
    """Dependency constructing a LogisticsPlanningAgent with injected data_loader (single atomic save handled by API service)."""
    return LogisticsPlanningAgent(data_loader=data_loader, persist_plan=False)


class UnauthenticatedAgentError(PermissionError):
    """Raised when an unauthenticated request attempts an authenticated action."""


class UnauthorizedShipmentAccessError(PermissionError):
    """Raised when an authenticated actor lacks access to the target shipment or document."""


class UnauthorizedRoleError(PermissionError):
    """Raised when an authenticated user lacks the required stakeholder role for an endpoint."""


class AuthenticatedActorContext(BaseModel):
    """Verified server-side identity and stakeholder role (or internal agent identity)."""

    model_config = ConfigDict(extra="forbid")

    actor_id: str
    is_internal_agent: bool = False
    agent_name: Optional[AgentName] = None
    role: Optional[StakeholderRole] = None


_bearer_scheme = HTTPBearer(
    auto_error=False,
    bearerFormat="HMAC-SHA256 JWT",
    description="End-user stakeholder bearer token signed with USER_AUTH_SECRET.",
)
_internal_token_scheme = APIKeyHeader(
    name="X-Internal-Agent-Token",
    auto_error=False,
    description="Shared backend-to-agent authentication secret (never expose to frontend).",
)
_internal_agent_scheme = APIKeyHeader(
    name="X-Authenticated-Agent",
    auto_error=False,
    description="Internal AgentName paired with X-Internal-Agent-Token.",
)


def get_event_delivery_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
) -> EventDeliveryService:
    """Dependency constructing an EventDeliveryService with injected data_loader."""
    return EventDeliveryService(data_loader=data_loader)


def get_event_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
) -> EventService:
    """Dependency constructing an EventService with injected data_loader and delivery_service."""
    return EventService(data_loader=data_loader, delivery_service=delivery_service)


def get_workflow_outbox_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    event_service: EventService = Depends(get_event_service),
) -> WorkflowOutboxService:
    """Dependency constructing a WorkflowOutboxService with injected data_loader and event_service."""
    return WorkflowOutboxService(data_loader=data_loader, event_service=event_service)


def get_collaboration_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    outbox_service: WorkflowOutboxService = Depends(get_workflow_outbox_service),
) -> CollaborationService:
    """Dependency constructing a CollaborationService with injected data_loader and outbox_service."""
    return CollaborationService(data_loader=data_loader, outbox_service=outbox_service)


def get_document_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    event_service: EventService = Depends(get_event_service),
) -> DocumentService:
    """Dependency constructing a DocumentService with injected data_loader and event_service."""
    return DocumentService(data_loader=data_loader, event_service=event_service)


def get_blocker_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    collaboration_service: CollaborationService = Depends(get_collaboration_service),
    event_service: EventService = Depends(get_event_service),
) -> BlockerService:
    """Dependency constructing a BlockerService with injected dependencies."""
    return BlockerService(
        data_loader=data_loader,
        collaboration_service=collaboration_service,
        event_service=event_service,
    )


def get_blocker_agent(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    blocker_service: BlockerService = Depends(get_blocker_service),
    delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    event_service: EventService = Depends(get_event_service),
) -> BlockerAgent:
    """Dependency constructing a BlockerAgent with injected services."""
    return BlockerAgent(
        data_loader=data_loader,
        blocker_service=blocker_service,
        delivery_service=delivery_service,
        event_service=event_service,
    )


def get_update_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
) -> UpdateService:
    """Dependency constructing an UpdateService with injected data_loader."""
    return UpdateService(data_loader=data_loader)


def get_update_agent(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    event_service: EventService = Depends(get_event_service),
    update_service: UpdateService = Depends(get_update_service),
) -> UpdateAgent:
    """Dependency constructing an UpdateAgent with injected event/update services."""
    return UpdateAgent(
        data_loader=data_loader,
        delivery_service=delivery_service,
        event_service=event_service,
        update_service=update_service,
    )


def get_coordinator_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
) -> CoordinatorService:
    """Dependency constructing a CoordinatorService with injected data_loader and delivery_service."""
    return CoordinatorService(data_loader=data_loader, delivery_service=delivery_service)


def get_coordinator_agent(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    event_service: EventService = Depends(get_event_service),
    coordinator_service: CoordinatorService = Depends(get_coordinator_service),
    document_service: DocumentService = Depends(get_document_service),
    blocker_agent: BlockerAgent = Depends(get_blocker_agent),
    update_agent: UpdateAgent = Depends(get_update_agent),
    outbox_service: WorkflowOutboxService = Depends(get_workflow_outbox_service),
) -> CoordinatorAgent:
    """Dependency constructing CoordinatorAgent reusing all existing agent interfaces."""
    return CoordinatorAgent(
        data_loader=data_loader,
        delivery_service=delivery_service,
        event_service=event_service,
        coordinator_service=coordinator_service,
        document_agent=document_service.document_agent,
        blocker_agent=blocker_agent,
        update_agent=update_agent,
        outbox_service=outbox_service,
    )


def get_chatbot_service(
    request: Request,
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    document_service: DocumentService = Depends(get_document_service),
    blocker_service: BlockerService = Depends(get_blocker_service),
    update_service: UpdateService = Depends(get_update_service),
    coordinator_service: CoordinatorService = Depends(get_coordinator_service),
) -> ChatbotService:
    """Dependency constructing ChatbotService reusing existing 5-agent & document services."""
    store = getattr(request.app.state, "chatbot_conversations", None)
    if store is None:
        store = {}
        request.app.state.chatbot_conversations = store
    retriever = DocumentRetriever(
        data_loader=data_loader,
        document_service=document_service,
        blocker_service=blocker_service,
        update_service=update_service,
        coordinator_service=coordinator_service,
    )
    return ChatbotService(retriever=retriever, conversations_store=store)


def get_n8n_service(
    request: Request,
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
    document_service: DocumentService = Depends(get_document_service),
    update_service: UpdateService = Depends(get_update_service),
    event_service: EventService = Depends(get_event_service),
) -> N8nAutomationService:
    """Dependency constructing N8nAutomationService reusing existing backend services."""
    svc = getattr(request.app.state, "n8n_service", None)
    if svc is None or getattr(svc, "data_loader", None) is not data_loader:
        svc = N8nAutomationService(
            data_loader=data_loader,
            document_service=document_service,
            update_service=update_service,
            event_service=event_service,
        )
        request.app.state.n8n_service = svc
    return svc


def get_ecosystem_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
) -> EcosystemService:
    """Dependency constructing EcosystemService reusing LogisticsDataLoader state persistence."""
    return EcosystemService(data_loader=data_loader)


def get_messaging_service(
    data_loader: LogisticsDataLoader = Depends(get_data_loader),
) -> DirectMessagingService:
    """Dependency constructing DirectMessagingService backed by PostgreSQL/SQLite/JSON."""
    return DirectMessagingService(data_loader=data_loader)


def get_authenticated_source_agent(
    request: Request,
    _internal_token: Optional[str] = Depends(_internal_token_scheme),
    _internal_agent: Optional[str] = Depends(_internal_agent_scheme),
) -> Optional[AgentName]:
    """Derive authenticated agent identity from trusted backend context.

    - In production/staging, requires backend auth middleware (dependency override) or a valid
      INTERNAL_AGENT_AUTH_TOKEN + X-Authenticated-Agent header pair.
    - Development-only simulation (`X-Dev-Agent`) is disabled by default and is strictly
      ignored unless APP_ENV == 'development' AND ALLOW_DEV_AGENT_IMPERSONATION == 'true'.
    """
    internal_token = os.getenv("INTERNAL_AGENT_AUTH_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Internal-Agent-Token", "").strip()
    if internal_token and supplied_token:
        if not hmac.compare_digest(supplied_token, internal_token):
            raise UnauthenticatedAgentError("Invalid internal agent authentication token.")
        agent_header = request.headers.get("X-Authenticated-Agent", "").strip()
        try:
            return AgentName(agent_header)
        except ValueError as exc:
            raise UnauthenticatedAgentError(
                f"Invalid X-Authenticated-Agent header '{agent_header}'."
            ) from exc

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    allow_dev = os.getenv("ALLOW_DEV_AGENT_IMPERSONATION", "false").strip().lower() == "true"
    if app_env == "development" and allow_dev:
        dev_agent = request.headers.get("X-Dev-Agent", "").strip()
        if dev_agent:
            try:
                return AgentName(dev_agent)
            except ValueError as exc:
                raise UnauthenticatedAgentError(
                    f"Invalid X-Dev-Agent header '{dev_agent}'."
                ) from exc

    return None


def require_authenticated_agent(
    agent: Optional[AgentName] = Depends(get_authenticated_source_agent),
) -> AgentName:
    """Enforce that the caller has a verified agent identity."""
    if agent is None:
        raise UnauthenticatedAgentError(
            "Authentication required: unauthenticated requests cannot publish events or modify deliveries."
        )
    return agent


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode((encoded + padding).encode("ascii"))


def _normalize_stakeholder_role(raw_role: Union[StakeholderRole, str]) -> StakeholderRole:
    if isinstance(raw_role, StakeholderRole):
        return raw_role
    clean = str(raw_role or "").strip().lower()
    if not clean:
        raise ValueError("Stakeholder role cannot be empty.")
    try:
        return StakeholderRole(clean)
    except ValueError as exc:
        supported = ", ".join(r.value for r in StakeholderRole)
        raise ValueError(f"Unsupported stakeholder role '{raw_role}'. Supported: {supported}.") from exc


_DEV_EPHEMERAL_USER_SECRET: Optional[str] = None


def _get_effective_user_auth_secret(explicit_secret: Optional[str] = None) -> str:
    """Resolve HMAC signing secret from explicit arg, env var, .env settings, or dev fallback."""
    global _DEV_EPHEMERAL_USER_SECRET
    if explicit_secret is not None:
        return explicit_secret.strip()
    env_secret = os.getenv("USER_AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret
    settings_secret = (get_settings().USER_AUTH_SECRET or "").strip()
    if settings_secret:
        return settings_secret
    app_env = os.getenv("APP_ENV", get_settings().APP_ENV or "development").strip().lower()
    if app_env == "development":
        if _DEV_EPHEMERAL_USER_SECRET is None:
            _DEV_EPHEMERAL_USER_SECRET = secrets.token_urlsafe(32)
        return _DEV_EPHEMERAL_USER_SECRET
    return ""


def create_signed_user_token(
    user_id: str,
    *,
    role: Union[StakeholderRole, str] = StakeholderRole.EXPORTER,
    secret: Optional[str] = None,
    ttl_seconds: int = 3600,
) -> str:
    """Create an HMAC-SHA256 signed end-user bearer token (separate from internal agent auth)."""
    signing_secret = _get_effective_user_auth_secret(secret)
    if not signing_secret:
        raise ValueError("USER_AUTH_SECRET is required to sign end-user authentication tokens.")
    clean_user = user_id.strip()
    if not clean_user:
        raise ValueError("user_id cannot be empty.")
    validated_role = _normalize_stakeholder_role(role)

    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = {
        "sub": clean_user,
        "role": validated_role.value,
        "iat": int(time.time()),
        "exp": int(time.time()) + int(ttl_seconds),
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(signing_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def verify_signed_user_token(
    token: str,
    *,
    secret: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify an HMAC-SHA256 signed end-user bearer token and return validated claims."""
    signing_secret = _get_effective_user_auth_secret(secret)
    if not signing_secret:
        raise UnauthenticatedAgentError("End-user bearer token authentication is not configured.")

    parts = token.strip().split(".")
    if len(parts) != 3:
        raise UnauthenticatedAgentError("Malformed user authentication token.")

    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(signing_secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        supplied_sig = _b64url_decode(sig_b64)
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise UnauthenticatedAgentError("Invalid user authentication token encoding.") from exc

    if not hmac.compare_digest(supplied_sig, expected_sig):
        raise UnauthenticatedAgentError("Invalid user authentication token signature.")

    sub = str(payload.get("sub", "")).strip()
    exp = payload.get("exp")
    if not sub:
        raise UnauthenticatedAgentError("User token missing subject ('sub').")
    if not isinstance(exp, (int, float)) or int(exp) < int(time.time()):
        raise UnauthenticatedAgentError("User authentication token has expired.")
    raw_role = payload.get("role", StakeholderRole.EXPORTER.value)
    try:
        validated_role = _normalize_stakeholder_role(str(raw_role))
    except ValueError as exc:
        raise UnauthenticatedAgentError(str(exc)) from exc
    payload["role"] = validated_role.value
    return payload


def get_authenticated_shipment_actor(request: Request) -> Optional[str]:
    """Derive authenticated exporter/partner or internal agent identity cleanly separated.

    1. End-user authentication (browser / API clients):
       Uses trusted server-side auth dependency override OR `Authorization: Bearer <signed token>`
       verified against `USER_AUTH_SECRET`. Client-controlled `X-Authenticated-Actor` is NEVER
       trusted; any mismatched `X-Authenticated-Actor` spoofing attempt is rejected (403).
    2. Internal service-to-service agent authentication:
       Uses `INTERNAL_AGENT_AUTH_TOKEN` + `X-Authenticated-Agent` (must be a valid `AgentName`
       enum). Internal tokens are never valid for end-user `X-Authenticated-Actor` spoofing.
    3. Development simulation (`X-Dev-Actor`):
       Disabled unless APP_ENV == 'development' AND ALLOW_DEV_USER_IMPERSONATION == 'true'.
    """
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header:
        if not auth_header.lower().startswith("bearer "):
            raise UnauthenticatedAgentError("Authorization header must use Bearer scheme.")
        token = auth_header[7:].strip()
        claims = verify_signed_user_token(token)
        verified_user = str(claims["sub"]).strip()
        # Explicitly reject attempts to spoof another exporter via X-Authenticated-Actor
        claimed_actor = request.headers.get("X-Authenticated-Actor", "").strip()
        if claimed_actor and claimed_actor != verified_user:
            raise UnauthorizedShipmentAccessError(
                "Actor impersonation rejected: client header conflicts with authenticated user identity."
            )
        return verified_user

    internal_token = os.getenv("INTERNAL_AGENT_AUTH_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Internal-Agent-Token", "").strip()
    if internal_token and supplied_token:
        if not hmac.compare_digest(supplied_token, internal_token):
            raise UnauthenticatedAgentError("Invalid internal agent authentication token.")
        agent_header = request.headers.get("X-Authenticated-Agent", "").strip()
        if not agent_header:
            raise UnauthenticatedAgentError(
                "Internal service calls require X-Authenticated-Agent; end-users must use Bearer authentication."
            )
        try:
            agent = AgentName(agent_header)
        except ValueError as exc:
            raise UnauthenticatedAgentError(
                f"Invalid X-Authenticated-Agent header '{agent_header}'."
            ) from exc
        return agent.value

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    allow_dev_user = os.getenv("ALLOW_DEV_USER_IMPERSONATION", "false").strip().lower() == "true"
    if app_env == "development" and allow_dev_user:
        dev_actor = request.headers.get("X-Dev-Actor", "").strip()
        if dev_actor:
            return dev_actor

    return None


def _is_legacy_public_routes_enabled() -> bool:
    """Allow unauthenticated Stage 4/5 routes only in explicit development mode."""
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env != "development":
        return False
    return os.getenv("ALLOW_LEGACY_PUBLIC_ROUTES", "true").strip().lower() == "true"


def get_authenticated_actor_context(
    request: Request,
    actor_id: Optional[str] = Depends(get_authenticated_shipment_actor),
    _bearer: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    _internal_token: Optional[str] = Depends(_internal_token_scheme),
    _internal_agent: Optional[str] = Depends(_internal_agent_scheme),
) -> Optional[AuthenticatedActorContext]:
    """Resolve verified actor identity and stakeholder role (preserving dependency overrides)."""
    if not actor_id:
        return None

    internal_token = os.getenv("INTERNAL_AGENT_AUTH_TOKEN", "").strip()
    supplied_token = request.headers.get("X-Internal-Agent-Token", "").strip()
    if actor_id in {a.value for a in AgentName}:
        if (internal_token and supplied_token) or not request.headers.get("Authorization", "").strip():
            return AuthenticatedActorContext(
                actor_id=actor_id,
                is_internal_agent=True,
                agent_name=AgentName(actor_id),
                role=None,
            )

    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        claims = verify_signed_user_token(auth_header[7:].strip())
        return AuthenticatedActorContext(
            actor_id=actor_id,
            is_internal_agent=False,
            role=_normalize_stakeholder_role(str(claims["role"])),
        )

    app_env = os.getenv("APP_ENV", "development").strip().lower()
    allow_dev_user = os.getenv("ALLOW_DEV_USER_IMPERSONATION", "false").strip().lower() == "true"
    if app_env == "development" and allow_dev_user and request.headers.get("X-Dev-Actor", "").strip():
        raw_dev_role = request.headers.get("X-Dev-Role", StakeholderRole.EXPORTER.value).strip()
        try:
            dev_role = _normalize_stakeholder_role(raw_dev_role)
        except ValueError as exc:
            raise UnauthenticatedAgentError(str(exc)) from exc
        return AuthenticatedActorContext(
            actor_id=actor_id,
            is_internal_agent=False,
            role=dev_role,
        )

    return AuthenticatedActorContext(actor_id=actor_id, is_internal_agent=False, role=None)


def require_authenticated_shipment_actor(
    actor_id: Optional[str] = Depends(get_authenticated_shipment_actor),
    _bearer: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    _internal_token: Optional[str] = Depends(_internal_token_scheme),
    _internal_agent: Optional[str] = Depends(_internal_agent_scheme),
) -> str:
    """Require an authenticated actor for shipment operations."""
    if not actor_id:
        raise UnauthenticatedAgentError(
            "Authentication required for shipment operations."
        )
    return actor_id


def require_authenticated_actor_context(
    actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_authenticated_actor_context),
) -> AuthenticatedActorContext:
    """Require an authenticated actor identity + role context."""
    if actor_ctx is None:
        raise UnauthenticatedAgentError(
            "Authentication required for shipment operations."
        )
    return actor_ctx


def require_partner_api_key(
    request: Request,
    ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
) -> AuthenticatedActorContext:
    """Authenticate external partner API requests via X-API-Key (derived HMAC key)."""
    raw_key = request.headers.get("X-API-Key", "").strip()
    if not raw_key:
        raise UnauthenticatedAgentError("X-API-Key header is required for Partner API endpoints.")
    claims = ecosystem_service.verify_partner_api_key(raw_key)
    return AuthenticatedActorContext(
        actor_id=claims["user_id"],
        is_internal_agent=False,
        role=_normalize_stakeholder_role(claims["role"]),
    )


def get_legacy_route_actor_context(
    actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_authenticated_actor_context),
) -> Optional[AuthenticatedActorContext]:
    """Require authentication in production; permit anonymous calls only when dev legacy flag is enabled."""
    if actor_ctx is not None:
        return actor_ctx
    if _is_legacy_public_routes_enabled():
        return None
    raise UnauthenticatedAgentError(
        "Authentication required: legacy Stage 4/5 routes require a verified Bearer token outside development."
    )


_ALL_STAKEHOLDER_ROLES = frozenset(StakeholderRole)
_PLANNING_CREATOR_ROLES = frozenset({StakeholderRole.EXPORTER})
_TASK_CREATOR_ROLES = frozenset(
    {
        StakeholderRole.EXPORTER,
        StakeholderRole.FREIGHT_FORWARDER,
        StakeholderRole.ORIGIN_CUSTOMS_BROKER,
        StakeholderRole.DESTINATION_CUSTOMS_BROKER,
        StakeholderRole.CUSTOMS_BROKER,
    }
)
_OPERATIONAL_WRITE_ROLES = frozenset(
    {
        StakeholderRole.EXPORTER,
        StakeholderRole.FREIGHT_FORWARDER,
        StakeholderRole.ORIGIN_CUSTOMS_BROKER,
        StakeholderRole.DESTINATION_CUSTOMS_BROKER,
        StakeholderRole.CUSTOMS_BROKER,
        StakeholderRole.SHIPPING_LINE,
        StakeholderRole.TRANSPORTER,
        StakeholderRole.WAREHOUSE,
        StakeholderRole.AIRLINE,
        StakeholderRole.GROUND_HANDLER,
        StakeholderRole.DESTINATION_AGENT,
    }
)
_DOCUMENT_REVIEW_ROLES = _TASK_CREATOR_ROLES
_COORDINATE_TRIGGER_ROLES = _TASK_CREATOR_ROLES


def _authorize_stakeholder_role(
    actor_ctx: AuthenticatedActorContext,
    allowed_roles: Union[frozenset[StakeholderRole], set[StakeholderRole]],
    *,
    action_description: str,
) -> None:
    """Enforce stakeholder role authorization while exempting authenticated internal agents."""
    if actor_ctx.is_internal_agent or actor_ctx.role is None:
        return
    if actor_ctx.role not in allowed_roles:
        allowed_str = ", ".join(sorted(r.value for r in allowed_roles))
        raise UnauthorizedRoleError(
            f"Role '{actor_ctx.role.value}' is not permitted to {action_description}. Required role(s): {allowed_str}."
        )


def _authorize_shipment_access(
    actor_id: str,
    shipment_id: str,
    data_loader: LogisticsDataLoader,
) -> None:
    """Verify actor_id is the shipment exporter, an accepted partner, or an internal agent."""
    plan = data_loader.get_plan(shipment_id)
    if plan is None:
        from app.ecosystem.ecosystem_service import (
            EcosystemAccessError,
            EcosystemNotFoundError,
            EcosystemService,
        )

        eco = EcosystemService(data_loader=data_loader)
        try:
            state = eco._load_state()
            shipment = eco._find_shipment(state, shipment_id)
        except EcosystemNotFoundError as exc:
            raise RecordNotFoundError(
                f"Shipment '{shipment_id}' not found. Generate a logistics plan first."
            ) from exc

        if actor_id in {agent.value for agent in AgentName}:
            return
        try:
            eco._require_shipment_participant(state, shipment, actor_id, None)
            return
        except EcosystemAccessError as exc:
            raise UnauthorizedShipmentAccessError(str(exc)) from exc

    if actor_id in {agent.value for agent in AgentName}:
        return
    if plan.exporter_id == actor_id:
        return

    collabs = data_loader.list_collaborations(shipment_id=shipment_id)
    if any(
        c.status == CollaborationStatus.ACCEPTED
        and c.partner_user_id is not None
        and c.partner_user_id == actor_id
        for c in collabs
    ):
        return

    from app.ecosystem.ecosystem_service import (
        EcosystemAccessError,
        EcosystemNotFoundError,
        EcosystemService,
    )

    eco = EcosystemService(data_loader=data_loader)
    try:
        eco_state = eco._load_state()
        eco_shp = eco._find_shipment(eco_state, shipment_id)
        eco._require_shipment_participant(eco_state, eco_shp, actor_id, None)
        return
    except (EcosystemAccessError, EcosystemNotFoundError):
        pass

    raise UnauthorizedShipmentAccessError(
        f"Actor '{actor_id}' is not authorized to access shipment '{shipment_id}'."
    )


def _parse_cors_origins() -> List[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["http://localhost:3000"]


def _summarize_source(sources: List[str]) -> str:
    unique = set(sources)
    if not unique or unique == {"demo"}:
        return "demo"
    if unique == {"verified"}:
        return "verified"
    return "mixed"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(
        title="LogiTHON – Logistics Planning Agent API",
        description=(
            "Advisory logistics planning service for first-time exporters: shipment analysis, "
            "port/route recommendations, and partner discovery without fabricated schedules or auto-booking."
        ),
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=_parse_cors_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="VALIDATION_ERROR",
            message="Invalid request payload or query parameters.",
            details=jsonable_encoder(exc.errors()),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(ShipmentAnalysisError)
    async def shipment_analysis_exception_handler(
        request: Request, exc: ShipmentAnalysisError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="SHIPMENT_ANALYSIS_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(InvalidPortReferenceError)
    async def invalid_port_exception_handler(
        request: Request, exc: InvalidPortReferenceError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_PORT_REFERENCE",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(RecordNotFoundError)
    async def record_not_found_exception_handler(
        request: Request, exc: RecordNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="RECORD_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(CollaborationValidationError)
    async def collaboration_validation_exception_handler(
        request: Request, exc: CollaborationValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="COLLABORATION_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DemoCollaborationNotAllowedError)
    async def demo_collab_forbidden_handler(
        request: Request, exc: DemoCollaborationNotAllowedError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DEMO_COLLABORATION_FORBIDDEN",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedPartnerActionError)
    async def unauthorized_partner_handler(
        request: Request, exc: UnauthorizedPartnerActionError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_PARTNER",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DuplicateInvitationError)
    async def duplicate_invitation_handler(
        request: Request, exc: DuplicateInvitationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DUPLICATE_INVITATION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(InvalidCollaborationStateError)
    async def invalid_collab_state_handler(
        request: Request, exc: InvalidCollaborationStateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_STATE_TRANSITION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DuplicateEventError)
    async def duplicate_event_handler(
        request: Request, exc: DuplicateEventError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DUPLICATE_EVENT_IDEMPOTENCY_KEY",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(InvalidEventStateError)
    async def invalid_event_state_handler(
        request: Request, exc: InvalidEventStateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_EVENT_STATE_TRANSITION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthenticatedAgentError)
    async def unauthenticated_agent_handler(
        request: Request, exc: UnauthenticatedAgentError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHENTICATED_AGENT",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedAgentActionError)
    async def unauthorized_agent_action_handler(
        request: Request, exc: UnauthorizedAgentActionError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_AGENT_ACTION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DeliveryAuthorizationError)
    async def delivery_auth_error_handler(
        request: Request, exc: DeliveryAuthorizationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_DELIVERY_ACCESS",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DeliveryStateError)
    async def delivery_state_error_handler(
        request: Request, exc: DeliveryStateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_DELIVERY_STATE",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(ConcurrentUpdateError)
    async def concurrent_update_error_handler(
        request: Request, exc: ConcurrentUpdateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="CONCURRENT_UPDATE_CONFLICT",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedShipmentAccessError)
    async def unauthorized_shipment_access_handler(
        request: Request, exc: UnauthorizedShipmentAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_SHIPMENT_ACCESS",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedRoleError)
    async def unauthorized_role_handler(
        request: Request, exc: UnauthorizedRoleError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_ROLE",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DocumentQuarantinedError)
    async def document_quarantined_handler(
        request: Request, exc: DocumentQuarantinedError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DOCUMENT_QUARANTINED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(InvalidBlockerStateError)
    async def invalid_blocker_state_handler(
        request: Request, exc: InvalidBlockerStateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_BLOCKER_STATE_TRANSITION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(BlockerValidationError)
    async def blocker_validation_handler(
        request: Request, exc: BlockerValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="BLOCKER_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedNotificationAccessError)
    async def unauthorized_notification_handler(
        request: Request, exc: UnauthorizedNotificationAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_NOTIFICATION_ACCESS",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(CoordinationAuthorizationError)
    async def coordination_auth_error_handler(
        request: Request, exc: CoordinationAuthorizationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_COORDINATION_ACTION",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(CoordinationValidationError)
    async def coordination_validation_error_handler(
        request: Request, exc: CoordinationValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="COORDINATION_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(UnauthorizedConversationAccessError)
    async def unauthorized_conversation_handler(
        request: Request, exc: UnauthorizedConversationAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_CONVERSATION_ACCESS",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(ChatbotConfigurationError)
    async def chatbot_config_error_handler(
        request: Request, exc: ChatbotConfigurationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="CHATBOT_DISABLED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(ChatbotLLMError)
    async def chatbot_llm_error_handler(
        request: Request, exc: ChatbotLLMError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="CHATBOT_LLM_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(N8nWebhookAuthError)
    async def n8n_webhook_auth_error_handler(
        request: Request, exc: N8nWebhookAuthError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="UNAUTHORIZED_N8N_WEBHOOK",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(N8nConfigurationError)
    async def n8n_config_error_handler(
        request: Request, exc: N8nConfigurationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="N8N_NOT_CONFIGURED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(OversizedDocumentError)
    async def oversized_document_handler(
        request: Request, exc: OversizedDocumentError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DOCUMENT_TOO_LARGE",
            message=str(exc),
        )
        return JSONResponse(
            status_code=413,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DocumentValidationError)
    async def document_validation_handler(
        request: Request, exc: DocumentValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_DOCUMENT_UPLOAD",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DocumentReviewStateError)
    async def document_review_state_handler(
        request: Request, exc: DocumentReviewStateError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="INVALID_DOCUMENT_REVIEW",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemAccessError)
    async def ecosystem_access_exception_handler(
        request: Request, exc: EcosystemAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_ACCESS_DENIED",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemNotFoundError)
    async def ecosystem_not_found_exception_handler(
        request: Request, exc: EcosystemNotFoundError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_NOT_FOUND",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(EcosystemValidationError)
    async def ecosystem_validation_exception_handler(
        request: Request, exc: EcosystemValidationError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="ECOSYSTEM_VALIDATION_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(StorageAccessError)
    async def storage_access_error_handler(
        request: Request, exc: StorageAccessError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DOCUMENT_STORAGE_ERROR",
            message="Secure document storage operation failed; internal storage details omitted.",
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(DataLoaderError)
    async def data_loader_exception_handler(
        request: Request, exc: DataLoaderError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="DATA_BACKEND_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(PlanningAgentError)
    async def planning_agent_exception_handler(
        request: Request, exc: PlanningAgentError
    ) -> JSONResponse:
        body = ErrorResponse(
            error_code="PLANNING_AGENT_ERROR",
            message=str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=body.model_dump(mode="json"),
        )

    @application.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        body = ErrorResponse(
            error_code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred while processing the request.",
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=body.model_dump(mode="json"),
        )

    @application.get(
        "/api/v1/health",
        response_model=HealthResponse,
        tags=["System"],
        summary="Check service health and runtime configuration",
    )
    def health_check(
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> HealthResponse:
        llm_enabled = os.getenv("LLM_ENABLED", "false").strip().lower() == "true"
        return HealthResponse(
            status="ok",
            version=__version__,
            data_backend=data_loader.backend,
            llm_enabled=llm_enabled,
        )

    def _perform_demo_login(
        payload: DemoLoginRequest,
        data_loader: LogisticsDataLoader,
    ) -> DemoLoginResponse:
        if os.getenv("ALLOW_DEMO_LOGIN", "false").strip().lower() != "true":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo login is disabled. Set ALLOW_DEMO_LOGIN=true to enable.",
            )
        user = authenticate_demo_user(
            payload.email,
            payload.password,
            state_dir=Path(data_loader.state_dir),
        )
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid demo email or password.",
            )
        ttl_seconds = int(os.getenv("USER_AUTH_TTL_SECONDS", "3600") or "3600")
        try:
            # Role is strictly fixed server-side from the stored user record, never from the client.
            token = create_signed_user_token(
                user.user_id,
                role=user.role,
                ttl_seconds=ttl_seconds,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        return DemoLoginResponse(
            access_token=token,
            token_type="bearer",
            expires_in=ttl_seconds,
            user_id=user.user_id,
            email=user.email,
            name=user.name,
            company=user.company,
            role=user.role,
            avatar_initials=user.avatar_initials,
        )

    @application.post(
        "/auth/demo-login",
        response_model=DemoLoginResponse,
        tags=["Auth"],
        summary="Authenticate a seeded demo user and issue a signed JWT (requires ALLOW_DEMO_LOGIN=true)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    )
    def demo_login_root(
        payload: DemoLoginRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> DemoLoginResponse:
        return _perform_demo_login(payload, data_loader)

    @application.post(
        "/api/v1/auth/demo-login",
        response_model=DemoLoginResponse,
        tags=["Auth"],
        summary="Authenticate a seeded demo user and issue a signed JWT (requires ALLOW_DEMO_LOGIN=true)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    )
    def demo_login_v1(
        payload: DemoLoginRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> DemoLoginResponse:
        return _perform_demo_login(payload, data_loader)

    @application.post(
        "/api/v1/planning/generate",
        response_model=LogisticsPlanResponse,
        tags=["Planning"],
        summary="Generate a complete advisory logistics plan for a shipment (Exporter Bearer auth required in production)",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    def generate_planning_recommendations(
        payload: ShipmentRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        agent: LogisticsPlanningAgent = Depends(get_planning_agent),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> LogisticsPlanResponse:
        existing_plan = data_loader.get_plan(payload.shipment_id)
        if actor_ctx is not None and not actor_ctx.is_internal_agent:
            _authorize_stakeholder_role(
                actor_ctx,
                _PLANNING_CREATOR_ROLES,
                action_description="create or regenerate a shipment logistics plan",
            )
            if payload.exporter_id != actor_ctx.actor_id:
                raise UnauthorizedShipmentAccessError(
                    f"Actor '{actor_ctx.actor_id}' cannot create or modify a shipment for exporter '{payload.exporter_id}'."
                )
            if existing_plan is not None and existing_plan.exporter_id != actor_ctx.actor_id:
                raise UnauthorizedShipmentAccessError(
                    f"Shipment '{payload.shipment_id}' belongs to another exporter and cannot be overwritten."
                )

        is_new_shipment = existing_plan is None
        plan = agent.generate_plan(payload)
        collab_service.record_plan_generated(
            plan,
            authenticated_actor_id=actor_ctx.actor_id if actor_ctx else None,
            is_new_shipment=is_new_shipment,
        )
        return plan

    @application.post(
        "/api/v1/planning/collaborations/invite",
        response_model=CollaborationRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Collaborations"],
        summary="Invite a logistics partner to collaborate on a shipment (status='invited'; Exporter Bearer auth required in production)",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def invite_partner(
        payload: CollaborationInviteRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> CollaborationRecord:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, payload.shipment_id, data_loader)
            if not actor_ctx.is_internal_agent:
                _authorize_stakeholder_role(
                    actor_ctx,
                    _PLANNING_CREATOR_ROLES,
                    action_description="invite collaborators to a shipment",
                )
                plan = data_loader.get_plan(payload.shipment_id)
                if plan is not None and plan.exporter_id != actor_ctx.actor_id:
                    raise UnauthorizedShipmentAccessError(
                        f"Only the shipment exporter can invite partners for '{payload.shipment_id}'."
                    )
        return collab_service.invite_partner(
            payload,
            authenticated_actor_id=actor_ctx.actor_id if actor_ctx else None,
        )

    @application.post(
        "/api/v1/planning/collaborations/respond",
        response_model=CollaborationRecord,
        tags=["Collaborations"],
        summary="Record an invited partner's acceptance or rejection for a pending invitation",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def respond_to_collaboration(
        payload: CollaborationRespondRequest,
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_authenticated_actor_context),
    ) -> CollaborationRecord:
        existing = collab_service.data_loader.get_collaboration(payload.collaboration_id)
        app_env = os.getenv("APP_ENV", "development").strip().lower()
        if actor_ctx is None and (app_env == "production" or existing.partner_user_id is not None):
            raise UnauthenticatedAgentError(
                "Authentication required to respond to a collaboration invitation."
            )
        if actor_ctx is not None and not actor_ctx.is_internal_agent and actor_ctx.role is not None:
            expected_partner_role = StakeholderRole(existing.partner_service_type.value)
            # Reject explicit non-exporter mismatched roles (e.g. transporter accepting forwarder invite);
            # block shipment exporter from accepting their own partner invite as well.
            if actor_ctx.actor_id == existing.exporter_id:
                raise UnauthorizedPartnerActionError(
                    f"Exporter '{actor_ctx.actor_id}' cannot accept or reject partner invitation '{existing.collaboration_id}'."
                )
            if actor_ctx.role != StakeholderRole.EXPORTER and actor_ctx.role != expected_partner_role:
                raise UnauthorizedRoleError(
                    f"Role '{actor_ctx.role.value}' cannot respond to a '{expected_partner_role.value}' invitation."
                )
        return collab_service.respond_to_invitation(
            payload,
            authenticated_actor_id=actor_ctx.actor_id if actor_ctx else None,
        )

    @application.get(
        "/api/v1/planning/{shipment_id}/collaborations",
        response_model=ShipmentCollaborationsResponse,
        tags=["Collaborations"],
        summary="Retrieve all collaboration invitations and responses for a shipment",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def get_shipment_collaborations(
        shipment_id: str,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> ShipmentCollaborationsResponse:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        return collab_service.list_shipment_collaborations(shipment_id)

    @application.get(
        "/api/v1/planning/{shipment_id}/activities",
        response_model=ActivityListResponse,
        tags=["Activities"],
        summary="Retrieve stored chronological activity history for a shipment",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def get_shipment_activities(
        shipment_id: str,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> ActivityListResponse:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        return collab_service.list_shipment_activities(shipment_id)

    @application.post(
        "/api/v1/planning/{shipment_id}/tasks",
        response_model=ShipmentTaskRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Tasks"],
        summary="Create a preparation task linked to a shipment",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def create_shipment_task(
        shipment_id: str,
        payload: ShipmentTaskCreateRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> ShipmentTaskRecord:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
            _authorize_stakeholder_role(
                actor_ctx,
                _TASK_CREATOR_ROLES,
                action_description="create shipment preparation tasks",
            )
        return collab_service.create_task(
            shipment_id,
            payload,
            authenticated_actor_id=actor_ctx.actor_id if actor_ctx else None,
        )

    @application.get(
        "/api/v1/planning/{shipment_id}/tasks",
        response_model=ShipmentTasksListResponse,
        tags=["Tasks"],
        summary="List all tasks for a shipment",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def list_shipment_tasks(
        shipment_id: str,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> ShipmentTasksListResponse:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        return collab_service.list_tasks(shipment_id)

    @application.patch(
        "/api/v1/planning/{shipment_id}/tasks/{task_id}",
        response_model=ShipmentTaskRecord,
        tags=["Tasks"],
        summary="Update status or details of an existing shipment task",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def update_shipment_task(
        shipment_id: str,
        task_id: str,
        payload: ShipmentTaskUpdateRequest,
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        collab_service: CollaborationService = Depends(get_collaboration_service),
        actor_ctx: Optional[AuthenticatedActorContext] = Depends(get_legacy_route_actor_context),
    ) -> ShipmentTaskRecord:
        if actor_ctx is not None:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
            _authorize_stakeholder_role(
                actor_ctx,
                _OPERATIONAL_WRITE_ROLES,
                action_description="update shipment tasks",
            )
        return collab_service.update_task(
            shipment_id,
            task_id,
            payload,
            authenticated_actor_id=actor_ctx.actor_id if actor_ctx else None,
        )

    @application.post(
        "/api/v1/events",
        response_model=AgentEvent,
        status_code=status.HTTP_201_CREATED,
        tags=["Events"],
        summary="Publish a validated, idempotent inter-agent event (requires agent auth)",
        responses={
            200: {"model": AgentEvent, "description": "Idempotent replay of existing event"},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def publish_agent_event(
        payload: AgentEventCreateRequest,
        response: Response,
        event_service: EventService = Depends(get_event_service),
        authenticated_source_agent: AgentName = Depends(require_authenticated_agent),
    ) -> AgentEvent:
        event, created_new = event_service.publish_event_with_status(
            payload,
            authenticated_source_agent=authenticated_source_agent,
        )
        if not created_new:
            response.status_code = status.HTTP_200_OK
        return event

    @application.get(
        "/api/v1/events/{event_id}",
        response_model=AgentEvent,
        tags=["Events"],
        summary="Internal-only: retrieve a single persisted inter-agent event by event_id",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def get_agent_event(
        event_id: str,
        _acting_agent: AgentName = Depends(require_authenticated_agent),
        event_service: EventService = Depends(get_event_service),
    ) -> AgentEvent:
        return event_service.get_event(event_id)

    @application.get(
        "/api/v1/shipments/{shipment_id}/events",
        response_model=AgentEventListResponse,
        tags=["Events"],
        summary="Internal-only: list raw inter-agent events associated with a shipment",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def list_shipment_events(
        shipment_id: str,
        event_type: Optional[AgentEventType] = Query(default=None),
        delivery_status: Optional[EventDeliveryStatus] = Query(default=None),
        _acting_agent: AgentName = Depends(require_authenticated_agent),
        event_service: EventService = Depends(get_event_service),
    ) -> AgentEventListResponse:
        events = event_service.list_events(
            shipment_id=shipment_id,
            event_type=event_type,
            delivery_status=delivery_status,
            validate_shipment=True,
        )
        return AgentEventListResponse(
            count=len(events),
            shipment_id=shipment_id,
            events=events,
        )

    @application.get(
        "/api/v1/agents/{agent_name}/events",
        response_model=AgentEventListResponse,
        tags=["Events"],
        summary="Internal-only: list targeted and broadcast events for a specific agent",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def list_agent_events(
        agent_name: AgentName,
        include_broadcast: bool = Query(default=True),
        shipment_id: Optional[str] = Query(default=None),
        delivery_status: Optional[EventDeliveryStatus] = Query(default=None),
        acting_agent: AgentName = Depends(require_authenticated_agent),
        event_service: EventService = Depends(get_event_service),
    ) -> AgentEventListResponse:
        app_env = os.getenv("APP_ENV", "development").strip().lower()
        if app_env != "development" and acting_agent not in {agent_name, AgentName.COORDINATOR_AGENT}:
            raise UnauthorizedAgentActionError(
                f"Agent '{acting_agent.value}' cannot inspect events for '{agent_name.value}'."
            )
        events = event_service.list_events_for_agent(
            agent_name=agent_name,
            include_broadcast=include_broadcast,
            shipment_id=shipment_id,
            delivery_status=delivery_status,
        )
        return AgentEventListResponse(
            count=len(events),
            shipment_id=shipment_id,
            agent_name=agent_name,
            events=events,
        )

    @application.patch(
        "/api/v1/events/{event_id}/status",
        response_model=AgentEvent,
        deprecated=True,
        tags=["Events"],
        summary="Legacy global event status update (prefer PATCH /api/v1/deliveries/{delivery_id})",
        responses={
            401: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def update_agent_event_status(
        event_id: str,
        payload: AgentEventStatusUpdateRequest,
        event_service: EventService = Depends(get_event_service),
        _acting_agent: AgentName = Depends(require_authenticated_agent),
    ) -> AgentEvent:
        if payload.delivery_status == "delivered":
            return event_service.mark_event_delivered(event_id)
        if payload.delivery_status == "processed":
            return event_service.mark_event_processed(event_id)
        assert payload.error_detail is not None
        return event_service.mark_event_failed(event_id, payload.error_detail)

    @application.get(
        "/api/v1/events/{event_id}/deliveries",
        response_model=EventDeliveryListResponse,
        tags=["Deliveries"],
        summary="Internal-only: list independent per-recipient delivery records for an event",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def list_event_deliveries(
        event_id: str,
        _acting_agent: AgentName = Depends(require_authenticated_agent),
        delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    ) -> EventDeliveryListResponse:
        deliveries = delivery_service.list_deliveries_for_event(event_id)
        return EventDeliveryListResponse(
            count=len(deliveries),
            event_id=event_id,
            deliveries=deliveries,
        )

    @application.get(
        "/api/v1/agents/{agent_name}/deliveries",
        response_model=EventDeliveryListResponse,
        tags=["Deliveries"],
        summary="List deliveries assigned to the authenticated agent",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def list_agent_deliveries(
        agent_name: AgentName,
        pending_only: bool = Query(default=False),
        delivery_status: Optional[DeliveryStatus] = Query(default=None),
        acting_agent: AgentName = Depends(require_authenticated_agent),
        delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    ) -> EventDeliveryListResponse:
        if acting_agent != agent_name:
            raise UnauthorizedAgentActionError(
                f"Agent '{acting_agent.value}' cannot inspect deliveries for '{agent_name.value}'."
            )
        deliveries = delivery_service.list_deliveries_for_agent(
            agent_name=agent_name,
            delivery_status=delivery_status,
            pending_only=pending_only,
        )
        return EventDeliveryListResponse(
            count=len(deliveries),
            agent_name=agent_name,
            deliveries=deliveries,
        )

    @application.post(
        "/api/v1/deliveries/{delivery_id}/claim",
        response_model=EventDelivery,
        tags=["Deliveries"],
        summary="Atomically claim an event delivery with a processing lease",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
        },
    )
    def claim_agent_delivery(
        delivery_id: str,
        payload: Optional[DeliveryClaimRequest] = None,
        acting_agent: AgentName = Depends(require_authenticated_agent),
        delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    ) -> EventDelivery:
        req = payload or DeliveryClaimRequest()
        return delivery_service.claim_delivery(
            delivery_id=delivery_id,
            acting_agent=acting_agent,
            worker_id=req.worker_id,
            lease_seconds=req.lease_seconds,
        )

    @application.patch(
        "/api/v1/deliveries/{delivery_id}",
        response_model=EventDelivery,
        tags=["Deliveries"],
        summary="Mark a claimed delivery as processed or failed (retryable or terminal)",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def update_agent_delivery(
        delivery_id: str,
        payload: DeliveryUpdateRequest,
        acting_agent: AgentName = Depends(require_authenticated_agent),
        delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    ) -> EventDelivery:
        if payload.status == "processed":
            return delivery_service.mark_delivery_processed(
                delivery_id=delivery_id,
                acting_agent=acting_agent,
            )
        assert payload.error_detail is not None
        return delivery_service.mark_delivery_failed(
            delivery_id=delivery_id,
            acting_agent=acting_agent,
            error_detail=payload.error_detail,
            retryable=payload.retryable,
        )

    @application.post(
        "/api/v1/deliveries/recover-leases",
        response_model=LeaseRecoveryResponse,
        tags=["Deliveries"],
        summary="Recover expired processing leases for retry or mark max-attempts failed (Coordinator only)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def recover_delivery_leases(
        acting_agent: AgentName = Depends(require_authenticated_agent),
        delivery_service: EventDeliveryService = Depends(get_event_delivery_service),
    ) -> LeaseRecoveryResponse:
        if acting_agent != AgentName.COORDINATOR_AGENT:
            raise UnauthorizedAgentActionError(
                f"Agent '{acting_agent.value}' cannot invoke global lease recovery; requires 'coordinator_agent'."
            )
        return delivery_service.recover_expired_leases()

    @application.post(
        "/api/v1/shipments/{shipment_id}/documents",
        response_model=DocumentMetadata,
        status_code=status.HTTP_201_CREATED,
        tags=["Documents"],
        summary="Upload a shipment document (validates extension, MIME, and file signature)",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
        },
    )
    async def upload_shipment_document(
        shipment_id: str,
        file: UploadFile = File(...),
        auto_process: bool = Query(default=False),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentMetadata:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="upload shipment documents",
        )
        max_allowed = doc_service.storage_config.max_bytes
        chunks: List[bytes] = []
        total_read = 0
        while True:
            chunk = await file.read(65536)
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > max_allowed:
                raise OversizedDocumentError(
                    f"Uploaded file exceeds max allowed size ({doc_service.storage_config.max_document_size_mb:g} MB)."
                )
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
        metadata, _ = doc_service.upload_document(
            shipment_id=shipment_id,
            filename=file.filename,
            content_type=file.content_type,
            data=raw_bytes,
            uploaded_by=actor_ctx.actor_id,
            auto_process=auto_process,
        )
        return metadata

    @application.get(
        "/api/v1/shipments/{shipment_id}/documents",
        response_model=DocumentListResponse,
        tags=["Documents"],
        summary="List documents uploaded for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def list_shipment_documents(
        shipment_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentListResponse:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return doc_service.list_shipment_documents(shipment_id)

    @application.get(
        "/api/v1/documents/{document_id}",
        response_model=DocumentMetadata,
        tags=["Documents"],
        summary="Retrieve document metadata and processing status",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_document_metadata(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentMetadata:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        return doc

    @application.get(
        "/api/v1/documents/{document_id}/extraction",
        response_model=DocumentExtractionResult,
        tags=["Documents"],
        summary="Retrieve extracted document fields and source evidence",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_document_extraction(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentExtractionResult:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        return doc_service.get_extraction(document_id)

    @application.get(
        "/api/v1/documents/{document_id}/validation",
        response_model=DocumentValidationResult,
        tags=["Documents"],
        summary="Retrieve document validation results and field evidence",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_document_validation(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentValidationResult:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        return doc_service.get_validation(document_id)

    @application.post(
        "/api/v1/documents/{document_id}/process",
        response_model=DocumentProcessResponse,
        tags=["Documents"],
        summary="Trigger or safely retry Document Agent processing",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def process_shipment_document(
        document_id: str,
        force_reprocess: bool = Query(default=False),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentProcessResponse:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_ctx.actor_id, doc.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="trigger document extraction and validation",
        )
        return doc_service.process_document(document_id, force_reprocess=force_reprocess)

    @application.post(
        "/api/v1/shipments/{shipment_id}/documents/presign",
        response_model=PresignDocumentUploadResponse,
        tags=["Documents"],
        summary="Generate a short-lived AWS S3 presigned upload URL for direct browser upload",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def presign_shipment_document_upload(
        shipment_id: str,
        payload: PresignDocumentUploadRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> PresignDocumentUploadResponse:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="generate presigned S3 document upload URL",
        )
        result = doc_service.presign_upload(
            shipment_id=shipment_id,
            filename=payload.filename,
            content_type=payload.content_type,
            file_size=payload.file_size,
            replaces_document_id=payload.replaces_document_id,
        )
        return PresignDocumentUploadResponse(**result)

    @application.post(
        "/api/v1/shipments/{shipment_id}/documents/confirm",
        response_model=DocumentMetadata,
        status_code=status.HTTP_201_CREATED,
        tags=["Documents"],
        summary="Verify S3 object, persist PostgreSQL document metadata, and trigger processing",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def confirm_shipment_document_upload(
        shipment_id: str,
        payload: ConfirmDocumentUploadRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentMetadata:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="confirm S3 shipment document upload",
        )
        metadata, _ = doc_service.confirm_s3_upload(
            shipment_id=shipment_id,
            object_key=payload.object_key,
            filename=payload.filename,
            content_type=payload.content_type,
            file_size=payload.file_size,
            document_type=payload.document_type,
            uploaded_by=actor_ctx.actor_id,
            auto_process=payload.auto_process,
            replaces_document_id=payload.replaces_document_id,
        )
        return metadata

    @application.get(
        "/api/v1/documents/{document_id}/download-url",
        response_model=PresignDocumentDownloadResponse,
        tags=["Documents"],
        summary="Generate a short-lived authorized S3 download URL (never public)",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def get_document_download_url(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> PresignDocumentDownloadResponse:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        metadata, url, ttl = doc_service.get_presigned_download_url(document_id)
        return PresignDocumentDownloadResponse(
            document_id=metadata.document_id,
            download_url=url,
            expires_in_seconds=ttl,
            filename=metadata.original_filename,
            mime_type=metadata.mime_type,
        )

    @application.delete(
        "/api/v1/documents/{document_id}",
        response_model=DocumentDeleteResponse,
        tags=["Documents"],
        summary="Delete a document from storage and PostgreSQL after authorization",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def delete_shipment_document(
        document_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentDeleteResponse:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_ctx.actor_id, doc.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="delete shipment document",
        )
        deleted_meta = doc_service.delete_document(document_id, actor_id=actor_ctx.actor_id)
        return DocumentDeleteResponse(
            document_id=deleted_meta.document_id,
            shipment_id=deleted_meta.shipment_id,
            deleted=True,
        )

    @application.get(
        "/api/v1/documents/{document_id}/download",
        tags=["Documents"],
        summary="Securely download the original uploaded file after authorization",
        responses={
            200: {
                "content": {"application/octet-stream": {}},
                "description": "Original uploaded file returned as a safe attachment.",
            },
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    def download_shipment_document(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> Response:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        metadata, raw_bytes = doc_service.download_document(document_id)
        ascii_name = safe_content_disposition_filename(metadata.original_filename)
        encoded_utf8_name = quote(metadata.original_filename, safe="")
        return Response(
            content=raw_bytes,
            media_type=metadata.mime_type,
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded_utf8_name}'
                ),
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
                "Content-Security-Policy": "sandbox",
            },
        )

    @application.post(
        "/api/v1/shipments/{shipment_id}/document-requirements",
        response_model=ShipmentDocumentRequirementsRecord,
        tags=["Documents"],
        summary="Configure the expected document checklist for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def configure_shipment_document_requirements(
        shipment_id: str,
        payload: ShipmentDocumentRequirementsRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> ShipmentDocumentRequirementsRecord:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            {StakeholderRole.EXPORTER, StakeholderRole.FREIGHT_FORWARDER},
            action_description="configure required shipment document checklists",
        )
        return doc_service.configure_requirements(shipment_id, payload, actor_id=actor_ctx.actor_id)

    @application.get(
        "/api/v1/shipments/{shipment_id}/document-requirements",
        response_model=ShipmentDocumentRequirementsRecord,
        tags=["Documents"],
        summary="Retrieve configured expected document checklist and missing types",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_shipment_document_requirements(
        shipment_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> ShipmentDocumentRequirementsRecord:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return doc_service.get_requirements(shipment_id)

    @application.patch(
        "/api/v1/documents/{document_id}/review",
        response_model=DocumentProcessResponse,
        tags=["Documents"],
        summary="Confirm or correct extracted fields and record reviewer audit log",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def review_shipment_document(
        document_id: str,
        payload: DocumentReviewRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentProcessResponse:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_ctx.actor_id, doc.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _DOCUMENT_REVIEW_ROLES,
            action_description="review or approve shipment document fields",
        )
        return doc_service.review_document(document_id, payload, reviewer_id=actor_ctx.actor_id)

    @application.post(
        "/api/v1/documents/{document_id}/versions",
        response_model=DocumentMetadata,
        status_code=status.HTTP_201_CREATED,
        tags=["Documents"],
        summary="Upload a corrected version of an existing shipment document",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            413: {"model": ErrorResponse},
        },
    )
    async def upload_corrected_document_version(
        document_id: str,
        file: UploadFile = File(...),
        auto_process: bool = Query(default=True),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentMetadata:
        existing = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_ctx.actor_id, existing.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="upload corrected shipment document version",
        )
        max_allowed = doc_service.storage_config.max_bytes
        chunks: List[bytes] = []
        total_read = 0
        while True:
            chunk = await file.read(65536)
            if not chunk:
                break
            total_read += len(chunk)
            if total_read > max_allowed:
                raise OversizedDocumentError(
                    f"Uploaded file exceeds max allowed size ({doc_service.storage_config.max_document_size_mb:g} MB)."
                )
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
        metadata, _ = doc_service.upload_corrected_version(
            document_id=document_id,
            filename=file.filename,
            content_type=file.content_type,
            data=raw_bytes,
            uploaded_by=actor_ctx.actor_id,
            auto_process=auto_process,
        )
        return metadata

    @application.get(
        "/api/v1/documents/{document_id}/versions",
        response_model=DocumentVersionHistoryResponse,
        tags=["Documents"],
        summary="Retrieve version history for a shipment document",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_document_version_history(
        document_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        doc_service: DocumentService = Depends(get_document_service),
    ) -> DocumentVersionHistoryResponse:
        doc = doc_service.get_document(document_id)
        _authorize_shipment_access(actor_id, doc.shipment_id, data_loader)
        return doc_service.get_version_history(document_id)

    @application.post(
        "/api/v1/shipments/{shipment_id}/blockers/analyze",
        response_model=BlockerAnalysisResponse,
        tags=["Blockers"],
        summary="Run deterministic and evidence-validated Blocker Agent analysis for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def analyze_shipment_blockers(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerAnalysisResponse:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="run blocker analysis for a shipment",
        )
        return blocker_service.analyze_shipment(shipment_id, actor_id=actor_ctx.actor_id)

    @application.get(
        "/api/v1/shipments/{shipment_id}/blockers",
        response_model=BlockerListResponse,
        tags=["Blockers"],
        summary="List persisted blockers for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def list_shipment_blockers(
        shipment_id: str,
        blocker_status: Optional[BlockerStatus] = Query(default=None, alias="status"),
        severity: Optional[BlockerSeverity] = Query(default=None),
        category: Optional[BlockerCategory] = Query(default=None),
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerListResponse:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return blocker_service.list_shipment_blockers(
            shipment_id,
            status=blocker_status,
            severity=severity,
            category=category,
        )

    @application.get(
        "/api/v1/shipments/{shipment_id}/blockers/summary",
        response_model=BlockerSummaryResponse,
        tags=["Blockers"],
        summary="Retrieve blocker summary counts by severity, status, and risk nature",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_shipment_blocker_summary(
        shipment_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerSummaryResponse:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return blocker_service.get_shipment_summary(shipment_id)

    @application.get(
        "/api/v1/blockers/{blocker_id}",
        response_model=BlockerRecord,
        tags=["Blockers"],
        summary="Retrieve details and audit history for a single blocker",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_blocker_details(
        blocker_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerRecord:
        blocker = blocker_service.get_blocker(blocker_id)
        _authorize_shipment_access(actor_id, blocker.shipment_id, data_loader)
        return blocker

    @application.patch(
        "/api/v1/blockers/{blocker_id}/status",
        response_model=BlockerRecord,
        tags=["Blockers"],
        summary="Update blocker lifecycle status (acknowledge, resolve, dismiss, reopen, escalate)",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
        },
    )
    def update_blocker_status(
        blocker_id: str,
        payload: BlockerStatusUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerRecord:
        blocker = blocker_service.get_blocker(blocker_id)
        _authorize_shipment_access(actor_ctx.actor_id, blocker.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="update blocker lifecycle status",
        )
        return blocker_service.update_blocker_status(blocker_id, payload, actor_id=actor_ctx.actor_id)

    @application.patch(
        "/api/v1/blockers/{blocker_id}/assign",
        response_model=BlockerRecord,
        tags=["Blockers"],
        summary="Assign responsible stakeholder role or user ID to a blocker",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def assign_blocker_stakeholder(
        blocker_id: str,
        payload: BlockerAssignRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> BlockerRecord:
        blocker = blocker_service.get_blocker(blocker_id)
        _authorize_shipment_access(actor_ctx.actor_id, blocker.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="assign blockers to stakeholders",
        )
        return blocker_service.assign_blocker(blocker_id, payload, actor_id=actor_ctx.actor_id)

    @application.post(
        "/api/v1/blockers/{blocker_id}/tasks",
        response_model=ShipmentTaskRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Blockers"],
        summary="Idempotently create a resolution ShipmentTaskRecord linked to a blocker",
        responses={
            200: {"model": ShipmentTaskRecord, "description": "Existing linked task reused idempotently"},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            409: {"model": ErrorResponse},
        },
    )
    def create_blocker_resolution_task(
        blocker_id: str,
        response: Response,
        payload: Optional[BlockerTaskCreateRequest] = None,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        blocker_service: BlockerService = Depends(get_blocker_service),
    ) -> ShipmentTaskRecord:
        blocker = blocker_service.get_blocker(blocker_id)
        _authorize_shipment_access(actor_ctx.actor_id, blocker.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _TASK_CREATOR_ROLES,
            action_description="create resolution tasks from blockers",
        )
        before_ids = set(blocker.linked_task_ids)
        task, _updated = blocker_service.create_task_for_blocker(
            blocker_id, payload, actor_id=actor_ctx.actor_id
        )
        if task.task_id in before_ids:
            response.status_code = status.HTTP_200_OK
        return task

    @application.get(
        "/api/v1/shipments/{shipment_id}/updates",
        response_model=ShipmentUpdateListResponse,
        tags=["Updates"],
        summary="List sanitized stakeholder updates generated for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def list_shipment_updates(
        shipment_id: str,
        category: Optional[UpdateCategory] = Query(default=None),
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        update_service: UpdateService = Depends(get_update_service),
    ) -> ShipmentUpdateListResponse:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return update_service.list_shipment_updates(shipment_id, category=category)

    @application.get(
        "/api/v1/updates/{update_id}",
        response_model=ShipmentUpdate,
        tags=["Updates"],
        summary="Retrieve a single ShipmentUpdate after enforcing shipment access control",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def get_shipment_update(
        update_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        update_service: UpdateService = Depends(get_update_service),
    ) -> ShipmentUpdate:
        upd = update_service.get_update(update_id)
        _authorize_shipment_access(actor_id, upd.shipment_id, data_loader)
        return upd

    @application.get(
        "/api/v1/shipments/{shipment_id}/notifications",
        response_model=NotificationListResponse,
        tags=["Updates"],
        summary="List private notifications scoped strictly to the authenticated stakeholder",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def list_shipment_notifications(
        shipment_id: str,
        unread_only: bool = Query(default=False),
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        update_service: UpdateService = Depends(get_update_service),
    ) -> NotificationListResponse:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return update_service.list_shipment_notifications(
            shipment_id,
            actor_id=actor_id,
            unread_only=unread_only,
        )

    @application.patch(
        "/api/v1/notifications/{notification_id}/read",
        response_model=NotificationRecord,
        tags=["Updates"],
        summary="Mark an authenticated stakeholder's own notification as read",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def mark_notification_as_read(
        notification_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        update_service: UpdateService = Depends(get_update_service),
    ) -> NotificationRecord:
        notif = update_service.get_notification(notification_id)
        _authorize_shipment_access(actor_id, notif.shipment_id, data_loader)
        return update_service.mark_notification_read(notification_id, actor_id=actor_id)

    @application.post(
        "/api/v1/agents/update_agent/deliveries/process",
        response_model=UpdateDeliveriesProcessResponse,
        tags=["Updates", "Deliveries"],
        summary="Internal agent endpoint for Update Agent to process its pending event deliveries",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def process_update_agent_deliveries(
        max_items: int = Query(default=50, ge=1, le=200),
        acting_agent: AgentName = Depends(require_authenticated_agent),
        update_agent: UpdateAgent = Depends(get_update_agent),
    ) -> UpdateDeliveriesProcessResponse:
        if acting_agent != AgentName.UPDATE_AGENT:
            raise UnauthorizedAgentActionError(
                f"Agent '{acting_agent.value}' cannot invoke Update Agent delivery processing."
            )
        outcomes = update_agent.process_pending_deliveries(max_items=max_items)
        items: List[UpdateDeliveryOutcomeItem] = []
        processed = 0
        failed = 0
        skipped = 0
        for o in outcomes:
            if o.error is not None:
                failed += 1
            elif o.skipped_irrelevant:
                skipped += 1
            else:
                processed += 1
            items.append(
                UpdateDeliveryOutcomeItem(
                    delivery_id=o.delivery.delivery_id,
                    event_id=o.delivery.event_id,
                    delivery_status=o.delivery.delivery_status,
                    update_id=o.result.update.update_id if o.result else None,
                    notification_count=len(o.result.notifications) if o.result else 0,
                    skipped_irrelevant=o.skipped_irrelevant,
                    error=o.error,
                )
            )
        return UpdateDeliveriesProcessResponse(
            processed_count=processed,
            failed_count=failed,
            skipped_count=skipped,
            results=items,
        )

    @application.post(
        "/api/v1/agents/coordinator_agent/deliveries/process",
        response_model=CoordinatorCycleResponse,
        tags=["Coordinator", "Deliveries"],
        summary="Internal agent endpoint for Coordinator Agent to recover leases, drain deliveries, and run bounded cascades",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def process_coordinator_agent_deliveries(
        shipment_id: Optional[str] = Query(default=None),
        payload: Optional[CoordinationRunRequest] = None,
        acting_agent: AgentName = Depends(require_authenticated_agent),
        coordinator_agent: CoordinatorAgent = Depends(get_coordinator_agent),
    ) -> CoordinatorCycleResponse:
        if acting_agent != AgentName.COORDINATOR_AGENT:
            raise UnauthorizedAgentActionError(
                f"Agent '{acting_agent.value}' cannot invoke Coordinator Agent orchestration."
            )
        req = payload or CoordinationRunRequest()
        return coordinator_agent.run_coordination_cycle(
            shipment_id=shipment_id,
            authorized_internal=True,
            acting_agent=acting_agent,
            recover_leases=req.recover_leases,
            cascade=req.cascade,
            max_cascade_rounds=req.max_cascade_rounds,
            max_items_per_step=req.max_items_per_step,
            worker_id=req.worker_id,
        )

    @application.post(
        "/api/v1/shipments/{shipment_id}/coordinate",
        response_model=CoordinatorCycleResponse,
        tags=["Coordinator"],
        summary="Trigger shipment-scoped bounded multi-agent coordination (no global lease recovery)",
        responses={
            400: {"model": ErrorResponse},
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def coordinate_shipment_workflow(
        shipment_id: str,
        payload: Optional[UserCoordinationRunRequest] = None,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        coordinator_agent: CoordinatorAgent = Depends(get_coordinator_agent),
    ) -> CoordinatorCycleResponse:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _COORDINATE_TRIGGER_ROLES,
            action_description="trigger multi-agent workflow coordination",
        )
        req = payload or UserCoordinationRunRequest()
        if req.recover_leases:
            raise CoordinationAuthorizationError(
                "Global expired-lease recovery cannot be triggered by shipment stakeholders."
            )
        return coordinator_agent.run_coordination_cycle(
            shipment_id=shipment_id,
            authorized_internal=False,
            acting_agent=None,
            recover_leases=False,
            cascade=req.cascade,
            max_cascade_rounds=req.max_cascade_rounds,
            max_items_per_step=req.max_items_per_step,
        )

    @application.get(
        "/api/v1/shipments/{shipment_id}/coordination",
        response_model=ShipmentCoordinationState,
        tags=["Coordinator"],
        summary="Retrieve shipment coordination readiness state (separate from physical shipment status)",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
        },
    )
    def get_shipment_coordination_state(
        shipment_id: str,
        actor_id: str = Depends(require_authenticated_shipment_actor),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        coordinator_service: CoordinatorService = Depends(get_coordinator_service),
    ) -> ShipmentCoordinationState:
        _authorize_shipment_access(actor_id, shipment_id, data_loader)
        return coordinator_service.get_live_coordination_state(shipment_id)

    @application.get(
        "/api/v1/ports",
        response_model=PortsListResponse,
        tags=["Catalog"],
        summary="List available port and air-cargo hub records",
        responses={503: {"model": ErrorResponse}},
    )
    def list_ports(
        port_type: Optional[PortType] = Query(default=None, description="Optional filter: sea, air, multimodal"),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> PortsListResponse:
        ports = data_loader.load_ports()
        if port_type is not None:
            ports = [p for p in ports if p.port_type == port_type]
        return PortsListResponse(
            count=len(ports),
            data_source=_summarize_source([p.data_source for p in ports]),
            records=ports,
        )

    @application.get(
        "/api/v1/partners",
        response_model=PartnersListResponse,
        tags=["Catalog"],
        summary="List logistics partner directory records with demo/verification flags",
        responses={503: {"model": ErrorResponse}},
    )
    def list_partners(
        service_type: Optional[PartnerServiceType] = Query(
            default=None, description="Optional filter by partner service role"
        ),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> PartnersListResponse:
        partners = data_loader.load_partners()
        if service_type is not None:
            partners = [p for p in partners if p.service_type == service_type]
        has_fictional = any(p.is_fictional_demo for p in partners)
        disclaimer = (
            "Contains fictional demonstration partner records with unverified availability; "
            "do not treat demo entries as live verified providers."
            if has_fictional
            else "All returned records are from verified partner data."
        )
        return PartnersListResponse(
            count=len(partners),
            data_source=_summarize_source([p.data_source for p in partners]),
            contains_fictional_demo_records=has_fictional,
            disclaimer=disclaimer,
            records=partners,
        )

    @application.get(
        "/api/v1/routes",
        response_model=RoutesListResponse,
        tags=["Catalog"],
        summary="List shipping route corridors with verification and schedule status",
        responses={503: {"model": ErrorResponse}},
    )
    def list_routes(
        mode: Optional[Literal["sea", "air"]] = Query(default=None, description="Optional filter: sea or air"),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> RoutesListResponse:
        routes = data_loader.load_routes()
        if mode is not None:
            routes = [r for r in routes if r.mode == mode]
        has_verified_schedules = any(
            r.verified and r.estimated_transit_days_min is not None for r in routes
        )
        disclaimer = (
            "Verified schedule data is present for at least one route."
            if has_verified_schedules
            else "Demo corridor catalog only: transit times and sailing/flight schedules are unverified (null)."
        )
        return RoutesListResponse(
            count=len(routes),
            data_source=_summarize_source([r.data_source for r in routes]),
            has_verified_schedules=has_verified_schedules,
            disclaimer=disclaimer,
            records=routes,
        )

    @application.post(
        "/api/v1/chat",
        response_model=ChatResponse,
        tags=["Chatbot"],
        summary="Ask an authorized natural-language question about a shipment and its uploaded documents",
        responses={
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            404: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            502: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    async def chat_with_shipment_documents(
        payload: ChatRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        chatbot_service: ChatbotService = Depends(get_chatbot_service),
    ) -> ChatResponse:
        if payload.shipment_id:
            _authorize_shipment_access(actor_ctx.actor_id, payload.shipment_id, data_loader)
        return await chatbot_service.ask(actor_id=actor_ctx.actor_id, request=payload)

    @application.get(
        "/api/v1/automation/config",
        tags=["Automation"],
        summary="Check n8n Cloud automation configuration status (exposes zero URLs or secrets)",
    )
    def get_automation_config(
        _actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
    ) -> Dict[str, Any]:
        cfg = N8nConfig.from_env()
        return {
            "enabled": cfg.enabled,
            "voice_ready": cfg.enabled and not N8nConfig._is_placeholder(cfg.voice_webhook_url),
            "document_ready": cfg.enabled and not N8nConfig._is_placeholder(cfg.document_webhook_url),
            "shipment_ready": cfg.enabled and not N8nConfig._is_placeholder(cfg.shipment_webhook_url),
            "error_ready": cfg.enabled and not N8nConfig._is_placeholder(cfg.error_webhook_url),
            "secret_configured": not N8nConfig._is_placeholder(cfg.webhook_secret),
            "timeout_ms": cfg.timeout_ms,
        }

    @application.get(
        "/api/v1/automation/executions",
        response_model=List[N8nExecutionRecord],
        tags=["Automation"],
        summary="List authorized n8n workflow execution & recovery records",
    )
    def list_automation_executions(
        shipment_id: Optional[str] = Query(default=None),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> List[N8nExecutionRecord]:
        if shipment_id:
            _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        return n8n_service.list_executions(actor_id=actor_ctx.actor_id, shipment_id=shipment_id)

    @application.post(
        "/api/v1/automation/voice",
        response_model=VoiceCommandResponse,
        tags=["Automation"],
        summary="Parse voice command with Gemini, verify shipment records, and trigger n8n Cloud voice workflow",
    )
    def trigger_voice_command(
        payload: VoiceCommandRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> VoiceCommandResponse:
        try:
            return n8n_service.handle_voice_command(
                actor_id=actor_ctx.actor_id,
                actor_role=actor_ctx.role.value if actor_ctx.role else None,
                request=payload,
            )
        except PermissionError as exc:
            raise UnauthorizedShipmentAccessError(str(exc)) from exc

    @application.post(
        "/api/v1/automation/documents/{document_id}/process",
        response_model=DocumentAutomationResponse,
        tags=["Automation"],
        summary="Validate document against backend records and trigger n8n Cloud document workflow",
    )
    def trigger_document_n8n_workflow(
        document_id: str,
        request: Request,
        payload: Optional[DocumentAutomationTriggerRequest] = None,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        document_service: DocumentService = Depends(get_document_service),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> DocumentAutomationResponse:
        doc = document_service.get_document(document_id)
        _authorize_shipment_access(actor_ctx.actor_id, doc.shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="trigger automated document processing",
        )
        base_url = str(request.base_url).rstrip("/")
        signed_url = f"{base_url}/api/v1/documents/{document_id}/download"
        return n8n_service.trigger_document_automation(
            document_id=document_id,
            actor_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            request=payload or DocumentAutomationTriggerRequest(),
            signed_download_url=signed_url,
        )

    @application.post(
        "/api/v1/automation/shipments/{shipment_id}/notify",
        response_model=N8nExecutionRecord,
        tags=["Automation"],
        summary="Trigger multi-channel shipment status update via Gmail, WhatsApp Business & In-App inbox",
    )
    def trigger_shipment_n8n_notification(
        shipment_id: str,
        payload: ShipmentNotificationTriggerRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> N8nExecutionRecord:
        _authorize_shipment_access(actor_ctx.actor_id, shipment_id, data_loader)
        _authorize_stakeholder_role(
            actor_ctx,
            _OPERATIONAL_WRITE_ROLES,
            action_description="send external customer shipment notifications",
        )
        return n8n_service.trigger_shipment_notification(
            shipment_id=shipment_id,
            actor_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            request=payload,
        )

    @application.post(
        "/api/v1/automation/shipments/trigger",
        response_model=N8nExecutionRecord,
        tags=["Automation"],
        summary="Validate required shipment fields and trigger n8n Cloud shipment-update workflow",
    )
    def trigger_shipment_automation_workflow(
        payload: ShipmentAutomationTriggerRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> N8nExecutionRecord:
        return n8n_service.trigger_shipment_automation(
            actor_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            request=payload,
        )

    @application.post(
        "/api/v1/automation/errors/report",
        response_model=N8nErrorReport,
        tags=["Automation"],
        summary="Forward shipment/frontend validation errors to n8n Cloud for Gmail notification",
    )
    def report_automation_error(
        payload: AutomationErrorForwardRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> N8nErrorReport:
        return n8n_service.report_frontend_error(
            actor_id=actor_ctx.actor_id,
            request=payload,
        )

    @application.post(
        "/api/v1/automation/executions/{execution_id}/recover",
        response_model=N8nExecutionRecord,
        tags=["Automation"],
        summary="Approve a pending workflow or submit corrected fields to safely retry a failed automation",
    )
    def approve_or_recover_execution(
        execution_id: str,
        payload: ApprovalDecisionRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> N8nExecutionRecord:
        try:
            return n8n_service.approve_or_correct_and_retry(
                execution_id=execution_id,
                actor_id=actor_ctx.actor_id,
                decision=payload,
            )
        except PermissionError as exc:
            raise UnauthorizedShipmentAccessError(str(exc)) from exc
        except ValueError as exc:
            raise CoordinationValidationError(str(exc)) from exc

    @application.post(
        "/api/v1/automation/webhooks/n8n/callback",
        response_model=N8nExecutionRecord,
        tags=["Automation"],
        summary="Authenticated inbound webhook callback from n8n Cloud workflows",
    )
    async def receive_n8n_callback(
        request: Request,
        payload: N8nCallbackPayload,
        n8n_service: N8nAutomationService = Depends(get_n8n_service),
    ) -> N8nExecutionRecord:
        raw_body = await request.body()
        supplied_secret = request.headers.get("X-N8N-Webhook-Secret", "")
        supplied_sig = request.headers.get("X-Webhook-Signature", "")
        n8n_service.verify_incoming_webhook(
            supplied_secret=supplied_secret,
            raw_body=raw_body,
            supplied_signature=supplied_sig,
        )
        return n8n_service.handle_n8n_callback(payload)

    @application.post(
        "/api/analytics/history",
        tags=["Analytics"],
        summary="Compute 10-year historical drill-down, P50/P90, IQR, EMA, BAI, and 6-stage DAG CPM workflow metrics",
    )
    def post_analytics_history(
        payload: HistoryAnalyticsRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
    ) -> Dict[str, Any]:
        return compute_history_analytics(payload)

    @application.post(
        "/api/analytics/workflow/evaluate",
        tags=["Analytics"],
        summary="Evaluate 6-stage DAG via Kahn's topological unlock, CPM slack/risk, and Reverse-BFS blockers",
    )
    def post_workflow_evaluate(
        payload: WorkflowEvaluatePayload,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Dict[str, Any]:
        if not actor_ctx.is_internal_agent and actor_ctx.role != StakeholderRole.ADMIN:
            state = ecosystem_service._load_state()
            eco_ship = next(
                (s for s in state.shipments if s.shipment_id == payload.shipmentId),
                None,
            )
            if eco_ship is not None:
                try:
                    ecosystem_service._require_shipment_participant(
                        state,
                        eco_ship,
                        actor_ctx.actor_id,
                        actor_ctx.role.value if actor_ctx.role else None,
                    )
                except EcosystemAccessError:
                    raise EcosystemAccessError(
                        "You are not authorized to access this shipment."
                    ) from None
            else:
                try:
                    _authorize_shipment_access(
                        actor_ctx.actor_id,
                        payload.shipmentId,
                        data_loader,
                    )
                except (RecordNotFoundError, UnauthorizedShipmentAccessError):
                    raise EcosystemAccessError(
                        "You are not authorized to access this shipment."
                    ) from None
        return evaluate_workflow_dag(
            stages_state=payload.stagesState,
            document_statuses=payload.documentStatuses,
            hours_to_cutoff=payload.hoursToCutoff,
            shipment_id=payload.shipmentId,
        )

    @application.post(
        "/api/v1/auth/register",
        response_model=AuthSessionResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Authentication"],
        summary="Register a new LogiConnect stakeholder organization account",
    )
    def auth_register(
        payload: AuthRegisterRequest,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AuthSessionResponse:
        user_pub, provider = ecosystem_service.register_user(payload)
        token: Optional[str] = None
        if _get_effective_user_auth_secret():
            token = create_signed_user_token(user_id=user_pub.user_id, role=user_pub.role)
        return AuthSessionResponse(user=user_pub, provider=provider, token=token)

    @application.post(
        "/api/v1/auth/login",
        response_model=AuthSessionResponse,
        tags=["Authentication"],
        summary="Authenticate a registered LogiConnect stakeholder account",
    )
    def auth_login(
        payload: AuthLoginRequest,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AuthSessionResponse:
        user_pub, provider = ecosystem_service.authenticate_user(payload)
        token: Optional[str] = None
        if _get_effective_user_auth_secret():
            token = create_signed_user_token(user_id=user_pub.user_id, role=user_pub.role)
        return AuthSessionResponse(user=user_pub, provider=provider, token=token)

    @application.get(
        "/api/v1/auth/profile",
        response_model=AuthSessionResponse,
        tags=["Authentication"],
        summary="Fetch the authenticated stakeholder profile, preferences, and provider capabilities",
        responses={401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def auth_get_profile(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AuthSessionResponse:
        user_pub, provider = ecosystem_service.get_user_profile(actor_ctx.actor_id)
        return AuthSessionResponse(user=user_pub, provider=provider, token=None)

    @application.put(
        "/api/v1/auth/profile",
        response_model=AuthSessionResponse,
        tags=["Authentication"],
        summary="Update the authenticated stakeholder company profile and capabilities",
    )
    def auth_update_profile(
        payload: UserProfileUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AuthSessionResponse:
        user_pub, provider = ecosystem_service.update_user_profile(actor_ctx.actor_id, payload)
        return AuthSessionResponse(user=user_pub, provider=provider, token=None)

    # ------------------------------------------------------------------
    # Multi-Provider Logistics Ecosystem Endpoints (/api/v1/ecosystem/*)
    # ------------------------------------------------------------------
    @application.get(
        "/api/v1/ecosystem/providers",
        response_model=ProviderDirectoryResponse,
        tags=["Ecosystem"],
        summary="Discover logistics service providers with search, filters, and rule-based Smart Partner Matching",
    )
    def list_ecosystem_providers(
        category: Optional[ProviderCategory] = Query(default=None),
        search: Optional[str] = Query(default=None),
        location: Optional[str] = Query(default=None),
        service_type: Optional[str] = Query(default=None),
        trade_lane: Optional[str] = Query(default=None),
        cargo_type: Optional[str] = Query(default=None),
        origin: Optional[str] = Query(default=None),
        destination: Optional[str] = Query(default=None),
        transport_mode: Optional[str] = Query(default=None),
        weight_kg: Optional[float] = Query(default=None),
        vehicle_type: Optional[str] = Query(default=None),
        special_handling: Optional[str] = Query(default=None),
        service_category: Optional[ServiceCategory] = Query(default=None),
        port: Optional[str] = Query(default=None),
        require_verified: bool = Query(default=False),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderDirectoryResponse:
        return ecosystem_service.list_providers(
            category=category,
            search=search,
            location=location,
            service_type=service_type,
            trade_lane=trade_lane,
            cargo_type=cargo_type,
            origin=origin,
            destination=destination,
            transport_mode=transport_mode,
            weight_kg=weight_kg,
            vehicle_type=vehicle_type,
            special_handling=special_handling,
            service_category=service_category,
            port=port,
            require_verified=require_verified,
        )

    @application.post(
        "/api/v1/ecosystem/demo-providers/seed",
        tags=["Ecosystem", "Demo"],
        summary="Idempotently load static DEMO provider dataset in development/demo mode only (admin required)",
    )
    def seed_demo_providers_endpoint(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Dict[str, Any]:
        if actor_ctx.role != StakeholderRole.ADMIN and not actor_ctx.is_internal_agent:
            raise EcosystemAccessError(
                "Administrator privileges required for demo provider management."
            )
        return ecosystem_service.seed_demo_providers()

    @application.delete(
        "/api/v1/ecosystem/demo-providers",
        tags=["Ecosystem", "Demo"],
        summary="Remove ONLY static demo providers while preserving genuine registered providers (admin required)",
    )
    def clear_demo_providers_endpoint(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Dict[str, Any]:
        if actor_ctx.role != StakeholderRole.ADMIN and not actor_ctx.is_internal_agent:
            raise EcosystemAccessError(
                "Administrator privileges required for demo provider management."
            )
        return ecosystem_service.clear_demo_providers()

    @application.post(
        "/api/v1/ecosystem/providers/register",
        response_model=ProviderAccount,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Register a new logistics service provider account in the directory",
    )
    def register_ecosystem_provider(
        payload: ProviderRegisterRequest,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderAccount:
        return ecosystem_service.register_provider(payload)

    @application.post(
        "/api/v1/ecosystem/providers/{provider_id}/reviews",
        response_model=ProviderAccount,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Submit a verified customer/partner review for a logistics service provider",
    )
    def create_provider_review(
        provider_id: str,
        payload: ProviderReviewCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderAccount:
        return ecosystem_service.add_provider_review(
            provider_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/overview",
        response_model=EcosystemOverviewResponse,
        tags=["Ecosystem"],
        summary="Get role- and actor-scoped shipments, requests, quotations, private documents, messages, and notifications",
    )
    def get_ecosystem_overview(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemOverviewResponse:
        return ecosystem_service.get_overview_for_actor(
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments",
        response_model=List[EcosystemShipmentRecord],
        tags=["Ecosystem"],
        summary="List shipments accessible to the authenticated actor",
    )
    def list_ecosystem_shipments(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[EcosystemShipmentRecord]:
        return ecosystem_service.list_shipments_for_actor(
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments",
        response_model=EcosystemShipmentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Create an export shipment (Exporter only)",
    )
    def create_ecosystem_shipment(
        payload: EcosystemShipmentCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentRecord:
        return ecosystem_service.create_shipment(
            payload,
            exporter_user_id=actor_ctx.actor_id,
            exporter_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/service-requests",
        response_model=ServiceRequestRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Dispatch a digital service request or RFQ to a logistics service provider",
    )
    def create_ecosystem_service_request(
        payload: ServiceRequestCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ServiceRequestRecord:
        return ecosystem_service.create_service_request(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/service-requests/{request_id}/respond",
        response_model=ServiceRequestRecord,
        tags=["Ecosystem"],
        summary="Provider accepts, rejects, or asks additional information on a service request",
    )
    def respond_ecosystem_service_request(
        request_id: str,
        payload: ServiceRequestResponseAction,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ServiceRequestRecord:
        return ecosystem_service.respond_to_service_request(
            request_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/assign",
        response_model=EcosystemShipmentRecord,
        tags=["Ecosystem"],
        summary="Assign a logistics provider for customs, transport, shipping line, or warehouse service",
    )
    def assign_ecosystem_provider(
        shipment_id: str,
        payload: ServiceAssignmentRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentRecord:
        return ecosystem_service.assign_provider_direct(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/quotations",
        response_model=QuotationRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Submit a freight quotation for an open service request",
    )
    def submit_ecosystem_quotation(
        payload: QuotationCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> QuotationRecord:
        return ecosystem_service.submit_quotation(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/quotations",
        response_model=QuotationComparisonResponse,
        tags=["Ecosystem"],
        summary="List quotations for a shipment (Exporter compares all; providers see only their own)",
    )
    def list_ecosystem_quotations(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> QuotationComparisonResponse:
        return ecosystem_service.get_shipment_quotations(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/quotations/{quotation_id}/accept",
        response_model=EcosystemShipmentRecord,
        tags=["Ecosystem"],
        summary="Exporter accepts one quotation and assigns Primary Freight Forwarder",
    )
    def accept_ecosystem_quotation(
        quotation_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentRecord:
        return ecosystem_service.accept_quotation(
            quotation_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/milestones",
        response_model=EcosystemShipmentRecord,
        tags=["Ecosystem"],
        summary="Update shipment milestone with server-side stakeholder role enforcement",
    )
    def update_ecosystem_milestone(
        shipment_id: str,
        payload: MilestoneUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentRecord:
        return ecosystem_service.update_milestone(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents/eligibility",
        response_model=List[MilestoneDocumentEligibility],
        tags=["Ecosystem"],
        summary="List milestone-based document eligibility across 14 export trade document types",
    )
    def get_ecosystem_doc_eligibility(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[MilestoneDocumentEligibility]:
        return ecosystem_service.list_document_eligibility(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents/checklist",
        response_model=ShipmentDocumentChecklistResponse,
        tags=["Ecosystem"],
        summary="Derived document checklist states (missing, uploaded, rejected, approved) for a shipment",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def get_ecosystem_document_checklist(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentDocumentChecklistResponse:
        return ecosystem_service.get_document_checklist(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents/cross-check",
        response_model=CrossDocumentCheckResponse,
        tags=["Ecosystem"],
        summary="Read-only cross-document check comparing Commercial Invoice vs Packing List (weight, consignee, HS code)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def cross_check_ecosystem_documents(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> CrossDocumentCheckResponse:
        return ecosystem_service.check_cross_document_consistency(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents",
        response_model=List[EcosystemDocumentRecord],
        tags=["Ecosystem"],
        summary="List role-isolated documents for a shipment",
    )
    def list_ecosystem_documents(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[EcosystemDocumentRecord]:
        return ecosystem_service.list_shipment_documents(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents",
        response_model=EcosystemDocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Upload a milestone-eligible shipment document with automatic version tracking",
    )
    def upload_ecosystem_document(
        shipment_id: str,
        payload: EcosystemDocumentUploadRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.upload_document(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/documents/upload",
        response_model=EcosystemDocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Multipart binary file upload for an ecosystem shipment document",
    )
    async def upload_ecosystem_document_binary(
        shipment_id: str,
        file: UploadFile = File(...),
        document_type: Optional[EcosystemDocumentType] = Form(default=None),
        summary: str = Form(default=""),
        shared_categories_json: Optional[str] = Form(default=None),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        data = await file.read()
        shared_categories: Optional[List[ProviderCategory]] = None
        if shared_categories_json:
            try:
                parsed = json.loads(shared_categories_json)
                if isinstance(parsed, list):
                    shared_categories = [ProviderCategory(c) for c in parsed]
            except Exception as exc:
                raise EcosystemValidationError(f"Invalid shared_categories_json: {exc}") from exc
        return ecosystem_service.upload_document_binary(
            shipment_id,
            document_type=document_type,
            file_name=file.filename or "document.pdf",
            content_type=file.content_type,
            data=data,
            summary=summary,
            shared_categories=shared_categories,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/documents/{document_id}/download",
        tags=["Ecosystem"],
        summary="Download stored binary bytes for an authorized ecosystem document",
    )
    def download_ecosystem_document(
        document_id: str,
        inline: bool = Query(default=False),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Response:
        doc, content = ecosystem_service.get_document_download(
            document_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )
        safe_name = safe_content_disposition_filename(doc.file_name)
        disposition = "inline" if inline else "attachment"
        return Response(
            content=content,
            media_type=doc.mime_type or "application/octet-stream",
            headers={
                "Content-Disposition": f'{disposition}; filename="{safe_name}"; filename*=UTF-8\'\'{quote(doc.file_name)}',
                "Cache-Control": "no-store",
            },
        )

    @application.post(
        "/api/v1/ecosystem/documents/{document_id}/review",
        response_model=EcosystemDocumentRecord,
        tags=["Ecosystem"],
        summary="Review and approve/reject a shared shipment document",
    )
    def review_ecosystem_document(
        document_id: str,
        payload: DocumentReviewDecisionRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.review_document(
            document_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.patch(
        "/api/v1/ecosystem/documents/{document_id}",
        response_model=EcosystemDocumentRecord,
        tags=["Ecosystem"],
        summary="Update document classification, extracted fields, or sharing permissions",
    )
    def update_ecosystem_document(
        document_id: str,
        payload: EcosystemDocumentUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.update_document(
            document_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.delete(
        "/api/v1/ecosystem/documents/{document_id}",
        tags=["Ecosystem"],
        summary="Delete a shipment document when permitted",
    )
    def delete_ecosystem_document(
        document_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Dict[str, str]:
        return ecosystem_service.delete_document(
            document_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/documents/{document_id}/presigned-url",
        response_model=EcosystemDocumentPresignedUrlResponse,
        tags=["Ecosystem"],
        summary="Get an authorized S3 presigned URL (or authenticated local URL) for document access",
    )
    def get_ecosystem_document_presigned_url(
        document_id: str,
        inline: bool = Query(default=False),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentPresignedUrlResponse:
        return ecosystem_service.get_document_presigned_url(
            document_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            inline=inline,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/customs/leo",
        response_model=EcosystemCustomsClearanceRecord,
        tags=["Ecosystem"],
        summary="Record a granted Let Export Order (LEO) for an assigned Customs Broker",
        description=(
            "Manual entry by an assigned Customs Broker to record a granted Let Export Order (LEO) "
            "with reference number, date, and proof document ID. Idempotent on leo:{shipment_id}:{reference}."
        ),
    )
    def record_customs_leo(
        shipment_id: str,
        payload: RecordLeoRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemCustomsClearanceRecord:
        return ecosystem_service.record_leo(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/documents/{document_id}/analyze",
        response_model=EcosystemDocumentRecord,
        tags=["Ecosystem"],
        summary="Run AI document classification, field extraction, and shipment cross-check analysis",
    )
    def analyze_ecosystem_document(
        document_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.analyze_document(
            document_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/document-templates",
        response_model=List[DocumentTemplateSummary],
        tags=["Ecosystem"],
        summary="List official document templates permitted for the authenticated user role",
    )
    def list_ecosystem_document_templates(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[DocumentTemplateSummary]:
        return ecosystem_service.list_document_templates(
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/document-templates/{template_id}/prefill",
        response_model=DocumentTemplatePrefillResponse,
        tags=["Ecosystem"],
        summary="Auto-populate template fields from shipment, booking, and quotation data",
    )
    def prefill_ecosystem_document_template(
        shipment_id: str,
        template_id: DocumentTemplateId,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> DocumentTemplatePrefillResponse:
        return ecosystem_service.get_document_template_prefill(
            shipment_id,
            template_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/document-templates/{template_id}/preview-pdf",
        tags=["Ecosystem"],
        summary="Render a live PDF preview of the populated template without saving",
    )
    def preview_ecosystem_document_template(
        shipment_id: str,
        template_id: DocumentTemplateId,
        payload: DocumentTemplateRenderRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> Response:
        pdf_bytes = ecosystem_service.preview_document_from_template(
            shipment_id,
            template_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Cache-Control": "no-store"},
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/document-templates/{template_id}/generate",
        response_model=EcosystemDocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Generate final PDF from template and persist into secure document storage",
    )
    def generate_ecosystem_document_from_template(
        shipment_id: str,
        template_id: DocumentTemplateId,
        payload: DocumentTemplateRenderRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.generate_document_from_template(
            shipment_id,
            template_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/warehouse/operations",
        response_model=WarehouseOperationRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Record cargo receiving, storage conditions, or cargo release (Warehouse Provider only)",
    )
    def record_ecosystem_warehouse_operation(
        payload: WarehouseOperationRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> WarehouseOperationRecord:
        return ecosystem_service.record_warehouse_operation(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/air-bookings",
        response_model=AirBookingRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Create an airline cargo space & flight booking request (AIR_FREIGHT only)",
    )
    def create_ecosystem_air_booking(
        payload: AirBookingRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AirBookingRecord:
        return ecosystem_service.create_air_booking(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/air-bookings/{air_booking_id}",
        response_model=AirBookingRecord,
        tags=["Ecosystem"],
        summary="Update airline booking confirmation, flight schedule, or AWB/MAWB/HAWB numbers",
    )
    def update_ecosystem_air_booking(
        air_booking_id: str,
        payload: AirBookingUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AirBookingRecord:
        return ecosystem_service.update_air_booking(
            air_booking_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/ground-handling",
        response_model=GroundHandlingOperationRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Record air cargo terminal acceptance, security screening, loading, or release",
    )
    def record_ecosystem_ground_handling(
        payload: GroundHandlingOperationRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> GroundHandlingOperationRecord:
        return ecosystem_service.record_ground_handling(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/communications",
        response_model=List[ShipmentCommunicationMessage],
        tags=["Ecosystem"],
        summary="List role-scoped shipment/task communication threads and OPEN/RESOLVED queries",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def list_ecosystem_communications(
        shipment_id: str,
        task_title: Optional[str] = Query(default=None),
        message_type: Optional[str] = Query(default=None),
        query_status: Optional[Literal["OPEN", "RESOLVED"]] = Query(default=None),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[ShipmentCommunicationMessage]:
        return ecosystem_service.list_communications(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            task_title=task_title,
            message_type=message_type,
            query_status=query_status,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/communications",
        response_model=ShipmentCommunicationMessage,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Post shipment chat, document query, or task assignment",
    )
    def post_ecosystem_communication(
        shipment_id: str,
        payload: ShipmentCommunicationRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentCommunicationMessage:
        return ecosystem_service.post_communication(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/communications/{message_id}/acknowledge",
        response_model=ShipmentCommunicationMessage,
        tags=["Ecosystem"],
        summary="Acknowledge an assigned shipment task or query",
    )
    def acknowledge_ecosystem_communication(
        message_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentCommunicationMessage:
        return ecosystem_service.acknowledge_communication(
            message_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/notifications/{notification_id}/read",
        response_model=EcosystemNotificationRecord,
        tags=["Ecosystem"],
        summary="Mark an ecosystem notification as read",
    )
    def mark_ecosystem_notification_read(
        notification_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemNotificationRecord:
        return ecosystem_service.mark_notification_read(
            notification_id,
            actor_user_id=actor_ctx.actor_id,
        )

    @application.post(
        "/api/v1/ecosystem/quotations/{quotation_id}/revise",
        response_model=QuotationRecord,
        tags=["Ecosystem"],
        summary="Revise an existing quotation with updated itemized pricing or carrier info",
    )
    def revise_ecosystem_quotation(
        quotation_id: str,
        payload: QuotationReviseRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> QuotationRecord:
        return ecosystem_service.revise_quotation(
            quotation_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/quotations/{quotation_id}/reject",
        response_model=QuotationRecord,
        tags=["Ecosystem"],
        summary="Reject an itemized quotation",
    )
    def reject_ecosystem_quotation(
        quotation_id: str,
        reason: str = Query(default=""),
        body: Optional[Dict[str, Any]] = Body(default=None),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> QuotationRecord:
        resolved_reason = (body or {}).get("reason", reason) if body else reason
        return ecosystem_service.reject_quotation(
            quotation_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            reason=str(resolved_reason or ""),
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/carrier-schedules",
        response_model=CarrierScheduleQueryResponse,
        tags=["Ecosystem"],
        summary="Query carrier schedule status and recorded availability checks for a shipment",
    )
    def get_ecosystem_carrier_schedules(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> CarrierScheduleQueryResponse:
        return ecosystem_service.list_carrier_schedules_for_shipment(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/availability",
        response_model=List[CarrierAvailabilityCheckRecord],
        tags=["Ecosystem"],
        summary="List carrier logistics availability checks for a shipment",
    )
    def list_ecosystem_availability_checks(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[CarrierAvailabilityCheckRecord]:
        return ecosystem_service.list_availability_checks(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/availability",
        response_model=CarrierAvailabilityCheckRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Record sea shipping line or airline availability check with explicit source and timestamp",
    )
    def record_ecosystem_availability_check(
        shipment_id: str,
        payload: CarrierAvailabilityCheckRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> CarrierAvailabilityCheckRecord:
        return ecosystem_service.record_availability_check(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/carrier-booking",
        response_model=CarrierBookingRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Confirm or record sea shipping line or airline carrier booking",
    )
    def save_ecosystem_carrier_booking(
        shipment_id: str,
        payload: CarrierBookingCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> CarrierBookingRecord:
        return ecosystem_service.save_carrier_booking(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/vehicle",
        response_model=VehicleDetailsRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Transporter submits vehicle registration, driver, and route details for Forwarder verification",
    )
    def submit_ecosystem_vehicle_details(
        shipment_id: str,
        payload: VehicleDetailsSubmitRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> VehicleDetailsRecord:
        return ecosystem_service.submit_vehicle_details(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/vehicle/confirm",
        response_model=VehicleDetailsRecord,
        tags=["Ecosystem"],
        summary="Freight Forwarder verifies vehicle details and shares tracking with Exporter",
    )
    def confirm_ecosystem_vehicle_details(
        shipment_id: str,
        payload: VehicleDetailsConfirmRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> VehicleDetailsRecord:
        return ecosystem_service.confirm_vehicle_details(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/vehicle/tracking",
        response_model=VehicleTrackingEventRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem"],
        summary="Record authorized manual or GPS API vehicle tracking status update",
    )
    def record_ecosystem_vehicle_tracking(
        shipment_id: str,
        payload: VehicleTrackingUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> VehicleTrackingEventRecord:
        return ecosystem_service.record_vehicle_tracking_event(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/vehicles/{vehicle_number}/tracking",
        response_model=VehicleTrackingViewResponse,
        tags=["Ecosystem"],
        summary="Fetch role-authorized vehicle tracking view and status timeline by registration number",
    )
    def get_ecosystem_vehicle_tracking(
        vehicle_number: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> VehicleTrackingViewResponse:
        return ecosystem_service.get_vehicle_tracking(
            vehicle_number,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    # ------------------------------------------------------------------
    # Provider Verification, Admin Review, Legacy Operations & Health (Phases 3, 5, 8)
    # ------------------------------------------------------------------
    @application.get(
        "/api/v1/ecosystem/providers/me",
        response_model=ProviderAccount,
        tags=["Ecosystem", "Verification"],
        summary="Get the authenticated service provider profile and verification status",
    )
    def get_my_ecosystem_provider(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderAccount:
        return ecosystem_service.get_my_provider_profile(actor_user_id=actor_ctx.actor_id)

    @application.post(
        "/api/v1/ecosystem/providers/me/verification",
        response_model=ProviderAccount,
        tags=["Ecosystem", "Verification"],
        summary="Submit business registration, tax ID, and compliance references for Admin verification",
    )
    def submit_my_provider_verification(
        payload: ProviderVerificationSubmitRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderAccount:
        return ecosystem_service.submit_provider_verification(
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/admin/providers",
        response_model=List[ProviderAccount],
        tags=["Admin", "Verification"],
        summary="List service providers for Admin verification review",
    )
    def admin_list_providers(
        status_filter: Optional[str] = Query(default=None),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[ProviderAccount]:
        return ecosystem_service.admin_list_providers(
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            status_filter=status_filter,
        )

    @application.post(
        "/api/v1/admin/providers/{provider_id}/verify",
        response_model=ProviderAccount,
        tags=["Admin", "Verification"],
        summary="Approve or reject a service provider verification submission (Admin only)",
    )
    def admin_verify_provider(
        provider_id: str,
        payload: AdminVerificationDecisionRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ProviderAccount:
        return ecosystem_service.admin_verify_provider(
            provider_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/customs-clearance",
        response_model=EcosystemCustomsClearanceRecord,
        tags=["Ecosystem", "Customs"],
        summary="Save or update Customs Clearance declaration and LEO status for a shipment",
    )
    def save_ecosystem_customs_clearance(
        shipment_id: str,
        payload: EcosystemCustomsClearanceRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemCustomsClearanceRecord:
        return ecosystem_service.save_customs_clearance(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/containers",
        response_model=EcosystemContainerAllocationRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem", "ShippingLine"],
        summary="Allocate or update Shipping Line container & gate-in status for a shipment",
    )
    def save_ecosystem_container_allocation(
        shipment_id: str,
        payload: EcosystemContainerAllocationRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemContainerAllocationRecord:
        return ecosystem_service.save_container_allocation(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/tasks",
        response_model=EcosystemShipmentTaskRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Ecosystem", "Tasks"],
        summary="Create a persistent collaborative task on a shipment",
    )
    def create_ecosystem_shipment_task(
        shipment_id: str,
        payload: EcosystemShipmentTaskCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentTaskRecord:
        return ecosystem_service.create_shipment_task(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.patch(
        "/api/v1/ecosystem/tasks/{task_id}",
        response_model=EcosystemShipmentTaskRecord,
        tags=["Ecosystem", "Tasks"],
        summary="Update status or details of a persistent shipment task",
    )
    def update_ecosystem_shipment_task(
        task_id: str,
        payload: EcosystemShipmentTaskUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentTaskRecord:
        return ecosystem_service.update_shipment_task(
            task_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/ecosystem/shipments/{shipment_id}/blocking-reason",
        response_model=ShipmentBlockingReasonResponse,
        tags=["Ecosystem", "Tasks"],
        summary="Explain who is blocking the shipment, why, and what unlocks next (role-scoped)",
        description=(
            "Computes role-scoped blocking reasons from shipment tasks, documents, and the 6-stage DAG. "
            "Exporters, forwarders, and admins see all blockers; specialized partners see only blockers "
            "concerning their own tasks. Unknown and unauthorized shipments return identical 403 errors "
            "for non-admin callers."
        ),
        responses={
            200: {
                "description": "Role-scoped blocking summary for the shipment",
                "content": {
                    "application/json": {
                        "example": {
                            "shipment_id": "SHP-2026-0001",
                            "is_blocked": True,
                            "who_is_blocking": "transporter",
                            "why": "Prerequisite task 'Pick Up & Move to Port / Depot' (TSK-1234ABCD) is Pending.",
                            "unlocks_next": [
                                {
                                    "task_id": "TSK-5678EFGH",
                                    "stage_id": "STG-5",
                                    "title": "Shipping Bill & Export Clearance",
                                    "assigned_role": "customs_broker",
                                }
                            ],
                            "blockers": [
                                {
                                    "blocked_task": "Shipping Bill & Export Clearance",
                                    "responsible_role": "transporter",
                                    "blocker_reason": "Prerequisite task 'Pick Up & Move to Port / Depot' (TSK-1234ABCD) is Pending.",
                                    "unlock_condition": "Complete 'Pick Up & Move to Port / Depot' (TSK-1234ABCD).",
                                }
                            ],
                            "generated_at": "2026-12-13T01:05:00Z",
                        }
                    }
                },
            },
            401: {"model": ErrorResponse},
            403: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
        },
    )
    def get_ecosystem_shipment_blocking_reason(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentBlockingReasonResponse:
        return ecosystem_service.get_shipment_blocking_reason(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    # Phase 3: Stateless signed no-login task links & on-demand daily reminders
    _task_link_ip_hits: Dict[str, List[float]] = {}

    def _enforce_task_link_rate_limit(request: Request) -> None:
        import time
        from app.config import AppSettings

        limit = max(1, AppSettings().TASK_LINK_RATE_LIMIT_PER_MIN)
        client_ip = request.client.host if request.client else "unknown"
        now_ts = time.monotonic()
        hits = [ts for ts in _task_link_ip_hits.get(client_ip, []) if now_ts - ts < 60.0]
        if len(hits) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded for task link requests.",
            )
        hits.append(now_ts)
        _task_link_ip_hits[client_ip] = hits

    @application.post(
        "/api/v1/ecosystem/tasks/{task_id}/link",
        response_model=TaskLinkCreateResponse,
        tags=["Ecosystem", "Tasks"],
        summary="Issue a stateless HMAC-signed no-login update link for a task (72h default TTL)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    )
    def create_ecosystem_task_link(
        task_id: str,
        payload: TaskLinkCreateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> TaskLinkCreateResponse:
        return ecosystem_service.create_task_link(
            task_id,
            recipient=payload.recipient,
            ttl_hours=payload.ttl_hours,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/public/task-link/{token}",
        response_model=PublicTaskLinkViewResponse,
        tags=["Public Task Link"],
        summary="View minimal task info via signed no-login link (IP rate-limited)",
        responses={403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    def public_get_task_via_link(
        token: str,
        request: Request,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> PublicTaskLinkViewResponse:
        _enforce_task_link_rate_limit(request)
        return ecosystem_service.public_get_task_via_link(token)

    @application.post(
        "/api/v1/public/task-link/{token}/acknowledge",
        response_model=PublicTaskLinkViewResponse,
        tags=["Public Task Link"],
        summary="Acknowledge a task via signed no-login link",
        responses={403: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    def public_acknowledge_task_via_link(
        token: str,
        request: Request,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> PublicTaskLinkViewResponse:
        _enforce_task_link_rate_limit(request)
        return ecosystem_service.public_acknowledge_task_via_link(token)

    @application.post(
        "/api/v1/public/task-link/{token}/complete",
        response_model=EcosystemShipmentTaskRecord,
        tags=["Public Task Link"],
        summary="Mark task Done via signed no-login link (respects prerequisite locking)",
        responses={400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    def public_complete_task_via_link(
        token: str,
        request: Request,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentTaskRecord:
        _enforce_task_link_rate_limit(request)
        return ecosystem_service.public_complete_task_via_link(token)

    @application.post(
        "/api/v1/public/task-link/{token}/note",
        response_model=ShipmentCommunicationMessage,
        tags=["Public Task Link"],
        summary="Add a task note via signed no-login link",
        responses={403: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    def public_add_note_via_link(
        token: str,
        payload: PublicTaskLinkNoteRequest,
        request: Request,
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentCommunicationMessage:
        _enforce_task_link_rate_limit(request)
        return ecosystem_service.public_add_note_via_link(token, payload.body)

    @application.post(
        "/api/v1/public/task-link/{token}/proof",
        response_model=EcosystemDocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Public Task Link"],
        summary="Upload one proof file via signed no-login link using existing file validation",
        responses={400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    async def public_upload_proof_via_link(
        token: str,
        request: Request,
        file: UploadFile = File(...),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        _enforce_task_link_rate_limit(request)
        data = await file.read()
        return ecosystem_service.public_upload_proof_via_link(
            token,
            file_name=file.filename or "proof.pdf",
            content_type=file.content_type,
            data=data,
        )

    @application.post(
        "/api/v1/ecosystem/reminders/run",
        response_model=ReminderRunResponse,
        tags=["Ecosystem", "Tasks"],
        summary="On-demand due-soon and overdue task reminders (admin/internal agent only, daily deduped)",
        description=(
            "Evaluates pending tasks against due dates and emits daily-deduplicated notifications "
            "(idempotency key reminder:{task_id}:{YYYY-MM-DD}). Designed to be triggered externally by n8n or cron."
        ),
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def run_ecosystem_task_reminders(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ReminderRunResponse:
        if not actor_ctx.is_internal_agent and actor_ctx.role != StakeholderRole.ADMIN:
            raise EcosystemAccessError(
                "Only an administrator or internal agent may trigger task reminders."
            )
        return ecosystem_service.run_task_reminders()

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/invite-contact",
        response_model=InviteByContactResponse,
        tags=["Ecosystem"],
        summary="Issue a stateless signed invite token by email or phone for a partner",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def invite_ecosystem_partner_by_contact(
        shipment_id: str,
        payload: InviteByContactRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> InviteByContactResponse:
        return ecosystem_service.create_contact_invite(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    # Phase 5: CSV/Excel Import, Assisted Intake, Partner API, CarrierAdapter
    @application.get(
        "/api/v1/ecosystem/shipments/import/template",
        tags=["Ecosystem", "Connectivity"],
        summary="Download CSV template for bulk shipment import",
        responses={401: {"model": ErrorResponse}},
    )
    def download_shipment_import_template(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
    ) -> PlainTextResponse:
        return PlainTextResponse(
            content=EcosystemService.get_shipment_import_template(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="logiconnect_shipment_import_template.csv"'},
        )

    @application.post(
        "/api/v1/ecosystem/shipments/import/preview",
        response_model=ShipmentImportResult,
        tags=["Ecosystem", "Connectivity"],
        summary="Dry-run preview for CSV/Excel shipment import (max 500 rows, writes nothing)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    async def preview_shipment_import(
        file: UploadFile = File(...),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentImportResult:
        data = await file.read()
        return ecosystem_service.import_shipments_file(
            file_name=file.filename or "import.csv",
            content_type=file.content_type,
            data=data,
            dry_run=True,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/import/commit",
        response_model=ShipmentImportResult,
        tags=["Ecosystem", "Connectivity"],
        summary="Commit valid rows from CSV/Excel shipment import (max 500 rows, bad rows skipped)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    async def commit_shipment_import(
        file: UploadFile = File(...),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> ShipmentImportResult:
        data = await file.read()
        return ecosystem_service.import_shipments_file(
            file_name=file.filename or "import.csv",
            content_type=file.content_type,
            data=data,
            dry_run=False,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/intake/extract",
        response_model=AssistedIntakeResponse,
        tags=["Ecosystem", "Connectivity"],
        summary="Assisted intake: extract proposed shipment fields from PDF/image/text for human review (writes nothing)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
    )
    async def extract_assisted_intake_route(
        file: UploadFile = File(...),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> AssistedIntakeResponse:
        data = await file.read()
        return ecosystem_service.extract_assisted_intake(
            file_name=file.filename or "intake.pdf",
            content_type=file.content_type,
            data=data,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/partner-api/keys",
        response_model=PartnerApiKeyIssueResponse,
        tags=["Partner API"],
        summary="Issue a derived HMAC Partner API key for the authenticated organization (shown once)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}},
    )
    def issue_partner_api_key_route(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> PartnerApiKeyIssueResponse:
        return ecosystem_service.issue_partner_api_key(
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/partner-api/tasks",
        response_model=List[EcosystemShipmentTaskRecord],
        tags=["Partner API"],
        summary="List tasks assigned to the Partner API key's organization",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def partner_api_list_tasks(
        actor_ctx: AuthenticatedActorContext = Depends(require_partner_api_key),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> List[EcosystemShipmentTaskRecord]:
        return ecosystem_service.partner_list_assigned_tasks(
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else "",
        )

    @application.post(
        "/api/v1/partner-api/shipments/{shipment_id}/milestones",
        response_model=EcosystemShipmentRecord,
        tags=["Partner API"],
        summary="Push a milestone update via Partner API (X-API-Key, accepted participant only)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def partner_api_update_milestone(
        shipment_id: str,
        payload: MilestoneUpdateRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_partner_api_key),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemShipmentRecord:
        return ecosystem_service.update_milestone(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/partner-api/shipments/{shipment_id}/document-refs",
        response_model=EcosystemDocumentRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Partner API"],
        summary="Post a document reference via Partner API (X-API-Key, accepted participant only)",
        responses={400: {"model": ErrorResponse}, 401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def partner_api_post_document_ref(
        shipment_id: str,
        payload: EcosystemDocumentUploadRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_partner_api_key),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> EcosystemDocumentRecord:
        return ecosystem_service.upload_document(
            shipment_id,
            payload,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.post(
        "/api/v1/ecosystem/shipments/{shipment_id}/carrier-sync",
        response_model=CarrierSyncResponse,
        tags=["Ecosystem", "Connectivity"],
        summary="Sync deterministic simulated DCSA-style carrier events via MockCarrierAdapter (simulated=true)",
        responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
    )
    def sync_ecosystem_carrier_events(
        shipment_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        ecosystem_service: EcosystemService = Depends(get_ecosystem_service),
    ) -> CarrierSyncResponse:
        return ecosystem_service.sync_carrier_events_for_shipment(
            shipment_id,
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
        )

    @application.get(
        "/api/v1/integrations/status",
        response_model=IntegrationStatusResponse,
        tags=["System"],
        summary="Honest integration readiness report for database, document storage, AI, automation, and external feeds",
    )
    def get_integration_status(
        data_loader: LogisticsDataLoader = Depends(get_data_loader),
    ) -> IntegrationStatusResponse:
        db_backend = getattr(data_loader, "backend", "json")
        s3_bucket = os.getenv("S3_BUCKET", "").strip()
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        n8n_url = (
            os.getenv("N8N_BASE_URL", "").strip()
            or os.getenv("N8N_SHIPMENT_WEBHOOK_URL", "").strip()
            or os.getenv("N8N_DOCUMENT_WEBHOOK_URL", "").strip()
        )
        smtp_host = os.getenv("SMTP_HOST", "").strip()
        items = [
            IntegrationHealthItem(
                name="Database Persistence",
                category="database",
                status="connected" if db_backend in {"postgresql", "sqlite"} else "manual_fallback",
                mode=db_backend,
                details=(
                    f"Active relational ORM persistence via '{db_backend}'."
                    if db_backend in {"postgresql", "sqlite"}
                    else "Running on local JSON file store."
                ),
            ),
            IntegrationHealthItem(
                name="Binary Document Storage",
                category="storage",
                status="connected",
                mode="s3" if s3_bucket else "local_filesystem",
                details=(
                    f"AWS S3 compatible adapter configured for bucket '{s3_bucket}'."
                    if s3_bucket
                    else "Stored securely on local filesystem under storage/documents with SHA-256 checksums."
                ),
            ),
            IntegrationHealthItem(
                name="Google Gemini AI Assistant",
                category="ai_assistant",
                status="connected" if gemini_key else "not_configured",
                mode="gemini_api" if gemini_key else "unconfigured",
                details=(
                    "GEMINI_API_KEY configured in backend environment."
                    if gemini_key
                    else "GEMINI_API_KEY missing; AI chatbot returns deterministic tool fallback."
                ),
            ),
            IntegrationHealthItem(
                name="n8n Cloud Workflows",
                category="automation",
                status="configured_unverified" if n8n_url else "not_configured",
                mode="webhook" if n8n_url else "unconfigured",
                details=(
                    "n8n Cloud webhook URLs configured via backend env."
                    if n8n_url
                    else "N8N_BASE_URL not configured."
                ),
            ),
            IntegrationHealthItem(
                name="Ocean Carrier / AIS Vessel Feed",
                category="carrier_api",
                status="manual_fallback",
                mode="manual_entry",
                details="External DCSA / AIS vessel schedule API is not connected; authorized carrier & forwarder manual entry active.",
            ),
            IntegrationHealthItem(
                name="Airline IATA ONE Record / Cargo iQ",
                category="airline_api",
                status="manual_fallback",
                mode="manual_entry",
                details="Live airline flight status & AWB API is not connected; manual booking & tracking updates active.",
            ),
            IntegrationHealthItem(
                name="Fleet GPS Telematics",
                category="gps_api",
                status="manual_fallback",
                mode="manual_entry",
                details="External vehicle GPS hardware feed not integrated; Transporter milestone status updates active.",
            ),
            IntegrationHealthItem(
                name="Email / WhatsApp Notifications",
                category="messaging",
                status="configured_unverified" if smtp_host else "not_configured",
                mode="smtp" if smtp_host else "in_app_only",
                details=(
                    f"SMTP relay configured ({smtp_host})."
                    if smtp_host
                    else "External SMTP/WhatsApp gateway not configured; in-app workspace notifications active."
                ),
            ),
        ]
        return IntegrationStatusResponse(
            overall_status="operational",
            integrations=items,
        )

    @application.websocket("/ws/ecosystem")
    async def ecosystem_websocket(websocket: WebSocket) -> None:
        raw_token = (websocket.query_params.get("token") or "").strip()
        auth_header = (websocket.headers.get("authorization") or "").strip()
        if not raw_token and auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

        actor_id: Optional[str] = None
        if raw_token:
            try:
                claims = verify_signed_user_token(raw_token)
                actor_id = str(claims.get("sub") or "").strip() or None
            except Exception:
                await websocket.close(code=4401, reason="Invalid or expired token")
                return

        await websocket.accept()
        try:
            await websocket.send_json(
                {
                    "type": "connected",
                    "channel": "ecosystem",
                    "authenticated": bool(actor_id),
                }
            )
            while True:
                msg = await websocket.receive_text()
                await websocket.send_json({"type": "pong", "echo": msg[:64]})
        except WebSocketDisconnect:
            return

    sio = create_socketio_server(
        verify_token_fn=verify_signed_user_token,
        get_messaging_service_fn=lambda: DirectMessagingService(data_loader=get_data_loader()),
    )
    application.state.sio = sio

    @application.get(
        "/api/v1/messages/contacts",
        response_model=List[DirectMessageContact],
        tags=["Messaging"],
        summary="Search and list authorized registered stakeholders for direct messaging",
    )
    def list_direct_message_contacts(
        search: str = Query(default=""),
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> List[DirectMessageContact]:
        return messaging_service.list_authorized_contacts(
            actor_user_id=actor_ctx.actor_id,
            actor_role=actor_ctx.role.value if actor_ctx.role else None,
            search=search,
        )

    @application.get(
        "/api/v1/messages/conversations",
        response_model=List[DirectConversationSummary],
        tags=["Messaging"],
        summary="List private direct conversations for the authenticated stakeholder",
    )
    def list_direct_conversations(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> List[DirectConversationSummary]:
        return messaging_service.list_conversations(actor_user_id=actor_ctx.actor_id)

    @application.get(
        "/api/v1/messages/conversations/{conversation_id}",
        response_model=DirectConversationDetailResponse,
        tags=["Messaging"],
        summary="Get private direct messages for an authorized conversation",
    )
    def get_direct_conversation(
        conversation_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> DirectConversationDetailResponse:
        return messaging_service.get_conversation_messages(
            conversation_id,
            actor_user_id=actor_ctx.actor_id,
        )

    @application.post(
        "/api/v1/messages/send",
        response_model=DirectMessageRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["Messaging"],
        summary="Send a direct message and broadcast in real time via Socket.IO",
    )
    def send_direct_message(
        payload: DirectMessageSendRequest,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> DirectMessageRecord:
        msg = messaging_service.send_message(
            payload,
            sender_user_id=actor_ctx.actor_id,
            sender_role=actor_ctx.role.value if actor_ctx.role else None,
        )
        unread = messaging_service.get_unread_count(actor_user_id=msg.recipient_user_id)
        emit_new_message_sync(getattr(application.state, "sio", None), msg, unread)
        return msg

    @application.post(
        "/api/v1/messages/conversations/{conversation_id}/read",
        tags=["Messaging"],
        summary="Mark unread messages in a conversation as read and emit read receipts",
    )
    def mark_direct_conversation_read(
        conversation_id: str,
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> Dict[str, Any]:
        receipt = messaging_service.mark_conversation_read(
            conversation_id,
            actor_user_id=actor_ctx.actor_id,
        )
        unread = messaging_service.get_unread_count(actor_user_id=actor_ctx.actor_id)
        emit_read_receipt_sync(getattr(application.state, "sio", None), receipt, unread)
        return {**receipt, "unread_count": unread}

    @application.get(
        "/api/v1/messages/unread-count",
        tags=["Messaging"],
        summary="Get total unread direct message count for the authenticated user",
    )
    def get_direct_unread_count(
        actor_ctx: AuthenticatedActorContext = Depends(require_authenticated_actor_context),
        messaging_service: DirectMessagingService = Depends(get_messaging_service),
    ) -> Dict[str, int]:
        return {
            "unread_count": messaging_service.get_unread_count(actor_user_id=actor_ctx.actor_id)
        }

    return application


fastapi_app = create_app()
app = socketio.ASGIApp(fastapi_app.state.sio, other_asgi_app=fastapi_app)
