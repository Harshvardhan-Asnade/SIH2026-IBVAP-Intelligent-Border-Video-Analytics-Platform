import React, { useEffect, useState, useRef } from 'react';
import {
  Car,
  Search,
  RefreshCw,
  ShieldCheck,
  Cpu,
  Layers,
  X,
  History,
  Clock,
  CheckCircle,
  Truck,
  Bus,
  Bike,
  ShieldAlert,
  Trash2,
  ArrowUpRight,
} from 'lucide-react';
import { anprApi } from '../api/anpr';
import type { ANPRRecord, ANPRStats } from '../api/anpr';
import { vehiclesApi } from '../api/vehicles';
import type { Vehicle, VehicleDetail, VehicleStats } from '../types/vehicle';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const ANPRPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'vehicles' | 'anpr'>('vehicles');

  // Vehicles State
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [vehicleStats, setVehicleStats] = useState<VehicleStats | null>(null);
  const [vehicleLoading, setVehicleLoading] = useState(true);
  const [vehicleTotal, setVehicleTotal] = useState(0);
  const [vehiclePage, setVehiclePage] = useState(1);

  // Vehicle Filters
  const [plateSearch, setPlateSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');
  const [cameraFilter, setCameraFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');

  // Selected Vehicle Detail
  const [selectedVehicle, setSelectedVehicle] = useState<VehicleDetail | null>(null);
  const [detailModalTab, setDetailModalTab] = useState<'sightings' | 'events'>('sightings');

  // Raw ANPR State
  const [records, setRecords] = useState<ANPRRecord[]>([]);
  const [stats, setStats] = useState<ANPRStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [sourceFilter, setSourceFilter] = useState<'ALL' | 'LIVE' | 'VIDEO_ANALYSIS'>('ALL');
  const [minConf, setMinConf] = useState<number>(0);
  const [page, setPage] = useState(1);
  const [totalRecords, setTotalRecords] = useState(0);
  const [selectedRecord, setSelectedRecord] = useState<ANPRRecord | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [wsLive, setWsLive] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);

  // Load Vehicles
  const loadVehicles = async () => {
    try {
      setVehicleLoading(true);
      const [listRes, statsRes] = await Promise.all([
        vehiclesApi.listVehicles({
          plate_number: plateSearch || undefined,
          vehicle_type: typeFilter === 'ALL' ? undefined : typeFilter,
          camera_id: cameraFilter || undefined,
          status: statusFilter === 'ALL' ? undefined : statusFilter,
          start_time: startTime ? new Date(startTime).toISOString() : undefined,
          end_time: endTime ? new Date(endTime).toISOString() : undefined,
          page: vehiclePage,
          page_size: 15,
        }),
        vehiclesApi.getStats(),
      ]);
      setVehicles(listRes.items);
      setVehicleTotal(listRes.total);
      setVehicleStats(statsRes);
    } catch (err) {
      console.error('Failed to load vehicles data:', err);
    } finally {
      setVehicleLoading(false);
    }
  };

  // Load ANPR records
  const loadANPRData = async () => {
    try {
      setLoading(true);
      const [recordsRes, statsRes] = await Promise.all([
        anprApi.listRecords({
          plate_text: searchQuery || undefined,
          source_type: sourceFilter === 'ALL' ? undefined : sourceFilter,
          min_confidence: minConf > 0 ? minConf / 100.0 : undefined,
          page,
          page_size: 18,
        }),
        anprApi.getStats(),
      ]);
      setRecords(recordsRes.items);
      setTotalRecords(recordsRes.total);
      setStats(statsRes);
    } catch (err) {
      console.error('Failed to load ANPR data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'vehicles') {
      loadVehicles();
    } else {
      loadANPRData();
    }
  }, [activeTab, vehiclePage, typeFilter, statusFilter, page, sourceFilter, minConf]);

  // Connect to WebSocket for real-time updates
  useEffect(() => {
    const wsBase = API_BASE.replace(/^http/, 'ws');
    const wsUrl = `${wsBase}/api/v1/ws/alerts`;
    const socket = new WebSocket(wsUrl);
    wsRef.current = socket;

    socket.onopen = () => {
      setWsLive(true);
    };

    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'anpr_record' || msg.type === 'NEW_ALERT') {
          if (activeTab === 'vehicles') {
            loadVehicles();
          } else {
            loadANPRData();
          }
        }
      } catch {
        // Non-blocking
      }
    };

    socket.onclose = () => {
      setWsLive(false);
    };

    return () => {
      socket.close();
    };
  }, [activeTab]);

  const handleVehicleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setVehiclePage(1);
    loadVehicles();
  };

  const handleClearFilters = () => {
    setPlateSearch('');
    setTypeFilter('ALL');
    setCameraFilter('');
    setStatusFilter('ALL');
    setStartTime('');
    setEndTime('');
    setVehiclePage(1);
    setTimeout(loadVehicles, 10);
  };

  const openVehicleDetail = async (vehicleId: string) => {
    try {
      const detail = await vehiclesApi.getVehicle(vehicleId);
      setSelectedVehicle(detail);
    } catch (e) {
      console.error('Failed to fetch vehicle detail:', e);
    }
  };

  const handleStatusChange = async (vehicleId: string, newStatus: string) => {
    try {
      await vehiclesApi.updateVehicle(vehicleId, { status: newStatus });
      if (selectedVehicle && selectedVehicle.id === vehicleId) {
        setSelectedVehicle({ ...selectedVehicle, status: newStatus as any });
      }
      loadVehicles();
    } catch (e) {
      console.error('Failed to update vehicle status:', e);
    }
  };

  const handleDeleteANPR = async (recordId: string) => {
    if (!confirm('Are you sure you want to delete this vehicle plate record?')) return;
    try {
      setDeletingId(recordId);
      await anprApi.deleteRecord(recordId);
      setRecords((prev) => prev.filter((r) => r.id !== recordId));
      if (stats) {
        setStats({
          ...stats,
          total_records: Math.max(0, stats.total_records - 1),
        });
      }
      if (selectedRecord?.id === recordId) {
        setSelectedRecord(null);
      }
    } catch (err) {
      console.error('Failed to delete ANPR record:', err);
    } finally {
      setDeletingId(null);
    }
  };

  const renderVehicleTypeIcon = (type: string) => {
    switch (type.toLowerCase()) {
      case 'truck':
        return <Truck className="w-4 h-4 text-[#8A5700]" />;
      case 'bus':
        return <Bus className="w-4 h-4 text-[#386A8F]" />;
      case 'motorcycle':
        return <Bike className="w-4 h-4 text-[#5F7F24]" />;
      default:
        return <Car className="w-4 h-4 text-[#5F7F24]" />;
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header Toolbar */}
      <div className="bg-white border border-[#C4C8C0]/60 rounded-2xl px-5 py-3.5 text-[#1A1C19] flex flex-col md:flex-row md:items-center justify-between gap-3 shadow-xs">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-full bg-[#E4EFC8] flex items-center justify-center text-[#5F7F24] shrink-0">
            <Car className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-bold text-[#1A1C19] tracking-tight">
                Vehicle Intelligence & License Plate Radar
              </h1>
              <span className="text-[10px] font-mono px-2.5 py-0.5 rounded-full bg-[#E4EFC8] text-[#1B260D] font-semibold">
                ANPR ENGINE
              </span>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 font-mono text-xs">
          {/* WebSocket Status */}
          <div className="flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#C4C8C0]/60 rounded-full">
            <span className={`w-2 h-2 rounded-full ${wsLive ? 'bg-[#5F7F24]' : 'bg-[#8A5700]'}`} />
            <span className="text-[#44483E] font-medium text-[11px]">{wsLive ? 'RADAR LIVE' : 'SYNC OFFLINE'}</span>
          </div>

          <button
            onClick={() => (activeTab === 'vehicles' ? loadVehicles() : loadANPRData())}
            disabled={activeTab === 'vehicles' ? vehicleLoading : loading}
            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/60 flex items-center justify-center text-[#1A1C19] transition-colors cursor-pointer"
            title="Refresh Data"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${(activeTab === 'vehicles' ? vehicleLoading : loading) ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Main Sub-Navigation Pill Bar */}
      <div className="flex items-center gap-1.5 bg-[#EEF1EC] p-1.5 rounded-full border border-[#C4C8C0]/60 w-fit">
        <button
          onClick={() => setActiveTab('vehicles')}
          className={`flex items-center gap-2 px-4 py-2 rounded-full font-semibold text-xs transition-colors cursor-pointer border ${
            activeTab === 'vehicles'
              ? 'bg-white text-[#1A1C19] border-[#C4C8C0]/60 shadow-xs'
              : 'text-[#44483E] hover:text-[#1A1C19] border-transparent'
          }`}
        >
          <Car className="w-3.5 h-3.5" />
          <span>Identified Vehicles</span>
          {vehicleTotal > 0 && (
            <span className="ml-1 px-2 py-0.5 text-[10px] rounded-full bg-[#E4EFC8] text-[#1B260D] font-mono font-bold">
              {vehicleTotal}
            </span>
          )}
        </button>

        <button
          onClick={() => setActiveTab('anpr')}
          className={`flex items-center gap-2 px-4 py-2 rounded-full font-semibold text-xs transition-colors cursor-pointer border ${
            activeTab === 'anpr'
              ? 'bg-white text-[#1A1C19] border-[#C4C8C0]/60 shadow-xs'
              : 'text-[#44483E] hover:text-[#1A1C19] border-transparent'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          <span>Plate Captures (ANPR)</span>
          {totalRecords > 0 && (
            <span className="ml-1 px-2 py-0.5 text-[10px] rounded-full bg-[#E4EFC8] text-[#1B260D] font-mono font-bold">
              {totalRecords}
            </span>
          )}
        </button>
      </div>

      {/* ========================================================================= */}
      {/* TAB 1: IDENTIFIED VEHICLES VIEW */}
      {/* ========================================================================= */}
      {activeTab === 'vehicles' && (
        <div className="space-y-6">
          {/* Vehicle KPI Stats */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
                <Car className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Total Vehicles</p>
                <p className="text-2xl font-bold font-mono text-[#1A1C19] mt-0.5">{vehicleStats?.total_vehicles ?? '-'}</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#ABF5B4] text-[#0A3818] rounded-full">
                <CheckCircle className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Active In Sector</p>
                <p className="text-2xl font-bold font-mono text-[#286B3A] mt-0.5">{vehicleStats?.active_vehicles ?? '-'}</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#CCE5FF] text-[#001D32] rounded-full">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Plates Identified</p>
                <p className="text-2xl font-bold font-mono text-[#386A8F] mt-0.5">
                  {vehicleStats?.identified_with_plate ?? '-'}
                  {vehicleStats && vehicleStats.total_vehicles > 0 && (
                    <span className="text-xs text-[#747970] font-normal ml-1">
                      ({Math.round((vehicleStats.identified_with_plate / vehicleStats.total_vehicles) * 100)}%)
                    </span>
                  )}
                </p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#FFDDAF] text-[#8A5700] rounded-full">
                <History className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Total Sightings</p>
                <p className="text-2xl font-bold font-mono text-[#1A1C19] mt-0.5">{vehicleStats?.total_sightings ?? '-'}</p>
              </div>
            </div>
          </div>

          {/* Operational Search & Multi-Parameter Filter Controls */}
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-5 shadow-xs space-y-3">
            <form onSubmit={handleVehicleSearch} className="flex flex-col md:flex-row gap-3 items-stretch md:items-center">
              {/* Plate Search */}
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search Plate Number (e.g. DL01, JK02, MH12)..."
                  value={plateSearch}
                  onChange={(e) => setPlateSearch(e.target.value)}
                  className="w-full pl-10 pr-4 py-2.5 bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
                />
              </div>

              {/* Vehicle Type */}
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="px-3.5 py-2.5 text-xs font-semibold bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
              >
                <option value="ALL">All Vehicle Types</option>
                <option value="car">Car / Sedan / SUV</option>
                <option value="truck">Truck / Heavy Vehicle</option>
                <option value="bus">Bus / Transport</option>
                <option value="motorcycle">Motorcycle / Two-Wheeler</option>
              </select>

              {/* Camera ID */}
              <input
                type="text"
                placeholder="Camera ID (e.g. cam-1)"
                value={cameraFilter}
                onChange={(e) => setCameraFilter(e.target.value)}
                className="px-3.5 py-2.5 text-xs font-semibold bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24] w-full md:w-36"
              />

              {/* Status */}
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3.5 py-2.5 text-xs font-semibold bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
              >
                <option value="ALL">All Statuses</option>
                <option value="ACTIVE">Active</option>
                <option value="EXITED">Exited</option>
                <option value="FLAGGED">Flagged / Alert</option>
              </select>

              {/* Action Buttons */}
              <div className="flex gap-2">
                <button
                  type="submit"
                  className="px-5 py-2 bg-[#5F7F24] hover:bg-[#526F1E] text-white rounded-full text-xs font-semibold transition-colors cursor-pointer shadow-xs"
                >
                  Filter
                </button>
                <button
                  type="button"
                  onClick={handleClearFilters}
                  className="px-3.5 py-2 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#44483E] hover:text-[#1A1C19] rounded-full text-xs font-semibold transition-colors cursor-pointer border border-[#C4C8C0]/60"
                >
                  Reset
                </button>
              </div>
            </form>

            {/* Time Range Filters */}
            <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-[#C4C8C0]/40 text-xs text-[#44483E]">
              <span className="font-semibold flex items-center gap-1.5 text-[#747970]">
                <Clock className="w-3.5 h-3.5" /> Time Range:
              </span>
              <div className="flex items-center gap-2">
                <span>From:</span>
                <input
                  type="datetime-local"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  className="px-2.5 py-1 bg-[#F8F9F6] border border-[#C4C8C0] rounded-lg text-xs text-[#1A1C19] focus:border-[#5F7F24]"
                />
              </div>
              <div className="flex items-center gap-2">
                <span>To:</span>
                <input
                  type="datetime-local"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  className="px-2.5 py-1 bg-[#F8F9F6] border border-[#C4C8C0] rounded-lg text-xs text-[#1A1C19] focus:border-[#5F7F24]"
                />
              </div>
            </div>
          </div>

          {/* Vehicles List / Table */}
          {vehicleLoading ? (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-12 text-center">
              <RefreshCw className="w-8 h-8 text-[#5F7F24] animate-spin mx-auto mb-3" />
              <p className="text-[#44483E] text-xs font-medium">Scanning vehicle records...</p>
            </div>
          ) : vehicles.length === 0 ? (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-12 text-center">
              <Car className="w-12 h-12 text-[#C4C8C0] mx-auto mb-3" />
              <h3 className="text-sm font-bold text-[#1A1C19]">No Vehicles Identified</h3>
              <p className="text-[#747970] text-xs mt-1">
                No vehicles match the selected plate, class, camera, or time range filters.
              </p>
            </div>
          ) : (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 overflow-hidden shadow-xs">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#EEF1EC] text-[#44483E] text-[11px] font-semibold border-b border-[#C4C8C0]/40">
                    <tr>
                      <th className="px-5 py-3.5">Vehicle / Type</th>
                      <th className="px-5 py-3.5">License Plate</th>
                      <th className="px-5 py-3.5">Camera / Location</th>
                      <th className="px-5 py-3.5">First Seen</th>
                      <th className="px-5 py-3.5">Last Seen</th>
                      <th className="px-5 py-3.5">Sightings</th>
                      <th className="px-5 py-3.5">Status</th>
                      <th className="px-5 py-3.5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#C4C8C0]/30 text-[#1A1C19]">
                    {vehicles.map((v) => (
                      <tr key={v.id} className="hover:bg-[#F3F5F0] transition-colors">
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-3">
                            <div className="p-2.5 bg-[#EEF1EC] rounded-xl border border-[#C4C8C0]/40">
                              {renderVehicleTypeIcon(v.vehicle_type)}
                            </div>
                            <div>
                              <p className="font-semibold text-[#1A1C19] capitalize">{v.vehicle_type}</p>
                              <p className="text-[11px] text-[#747970] font-mono">{v.id}</p>
                            </div>
                          </div>
                        </td>

                        <td className="px-5 py-3.5">
                          {v.plate_number ? (
                            <div className="inline-flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#747970]/40 rounded-lg font-mono font-bold text-[#1A1C19] tracking-wider text-xs">
                              <span>{v.plate_number}</span>
                              {v.plate_confidence && (
                                <span className="text-[10px] font-semibold px-1.5 py-0.2 rounded-full bg-[#ABF5B4] text-[#0A3818]">
                                  {Math.round(v.plate_confidence * 100)}%
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-[#EEF1EC] text-[#747970] text-[11px] font-medium border border-[#C4C8C0]/40">
                              Unidentified Plate
                            </span>
                          )}
                        </td>

                        <td className="px-5 py-3.5">
                          <span className="text-xs font-mono font-semibold text-[#44483E] bg-[#EEF1EC] border border-[#C4C8C0]/40 px-2.5 py-1 rounded-md">
                            {v.camera_id || v.analysis_id || 'Unknown'}
                          </span>
                        </td>

                        <td className="px-5 py-3.5 text-xs text-[#747970] font-mono">
                          {new Date(v.first_seen).toLocaleTimeString()}
                        </td>

                        <td className="px-5 py-3.5 text-xs text-[#747970] font-mono">
                          {new Date(v.last_seen).toLocaleTimeString()}
                        </td>

                        <td className="px-5 py-3.5">
                          <span className="text-xs font-semibold px-2.5 py-0.5 bg-[#E4EFC8] text-[#1B260D] rounded-full font-mono">
                            {v.total_sightings} obs
                          </span>
                        </td>

                        <td className="px-5 py-3.5">
                          <span
                            className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                              v.status === 'ACTIVE'
                                ? 'bg-[#ABF5B4] text-[#0A3818]'
                                : v.status === 'FLAGGED'
                                ? 'bg-[#FFDAD6] text-[#410002]'
                                : 'bg-[#EEF1EC] text-[#44483E]'
                            }`}
                          >
                            {v.status}
                          </span>
                        </td>

                        <td className="px-5 py-3.5 text-right">
                          <button
                            onClick={() => openVehicleDetail(v.id)}
                            className="px-3.5 py-1.5 bg-[#E4EFC8] hover:bg-[#d8e7b5] text-[#1B260D] rounded-full text-xs font-semibold transition-colors cursor-pointer inline-flex items-center gap-1.5"
                          >
                            <span>Dossier</span>
                            <ArrowUpRight className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              {vehicleTotal > 15 && (
                <div className="px-5 py-3.5 bg-[#EEF1EC] border-t border-[#C4C8C0]/40 flex items-center justify-between text-xs text-[#44483E] font-mono">
                  <span>
                    Showing {Math.min(vehicleTotal, (vehiclePage - 1) * 15 + 1)} -{' '}
                    {Math.min(vehicleTotal, vehiclePage * 15)} of {vehicleTotal} vehicles
                  </span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setVehiclePage((p) => Math.max(1, p - 1))}
                      disabled={vehiclePage <= 1}
                      className="px-3 py-1 bg-white border border-[#C4C8C0] rounded-full hover:bg-[#F8F9F6] disabled:opacity-30 cursor-pointer text-[#1A1C19]"
                    >
                      Prev
                    </button>
                    <span className="px-3 py-1 font-semibold text-[#5F7F24]">Page {vehiclePage}</span>
                    <button
                      onClick={() => setVehiclePage((p) => p + 1)}
                      disabled={vehiclePage * 15 >= vehicleTotal}
                      className="px-3 py-1 bg-white border border-[#C4C8C0] rounded-full hover:bg-[#F8F9F6] disabled:opacity-30 cursor-pointer text-[#1A1C19]"
                    >
                      Next
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB 2: RAW ANPR OCR RECORDS VIEW */}
      {/* ========================================================================= */}
      {activeTab === 'anpr' && (
        <div className="space-y-6">
          {/* ANPR KPI Cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
                <Car className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Total OCR Captures</p>
                <p className="text-2xl font-bold font-mono text-[#1A1C19] mt-0.5">{stats?.total_records ?? '-'}</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#ABF5B4] text-[#0A3818] rounded-full">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">High Conf (&gt;70%)</p>
                <p className="text-2xl font-bold font-mono text-[#286B3A] mt-0.5">
                  {stats?.high_confidence_records ?? '-'}
                  {stats && stats.total_records > 0 && (
                    <span className="text-xs text-[#747970] font-normal ml-1">
                      ({Math.round((stats.high_confidence_records / stats.total_records) * 100)}%)
                    </span>
                  )}
                </p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#CCE5FF] text-[#001D32] rounded-full">
                <Layers className="w-5 h-5" />
              </div>
              <div>
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Unique Plates</p>
                <p className="text-2xl font-bold font-mono text-[#386A8F] mt-0.5">{stats?.unique_plates ?? '-'}</p>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
              <div className="p-3 bg-[#FFDDAF] text-[#8A5700] rounded-full">
                <Cpu className="w-5 h-5" />
              </div>
              <div className="truncate">
                <p className="text-[11px] text-[#747970] font-semibold uppercase">Latest Plate</p>
                <p className="text-lg font-bold text-[#8A5700] mt-0.5 font-mono tracking-wider truncate">
                  {stats?.latest_record?.plate_text || 'None'}
                </p>
              </div>
            </div>
          </div>

          {/* Filter Bar */}
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-5 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search className="w-4 h-4 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search raw plates (e.g. DL01, JK02)..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
              />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-1 bg-[#EEF1EC] p-1 rounded-full border border-[#C4C8C0]/60 text-xs font-semibold">
                {(['ALL', 'LIVE', 'VIDEO_ANALYSIS'] as const).map((s) => (
                  <button
                    key={s}
                    onClick={() => {
                      setSourceFilter(s);
                      setPage(1);
                    }}
                    className={`px-3 py-1.5 rounded-full transition-all cursor-pointer font-semibold ${
                      sourceFilter === s ? 'bg-[#5F7F24] text-white shadow-xs' : 'text-[#44483E] hover:text-[#1A1C19]'
                    }`}
                  >
                    {s === 'ALL' ? 'All Sources' : s === 'LIVE' ? 'Live Feeds' : 'Video Analysis'}
                  </button>
                ))}
              </div>

              {/* Confidence filter */}
              <select
                value={minConf}
                onChange={(e) => {
                  setMinConf(Number(e.target.value));
                  setPage(1);
                }}
                className="px-3.5 py-2 text-xs font-semibold bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
              >
                <option value={0}>All Confidences</option>
                <option value={50}>&gt; 50% Confidence</option>
                <option value={70}>&gt; 70% Confidence</option>
                <option value={85}>&gt; 85% Confidence</option>
              </select>
            </div>
          </div>

          {/* Records Grid */}
          {loading ? (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-12 text-center">
              <RefreshCw className="w-8 h-8 text-[#5F7F24] animate-spin mx-auto mb-3" />
              <p className="text-[#44483E] text-xs font-medium">Scanning plate database...</p>
            </div>
          ) : records.length === 0 ? (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-12 text-center">
              <Car className="w-12 h-12 text-[#C4C8C0] mx-auto mb-3" />
              <h3 className="text-sm font-bold text-[#1A1C19]">No Plates Captured</h3>
              <p className="text-[#747970] text-xs mt-1">Run video analysis or connect live CCTV stream.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
              {records.map((r) => (
                <div
                  key={r.id}
                  className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-4 shadow-xs hover:border-[#5F7F24] transition-all cursor-pointer group"
                  onClick={() => setSelectedRecord(r)}
                >
                  <div className="h-12 bg-[#F8F9F6] rounded-xl flex items-center justify-center font-mono font-bold text-[#1A1C19] text-sm tracking-wider border border-[#C4C8C0]/60 group-hover:border-[#5F7F24] transition-colors">
                    {r.plate_text}
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs">
                    <span className="font-semibold text-[#1A1C19] capitalize">{r.vehicle_type}</span>
                    <span
                      className={`font-mono font-semibold px-2 py-0.5 rounded-full text-[10px] ${
                        r.confidence >= 0.7
                          ? 'bg-[#ABF5B4] text-[#0A3818]'
                          : 'bg-[#FFDDAF] text-[#8A5700]'
                      }`}
                    >
                      {Math.round(r.confidence * 100)}%
                    </span>
                  </div>
                  <div className="mt-1 text-[11px] text-[#747970] font-mono truncate">
                    {new Date(r.timestamp).toLocaleTimeString()} · {r.source_type}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* VEHICLE DOSSIER MODAL */}
      {/* ========================================================================= */}
      {selectedVehicle && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] max-w-3xl w-full max-h-[90vh] overflow-hidden shadow-2xl flex flex-col border border-[#C4C8C0]/60">
            {/* Modal Header */}
            <div className="p-6 border-b border-[#C4C8C0]/40 flex items-center justify-between bg-[#EEF1EC] text-[#1A1C19]">
              <div className="flex items-center gap-3.5">
                <div className="p-3 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
                  {renderVehicleTypeIcon(selectedVehicle.vehicle_type)}
                </div>
                <div>
                  <div className="flex items-center gap-2.5">
                    <h2 className="text-base font-bold text-[#1A1C19]">Vehicle Profile: {selectedVehicle.id}</h2>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                        selectedVehicle.status === 'ACTIVE'
                          ? 'bg-[#ABF5B4] text-[#0A3818]'
                          : selectedVehicle.status === 'FLAGGED'
                          ? 'bg-[#FFDAD6] text-[#410002]'
                          : 'bg-[#EEF1EC] text-[#44483E]'
                      }`}
                    >
                      {selectedVehicle.status}
                    </span>
                  </div>
                  <p className="text-xs text-[#747970] font-mono mt-0.5">
                    Class: <span className="capitalize text-[#1A1C19] font-semibold">{selectedVehicle.vehicle_type}</span> | Total Observations: {selectedVehicle.total_sightings}
                  </p>
                </div>
              </div>

              <button
                onClick={() => setSelectedVehicle(null)}
                className="p-2 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-black/5 transition-colors cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1">
              {/* Summary Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="bg-[#F8F9F6] rounded-2xl p-4 border border-[#C4C8C0]/40">
                  <p className="text-[10px] font-semibold text-[#747970] uppercase">License Plate</p>
                  {selectedVehicle.plate_number ? (
                    <p className="text-base font-bold font-mono text-[#1A1C19] mt-1 tracking-wider">
                      {selectedVehicle.plate_number}{' '}
                      {selectedVehicle.plate_confidence && (
                        <span className="text-xs font-normal text-[#286B3A]">
                          ({Math.round(selectedVehicle.plate_confidence * 100)}%)
                        </span>
                      )}
                    </p>
                  ) : (
                    <p className="text-xs font-semibold text-[#747970] mt-1">Unidentified</p>
                  )}
                </div>

                <div className="bg-[#F8F9F6] rounded-2xl p-4 border border-[#C4C8C0]/40">
                  <p className="text-[10px] font-semibold text-[#747970] uppercase">First Sighting</p>
                  <p className="text-xs font-semibold text-[#1A1C19] font-mono mt-1">
                    {new Date(selectedVehicle.first_seen).toLocaleString()}
                  </p>
                </div>

                <div className="bg-[#F8F9F6] rounded-2xl p-4 border border-[#C4C8C0]/40">
                  <p className="text-[10px] font-semibold text-[#747970] uppercase">Last Sighting</p>
                  <p className="text-xs font-semibold text-[#1A1C19] font-mono mt-1">
                    {new Date(selectedVehicle.last_seen).toLocaleString()}
                  </p>
                </div>
              </div>

              {/* Status Update Controls */}
              <div className="flex items-center gap-3 p-3.5 bg-[#F8F9F6] rounded-2xl border border-[#C4C8C0]/40 text-xs">
                <span className="font-semibold text-[#44483E]">Change Status:</span>
                <button
                  onClick={() => handleStatusChange(selectedVehicle.id, 'ACTIVE')}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors cursor-pointer ${
                    selectedVehicle.status === 'ACTIVE'
                      ? 'bg-[#ABF5B4] text-[#0A3818] shadow-xs'
                      : 'bg-white text-[#44483E] hover:bg-[#EEF1EC] border border-[#C4C8C0]/60'
                  }`}
                >
                  ACTIVE
                </button>
                <button
                  onClick={() => handleStatusChange(selectedVehicle.id, 'EXITED')}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors cursor-pointer ${
                    selectedVehicle.status === 'EXITED'
                      ? 'bg-[#EEF1EC] text-[#1A1C19] shadow-xs'
                      : 'bg-white text-[#44483E] hover:bg-[#EEF1EC] border border-[#C4C8C0]/60'
                  }`}
                >
                  EXITED
                </button>
                <button
                  onClick={() => handleStatusChange(selectedVehicle.id, 'FLAGGED')}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors cursor-pointer ${
                    selectedVehicle.status === 'FLAGGED'
                      ? 'bg-[#FFDAD6] text-[#410002] shadow-xs'
                      : 'bg-white text-[#44483E] hover:bg-[#EEF1EC] border border-[#C4C8C0]/60'
                  }`}
                >
                  FLAGGED
                </button>
              </div>

              {/* Modal Tabs: Sightings vs Events */}
              <div className="flex gap-2 bg-[#EEF1EC] p-1 rounded-full border border-[#C4C8C0]/40 text-xs font-semibold w-fit">
                <button
                  onClick={() => setDetailModalTab('sightings')}
                  className={`px-4 py-1.5 rounded-full transition-colors cursor-pointer ${
                    detailModalTab === 'sightings'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  Sighting History ({selectedVehicle.sightings?.length || 0})
                </button>
                <button
                  onClick={() => setDetailModalTab('events')}
                  className={`px-4 py-1.5 rounded-full transition-colors cursor-pointer ${
                    detailModalTab === 'events'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  Associated Events ({selectedVehicle.recent_events?.length || 0})
                </button>
              </div>

              {/* Sightings Timeline */}
              {detailModalTab === 'sightings' && (
                <div className="space-y-2">
                  {selectedVehicle.sightings && selectedVehicle.sightings.length > 0 ? (
                    <div className="divide-y divide-[#C4C8C0]/30 border border-[#C4C8C0]/40 rounded-2xl overflow-hidden bg-[#F8F9F6]">
                      {selectedVehicle.sightings.map((s) => (
                        <div key={s.id} className="p-3.5 flex items-center justify-between text-xs hover:bg-white transition-colors">
                          <div className="flex items-center gap-3">
                            <span className="px-2 py-0.5 rounded-full bg-[#EEF1EC] text-[#44483E] font-mono text-[10px] font-semibold">
                              {s.source_type}
                            </span>
                            <span className="font-mono text-[#1A1C19] font-semibold">
                              Cam: {s.camera_id || s.analysis_id || 'N/A'}
                            </span>
                            {s.track_id && (
                              <span className="text-[#747970] font-mono">Track #{s.track_id}</span>
                            )}
                          </div>
                          <div className="flex items-center gap-3 text-[#747970] font-mono">
                            {s.plate_number && (
                              <span className="font-semibold text-[#1A1C19] bg-[#EEF1EC] px-2 py-0.5 rounded-md border border-[#C4C8C0]/60">
                                {s.plate_number}
                              </span>
                            )}
                            <span>{new Date(s.timestamp).toLocaleTimeString()}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[#747970] text-center py-6">No sightings recorded.</p>
                  )}
                </div>
              )}

              {/* Associated Security Events */}
              {detailModalTab === 'events' && (
                <div className="space-y-2">
                  {selectedVehicle.recent_events && selectedVehicle.recent_events.length > 0 ? (
                    <div className="divide-y divide-[#C4C8C0]/30 border border-[#C4C8C0]/40 rounded-2xl overflow-hidden bg-[#F8F9F6]">
                      {selectedVehicle.recent_events.map((ev) => (
                        <div key={ev.id} className="p-3.5 flex items-center justify-between text-xs hover:bg-white transition-colors">
                          <div className="flex items-center gap-3">
                            <ShieldAlert
                              className={`w-4 h-4 ${
                                ev.severity === 'CRITICAL'
                                  ? 'text-[#BA1A1A]'
                                  : ev.severity === 'HIGH'
                                  ? 'text-[#8A5700]'
                                  : 'text-[#8A5700]'
                              }`}
                            />
                            <div>
                              <p className="font-semibold text-[#1A1C19]">{ev.event_type}</p>
                              <p className="text-[#747970]">{ev.description}</p>
                            </div>
                          </div>
                          <div className="text-right font-mono text-[#747970]">
                            <span className="px-2 py-0.5 rounded-full bg-[#FFDAD6] text-[#410002] font-semibold mr-2 text-[10px]">
                              {ev.severity}
                            </span>
                            <span>{ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : ''}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-[#747970] text-center py-6">No security events linked to this vehicle.</p>
                  )}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-[#C4C8C0]/40 bg-[#EEF1EC] flex justify-end">
              <button
                onClick={() => setSelectedVehicle(null)}
                className="px-5 py-2 bg-[#5F7F24] hover:bg-[#526F1E] text-white rounded-full text-xs font-semibold transition-colors cursor-pointer shadow-xs"
              >
                Close Dossier
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Raw ANPR Record Modal */}
      {selectedRecord && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] max-w-md w-full overflow-hidden shadow-2xl border border-[#C4C8C0]/60">
            <div className="p-6 border-b border-[#C4C8C0]/40 flex items-center justify-between bg-[#EEF1EC] text-[#1A1C19]">
              <div className="flex items-center gap-3">
                <div className="p-2.5 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
                  <Car className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-base text-[#1A1C19]">ANPR Plate Capture</h3>
                  <p className="text-xs text-[#747970] font-mono">{selectedRecord.id}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedRecord(null)}
                className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-black/5 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-6 space-y-4">
              <div className="p-5 bg-[#F8F9F6] rounded-2xl text-center border border-[#C4C8C0]/60 shadow-inner">
                <p className="text-2xl font-mono font-bold text-[#1A1C19] tracking-widest">
                  {selectedRecord.plate_text}
                </p>
                <p className="text-xs text-[#747970] mt-1 font-mono">
                  Raw OCR: {selectedRecord.raw_text || selectedRecord.plate_text}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <span className="text-[10px] uppercase font-semibold text-[#747970]">Confidence</span>
                  <p className="font-bold text-[#286B3A] text-sm mt-0.5">
                    {Math.round(selectedRecord.confidence * 100)}%
                  </p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <span className="text-[10px] uppercase font-semibold text-[#747970]">Vehicle Class</span>
                  <p className="font-bold text-[#1A1C19] text-sm mt-0.5 capitalize">
                    {selectedRecord.vehicle_type}
                  </p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <span className="text-[10px] uppercase font-semibold text-[#747970]">Camera / Job</span>
                  <p className="font-bold text-[#1A1C19] text-sm mt-0.5 font-mono">
                    {selectedRecord.camera_id || selectedRecord.analysis_id || 'N/A'}
                  </p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <span className="text-[10px] uppercase font-semibold text-[#747970]">Timestamp</span>
                  <p className="font-bold text-[#1A1C19] text-sm mt-0.5 font-mono">
                    {new Date(selectedRecord.timestamp).toLocaleTimeString()}
                  </p>
                </div>
              </div>
            </div>
            <div className="p-4 bg-[#EEF1EC] border-t border-[#C4C8C0]/40 flex justify-between items-center">
              <button
                onClick={() => handleDeleteANPR(selectedRecord.id)}
                disabled={deletingId === selectedRecord.id}
                className="px-4 py-2 bg-[#FFDAD6] hover:bg-[#ffcdc7] text-[#410002] border border-[#BA1A1A]/30 rounded-full text-xs font-semibold transition-colors cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>{deletingId === selectedRecord.id ? 'Deleting...' : 'Delete Record'}</span>
              </button>
              <button
                onClick={() => setSelectedRecord(null)}
                className="px-5 py-2 bg-white hover:bg-[#F8F9F6] text-[#1A1C19] rounded-full text-xs font-semibold cursor-pointer border border-[#C4C8C0]/60"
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
