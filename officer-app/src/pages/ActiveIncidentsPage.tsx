import React, { useState } from 'react';
import { RefreshCw, CheckCircle2 } from 'lucide-react';
import type { OfficerIncident, IncidentStats } from '../types/officer';
import { KPIBanner } from '../components/KPIBanner';
import { IncidentCard } from '../components/IncidentCard';

interface ActiveIncidentsPageProps {
  incidents: OfficerIncident[];
  stats: IncidentStats | null;
  loading: boolean;
  onRefresh: () => void;
  onSelectIncident: (incident: OfficerIncident) => void;
  onQuickAcknowledge: (incident: OfficerIncident) => void;
  onQuickRespond: (incident: OfficerIncident) => void;
}

export const ActiveIncidentsPage: React.FC<ActiveIncidentsPageProps> = ({
  incidents,
  stats,
  loading,
  onRefresh,
  onSelectIncident,
  onQuickAcknowledge,
  onQuickRespond,
}) => {
  const [activeFilter, setActiveFilter] = useState('ALL');

  // Filter incidents locally for instantaneous responsiveness
  const filtered = incidents.filter((inc) => {
    // Only show active incidents on this page (NEW, ACKNOWLEDGED, RESPONDING, ESCALATED)
    if (inc.status === 'RESOLVED') return false;

    if (activeFilter === 'CRITICAL') return inc.severity === 'CRITICAL';
    if (activeFilter === 'HIGH') return inc.severity === 'HIGH';
    if (activeFilter === 'RESPONDING') return inc.status === 'RESPONDING';
    return true;
  });

  return (
    <div className="flex-1 overflow-y-auto pb-16">
      {/* Priority Overview Chips */}
      <KPIBanner
        stats={stats}
        activeFilter={activeFilter}
        onFilterChange={setActiveFilter}
      />

      {/* Section Title & Quick Controls */}
      <div className="px-4 py-2.5 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h2 className="text-xs font-bold uppercase tracking-wider text-[#747970]">
            Active Incidents
          </h2>
          <span className="text-xs px-2 py-0.2 rounded-full bg-[#EEF1EC] text-[#1A1C19] font-semibold border border-[#C4C8C0]/50">
            {filtered.length}
          </span>
        </div>

        <button
          onClick={onRefresh}
          disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-white hover:bg-[#F3F5F0] text-[#1A1C19] border border-[#C4C8C0]/60 transition-colors shadow-xs cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#5F7F24] ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* High-density Incident List */}
      <div className="px-4 space-y-2.5">
        {filtered.length > 0 ? (
          filtered.map((inc) => (
            <IncidentCard
              key={inc.id}
              incident={inc}
              onSelect={onSelectIncident}
              onQuickAcknowledge={onQuickAcknowledge}
              onQuickRespond={onQuickRespond}
            />
          ))
        ) : (
          <div className="py-16 flex flex-col items-center justify-center text-center p-8 rounded-2xl bg-white border border-[#C4C8C0]/50 shadow-xs">
            <div className="w-12 h-12 rounded-full bg-[#ABF5B4]/40 text-[#286B3A] flex items-center justify-center mb-3">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h3 className="text-sm font-bold text-[#1A1C19]">Perimeter Normal</h3>
            <p className="text-xs text-[#747970] max-w-xs mt-1">
              No active {activeFilter !== 'ALL' ? activeFilter.toLowerCase() : ''} incidents requiring field attention.
            </p>
          </div>
        )}
      </div>
    </div>
  );
};
