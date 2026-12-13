import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import {
  analyzeBackendBlockers,
  checkBackendHealth,
  ensureBackendShipmentSeeded,
  generateBackendPlan,
  runBackendCoordinationCycle,
  uploadAndProcessBackendDocument,
} from '../services/backendApi';
import { triggerDocumentAutomation } from '../services/automationApi';
import {
  createEcosystemShipmentApi,
  createShipmentTaskApi,
  fetchEcosystemOverview,
  fromBackendRole,
  getSessionAuthToken,
  loginUserApi,
  registerUserApi,
  respondServiceRequestApi,
  reviewEcosystemDocumentApi,
  saveCarrierBookingApi,
  saveContainerAllocationApi,
  saveCustomsClearanceApi,
  setSessionAuthToken,
  updateMilestoneApi,
  updateProfileApi,
  updateShipmentTaskApi,
  uploadEcosystemDocumentBinaryApi,
} from '../services/ecosystemApi';
import {
  ActivityEvent,
  AIPlan,
  BillOfLadingRecord,
  BillOfLadingStatus,
  BlockerAlert,
  BookingRequest,
  ChecklistItem,
  ClearanceRecord,
  ClearanceStatus,
  ContainerAllocation,
  ContainerSizeType,
  DocumentItem,
  DocumentStatus,
  EcosystemOverviewResponse,
  EcosystemShipmentRecord,
  FreightQuotation,
  InvitationStatus,
  LogisticsTask,
  SailingStatus,
  Shipment,
  ShipmentMilestoneStage,
  ShipmentStakeholder,
  ShipmentStatus,
  ShipmentTransportMode,
  StakeholderRole,
  TaskStatus,
  ToastMessage,
  TransportAssignment,
  TransportStage,
  UserProfile,
  VesselSailing,
} from '../types';
import {
  AI_PLANS,
  createBlankProfile,
  INITIAL_ACTIVITIES,
  INITIAL_ALERTS,
  INITIAL_CHECKLISTS,
  INITIAL_DOCUMENTS,
  INITIAL_SHIPMENTS,
  INITIAL_STAKEHOLDERS,
  INITIAL_TASKS,
} from '../data/mockData';
import {
  INITIAL_BL_RECORDS,
  INITIAL_BOOKINGS,
  INITIAL_CLEARANCES,
  INITIAL_CONTAINERS,
  INITIAL_QUOTATIONS,
  INITIAL_TRANSPORT_ASSIGNMENTS,
  INITIAL_VESSELS,
} from '../data/roleOperationsData';

interface AppContextValue {
  isAuthenticated: boolean;
  user: UserProfile;
  login: (email: string, password: string, remember?: boolean) => Promise<StakeholderRole>;
  register: (payload: {
    name: string;
    email: string;
    password: string;
    company: string;
    title: string;
    phone: string;
    location: string;
    country?: string;
    role: StakeholderRole;
    services_offered?: string[];
    supported_modes?: ShipmentTransportMode[];
    trade_lanes?: string[];
    supported_cargo_types?: string[];
    available_vehicle_types?: string[];
    max_vehicle_capacity_kg?: number;
    is_available?: boolean;
    availability_note?: string;
  }) => Promise<StakeholderRole>;
  logout: () => void;
  switchRole: (role: StakeholderRole) => void;
  updateProfile: (updates: Partial<UserProfile>, skipRemote?: boolean) => Promise<void>;

  shipments: Shipment[];
  createShipment: (
    data: Omit<Shipment, 'id' | 'status' | 'lastUpdated' | 'createdAt'>
  ) => Shipment;
  createEcosystemShipment: (
    data: Omit<Shipment, 'id' | 'status' | 'lastUpdated' | 'createdAt'>
  ) => Promise<EcosystemShipmentRecord>;
  updateShipmentStatus: (shipmentId: string, status: ShipmentStatus) => void;

  stakeholders: ShipmentStakeholder[];
  inviteStakeholder: (payload: {
    shipmentId: string;
    name: string;
    company: string;
    role: StakeholderRole;
    email: string;
    phone: string;
    responsibilities: string;
  }) => void;
  respondToInvitation: (stakeholderId: string, decision: InvitationStatus) => void;

  documents: DocumentItem[];
  checklists: ChecklistItem[];
  uploadDocument: (payload: {
    shipmentId: string;
    name: string;
    type: DocumentItem['type'];
    fileName: string;
    fileSize: string;
    file?: File;
  }) => Promise<DocumentItem | void> | DocumentItem;
  processDocument: (docId: string) => void;
  updateDocumentFields: (
    docId: string,
    fields: DocumentItem['extractedFields'],
    reviewerNotes?: string
  ) => void;
  updateDocumentStatus: (docId: string, status: DocumentStatus, notes?: string) => Promise<void> | void;

  tasks: LogisticsTask[];
  createTask: (
    payload: Omit<LogisticsTask, 'id' | 'createdAt' | 'shipmentRef'>
  ) => Promise<void> | void;
  updateTask: (taskId: string, updates: Partial<LogisticsTask>) => Promise<void> | void;
  updateTaskStatus: (taskId: string, status: TaskStatus) => Promise<void> | void;

  activities: ActivityEvent[];
  aiPlans: Record<string, AIPlan>;
  regeneratePlan: (shipmentId: string) => void;

  alerts: BlockerAlert[];
  toggleAlertResolved: (alertId: string) => void;

  toasts: ToastMessage[];
  addToast: (toast: Omit<ToastMessage, 'id'>) => void;
  dismissToast: (id: string) => void;

  sidebarCollapsed: boolean;
  setSidebarCollapsed: (val: boolean) => void;

  // Transporter state & actions
  transportAssignments: TransportAssignment[];
  respondToTransportAssignment: (
    assignmentId: string,
    decision: 'Accepted' | 'Rejected',
    reason?: string
  ) => void;
  updateTransportStage: (
    assignmentId: string,
    payload: {
      stage: TransportStage;
      timestamp: string;
      location: string;
      remarks: string;
      documentAttached?: string;
    }
  ) => void;
  updateVehicleDriver: (
    assignmentId: string,
    updates: {
      vehicleNumber: string;
      vehicleType: string;
      containerCapacity: string;
      driverName: string;
      driverPhone: string;
    }
  ) => void;

  // Forwarder Quotations
  quotations: FreightQuotation[];
  updateQuotation: (
    quotationId: string,
    updates: Partial<FreightQuotation>
  ) => void;

  // Customs Clearances
  clearances: ClearanceRecord[];
  updateClearanceStatus: (
    clearanceId: string,
    status: ClearanceStatus,
    notes?: string,
    pendingRequirement?: string
  ) => Promise<void> | void;
  saveShipmentClearance: (
    shipmentId: string,
    payload: {
      declarationRef?: string;
      hsCode?: string;
      commercialValue?: string;
      status: ClearanceStatus;
      pendingRequirement?: string;
      notes?: string;
    }
  ) => Promise<void>;

  // Shipping Line Operations
  bookings: BookingRequest[];
  respondToBooking: (
    bookingId: string,
    status: BookingRequest['status'],
    remarks?: string
  ) => Promise<void> | void;
  containers: ContainerAllocation[];
  saveContainerAllocation: (payload: {
    id?: string;
    shipmentId: string;
    bookingRef: string;
    containerNumber: string;
    containerType: ContainerSizeType;
    capacity: string;
    gateInStatus: ContainerAllocation['gateInStatus'];
    allocationDate: string;
    gateInDeadline: string;
    remarks: string;
  }) => Promise<void> | void;
  vessels: VesselSailing[];
  updateVesselStatus: (vesselId: string, status: SailingStatus) => void;
  billOfLadings: BillOfLadingRecord[];
  updateBillOfLadingStatus: (blId: string, status: BillOfLadingStatus) => void;

  backendStatus: { connected: boolean; backend?: string; version?: string };
  coordinationPhase: string | null;
  syncShipmentWithAgents: (shipmentId: string) => Promise<void>;
  ecosystemOverview: EcosystemOverviewResponse | null;
  refreshEcosystem: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

function nowStamp(): { date: string; time: string; full: string } {
  const now = new Date();
  const date = now.toISOString().slice(0, 10);
  const time = now.toTimeString().slice(0, 5);
  return { date, time, full: `${date} ${time}` };
}

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [user, setUser] = useState<UserProfile>(() => createBlankProfile('exporter'));
  const [shipments, setShipments] = useState<Shipment[]>(INITIAL_SHIPMENTS);
  const [stakeholders, setStakeholders] = useState<ShipmentStakeholder[]>(INITIAL_STAKEHOLDERS);
  const [documents, setDocuments] = useState<DocumentItem[]>(INITIAL_DOCUMENTS);
  const [checklists, setChecklists] = useState<ChecklistItem[]>(INITIAL_CHECKLISTS);
  const [tasks, setTasks] = useState<LogisticsTask[]>(INITIAL_TASKS);
  const [activities, setActivities] = useState<ActivityEvent[]>(INITIAL_ACTIVITIES);
  const [aiPlans, setAiPlans] = useState<Record<string, AIPlan>>(AI_PLANS);
  const [alerts, setAlerts] = useState<BlockerAlert[]>(INITIAL_ALERTS);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(false);
  const [transportAssignments, setTransportAssignments] = useState<TransportAssignment[]>(
    INITIAL_TRANSPORT_ASSIGNMENTS
  );
  const [quotations, setQuotations] = useState<FreightQuotation[]>(INITIAL_QUOTATIONS);
  const [clearances, setClearances] = useState<ClearanceRecord[]>(INITIAL_CLEARANCES);
  const [bookings, setBookings] = useState<BookingRequest[]>(INITIAL_BOOKINGS);
  const [containers, setContainers] = useState<ContainerAllocation[]>(INITIAL_CONTAINERS);
  const [vessels, setVessels] = useState<VesselSailing[]>(INITIAL_VESSELS);
  const [billOfLadings, setBillOfLadings] = useState<BillOfLadingRecord[]>(INITIAL_BL_RECORDS);
  const [backendStatus, setBackendStatus] = useState<{
    connected: boolean;
    backend?: string;
    version?: string;
  }>({ connected: false });
  const [coordinationPhase, setCoordinationPhase] = useState<string | null>(null);
  const [ecosystemOverview, setEcosystemOverview] = useState<EcosystemOverviewResponse | null>(null);

  const refreshEcosystem = useCallback(async () => {
    try {
      const overview = await fetchEcosystemOverview(user.id, user.role);
      setEcosystemOverview(overview);

      // Sync real backend ecosystem records into core workspace collections
      if (overview.shipments) {
        const mappedShipments: Shipment[] = overview.shipments.map((s) => ({
          id: s.shipment_id,
          reference: s.shipment_id,
          name: s.shipment_name,
          originCountry: s.origin.split(',').slice(-1)[0]?.trim() || 'India',
          originLocation: s.origin,
          originPort: s.origin_port,
          destinationCountry: s.destination.split(',').slice(-1)[0]?.trim() || '',
          destinationLocation: s.destination,
          destinationPort: s.destination_port,
          transportMode: s.transport_mode === 'AIR_FREIGHT' ? 'Air Freight' : 'Sea Freight',
          cargoCategory: s.cargo_type,
          cargoDescription: s.cargo_name,
          quantity: `${s.packages_count ?? 1} ${s.container_type}`,
          packagesCount: s.packages_count ?? undefined,
          weightKg: s.gross_weight_kg,
          chargeableWeightKg: s.chargeable_weight_kg ?? undefined,
          dimensionsCm: s.dimensions_cm ?? undefined,
          volumeCbm: Number(((s.gross_weight_kg || 1000) / 500).toFixed(1)),
          packagingType: s.container_type,
          hsCode: s.hs_code,
          incoterms: s.transport_mode === 'AIR_FREIGHT' ? 'CIF' : 'FOB',
          expectedDeparture: s.cargo_ready_date || s.required_service_date,
          expectedArrival: s.required_service_date,
          cargoReadyDate: s.cargo_ready_date ?? undefined,
          serviceModeDetail: s.service_mode_detail ?? undefined,
          containerQuantity: s.container_quantity ?? undefined,
          preferredVesselDate: s.preferred_vessel_date ?? undefined,
          preferredFlightDate: s.preferred_flight_date ?? undefined,
          assignedVehicleNumber: s.assigned_vehicle_number ?? undefined,
          shipperDetails: s.shipper_details ?? s.exporter_name,
          consigneeDetails: s.consignee_details ?? undefined,
          isDangerousGoods: s.is_dangerous_goods,
          dgUnNumber: s.dg_un_number ?? undefined,
          specialRequirements: s.special_handling ? [s.special_handling] : [],
          specialInstructions: s.additional_instructions || s.special_handling || '',
          forwarderCompany: s.assigned_providers?.freight_forwarder?.company_name,
          exporterCompany: s.exporter_name,
          status:
            s.current_milestone === 'SHIPMENT_CREATED' || s.current_milestone === 'AIR_SHIPMENT_CREATED'
              ? 'Planning'
              : s.current_milestone.includes('CUSTOMS')
                ? 'Customs Review'
                : s.current_milestone.includes('BOOKING')
                  ? 'Booking Confirmed'
                  : s.current_milestone.includes('DELIVERED') || s.current_milestone.includes('CLOSED')
                    ? 'Cleared'
                    : 'In Transit',
          preferredPorts: `${s.origin_port} -> ${s.destination_port}`,
          notes: s.special_handling ?? '',
          lastUpdated: s.updated_at.slice(0, 16).replace('T', ' '),
          createdAt: s.created_at.slice(0, 10),
        }));
        setShipments(mappedShipments);

        const mappedDocs: DocumentItem[] = (overview.documents ?? []).map((d) => ({
          id: d.document_id,
          shipmentId: d.shipment_id,
          shipmentRef: d.shipment_id,
          name: `${d.document_type.replace(/_/g, ' ')} — ${d.file_name}`,
          type: (d.document_type
            .split('_')
            .map((p) => p.charAt(0).toUpperCase() + p.slice(1))
            .join(' ') as DocumentItem['type']),
          fileName: d.file_name,
          fileSize: `${Math.max(1, Math.round(d.file_size_bytes / 1024))} KB`,
          uploadDate: d.uploaded_at.slice(0, 10),
          uploadedBy: d.uploaded_by_name,
          uploadedByRole: fromBackendRole(d.uploaded_by_role),
          processingStatus: d.status === 'REJECTED' ? 'Flagged' : 'Completed',
          validationStatus: d.status === 'REJECTED' ? 'Issues Found' : 'Passed',
          reviewStatus:
            d.status === 'APPROVED'
              ? 'Approved'
              : d.status === 'REJECTED'
                ? 'Rejected'
                : d.status === 'UNDER_REVIEW'
                  ? 'Needs Review'
                  : 'Uploaded',
          missingFields: [],
          errors: d.review_note && d.status === 'REJECTED' ? [d.review_note] : [],
          extractedFields: d.summary
            ? [
                {
                  key: 'summary',
                  label: 'Document Summary',
                  value: d.summary,
                  confidence: 95,
                  status: 'matched',
                },
              ]
            : [],
          reviewerNotes: d.review_note || undefined,
        }));
        setDocuments(mappedDocs);

        const mappedActivities: ActivityEvent[] = (overview.activity ?? []).map((act) => ({
          id: act.activity_id,
          shipmentId: act.shipment_id,
          shipmentRef: act.shipment_id,
          type: 'task_updated',
          title: act.action.replace(/_/g, ' '),
          description: act.description,
          date: act.created_at.slice(0, 10),
          time: act.created_at.slice(11, 16),
          actorName: act.actor_name,
          actorRole: fromBackendRole(act.actor_role),
          actorCompany: act.actor_name,
        }));
        setActivities(mappedActivities);

        const mappedQuotes: FreightQuotation[] = (overview.quotations ?? []).map((q) => {
          const shp = overview.shipments.find((s) => s.shipment_id === q.shipment_id);
          return {
            id: q.quotation_id,
            shipmentId: q.shipment_id,
            shipmentRef: q.shipment_id,
            exporterName: shp?.exporter_name ?? '',
            cargoType: shp?.cargo_type ?? 'General Cargo',
            origin: shp?.origin_port ?? '',
            destination: shp?.destination_port ?? '',
            weightKg: shp?.gross_weight_kg ?? 0,
            requiredDelivery: shp?.required_service_date ?? q.validity_until,
            estimatedCost: `${q.currency} ${q.total_cost.toLocaleString()}`,
            transitDays: q.transit_time_days,
            status: q.status === 'accepted' ? 'Sent' : 'Prepared',
            notes: q.service_details,
          };
        });
        setQuotations(mappedQuotes);

        const mappedClearances: ClearanceRecord[] = (overview.customs_clearances ?? []).map((c) => ({
          id: c.clearance_id,
          shipmentId: c.shipment_id,
          shipmentRef: c.shipment_id,
          exporter: c.exporter_name,
          cargo: c.cargo,
          hsCode: c.hs_code,
          commercialValue: c.commercial_value,
          destination: c.destination,
          declarationRef: c.declaration_ref,
          submissionDate: c.submission_date,
          status: c.status,
          pendingRequirement: c.pending_requirement,
          clearanceDate: c.clearance_date,
          notes: c.notes,
        }));
        setClearances(mappedClearances);

        const mappedContainers: ContainerAllocation[] = (overview.container_allocations ?? []).map((c) => ({
          id: c.container_id,
          shipmentId: c.shipment_id,
          shipmentRef: c.shipment_id,
          bookingRef: c.booking_ref,
          containerNumber: c.container_number,
          containerType: (c.container_type as ContainerSizeType) || '40FT High Cube',
          capacity: c.capacity,
          allocationStatus: c.allocation_status,
          gateInStatus: c.gate_in_status,
          allocationDate: c.allocation_date,
          gateInDeadline: c.gate_in_deadline,
          remarks: c.remarks,
        }));
        setContainers(mappedContainers);

        const mappedBookings: BookingRequest[] = [];
        for (const req of overview.service_requests ?? []) {
          if (req.service_category !== 'shipping_line_booking') continue;
          const shp = overview.shipments.find((s) => s.shipment_id === req.shipment_id);
          mappedBookings.push({
            id: req.request_id,
            bookingRef: `REQ-${req.request_id.slice(-6)}`,
            shipmentId: req.shipment_id,
            shipmentRef: req.shipment_id,
            exporter: shp?.exporter_name ?? '',
            forwarder: shp?.assigned_providers?.freight_forwarder?.company_name ?? 'Exporter Direct',
            cargoDescription: req.cargo_summary || shp?.cargo_name || '',
            weightKg: shp?.gross_weight_kg ?? 0,
            packages: shp ? `${shp.packages_count ?? 1} ${shp.container_type}` : '—',
            originPort: req.origin || shp?.origin_port || '—',
            destinationPort: req.destination || shp?.destination_port || '—',
            preferredSailingDate: req.required_service_date,
            containerType: (shp?.container_type as ContainerSizeType) || '20FT Standard',
            specialInstructions: req.additional_instructions || '',
            status:
              req.status === 'accepted'
                ? 'Confirmed'
                : req.status === 'rejected'
                  ? 'Rejected'
                  : req.status === 'info_requested'
                    ? 'Info Requested'
                    : 'Pending',
            remarks: req.provider_response_note || undefined,
          });
        }
        for (const cb of overview.carrier_bookings ?? []) {
          if (cb.mode !== 'SEA_FREIGHT') continue;
          const shp = overview.shipments.find((s) => s.shipment_id === cb.shipment_id);
          mappedBookings.push({
            id: cb.booking_id,
            bookingRef: cb.booking_reference,
            shipmentId: cb.shipment_id,
            shipmentRef: cb.shipment_id,
            exporter: shp?.exporter_name ?? '',
            forwarder: cb.confirmed_by_name,
            cargoDescription: shp?.cargo_name ?? '',
            weightKg: shp?.gross_weight_kg ?? 0,
            packages: cb.container_or_space_details || shp?.container_type || '—',
            originPort: cb.origin_port,
            destinationPort: cb.destination_port,
            preferredSailingDate: cb.scheduled_departure,
            containerType: (shp?.container_type as ContainerSizeType) || '20FT Standard',
            specialInstructions: cb.notes || '',
            status:
              cb.booking_status === 'confirmed'
                ? 'Confirmed'
                : cb.booking_status === 'cancelled'
                  ? 'Rejected'
                  : 'Pending',
            remarks: cb.notes || cb.source_label,
          });
        }
        setBookings(mappedBookings);

        const mappedVessels: VesselSailing[] = (overview.carrier_bookings ?? [])
          .filter((cb) => cb.mode === 'SEA_FREIGHT')
          .map((cb) => {
            const shp = overview.shipments.find((s) => s.shipment_id === cb.shipment_id);
            const ms = shp?.current_milestone ?? 'BOOKING_CONFIRMED';
            const status: SailingStatus =
              ms === 'VESSEL_DEPARTED'
                ? 'Departed'
                : ms === 'DESTINATION_ARRIVED' || ms === 'DELIVERED' || ms === 'SHIPMENT_CLOSED'
                  ? 'Arrived'
                  : cb.booking_status === 'confirmed'
                    ? 'Booking Confirmed'
                    : 'Scheduled';
            return {
              id: cb.booking_id,
              vesselName: cb.vessel_or_flight_name || cb.carrier_name,
              voyageNumber: cb.voyage_or_flight_number || cb.booking_reference,
              originPort: cb.origin_port,
              destinationPort: cb.destination_port,
              etd: cb.scheduled_departure,
              eta: cb.scheduled_arrival,
              atd: ms === 'VESSEL_DEPARTED' ? cb.updated_at.slice(0, 10) : '—',
              ata: ms === 'DESTINATION_ARRIVED' ? cb.updated_at.slice(0, 10) : '—',
              status,
              shipmentRefs: [cb.shipment_id],
            };
          });
        setVessels(mappedVessels);

        const mappedBls: BillOfLadingRecord[] = (overview.documents ?? [])
          .filter((d) =>
            ['bill_of_lading', 'master_bill_of_lading', 'house_bill_of_lading'].includes(
              d.document_type
            )
          )
          .map((d) => {
            const shp = overview.shipments.find((s) => s.shipment_id === d.shipment_id);
            const cb = (overview.carrier_bookings ?? []).find((c) => c.shipment_id === d.shipment_id);
            const cnt = (overview.container_allocations ?? []).find((c) => c.shipment_id === d.shipment_id);
            return {
              id: d.document_id,
              blNumber: `${d.document_type === 'house_bill_of_lading' ? 'HBL' : 'MBL'}-${d.document_id.slice(-6)}`,
              shipmentId: d.shipment_id,
              shipmentRef: d.shipment_id,
              status:
                d.status === 'APPROVED'
                  ? 'Final B/L Issued'
                  : d.status === 'UNDER_REVIEW'
                    ? 'B/L Under Review'
                    : 'Draft B/L',
              shipper: shp?.shipper_details || shp?.exporter_name || d.uploaded_by_name,
              consignee: shp?.consignee_details || shp?.destination || 'Consignee on File',
              notifyParty: shp?.exporter_name || 'Same as Consignee',
              vesselName: cb?.vessel_or_flight_name || 'Manual Entry',
              voyageNumber: cb?.voyage_or_flight_number || '—',
              portOfLoading: shp?.origin_port || '—',
              portOfDischarge: shp?.destination_port || '—',
              cargoDescription: shp?.cargo_name || d.file_name,
              packages: shp ? `${shp.packages_count ?? 1} ${shp.container_type}` : '—',
              grossWeight: shp ? `${shp.gross_weight_kg.toLocaleString()} kg` : '—',
              containerNumber: cnt?.container_number || 'Pending Allocation',
              freightTerms: 'FOB / Freight Collect',
              issueDate: d.uploaded_at.slice(0, 10),
            };
          });
        setBillOfLadings(mappedBls);

        const mappedTasks: LogisticsTask[] = (overview.shipment_tasks ?? []).map((t) => ({
          id: t.task_id,
          shipmentId: t.shipment_id,
          shipmentRef: t.shipment_id,
          title: t.title,
          description: t.description,
          assignedStakeholder: t.assigned_to_name || t.assigned_role.replace(/_/g, ' '),
          assignedRole: fromBackendRole(t.assigned_role),
          priority: t.priority,
          dueDate: t.due_date,
          status: t.status,
          createdAt: t.created_at.slice(0, 10),
        }));
        setTasks(mappedTasks);

        const mappedAssignments: TransportAssignment[] = (overview.shipments ?? [])
          .filter(
            (s) =>
              Boolean(s.assigned_providers?.transporter) ||
              (overview.service_requests ?? []).some(
                (r) =>
                  r.shipment_id === s.shipment_id &&
                  r.provider_user_id === user.id &&
                  r.service_category === 'cargo_transportation' &&
                  r.status !== 'rejected'
              )
          )
          .map((s) => {
            const veh = (overview.vehicles ?? []).find((v) => v.shipment_id === s.shipment_id);
            const isAssigned = s.assigned_providers?.transporter?.provider_user_id === user.id;
            const stageMap: Record<string, TransportStage> = {
              pending_assignment: 'Assignment Received',
              assigned: 'Assignment Accepted',
              en_route_to_pickup: 'Vehicle Dispatched',
              cargo_picked_up: 'Cargo Picked Up',
              in_transit: 'In Transit',
              arrived_at_port_or_airport: 'Reached Port',
              delivered: 'Cargo Delivered',
            };
            const stage: TransportStage = veh
              ? stageMap[veh.current_status] ?? 'Assignment Accepted'
              : isAssigned
                ? 'Assignment Accepted'
                : 'Assignment Received';
            return {
              id: `ta-${s.shipment_id}`,
              assignmentCode: `TRN-${s.shipment_id.slice(-4)}`,
              shipmentId: s.shipment_id,
              shipmentRef: s.shipment_id,
              exporter: s.exporter_name,
              cargoDescription: `${s.cargo_name} (${s.cargo_type})`,
              weightKg: s.gross_weight_kg || 0,
              packages: `${s.packages_count ?? 1} ${s.container_type || 'units'}`,
              pickupLocation: veh?.pickup_location || s.origin,
              deliveryLocation: veh?.delivery_destination || s.origin_port || s.destination,
              pickupDate: veh?.expected_departure_time || s.cargo_ready_date || s.created_at.slice(0, 10),
              deliveryDeadline: veh?.expected_arrival_time || s.required_service_date || s.created_at.slice(0, 10),
              priority: 'Medium',
              decision: isAssigned ? 'Accepted' : 'Pending',
              stage,
              vehicleNumber: veh?.vehicle_number || 'Pending Vehicle',
              vehicleType: veh?.vehicle_type || 'Container Truck',
              containerCapacity: veh?.vehicle_capacity || s.container_type || '20ft Dry Container',
              driverName: veh?.driver_name || 'Pending Driver',
              driverPhone: veh?.driver_contact || '—',
              specialInstructions: s.special_handling || 'Standard haulage',
              scheduleTime: veh?.expected_departure_time || s.cargo_ready_date || '09:00 AM',
              updates: [],
            };
          });
        setTransportAssignments(mappedAssignments);
      }
    } catch {
      // Backend optional fallback
    }
  }, [user.id, user.role]);

  useEffect(() => {
    if (!isAuthenticated) return;
    void refreshEcosystem();
    const timer = window.setInterval(() => {
      void refreshEcosystem();
    }, 15000);
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let disposed = false;

    const connectWs = () => {
      if (disposed) return;
      try {
        const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const token = getSessionAuthToken();
        const qs = token ? `?token=${encodeURIComponent(token)}` : '';
        ws = new WebSocket(`${proto}//${window.location.host}/ws/ecosystem${qs}`);
        ws.onmessage = () => {
          void refreshEcosystem();
        };
        ws.onclose = () => {
          if (!disposed) {
            reconnectTimer = window.setTimeout(connectWs, 5000);
          }
        };
      } catch {
        // WebSocket upgrade optional; polling remains active
      }
    };
    connectWs();

    return () => {
      disposed = true;
      window.clearInterval(timer);
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
      }
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        ws.close();
      }
    };
  }, [isAuthenticated, refreshEcosystem]);

  useEffect(() => {
    let active = true;
    const pollHealth = () => {
      checkBackendHealth().then((health) => {
        if (!active) return;
        if (health) {
          setBackendStatus({
            connected: true,
            backend: health.data_backend,
            version: health.version,
          });
        } else {
          setBackendStatus((prev) =>
            prev.connected ? { ...prev, connected: false } : prev
          );
        }
      });
    };
    pollHealth();
    const healthTimer = window.setInterval(pollHealth, 15000);
    return () => {
      active = false;
      window.clearInterval(healthTimer);
    };
  }, []);

  const addToast = useCallback((toast: Omit<ToastMessage, 'id'>) => {
    const id = `toast-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { ...toast, id }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushActivity = useCallback(
    (
      shipmentId: string,
      shipmentRef: string,
      type: ActivityEvent['type'],
      title: string,
      description: string,
      actorOverride?: { name: string; role: ActivityEvent['actorRole']; company: string }
    ) => {
      const { date, time } = nowStamp();
      const newEvent: ActivityEvent = {
        id: `act-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
        shipmentId,
        shipmentRef,
        type,
        title,
        description,
        date,
        time,
        actorName: actorOverride?.name ?? user.name,
        actorRole: actorOverride?.role ?? user.role,
        actorCompany: actorOverride?.company ?? user.company,
      };
      setActivities((prev) => [newEvent, ...prev]);
    },
    [user]
  );

  const resetWorkspaceCollections = useCallback(() => {
    setShipments([]);
    setStakeholders([]);
    setDocuments([]);
    setChecklists([]);
    setTasks([]);
    setActivities([]);
    setAiPlans({});
    setAlerts([]);
    setTransportAssignments([]);
    setQuotations([]);
    setClearances([]);
    setBookings([]);
    setContainers([]);
    setVessels([]);
    setBillOfLadings([]);
    setEcosystemOverview(null);
  }, []);

  const login = useCallback(
    async (email: string, password: string): Promise<StakeholderRole> => {
      const cleanEmail = email.trim().toLowerCase();
      if (!cleanEmail || !password) {
        throw new Error('Enter your registered email and password.');
      }
      const resp = await loginUserApi({ email: cleanEmail, password });
      setSessionAuthToken(resp.token ?? null);
      const mappedRole = fromBackendRole(resp.user.role);
      const initials = resp.user.name
        .split(' ')
        .map((p) => p[0])
        .join('')
        .toUpperCase()
        .slice(0, 2);
      const nextProfile: UserProfile = {
        ...createBlankProfile(mappedRole),
        id: resp.user.user_id,
        name: resp.user.name,
        email: resp.user.email,
        role: mappedRole,
        company: resp.user.company,
        title: resp.user.title || 'Operations Lead',
        phone: resp.user.phone || '',
        location: [resp.user.location, resp.user.country].filter(Boolean).join(', '),
        avatarInitials: initials || 'LC',
      };
      resetWorkspaceCollections();
      setUser(nextProfile);
      setIsAuthenticated(true);
      addToast({
        title: `Signed in as ${nextProfile.name}`,
        description: `${nextProfile.company} workspace ready.`,
        variant: 'success',
      });
      return mappedRole;
    },
    [addToast, resetWorkspaceCollections]
  );

  const register = useCallback(
    async (payload: {
      name: string;
      email: string;
      password: string;
      company: string;
      title: string;
      phone: string;
      location: string;
      country?: string;
      role: StakeholderRole;
      services_offered?: string[];
      supported_modes?: ShipmentTransportMode[];
      trade_lanes?: string[];
      supported_cargo_types?: string[];
      available_vehicle_types?: string[];
      max_vehicle_capacity_kg?: number;
      is_available?: boolean;
      availability_note?: string;
    }): Promise<StakeholderRole> => {
      const resp = await registerUserApi({
        name: payload.name,
        email: payload.email,
        password: payload.password,
        company: payload.company,
        role: payload.role,
        title: payload.title,
        phone: payload.phone,
        location: payload.location,
        country: payload.country || 'India',
        services_offered: payload.services_offered,
        supported_modes: payload.supported_modes,
        trade_lanes: payload.trade_lanes,
        supported_cargo_types: payload.supported_cargo_types,
        available_vehicle_types: payload.available_vehicle_types,
        max_vehicle_capacity_kg: payload.max_vehicle_capacity_kg,
        is_available: payload.is_available,
        availability_note: payload.availability_note,
      });
      setSessionAuthToken(resp.token ?? null);
      const mappedRole = fromBackendRole(resp.user.role);
      const initials = resp.user.name
        .split(' ')
        .map((p) => p[0])
        .join('')
        .toUpperCase()
        .slice(0, 2);
      resetWorkspaceCollections();
      setUser({
        ...createBlankProfile(mappedRole),
        id: resp.user.user_id,
        name: resp.user.name,
        email: resp.user.email,
        company: resp.user.company,
        title: resp.user.title || 'Operations Lead',
        phone: resp.user.phone || '',
        location: [resp.user.location, resp.user.country].filter(Boolean).join(', '),
        role: mappedRole,
        avatarInitials: initials || 'LC',
      });
      setIsAuthenticated(true);
      addToast({
        title: 'Workspace account created',
        description: `Registered ${resp.user.company} on LogiConnect.`,
        variant: 'success',
      });
      return mappedRole;
    },
    [addToast, resetWorkspaceCollections]
  );

  const logout = useCallback(() => {
    setSessionAuthToken(null);
    setIsAuthenticated(false);
    resetWorkspaceCollections();
    setUser(createBlankProfile('exporter'));
    addToast({
      title: 'Signed out',
      description: 'Your session has been closed.',
      variant: 'info',
    });
  }, [addToast, resetWorkspaceCollections]);

  const switchRole = useCallback(
    (_role: StakeholderRole) => {
      addToast({
        title: 'Role switching disabled',
        description: 'Sign in with a registered organization account for each stakeholder role.',
        variant: 'info',
      });
    },
    [addToast]
  );

  const updateProfile = useCallback(
    async (updates: Partial<UserProfile>, skipRemote = false) => {
      setUser((prev) => ({ ...prev, ...updates }));
      if (skipRemote) {
        return;
      }
      try {
        await updateProfileApi(user.id, user.role, {
          name: updates.name && updates.name.trim().length >= 2 ? updates.name.trim() : undefined,
          company: updates.company && updates.company.trim().length >= 2 ? updates.company.trim() : undefined,
          title: updates.title,
          phone: updates.phone,
          location: updates.location,
          timezone: updates.timezone,
          date_format: updates.dateFormat,
          notification_preferences: updates.notifications as unknown as Record<string, boolean> | undefined,
        });
      } catch {
        // local profile still updated cleanly if offline
      }
      addToast({
        title: 'Profile preferences saved',
        variant: 'success',
      });
    },
    [addToast, user.id, user.role]
  );

  const createShipment = useCallback(
    (data: Omit<Shipment, 'id' | 'status' | 'lastUpdated' | 'createdAt'>) => {
      const { date, full } = nowStamp();
      const newShipment: Shipment = {
        ...data,
        id: `shp-${Date.now().toString().slice(-4)}`,
        status: 'Planning',
        lastUpdated: full,
        createdAt: date,
      };
      setShipments((prev) => [newShipment, ...prev]);

      // Attach creator as first accepted stakeholder
      setStakeholders((prev) => [
        {
          id: `stk-${Date.now()}`,
          shipmentId: newShipment.id,
          name: user.name,
          company: user.company,
          role: user.role,
          email: user.email,
          phone: user.phone,
          invitationStatus: 'Accepted',
          invitedAt: date,
          respondedAt: date,
          responsibilities: 'Shipment initiator and primary commercial contact',
        },
        ...prev,
      ]);

      // Generate baseline checklist
      setChecklists((prev) => [
        {
          id: `chk-${Date.now()}-1`,
          shipmentId: newShipment.id,
          documentType: 'Commercial Invoice',
          requiredBy: 'customs',
          mandatory: true,
          status: 'Missing',
        },
        {
          id: `chk-${Date.now()}-2`,
          shipmentId: newShipment.id,
          documentType: 'Packing List',
          requiredBy: 'freight_forwarder',
          mandatory: true,
          status: 'Missing',
        },
        {
          id: `chk-${Date.now()}-3`,
          shipmentId: newShipment.id,
          documentType: 'Bill of Lading',
          requiredBy: 'shipping_liner',
          mandatory: true,
          status: 'Missing',
        },
        ...prev,
      ]);

      pushActivity(
        newShipment.id,
        newShipment.reference,
        'shipment_created',
        `Shipment ${newShipment.reference} created`,
        `${newShipment.name} registered for ${newShipment.originLocation} -> ${newShipment.destinationLocation}.`
      );

      addToast({
        title: `Shipment ${newShipment.reference} created`,
        description: 'Workspace initialized with document checklist and timeline.',
        variant: 'success',
      });

      void createEcosystemShipmentApi(user.id, user.role, {
        shipment_id: newShipment.reference,
        transport_mode: newShipment.transportMode === 'Air Freight' ? 'AIR_FREIGHT' : 'SEA_FREIGHT',
        shipment_name: newShipment.name,
        exporter_name: user.company,
        origin: newShipment.originLocation,
        origin_port: newShipment.originPort,
        destination: newShipment.destinationLocation,
        destination_port: newShipment.destinationPort,
        cargo_name: newShipment.cargoDescription || newShipment.name,
        cargo_type: newShipment.cargoCategory || 'General Cargo',
        hs_code: newShipment.hsCode || '0904.11',
        packages_count: newShipment.packagesCount,
        gross_weight_kg: newShipment.weightKg || 1000,
        chargeable_weight_kg: newShipment.chargeableWeightKg,
        dimensions_cm: newShipment.dimensionsCm,
        container_type: newShipment.packagingType || '20ft Standard',
        service_mode_detail: newShipment.serviceModeDetail,
        container_quantity: newShipment.containerQuantity,
        cargo_ready_date: newShipment.cargoReadyDate,
        required_service_date: newShipment.expectedDeparture || '2026-07-01',
        preferred_vessel_date: newShipment.preferredVesselDate,
        preferred_flight_date: newShipment.preferredFlightDate,
        shipper_details: newShipment.shipperDetails,
        consignee_details: newShipment.consigneeDetails,
        is_dangerous_goods: newShipment.isDangerousGoods,
        dg_un_number: newShipment.dgUnNumber,
        special_handling: newShipment.specialRequirements?.join(', ') || newShipment.specialInstructions,
        additional_instructions: newShipment.specialInstructions,
      })
        .then(() => refreshEcosystem())
        .catch(() => {});

      if (backendStatus.connected) {
        generateBackendPlan(newShipment, user.id, user.role).then((plan) => {
          if (plan) {
            setAiPlans((prev) => ({ ...prev, [newShipment.id]: plan }));
          }
        });
      }

      return newShipment;
    },
    [user, pushActivity, addToast, backendStatus.connected, refreshEcosystem]
  );

  const createEcosystemShipment = useCallback(
    async (
      data: Omit<Shipment, 'id' | 'status' | 'lastUpdated' | 'createdAt'>
    ): Promise<EcosystemShipmentRecord> => {
      const created = await createEcosystemShipmentApi(user.id, user.role, {
        shipment_id: data.reference,
        transport_mode: data.transportMode === 'Air Freight' ? 'AIR_FREIGHT' : 'SEA_FREIGHT',
        shipment_name: data.name,
        exporter_name: user.company,
        origin: data.originLocation,
        origin_port: data.originPort,
        destination: data.destinationLocation,
        destination_port: data.destinationPort,
        cargo_name: data.cargoDescription || data.name,
        cargo_type: data.cargoCategory || 'General Cargo',
        hs_code: data.hsCode || '0904.11',
        packages_count: data.packagesCount,
        gross_weight_kg: data.weightKg || 1000,
        chargeable_weight_kg: data.chargeableWeightKg,
        dimensions_cm: data.dimensionsCm,
        container_type: data.packagingType || '20ft Standard',
        service_mode_detail: data.serviceModeDetail,
        container_quantity: data.containerQuantity,
        cargo_ready_date: data.cargoReadyDate,
        required_service_date: data.expectedDeparture || '2026-07-01',
        preferred_vessel_date: data.preferredVesselDate,
        preferred_flight_date: data.preferredFlightDate,
        shipper_details: data.shipperDetails,
        consignee_details: data.consigneeDetails,
        is_dangerous_goods: data.isDangerousGoods,
        dg_un_number: data.dgUnNumber,
        special_handling: data.specialRequirements?.join(', ') || data.specialInstructions,
        additional_instructions: data.specialInstructions,
      });
      await refreshEcosystem();
      addToast({
        title: `Shipment ${created.shipment_id} created`,
        description: 'Matched freight forwarder recommendations are ready.',
        variant: 'success',
      });
      return created;
    },
    [user.id, user.role, user.company, refreshEcosystem, addToast]
  );

  const updateShipmentStatus = useCallback(
    (shipmentId: string, status: ShipmentStatus) => {
      const { full } = nowStamp();
      let ref = shipmentId;
      setShipments((prev) =>
        prev.map((s) => {
          if (s.id === shipmentId) {
            ref = s.reference;
            return { ...s, status, lastUpdated: full };
          }
          return s;
        })
      );
      pushActivity(
        shipmentId,
        ref,
        'task_updated',
        `Shipment status updated to ${status}`,
        `Operational status moved to ${status} by ${user.name}.`
      );
      addToast({
        title: `Status updated to ${status}`,
        description: ref,
        variant: 'success',
      });
    },
    [user.name, pushActivity, addToast]
  );

  const inviteStakeholder = useCallback(
    (payload: {
      shipmentId: string;
      name: string;
      company: string;
      role: StakeholderRole;
      email: string;
      phone: string;
      responsibilities: string;
    }) => {
      const { date } = nowStamp();
      const target = shipments.find((s) => s.id === payload.shipmentId);
      const newMember: ShipmentStakeholder = {
        id: `stk-${Date.now()}`,
        shipmentId: payload.shipmentId,
        name: payload.name,
        company: payload.company,
        role: payload.role,
        email: payload.email,
        phone: payload.phone,
        invitationStatus: 'Pending',
        invitedAt: date,
        responsibilities: payload.responsibilities,
      };
      setStakeholders((prev) => [newMember, ...prev]);
      pushActivity(
        payload.shipmentId,
        target?.reference ?? payload.shipmentId,
        'stakeholder_invited',
        `Invited ${payload.company}`,
        `${payload.name} invited as ${payload.role.replace('_', ' ')} for ${target?.reference ?? 'shipment'}.`
      );
      addToast({
        title: 'Collaboration invitation sent',
        description: `${payload.name} (${payload.company}) is now Pending.`,
        variant: 'success',
      });
    },
    [shipments, pushActivity, addToast]
  );

  const respondToInvitation = useCallback(
    (stakeholderId: string, decision: InvitationStatus) => {
      const { date } = nowStamp();
      let target: ShipmentStakeholder | undefined;
      setStakeholders((prev) =>
        prev.map((stk) => {
          if (stk.id === stakeholderId) {
            target = { ...stk, invitationStatus: decision, respondedAt: date };
            return target;
          }
          return stk;
        })
      );
      if (target) {
        const shp = shipments.find((s) => s.id === target!.shipmentId);
        pushActivity(
          target.shipmentId,
          shp?.reference ?? target.shipmentId,
          'collaboration_response',
          `Invitation ${decision.toLowerCase()} by ${target.company}`,
          `${target.name} marked collaboration status as ${decision}.`
        );
      }
      addToast({
        title: `Invitation ${decision}`,
        variant: decision === 'Accepted' ? 'success' : 'warning',
      });
    },
    [shipments, pushActivity, addToast]
  );

  const uploadDocument = useCallback(
    async (payload: {
      shipmentId: string;
      name: string;
      type: DocumentItem['type'];
      fileName: string;
      fileSize: string;
      file?: File;
    }) => {
      const shp = shipments.find((s) => s.id === payload.shipmentId);
      if (payload.file) {
        const targetShipmentId = shp?.reference || payload.shipmentId;
        const typeMap: Partial<Record<DocumentItem['type'], import('../types').EcosystemDocumentType>> = {
          'Commercial Invoice': 'commercial_invoice',
          'Packing List': 'packing_list',
          'Bill of Lading': 'bill_of_lading',
          'Certificate of Origin': 'certificate_of_origin',
          'Customs Declaration': 'shipping_bill',
          'VGM Declaration': 'vgm_declaration',
          'Transport Receipt': 'transport_assignment_doc',
          'Proof of Delivery': 'proof_of_delivery',
          'Shipping Instructions': 'shipping_instructions',
          'Air Waybill (AWB)': 'awb',
          'Master Air Waybill (MAWB)': 'mawb',
          'House Air Waybill (HAWB)': 'hawb',
          'Dangerous Goods Declaration': 'dangerous_goods_declaration',
          'Security Screening Certificate': 'security_screening',
          'Air Cargo Acceptance Receipt': 'cargo_acceptance_receipt',
          'Flight Booking Confirmation': 'flight_booking_confirmation',
          'Cargo Loading Confirmation': 'cargo_loading_confirmation',
        };
        const docType = typeMap[payload.type] ?? 'commercial_invoice';
        await uploadEcosystemDocumentBinaryApi(
          user.id,
          user.role,
          targetShipmentId,
          payload.file,
          docType,
          payload.name
        );
        await refreshEcosystem();
        addToast({
          title: 'Binary document uploaded',
          description: `${payload.fileName} (${payload.fileSize}) stored securely.`,
          variant: 'success',
        });
        return;
      }
      const { date } = nowStamp();
      const newDoc: DocumentItem = {
        id: `doc-${Date.now().toString().slice(-4)}`,
        shipmentId: payload.shipmentId,
        shipmentRef: shp?.reference ?? 'EXP-NEW',
        name: payload.name,
        type: payload.type,
        fileName: payload.fileName,
        fileSize: payload.fileSize,
        uploadDate: date,
        uploadedBy: user.name,
        uploadedByRole: user.role,
        processingStatus: 'Queued',
        validationStatus: 'Pending',
        reviewStatus: 'Uploaded',
        missingFields: [],
        errors: [],
        extractedFields: [
          { key: 'shipmentRef', label: 'Shipment Reference', value: shp?.reference ?? '—', confidence: 97, status: 'matched' },
          { key: 'cargoCategory', label: 'Cargo Category', value: shp?.cargoCategory ?? 'General Cargo', confidence: 92, status: 'matched' },
          { key: 'grossWeight', label: 'Declared Weight', value: shp ? `${shp.weightKg.toLocaleString()} kg` : 'Pending extraction', confidence: 88, status: 'matched' },
        ],
      };

      setDocuments((prev) => [newDoc, ...prev]);
      setChecklists((prev) =>
        prev.map((item) =>
          item.shipmentId === payload.shipmentId && item.documentType === payload.type
            ? { ...item, status: 'Uploaded', documentId: newDoc.id }
            : item
        )
      );
      pushActivity(
        payload.shipmentId,
        newDoc.shipmentRef,
        'document_uploaded',
        `${payload.type} uploaded`,
        `${payload.fileName} (${payload.fileSize}) added to Document Centre.`
      );
      addToast({
        title: 'Document uploaded',
        description: `${payload.fileName} is queued for extraction.`,
        variant: 'success',
      });

      if (backendStatus.connected && shp) {
        ensureBackendShipmentSeeded(shp, user.id, user.role)
          .then((ok) => {
            if (!ok) return null;
            return uploadAndProcessBackendDocument(
              shp.reference,
              payload.name,
              payload.type,
              payload.fileName,
              user.id,
              user.role
            );
          })
          .then((res) => {
            if (!res) return;
            const backendMissing = res.validation?.missing_fields ?? [];
            const backendIssues = (res.validation?.issues ?? []).map((i) => i.message);
            const passed =
              res.metadata.validation_status.toLowerCase() === 'passed' ||
              (backendMissing.length === 0 && backendIssues.length === 0);
            setDocuments((prev) =>
              prev.map((d) =>
                d.id === newDoc.id
                  ? {
                      ...d,
                      processingStatus: passed ? 'Completed' : 'Flagged',
                      validationStatus: passed ? 'Passed' : 'Issues Found',
                      reviewStatus: passed ? 'Validated' : 'Needs Review',
                      missingFields: backendMissing,
                      errors: backendIssues,
                    }
                  : d
              )
            );
            triggerDocumentAutomation(
              res.metadata.document_id,
              ['in_app'],
              user.id,
              user.role
            );
          });
      }

      return newDoc;
    },
    [shipments, user, pushActivity, addToast, backendStatus.connected, refreshEcosystem]
  );

  const processDocument = useCallback(
    (docId: string) => {
      let target: DocumentItem | undefined;
      setDocuments((prev) =>
        prev.map((doc) => {
          if (doc.id !== docId) return doc;
          const hasMissing = doc.missingFields.length > 0 || doc.errors.length > 0;
          target = {
            ...doc,
            processingStatus: hasMissing ? 'Flagged' : 'Completed',
            validationStatus: hasMissing ? 'Issues Found' : 'Passed',
            reviewStatus: hasMissing ? 'Needs Review' : 'Validated',
          };
          return target;
        })
      );
      if (target) {
        pushActivity(
          target.shipmentId,
          target.shipmentRef,
          'document_processed',
          `${target.type} processed`,
          `Extraction completed with status: ${target.reviewStatus}.`,
          { name: 'Document Verification Engine', role: 'ai_planner', company: 'LogiConnect Verification' }
        );
        addToast({
          title: `Document processed: ${target.reviewStatus}`,
          description: target.name,
          variant: target.reviewStatus === 'Validated' ? 'success' : 'warning',
        });
      }
    },
    [pushActivity, addToast]
  );

  const updateDocumentFields = useCallback(
    (docId: string, fields: DocumentItem['extractedFields'], reviewerNotes?: string) => {
      const missing = fields.filter((f) => !f.value.trim()).map((f) => f.label);
      setDocuments((prev) =>
        prev.map((doc) =>
          doc.id === docId
            ? {
                ...doc,
                extractedFields: fields.map((f) =>
                  f.value.trim()
                    ? { ...f, status: f.status === 'missing' ? 'matched' : f.status }
                    : { ...f, status: 'missing' }
                ),
                missingFields: missing,
                errors: missing.length === 0 ? [] : doc.errors,
                validationStatus: missing.length === 0 ? 'Passed' : 'Issues Found',
                reviewStatus: missing.length === 0 ? 'Validated' : 'Needs Review',
                reviewerNotes: reviewerNotes ?? doc.reviewerNotes,
              }
            : doc
        )
      );
      addToast({
        title: 'Extracted fields updated',
        description:
          missing.length === 0
            ? 'All required fields populated and validated.'
            : `${missing.length} field(s) still require values.`,
        variant: missing.length === 0 ? 'success' : 'warning',
      });
    },
    [addToast]
  );

  const updateDocumentStatus = useCallback(
    async (docId: string, status: DocumentStatus, notes?: string) => {
      const targetDoc = documents.find((d) => d.id === docId);
      const mappedBackendStatus: 'UNDER_REVIEW' | 'APPROVED' | 'REJECTED' =
        status === 'Approved' || status === 'Validated'
          ? 'APPROVED'
          : status === 'Rejected'
            ? 'REJECTED'
            : 'UNDER_REVIEW';
      try {
        await reviewEcosystemDocumentApi(
          user.id,
          user.role,
          docId,
          mappedBackendStatus,
          notes ?? ''
        );
        await refreshEcosystem();
        addToast({
          title: `Document ${status}`,
          description: targetDoc?.name ?? docId,
          variant: status === 'Rejected' ? 'error' : 'success',
        });
      } catch (err) {
        addToast({
          title: 'Document review update failed',
          description: err instanceof Error ? err.message : 'Backend rejected review request',
          variant: 'error',
        });
        throw err;
      }
    },
    [documents, user.id, user.role, refreshEcosystem, addToast]
  );

  const createTask = useCallback(
    async (payload: Omit<LogisticsTask, 'id' | 'createdAt' | 'shipmentRef'>) => {
      try {
        const created = await createShipmentTaskApi(
          user.id,
          user.role,
          payload.shipmentId,
          {
            title: payload.title,
            description: payload.description,
            assigned_role: payload.assignedRole,
            assigned_to_name: payload.assignedStakeholder,
            priority: payload.priority,
            due_date: payload.dueDate,
          }
        );
        await refreshEcosystem();
        addToast({
          title: 'Task created',
          description: created.title,
          variant: 'success',
        });
      } catch (err) {
        addToast({
          title: 'Failed to create task',
          description: err instanceof Error ? err.message : 'Unable to save task to backend',
          variant: 'error',
        });
        throw err;
      }
    },
    [user.id, user.role, refreshEcosystem, addToast]
  );

  const updateTask = useCallback(
    async (taskId: string, updates: Partial<LogisticsTask>) => {
      try {
        await updateShipmentTaskApi(user.id, user.role, taskId, {
          title: updates.title,
          description: updates.description,
          assigned_role: updates.assignedRole,
          assigned_to_name: updates.assignedStakeholder,
          priority: updates.priority,
          due_date: updates.dueDate,
          status:
            updates.status === 'Under Review' ? 'In Progress' : updates.status,
        });
        await refreshEcosystem();
        addToast({
          title: 'Task updated',
          variant: 'success',
        });
      } catch (err) {
        addToast({
          title: 'Failed to update task',
          description: err instanceof Error ? err.message : 'Backend update rejected',
          variant: 'error',
        });
        throw err;
      }
    },
    [user.id, user.role, refreshEcosystem, addToast]
  );

  const updateTaskStatus = useCallback(
    async (taskId: string, status: TaskStatus) => {
      const target = tasks.find((t) => t.id === taskId);
      try {
        await updateShipmentTaskApi(user.id, user.role, taskId, {
          status: status === 'Under Review' ? 'In Progress' : status,
        });
        await refreshEcosystem();
        addToast({
          title: `Task ${status}`,
          description: target?.title ?? taskId,
          variant: status === 'Completed' ? 'success' : 'info',
        });
      } catch (err) {
        addToast({
          title: 'Task status update failed',
          description: err instanceof Error ? err.message : 'Backend update rejected',
          variant: 'error',
        });
        throw err;
      }
    },
    [tasks, user.id, user.role, refreshEcosystem, addToast]
  );

  const regeneratePlan = useCallback(
    (shipmentId: string) => {
      const shp = shipments.find((s) => s.id === shipmentId);
      if (!shp) return;
      const { full } = nowStamp();
      setAiPlans((prev) => {
        const existing = prev[shipmentId] ?? {
          shipmentId,
          generatedAt: full,
          cargoAnalysis: {
            summary: `${shp.weightKg.toLocaleString()} kg / ${shp.volumeCbm} m³ (${shp.cargoCategory}) configured for ${shp.packagingType}.`,
            handlingClassification: `${shp.cargoCategory} — ${shp.specialRequirements.join(', ') || 'Standard dry cargo'}`,
            containerRecommendation: shp.packagingType || '20ft Dry Container',
            planningConsiderations: [
              `Maintain compliance with ${shp.incoterms} handoff milestones.`,
              `Verify HS ${shp.hsCode} tariff classification prior to export customs filing.`,
            ],
          },
          ports: [
            {
              id: `prt-${shipmentId}-1`,
              name: shp.originPort || `${shp.originLocation} Terminal`,
              code: 'ORG',
              country: shp.originCountry,
              role: 'Origin',
              congestionLevel: 'Low',
              avgDwellHours: 30,
              customsDigitization: 'Electronic EDI Active',
              recommended: true,
              rationale: `Primary export gateway for ${shp.originLocation}.`,
            },
            {
              id: `prt-${shipmentId}-2`,
              name: shp.destinationPort || `${shp.destinationLocation} Gateway`,
              code: 'DST',
              country: shp.destinationCountry,
              role: 'Destination',
              congestionLevel: 'Low',
              avgDwellHours: 28,
              customsDigitization: 'Automated Pre-Clearance',
              recommended: true,
              rationale: `Optimal inland distance to ${shp.destinationLocation}.`,
            },
          ],
          routes: [
            {
              id: `rte-${shipmentId}-1`,
              name: `Primary ${shp.transportMode} Corridor`,
              mode: shp.transportMode,
              corridor: `${shp.originPort} → ${shp.destinationPort}`,
              transitDays: shp.transportMode === 'Air Freight' ? 2 : 24,
              reliabilityScore: 94,
              estimatedCostIndex: shp.transportMode === 'Air Freight' ? '$6,400' : '$3,100',
              transshipmentStops: 0,
              co2EstimateTons: shp.transportMode === 'Air Freight' ? 5.2 : 1.35,
              recommended: true,
              highlights: 'Direct corridor minimizing intermediate re-handling.',
              waypoints: [shp.originLocation, shp.originPort, shp.destinationPort, shp.destinationLocation],
            },
            {
              id: `rte-${shipmentId}-2`,
              name: `Secondary Hub Consolidation Route`,
              mode: 'Multimodal',
              corridor: `${shp.originPort} → Hub Transfer → ${shp.destinationPort}`,
              transitDays: shp.transportMode === 'Air Freight' ? 4 : 29,
              reliabilityScore: 87,
              estimatedCostIndex: shp.transportMode === 'Air Freight' ? '$5,200' : '$2,780',
              transshipmentStops: 1,
              co2EstimateTons: shp.transportMode === 'Air Freight' ? 4.8 : 1.49,
              recommended: false,
              highlights: 'Lower freight cost with +5 days buffer.',
              waypoints: [shp.originLocation, shp.originPort, 'Regional Hub', shp.destinationPort, shp.destinationLocation],
            },
          ],
          partners: [],
          planningSummary: {
            headline: `Direct ${shp.transportMode} dispatch via ${shp.originPort} provides the strongest schedule reliability.`,
            recommendedStrategy: `Confirm carrier space ahead of ${shp.expectedDeparture} departure and finalize mandatory export documents 72h prior.`,
            warnings: ['Ensure all mandatory documents are validated before terminal cut-off.'],
            considerations: [`Incoterm ${shp.incoterms} governs risk transfer at ${shp.destinationPort}.`],
          },
        };
        return {
          ...prev,
          [shipmentId]: {
            ...existing,
            generatedAt: full,
          },
        };
      });
      pushActivity(
        shipmentId,
        shp.reference,
        'planning_generated',
        `AI logistics plan refreshed for ${shp.reference}`,
        `Port, route, and partner recommendations updated using latest cargo specs.`,
        { name: 'AI Route Planner', role: 'ai_planner', company: 'LogiConnect Planning' }
      );
      addToast({
        title: 'AI logistics plan updated',
        description: `Recommendations refreshed for ${shp.reference}.`,
        variant: 'success',
      });

      if (backendStatus.connected) {
        generateBackendPlan(shp, user.id, user.role).then((backendPlan) => {
          if (!backendPlan) return;
          setAiPlans((prev) => {
            const existing = prev[shipmentId];
            return {
              ...prev,
              [shipmentId]: {
                ...backendPlan,
                ports: backendPlan.ports.length > 0 ? backendPlan.ports : (existing?.ports ?? []),
                routes: backendPlan.routes.length > 0 ? backendPlan.routes : (existing?.routes ?? []),
                partners:
                  backendPlan.partners.length > 0
                    ? backendPlan.partners
                    : (existing?.partners ?? []),
              },
            };
          });
        });
      }
    },
    [shipments, user.id, user.role, pushActivity, addToast, backendStatus.connected]
  );

  const syncShipmentWithAgents = useCallback(
    async (shipmentId: string) => {
      const shp = shipments.find((s) => s.id === shipmentId);
      if (!shp) return;

      if (!backendStatus.connected) {
        addToast({
          title: '5-Agent backend offline',
          description: 'Running in local demo state. Start the Python FastAPI server on port 8000 for live agent coordination.',
          variant: 'warning',
        });
        return;
      }

      setCoordinationPhase(`Seeding ${shp.reference}...`);
      const seeded = await ensureBackendShipmentSeeded(shp, user.id, user.role);
      if (!seeded) {
        setCoordinationPhase(null);
        addToast({
          title: 'Agent sync skipped',
          description: `Unable to initialize ${shp.reference} in backend.`,
          variant: 'warning',
        });
        return;
      }

      setCoordinationPhase('Running Blocker & Coordinator Agents...');
      const [backendBlockers, coordResult] = await Promise.all([
        analyzeBackendBlockers(shp.reference, shp.id, user.id, user.role),
        runBackendCoordinationCycle(shp.reference, user.id, user.role),
      ]);

      if (backendBlockers && backendBlockers.length > 0) {
        setAlerts((prev) => {
          const existingIds = new Set(prev.map((a) => a.id));
          const fresh = backendBlockers.filter((b) => !existingIds.has(b.id));
          return [...fresh, ...prev];
        });
      }

      if (coordResult && coordResult.updates.length > 0) {
        setActivities((prev) => {
          const existingIds = new Set(prev.map((a) => a.id));
          const fresh: ActivityEvent[] = coordResult.updates
            .filter((u) => !existingIds.has(u.update_id))
            .map((u) => ({
              id: u.update_id,
              shipmentId: shp.id,
              shipmentRef: shp.reference,
              type: 'planning_generated',
              title: u.title,
              description: u.message,
              date: u.created_at.slice(0, 10),
              time: u.created_at.slice(11, 16),
              actorName: 'Coordinator & Update Agents',
              actorRole: 'ai_planner',
              actorCompany: 'LogiConnect Multi-Agent Bus',
            }));
          return [...fresh, ...prev];
        });
      }

      setCoordinationPhase(null);
      addToast({
        title: `5-Agent Coordination Completed`,
        description: coordResult
          ? `${coordResult.cycle.rounds_executed} round(s), ${backendBlockers?.length ?? 0} blocker(s) checked, ${coordResult.updates.length} update(s).`
          : `Blocker scan finished (${backendBlockers?.length ?? 0} blockers found).`,
        variant: 'success',
      });
    },
    [shipments, backendStatus.connected, user.id, user.role, addToast]
  );

  const toggleAlertResolved = useCallback(
    (alertId: string) => {
      setAlerts((prev) =>
        prev.map((a) => (a.id === alertId ? { ...a, resolved: !a.resolved } : a))
      );
      addToast({
        title: 'Alert status updated',
        variant: 'info',
      });
    },
    [addToast]
  );

  const respondToTransportAssignment = useCallback(
    (assignmentId: string, decision: 'Accepted' | 'Rejected', reason?: string) => {
      let targetRef = '';
      let targetShpId = '';
      setTransportAssignments((prev) =>
        prev.map((a) => {
          if (a.id !== assignmentId) return a;
          targetRef = a.shipmentRef;
          targetShpId = a.shipmentId;
          const nextStage: TransportStage =
            decision === 'Accepted' ? 'Assignment Accepted' : a.stage;
          return {
            ...a,
            decision,
            rejectionReason: reason,
            stage: nextStage,
            updates: [
              {
                id: `tu-${Date.now()}`,
                stage: nextStage,
                timestamp: nowStamp().full,
                location: a.pickupLocation,
                remarks:
                  decision === 'Accepted'
                    ? 'Transporter accepted haulage assignment.'
                    : `Assignment rejected: ${reason || 'Capacity unavailable'}`,
              },
              ...a.updates,
            ],
          };
        })
      );
      if (targetShpId) {
        pushActivity(
          targetShpId,
          targetRef,
          'transport_updated',
          `Transport assignment ${decision.toLowerCase()} (${targetRef})`,
          reason ? `Reason: ${reason}` : 'Vehicle dispatch preparation active.'
        );
      }
      addToast({
        title: `Assignment ${decision}`,
        description: targetRef,
        variant: decision === 'Accepted' ? 'success' : 'warning',
      });
    },
    [pushActivity, addToast]
  );

  const updateTransportStage = useCallback(
    (
      assignmentId: string,
      payload: {
        stage: TransportStage;
        timestamp: string;
        location: string;
        remarks: string;
        documentAttached?: string;
      }
    ) => {
      let targetRef = '';
      let targetShpId = '';
      setTransportAssignments((prev) =>
        prev.map((a) => {
          if (a.id !== assignmentId) return a;
          targetRef = a.shipmentRef;
          targetShpId = a.shipmentId;
          return {
            ...a,
            stage: payload.stage,
            updates: [
              {
                id: `tu-${Date.now()}`,
                ...payload,
              },
              ...a.updates,
            ],
          };
        })
      );
      if (targetShpId) {
        pushActivity(
          targetShpId,
          targetRef,
          'transport_updated',
          `Transport stage updated: ${payload.stage}`,
          `${payload.location} — ${payload.remarks}`
        );
      }
      addToast({
        title: `Transport updated to ${payload.stage}`,
        description: `${targetRef} · ${payload.location}`,
        variant: 'success',
      });
    },
    [pushActivity, addToast]
  );

  const updateVehicleDriver = useCallback(
    (
      assignmentId: string,
      updates: {
        vehicleNumber: string;
        vehicleType: string;
        containerCapacity: string;
        driverName: string;
        driverPhone: string;
      }
    ) => {
      setTransportAssignments((prev) =>
        prev.map((a) => (a.id === assignmentId ? { ...a, ...updates } : a))
      );
      addToast({
        title: 'Vehicle & driver details saved',
        description: `${updates.vehicleNumber} · ${updates.driverName}`,
        variant: 'success',
      });
    },
    [addToast]
  );

  const updateQuotation = useCallback(
    (quotationId: string, updates: Partial<FreightQuotation>) => {
      let targetRef = '';
      let targetShpId = '';
      setQuotations((prev) =>
        prev.map((q) => {
          if (q.id !== quotationId) return q;
          targetRef = q.shipmentRef;
          targetShpId = q.shipmentId;
          return { ...q, ...updates };
        })
      );
      if (targetShpId && updates.status === 'Sent') {
        pushActivity(
          targetShpId,
          targetRef,
          'planning_generated',
          `Freight quotation sent for ${targetRef}`,
          `Estimated freight ${updates.estimatedCost ?? ''} forwarded to exporter.`
        );
      }
      addToast({
        title: updates.status === 'Sent' ? 'Quotation sent to exporter' : 'Quotation updated',
        description: targetRef,
        variant: 'success',
      });
    },
    [pushActivity, addToast]
  );

  const saveShipmentClearance = useCallback(
    async (
      shipmentId: string,
      payload: {
        declarationRef?: string;
        hsCode?: string;
        commercialValue?: string;
        status: ClearanceStatus;
        pendingRequirement?: string;
        notes?: string;
      }
    ) => {
      try {
        await saveCustomsClearanceApi(user.id, user.role, shipmentId, {
          declaration_ref: payload.declarationRef,
          hs_code: payload.hsCode,
          commercial_value: payload.commercialValue,
          status: payload.status,
          pending_requirement: payload.pendingRequirement,
          notes: payload.notes,
        });
        await refreshEcosystem();
        addToast({
          title: `Clearance saved: ${payload.status}`,
          description: shipmentId,
          variant: payload.status === 'Clearance Rejected' ? 'warning' : 'success',
        });
      } catch (err) {
        addToast({
          title: 'Failed to save customs clearance',
          description: err instanceof Error ? err.message : 'Backend rejected clearance update',
          variant: 'error',
        });
        throw err;
      }
    },
    [user.id, user.role, refreshEcosystem, addToast]
  );

  const updateClearanceStatus = useCallback(
    async (
      clearanceId: string,
      status: ClearanceStatus,
      notes?: string,
      pendingRequirement?: string
    ) => {
      const target = clearances.find(
        (c) => c.id === clearanceId || c.shipmentId === clearanceId
      );
      if (!target) {
        addToast({
          title: 'Clearance record not found',
          variant: 'error',
        });
        return;
      }
      await saveShipmentClearance(target.shipmentId, {
        declarationRef: target.declarationRef,
        hsCode: target.hsCode,
        commercialValue: target.commercialValue,
        status,
        pendingRequirement:
          pendingRequirement ?? (status === 'Clearance Approved' ? 'None' : target.pendingRequirement),
        notes: notes ?? target.notes,
      });
    },
    [clearances, saveShipmentClearance, addToast]
  );

  const respondToBooking = useCallback(
    async (bookingId: string, status: BookingRequest['status'], remarks?: string) => {
      const target = bookings.find((b) => b.id === bookingId);
      if (!target) return;
      try {
        if (bookingId.startsWith('SRQ-')) {
          const action =
            status === 'Confirmed'
              ? 'accept'
              : status === 'Rejected'
                ? 'reject'
                : 'request_info';
          await respondServiceRequestApi(user.id, user.role, bookingId, action, remarks ?? '');
        }
        if (status === 'Confirmed' || !bookingId.startsWith('SRQ-')) {
          await saveCarrierBookingApi(user.id, user.role, target.shipmentId, {
            mode: 'SEA_FREIGHT',
            carrier_name: user.company || 'Shipping Line',
            booking_reference: target.bookingRef,
            origin_port: target.originPort,
            destination_port: target.destinationPort,
            scheduled_departure: target.preferredSailingDate || new Date().toISOString().slice(0, 10),
            scheduled_arrival: '',
            container_or_space_details: target.containerType,
            booking_status:
              status === 'Confirmed'
                ? 'confirmed'
                : status === 'Rejected'
                  ? 'cancelled'
                  : 'requested',
            source: 'manual_entry',
            notes: remarks ?? target.remarks ?? '',
          });
        }
        await refreshEcosystem();
        addToast({
          title: `Booking ${status}`,
          description: `${target.bookingRef} · ${target.shipmentRef}`,
          variant: status === 'Rejected' ? 'warning' : 'success',
        });
      } catch (err) {
        addToast({
          title: 'Failed to update booking request',
          description: err instanceof Error ? err.message : 'Backend rejected booking update',
          variant: 'error',
        });
        throw err;
      }
    },
    [bookings, user.id, user.role, user.company, refreshEcosystem, addToast]
  );

  const saveContainerAllocation = useCallback(
    async (payload: {
      id?: string;
      shipmentId: string;
      bookingRef: string;
      containerNumber: string;
      containerType: ContainerSizeType;
      capacity: string;
      gateInStatus: ContainerAllocation['gateInStatus'];
      allocationDate: string;
      gateInDeadline: string;
      remarks: string;
    }) => {
      try {
        await saveContainerAllocationApi(user.id, user.role, payload.shipmentId, {
          booking_ref: payload.bookingRef,
          container_number: payload.containerNumber,
          container_type: payload.containerType,
          capacity: payload.capacity,
          allocation_status: 'Allocated',
          gate_in_status: payload.gateInStatus,
          allocation_date: payload.allocationDate,
          gate_in_deadline: payload.gateInDeadline,
          remarks: payload.remarks,
        });
        await refreshEcosystem();
        addToast({
          title: `Container ${payload.containerNumber} saved`,
          description: `${payload.shipmentId} · ${payload.containerType}`,
          variant: 'success',
        });
      } catch (err) {
        addToast({
          title: 'Container allocation failed',
          description: err instanceof Error ? err.message : 'Backend rejected container save',
          variant: 'error',
        });
        throw err;
      }
    },
    [user.id, user.role, refreshEcosystem, addToast]
  );

  const updateVesselStatus = useCallback(
    async (vesselId: string, status: SailingStatus) => {
      const target = vessels.find((v) => v.id === vesselId);
      const shipmentId = target?.shipmentRefs[0];
      if (!target || !shipmentId) return;
      const stageMap: Partial<Record<SailingStatus, ShipmentMilestoneStage>> = {
        'Booking Confirmed': 'BOOKING_CONFIRMED',
        Departed: 'VESSEL_DEPARTED',
        'In Transit': 'VESSEL_DEPARTED',
        Arrived: 'DESTINATION_ARRIVED',
      };
      const targetStage = stageMap[status];
      try {
        if (targetStage) {
          await updateMilestoneApi(
            user.id,
            user.role,
            shipmentId,
            targetStage,
            `Vessel ${target.vesselName} (${target.voyageNumber}) marked ${status}.`
          );
        }
        await refreshEcosystem();
        addToast({
          title: `${target.vesselName} status updated`,
          description: status,
          variant: status === 'Delayed' ? 'warning' : 'success',
        });
      } catch (err) {
        addToast({
          title: 'Vessel update failed',
          description: err instanceof Error ? err.message : 'Backend rejected vessel milestone',
          variant: 'error',
        });
      }
    },
    [vessels, user.id, user.role, refreshEcosystem, addToast]
  );

  const updateBillOfLadingStatus = useCallback(
    async (blId: string, status: BillOfLadingStatus) => {
      const target = billOfLadings.find((b) => b.id === blId);
      if (!target) return;
      try {
        const mappedDocStatus =
          status === 'Final B/L Issued' ? 'APPROVED' : 'UNDER_REVIEW';
        await reviewEcosystemDocumentApi(
          user.id,
          user.role,
          target.id,
          mappedDocStatus,
          `B/L status updated to ${status}`
        );
        if (status === 'Final B/L Issued') {
          await updateMilestoneApi(
            user.id,
            user.role,
            target.shipmentId,
            'BILL_OF_LADING_ISSUED',
            `Bill of Lading ${target.blNumber} finalized.`
          );
        }
        await refreshEcosystem();
        addToast({
          title: `Bill of Lading: ${status}`,
          description: target.blNumber,
          variant: 'success',
        });
      } catch (err) {
        addToast({
          title: 'Bill of Lading update failed',
          description: err instanceof Error ? err.message : 'Backend rejected B/L update',
          variant: 'error',
        });
      }
    },
    [billOfLadings, user.id, user.role, refreshEcosystem, addToast]
  );

  return (
    <AppContext.Provider
      value={{
        isAuthenticated,
        user,
        login,
        register,
        logout,
        switchRole,
        updateProfile,
        shipments,
        createShipment,
        createEcosystemShipment,
        updateShipmentStatus,
        stakeholders,
        inviteStakeholder,
        respondToInvitation,
        documents,
        checklists,
        uploadDocument,
        processDocument,
        updateDocumentFields,
        updateDocumentStatus,
        tasks,
        createTask,
        updateTask,
        updateTaskStatus,
        activities,
        aiPlans,
        regeneratePlan,
        alerts,
        toggleAlertResolved,
        toasts,
        addToast,
        dismissToast,
        sidebarCollapsed,
        setSidebarCollapsed,
        transportAssignments,
        respondToTransportAssignment,
        updateTransportStage,
        updateVehicleDriver,
        quotations,
        updateQuotation,
        clearances,
        updateClearanceStatus,
        saveShipmentClearance,
        bookings,
        respondToBooking,
        containers,
        saveContainerAllocation,
        vessels,
        updateVesselStatus,
        billOfLadings,
        updateBillOfLadingStatus,
        backendStatus,
        coordinationPhase,
        syncShipmentWithAgents,
        ecosystemOverview,
        refreshEcosystem,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}
