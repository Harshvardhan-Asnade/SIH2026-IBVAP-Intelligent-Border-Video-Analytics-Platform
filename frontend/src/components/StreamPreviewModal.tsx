import React, { useState, useEffect, useRef } from 'react';
import {
  X,
  RefreshCw,
  Play,
  Square,
  RotateCw,
  Video,
  Activity,
  Sliders,
  Cpu,
  Eye,
  Shield,
  Zap,
  Navigation,
  AlertTriangle,
} from 'lucide-react';
import type { Camera } from '../types/camera';
import type { StreamStatus } from '../types/stream';
import type { CameraAIStatus } from '../types/ai';
import type { CameraTrackingStatus, Track } from '../types/tracking';
import type { IntrusionEvent } from '../types/zone';
import { streamApi } from '../api/streams';
import { trackingApi } from '../api/tracking';
import { zoneApi } from '../api/zones';
import { ZoneManagerModal } from './ZoneManagerModal';

interface StreamPreviewModalProps {
  camera: Camera | null;
  streamStatus?: StreamStatus;
  aiStatus?: CameraAIStatus;
  trackingStatus?: CameraTrackingStatus;
  isOpen: boolean;
  onClose: () => void;
  onStartStream: (cameraId: string) => Promise<void>;
  onStopStream: (cameraId: string) => Promise<void>;
  onRestartStream: (cameraId: string) => Promise<void>;
  onStartAI: (cameraId: string) => Promise<void>;
  onStopAI: (cameraId: string) => Promise<void>;
}

export const StreamPreviewModal: React.FC<StreamPreviewModalProps> = ({
  camera,
  streamStatus,
  aiStatus,
  trackingStatus,
  isOpen,
  onClose,
  onStartStream,
  onStopStream,
  onRestartStream,
  onStartAI,
  onStopAI,
}) => {
  const [frameUrl, setFrameUrl] = useState<string>('');
  const [frameError, setFrameError] = useState<boolean>(false);
  const [loadingAction, setLoadingAction] = useState<boolean>(false);
  const [autoRefresh, setAutoRefresh] = useState<boolean>(true);
  const [showOverlay, setShowOverlay] = useState<boolean>(true);
  const [recentTracks, setRecentTracks] = useState<Track[]>([]);
  const [recentEvents, setRecentEvents] = useState<IntrusionEvent[]>([]);
  const [activeSidebarTab, setActiveSidebarTab] = useState<'tracks' | 'events'>('tracks');
  const [isZoneManagerOpen, setIsZoneManagerOpen] = useState<boolean>(false);

  const intervalRef = useRef<any>(null);

  const refreshFrame = () => {
    if (!camera) return;
    const baseUrl = streamApi.getFrameUrl(camera.id);
    const url = showOverlay ? `${baseUrl}&overlay=true` : baseUrl;
    setFrameUrl(url);
    setFrameError(false);
  };

  const fetchTrackingAndEvents = async () => {
    if (!camera) return;
    try {
      if (aiStatus?.ai_status === 'ACTIVE') {
        const trData = await trackingApi.getRecentTracks({ camera_id: camera.id, limit: 12 });
        setRecentTracks(trData.items);
      }
      const evData = await zoneApi.getRecentEvents({ camera_id: camera.id, limit: 12 });
      setRecentEvents(evData.items);
    } catch {
      // Silent in background
    }
  };

  useEffect(() => {
    if (isOpen && camera) {
      refreshFrame();
      fetchTrackingAndEvents();
      if (autoRefresh) {
        intervalRef.current = setInterval(() => {
          refreshFrame();
          fetchTrackingAndEvents();
        }, 1000);
      }
    }
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [isOpen, camera, autoRefresh, showOverlay, aiStatus?.ai_status]);

  if (!isOpen || !camera) return null;

  const isStreamActive = streamStatus?.status === 'ACTIVE';
  const isStreamStarting = streamStatus?.status === 'STARTING' || streamStatus?.status === 'RECONNECTING';
  const isAIActive = aiStatus?.ai_status === 'ACTIVE';

  const handleAction = async (action: () => Promise<void>) => {
    setLoadingAction(true);
    try {
      await action();
    } finally {
      setLoadingAction(false);
    }
  };

  const getObjectColorBadge = (objectType: string) => {
    switch (objectType.toLowerCase()) {
      case 'person':
        return 'bg-[#ABF5B4] text-[#0A3818] border-[#286B3A]/30';
      case 'car':
      case 'vehicle':
        return 'bg-[#CCE5FF] text-[#001D32] border-[#386A8F]/30';
      case 'truck':
      case 'bus':
        return 'bg-[#D0F8FF] text-[#001F28] border-[#00687A]/30';
      case 'motorcycle':
      case 'bicycle':
        return 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30';
      default:
        return 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60';
    }
  };

  const getEventBadge = (eventType: string) => {
    switch (eventType) {
      case 'ZONE_ENTRY':
        return 'bg-[#FFDAD6] text-[#410002] border-[#BA1A1A]/30 animate-pulse';
      case 'ZONE_DWELL':
        return 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30';
      case 'ZONE_EXIT':
        return 'bg-[#CCE5FF] text-[#001D32] border-[#386A8F]/30';
      case 'LINE_CROSSING':
        return 'bg-[#E8DEF8] text-[#21005D] border-[#6750A4]/30';
      default:
        return 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60';
    }
  };

  return (
    <>
      <div className="fixed inset-0 z-40 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs">
        <div className="bg-white border border-[#C4C8C0]/60 w-full max-w-6xl rounded-[28px] overflow-hidden shadow-2xl flex flex-col max-h-[92vh]">
          {/* Header */}
          <div className="flex items-center justify-between px-6 py-4 border-b border-[#C4C8C0]/40 bg-[#EEF1EC]/60">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-[#E4EFC8] text-[#1B260D] rounded-2xl">
                <Video className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-[#1A1C19] tracking-tight flex items-center gap-2">
                  {camera.name}
                  {isStreamActive && (
                    <span className="flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-full bg-[#ABF5B4] text-[#0A3818] border border-[#286B3A]/30">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#286B3A] animate-pulse" />
                      LIVE
                    </span>
                  )}
                  {isAIActive && (
                    <span className="flex items-center gap-1 text-[11px] font-mono px-2 py-0.5 rounded-full bg-[#CCE5FF] text-[#001D32] border border-[#386A8F]/30">
                      <Zap className="w-3 h-3 text-[#386A8F] animate-pulse" />
                      AI & FENCE
                    </span>
                  )}
                </h3>
                <p className="text-xs text-[#747970] font-mono">{camera.rtsp_url}</p>
              </div>
            </div>

            {/* Header Action Controls */}
            <div className="flex items-center gap-2">
              <button
                onClick={() => setIsZoneManagerOpen(true)}
                className="px-3.5 py-1.5 text-xs font-semibold text-[#8A5700] hover:text-[#6E4400] bg-[#FFDDAF] rounded-full border border-[#8A5700]/30 transition-colors flex items-center gap-1.5 cursor-pointer shadow-2xs"
              >
                <Shield className="w-3.5 h-3.5 text-[#8A5700]" />
                Virtual Zones
              </button>

              <button
                onClick={() => setShowOverlay(!showOverlay)}
                className={`px-3.5 py-1.5 text-xs font-semibold rounded-full border transition-colors flex items-center gap-1.5 cursor-pointer shadow-2xs ${
                  showOverlay
                    ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24]/40'
                    : 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60'
                }`}
                title="Toggle AI bounding boxes, tracks & zone overlay"
              >
                <Eye className="w-3.5 h-3.5" />
                {showOverlay ? 'HUD On' : 'HUD Off'}
              </button>

              <button
                onClick={() => setAutoRefresh(!autoRefresh)}
                className={`p-2 rounded-full border transition-colors cursor-pointer ${
                  autoRefresh
                    ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24]/40'
                    : 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60'
                }`}
                title={autoRefresh ? 'Auto-refresh active (1 FPS)' : 'Auto-refresh paused'}
              >
                <RotateCw className={`w-4 h-4 ${autoRefresh ? 'animate-spin' : ''}`} />
              </button>

              <button
                onClick={onClose}
                className="p-2 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-[#EEF1EC] transition-colors cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
          </div>

          {/* Main Visual Content + Sidebar */}
          <div className="flex-1 flex flex-col lg:flex-row min-h-0 bg-[#F8F9F6]">
            {/* Live Video Canvas Area */}
            <div className="flex-1 relative flex items-center justify-center p-4 min-h-[300px] lg:min-h-[440px] bg-[#1A1C19]">
              {isStreamActive ? (
                frameError ? (
                  <div className="text-center p-8 text-[#C4C8C0]">
                    <Activity className="w-10 h-10 mx-auto mb-2 text-[#FFDAD6]" />
                    <p className="text-sm font-semibold text-white">Frame Capture Failed</p>
                    <p className="text-xs text-[#C4C8C0] mt-1">Waiting for next keyframe from stream...</p>
                  </div>
                ) : (
                  <div className="relative max-h-full max-w-full flex items-center justify-center rounded-2xl overflow-hidden border border-white/10 shadow-2xl">
                    <img
                      src={frameUrl}
                      alt={`Stream preview for ${camera.name}`}
                      onError={() => setFrameError(true)}
                      className="max-h-[60vh] w-auto object-contain select-none"
                    />
                  </div>
                )
              ) : isStreamStarting ? (
                <div className="text-center p-8 text-[#C4C8C0]">
                  <RefreshCw className="w-10 h-10 mx-auto mb-3 text-[#E4EFC8] animate-spin" />
                  <p className="text-sm font-semibold text-white">Connecting to RTSP Stream...</p>
                  <p className="text-xs text-[#C4C8C0] mt-1">Acquiring video codecs and initializing buffer.</p>
                </div>
              ) : (
                <div className="text-center p-8 text-[#747970]">
                  <Video className="w-12 h-12 mx-auto mb-3 text-white/30" />
                  <p className="text-sm font-semibold text-white">Stream Ingestion Inactive</p>
                  <p className="text-xs text-[#C4C8C0] mt-1 max-w-xs mx-auto">
                    Start stream ingestion using the controls below to view live feed and AI tracking.
                  </p>
                </div>
              )}

              {/* Bottom Stream Status Badge */}
              <div className="absolute bottom-6 left-6 flex items-center gap-3 bg-white/90 backdrop-blur-md px-3.5 py-1.5 rounded-full border border-[#C4C8C0]/60 text-xs font-mono shadow-md">
                <span className="flex items-center gap-1.5 text-[#1A1C19] font-bold">
                  <span className={`w-2 h-2 rounded-full ${isStreamActive ? 'bg-[#286B3A]' : 'bg-[#747970]'}`} />
                  {streamStatus?.status || 'INACTIVE'}
                </span>
                {isStreamActive && streamStatus?.resolution && (
                  <span className="text-[#44483E] border-l border-[#C4C8C0]/60 pl-3">
                    {streamStatus.resolution.width}x{streamStatus.resolution.height}
                  </span>
                )}
                {isAIActive && (
                  <span className="text-[#386A8F] border-l border-[#C4C8C0]/60 pl-3 flex items-center gap-1 font-semibold">
                    <Zap className="w-3 h-3" />
                    {aiStatus?.inference_fps ? `${aiStatus.inference_fps.toFixed(1)} AI FPS` : '0.0 AI FPS'}
                  </span>
                )}
                {isAIActive && trackingStatus && (
                  <span className="text-[#286B3A] border-l border-[#C4C8C0]/60 pl-3 flex items-center gap-1 font-semibold">
                    <Navigation className="w-3 h-3" />
                    {trackingStatus.active_tracks} Tracks
                  </span>
                )}
              </div>
            </div>

            {/* Sidebar: Active Tracks vs Spatial Intrusion Events */}
            <div className="w-full lg:w-80 bg-[#F8F9F6] border-t lg:border-t-0 lg:border-l border-[#C4C8C0]/40 p-4 flex flex-col max-h-[300px] lg:max-h-none overflow-y-auto">
              {/* Tab Selector */}
              <div className="grid grid-cols-2 gap-1.5 p-1 bg-[#EEF1EC] rounded-xl border border-[#C4C8C0]/40 mb-3">
                <button
                  type="button"
                  onClick={() => setActiveSidebarTab('tracks')}
                  className={`py-1 text-xs font-semibold rounded-lg transition-colors cursor-pointer flex items-center justify-center gap-1.5 ${
                    activeSidebarTab === 'tracks'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  <Navigation className="w-3 h-3 text-[#386A8F]" />
                  Tracks ({trackingStatus?.active_tracks || 0})
                </button>
                <button
                  type="button"
                  onClick={() => setActiveSidebarTab('events')}
                  className={`py-1 text-xs font-semibold rounded-lg transition-colors cursor-pointer flex items-center justify-center gap-1.5 ${
                    activeSidebarTab === 'events'
                      ? 'bg-white text-[#1A1C19] shadow-xs'
                      : 'text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  <AlertTriangle className="w-3 h-3 text-[#8A5700]" />
                  Intrusions ({recentEvents.length})
                </button>
              </div>

              {/* Tab 1: Active Tracks */}
              {activeSidebarTab === 'tracks' && (
                <div className="space-y-2 flex-1 overflow-y-auto">
                  {!isAIActive ? (
                    <div className="py-8 text-center text-[#747970]">
                      <Cpu className="w-8 h-8 mx-auto mb-2 text-[#C4C8C0]" />
                      <p className="text-xs font-semibold text-[#1A1C19]">Tracking Disabled</p>
                      <p className="text-[11px] text-[#747970] mt-1">Start AI worker below to track objects.</p>
                    </div>
                  ) : recentTracks.length === 0 ? (
                    <div className="py-8 text-center text-[#747970]">
                      <Activity className="w-8 h-8 mx-auto mb-2 text-[#5F7F24] animate-pulse" />
                      <p className="text-xs font-semibold text-[#1A1C19]">Tracking Video Feed...</p>
                      <p className="text-[11px] text-[#747970] mt-1">No active object tracks in frame.</p>
                    </div>
                  ) : (
                    recentTracks.map((t, idx) => (
                      <div
                        key={`${t.track_id}-${idx}`}
                        className="p-2.5 rounded-xl bg-white border border-[#C4C8C0]/50 hover:border-[#5F7F24]/50 transition-colors flex items-center justify-between text-xs font-mono shadow-2xs"
                      >
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5">
                            <span className="font-bold text-[#386A8F]">#{t.track_id}</span>
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-bold border uppercase ${getObjectColorBadge(
                                t.object_type
                              )}`}
                            >
                              {t.object_type}
                            </span>
                          </div>
                          <div className="text-[10px] text-[#747970] flex items-center gap-2">
                            <span>Age: {t.age}f</span>
                            <span>Trail: {t.trajectory.length} pts</span>
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-[#1A1C19] font-bold">{Math.round(t.confidence * 100)}%</div>
                          <div className="text-[10px] text-[#286B3A] font-semibold">{t.state}</div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Tab 2: Spatial Intrusion Events */}
              {activeSidebarTab === 'events' && (
                <div className="space-y-2 flex-1 overflow-y-auto">
                  {recentEvents.length === 0 ? (
                    <div className="py-8 text-center text-[#747970]">
                      <Shield className="w-8 h-8 mx-auto mb-2 text-[#C4C8C0]" />
                      <p className="text-xs font-semibold text-[#1A1C19]">No Recent Intrusions</p>
                      <p className="text-[11px] text-[#747970] mt-1">
                        Configure virtual fence zones to detect zone entry, dwell, and line crossings.
                      </p>
                    </div>
                  ) : (
                    recentEvents.map((ev) => (
                      <div
                        key={ev.id}
                        className="p-2.5 rounded-xl bg-white border border-[#C4C8C0]/50 hover:border-[#8A5700]/50 transition-colors text-xs font-mono space-y-1 shadow-2xs"
                      >
                        <div className="flex items-center justify-between">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${getEventBadge(
                              ev.event_type
                            )}`}
                          >
                            {ev.event_type}
                          </span>
                          <span className="text-[10px] text-[#747970]">
                            {new Date(ev.timestamp).toLocaleTimeString()}
                          </span>
                        </div>
                        <div className="flex items-center justify-between text-[#1A1C19]">
                          <span className="font-semibold text-[#8A5700] truncate max-w-[150px]">
                            {ev.zone_name}
                          </span>
                          <span className="text-[#386A8F] font-bold">
                            {ev.object_type.toUpperCase()} #{ev.track_id}
                          </span>
                        </div>
                        {ev.event_type === 'ZONE_DWELL' && (
                          <div className="text-[10px] text-[#8A5700]">
                            Dwell Time: {ev.dwell_duration_seconds}s
                          </div>
                        )}
                        {ev.event_type === 'LINE_CROSSING' && ev.metadata?.direction && (
                          <div className="text-[10px] text-[#6750A4]">
                            Direction: {ev.metadata.direction}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Metrics Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 p-4 bg-white border-t border-[#C4C8C0]/40 text-xs">
            <div className="bg-[#EEF1EC]/60 p-2.5 rounded-xl border border-[#C4C8C0]/40">
              <div className="flex items-center gap-1.5 text-[#747970] mb-1 font-semibold">
                <Activity className="w-3.5 h-3.5 text-[#386A8F]" />
                <span>Video FPS</span>
              </div>
              <p className="text-base font-bold text-[#1A1C19] font-mono">
                {streamStatus?.fps ? streamStatus.fps.toFixed(1) : '0.0'}
              </p>
            </div>

            <div className="bg-[#EEF1EC]/60 p-2.5 rounded-xl border border-[#C4C8C0]/40">
              <div className="flex items-center gap-1.5 text-[#747970] mb-1 font-semibold">
                <Zap className="w-3.5 h-3.5 text-[#5F7F24]" />
                <span>AI FPS</span>
              </div>
              <p className="text-base font-bold text-[#5F7F24] font-mono">
                {aiStatus?.inference_fps ? aiStatus.inference_fps.toFixed(1) : '0.0'}
              </p>
            </div>

            <div className="bg-[#EEF1EC]/60 p-2.5 rounded-xl border border-[#C4C8C0]/40">
              <div className="flex items-center gap-1.5 text-[#747970] mb-1 font-semibold">
                <Navigation className="w-3.5 h-3.5 text-[#286B3A]" />
                <span>Active Tracks</span>
              </div>
              <p className="text-base font-bold text-[#286B3A] font-mono">
                {trackingStatus?.active_tracks || 0}
              </p>
            </div>

            <div className="bg-[#EEF1EC]/60 p-2.5 rounded-xl border border-[#C4C8C0]/40">
              <div className="flex items-center gap-1.5 text-[#747970] mb-1 font-semibold">
                <Shield className="w-3.5 h-3.5 text-[#8A5700]" />
                <span>Intrusions</span>
              </div>
              <p className="text-base font-bold text-[#8A5700] font-mono">{recentEvents.length}</p>
            </div>

            <div className="bg-[#EEF1EC]/60 p-2.5 rounded-xl border border-[#C4C8C0]/40">
              <div className="flex items-center gap-1.5 text-[#747970] mb-1 font-semibold">
                <Sliders className="w-3.5 h-3.5 text-[#6750A4]" />
                <span>Avg Track Age</span>
              </div>
              <p className="text-base font-bold text-[#6750A4] font-mono">
                {trackingStatus?.average_track_age ? `${trackingStatus.average_track_age.toFixed(1)}f` : '0f'}
              </p>
            </div>
          </div>

          {/* Modal Footer Controls */}
          <div className="flex items-center justify-between px-6 py-4 bg-[#EEF1EC]/40 border-t border-[#C4C8C0]/40">
            <div className="flex items-center gap-3">
              {!isAIActive ? (
                <button
                  onClick={() => handleAction(() => onStartAI(camera.id))}
                  disabled={!isStreamActive || loadingAction}
                  className="px-5 py-2 text-xs font-semibold bg-[#5F7F24] hover:bg-[#4E6B1D] text-white rounded-full transition-colors flex items-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-xs"
                >
                  <Cpu className="w-4 h-4" /> Start AI & Tracking
                </button>
              ) : (
                <button
                  onClick={() => handleAction(() => onStopAI(camera.id))}
                  disabled={loadingAction}
                  className="px-5 py-2 text-xs font-semibold bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30 hover:bg-[#FFD294] rounded-full transition-colors flex items-center gap-2 cursor-pointer"
                >
                  <Cpu className="w-4 h-4" /> Stop AI & Tracking
                </button>
              )}
            </div>

            <div className="flex items-center gap-2.5">
              {!isStreamActive ? (
                <button
                  onClick={() => handleAction(() => onStartStream(camera.id))}
                  disabled={camera.status === 'DEACTIVATED' || !camera.active || loadingAction}
                  className="px-5 py-2 text-xs font-semibold bg-[#286B3A] hover:bg-[#1E522C] text-white rounded-full transition-colors flex items-center gap-2 disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer shadow-xs"
                >
                  <Play className="w-4 h-4 fill-current" /> Start Stream
                </button>
              ) : (
                <button
                  onClick={() => handleAction(() => onStopStream(camera.id))}
                  disabled={loadingAction}
                  className="px-5 py-2 text-xs font-semibold bg-[#FFDAD6] text-[#410002] border border-[#BA1A1A]/30 hover:bg-[#FFCCD0] rounded-full transition-colors flex items-center gap-2 cursor-pointer"
                >
                  <Square className="w-4 h-4 fill-current" /> Stop Stream
                </button>
              )}

              <button
                onClick={() => handleAction(() => onRestartStream(camera.id))}
                disabled={camera.status === 'DEACTIVATED' || !camera.active || loadingAction}
                className="p-2 text-[#44483E] hover:text-[#1A1C19] bg-white hover:bg-[#EEF1EC] rounded-full border border-[#C4C8C0]/60 transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                title="Restart Stream"
              >
                <RotateCw className={`w-4 h-4 ${loadingAction ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Zone Manager Modal */}
      <ZoneManagerModal
        isOpen={isZoneManagerOpen}
        camera={camera}
        onClose={() => setIsZoneManagerOpen(false)}
      />
    </>
  );
};
