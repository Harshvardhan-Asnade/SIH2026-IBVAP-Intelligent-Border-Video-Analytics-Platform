import React, { useState } from 'react';
import { User, Shield, Volume2, VolumeX, Radio, CheckCircle, ExternalLink, Activity, Award } from 'lucide-react';
import { playTacticalSiren } from '../utils/audioAlert';

interface OfficerProfilePageProps {
  currentOfficer: string;
  onOfficerChange: (name: string) => void;
  isConnected: boolean;
  soundEnabled: boolean;
  onToggleSound: () => void;
}

export const OfficerProfilePage: React.FC<OfficerProfilePageProps> = ({
  currentOfficer,
  onOfficerChange,
  isConnected,
  soundEnabled,
  onToggleSound,
}) => {
  const [dutyStatus, setDutyStatus] = useState<'ON_DUTY' | 'ON_PATROL' | 'STANDBY'>('ON_DUTY');
  const [assignedSector, setAssignedSector] = useState('Sector Central — Post 04');
  const [sirenPlaying, setSirenPlaying] = useState(false);

  const handleTestSiren = (severity: 'CRITICAL' | 'HIGH') => {
    setSirenPlaying(true);
    playTacticalSiren(severity);
    setTimeout(() => setSirenPlaying(false), 2000);
  };

  return (
    <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4 max-w-2xl mx-auto">
      {/* Officer Header Card */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-5 shadow-xs flex items-center gap-4">
        <div className="w-14 h-14 rounded-full bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center font-bold text-xl shadow-xs border border-[#5F7F24]/30 shrink-0">
          {currentOfficer.slice(0, 2).toUpperCase()}
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-base font-bold text-[#1A1C19] truncate">{currentOfficer}</h1>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60">
              FIELD COMMAND
            </span>
          </div>
          <p className="text-xs text-[#747970] mt-0.5">Border Security Force · Response Unit Alpha</p>
          <div className="flex items-center gap-2 mt-2">
            <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#ABF5B4] text-[#286B3A] border border-[#286B3A]/25">
              <span className="w-1.5 h-1.5 rounded-full bg-[#286B3A]" />
              Active Incident Responder
            </span>
          </div>
        </div>
      </div>

      {/* Duty Assignment & Identity Selector */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-5 shadow-xs space-y-4">
        <h2 className="text-xs font-bold uppercase tracking-wider text-[#747970] flex items-center gap-1.5">
          <Award className="w-4 h-4 text-[#5F7F24]" />
          <span>Operational Assignment</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <div>
            <label className="block text-xs font-medium text-[#44483E] mb-1.5">
              Switch Officer Profile
            </label>
            <select
              value={currentOfficer}
              onChange={(e) => onOfficerChange(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-xs font-semibold text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none"
            >
              <option value="Captain Vikram">Captain Vikram</option>
              <option value="Major Sharma">Major Sharma</option>
              <option value="Havildar Rajesh">Havildar Rajesh</option>
              <option value="Duty Commander">Duty Commander</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#44483E] mb-1.5">
              Assigned Post & Sector
            </label>
            <input
              type="text"
              value={assignedSector}
              onChange={(e) => setAssignedSector(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0] text-xs font-medium text-[#1A1C19] focus:border-[#5F7F24] focus:outline-none"
            />
          </div>
        </div>

        {/* Duty Status Selector */}
        <div>
          <label className="block text-xs font-medium text-[#44483E] mb-1.5">
            Officer Duty Status
          </label>
          <div className="grid grid-cols-3 gap-2 text-xs font-medium">
            <button
              onClick={() => setDutyStatus('ON_DUTY')}
              className={`py-2 px-3 rounded-xl border text-center transition-all cursor-pointer ${
                dutyStatus === 'ON_DUTY'
                  ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24] font-semibold shadow-xs'
                  : 'bg-[#F3F5F0] text-[#44483E] border-[#C4C8C0]/50 hover:bg-[#EEF1EC]'
              }`}
            >
              On Duty
            </button>
            <button
              onClick={() => setDutyStatus('ON_PATROL')}
              className={`py-2 px-3 rounded-xl border text-center transition-all cursor-pointer ${
                dutyStatus === 'ON_PATROL'
                  ? 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F] font-semibold shadow-xs'
                  : 'bg-[#F3F5F0] text-[#44483E] border-[#C4C8C0]/50 hover:bg-[#EEF1EC]'
              }`}
            >
              On Patrol
            </button>
            <button
              onClick={() => setDutyStatus('STANDBY')}
              className={`py-2 px-3 rounded-xl border text-center transition-all cursor-pointer ${
                dutyStatus === 'STANDBY'
                  ? 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700] font-semibold shadow-xs'
                  : 'bg-[#F3F5F0] text-[#44483E] border-[#C4C8C0]/50 hover:bg-[#EEF1EC]'
              }`}
            >
              Standby
            </button>
          </div>
        </div>
      </div>

      {/* Audio Siren Alert Settings */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-5 shadow-xs space-y-4">
        <h2 className="text-xs font-bold uppercase tracking-wider text-[#747970] flex items-center gap-1.5">
          <Volume2 className="w-4 h-4 text-[#5F7F24]" />
          <span>Tactical Alert Siren</span>
        </h2>

        <div className="flex items-center justify-between p-3 rounded-xl bg-[#F3F5F0] border border-[#C4C8C0]/40">
          <div>
            <span className="text-xs font-semibold text-[#1A1C19] block">
              Audio Alert Notifications
            </span>
            <span className="text-[11px] text-[#747970]">
              Play alert chimes and sirens for Critical and High priority incidents
            </span>
          </div>
          <button
            onClick={onToggleSound}
            className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all cursor-pointer border ${
              soundEnabled
                ? 'bg-[#5F7F24] text-white border-[#5F7F24] shadow-xs'
                : 'bg-white text-[#747970] border-[#C4C8C0]'
            }`}
          >
            {soundEnabled ? 'Enabled' : 'Muted'}
          </button>
        </div>

        {/* Siren Test Buttons */}
        <div className="flex items-center gap-2 pt-1">
          <button
            onClick={() => handleTestSiren('CRITICAL')}
            disabled={sirenPlaying}
            className="flex-1 py-2 px-3 rounded-full bg-[#FFDAD6] hover:bg-[#ffc9c2] text-[#BA1A1A] border border-[#BA1A1A]/30 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
          >
            Test Critical Siren
          </button>
          <button
            onClick={() => handleTestSiren('HIGH')}
            disabled={sirenPlaying}
            className="flex-1 py-2 px-3 rounded-full bg-[#FFDDAF] hover:bg-[#ffd199] text-[#8A5700] border border-[#8A5700]/30 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
          >
            Test High Siren
          </button>
        </div>
      </div>

      {/* Connectivity & Command Link */}
      <div className="bg-white border border-[#C4C8C0]/50 rounded-2xl p-5 shadow-xs space-y-3.5">
        <h2 className="text-xs font-bold uppercase tracking-wider text-[#747970] flex items-center gap-1.5">
          <Radio className="w-4 h-4 text-[#5F7F24]" />
          <span>System Connectivity</span>
        </h2>

        <div className="divide-y divide-[#EEF1EC] text-xs">
          <div className="py-2.5 flex items-center justify-between">
            <span className="text-[#44483E]">WebSocket Synchronization</span>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                isConnected
                  ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
                  : 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/30'
              }`}
            >
              {isConnected ? 'LIVE (ws://localhost:8000)' : 'DISCONNECTED'}
            </span>
          </div>

          <div className="py-2.5 flex items-center justify-between">
            <span className="text-[#44483E]">Backend Intelligence Server</span>
            <span className="font-mono text-[#1A1C19]">http://localhost:8000</span>
          </div>

          <div className="py-2.5 flex items-center justify-between">
            <span className="text-[#44483E]">IBVAP Command Center Matrix</span>
            <a
              href="http://localhost:5173"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[#5F7F24] hover:underline font-semibold"
            >
              <span>Launch Desktop UI (:5173)</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
