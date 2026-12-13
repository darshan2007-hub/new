import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Download,
  Eye,
  FileCheck2,
  FilePlus2,
  Lock,
  MessageSquare,
  Plane,
  Send,
  ShieldAlert,
  Ship,
  Sparkles,
  Star,
  Truck,
  Unlock,
  Upload,
  Users,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import {
  N8nExecutionRecord,
  triggerShipmentAutomation,
} from '../../services/automationApi';
import { DocumentGeneratorModal } from '../documents/DocumentGeneratorModal';
import { SimplifiedDocumentCenter } from '../documents/SimplifiedDocumentCenter';
import {
  acknowledgeCommunicationApi,
  confirmVehicleDetailsApi,
  createServiceRequestApi,
  ECOSYSTEM_DOC_LABELS,
  fetchCarrierSchedulesApi,
  fetchDocumentDownloadBlobApi,
  fetchDocumentEligibilityApi,
  fetchDocumentTemplatesApi,
  fetchEcosystemProviders,
  MILESTONE_STAGE_LABELS,
  postCommunicationApi,
  recordAvailabilityCheckApi,
  reviewEcosystemDocumentApi,
  saveCarrierBookingApi,
  updateMilestoneApi,
  uploadEcosystemDocumentBinaryApi,
} from '../../services/ecosystemApi';
import {
  AIR_MILESTONE_STAGES,
  CarrierScheduleQueryResponse,
  EcosystemDocumentType,
  EcosystemShipmentRecord,
  MilestoneDocumentEligibility,
  ProviderCategory,
  ProviderMatchResult,
  SHIPMENT_MILESTONE_STAGES,
  ShipmentMilestoneStage,
} from '../../types';

const SEA_PROVIDER_CATEGORIES: ProviderCategory[] = [
  'freight_forwarder',
  'shipping_line',
  'warehouse',
  'customs_broker',
  'transporter',
];

const AIR_PROVIDER_CATEGORIES: ProviderCategory[] = [
  'freight_forwarder',
  'airline',
  'ground_handler',
  'customs_broker',
  'transporter',
  'destination_agent',
  'importer',
];

const PROVIDER_CATEGORY_LABELS: Record<ProviderCategory, string> = {
  freight_forwarder: 'Primary Freight Forwarder',
  customs_broker: 'Customs Broker',
  transporter: 'Transporter',
  shipping_line: 'Shipping Line',
  warehouse: 'Warehouse Provider',
  airline: 'Airline Carrier',
  ground_handler: 'Air Terminal / GHA',
  destination_agent: 'Destination Agent',
  importer: 'Importer / Consignee',
};

interface Props {
  shipmentRef: string;
}

export const ShipmentEcosystemPanel: React.FC<Props> = ({ shipmentRef }) => {
  const { user, ecosystemOverview, refreshEcosystem, addToast } = useApp();
  const [activeTab, setActiveTab] = useState<'logistics_dispatch' | 'milestones' | 'documents' | 'communication'>('logistics_dispatch');
  const [eligibility, setEligibility] = useState<MilestoneDocumentEligibility[]>([]);
  const [selectedStage, setSelectedStage] = useState<ShipmentMilestoneStage>('BOOKING_CONFIRMED');
  const [milestoneNotes, setMilestoneNotes] = useState('');
  const [n8nBusy, setN8nBusy] = useState(false);
  const [n8nResult, setN8nResult] = useState<N8nExecutionRecord | null>(null);

  const [recommendedForwarders, setRecommendedForwarders] = useState<ProviderMatchResult[]>([]);
  const [unmatchedForwarders, setUnmatchedForwarders] = useState<
    import('../../types').ProviderExclusionDiagnostic[]
  >([]);
  const [recommendedTransporters, setRecommendedTransporters] = useState<ProviderMatchResult[]>([]);
  const [scheduleQuery, setScheduleQuery] = useState<CarrierScheduleQueryResponse | null>(null);

  // Carrier availability check state
  const [chkCarrier, setChkCarrier] = useState('');
  const [chkVesselFlight, setChkVesselFlight] = useState('');
  const [chkVoyageFlightNo, setChkVoyageFlightNo] = useState('');
  const [chkEtd, setChkEtd] = useState('');
  const [chkEta, setChkEta] = useState('');
  const [chkSpace, setChkSpace] = useState('Available — Subject to carrier confirmation');
  const [chkEstCost, setChkEstCost] = useState('');

  // Carrier booking confirmation state
  const [bkCarrier, setBkCarrier] = useState('');
  const [bkRef, setBkRef] = useState('');
  const [bkVesselFlight, setBkVesselFlight] = useState('');
  const [bkVoyageFlightNo, setBkVoyageFlightNo] = useState('');
  const [bkDeparture, setBkDeparture] = useState('');
  const [bkArrival, setBkArrival] = useState('');
  const [bkSpaceDetails, setBkSpaceDetails] = useState('');

  const [uploadDocType, setUploadDocType] = useState<EcosystemDocumentType>('commercial_invoice');
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadSummary, setUploadSummary] = useState('');
  const [rejectReasons, setRejectReasons] = useState<Record<string, string>>({});
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [previewMime, setPreviewMime] = useState<string>('');
  const [generatorOpen, setGeneratorOpen] = useState(false);
  const [hasPermittedTemplates, setHasPermittedTemplates] = useState(false);

  useEffect(() => {
    let active = true;
    fetchDocumentTemplatesApi(user.id, user.role)
      .then((list) => {
        if (active) setHasPermittedTemplates(list.length > 0);
      })
      .catch(() => {
        if (active) setHasPermittedTemplates(false);
      });
    return () => {
      active = false;
    };
  }, [user.id, user.role]);
  const [previewFileName, setPreviewFileName] = useState<string>('');

  const [msgType, setMsgType] = useState<'chat' | 'document_query' | 'task_assignment'>('chat');
  const [msgBody, setMsgBody] = useState('');
  const [msgTargetCat, setMsgTargetCat] = useState<ProviderCategory>('freight_forwarder');
  const [busy, setBusy] = useState(false);

  const ecoShipment: EcosystemShipmentRecord | undefined = useMemo(() => {
    const list = ecosystemOverview?.shipments ?? [];
    return list.find((s) => s.shipment_id === shipmentRef) || list[0];
  }, [ecosystemOverview, shipmentRef]);

  const effectiveId = ecoShipment?.shipment_id || shipmentRef;

  const docs = useMemo(
    () => (ecosystemOverview?.documents ?? []).filter((d) => d.shipment_id === effectiveId),
    [ecosystemOverview, effectiveId]
  );

  const messages = useMemo(
    () => (ecosystemOverview?.messages ?? []).filter((m) => m.shipment_id === effectiveId),
    [ecosystemOverview, effectiveId]
  );

  const loadEligibility = useCallback(async () => {
    if (!ecoShipment) return;
    try {
      const items = await fetchDocumentEligibilityApi(user.id, user.role, ecoShipment.shipment_id);
      setEligibility(items);
    } catch {
      setEligibility([]);
    }
  }, [ecoShipment, user.id, user.role]);

  useEffect(() => {
    void loadEligibility();
  }, [loadEligibility]);

  useEffect(() => {
    if (!ecoShipment) return;
    fetchEcosystemProviders({
      category: 'freight_forwarder',
      transport_mode: ecoShipment.transport_mode,
      cargo_type: ecoShipment.cargo_type,
      origin: ecoShipment.origin_port,
      destination: ecoShipment.destination_port,
    })
      .then((res) => {
        setRecommendedForwarders(res.providers);
        setUnmatchedForwarders(res.unmatched_registered_providers ?? []);
      })
      .catch(() => {});

    fetchEcosystemProviders({
      category: 'transporter',
      cargo_type: ecoShipment.cargo_type,
      origin: ecoShipment.origin,
      weight_kg: ecoShipment.gross_weight_kg,
    })
      .then((res) => setRecommendedTransporters(res.providers))
      .catch(() => {});

    fetchCarrierSchedulesApi(user.id, user.role, ecoShipment.shipment_id)
      .then((res) => setScheduleQuery(res))
      .catch(() => {});
  }, [ecoShipment, user.id, user.role]);

  if (!ecoShipment) {
    return null;
  }

  const shipmentVehicle = (ecosystemOverview?.vehicles ?? []).find(
    (v) => v.shipment_id === ecoShipment.shipment_id
  );
  const shipmentBookings = (ecosystemOverview?.carrier_bookings ?? []).filter(
    (cb) => cb.shipment_id === ecoShipment.shipment_id
  );
  const shipmentChecks = (ecosystemOverview?.availability_checks ?? []).filter(
    (chk) => chk.shipment_id === ecoShipment.shipment_id
  );
  const shipmentRequests = (ecosystemOverview?.service_requests ?? []).filter(
    (sr) => sr.shipment_id === ecoShipment.shipment_id
  );

  const isAirFreight = ecoShipment.transport_mode === 'AIR_FREIGHT';
  const modeStages: readonly ShipmentMilestoneStage[] = isAirFreight
    ? AIR_MILESTONE_STAGES
    : SHIPMENT_MILESTONE_STAGES;
  const currentStageIdx = modeStages.indexOf(ecoShipment.current_milestone);
  const modeProviderCats = isAirFreight ? AIR_PROVIDER_CATEGORIES : SEA_PROVIDER_CATEGORIES;
  const airBookings = (ecosystemOverview?.air_bookings ?? []).filter(
    (b) => b.shipment_id === ecoShipment.shipment_id
  );
  const groundOps = (ecosystemOverview?.ground_handling_operations ?? []).filter(
    (g) => g.shipment_id === ecoShipment.shipment_id
  );
  const docOptions: EcosystemDocumentType[] =
    eligibility.length > 0
      ? eligibility.map((e) => e.document_type)
      : (Object.keys(ECOSYSTEM_DOC_LABELS) as EcosystemDocumentType[]);

  const handleAdvanceMilestone = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await updateMilestoneApi(user.id, user.role, ecoShipment.shipment_id, selectedStage, milestoneNotes);
      await refreshEcosystem();
      await loadEligibility();
      setMilestoneNotes('');
      addToast({
        title: `Milestone updated to ${selectedStage}`,
        variant: 'success',
      });
    } catch (err) {
      addToast({
        title: 'Milestone update denied',
        description: err instanceof Error ? err.message : 'Your role is not authorized for this stage.',
        variant: 'error',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) {
      addToast({
        title: 'File required',
        description: 'Select an actual file (PDF, DOCX, XLSX, PNG, JPG, or TXT) to upload.',
        variant: 'error',
      });
      return;
    }
    setBusy(true);
    try {
      await uploadEcosystemDocumentBinaryApi(
        user.id,
        user.role,
        ecoShipment.shipment_id,
        uploadFile,
        uploadDocType,
        uploadSummary.trim() || `${ECOSYSTEM_DOC_LABELS[uploadDocType]} uploaded`
      );
      await refreshEcosystem();
      setUploadFile(null);
      setUploadSummary('');
      addToast({
        title: `${ECOSYSTEM_DOC_LABELS[uploadDocType]} uploaded`,
        description: `${uploadFile.name} stored cleanly.`,
        variant: 'success',
      });
    } catch (err) {
      addToast({
        title: 'Document upload blocked',
        description: err instanceof Error ? err.message : 'Check file format or milestone eligibility.',
        variant: 'error',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadBinaryDoc = async (docId: string, fallbackName: string, inline = false) => {
    try {
      const { blob, filename, mimeType } = await fetchDocumentDownloadBlobApi(
        user.id,
        user.role,
        docId,
        inline
      );
      const url = URL.createObjectURL(blob);
      if (inline) {
        if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
        setPreviewBlobUrl(url);
        setPreviewMime(mimeType);
        setPreviewFileName(filename || fallbackName);
      } else {
        const link = document.createElement('a');
        link.href = url;
        link.download = filename || fallbackName;
        link.click();
        URL.revokeObjectURL(url);
      }
    } catch (err) {
      addToast({
        title: inline ? 'Preview unavailable' : 'Download failed',
        description: err instanceof Error ? err.message : 'Unable to fetch stored file.',
        variant: 'error',
      });
    }
  };

  const handleReviewDoc = async (docId: string, status: 'APPROVED' | 'REJECTED') => {
    const reason = rejectReasons[docId]?.trim() || '';
    if (status === 'REJECTED' && !reason) {
      addToast({
        title: 'Rejection reason required',
        description: 'Enter a clear correction note before rejecting this document.',
        variant: 'error',
      });
      return;
    }
    setBusy(true);
    try {
      await reviewEcosystemDocumentApi(
        user.id,
        user.role,
        docId,
        status,
        status === 'APPROVED' ? 'Verified in workspace' : reason
      );
      await refreshEcosystem();
      addToast({
        title: `Document marked ${status}`,
        description:
          status === 'REJECTED'
            ? 'Document owner notified of rejection reason.'
            : 'Approval saved.',
        variant: status === 'REJECTED' ? 'warning' : 'success',
      });
    } catch (err) {
      addToast({
        title: 'Review update failed',
        description: err instanceof Error ? err.message : 'Permission check failed.',
        variant: 'error',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!msgBody.trim()) return;
    setBusy(true);
    try {
      await postCommunicationApi(user.id, user.role, ecoShipment.shipment_id, {
        message_type: msgType,
        body: msgBody.trim(),
        target_provider_category: msgTargetCat,
        task_title: msgType === 'task_assignment' ? 'Assigned Workspace Action' : undefined,
      });
      await refreshEcosystem();
      setMsgBody('');
      addToast({ title: 'Message posted to shipment workspace', variant: 'success' });
    } catch (err) {
      addToast({
        title: 'Failed to post message',
        description: err instanceof Error ? err.message : 'Try again.',
        variant: 'error',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleAcknowledge = async (messageId: string) => {
    setBusy(true);
    try {
      await acknowledgeCommunicationApi(user.id, user.role, messageId);
      await refreshEcosystem();
      addToast({ title: 'Task / query acknowledged', variant: 'success' });
    } catch (err) {
      addToast({
        title: 'Acknowledgement failed',
        description: err instanceof Error ? err.message : 'Error',
        variant: 'error',
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded-sm border border-[#DDD8D0] bg-white p-5 space-y-5">
      <div className="flex flex-col gap-3 border-b border-[#EEEAE2] pb-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#77736D]">
              Multi-Provider Collaboration · {ecoShipment.shipment_id}
            </p>
            <span
              className={`rounded-sm px-2 py-0.5 text-[10px] font-semibold uppercase ${
                isAirFreight
                  ? 'bg-[#EDF3FC] text-[#1D4ED8]'
                  : 'bg-[#F0EDE7] text-[#4F4B45]'
              }`}
            >
              {ecoShipment.transport_mode}
            </span>
          </div>
          <h2 className="mt-1 font-serif text-xl font-semibold text-[#1A1A1A]">
            {isAirFreight
              ? 'Air Stakeholders, Flight Tracking & 24 Air Milestones'
              : 'Assigned Providers, 19 Milestones & Document Connectivity'}
          </h2>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={n8nBusy}
            onClick={async () => {
              setN8nBusy(true);
              try {
                const res = await triggerShipmentAutomation(
                  {
                    shipmentId: ecoShipment.shipment_id,
                    userId: user.id,
                    action: 'shipment_update',
                    module: 'shipments',
                    category: 'shipment_update',
                    event_summary: `Workspace update for ${ecoShipment.shipment_id} (${ecoShipment.current_milestone})`,
                    channels: ['in_app', 'gmail'],
                    customer_name: user.name,
                    customer_email: user.email,
                    metadata: {
                      transport_mode: ecoShipment.transport_mode,
                      origin: ecoShipment.origin_port || ecoShipment.origin,
                      destination: ecoShipment.destination_port || ecoShipment.destination,
                    },
                  },
                  user.id,
                  user.role
                );
                setN8nResult(res);
                if (res.status === 'completed' || res.status === 'dispatched') {
                  addToast({
                    title: 'n8n Shipment Automation Completed',
                    description: `Execution ${res.execution_id} processed by n8n Cloud.`,
                    variant: 'success',
                  });
                } else if (res.error_report) {
                  addToast({
                    title: `n8n Automation (${res.error_report.category})`,
                    description: res.error_report.summary,
                    variant: 'error',
                  });
                }
              } catch (err) {
                addToast({
                  title: 'n8n Automation Request Failed',
                  description: err instanceof Error ? err.message : 'Unable to reach backend automation API.',
                  variant: 'error',
                });
              } finally {
                setN8nBusy(false);
              }
            }}
            className="inline-flex items-center gap-1.5 rounded-sm border border-[#D94E28] bg-[#FDF0ED] px-3 py-1.5 text-xs font-medium text-[#A53518] hover:bg-[#F9DFD8] disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {n8nBusy ? 'Triggering n8n...' : 'Trigger n8n Workflow'}
          </button>
          {(
            [
              {
                id: 'logistics_dispatch',
                label: 'Recommendations & Dispatch',
              },
              {
                id: 'milestones',
                label: isAirFreight ? '24 Air Milestones & Flights' : '19 Milestones & Providers',
              },
              {
                id: 'documents',
                label: isAirFreight ? 'Air Docs (AWB/MAWB/HAWB)' : '14 Doc Types & Eligibility',
              },
              { id: 'communication', label: `Shipment Chat (${messages.length})` },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`rounded-sm border px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === t.id
                  ? 'border-[#1A1A1A] bg-[#1A1A1A] text-white'
                  : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#4F4B45]'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {/* n8n Automation Status / Categorized Error Banner */}
      {n8nResult && (
        <div
          className={`rounded-sm border p-3.5 text-xs ${
            n8nResult.status === 'completed' || n8nResult.status === 'dispatched'
              ? 'border-[#B7DFC7] bg-[#F2FBF6] text-[#1F5D3D]'
              : 'border-[#EBBAB0] bg-[#FDF0ED] text-[#B42318]'
          }`}
        >
          {n8nResult.status === 'completed' || n8nResult.status === 'dispatched' ? (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>
                <strong>n8n Shipment Automation Completed</strong> · Execution{' '}
                <span className="font-mono">{n8nResult.execution_id}</span>
                {n8nResult.n8n_response ? ` · Response: ${JSON.stringify(n8nResult.n8n_response)}` : ''}
              </span>
              <button
                type="button"
                onClick={() => setN8nResult(null)}
                className="underline text-[11px]"
              >
                Dismiss
              </button>
            </div>
          ) : (
            <div className="space-y-1">
              <div className="flex items-center justify-between gap-2">
                <strong>
                  Automation Error [{n8nResult.error_report?.category ?? n8nResult.status}]
                </strong>
                <button
                  type="button"
                  onClick={() => setN8nResult(null)}
                  className="underline text-[11px]"
                >
                  Dismiss
                </button>
              </div>
              <p>{n8nResult.error_report?.summary ?? 'Shipment automation failed.'}</p>
              {n8nResult.error_report?.suggested_fix && (
                <p className="text-[11px]">Suggested fix: {n8nResult.error_report.suggested_fix}</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* Assigned Providers Strip */}
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
        {modeProviderCats.map((cat) => {
          const slot = ecoShipment.assigned_providers?.[cat];
          return (
            <div key={cat} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3 text-xs">
              <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                {PROVIDER_CATEGORY_LABELS[cat]}
              </p>
              {slot ? (
                <p className="mt-1 font-medium text-[#1A1A1A]">{slot.company_name}</p>
              ) : (
                <div className="mt-1 flex items-center justify-between">
                  <span className="text-[#77736D]">Unassigned</span>
                  {user.role === 'exporter' && (
                    <Link to="/providers" className="text-[11px] font-medium text-[#D94E28] hover:underline">
                      Assign →
                    </Link>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Air Flight Booking & Provenance Strip */}
      {isAirFreight && (airBookings.length > 0 || groundOps.length > 0) && (
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {airBookings.map((ab) => (
            <div key={ab.air_booking_id} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs space-y-1.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-semibold text-[#1A1A1A]">
                  <Plane className="h-3.5 w-3.5 text-[#D94E28]" />
                  {ab.airline_name} · Flight {ab.flight_number}
                </span>
                <span className="rounded-sm border border-[#F2CFC4] bg-[#F9EAE3] px-2 py-0.5 text-[10px] font-medium text-[#9A3316]">
                  {ab.tracking_provenance === 'manual_milestone'
                    ? 'Manual Carrier Update (Live API Not Integrated)'
                    : ab.tracking_provenance}
                </span>
              </div>
              <p className="text-[#4F4B45]">
                {ab.departure_airport} → {ab.arrival_airport} · STD: {ab.scheduled_departure} · STA: {ab.scheduled_arrival}
              </p>
              <p className="text-[#77736D]">
                Booking Ref: <strong>{ab.booking_reference}</strong>
                {ab.mawb_number ? ` · MAWB: ${ab.mawb_number}` : ''}
                {ab.hawb_number ? ` · HAWB: ${ab.hawb_number}` : ''}
                {ab.delay_reason ? ` · Delay: ${ab.delay_reason}` : ''}
              </p>
            </div>
          ))}
          {groundOps.slice(0, 2).map((gh) => (
            <div key={gh.handling_id} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#1A1A1A]">
                  Terminal Handling: {gh.operation_type.replace(/_/g, ' ')}
                </span>
                <span className="rounded-sm bg-[#EBF5EF] px-2 py-0.5 text-[10px] font-medium text-[#28734D]">
                  Security: {gh.security_screening_status.toUpperCase()}
                </span>
              </div>
              <p className="text-[#4F4B45]">
                {gh.terminal_location} · {gh.packages_accepted} pcs{gh.uld_number ? ` · ULD ${gh.uld_number}` : ''}
              </p>
              <p className="text-[#77736D]">{gh.remarks}</p>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'logistics_dispatch' && (
        <div className="space-y-6">
          {/* Workflow Status Ribbon (Distinct Non-Simulated States) */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs">
            <div>
              <p className="text-[10px] uppercase tracking-wider text-[#77736D]">Quotation Status</p>
              <p className="mt-1 font-semibold uppercase text-[#1A1A1A]">
                {ecoShipment.quotation_status || 'pending'}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase tracking-wider text-[#77736D]">Carrier Booking</p>
              <p className="mt-1 font-semibold uppercase text-[#1A1A1A]">
                {ecoShipment.carrier_booking_status || 'pending'}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase tracking-wider text-[#77736D]">Transport Assignment</p>
              <p className="mt-1 font-semibold uppercase text-[#1A1A1A]">
                {ecoShipment.transport_assignment_status || 'pending'}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase tracking-wider text-[#77736D]">Vehicle Tracking</p>
              {shipmentVehicle ? (
                <Link
                  to={`/tracking/vehicle/${encodeURIComponent(shipmentVehicle.vehicle_number)}`}
                  className="mt-1 inline-flex items-center gap-1 font-mono font-semibold text-[#D94E28] hover:underline"
                >
                  <Truck className="h-3.5 w-3.5" />
                  {shipmentVehicle.vehicle_number}
                </Link>
              ) : (
                <p className="mt-1 text-[#77736D]">Pending confirmation</p>
              )}
            </div>
          </div>

          {/* Exporter: Recommended Freight Forwarders matching exact Sea/Air mode */}
          {user.role === 'exporter' && !ecoShipment.assigned_providers?.freight_forwarder && (
            <div className="rounded-sm border border-[#DDD8D0] p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                    Recommended {isAirFreight ? 'Air Cargo' : 'Sea Freight'} Forwarders
                  </h3>
                  <p className="text-xs text-[#77736D]">
                    Matched strictly against registered {ecoShipment.transport_mode} capability, {ecoShipment.origin_port} → {ecoShipment.destination_port} corridor, and {ecoShipment.cargo_type}.
                  </p>
                </div>
                <Link
                  to={`/directory?shipmentId=${encodeURIComponent(ecoShipment.shipment_id)}&category=freight_forwarder`}
                  className="text-xs font-medium text-[#D94E28] hover:underline"
                >
                  Open Full Directory →
                </Link>
              </div>
              {recommendedForwarders.length === 0 ? (
                <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-4 text-xs text-[#77736D] space-y-2.5">
                  <p className="font-medium text-[#1A1A1A]">
                    No registered Freight Forwarders matched {ecoShipment.transport_mode} · {ecoShipment.cargo_type} ({ecoShipment.origin_port} → {ecoShipment.destination_port}).
                  </p>
                  {unmatchedForwarders.length > 0 ? (
                    <div className="space-y-2">
                      <p className="text-[11px] text-[#57534E]">
                        Registered Freight Forwarders in the database were excluded for the following reasons:
                      </p>
                      <div className="space-y-1.5">
                        {unmatchedForwarders.map((u) => (
                          <div
                            key={u.provider_id}
                            className="rounded-sm border border-[#E5E1D9] bg-white px-3 py-2 text-[11px]"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-[#1A1A1A]">{u.company_name}</span>
                              {!u.profile_complete && (
                                <span className="rounded-sm bg-[#FDF4ED] px-1.5 py-0.5 text-[10px] font-medium text-[#9A3412]">
                                  Incomplete Profile
                                </span>
                              )}
                            </div>
                            <p className="mt-1 text-[#57534E]">
                              {u.exclusion_reasons.join(' · ')}
                            </p>
                            {!u.profile_complete && (
                              <Link
                                to="/settings"
                                className="mt-1 inline-block font-medium text-[#D94E28] hover:underline"
                              >
                                Complete Provider Profile in Settings →
                              </Link>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <p>
                      No Freight Forwarders are registered yet. Forwarders who register and configure this mode &amp; cargo category will appear here automatically.
                    </p>
                  )}
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  {recommendedForwarders.map((item) => {
                    const p = item.provider;
                    const alreadyRequested = shipmentRequests.some((r) => r.provider_id === p.provider_id);
                    return (
                      <div key={p.provider_id} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="font-semibold text-[#1A1A1A]">{p.company_name}</p>
                            <p className="text-[11px] text-[#77736D]">{p.location}, {p.country}</p>
                          </div>
                          <div className="flex flex-col items-end gap-1">
                            {item.is_recommended && (
                              <span className="inline-flex items-center gap-0.5 rounded-sm bg-[#F9EAE3] px-1.5 py-0.5 text-[10px] font-semibold text-[#9A3316]">
                                <Sparkles className="h-2.5 w-2.5" /> {item.match_score}%
                              </span>
                            )}
                            {p.profile_complete === false && (
                              <span className="rounded-sm bg-[#FEF9EC] px-1.5 py-0.5 text-[10px] font-medium text-[#92400E]">
                                Incomplete Profile
                              </span>
                            )}
                          </div>
                        </div>
                        {item.match_reasons.length > 0 && (
                          <p className="text-[11px] text-[#57534E] leading-snug">
                            {item.match_reasons.slice(0, 2).join(' ')}
                          </p>
                        )}
                        <p className="text-[11px] text-[#4F4B45]">
                          {p.rating !== null ? (
                            <span className="inline-flex items-center gap-1 font-medium text-[#1A1A1A]">
                              <Star className="h-3 w-3 fill-[#D94E28] text-[#D94E28]" />
                              {p.rating.toFixed(1)} ({p.review_count}) · {p.rating_source}
                            </span>
                          ) : (
                            'Not yet rated'
                          )}
                        </p>
                        {alreadyRequested ? (
                          <span className="inline-block rounded-sm bg-[#EBF5EF] px-2 py-1 text-[11px] font-medium text-[#28734D]">
                            Quotation Requested
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={async () => {
                              setBusy(true);
                              try {
                                await createServiceRequestApi(user.id, user.role, {
                                  shipment_id: ecoShipment.shipment_id,
                                  service_category: 'freight_quotation',
                                  provider_id: p.provider_id,
                                  required_service_date: ecoShipment.required_service_date,
                                  additional_instructions: `Quotation request for ${ecoShipment.cargo_name} (${ecoShipment.gross_weight_kg} kg).`,
                                });
                                await refreshEcosystem();
                                addToast({ title: `Quotation requested from ${p.company_name}`, variant: 'success' });
                              } catch (err) {
                                addToast({
                                  title: 'Request failed',
                                  description: err instanceof Error ? err.message : 'Unable to send RFQ.',
                                  variant: 'error',
                                });
                              } finally {
                                setBusy(false);
                              }
                            }}
                            className="w-full rounded-sm bg-[#D94E28] px-3 py-1.5 text-[11px] font-medium text-white hover:bg-[#BC3E22] disabled:opacity-50"
                          >
                            Request Quotation
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* Forwarder Logistics Availability Check & Carrier Booking Confirmation */}
          {(user.role === 'freight_forwarder' || user.role === 'shipping_liner' || user.role === 'airline' || shipmentChecks.length > 0 || shipmentBookings.length > 0) && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div className="rounded-sm border border-[#DDD8D0] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-serif text-base font-semibold text-[#1A1A1A] flex items-center gap-1.5">
                    {isAirFreight ? <Plane className="h-4 w-4 text-[#D94E28]" /> : <Ship className="h-4 w-4 text-[#D94E28]" />}
                    {isAirFreight ? 'Airline & Flight Availability Check' : 'Shipping Line & Vessel Availability Check'}
                  </h3>
                  <span className="rounded-sm bg-[#F0EDE7] px-2 py-0.5 text-[10px] font-medium text-[#4F4B45]">
                    {scheduleQuery?.live_integration_available ? 'Live Feed' : 'Manual Entry'}
                  </span>
                </div>
                {scheduleQuery && !scheduleQuery.live_integration_available && (
                  <p className="rounded-sm border border-[#EFE2CE] bg-[#FEF7EA] px-3 py-2 text-[11px] text-[#8F5B12]">
                    {scheduleQuery.integration_message}
                  </p>
                )}
                {shipmentChecks.length > 0 && (
                  <div className="space-y-2">
                    {shipmentChecks.map((chk) => (
                      <div key={chk.check_id} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-2.5 text-xs">
                        <div className="flex justify-between font-semibold text-[#1A1A1A]">
                          <span>{chk.carrier_name} {chk.voyage_or_flight_number ? `(${chk.voyage_or_flight_number})` : ''}</span>
                          <span className="text-[10px] font-normal text-[#B77924]">{chk.source_label}</span>
                        </div>
                        <p className="text-[11px] text-[#4F4B45] mt-0.5">
                          {chk.origin_port} → {chk.destination_port} · ETD: {chk.estimated_departure || 'TBD'} · ETA: {chk.estimated_arrival || 'TBD'}
                        </p>
                        <p className="text-[11px] text-[#77736D]">
                          Availability: {chk.space_or_container_availability}
                          {chk.estimated_freight_charges != null ? ` · Est. ${chk.currency} ${chk.estimated_freight_charges.toLocaleString()}` : ''} · Checked {chk.checked_at.slice(0, 16).replace('T', ' ')}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
                {(user.role === 'freight_forwarder' || user.role === 'shipping_liner' || user.role === 'airline') && (
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setBusy(true);
                      try {
                        await recordAvailabilityCheckApi(user.id, user.role, ecoShipment.shipment_id, {
                          mode: ecoShipment.transport_mode,
                          carrier_name: chkCarrier.trim(),
                          vessel_or_flight_name: chkVesselFlight.trim(),
                          voyage_or_flight_number: chkVoyageFlightNo.trim(),
                          origin_port: ecoShipment.origin_port,
                          destination_port: ecoShipment.destination_port,
                          estimated_departure: chkEtd,
                          estimated_arrival: chkEta,
                          space_or_container_availability: chkSpace,
                          estimated_freight_charges: Number(chkEstCost) || undefined,
                          source: 'manual_entry',
                          source_label: 'Manually entered (Unverified)',
                        });
                        await refreshEcosystem();
                        setChkCarrier('');
                        setChkVesselFlight('');
                        setChkVoyageFlightNo('');
                        setChkEstCost('');
                        addToast({ title: 'Availability check recorded (Manual Entry)', variant: 'success' });
                      } catch (err) {
                        addToast({ title: 'Check failed', description: err instanceof Error ? err.message : 'Error', variant: 'error' });
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="space-y-2 border-t border-[#EEEAE2] pt-3"
                  >
                    <p className="text-[11px] font-semibold text-[#1A1A1A]">Log Carrier Availability Check</p>
                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="text"
                        required
                        value={chkCarrier}
                        onChange={(e) => setChkCarrier(e.target.value)}
                        placeholder={isAirFreight ? 'Airline (e.g. Emirates SkyCargo)' : 'Shipping Line (e.g. Maersk)'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        value={chkVoyageFlightNo}
                        onChange={(e) => setChkVoyageFlightNo(e.target.value)}
                        placeholder={isAirFreight ? 'Flight No. (EK-545)' : 'Voyage No. (V-402E)'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        value={chkVesselFlight}
                        onChange={(e) => setChkVesselFlight(e.target.value)}
                        placeholder={isAirFreight ? 'Aircraft / Routing' : 'Vessel Name'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="number"
                        value={chkEstCost}
                        onChange={(e) => setChkEstCost(e.target.value)}
                        placeholder="Est. Freight Charges (INR)"
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="date"
                        value={chkEtd}
                        onChange={(e) => setChkEtd(e.target.value)}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="date"
                        value={chkEta}
                        onChange={(e) => setChkEta(e.target.value)}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                    </div>
                    <input
                      type="text"
                      value={chkSpace}
                      onChange={(e) => setChkSpace(e.target.value)}
                      placeholder="Container / cargo space availability"
                      className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full rounded-sm bg-[#1A1A1A] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#333333] disabled:opacity-50"
                    >
                      Save Availability Check (Manual)
                    </button>
                  </form>
                )}
              </div>

              {/* Carrier Booking Confirmation */}
              <div className="rounded-sm border border-[#DDD8D0] p-4 space-y-3">
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Carrier Booking Confirmation
                </h3>
                {shipmentBookings.length > 0 && (
                  <div className="space-y-2">
                    {shipmentBookings.map((cb) => (
                      <div key={cb.booking_id} className="rounded-sm border border-[#B7DBC6] bg-[#EBF5EF] p-3 text-xs space-y-1">
                        <div className="flex justify-between font-semibold text-[#28734D]">
                          <span>{cb.carrier_name} · Ref {cb.booking_reference}</span>
                          <span className="uppercase">{cb.booking_status}</span>
                        </div>
                        <p className="text-[#1A1A1A]">
                          {cb.vessel_or_flight_name} {cb.voyage_or_flight_number ? `(${cb.voyage_or_flight_number})` : ''} · {cb.origin_port} → {cb.destination_port}
                        </p>
                        <p className="text-[11px] text-[#4F4B45]">
                          Dep: {cb.scheduled_departure} · Arr: {cb.scheduled_arrival} · {cb.source_label}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
                {(user.role === 'freight_forwarder' || user.role === 'shipping_liner' || user.role === 'airline') && (
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      setBusy(true);
                      try {
                        await saveCarrierBookingApi(user.id, user.role, ecoShipment.shipment_id, {
                          mode: ecoShipment.transport_mode,
                          carrier_name: bkCarrier.trim(),
                          booking_reference: bkRef.trim(),
                          vessel_or_flight_name: bkVesselFlight.trim(),
                          voyage_or_flight_number: bkVoyageFlightNo.trim(),
                          origin_port: ecoShipment.origin_port,
                          destination_port: ecoShipment.destination_port,
                          scheduled_departure: bkDeparture,
                          scheduled_arrival: bkArrival,
                          container_or_space_details: bkSpaceDetails,
                          booking_status: 'confirmed',
                          source: 'manual_entry',
                        });
                        await refreshEcosystem();
                        setBkRef('');
                        addToast({ title: 'Carrier booking confirmed', variant: 'success' });
                      } catch (err) {
                        addToast({ title: 'Booking failed', description: err instanceof Error ? err.message : 'Error', variant: 'error' });
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="space-y-2 border-t border-[#EEEAE2] pt-3"
                  >
                    <p className="text-[11px] font-semibold text-[#1A1A1A]">Confirm {isAirFreight ? 'Airline' : 'Shipping Line'} Booking</p>
                    <div className="grid grid-cols-2 gap-2">
                      <input
                        type="text"
                        required
                        value={bkCarrier}
                        onChange={(e) => setBkCarrier(e.target.value)}
                        placeholder={isAirFreight ? 'Airline Name' : 'Shipping Line'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        required
                        value={bkRef}
                        onChange={(e) => setBkRef(e.target.value)}
                        placeholder="Booking Reference *"
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        value={bkVesselFlight}
                        onChange={(e) => setBkVesselFlight(e.target.value)}
                        placeholder={isAirFreight ? 'Flight Route / Aircraft' : 'Vessel Name'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="text"
                        value={bkVoyageFlightNo}
                        onChange={(e) => setBkVoyageFlightNo(e.target.value)}
                        placeholder={isAirFreight ? 'Flight No.' : 'Voyage No.'}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="date"
                        required
                        value={bkDeparture}
                        onChange={(e) => setBkDeparture(e.target.value)}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                      <input
                        type="date"
                        required
                        value={bkArrival}
                        onChange={(e) => setBkArrival(e.target.value)}
                        className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                      />
                    </div>
                    <input
                      type="text"
                      value={bkSpaceDetails}
                      onChange={(e) => setBkSpaceDetails(e.target.value)}
                      placeholder="Container allocation / space allocation notes"
                      className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full rounded-sm bg-[#D94E28] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-50"
                    >
                      Confirm Carrier Booking
                    </button>
                  </form>
                )}
              </div>
            </div>
          )}

          {/* Forwarder Transporter Recommendation & Vehicle Confirmation */}
          {(user.role === 'freight_forwarder' || shipmentVehicle) && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              {user.role === 'freight_forwarder' && (
                <div className="rounded-sm border border-[#DDD8D0] p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                      Recommended Transporters ({ecoShipment.gross_weight_kg.toLocaleString()} kg)
                    </h3>
                    <Link
                      to={`/directory?shipmentId=${encodeURIComponent(ecoShipment.shipment_id)}&category=transporter`}
                      className="text-xs font-medium text-[#D94E28] hover:underline"
                    >
                      All Transporters →
                    </Link>
                  </div>
                  {recommendedTransporters.length === 0 ? (
                    <p className="rounded-sm bg-[#FAF8F5] p-3 text-xs text-[#77736D]">
                      No registered Transporters matching cargo capacity ({ecoShipment.gross_weight_kg} kg) yet.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {recommendedTransporters.map((item) => {
                        const p = item.provider;
                        const requested = shipmentRequests.some((r) => r.provider_id === p.provider_id);
                        return (
                          <div key={p.provider_id} className="flex items-center justify-between gap-3 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3 text-xs">
                            <div>
                              <p className="font-semibold text-[#1A1A1A]">{p.company_name}</p>
                              <p className="text-[11px] text-[#77736D]">
                                {p.available_vehicle_types?.join(', ') || 'Fleet'} · {p.max_vehicle_capacity_kg ? `${p.max_vehicle_capacity_kg.toLocaleString()} kg max` : 'Capacity N/A'} ·{' '}
                                {p.rating !== null ? `${p.rating.toFixed(1)}★ (${p.review_count})` : 'Not yet rated'}
                              </p>
                            </div>
                            {requested ? (
                              <span className="rounded-sm bg-[#EBF5EF] px-2 py-1 text-[11px] font-medium text-[#28734D]">
                                Requested
                              </span>
                            ) : (
                              <button
                                type="button"
                                disabled={busy}
                                onClick={async () => {
                                  setBusy(true);
                                  try {
                                    await createServiceRequestApi(user.id, user.role, {
                                      shipment_id: ecoShipment.shipment_id,
                                      service_category: 'cargo_transportation',
                                      provider_id: p.provider_id,
                                      required_service_date: ecoShipment.cargo_ready_date || ecoShipment.required_service_date,
                                      additional_instructions: `Transport from ${ecoShipment.origin} to ${ecoShipment.origin_port}. Weight ${ecoShipment.gross_weight_kg} kg.`,
                                    });
                                    await refreshEcosystem();
                                    addToast({ title: `Transport request sent to ${p.company_name}`, variant: 'success' });
                                  } catch (err) {
                                    addToast({ title: 'Request failed', description: err instanceof Error ? err.message : 'Error', variant: 'error' });
                                  } finally {
                                    setBusy(false);
                                  }
                                }}
                                className="shrink-0 rounded-sm bg-[#1A1A1A] px-2.5 py-1.5 text-[11px] font-medium text-white hover:bg-[#333333]"
                              >
                                Request Transport
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}

              {shipmentVehicle && (
                <div className="rounded-sm border border-[#DDD8D0] p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                      Assigned Vehicle & Confirmation
                    </h3>
                    <span className="rounded-sm bg-[#F9EAE3] px-2 py-0.5 text-[10px] font-semibold uppercase text-[#9A3316]">
                      {shipmentVehicle.confirmation_status.replace('_', ' ')}
                    </span>
                  </div>
                  <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <Link
                        to={`/tracking/vehicle/${encodeURIComponent(shipmentVehicle.vehicle_number)}`}
                        className="font-mono text-sm font-semibold text-[#D94E28] hover:underline"
                      >
                        {shipmentVehicle.vehicle_number} → Track Vehicle
                      </Link>
                      <span className="text-[11px] text-[#77736D]">{shipmentVehicle.vehicle_type} ({shipmentVehicle.vehicle_capacity})</span>
                    </div>
                    <p className="text-[#4F4B45]">
                      Carrier: {shipmentVehicle.transport_company_name} · Driver: {shipmentVehicle.driver_name} ({shipmentVehicle.driver_contact})
                    </p>
                    <p className="text-[#77736D]">
                      Route: {shipmentVehicle.pickup_location} → {shipmentVehicle.delivery_destination} · Status: {shipmentVehicle.current_status.replace(/_/g, ' ')}
                    </p>
                  </div>
                  {user.role === 'freight_forwarder' && shipmentVehicle.confirmation_status !== 'confirmed' && (
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await confirmVehicleDetailsApi(user.id, user.role, ecoShipment.shipment_id, {
                              confirmed: true,
                              share_with_exporter: true,
                              notes: 'Verified vehicle & driver credentials; shared with exporter.',
                            });
                            await refreshEcosystem();
                            addToast({ title: 'Vehicle confirmed & shared with Exporter', variant: 'success' });
                          } catch (err) {
                            addToast({ title: 'Confirmation failed', description: err instanceof Error ? err.message : 'Error', variant: 'error' });
                          } finally {
                            setBusy(false);
                          }
                        }}
                        className="flex-1 rounded-sm bg-[#28734D] px-3 py-2 text-xs font-medium text-white hover:bg-[#1E5631]"
                      >
                        Confirm & Share with Exporter
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={async () => {
                          setBusy(true);
                          try {
                            await confirmVehicleDetailsApi(user.id, user.role, ecoShipment.shipment_id, {
                              confirmed: false,
                              share_with_exporter: false,
                              notes: 'Please re-verify registration & driver contact.',
                            });
                            await refreshEcosystem();
                            addToast({ title: 'Returned vehicle details to Transporter', variant: 'info' });
                          } catch (err) {
                            addToast({ title: 'Action failed', description: err instanceof Error ? err.message : 'Error', variant: 'error' });
                          } finally {
                            setBusy(false);
                          }
                        }}
                        className="rounded-sm border border-[#EBBAB0] px-3 py-2 text-xs font-medium text-[#C44835] hover:bg-[#FDF0ED]"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === 'milestones' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="lg:col-span-8 space-y-2">
            <div className="flex flex-wrap gap-1.5">
              {modeStages.map((stage, idx) => {
                const done = idx < currentStageIdx;
                const active = idx === currentStageIdx;
                return (
                  <span
                    key={stage}
                    className={`rounded-sm border px-2 py-1 text-[11px] ${
                      active
                        ? 'border-[#D94E28] bg-[#F9EAE3] font-semibold text-[#9A3316]'
                        : done
                          ? 'border-[#B7DBC6] bg-[#EBF5EF] text-[#28734D]'
                          : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#77736D]'
                    }`}
                  >
                    {MILESTONE_STAGE_LABELS[stage]}
                  </span>
                );
              })}
            </div>

            <div className="mt-4 space-y-2">
              <p className="text-xs font-semibold text-[#1A1A1A]">Milestone Attribution History</p>
              {ecoShipment.milestone_history.map((m, idx) => (
                <div key={`${m.stage}-${idx}`} className="flex items-start justify-between border-b border-[#EEEAE2] py-2 text-xs">
                  <div>
                    <span className="font-semibold text-[#1A1A1A]">{m.stage}</span>
                    <span className="text-[#77736D]"> · {m.responsible_provider_name} ({m.responsible_role})</span>
                    {m.notes && <p className="text-[#4F4B45] mt-0.5">{m.notes}</p>}
                  </div>
                  <span className="text-[11px] text-[#77736D] shrink-0">
                    {m.updated_at.slice(0, 16).replace('T', ' ')}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <form onSubmit={handleAdvanceMilestone} className="lg:col-span-4 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-4 space-y-3 h-fit">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#1A1A1A]">
              <Users className="h-4 w-4 text-[#D94E28]" />
              Update Authorized Milestone
            </div>
            <select
              value={selectedStage}
              onChange={(e) => setSelectedStage(e.target.value as ShipmentMilestoneStage)}
              className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-2 text-xs"
            >
              {modeStages.map((st) => (
                <option key={st} value={st}>
                  {MILESTONE_STAGE_LABELS[st]}
                </option>
              ))}
            </select>
            <input
              type="text"
              value={milestoneNotes}
              onChange={(e) => setMilestoneNotes(e.target.value)}
              placeholder="Milestone update note..."
              className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-2 text-xs"
            />
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-sm bg-[#D94E28] px-3 py-2 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-50"
            >
              Update Shipment Milestone
            </button>
            <p className="text-[11px] text-[#77736D]">
              Enforces server-side RBAC: only the stakeholder responsible for each stage can transition it.
            </p>
          </form>
        </div>
      )}

      {activeTab === 'documents' && (
        <div className="space-y-5">
          <SimplifiedDocumentCenter
            shipments={[]}
            documents={docs}
            fixedShipmentId={effectiveId}
            onRefresh={refreshEcosystem}
          />

          <div className="rounded-sm border border-[#F2CFC4] bg-[#F9EAE3]/60 px-3.5 py-2.5 text-xs text-[#7A2A12] flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 shrink-0 text-[#D94E28]" />
            <span>
              Official government & carrier filings (Shipping Bill, LEO, Bill of Lading, MAWB/HAWB, Certificate of Origin) are issued by authorized authorities, airlines, or forwarders. LogiConnect securely stores, tracks status, and shares authorized uploads without falsely claiming official generation.
            </span>
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <div className="lg:col-span-7 space-y-2">
              <p className="text-xs font-semibold text-[#1A1A1A]">
                Private Role-Isolated Documents ({docs.length})
              </p>
              {docs.map((doc) => (
                <div key={doc.document_id} className="rounded-sm border border-[#DDD8D0] p-3 text-xs flex items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <FileCheck2 className="h-3.5 w-3.5 text-[#D94E28]" />
                      <span className="font-semibold text-[#1A1A1A]">{doc.file_name}</span>
                      <span className="rounded-sm bg-[#F0EDE7] px-1.5 py-0.5 text-[10px]">
                        v{doc.version}
                      </span>
                      <span className="rounded-sm bg-[#EDF3FC] px-1.5 py-0.5 text-[10px] font-medium text-[#1D4ED8]">
                        {doc.status}
                      </span>
                    </div>
                    <p className="mt-1 text-[#4F4B45]">{doc.summary}</p>
                    <p className="mt-0.5 text-[11px] text-[#77736D]">
                      Uploaded by {doc.uploaded_by_name} ({doc.uploaded_by_role}) ·{' '}
                      {Math.max(1, Math.round(doc.file_size_bytes / 1024))} KB
                    </p>
                    {doc.rejection_reason && (
                      <p className="mt-1 text-[11px] font-medium text-[#B42318]">
                        Rejection reason: {doc.rejection_reason}
                      </p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleDownloadBinaryDoc(doc.document_id, doc.file_name, false)}
                        className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2 py-0.5 text-[11px] text-[#1A1A1A] hover:bg-[#F0EDE7]"
                      >
                        <Download className="h-3 w-3" />
                        Download
                      </button>
                      {(doc.mime_type.includes('pdf') || doc.mime_type.startsWith('image/')) && (
                        <button
                          type="button"
                          onClick={() => void handleDownloadBinaryDoc(doc.document_id, doc.file_name, true)}
                          className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2 py-0.5 text-[11px] text-[#1A1A1A] hover:bg-[#F0EDE7]"
                        >
                          <Eye className="h-3 w-3" />
                          Preview
                        </button>
                      )}
                    </div>
                  </div>

                  {user.role !== 'transporter' && user.role !== 'warehouse' && doc.status !== 'SUPERSEDED' && (
                    <div className="flex flex-col items-end gap-1.5 shrink-0">
                      <input
                        type="text"
                        value={rejectReasons[doc.document_id] ?? ''}
                        onChange={(e) =>
                          setRejectReasons((prev) => ({
                            ...prev,
                            [doc.document_id]: e.target.value,
                          }))
                        }
                        placeholder="Rejection note (if rejecting)"
                        className="w-40 rounded-sm border border-[#DDD8D0] px-2 py-1 text-[11px]"
                      />
                      <div className="flex gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleReviewDoc(doc.document_id, 'APPROVED')}
                          className="rounded-sm border border-[#28734D] px-2 py-1 text-[11px] text-[#28734D] hover:bg-[#EBF5EF]"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleReviewDoc(doc.document_id, 'REJECTED')}
                          className="rounded-sm border border-[#C44835] px-2 py-1 text-[11px] text-[#C44835] hover:bg-[#FDF0ED]"
                        >
                          Reject
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
              {previewBlobUrl && (
                <div className="rounded-sm border border-[#1A1A1A] bg-white p-3 space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-[#1A1A1A]">Preview: {previewFileName}</span>
                    <button
                      type="button"
                      onClick={() => {
                        URL.revokeObjectURL(previewBlobUrl);
                        setPreviewBlobUrl(null);
                      }}
                      className="text-[#D94E28] hover:underline"
                    >
                      Close Preview
                    </button>
                  </div>
                  {previewMime.includes('pdf') ? (
                    <iframe src={previewBlobUrl} title={previewFileName} className="h-80 w-full border border-[#DDD8D0]" />
                  ) : (
                    <img src={previewBlobUrl} alt={previewFileName} className="max-h-80 mx-auto object-contain" />
                  )}
                </div>
              )}
            </div>

            <div className="lg:col-span-5 space-y-4">
              <form onSubmit={handleUploadDoc} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-4 space-y-3">
                <p className="text-xs font-semibold text-[#1A1A1A] flex items-center gap-1.5">
                  <Upload className="h-3.5 w-3.5 text-[#D94E28]" />
                  Upload Milestone-Eligible Document
                </p>
                <select
                  value={uploadDocType}
                  onChange={(e) => setUploadDocType(e.target.value as EcosystemDocumentType)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-2 text-xs"
                >
                  {docOptions.map((dt) => (
                    <option key={dt} value={dt}>
                      {ECOSYSTEM_DOC_LABELS[dt]}
                    </option>
                  ))}
                </select>
                <div className="space-y-1">
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.doc,.docx,.xlsx,.txt"
                    onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                    className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1.5 text-xs"
                  />
                  {uploadFile && (
                    <p className="text-[11px] text-[#28734D]">
                      Selected: {uploadFile.name} ({Math.max(1, Math.round(uploadFile.size / 1024))} KB)
                    </p>
                  )}
                </div>
                <input
                  type="text"
                  value={uploadSummary}
                  onChange={(e) => setUploadSummary(e.target.value)}
                  placeholder="Summary or reference number"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-2 text-xs"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="w-full rounded-sm bg-[#D94E28] px-3 py-2 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-50"
                >
                  Upload Version
                </button>
                {hasPermittedTemplates && (
                  <button
                    type="button"
                    onClick={() => setGeneratorOpen(true)}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-sm border border-[#1A1A1A] bg-white px-3 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
                  >
                    <FilePlus2 className="h-3.5 w-3.5 text-[#D94E28]" />
                    Generate from Official Template
                  </button>
                )}
              </form>

              <div className="max-h-56 overflow-y-auto rounded-sm border border-[#DDD8D0] p-3 space-y-1.5">
                <p className="text-xs font-semibold text-[#1A1A1A]">Milestone Document Eligibility</p>
                {eligibility.map((item) => (
                  <div key={item.document_type} className="flex items-center justify-between text-[11px] py-1 border-b border-[#EEEAE2] last:border-none">
                    <span className="flex items-center gap-1.5">
                      {item.eligible ? (
                        <Unlock className="h-3 w-3 text-[#28734D]" />
                      ) : (
                        <Lock className="h-3 w-3 text-[#77736D]" />
                      )}
                      {item.label}
                    </span>
                    <span className={item.eligible ? 'text-[#28734D] font-medium' : 'text-[#77736D]'}>
                      {item.eligible ? 'Unlocked' : item.required_stage}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'communication' && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="lg:col-span-7 space-y-2.5 max-h-80 overflow-y-auto pr-1">
            {messages.length === 0 ? (
              <p className="text-xs text-[#77736D] py-6 text-center">
                No shipment communication messages yet.
              </p>
            ) : (
              messages.map((m) => (
                <div key={m.message_id} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#1A1A1A]">
                      {m.sender_name} ({m.sender_role})
                    </span>
                    <span className="rounded-sm bg-white border border-[#DDD8D0] px-1.5 py-0.5 text-[10px] capitalize">
                      {m.message_type.replace('_', ' ')}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[#4F4B45]">{m.body}</p>
                  <div className="mt-2 flex items-center justify-between">
                    <span className="text-[11px] text-[#77736D]">
                      {m.created_at.slice(0, 16).replace('T', ' ')}
                    </span>
                    {m.acknowledged ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#28734D]">
                        <CheckCircle2 className="h-3 w-3" /> Acknowledged
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleAcknowledge(m.message_id)}
                        className="rounded-sm border border-[#DDD8D0] bg-white px-2 py-0.5 text-[11px] hover:bg-[#F0EDE7]"
                      >
                        Acknowledge
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleSendMessage} className="lg:col-span-5 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-4 space-y-3 h-fit">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#1A1A1A]">
              <MessageSquare className="h-4 w-4 text-[#D94E28]" />
              Post Query or Task Assignment
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={msgType}
                onChange={(e) =>
                  setMsgType(e.target.value as 'chat' | 'document_query' | 'task_assignment')
                }
                className="rounded-sm border border-[#DDD8D0] bg-white px-2 py-1.5 text-xs"
              >
                <option value="chat">Shipment Chat</option>
                <option value="document_query">Document Query</option>
                <option value="task_assignment">Assign Task</option>
              </select>
              <select
                value={msgTargetCat}
                onChange={(e) => setMsgTargetCat(e.target.value as ProviderCategory)}
                className="rounded-sm border border-[#DDD8D0] bg-white px-2 py-1.5 text-xs"
              >
                <option value="freight_forwarder">To Forwarder</option>
                <option value="customs_broker">To Customs Broker</option>
                <option value="transporter">To Transporter</option>
                <option value="shipping_line">To Shipping Line</option>
                <option value="warehouse">To Warehouse</option>
              </select>
            </div>
            <textarea
              rows={3}
              required
              value={msgBody}
              onChange={(e) => setMsgBody(e.target.value)}
              placeholder="Write a shipment message, document query, or handoff instruction..."
              className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-2 text-xs"
            />
            <button
              type="submit"
              disabled={busy}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-sm bg-[#D94E28] px-3 py-2 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              Send Message
            </button>
          </form>
        </div>
      )}

      {generatorOpen && (
        <DocumentGeneratorModal
          open={generatorOpen}
          onClose={() => setGeneratorOpen(false)}
          defaultShipmentId={ecoShipment.shipment_id}
        />
      )}
    </section>
  );
};
