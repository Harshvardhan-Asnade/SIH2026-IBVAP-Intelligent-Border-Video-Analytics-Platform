import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  ShieldAlert,
  Car,
  Users,
  Video,
  RefreshCw,
  AlertTriangle,
} from 'lucide-react';
import { dashboardApi } from '../api/dashboard';
import type { DashboardKPIResponse } from '../api/dashboard';
import { behaviorApi } from '../api/behavior';
import type { BehaviorStats, BehaviorRule } from '../api/behavior';
import { vehiclesApi } from '../api/vehicles';
import type { VehicleStats } from '../types/vehicle';
import { facesApi } from '../api/faces';
import type { FaceRecognitionStats } from '../api/faces';
import { eventsApi } from '../api/events';
import type { EventSummary } from '../types/events';

export const AnalyticsPage: React.FC = () => {
  const [kpi, setKpi] = useState<DashboardKPIResponse | null>(null);
  const [behaviorStats, setBehaviorStats] = useState<BehaviorStats | null>(null);
  const [behaviorRules, setBehaviorRules] = useState<BehaviorRule[]>([]);
  const [vehicleStats, setVehicleStats] = useState<VehicleStats | null>(null);
  const [faceStats, setFaceStats] = useState<FaceRecognitionStats | null>(null);
  const [eventSummary, setEventSummary] = useState<EventSummary | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    try {
      setLoading(true);
      const [kpiRes, bStats, bRules, vStats, fStats, eSummary] = await Promise.all([
        dashboardApi.getKPIs().catch(() => null),
        behaviorApi.getStats().catch(() => null),
        behaviorApi.getRules().catch(() => []),
        vehiclesApi.getStats().catch(() => null),
        facesApi.getStats().catch(() => null),
        eventsApi.getSummary().catch(() => null),
      ]);

      setKpi(kpiRes);
      setBehaviorStats(bStats);
      setBehaviorRules(bRules);
      setVehicleStats(vStats);
      setFaceStats(fStats);
      setEventSummary(eSummary);
    } catch (err) {
      console.error('Failed to load analytics data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Top Header Card */}
      <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-5 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center">
            <BarChart3 className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-base font-bold text-[#1A1C19]">Operational Surveillance Analytics</h1>
            <p className="text-xs text-[#747970]">
              Perception telemetry, threat distribution, and perimeter activity trends
            </p>
          </div>
        </div>

        <button
          onClick={loadData}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1B260D] text-xs font-semibold border border-[#C4C8C0]/50 transition-colors shadow-xs cursor-pointer disabled:opacity-50 self-start sm:self-center"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#5F7F24] ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {/* KPI Overview Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Active Cameras</span>
            <Video className="w-4 h-4 text-[#5F7F24]" />
          </div>
          <div className="text-2xl font-bold text-[#1A1C19]">
            {kpi?.cameras.active ?? 0}{' '}
            <span className="text-xs font-normal text-[#747970]">/ {kpi?.cameras.total ?? 0}</span>
          </div>
          <span className="text-[11px] text-[#286B3A] font-medium mt-1 block">
            {kpi?.streams.active_streams ?? 0} streams online
          </span>
        </div>

        <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Unresolved Incidents</span>
            <AlertTriangle className="w-4 h-4 text-[#BA1A1A]" />
          </div>
          <div className="text-2xl font-bold text-[#BA1A1A]">
            {eventSummary?.unresolved_alerts ?? kpi?.alerts.unresolved ?? 0}
          </div>
          <span className="text-[11px] text-[#747970] mt-1 block">
            {eventSummary?.total_events ?? kpi?.total_events ?? 0} total logged
          </span>
        </div>

        <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Tracked Vehicles</span>
            <Car className="w-4 h-4 text-[#8A5700]" />
          </div>
          <div className="text-2xl font-bold text-[#1A1C19]">
            {vehicleStats?.total_vehicles ?? 0}
          </div>
          <span className="text-[11px] text-[#747970] mt-1 block">
            {vehicleStats?.total_sightings ?? 0} sightings recorded
          </span>
        </div>

        <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-4 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Enrolled Identities</span>
            <Users className="w-4 h-4 text-[#386A8F]" />
          </div>
          <div className="text-2xl font-bold text-[#1A1C19]">
            {faceStats?.enrolled_identities ?? 0}
          </div>
          <span className="text-[11px] text-[#747970] mt-1 block">
            {faceStats?.total_scanned ?? 0} matches processed
          </span>
        </div>
      </div>

      {/* Behavioral Threat Breakdown & AI Telemetry */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Behavioral Rule Metrics (7 cols) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between border-b border-[#EEF1EC] pb-3">
              <h2 className="text-sm font-bold text-[#1A1C19] flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-[#5F7F24]" />
                <span>Behavioral Threat Analytics</span>
              </h2>
              <span className="text-xs text-[#747970]">
                {behaviorRules.filter((r: BehaviorRule) => r.enabled).length} Active Rules
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[11px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Loitering
                </span>
                <span className="text-xl font-bold text-[#1A1C19] mt-1 block">
                  {behaviorStats?.metrics.loitering_count ?? 0}
                </span>
              </div>

              <div className="p-3.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[11px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Repeated Entry
                </span>
                <span className="text-xl font-bold text-[#1A1C19] mt-1 block">
                  {behaviorStats?.metrics.repeated_entry_count ?? 0}
                </span>
              </div>

              <div className="p-3.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[11px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Direction Violations
                </span>
                <span className="text-xl font-bold text-[#1A1C19] mt-1 block">
                  {behaviorStats?.metrics.direction_violation_count ?? 0}
                </span>
              </div>

              <div className="p-3.5 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
                <span className="text-[11px] font-semibold text-[#747970] uppercase tracking-wider block">
                  Zone Intrusions
                </span>
                <span className="text-xl font-bold text-[#1A1C19] mt-1 block">
                  {behaviorStats?.metrics.restricted_zone_count ?? 0}
                </span>
              </div>
            </div>

            {/* Active Rules List */}
            <div className="pt-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[#747970] mb-2.5">
                Active Detection Rules & Parameters
              </h3>
              <div className="divide-y divide-[#EEF1EC] text-xs">
                {behaviorRules.map((rule: BehaviorRule) => (
                  <div key={rule.rule_id} className="py-2.5 flex items-center justify-between">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-[#1A1C19]">{rule.name}</span>
                        <span
                          className={`px-2 py-0.2 rounded-full text-[10px] font-semibold ${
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
                      <p className="text-[11px] text-[#747970] mt-0.5">{rule.description}</p>
                    </div>

                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-medium border ${
                        rule.enabled
                          ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
                          : 'bg-[#EEF1EC] text-[#747970] border-[#C4C8C0]/60'
                      }`}
                    >
                      {rule.enabled ? 'ACTIVE' : 'MUTED'}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Right: Vehicle & Identity Distribution (5 cols) */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-bold text-[#1A1C19] flex items-center gap-2 border-b border-[#EEF1EC] pb-3">
              <Car className="w-4 h-4 text-[#5F7F24]" />
              <span>Vehicle Classification Breakdown</span>
            </h2>

            <div className="space-y-2 text-xs">
              {vehicleStats?.by_type && Object.keys(vehicleStats.by_type).length > 0 ? (
                Object.entries(vehicleStats.by_type).map(([vType, count]) => (
                  <div key={vType} className="flex items-center justify-between p-2.5 rounded-xl bg-[#F3F5F0]">
                    <span className="font-medium text-[#1A1C19] capitalize">{vType}</span>
                    <span className="font-bold text-[#1A1C19]">{String(count)}</span>
                  </div>
                ))
              ) : (
                <div className="py-6 text-center text-xs text-[#747970]">
                  No vehicles classified yet.
                </div>
              )}
            </div>

            <h2 className="text-sm font-bold text-[#1A1C19] flex items-center gap-2 border-b border-[#EEF1EC] pb-3 pt-2">
              <Users className="w-4 h-4 text-[#5F7F24]" />
              <span>Biometric Recognition Breakdown</span>
            </h2>

            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between p-2.5 rounded-xl bg-[#F3F5F0]">
                <span className="font-medium text-[#1A1C19]">Known Identity Matches</span>
                <span className="font-bold text-[#286B3A]">{faceStats?.known_matches ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-xl bg-[#F3F5F0]">
                <span className="font-medium text-[#1A1C19]">Unknown Faces Detected</span>
                <span className="font-bold text-[#8A5700]">{faceStats?.unknown_faces ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-xl bg-[#F3F5F0]">
                <span className="font-medium text-[#1A1C19]">Low Confidence Matches</span>
                <span className="font-bold text-[#BA1A1A]">{faceStats?.low_confidence ?? 0}</span>
              </div>
              <div className="flex items-center justify-between p-2.5 rounded-xl bg-[#F3F5F0]">
                <span className="font-medium text-[#1A1C19]">Total Enrolled Identities</span>
                <span className="font-bold text-[#1A1C19]">{faceStats?.enrolled_identities ?? 0}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
