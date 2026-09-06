import React, { useEffect, useState, useRef } from 'react';
import {
  Cpu,
  AlertTriangle,
  Clock,
  MapPin,
  RefreshCw,
  AlertCircle,
  ChevronRight,
  Play,
  Sliders,
  X,
  ArrowUpRight,
  Car,
  FileSearch,
  Camera as CameraIcon,
  CheckCircle2,
} from 'lucide-react';
import { dashboardApi } from '../api/dashboard';
import type {
  DashboardKPIResponse,
  DashboardActivityItem,
  DashboardMapCamera,
} from '../api/dashboard';
import { eventsApi } from '../api/events';
import type { SecurityAlert } from '../types/events';
import { behaviorApi } from '../api/behavior';
import type { BehaviorRule, BehaviorStats } from '../api/behavior';
import { vehiclesApi } from '../api/vehicles';
import type { VehicleStats } from '../types/vehicle';

interface CommandCenterPageProps {
  onNavigateTab: (
    tab:
      | 'dashboard'
      | 'cameras'
      | 'investigation'
      | 'events'
      | 'anpr'
      | 'identities'
      | 'cases'
      | 'analytics'
  ) => void;
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const CommandCenterPage: React.FC<CommandCenterPageProps> = ({ onNavigateTab }) => {
  const [kpi, setKpi] = useState<DashboardKPIResponse | null>(null);
  const [activity, setActivity] = useState<DashboardActivityItem[]>([]);
  const [mapCameras, setMapCameras] = useState<DashboardMapCamera[]>([]);
  const [activeAlerts, setActiveAlerts] = useState<SecurityAlert[]>([]);
  const [selectedCameraId, setSelectedCameraId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [wsConnected, setWsConnected] = useState(false);
  const [streamFrameUrl, setStreamFrameUrl] = useState<string | null>(null);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);

  // Vehicle Identification state
  const [vehicleStats, setVehicleStats] = useState<VehicleStats | null>(null);

  // Behavioral Analytics state
  const [behaviorRules, setBehaviorRules] = useState<BehaviorRule[]>([]);
  const [behaviorStats, setBehaviorStats] = useState<BehaviorStats | null>(null);
  const [showRulesModal, setShowRulesModal] = useState(false);
  const [savingRule, setSavingRule] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const frameIntervalRef = useRef<any>(null);

  // Load dashboard data
  const loadData = async () => {
    try {
      const [kpiRes, actRes, mapRes, alertsRes, rulesRes, statsRes, vehStatsRes] = await Promise.all([
        dashboardApi.getKPIs(),
        dashboardApi.getActivity(15),
        dashboardApi.getMap(),
        eventsApi.listAlerts({ status: 'NEW', page_size: 8 }),
        behaviorApi.getRules().catch(() => []),
        behaviorApi.getStats().catch(() => null),
        vehiclesApi.getStats().catch(() => null),
      ]);

      setKpi(kpiRes);
      setActivity(actRes.items);
      setMapCameras(mapRes.cameras);
      setActiveAlerts(alertsRes.items);
      setBehaviorRules(rulesRes);
      setBehaviorStats(statsRes);
      setVehicleStats(vehStatsRes);

      // Auto-select first streaming or available camera
      if (!selectedCameraId && mapRes.cameras.length > 0) {
        const streaming = mapRes.cameras.find((c) => c.is_streaming);
        setSelectedCameraId(streaming ? streaming.id : mapRes.cameras[0].id);
      }
    } catch (err) {
      console.error('Failed to load command center data:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveRule = async (rule: BehaviorRule) => {
    try {
      setSavingRule(true);
      const updated = await behaviorApi.updateRule(rule.rule_id, {
        enabled: rule.enabled,
        severity: rule.severity,
        parameters: rule.parameters,
      });
      setBehaviorRules((prev) => prev.map((r) => (r.rule_id === updated.rule_id ? updated : r)));
    } catch (e) {
      console.error('Failed to update behavioral rule:', e);
    } finally {
      setSavingRule(false);
    }
  };

  // WebSocket for real-time alerts
  useEffect(() => {
    loadData();

    // Polling fallback every 12 seconds
    const pollInterval = setInterval(() => {
      loadData();
    }, 12000);

    // Setup WebSocket
    const wsUrl = eventsApi.getWebSocketUrl();
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsConnected(true);
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'NEW_ALERT' && data.alert) {
          setActiveAlerts((prev) => [data.alert, ...prev.slice(0, 7)]);
          if (data.event) {
            const newAct: DashboardActivityItem = {
              id: data.event.id,
              item_type: 'EVENT',
              title: `${data.event.event_type.replace('_', ' ')} in '${data.event.zone_name || 'Restricted Zone'}'`,
              description: data.event.description || `Live alert on camera ${data.event.camera_id}`,
              severity: data.event.severity,
              status: data.event.status,
              source_type: data.event.source_type,
              source_name: data.event.camera_id,
              timestamp: data.event.timestamp || new Date().toISOString(),
              action_target_id: data.event.id,
            };
            setActivity((prev) => [newAct, ...prev.slice(0, 14)]);
          }
          dashboardApi.getKPIs().then(setKpi).catch(() => {});
        } else if (data.type === 'ALERT_STATUS_CHANGED' || data.type === 'EVENT_STATUS_CHANGED') {
          if (data.alert_id) {
            setActiveAlerts((prev) =>
              prev.map((a) => (a.id === data.alert_id ? { ...a, status: data.status } : a))
            );
          }
          if (data.event_id) {
            setActivity((prev) =>
              prev.map((act) => (act.id === data.event_id ? { ...act, status: data.status } : act))
            );
          }
          dashboardApi.getKPIs().then(setKpi).catch(() => {});
        } else if (data.type === 'SYSTEM_ALERT') {
          dashboardApi.getKPIs().then(setKpi).catch(() => {});
        }
      } catch (err) {
        console.error('WebSocket parse error:', err);
      }
    };

    ws.onclose = () => {
      setWsConnected(false);
    };

    return () => {
      clearInterval(pollInterval);
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  // Update stream frame preview
  useEffect(() => {
    if (frameIntervalRef.current) {
      clearInterval(frameIntervalRef.current);
    }

    if (!selectedCameraId) {
      setStreamFrameUrl(null);
      return;
    }

    const selectedCam = mapCameras.find((c) => c.id === selectedCameraId);
    if (!selectedCam || !selectedCam.is_streaming) {
      setStreamFrameUrl(null);
      return;
    }

    const updateFrame = () => {
      setStreamFrameUrl(`${API_BASE}/api/v1/streams/${selectedCameraId}/frame?overlay=true&t=${Date.now()}`);
    };

    updateFrame();
    frameIntervalRef.current = setInterval(updateFrame, 750);

    return () => {
      if (frameIntervalRef.current) {
        clearInterval(frameIntervalRef.current);
      }
    };
  }, [selectedCameraId, mapCameras]);

  // Alert actions
  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      setActionLoadingId(alertId);
      await eventsApi.acknowledgeAlert(alertId);
      setActiveAlerts((prev) => prev.filter((a) => a.id !== alertId));
      loadData();
    } catch (e) {
      console.error('Failed to acknowledge alert:', e);
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleResolveAlert = async (alertId: string) => {
    try {
      setActionLoadingId(alertId);
      await eventsApi.resolveAlert(alertId);
      setActiveAlerts((prev) => prev.filter((a) => a.id !== alertId));
      loadData();
    } catch (e) {
      console.error('Failed to resolve alert:', e);
    } finally {
      setActionLoadingId(null);
    }
  };

  const selectedCam = mapCameras.find((c) => c.id === selectedCameraId);
  const unresolvedCount = kpi?.alerts.unresolved ?? activeAlerts.length;

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Top Operational Context Bar */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl px-5 py-3 text-[#1A1C19] flex flex-col md:flex-row md:items-center justify-between gap-3 shadow-xs">
        {/* Left: Operational Status & Summary */}
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                wsConnected ? 'bg-[#286B3A]' : 'bg-[#8A5700]'
              }`}
            />
            <span className="font-semibold text-[#1A1C19]">Border Monitoring</span>
            <span className="text-[#747970] text-[11px] font-medium">
              {wsConnected ? 'LIVE SYNC' : 'OFFLINE'}
            </span>
          </div>

          <span className="text-[#C4C8C0] hidden sm:inline">|</span>

          {/* Quick status chips */}
          <div className="flex items-center gap-2 text-xs text-[#44483E]">
            <span className="text-[#747970]">Cameras:</span>
            <span className="font-semibold text-[#1A1C19]">
              {kpi?.cameras.active ?? 0} / {kpi?.cameras.total ?? 0} active
            </span>
          </div>

          <span className="text-[#C4C8C0] hidden sm:inline">|</span>

          <div className="flex items-center gap-2 text-xs text-[#44483E]">
            <span className="text-[#747970]">Streams:</span>
            <span className="font-semibold text-[#286B3A]">
              {kpi?.streams.active_streams ?? 0} online
            </span>
          </div>

          <span className="text-[#C4C8C0] hidden sm:inline">|</span>

          {/* Active incidents indicator */}
          <div
            onClick={() => onNavigateTab('events')}
            className={`flex items-center gap-1.5 px-3 py-1 rounded-full cursor-pointer transition-all ${
              unresolvedCount > 0
                ? 'bg-[#FFDAD6] text-[#BA1A1A] border border-[#BA1A1A]/30 font-semibold'
                : 'text-[#747970] hover:text-[#1A1C19]'
            }`}
          >
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>{unresolvedCount} Active {unresolvedCount === 1 ? 'Incident' : 'Incidents'}</span>
          </div>
        </div>

        {/* Right: Engine profile & Behavioral rules shortcut */}
        <div className="flex items-center gap-2 text-xs">
          <div className="hidden lg:flex items-center gap-1.5 px-3 py-1 bg-[#EEF1EC] rounded-full text-[11px] text-[#44483E] border border-[#C4C8C0]/50 font-medium">
            <Cpu className="w-3.5 h-3.5 text-[#5F7F24]" />
            <span>{kpi?.ai.profile_display_name || 'YOLO26 Perception'}</span>
          </div>

          <button
            onClick={() => setShowRulesModal(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/60 text-[#1B260D] rounded-full transition-all text-xs font-medium cursor-pointer shadow-xs"
            title="Configure Behavioral Detection Rules"
          >
            <Sliders className="w-3.5 h-3.5 text-[#5F7F24]" />
            <span>Threat Rules</span>
            {behaviorRules.filter((r) => r.enabled).length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-[#5F7F24] text-white text-[10px] font-bold">
                {behaviorRules.filter((r) => r.enabled).length}
              </span>
            )}
          </button>

          <button
            onClick={() => {
              setLoading(true);
              loadData();
            }}
            disabled={loading}
            className="p-2 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/60 text-[#1A1C19] transition-all cursor-pointer shadow-xs disabled:opacity-50"
            title="Refresh Data"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#5F7F24] ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Primary Workspace: Live Surveillance Anchor (~65%) + Active Incidents Queue (~35%) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* LEFT / PRIMARY ANCHOR: Live Border Surveillance Viewport (8 of 12 columns) */}
        <div className="lg:col-span-8 space-y-3">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 overflow-hidden flex flex-col shadow-xs">
            {/* Viewport Header */}
            <div className="px-5 py-3 bg-[#F3F5F0] border-b border-[#C4C8C0]/40 flex items-center justify-between text-xs text-[#1A1C19]">
              <div className="flex items-center gap-2.5 min-w-0">
                <span
                  className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                    selectedCam?.is_streaming ? 'bg-[#286B3A]' : 'bg-[#747970]'
                  }`}
                />
                <span className="font-bold text-[#1A1C19] truncate text-sm">
                  {selectedCam ? selectedCam.name : 'Select Camera'}
                </span>
                {selectedCam?.location_description && (
                  <span className="text-[#747970] truncate hidden sm:inline">
                    · {selectedCam.location_description}
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold border ${
                    selectedCam?.is_streaming
                      ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
                      : 'bg-[#EEF1EC] text-[#747970] border-[#C4C8C0]/50'
                  }`}
                >
                  {selectedCam?.is_streaming ? 'LIVE STREAM' : 'STANDBY'}
                </span>

                <button
                  onClick={() => onNavigateTab('cameras')}
                  className="px-3 py-1 rounded-full bg-white hover:bg-[#EEF1EC] text-[#1A1C19] border border-[#C4C8C0]/60 transition-colors text-xs font-medium flex items-center gap-1 cursor-pointer shadow-xs"
                >
                  <span>All Cameras</span>
                  <ArrowUpRight className="w-3.5 h-3.5 text-[#5F7F24]" />
                </button>
              </div>
            </div>

            {/* Video Canvas: Video Dominates with Clean Empty State */}
            <div className="relative aspect-video bg-[#1A1C19] flex items-center justify-center overflow-hidden">
              {streamFrameUrl ? (
                <>
                  <img
                    src={streamFrameUrl}
                    alt="Live Surveillance Feed"
                    className="w-full h-full object-contain"
                  />
                  {/* Subtle Clean Overlay */}
                  <div className="absolute top-3 left-3 bg-white/90 backdrop-blur-xs px-3 py-1 rounded-full text-xs font-semibold text-[#1A1C19] flex items-center gap-2 border border-[#C4C8C0]/60 shadow-xs">
                    <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
                    <span>{selectedCam?.name}</span>
                    {selectedCam?.location_description && (
                      <span className="text-[#747970] font-normal">({selectedCam.location_description})</span>
                    )}
                  </div>

                  {kpi?.streams.avg_fps ? (
                    <div className="absolute top-3 right-3 bg-white/90 backdrop-blur-xs px-2.5 py-1 rounded-full text-[11px] font-semibold text-[#44483E] border border-[#C4C8C0]/60 shadow-xs">
                      {kpi.streams.avg_fps} FPS
                    </div>
                  ) : null}
                </>
              ) : (
                /* Material 3 Clean Empty State per prompt requirements */
                <div className="w-full h-full flex flex-col items-center justify-center p-8 text-center bg-[#EEF1EC]">
                  <div className="w-14 h-14 rounded-full bg-white flex items-center justify-center text-[#747970] shadow-xs mb-3 border border-[#C4C8C0]/50">
                    <CameraIcon className="w-7 h-7 text-[#5F7F24]" />
                  </div>
                  <h3 className="text-base font-bold text-[#1A1C19]">Camera offline / standby</h3>
                  <p className="text-xs text-[#747970] max-w-sm mt-1 mb-4">
                    {selectedCam?.is_streaming
                      ? 'Establishing real-time video stream packets...'
                      : 'Select an active camera to begin monitoring or activate a stream in Camera Feeds.'}
                  </p>
                  <button
                    onClick={() => onNavigateTab('cameras')}
                    className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#5F7F24] hover:bg-[#4e6a1d] text-white text-xs font-semibold transition-all shadow-xs cursor-pointer"
                  >
                    <Play className="w-3.5 h-3.5 fill-current" />
                    <span>Manage Camera Feeds</span>
                  </button>
                </div>
              )}
            </div>

            {/* Quick Camera Post Selector Strip */}
            <div className="px-4 py-2.5 bg-[#F3F5F0] border-t border-[#C4C8C0]/40 flex items-center gap-2 overflow-x-auto">
              <span className="text-[10px] text-[#747970] font-bold uppercase tracking-wider shrink-0 mr-1">
                POSTS:
              </span>
              {mapCameras.map((cam) => {
                const isSelected = selectedCameraId === cam.id;
                const hasAlert = cam.active_alerts_count > 0;
                return (
                  <button
                    key={cam.id}
                    onClick={() => setSelectedCameraId(cam.id)}
                    className={`px-3 py-1 rounded-full text-xs transition-all flex items-center gap-1.5 whitespace-nowrap cursor-pointer border ${
                      isSelected
                        ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24] font-semibold shadow-xs'
                        : 'bg-white hover:bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60'
                    }`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        hasAlert
                          ? 'bg-[#BA1A1A]'
                          : cam.is_streaming
                          ? 'bg-[#286B3A]'
                          : 'bg-[#747970]'
                      }`}
                    />
                    <span>{cam.name}</span>
                    {hasAlert && (
                      <span className="px-1.5 py-0.2 rounded-full bg-[#BA1A1A] text-white text-[9px] font-bold">
                        {cam.active_alerts_count}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT: Active Incidents Queue (4 of 12 columns) */}
        <div className="lg:col-span-4 space-y-3">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 flex flex-col shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-[#EEF1EC] mb-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-[#BA1A1A]" />
                <h2 className="text-xs font-bold uppercase tracking-wider text-[#1A1C19]">
                  Active Incidents Queue
                </h2>
              </div>
              <button
                onClick={() => onNavigateTab('events')}
                className="text-xs text-[#5F7F24] hover:underline transition-colors flex items-center gap-0.5 font-semibold cursor-pointer"
              >
                <span>View All ({unresolvedCount})</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* Compact Prioritized Incident List */}
            <div className="space-y-2.5 overflow-y-auto max-h-[500px] pr-0.5">
              {activeAlerts.length === 0 ? (
                <div className="text-center py-12 px-4 bg-[#F8F9F6] rounded-xl border border-[#C4C8C0]/40">
                  <div className="w-10 h-10 rounded-full bg-[#ABF5B4]/40 text-[#286B3A] flex items-center justify-center mx-auto mb-2">
                    <CheckCircle2 className="w-5 h-5" />
                  </div>
                  <p className="text-xs font-bold text-[#1A1C19]">Perimeter Normal</p>
                  <p className="text-[11px] text-[#747970] mt-0.5">
                    No active threat incidents pending triage.
                  </p>
                </div>
              ) : (
                activeAlerts.map((alt) => {
                  const isCritical = alt.severity === 'CRITICAL';
                  const isHigh = alt.severity === 'HIGH';

                  return (
                    <div
                      key={alt.id}
                      className="p-3.5 rounded-xl border border-[#C4C8C0]/50 bg-white hover:border-[#5F7F24]/50 transition-all space-y-2 shadow-xs"
                    >
                      {/* Top Row: Severity + Title + Time */}
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                              isCritical
                                ? 'bg-[#FFDAD6] text-[#BA1A1A] border border-[#BA1A1A]/30'
                                : isHigh
                                ? 'bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30'
                                : 'bg-[#CCE5FF] text-[#386A8F] border border-[#386A8F]/30'
                            }`}
                          >
                            {alt.severity}
                          </span>
                          <h3 className="font-bold text-xs text-[#1A1C19] leading-tight">
                            {alt.title}
                          </h3>
                        </div>
                        <span className="text-[11px] text-[#747970] shrink-0 font-medium">
                          {new Date(alt.created_at).toLocaleTimeString([], {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </span>
                      </div>

                      {/* Location & Target */}
                      <div className="text-[11px] text-[#44483E] flex items-center gap-2">
                        <span className="font-medium text-[#1A1C19]">
                          {alt.event?.zone_name || 'Sector Alpha'} · {alt.event?.camera_id || 'Cam 01'}
                        </span>
                        {alt.event?.track_id ? (
                          <>
                            <span className="text-[#C4C8C0]">•</span>
                            <span className="text-[#747970]">Target #{alt.event.track_id}</span>
                          </>
                        ) : null}
                      </div>

                      {/* Brief Explanation */}
                      <p className="text-xs text-[#44483E] line-clamp-2 leading-relaxed">
                        {alt.message}
                      </p>

                      {/* Actions */}
                      <div className="pt-2 border-t border-[#EEF1EC] flex items-center justify-between gap-2">
                        <button
                          onClick={() => onNavigateTab('events')}
                          className="text-xs font-semibold text-[#5F7F24] hover:underline transition-colors cursor-pointer"
                        >
                          View Details →
                        </button>

                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => handleAcknowledgeAlert(alt.id)}
                            disabled={actionLoadingId === alt.id}
                            className="px-3 py-1 rounded-full text-xs font-semibold bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] border border-[#C4C8C0]/50 transition-colors cursor-pointer disabled:opacity-50 shadow-xs"
                          >
                            {actionLoadingId === alt.id ? 'Updating...' : 'Ack'}
                          </button>
                          <button
                            onClick={() => handleResolveAlert(alt.id)}
                            disabled={actionLoadingId === alt.id}
                            className="px-3 py-1 rounded-full text-xs font-semibold bg-[#5F7F24] hover:bg-[#4e6a1d] text-white transition-all cursor-pointer disabled:opacity-50 shadow-xs"
                          >
                            Resolve
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Supporting Workspace: Zone Telemetry & Activity Log (Progressive Disclosure) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Zone & Behavioral Telemetry (7 cols) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-5 space-y-4 shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-[#EEF1EC]">
              <div className="flex items-center gap-2">
                <MapPin className="w-4 h-4 text-[#5F7F24]" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#1A1C19]">
                  Perimeter Activity & Behavioral Telemetry
                </h3>
              </div>
              <span className="text-xs text-[#747970]">
                {behaviorRules.filter((r) => r.enabled).length} Active Rules
              </span>
            </div>

            {/* Behavioral Metrics Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[10px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Loitering
                </span>
                <span className="text-lg font-bold text-[#1A1C19] mt-0.5 block">
                  {behaviorStats?.metrics.loitering_count ?? 0}
                </span>
              </div>

              <div className="p-3 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[10px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Repeated Entry
                </span>
                <span className="text-lg font-bold text-[#1A1C19] mt-0.5 block">
                  {behaviorStats?.metrics.repeated_entry_count ?? 0}
                </span>
              </div>

              <div className="p-3 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[10px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Direction Violations
                </span>
                <span className="text-lg font-bold text-[#1A1C19] mt-0.5 block">
                  {behaviorStats?.metrics.direction_violation_count ?? 0}
                </span>
              </div>

              <div className="p-3 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[10px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Zone Intrusion
                </span>
                <span className="text-lg font-bold text-[#1A1C19] mt-0.5 block">
                  {behaviorStats?.metrics.restricted_zone_count ?? 0}
                </span>
              </div>
            </div>

            {/* Camera Post Status Table */}
            <div className="pt-2">
              <div className="text-[11px] font-bold text-[#747970] uppercase tracking-wider mb-2">
                Camera Post Status
              </div>
              <div className="divide-y divide-[#EEF1EC] text-xs">
                {mapCameras.map((cam) => (
                  <div
                    key={cam.id}
                    onClick={() => setSelectedCameraId(cam.id)}
                    className={`py-2 px-3 rounded-xl flex items-center justify-between transition-colors cursor-pointer ${
                      selectedCameraId === cam.id
                        ? 'bg-[#E4EFC8] text-[#1B260D]'
                        : 'hover:bg-[#F3F5F0] text-[#44483E]'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`w-2 h-2 rounded-full ${
                          cam.active_alerts_count > 0
                            ? 'bg-[#BA1A1A]'
                            : cam.is_streaming
                            ? 'bg-[#286B3A]'
                            : 'bg-[#747970]'
                        }`}
                      />
                      <span className="font-semibold text-[#1A1C19]">{cam.name}</span>
                      <span className="text-[11px] text-[#747970] hidden sm:inline">
                        {cam.location_description || 'Fixed Mount'}
                      </span>
                    </div>

                    <div className="flex items-center gap-2.5 text-[11px]">
                      <span
                        className={`px-2 py-0.2 rounded-full font-semibold ${
                          cam.is_streaming
                            ? 'bg-[#ABF5B4] text-[#286B3A]'
                            : 'bg-[#EEF1EC] text-[#747970]'
                        }`}
                      >
                        {cam.is_streaming ? 'STREAMING' : 'OFFLINE'}
                      </span>
                      {cam.active_alerts_count > 0 && (
                        <span className="px-2 py-0.2 rounded-full bg-[#FFDAD6] text-[#BA1A1A] font-bold">
                          {cam.active_alerts_count} ALERTS
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Right: Surveillance Ledger Timeline & Shortcuts (5 cols) */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-5 space-y-4 shadow-xs">
            <div className="flex items-center justify-between pb-3 border-b border-[#EEF1EC]">
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-[#5F7F24]" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#1A1C19]">
                  Surveillance Event Log
                </h3>
              </div>
              <button
                onClick={() => onNavigateTab('events')}
                className="text-xs font-semibold text-[#5F7F24] hover:underline transition-colors cursor-pointer"
              >
                Full History →
              </button>
            </div>

            {/* Activity Entries */}
            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {activity.length === 0 ? (
                <div className="text-center py-8 text-[#747970] text-xs">
                  No recent activity logged.
                </div>
              ) : (
                activity.slice(0, 7).map((act) => (
                  <div
                    key={act.id}
                    className="flex items-start gap-2.5 p-2.5 rounded-xl hover:bg-[#F3F5F0] transition-colors border border-[#C4C8C0]/30"
                  >
                    <div
                      className={`p-1.5 rounded-lg shrink-0 mt-0.5 ${
                        act.severity === 'HIGH' || act.severity === 'CRITICAL'
                          ? 'bg-[#FFDAD6] text-[#BA1A1A]'
                          : 'bg-[#EEF1EC] text-[#586249]'
                      }`}
                    >
                      <AlertCircle className="w-3.5 h-3.5" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-[#1A1C19] truncate">{act.title}</p>
                      <div className="flex items-center gap-2 text-[11px] text-[#747970] mt-0.5">
                        <span>
                          {new Date(act.timestamp).toLocaleTimeString([], {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </span>
                        <span>•</span>
                        <span>{act.source_type}</span>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Investigation Shortcuts Strip */}
            <div className="pt-3 border-t border-[#EEF1EC] flex items-center gap-2.5">
              <button
                onClick={() => onNavigateTab('investigation')}
                className="flex-1 py-2 px-3 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/50 text-[#1B260D] text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 cursor-pointer shadow-xs"
              >
                <FileSearch className="w-3.5 h-3.5 text-[#5F7F24]" />
                <span>Forensic Video</span>
              </button>

              <button
                onClick={() => onNavigateTab('anpr')}
                className="flex-1 py-2 px-3 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/50 text-[#1B260D] text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 cursor-pointer shadow-xs"
              >
                <Car className="w-3.5 h-3.5 text-[#8A5700]" />
                <span>Vehicle ANPR ({vehicleStats?.total_vehicles ?? 0})</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Behavioral Threat Rules Configuration Modal */}
      {showRulesModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-2xl w-full overflow-hidden flex flex-col max-h-[85vh]">
            {/* Modal Header */}
            <div className="px-6 py-4 border-b border-[#C4C8C0]/40 flex items-center justify-between bg-[#F3F5F0]">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-xl bg-[#E4EFC8] text-[#1B260D]">
                  <Sliders className="w-4 h-4 text-[#5F7F24]" />
                </div>
                <div>
                  <h3 className="font-bold text-sm text-[#1A1C19]">Behavioral Threat Detection Rules</h3>
                  <p className="text-xs text-[#747970]">
                    Configure real-time parameters for perimeter alarms
                  </p>
                </div>
              </div>
              <button
                onClick={() => setShowRulesModal(false)}
                className="p-1.5 rounded-full hover:bg-white text-[#747970] hover:text-[#1A1C19] transition-colors cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Modal Body: Rules List */}
            <div className="p-6 overflow-y-auto space-y-4 divide-y divide-[#EEF1EC]">
              {behaviorRules.map((rule) => (
                <div key={rule.rule_id} className="pt-4 first:pt-0 space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-xs text-[#1A1C19]">{rule.name}</span>
                        <span className="px-2 py-0.2 rounded-full text-[10px] font-semibold uppercase bg-[#EEF1EC] text-[#44483E]">
                          {rule.rule_type}
                        </span>
                        <span
                          className={`px-2 py-0.2 rounded-full text-[10px] font-bold uppercase ${
                            rule.severity === 'CRITICAL'
                              ? 'bg-[#FFDAD6] text-[#BA1A1A]'
                              : rule.severity === 'HIGH'
                              ? 'bg-[#FFDDAF] text-[#8A5700]'
                              : 'bg-[#CCE5FF] text-[#386A8F]'
                          }`}
                        >
                          {rule.severity}
                        </span>
                      </div>
                      <p className="text-xs text-[#747970] mt-1">{rule.description}</p>
                    </div>

                    {/* Enable Toggle Switch */}
                    <button
                      onClick={() =>
                        handleSaveRule({
                          ...rule,
                          enabled: !rule.enabled,
                        })
                      }
                      className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                        rule.enabled ? 'bg-[#5F7F24]' : 'bg-[#C4C8C0]'
                      }`}
                    >
                      <span
                        className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-sm transition duration-200 ease-in-out ${
                          rule.enabled ? 'translate-x-5' : 'translate-x-0'
                        }`}
                      />
                    </button>
                  </div>

                  {/* Rule Parameters Editing Form */}
                  <div className="bg-[#F3F5F0] p-3.5 rounded-2xl border border-[#C4C8C0]/40 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    {rule.rule_type === 'LOITERING' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                          Loitering Dwell (sec)
                        </label>
                        <input
                          type="number"
                          value={rule.parameters.loitering_threshold_seconds ?? 15}
                          onChange={(e) => {
                            const val = parseFloat(e.target.value) || 10;
                            setBehaviorRules((prev) =>
                              prev.map((r) =>
                                r.rule_id === rule.rule_id
                                  ? {
                                      ...r,
                                      parameters: {
                                        ...r.parameters,
                                        loitering_threshold_seconds: val,
                                      },
                                    }
                                  : r
                              )
                            );
                          }}
                          className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                        />
                      </div>
                    )}

                    {rule.rule_type === 'REPEATED_ZONE_ENTRY' && (
                      <>
                        <div>
                          <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                            Max Entries
                          </label>
                          <input
                            type="number"
                            value={rule.parameters.max_entries ?? 3}
                            onChange={(e) => {
                              const val = parseInt(e.target.value, 10) || 2;
                              setBehaviorRules((prev) =>
                                prev.map((r) =>
                                  r.rule_id === rule.rule_id
                                    ? { ...r, parameters: { ...r.parameters, max_entries: val } }
                                    : r
                                )
                              );
                            }}
                            className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                            Window (sec)
                          </label>
                          <input
                            type="number"
                            value={rule.parameters.window_seconds ?? 60}
                            onChange={(e) => {
                              const val = parseFloat(e.target.value) || 30;
                              setBehaviorRules((prev) =>
                                prev.map((r) =>
                                  r.rule_id === rule.rule_id
                                    ? { ...r, parameters: { ...r.parameters, window_seconds: val } }
                                    : r
                                )
                              );
                            }}
                            className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                          />
                        </div>
                      </>
                    )}

                    {rule.rule_type === 'DIRECTION_VIOLATION' && (
                      <>
                        <div>
                          <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                            Angle (deg)
                          </label>
                          <input
                            type="number"
                            value={rule.parameters.expected_angle_deg ?? 90}
                            onChange={(e) => {
                              const val = parseFloat(e.target.value) || 0;
                              setBehaviorRules((prev) =>
                                prev.map((r) =>
                                  r.rule_id === rule.rule_id
                                    ? { ...r, parameters: { ...r.parameters, expected_angle_deg: val } }
                                    : r
                                )
                              );
                            }}
                            className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                            Tolerance (deg)
                          </label>
                          <input
                            type="number"
                            value={rule.parameters.tolerance_deg ?? 60}
                            onChange={(e) => {
                              const val = parseFloat(e.target.value) || 45;
                              setBehaviorRules((prev) =>
                                prev.map((r) =>
                                  r.rule_id === rule.rule_id
                                    ? { ...r, parameters: { ...r.parameters, tolerance_deg: val } }
                                    : r
                                )
                              );
                            }}
                            className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                          />
                        </div>
                      </>
                    )}

                    {rule.rule_type === 'RAPID_MOVEMENT' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                          Speed (px/s)
                        </label>
                        <input
                          type="number"
                          value={rule.parameters.speed_threshold_px_per_sec ?? 250}
                          onChange={(e) => {
                            const val = parseFloat(e.target.value) || 150;
                            setBehaviorRules((prev) =>
                              prev.map((r) =>
                                r.rule_id === rule.rule_id
                                  ? {
                                      ...r,
                                      parameters: {
                                        ...r.parameters,
                                        speed_threshold_px_per_sec: val,
                                      },
                                    }
                                  : r
                              )
                            );
                          }}
                          className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                        />
                      </div>
                    )}

                    {rule.rule_type === 'RESTRICTED_ZONE_ACTIVITY' && (
                      <div>
                        <label className="block text-[11px] font-medium text-[#44483E] mb-1">
                          Min Confidence
                        </label>
                        <input
                          type="number"
                          step="0.05"
                          min="0.1"
                          max="1.0"
                          value={rule.parameters.min_confidence ?? 0.5}
                          onChange={(e) => {
                            const val = parseFloat(e.target.value) || 0.5;
                            setBehaviorRules((prev) =>
                              prev.map((r) =>
                                r.rule_id === rule.rule_id
                                  ? {
                                      ...r,
                                      parameters: {
                                        ...r.parameters,
                                        min_confidence: val,
                                      },
                                    }
                                  : r
                              )
                            );
                          }}
                          className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none font-medium"
                        />
                      </div>
                    )}

                    <div>
                      <label className="block text-[11px] font-medium text-[#44483E] mb-1">Severity</label>
                      <select
                        value={rule.severity}
                        onChange={(e) => {
                          const sev = e.target.value;
                          setBehaviorRules((prev) =>
                            prev.map((r) => (r.rule_id === rule.rule_id ? { ...r, severity: sev } : r))
                          );
                        }}
                        className="w-full px-3 py-1.5 bg-white border border-[#C4C8C0] rounded-xl text-xs font-semibold text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none"
                      >
                        <option value="LOW">Low</option>
                        <option value="MEDIUM">Medium</option>
                        <option value="HIGH">High</option>
                        <option value="CRITICAL">Critical</option>
                      </select>
                    </div>

                    <div className="flex items-end">
                      <button
                        onClick={() => handleSaveRule(rule)}
                        disabled={savingRule}
                        className="w-full px-4 py-1.5 bg-[#5F7F24] hover:bg-[#4e6a1d] text-white rounded-xl text-xs font-semibold transition-all cursor-pointer disabled:opacity-50 shadow-xs"
                      >
                        {savingRule ? 'Applying...' : 'Apply Rule'}
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-3.5 border-t border-[#C4C8C0]/40 bg-[#F3F5F0] flex items-center justify-between text-xs text-[#747970]">
              <span>Changes take effect immediately across all active surveillance nodes.</span>
              <button
                onClick={() => setShowRulesModal(false)}
                className="px-4 py-1.5 rounded-full bg-white hover:bg-[#EEF1EC] text-[#1A1C19] font-semibold border border-[#C4C8C0] transition-colors cursor-pointer shadow-xs"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
