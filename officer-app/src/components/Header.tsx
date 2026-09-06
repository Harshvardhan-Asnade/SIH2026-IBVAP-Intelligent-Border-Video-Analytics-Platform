import React from 'react';
import { Shield, Radio, Volume2, VolumeX, User, ExternalLink, Inbox, History, UserCheck } from 'lucide-react';

export type SentinelTab = 'feed' | 'detail' | 'history' | 'profile';

interface HeaderProps {
  currentOfficer: string;
  onOfficerChange: (name: string) => void;
  isConnected: boolean;
  soundEnabled: boolean;
  onToggleSound: () => void;
  currentTab: SentinelTab;
  onTabChange: (tab: 'feed' | 'history' | 'profile') => void;
  activeCount: number;
}

export const Header: React.FC<HeaderProps> = ({
  currentOfficer,
  onOfficerChange,
  isConnected,
  soundEnabled,
  onToggleSound,
  currentTab,
  onTabChange,
  activeCount,
}) => {
  return (
    <header className="sticky top-0 z-30 bg-white border-b border-[#C4C8C0]/60 px-4 py-2.5 text-[#1A1C19] flex flex-wrap items-center justify-between gap-3 shadow-xs">
      {/* Brand & Tabs */}
      <div className="flex items-center gap-4 sm:gap-6">
        <div className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center shadow-xs">
            <Shield className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-sm tracking-tight text-[#1A1C19]">Sentinel</span>
              <span className="text-[10px] font-medium px-1.5 py-0.2 rounded-md bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60">
                OFFICER
              </span>
            </div>
            <span className="text-[11px] text-[#747970] block">Border Incident Response</span>
          </div>
        </div>

        {/* Primary Navigation Tabs — Material 3 Style */}
        <nav className="flex items-center gap-1 bg-[#EEF1EC] p-1 rounded-full border border-[#C4C8C0]/40">
          <button
            onClick={() => onTabChange('feed')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
              currentTab === 'feed' || currentTab === 'detail'
                ? 'bg-[#E4EFC8] text-[#1B260D] font-semibold shadow-xs'
                : 'text-[#44483E] hover:text-[#1A1C19] hover:bg-white/60'
            }`}
          >
            <Inbox className="w-3.5 h-3.5" />
            <span>Incidents</span>
            {activeCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-[#BA1A1A] text-white text-[10px] font-bold leading-none">
                {activeCount}
              </span>
            )}
          </button>

          <button
            onClick={() => onTabChange('history')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
              currentTab === 'history'
                ? 'bg-[#E4EFC8] text-[#1B260D] font-semibold shadow-xs'
                : 'text-[#44483E] hover:text-[#1A1C19] hover:bg-white/60'
            }`}
          >
            <History className="w-3.5 h-3.5" />
            <span>History</span>
          </button>

          <button
            onClick={() => onTabChange('profile')}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
              currentTab === 'profile'
                ? 'bg-[#E4EFC8] text-[#1B260D] font-semibold shadow-xs'
                : 'text-[#44483E] hover:text-[#1A1C19] hover:bg-white/60'
            }`}
          >
            <User className="w-3.5 h-3.5" />
            <span>Profile</span>
          </button>
        </nav>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2">
        {/* Switch to Command Center */}
        <a
          href="http://localhost:5173"
          target="_blank"
          rel="noreferrer"
          className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1B260D] border border-[#C4C8C0]/50 text-xs font-medium transition-colors"
          title="Open IBVAP Command Center"
        >
          <span>Command Center</span>
          <ExternalLink className="w-3 h-3 text-[#5F7F24]" />
        </a>

        {/* Officer Identity Selector */}
        <div className="flex items-center gap-1.5 bg-[#EEF1EC] px-2.5 py-1.5 rounded-full border border-[#C4C8C0]/60">
          <UserCheck className="w-3.5 h-3.5 text-[#5F7F24]" />
          <select
            value={currentOfficer}
            onChange={(e) => onOfficerChange(e.target.value)}
            className="bg-transparent text-xs font-medium text-[#1A1C19] outline-none cursor-pointer pr-1"
          >
            <option value="Captain Vikram">Capt. Vikram</option>
            <option value="Major Sharma">Maj. Sharma</option>
            <option value="Havildar Rajesh">Hav. Rajesh</option>
            <option value="Duty Commander">Duty Cmdr</option>
          </select>
        </div>

        {/* Audio Siren Toggle */}
        <button
          onClick={onToggleSound}
          title={soundEnabled ? 'Mute alert audio' : 'Unmute alert audio'}
          className={`p-1.5 rounded-full border transition-all cursor-pointer ${
            soundEnabled
              ? 'bg-[#E4EFC8] text-[#1B260D] border-[#5F7F24]/40 hover:bg-[#d8e7b7]'
              : 'bg-[#EEF1EC] text-[#747970] border-[#C4C8C0]/60 hover:text-[#1A1C19]'
          }`}
        >
          {soundEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
        </button>

        {/* Live Network Sync Status */}
        <div
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border ${
            isConnected
              ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/25'
              : 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/25'
          }`}
          title={isConnected ? 'Live WebSocket Connected' : 'Disconnected, Reconnecting...'}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              isConnected ? 'bg-[#286B3A]' : 'bg-[#BA1A1A]'
            }`}
          />
          <Radio className="w-3 h-3" />
          <span className="hidden sm:inline">{isConnected ? 'LIVE' : 'OFFLINE'}</span>
        </div>
      </div>
    </header>
  );
};
