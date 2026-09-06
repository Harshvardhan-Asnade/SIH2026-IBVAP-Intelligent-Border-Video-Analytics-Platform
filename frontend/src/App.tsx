import { useEffect, useState } from 'react';
import axios from 'axios';
import {
  ShieldAlert,
  Home,
  Video,
  Crosshair,
  Bell,
  Car,
  Users,
  FolderLock,
  ExternalLink,
  Radio,
  Clock,
  ChevronRight,
  ShieldCheck,
  BarChart3,
  Activity,
} from 'lucide-react';
import { CommandCenterPage } from './pages/CommandCenterPage';
import { CamerasPage } from './pages/CamerasPage';
import { VideoAnalysisPage } from './pages/VideoAnalysisPage';
import { EventsPage } from './pages/EventsPage';
import { ANPRPage } from './pages/ANPRPage';
import { IdentitiesPage } from './pages/IdentitiesPage';
import { CasesPage } from './pages/CasesPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { SystemHealthModal } from './components/SystemHealthModal';
import { eventsApi } from './api/events';

interface HealthStatus {
  status: string;
  database: string;
  version: string;
}

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

type TabId =
  | 'dashboard'
  | 'cameras'
  | 'investigation'
  | 'events'
  | 'anpr'
  | 'identities'
  | 'cases'
  | 'analytics';

function App() {
  const [currentTab, setCurrentTab] = useState<TabId>('dashboard');
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [unresolvedAlerts, setUnresolvedAlerts] = useState<number>(0);
  const [currentTime, setCurrentTime] = useState<string>('');
  const [isHealthModalOpen, setIsHealthModalOpen] = useState(false);

  const fetchHealth = async () => {
    try {
      const response = await axios.get(`${API_URL}/api/v1/health`);
      setHealth(response.data);
      setError(null);
    } catch (err: any) {
      setError(err.message || 'Failed to connect to backend');
      setHealth(null);
    } finally {
      setLoading(false);
    }
  };

  const fetchAlertsSummary = async () => {
    try {
      const summary = await eventsApi.getSummary();
      setUnresolvedAlerts(summary.unresolved_alerts);
    } catch (e) {
      // Non-blocking
    }
  };

  useEffect(() => {
    fetchHealth();
    fetchAlertsSummary();
    const updateTime = () => {
      const now = new Date();
      setCurrentTime(
        now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) +
        ' · ' +
        now.toLocaleDateString([], { month: 'short', day: 'numeric' })
      );
    };
    updateTime();
    const timer = setInterval(updateTime, 1000);
    const interval = setInterval(() => {
      fetchHealth();
      fetchAlertsSummary();
    }, 10000);
    return () => {
      clearInterval(timer);
      clearInterval(interval);
    };
  }, []);

  const navItems = [
    { id: 'dashboard' as const, label: 'Command Center', icon: Home, desc: 'Live surveillance & alerts' },
    { id: 'cameras' as const, label: 'Camera Feeds', icon: Video, desc: 'Matrix & zone boundary editor' },
    { id: 'events' as const, label: 'Events & Alerts', icon: Bell, desc: 'Real-time alert triage', badge: unresolvedAlerts },
    { id: 'investigation' as const, label: 'Video Investigation', icon: Crosshair, desc: 'Forensic upload & playback' },
    { id: 'anpr' as const, label: 'ANPR / Vehicles', icon: Car, desc: 'License plate radar' },
    { id: 'identities' as const, label: 'Identities & Faces', icon: Users, desc: 'Watchlist recognition' },
    { id: 'cases' as const, label: 'Cases & Evidence', icon: FolderLock, desc: 'Cryptographic case dossiers' },
    { id: 'analytics' as const, label: 'Analytics', icon: BarChart3, desc: 'Threat & detection breakdown' },
  ];

  return (
    <div className="flex h-screen bg-[#F8F9F6] font-sans text-[#1A1C19] overflow-hidden select-none">
      {/* Material 3 Sidebar Navigation Rail / Drawer */}
      <aside className="w-72 bg-[#EEF1EC] text-[#1A1C19] flex flex-col shrink-0 border-r border-[#C4C8C0]/50 relative z-20 shadow-xs">
        {/* Brand Header */}
        <div className="p-4 flex items-center justify-between border-b border-[#C4C8C0]/40">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center shadow-xs border border-[#5F7F24]/30">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <h1 className="text-sm font-bold tracking-tight text-[#1A1C19]">IBVAP</h1>
                <span className="text-[10px] px-1.5 py-0.2 rounded-md font-semibold bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24]/20">
                  COMMAND
                </span>
              </div>
              <p className="text-[11px] text-[#747970]">Border Surveillance Platform</p>
            </div>
          </div>
        </div>

        {/* Navigation Links — Material 3 Pill Selection */}
        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          <div className="px-3 py-1.5 text-[11px] font-bold uppercase tracking-wider text-[#747970]">
            Surveillance Intelligence
          </div>

          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = currentTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setCurrentTab(item.id)}
                className={`w-full group flex items-center justify-between px-3.5 py-2.5 rounded-full text-xs font-medium transition-all cursor-pointer ${
                  isActive
                    ? 'bg-[#E4EFC8] text-[#1B260D] font-semibold shadow-xs'
                    : 'text-[#44483E] hover:text-[#1A1C19] hover:bg-[#E7EAE5]'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div
                    className={`p-1.5 rounded-lg transition-colors ${
                      isActive ? 'bg-[#5F7F24] text-white' : 'bg-transparent text-[#747970] group-hover:text-[#1A1C19]'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="text-left truncate">
                    <span className="block font-medium text-xs leading-none">{item.label}</span>
                    <span className="text-[10px] text-[#747970] font-normal leading-tight block mt-0.5 truncate">
                      {item.desc}
                    </span>
                  </div>
                </div>

                {item.badge !== undefined && item.badge > 0 ? (
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      isActive ? 'bg-[#5F7F24] text-white' : 'bg-[#BA1A1A] text-white'
                    }`}
                  >
                    {item.badge}
                  </span>
                ) : (
                  <ChevronRight
                    className={`w-3.5 h-3.5 transition-transform shrink-0 ${
                      isActive ? 'text-[#5F7F24] opacity-100' : 'text-[#C4C8C0] opacity-0 group-hover:opacity-100'
                    }`}
                  />
                )}
              </button>
            );
          })}

          {/* System Health Drawer Item */}
          <button
            onClick={() => setIsHealthModalOpen(true)}
            className="w-full group flex items-center justify-between px-3.5 py-2.5 rounded-full text-xs font-medium text-[#44483E] hover:text-[#1A1C19] hover:bg-[#E7EAE5] transition-all cursor-pointer"
          >
            <div className="flex items-center gap-3">
              <div className="p-1.5 rounded-lg text-[#747970] group-hover:text-[#1A1C19]">
                <Activity className="w-4 h-4" />
              </div>
              <div className="text-left">
                <span className="block font-medium text-xs leading-none">System Health</span>
                <span className="text-[10px] text-[#747970] font-normal leading-tight block mt-0.5">
                  Engines & telemetry
                </span>
              </div>
            </div>
            <span className="w-2 h-2 rounded-full bg-[#286B3A]" />
          </button>
        </nav>

        {/* Sentinel Fast Response Switcher */}
        <div className="p-3 border-t border-[#C4C8C0]/40 space-y-2">
          <a
            href="http://localhost:5174"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-between p-3 rounded-2xl bg-white hover:bg-[#F3F5F0] border border-[#C4C8C0]/60 transition-all group cursor-pointer shadow-xs"
          >
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-[#CCE5FF] text-[#386A8F] group-hover:bg-[#E4EFC8] group-hover:text-[#1B260D] transition-colors">
                <Radio className="w-4 h-4" />
              </div>
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="text-xs font-semibold text-[#1A1C19] group-hover:text-[#5F7F24] transition-colors">
                    IBVAP Sentinel
                  </span>
                  <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-[#CCE5FF] text-[#386A8F]">
                    :5174
                  </span>
                </div>
                <span className="text-[10px] text-[#747970]">Field Response Layer</span>
              </div>
            </div>
            <div className="w-7 h-7 rounded-full bg-[#EEF1EC] group-hover:bg-[#5F7F24] group-hover:text-white flex items-center justify-center transition-all text-[#747970]">
              <ExternalLink className="w-3.5 h-3.5" />
            </div>
          </a>

          {/* Model Engine Badge */}
          <div className="px-3 py-2 rounded-xl bg-white/60 border border-[#C4C8C0]/40 flex items-center justify-between text-[11px] text-[#747970]">
            <span className="flex items-center gap-1.5 text-[#1A1C19] font-medium">
              <ShieldCheck className="w-3.5 h-3.5 text-[#5F7F24]" />
              YOLO26 + ByteTrack
            </span>
            <span className="font-mono text-[10px] text-[#747970] bg-[#EEF1EC] px-1.5 py-0.5 rounded">
              v1.0.0
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Material 3 Header Bar */}
        <header className="bg-white/95 backdrop-blur-md border-b border-[#C4C8C0]/50 px-6 py-3.5 flex items-center justify-between shrink-0 relative z-10 shadow-xs">
          <div className="flex items-center gap-3">
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-base font-bold text-[#1A1C19] tracking-tight">
                  {currentTab === 'dashboard'
                    ? 'Command & Situation Overview'
                    : currentTab === 'cameras'
                    ? 'Surveillance Matrix & Zone Boundary Editor'
                    : currentTab === 'investigation'
                    ? 'Forensic Video Investigation'
                    : currentTab === 'anpr'
                    ? 'Vehicle Intelligence & ANPR Radar'
                    : currentTab === 'identities'
                    ? 'Personnel Recognition & Watchlist'
                    : currentTab === 'cases'
                    ? 'Case Dossiers & Evidence Locker'
                    : currentTab === 'analytics'
                    ? 'Operational Telemetry & Threat Trends'
                    : 'Real-Time Alert Feed & Triage'}
                </h2>
                <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60">
                  Sector Alpha
                </span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Live Time Badge */}
            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#EEF1EC] text-xs text-[#44483E] border border-[#C4C8C0]/40 font-medium">
              <Clock className="w-3.5 h-3.5 text-[#5F7F24]" />
              <span>{currentTime || 'Synchronizing...'}</span>
            </div>

            {/* Backend Health Chip */}
            <button
              onClick={() => setIsHealthModalOpen(true)}
              className={`flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold border transition-all cursor-pointer shadow-xs ${
                loading
                  ? 'bg-[#F3F5F0] text-[#747970] border-[#C4C8C0]'
                  : error
                  ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/40'
                  : health?.status === 'ok'
                  ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/30'
                  : 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/40'
              }`}
              title="Click to view detailed system health"
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  loading
                    ? 'bg-[#747970]'
                    : error
                    ? 'bg-[#BA1A1A] animate-ping'
                    : health?.status === 'ok'
                    ? 'bg-[#286B3A]'
                    : 'bg-[#8A5700]'
                }`}
              />
              <span>
                {loading
                  ? 'CONNECTING'
                  : error
                  ? 'API OFFLINE'
                  : `SYSTEMS NOMINAL`}
              </span>
            </button>

            {/* User Avatar Chip */}
            <div className="hidden lg:flex items-center gap-2 pl-2 border-l border-[#C4C8C0]/60">
              <div className="w-8 h-8 rounded-full bg-[#E4EFC8] text-[#1B260D] flex items-center justify-center font-bold text-xs border border-[#5F7F24]/30">
                DC
              </div>
              <div className="text-left text-xs">
                <span className="font-semibold text-[#1A1C19] block leading-tight">Duty Commander</span>
                <span className="text-[10px] text-[#747970] leading-none block">Command Center Alpha</span>
              </div>
            </div>
          </div>
        </header>

        {/* Primary Page Canvas */}
        <main className="flex-1 overflow-y-auto p-6 lg:p-8 bg-[#F8F9F6] scroll-smooth">
          {currentTab === 'dashboard' ? (
            <CommandCenterPage onNavigateTab={setCurrentTab} />
          ) : currentTab === 'cameras' ? (
            <CamerasPage />
          ) : currentTab === 'investigation' ? (
            <VideoAnalysisPage />
          ) : currentTab === 'anpr' ? (
            <ANPRPage />
          ) : currentTab === 'identities' ? (
            <IdentitiesPage />
          ) : currentTab === 'cases' ? (
            <CasesPage onNavigateTab={setCurrentTab} />
          ) : currentTab === 'analytics' ? (
            <AnalyticsPage />
          ) : (
            <EventsPage onNavigateTab={setCurrentTab} />
          )}
        </main>
      </div>

      {/* System Health & Architecture Modal */}
      <SystemHealthModal
        isOpen={isHealthModalOpen}
        onClose={() => setIsHealthModalOpen(false)}
      />
    </div>
  );
}

export default App;
