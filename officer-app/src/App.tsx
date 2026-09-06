import React, { useState, useEffect, useCallback } from 'react';
import { Bell } from 'lucide-react';
import type { OfficerIncident, IncidentStats } from './types/officer';
import {
  fetchIncidents,
  fetchIncidentStats,
  acknowledgeIncident,
  respondIncident,
  assignIncident,
  escalateIncident,
  resolveIncident,
} from './api/officer';
import { useOfficerWebSocket } from './hooks/useOfficerWebSocket';
import { playTacticalSiren } from './utils/audioAlert';
import { Header } from './components/Header';
import type { SentinelTab } from './components/Header';
import { ActiveIncidentsPage } from './pages/ActiveIncidentsPage';
import { IncidentDetailPage } from './pages/IncidentDetailPage';
import { IncidentHistoryPage } from './pages/IncidentHistoryPage';
import { OfficerProfilePage } from './pages/OfficerProfilePage';
import { ActionModal } from './components/ActionModal';
import type { ActionModalType } from './components/ActionModal';

export const App: React.FC = () => {
  // Field Officer Profile State
  const [currentOfficer, setCurrentOfficer] = useState<string>('Captain Vikram');
  const [soundEnabled, setSoundEnabled] = useState<boolean>(true);

  // Data State
  const [incidents, setIncidents] = useState<OfficerIncident[]>([]);
  const [stats, setStats] = useState<IncidentStats | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  // Navigation State
  const [currentTab, setCurrentTab] = useState<SentinelTab>('feed');
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [previousTab, setPreviousTab] = useState<SentinelTab>('feed');

  // Modal State
  const [modalType, setModalType] = useState<ActionModalType>(null);
  const [modalIncident, setModalIncident] = useState<OfficerIncident | null>(null);

  // Notification Banner
  const [toastMessage, setToastMessage] = useState<{ text: string; type: 'info' | 'success' | 'alert' } | null>(null);

  const showToast = (text: string, type: 'info' | 'success' | 'alert' = 'info') => {
    setToastMessage({ text, type });
    setTimeout(() => {
      setToastMessage((prev) => (prev?.text === text ? null : prev));
    }, 4000);
  };

  // Fetch initial incidents and stats
  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      const [incidentsRes, statsRes] = await Promise.all([
        fetchIncidents({ page: 1, page_size: 50 }),
        fetchIncidentStats(),
      ]);
      setIncidents(incidentsRes.items);
      setStats(statsRes);
    } catch (err) {
      console.error('Failed to load incident data:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // WebSocket event listeners
  const handleWsNewIncident = useCallback((newInc: OfficerIncident) => {
    setIncidents((prev) => {
      // Prevent duplicates
      if (prev.some((item) => item.id === newInc.id)) {
        return prev.map((item) => (item.id === newInc.id ? newInc : item));
      }
      return [newInc, ...prev];
    });

    // Refresh stats
    fetchIncidentStats().then(setStats).catch(console.error);

    // Play tactical siren if high or critical
    if (soundEnabled && (newInc.severity === 'CRITICAL' || newInc.severity === 'HIGH')) {
      playTacticalSiren(newInc.severity);
    }

    showToast(`New ${newInc.severity} Incident: ${newInc.event_type.replace(/_/g, ' ')}`, 'alert');
  }, [soundEnabled]);

  const handleWsIncidentUpdated = useCallback((updatedInc: OfficerIncident) => {
    setIncidents((prev) =>
      prev.map((item) => (item.id === updatedInc.id ? updatedInc : item))
    );
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Incident #${updatedInc.id} updated: ${updatedInc.status}`, 'info');
  }, []);

  const { isConnected } = useOfficerWebSocket({
    soundEnabled,
    onNewIncident: handleWsNewIncident,
    onIncidentUpdated: handleWsIncidentUpdated,
  });

  // Navigation handlers
  const handleSelectIncident = (incident: OfficerIncident) => {
    setSelectedIncidentId(incident.id);
    setPreviousTab(currentTab);
    setCurrentTab('detail');
  };

  const handleBackFromDetail = () => {
    setSelectedIncidentId(null);
    setCurrentTab(previousTab);
  };

  // Quick Action triggers
  const handleQuickAcknowledge = async (incident: OfficerIncident) => {
    try {
      const updated = await acknowledgeIncident(incident.id, currentOfficer, 'Immediate field acknowledgment');
      setIncidents((prev) => prev.map((item) => (item.id === incident.id ? updated : item)));
      fetchIncidentStats().then(setStats).catch(console.error);
      showToast(`Acknowledged incident #${incident.id}`, 'success');
    } catch (err: any) {
      alert(`Action failed: ${err.message || 'Unknown error'}`);
    }
  };

  const handleQuickRespond = async (incident: OfficerIncident) => {
    try {
      const updated = await respondIncident(incident.id, currentOfficer, 'Alpha-QuickResponse', 'Direct field deployment');
      setIncidents((prev) => prev.map((item) => (item.id === incident.id ? updated : item)));
      fetchIncidentStats().then(setStats).catch(console.error);
      showToast(`Responding to incident #${incident.id}`, 'success');
    } catch (err: any) {
      alert(`Action failed: ${err.message || 'Unknown error'}`);
    }
  };

  const handleOpenActionModal = (type: ActionModalType, incident: OfficerIncident) => {
    setModalType(type);
    setModalIncident(incident);
  };

  const handleCloseModal = () => {
    setModalType(null);
    setModalIncident(null);
  };

  // Modal Submission Handlers
  const handleSubmitAcknowledge = async (incidentId: string, notes?: string) => {
    const updated = await acknowledgeIncident(incidentId, currentOfficer, notes);
    setIncidents((prev) => prev.map((item) => (item.id === incidentId ? updated : item)));
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Incident #${incidentId} acknowledged`, 'success');
  };

  const handleSubmitRespond = async (incidentId: string, unitId?: string, notes?: string) => {
    const updated = await respondIncident(incidentId, currentOfficer, unitId, notes);
    setIncidents((prev) => prev.map((item) => (item.id === incidentId ? updated : item)));
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Unit deployed for #${incidentId}`, 'success');
  };

  const handleSubmitAssign = async (incidentId: string, assignedTo: string, notes?: string) => {
    const updated = await assignIncident(incidentId, currentOfficer, assignedTo, notes);
    setIncidents((prev) => prev.map((item) => (item.id === incidentId ? updated : item)));
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Incident #${incidentId} assigned to ${assignedTo}`, 'success');
  };

  const handleSubmitEscalate = async (incidentId: string, escalatedTo: string, reason: string) => {
    const updated = await escalateIncident(incidentId, currentOfficer, escalatedTo, reason);
    setIncidents((prev) => prev.map((item) => (item.id === incidentId ? updated : item)));
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Incident #${incidentId} escalated to ${escalatedTo}`, 'alert');
  };

  const handleSubmitResolve = async (incidentId: string, summary: string) => {
    const updated = await resolveIncident(incidentId, currentOfficer, summary);
    setIncidents((prev) => prev.map((item) => (item.id === incidentId ? updated : item)));
    fetchIncidentStats().then(setStats).catch(console.error);
    showToast(`Incident #${incidentId} resolved and logged`, 'success');
  };

  // Active counts for badges
  const activeCount = incidents.filter((i) => i.status !== 'RESOLVED').length;

  return (
    <div className="min-h-screen bg-[#F8F9F6] text-[#1A1C19] flex flex-col font-sans selection:bg-[#E4EFC8] selection:text-[#1B260D]">
      {/* Header with Navigation */}
      <Header
        currentOfficer={currentOfficer}
        onOfficerChange={setCurrentOfficer}
        isConnected={isConnected}
        soundEnabled={soundEnabled}
        onToggleSound={() => setSoundEnabled((prev) => !prev)}
        currentTab={currentTab}
        onTabChange={(tab) => {
          setCurrentTab(tab);
          setSelectedIncidentId(null);
        }}
        activeCount={activeCount}
      />

      {/* Toast Notification Banner */}
      {toastMessage && (
        <div
          className={`fixed top-14 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-full shadow-lg text-xs font-semibold flex items-center gap-2 border transition-all ${
            toastMessage.type === 'alert'
              ? 'bg-[#FFDAD6] text-[#BA1A1A] border-[#BA1A1A]/40'
              : toastMessage.type === 'success'
              ? 'bg-[#ABF5B4] text-[#286B3A] border-[#286B3A]/40'
              : 'bg-[#CCE5FF] text-[#386A8F] border-[#386A8F]/40'
          }`}
        >
          <Bell className="w-3.5 h-3.5" />
          <span>{toastMessage.text}</span>
        </div>
      )}

      {/* Main Body View */}
      <main className="flex-1 flex flex-col max-w-4xl w-full mx-auto">
        {currentTab === 'feed' && (
          <ActiveIncidentsPage
            incidents={incidents}
            stats={stats}
            loading={loading}
            onRefresh={loadData}
            onSelectIncident={handleSelectIncident}
            onQuickAcknowledge={handleQuickAcknowledge}
            onQuickRespond={handleQuickRespond}
          />
        )}

        {currentTab === 'detail' && selectedIncidentId && (
          <IncidentDetailPage
            incidentId={selectedIncidentId}
            currentOfficer={currentOfficer}
            onBack={handleBackFromDetail}
            onOpenActionModal={handleOpenActionModal}
          />
        )}

        {currentTab === 'history' && (
          <IncidentHistoryPage onSelectIncident={handleSelectIncident} />
        )}

        {currentTab === 'profile' && (
          <OfficerProfilePage
            currentOfficer={currentOfficer}
            onOfficerChange={setCurrentOfficer}
            isConnected={isConnected}
            soundEnabled={soundEnabled}
            onToggleSound={() => setSoundEnabled((prev) => !prev)}
          />
        )}
      </main>

      {/* Action Workflow Modal */}
      <ActionModal
        type={modalType}
        incident={modalIncident}
        currentOfficer={currentOfficer}
        onClose={handleCloseModal}
        onSubmitAcknowledge={handleSubmitAcknowledge}
        onSubmitRespond={handleSubmitRespond}
        onSubmitAssign={handleSubmitAssign}
        onSubmitEscalate={handleSubmitEscalate}
        onSubmitResolve={handleSubmitResolve}
      />
    </div>
  );
};

export default App;
