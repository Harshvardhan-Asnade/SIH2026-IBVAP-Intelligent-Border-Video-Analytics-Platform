import React, { useState, useEffect } from 'react';
import { X, Video, AlertCircle } from 'lucide-react';
import type { Camera, CameraCreateInput, CameraUpdateInput } from '../types/camera';

interface CameraModalProps {
  isOpen: boolean;
  camera: Camera | null; // null for Create, Camera for Edit
  onClose: () => void;
  onSubmit: (data: CameraCreateInput | CameraUpdateInput) => Promise<void>;
  isLoading?: boolean;
}

export const CameraModal: React.FC<CameraModalProps> = ({
  isOpen,
  camera,
  onClose,
  onSubmit,
  isLoading = false,
}) => {
  const isEditing = !!camera;

  const [formData, setFormData] = useState({
    name: '',
    rtsp_url: '',
    camera_type: 'FIXED',
    location_lat: '',
    location_lng: '',
    location_description: '',
  });

  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (camera) {
      setFormData({
        name: camera.name || '',
        rtsp_url: camera.rtsp_url || '',
        camera_type: camera.camera_type || 'FIXED',
        location_lat: camera.location_lat !== null && camera.location_lat !== undefined ? String(camera.location_lat) : '',
        location_lng: camera.location_lng !== null && camera.location_lng !== undefined ? String(camera.location_lng) : '',
        location_description: camera.location_description || '',
      });
    } else {
      setFormData({
        name: '',
        rtsp_url: '',
        camera_type: 'FIXED',
        location_lat: '',
        location_lng: '',
        location_description: '',
      });
    }
    setValidationError(null);
  }, [camera, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!formData.name.trim()) {
      setValidationError('Camera name is required.');
      return;
    }

    if (!isEditing && !formData.rtsp_url.trim()) {
      setValidationError('RTSP stream URL is required.');
      return;
    }

    let lat: number | null = null;
    let lng: number | null = null;

    if (formData.location_lat.trim()) {
      const parsedLat = parseFloat(formData.location_lat);
      if (isNaN(parsedLat) || parsedLat < -90 || parsedLat > 90) {
        setValidationError('Latitude must be a valid number between -90 and 90.');
        return;
      }
      lat = parsedLat;
    }

    if (formData.location_lng.trim()) {
      const parsedLng = parseFloat(formData.location_lng);
      if (isNaN(parsedLng) || parsedLng < -180 || parsedLng > 180) {
        setValidationError('Longitude must be a valid number between -180 and 180.');
        return;
      }
      lng = parsedLng;
    }

    try {
      const payload: any = {
        name: formData.name.trim(),
        camera_type: formData.camera_type,
        location_lat: lat,
        location_lng: lng,
        location_description: formData.location_description.trim() || null,
      };

      if (formData.rtsp_url.trim() && (!isEditing || !formData.rtsp_url.includes('****'))) {
        payload.rtsp_url = formData.rtsp_url.trim();
      }

      await onSubmit(payload);
    } catch (err: any) {
      const errorMsg = err.response?.data?.error?.message || err.message || 'An error occurred while saving camera.';
      setValidationError(errorMsg);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-[28px] bg-white border border-[#C4C8C0]/60 p-6 shadow-2xl animate-in fade-in zoom-in-95 duration-150 text-[#1A1C19]">
        <div className="flex items-center justify-between pb-4 border-b border-[#C4C8C0]/40">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center">
              <Video className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#1A1C19] tracking-tight">
                {isEditing ? 'Edit Camera Configuration' : 'Register Surveillance Camera'}
              </h3>
              <p className="text-xs text-[#747970]">
                {isEditing ? `Modify details for ${camera?.name}` : 'Configure RTSP feed parameters'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={isLoading}
            className="text-[#747970] hover:text-[#1A1C19] p-2 rounded-full hover:bg-[#EEF1EC] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {validationError && (
          <div className="mt-4 p-3.5 bg-[#FFDAD6] border border-[#BA1A1A]/30 rounded-2xl flex items-start gap-2.5 text-xs text-[#410002]">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-[#BA1A1A]" />
            <span>{validationError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4 text-xs">
          <div>
            <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
              Camera Name <span className="text-[#BA1A1A]">*</span>
            </label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="e.g. Sector Alpha Post 1"
              disabled={isLoading}
              className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden"
            />
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
              RTSP Stream URL {!isEditing && <span className="text-[#BA1A1A]">*</span>}
            </label>
            <input
              type="text"
              value={formData.rtsp_url}
              onChange={(e) => setFormData({ ...formData, rtsp_url: e.target.value })}
              placeholder="rtsp://admin:pass@192.168.1.100:554/stream1"
              disabled={isLoading}
              className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden font-mono"
            />
            {isEditing && (
              <p className="mt-1 text-[10px] text-[#747970]">
                Leave blank to preserve existing credentials/stream URL.
              </p>
            )}
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
              Camera Hardware Type
            </label>
            <select
              value={formData.camera_type}
              onChange={(e) => setFormData({ ...formData, camera_type: e.target.value })}
              disabled={isLoading}
              className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] font-semibold focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden cursor-pointer"
            >
              <option value="FIXED">Fixed Perimeter CCTV</option>
              <option value="PTZ">Pan-Tilt-Zoom (PTZ) Active Dome</option>
              <option value="THERMAL">Long-Range Thermal Sensor</option>
              <option value="BODY_WORN">Officer Tactical Bodycam</option>
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
                Latitude (deg)
              </label>
              <input
                type="text"
                value={formData.location_lat}
                onChange={(e) => setFormData({ ...formData, location_lat: e.target.value })}
                placeholder="e.g. 31.621"
                disabled={isLoading}
                className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
                Longitude (deg)
              </label>
              <input
                type="text"
                value={formData.location_lng}
                onChange={(e) => setFormData({ ...formData, location_lng: e.target.value })}
                placeholder="e.g. 74.876"
                disabled={isLoading}
                className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden font-mono"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-[#44483E] uppercase tracking-wider mb-1.5">
              Perimeter Sector Description
            </label>
            <textarea
              value={formData.location_description}
              onChange={(e) => setFormData({ ...formData, location_description: e.target.value })}
              placeholder="e.g. Main Border Checkpost, North Fence corridor facing Sector Alpha-3"
              rows={2}
              disabled={isLoading}
              className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-[#1A1C19] placeholder-[#747970] focus:ring-2 focus:ring-[#5F7F24]/30 focus:outline-hidden resize-none"
            />
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-4 border-t border-[#C4C8C0]/40">
            <button
              type="button"
              onClick={onClose}
              disabled={isLoading}
              className="px-5 py-2 text-xs font-semibold text-[#44483E] border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] rounded-full transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isLoading}
              className="px-6 py-2 text-xs font-semibold text-white bg-[#5F7F24] hover:bg-[#4E6B1D] rounded-full shadow-xs transition-all cursor-pointer disabled:opacity-50"
            >
              {isLoading ? 'Saving...' : isEditing ? 'Save Configuration' : 'Register Camera'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
