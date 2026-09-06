import React, { useState } from 'react';
import { X, CheckCircle, ShieldAlert, ArrowUpRight, CheckCircle2, UserPlus } from 'lucide-react';
import type { OfficerIncident } from '../types/officer';

export type ActionModalType = 'ACKNOWLEDGE' | 'RESPOND' | 'ASSIGN' | 'ESCALATE' | 'RESOLVE' | null;

interface ActionModalProps {
  type: ActionModalType;
  incident: OfficerIncident | null;
  currentOfficer: string;
  onClose: () => void;
  onSubmitAcknowledge: (incidentId: string, notes?: string) => Promise<void>;
  onSubmitRespond: (incidentId: string, unitId?: string, notes?: string) => Promise<void>;
  onSubmitAssign: (incidentId: string, assignedTo: string, notes?: string) => Promise<void>;
  onSubmitEscalate: (incidentId: string, escalatedTo: string, reason: string) => Promise<void>;
  onSubmitResolve: (incidentId: string, summary: string) => Promise<void>;
}

export const ActionModal: React.FC<ActionModalProps> = ({
  type,
  incident,
  currentOfficer: _currentOfficer,
  onClose,
  onSubmitAcknowledge,
  onSubmitRespond,
  onSubmitAssign,
  onSubmitEscalate,
  onSubmitResolve,
}) => {
  const [loading, setLoading] = useState(false);
  const [notes, setNotes] = useState('');
  const [unitId, setUnitId] = useState('Alpha-QuickResponse');
  const [assignedTo, setAssignedTo] = useState('Patrol Unit 2');
  const [escalatedTo, setEscalatedTo] = useState('Battalion Command HQ');
  const [escalationReason, setEscalationReason] = useState('');
  const [resolutionSummary, setResolutionSummary] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!type || !incident) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);

    try {
      if (type === 'ACKNOWLEDGE') {
        await onSubmitAcknowledge(incident.id, notes);
      } else if (type === 'RESPOND') {
        await onSubmitRespond(incident.id, unitId, notes);
      } else if (type === 'ASSIGN') {
        await onSubmitAssign(incident.id, assignedTo, notes);
      } else if (type === 'ESCALATE') {
        if (!escalationReason.trim()) {
          setErrorMsg('Escalation reason is required.');
          setLoading(false);
          return;
        }
        await onSubmitEscalate(incident.id, escalatedTo, escalationReason);
      } else if (type === 'RESOLVE') {
        if (!resolutionSummary.trim()) {
          setErrorMsg('Resolution summary is required to close this incident.');
          setLoading(false);
          return;
        }
        await onSubmitResolve(incident.id, resolutionSummary);
      }
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.response?.data?.detail || err?.message || 'Action failed.');
    } finally {
      setLoading(false);
    }
  };

  const titles: Record<string, { title: string; desc: string; icon: any; btnText: string; btnColor: string }> = {
    ACKNOWLEDGE: {
      title: 'Acknowledge Incident',
      desc: `Confirm reception and responsibility for incident #${incident.id}.`,
      icon: CheckCircle,
      btnText: 'Confirm Acknowledged',
      btnColor: 'bg-[#5F7F24] hover:bg-[#4e6a1d] text-white shadow-xs',
    },
    RESPOND: {
      title: 'Initiate Field Response',
      desc: `Signal on-scene tactical deployment for ${incident.event_type}.`,
      icon: ShieldAlert,
      btnText: 'Deploy Response',
      btnColor: 'bg-[#8A5700] hover:bg-[#734900] text-white shadow-xs',
    },
    ASSIGN: {
      title: 'Assign Incident',
      desc: 'Delegate incident handling to a designated patrol squad or unit.',
      icon: UserPlus,
      btnText: 'Save Assignment',
      btnColor: 'bg-[#586249] hover:bg-[#474f3b] text-white shadow-xs',
    },
    ESCALATE: {
      title: 'Escalate to Command',
      desc: 'Escalate threat severity to higher command authority.',
      icon: ArrowUpRight,
      btnText: 'Escalate Threat',
      btnColor: 'bg-[#BA1A1A] hover:bg-[#9e1515] text-white shadow-xs',
    },
    RESOLVE: {
      title: 'Resolve Incident',
      desc: 'Formally conclude the incident and save audit report to ledger.',
      icon: CheckCircle2,
      btnText: 'Resolve & Archive',
      btnColor: 'bg-[#286B3A] hover:bg-[#20572e] text-white shadow-xs',
    },
  };

  const currentMeta = titles[type] || titles.ACKNOWLEDGE;
  const IconComponent = currentMeta.icon;

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-[28px] border border-[#C4C8C0]/50 shadow-2xl max-w-lg w-full overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-[#C4C8C0]/40 flex items-center justify-between bg-[#F3F5F0]">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-[#E4EFC8] text-[#1B260D]">
              <IconComponent className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-semibold text-sm text-[#1A1C19]">{currentMeta.title}</h3>
              <p className="text-xs text-[#747970]">{currentMeta.desc}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-white text-[#747970] hover:text-[#1A1C19] transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-[#FFDAD6] text-[#BA1A1A] text-xs font-medium border border-[#BA1A1A]/30">
              {errorMsg}
            </div>
          )}

          {/* Incident Details Summary Card */}
          <div className="p-3 rounded-xl bg-[#EEF1EC] border border-[#C4C8C0]/40 text-xs space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[#1A1C19]">{incident.event_type}</span>
              <span className="font-mono text-[#747970]">#{incident.id}</span>
            </div>
            <p className="text-[#44483E] text-[11px] truncate">
              {incident.explanation || incident.description}
            </p>
          </div>

          {/* Form fields based on action type */}
          {type === 'ACKNOWLEDGE' && (
            <div>
              <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                Officer Notes (Optional)
              </label>
              <textarea
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                rows={3}
                placeholder="Add contextual observations or initial instructions..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] placeholder:text-[#747970] text-xs focus:outline-none focus:border-[#5F7F24] focus:bg-white"
              />
            </div>
          )}

          {type === 'RESPOND' && (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Deployment Unit Call-Sign
                </label>
                <input
                  type="text"
                  value={unitId}
                  onChange={(e) => setUnitId(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs focus:outline-none focus:border-[#5F7F24] focus:bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Tactical Deployment Plan / Notes
                </label>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  rows={2}
                  placeholder="e.g. Unit deployed via Sector 4 perimeter road..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] placeholder:text-[#747970] text-xs focus:outline-none focus:border-[#5F7F24] focus:bg-white"
                />
              </div>
            </div>
          )}

          {type === 'ASSIGN' && (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Assign To Unit / Personnel
                </label>
                <select
                  value={assignedTo}
                  onChange={(e) => setAssignedTo(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs font-medium focus:outline-none focus:border-[#5F7F24] focus:bg-white cursor-pointer"
                >
                  <option value="Patrol Unit 1">Patrol Unit 1 (North Sector)</option>
                  <option value="Patrol Unit 2">Patrol Unit 2 (Central Sector)</option>
                  <option value="Patrol Unit 3">Patrol Unit 3 (East Outpost)</option>
                  <option value="Quick Reaction Team (QRT)">Quick Reaction Team (QRT)</option>
                  <option value="Havildar Rajesh">Hav. Rajesh (On-Duty)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Assignment Instructions
                </label>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  rows={2}
                  placeholder="Specific tasking, intercept vector, or surveillance guidance..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] placeholder:text-[#747970] text-xs focus:outline-none focus:border-[#5F7F24] focus:bg-white"
                />
              </div>
            </div>
          )}

          {type === 'ESCALATE' && (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Escalate Authority
                </label>
                <select
                  value={escalatedTo}
                  onChange={(e) => setEscalatedTo(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs font-medium focus:outline-none focus:border-[#5F7F24] focus:bg-white cursor-pointer"
                >
                  <option value="Battalion Command HQ">Battalion Command HQ</option>
                  <option value="Sector Joint Operations Center">Sector Joint Operations Center</option>
                  <option value="Rapid Deployment Force">Rapid Deployment Force</option>
                  <option value="Customs & Intelligence Desk">Customs & Intelligence Desk</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Escalation Justification *
                </label>
                <textarea
                  required
                  value={escalationReason}
                  onChange={(e) => setEscalationReason(e.target.value)}
                  rows={3}
                  placeholder="Explain why field capacity is exceeded or why command intervention is required..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] placeholder:text-[#747970] text-xs focus:outline-none focus:border-[#BA1A1A] focus:bg-white"
                />
              </div>
            </div>
          )}

          {type === 'RESOLVE' && (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-[#1A1C19] mb-1.5">
                  Resolution Summary & Outcome *
                </label>
                <textarea
                  required
                  value={resolutionSummary}
                  onChange={(e) => setResolutionSummary(e.target.value)}
                  rows={3}
                  placeholder="e.g. Target intercepted and verified as authorized personnel; perimeter secured; no breach detected."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] placeholder:text-[#747970] text-xs focus:outline-none focus:border-[#286B3A] focus:bg-white"
                />
              </div>
            </div>
          )}

          {/* Modal Actions */}
          <div className="pt-3 border-t border-[#C4C8C0]/40 flex items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] text-xs font-medium border border-[#C4C8C0]/50 transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className={`px-5 py-2 rounded-full text-xs font-semibold transition-all cursor-pointer disabled:opacity-50 ${currentMeta.btnColor}`}
            >
              {loading ? 'Processing...' : currentMeta.btnText}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
