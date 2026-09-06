import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  ShieldAlert,
  AlertOctagon,
  Video,
  FileVideo,
  Radio,
  Search,
  RefreshCw,
  Layers,
  X,
  ChevronLeft,
  ChevronRight,
  Flame,
  Users,
  Car,
  ArrowUpRight,
  CheckCircle2,
} from 'lucide-react';
import { eventsApi } from '../api/events';
import type {
  SecurityEvent,
  EventSummary,
  WebSocketAlertMessage,
} from '../types/events';

interface EventsPageProps {
  onNavigateTab?: (tab: 'cameras' | 'investigation' | 'dashboard' | 'events') => void;
}

export const EventsPage: React.FC<EventsPageProps> = ({ onNavigateTab }) => {
  // Event state
  const [events, setEvents] = useState<SecurityEvent[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);

  // KPIs
  const [summary, setSummary] = useState<EventSummary | null>(null);

  // Filters
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [severityFilter, setSeverityFilter] = useState<string>('ALL');
  const [sourceFilter, setSourceFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Selected event modal
  const [selectedEvent, setSelectedEvent] = useState<SecurityEvent | null>(null);
  const [actionLoading, setActionLoading] = useState(false);

  // WebSocket Live State
  const [wsConnected, setWsConnected] = useState(false);
  const [liveAlertBanner, setLiveAlertBanner] = useState<WebSocketAlertMessage | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<any>(null);

  // Toast
  const [toast, setToast] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null);

  const showToast = (type: 'success' | 'error' | 'info', message: string) => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 4000);
  };

  // Fetch Summary
  const fetchSummary = async () => {
    try {
      const data = await eventsApi.getSummary();
      setSummary(data);
    } catch {
      // Non-blocking
    }
  };

  // Fetch Events
  const fetchEvents = useCallback(async () => {
    setLoading(true);
    try {
      const data = await eventsApi.listEvents({
        page,
        page_size: pageSize,
        status: statusFilter === 'ALL' ? undefined : statusFilter,
        severity: severityFilter === 'ALL' ? undefined : severityFilter,
        source_type: sourceFilter === 'ALL' ? undefined : sourceFilter,
      });

      setEvents(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err: any) {
      showToast('error', err.response?.data?.error?.message || 'Failed to load events.');
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, statusFilter, severityFilter, sourceFilter]);

  // Initial Load & Polling
  useEffect(() => {
    fetchEvents();
    fetchSummary();
  }, [fetchEvents]);

  // WebSocket Connection
  const connectWebSocket = useCallback(() => {
    try {
      const wsUrl = eventsApi.getWebSocketUrl();
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        setWsConnected(true);
      };

      ws.onmessage = (e) => {
        try {
          const msg: WebSocketAlertMessage = JSON.parse(e.data);
          if (msg.type === 'NEW_ALERT') {
            setLiveAlertBanner(msg);
            const incoming: SecurityEvent = {
              ...msg.event,
              created_at: (msg.event as any).created_at || (msg.event as any).timestamp || new Date().toISOString(),
            } as SecurityEvent;
            setEvents((prev) => [incoming, ...prev.slice(0, pageSize - 1)]);
          } else if (msg.type === 'ALERT_STATUS_CHANGED' || msg.type === 'EVENT_STATUS_CHANGED') {
            fetchSummary();
            fetchEvents();
          }
        } catch {
          // Ignore
        }
      };

      ws.onclose = () => {
        setWsConnected(false);
        reconnectTimeoutRef.current = setTimeout(() => {
          connectWebSocket();
        }, 5000);
      };

      ws.onerror = () => {
        ws.close();
      };

      wsRef.current = ws;
    } catch {
      // Ignore
    }
  }, [fetchEvents, pageSize]);

  useEffect(() => {
    connectWebSocket();
    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
    };
  }, [connectWebSocket]);

  // Actions
  const handleAcknowledge = async (id: string) => {
    setActionLoading(true);
    try {
      await eventsApi.acknowledgeAlert(id);
      showToast('success', 'Incident acknowledged.');
      if (selectedEvent && selectedEvent.id === id) {
        setSelectedEvent((prev) => (prev ? { ...prev, status: 'ACKNOWLEDGED' } : null));
      }
      fetchEvents();
      fetchSummary();
    } catch (err: any) {
      showToast('error', err.response?.data?.error?.message || 'Action failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleInvestigate = async (id: string) => {
    setActionLoading(true);
    try {
      await eventsApi.investigateEvent(id);
      showToast('info', 'Incident marked for investigation.');
      if (selectedEvent && selectedEvent.id === id) {
        setSelectedEvent((prev) => (prev ? { ...prev, status: 'INVESTIGATING' } : null));
      }
      fetchEvents();
      fetchSummary();
    } catch (err: any) {
      showToast('error', err.response?.data?.error?.message || 'Action failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleResolve = async (id: string) => {
    setActionLoading(true);
    try {
      await eventsApi.resolveAlert(id);
      showToast('success', 'Incident marked as resolved.');
      if (selectedEvent && selectedEvent.id === id) {
        setSelectedEvent((prev) => (prev ? { ...prev, status: 'RESOLVED' } : null));
      }
      fetchEvents();
      fetchSummary();
    } catch (err: any) {
      showToast('error', err.response?.data?.error?.message || 'Action failed.');
    } finally {
      setActionLoading(false);
    }
  };

  // Filter client-side for search query
  const filteredEvents = events.filter((evt) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      evt.event_type.toLowerCase().includes(q) ||
      evt.description.toLowerCase().includes(q) ||
      (evt.zone_name && evt.zone_name.toLowerCase().includes(q)) ||
      (evt.camera_id && evt.camera_id.toLowerCase().includes(q)) ||
      (evt.track_id != null && String(evt.track_id).includes(q))
    );
  });

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-6 right-6 z-50 flex items-center gap-2.5 px-4 py-2.5 rounded-full shadow-lg border text-xs font-semibold transition-all ${
            toast.type === 'success'
              ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/40'
              : toast.type === 'error'
              ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/40'
              : 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/40'
          }`}
        >
          <span>{toast.message}</span>
        </div>
      )}

      {/* Live Push Alert Floating Banner */}
      {liveAlertBanner && (
        <div className="bg-[#FFDAD6] border border-[#BA1A1A]/40 text-[#1A1C19] p-4 rounded-2xl shadow-lg flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-[#BA1A1A] text-white rounded-xl">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.2 rounded-full text-[10px] font-bold bg-[#BA1A1A] text-white">
                  {liveAlertBanner.alert.severity} SEVERITY
                </span>
                <span className="text-xs text-[#747970] font-medium">
                  {liveAlertBanner.event.source_type} SURVEILLANCE
                </span>
              </div>
              <h4 className="font-bold text-sm text-[#1A1C19] mt-0.5">{liveAlertBanner.alert.title}</h4>
              <p className="text-xs text-[#44483E]">{liveAlertBanner.alert.message}</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setLiveAlertBanner(null);
                fetchEvents();
              }}
              className="px-4 py-1.5 bg-[#BA1A1A] hover:bg-[#9e1515] text-white font-semibold text-xs rounded-full shadow-xs cursor-pointer transition-colors"
            >
              Inspect Alert
            </button>
            <button
              onClick={() => setLiveAlertBanner(null)}
              className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-white/50 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Header Toolbar */}
      <div className="bg-white text-[#1A1C19] rounded-2xl px-5 py-3.5 border border-[#C4C8C0]/50 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-[#FFDAD6] text-[#BA1A1A] flex items-center justify-center shrink-0">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-bold tracking-tight text-[#1A1C19]">
                Operational Events & Incident Feed
              </h1>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60 flex items-center gap-1.5">
                <span className={`w-1.5 h-1.5 rounded-full ${wsConnected ? 'bg-[#286B3A]' : 'bg-[#BA1A1A]'}`} />
                {wsConnected ? 'LIVE SYNC' : 'OFFLINE'}
              </span>
            </div>
          </div>
        </div>

        <button
          onClick={() => {
            fetchEvents();
            fetchSummary();
          }}
          disabled={loading}
          className="px-4 py-1.5 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] text-xs font-semibold rounded-full border border-[#C4C8C0]/50 transition-colors flex items-center gap-2 cursor-pointer shadow-xs disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#5F7F24] ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Feed</span>
        </button>
      </div>

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/50 shadow-xs flex flex-col justify-between">
          <div className="flex items-center justify-between text-[#747970]">
            <span className="text-[11px] font-bold uppercase tracking-wider">Unresolved Alerts</span>
            <AlertOctagon className="w-4 h-4 text-[#BA1A1A]" />
          </div>
          <p className="text-2xl font-bold text-[#BA1A1A] mt-2">
            {summary?.unresolved_alerts ?? '—'}
          </p>
          <p className="text-[11px] text-[#747970] mt-1">Pending operational response</p>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/50 shadow-xs flex flex-col justify-between">
          <div className="flex items-center justify-between text-[#747970]">
            <span className="text-[11px] font-bold uppercase tracking-wider">High / Critical</span>
            <Flame className="w-4 h-4 text-[#8A5700]" />
          </div>
          <p className="text-2xl font-bold text-[#8A5700] mt-2">
            {(summary?.by_severity?.['HIGH'] || 0) + (summary?.by_severity?.['CRITICAL'] || 0)}
          </p>
          <p className="text-[11px] text-[#747970] mt-1">High-priority security alerts</p>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/50 shadow-xs flex flex-col justify-between">
          <div className="flex items-center justify-between text-[#747970]">
            <span className="text-[11px] font-bold uppercase tracking-wider">Live Ingestion</span>
            <Radio className="w-4 h-4 text-[#286B3A]" />
          </div>
          <p className="text-2xl font-bold text-[#1A1C19] mt-2">
            {summary?.by_source?.['LIVE'] || 0}
          </p>
          <p className="text-[11px] text-[#747970] mt-1">Camera & sensor events</p>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/50 shadow-xs flex flex-col justify-between">
          <div className="flex items-center justify-between text-[#747970]">
            <span className="text-[11px] font-bold uppercase tracking-wider">Total Recorded</span>
            <div className="w-7 h-7 rounded-full bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center">
              <Layers className="w-4 h-4" />
            </div>
          </div>
          <p className="text-2xl font-bold text-[#1A1C19] mt-2">
            {summary?.total_events ?? total}
          </p>
          <p className="text-[11px] text-[#747970] mt-1">Persistent security ledger</p>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 shadow-xs space-y-3">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          {/* Status Tabs */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 lg:pb-0">
            {['ALL', 'NEW', 'ACKNOWLEDGED', 'INVESTIGATING', 'RESOLVED'].map((st) => (
              <button
                key={st}
                onClick={() => {
                  setStatusFilter(st);
                  setPage(1);
                }}
                className={`px-3.5 py-1.5 text-xs font-semibold rounded-full transition-all whitespace-nowrap cursor-pointer ${
                  statusFilter === st
                    ? 'bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24] shadow-xs'
                    : 'bg-[#F3F5F0] text-[#44483E] hover:bg-[#EEF1EC] border border-transparent'
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          {/* Severity & Source Selects + Search */}
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={severityFilter}
              onChange={(e) => {
                setSeverityFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-1.5 bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-xs font-semibold text-[#1A1C19] focus:border-[#5F7F24] focus:bg-white focus:outline-none cursor-pointer"
            >
              <option value="ALL">All Severities</option>
              <option value="CRITICAL">Critical</option>
              <option value="HIGH">High</option>
              <option value="MEDIUM">Medium</option>
              <option value="LOW">Low</option>
            </select>

            <select
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value);
                setPage(1);
              }}
              className="px-3 py-1.5 bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-xs font-semibold text-[#1A1C19] focus:border-[#5F7F24] focus:bg-white focus:outline-none cursor-pointer"
            >
              <option value="ALL">All Sources</option>
              <option value="LIVE">Live CCTV / Matrix</option>
              <option value="VIDEO_ANALYSIS">Video Investigation</option>
            </select>

            {/* Search Input */}
            <div className="relative min-w-[200px]">
              <Search className="w-3.5 h-3.5 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search event, zone, track..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-1.5 bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-xs text-[#1A1C19] placeholder:text-[#747970] focus:border-[#5F7F24] focus:bg-white focus:outline-none transition-colors"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Events Table */}
      <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 overflow-hidden shadow-xs">
        {loading ? (
          <div className="p-16 text-center text-[#747970] flex items-center justify-center gap-2 text-sm">
            <RefreshCw className="w-5 h-5 animate-spin text-[#5F7F24]" /> Loading security incidents...
          </div>
        ) : filteredEvents.length === 0 ? (
          <div className="p-16 text-center text-[#747970] text-sm">
            <div className="w-12 h-12 rounded-full bg-[#ABF5B4]/40 text-[#286B3A] flex items-center justify-center mx-auto mb-2.5">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <p className="font-bold text-[#1A1C19]">No Security Events Found</p>
            <p className="text-xs text-[#747970] mt-0.5">All perimeter sectors operating within normal parameters.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-[#F3F5F0] border-b border-[#C4C8C0]/40 text-[11px] font-bold text-[#747970] uppercase tracking-wider">
                  <th className="py-3.5 px-4">Severity & Event</th>
                  <th className="py-3.5 px-4">Source</th>
                  <th className="py-3.5 px-4">Target Object</th>
                  <th className="py-3.5 px-4">Zone & Description</th>
                  <th className="py-3.5 px-4">Timestamp</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EC]">
                {filteredEvents.map((evt) => (
                  <tr
                    key={evt.id}
                    onClick={() => setSelectedEvent(evt)}
                    className="hover:bg-[#F8F9F6] transition-colors cursor-pointer group"
                  >
                    {/* Severity & Event Type */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-3">
                        <span
                          className={`p-1.5 rounded-xl shrink-0 ${
                            evt.severity === 'CRITICAL'
                              ? 'bg-[#FFDAD6] text-[#BA1A1A]'
                              : evt.severity === 'HIGH'
                              ? 'bg-[#FFDDAF] text-[#8A5700]'
                              : 'bg-[#CCE5FF] text-[#386A8F]'
                          }`}
                        >
                          <ShieldAlert className="w-4 h-4" />
                        </span>
                        <div>
                          <p className="font-bold text-xs text-[#1A1C19]">{evt.event_type.replace(/_/g, ' ')}</p>
                          <span
                            className={`text-[10px] font-bold uppercase tracking-wider ${
                              evt.severity === 'HIGH' || evt.severity === 'CRITICAL'
                                ? 'text-[#BA1A1A]'
                                : 'text-[#747970]'
                            }`}
                          >
                            {evt.severity}
                          </span>
                        </div>
                      </div>
                    </td>

                    {/* Source */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      {evt.source_type === 'LIVE' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/25">
                          <span className="w-1.5 h-1.5 rounded-full bg-[#286B3A]" />
                          LIVE CCTV
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24]/25">
                          <FileVideo className="w-3 h-3" />
                          VIDEO {evt.video_timestamp_sec != null ? `(${evt.video_timestamp_sec.toFixed(1)}s)` : ''}
                        </span>
                      )}
                    </td>

                    {/* Target Object */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-2 text-xs font-semibold text-[#1A1C19]">
                        {evt.object_type.toLowerCase() === 'person' ? (
                          <Users className="w-4 h-4 text-[#5F7F24]" />
                        ) : (
                          <Car className="w-4 h-4 text-[#8A5700]" />
                        )}
                        <span className="capitalize">{evt.object_type}</span>
                        {evt.track_id != null && (
                          <span className="text-[#747970] text-[11px]">#{evt.track_id}</span>
                        )}
                      </div>
                    </td>

                    {/* Zone & Description */}
                    <td className="py-3 px-4">
                      <div>
                        <p className="font-medium text-xs text-[#1A1C19] group-hover:text-[#5F7F24] transition-colors">
                          {evt.description}
                        </p>
                        {evt.zone_name && (
                          <span className="text-[11px] text-[#747970]">
                            Zone: {evt.zone_name}
                          </span>
                        )}
                      </div>
                    </td>

                    {/* Timestamp */}
                    <td className="py-3 px-4 whitespace-nowrap text-xs text-[#44483E]">
                      {new Date(evt.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      <span className="text-[10px] text-[#747970] block">
                        {new Date(evt.timestamp).toLocaleDateString()}
                      </span>
                    </td>

                    {/* Status */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${
                          evt.status === 'NEW'
                            ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
                            : evt.status === 'ACKNOWLEDGED'
                            ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                            : evt.status === 'INVESTIGATING'
                            ? 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/30'
                            : 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
                        }`}
                      >
                        {evt.status}
                      </span>
                    </td>

                    {/* Actions */}
                    <td className="py-3 px-4 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center justify-end gap-1.5">
                        {evt.status === 'NEW' && (
                          <button
                            onClick={() => handleAcknowledge(evt.id)}
                            className="px-3 py-1 text-xs font-semibold bg-[#EEF1EC] text-[#1A1C19] border border-[#C4C8C0]/50 hover:bg-[#E7EAE5] rounded-full transition-colors cursor-pointer shadow-xs"
                          >
                            Ack
                          </button>
                        )}
                        {evt.status !== 'RESOLVED' && (
                          <button
                            onClick={() => handleResolve(evt.id)}
                            className="px-3 py-1 text-xs font-semibold bg-[#5F7F24] text-white hover:bg-[#4e6a1d] rounded-full transition-all cursor-pointer shadow-xs"
                          >
                            Resolve
                          </button>
                        )}
                        <button
                          onClick={() => setSelectedEvent(evt)}
                          className="w-7 h-7 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#44483E] flex items-center justify-center transition-colors border border-[#C4C8C0]/50 cursor-pointer shadow-xs"
                        >
                          <ArrowUpRight className="w-3.5 h-3.5 text-[#5F7F24]" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Bar */}
        <div className="p-3.5 border-t border-[#C4C8C0]/40 flex items-center justify-between text-xs text-[#747970] bg-[#F3F5F0]">
          <span>
            Showing {filteredEvents.length} of {total} events (Page {page} of {totalPages})
          </span>
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="p-1.5 rounded-full bg-white border border-[#C4C8C0] hover:bg-[#EEF1EC] disabled:opacity-40 cursor-pointer shadow-xs"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="p-1.5 rounded-full bg-white border border-[#C4C8C0] hover:bg-[#EEF1EC] disabled:opacity-40 cursor-pointer shadow-xs"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Event Details Inspection Modal */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-2xl w-full p-6 space-y-4 animate-in fade-in zoom-in-95 duration-150 text-[#1A1C19]">
            <div className="flex items-center justify-between border-b border-[#EEF1EC] pb-3.5">
              <div className="flex items-center gap-3">
                <span
                  className={`p-2 rounded-xl ${
                    selectedEvent.severity === 'HIGH' || selectedEvent.severity === 'CRITICAL'
                      ? 'bg-[#FFDAD6] text-[#BA1A1A]'
                      : 'bg-[#CCE5FF] text-[#386A8F]'
                  }`}
                >
                  <ShieldAlert className="w-5 h-5" />
                </span>
                <div>
                  <h3 className="font-bold text-base text-[#1A1C19]">{selectedEvent.description}</h3>
                  <p className="text-xs text-[#747970]">Event ID: {selectedEvent.id}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedEvent(null)}
                className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-[#EEF1EC] cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Metadata Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Event Type</p>
                <p className="font-bold text-[#1A1C19] mt-0.5">{selectedEvent.event_type}</p>
              </div>

              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Severity</p>
                <span
                  className={`font-bold mt-0.5 inline-block ${
                    selectedEvent.severity === 'HIGH' || selectedEvent.severity === 'CRITICAL'
                      ? 'text-[#BA1A1A]'
                      : 'text-[#386A8F]'
                  }`}
                >
                  {selectedEvent.severity}
                </span>
              </div>

              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Status</p>
                <span className="font-bold text-[#1A1C19] mt-0.5 inline-block">{selectedEvent.status}</span>
              </div>

              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Source Type</p>
                <p className="font-bold text-[#1A1C19] mt-0.5">{selectedEvent.source_type}</p>
              </div>

              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Track / Object</p>
                <p className="font-bold text-[#1A1C19] mt-0.5">
                  {selectedEvent.object_type} #{selectedEvent.track_id ?? 'N/A'}
                </p>
              </div>

              <div className="bg-[#F3F5F0] p-3 rounded-2xl border border-[#C4C8C0]/40">
                <p className="text-[10px] font-bold text-[#747970] uppercase">Zone Location</p>
                <p className="font-bold text-[#1A1C19] mt-0.5">{selectedEvent.zone_name ?? 'Restricted Sector'}</p>
              </div>
            </div>

            {/* Explainable AI Behavioral Analysis */}
            <div className="p-4 bg-[#E4EFC8]/40 rounded-2xl border border-[#5F7F24]/30 text-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-bold text-[#1B260D] flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4 text-[#5F7F24]" />
                  Explainable Behavioral Analytics
                </span>
                {selectedEvent.extra_data?.confidence != null && (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24]/30">
                    Confidence: {(Number(selectedEvent.extra_data.confidence) * 100).toFixed(0)}%
                  </span>
                )}
              </div>
              <p className="text-[#1A1C19] font-medium leading-relaxed">
                {selectedEvent.extra_data?.explanation || selectedEvent.description}
              </p>
              {selectedEvent.extra_data?.rule_id && (
                <div className="flex items-center gap-2 pt-1 border-t border-[#5F7F24]/20 text-[10px] text-[#747970]">
                  <span>Rule ID: {selectedEvent.extra_data.rule_id}</span>
                  {selectedEvent.extra_data?.position && (
                    <span>• Pos: [{selectedEvent.extra_data.position.join(', ')}]</span>
                  )}
                </div>
              )}
            </div>

            {/* Actions Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[#EEF1EC]">
              <div className="flex items-center gap-2">
                {selectedEvent.source_type === 'LIVE' && onNavigateTab && (
                  <button
                    onClick={() => {
                      setSelectedEvent(null);
                      onNavigateTab('cameras');
                    }}
                    className="px-4 py-2 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] font-semibold text-xs rounded-full border border-[#C4C8C0]/50 transition-colors flex items-center gap-1.5 cursor-pointer shadow-xs"
                  >
                    <Video className="w-3.5 h-3.5 text-[#5F7F24]" /> View Live Camera
                  </button>
                )}

                {selectedEvent.source_type === 'VIDEO_ANALYSIS' && onNavigateTab && (
                  <button
                    onClick={() => {
                      setSelectedEvent(null);
                      onNavigateTab('investigation');
                    }}
                    className="px-4 py-2 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] font-semibold text-xs rounded-full border border-[#C4C8C0]/50 transition-colors flex items-center gap-1.5 cursor-pointer shadow-xs"
                  >
                    <FileVideo className="w-3.5 h-3.5 text-[#5F7F24]" /> View Video Investigation
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2">
                {selectedEvent.status === 'NEW' && (
                  <button
                    disabled={actionLoading}
                    onClick={() => handleAcknowledge(selectedEvent.id)}
                    className="px-4 py-2 bg-[#FFDDAF] hover:bg-[#ffd199] text-[#8A5700] font-semibold text-xs rounded-full border border-[#8A5700]/30 shadow-xs transition-colors cursor-pointer"
                  >
                    Acknowledge
                  </button>
                )}

                {(selectedEvent.status === 'NEW' || selectedEvent.status === 'ACKNOWLEDGED') && (
                  <button
                    disabled={actionLoading}
                    onClick={() => handleInvestigate(selectedEvent.id)}
                    className="px-4 py-2 bg-[#CCE5FF] hover:bg-[#b8daff] text-[#386A8F] font-semibold text-xs rounded-full border border-[#386A8F]/30 shadow-xs transition-colors cursor-pointer"
                  >
                    Investigate
                  </button>
                )}

                {selectedEvent.status !== 'RESOLVED' && (
                  <button
                    disabled={actionLoading}
                    onClick={() => handleResolve(selectedEvent.id)}
                    className="px-5 py-2 bg-[#5F7F24] hover:bg-[#4e6a1d] text-white font-semibold text-xs rounded-full shadow-xs transition-all cursor-pointer"
                  >
                    Resolve Incident
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
