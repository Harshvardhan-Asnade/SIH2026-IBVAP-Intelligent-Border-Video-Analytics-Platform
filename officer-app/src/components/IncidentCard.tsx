import React from 'react';
import { User, Car, Clock, ChevronRight, CheckCircle, ShieldAlert, AlertCircle, AlertTriangle } from 'lucide-react';
import type { OfficerIncident } from '../types/officer';

interface IncidentCardProps {
  incident: OfficerIncident;
  onSelect: (incident: OfficerIncident) => void;
  onQuickAcknowledge?: (incident: OfficerIncident) => void;
  onQuickRespond?: (incident: OfficerIncident) => void;
}

export const IncidentCard: React.FC<IncidentCardProps> = ({
  incident,
  onSelect,
  onQuickAcknowledge,
  onQuickRespond,
}) => {
  const isCritical = incident.severity === 'CRITICAL';
  const isHigh = incident.severity === 'HIGH';

  const timeStr = new Date(incident.timestamp).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <div
      onClick={() => onSelect(incident)}
      className="bg-white border border-[#C4C8C0]/50 hover:border-[#5F7F24]/50 rounded-2xl p-3.5 transition-all cursor-pointer group shadow-xs hover:shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3"
    >
      {/* Left: Event Information */}
      <div className="flex-1 min-w-0 space-y-1">
        {/* Top line: Severity Badge + Title + Target + Time */}
        <div className="flex items-center gap-2 flex-wrap">
          <span
            className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full border ${
              isCritical
                ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
                : isHigh
                ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                : 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30'
            }`}
          >
            {isCritical ? (
              <AlertCircle className="w-3 h-3" />
            ) : isHigh ? (
              <AlertTriangle className="w-3 h-3" />
            ) : (
              <ShieldAlert className="w-3 h-3" />
            )}
            <span>{incident.severity}</span>
          </span>

          <h3 className="text-sm font-semibold text-[#1A1C19] flex items-center gap-1.5 truncate">
            {incident.object_type === 'vehicle' || incident.plate_number ? (
              <Car className="w-4 h-4 text-[#8A5700] shrink-0" />
            ) : (
              <User className="w-4 h-4 text-[#5F7F24] shrink-0" />
            )}
            <span className="truncate">{incident.event_type.replace(/_/g, ' ')}</span>
          </h3>

          {incident.track_id && (
            <span className="text-[11px] font-medium px-1.5 py-0.2 rounded bg-[#EEF1EC] text-[#44483E]">
              #{incident.track_id}
            </span>
          )}

          {incident.plate_number && (
            <span className="text-[11px] font-bold px-2 py-0.2 rounded bg-[#FFDDAF] text-[#2C1600] border border-[#8A5700]/30">
              {incident.plate_number}
            </span>
          )}

          <div className="flex items-center gap-1 text-xs text-[#747970] ml-auto sm:ml-0">
            <Clock className="w-3 h-3 text-[#747970]" />
            <span>{timeStr}</span>
          </div>
        </div>

        {/* Location & Explanation Row */}
        <div className="flex items-center gap-2 text-xs text-[#44483E] flex-wrap">
          <span className="font-medium text-[#1A1C19]">
            {incident.zone_name || 'Sector Central'} · {incident.camera_id || 'Camera 01'}
          </span>
          <span className="text-[#C4C8C0] hidden sm:inline">•</span>
          <p className="text-[#44483E] text-xs truncate max-w-xl">
            {incident.explanation || incident.description}
          </p>
        </div>
      </div>

      {/* Right: Operational Status & Sequential Action */}
      <div
        className="flex items-center gap-2 shrink-0 self-end sm:self-center"
        onClick={(e) => e.stopPropagation()}
      >
        <span
          className={`text-[11px] font-semibold px-2.5 py-1 rounded-full border ${
            incident.status === 'NEW'
              ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
              : incident.status === 'ACKNOWLEDGED'
              ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
              : incident.status === 'RESPONDING'
              ? 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30'
              : incident.status === 'ESCALATED'
              ? 'bg-[#F3E5F5] text-[#7B1FA2] border-[#7B1FA2]/30'
              : 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
          }`}
        >
          {incident.status}
        </span>

        {incident.status === 'NEW' && onQuickAcknowledge && (
          <button
            onClick={() => onQuickAcknowledge(incident)}
            className="px-3 py-1 text-xs font-semibold rounded-full bg-[#5F7F24] hover:bg-[#4e6a1d] text-white flex items-center gap-1.5 transition-all shadow-xs cursor-pointer"
          >
            <CheckCircle className="w-3.5 h-3.5" />
            <span>Acknowledge</span>
          </button>
        )}

        {incident.status === 'ACKNOWLEDGED' && onQuickRespond && (
          <button
            onClick={() => onQuickRespond(incident)}
            className="px-3 py-1 text-xs font-semibold rounded-full bg-[#8A5700] hover:bg-[#734900] text-white flex items-center gap-1.5 transition-all shadow-xs cursor-pointer"
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>Respond</span>
          </button>
        )}

        <button
          onClick={() => onSelect(incident)}
          className="p-1.5 rounded-full text-[#747970] hover:text-[#1A1C19] hover:bg-[#EEF1EC] transition-colors cursor-pointer"
          title="Open Incident Details"
        >
          <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
