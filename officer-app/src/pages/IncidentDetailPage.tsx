import React, { useEffect, useState } from 'react';
import {
  ArrowLeft,
  CheckCircle,
  ShieldAlert,
  ArrowUpRight,
  CheckCircle2,
  UserPlus,
  Clock,
  Send,
  User,
  Car,
  AlertCircle,
  AlertTriangle,
} from 'lucide-react';
import type { OfficerIncident, OfficerIncidentDetail } from '../types/officer';
import { fetchIncidentDetail, addIncidentComment } from '../api/officer';
import { EvidenceViewer } from '../components/EvidenceViewer';
import { TimelineView } from '../components/TimelineView';
import type { ActionModalType } from '../components/ActionModal';

interface IncidentDetailPageProps {
  incidentId: string;
  currentOfficer: string;
  onBack: () => void;
  onOpenActionModal: (type: ActionModalType, incident: OfficerIncident) => void;
}

export const IncidentDetailPage: React.FC<IncidentDetailPageProps> = ({
  incidentId,
  currentOfficer,
  onBack,
  onOpenActionModal,
}) => {
  const [detail, setDetail] = useState<OfficerIncidentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [commentText, setCommentText] = useState('');
  const [submittingComment, setSubmittingComment] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const data = await fetchIncidentDetail(incidentId);
      setDetail(data);
    } catch (err) {
      console.error('Failed to load incident detail:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [incidentId]);

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commentText.trim() || !detail) return;

    try {
      setSubmittingComment(true);
      const newLog = await addIncidentComment(detail.id, currentOfficer, commentText.trim());
      setDetail((prev) => (prev ? { ...prev, timeline: [...prev.timeline, newLog] } : null));
      setCommentText('');
    } catch (err) {
      console.error('Failed to add remark:', err);
    } finally {
      setSubmittingComment(false);
    }
  };

  if (loading && !detail) {
    return (
      <div className="flex-1 flex items-center justify-center p-12 text-[#747970]">
        <div className="w-5 h-5 border-2 border-[#5F7F24] border-t-transparent rounded-full animate-spin mr-2" />
        <span className="text-xs font-medium">Loading incident dossier...</span>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="flex-1 p-8 text-center space-y-3">
        <p className="text-[#747970] text-xs">Incident #{incidentId} not found.</p>
        <button
          onClick={onBack}
          className="px-4 py-2 bg-white hover:bg-[#F3F5F0] text-[#1A1C19] rounded-full text-xs font-medium transition-colors border border-[#C4C8C0] shadow-xs cursor-pointer"
        >
          Return to Inbox
        </button>
      </div>
    );
  }

  const isCritical = detail.severity === 'CRITICAL';
  const isHigh = detail.severity === 'HIGH';

  const timeStr = new Date(detail.timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <div className="flex-1 overflow-y-auto pb-20">
      {/* Top Bar with Back Button & Incident ID */}
      <div className="sticky top-0 z-20 bg-white/95 backdrop-blur-md px-4 py-3 border-b border-[#C4C8C0]/50 flex items-center justify-between shadow-xs">
        <button
          onClick={onBack}
          className="flex items-center gap-1.5 text-xs font-semibold text-[#1A1C19] bg-[#EEF1EC] hover:bg-[#E7EAE5] px-3.5 py-1.5 rounded-full transition-colors border border-[#C4C8C0]/50 cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Incidents</span>
        </button>

        <div className="flex items-center gap-2">
          <span className="text-xs font-mono text-[#747970] font-medium">#{detail.id}</span>
          <span
            className={`text-[11px] font-semibold uppercase px-2.5 py-0.5 rounded-full border ${
              isCritical
                ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
                : isHigh
                ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                : 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30'
            }`}
          >
            {detail.severity}
          </span>
          <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/50">
            {detail.status}
          </span>
        </div>
      </div>

      <div className="p-4 space-y-4 max-w-2xl mx-auto">
        {/* 1. Header: Severity + Event Title + Context */}
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 text-xs font-bold uppercase px-2.5 py-0.5 rounded-full border ${
                isCritical
                  ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
                  : isHigh
                  ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                  : 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30'
              }`}
            >
              {isCritical ? <AlertCircle className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
              <span>{detail.severity}</span>
            </span>

            <span className="text-xs text-[#747970] font-medium">
              {detail.zone_name || 'Sector Central'} · {detail.camera_id || 'Camera 07'} · {timeStr}
            </span>
          </div>

          <h1 className="text-xl font-bold text-[#1A1C19] tracking-tight flex items-center gap-2">
            {detail.object_type === 'vehicle' || detail.plate_number ? (
              <Car className="w-5 h-5 text-[#8A5700] shrink-0" />
            ) : (
              <User className="w-5 h-5 text-[#5F7F24] shrink-0" />
            )}
            <span>{detail.event_type.replace(/_/g, ' ')}</span>
            {detail.track_id && (
              <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-[#EEF1EC] text-[#44483E]">
                Target #{detail.track_id}
              </span>
            )}
          </h1>
        </div>

        {/* 2. Evidence Preview */}
        <div className="space-y-1.5">
          <span className="text-xs font-bold uppercase tracking-wider text-[#747970] block">
            Evidence Snapshot
          </span>
          <EvidenceViewer
            evidenceUrl={detail.evidence_url}
            title={detail.event_type}
            plateNumber={detail.plate_number}
            confidence={detail.confidence}
          />
        </div>

        {/* 3. What Happened (Clear Explanation) */}
        <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-4 shadow-xs space-y-1.5">
          <span className="text-xs font-bold uppercase tracking-wider text-[#747970] block">
            What Happened
          </span>
          <p className="text-sm text-[#1A1C19] leading-relaxed">
            {detail.explanation || detail.description || 'Person detected inside restricted zone.'}
          </p>
          {detail.confidence !== undefined && detail.confidence !== null && (
            <div className="pt-2 border-t border-[#EEF1EC] flex items-center gap-2 text-xs text-[#747970]">
              <span>AI Detection Confidence:</span>
              <span className="font-semibold text-[#286B3A]">
                {(detail.confidence * 100).toFixed(0)}%
              </span>
            </div>
          )}
        </div>

        {/* 4. Sequential Officer Actions (Only valid actions for current state) */}
        <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-4 shadow-xs space-y-3">
          <span className="text-xs font-bold uppercase tracking-wider text-[#747970] block">
            Field Actions
          </span>

          {detail.status === 'NEW' && (
            <button
              onClick={() => onOpenActionModal('ACKNOWLEDGE', detail)}
              className="w-full py-3 px-5 rounded-full bg-[#5F7F24] hover:bg-[#4e6a1d] text-white font-semibold text-xs flex items-center justify-center gap-2 transition-all shadow-xs cursor-pointer"
            >
              <CheckCircle className="w-4 h-4" />
              <span>Acknowledge Incident</span>
            </button>
          )}

          {detail.status === 'ACKNOWLEDGED' && (
            <div className="space-y-2">
              <button
                onClick={() => onOpenActionModal('RESPOND', detail)}
                className="w-full py-3 px-5 rounded-full bg-[#8A5700] hover:bg-[#734900] text-white font-semibold text-xs flex items-center justify-center gap-2 transition-all shadow-xs cursor-pointer"
              >
                <ShieldAlert className="w-4 h-4" />
                <span>Respond to Incident</span>
              </button>
              <button
                onClick={() => onOpenActionModal('ASSIGN', detail)}
                className="w-full py-2.5 px-4 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] border border-[#C4C8C0]/60 text-xs font-medium flex items-center justify-center gap-1.5 transition-colors cursor-pointer"
              >
                <UserPlus className="w-3.5 h-3.5" />
                <span>Assign Field Unit</span>
              </button>
            </div>
          )}

          {detail.status === 'RESPONDING' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button
                onClick={() => onOpenActionModal('RESOLVE', detail)}
                className="py-3 px-5 rounded-full bg-[#286B3A] hover:bg-[#20572e] text-white font-semibold text-xs flex items-center justify-center gap-2 transition-all shadow-xs cursor-pointer"
              >
                <CheckCircle2 className="w-4 h-4" />
                <span>Resolve Incident</span>
              </button>
              <button
                onClick={() => onOpenActionModal('ESCALATE', detail)}
                className="py-3 px-5 rounded-full bg-[#FFDAD6] hover:bg-[#ffc9c2] text-[#BA1A1A] border border-[#BA1A1A]/30 font-semibold text-xs flex items-center justify-center gap-2 transition-all cursor-pointer"
              >
                <ArrowUpRight className="w-4 h-4" />
                <span>Escalate Threat</span>
              </button>
            </div>
          )}

          {detail.status === 'ESCALATED' && (
            <button
              onClick={() => onOpenActionModal('RESOLVE', detail)}
              className="w-full py-3 px-5 rounded-full bg-[#286B3A] hover:bg-[#20572e] text-white font-semibold text-xs flex items-center justify-center gap-2 transition-all shadow-xs cursor-pointer"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>Resolve & Close Incident</span>
            </button>
          )}

          {detail.status === 'RESOLVED' && (
            <div className="p-3.5 rounded-xl bg-[#ABF5B4]/30 border border-[#286B3A]/30 text-[#286B3A] text-xs flex items-center gap-2 font-medium">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>Incident resolved and archived to surveillance ledger.</span>
            </div>
          )}
        </div>

        {/* 5. Chronological Audit Trail Timeline */}
        <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-4 shadow-xs space-y-3">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#747970]">
            <Clock className="w-4 h-4 text-[#5F7F24]" />
            <span>Audit Timeline</span>
          </div>

          <TimelineView timeline={detail.timeline} />

          {/* Add Remark Input */}
          <form onSubmit={handleAddComment} className="pt-2 flex items-center gap-2 border-t border-[#EEF1EC]">
            <input
              type="text"
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder="Add officer remark to audit log..."
              className="flex-1 px-3.5 py-2 rounded-full bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs placeholder:text-[#747970] focus:outline-none focus:border-[#5F7F24] focus:bg-white transition-all"
            />
            <button
              type="submit"
              disabled={submittingComment || !commentText.trim()}
              className="p-2 rounded-full bg-[#5F7F24] hover:bg-[#4e6a1d] text-white text-xs font-semibold disabled:opacity-40 transition-all shadow-xs cursor-pointer"
              title="Post remark"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
