import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  UploadCloud,
  Play,
  AlertOctagon,
  Clock,
  Zap,
  Users,
  Car,
  Shield,
  Layers,
  Download,
  Trash2,
  Plus,
  Compass,
  FileVideo,
  Crosshair,
  RefreshCw,
  Sliders,
} from 'lucide-react';
import { videoAnalysisApi } from '../api/video_analysis';
import type {
  VideoAnalysisJob,
  VideoAnalysisConfig,
  VideoZone,
  VideoAnalysisResults,
} from '../types/video_analysis';

export const VideoAnalysisPage: React.FC = () => {
  // Navigation & Step State
  const [currentJob, setCurrentJob] = useState<VideoAnalysisJob | null>(null);
  const [results, setResults] = useState<VideoAnalysisResults | null>(null);
  const [historyJobs, setHistoryJobs] = useState<VideoAnalysisJob[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [timelineFilter, setTimelineFilter] = useState<'SECURITY' | 'ALL' | 'TELEMETRY'>('SECURITY');

  // Upload State
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Zone & Config Editor State
  const [zones, setZones] = useState<VideoZone[]>([]);
  const [activeZoneType, setActiveZoneType] = useState<'POLYGON' | 'LINE'>('POLYGON');
  const [newZoneName, setNewZoneName] = useState('Restricted Sector');
  const [newZoneTargetPerson, setNewZoneTargetPerson] = useState(true);
  const [newZoneTargetVehicle, setNewZoneTargetVehicle] = useState(true);
  const [newZoneDwell, setNewZoneDwell] = useState(3.0);
  const [newZoneDirection, setNewZoneDirection] = useState<'ANY' | 'A_TO_B' | 'B_TO_A'>('ANY');

  const [currentPoints, setCurrentPoints] = useState<[number, number][]>([]);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Detection Configuration
  const [config, setConfig] = useState<VideoAnalysisConfig>({
    detect_person: true,
    detect_vehicle: true,
    enable_tracking: true,
    enable_zones: true,
    confidence_threshold: 0.35,
    frame_stride: 2,
    batch_size: 4,
    ai_profile: 'FORENSIC_HIGH_ACCURACY',
  });

  // Processing & Polling State
  const [processing, setProcessing] = useState(false);
  const pollIntervalRef = useRef<any>(null);

  // Video Playback State
  const videoPlayerRef = useRef<HTMLVideoElement | null>(null);

  // Toast Notification
  const [toast, setToast] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null);

  const showToast = (type: 'success' | 'error' | 'info', message: string) => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 4000);
  };

  // Load analysis history
  const fetchHistory = useCallback(async () => {
    setHistoryLoading(true);
    try {
      const res = await videoAnalysisApi.listJobs();
      setHistoryJobs(res.items);
    } catch {
      // Non-blocking history load
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  // Background status polling when a job is PROCESSING
  useEffect(() => {
    if (!currentJob || currentJob.status !== 'PROCESSING') {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      setProcessing(false);
      return;
    }

    setProcessing(true);
    pollIntervalRef.current = setInterval(async () => {
      try {
        const updated = await videoAnalysisApi.getAnalysis(currentJob.id);
        setCurrentJob(updated);

        if (updated.status === 'COMPLETED') {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
          setProcessing(false);
          const res = await videoAnalysisApi.getResults(updated.id);
          setResults(res);
          showToast('success', `Analysis completed for ${updated.filename}!`);
          fetchHistory();
        } else if (updated.status === 'FAILED' || updated.status === 'CANCELLED') {
          clearInterval(pollIntervalRef.current);
          pollIntervalRef.current = null;
          setProcessing(false);
          showToast('error', updated.error_message || `Analysis ${updated.status.toLowerCase()}.`);
          fetchHistory();
        }
      } catch {
        // Continue polling
      }
    }, 1500);

    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
      }
    };
  }, [currentJob?.id, currentJob?.status, fetchHistory]);

  // Handle File Upload
  const handleFileUpload = async (file: File) => {
    setUploadError(null);
    setUploading(true);
    setUploadProgress(0);

    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!ext || !['mp4', 'mov', 'avi', 'mkv'].includes(ext)) {
      setUploadError('Unsupported format. Please upload MP4, MOV, AVI, or MKV.');
      setUploading(false);
      return;
    }

    if (file.size > 500 * 1024 * 1024) {
      setUploadError('File exceeds maximum upload size of 500 MB.');
      setUploading(false);
      return;
    }

    try {
      const job = await videoAnalysisApi.uploadVideo(file, (e) => {
        if (e.total) {
          setUploadProgress(Math.round((e.loaded / e.total) * 100));
        }
      });

      setCurrentJob(job);
      setResults(null);
      setZones([]);
      setCurrentPoints([]);
      showToast('success', `Uploaded ${job.filename} (${job.width}x${job.height}, ${job.duration_seconds}s)`);
      fetchHistory();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || err.message || 'Upload failed.';
      setUploadError(msg);
      showToast('error', msg);
    } finally {
      setUploading(false);
    }
  };

  // Canvas Drawing for Zones
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !currentJob) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const img = new Image();
    img.src = videoAnalysisApi.getThumbnailUrl(currentJob.id);
    img.onload = () => {
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

      // Render saved zones
      const scaleX = canvas.width / (currentJob.width || canvas.width);
      const scaleY = canvas.height / (currentJob.height || canvas.height);

      zones.forEach((z, idx) => {
        ctx.strokeStyle = idx % 2 === 0 ? '#5F7F24' : '#386A8F';
        ctx.fillStyle = idx % 2 === 0 ? 'rgba(95, 127, 36, 0.25)' : 'rgba(56, 106, 143, 0.25)';
        ctx.lineWidth = 2;

        if (z.zone_type === 'POLYGON' && z.points.length >= 3) {
          ctx.beginPath();
          z.points.forEach(([px, py], pIdx) => {
            const cx = px * scaleX;
            const cy = py * scaleY;
            if (pIdx === 0) ctx.moveTo(cx, cy);
            else ctx.lineTo(cx, cy);
          });
          ctx.closePath();
          ctx.fill();
          ctx.stroke();

          // Zone name tag
          const [lx, ly] = z.points[0];
          ctx.fillStyle = '#1A1C19';
          ctx.fillRect(lx * scaleX, ly * scaleY - 20, ctx.measureText(z.name).width + 14, 18);
          ctx.fillStyle = '#E4EFC8';
          ctx.font = 'bold 10px Inter, sans-serif';
          ctx.fillText(z.name, lx * scaleX + 6, ly * scaleY - 7);
        } else if (z.zone_type === 'LINE' && z.points.length >= 2) {
          const [p1x, p1y] = z.points[0];
          const [p2x, p2y] = z.points[1];
          ctx.beginPath();
          ctx.moveTo(p1x * scaleX, p1y * scaleY);
          ctx.lineTo(p2x * scaleX, p2y * scaleY);
          ctx.stroke();

          // Endpoints
          ctx.fillStyle = '#ffffff';
          ctx.beginPath();
          ctx.arc(p1x * scaleX, p1y * scaleY, 4, 0, Math.PI * 2);
          ctx.arc(p2x * scaleX, p2y * scaleY, 4, 0, Math.PI * 2);
          ctx.fill();
        }
      });

      // Render currently in-progress drawing points
      if (currentPoints.length > 0) {
        ctx.strokeStyle = '#5F7F24';
        ctx.fillStyle = 'rgba(95, 127, 36, 0.3)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        currentPoints.forEach(([px, py], pIdx) => {
          const cx = px * scaleX;
          const cy = py * scaleY;
          if (pIdx === 0) ctx.moveTo(cx, cy);
          else ctx.lineTo(cx, cy);
        });
        if (activeZoneType === 'POLYGON' && currentPoints.length >= 3) {
          ctx.closePath();
          ctx.fill();
        }
        ctx.stroke();

        // Draw point handles
        currentPoints.forEach(([px, py]) => {
          ctx.fillStyle = '#5F7F24';
          ctx.beginPath();
          ctx.arc(px * scaleX, py * scaleY, 5, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = '#ffffff';
          ctx.lineWidth = 1.5;
          ctx.stroke();
        });
      }
    };
  }, [currentJob, zones, currentPoints, activeZoneType]);

  // Handle Canvas Click to Draw Zone
  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!canvasRef.current || !currentJob) return;

    const rect = canvasRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;

    // Convert display coordinate to original video pixels
    const videoW = currentJob.width || canvasRef.current.width;
    const videoH = currentJob.height || canvasRef.current.height;
    const origX = Math.round((clickX / rect.width) * videoW);
    const origY = Math.round((clickY / rect.height) * videoH);

    const newPoints: [number, number][] = [...currentPoints, [origX, origY]];

    if (activeZoneType === 'LINE' && newPoints.length === 2) {
      saveNewZone(newPoints);
      setCurrentPoints([]);
    } else {
      setCurrentPoints(newPoints);
    }
  };

  const saveNewZone = (pointsToSave: [number, number][]) => {
    const targets: string[] = [];
    if (newZoneTargetPerson) targets.push('person');
    if (newZoneTargetVehicle) targets.push('car', 'vehicle', 'truck', 'bus');

    const newZone: VideoZone = {
      name: newZoneName.trim() || `Zone ${zones.length + 1}`,
      zone_type: activeZoneType,
      points: pointsToSave,
      enabled: true,
      target_object_types: targets,
      direction: newZoneDirection,
      dwell_threshold_seconds: newZoneDwell,
    };

    setZones([...zones, newZone]);
    setCurrentPoints([]);
    showToast('info', `Added ${activeZoneType.toLowerCase()} zone: ${newZone.name}`);
  };

  const handleFinishPolygon = () => {
    if (currentPoints.length < 3) {
      showToast('error', 'Polygon zone requires at least 3 points.');
      return;
    }
    saveNewZone(currentPoints);
  };

  // Start Batch Analysis
  const handleStartAnalysis = async () => {
    if (!currentJob) return;

    try {
      const updated = await videoAnalysisApi.startAnalysis(currentJob.id, config, zones);
      setCurrentJob(updated);
      setProcessing(true);
      showToast('info', 'Batch video analysis initiated...');
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || err.message || 'Failed to start analysis.';
      showToast('error', msg);
    }
  };

  // Cancel Running Analysis
  const handleCancelAnalysis = async () => {
    if (!currentJob) return;

    try {
      const updated = await videoAnalysisApi.cancelAnalysis(currentJob.id);
      setCurrentJob(updated);
      setProcessing(false);
      showToast('info', 'Analysis cancelled.');
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || err.message || 'Failed to cancel analysis.';
      showToast('error', msg);
    }
  };

  // View Past Job Results
  const handleViewPastJob = async (job: VideoAnalysisJob) => {
    setCurrentJob(job);
    if (job.status === 'COMPLETED') {
      try {
        const res = await videoAnalysisApi.getResults(job.id);
        setResults(res);
      } catch {
        showToast('error', 'Failed to load results.');
      }
    } else {
      setResults(null);
    }
  };

  // Delete Job
  const handleDeleteJob = async (jobId: string, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    if (!confirm('Are you sure you want to delete this analysis job?')) return;

    try {
      await videoAnalysisApi.deleteJob(jobId);
      if (currentJob?.id === jobId) {
        setCurrentJob(null);
        setResults(null);
      }
      fetchHistory();
      showToast('success', 'Job and video artifacts deleted.');
    } catch {
      showToast('error', 'Failed to delete job.');
    }
  };

  // Timeline seek helper
  const handleSeekTimeline = (sec: number) => {
    if (videoPlayerRef.current) {
      videoPlayerRef.current.currentTime = sec;
      videoPlayerRef.current.play().catch(() => {});
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 rounded-full shadow-lg border text-xs font-semibold transition-all transform animate-in fade-in slide-in-from-top-2 duration-200 ${
            toast.type === 'success'
              ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24]/30'
              : toast.type === 'error'
              ? 'bg-[#FFDAD6] text-[#410002] border-[#BA1A1A]/30'
              : 'bg-[#CCE5FF] text-[#001D32] border-[#386A8F]/30'
          }`}
        >
          {toast.message}
        </div>
      )}

      {/* Header Banner */}
      <div className="bg-white border border-[#C4C8C0]/60 rounded-2xl p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[#E4EFC8] text-[#1B260D]">
              Forensic Suite
            </span>
            <span className="text-xs text-[#747970] font-mono">BATCH INVESTIGATION WORKSPACE</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1A1C19] flex items-center gap-2.5">
            <Crosshair className="w-6 h-6 text-[#5F7F24]" /> Video Investigation & Intelligence
          </h1>
          <p className="text-xs text-[#44483E] mt-1 max-w-2xl leading-relaxed">
            Upload recorded surveillance video, draw spatial virtual fence zones, run YOLO26 & ByteTrack tracking,
            and inspect interactive forensic incident timelines.
          </p>
        </div>

        {currentJob && (
          <button
            onClick={() => {
              setCurrentJob(null);
              setResults(null);
            }}
            className="px-4 py-2 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] text-xs font-semibold rounded-full border border-[#C4C8C0] transition-colors flex items-center gap-2 self-start cursor-pointer"
          >
            <Plus className="w-4 h-4 text-[#5F7F24]" /> New Investigation
          </button>
        )}
      </div>

      {/* MAIN WORKFLOW CONTAINER */}
      {!currentJob ? (
        /* STEP 1: UPLOAD AREA */
        <div className="space-y-6">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                handleFileUpload(e.dataTransfer.files[0]);
              }
            }}
            className={`border-2 border-dashed rounded-2xl p-12 text-center transition-all bg-white ${
              isDragging
                ? 'border-[#5F7F24] bg-[#E4EFC8]/20'
                : 'border-[#C4C8C0] hover:border-[#5F7F24]/70 hover:bg-[#F8F9F6]'
            }`}
          >
            <div className="max-w-md mx-auto space-y-4">
              <div className="w-14 h-14 rounded-full bg-[#E4EFC8] text-[#5F7F24] flex items-center justify-center mx-auto">
                <UploadCloud className="w-7 h-7" />
              </div>

              <div>
                <h3 className="text-base font-bold text-[#1A1C19]">Upload Video for Investigation</h3>
                <p className="text-xs text-[#44483E] mt-1">
                  Drag and drop a recorded surveillance clip or browse from your device.
                </p>
              </div>

              <div className="flex items-center justify-center gap-2 pt-1">
                {['MP4', 'MOV', 'AVI', 'MKV'].map((fmt) => (
                  <span
                    key={fmt}
                    className="px-2.5 py-1 text-[11px] font-mono font-medium bg-[#EEF1EC] text-[#44483E] rounded-md border border-[#C4C8C0]/40"
                  >
                    {fmt}
                  </span>
                ))}
                <span className="text-[11px] text-[#747970] ml-1">Max 500 MB</span>
              </div>

              {uploading ? (
                <div className="space-y-2 pt-2">
                  <div className="w-full bg-[#EEF1EC] rounded-full h-2 overflow-hidden border border-[#C4C8C0]/40">
                    <div
                      className="bg-[#5F7F24] h-2 rounded-full transition-all duration-300"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                  <p className="text-xs text-[#44483E] font-mono">Uploading & validating: {uploadProgress}%</p>
                </div>
              ) : (
                <label className="inline-flex items-center gap-2 px-6 py-2.5 bg-[#5F7F24] hover:bg-[#526F1E] text-white text-xs font-semibold rounded-full cursor-pointer shadow-xs transition-colors">
                  <UploadCloud className="w-4 h-4" />
                  <span>Browse Video File</span>
                  <input
                    type="file"
                    accept=".mp4,.mov,.avi,.mkv"
                    className="hidden"
                    onChange={(e) => {
                      if (e.target.files && e.target.files[0]) {
                        handleFileUpload(e.target.files[0]);
                      }
                    }}
                  />
                </label>
              )}

              {uploadError && (
                <div className="p-3 bg-[#FFDAD6] text-[#410002] text-xs rounded-xl border border-[#BA1A1A]/30 flex items-center justify-center gap-2">
                  <AlertOctagon className="w-4 h-4 text-[#BA1A1A] shrink-0" />
                  <span>{uploadError}</span>
                </div>
              )}
            </div>
          </div>

          {/* Past History Table */}
          <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-6 shadow-xs">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-bold text-[#1A1C19] flex items-center gap-2">
                <FileVideo className="w-4 h-4 text-[#5F7F24]" /> Investigation History ({historyJobs.length})
              </h3>
              <button
                onClick={fetchHistory}
                disabled={historyLoading}
                className="text-xs text-[#44483E] hover:text-[#1A1C19] flex items-center gap-1.5 cursor-pointer transition-colors"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${historyLoading ? 'animate-spin' : ''}`} /> Refresh
              </button>
            </div>

            {historyJobs.length === 0 ? (
              <div className="text-center py-10 text-[#747970] text-xs">
                No past video analyses recorded. Upload a video clip above to begin.
              </div>
            ) : (
              <div className="overflow-x-auto rounded-xl border border-[#C4C8C0]/40">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#EEF1EC] text-[#44483E] text-[11px] font-semibold">
                    <tr>
                      <th className="py-3 px-4">Video Filename</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Resolution / FPS</th>
                      <th className="py-3 px-4">Duration</th>
                      <th className="py-3 px-4">Detections & Tracks</th>
                      <th className="py-3 px-4">Date</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#C4C8C0]/30 text-[#1A1C19]">
                    {historyJobs.map((j) => (
                      <tr key={j.id} className="hover:bg-[#F3F5F0] transition-colors">
                        <td className="py-3 px-4 font-semibold flex items-center gap-2.5">
                          <FileVideo className="w-4 h-4 text-[#5F7F24] shrink-0" />
                          <span className="truncate max-w-[200px]" title={j.filename}>
                            {j.filename}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                              j.status === 'COMPLETED'
                                ? 'bg-[#ABF5B4] text-[#0A3818]'
                                : j.status === 'PROCESSING'
                                ? 'bg-[#E4EFC8] text-[#1B260D] animate-pulse'
                                : j.status === 'FAILED'
                                ? 'bg-[#FFDAD6] text-[#410002]'
                                : 'bg-[#EEF1EC] text-[#44483E]'
                            }`}
                          >
                            {j.status}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-[#44483E]">
                          {j.width ? `${j.width}x${j.height} @ ${j.source_fps?.toFixed(0)}fps` : '—'}
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-[#44483E]">
                          {j.duration_seconds ? `${j.duration_seconds}s` : '—'}
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-[#44483E]">
                          {j.status === 'COMPLETED' ? (
                            <span>
                              {j.detections_count} dets • {j.tracks_count} tracks •{' '}
                              <strong className="text-[#BA1A1A]">{j.intrusion_events_count} events</strong>
                            </span>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="py-3 px-4 text-xs text-[#747970]">
                          {new Date(j.created_at).toLocaleDateString()}
                        </td>
                        <td className="py-3 px-4 text-right whitespace-nowrap">
                          <div className="flex items-center justify-end gap-2">
                            <button
                              onClick={() => handleViewPastJob(j)}
                              className="px-3 py-1 text-xs font-semibold bg-[#E4EFC8] text-[#1B260D] hover:bg-[#d8e7b5] rounded-full transition-colors cursor-pointer"
                            >
                              Inspect
                            </button>
                            <button
                              onClick={(e) => handleDeleteJob(j.id, e)}
                              className="p-1 text-[#747970] hover:text-[#BA1A1A] rounded-lg hover:bg-[#FFDAD6]/50 transition-colors cursor-pointer"
                              title="Delete Analysis"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* STEP 2 / 3 / 4: INVESTIGATION WORKSPACE */
        <div className="space-y-6">
          {/* Metadata Card Bar */}
          <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">File Name</p>
              <p className="text-xs font-bold text-[#1A1C19] truncate mt-1" title={currentJob.filename}>
                {currentJob.filename}
              </p>
            </div>
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">Resolution</p>
              <p className="text-xs font-mono font-semibold text-[#1A1C19] mt-1">
                {currentJob.width} x {currentJob.height}
              </p>
            </div>
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">Duration</p>
              <p className="text-xs font-mono font-semibold text-[#5F7F24] mt-1">{currentJob.duration_seconds}s</p>
            </div>
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">Total Frames</p>
              <p className="text-xs font-mono font-semibold text-[#1A1C19] mt-1">
                {currentJob.frame_count} ({currentJob.source_fps?.toFixed(0)} FPS)
              </p>
            </div>
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">File Size</p>
              <p className="text-xs font-mono font-semibold text-[#1A1C19] mt-1">
                {(currentJob.file_size_bytes / (1024 * 1024)).toFixed(2)} MB
              </p>
            </div>
            <div className="bg-white p-3.5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
              <p className="text-[10px] font-semibold text-[#747970] uppercase">Status</p>
              <span
                className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                  currentJob.status === 'COMPLETED'
                    ? 'bg-[#ABF5B4] text-[#0A3818]'
                    : currentJob.status === 'PROCESSING'
                    ? 'bg-[#E4EFC8] text-[#1B260D] animate-pulse'
                    : currentJob.status === 'FAILED'
                    ? 'bg-[#FFDAD6] text-[#410002]'
                    : 'bg-[#EEF1EC] text-[#44483E]'
                }`}
              >
                {currentJob.status}
              </span>
            </div>
          </div>

          {/* ACTIVE PROCESSING STATE PROGRESS BAR */}
          {currentJob.status === 'PROCESSING' && (
            <div className="bg-white rounded-2xl p-6 border border-[#C4C8C0]/60 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-[#E4EFC8] flex items-center justify-center text-[#5F7F24]">
                    <RefreshCw className="w-5 h-5 animate-spin" />
                  </div>
                  <div>
                    <h3 className="font-bold text-base text-[#1A1C19]">Batch AI Analysis in Progress...</h3>
                    <p className="text-xs text-[#44483E]">
                      Sequential inference running: YOLO26 Detector • ByteTrack Multi-Tracker • ZoneEngine Rules
                    </p>
                  </div>
                </div>
                <button
                  onClick={handleCancelAnalysis}
                  className="px-4 py-2 bg-[#FFDAD6] text-[#410002] border border-[#BA1A1A]/30 hover:bg-[#ffcdc7] text-xs font-semibold rounded-full transition-colors cursor-pointer"
                >
                  Cancel Analysis
                </button>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-mono text-[#44483E]">
                  <span>
                    Frames: {currentJob.processed_frames} / {currentJob.frame_count}
                  </span>
                  <span className="font-bold text-[#5F7F24]">{currentJob.progress_percent.toFixed(1)}%</span>
                </div>
                <div className="w-full bg-[#EEF1EC] rounded-full h-2.5 overflow-hidden border border-[#C4C8C0]/40">
                  <div
                    className="bg-[#5F7F24] h-2.5 rounded-full transition-all duration-300"
                    style={{ width: `${currentJob.progress_percent}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-4 gap-3 pt-2 text-center">
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <p className="text-[10px] text-[#747970] uppercase font-semibold">Detections</p>
                  <p className="text-lg font-bold font-mono text-[#1A1C19] mt-0.5">{currentJob.detections_count}</p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <p className="text-[10px] text-[#747970] uppercase font-semibold">Unique Tracks</p>
                  <p className="text-lg font-bold font-mono text-[#1A1C19] mt-0.5">{currentJob.tracks_count}</p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <p className="text-[10px] text-[#747970] uppercase font-semibold">Security Events</p>
                  <p className="text-lg font-bold font-mono text-[#BA1A1A] mt-0.5">{currentJob.intrusion_events_count}</p>
                </div>
                <div className="bg-[#F8F9F6] p-3 rounded-xl border border-[#C4C8C0]/40">
                  <p className="text-[10px] text-[#747970] uppercase font-semibold">Inference Speed</p>
                  <p className="text-lg font-bold font-mono text-[#5F7F24] mt-0.5">
                    {currentJob.avg_inference_fps ? `${currentJob.avg_inference_fps.toFixed(1)} FPS` : '...'}
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* COMPLETED INVESTIGATION RESULTS VIEW */}
          {currentJob.status === 'COMPLETED' && results ? (
            <div className="space-y-6">
              {/* Aggregate KPI Summary Cards */}
              <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#5F7F24] mb-1">
                    <Users className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Persons</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#1A1C19]">{results.persons_detected}</p>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#386A8F] mb-1">
                    <Car className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Vehicles</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#1A1C19]">{results.vehicles_detected}</p>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#386A8F] mb-1">
                    <Compass className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Unique Tracks</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#1A1C19]">{results.unique_tracks}</p>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#BA1A1A] mb-1">
                    <Shield className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Events</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#BA1A1A]">
                    {results.security_events_count !== undefined ? results.security_events_count : results.intrusion_events}
                  </p>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#8A5700] mb-1">
                    <Clock className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Proc. Time</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#1A1C19]">{results.processing_time_seconds}s</p>
                  <p className="text-[10px] text-[#747970] font-mono mt-0.5">
                    Source: {results.source_fps ? `${results.source_fps} FPS` : 'N/A'}
                  </p>
                </div>

                <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
                  <div className="flex items-center gap-2 text-[#5F7F24] mb-1">
                    <Zap className="w-4 h-4" />
                    <span className="text-[11px] font-semibold uppercase text-[#747970]">Speed</span>
                  </div>
                  <p className="text-2xl font-bold font-mono text-[#5F7F24]">
                    {results.processing_fps ? `${results.processing_fps} FPS` : `${results.avg_inference_fps} FPS`}
                  </p>
                  <div className="flex items-center gap-1.5 flex-wrap mt-1">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#E4EFC8] text-[#1B260D] font-mono">
                      {results.profile_display_name
                        ? `${results.profile_display_name} — ${results.model_name || 'YOLO26M'}`
                        : (results.ai_profile === 'LIVE_SURVEILLANCE' ? 'Live — YOLO26S' : 'Forensic — YOLO26M')}
                    </span>
                    {results.realtime_factor && (
                      <span className="px-1.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#ABF5B4] text-[#0A3818]">
                        {results.realtime_factor}x Realtime
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {/* Main Analysis Video & Interactive Timeline */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Annotated Video Player (2 Cols) */}
                <div className="lg:col-span-2 bg-white rounded-2xl overflow-hidden border border-[#C4C8C0]/60 shadow-xs flex flex-col">
                  <div className="p-3 bg-[#EEF1EC] border-b border-[#C4C8C0]/60 flex items-center justify-between text-xs text-[#1A1C19]">
                    <span className="font-semibold flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#5F7F24] animate-pulse" />
                      Annotated Intelligence Playback
                    </span>
                    <a
                      href={videoAnalysisApi.getVideoUrl(currentJob.id)}
                      download={`${currentJob.filename}_analyzed.mp4`}
                      className="px-3 py-1.5 bg-[#5F7F24] hover:bg-[#526F1E] text-white font-semibold rounded-full text-xs transition-colors flex items-center gap-1.5 cursor-pointer shadow-xs"
                    >
                      <Download className="w-3.5 h-3.5" /> Download MP4
                    </a>
                  </div>

                  <div className="relative bg-black flex-1 flex items-center justify-center aspect-video">
                    <video
                      ref={videoPlayerRef}
                      src={videoAnalysisApi.getVideoUrl(currentJob.id)}
                      className="w-full h-full object-contain"
                      controls
                    />
                  </div>
                </div>

                {/* Interactive Incident Timeline (1 Col) */}
                <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-5 shadow-xs flex flex-col h-[560px]">
                  <div className="flex flex-col gap-3 pb-3 border-b border-[#C4C8C0]/60">
                    <div className="flex items-center justify-between">
                      <h3 className="font-bold text-[#1A1C19] text-sm flex items-center gap-2">
                        <Clock className="w-4 h-4 text-[#5F7F24]" /> Incident Timeline
                      </h3>
                      <span className="text-[11px] text-[#747970]">Click event to seek</span>
                    </div>

                    {/* Timeline Category Filters */}
                    <div className="grid grid-cols-3 gap-1 bg-[#EEF1EC] p-1 rounded-xl text-[11px] font-semibold">
                      <button
                        onClick={() => setTimelineFilter('SECURITY')}
                        className={`py-1.5 px-2 rounded-lg text-center transition-all cursor-pointer ${
                          timelineFilter === 'SECURITY'
                            ? 'bg-[#5F7F24] text-white font-bold shadow-xs'
                            : 'text-[#44483E] hover:text-[#1A1C19]'
                        }`}
                      >
                        Security ({results.timeline.filter((e) => e.category !== 'TELEMETRY').length})
                      </button>
                      <button
                        onClick={() => setTimelineFilter('ALL')}
                        className={`py-1.5 px-2 rounded-lg text-center transition-all cursor-pointer ${
                          timelineFilter === 'ALL'
                            ? 'bg-[#5F7F24] text-white font-bold shadow-xs'
                            : 'text-[#44483E] hover:text-[#1A1C19]'
                        }`}
                      >
                        All ({results.timeline.length})
                      </button>
                      <button
                        onClick={() => setTimelineFilter('TELEMETRY')}
                        className={`py-1.5 px-2 rounded-lg text-center transition-all cursor-pointer ${
                          timelineFilter === 'TELEMETRY'
                            ? 'bg-[#5F7F24] text-white font-bold shadow-xs'
                            : 'text-[#44483E] hover:text-[#1A1C19]'
                        }`}
                      >
                        Telemetry ({results.timeline.filter((e) => e.category === 'TELEMETRY').length})
                      </button>
                    </div>
                  </div>

                  <div className="flex-1 overflow-y-auto space-y-2 pt-3 pr-1">
                    {results.timeline.filter((e) => {
                      if (timelineFilter === 'SECURITY') return e.category !== 'TELEMETRY';
                      if (timelineFilter === 'TELEMETRY') return e.category === 'TELEMETRY';
                      return true;
                    }).length === 0 ? (
                      <div className="text-center py-16 text-xs text-[#747970]">
                        No events found for the selected category filter.
                      </div>
                    ) : (
                      results.timeline
                        .filter((e) => {
                          if (timelineFilter === 'SECURITY') return e.category !== 'TELEMETRY';
                          if (timelineFilter === 'TELEMETRY') return e.category === 'TELEMETRY';
                          return true;
                        })
                        .map((ev, idx) => {
                          const isSecurity =
                            ev.category === 'SECURITY' ||
                            ev.event_type.startsWith('ZONE_') ||
                            ev.event_type === 'LINE_CROSSING' ||
                            ev.event_type === 'LOITERING';
                          const isIntelligence =
                            ev.category === 'INTELLIGENCE' ||
                            ev.event_type === 'ANPR' ||
                            ev.event_type === 'FACE_RECOGNITION';

                          return (
                            <div
                              key={idx}
                              onClick={() => handleSeekTimeline(ev.timestamp_sec)}
                              className="p-3 rounded-xl border border-[#C4C8C0]/40 bg-[#F8F9F6] hover:border-[#5F7F24] hover:bg-white transition-all cursor-pointer group flex items-start justify-between gap-2"
                            >
                              <div className="space-y-1">
                                <div className="flex items-center gap-2 flex-wrap">
                                  <span
                                    className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold ${
                                      isSecurity
                                        ? 'bg-[#FFDAD6] text-[#410002]'
                                        : isIntelligence
                                        ? 'bg-[#CCE5FF] text-[#001D32]'
                                        : 'bg-[#EEF1EC] text-[#44483E]'
                                    }`}
                                  >
                                    {ev.event_type}
                                  </span>
                                  <span className="text-xs font-semibold text-[#1A1C19] group-hover:text-[#5F7F24]">
                                    {ev.description}
                                  </span>
                                </div>
                                {ev.zone_name && (
                                  <p className="text-[11px] text-[#747970] font-medium">Zone: {ev.zone_name}</p>
                                )}
                              </div>

                              <span className="font-mono text-xs font-semibold text-[#5F7F24] bg-[#E4EFC8] px-2 py-0.5 rounded-md shrink-0">
                                {ev.timestamp_formatted}
                              </span>
                            </div>
                          );
                        })
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* CONFIGURATION & ZONE DRAWING WORKSPACE (QUEUED STATE) */
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Interactive Zone Canvas (2 Cols) */}
              <div className="lg:col-span-2 bg-white rounded-2xl border border-[#C4C8C0]/60 p-6 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-bold text-[#1A1C19] text-base flex items-center gap-2">
                      <Layers className="w-5 h-5 text-[#5F7F24]" /> Virtual Fence Zone Configuration
                    </h3>
                    <p className="text-xs text-[#747970] mt-0.5">
                      Click directly on the video frame below to plot security fence coordinates.
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        setActiveZoneType('POLYGON');
                        setCurrentPoints([]);
                      }}
                      className={`px-3.5 py-1.5 text-xs font-semibold rounded-full border transition-all cursor-pointer ${
                        activeZoneType === 'POLYGON'
                          ? 'bg-[#5F7F24] text-white border-[#5F7F24] shadow-xs'
                          : 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60 hover:bg-[#E7EAE5]'
                      }`}
                    >
                      Polygon Fence
                    </button>
                    <button
                      onClick={() => {
                        setActiveZoneType('LINE');
                        setCurrentPoints([]);
                      }}
                      className={`px-3.5 py-1.5 text-xs font-semibold rounded-full border transition-all cursor-pointer ${
                        activeZoneType === 'LINE'
                          ? 'bg-[#5F7F24] text-white border-[#5F7F24] shadow-xs'
                          : 'bg-[#EEF1EC] text-[#44483E] border-[#C4C8C0]/60 hover:bg-[#E7EAE5]'
                      }`}
                    >
                      Tripwire Line
                    </button>
                  </div>
                </div>

                {/* Canvas Area */}
                <div className="relative bg-[#1A1C19] rounded-xl overflow-hidden aspect-video flex items-center justify-center border border-[#C4C8C0]/60">
                  <canvas
                    ref={canvasRef}
                    width={640}
                    height={360}
                    onClick={handleCanvasClick}
                    className="w-full h-full object-contain cursor-crosshair"
                  />
                  {currentPoints.length > 0 && activeZoneType === 'POLYGON' && (
                    <div className="absolute bottom-3 left-3 bg-white/95 text-[#1A1C19] px-3.5 py-2 rounded-xl text-xs flex items-center gap-2.5 border border-[#C4C8C0] shadow-md backdrop-blur-md">
                      <span className="font-mono text-[#5F7F24] font-semibold">{currentPoints.length} points plotted</span>
                      <button
                        onClick={handleFinishPolygon}
                        className="px-2.5 py-1 bg-[#5F7F24] hover:bg-[#526F1E] font-semibold rounded-full text-white cursor-pointer text-xs"
                      >
                        Close & Save Polygon
                      </button>
                      <button
                        onClick={() => setCurrentPoints([])}
                        className="text-[#747970] hover:text-[#1A1C19] text-xs cursor-pointer ml-1"
                      >
                        Reset
                      </button>
                    </div>
                  )}
                </div>

                {/* Active Zones List */}
                <div className="space-y-2.5">
                  <h4 className="text-xs font-semibold text-[#747970] uppercase">
                    Configured Video Zones ({zones.length})
                  </h4>
                  {zones.length === 0 ? (
                    <p className="text-xs text-[#747970] italic">
                      No zones created yet. Draw on the preview above or continue with global AI tracking.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {zones.map((z, idx) => (
                        <div
                          key={idx}
                          className="p-3 bg-[#F8F9F6] border border-[#C4C8C0]/40 rounded-xl flex items-center justify-between text-xs"
                        >
                          <div>
                            <span className="font-semibold text-[#1A1C19]">{z.name}</span>
                            <span className="text-[#747970] ml-2 font-mono text-[11px]">
                              ({z.zone_type} • {z.points.length} pts • {z.dwell_threshold_seconds}s dwell)
                            </span>
                          </div>
                          <button
                            onClick={() => setZones(zones.filter((_, i) => i !== idx))}
                            className="text-[#747970] hover:text-[#BA1A1A] p-1 cursor-pointer transition-colors"
                            title="Remove Zone"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Analysis Settings & Launch (1 Col) */}
              <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-6 shadow-xs space-y-5 flex flex-col justify-between">
                <div className="space-y-4">
                  <h3 className="font-bold text-[#1A1C19] text-base flex items-center gap-2">
                    <Sliders className="w-5 h-5 text-[#5F7F24]" /> Analysis Configuration
                  </h3>

                  {/* Zone Creation Parameters */}
                  <div className="p-3.5 bg-[#F8F9F6] rounded-xl border border-[#C4C8C0]/40 space-y-3 text-xs">
                    <p className="font-semibold text-[#1A1C19] text-[11px] uppercase">New Zone Parameters</p>
                    <div>
                      <label className="text-[11px] text-[#747970] font-medium">Zone Name</label>
                      <input
                        type="text"
                        value={newZoneName}
                        onChange={(e) => setNewZoneName(e.target.value)}
                        className="w-full mt-1 px-3 py-2 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                        placeholder="e.g. Restricted Sector"
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="text-[11px] text-[#747970] font-medium">Dwell Threshold</label>
                        <input
                          type="number"
                          step="0.5"
                          min="0"
                          value={newZoneDwell}
                          onChange={(e) => setNewZoneDwell(parseFloat(e.target.value) || 0)}
                          className="w-full mt-1 px-3 py-2 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                        />
                      </div>
                      <div>
                        <label className="text-[11px] text-[#747970] font-medium">Direction</label>
                        <select
                          value={newZoneDirection}
                          onChange={(e: any) => setNewZoneDirection(e.target.value)}
                          className="w-full mt-1 px-3 py-2 bg-white border border-[#C4C8C0] rounded-xl text-xs text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                        >
                          <option value="ANY">Any Direction</option>
                          <option value="A_TO_B">A to B (Inbound)</option>
                          <option value="B_TO_A">B to A (Outbound)</option>
                        </select>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 pt-1">
                      <label className="flex items-center gap-2 cursor-pointer text-[#1A1C19]">
                        <input
                          type="checkbox"
                          checked={newZoneTargetPerson}
                          onChange={(e) => setNewZoneTargetPerson(e.target.checked)}
                          className="rounded accent-[#5F7F24]"
                        />
                        <span className="text-xs">Person</span>
                      </label>
                      <label className="flex items-center gap-2 cursor-pointer text-[#1A1C19]">
                        <input
                          type="checkbox"
                          checked={newZoneTargetVehicle}
                          onChange={(e) => setNewZoneTargetVehicle(e.target.checked)}
                          className="rounded accent-[#5F7F24]"
                        />
                        <span className="text-xs">Vehicles</span>
                      </label>
                    </div>
                  </div>

                  {/* AI Detection Filter Checkboxes */}
                  <div className="space-y-2">
                    <p className="text-[11px] font-semibold text-[#747970] uppercase">Perception Layers</p>

                    <label className="flex items-center justify-between p-3 rounded-xl border border-[#C4C8C0]/40 bg-[#F8F9F6] hover:bg-white transition-colors cursor-pointer">
                      <div className="flex items-center gap-2.5">
                        <Users className="w-4 h-4 text-[#5F7F24]" />
                        <span className="text-xs font-semibold text-[#1A1C19]">Person Detection</span>
                      </div>
                      <input
                        type="checkbox"
                        checked={config.detect_person}
                        onChange={(e) => setConfig({ ...config, detect_person: e.target.checked })}
                        className="rounded accent-[#5F7F24]"
                      />
                    </label>

                    <label className="flex items-center justify-between p-3 rounded-xl border border-[#C4C8C0]/40 bg-[#F8F9F6] hover:bg-white transition-colors cursor-pointer">
                      <div className="flex items-center gap-2.5">
                        <Car className="w-4 h-4 text-[#386A8F]" />
                        <span className="text-xs font-semibold text-[#1A1C19]">Vehicle Detection</span>
                      </div>
                      <input
                        type="checkbox"
                        checked={config.detect_vehicle}
                        onChange={(e) => setConfig({ ...config, detect_vehicle: e.target.checked })}
                        className="rounded accent-[#5F7F24]"
                      />
                    </label>

                    <label className="flex items-center justify-between p-3 rounded-xl border border-[#C4C8C0]/40 bg-[#F8F9F6] hover:bg-white transition-colors cursor-pointer">
                      <div className="flex items-center gap-2.5">
                        <Compass className="w-4 h-4 text-[#386A8F]" />
                        <span className="text-xs font-semibold text-[#1A1C19]">ByteTrack Tracking</span>
                      </div>
                      <input
                        type="checkbox"
                        checked={config.enable_tracking}
                        onChange={(e) => setConfig({ ...config, enable_tracking: e.target.checked })}
                        className="rounded accent-[#5F7F24]"
                      />
                    </label>

                    <label className="flex items-center justify-between p-3 rounded-xl border border-[#C4C8C0]/40 bg-[#F8F9F6] hover:bg-white transition-colors cursor-pointer">
                      <div className="flex items-center gap-2.5">
                        <Shield className="w-4 h-4 text-[#BA1A1A]" />
                        <span className="text-xs font-semibold text-[#1A1C19]">Virtual Zones Rule Engine</span>
                      </div>
                      <input
                        type="checkbox"
                        checked={config.enable_zones}
                        onChange={(e) => setConfig({ ...config, enable_zones: e.target.checked })}
                        className="rounded accent-[#5F7F24]"
                      />
                    </label>
                  </div>

                  {/* Confidence Slider */}
                  <div className="space-y-1.5 pt-1">
                    <div className="flex justify-between text-xs font-medium text-[#44483E]">
                      <span>Confidence Threshold</span>
                      <span className="font-mono font-bold text-[#5F7F24]">
                        {Math.round((config.confidence_threshold || 0.35) * 100)}%
                      </span>
                    </div>
                    <input
                      type="range"
                      min="0.10"
                      max="0.90"
                      step="0.05"
                      value={config.confidence_threshold || 0.35}
                      onChange={(e) =>
                        setConfig({ ...config, confidence_threshold: parseFloat(e.target.value) })
                      }
                      className="w-full accent-[#5F7F24]"
                    />
                  </div>

                  {/* Video Source & AI Profile Selection */}
                  <div className="space-y-3 pt-3 border-t border-[#C4C8C0]/40">
                    <div className="flex items-center justify-between px-3 py-2 bg-[#F8F9F6] border border-[#C4C8C0]/40 rounded-xl">
                      <span className="text-[10px] font-semibold text-[#747970] uppercase">Video Source</span>
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-[#CCE5FF] text-[#001D32]">
                        <FileVideo className="w-3 h-3" />
                        Uploaded Recorded Video
                      </span>
                    </div>

                    <div>
                      <label className="text-[11px] text-[#747970] font-semibold block mb-2">
                        AI Analysis Profile
                      </label>
                      <div className="grid grid-cols-1 gap-2">
                        <button
                          type="button"
                          onClick={() => setConfig({ ...config, ai_profile: 'FORENSIC_HIGH_ACCURACY' })}
                          className={`w-full text-left p-3 rounded-xl border transition-all cursor-pointer ${
                            config.ai_profile === 'FORENSIC_HIGH_ACCURACY' || !config.ai_profile
                              ? 'bg-[#E4EFC8]/40 border-[#5F7F24] ring-1 ring-[#5F7F24]'
                              : 'bg-[#F8F9F6] border-[#C4C8C0]/40 hover:border-[#5F7F24]/50'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-xs text-[#1A1C19]">Forensic / High Accuracy</span>
                              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-[#CCE5FF] text-[#001D32]">
                                YOLO26M
                              </span>
                            </div>
                            <span className="text-[10px] font-semibold text-[#1B260D] bg-[#E4EFC8] px-2 py-0.5 rounded-full">
                              Default for Uploads
                            </span>
                          </div>
                          <p className="text-[11px] text-[#44483E] mt-1 leading-snug">
                            Forensic investigation, distant/small object analysis, higher recall precision.
                          </p>
                        </button>

                        <button
                          type="button"
                          onClick={() => setConfig({ ...config, ai_profile: 'LIVE_SURVEILLANCE' })}
                          className={`w-full text-left p-3 rounded-xl border transition-all cursor-pointer ${
                            config.ai_profile === 'LIVE_SURVEILLANCE'
                              ? 'bg-[#E4EFC8]/40 border-[#5F7F24] ring-1 ring-[#5F7F24]'
                              : 'bg-[#F8F9F6] border-[#C4C8C0]/40 hover:border-[#5F7F24]/50'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-xs text-[#1A1C19]">Live Surveillance</span>
                              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-[#ABF5B4] text-[#0A3818]">
                                YOLO26S
                              </span>
                            </div>
                            <span className="text-[10px] font-medium text-[#747970]">Fast Analysis</span>
                          </div>
                          <p className="text-[11px] text-[#44483E] mt-1 leading-snug">
                            Low-latency balanced profile. High throughput and fast frame processing.
                          </p>
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className="text-[11px] text-[#747970] font-medium">Sampling Stride</label>
                        <select
                          value={config.frame_stride || 2}
                          onChange={(e) => setConfig({ ...config, frame_stride: parseInt(e.target.value) || 2 })}
                          className="w-full mt-1 px-3 py-2 bg-white border border-[#C4C8C0] rounded-xl text-xs font-medium text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                        >
                          <option value={1}>1x (All Frames)</option>
                          <option value={2}>2x (Half Frames - Balanced)</option>
                          <option value={3}>3x (1/3rd Frames - Fast)</option>
                        </select>
                      </div>

                      <div>
                        <label className="text-[11px] text-[#747970] font-medium">Batch Size</label>
                        <select
                          value={config.batch_size || 4}
                          onChange={(e) => setConfig({ ...config, batch_size: parseInt(e.target.value) || 4 })}
                          className="w-full mt-1 px-3 py-2 bg-white border border-[#C4C8C0] rounded-xl text-xs font-medium text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                        >
                          <option value={1}>1 (Single frame)</option>
                          <option value={2}>2 frames</option>
                          <option value={4}>4 frames (Optimal)</option>
                          <option value={8}>8 frames</option>
                        </select>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Launch Button */}
                <button
                  onClick={handleStartAnalysis}
                  disabled={processing}
                  className="w-full py-3 bg-[#5F7F24] hover:bg-[#526F1E] text-white font-semibold rounded-full shadow-xs transition-all flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 text-sm mt-4"
                >
                  <Play className="w-4 h-4 fill-current" />
                  <span>Start Batch Analysis</span>
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
