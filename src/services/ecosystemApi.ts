import {
  AirBookingRecord,
  CarrierAvailabilityCheckRecord,
  CarrierBookingRecord,
  CarrierScheduleQueryResponse,
  DocumentTemplateId,
  DocumentTemplatePrefillResponse,
  DocumentTemplateSummary,
  EcosystemContainerAllocationRecord,
  EcosystemCustomsClearanceRecord,
  EcosystemDocumentRecord,
  EcosystemDocumentType,
  EcosystemNotificationRecord,
  EcosystemOverviewResponse,
  EcosystemShipmentRecord,
  EcosystemShipmentTaskRecord,
  GroundHandlingOperationRecord,
  IntegrationStatusResponse,
  MilestoneDocumentEligibility,
  ProviderAccount,
  ProviderCategory,
  ProviderMatchResult,
  QuotationRecord,
  ServiceCategory,
  ServiceRequestRecord,
  ShipmentCommunicationMessage,
  ShipmentMilestoneStage,
  ShipmentTransportMode,
  StakeholderRole,
  TemplateLineItem,
  VehicleDetailsRecord,
  VehicleTrackingEventRecord,
  VehicleTrackingStatus,
  VehicleTrackingViewResponse,
  WarehouseOperationRecord,
} from '../types';

export function toBackendRole(role: StakeholderRole): string {
  switch (role) {
    case 'customs':
      return 'customs_broker';
    case 'shipping_liner':
      return 'shipping_line';
    default:
      return role;
  }
}

const TOKEN_STORAGE_KEY = 'logiconnect_auth_token';

export function setSessionAuthToken(token: string | null): void {
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // storage optional in restricted browser modes
  }
}

export function getSessionAuthToken(): string | null {
  try {
    return sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function fromBackendRole(rawRole: string): StakeholderRole {
  switch (rawRole) {
    case 'customs_broker':
      return 'customs';
    case 'shipping_line':
      return 'shipping_liner';
    case 'freight_forwarder':
    case 'transporter':
    case 'warehouse':
    case 'airline':
    case 'ground_handler':
    case 'destination_agent':
    case 'importer':
    case 'exporter':
    case 'admin':
      return rawRole;
    default:
      return 'exporter';
  }
}

export interface AuthUserPublic {
  user_id: string;
  email: string;
  name: string;
  company: string;
  role: string;
  title: string;
  phone: string;
  location: string;
  country: string;
  provider_id?: string | null;
  created_at: string;
}

export interface AuthSessionResponse {
  user: AuthUserPublic;
  provider?: ProviderAccount | null;
  token?: string | null;
}

export async function registerUserApi(payload: {
  name: string;
  email: string;
  password: string;
  company: string;
  role: StakeholderRole;
  title?: string;
  phone?: string;
  location?: string;
  country?: string;
  services_offered?: string[];
  supported_modes?: ShipmentTransportMode[];
  trade_lanes?: string[];
  supported_cargo_types?: string[];
  available_vehicle_types?: string[];
  max_vehicle_capacity_kg?: number;
  is_available?: boolean;
  availability_note?: string;
}): Promise<AuthSessionResponse> {
  const res = await fetch('/api/v1/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ...payload,
      role: toBackendRole(payload.role),
    }),
  });
  return parseJson<AuthSessionResponse>(res);
}

export async function loginUserApi(payload: {
  email: string;
  password: string;
}): Promise<AuthSessionResponse> {
  const res = await fetch('/api/v1/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson<AuthSessionResponse>(res);
}

export async function fetchProfileApi(
  actorId: string,
  role: StakeholderRole
): Promise<AuthSessionResponse> {
  const res = await fetch('/api/v1/auth/profile', {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<AuthSessionResponse>(res);
}

export async function updateProfileApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    name?: string;
    company?: string;
    title?: string;
    phone?: string;
    location?: string;
    country?: string;
    services_offered?: string[];
    supported_modes?: ShipmentTransportMode[];
    operating_regions?: string[];
    service_locations?: string[];
    trade_lanes?: string[];
    supported_cargo_types?: string[];
    special_handling_capabilities?: string[];
    available_vehicle_types?: string[];
    max_vehicle_capacity_kg?: number;
    is_available?: boolean;
    availability_note?: string;
    timezone?: string;
    date_format?: string;
    notification_preferences?: Record<string, boolean>;
  }
): Promise<AuthSessionResponse> {
  const res = await fetch('/api/v1/auth/profile', {
    method: 'PUT',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<AuthSessionResponse>(res);
}

function buildHeaders(
  actorId: string,
  role: StakeholderRole,
  extra?: Record<string, string>
): Record<string, string> {
  const token = getSessionAuthToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    'X-Dev-Actor': actorId,
    'X-Dev-Role': toBackendRole(role),
    ...extra,
  };
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = (await res.json()) as { message?: string; detail?: string };
      msg = body.message || body.detail || msg;
    } catch {
      // ignore parse fallback
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const MILESTONE_STAGE_LABELS: Record<ShipmentMilestoneStage, string> = {
  SHIPMENT_CREATED: '1. Shipment Created',
  REQUEST_SUBMITTED: '2. Request Submitted',
  UNDER_REVIEW: '3. Under Review',
  QUOTATION_SUBMITTED: '4. Quotation Submitted',
  QUOTATION_ACCEPTED: '5. Quotation Accepted',
  BOOKING_CONFIRMED: '6. Booking Confirmed',
  CARGO_READY: '7. Cargo Ready',
  PICKUP_SCHEDULED: '8. Pickup Scheduled',
  CARGO_PICKED_UP: '9. Cargo Picked Up',
  PORT_RECEIVED: '10. Port / CFS Received',
  CUSTOMS_CLEARED: '11. Customs Cleared',
  VESSEL_LOADED: '12. Vessel Loaded',
  BILL_OF_LADING_ISSUED: '13. Bill of Lading Issued',
  VESSEL_DEPARTED: '14. Vessel Departed',
  DESTINATION_ARRIVED: '15. Destination Arrived',
  IMPORT_CLEARED: '16. Import Cleared',
  OUT_FOR_DELIVERY: '17. Out for Delivery',
  DELIVERED: '18. Delivered',
  SHIPMENT_CLOSED: '19. Shipment Closed',
  AIR_SHIPMENT_CREATED: '1. Air Shipment Created',
  AIR_QUOTATION_REQUESTED: '2. Air Quotation Requested',
  AIR_QUOTATION_RECEIVED: '3. Air Quotation Received',
  AIR_QUOTATION_ACCEPTED: '4. Air Quotation Accepted',
  AIR_BOOKING_REQUESTED: '5. Airline Booking Requested',
  AIR_BOOKING_CONFIRMED: '6. Airline Booking Confirmed',
  AIRPORT_CARGO_RECEIVED: '10. Airport Cargo Received',
  SECURITY_SCREENING_COMPLETED: '11. Security Screening Completed',
  EXPORT_CUSTOMS_CLEARED: '12. Export Customs Cleared',
  CARGO_ACCEPTED_FOR_CARRIAGE: '13. Accepted for Carriage',
  AWB_ISSUED: '14. AWB / MAWB Issued',
  CARGO_LOADED: '15. Loaded on Aircraft',
  FLIGHT_DEPARTED: '16. Flight Departed',
  IN_TRANSIT: '17. Flight In Transit',
  FLIGHT_ARRIVED: '18. Flight Arrived',
  DESTINATION_CARGO_RECEIVED: '19. Destination Cargo Received',
  IMPORT_CUSTOMS_CLEARED: '20. Import Customs Cleared',
  CARGO_RELEASED: '21. Cargo Released',
  AIR_SHIPMENT_CLOSED: '24. Air Shipment Closed',
};

export const ECOSYSTEM_DOC_LABELS: Record<EcosystemDocumentType, string> = {
  proforma_invoice: 'Proforma Invoice',
  commercial_invoice: 'Commercial Invoice',
  packing_list: 'Packing List',
  purchase_order: 'Purchase Order',
  certificate_of_origin: 'Certificate of Origin',
  shipping_bill: 'Shipping Bill',
  let_export_order: 'Let Export Order (LEO)',
  vgm_declaration: 'VGM Declaration',
  shipping_instructions: 'Shipping Instructions',
  gate_in_receipt: 'Gate-in Receipt',
  bill_of_lading: 'Bill of Lading',
  master_bill_of_lading: 'Master Bill of Lading (MBL)',
  house_bill_of_lading: 'House Bill of Lading (HBL)',
  sea_booking_confirmation: 'Sea Freight Booking Confirmation',
  freight_quotation_doc: 'Freight Quotation Document',
  transport_assignment_doc: 'Transport Assignment & LR',
  arrival_notice: 'Arrival Notice',
  delivery_order: 'Delivery Order',
  proof_of_delivery: 'Proof of Delivery',
  awb: 'Air Waybill (AWB)',
  mawb: 'Master Air Waybill (MAWB)',
  hawb: 'House Air Waybill (HAWB)',
  dangerous_goods_declaration: 'Dangerous Goods Declaration (IATA DGD)',
  security_screening: 'Air Cargo Security Screening Certificate',
  cargo_acceptance_receipt: 'Air Cargo Acceptance Receipt',
  flight_booking_confirmation: 'Flight Booking Confirmation',
  cargo_loading_confirmation: 'Aircraft Cargo Loading Confirmation',
  product_certificate: 'Product Certificates',
  other_shipment_documents: 'Other Shipment Documents',
  customs_declaration: 'Customs Declaration',
  clearance_documents: 'Clearance Documents',
  delivery_challan: 'Delivery Challan',
  goods_received_note: 'Goods Received Note',
  warehouse_release_note: 'Warehouse Release Note',
};

export async function fetchEcosystemProviders(params: {
  category?: ProviderCategory;
  search?: string;
  location?: string;
  service_type?: string;
  trade_lane?: string;
  cargo_type?: string;
  origin?: string;
  destination?: string;
  transport_mode?: string;
  weight_kg?: number;
  vehicle_type?: string;
  special_handling?: string;
  service_category?: ServiceCategory;
}): Promise<{
  total: number;
  providers: ProviderMatchResult[];
  unmatched_registered_providers?: import('../types').ProviderExclusionDiagnostic[];
}> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim()) {
      qs.set(k, String(v).trim());
    }
  });
  const res = await fetch(`/api/v1/ecosystem/providers?${qs.toString()}`);
  return parseJson<{
    total: number;
    providers: ProviderMatchResult[];
    unmatched_registered_providers?: import('../types').ProviderExclusionDiagnostic[];
  }>(res);
}

export async function seedDemoProvidersApi(): Promise<{
  inserted: number;
  skipped_existing: number;
  total_providers: number;
  total_demo_providers: number;
}> {
  const res = await fetch('/api/v1/ecosystem/demo-providers/seed', { method: 'POST' });
  return parseJson(res);
}

export async function clearDemoProvidersApi(): Promise<{
  removed: number;
  remaining_providers: number;
}> {
  const res = await fetch('/api/v1/ecosystem/demo-providers', { method: 'DELETE' });
  return parseJson(res);
}

export async function submitProviderReviewApi(
  actorId: string,
  role: StakeholderRole,
  providerId: string,
  payload: {
    rating: number;
    comment: string;
    shipment_id?: string;
    source?: 'platform' | 'external';
  }
): Promise<ProviderAccount> {
  const res = await fetch(`/api/v1/ecosystem/providers/${encodeURIComponent(providerId)}/reviews`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<ProviderAccount>(res);
}

export async function registerEcosystemProvider(payload: {
  user_id?: string;
  company_name: string;
  category: ProviderCategory;
  location: string;
  country?: string;
  services_offered?: string[];
  trade_lanes?: string[];
  supported_cargo_types?: string[];
  contact_name: string;
  contact_email: string;
  contact_phone?: string;
}): Promise<ProviderAccount> {
  const res = await fetch('/api/v1/ecosystem/providers/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson<ProviderAccount>(res);
}

export async function fetchEcosystemOverview(
  actorId: string,
  role: StakeholderRole
): Promise<EcosystemOverviewResponse> {
  const res = await fetch('/api/v1/ecosystem/overview', {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<EcosystemOverviewResponse>(res);
}

export async function createEcosystemShipmentApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    shipment_id?: string;
    transport_mode?: ShipmentTransportMode;
    shipment_name: string;
    exporter_name?: string;
    origin: string;
    origin_port: string;
    destination: string;
    destination_port: string;
    cargo_name: string;
    cargo_type: string;
    hs_code: string;
    packages_count?: number;
    gross_weight_kg: number;
    chargeable_weight_kg?: number;
    dimensions_cm?: string;
    container_type: string;
    service_mode_detail?: 'FCL' | 'LCL';
    container_quantity?: number;
    cargo_ready_date?: string;
    required_service_date: string;
    preferred_vessel_date?: string;
    preferred_flight_date?: string;
    shipper_details?: string;
    consignee_details?: string;
    is_dangerous_goods?: boolean;
    dg_un_number?: string;
    special_handling?: string;
    additional_instructions?: string;
  }
): Promise<EcosystemShipmentRecord> {
  const res = await fetch('/api/v1/ecosystem/shipments', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<EcosystemShipmentRecord>(res);
}

export async function createServiceRequestApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    shipment_id: string;
    service_category: ServiceCategory;
    provider_id: string;
    required_service_date: string;
    additional_instructions: string;
  }
): Promise<ServiceRequestRecord> {
  const res = await fetch('/api/v1/ecosystem/service-requests', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<ServiceRequestRecord>(res);
}

export async function respondServiceRequestApi(
  actorId: string,
  role: StakeholderRole,
  requestId: string,
  action: 'accept' | 'reject' | 'request_info' | 'close',
  note: string,
  available?: boolean,
  availability_note?: string
): Promise<ServiceRequestRecord> {
  const res = await fetch(`/api/v1/ecosystem/service-requests/${encodeURIComponent(requestId)}/respond`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify({ action, note, available, availability_note }),
  });
  return parseJson<ServiceRequestRecord>(res);
}

export async function assignProviderDirectApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  category: ProviderCategory,
  providerId: string
): Promise<EcosystemShipmentRecord> {
  const res = await fetch(`/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/assign`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify({ category, provider_id: providerId }),
  });
  return parseJson<EcosystemShipmentRecord>(res);
}

export async function submitQuotationApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    service_request_id: string;
    currency: string;
    freight_charges?: number;
    transport_charges?: number;
    handling_charges?: number;
    customs_charges?: number;
    other_charges?: number;
    total_cost: number;
    transit_time_days: number;
    origin?: string;
    destination?: string;
    service_details: string;
    included_charges: string[];
    excluded_charges: string[];
    validity_until: string;
    terms?: string;
    carrier_or_shipping_line?: string;
    vessel_or_flight_info?: string;
    airline_name?: string;
    flight_routing?: string;
    chargeable_weight_kg?: number;
    rate_per_kg?: number;
    fuel_surcharge?: number;
    security_surcharge?: number;
    is_estimate?: boolean;
  }
): Promise<QuotationRecord> {
  const res = await fetch('/api/v1/ecosystem/quotations', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<QuotationRecord>(res);
}

export async function reviseQuotationApi(
  actorId: string,
  role: StakeholderRole,
  quotationId: string,
  payload: {
    freight_charges?: number;
    transport_charges?: number;
    handling_charges?: number;
    customs_charges?: number;
    other_charges?: number;
    total_cost?: number;
    transit_time_days?: number;
    service_details?: string;
    included_charges?: string[];
    excluded_charges?: string[];
    validity_until?: string;
    terms?: string;
    carrier_or_shipping_line?: string;
    vessel_or_flight_info?: string;
    airline_name?: string;
    flight_routing?: string;
    revision_note?: string;
  }
): Promise<QuotationRecord> {
  const res = await fetch(`/api/v1/ecosystem/quotations/${encodeURIComponent(quotationId)}/revise`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<QuotationRecord>(res);
}

export async function rejectQuotationApi(
  actorId: string,
  role: StakeholderRole,
  quotationId: string,
  reason = ''
): Promise<QuotationRecord> {
  const res = await fetch(`/api/v1/ecosystem/quotations/${encodeURIComponent(quotationId)}/reject`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify({ reason }),
  });
  return parseJson<QuotationRecord>(res);
}

export async function acceptQuotationApi(
  actorId: string,
  role: StakeholderRole,
  quotationId: string
): Promise<EcosystemShipmentRecord> {
  const res = await fetch(`/api/v1/ecosystem/quotations/${encodeURIComponent(quotationId)}/accept`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
  });
  return parseJson<EcosystemShipmentRecord>(res);
}

export async function updateMilestoneApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  stage: ShipmentMilestoneStage,
  notes: string
): Promise<EcosystemShipmentRecord> {
  const res = await fetch(`/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/milestones`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify({ stage, notes }),
  });
  return parseJson<EcosystemShipmentRecord>(res);
}

export async function fetchDocumentEligibilityApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string
): Promise<MilestoneDocumentEligibility[]> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/documents/eligibility`,
    { headers: buildHeaders(actorId, role) }
  );
  return parseJson<MilestoneDocumentEligibility[]>(res);
}

function buildRawAuthHeaders(
  actorId: string,
  role: StakeholderRole
): Record<string, string> {
  const token = getSessionAuthToken();
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    'X-Dev-Actor': actorId,
    'X-Dev-Role': toBackendRole(role),
  };
}

export async function uploadEcosystemDocumentApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    document_type: EcosystemDocumentType;
    file_name: string;
    mime_type: string;
    file_size_bytes: number;
    summary: string;
    shared_categories?: ProviderCategory[];
  }
): Promise<EcosystemDocumentRecord> {
  const res = await fetch(`/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/documents`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<EcosystemDocumentRecord>(res);
}

export async function uploadEcosystemDocumentBinaryApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  file: File,
  documentType?: EcosystemDocumentType | 'auto',
  summary: string = '',
  sharedCategories?: ProviderCategory[]
): Promise<EcosystemDocumentRecord> {
  const formData = new FormData();
  formData.append('file', file);
  if (documentType && documentType !== 'auto') {
    formData.append('document_type', documentType);
  }
  formData.append('summary', summary);
  if (sharedCategories && sharedCategories.length > 0) {
    formData.append('shared_categories_json', JSON.stringify(sharedCategories));
  }
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/documents/upload`,
    {
      method: 'POST',
      headers: buildRawAuthHeaders(actorId, role),
      body: formData,
    }
  );
  return parseJson<EcosystemDocumentRecord>(res);
}

export async function updateEcosystemDocumentApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string,
  payload: {
    document_type?: EcosystemDocumentType;
    summary?: string;
    extracted_fields?: Record<string, unknown>;
    shared_categories?: ProviderCategory[];
  }
): Promise<EcosystemDocumentRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}`,
    {
      method: 'PATCH',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemDocumentRecord>(res);
}

export async function deleteEcosystemDocumentApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string
): Promise<{ deleted: string; document_id: string }> {
  const res = await fetch(
    `/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}`,
    {
      method: 'DELETE',
      headers: buildRawAuthHeaders(actorId, role),
    }
  );
  return parseJson<{ deleted: string; document_id: string }>(res);
}

export async function fetchDocumentPresignedUrlApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string,
  inline: boolean = false
): Promise<{ document_id: string; url: string; expires_in_seconds: number; storage_backend: string }> {
  const res = await fetch(
    `/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}/presigned-url?inline=${inline ? 'true' : 'false'}`,
    {
      headers: buildRawAuthHeaders(actorId, role),
    }
  );
  return parseJson<{ document_id: string; url: string; expires_in_seconds: number; storage_backend: string }>(res);
}

export async function recordCustomsLeoApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    leo_reference_number: string;
    leo_date: string;
    leo_proof_document_id: string;
    shipping_bill_number?: string;
    examination_required?: boolean;
    examination_notes?: string;
    notes?: string;
  }
): Promise<EcosystemCustomsClearanceRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/customs/leo`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemCustomsClearanceRecord>(res);
}

export async function analyzeEcosystemDocumentApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string
): Promise<EcosystemDocumentRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}/analyze`,
    {
      method: 'POST',
      headers: buildRawAuthHeaders(actorId, role),
    }
  );
  return parseJson<EcosystemDocumentRecord>(res);
}

export async function fetchDocumentDownloadBlobApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string,
  inline = false
): Promise<{ blob: Blob; filename: string; mimeType: string }> {
  const res = await fetch(
    `/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}/download?inline=${inline ? 'true' : 'false'}`,
    { headers: buildRawAuthHeaders(actorId, role) }
  );
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const body = (await res.json()) as { message?: string; detail?: string };
      msg = body.message || body.detail || msg;
    } catch {
      // ignore fallback
    }
    throw new Error(msg);
  }
  const disp = res.headers.get('content-disposition') || '';
  const match = disp.match(/filename="([^"]+)"/i);
  const blob = await res.blob();
  return {
    blob,
    filename: match ? match[1] : `document-${documentId}`,
    mimeType: res.headers.get('content-type') || blob.type || 'application/octet-stream',
  };
}

export async function reviewEcosystemDocumentApi(
  actorId: string,
  role: StakeholderRole,
  documentId: string,
  status: 'UNDER_REVIEW' | 'APPROVED' | 'REJECTED',
  reviewNote: string
): Promise<EcosystemDocumentRecord> {
  const res = await fetch(`/api/v1/ecosystem/documents/${encodeURIComponent(documentId)}/review`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify({ status, review_note: reviewNote }),
  });
  return parseJson<EcosystemDocumentRecord>(res);
}

export async function recordWarehouseOperationApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    shipment_id: string;
    operation_type: 'cargo_receiving' | 'storage_update' | 'cargo_release';
    bay_location: string;
    packages_received: number;
    temperature_c?: number | null;
    humidity_pct?: number | null;
    storage_status: 'awaiting_cargo' | 'received' | 'in_storage' | 'released';
    remarks: string;
  }
): Promise<WarehouseOperationRecord> {
  const res = await fetch('/api/v1/ecosystem/warehouse/operations', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<WarehouseOperationRecord>(res);
}

export async function postCommunicationApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    message_type: 'chat' | 'document_query' | 'task_assignment' | 'task_acknowledgement';
    body: string;
    document_id?: string;
    target_provider_category?: ProviderCategory;
    task_title?: string;
  }
): Promise<ShipmentCommunicationMessage> {
  const res = await fetch(`/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/communications`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<ShipmentCommunicationMessage>(res);
}

export async function acknowledgeCommunicationApi(
  actorId: string,
  role: StakeholderRole,
  messageId: string
): Promise<ShipmentCommunicationMessage> {
  const res = await fetch(
    `/api/v1/ecosystem/communications/${encodeURIComponent(messageId)}/acknowledge`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
    }
  );
  return parseJson<ShipmentCommunicationMessage>(res);
}

export async function markEcosystemNotificationReadApi(
  actorId: string,
  role: StakeholderRole,
  notificationId: string
): Promise<EcosystemNotificationRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/notifications/${encodeURIComponent(notificationId)}/read`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
    }
  );
  return parseJson<EcosystemNotificationRecord>(res);
}

export async function createAirBookingApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    shipment_id: string;
    airline_provider_id: string;
    flight_number: string;
    departure_airport: string;
    arrival_airport: string;
    scheduled_departure: string;
    scheduled_arrival: string;
    booking_reference?: string;
    awb_number?: string;
    mawb_number?: string;
    hawb_number?: string;
    space_status?: 'requested' | 'confirmed' | 'waitlisted' | 'cancelled';
    remarks?: string;
  }
): Promise<AirBookingRecord> {
  const res = await fetch('/api/v1/ecosystem/air-bookings', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<AirBookingRecord>(res);
}

export async function updateAirBookingApi(
  actorId: string,
  role: StakeholderRole,
  airBookingId: string,
  payload: {
    space_status?: 'requested' | 'confirmed' | 'waitlisted' | 'cancelled';
    booking_status?:
      | 'requested'
      | 'confirmed'
      | 'departed'
      | 'in_transit'
      | 'arrived'
      | 'delayed'
      | 'cancelled';
    flight_number?: string;
    scheduled_departure?: string;
    scheduled_arrival?: string;
    actual_departure?: string;
    actual_arrival?: string;
    awb_number?: string;
    mawb_number?: string;
    hawb_number?: string;
    delay_reason?: string;
    remarks?: string;
  }
): Promise<AirBookingRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/air-bookings/${encodeURIComponent(airBookingId)}`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<AirBookingRecord>(res);
}

export async function recordGroundHandlingApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    shipment_id: string;
    operation_type:
      | 'cargo_acceptance'
      | 'security_screening'
      | 'carriage_acceptance'
      | 'cargo_loading'
      | 'destination_receiving'
      | 'cargo_release';
    terminal_location: string;
    packages_accepted: number;
    security_screening_status: 'pending' | 'cleared' | 'hold';
    screening_method: string;
    uld_number?: string;
    remarks: string;
  }
): Promise<GroundHandlingOperationRecord> {
  const res = await fetch('/api/v1/ecosystem/ground-handling', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<GroundHandlingOperationRecord>(res);
}

export async function fetchCarrierSchedulesApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string
): Promise<CarrierScheduleQueryResponse> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/carrier-schedules`,
    { headers: buildHeaders(actorId, role) }
  );
  return parseJson<CarrierScheduleQueryResponse>(res);
}

export async function recordAvailabilityCheckApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    mode: ShipmentTransportMode;
    carrier_name: string;
    carrier_code?: string;
    vessel_or_flight_name?: string;
    voyage_or_flight_number?: string;
    origin_port: string;
    destination_port: string;
    estimated_departure?: string;
    estimated_arrival?: string;
    space_or_container_availability?: string;
    booking_availability?: string;
    estimated_freight_charges?: number;
    currency?: string;
    source?: 'external_api' | 'manual_entry';
    source_label?: string;
    notes?: string;
  }
): Promise<CarrierAvailabilityCheckRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/availability`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<CarrierAvailabilityCheckRecord>(res);
}

export async function saveCarrierBookingApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    mode: ShipmentTransportMode;
    carrier_name: string;
    carrier_code?: string;
    booking_reference: string;
    vessel_or_flight_name?: string;
    voyage_or_flight_number?: string;
    origin_port: string;
    destination_port: string;
    scheduled_departure: string;
    scheduled_arrival: string;
    container_or_space_details?: string;
    booking_status?: 'requested' | 'confirmed' | 'cancelled';
    source?: 'external_api' | 'manual_entry';
    notes?: string;
  }
): Promise<CarrierBookingRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/carrier-booking`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<CarrierBookingRecord>(res);
}

export async function submitVehicleDetailsApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    vehicle_number: string;
    vehicle_type: string;
    vehicle_capacity: string;
    driver_name: string;
    driver_contact: string;
    transport_company_name?: string;
    pickup_location: string;
    delivery_destination: string;
    expected_departure_time?: string;
    expected_arrival_time?: string;
    tracking_reference_id?: string;
    gps_available?: boolean;
    gps_provider?: string;
    notes?: string;
  }
): Promise<VehicleDetailsRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/vehicle`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<VehicleDetailsRecord>(res);
}

export async function confirmVehicleDetailsApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    confirmed: boolean;
    share_with_exporter?: boolean;
    notes?: string;
  }
): Promise<VehicleDetailsRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/vehicle/confirm`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<VehicleDetailsRecord>(res);
}

export async function recordVehicleTrackingApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    status: VehicleTrackingStatus;
    location: string;
    note?: string;
    estimated_arrival?: string;
    latitude?: number;
    longitude?: number;
    source?: 'gps_api' | 'manual_update';
  }
): Promise<VehicleTrackingEventRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/vehicle/tracking`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<VehicleTrackingEventRecord>(res);
}

export async function fetchVehicleTrackingApi(
  actorId: string,
  role: StakeholderRole,
  vehicleNumber: string
): Promise<VehicleTrackingViewResponse> {
  const res = await fetch(
    `/api/v1/ecosystem/vehicles/${encodeURIComponent(vehicleNumber)}/tracking`,
    { headers: buildHeaders(actorId, role) }
  );
  return parseJson<VehicleTrackingViewResponse>(res);
}

export async function fetchMyProviderProfileApi(
  actorId: string,
  role: StakeholderRole
): Promise<ProviderAccount> {
  const res = await fetch('/api/v1/ecosystem/providers/me', {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<ProviderAccount>(res);
}

export async function submitProviderVerificationApi(
  actorId: string,
  role: StakeholderRole,
  payload: {
    registration_number: string;
    tax_id?: string;
    verification_notes?: string;
    document_references?: string[];
  }
): Promise<ProviderAccount> {
  const res = await fetch('/api/v1/ecosystem/providers/me/verification', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<ProviderAccount>(res);
}

export async function adminListProvidersApi(
  actorId: string,
  role: StakeholderRole,
  statusFilter?: string
): Promise<ProviderAccount[]> {
  const qs = statusFilter ? `?status_filter=${encodeURIComponent(statusFilter)}` : '';
  const res = await fetch(`/api/v1/admin/providers${qs}`, {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<ProviderAccount[]>(res);
}

export async function adminVerifyProviderApi(
  actorId: string,
  role: StakeholderRole,
  providerId: string,
  payload: { decision: 'verified' | 'rejected'; notes?: string }
): Promise<ProviderAccount> {
  const res = await fetch(`/api/v1/admin/providers/${encodeURIComponent(providerId)}/verify`, {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<ProviderAccount>(res);
}

export async function saveCustomsClearanceApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    declaration_ref?: string;
    hs_code?: string;
    commercial_value?: string;
    status:
      | 'Documents Pending'
      | 'Under Verification'
      | 'Declaration Prepared'
      | 'Submitted'
      | 'Examination Required'
      | 'Clearance Approved'
      | 'Clearance Rejected';
    pending_requirement?: string;
    clearance_date?: string;
    notes?: string;
  }
): Promise<EcosystemCustomsClearanceRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/customs-clearance`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemCustomsClearanceRecord>(res);
}

export async function saveContainerAllocationApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    booking_ref: string;
    container_number: string;
    container_type?: string;
    capacity?: string;
    allocation_status: 'Pending' | 'Allocated';
    gate_in_status: 'Not Arrived' | 'Gate-In Scheduled' | 'Gate-In Confirmed';
    allocation_date?: string;
    gate_in_deadline?: string;
    remarks?: string;
  }
): Promise<EcosystemContainerAllocationRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/containers`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemContainerAllocationRecord>(res);
}

export async function createShipmentTaskApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  payload: {
    title: string;
    description?: string;
    assigned_role?: string;
    assigned_to_name?: string;
    priority?: 'Low' | 'Medium' | 'High' | 'Urgent';
    due_date?: string;
  }
): Promise<EcosystemShipmentTaskRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/tasks`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemShipmentTaskRecord>(res);
}

export async function updateShipmentTaskApi(
  actorId: string,
  role: StakeholderRole,
  taskId: string,
  payload: {
    title?: string;
    description?: string;
    assigned_role?: string;
    assigned_to_name?: string;
    priority?: 'Low' | 'Medium' | 'High' | 'Urgent';
    due_date?: string;
    status?: 'Pending' | 'In Progress' | 'Blocked' | 'Completed';
  }
): Promise<EcosystemShipmentTaskRecord> {
  const res = await fetch(`/api/v1/ecosystem/tasks/${encodeURIComponent(taskId)}`, {
    method: 'PATCH',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<EcosystemShipmentTaskRecord>(res);
}

export async function fetchIntegrationStatusApi(): Promise<IntegrationStatusResponse> {
  const res = await fetch('/api/v1/integrations/status');
  return parseJson<IntegrationStatusResponse>(res);
}

export async function fetchDocumentTemplatesApi(
  actorId: string,
  role: StakeholderRole
): Promise<DocumentTemplateSummary[]> {
  const res = await fetch('/api/v1/ecosystem/document-templates', {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<DocumentTemplateSummary[]>(res);
}

export async function fetchTemplatePrefillApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  templateId: DocumentTemplateId
): Promise<DocumentTemplatePrefillResponse> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/document-templates/${encodeURIComponent(templateId)}/prefill`,
    {
      headers: buildHeaders(actorId, role),
    }
  );
  return parseJson<DocumentTemplatePrefillResponse>(res);
}

export async function previewGeneratedDocumentPdfApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  templateId: DocumentTemplateId,
  payload: {
    fields: Record<string, string>;
    line_items: TemplateLineItem[];
  }
): Promise<Blob> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/document-templates/${encodeURIComponent(templateId)}/preview-pdf`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Preview failed (${res.status})`);
  }
  return res.blob();
}

export async function generateDocumentFromTemplateApi(
  actorId: string,
  role: StakeholderRole,
  shipmentId: string,
  templateId: DocumentTemplateId,
  payload: {
    fields: Record<string, string>;
    line_items: TemplateLineItem[];
    shared_categories?: ProviderCategory[];
    file_name?: string;
    summary?: string;
  }
): Promise<EcosystemDocumentRecord> {
  const res = await fetch(
    `/api/v1/ecosystem/shipments/${encodeURIComponent(shipmentId)}/document-templates/${encodeURIComponent(templateId)}/generate`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    }
  );
  return parseJson<EcosystemDocumentRecord>(res);
}
