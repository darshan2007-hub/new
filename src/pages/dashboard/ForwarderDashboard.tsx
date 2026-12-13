import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Compass, FileSpreadsheet, Package, Scale } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { ShipmentTable } from '../../components/shipments/ShipmentTable';
import { StatusBadge } from '../../components/common/StatusBadge';
import { ActivityTimeline } from '../../components/timeline/ActivityTimeline';
import { DashboardAutomationButtons } from '../../components/automation/DashboardAutomationButtons';
import { FreightQuotation } from '../../types';
import { formatShortDate, formatVolume, formatWeight } from '../../utils/formatters';

export const ForwarderDashboard: React.FC = () => {
  const {
    user,
    shipments,
    stakeholders,
    documents,
    tasks,
    activities,
    aiPlans,
    quotations,
    updateQuotation,
  } = useApp();

  const [quoteTarget, setQuoteTarget] = useState<FreightQuotation | null>(null);
  const [quoteCost, setQuoteCost] = useState('');
  const [quoteDays, setQuoteDays] = useState('23');
  const [quoteNotes, setQuoteNotes] = useState('');

  const openQuoteModal = (q: FreightQuotation) => {
    setQuoteTarget(q);
    setQuoteCost(q.estimatedCost);
    setQuoteDays(String(q.transitDays));
    setQuoteNotes(q.notes);
  };

  const totalWeight = shipments.reduce((sum, s) => sum + s.weightKg, 0);
  const totalVolume = shipments.reduce((sum, s) => sum + s.volumeCbm, 0);
  const forwarderTasks = tasks.filter(
    (t) => t.status !== 'Completed' && (t.assignedRole === 'freight_forwarder' || t.status === 'Pending')
  );
  const recommendedPartners = Object.values(aiPlans).flatMap((p) => p.partners).slice(0, 4);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Freight Forwarder Desk · ${user.company}`}
        title="Corridor & Consolidation Operations"
        description="Coordinate carrier bookings, port drayage, cargo consolidation, and document readiness across assigned export shipments."
        actions={
          <>
            <DashboardAutomationButtons
              module="forwarder_coordination"
              category="booking_coordination"
              action="run_forwarder_automation"
              shipmentId={shipments[0]?.reference || shipments[0]?.id}
              missingFieldHint="shipmentId"
            />
            <Link
              to="/service-requests"
              className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
            >
              Service Requests
            </Link>
            <Link
              to="/planning"
              className="inline-flex items-center gap-2 rounded-sm border border-[#DDD8D0] bg-white px-4 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
            >
              <Compass className="h-3.5 w-3.5 text-[#D94E28]" />
              Open Route Planner
            </Link>
            <Link
              to="/partners"
              className="rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
            >
              Manage Partners
            </Link>
          </>
        }
      />

      {/* Forwarder Cargo & Corridor Summary Strip */}
      <div className="grid grid-cols-2 divide-y divide-[#DDD8D0] border border-[#DDD8D0] bg-white md:grid-cols-4 md:divide-x md:divide-y-0">
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Assigned Shipments
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {shipments.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            {shipments.filter((s) => s.transportMode === 'Sea Freight').length} Sea ·{' '}
            {shipments.filter((s) => s.transportMode !== 'Sea Freight').length} Air/Multimodal
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Gross Cargo Load
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {(totalWeight / 1000).toFixed(1)}t
          </p>
          <p className="mt-1 text-xs text-[#77736D] tabular-nums">
            {formatWeight(totalWeight)} · {formatVolume(totalVolume)}
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Logistics Plans Active
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {Object.keys(aiPlans).length}
          </p>
          <p className="mt-1 text-xs text-[#1E5631]">Corridor & port options scored</p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Forwarder Tasks Open
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {forwarderTasks.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Operational items awaiting action</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
        <div className="xl:col-span-8 space-y-8">
          {/* Assigned Shipments */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Assigned Shipments
              </h2>
              <Link
                to="/shipments"
                className="inline-flex items-center gap-1 text-xs font-medium text-[#D94E28] hover:underline"
              >
                All shipments <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <ShipmentTable shipments={shipments} stakeholders={stakeholders} compact />
          </section>

          {/* Cargo Information Breakdown */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-4">
              <div className="flex items-center gap-2">
                <Package className="h-4 w-4 text-[#D94E28]" />
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Cargo & Packaging Overview
                </h2>
              </div>
              <span className="text-xs text-[#77736D]">Pre-gate consolidation check</span>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {shipments.length === 0 && (
                <p className="p-5 text-xs text-[#77736D]">
                  No assigned shipments yet. Incoming freight requests and active files will appear here.
                </p>
              )}
              {shipments.slice(0, 4).map((shp) => (
                <div
                  key={shp.id}
                  className="grid grid-cols-1 gap-3 px-5 py-3.5 sm:grid-cols-12 sm:items-center"
                >
                  <div className="sm:col-span-5">
                    <Link
                      to={`/shipments/${shp.id}`}
                      className="font-mono text-xs font-semibold text-[#D94E28] hover:underline"
                    >
                      {shp.reference}
                    </Link>
                    <p className="text-sm font-medium text-[#1A1A1A]">{shp.packagingType}</p>
                    <p className="text-xs text-[#77736D]">{shp.quantity}</p>
                  </div>
                  <div className="sm:col-span-4 text-xs text-[#57534E]">
                    <p className="flex items-center gap-1 font-medium text-[#1A1A1A] tabular-nums">
                      <Scale className="h-3.5 w-3.5 text-[#77736D]" />
                      {formatWeight(shp.weightKg)} / {formatVolume(shp.volumeCbm)}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#77736D]">
                      {shp.specialRequirements[0] ?? 'Standard handling'}
                    </p>
                  </div>
                  <div className="sm:col-span-3 sm:text-right">
                    <StatusBadge status={shp.status} />
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Pending Quotations */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-4">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-4 w-4 text-[#D94E28]" />
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Pending Freight Quotations
                </h2>
              </div>
              <span className="text-xs text-[#77736D]">
                {quotations.filter((q) => q.status !== 'Sent').length} awaiting send
              </span>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {quotations.length === 0 && (
                <p className="p-5 text-xs text-[#77736D]">
                  No quotation requests yet. Check Service Requests to submit new freight quotations.
                </p>
              )}
              {quotations.map((q) => (
                <div
                  key={q.id}
                  className="p-5 flex flex-col gap-3 md:flex-row md:items-center md:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono font-semibold text-[#D94E28]">
                        {q.shipmentRef}
                      </span>
                      <StatusBadge status={q.status} />
                    </div>
                    <p className="text-sm font-medium text-[#1A1A1A]">
                      {q.exporterName} — {q.cargoType}
                    </p>
                    <p className="text-xs text-[#57534E]">
                      {q.origin} → {q.destination} · {formatWeight(q.weightKg)} · Est. {q.estimatedCost} ({q.transitDays}d)
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => openQuoteModal(q)}
                      className="rounded-sm border border-[#DDD8D0] bg-white px-3 py-1.5 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
                    >
                      Prepare Quotation
                    </button>
                    <button
                      type="button"
                      onClick={() => updateQuotation(q.id, { status: 'Sent' })}
                      className="rounded-sm bg-[#D94E28] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#BD411F]"
                    >
                      Send Quotation
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Recent Activities */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Corridor Activity Log
            </h2>
            {activities.length === 0 ? (
              <div className="border border-[#DDD8D0] bg-white p-5 text-xs text-[#77736D]">
                No corridor activity logged yet.
              </div>
            ) : (
              <ActivityTimeline events={activities.slice(0, 4)} />
            )}
          </section>
        </div>

        {/* Right Column: Logistics Planning, Recommended Partners, Pending Tasks, Docs */}
        <div className="xl:col-span-4 space-y-6">
          <section className="border border-[#DDD8D0] bg-white p-5 space-y-3">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-3">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Logistics Planning Status
              </h3>
              <Link to="/planning" className="text-xs font-medium text-[#D94E28] hover:underline">
                Open Planner
              </Link>
            </div>
            {Object.values(aiPlans).length === 0 && (
              <p className="text-xs text-[#77736D]">No route plans generated yet.</p>
            )}
            {Object.values(aiPlans).map((plan) => {
              const shp = shipments.find((s) => s.id === plan.shipmentId);
              return (
                <div key={plan.shipmentId} className="border border-[#DDD8D0] bg-[#FAF8F5] p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-semibold text-[#1A1A1A]">
                      {shp?.reference}
                    </span>
                    <span className="text-[11px] text-[#77736D]">
                      {plan.routes.length} routes scored
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-[#57534E]">
                    {plan.planningSummary.recommendedStrategy}
                  </p>
                </div>
              );
            })}
          </section>

          <section className="border border-[#DDD8D0] bg-white">
            <div className="border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Recommended Partners
              </h3>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {recommendedPartners.length === 0 && (
                <p className="px-4 py-3 text-xs text-[#77736D]">
                  Visit Partner Management or Service Directory to view registered providers.
                </p>
              )}
              {recommendedPartners.map((partner) => (
                <div key={partner.id} className="px-4 py-3 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-[#1A1A1A]">{partner.company}</span>
                    <span className="font-semibold text-[#1E5631] tabular-nums">
                      {partner.onTimeRate}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#77736D]">{partner.activeCapacity}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Pending Tasks
              </h3>
              <Link to="/tasks" className="text-xs font-medium text-[#D94E28] hover:underline">
                View all
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {forwarderTasks.length === 0 && (
                <p className="px-4 py-3 text-xs text-[#77736D]">No pending tasks.</p>
              )}
              {forwarderTasks.slice(0, 4).map((t) => (
                <div key={t.id} className="px-4 py-3 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[#77736D]">{t.shipmentRef}</span>
                    <StatusBadge status={t.priority} />
                  </div>
                  <p className="font-medium text-[#1A1A1A]">{t.title}</p>
                  <p className="text-[11px] text-[#77736D]">Due {formatShortDate(t.dueDate)}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Document Overview
              </h3>
              <Link to="/documents" className="text-xs font-medium text-[#D94E28] hover:underline">
                Upload
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {documents.length === 0 && (
                <p className="px-4 py-3 text-xs text-[#77736D]">No documents uploaded yet.</p>
              )}
              {documents.slice(0, 4).map((d) => (
                <Link
                  key={d.id}
                  to={`/documents/${d.id}`}
                  className="flex items-center justify-between px-4 py-2.5 text-xs hover:bg-[#FAF8F5]"
                >
                  <span className="truncate font-medium text-[#1A1A1A] max-w-[180px]">
                    {d.type}
                  </span>
                  <StatusBadge status={d.reviewStatus} />
                </Link>
              ))}
            </div>
          </section>
        </div>
      </div>

      {quoteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-[#1A1A1A]/45" onClick={() => setQuoteTarget(null)} />
          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateQuotation(quoteTarget.id, {
                estimatedCost: quoteCost,
                transitDays: Number(quoteDays) || quoteTarget.transitDays,
                notes: quoteNotes,
                status: 'Prepared',
              });
              setQuoteTarget(null);
            }}
            className="relative z-10 w-full max-w-md border border-[#DDD8D0] bg-[#FAF8F5] p-6 space-y-4"
          >
            <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Prepare Quotation — {quoteTarget.shipmentRef}
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium mb-1">Estimated Freight</label>
                <input
                  type="text"
                  required
                  value={quoteCost}
                  onChange={(e) => setQuoteCost(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-white px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Transit Days</label>
                <input
                  type="number"
                  required
                  value={quoteDays}
                  onChange={(e) => setQuoteDays(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-white px-3 py-2 text-xs"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Quotation Notes</label>
              <textarea
                rows={3}
                value={quoteNotes}
                onChange={(e) => setQuoteNotes(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-white p-2.5 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setQuoteTarget(null)}
                className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2 text-xs font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white"
              >
                Save Quotation
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
