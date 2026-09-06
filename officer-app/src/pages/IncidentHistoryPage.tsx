import React, { useEffect, useState } from 'react';
import { Search, History, Filter } from 'lucide-react';
import type { OfficerIncident } from '../types/officer';
import { fetchIncidents } from '../api/officer';
import { IncidentCard } from '../components/IncidentCard';

interface IncidentHistoryPageProps {
  onSelectIncident: (incident: OfficerIncident) => void;
}

export const IncidentHistoryPage: React.FC<IncidentHistoryPageProps> = ({ onSelectIncident }) => {
  const [incidents, setIncidents] = useState<OfficerIncident[]>([]);
  const [_total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [page] = useState(1);

  const loadHistory = async () => {
    try {
      setLoading(true);
      const data = await fetchIncidents({
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
        page,
        page_size: 25,
      });
      setIncidents(data.items);
      setTotal(data.total);
    } catch (err) {
      console.error('Failed to load incident history:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [statusFilter, severityFilter, page]);

  const filtered = incidents.filter((inc) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      inc.id.toLowerCase().includes(q) ||
      inc.event_type.toLowerCase().includes(q) ||
      inc.description.toLowerCase().includes(q) ||
      (inc.zone_name && inc.zone_name.toLowerCase().includes(q)) ||
      (inc.plate_number && inc.plate_number.toLowerCase().includes(q)) ||
      (inc.camera_id && inc.camera_id.toLowerCase().includes(q))
    );
  });

  return (
    <div className="flex-1 overflow-y-auto pb-20">
      {/* Search and Filters Card */}
      <div className="p-4 space-y-3 max-w-2xl mx-auto">
        <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-4 shadow-xs space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#747970] flex items-center gap-1.5">
              <History className="w-4 h-4 text-[#5F7F24]" />
              <span>Incident Audit Archive</span>
            </h2>
            <span className="text-xs text-[#747970]">{filtered.length} logged</span>
          </div>

          {/* Search Box */}
          <div className="relative">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#747970]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by ID, plate, zone, camera..."
              className="w-full pl-10 pr-4 py-2 rounded-full bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs placeholder:text-[#747970] focus:border-[#5F7F24] focus:bg-white focus:outline-none transition-all"
            />
          </div>

          {/* Filter Dropdowns */}
          <div className="grid grid-cols-2 gap-2.5">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs font-medium outline-none cursor-pointer focus:border-[#5F7F24] focus:bg-white"
            >
              <option value="">All Statuses</option>
              <option value="NEW">New</option>
              <option value="ACKNOWLEDGED">Acknowledged</option>
              <option value="RESPONDING">Responding</option>
              <option value="ESCALATED">Escalated</option>
              <option value="RESOLVED">Resolved</option>
            </select>

            <select
              value={severityFilter}
              onChange={(e) => setSeverityFilter(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-[#1A1C19] text-xs font-medium outline-none cursor-pointer focus:border-[#5F7F24] focus:bg-white"
            >
              <option value="">All Severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>
          </div>
        </div>

        {/* Incidents List */}
        <div className="space-y-2.5 pt-1">
          {loading ? (
            <div className="py-16 text-center text-xs text-[#747970]">
              Loading historical incident records...
            </div>
          ) : filtered.length > 0 ? (
            filtered.map((inc) => (
              <IncidentCard
                key={inc.id}
                incident={inc}
                onSelect={onSelectIncident}
              />
            ))
          ) : (
            <div className="py-16 text-center text-xs text-[#747970] bg-white rounded-2xl border border-[#C4C8C0]/50 p-6 shadow-xs">
              No incidents matched search criteria.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
