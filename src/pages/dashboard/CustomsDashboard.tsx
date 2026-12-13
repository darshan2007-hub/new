import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowRight, CheckCircle2, FileCheck2, ShieldCheck } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { ActivityTimeline } from '../../components/timeline/ActivityTimeline';
import { LogiMap } from '../../components/maps/LogiMap';
import { buildCustomsPortMapData } from '../../data/mapLocations';
import { DashboardAutomationButtons } from '../../components/automation/DashboardAutomationButtons';
import { formatShortDate } from '../../utils/formatters';

export const CustomsDashboard: React.FC = () => {
  const { user, shipments, documents, tasks, activities, updateDocumentStatus } = useApp();

  const reviewQueue = documents.filter(
    (d) =>
      d.reviewStatus === 'Needs Review' ||
      d.reviewStatus === 'Rejected' ||
      d.reviewStatus === 'Extracted' ||
      d.reviewStatus === 'Uploaded'
  );
  const customsTasks = tasks.filter(
    (t) => t.status !== 'Completed' && (t.assignedRole === 'customs' || t.status === 'Under Review')
  );

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Customs & Trade Compliance Desk · ${user.company}`}
        title="Clearance & Document Verification"
        description="Inspect commercial declarations, validate HS codes and origin certificates, and resolve compliance exceptions prior to vessel arrival."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <DashboardAutomationButtons
              module="customs_clearance"
              category="customs_clearance"
              action="run_customs_automation"
              shipmentId={shipments[0]?.reference || shipments[0]?.id}
              missingFieldHint="shipmentId"
            />
            <Link
              to="/clearance"
              className="rounded-sm border border-[#DDD8D0] bg-white px-4 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
            >
              Clearance Management
            </Link>
            <Link
              to="/documents"
              className="rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
            >
              Open Document Review
            </Link>
          </div>
        }
      />

      {/* Customs Summary Strip */}
      <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-4 py-2.5 text-xs text-[#4F4B45]">
        <strong>Manual Entry Notice:</strong> Customs status is entered manually in this prototype. Live ICEGATE integration is on the roadmap, subject to approved access.
      </div>
      <div className="grid grid-cols-2 divide-y divide-[#DDD8D0] border border-[#DDD8D0] bg-white md:grid-cols-4 md:divide-x md:divide-y-0">
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Assigned Shipments
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {shipments.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            {shipments.filter((s) => s.status === 'Customs Review').length} active clearance
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Submitted Documents
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {documents.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Across active corridors</p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Requiring Review
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#D94E28]">
            {reviewQueue.length}
          </p>
          <p className="mt-1 text-xs text-[#B42318]">
            {documents.filter((d) => d.validationStatus === 'Issues Found').length} validation issues
          </p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Cleared / Approved
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1E5631]">
            {documents.filter((d) => d.reviewStatus === 'Approved' || d.reviewStatus === 'Validated').length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Ready for entry release</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
        <div className="xl:col-span-8 space-y-8">
          {/* 7-Stage Clearance Overview */}
          <section className="border border-[#DDD8D0] bg-white p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-3">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
                  {shipments[0]
                    ? `Customs Clearance Pipeline · ${shipments[0].reference}`
                    : 'Customs Clearance Pipeline'}
                </p>
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Clearance Overview
                </h2>
              </div>
              <Link to="/clearance" className="text-xs font-medium text-[#D94E28] hover:underline">
                Manage declarations
              </Link>
            </div>
            {!shipments[0] ? (
              <p className="py-4 text-xs text-[#77736D]">
                No assigned clearance requests yet. Shipments assigned to your customs brokerage will track here.
              </p>
            ) : (
              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
                {[
                  { label: 'Documents Received', done: documents.some((d) => d.shipmentId === shipments[0].id) },
                  { label: 'Document Verification', done: documents.some((d) => d.shipmentId === shipments[0].id && (d.reviewStatus === 'Approved' || d.reviewStatus === 'Validated')) },
                  { label: 'Declaration Prepared', done: shipments[0].status === 'Customs Review' || shipments[0].status === 'Cleared' },
                  { label: 'Customs Submission', done: shipments[0].status === 'Customs Review' || shipments[0].status === 'Cleared' },
                  { label: 'Customs Examination', done: shipments[0].status === 'Cleared' },
                  { label: 'Regulatory Release', done: shipments[0].status === 'Cleared' },
                  { label: 'Customs Cleared', done: shipments[0].status === 'Cleared' },
                ].map((st, idx) => (
                  <div
                    key={st.label}
                    className={`border p-2.5 text-[11px] ${
                      st.done
                        ? 'border-[#B8D6C1] bg-[#EEF5F0]'
                        : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#77736D]'
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono text-[10px]">
                      <span>0{idx + 1}</span>
                      {st.done && <CheckCircle2 className="h-3 w-3 text-[#1E5631]" />}
                    </div>
                    <p className="mt-1 font-medium text-[#1A1A1A] leading-snug">{st.label}</p>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Documents Requiring Review */}
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-4">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-[#D94E28]" />
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Documents Requiring Review
                </h2>
              </div>
              <span className="text-xs text-[#77736D]">
                Click Inspect for side-by-side field verification
              </span>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {reviewQueue.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-col gap-3 p-5 md:flex-row md:items-center md:justify-between"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-[#1A1A1A]">
                        {doc.shipmentRef}
                      </span>
                      <StatusBadge status={doc.reviewStatus} />
                      <StatusBadge status={doc.validationStatus} />
                    </div>
                    <p className="text-sm font-medium text-[#1A1A1A]">{doc.name}</p>
                    {doc.errors.length > 0 ? (
                      <p className="text-xs text-[#B42318]">{doc.errors[0]}</p>
                    ) : (
                      <p className="text-xs text-[#77736D]">
                        Uploaded by {doc.uploadedBy} on {doc.uploadDate}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => updateDocumentStatus(doc.id, 'Approved')}
                      className="rounded-sm border border-[#B8D6C1] bg-[#EEF5F0] px-3 py-1.5 text-xs font-medium text-[#1E5631] hover:bg-[#dcecdf]"
                    >
                      Quick Approve
                    </button>
                    <Link
                      to={`/documents/${doc.id}`}
                      className="rounded-sm border border-[#1A1A1A] bg-white px-3 py-1.5 text-xs font-medium text-[#1A1A1A] hover:bg-[#1A1A1A] hover:text-white transition-colors"
                    >
                      Inspect & Correct
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Submitted Documents & Validation Table */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Submitted Declarations & Validation Status
            </h2>
            <div className="overflow-x-auto border border-[#DDD8D0] bg-white">
              <table className="w-full min-w-[640px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-[#DDD8D0] bg-[#F0EDE7]/70 text-[11px] font-semibold uppercase tracking-wider text-[#77736D]">
                    <th className="px-4 py-3">Document</th>
                    <th className="px-4 py-3">Shipment</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">Validation</th>
                    <th className="px-4 py-3">Review Status</th>
                    <th className="px-4 py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDD8D0]">
                  {documents.map((doc) => (
                    <tr key={doc.id} className="hover:bg-[#FAF8F5]">
                      <td className="px-4 py-3 font-medium text-[#1A1A1A]">{doc.name}</td>
                      <td className="px-4 py-3 font-mono text-xs">{doc.shipmentRef}</td>
                      <td className="px-4 py-3 text-xs text-[#57534E]">{doc.type}</td>
                      <td className="px-4 py-3">
                        <StatusBadge status={doc.validationStatus} />
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={doc.reviewStatus} />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Link
                          to={`/documents/${doc.id}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-[#D94E28] hover:underline"
                        >
                          Review <ArrowRight className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Shipment Activities */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Customs & Compliance Activity
            </h2>
            <ActivityTimeline events={activities.slice(0, 4)} />
          </section>
        </div>

        {/* Right Rail: Assigned Shipments & Pending Tasks */}
        <div className="xl:col-span-4 space-y-6">
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center gap-2 border-b border-[#DDD8D0] px-5 py-3.5">
              <ShieldCheck className="h-4 w-4 text-[#D94E28]" />
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Clearance Docket
              </h3>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {shipments.slice(0, 4).map((shp) => (
                <Link
                  key={shp.id}
                  to={`/shipments/${shp.id}`}
                  className="block px-4 py-3 hover:bg-[#FAF8F5] transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-semibold text-[#1A1A1A]">
                      {shp.reference}
                    </span>
                    <StatusBadge status={shp.status} />
                  </div>
                  <p className="mt-1 text-xs font-medium text-[#1A1A1A]">{shp.name}</p>
                  <p className="mt-0.5 text-[11px] text-[#77736D]">
                    HS {shp.hsCode} · {shp.destinationPort}
                  </p>
                </Link>
              ))}
            </div>
          </section>

          {/* Compact Port Location Map (keeping Document Review & Clearance primary) */}
          {shipments[0] &&
            (() => {
              const cusMap = buildCustomsPortMapData(shipments[0]);
              return (
                <LogiMap
                  title={`Port & Clearance Map — ${shipments[0].reference}`}
                  subtitle={`${shipments[0].originPort} → ${shipments[0].destinationPort}`}
                  markers={cusMap.markers}
                  paths={cusMap.paths}
                  heightClass="h-[220px]"
                  footerRight={`Decl: ${shipments[0].customsDeclarationNo ?? 'Active'}`}
                />
              );
            })()}

          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <div className="flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-[#77736D]" />
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Pending Customs Tasks
                </h3>
              </div>
              <Link to="/tasks" className="text-xs font-medium text-[#D94E28] hover:underline">
                All tasks
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {customsTasks.map((t) => (
                <div key={t.id} className="p-4 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[#77736D]">{t.shipmentRef}</span>
                    <StatusBadge status={t.status} />
                  </div>
                  <p className="font-medium text-[#1A1A1A]">{t.title}</p>
                  <p className="text-[11px] text-[#77736D]">Due {formatShortDate(t.dueDate)}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
