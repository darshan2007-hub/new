import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, ArrowRight, CheckCircle2, Clock, Truck } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { StatusBadge } from '../../components/common/StatusBadge';
import { ActivityTimeline } from '../../components/timeline/ActivityTimeline';
import { DashboardAutomationButtons } from '../../components/automation/DashboardAutomationButtons';
import { TransportStage } from '../../types';
import { formatShortDate } from '../../utils/formatters';

const STAGES: TransportStage[] = [
  'Assignment Received',
  'Assignment Accepted',
  'Vehicle Dispatched',
  'Cargo Picked Up',
  'In Transit',
  'Reached Port',
  'Cargo Delivered',
];

export const TransporterDashboard: React.FC = () => {
  const { user, transportAssignments, tasks, alerts, activities } = useApp();

  const upcomingPickups = transportAssignments.filter(
    (a) => a.stage === 'Assignment Received' || a.stage === 'Assignment Accepted'
  );
  const inTransit = transportAssignments.filter(
    (a) =>
      a.stage === 'Vehicle Dispatched' ||
      a.stage === 'Cargo Picked Up' ||
      a.stage === 'In Transit' ||
      a.stage === 'Reached Port'
  );
  const completedDeliveries = transportAssignments.filter(
    (a) => a.stage === 'Cargo Delivered'
  );
  const activeTrip = inTransit[0] ?? transportAssignments[0];
  const activeStageIdx = activeTrip ? STAGES.indexOf(activeTrip.stage) : 0;

  const transporterTasks = tasks.filter(
    (t) => t.status !== 'Completed' && (t.assignedRole === 'transporter' || t.assignedRole === 'freight_forwarder')
  );
  const transportAlerts = alerts.filter((a) => !a.resolved);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Transporter Operations Desk · ${user.company}`}
        title="Transport Operations"
        description="Manage assigned cargo movements, vehicle dispatches, port gate-in slots, and delivery updates."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <DashboardAutomationButtons
              module="transporter_dispatch"
              category="transport_dispatch"
              action="run_transporter_automation"
              shipmentId={activeTrip?.shipmentRef}
              missingFieldHint="shipmentId"
            />
            <Link
              to="/assignments"
              className="inline-flex items-center gap-2 rounded-sm bg-[#D94E28] px-4 py-2 text-xs font-medium text-white hover:bg-[#BD411F]"
            >
              <Truck className="h-3.5 w-3.5" />
              View Assignments
            </Link>
          </div>
        }
      />

      {/* KPI Strip */}
      <div className="grid grid-cols-2 divide-y divide-[#DDD8D0] border border-[#DDD8D0] bg-white md:grid-cols-4 md:divide-x md:divide-y-0">
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Assigned Shipments
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {transportAssignments.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Total haulage orders</p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Upcoming Pickups
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#D94E28]">
            {upcomingPickups.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Scheduled dispatch</p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            In Transit
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1A1A1A]">
            {inTransit.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">Active corridor legs</p>
        </div>
        <div className="p-5">
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
            Completed Deliveries
          </p>
          <p className="mt-2 font-serif text-3xl font-semibold tabular-nums text-[#1E5631]">
            {completedDeliveries.length}
          </p>
          <p className="mt-1 text-xs text-[#77736D]">POD verified</p>
        </div>
      </div>

      {/* Active Transport 7-Stage Visual Tracker */}
      {activeTrip && (
        <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#DDD8D0] pb-4">
            <div>
              <span className="font-mono text-xs font-semibold text-[#D94E28]">
                {activeTrip.assignmentCode} · {activeTrip.shipmentRef}
              </span>
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A] mt-0.5">
                Active Transport — {activeTrip.cargoDescription}
              </h2>
              <p className="text-xs text-[#57534E] mt-1">
                {activeTrip.pickupLocation} → {activeTrip.deliveryLocation} · Vehicle {activeTrip.vehicleNumber} ({activeTrip.driverName})
              </p>
            </div>
            <Link
              to="/transport-updates"
              className="rounded-sm bg-[#1A1A1A] px-4 py-2 text-xs font-medium text-white hover:bg-[#D94E28] transition-colors"
            >
              Update Transport Stage
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            {STAGES.map((st, idx) => {
              const done = idx < activeStageIdx;
              const current = idx === activeStageIdx;
              return (
                <div
                  key={st}
                  className={`border p-3 text-xs ${
                    current
                      ? 'border-[#D94E28] bg-[#FDF4ED]'
                      : done
                        ? 'border-[#B8D6C1] bg-[#EEF5F0]'
                        : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#77736D]'
                  }`}
                >
                  <div className="flex items-center justify-between text-[10px] font-mono">
                    <span>0{idx + 1}</span>
                    {done && <CheckCircle2 className="h-3.5 w-3.5 text-[#1E5631]" />}
                  </div>
                  <p className="mt-1.5 font-medium text-[#1A1A1A] leading-snug">{st}</p>
                </div>
              );
            })}
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 gap-8 xl:grid-cols-12">
        <div className="xl:col-span-8 space-y-8">
          {/* Assigned Shipments Table */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Assigned Shipments
              </h2>
              <Link to="/assignments" className="text-xs font-medium text-[#D94E28] hover:underline">
                Manage all assignments
              </Link>
            </div>
            <div className="overflow-x-auto border border-[#DDD8D0] bg-white">
              {transportAssignments.length === 0 ? (
                <p className="p-8 text-center text-xs text-[#77736D]">
                  No assigned pickups or deliveries yet. Transport requests from exporters and forwarders will appear here.
                </p>
              ) : (
              <table className="w-full min-w-[780px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-[#DDD8D0] bg-[#F0EDE7]/70 text-[11px] font-semibold uppercase tracking-wider text-[#77736D]">
                    <th className="px-4 py-3">Assignment / Ref</th>
                    <th className="px-4 py-3">Exporter</th>
                    <th className="px-4 py-3">Pickup → Delivery</th>
                    <th className="px-4 py-3">Pickup Date</th>
                    <th className="px-4 py-3">Vehicle & Driver</th>
                    <th className="px-4 py-3">Stage</th>
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDD8D0]">
                  {transportAssignments.map((a) => (
                    <tr key={a.id} className="hover:bg-[#FAF8F5]">
                      <td className="px-4 py-3.5">
                        <p className="font-mono text-xs font-semibold text-[#D94E28]">
                          {a.assignmentCode}
                        </p>
                        <p className="font-mono text-[11px] text-[#77736D]">{a.shipmentRef}</p>
                      </td>
                      <td className="px-4 py-3.5 text-xs text-[#1A1A1A]">{a.exporter}</td>
                      <td className="px-4 py-3.5 text-xs text-[#57534E]">
                        <p className="font-medium text-[#1A1A1A]">{a.pickupLocation}</p>
                        <p className="text-[11px] text-[#77736D]">→ {a.deliveryLocation}</p>
                      </td>
                      <td className="px-4 py-3.5 text-xs tabular-nums">
                        {formatShortDate(a.pickupDate)}
                      </td>
                      <td className="px-4 py-3.5 text-xs">
                        <p className="font-mono font-medium text-[#1A1A1A]">{a.vehicleNumber}</p>
                        <p className="text-[11px] text-[#77736D]">{a.driverName}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge status={a.stage} />
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Link
                          to={`/shipments/${a.shipmentId}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-[#1A1A1A] hover:text-[#D94E28]"
                        >
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              )}
            </div>
          </section>

          {/* Activity Log */}
          <section className="space-y-3">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Corridor & Dispatch Timeline
            </h2>
            <ActivityTimeline events={activities.slice(0, 4)} />
          </section>
        </div>

        {/* Right Rail: Today's Schedule, Pending Tasks, Operational Alerts */}
        <div className="xl:col-span-4 space-y-6">
          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center gap-2 border-b border-[#DDD8D0] px-5 py-3.5">
              <Clock className="h-4 w-4 text-[#D94E28]" />
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Today&apos;s Transport Schedule
              </h3>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {transportAssignments.map((a) => (
                <div key={a.id} className="p-4 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-[#D94E28]">
                      {a.scheduleTime} · {a.shipmentRef}
                    </span>
                    <StatusBadge status={a.decision} />
                  </div>
                  <p className="font-medium text-[#1A1A1A]">
                    {a.pickupLocation} → {a.deliveryLocation}
                  </p>
                  <p className="text-[11px] text-[#77736D]">
                    Driver: {a.driverName} · Reg: {a.vehicleNumber}
                  </p>
                </div>
              ))}
            </div>
          </section>

          <section className="border border-[#DDD8D0] bg-white">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] px-5 py-3.5">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                Pending Transport Tasks
              </h3>
              <Link to="/tasks" className="text-xs font-medium text-[#D94E28] hover:underline">
                Tasks
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {transporterTasks.slice(0, 4).map((t) => (
                <div key={t.id} className="p-4 text-xs space-y-1">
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
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-[#D94E28]" />
                <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                  Operational Alerts
                </h3>
              </div>
              <Link to="/alerts" className="text-xs font-medium text-[#D94E28] hover:underline">
                All
              </Link>
            </div>
            <div className="divide-y divide-[#DDD8D0]">
              {transportAlerts.slice(0, 3).map((al) => (
                <div key={al.id} className="p-4 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[#77736D]">{al.shipmentRef}</span>
                    <StatusBadge status={al.severity} />
                  </div>
                  <p className="font-medium text-[#1A1A1A]">{al.title}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
