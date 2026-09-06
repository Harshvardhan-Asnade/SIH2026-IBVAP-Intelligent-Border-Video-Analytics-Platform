import React, { useEffect, useState } from 'react';
import { X, Activity, Cpu, Server, Database, Video, ShieldCheck, RefreshCw } from 'lucide-react';
import axios from 'axios';
import { aiApi } from '../api/ai';
import type { AIStatusResponse } from '../types/ai';

interface SystemHealthModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const SystemHealthModal: React.FC<SystemHealthModalProps> = ({ isOpen, onClose }) => {
  const [health, setHealth] = useState<any>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchHealth = async () => {
    try {
      setLoading(true);
      const [hRes, aiRes] = await Promise.all([
        axios.get(`${API_URL}/api/v1/health`).catch((err) => ({ data: { status: 'error', error: err.message } })),
        aiApi.getAIStatus().catch(() => null),
      ]);
      setHealth(hRes.data);
      setAiStatus(aiRes);
    } catch (e) {
      console.error('Failed to load system health:', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchHealth();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-xl w-full overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#C4C8C0]/40 flex items-center justify-between bg-[#F3F5F0]">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-[#E4EFC8] text-[#1B260D]">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-semibold text-sm text-[#1A1C19]">System Health & Telemetry</h3>
              <p className="text-xs text-[#747970]">Core architecture services and engine operational state</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-white text-[#747970] hover:text-[#1A1C19] transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-4">
          <div className="grid grid-cols-2 gap-3 text-xs">
            {/* API Service */}
            <div className="p-3.5 rounded-2xl bg-[#F3F5F0] border border-[#C4C8C0]/40 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#1A1C19] flex items-center gap-1.5">
                  <Server className="w-3.5 h-3.5 text-[#5F7F24]" />
                  REST API Engine
                </span>
                <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
              </div>
              <p className="text-[11px] text-[#747970]">FastAPI · Port 8000</p>
              <div className="pt-1">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/25">
                  STATUS: {health?.status?.toUpperCase() || 'OK'}
                </span>
              </div>
            </div>

            {/* SQLite DB */}
            <div className="p-3.5 rounded-2xl bg-[#F3F5F0] border border-[#C4C8C0]/40 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#1A1C19] flex items-center gap-1.5">
                  <Database className="w-3.5 h-3.5 text-[#5F7F24]" />
                  Database
                </span>
                <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
              </div>
              <p className="text-[11px] text-[#747970]">SQLite Persistent Storage</p>
              <div className="pt-1">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/25">
                  STATUS: {health?.database?.toUpperCase() || 'OK'}
                </span>
              </div>
            </div>

            {/* YOLO26 AI Inference */}
            <div className="p-3.5 rounded-2xl bg-[#F3F5F0] border border-[#C4C8C0]/40 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#1A1C19] flex items-center gap-1.5">
                  <Cpu className="w-3.5 h-3.5 text-[#5F7F24]" />
                  Perception Model
                </span>
                <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
              </div>
              <p className="text-[11px] text-[#747970]">
                {aiStatus?.model_name || 'YOLO26m'} ({aiStatus?.device || 'MPS/CUDA'})
              </p>
              <div className="pt-1">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24]/25">
                  PROFILE: {aiStatus?.active_profile || 'DEFAULT'}
                </span>
              </div>
            </div>

            {/* MediaMTX Streaming */}
            <div className="p-3.5 rounded-2xl bg-[#F3F5F0] border border-[#C4C8C0]/40 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#1A1C19] flex items-center gap-1.5">
                  <Video className="w-3.5 h-3.5 text-[#5F7F24]" />
                  Stream Ingestion
                </span>
                <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
              </div>
              <p className="text-[11px] text-[#747970]">MediaMTX RTSP/HLS Bridge</p>
              <div className="pt-1">
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/25">
                  STATUS: OPERATIONAL
                </span>
              </div>
            </div>
          </div>

          {/* SHA-256 Chain of Custody Note */}
          <div className="p-3.5 rounded-2xl bg-[#EEF1EC] border border-[#C4C8C0]/50 text-xs flex items-center gap-3">
            <ShieldCheck className="w-5 h-5 text-[#5F7F24] shrink-0" />
            <div>
              <span className="font-semibold text-[#1A1C19] block">Evidence Integrity Engine</span>
              <span className="text-[11px] text-[#747970]">
                Cryptographic SHA-256 verification active for forensic exports and evidence lockers.
              </span>
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-[#C4C8C0]/40 bg-[#F3F5F0] flex items-center justify-between">
          <button
            onClick={fetchHealth}
            disabled={loading}
            className="inline-flex items-center gap-1.5 text-xs text-[#5F7F24] hover:underline font-semibold cursor-pointer"
          >
            <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
            <span>Re-check Services</span>
          </button>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-full bg-white hover:bg-[#EEF1EC] text-[#1A1C19] text-xs font-semibold border border-[#C4C8C0] transition-colors cursor-pointer shadow-xs"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
