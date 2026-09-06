import React from 'react';
import { X, Video, MapPin, Calendar, Clock, Shield, Activity } from 'lucide-react';
import type { Camera } from '../types/camera';

interface CameraDetailModalProps {
  camera: Camera | null;
  onClose: () => void;
}

export const CameraDetailModal: React.FC<CameraDetailModalProps> = ({ camera, onClose }) => {
  if (!camera) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-[28px] bg-white border border-[#C4C8C0]/60 p-6 shadow-2xl animate-in fade-in zoom-in-95 duration-150 text-[#1A1C19]">
        <div className="flex items-center justify-between pb-4 border-b border-[#C4C8C0]/40">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center">
              <Video className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-[#1A1C19] tracking-tight">{camera.name}</h3>
              <p className="text-xs text-[#747970] font-mono">{camera.id}</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-[#747970] hover:text-[#1A1C19] p-2 rounded-full hover:bg-[#EEF1EC] transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="mt-5 space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3 bg-[#EEF1EC]/60 p-4 rounded-2xl border border-[#C4C8C0]/40">
            <div>
              <span className="text-[11px] text-[#747970] font-semibold block uppercase tracking-wider">Current Status</span>
              <span className="font-bold text-[#1A1C19] flex items-center gap-1.5 mt-1">
                <Activity className="w-3.5 h-3.5 text-[#5F7F24]" />
                {camera.status}
              </span>
            </div>
            <div>
              <span className="text-[11px] text-[#747970] font-semibold block uppercase tracking-wider">Operational State</span>
              <span className={`font-bold text-xs px-2.5 py-0.5 rounded-full inline-block mt-1 ${camera.active ? 'bg-[#ABF5B4] text-[#0A3818] border border-[#286B3A]/30' : 'bg-[#EEF1EC] text-[#747970] border border-[#C4C8C0]/60'}`}>
                {camera.active ? 'ENABLED' : 'DISABLED'}
              </span>
            </div>
          </div>

          <div>
            <span className="text-[11px] text-[#747970] font-semibold block uppercase tracking-wider mb-1.5">RTSP Stream URL</span>
            <div className="p-3 bg-[#EEF1EC] text-[#1A1C19] rounded-xl font-mono text-xs break-all flex items-center justify-between border border-[#C4C8C0]/40">
              <span>{camera.rtsp_url}</span>
              <span title="Credentials Protected">
                <Shield className="w-4 h-4 text-[#5F7F24] shrink-0 ml-2" />
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="bg-[#EEF1EC]/60 p-3 rounded-xl border border-[#C4C8C0]/40">
              <span className="text-[10px] text-[#747970] font-bold uppercase tracking-wider block">Hardware Profile</span>
              <span className="font-mono text-[#1A1C19] font-semibold mt-0.5 block">{camera.camera_type}</span>
            </div>
            <div className="bg-[#EEF1EC]/60 p-3 rounded-xl border border-[#C4C8C0]/40">
              <span className="text-[10px] text-[#747970] font-bold uppercase tracking-wider block">Spatial Coordinates</span>
              <span className="font-mono text-[#1A1C19] font-semibold mt-0.5 flex items-center gap-1">
                <MapPin className="w-3 h-3 text-[#BA1A1A] shrink-0" />
                {camera.location_lat !== null && camera.location_lng !== null
                  ? `${camera.location_lat}, ${camera.location_lng}`
                  : 'Unset'}
              </span>
            </div>
          </div>

          {camera.location_description && (
            <div className="bg-[#EEF1EC]/60 p-3.5 rounded-xl border border-[#C4C8C0]/40">
              <span className="text-[10px] text-[#747970] font-bold uppercase tracking-wider block">Sector Description</span>
              <p className="text-[#44483E] mt-1 leading-relaxed">{camera.location_description}</p>
            </div>
          )}

          <div className="flex items-center justify-between pt-3 border-t border-[#C4C8C0]/40 text-[#747970] text-[11px] font-mono">
            <div className="flex items-center gap-1.5">
              <Calendar className="w-3.5 h-3.5 text-[#747970]" />
              <span>Created: {new Date(camera.created_at).toLocaleDateString()}</span>
            </div>
            <div className="flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-[#747970]" />
              <span>Updated: {new Date(camera.updated_at).toLocaleDateString()}</span>
            </div>
          </div>
        </div>

        <div className="mt-5 pt-4 border-t border-[#C4C8C0]/40 flex justify-end">
          <button
            onClick={onClose}
            className="px-5 py-2 text-xs font-semibold text-[#1A1C19] bg-white border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] rounded-full transition-colors cursor-pointer"
          >
            Close Dossier
          </button>
        </div>
      </div>
    </div>
  );
};
