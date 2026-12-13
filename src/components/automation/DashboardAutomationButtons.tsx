import React, { useMemo, useRef, useState } from 'react';
import {
  CheckCircle2,
  Loader2,
  Mic,
  MicOff,
  Send,
  ShieldAlert,
  X,
  Zap,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import {
  recoverOrApproveExecution,
  reportAutomationError,
  sendVoiceCommand,
  triggerShipmentAutomation,
  VoiceCommandResponse,
} from '../../services/automationApi';

interface DashboardAutomationButtonsProps {
  module: string;
  category: string;
  action: string;
  shipmentId?: string;
  summary?: string;
  missingFieldHint?: string;
}

type ButtonState = 'ready' | 'processing' | 'completed' | 'failed';

const ROLE_VOICE_EXAMPLES: Record<string, string[]> = {
  exporter: ['Create shipment', 'Check shipment status', 'Show pending documents'],
  freight_forwarder: [
    'Show pending booking requests',
    'Confirm a booking',
    'Update shipment coordination',
  ],
  customs: ['Show pending documents', 'Check missing documents', 'Update clearance status'],
  transporter: ['Show assigned deliveries', 'Update pickup status', 'Mark shipment as dispatched'],
};

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((ev: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export const DashboardAutomationButtons: React.FC<DashboardAutomationButtonsProps> = ({
  module,
  category,
  action,
  shipmentId,
  summary,
  missingFieldHint,
}) => {
  const { user, shipments, addToast } = useApp();

  const [autoState, setAutoState] = useState<ButtonState>('ready');
  const [voiceOpen, setVoiceOpen] = useState(false);
  const [listening, setListening] = useState(false);
  const [speechError, setSpeechError] = useState<string | null>(null);
  const [transcript, setTranscript] = useState('');
  const [voiceShipmentId, setVoiceShipmentId] = useState(
    shipmentId || shipments[0]?.reference || shipments[0]?.id || ''
  );
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [voiceResult, setVoiceResult] = useState<VoiceCommandResponse | null>(null);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const effectiveShipmentId = shipmentId || shipments[0]?.reference || shipments[0]?.id || '';
  const examples = useMemo(
    () => ROLE_VOICE_EXAMPLES[user.role] ?? ROLE_VOICE_EXAMPLES.exporter,
    [user.role]
  );

  const handleRunAutomation = async () => {
    if (autoState === 'processing') return;

    // Validate required fields before calling business automation
    if (!effectiveShipmentId.trim()) {
      const missingField = missingFieldHint || 'shipmentId';
      setAutoState('failed');
      addToast({
        title: 'Automation Blocked: Missing Required Field',
        description: `Missing '${missingField}'. Create or select a shipment first. Reporting error for Gmail alert.`,
        variant: 'error',
      });
      await reportAutomationError(
        {
          userId: user.id,
          module,
          category: 'missing_shipment_id',
          action: 'validation_error',
          summary: `Run Automation stopped in ${module}: missing '${missingField}'.`,
          detail: `User ${user.name} (${user.role}) triggered ${action} without an active shipmentId.`,
          suggested_fix: 'Create or select an active shipment and retry Run Automation.',
          recipient_email: user.email,
        },
        user.id,
        user.role
      );
      return;
    }

    setAutoState('processing');
    try {
      const res = await triggerShipmentAutomation(
        {
          shipmentId: effectiveShipmentId,
          userId: user.id,
          action,
          module,
          category,
          event_summary:
            summary || `${action} triggered from ${module} by ${user.name} (${user.role})`,
          channels: ['in_app', 'gmail'],
          customer_name: user.name,
          customer_email: user.email,
        },
        user.id,
        user.role
      );

      if (res.status === 'completed' || res.status === 'dispatched') {
        setAutoState('completed');
        addToast({
          title: 'n8n Automation Completed',
          description: `Execution ${res.execution_id} succeeded for ${effectiveShipmentId}.`,
          variant: 'success',
        });
      } else {
        setAutoState('failed');
        addToast({
          title: `Automation Failed (${res.error_report?.category ?? res.status})`,
          description:
            res.error_report?.summary ??
            'n8n workflow did not complete. Error forwarded for Gmail notification.',
          variant: 'error',
        });
      }
    } catch (err) {
      setAutoState('failed');
      addToast({
        title: 'Automation Request Failed',
        description: err instanceof Error ? err.message : 'Unable to execute backend automation.',
        variant: 'error',
      });
    }
  };

  const startListening = () => {
    setSpeechError(null);
    const w = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) {
      setSpeechError(
        'Browser speech recognition is unavailable in this browser. Type your command below or use Chrome/Edge.'
      );
      return;
    }
    try {
      const rec = new SpeechRec();
      rec.lang = 'en-US';
      rec.interimResults = false;
      rec.maxAlternatives = 1;
      rec.onresult = (ev) => {
        const text = ev.results?.[0]?.[0]?.transcript ?? '';
        if (text) setTranscript(text);
        setListening(false);
      };
      rec.onerror = (ev) => {
        setSpeechError(
          ev.error
            ? `Microphone / speech error: ${ev.error}. You can edit the command manually below.`
            : 'Speech recognition failed.'
        );
        setListening(false);
      };
      rec.onend = () => setListening(false);
      recognitionRef.current = rec;
      setListening(true);
      rec.start();
    } catch {
      setListening(false);
      setSpeechError('Could not start microphone recognition.');
    }
  };

  const stopListening = () => {
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
    setListening(false);
  };

  const handleExecuteVoice = async (confirmPending = false) => {
    const clean = transcript.trim();
    if (!clean) {
      setSpeechError('Speak or enter a voice command first.');
      return;
    }
    setSpeechError(null);
    setVoiceBusy(true);
    try {
      if (confirmPending && voiceResult?.execution_id) {
        const approved = await recoverOrApproveExecution(
          voiceResult.execution_id,
          { approved: true, note: `Confirmed by ${user.name} (${user.role})`, customer_email: user.email },
          user.id,
          user.role
        );
        addToast({
          title: 'Voice Command Confirmed & Executed',
          description: `Execution ${approved.execution_id} status: ${approved.status}.`,
          variant: approved.status === 'failed' ? 'error' : 'success',
        });
        setVoiceOpen(false);
        setVoiceResult(null);
        return;
      }

      const targetShp = voiceShipmentId || effectiveShipmentId || undefined;
      const res = await sendVoiceCommand(
        {
          transcript: clean,
          shipment_id: targetShp,
          customer_email: user.email,
          channels: ['in_app', 'gmail'],
        },
        user.id,
        user.role
      );
      setVoiceResult(res);

      if (res.status === 'pending_approval') {
        addToast({
          title: 'Confirmation Required',
          description: res.message,
          variant: 'info',
        });
      } else if (res.status === 'completed' || res.status === 'dispatched') {
        addToast({
          title: 'Voice Automation Executed',
          description: res.message,
          variant: 'success',
        });
      } else {
        addToast({
          title: `Voice Command (${res.status})`,
          description: res.message,
          variant: 'error',
        });
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Voice command execution failed.';
      setSpeechError(msg);
      addToast({ title: 'Voice Command Failed', description: msg, variant: 'error' });
    } finally {
      setVoiceBusy(false);
    }
  };

  return (
    <>
      <div className="inline-flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={autoState === 'processing'}
          onClick={() => void handleRunAutomation()}
          className={`inline-flex items-center gap-1.5 rounded-sm border px-3.5 py-2 text-xs font-medium transition-colors disabled:opacity-60 ${
            autoState === 'completed'
              ? 'border-[#28734D] bg-[#EBF5EF] text-[#1F5D3D]'
              : autoState === 'failed'
                ? 'border-[#C44835] bg-[#FDF0ED] text-[#B42318]'
                : 'border-[#1A1A1A] bg-white text-[#1A1A1A] hover:bg-[#F0EDE7]'
          }`}
        >
          {autoState === 'processing' ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#D94E28]" />
          ) : autoState === 'completed' ? (
            <CheckCircle2 className="h-3.5 w-3.5 text-[#28734D]" />
          ) : (
            <Zap className="h-3.5 w-3.5 text-[#D94E28]" />
          )}
          <span>
            {autoState === 'processing'
              ? 'Processing...'
              : autoState === 'completed'
                ? 'Automation Done'
                : autoState === 'failed'
                  ? 'Retry Automation'
                  : 'Run Automation'}
          </span>
        </button>

        <button
          type="button"
          onClick={() => {
            setVoiceShipmentId(effectiveShipmentId);
            setVoiceResult(null);
            setSpeechError(null);
            setVoiceOpen(true);
          }}
          className="inline-flex items-center gap-1.5 rounded-sm border border-[#DDD8D0] bg-white px-3.5 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]"
        >
          <Mic className="h-3.5 w-3.5 text-[#D94E28]" />
          <span>Voice Command</span>
        </button>
      </div>

      {voiceOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md border border-[#DDD8D0] bg-white p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-2.5">
              <div className="flex items-center gap-2">
                <Mic className="h-4 w-4 text-[#D94E28]" />
                <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  AI Voice Command
                </h3>
              </div>
              <button
                type="button"
                onClick={() => {
                  stopListening();
                  setVoiceOpen(false);
                }}
                className="p-1 text-[#77736D] hover:text-[#1A1A1A]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {shipments.length > 0 && (
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Target Shipment
                </label>
                <select
                  value={voiceShipmentId}
                  onChange={(e) => setVoiceShipmentId(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs"
                >
                  {shipments.map((s) => (
                    <option key={s.id} value={s.reference || s.id}>
                      {s.reference} — {s.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex items-center justify-between gap-3 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3">
              <div className="flex items-center gap-2.5">
                <span
                  className={`flex h-9 w-9 items-center justify-center rounded-full ${
                    listening ? 'bg-[#D94E28] text-white animate-pulse' : 'bg-[#1A1A1A] text-white'
                  }`}
                >
                  {listening ? <Mic className="h-4 w-4" /> : <MicOff className="h-4 w-4" />}
                </span>
                <div className="text-xs">
                  <p className="font-medium text-[#1A1A1A]">
                    {listening ? 'Listening... speak your command' : 'Click Start Mic to speak'}
                  </p>
                  <p className="text-[11px] text-[#77736D]">
                    Role: {user.role.replace('_', ' ')}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={listening ? stopListening : startListening}
                className="rounded-sm bg-[#D94E28] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#BC3E22]"
              >
                {listening ? 'Stop' : 'Start Mic'}
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Recognized Command
              </label>
              <textarea
                rows={2}
                value={transcript}
                onChange={(e) => setTranscript(e.target.value)}
                placeholder="Speak or type a command (e.g. Check shipment status)"
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-2.5 text-xs focus:border-[#1A1A1A] focus:outline-none"
              />
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {examples.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => setTranscript(ex)}
                    className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2 py-0.5 text-[11px] text-[#4F4B45] hover:bg-[#F0EDE7]"
                  >
                    {ex}
                  </button>
                ))}
              </div>
            </div>

            {speechError && (
              <div className="rounded-sm border border-[#EBBAB0] bg-[#FDF0ED] px-3 py-2 text-xs text-[#B42318]">
                {speechError}
              </div>
            )}

            {voiceResult && (
              <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3 text-xs space-y-1.5">
                <p className="font-semibold text-[#1A1A1A]">
                  Status: {voiceResult.status} · Action: {voiceResult.parsed.action}
                </p>
                <p className="text-[#4F4B45]">{voiceResult.message}</p>
                {voiceResult.status === 'pending_approval' && (
                  <p className="flex items-center gap-1.5 text-[#9A3412] font-medium">
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                    Explicit confirmation required before executing this sensitive operation.
                  </p>
                )}
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-[#DDD8D0] pt-3">
              <button
                type="button"
                onClick={() => {
                  stopListening();
                  setVoiceOpen(false);
                }}
                className="rounded-sm border border-[#DDD8D0] px-3 py-1.5 text-xs text-[#4F4B45]"
              >
                Close
              </button>
              {voiceResult?.status === 'pending_approval' ? (
                <button
                  type="button"
                  disabled={voiceBusy}
                  onClick={() => void handleExecuteVoice(true)}
                  className="inline-flex items-center gap-1.5 rounded-sm bg-[#28734D] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#1F5D3D] disabled:opacity-60"
                >
                  {voiceBusy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Confirm & Execute
                </button>
              ) : (
                <button
                  type="button"
                  disabled={voiceBusy || !transcript.trim()}
                  onClick={() => void handleExecuteVoice(false)}
                  className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-60"
                >
                  {voiceBusy ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Execute Command
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
};
