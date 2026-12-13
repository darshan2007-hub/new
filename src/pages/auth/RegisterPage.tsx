import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Check } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { ShipmentTransportMode, StakeholderRole } from '../../types';
import { ROLE_DESCRIPTIONS, ROLE_LABELS } from '../../utils/formatters';

const ROLE_OPTIONS: StakeholderRole[] = [
  'exporter',
  'freight_forwarder',
  'transporter',
  'customs',
];

const PUBLIC_ROLE_DESCRIPTIONS: Record<'exporter' | 'freight_forwarder' | 'transporter' | 'customs', string> = {
  exporter:
    'Initiates export shipments, manages cargo information, uploads commercial documents and coordinates logistics.',
  freight_forwarder:
    'Coordinates shipment planning, freight quotations, customs, transportation and logistics partners.',
  transporter:
    'Manages cargo pickup, vehicle allocation, transportation and delivery confirmation.',
  customs:
    'Handles export customs clearance, Shipping Bill filing, document review, and recording Let Export Order (LEO).',
};

const ROLE_DASHBOARD: Record<StakeholderRole, string> = {
  exporter: '/dashboard/exporter',
  freight_forwarder: '/dashboard/forwarder',
  transporter: '/dashboard/transporter',
  customs: '/dashboard/customs',
  shipping_liner: '/dashboard/liner',
  warehouse: '/dashboard/warehouse',
  airline: '/dashboard/airline',
  ground_handler: '/dashboard/ground-handler',
  destination_agent: '/dashboard/destination',
  importer: '/dashboard/destination',
  admin: '/admin/verification',
};

export const RegisterPage: React.FC = () => {
  const { register } = useApp();
  const navigate = useNavigate();

  const [role, setRole] = useState<StakeholderRole>('exporter');
  const [name, setName] = useState('');
  const [title, setTitle] = useState('');
  const [company, setCompany] = useState('');
  const [location, setLocation] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [supportedModes, setSupportedModes] = useState<ShipmentTransportMode[]>([
    'SEA_FREIGHT',
    'AIR_FREIGHT',
  ]);
  const [vehicleTypes, setVehicleTypes] = useState('20ft Container Trailer, 40ft Container Truck');
  const [maxCapacityKg, setMaxCapacityKg] = useState('24000');
  const [error, setError] = useState('');

  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !company.trim() || !email.trim() || password.length < 6) {
      setError('Complete all required fields (password must be at least 6 characters).');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const assignedRole = await register({
        name: name.trim(),
        email: email.trim(),
        password,
        company: company.trim(),
        title: title.trim(),
        phone: phone.trim(),
        location: location.trim(),
        role,
        supported_modes: role === 'freight_forwarder' ? supportedModes : undefined,
        available_vehicle_types:
          role === 'transporter'
            ? vehicleTypes
                .split(',')
                .map((v) => v.trim())
                .filter(Boolean)
            : undefined,
        max_vehicle_capacity_kg:
          role === 'transporter' && Number(maxCapacityKg) > 0
            ? Number(maxCapacityKg)
            : undefined,
      });
      navigate(ROLE_DASHBOARD[assignedRole]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FAF8F5] text-[#1A1A1A] px-4 py-10 md:px-8">
      <div className="mx-auto max-w-5xl">
        <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center bg-[#1A1A1A] text-xs font-semibold tracking-wider text-[#FAF8F5]">
              LC
            </div>
            <div>
              <span className="font-serif text-lg font-semibold block leading-none">
                LogiConnect
              </span>
              <span className="text-[10px] uppercase tracking-[0.14em] text-[#77736D]">
                Organization Onboarding
              </span>
            </div>
          </div>

          <Link
            to="/login"
            className="text-xs font-medium text-[#1A1A1A] underline underline-offset-4 hover:text-[#D94E28]"
          >
            Already registered? Sign In
          </Link>
        </div>

        <form onSubmit={handleSubmit} className="mt-8 grid grid-cols-1 gap-10 lg:grid-cols-12">
          {/* Left: Role Selection */}
          <div className="lg:col-span-5 space-y-4">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#77736D]">
                Step 1 · Stakeholder Identity
              </p>
              <h1 className="mt-1.5 font-serif text-2xl font-semibold text-[#1A1A1A]">
                Select your operational role
              </h1>
              <p className="mt-1 text-xs leading-relaxed text-[#77736D]">
                Your workspace navigation, document checklist, and dashboard priorities adapt to your role.
              </p>
            </div>

            <div className="space-y-2.5">
              {ROLE_OPTIONS.map((r) => {
                const selected = role === r;
                return (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setRole(r)}
                    className={`w-full border p-4 text-left transition-colors ${
                      selected
                        ? 'border-[#D94E28] bg-white'
                        : 'border-[#DDD8D0] bg-[#F0EDE7]/60 hover:bg-white'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-medium text-sm text-[#1A1A1A]">
                        {ROLE_LABELS[r]}
                      </span>
                      {selected && (
                        <span className="flex h-5 w-5 items-center justify-center bg-[#D94E28] text-white">
                          <Check className="h-3 w-3" />
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-[#77736D]">
                      {PUBLIC_ROLE_DESCRIPTIONS[r as 'exporter' | 'freight_forwarder' | 'transporter'] ??
                        ROLE_DESCRIPTIONS[r]}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right: User & Company Details */}
          <div className="lg:col-span-7 border border-[#DDD8D0] bg-white p-6 md:p-8 space-y-5">
            <div className="border-b border-[#DDD8D0] pb-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#77736D]">
                Step 2 · User & Company Details
              </p>
              <h2 className="mt-1 font-serif text-xl font-semibold text-[#1A1A1A]">
                Create {ROLE_LABELS[role]} Workspace
              </h2>
            </div>

            {error && (
              <div className="border border-[#EBBAB0] bg-[#FDF0ED] px-4 py-3 text-xs text-[#B42318]">
                {error}
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Full Name *
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Rajesh Nair"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Job Title
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Export Operations Lead"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Company / Organization *
                </label>
                <input
                  type="text"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder="Your organization name"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  City & Country
                </label>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="e.g. City, Country"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Work Email *
                </label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Phone Number
                </label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 484 230 1900"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Password *
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 6 characters"
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>

            {role === 'freight_forwarder' && (
              <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 space-y-2">
                <p className="text-xs font-semibold text-[#1A1A1A]">
                  Supported Freight Modes *
                </p>
                <div className="flex flex-wrap gap-4 text-xs">
                  {(
                    [
                      ['SEA_FREIGHT', 'Sea Freight (Ports & Containers)'],
                      ['AIR_FREIGHT', 'Air Cargo (Airports & Flights)'],
                    ] as const
                  ).map(([modeKey, label]) => {
                    const checked = supportedModes.includes(modeKey);
                    return (
                      <label key={modeKey} className="inline-flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSupportedModes((prev) => Array.from(new Set([...prev, modeKey])));
                            } else if (supportedModes.length > 1) {
                              setSupportedModes((prev) => prev.filter((m) => m !== modeKey));
                            }
                          }}
                        />
                        {label}
                      </label>
                    );
                  })}
                </div>
              </div>
            )}

            {role === 'transporter' && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5">
                <div>
                  <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                    Available Vehicle Types
                  </label>
                  <input
                    type="text"
                    value={vehicleTypes}
                    onChange={(e) => setVehicleTypes(e.target.value)}
                    className="w-full rounded-sm border border-[#DDD8D0] bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                    Max Vehicle Payload (kg)
                  </label>
                  <input
                    type="number"
                    min={500}
                    value={maxCapacityKg}
                    onChange={(e) => setMaxCapacityKg(e.target.value)}
                    className="w-full rounded-sm border border-[#DDD8D0] bg-white px-3 py-2 text-xs"
                  />
                </div>
              </div>
            )}

            <div className="pt-2 flex items-center justify-between gap-4 border-t border-[#DDD8D0]">
              <span className="text-xs text-[#77736D]">
                Selected role: <strong className="text-[#1A1A1A]">{ROLE_LABELS[role]}</strong>
              </span>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-sm bg-[#D94E28] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#BD411F] disabled:opacity-60 active:scale-[0.99] transition-all"
              >
                {submitting ? 'Creating Account...' : 'Create Account'}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
