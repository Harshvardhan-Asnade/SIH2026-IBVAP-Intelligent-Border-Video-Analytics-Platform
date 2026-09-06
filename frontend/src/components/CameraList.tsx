import React from 'react';
import {
  Video,
  Edit2,
  PowerOff,
  Trash2,
  Info,
  AlertOctagon,
  Clock,
  Ban,
  Search,
  Filter,
  Play,
  Square,
  RotateCw,
  Eye,
  RefreshCw,
  Cpu,
  Zap,
  Navigation,
  Plus,
} from 'lucide-react';
import type { Camera } from '../types/camera';
import type { StreamStatus } from '../types/stream';
import type { CameraAIStatus } from '../types/ai';
import type { CameraTrackingStatus } from '../types/tracking';

interface CameraListProps {
  cameras: Camera[];
  streamStatuses: Record<string, StreamStatus>;
  aiStatuses: Record<string, CameraAIStatus>;
  trackingStatuses: Record<string, CameraTrackingStatus>;
  loading: boolean;
  searchQuery: string;
  onSearchChange: (query: string) => void;
  statusFilter: string;
  onStatusFilterChange: (status: string) => void;
  activeFilter: string;
  onActiveFilterChange: (active: string) => void;
  onViewDetails: (camera: Camera) => void;
  onEditCamera: (camera: Camera) => void;
  onDeactivateCamera: (camera: Camera) => void;
  onDeleteCamera: (camera: Camera) => void;
  onAddNew: () => void;
  onStartStream: (cameraId: string) => Promise<void>;
  onStopStream: (cameraId: string) => Promise<void>;
  onRestartStream: (cameraId: string) => Promise<void>;
  onStartAI: (cameraId: string) => Promise<void>;
  onStopAI: (cameraId: string) => Promise<void>;
  onPreviewStream: (camera: Camera) => void;
}

export const CameraList: React.FC<CameraListProps> = ({
  cameras,
  streamStatuses,
  aiStatuses,
  trackingStatuses,
  loading,
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  activeFilter,
  onActiveFilterChange,
  onViewDetails,
  onEditCamera,
  onDeactivateCamera,
  onDeleteCamera,
  onAddNew,
  onStartStream,
  onStopStream,
  onRestartStream,
  onStartAI,
  onStopAI,
  onPreviewStream,
}) => {
  const getStreamBadge = (camera: Camera) => {
    if (camera.status === 'DEACTIVATED') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30">
          <Ban className="w-3 h-3 text-[#8A5700]" />
          DEACTIVATED
        </span>
      );
    }

    const st = streamStatuses[camera.id];
    const streamState = st ? st.status : 'INACTIVE';

    switch (streamState) {
      case 'ACTIVE':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/30">
            <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
            STREAMING
          </span>
        );
      case 'STARTING':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30">
            <RefreshCw className="w-3 h-3 text-[#8A5700] animate-spin" />
            STARTING
          </span>
        );
      case 'RECONNECTING':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#CCE5FF] text-[#386A8F] border border-[#386A8F]/30">
            <RefreshCw className="w-3 h-3 text-[#386A8F] animate-spin" />
            RECONNECTING
          </span>
        );
      case 'ERROR':
        return (
          <span
            className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFDAD6] text-[#BA1A1A] border border-[#BA1A1A]/30"
            title={st?.error_message || 'Stream error'}
          >
            <AlertOctagon className="w-3 h-3 text-[#BA1A1A]" />
            ERROR
          </span>
        );
      case 'INACTIVE':
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[#EEF1EC] text-[#747970] border border-[#C4C8C0]/60">
            <Clock className="w-3 h-3 text-[#747970]" />
            STANDBY
          </span>
        );
    }
  };

  const getAIBadge = (camera: Camera) => {
    const ai = aiStatuses[camera.id];
    const aiState = ai ? ai.ai_status : 'INACTIVE';

    if (aiState === 'ACTIVE') {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#CCE5FF] text-[#386A8F] border border-[#386A8F]/30">
          <span className="w-2 h-2 rounded-full bg-[#386A8F]" />
          YOLO + TRACK
        </span>
      );
    } else if (aiState === 'ERROR') {
      return (
        <span
          className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FFDAD6] text-[#BA1A1A] border border-[#BA1A1A]/30"
          title={ai?.error_message || 'AI Error'}
        >
          <AlertOctagon className="w-3 h-3 text-[#BA1A1A]" />
          ERROR
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium bg-[#EEF1EC] text-[#747970] border border-[#C4C8C0]/60">
        AI OFF
      </span>
    );
  };

  return (
    <div className="space-y-4">
      {/* Controls Bar */}
      <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/50 shadow-xs flex flex-col md:flex-row gap-3.5 items-center justify-between">
        <div className="flex flex-1 w-full md:w-auto items-center gap-3">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search cameras by name, sector or location..."
              className="w-full pl-10 pr-4 py-2 text-xs bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-[#1A1C19] placeholder:text-[#747970] focus:border-[#5F7F24] focus:bg-white focus:outline-none transition-colors"
            />
          </div>

          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-[#747970]" />
            <select
              value={statusFilter}
              onChange={(e) => onStatusFilterChange(e.target.value)}
              className="px-3 py-2 text-xs bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-[#1A1C19] font-medium focus:border-[#5F7F24] focus:bg-white focus:outline-none cursor-pointer"
            >
              <option value="">All Statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="INACTIVE">Inactive</option>
              <option value="ERROR">Error</option>
              <option value="DEACTIVATED">Deactivated</option>
            </select>

            <select
              value={activeFilter}
              onChange={(e) => onActiveFilterChange(e.target.value)}
              className="px-3 py-2 text-xs bg-[#F3F5F0] border border-[#C4C8C0] rounded-full text-[#1A1C19] font-medium focus:border-[#5F7F24] focus:bg-white focus:outline-none cursor-pointer hidden sm:block"
            >
              <option value="">All Enabled</option>
              <option value="true">Enabled (active=true)</option>
              <option value="false">Disabled (active=false)</option>
            </select>
          </div>
        </div>

        <button
          onClick={onAddNew}
          className="w-full md:w-auto px-5 py-2 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4e6a1d] rounded-full transition-all shadow-xs flex items-center justify-center gap-2 shrink-0 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          <span>Add Surveillance Post</span>
        </button>
      </div>

      {/* Camera Table */}
      <div className="bg-white rounded-2xl border border-[#C4C8C0]/50 overflow-hidden shadow-xs">
        {loading ? (
          <div className="p-16 text-center">
            <div className="inline-block w-8 h-8 border-2 border-[#5F7F24] border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-sm text-[#747970] font-medium">Synchronizing camera matrix...</p>
          </div>
        ) : cameras.length === 0 ? (
          <div className="p-16 text-center">
            <div className="w-12 h-12 bg-[#EEF1EC] text-[#747970] rounded-2xl flex items-center justify-center mx-auto mb-3 border border-[#C4C8C0]/50">
              <Video className="w-6 h-6 text-[#5F7F24]" />
            </div>
            <h4 className="text-sm font-bold text-[#1A1C19] mb-1">No Surveillance Cameras Configured</h4>
            <p className="text-xs text-[#747970] max-w-sm mx-auto mb-4">
              {searchQuery || statusFilter || activeFilter
                ? 'No cameras match your current filters. Try resetting search parameters.'
                : 'Configure camera RTSP streams to enable autonomous YOLO26 detection and ByteTrack tracking.'}
            </p>
            <button
              onClick={onAddNew}
              className="px-5 py-2.5 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4e6a1d] rounded-full transition-all inline-flex items-center gap-2 cursor-pointer shadow-xs"
            >
              <Plus className="w-4 h-4" /> Add Surveillance Post
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#C4C8C0]/40 bg-[#F3F5F0] text-[11px] font-bold text-[#747970] uppercase tracking-wider">
                  <th className="py-3 px-4">Camera Post</th>
                  <th className="py-3 px-4">Stream State</th>
                  <th className="py-3 px-4">Perception State</th>
                  <th className="py-3 px-4">Stream FPS</th>
                  <th className="py-3 px-4">AI & Tracks</th>
                  <th className="py-3 px-4">Stream Controls</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF1EC] text-xs">
                {cameras.map((camera) => {
                  const stream = streamStatuses[camera.id];
                  const ai = aiStatuses[camera.id];
                  const tracking = trackingStatuses[camera.id];
                  const isStreaming = stream?.status === 'ACTIVE';
                  const isAI = ai?.ai_status === 'ACTIVE';

                  return (
                    <tr key={camera.id} className="hover:bg-[#F8F9F6] transition-colors">
                      {/* Camera Name & ID */}
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-3">
                          <div className="p-2 rounded-xl bg-[#E4EFC8] text-[#1B260D] shrink-0">
                            <Video className="w-4 h-4" />
                          </div>
                          <div>
                            <div className="font-bold text-[#1A1C19] flex items-center gap-2 text-sm">
                              {camera.name}
                              {!camera.active && (
                                <span className="text-[10px] px-2 py-0.2 rounded-full bg-[#EEF1EC] text-[#747970] font-semibold border border-[#C4C8C0]/60">
                                  DISABLED
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-[#747970] font-mono mt-0.5">{camera.id}</div>
                          </div>
                        </div>
                      </td>

                      {/* Stream Status Badge */}
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        {getStreamBadge(camera)}
                      </td>

                      {/* AI & Tracking Status Badge */}
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        {getAIBadge(camera)}
                      </td>

                      {/* Stream Metrics: FPS & Resolution */}
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        {stream && (stream.status === 'ACTIVE' || stream.frames_received > 0) ? (
                          <div className="space-y-0.5">
                            <div className="text-[#1A1C19] font-bold flex items-center gap-1.5">
                              <span className="w-1.5 h-1.5 rounded-full bg-[#286B3A]" />
                              {stream.fps ? `${stream.fps.toFixed(1)} FPS` : '0.0 FPS'}
                            </div>
                            {stream.resolution && stream.resolution.width > 0 && (
                              <div className="text-[#747970] text-[11px]">
                                {stream.resolution.width}x{stream.resolution.height} • {stream.frames_received} frames
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-[#747970]">—</span>
                        )}
                      </td>

                      {/* AI & Tracking Metrics */}
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        {ai && (ai.ai_status === 'ACTIVE' || ai.frames_inferred > 0) ? (
                          <div className="space-y-0.5">
                            <div className="text-[#386A8F] font-bold flex items-center gap-1.5">
                              <Zap className="w-3.5 h-3.5 text-[#386A8F]" />
                              {ai.inference_fps ? `${ai.inference_fps.toFixed(1)} AI FPS` : '0.0 FPS'}
                              {ai.avg_latency_ms > 0 && (
                                <span className="text-[#747970] text-[11px] font-normal">
                                  ({Math.round(ai.avg_latency_ms)}ms)
                                </span>
                              )}
                            </div>
                            <div className="text-[#286B3A] font-semibold flex items-center gap-1.5 text-[11px]">
                              <Navigation className="w-3 h-3 text-[#286B3A]" />
                              <span>{tracking?.active_tracks || 0} active tracks</span>
                            </div>
                          </div>
                        ) : (
                          <span className="text-[#747970]">—</span>
                        )}
                      </td>

                      {/* Stream & AI Controls */}
                      <td className="py-3.5 px-4 whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          {/* Stream Start/Stop */}
                          {!isStreaming ? (
                            <button
                              onClick={() => onStartStream(camera.id)}
                              disabled={camera.status === 'DEACTIVATED' || !camera.active}
                              title="Start Stream"
                              className="px-3 py-1 text-xs font-semibold bg-[#ABF5B4] hover:bg-[#90e89c] text-[#286B3A] rounded-full transition-all flex items-center gap-1 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-xs"
                            >
                              <Play className="w-3 h-3 fill-current" /> Stream
                            </button>
                          ) : (
                            <button
                              onClick={() => onStopStream(camera.id)}
                              title="Stop Stream"
                              className="px-3 py-1 text-xs font-semibold bg-[#FFDAD6] hover:bg-[#ffc9c2] text-[#BA1A1A] rounded-full transition-all flex items-center gap-1 cursor-pointer shadow-xs"
                            >
                              <Square className="w-3 h-3 fill-current" /> Stop
                            </button>
                          )}

                          {/* AI Start/Stop Toggle */}
                          {!isAI ? (
                            <button
                              onClick={() => onStartAI(camera.id)}
                              disabled={!isStreaming || camera.status === 'DEACTIVATED'}
                              title={isStreaming ? 'Start AI & Tracking' : 'Start video stream first'}
                              className="px-3 py-1 text-xs font-semibold bg-[#CCE5FF] hover:bg-[#b8daff] text-[#386A8F] rounded-full transition-all flex items-center gap-1 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-xs"
                            >
                              <Cpu className="w-3 h-3" /> AI & Track
                            </button>
                          ) : (
                            <button
                              onClick={() => onStopAI(camera.id)}
                              title="Stop AI & Tracking"
                              className="px-3 py-1 text-xs font-semibold bg-[#FFDDAF] hover:bg-[#ffd199] text-[#8A5700] rounded-full transition-all flex items-center gap-1 cursor-pointer shadow-xs"
                            >
                              <Cpu className="w-3 h-3" /> Stop AI
                            </button>
                          )}

                          <button
                            onClick={() => onRestartStream(camera.id)}
                            disabled={camera.status === 'DEACTIVATED' || !camera.active}
                            title="Restart Stream"
                            className="p-1.5 text-[#747970] hover:text-[#1A1C19] bg-[#EEF1EC] hover:bg-[#E7EAE5] rounded-full transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-xs"
                          >
                            <RotateCw className="w-3.5 h-3.5" />
                          </button>

                          <button
                            onClick={() => onPreviewStream(camera)}
                            title="Live Frame Preview with Tracking HUD"
                            className="px-3 py-1 text-xs font-semibold bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1B260D] border border-[#C4C8C0]/50 rounded-full transition-all flex items-center gap-1 cursor-pointer shadow-xs"
                          >
                            <Eye className="w-3.5 h-3.5 text-[#5F7F24]" /> Preview
                          </button>
                        </div>
                      </td>

                      {/* Management Actions */}
                      <td className="py-3.5 px-4 text-right whitespace-nowrap">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => onViewDetails(camera)}
                            title="View Camera Details"
                            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#44483E] hover:text-[#1A1C19] flex items-center justify-center transition-colors cursor-pointer border border-[#C4C8C0]/40 shadow-xs"
                          >
                            <Info className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => onEditCamera(camera)}
                            title="Edit Camera Configuration"
                            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#FFDDAF] text-[#44483E] hover:text-[#8A5700] flex items-center justify-center transition-colors cursor-pointer border border-[#C4C8C0]/40 shadow-xs"
                          >
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => onDeactivateCamera(camera)}
                            disabled={camera.status === 'DEACTIVATED'}
                            title={camera.status === 'DEACTIVATED' ? 'Already Deactivated' : 'Deactivate Camera'}
                            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#FFDDAF] text-[#44483E] hover:text-[#8A5700] flex items-center justify-center transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer border border-[#C4C8C0]/40 shadow-xs"
                          >
                            <PowerOff className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => onDeleteCamera(camera)}
                            title="Delete Camera"
                            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#FFDAD6] text-[#44483E] hover:text-[#BA1A1A] flex items-center justify-center transition-colors cursor-pointer border border-[#C4C8C0]/40 shadow-xs"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
