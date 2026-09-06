import React, { useState, useEffect, useCallback } from 'react';
import {
  X,
  Shield,
  Plus,
  Edit2,
  Trash2,
  AlertCircle,
} from 'lucide-react';
import type { Camera } from '../types/camera';
import type { Zone } from '../types/zone';
import { zoneApi } from '../api/zones';
import { ZoneDrawerModal } from './ZoneDrawerModal';
import { ConfirmDialog } from './ConfirmDialog';

interface ZoneManagerModalProps {
  isOpen: boolean;
  camera: Camera | null;
  onClose: () => void;
}

export const ZoneManagerModal: React.FC<ZoneManagerModalProps> = ({
  isOpen,
  camera,
  onClose,
}) => {
  const [zones, setZones] = useState<Zone[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Drawer modal state for creating/editing
  const [isDrawerOpen, setIsDrawerOpen] = useState<boolean>(false);
  const [zoneToEdit, setZoneToEdit] = useState<Zone | null>(null);

  // Delete dialog state
  const [deletingZone, setDeletingZone] = useState<Zone | null>(null);
  const [isDeleting, setIsDeleting] = useState<boolean>(false);

  const fetchZones = useCallback(async () => {
    if (!camera) return;
    setLoading(true);
    setError(null);
    try {
      const data = await zoneApi.listZones({ camera_id: camera.id });
      setZones(data.items);
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to load zones.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [camera]);

  useEffect(() => {
    if (isOpen && camera) {
      fetchZones();
    }
  }, [isOpen, camera, fetchZones]);

  if (!isOpen || !camera) return null;

  const handleToggleZone = async (zone: Zone) => {
    try {
      await zoneApi.updateZone(zone.id, { enabled: !zone.enabled });
      await fetchZones();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to toggle zone.';
      setError(msg);
    }
  };

  const handleDeleteZone = async () => {
    if (!deletingZone) return;
    setIsDeleting(true);
    try {
      await zoneApi.deleteZone(deletingZone.id);
      setDeletingZone(null);
      await fetchZones();
    } catch (err: any) {
      const msg = err.response?.data?.error?.message || 'Failed to delete zone.';
      setError(msg);
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-xs">
      <div className="bg-white border border-[#C4C8C0]/60 w-full max-w-4xl rounded-[28px] overflow-hidden shadow-2xl flex flex-col max-h-[90vh] text-[#1A1C19]">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-[#C4C8C0]/40 bg-[#EEF1EC]/60">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-[#E4EFC8] text-[#1B260D] rounded-2xl">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#1A1C19] tracking-tight">Virtual Fence Zones</h3>
              <p className="text-xs text-[#747970]">
                Camera: <span className="font-semibold text-[#1A1C19]">{camera.name}</span> ({camera.id})
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => {
                setZoneToEdit(null);
                setIsDrawerOpen(true);
              }}
              className="px-4 py-2 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4E6B1D] rounded-full transition-colors flex items-center gap-1.5 shadow-xs cursor-pointer"
            >
              <Plus className="w-4 h-4" /> Add New Zone
            </button>
            <button
              onClick={onClose}
              className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-[#EEF1EC] transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {error && (
            <div className="p-3.5 bg-[#FFDAD6] border border-[#BA1A1A]/30 rounded-2xl flex items-center gap-2 text-xs text-[#410002]">
              <AlertCircle className="w-4 h-4 text-[#BA1A1A] shrink-0" />
              <p>{error}</p>
            </div>
          )}

          {loading ? (
            <div className="p-12 text-center">
              <div className="inline-block w-7 h-7 border-3 border-[#5F7F24] border-t-transparent rounded-full animate-spin mb-3" />
              <p className="text-xs text-[#747970]">Loading configured zones...</p>
            </div>
          ) : zones.length === 0 ? (
            <div className="p-12 text-center bg-[#EEF1EC]/40 rounded-2xl border border-[#C4C8C0]/40">
              <Shield className="w-10 h-10 text-[#C4C8C0] mx-auto mb-3" />
              <h4 className="text-sm font-semibold text-[#1A1C19] mb-1">No Virtual Fence Zones Defined</h4>
              <p className="text-xs text-[#747970] max-w-md mx-auto mb-4">
                Define restricted polygon perimeters or directional line-crossing tripwires on this camera stream to detect intrusions automatically.
              </p>
              <button
                onClick={() => {
                  setZoneToEdit(null);
                  setIsDrawerOpen(true);
                }}
                className="px-5 py-2.5 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4E6B1D] rounded-full transition-colors inline-flex items-center gap-1.5 cursor-pointer shadow-xs"
              >
                <Plus className="w-4 h-4" /> Draw Your First Zone
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {zones.map((zone) => (
                <div
                  key={zone.id}
                  className={`p-4 rounded-2xl border transition-all ${
                    zone.enabled
                      ? 'bg-white border-[#C4C8C0]/60 shadow-xs hover:border-[#5F7F24]/50'
                      : 'bg-[#EEF1EC]/40 border-[#C4C8C0]/40 opacity-60'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-[#1A1C19]">{zone.name}</span>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-semibold ${
                            zone.zone_type === 'POLYGON'
                              ? 'bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30'
                              : 'bg-[#CCE5FF] text-[#001D32] border border-[#386A8F]/30'
                          }`}
                        >
                          {zone.zone_type}
                        </span>
                      </div>
                      <span className="text-[10px] text-[#747970] font-mono">{zone.id}</span>
                    </div>

                    {/* Enable Toggle */}
                    <button
                      type="button"
                      onClick={() => handleToggleZone(zone)}
                      title={zone.enabled ? 'Disable Zone' : 'Enable Zone'}
                      className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors cursor-pointer ${
                        zone.enabled ? 'bg-[#5F7F24]' : 'bg-[#C4C8C0]'
                      }`}
                    >
                      <span
                        className={`inline-block h-3 w-3 transform rounded-full bg-white transition-transform ${
                          zone.enabled ? 'translate-x-5' : 'translate-x-1'
                        }`}
                      />
                    </button>
                  </div>

                  {/* Details */}
                  <div className="space-y-1.5 text-xs text-[#747970] font-mono mb-4">
                    <div className="flex items-center justify-between">
                      <span>Points:</span>
                      <span className="text-[#1A1C19] font-medium">
                        {zone.geometry.points.length} {zone.zone_type === 'POLYGON' ? 'vertices' : 'endpoints'}
                      </span>
                    </div>

                    {zone.zone_type === 'POLYGON' && (
                      <div className="flex items-center justify-between">
                        <span>Dwell Threshold:</span>
                        <span className="text-[#1A1C19] font-medium">{zone.configuration.dwell_threshold_seconds}s</span>
                      </div>
                    )}

                    {zone.zone_type === 'LINE' && (
                      <div className="flex items-center justify-between">
                        <span>Direction Rule:</span>
                        <span className="text-[#8A5700] font-medium">{zone.configuration.direction}</span>
                      </div>
                    )}

                    <div className="flex items-center justify-between">
                      <span>Targets:</span>
                      <span className="text-[#1A1C19] font-medium truncate max-w-[180px]">
                        {zone.configuration.target_object_types.join(', ')}
                      </span>
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#C4C8C0]/30">
                    <button
                      onClick={() => {
                        setZoneToEdit(zone);
                        setIsDrawerOpen(true);
                      }}
                      className="px-3 py-1 text-xs text-[#44483E] hover:text-[#1A1C19] bg-[#EEF1EC] hover:bg-[#E7EAE5] rounded-full border border-[#C4C8C0]/60 transition-colors flex items-center gap-1 cursor-pointer"
                    >
                      <Edit2 className="w-3 h-3" /> Edit
                    </button>
                    <button
                      onClick={() => setDeletingZone(zone)}
                      className="px-3 py-1 text-xs text-[#BA1A1A] hover:text-[#93000A] bg-[#FFDAD6] hover:bg-[#FFCCD0] rounded-full border border-[#BA1A1A]/30 transition-colors flex items-center gap-1 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" /> Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-[#C4C8C0]/40 bg-[#EEF1EC]/60 text-right">
          <button
            onClick={onClose}
            className="px-5 py-2 text-xs font-semibold text-[#44483E] hover:text-[#1A1C19] bg-white hover:bg-[#EEF1EC] rounded-full border border-[#C4C8C0]/60 transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>

      {/* Zone Drawer Modal */}
      <ZoneDrawerModal
        isOpen={isDrawerOpen}
        camera={camera}
        zoneToEdit={zoneToEdit}
        onClose={() => {
          setIsDrawerOpen(false);
          setZoneToEdit(null);
        }}
        onSaved={fetchZones}
      />

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={!!deletingZone}
        title="Delete Virtual Zone"
        message={`Are you sure you want to delete zone "${deletingZone?.name}"? Spatial rule evaluation for this zone will stop immediately.`}
        confirmText="Delete Zone"
        isDestructive={true}
        isLoading={isDeleting}
        onConfirm={handleDeleteZone}
        onCancel={() => setDeletingZone(null)}
      />
    </div>
  );
};
