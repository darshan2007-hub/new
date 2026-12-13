import { StakeholderRole } from '../types';
import { getSessionAuthToken } from './ecosystemApi';

function toBackendRole(role: StakeholderRole): string {
  switch (role) {
    case 'customs':
      return 'customs_broker';
    case 'shipping_liner':
      return 'shipping_line';
    default:
      return role;
  }
}

export interface AutomationConfigStatus {
  enabled: boolean;
  voice_ready: boolean;
  document_ready: boolean;
  shipment_ready: boolean;
  error_ready: boolean;
  secret_configured: boolean;
  timeout_ms: number;
}

export interface ParsedVoiceCommand {
  action:
    | 'check_status'
    | 'notify_customer'
    | 'track_shipment'
    | 'check_documents'
    | 'check_blockers'
    | 'escalate_delay'
    | 'clarify';
  shipment_id?: string | null;
  customer_name?: string | null;
  customer_email?: string | null;
  customer_phone?: string | null;
  delivery_query?: string | null;
  notify_customer?: boolean;
  needs_clarification?: boolean;
  clarification_question?: string | null;
  requires_human_approval?: boolean;
  confidence?: number;
}

export interface N8nErrorReport {
  error_id: string;
  category: string;
  severity: 'warning' | 'error' | 'critical';
  shipment_id?: string | null;
  document_id?: string | null;
  workflow_type: string;
  summary: string;
  detail: string;
  recoverable: boolean;
  suggested_fix: string;
  failed_channel?: string | null;
  occurred_at: string;
}

export interface VoiceCommandResponse {
  execution_id: string;
  status:
    | 'pending_approval'
    | 'needs_clarification'
    | 'queued'
    | 'dispatched'
    | 'completed'
    | 'failed'
    | 'blocked_validation'
    | 'recovered';
  parsed: ParsedVoiceCommand;
  shipment_snapshot?: {
    shipment_id: string;
    planning_status?: string;
    cargo_type?: string;
    recommended_mode?: string;
    readiness_status?: string | null;
    active_blockers?: number;
    origin_port?: string | null;
    destination_port?: string | null;
  } | null;
  n8n_dispatched: boolean;
  n8n_response?: Record<string, unknown> | null;
  error_report?: N8nErrorReport | null;
  message: string;
  warnings: string[];
}

export interface N8nExecutionRecord {
  execution_id: string;
  workflow_type: string;
  shipment_id?: string | null;
  status: VoiceCommandResponse['status'];
  requires_human_approval: boolean;
  attempt_count: number;
  max_attempts: number;
  n8n_response?: Record<string, unknown> | null;
  error_report?: N8nErrorReport | null;
  updated_at: string;
}

function buildHeaders(actorId: string, role: StakeholderRole): Record<string, string> {
  const token = getSessionAuthToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    'X-Dev-Actor': actorId,
    'X-Dev-Role': toBackendRole(role),
  };
}

export async function getAutomationConfig(
  actorId: string,
  role: StakeholderRole
): Promise<AutomationConfigStatus | null> {
  try {
    const res = await fetch('/api/v1/automation/config', {
      headers: buildHeaders(actorId, role),
    });
    if (!res.ok) return null;
    return (await res.json()) as AutomationConfigStatus;
  } catch {
    return null;
  }
}

export async function sendVoiceCommand(
  payload: {
    transcript: string;
    shipment_id?: string;
    confirmed?: boolean;
    execution_id?: string;
    customer_email?: string;
    customer_phone?: string;
    channels?: Array<'in_app' | 'gmail' | 'whatsapp'>;
  },
  actorId: string,
  role: StakeholderRole
): Promise<VoiceCommandResponse> {
  const res = await fetch('/api/v1/automation/voice', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as { message?: string; detail?: string };
    throw new Error(body.message || body.detail || `Voice automation error (${res.status}).`);
  }
  return (await res.json()) as VoiceCommandResponse;
}

export async function triggerDocumentAutomation(
  documentId: string,
  notifyChannels: Array<'in_app' | 'gmail' | 'whatsapp'>,
  actorId: string,
  role: StakeholderRole
): Promise<void> {
  try {
    await fetch(`/api/v1/automation/documents/${encodeURIComponent(documentId)}/process`, {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify({ notify_channels: notifyChannels }),
    });
  } catch {
    // Non-fatal background automation hook
  }
}

export async function recoverOrApproveExecution(
  executionId: string,
  decision: {
    approved: boolean;
    note?: string;
    customer_email?: string;
    customer_phone?: string;
  },
  actorId: string,
  role: StakeholderRole
): Promise<N8nExecutionRecord> {
  const res = await fetch(
    `/api/v1/automation/executions/${encodeURIComponent(executionId)}/recover`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(decision),
    }
  );
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as { message?: string; detail?: string };
    throw new Error(body.message || body.detail || `Recovery error (${res.status}).`);
  }
  return (await res.json()) as N8nExecutionRecord;
}

export async function triggerShipmentAutomation(
  payload: {
    shipmentId?: string;
    userId?: string;
    eventId?: string;
    action?: string;
    module?: string;
    category?: string;
    timestamp?: string;
    event_summary?: string;
    channels?: Array<'in_app' | 'gmail' | 'whatsapp'>;
    customer_name?: string;
    customer_email?: string;
    metadata?: Record<string, unknown>;
  },
  actorId: string,
  role: StakeholderRole
): Promise<N8nExecutionRecord> {
  const res = await fetch('/api/v1/automation/shipments/trigger', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as { message?: string; detail?: string };
    throw new Error(body.message || body.detail || `Shipment automation error (${res.status}).`);
  }
  return (await res.json()) as N8nExecutionRecord;
}

export async function reportAutomationError(
  payload: {
    shipmentId?: string;
    userId?: string;
    module?: string;
    category?: string;
    action?: string;
    summary: string;
    detail?: string;
    suggested_fix?: string;
    recipient_email?: string;
  },
  actorId: string,
  role: StakeholderRole
): Promise<N8nErrorReport | null> {
  try {
    const res = await fetch('/api/v1/automation/errors/report', {
      method: 'POST',
      headers: buildHeaders(actorId, role),
      body: JSON.stringify(payload),
    });
    if (!res.ok) return null;
    return (await res.json()) as N8nErrorReport;
  } catch {
    return null;
  }
}
