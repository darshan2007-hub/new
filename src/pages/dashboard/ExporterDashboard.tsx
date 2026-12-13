import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, Compass, FileWarning, Plus, Users } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { ShipmentTable } from '../../components/shipments/ShipmentTable';
import { StatusBadge } from '../../components/common/StatusBadge';
import { ActivityTimeline } from '../../components/timeline/ActivityTimeline';
import { EmptyState } from '../../components/common/EmptyState';
import { LogiMap } from '../../components/maps/LogiMap';
import { buildShipmentJourneyMapData } from '../../data/mapLocations';
import { DashboardAutomationButtons } from '../../components/automation/DashboardAutomationButtons';
import { ROLE_LABELS, formatShortDate } from '../../utils/formatters';

export const ExporterDashboard: React.FC = () => {
  const {
    user,
    shipments,
    stakeholders,
    documents,
    tasks,
    activities,
    aiPlans,
    updateTaskStatus,
  } = useApp();

  const [selectedMapShipmentId, setSelectedMapShipmentId] = useState(
    shipments[0]?.id ?? ''
  );
  const trackedShipment =
    shipments.find((s) => s.id === selectedMapShipmentId) ?? shipments[0];
  const mapData = trackedShipment
    ? buildShipmentJourneyMapData(trackedShipment)
    : null;

  const exporterTasks = tasks.filter(
    (t) => t.status !== 'Completed' && (t.assignedRole === 'exporter' || t.priority === 'Urgent')
  );
  const flaggedDocs = documents.filter(
    (d) => d.reviewStatus === 'Needs Review' || d.reviewStatus === 'Rejected'
  );
  const planEntries = Object.values(aiPlans);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Exporter Operations Desk · ${user.company}`}
        title={`Good morning, ${user.name.split(' ')[0]}`}
        description="Initiate export consignments, monitor document readiness, and coordinate handoffs with forwarders, customs brokers, and shipping lines."
        actions={
          <>
            <DashboardAutomationButtons
              module="exporter_operations"
              category="shipment_update"
              action="run_exporter_automation"
              shipmentId={trackedShipment?.reference || trackedShipment?.id}
              missingFieldHint="shipmentId"
            />
            <Link
              to="/providers"
              className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2.5 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7] transition-colors"
            >
              Service Directory
            </Link>
            <Link
              to="/quotations"
              className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2.5 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7] transition-colors"
            >
              Compare Quotes
            </Link>
            <Link
              to="/shipments"
              className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2.5 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7] transition-colors"
            >
              View All Shipments
            </Link>
            <Link
              to="/shipments/new"
              className="inline-flex items-center gap-2 rounded-sm bg-[#D94E28] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#BD411F] active:scale-[0.98] transition-all"
            >
              <Plus className="h-4 w-4" />
              Create New Shipment
            </Link>
          </>
        }
      />

      {/* Horizontal Editorial KPI Ledger (1px borders, no generic cards) */}
      <div className="grid grid-cols-2 divide-y divide-[#DDD8D0] border border-[#DDD8D0] bg-white md:grid-cols-4 md:divide-x md:divide-y-0">
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Active Shipments
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {shipments.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            {shipments.filter((s) => s.status === 'Action Required').length} requiring attention
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Open Exporter Tasks
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {exporterTasks.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            {exporterTasks.filter((t) => t.priority === 'Urgent').length} urgent due this week
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Documents Validated
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {documents.filter((d) => d.reviewStatus === 'Approved' || d.reviewStatus === 'Validated').length}
            <span className="text-lg text-[#77736D]">/{documents.length}</span>
          </p>
          <p className="mt-1 text-xs text-[#B42318]">
            {flaggedDocs.length} flagged for correction
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Connected Partners
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {stakeholders.filter((s) => s.invitationStatus === 'Accepted').length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            {stakeholders.filter((s) => s.invitationStatus === 'Pending').length} pending invites
          </p>
        </div>
      </div>

      {/* Main Asymmetric Split: Shipments + AI Planning / Tasks & Documents */}
      <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
        <div className="xl:col-span-8 space-y-8">
          {/* Active Shipments */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Active Export Consignments
              </h2>
              <Link
                to="/shipments"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#D94E28] hover:underline"
              >
                Full shipment register <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            {shipments.length === 0 ? (
              <EmptyState
                title="No shipments yet"
                description="Create your first shipment to start managing your export logistics."
                action={
                  <Link
                    to="/shipments/new"
                    className="inline-flex items-center gap-2 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Create Shipment
                  </Link>
                }
              />
            ) : (
              <ShipmentTable
                shipments={shipments.slice(0, 5)}
                stakeholders={stakeholders}
                compact
              />
            )}
          </section>

          {/* Consignment Milestone Tracker */}
          {shipments[0] && (
            <section className="border border-[#DDD8D0] bg-white p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DDD8D0] pb-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                    Consignment Milestone Tracker
                  </p>
                  <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                    {shipments[0].reference} — {shipments[0].name}
                  </h2>
                </div>
                <Link
                  to={`/shipments/${shipments[0].id}`}
                  className="text-xs font-medium text-[#D94E28] hover:underline"
                >
                  Open Workspace
                </Link>
              </div>
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                {[
                  { label: 'Shipment Created', done: true },
                  {
                    label: 'Freight Forwarder Assigned',
                    done: stakeholders.some((s) => s.shipmentId === shipments[0].id && s.role === 'freight_forwarder'),
                  },
                  { label: 'Logistics Plan Confirmed', done: Boolean(aiPlans[shipments[0].id]) },
                  { label: 'Documentation', done: documents.some((d) => d.shipmentId === shipments[0].id) },
                  { label: 'Customs Clearance', done: shipments[0].status === 'Cleared' },
                  { label: 'Booking Confirmed', done: shipments[0].status === 'Booking Confirmed' || shipments[0].status === 'In Transit' || shipments[0].status === 'Cleared' },
                  { label: 'In Transit', done: shipments[0].status === 'In Transit' || shipments[0].status === 'Cleared' },
                  { label: 'Cleared / Delivered', done: shipments[0].status === 'Cleared' },
                ].map((st, idx) => (
                  <div
                    key={st.label}
                    className={`border p-3 text-xs ${
                      st.done
                        ? 'border-[#B8D6C1] bg-[#EEF5F0]'
                        : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#77736D]'
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono text-[10px]">
                      <span>0{idx + 1}</span>
                      {st.done && <CheckCircle2 className="h-3.5 w-3.5 text-[#1E5631]" />}
                    </div>
                    <p className="mt-1 font-medium text-[#1A1A1A] leading-snug">{st.label}</p>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Shipment Tracking Map */}
          {trackedShipment && mapData && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-medium text-[#57534E]">
                  Active Map Consignment:
                </span>
                <select
                  aria-label="Select shipment on tracking map"
                  value={trackedShipment.id}
                  onChange={(e) => setSelectedMapShipmentId(e.target.value)}
                  className="rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1 text-xs font-medium text-[#1A1A1A]"
                >
                  {shipments.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.reference} — {s.originPort} → {s.destinationPort}
                    </option>
                  ))}
                </select>
              </div>
              <LogiMap
                title={`Shipment Tracking Map — ${trackedShipment.reference}`}
                subtitle={`${trackedShipment.originLocation} → ${trackedShipment.originPort} → ${trackedShipment.destinationPort} → ${trackedShipment.destinationLocation}`}
                badgeText={`Progress: ${mapData.progressPercent}% (${trackedShipment.status})`}
                markers={mapData.markers}
                paths={mapData.paths}
                heightClass="h-[280px]"
                footerRight={`ETA: ${formatShortDate(trackedShipment.expectedArrival)}`}
              />
            </div>
          )}

          {/* AI Planning Recommendations */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-4">
              <div className="flex items-center gap-2">
                <Compass className="h-4 w-4 text-[#D94E28]" />
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  AI Planning Recommendations
                </h2>
              </div>
              {shipments[0] && (
                <Link
                  to={`/shipments/${shipments[0].id}/planning`}
                  className="text-xs font-medium text-[#1A1A1A] hover:text-[#D94E28] underline underline-offset-4"
                >
                  View approved routes
                </Link>
              )}
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {planEntries.length === 0 && (
                <p className="p-5 text-xs text-[#77736D]">
                  No logistics plans generated yet. Create a shipment to view corridor and port analysis.
                </p>
              )}
              {planEntries.map((plan) => {
                const shp = shipments.find((s) => s.id === plan.shipmentId);
                const topRoute = plan.routes.find((r) => r.recommended) ?? plan.routes[0];
                return (
                  <div
                    key={plan.shipmentId}
                    className="flex flex-col gap-3 p-5 md:flex-row md:items-center md:justify-between"
                  >
                    <div className="space-y-1 max-w-xl">
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-mono font-semibold text-[#D94E28]">
                          {shp?.reference}
                        </span>
                        <span className="text-[#77736D]">·</span>
                        <span className="font-medium text-[#1A1A1A]">{shp?.name}</span>
                      </div>
                      <p className="text-sm font-medium text-[#1A1A1A]">
                        {plan.planningSummary.headline}
                      </p>
                      <p className="text-xs text-[#57534E]">
                        Recommended corridor: {topRoute?.corridor} ({topRoute?.transitDays} days ·{' '}
                        {topRoute?.estimatedCostIndex})
                      </p>
                    </div>
                    <Link
                      to={`/shipments/${plan.shipmentId}/planning`}
                      className="shrink-0 rounded-sm border border-[#1A1A1A] bg-white px-3.5 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white transition-colors"
                    >
                      View Approved Plan
                    </Link>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Recent Activity */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Recent Operational Activity
              </h2>
              <Link
                to="/timeline"
                className="text-xs font-medium text-[#D94E28] hover:underline"
              >
                Full timeline
              </Link>
            </div>
            {activities.length === 0 ? (
              <div className="border border-[#DDD8D0] bg-white p-5 text-xs text-[#77736D]">
                No shipment activity yet. Actions on shipments, documents, and providers will be logged here.
              </div>
            ) : (
              <ActivityTimeline events={activities.slice(0, 4)} />
            )}
          </section>
        </div>

        {/* Right Rail: Pending Tasks, Document Status, Stakeholder Collaboration */}
        <div className="xl:col-span-4 space-y-6">
          {/* Pending Tasks */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Pending Tasks
              </h3>
              <Link to="/tasks" className="text-xs font-medium text-[#D94E28] hover:underline">
                Manage ({exporterTasks.length})
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {exporterTasks.length === 0 && (
                <p className="p-4 text-xs text-[#77736D]">No pending tasks yet.</p>
              )}
              {exporterTasks.map((task) => (
                <div key={task.id} className="p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-[#77736D]">
                      {task.shipmentRef}
                    </span>
                    <StatusBadge status={task.priority} />
                  </div>
                  <p className="text-sm font-medium text-[#1A1A1A]">{task.title}</p>
                  <div className="flex items-center justify-between text-xs text-[#77736D]">
                    <span>Due {formatShortDate(task.dueDate)}</span>
                    <button
                      type="button"
                      onClick={() => updateTaskStatus(task.id, 'Completed')}
                      className="font-medium text-[#1E5631] hover:underline"
                    >
                      Mark Done
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Document Status Overview */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Document Status
              </h3>
              <Link to="/documents" className="text-xs font-medium text-[#D94E28] hover:underline">
                Document Centre
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {documents.length === 0 && (
                <p className="p-4 text-xs text-[#77736D]">No documents uploaded yet.</p>
              )}
              {documents.slice(0, 4).map((doc) => (
                <Link
                  key={doc.id}
                  to={`/documents/${doc.id}`}
                  className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-[#FAF8F5] transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-[#1A1A1A] truncate">
                      {doc.name}
                    </p>
                    <p className="text-[11px] text-[#77736D]">
                      {doc.shipmentRef} · {doc.type}
                    </p>
                  </div>
                  <StatusBadge status={doc.reviewStatus} />
                </Link>
              ))}
              {flaggedDocs.length > 0 && (
                <div className="flex items-center gap-2 bg-[#FDF4ED] px-4 py-2.5 text-xs text-[#9A3412]">
                  <FileWarning className="h-4 w-4 shrink-0" />
                  <span>{flaggedDocs.length} document(s) need field correction.</span>
                </div>
              )}
            </div>
          </section>

          {/* Stakeholder Collaboration Overview */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <div className="flex items-center gap-2">
                <Users className="h-4 w-4 text-[#77736D]" />
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Stakeholder Handoffs
                </h3>
              </div>
              <Link
                to="/collaboration"
                className="text-xs font-medium text-[#D94E28] hover:underline"
              >
                Directory
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {stakeholders.length === 0 && (
                <p className="p-4 text-xs text-[#77736D]">
                  No assigned providers yet. Browse the Service Provider Directory to send requests.
                </p>
              )}
              {stakeholders.slice(0, 4).map((stk) => (
                <div
                  key={stk.id}
                  className="flex items-center justify-between gap-2 px-4 py-3 text-xs"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-[#1A1A1A] truncate">{stk.company}</p>
                    <p className="text-[11px] text-[#77736D]">
                      {ROLE_LABELS[stk.role]} · {stk.name}
                    </p>
                  </div>
                  <StatusBadge status={stk.invitationStatus} />
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
