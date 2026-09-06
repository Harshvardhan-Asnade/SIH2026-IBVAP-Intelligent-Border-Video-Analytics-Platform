import React, { useState, useEffect, useCallback, useRef } from 'react';
import type { Camera, CameraCreateInput, CameraUpdateInput } from '../types/camera';
import type { StreamStatus } from '../types/stream';
import type { AIStatusResponse, CameraAIStatus } from '../types/ai';
import type { AllTrackingStatus, CameraTrackingStatus } from '../types/tracking';
import { cameraApi } from '../api/cameras';
import { streamApi } from '../api/streams';
import { aiApi } from '../api/ai';
import { trackingApi } from '../api/tracking';
import { CameraList } from '../components/CameraList';
import { CameraModal } from '../components/CameraModal';
import { CameraDetailModal } from '../components/CameraDetailModal';
import { StreamPreviewModal } from '../components/StreamPreviewModal';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { CheckCircle2, AlertCircle, RefreshCw, Activity, Zap, Shield, Navigation } from 'lucide-react';

export const CamerasPage: React.FC = () => {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [streamStatuses, setStreamStatuses] = useState<Record<string, StreamStatus>>({});
  const [aiEngineStatus, setAiEngineStatus] = useState<AIStatusResponse | null>(null);
  const [cameraAIStatuses, setCameraAIStatuses] = useState<Record<string, CameraAIStatus>>({});
  const [trackingStatuses, setTrackingStatuses] = useState<Record<string, CameraTrackingStatus>>({});
  const [allTrackingStatus, setAllTrackingStatus] = useState<AllTrackingStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [activeFilter, setActiveFilter] = useState<string>('');

  // Modals state
  const [isAddEditOpen, setIsAddEditOpen] = useState<boolean>(false);
  const [selectedCamera, setSelectedCamera] = useState<Camera | null>(null);
  const [detailCamera, setDetailCamera] = useState<Camera | null>(null);
  const [previewCamera, setPreviewCamera] = useState<Camera | null>(null);
  const [deactivatingCamera, setDeactivatingCamera] = useState<Camera | null>(null);
  const [deletingCamera, setDeletingCamera] = useState<Camera | null>(null);

  const pollRef = useRef<any>(null);

  const showToast = (type: 'success' | 'error', text: string) => {
    setToastMessage({ type, text });
    setTimeout(() => {
      setToastMessage(null);
    }, 4000);
  };

  const fetchStreamAndAIStatuses = async (cameraList: Camera[] = cameras) => {
    try {
      const streamResp = await streamApi.getAllStreamStatuses();
      const sMap: Record<string, StreamStatus> = {};
      streamResp.streams.forEach((s) => {
        sMap[s.camera_id] = s;
      });
      setStreamStatuses(sMap);

      const aiStatus = await aiApi.getAIStatus();
      setAiEngineStatus(aiStatus);

      try {
        const trStatus = await trackingApi.getTrackingStatus();
        setAllTrackingStatus(trStatus);
      } catch {}

      const aiMap: Record<string, CameraAIStatus> = {};
      const trMap: Record<string, CameraTrackingStatus> = {};

      await Promise.all(
        cameraList.map(async (c) => {
          try {
            const [cAi, cTr] = await Promise.all([
              aiApi.getCameraAIStatus(c.id),
              trackingApi.getCameraTrackingStatus(c.id),
            ]);
            aiMap[c.id] = cAi;
            trMap[c.id] = cTr;
          } catch {
            // Ignore
          }
        })
      );
      setCameraAIStatuses(aiMap);
      setTrackingStatuses(trMap);
    } catch {
      // Ignore background failure
    }
  };

  const fetchCameras = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const activeParam = activeFilter === 'true' ? true : activeFilter === 'false' ? false : undefined;
      const data = await cameraApi.listCameras({
        search: searchQuery.trim() || undefined,
        status: statusFilter || undefined,
        active: activeParam,
      });
      setCameras(data.items);
      await fetchStreamAndAIStatuses(data.items);
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || err.message || 'Failed to fetch cameras.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [searchQuery, statusFilter, activeFilter]);

  useEffect(() => {
    fetchCameras();
    pollRef.current = setInterval(() => {
      fetchStreamAndAIStatuses();
    }, 3000);
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
      }
    };
  }, [fetchCameras]);

  const handleStartStream = async (cameraId: string) => {
    try {
      await streamApi.startStream(cameraId);
      showToast('success', `Stream started for camera.`);
      await fetchStreamAndAIStatuses();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to start stream.';
      showToast('error', msg);
    }
  };

  const handleStopStream = async (cameraId: string) => {
    try {
      if (cameraAIStatuses[cameraId]?.ai_status === 'ACTIVE') {
        try {
          await aiApi.stopCameraAI(cameraId);
        } catch {}
      }
      await streamApi.stopStream(cameraId);
      showToast('success', `Stream stopped.`);
      await fetchStreamAndAIStatuses();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to stop stream.';
      showToast('error', msg);
    }
  };

  const handleRestartStream = async (cameraId: string) => {
    try {
      await streamApi.restartStream(cameraId);
      showToast('success', `Stream restarted.`);
      await fetchStreamAndAIStatuses();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to restart stream.';
      showToast('error', msg);
    }
  };

  const handleStartAI = async (cameraId: string) => {
    try {
      await aiApi.startCameraAI(cameraId);
      showToast('success', `AI perception & tracking worker started.`);
      await fetchStreamAndAIStatuses();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to start AI.';
      showToast('error', msg);
    }
  };

  const handleStopAI = async (cameraId: string) => {
    try {
      await aiApi.stopCameraAI(cameraId);
      showToast('success', `AI perception & tracking worker stopped.`);
      await fetchStreamAndAIStatuses();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to stop AI.';
      showToast('error', msg);
    }
  };

  const handleCreateOrUpdate = async (data: CameraCreateInput | CameraUpdateInput) => {
    setActionLoading(true);
    try {
      if (selectedCamera) {
        const updated = await cameraApi.updateCamera(selectedCamera.id, data as CameraUpdateInput);
        showToast('success', `Camera "${updated.name}" updated successfully.`);
      } else {
        const created = await cameraApi.createCamera(data as CameraCreateInput);
        showToast('success', `Camera "${created.name}" created with status INACTIVE.`);
      }
      setIsAddEditOpen(false);
      setSelectedCamera(null);
      await fetchCameras();
    } catch (err: any) {
      throw err;
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeactivate = async () => {
    if (!deactivatingCamera) return;
    setActionLoading(true);
    try {
      await cameraApi.deactivateCamera(deactivatingCamera.id);
      showToast('success', `Camera "${deactivatingCamera.name}" has been deactivated.`);
      setDeactivatingCamera(null);
      await fetchCameras();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to deactivate camera.';
      showToast('error', msg);
    } finally {
      setActionLoading(false);
    }
  };

  const handleDelete = async () => {
    if (!deletingCamera) return;
    setActionLoading(true);
    try {
      await cameraApi.deleteCamera(deletingCamera.id);
      showToast('success', `Camera "${deletingCamera.name}" deleted successfully.`);
      setDeletingCamera(null);
      await fetchCameras();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to delete camera.';
      showToast('error', msg);
    } finally {
      setActionLoading(false);
    }
  };

  const activeStreamCount = Object.values(streamStatuses).filter((s) => s.status === 'ACTIVE').length;
  const activeAICount = Object.values(cameraAIStatuses).filter((a) => a.ai_status === 'ACTIVE').length;
  const totalActiveTracks = allTrackingStatus?.active_tracks_total || Object.values(trackingStatuses).reduce((acc, t) => acc + (t.active_tracks || 0), 0);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Toast Notification */}
      {toastMessage && (
        <div
          className={`fixed top-6 right-6 z-50 flex items-center gap-2.5 px-4 py-2.5 rounded-full shadow-lg border text-xs font-semibold transition-all ${
            toastMessage.type === 'success'
              ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/40'
              : 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/40'
          }`}
        >
          {toastMessage.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 text-[#286B3A] shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-[#BA1A1A] shrink-0" />
          )}
          <span>{toastMessage.text}</span>
        </div>
      )}

      {/* Operational Camera Matrix Status Bar */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl px-5 py-3.5 text-[#1A1C19] flex flex-col md:flex-row md:items-center justify-between gap-3 shadow-xs">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center shrink-0">
            <Shield className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-bold text-[#1A1C19] tracking-tight">Camera Feed Registry & AI Perception</h1>
              <span className="text-[10px] px-2 py-0.5 rounded-full bg-[#ABF5B4] text-[#286B3A] font-semibold border border-[#286B3A]/25">
                RTSP MATRIX
              </span>
            </div>
          </div>
        </div>

        {/* AI & Tracking Status Telemetry */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#C4C8C0]/50 rounded-full">
            <span className={`w-2 h-2 rounded-full ${aiEngineStatus?.status === 'READY' ? 'bg-[#286B3A]' : 'bg-[#BA1A1A]'}`} />
            <span className="text-[#44483E] font-medium text-[11px]">{aiEngineStatus?.status || 'INITIALIZING'}</span>
          </div>

          <div className="flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#C4C8C0]/50 rounded-full text-[#44483E] text-[11px] font-medium">
            <Activity className="w-3.5 h-3.5 text-[#286B3A]" />
            <span>Streams: {activeStreamCount}</span>
          </div>

          <div className="flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#C4C8C0]/50 rounded-full text-[#44483E] text-[11px] font-medium">
            <Zap className="w-3.5 h-3.5 text-[#5F7F24]" />
            <span>Active AI: {activeAICount}</span>
          </div>

          <div className="flex items-center gap-2 px-3 py-1 bg-[#EEF1EC] border border-[#C4C8C0]/50 rounded-full text-[#44483E] text-[11px] font-medium">
            <Navigation className="w-3.5 h-3.5 text-[#5F7F24]" />
            <span>Tracks: {totalActiveTracks}</span>
          </div>

          <button
            onClick={() => fetchCameras()}
            disabled={loading}
            className="w-8 h-8 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/50 flex items-center justify-center text-[#1A1C19] transition-colors cursor-pointer shadow-xs disabled:opacity-50"
            title="Refresh stream, AI, and tracking statuses"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-[#5F7F24] ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Global Error Banner */}
      {error && (
        <div className="p-4 bg-[#FFDAD6] border border-[#BA1A1A]/40 rounded-2xl flex items-center gap-3 text-xs text-[#BA1A1A] font-medium">
          <AlertCircle className="w-4 h-4 text-[#BA1A1A] shrink-0" />
          <p>{error}</p>
        </div>
      )}

      {/* Camera & Stream Table */}
      <CameraList
        cameras={cameras}
        streamStatuses={streamStatuses}
        aiStatuses={cameraAIStatuses}
        trackingStatuses={trackingStatuses}
        loading={loading}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        statusFilter={statusFilter}
        onStatusFilterChange={setStatusFilter}
        activeFilter={activeFilter}
        onActiveFilterChange={setActiveFilter}
        onViewDetails={(cam) => setDetailCamera(cam)}
        onEditCamera={(cam) => {
          setSelectedCamera(cam);
          setIsAddEditOpen(true);
        }}
        onDeactivateCamera={(cam) => setDeactivatingCamera(cam)}
        onDeleteCamera={(cam) => setDeletingCamera(cam)}
        onAddNew={() => {
          setSelectedCamera(null);
          setIsAddEditOpen(true);
        }}
        onStartStream={handleStartStream}
        onStopStream={handleStopStream}
        onRestartStream={handleRestartStream}
        onStartAI={handleStartAI}
        onStopAI={handleStopAI}
        onPreviewStream={(cam) => setPreviewCamera(cam)}
      />

      {/* Add / Edit Modal */}
      <CameraModal
        isOpen={isAddEditOpen}
        camera={selectedCamera}
        onClose={() => {
          setIsAddEditOpen(false);
          setSelectedCamera(null);
        }}
        onSubmit={handleCreateOrUpdate}
        isLoading={actionLoading}
      />

      {/* Camera Detail Modal */}
      <CameraDetailModal
        camera={detailCamera}
        onClose={() => setDetailCamera(null)}
      />

      {/* Live Stream Preview Modal with Tracking Overlay */}
      <StreamPreviewModal
        camera={previewCamera}
        streamStatus={previewCamera ? streamStatuses[previewCamera.id] : undefined}
        aiStatus={previewCamera ? cameraAIStatuses[previewCamera.id] : undefined}
        trackingStatus={previewCamera ? trackingStatuses[previewCamera.id] : undefined}
        isOpen={!!previewCamera}
        onClose={() => setPreviewCamera(null)}
        onStartStream={handleStartStream}
        onStopStream={handleStopStream}
        onRestartStream={handleRestartStream}
        onStartAI={handleStartAI}
        onStopAI={handleStopAI}
      />

      {/* Deactivate Confirmation Dialog */}
      <ConfirmDialog
        isOpen={!!deactivatingCamera}
        title="Deactivate Camera"
        message={`Are you sure you want to deactivate "${deactivatingCamera?.name}"? The camera will be marked DEACTIVATED and its video stream will stop.`}
        confirmText="Deactivate Camera"
        isDestructive={true}
        isLoading={actionLoading}
        onConfirm={handleDeactivate}
        onCancel={() => setDeactivatingCamera(null)}
      />

      {/* Delete Confirmation Dialog */}
      <ConfirmDialog
        isOpen={!!deactivatingCamera ? false : !!deletingCamera}
        title="Delete Camera Configuration"
        message={`Are you sure you want to delete camera "${deletingCamera?.name}"? This action cannot be undone.`}
        confirmText="Delete Camera"
        isDestructive={true}
        isLoading={actionLoading}
        onConfirm={handleDelete}
        onCancel={() => setDeletingCamera(null)}
      />
    </div>
  );
};
