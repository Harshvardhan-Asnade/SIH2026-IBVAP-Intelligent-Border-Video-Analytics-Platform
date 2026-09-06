import React, { useState, useRef, useEffect, type MouseEvent } from 'react';
import {
  X,
  Shield,
  Layers,
  RotateCcw,
  Trash2,
  Check,
  AlertCircle,
} from 'lucide-react';
import type { Camera } from '../types/camera';
import type { Zone, ZoneCreateInput, ZoneUpdateInput } from '../types/zone';
import { zoneApi } from '../api/zones';

interface ZoneDrawerModalProps {
  isOpen: boolean;
  camera: Camera | null;
  zoneToEdit?: Zone | null;
  onClose: () => void;
  onSaved: () => void;
}

const TARGET_CLASS_OPTIONS = [
  { id: 'person', label: 'Person' },
  { id: 'car', label: 'Car' },
  { id: 'truck', label: 'Truck' },
  { id: 'bus', label: 'Bus' },
  { id: 'motorcycle', label: 'Motorcycle' },
  { id: 'bicycle', label: 'Bicycle' },
];

export const ZoneDrawerModal: React.FC<ZoneDrawerModalProps> = ({
  isOpen,
  camera,
  zoneToEdit,
  onClose,
  onSaved,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [name, setName] = useState<string>('');
  const [zoneType, setZoneType] = useState<'POLYGON' | 'LINE'>('POLYGON');
  const [points, setPoints] = useState<[number, number][]>([]);
  const [targetClasses, setTargetClasses] = useState<string[]>([
    'person',
    'car',
    'motorcycle',
    'truck',
    'bus',
  ]);
  const [direction, setDirection] = useState<'ANY' | 'A_TO_B' | 'B_TO_A'>('ANY');
  const [dwellThreshold, setDwellThreshold] = useState<number>(10);
  const [enabled, setEnabled] = useState<boolean>(true);

  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Base snapshot URL from stream
  const frameUrl = camera ? `/api/v1/streams/${camera.id}/frame?t=${Date.now()}` : '';

  useEffect(() => {
    if (zoneToEdit) {
      setName(zoneToEdit.name);
      setZoneType(zoneToEdit.zone_type);
      setPoints(zoneToEdit.geometry.points || []);
      setTargetClasses(zoneToEdit.configuration.target_object_types || ['person', 'car']);
      setDirection(zoneToEdit.configuration.direction || 'ANY');
      setDwellThreshold(zoneToEdit.configuration.dwell_threshold_seconds || 10);
      setEnabled(zoneToEdit.enabled);
    } else {
      setName('');
      setZoneType('POLYGON');
      setPoints([]);
      setTargetClasses(['person', 'car', 'motorcycle', 'truck', 'bus']);
      setDirection('ANY');
      setDwellThreshold(10);
      setEnabled(true);
    }
    setError(null);
  }, [zoneToEdit, isOpen]);

  // Redraw canvas whenever points or zoneType change
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (points.length === 0) return;

    // Draw lines between points
    ctx.lineWidth = 3;
    ctx.strokeStyle = '#f59e0b'; // Amber-500
    ctx.fillStyle = 'rgba(245, 158, 11, 0.25)';

    if (zoneType === 'POLYGON') {
      ctx.beginPath();
      ctx.moveTo(points[0][0], points[0][1]);
      for (let i = 1; i < points.length; i++) {
        ctx.lineTo(points[i][0], points[i][1]);
      }
      if (points.length >= 3) {
        ctx.closePath();
        ctx.fill();
      }
      ctx.stroke();
    } else if (zoneType === 'LINE') {
      ctx.beginPath();
      ctx.moveTo(points[0][0], points[0][1]);
      if (points.length >= 2) {
        ctx.lineTo(points[1][0], points[1][1]);
      }
      ctx.stroke();

      // Draw direction indicator arrow for line
      if (points.length === 2) {
        const midX = (points[0][0] + points[1][0]) / 2;
        const midY = (points[0][1] + points[1][1]) / 2;
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 12px monospace';
        ctx.fillText(direction, midX + 8, midY - 8);
      }
    }

    // Draw vertex handle points
    points.forEach((pt, index) => {
      ctx.beginPath();
      ctx.arc(pt[0], pt[1], 6, 0, Math.PI * 2);
      ctx.fillStyle = index === 0 ? '#10b981' : '#f59e0b'; // First point is emerald green
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = '#ffffff';
      ctx.stroke();

      // Label point index (A, B or 1, 2...)
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 10px sans-serif';
      const label = zoneType === 'LINE' ? (index === 0 ? 'A' : 'B') : `${index + 1}`;
      ctx.fillText(label, pt[0] + 8, pt[1] + 4);
    });
  }, [points, zoneType, direction]);

  if (!isOpen || !camera) return null;

  const handleCanvasClick = (e: MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;

    const x = Math.round((e.clientX - rect.left) * scaleX);
    const y = Math.round((e.clientY - rect.top) * scaleY);

    if (zoneType === 'LINE' && points.length >= 2) {
      // Line zones have only 2 endpoints (replace Point B if already set)
      setPoints([points[0], [x, y]]);
      return;
    }

    setPoints((prev) => [...prev, [x, y]]);
  };

  const handleUndo = () => {
    setPoints((prev) => prev.slice(0, -1));
  };

  const handleClear = () => {
    setPoints([]);
  };

  const toggleTargetClass = (cls: string) => {
    setTargetClasses((prev) =>
      prev.includes(cls) ? prev.filter((c) => c !== cls) : [...prev, cls]
    );
  };

  const handleSave = async () => {
    if (!name.trim()) {
      setError('Zone name is required');
      return;
    }

    if (zoneType === 'POLYGON' && points.length < 3) {
      setError('Polygon zone requires at least 3 points to form a closed area');
      return;
    }

    if (zoneType === 'LINE' && points.length !== 2) {
      setError('Line crossing zone requires exactly 2 endpoints (Point A and Point B)');
      return;
    }

    if (targetClasses.length === 0) {
      setError('Select at least one target object class');
      return;
    }

    setIsSaving(true);
    setError(null);

    try {
      if (zoneToEdit) {
        const updatePayload: ZoneUpdateInput = {
          name: name.trim(),
          zone_type: zoneType,
          geometry: {
            type: zoneType.toLowerCase() as 'polygon' | 'line',
            points,
          },
          enabled,
          configuration: {
            target_object_types: targetClasses,
            direction,
            dwell_threshold_seconds: dwellThreshold,
          },
        };
        await zoneApi.updateZone(zoneToEdit.id, updatePayload);
      } else {
        const createPayload: ZoneCreateInput = {
          camera_id: camera.id,
          name: name.trim(),
          zone_type: zoneType,
          geometry: {
            type: zoneType.toLowerCase() as 'polygon' | 'line',
            points,
          },
          enabled,
          configuration: {
            target_object_types: targetClasses,
            direction,
            dwell_threshold_seconds: dwellThreshold,
          },
        };
        await zoneApi.createZone(createPayload);
      }

      onSaved();
      onClose();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || err.message || 'Failed to save zone.';
      setError(msg);
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs">
      <div className="bg-white border border-[#C4C8C0]/60 w-full max-w-5xl rounded-[28px] overflow-hidden shadow-2xl flex flex-col max-h-[95vh] text-[#1A1C19]">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#C4C8C0]/40 bg-[#EEF1EC]/60">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-[#E4EFC8] text-[#1B260D] rounded-2xl">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#1A1C19] tracking-tight">
                {zoneToEdit ? `Edit Virtual Zone: ${zoneToEdit.name}` : `Create Virtual Fence Zone`}
              </h3>
              <p className="text-xs text-[#747970]">
                Camera: <span className="font-semibold text-[#1A1C19]">{camera.name}</span> ({camera.id})
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-[#EEF1EC] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column: Interactive Canvas Drawing Area (7 Cols) */}
          <div className="lg:col-span-7 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#44483E] uppercase tracking-wider flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-[#5F7F24]" />
                Click to place {zoneType === 'POLYGON' ? 'polygon vertices' : 'line endpoints'}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleUndo}
                  disabled={points.length === 0}
                  className="px-3 py-1 text-xs bg-white hover:bg-[#EEF1EC] disabled:opacity-40 text-[#44483E] rounded-full border border-[#C4C8C0]/60 transition-colors flex items-center gap-1 cursor-pointer"
                >
                  <RotateCcw className="w-3 h-3" /> Undo Point
                </button>
                <button
                  type="button"
                  onClick={handleClear}
                  disabled={points.length === 0}
                  className="px-3 py-1 text-xs bg-white hover:bg-[#FFDAD6] disabled:opacity-40 text-[#BA1A1A] rounded-full border border-[#C4C8C0]/60 transition-colors flex items-center gap-1 cursor-pointer"
                >
                  <Trash2 className="w-3 h-3" /> Clear
                </button>
              </div>
            </div>

            {/* Canvas Container with Camera Snapshot Background */}
            <div
              ref={containerRef}
              className="relative aspect-video w-full bg-[#1A1C19] rounded-2xl overflow-hidden border border-[#C4C8C0]/60 shadow-inner group"
            >
              {/* Snapshot image background */}
              <img
                src={frameUrl}
                alt="Camera Frame"
                className="absolute inset-0 w-full h-full object-contain pointer-events-none select-none"
                onError={(e) => {
                  (e.target as HTMLElement).style.display = 'none';
                }}
              />

              {/* Interactive Overlay Drawing Canvas */}
              <canvas
                ref={canvasRef}
                width={640}
                height={360}
                onClick={handleCanvasClick}
                className="absolute inset-0 w-full h-full cursor-crosshair"
              />

              {points.length === 0 && (
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                  <div className="px-4 py-2 bg-black/75 rounded-full border border-white/20 text-xs text-white font-mono text-center shadow-lg">
                    Click anywhere on the video frame to start drawing points
                  </div>
                </div>
              )}
            </div>

            {/* Geometry Coordinates Preview */}
            <div className="p-3 bg-[#EEF1EC]/60 rounded-xl border border-[#C4C8C0]/40 text-[11px] font-mono text-[#747970] flex items-center justify-between">
              <div>
                <span className="text-[#1A1C19] font-semibold">Points ({points.length}):</span>{' '}
                {points.length > 0
                  ? points.map((p) => `[${p[0]}, ${p[1]}]`).join(' → ')
                  : 'None placed'}
              </div>
              <span className="text-[#747970]">Coordinate Space: 640x360 px</span>
            </div>
          </div>

          {/* Right Column: Zone Properties & Rule Configuration (5 Cols) */}
          <div className="lg:col-span-5 space-y-4">
            {error && (
              <div className="p-3.5 bg-[#FFDAD6] border border-[#BA1A1A]/30 rounded-2xl flex items-center gap-2 text-xs text-[#410002]">
                <AlertCircle className="w-4 h-4 text-[#BA1A1A] shrink-0" />
                <p>{error}</p>
              </div>
            )}

            {/* Zone Name */}
            <div>
              <label className="block text-xs font-semibold text-[#44483E] mb-1.5">Zone Name *</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Restricted Sector Alpha"
                className="w-full px-3.5 py-2.5 text-xs bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
              />
            </div>

            {/* Zone Type */}
            <div>
              <label className="block text-xs font-semibold text-[#44483E] mb-1.5">Zone Type</label>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setZoneType('POLYGON');
                    if (points.length > 2) setPoints([]);
                  }}
                  className={`px-3.5 py-2 text-xs font-semibold rounded-xl border transition-all cursor-pointer ${
                    zoneType === 'POLYGON'
                      ? 'bg-[#5F7F24] border-[#5F7F24] text-white shadow-xs'
                      : 'bg-[#EEF1EC] border-[#C4C8C0]/60 text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  Polygon Area
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setZoneType('LINE');
                    if (points.length > 2) setPoints(points.slice(0, 2));
                  }}
                  className={`px-3.5 py-2 text-xs font-semibold rounded-xl border transition-all cursor-pointer ${
                    zoneType === 'LINE'
                      ? 'bg-[#5F7F24] border-[#5F7F24] text-white shadow-xs'
                      : 'bg-[#EEF1EC] border-[#C4C8C0]/60 text-[#44483E] hover:text-[#1A1C19]'
                  }`}
                >
                  Tripwire Line
                </button>
              </div>
            </div>

            {/* Line Direction Rule (Only for LINE) */}
            {zoneType === 'LINE' && (
              <div>
                <label className="block text-xs font-semibold text-[#44483E] mb-1.5">
                  Line Crossing Direction Rule
                </label>
                <select
                  value={direction}
                  onChange={(e) => setDirection(e.target.value as any)}
                  className="w-full px-3.5 py-2.5 text-xs bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] font-semibold focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                >
                  <option value="ANY">ANY (Both Directions)</option>
                  <option value="A_TO_B">A → B (Side A to Side B Only)</option>
                  <option value="B_TO_A">B → A (Side B to Side A Only)</option>
                </select>
              </div>
            )}

            {/* Dwell Threshold (Only for POLYGON) */}
            {zoneType === 'POLYGON' && (
              <div>
                <label className="block text-xs font-semibold text-[#44483E] mb-1.5">
                  Dwell Time Threshold (Seconds)
                </label>
                <div className="flex items-center gap-3">
                  <input
                    type="number"
                    min={1}
                    max={3600}
                    value={dwellThreshold}
                    onChange={(e) => setDwellThreshold(Number(e.target.value))}
                    className="w-24 px-3.5 py-2 text-xs bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] font-mono focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                  />
                  <span className="text-xs text-[#747970]">
                    Triggers <code className="text-[#8A5700] font-bold">ZONE_DWELL</code> when object stays inside.
                  </span>
                </div>
              </div>
            )}

            {/* Target Object Classes */}
            <div>
              <label className="block text-xs font-semibold text-[#44483E] mb-1.5">
                Target Object Classes
              </label>
              <div className="grid grid-cols-3 gap-2">
                {TARGET_CLASS_OPTIONS.map((opt) => {
                  const isChecked = targetClasses.includes(opt.id);
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => toggleTargetClass(opt.id)}
                      className={`px-3 py-2 rounded-xl text-xs font-semibold border flex items-center justify-between transition-colors cursor-pointer ${
                        isChecked
                          ? 'bg-[#E4EFC8] border-[#5F7F24]/40 text-[#1B260D]'
                          : 'bg-[#EEF1EC] border-[#C4C8C0]/60 text-[#44483E] hover:text-[#1A1C19]'
                      }`}
                    >
                      <span>{opt.label}</span>
                      {isChecked && <Check className="w-3.5 h-3.5 text-[#5F7F24]" />}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Enable Toggle */}
            <div className="flex items-center justify-between pt-2 border-t border-[#C4C8C0]/40">
              <span className="text-xs font-semibold text-[#44483E]">Zone Enabled</span>
              <button
                type="button"
                onClick={() => setEnabled(!enabled)}
                className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors cursor-pointer ${
                  enabled ? 'bg-[#5F7F24]' : 'bg-[#C4C8C0]'
                }`}
              >
                <span
                  className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                    enabled ? 'translate-x-6' : 'translate-x-1'
                  }`}
                />
              </button>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-4 border-t border-[#C4C8C0]/40 bg-[#EEF1EC]/60 flex items-center justify-between">
          <div className="text-xs text-[#747970]">
            Spatial events: <span className="text-[#5F7F24] font-mono font-bold">ZONE_ENTRY, ZONE_DWELL, ZONE_EXIT, LINE_CROSSING</span>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={onClose}
              disabled={isSaving}
              className="px-5 py-2 text-xs font-semibold text-[#44483E] hover:text-[#1A1C19] bg-white hover:bg-[#EEF1EC] rounded-full border border-[#C4C8C0]/60 transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={isSaving}
              className="px-6 py-2 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4E6B1D] rounded-full transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
            >
              <Check className="w-4 h-4" />
              {isSaving ? 'Saving Zone...' : zoneToEdit ? 'Update Zone' : 'Save Zone'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
