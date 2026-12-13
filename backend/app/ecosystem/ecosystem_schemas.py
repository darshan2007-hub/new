"""Strict Pydantic schemas for LogiConnect multi-provider logistics ecosystem."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_IEC_RE = re.compile(r"^[A-Z0-9]{10}$")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def validate_gstin_format(value: Optional[str]) -> bool:
    """Pure format + Mod-36 checksum validator for 15-char Indian GSTIN (never implies verified)."""
    raw = (value or "").strip().upper()
    if not _GSTIN_RE.match(raw):
        return False
    factor = 1
    total = 0
    for ch in raw[:14]:
        code_point = _GSTIN_CHARS.index(ch)
        digit = code_point * factor
        factor = 2 if factor == 1 else 1
        total += (digit // 36) + (digit % 36)
    check_idx = (36 - (total % 36)) % 36
    return raw[14] == _GSTIN_CHARS[check_idx]


def validate_iec_format(value: Optional[str]) -> bool:
    """Pure format validator for 10-character alphanumeric IEC (never implies verified)."""
    raw = (value or "").strip().upper()
    return bool(_IEC_RE.match(raw))


class ShipmentTransportMode(str, Enum):
    SEA_FREIGHT = "SEA_FREIGHT"
    AIR_FREIGHT = "AIR_FREIGHT"


class ProviderCategory(str, Enum):
    FREIGHT_FORWARDER = "freight_forwarder"
    CUSTOMS_BROKER = "customs_broker"
    TRANSPORTER = "transporter"
    SHIPPING_LINE = "shipping_line"
    WAREHOUSE = "warehouse"
    AIRLINE = "airline"
    GROUND_HANDLER = "ground_handler"
    DESTINATION_AGENT = "destination_agent"
    IMPORTER = "importer"


class ServiceCategory(str, Enum):
    FREIGHT_QUOTATION = "freight_quotation"
    CUSTOMS_CLEARANCE = "customs_clearance"
    CARGO_TRANSPORTATION = "cargo_transportation"
    WAREHOUSING = "warehousing"
    SHIPPING_LINE_BOOKING = "shipping_line_booking"
    AIRLINE_BOOKING = "airline_booking"
    AIRPORT_GROUND_HANDLING = "airport_ground_handling"
    DESTINATION_HANDLING = "destination_handling"


class VerificationStatusEnum(str, Enum):
    VERIFIED = "verified"
    PENDING_VERIFICATION = "pending_verification"
    REJECTED = "rejected"
    UNVERIFIED = "unverified"


class ServiceRequestStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    INFO_REQUESTED = "info_requested"
    QUOTATION_SUBMITTED = "quotation_submitted"
    SELECTED = "selected"
    CLOSED = "closed"


class QuotationStatus(str, Enum):
    SUBMITTED = "submitted"
    REVISED = "revised"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    UNSELECTED = "unselected"
    WITHDRAWN = "withdrawn"


class ShipmentMilestoneStage(str, Enum):
    SHIPMENT_CREATED = "SHIPMENT_CREATED"
    REQUEST_SUBMITTED = "REQUEST_SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    QUOTATION_SUBMITTED = "QUOTATION_SUBMITTED"
    QUOTATION_ACCEPTED = "QUOTATION_ACCEPTED"
    BOOKING_CONFIRMED = "BOOKING_CONFIRMED"
    CARGO_READY = "CARGO_READY"
    PICKUP_SCHEDULED = "PICKUP_SCHEDULED"
    CARGO_PICKED_UP = "CARGO_PICKED_UP"
    PORT_RECEIVED = "PORT_RECEIVED"
    CUSTOMS_CLEARED = "CUSTOMS_CLEARED"
    VESSEL_LOADED = "VESSEL_LOADED"
    BILL_OF_LADING_ISSUED = "BILL_OF_LADING_ISSUED"
    VESSEL_DEPARTED = "VESSEL_DEPARTED"
    DESTINATION_ARRIVED = "DESTINATION_ARRIVED"
    IMPORT_CLEARED = "IMPORT_CLEARED"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY"
    DELIVERED = "DELIVERED"
    SHIPMENT_CLOSED = "SHIPMENT_CLOSED"
    # Air Freight Milestones (24-stage conditional workflow; shared Cargo Ready / Pickup / Delivered reused seamlessly)
    AIR_SHIPMENT_CREATED = "AIR_SHIPMENT_CREATED"
    AIR_QUOTATION_REQUESTED = "AIR_QUOTATION_REQUESTED"
    AIR_QUOTATION_RECEIVED = "AIR_QUOTATION_RECEIVED"
    AIR_QUOTATION_ACCEPTED = "AIR_QUOTATION_ACCEPTED"
    AIR_BOOKING_REQUESTED = "AIR_BOOKING_REQUESTED"
    AIR_BOOKING_CONFIRMED = "AIR_BOOKING_CONFIRMED"
    AIRPORT_CARGO_RECEIVED = "AIRPORT_CARGO_RECEIVED"
    SECURITY_SCREENING_COMPLETED = "SECURITY_SCREENING_COMPLETED"
    EXPORT_CUSTOMS_CLEARED = "EXPORT_CUSTOMS_CLEARED"
    CARGO_ACCEPTED_FOR_CARRIAGE = "CARGO_ACCEPTED_FOR_CARRIAGE"
    AWB_ISSUED = "AWB_ISSUED"
    CARGO_LOADED = "CARGO_LOADED"
    FLIGHT_DEPARTED = "FLIGHT_DEPARTED"
    IN_TRANSIT = "IN_TRANSIT"
    FLIGHT_ARRIVED = "FLIGHT_ARRIVED"
    DESTINATION_CARGO_RECEIVED = "DESTINATION_CARGO_RECEIVED"
    IMPORT_CUSTOMS_CLEARED = "IMPORT_CUSTOMS_CLEARED"
    CARGO_RELEASED = "CARGO_RELEASED"
    AIR_SHIPMENT_CLOSED = "AIR_SHIPMENT_CLOSED"
    BANK_DOCUMENTS_SUBMITTED = "BANK_DOCUMENTS_SUBMITTED"
    PAYMENT_REALISED = "PAYMENT_REALISED"


class EcosystemDocumentType(str, Enum):
    PROFORMA_INVOICE = "proforma_invoice"
    COMMERCIAL_INVOICE = "commercial_invoice"
    PACKING_LIST = "packing_list"
    PURCHASE_ORDER = "purchase_order"
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"
    SHIPPING_BILL = "shipping_bill"
    LET_EXPORT_ORDER = "let_export_order"
    VGM_DECLARATION = "vgm_declaration"
    SHIPPING_INSTRUCTIONS = "shipping_instructions"
    GATE_IN_RECEIPT = "gate_in_receipt"
    BILL_OF_LADING = "bill_of_lading"
    MASTER_BILL_OF_LADING = "master_bill_of_lading"
    HOUSE_BILL_OF_LADING = "house_bill_of_lading"
    SEA_BOOKING_CONFIRMATION = "sea_booking_confirmation"
    FREIGHT_QUOTATION_DOC = "freight_quotation_doc"
    TRANSPORT_ASSIGNMENT_DOC = "transport_assignment_doc"
    ARRIVAL_NOTICE = "arrival_notice"
    DELIVERY_ORDER = "delivery_order"
    PROOF_OF_DELIVERY = "proof_of_delivery"
    AWB = "awb"
    MAWB = "mawb"
    HAWB = "hawb"
    DANGEROUS_GOODS_DECLARATION = "dangerous_goods_declaration"
    SECURITY_SCREENING = "security_screening"
    CARGO_ACCEPTANCE_RECEIPT = "cargo_acceptance_receipt"
    FLIGHT_BOOKING_CONFIRMATION = "flight_booking_confirmation"
    CARGO_LOADING_CONFIRMATION = "cargo_loading_confirmation"
    PRODUCT_CERTIFICATE = "product_certificate"
    OTHER_SHIPMENT_DOCUMENTS = "other_shipment_documents"
    CUSTOMS_DECLARATION = "customs_declaration"
    CLEARANCE_DOCUMENTS = "clearance_documents"
    DELIVERY_CHALLAN = "delivery_challan"
    GOODS_RECEIVED_NOTE = "goods_received_note"
    WAREHOUSE_RELEASE_NOTE = "warehouse_release_note"


class EcosystemDocumentStatus(str, Enum):
    PENDING = "PENDING"
    UPLOADED = "UPLOADED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class ProviderReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_id: str
    author_user_id: Optional[str] = None
    author_name: str
    author_role: Optional[str] = None
    rating: float = Field(..., ge=1.0, le=5.0)
    comment: str
    shipment_id: Optional[str] = None
    source: Literal["platform", "external"] = "platform"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProviderReviewCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: float = Field(..., ge=1.0, le=5.0)
    comment: str = Field(..., min_length=3, max_length=600)
    shipment_id: Optional[str] = None
    source: Literal["platform", "external"] = "platform"


class VerificationHistoryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: VerificationStatusEnum
    reviewer_user_id: str
    reviewer_name: str
    notes: str = ""
    decided_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProviderVerificationSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    registration_number: str = Field(..., min_length=2, max_length=80)
    tax_id: str = Field(default="", max_length=60)
    verification_notes: str = Field(default="", max_length=800)
    document_references: List[str] = Field(default_factory=list)


class AdminVerificationDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["verified", "rejected"]
    notes: str = Field(default="", max_length=800)


class ProviderAccount(BaseModel):
    model_config = ConfigDict(extra="ignore")

    provider_id: str
    user_id: str
    role: str
    company_name: str
    logo_initials: str
    category: ProviderCategory
    location: str
    country: str
    latitude: float
    longitude: float
    services_offered: List[str] = Field(default_factory=list)
    supported_modes: List[Literal["SEA_FREIGHT", "AIR_FREIGHT"]] = Field(
        default_factory=lambda: ["SEA_FREIGHT", "AIR_FREIGHT"]
    )
    operating_regions: List[str] = Field(default_factory=list)
    trade_lanes: List[str] = Field(default_factory=list)
    supported_cargo_types: List[str] = Field(default_factory=list)
    available_vehicle_types: List[str] = Field(default_factory=list)
    max_vehicle_capacity_kg: Optional[float] = None
    is_available: bool = True
    availability_note: str = ""
    contact_name: str
    contact_email: str
    contact_phone: str
    verification_status: VerificationStatusEnum = VerificationStatusEnum.PENDING_VERIFICATION
    registration_number: str = ""
    tax_id: str = ""
    verification_notes: str = ""
    verification_documents: List[str] = Field(default_factory=list)
    verification_submitted_at: Optional[datetime] = None
    verification_history: List[VerificationHistoryEntry] = Field(default_factory=list)
    rating: Optional[float] = None
    rating_source: Literal["platform", "external", "none"] = "none"
    rating_is_demo: bool = False
    review_count: int = 0
    reviews: List[ProviderReview] = Field(default_factory=list)
    completed_jobs_count: int = 0
    estimated_base_rate_inr: Optional[int] = None
    avg_transit_days: Optional[int] = None
    is_demo: bool = False
    description: str = ""
    service_locations: List[str] = Field(default_factory=list)
    special_handling_capabilities: List[str] = Field(default_factory=list)
    indicative_pricing_note: str = ""
    verification_label: Optional[str] = None
    gstin_format_valid: Optional[bool] = None
    iec_format_valid: Optional[bool] = None
    format_validation_status: Literal["UNVERIFIED", "FORMAT_VALID", "PENDING_REVIEW", "VERIFIED"] = "UNVERIFIED"
    profile_complete: bool = True
    missing_profile_fields: List[str] = Field(default_factory=list)
    response_time_hours: Optional[float] = None
    business_address: Optional[str] = None
    road_transport: Optional[bool] = None
    rail_transport: Optional[bool] = None
    fleet_size: Optional[int] = None
    container_handling_capability: Optional[bool] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProviderExclusionDiagnostic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str
    company_name: str
    category: ProviderCategory
    profile_complete: bool
    missing_profile_fields: List[str] = Field(default_factory=list)
    exclusion_reasons: List[str] = Field(default_factory=list)


class ProviderMatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: ProviderAccount
    is_recommended: bool = False
    match_score: int = 0
    score_breakdown: Dict[str, float] = Field(default_factory=dict)
    match_reasons: List[str] = Field(default_factory=list)


class ProviderDirectoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    providers: List[ProviderMatchResult] = Field(default_factory=list)
    unmatched_registered_providers: List[ProviderExclusionDiagnostic] = Field(default_factory=list)


class ProviderRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: Optional[str] = None
    company_name: str = Field(..., min_length=2, max_length=140)
    category: ProviderCategory
    location: str = Field(..., min_length=2, max_length=120)
    country: str = Field(default="India", min_length=2, max_length=80)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    services_offered: List[str] = Field(default_factory=list)
    supported_modes: List[Literal["SEA_FREIGHT", "AIR_FREIGHT"]] = Field(
        default_factory=lambda: ["SEA_FREIGHT", "AIR_FREIGHT"]
    )
    operating_regions: List[str] = Field(default_factory=list)
    trade_lanes: List[str] = Field(default_factory=list)
    supported_cargo_types: List[str] = Field(default_factory=list)
    available_vehicle_types: List[str] = Field(default_factory=list)
    max_vehicle_capacity_kg: Optional[float] = Field(default=None, gt=0)
    is_available: bool = True
    availability_note: str = ""
    contact_name: str = Field(..., min_length=2, max_length=100)
    contact_email: str = Field(..., min_length=5, max_length=140)
    contact_phone: str = Field(default="+91 98000 00000", min_length=4, max_length=40)


class AssignedProviderSlot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ProviderCategory
    provider_id: str
    provider_user_id: str
    company_name: str
    assigned_by: str
    assigned_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    quotation_id: Optional[str] = None
    status: Literal["assigned", "completed"] = "assigned"


class MilestoneHistoryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: ShipmentMilestoneStage
    responsible_provider_id: Optional[str] = None
    responsible_provider_name: str
    responsible_role: str
    updated_by_user_id: str
    notes: str = ""
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EcosystemShipmentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: Optional[str] = None
    transport_mode: ShipmentTransportMode = ShipmentTransportMode.SEA_FREIGHT
    shipment_name: str = Field(..., min_length=3, max_length=160)
    exporter_name: Optional[str] = None
    origin: str = Field(..., min_length=2, max_length=120)
    origin_port: str = Field(..., min_length=2, max_length=120)
    destination: str = Field(..., min_length=2, max_length=120)
    destination_port: str = Field(..., min_length=2, max_length=120)
    cargo_name: str = Field(..., min_length=2, max_length=160)
    cargo_type: str = Field(default="General Cargo", min_length=2, max_length=80)
    hs_code: str = Field(default="0904.11", max_length=32)
    packages_count: Optional[int] = Field(default=None, ge=1)
    gross_weight_kg: float = Field(default=1000.0, gt=0)
    chargeable_weight_kg: Optional[float] = Field(default=None, gt=0)
    dimensions_cm: Optional[str] = Field(default=None, max_length=100)
    container_type: str = Field(default="20ft Standard", max_length=60)
    service_mode_detail: Optional[Literal["FCL", "LCL"]] = None
    container_quantity: Optional[int] = Field(default=None, ge=1)
    preferred_vessel_date: Optional[str] = Field(default=None, max_length=40)
    preferred_flight_date: Optional[str] = Field(default=None, max_length=40)
    cargo_ready_date: Optional[str] = Field(default=None, max_length=40)
    required_service_date: str = Field(default="2026-06-15", max_length=40)
    shipper_details: Optional[str] = Field(default=None, max_length=300)
    consignee_details: Optional[str] = Field(default=None, max_length=300)
    is_dangerous_goods: bool = False
    dg_un_number: Optional[str] = Field(default=None, max_length=40)
    special_handling: Optional[str] = Field(default=None, max_length=300)
    additional_instructions: Optional[str] = Field(default=None, max_length=1000)


class EcosystemShipmentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    transport_mode: ShipmentTransportMode = ShipmentTransportMode.SEA_FREIGHT
    shipment_name: str
    exporter_id: str
    exporter_name: str
    origin: str
    origin_port: str
    destination: str
    destination_port: str
    cargo_name: str
    cargo_type: str
    hs_code: str
    packages_count: Optional[int] = None
    gross_weight_kg: float
    chargeable_weight_kg: Optional[float] = None
    dimensions_cm: Optional[str] = None
    container_type: str
    service_mode_detail: Optional[Literal["FCL", "LCL"]] = None
    container_quantity: Optional[int] = None
    preferred_vessel_date: Optional[str] = None
    preferred_flight_date: Optional[str] = None
    cargo_ready_date: Optional[str] = None
    required_service_date: str
    shipper_details: Optional[str] = None
    consignee_details: Optional[str] = None
    is_dangerous_goods: bool = False
    dg_un_number: Optional[str] = None
    special_handling: Optional[str] = None
    additional_instructions: Optional[str] = None
    quotation_status: str = "pending"
    carrier_booking_status: str = "pending"
    transport_assignment_status: str = "pending"
    assigned_vehicle_id: Optional[str] = None
    assigned_vehicle_number: Optional[str] = None
    current_milestone: ShipmentMilestoneStage = ShipmentMilestoneStage.SHIPMENT_CREATED
    milestone_history: List[MilestoneHistoryEntry] = Field(default_factory=list)
    assigned_providers: Dict[str, AssignedProviderSlot] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceRequestCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    service_category: ServiceCategory
    provider_id: str
    required_service_date: str = Field(..., min_length=4, max_length=40)
    additional_instructions: str = Field(default="", max_length=1000)
    request_type: Optional[Literal["FREIGHT_QUOTATION", "CUSTOMS_CLEARANCE", "TRANSPORT", "WAREHOUSING"]] = None
    customs_port: Optional[str] = Field(default=None, max_length=120)
    hs_code: Optional[str] = Field(default=None, max_length=20)
    pickup_location: Optional[str] = Field(default=None, max_length=200)
    drop_location: Optional[str] = Field(default=None, max_length=200)
    storage_type: Optional[str] = Field(default=None, max_length=80)
    storage_days: Optional[int] = Field(default=None, ge=1, le=365)


class ServiceRequestResponseAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["accept", "reject", "request_info", "close"]
    note: str = Field(default="", max_length=1000)
    available: Optional[bool] = None
    availability_note: str = Field(default="", max_length=400)


class ServiceRequestRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    shipment_id: str
    shipment_name: str
    exporter_id: str
    exporter_name: str
    service_category: ServiceCategory
    provider_id: str
    provider_user_id: str
    provider_name: str
    origin: str
    destination: str
    cargo_summary: str
    required_service_date: str
    additional_instructions: str = ""
    status: ServiceRequestStatus = ServiceRequestStatus.PENDING
    provider_response_note: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class QuotationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_request_id: str
    quotation_type: Literal["freight_forwarder", "transporter"] = "freight_forwarder"
    currency: str = Field(default="INR", min_length=3, max_length=8)
    total_cost: float = Field(..., gt=0)
    freight_charges: Optional[float] = Field(default=None, ge=0)
    transport_charges: Optional[float] = Field(default=None, ge=0)
    handling_charges: Optional[float] = Field(default=None, ge=0)
    customs_charges: Optional[float] = Field(default=None, ge=0)
    other_charges: Optional[float] = Field(default=None, ge=0)
    carrier_or_shipping_line: Optional[str] = Field(default=None, max_length=140)
    vessel_or_flight_info: Optional[str] = Field(default=None, max_length=180)
    origin: Optional[str] = Field(default=None, max_length=120)
    destination: Optional[str] = Field(default=None, max_length=120)
    transit_time_days: int = Field(..., ge=1, le=180)
    service_details: str = Field(..., min_length=3, max_length=800)
    included_charges: List[str] = Field(default_factory=list)
    excluded_charges: List[str] = Field(default_factory=list)
    validity_until: str = Field(..., min_length=4, max_length=40)
    terms: str = Field(default="Standard DCSA / FIATA terms apply.", max_length=600)
    airline_name: Optional[str] = Field(default=None, max_length=120)
    flight_routing: Optional[str] = Field(default=None, max_length=160)
    chargeable_weight_kg: Optional[float] = Field(default=None, gt=0)
    rate_per_kg: Optional[float] = Field(default=None, gt=0)
    fuel_surcharge: Optional[float] = Field(default=None, ge=0)
    security_surcharge: Optional[float] = Field(default=None, ge=0)
    is_estimate: bool = True


class QuotationReviseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_cost: Optional[float] = Field(default=None, gt=0)
    freight_charges: Optional[float] = Field(default=None, ge=0)
    transport_charges: Optional[float] = Field(default=None, ge=0)
    handling_charges: Optional[float] = Field(default=None, ge=0)
    customs_charges: Optional[float] = Field(default=None, ge=0)
    other_charges: Optional[float] = Field(default=None, ge=0)
    carrier_or_shipping_line: Optional[str] = Field(default=None, max_length=140)
    vessel_or_flight_info: Optional[str] = Field(default=None, max_length=180)
    airline_name: Optional[str] = Field(default=None, max_length=120)
    flight_routing: Optional[str] = Field(default=None, max_length=160)
    transit_time_days: Optional[int] = Field(default=None, ge=1, le=180)
    service_details: Optional[str] = Field(default=None, min_length=3, max_length=800)
    included_charges: Optional[List[str]] = None
    excluded_charges: Optional[List[str]] = None
    validity_until: Optional[str] = Field(default=None, min_length=4, max_length=40)
    terms: Optional[str] = Field(default=None, max_length=600)
    revision_note: str = Field(default="", max_length=400)


class QuotationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quotation_id: str
    service_request_id: str
    shipment_id: str
    quotation_type: Literal["freight_forwarder", "transporter"] = "freight_forwarder"
    provider_id: str
    provider_user_id: str
    provider_name: str
    currency: str
    total_cost: float
    freight_charges: Optional[float] = None
    transport_charges: Optional[float] = None
    handling_charges: Optional[float] = None
    customs_charges: Optional[float] = None
    other_charges: Optional[float] = None
    carrier_or_shipping_line: Optional[str] = None
    vessel_or_flight_info: Optional[str] = None
    origin: Optional[str] = None
    destination: Optional[str] = None
    transit_time_days: int
    service_details: str
    included_charges: List[str] = Field(default_factory=list)
    excluded_charges: List[str] = Field(default_factory=list)
    validity_until: str
    terms: str
    airline_name: Optional[str] = None
    flight_routing: Optional[str] = None
    chargeable_weight_kg: Optional[float] = None
    rate_per_kg: Optional[float] = None
    fuel_surcharge: Optional[float] = None
    security_surcharge: Optional[float] = None
    revision_number: int = 1
    is_estimate: bool = True
    revision_note: str = ""
    status: QuotationStatus = QuotationStatus.SUBMITTED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None


class QuotationComparisonResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    selected_quotation_id: Optional[str] = None
    quotations: List[QuotationRecord] = Field(default_factory=list)


class ServiceAssignmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ProviderCategory
    provider_id: str


class MilestoneUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: ShipmentMilestoneStage
    notes: str = Field(default="", max_length=600)


class EcosystemDocumentUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: EcosystemDocumentType
    file_name: str = Field(..., min_length=3, max_length=200)
    mime_type: str = Field(default="application/pdf", max_length=100)
    file_size_bytes: int = Field(..., ge=1, le=25 * 1024 * 1024)
    summary: str = Field(default="", max_length=800)
    shared_categories: Optional[List[ProviderCategory]] = None


class DocumentReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["UNDER_REVIEW", "APPROVED", "REJECTED"]
    review_note: str = Field(default="", max_length=600)


class DocumentReviewHistoryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    reviewer_user_id: str
    reviewer_name: str
    reviewer_role: str
    note: str = ""
    reviewed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EcosystemDocumentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    shipment_id: str
    document_type: EcosystemDocumentType
    file_name: str
    mime_type: str
    file_size_bytes: int
    file_format: Optional[str] = None
    storage_key: Optional[str] = None
    checksum_sha256: Optional[str] = None
    version: int = 1
    previous_document_id: Optional[str] = None
    status: EcosystemDocumentStatus = EcosystemDocumentStatus.UPLOADED
    uploaded_by_user_id: str
    uploaded_by_name: str
    uploaded_by_role: str
    uploaded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    summary: str = ""
    review_note: str = ""
    rejection_reason: str = ""
    reviewed_by_user_id: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    review_history: List[DocumentReviewHistoryEntry] = Field(default_factory=list)
    allowed_categories: List[ProviderCategory] = Field(default_factory=list)
    requires_authorized_external_issuance: bool = False
    issuance_notice: Optional[str] = None
    category: str = "Certificates & Others"
    ai_detected_type: Optional[str] = None
    ai_confidence: Optional[float] = None
    ai_processing_status: str = "processed"
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    detected_shipment_ref: Optional[str] = None
    field_comparison: List[Dict[str, Any]] = Field(default_factory=list)
    ai_disclaimer: str = "AI extraction assists review only and does not constitute legal or official verification."


class EcosystemDocumentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: Optional[EcosystemDocumentType] = None
    summary: Optional[str] = Field(default=None, max_length=600)
    extracted_fields: Optional[Dict[str, Any]] = None
    shared_categories: Optional[List[ProviderCategory]] = None


class EcosystemDocumentPresignedUrlResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    url: str
    expires_in_seconds: int
    storage_backend: str


class MilestoneDocumentEligibility(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: EcosystemDocumentType
    label: str
    eligible: bool
    required_stage: ShipmentMilestoneStage
    reason: str
    external_issuer_note: Optional[str] = None


class DocumentChecklistItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: EcosystemDocumentType
    label: str
    state: Literal["missing", "uploaded", "rejected", "approved"]
    latest_document_id: Optional[str] = None
    latest_version: Optional[int] = None
    review_note: str = ""
    rejection_reason: str = ""
    eligible: bool = True
    required_stage: ShipmentMilestoneStage


class ShipmentDocumentChecklistResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    counts: Dict[str, int] = Field(default_factory=dict)
    items: List[DocumentChecklistItem] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CrossDocumentFlag(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    severity: Literal["error", "warning"] = "error"
    invoice_value: Optional[str] = None
    invoice_source: str = ""
    packing_list_value: Optional[str] = None
    packing_list_source: str = ""
    message: str


class CrossDocumentCheckResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    status: Literal["matched", "mismatch_flagged", "insufficient_data"]
    invoice_document_id: Optional[str] = None
    packing_list_document_id: Optional[str] = None
    flags: List[CrossDocumentFlag] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WarehouseOperationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    operation_type: Literal["cargo_receiving", "storage_update", "cargo_release"]
    bay_location: str = Field(default="CFS-Bay-A4", max_length=80)
    packages_received: int = Field(default=0, ge=0)
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    storage_status: Literal["awaiting_cargo", "received", "in_storage", "released"] = "received"
    remarks: str = Field(default="", max_length=500)


class WarehouseOperationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: str
    shipment_id: str
    provider_id: str
    provider_name: str
    operation_type: Literal["cargo_receiving", "storage_update", "cargo_release"]
    bay_location: str
    packages_received: int
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    storage_status: Literal["awaiting_cargo", "received", "in_storage", "released"]
    remarks: str
    recorded_by_user_id: str
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AirBookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    airline_provider_id: str
    flight_number: str = Field(..., min_length=2, max_length=40)
    departure_airport: str = Field(..., min_length=3, max_length=80)
    arrival_airport: str = Field(..., min_length=3, max_length=80)
    scheduled_departure: str = Field(..., min_length=4, max_length=60)
    scheduled_arrival: str = Field(..., min_length=4, max_length=60)
    booking_reference: Optional[str] = Field(default=None, max_length=60)
    awb_number: Optional[str] = Field(default=None, max_length=60)
    mawb_number: Optional[str] = Field(default=None, max_length=60)
    hawb_number: Optional[str] = Field(default=None, max_length=60)
    space_status: Literal["requested", "confirmed", "waitlisted", "cancelled"] = "requested"
    remarks: str = Field(default="", max_length=600)


class AirBookingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    space_status: Optional[Literal["requested", "confirmed", "waitlisted", "cancelled"]] = None
    booking_status: Optional[
        Literal["requested", "confirmed", "departed", "in_transit", "arrived", "delayed", "cancelled"]
    ] = None
    flight_number: Optional[str] = Field(default=None, max_length=40)
    scheduled_departure: Optional[str] = Field(default=None, max_length=60)
    scheduled_arrival: Optional[str] = Field(default=None, max_length=60)
    actual_departure: Optional[str] = Field(default=None, max_length=60)
    actual_arrival: Optional[str] = Field(default=None, max_length=60)
    awb_number: Optional[str] = Field(default=None, max_length=60)
    mawb_number: Optional[str] = Field(default=None, max_length=60)
    hawb_number: Optional[str] = Field(default=None, max_length=60)
    delay_reason: Optional[str] = Field(default=None, max_length=400)
    remarks: str = Field(default="", max_length=600)


class AirBookingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    air_booking_id: str
    shipment_id: str
    airline_provider_id: str
    airline_user_id: str
    airline_name: str
    flight_number: str
    booking_reference: str
    departure_airport: str
    arrival_airport: str
    scheduled_departure: str
    scheduled_arrival: str
    actual_departure: Optional[str] = None
    actual_arrival: Optional[str] = None
    space_status: Literal["requested", "confirmed", "waitlisted", "cancelled"] = "requested"
    booking_status: Literal[
        "requested", "confirmed", "departed", "in_transit", "arrived", "delayed", "cancelled"
    ] = "requested"
    awb_number: Optional[str] = None
    mawb_number: Optional[str] = None
    hawb_number: Optional[str] = None
    tracking_provenance: Literal["manual_milestone", "carrier_api_unintegrated"] = "manual_milestone"
    delay_reason: Optional[str] = None
    remarks: str = ""
    updated_by_user_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class GroundHandlingOperationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    operation_type: Literal[
        "cargo_acceptance",
        "security_screening",
        "carriage_acceptance",
        "cargo_loading",
        "destination_receiving",
        "cargo_release",
    ]
    terminal_location: str = Field(default="MAA Air Cargo Terminal - Shed 3", max_length=120)
    packages_accepted: int = Field(default=0, ge=0)
    security_screening_status: Literal["pending", "cleared", "hold"] = "cleared"
    screening_method: str = Field(default="X-Ray & ETD Swab", max_length=80)
    uld_number: Optional[str] = Field(default=None, max_length=40)
    remarks: str = Field(default="", max_length=500)


class GroundHandlingOperationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handling_id: str
    shipment_id: str
    provider_id: str
    provider_name: str
    operation_type: Literal[
        "cargo_acceptance",
        "security_screening",
        "carriage_acceptance",
        "cargo_loading",
        "destination_receiving",
        "cargo_release",
    ]
    terminal_location: str
    packages_accepted: int
    security_screening_status: Literal["pending", "cleared", "hold"]
    screening_method: str
    uld_number: Optional[str] = None
    remarks: str
    recorded_by_user_id: str
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentCommunicationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_type: Literal["chat", "document_query", "task_assignment", "task_acknowledgement"] = "chat"
    body: str = Field(..., min_length=1, max_length=1500)
    document_id: Optional[str] = None
    target_provider_category: Optional[ProviderCategory] = None
    task_title: Optional[str] = None


class ShipmentCommunicationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    shipment_id: str
    sender_user_id: str
    sender_name: str
    sender_role: str
    message_type: Literal["chat", "document_query", "task_assignment", "task_acknowledgement"]
    body: str
    document_id: Optional[str] = None
    target_provider_category: Optional[ProviderCategory] = None
    task_title: Optional[str] = None
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class EcosystemNotificationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notification_id: str
    recipient_user_id: str
    recipient_role: str
    shipment_id: str
    category: str
    title: str
    message: str
    is_read: bool = False
    idempotency_key: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ShipmentActivityEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_id: str
    shipment_id: str
    actor_user_id: str
    actor_name: str
    actor_role: str
    action: str
    description: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CarrierAvailabilityCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: ShipmentTransportMode
    carrier_name: str = Field(..., min_length=2, max_length=140)
    carrier_code: str = Field(default="", max_length=40)
    vessel_or_flight_name: str = Field(default="", max_length=120)
    voyage_or_flight_number: str = Field(default="", max_length=60)
    origin_port: str = Field(..., min_length=2, max_length=120)
    destination_port: str = Field(..., min_length=2, max_length=120)
    estimated_departure: str = Field(default="", max_length=60)
    estimated_arrival: str = Field(default="", max_length=60)
    space_or_container_availability: str = Field(default="pending_verification", max_length=120)
    booking_availability: str = Field(default="available_manual_check", max_length=80)
    estimated_freight_charges: Optional[float] = Field(default=None, ge=0)
    currency: str = Field(default="INR", max_length=12)
    source: Literal["external_api", "manual_entry"] = "manual_entry"
    source_label: str = Field(default="Manually entered (Unverified)", max_length=120)
    notes: str = Field(default="", max_length=1000)


class CarrierAvailabilityCheckRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    check_id: str
    shipment_id: str
    mode: ShipmentTransportMode
    carrier_name: str
    carrier_code: str = ""
    vessel_or_flight_name: str = ""
    voyage_or_flight_number: str = ""
    origin_port: str
    destination_port: str
    estimated_departure: str = ""
    estimated_arrival: str = ""
    space_or_container_availability: str = "pending_verification"
    booking_availability: str = "available_manual_check"
    estimated_freight_charges: Optional[float] = None
    currency: str = "INR"
    source: Literal["external_api", "manual_entry"] = "manual_entry"
    source_label: str = "Manually entered (Unverified)"
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    checked_by_user_id: str
    checked_by_name: str
    notes: str = ""


class CarrierScheduleQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    mode: ShipmentTransportMode
    origin_port: str
    destination_port: str
    live_integration_available: bool = False
    integration_message: str
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    recorded_checks: List[CarrierAvailabilityCheckRecord] = Field(default_factory=list)


class CarrierBookingCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: ShipmentTransportMode
    carrier_name: str = Field(..., min_length=2, max_length=140)
    carrier_code: str = Field(default="", max_length=40)
    booking_reference: str = Field(..., min_length=2, max_length=80)
    vessel_or_flight_name: str = Field(default="", max_length=120)
    voyage_or_flight_number: str = Field(default="", max_length=60)
    origin_port: str = Field(..., min_length=2, max_length=120)
    destination_port: str = Field(..., min_length=2, max_length=120)
    scheduled_departure: str = Field(..., min_length=4, max_length=60)
    scheduled_arrival: str = Field(..., min_length=4, max_length=60)
    container_or_space_details: str = Field(default="", max_length=200)
    booking_status: Literal["requested", "confirmed", "cancelled"] = "confirmed"
    source: Literal["external_api", "manual_entry"] = "manual_entry"
    notes: str = Field(default="", max_length=1000)


class CarrierBookingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_id: str
    shipment_id: str
    mode: ShipmentTransportMode
    carrier_name: str
    carrier_code: str = ""
    booking_reference: str
    vessel_or_flight_name: str = ""
    voyage_or_flight_number: str = ""
    origin_port: str
    destination_port: str
    scheduled_departure: str
    scheduled_arrival: str
    container_or_space_details: str = ""
    booking_status: Literal["requested", "confirmed", "cancelled"] = "confirmed"
    source: Literal["external_api", "manual_entry"] = "manual_entry"
    source_label: str = "Manually entered (Unverified)"
    confirmed_by_user_id: str
    confirmed_by_name: str
    confirmed_by_role: str
    confirmed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: str = ""


class VehicleDetailsSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_number: str = Field(..., min_length=4, max_length=32)
    vehicle_type: str = Field(..., min_length=2, max_length=80)
    vehicle_capacity: str = Field(..., min_length=1, max_length=80)
    driver_name: str = Field(..., min_length=2, max_length=100)
    driver_contact: str = Field(..., min_length=5, max_length=40)
    transport_company_name: str = Field(default="", max_length=140)
    pickup_location: str = Field(..., min_length=2, max_length=160)
    delivery_destination: str = Field(..., min_length=2, max_length=160)
    expected_departure_time: str = Field(default="", max_length=60)
    expected_arrival_time: str = Field(default="", max_length=60)
    tracking_reference_id: Optional[str] = Field(default=None, max_length=100)
    gps_available: bool = False
    gps_provider: Optional[str] = Field(default=None, max_length=100)
    notes: str = Field(default="", max_length=1000)


class VehicleDetailsConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = True
    share_with_exporter: bool = True
    notes: str = Field(default="", max_length=1000)


class VehicleDetailsRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: str
    shipment_id: str
    transporter_provider_id: str
    transporter_user_id: str
    transport_company_name: str
    vehicle_number: str
    vehicle_type: str
    vehicle_capacity: str
    driver_name: str
    driver_contact: str
    pickup_location: str
    delivery_destination: str
    expected_departure_time: str = ""
    expected_arrival_time: str = ""
    tracking_reference_id: Optional[str] = None
    gps_available: bool = False
    gps_provider: Optional[str] = None
    confirmation_status: Literal["pending_confirmation", "confirmed", "rejected"] = "pending_confirmation"
    shared_with_exporter: bool = False
    confirmed_by_user_id: Optional[str] = None
    confirmed_by_name: Optional[str] = None
    confirmed_at: Optional[datetime] = None
    current_status: Literal[
        "assigned",
        "en_route_to_pickup",
        "cargo_picked_up",
        "in_transit",
        "reached_port_or_airport",
        "delivered",
        "delay_reported",
    ] = "assigned"
    last_known_location: str = ""
    last_updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: str = ""


class VehicleTrackingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "assigned",
        "en_route_to_pickup",
        "cargo_picked_up",
        "in_transit",
        "reached_port_or_airport",
        "delivered",
        "delay_reported",
    ]
    location: str = Field(..., min_length=2, max_length=160)
    note: str = Field(default="", max_length=1000)
    estimated_arrival: Optional[str] = Field(default=None, max_length=60)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    source: Literal["gps_api", "manual_update"] = "manual_update"


class VehicleTrackingEventRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    shipment_id: str
    vehicle_id: str
    vehicle_number: str
    status: str
    location: str
    note: str = ""
    estimated_arrival: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: Literal["gps_api", "manual_update"] = "manual_update"
    source_label: str = "Authorized Manual Update"
    recorded_by_user_id: str
    recorded_by_name: str
    recorded_by_role: str
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class VehicleTrackingViewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle: VehicleDetailsRecord
    shipment: EcosystemShipmentRecord
    live_gps_available: bool = False
    tracking_status_banner: str
    events: List[VehicleTrackingEventRecord] = Field(default_factory=list)


class EcosystemCustomsClearanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    declaration_ref: str = Field(default="", max_length=80)
    hs_code: str = Field(default="", max_length=40)
    commercial_value: str = Field(default="", max_length=80)
    status: Literal[
        "Documents Pending",
        "Under Verification",
        "Declaration Prepared",
        "Submitted",
        "Examination Required",
        "Clearance Approved",
        "Clearance Rejected",
    ] = "Under Verification"
    pending_requirement: str = Field(default="", max_length=300)
    clearance_date: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=800)


class EcosystemCustomsClearanceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clearance_id: str
    shipment_id: str
    exporter_name: str
    cargo: str
    hs_code: str
    commercial_value: str
    destination: str
    declaration_ref: str
    submission_date: str
    status: str
    pending_requirement: str = ""
    clearance_date: str = ""
    notes: str = ""
    shipping_bill_filed_at: Optional[str] = None
    examination_required: bool = False
    examination_notes: str = ""
    leo_reference_number: Optional[str] = None
    leo_date: Optional[str] = None
    leo_proof_document_id: Optional[str] = None
    updated_by_user_id: str
    updated_by_name: str
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RecordLeoRequest(BaseModel):
    """Manual entry by an assigned Customs Broker to record a granted Let Export Order (LEO)."""

    model_config = ConfigDict(extra="forbid")

    leo_reference_number: str = Field(..., min_length=2, max_length=120)
    leo_date: str = Field(..., min_length=4, max_length=40)
    leo_proof_document_id: str = Field(..., min_length=2, max_length=120)
    shipping_bill_number: str = Field(default="", max_length=120)
    examination_required: bool = False
    examination_notes: str = Field(default="", max_length=500)
    notes: str = Field(default="", max_length=500)


class EcosystemContainerAllocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    booking_ref: str = Field(..., min_length=2, max_length=80)
    container_number: str = Field(..., min_length=4, max_length=40)
    container_type: str = Field(default="40FT High Cube", max_length=80)
    capacity: str = Field(default="26,500 kg / 76 m3", max_length=80)
    allocation_status: Literal["Pending", "Allocated"] = "Allocated"
    gate_in_status: Literal["Not Arrived", "Gate-In Scheduled", "Gate-In Confirmed"] = "Gate-In Scheduled"
    allocation_date: str = Field(default="", max_length=40)
    gate_in_deadline: str = Field(default="", max_length=40)
    remarks: str = Field(default="", max_length=500)


class EcosystemContainerAllocationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    container_id: str
    shipment_id: str
    booking_ref: str
    container_number: str
    container_type: str
    capacity: str
    allocation_status: Literal["Pending", "Allocated"] = "Allocated"
    gate_in_status: Literal["Not Arrived", "Gate-In Scheduled", "Gate-In Confirmed"] = "Gate-In Scheduled"
    allocation_date: str = ""
    gate_in_deadline: str = ""
    remarks: str = ""
    updated_by_user_id: str
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


StageIdLiteral = Literal["STG-1", "STG-2", "STG-3", "STG-4", "STG-5", "STG-6"]


class EcosystemShipmentTaskCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=800)
    assigned_role: str = Field(default="freight_forwarder", max_length=40)
    assigned_to_name: str = Field(default="", max_length=120)
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    due_date: str = Field(default="", max_length=40)
    stage_id: Optional[StageIdLiteral] = None


class EcosystemShipmentTaskUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, max_length=800)
    assigned_role: Optional[str] = Field(default=None, max_length=40)
    assigned_to_name: Optional[str] = Field(default=None, max_length=120)
    priority: Optional[Literal["Low", "Medium", "High", "Urgent"]] = None
    due_date: Optional[str] = Field(default=None, max_length=40)
    status: Optional[Literal["Pending", "In Progress", "Blocked", "Completed"]] = None
    admin_override_reason: Optional[str] = Field(default=None, max_length=400)


class EcosystemShipmentTaskRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    shipment_id: str
    title: str
    description: str = ""
    assigned_role: str
    assigned_to_name: str = ""
    priority: Literal["Low", "Medium", "High", "Urgent"] = "Medium"
    due_date: str = ""
    status: Literal["Pending", "In Progress", "Blocked", "Completed"] = "Pending"
    stage_id: Optional[StageIdLiteral] = None
    is_locked: bool = False
    blocked_by_tasks: List[str] = Field(default_factory=list)
    unlocked_tasks: List[str] = Field(default_factory=list)
    created_by_user_id: str
    created_by_name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BlockingReasonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    blocked_task: str
    responsible_role: str
    blocker_reason: str
    unlock_condition: str


class UnlockNextItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: Optional[str] = None
    stage_id: Optional[str] = None
    title: str
    assigned_role: str


class ShipmentBlockingReasonResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    is_blocked: bool
    who_is_blocking: Optional[str] = None
    why: str
    unlocks_next: List[UnlockNextItem] = Field(default_factory=list)
    blockers: List[BlockingReasonItem] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TaskLinkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient: str = Field(..., min_length=2, max_length=160)
    ttl_hours: Optional[int] = Field(default=None, ge=1, le=720)


class TaskLinkCreateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str
    task_id: str
    shipment_id: str
    recipient: str
    expires_at: datetime
    single_use_supported: bool = False
    revocation_supported: bool = False


class PublicTaskLinkViewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    shipment_id: str
    title: str
    description: str = ""
    assigned_role: str
    status: Literal["Pending", "In Progress", "Blocked", "Completed"]
    due_date: str = ""
    is_locked: bool = False
    recipient: str
    expires_at: datetime


class PublicTaskLinkNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(..., min_length=1, max_length=1500)


class ReminderRunResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evaluated_tasks: int
    due_soon_sent: int
    overdue_sent: int
    deduped_skipped: int
    run_date: str


class InviteByContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Optional[str] = Field(default=None, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=40)
    category: ProviderCategory
    recipient_name: str = Field(default="", max_length=120)


class InviteByContactResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invite_token: str
    shipment_id: str
    contact: str
    category: ProviderCategory
    expires_at: datetime
    stateless_note: str = "Stateless signed invite token; cannot be revoked individually without storage."


class ShipmentImportRowError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row_number: int
    field: str
    raw_value: str = ""
    message: str


class ShipmentImportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dry_run: bool
    file_name: str
    total_rows: int
    valid_count: int
    error_count: int
    created_shipment_ids: List[str] = Field(default_factory=list)
    errors: List[ShipmentImportRowError] = Field(default_factory=list)


class AssistedIntakeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_name: str
    file_format: str
    review_required: bool = True
    proposed_shipment_fields: Dict[str, str] = Field(default_factory=dict)
    extracted_fields: Dict[str, str] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


class PartnerApiKeyIssueResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api_key: str
    organization_id: str
    role: str
    key_version: int
    shown_once: bool = True
    revocation_note: str = "Derived HMAC key; revoke by incrementing PARTNER_API_KEY_VERSION in config."


class CarrierSyncResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipment_id: str
    simulated: bool = True
    adapter: str
    applied_milestone: Optional[ShipmentMilestoneStage] = None
    events: List[Dict[str, str]] = Field(default_factory=list)


class IntegrationHealthItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    category: str
    status: Literal["connected", "configured_unverified", "manual_fallback", "mock_only", "not_configured"]
    mode: str
    details: str


class IntegrationStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_status: str
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    integrations: List[IntegrationHealthItem] = Field(default_factory=list)


class EcosystemOverviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shipments: List[EcosystemShipmentRecord] = Field(default_factory=list)
    service_requests: List[ServiceRequestRecord] = Field(default_factory=list)
    quotations: List[QuotationRecord] = Field(default_factory=list)
    documents: List[EcosystemDocumentRecord] = Field(default_factory=list)
    warehouse_operations: List[WarehouseOperationRecord] = Field(default_factory=list)
    air_bookings: List[AirBookingRecord] = Field(default_factory=list)
    ground_handling_operations: List[GroundHandlingOperationRecord] = Field(default_factory=list)
    availability_checks: List[CarrierAvailabilityCheckRecord] = Field(default_factory=list)
    carrier_bookings: List[CarrierBookingRecord] = Field(default_factory=list)
    vehicles: List[VehicleDetailsRecord] = Field(default_factory=list)
    vehicle_tracking_events: List[VehicleTrackingEventRecord] = Field(default_factory=list)
    customs_clearances: List[EcosystemCustomsClearanceRecord] = Field(default_factory=list)
    container_allocations: List[EcosystemContainerAllocationRecord] = Field(default_factory=list)
    shipment_tasks: List[EcosystemShipmentTaskRecord] = Field(default_factory=list)
    messages: List[ShipmentCommunicationMessage] = Field(default_factory=list)
    notifications: List[EcosystemNotificationRecord] = Field(default_factory=list)
    activity: List[ShipmentActivityEntry] = Field(default_factory=list)


class RegisteredUserRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    email: str
    password_hash: str
    password_salt: str
    name: str
    company: str
    role: str
    title: str = "Operations Lead"
    phone: str = ""
    location: str = ""
    country: str = "India"
    provider_id: Optional[str] = None
    timezone: str = "Asia/Kolkata (IST)"
    date_format: str = "DD MMM YYYY"
    notification_preferences: Optional[Dict[str, bool]] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuthUserPublic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    email: str
    name: str
    company: str
    role: str
    title: str
    phone: str
    location: str
    country: str
    provider_id: Optional[str] = None
    timezone: str = "Asia/Kolkata (IST)"
    date_format: str = "DD MMM YYYY"
    notification_preferences: Optional[Dict[str, bool]] = None
    created_at: datetime


class AuthRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    company: str = Field(..., min_length=2, max_length=160)
    role: str = Field(..., min_length=2, max_length=40)
    title: str = Field(default="Operations Lead", max_length=100)
    phone: str = Field(default="", max_length=40)
    location: str = Field(default="", max_length=120)
    country: str = Field(default="India", max_length=80)
    services_offered: List[str] = Field(default_factory=list)
    supported_modes: List[Literal["SEA_FREIGHT", "AIR_FREIGHT"]] = Field(
        default_factory=lambda: ["SEA_FREIGHT", "AIR_FREIGHT"]
    )
    operating_regions: List[str] = Field(default_factory=list)
    trade_lanes: List[str] = Field(default_factory=list)
    supported_cargo_types: List[str] = Field(default_factory=list)
    available_vehicle_types: List[str] = Field(default_factory=list)
    max_vehicle_capacity_kg: Optional[float] = Field(default=None, gt=0)
    is_available: bool = True
    availability_note: str = ""


class AuthLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    company: Optional[str] = Field(default=None, min_length=2, max_length=160)
    title: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=40)
    location: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, max_length=80)
    services_offered: Optional[List[str]] = None
    supported_modes: Optional[List[Literal["SEA_FREIGHT", "AIR_FREIGHT"]]] = None
    operating_regions: Optional[List[str]] = None
    service_locations: Optional[List[str]] = None
    trade_lanes: Optional[List[str]] = None
    supported_cargo_types: Optional[List[str]] = None
    special_handling_capabilities: Optional[List[str]] = None
    available_vehicle_types: Optional[List[str]] = None
    max_vehicle_capacity_kg: Optional[float] = Field(default=None, gt=0)
    is_available: Optional[bool] = None
    availability_note: Optional[str] = Field(default=None, max_length=300)
    timezone: Optional[str] = Field(default=None, max_length=80)
    date_format: Optional[str] = Field(default=None, max_length=40)
    notification_preferences: Optional[Dict[str, bool]] = None


class AuthSessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user: AuthUserPublic
    provider: Optional[ProviderAccount] = None
    token: Optional[str] = None


DocumentTemplateId = Literal[
    "bill_of_lading",
    "international_freight_quotation",
    "domestic_freight_quotation",
    "commercial_invoice",
]


class DocumentTemplateSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: DocumentTemplateId
    title: str
    subtitle: str
    document_type: EcosystemDocumentType
    allowed_roles: List[str]
    supported_modes: List[ShipmentTransportMode]
    currency: Optional[str] = None
    draft_disclaimer: str


class TemplateLineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Bill of Lading order line fields
    container_marks: str = ""
    packages: str = ""
    description: str = ""
    hs_code: str = ""
    gross_weight: str = ""
    cbm: str = ""
    # Quotation itemized estimate fields
    dims_cm: str = ""
    weight: str = ""
    rate_per_kg: str = ""
    amount: str = ""
    # Commercial Invoice product line fields
    qty: str = ""
    unit: str = ""
    net_weight: str = ""
    unit_price: str = ""
    total_value: str = ""


class TemplateFieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    label: str
    section: str
    required: bool = False
    value: str = ""
    missing: bool = False
    source_hint: str = ""


class DocumentTemplatePrefillResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: DocumentTemplateId
    title: str
    shipment_id: str
    document_type: EcosystemDocumentType
    draft_disclaimer: str
    fields: List[TemplateFieldSpec]
    line_items: List[TemplateLineItem] = Field(default_factory=list)
    missing_mandatory_fields: List[str] = Field(default_factory=list)
    default_shared_categories: List[ProviderCategory] = Field(default_factory=list)


class DocumentTemplateRenderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: Dict[str, str] = Field(default_factory=dict)
    line_items: List[TemplateLineItem] = Field(default_factory=list)
    shared_categories: Optional[List[ProviderCategory]] = None
    file_name: Optional[str] = Field(default=None, max_length=160)
    summary: Optional[str] = Field(default=None, max_length=600)
