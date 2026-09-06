import React, { useState, useEffect, useCallback } from 'react';
import {
  Briefcase,
  FolderLock,
  Plus,
  Search,
  RefreshCw,
  Eye,
  CheckCircle,
  ShieldAlert,
  FileText,
  Printer,
  Download,
  Copy,
  Check,
  Lock,
  FileCheck,
  FileX,
  Upload,
  Clock,
  User,
  X,
  ArrowUpRight,
} from 'lucide-react';
import { casesApi } from '../api/cases';
import type {
  InvestigationCase,
  IntegrityVerificationResult,
} from '../api/cases';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

interface CasesPageProps {
  onNavigateTab?: (tab: 'dashboard' | 'cameras' | 'investigation' | 'events' | 'anpr' | 'identities' | 'cases') => void;
}

export const CasesPage: React.FC<CasesPageProps> = () => {
  // Cases state
  const [cases, setCases] = useState<InvestigationCase[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [_totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(false);

  // Filters
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [priorityFilter, setPriorityFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Selected Case Detail
  const [selectedCase, setSelectedCase] = useState<InvestigationCase | null>(null);
  const [_detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'overview' | 'events' | 'evidence'>('overview');

  // Notes editing
  const [notesDraft, setNotesDraft] = useState('');
  const [savingNotes, setSavingNotes] = useState(false);

  // Create Case Modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createTitle, setCreateTitle] = useState('');
  const [createDescription, setCreateDescription] = useState('');
  const [createPriority, setCreatePriority] = useState('HIGH');
  const [createInvestigator, setCreateInvestigator] = useState('Command Duty Officer');
  const [creatingCase, setCreatingCase] = useState(false);

  // Evidence Upload Form
  const [showUploadEvidence, setShowUploadEvidence] = useState(false);
  const [evidenceType, setEvidenceType] = useState('SNAPSHOT');
  const [evidenceTitle, setEvidenceTitle] = useState('');
  const [evidenceDescription, setEvidenceDescription] = useState('');
  const [evidenceFile, setEvidenceFile] = useState<File | null>(null);
  const [uploadingEvidence, setUploadingEvidence] = useState(false);

  // Verification results map: evidence_id -> result
  const [verificationMap, setVerificationMap] = useState<Record<string, IntegrityVerificationResult>>({});
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [copiedHashId, setCopiedHashId] = useState<string | null>(null);

  // Historical Analytics
  const [analytics, setAnalytics] = useState<any>(null);

  // Toast
  const [toast, setToast] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null);
  const showToast = (type: 'success' | 'error' | 'info', message: string) => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 4000);
  };

  // Load cases list
  const fetchCases = useCallback(async () => {
    setLoading(true);
    try {
      const res = await casesApi.listCases({
        status: statusFilter,
        priority: priorityFilter,
        search: searchQuery,
        page,
        page_size: pageSize,
      });
      setCases(res.items);
      setTotal(res.total);
      setTotalPages(res.pages);
    } catch {
      showToast('error', 'Failed to load investigation cases.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, priorityFilter, searchQuery, page, pageSize]);

  // Load analytics
  const fetchAnalytics = useCallback(async () => {
    try {
      const res = await casesApi.getHistoricalAnalytics();
      setAnalytics(res);
    } catch {
      // Non-blocking
    }
  }, []);

  useEffect(() => {
    fetchCases();
    fetchAnalytics();
  }, [fetchCases, fetchAnalytics]);

  // Load single case details
  const openCaseDetails = async (caseId: string) => {
    setDetailLoading(true);
    try {
      const c = await casesApi.getCase(caseId);
      setSelectedCase(c);
      setNotesDraft(c.notes || '');
      setActiveTab('overview');
    } catch {
      showToast('error', 'Failed to load case details.');
    } finally {
      setDetailLoading(false);
    }
  };

  // Handle create case
  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!createTitle.trim()) {
      showToast('error', 'Please enter a case title.');
      return;
    }
    setCreatingCase(true);
    try {
      const created = await casesApi.createCase({
        title: createTitle.trim(),
        description: createDescription.trim(),
        priority: createPriority,
        lead_investigator: createInvestigator.trim(),
      });
      showToast('success', `Case ${created.case_number} created successfully.`);
      setShowCreateModal(false);
      setCreateTitle('');
      setCreateDescription('');
      fetchCases();
      fetchAnalytics();
      openCaseDetails(created.id);
    } catch (err: any) {
      showToast('error', err.response?.data?.detail || 'Failed to create case.');
    } finally {
      setCreatingCase(false);
    }
  };

  // Handle update status
  const handleUpdateStatus = async (newStatus: 'OPEN' | 'INVESTIGATING' | 'PENDING_REVIEW' | 'CLOSED') => {
    if (!selectedCase) return;
    try {
      const updated = await casesApi.updateCase(selectedCase.id, { status: newStatus });
      setSelectedCase(updated);
      fetchCases();
      fetchAnalytics();
      showToast('success', `Case status updated to ${newStatus}.`);
    } catch {
      showToast('error', 'Failed to update case status.');
    }
  };

  // Save notes
  const handleSaveNotes = async () => {
    if (!selectedCase) return;
    setSavingNotes(true);
    try {
      const updated = await casesApi.updateCase(selectedCase.id, { notes: notesDraft });
      setSelectedCase(updated);
      showToast('success', 'Investigation notes saved.');
    } catch {
      showToast('error', 'Failed to save notes.');
    } finally {
      setSavingNotes(false);
    }
  };

  // Upload evidence
  const handleUploadEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCase || !evidenceFile || !evidenceTitle.trim()) {
      showToast('error', 'Please provide an evidence title and select a file.');
      return;
    }
    setUploadingEvidence(true);
    try {
      const fd = new FormData();
      fd.append('title', evidenceTitle.trim());
      fd.append('evidence_type', evidenceType);
      if (evidenceDescription.trim()) fd.append('description', evidenceDescription.trim());
      fd.append('file', evidenceFile);

      const added = await casesApi.uploadEvidence(selectedCase.id, fd);
      showToast('success', `Evidence '${added.title}' preserved with SHA-256 checksum.`);
      setShowUploadEvidence(false);
      setEvidenceTitle('');
      setEvidenceDescription('');
      setEvidenceFile(null);
      openCaseDetails(selectedCase.id);
      fetchCases();
    } catch (err: any) {
      showToast('error', err.response?.data?.detail || 'Failed to upload evidence.');
    } finally {
      setUploadingEvidence(false);
    }
  };

  // Verify evidence integrity
  const handleVerifyEvidence = async (evidenceId: string) => {
    if (!selectedCase) return;
    setVerifyingId(evidenceId);
    try {
      const result = await casesApi.verifyEvidence(selectedCase.id, evidenceId);
      setVerificationMap((prev) => ({ ...prev, [evidenceId]: result }));
      if (result.is_valid) {
        showToast('success', 'SHA-256 integrity verified! File is untampered.');
      } else {
        showToast('error', 'Integrity violation! Checksum mismatch detected.');
      }
    } catch {
      showToast('error', 'Failed to verify evidence checksum.');
    } finally {
      setVerifyingId(null);
    }
  };

  // Copy SHA-256 to clipboard
  const handleCopyHash = (hash: string, id: string) => {
    navigator.clipboard.writeText(hash);
    setCopiedHashId(id);
    setTimeout(() => setCopiedHashId(null), 2500);
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-16">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-6 right-6 z-50 flex items-center gap-2.5 px-4 py-3 rounded-2xl shadow-lg border text-xs font-semibold transition-all transform animate-in fade-in slide-in-from-top-2 duration-200 ${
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
      <div className="bg-white border border-[#C4C8C0]/60 rounded-3xl p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 mb-1.5">
            <div className="p-2.5 bg-[#E4EFC8] text-[#1B260D] rounded-2xl">
              <FolderLock className="w-5 h-5" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-[#1A1C19] flex items-center gap-2.5">
              Investigation Cases & Cryptographic Vault
              <span className="text-[10px] uppercase tracking-wider font-mono px-2.5 py-0.5 rounded-full bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60">
                SHA-256 INTEGRITY
              </span>
            </h1>
          </div>
          <p className="text-xs text-[#44483E] max-w-2xl leading-relaxed">
            Formal incident case management, linked multi-sensor security events, tamper-evident cryptographic evidence
            preservation, and printable forensic dossiers.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowCreateModal(true)}
            className="flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#5F7F24] hover:bg-[#4E6B1D] text-white text-xs font-semibold shadow-xs transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Open New Case</span>
          </button>
          <button
            onClick={() => {
              fetchCases();
              fetchAnalytics();
            }}
            disabled={loading}
            className="p-2.5 rounded-full border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] disabled:opacity-50 text-[#44483E] transition-colors cursor-pointer"
            title="Refresh Cases"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* KPI Counters */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="bg-white p-5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Total Cases</span>
            <Briefcase className="w-4 h-4 text-[#5F7F24]" />
          </div>
          <div className="text-3xl font-bold font-mono text-[#1A1C19] mt-1">{total}</div>
          <div className="text-[11px] text-[#747970] mt-1">Preserved dossiers</div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider">In Progress</span>
            <Clock className="w-4 h-4 text-[#386A8F]" />
          </div>
          <div className="text-3xl font-bold font-mono text-[#386A8F] mt-1">
            {(analytics?.cases_by_status?.OPEN || 0) + (analytics?.cases_by_status?.INVESTIGATING || 0)}
          </div>
          <div className="text-[11px] text-[#747970] mt-1">Active investigations</div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Critical Priority</span>
            <ShieldAlert className="w-4 h-4 text-[#BA1A1A]" />
          </div>
          <div className="text-3xl font-bold font-mono text-[#BA1A1A] mt-1">
            {analytics?.cases_by_priority?.CRITICAL || 0}
          </div>
          <div className="text-[11px] text-[#747970] mt-1">Immediate threat cases</div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-[#C4C8C0]/60 shadow-xs">
          <div className="flex items-center justify-between text-[#747970] mb-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider">Resolved</span>
            <CheckCircle className="w-4 h-4 text-[#286B3A]" />
          </div>
          <div className="text-3xl font-bold font-mono text-[#286B3A] mt-1">
            {analytics?.cases_by_status?.CLOSED || 0}
          </div>
          <div className="text-[11px] text-[#747970] mt-1">Closed & preserved</div>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-2xl border border-[#C4C8C0]/60 shadow-xs flex flex-col md:flex-row items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 w-full md:w-auto bg-[#EEF1EC] p-1 rounded-xl">
          {['ALL', 'OPEN', 'INVESTIGATING', 'PENDING_REVIEW', 'CLOSED'].map((st) => (
            <button
              key={st}
              onClick={() => {
                setStatusFilter(st);
                setPage(1);
              }}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                statusFilter === st
                  ? 'bg-[#5F7F24] text-white shadow-xs'
                  : 'text-[#44483E] hover:text-[#1A1C19]'
              }`}
            >
              {st.replace('_', ' ')}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3 w-full md:w-auto">
          <select
            value={priorityFilter}
            onChange={(e) => {
              setPriorityFilter(e.target.value);
              setPage(1);
            }}
            className="px-3.5 py-2 bg-[#EEF1EC] border border-[#C4C8C0]/60 rounded-xl text-xs font-semibold text-[#1A1C19] cursor-pointer focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
          >
            <option value="ALL">All Priorities</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>

          <div className="relative min-w-[220px]">
            <Search className="w-3.5 h-3.5 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search case #, title, officer..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setPage(1);
              }}
              className="w-full pl-9 pr-3.5 py-2 bg-[#EEF1EC] border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30 transition-colors"
            />
          </div>
        </div>
      </div>

      {/* Cases Table */}
      <div className="bg-white rounded-3xl border border-[#C4C8C0]/60 overflow-hidden shadow-xs">
        {loading ? (
          <div className="p-12 text-center text-[#747970] flex items-center justify-center gap-2 text-xs">
            <RefreshCw className="w-4 h-4 animate-spin text-[#5F7F24]" /> Loading investigation cases...
          </div>
        ) : cases.length === 0 ? (
          <div className="p-12 text-center text-[#747970] text-xs space-y-3">
            <FolderLock className="w-12 h-12 text-[#C4C8C0] mx-auto" />
            <p className="text-sm font-semibold text-[#1A1C19]">No investigation cases found.</p>
            <button
              onClick={() => setShowCreateModal(true)}
              className="px-5 py-2.5 bg-[#5F7F24] text-white rounded-full text-xs font-semibold cursor-pointer hover:bg-[#4E6B1D] shadow-xs"
            >
              Create the first case
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-[#1A1C19]">
              <thead className="bg-[#EEF1EC] border-b border-[#C4C8C0]/60 text-[11px] font-semibold text-[#44483E] uppercase tracking-wider">
                <tr>
                  <th className="py-3.5 px-4">Case # & Priority</th>
                  <th className="py-3.5 px-4">Title & Incident Details</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4">Lead Officer</th>
                  <th className="py-3.5 px-4">Linked Evidence</th>
                  <th className="py-3.5 px-4">Created Date</th>
                  <th className="py-3.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#C4C8C0]/30">
                {cases.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => openCaseDetails(c.id)}
                    className="hover:bg-[#EEF1EC]/60 transition-colors cursor-pointer group"
                  >
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-xs text-[#1B260D] bg-[#E4EFC8] border border-[#5F7F24]/30 px-2.5 py-0.5 rounded-lg">
                          {c.case_number}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                            c.priority === 'CRITICAL'
                              ? 'bg-[#FFDAD6] text-[#410002] border border-[#BA1A1A]/30'
                              : c.priority === 'HIGH'
                              ? 'bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30'
                              : 'bg-[#CCE5FF] text-[#001D32] border border-[#386A8F]/30'
                          }`}
                        >
                          {c.priority}
                        </span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4">
                      <p className="font-semibold text-xs text-[#1A1C19] group-hover:text-[#5F7F24] transition-colors">
                        {c.title}
                      </p>
                      <p className="text-[11px] text-[#747970] line-clamp-1">{c.description || 'No summary'}</p>
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold border ${
                          c.status === 'CLOSED'
                            ? 'bg-[#ABF5B4] text-[#0A3818] border-[#286B3A]/30'
                            : c.status === 'INVESTIGATING'
                            ? 'bg-[#CCE5FF] text-[#001D32] border-[#386A8F]/30'
                            : c.status === 'PENDING_REVIEW'
                            ? 'bg-[#E8DEF8] text-[#21005D] border-[#6750A4]/30'
                            : 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                        }`}
                      >
                        {c.status.replace('_', ' ')}
                      </span>
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap text-xs text-[#44483E]">
                      <div className="flex items-center gap-1.5">
                        <User className="w-3.5 h-3.5 text-[#747970]" />
                        <span>{c.lead_investigator || 'Unassigned'}</span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap text-xs text-[#44483E]">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 bg-[#EEF1EC] rounded-full text-[10px] font-mono font-bold text-[#44483E]">
                          {c.events_count} events
                        </span>
                        <span className="px-2 py-0.5 bg-[#E4EFC8] text-[#1B260D] border border-[#5F7F24]/30 rounded-full text-[10px] font-mono font-bold">
                          {c.evidence_count} evidence
                        </span>
                      </div>
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap text-xs text-[#747970] font-mono">
                      {new Date(c.created_at).toLocaleDateString()}
                    </td>

                    <td className="py-3.5 px-4 whitespace-nowrap text-right" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center justify-end gap-1.5">
                        <a
                          href={casesApi.getHtmlReportUrl(c.id)}
                          target="_blank"
                          rel="noreferrer"
                          className="p-2 hover:bg-[#EEF1EC] rounded-xl text-[#44483E] hover:text-[#5F7F24] transition-colors"
                          title="Print / View Report"
                        >
                          <Printer className="w-4 h-4" />
                        </a>
                        <a
                          href={casesApi.getCsvExportUrl(c.id)}
                          className="p-2 hover:bg-[#EEF1EC] rounded-xl text-[#44483E] hover:text-[#1A1C19] transition-colors"
                          title="Export CSV"
                        >
                          <Download className="w-4 h-4" />
                        </a>
                        <button
                          onClick={() => openCaseDetails(c.id)}
                          className="p-2 hover:bg-[#E4EFC8] rounded-xl text-[#5F7F24] transition-colors cursor-pointer"
                        >
                          <ArrowUpRight className="w-4 h-4" />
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

      {/* Case Details Drawer / Modal */}
      {selectedCase && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-4xl w-full overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="px-6 py-5 border-b border-[#C4C8C0]/60 flex items-center justify-between bg-[#EEF1EC]/60">
              <div className="flex items-center gap-3.5">
                <div className="p-3 bg-[#E4EFC8] text-[#1B260D] rounded-2xl">
                  <FolderLock className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-xs text-[#1B260D] bg-[#E4EFC8] border border-[#5F7F24]/30 px-2.5 py-0.5 rounded-lg">
                      {selectedCase.case_number}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${
                        selectedCase.priority === 'CRITICAL'
                          ? 'bg-[#FFDAD6] text-[#410002] border border-[#BA1A1A]/30'
                          : selectedCase.priority === 'HIGH'
                          ? 'bg-[#FFDDAF] text-[#8A5700] border border-[#8A5700]/30'
                          : 'bg-[#CCE5FF] text-[#001D32] border border-[#386A8F]/30'
                      }`}
                    >
                      {selectedCase.priority}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase border ${
                        selectedCase.status === 'CLOSED'
                          ? 'bg-[#ABF5B4] text-[#0A3818] border-[#286B3A]/30'
                          : 'bg-[#FFDDAF] text-[#8A5700] border-[#8A5700]/30'
                      }`}
                    >
                      {selectedCase.status.replace('_', ' ')}
                    </span>
                  </div>
                  <h3 className="font-bold text-base text-[#1A1C19] mt-1">{selectedCase.title}</h3>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <a
                  href={casesApi.getHtmlReportUrl(selectedCase.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] rounded-xl text-xs font-semibold transition-colors border border-[#C4C8C0]/60"
                >
                  <Printer className="w-3.5 h-3.5 text-[#5F7F24]" /> Print Report
                </a>
                <a
                  href={casesApi.getCsvExportUrl(selectedCase.id)}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-[#EEF1EC] hover:bg-[#E7EAE5] text-[#1A1C19] rounded-xl text-xs font-semibold transition-colors border border-[#C4C8C0]/60"
                >
                  <Download className="w-3.5 h-3.5 text-[#44483E]" /> CSV
                </a>
                <button
                  onClick={() => setSelectedCase(null)}
                  className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-xl hover:bg-[#EEF1EC] transition-colors cursor-pointer"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Sub-Navigation Tabs */}
            <div className="px-6 py-2 border-b border-[#C4C8C0]/60 flex items-center gap-2 bg-[#EEF1EC]/30 text-xs font-semibold">
              <button
                onClick={() => setActiveTab('overview')}
                className={`px-4 py-2 rounded-full transition-all cursor-pointer ${
                  activeTab === 'overview'
                    ? 'bg-[#5F7F24] text-white shadow-xs'
                    : 'text-[#44483E] hover:bg-[#EEF1EC]'
                }`}
              >
                Overview & Notes
              </button>
              <button
                onClick={() => setActiveTab('events')}
                className={`px-4 py-2 rounded-full transition-all cursor-pointer flex items-center gap-1.5 ${
                  activeTab === 'events'
                    ? 'bg-[#5F7F24] text-white shadow-xs'
                    : 'text-[#44483E] hover:bg-[#EEF1EC]'
                }`}
              >
                <span>Linked Events</span>
                <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${activeTab === 'events' ? 'bg-white/20 text-white' : 'bg-[#EEF1EC] text-[#44483E]'}`}>
                  {selectedCase.events?.length || 0}
                </span>
              </button>
              <button
                onClick={() => setActiveTab('evidence')}
                className={`px-4 py-2 rounded-full transition-all cursor-pointer flex items-center gap-1.5 ${
                  activeTab === 'evidence'
                    ? 'bg-[#5F7F24] text-white shadow-xs'
                    : 'text-[#44483E] hover:bg-[#EEF1EC]'
                }`}
              >
                <span>Evidence Locker & Hashes</span>
                <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${activeTab === 'evidence' ? 'bg-white/20 text-white' : 'bg-[#EEF1EC] text-[#44483E]'}`}>
                  {selectedCase.evidence_items?.length || 0}
                </span>
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto space-y-5 flex-1">
              {/* TAB 1: OVERVIEW & NOTES */}
              {activeTab === 'overview' && (
                <div className="space-y-4">
                  {/* Status Transition Bar */}
                  <div className="p-4 bg-[#EEF1EC]/60 rounded-2xl border border-[#C4C8C0]/40 flex flex-wrap items-center justify-between gap-3 text-xs">
                    <span className="text-[#44483E] font-semibold">Update Investigation Lifecycle:</span>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleUpdateStatus('INVESTIGATING')}
                        className={`px-3.5 py-1.5 rounded-full font-semibold transition-all cursor-pointer ${
                          selectedCase.status === 'INVESTIGATING'
                            ? 'bg-[#386A8F] text-white shadow-xs'
                            : 'bg-white hover:bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60'
                        }`}
                      >
                        Investigating
                      </button>
                      <button
                        onClick={() => handleUpdateStatus('PENDING_REVIEW')}
                        className={`px-3.5 py-1.5 rounded-full font-semibold transition-all cursor-pointer ${
                          selectedCase.status === 'PENDING_REVIEW'
                            ? 'bg-[#6750A4] text-white shadow-xs'
                            : 'bg-white hover:bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60'
                        }`}
                      >
                        Pending Review
                      </button>
                      <button
                        onClick={() => handleUpdateStatus('CLOSED')}
                        className={`px-3.5 py-1.5 rounded-full font-semibold transition-all cursor-pointer ${
                          selectedCase.status === 'CLOSED'
                            ? 'bg-[#286B3A] text-white shadow-xs'
                            : 'bg-white hover:bg-[#EEF1EC] text-[#44483E] border border-[#C4C8C0]/60'
                        }`}
                      >
                        Close Case
                      </button>
                    </div>
                  </div>

                  {/* Incident Summary */}
                  <div>
                    <h4 className="text-xs font-semibold text-[#747970] uppercase tracking-wider mb-2">
                      Incident Summary
                    </h4>
                    <p className="text-xs text-[#1A1C19] bg-[#EEF1EC]/40 p-4 rounded-2xl border border-[#C4C8C0]/40 leading-relaxed">
                      {selectedCase.description || 'No incident summary recorded.'}
                    </p>
                  </div>

                  {/* Investigator Notes */}
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="text-xs font-semibold text-[#747970] uppercase tracking-wider">
                        Investigator Log & Audit Notes
                      </h4>
                      <button
                        onClick={handleSaveNotes}
                        disabled={savingNotes}
                        className="px-4 py-1.5 bg-[#5F7F24] hover:bg-[#4E6B1D] text-white rounded-full text-xs font-semibold shadow-xs transition-colors cursor-pointer disabled:opacity-50"
                      >
                        {savingNotes ? 'Saving...' : 'Save Notes'}
                      </button>
                    </div>
                    <textarea
                      rows={5}
                      value={notesDraft}
                      onChange={(e) => setNotesDraft(e.target.value)}
                      placeholder="Record investigative findings, suspect statements, or chain of custody notes..."
                      className="w-full p-4 bg-[#EEF1EC]/30 border border-[#C4C8C0]/60 rounded-2xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30 leading-relaxed font-mono"
                    />
                  </div>
                </div>
              )}

              {/* TAB 2: LINKED EVENTS */}
              {activeTab === 'events' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-[#747970] uppercase tracking-wider">
                      Chronological Security Event Timeline
                    </span>
                    <span className="text-xs text-[#5F7F24] font-mono font-bold">
                      {selectedCase.events?.length || 0} Events Linked
                    </span>
                  </div>

                  {(!selectedCase.events || selectedCase.events.length === 0) ? (
                    <div className="p-10 text-center text-[#747970] text-xs bg-[#EEF1EC]/40 rounded-2xl border border-[#C4C8C0]/40">
                      No security events currently associated with this case.
                    </div>
                  ) : (
                    <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                      {selectedCase.events.map((ev: any) => (
                        <div
                          key={ev.id}
                          className="p-3.5 bg-white border border-[#C4C8C0]/40 rounded-2xl flex items-start justify-between gap-3 text-xs hover:bg-[#EEF1EC]/50 transition-colors"
                        >
                          <div className="flex items-start gap-3">
                            <span
                              className={`p-2 rounded-xl shrink-0 ${
                                ev.severity === 'CRITICAL' || ev.severity === 'HIGH'
                                  ? 'bg-[#FFDAD6] text-[#410002]'
                                  : 'bg-[#CCE5FF] text-[#001D32]'
                              }`}
                            >
                              <ShieldAlert className="w-4 h-4" />
                            </span>
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="font-bold text-[#1A1C19]">{ev.event_type}</span>
                                <span className="text-[10px] font-mono text-[#747970]">[{ev.source_type}]</span>
                                {ev.zone_name && (
                                  <span className="px-2 py-0.5 bg-[#EEF1EC] rounded-full text-[10px] text-[#44483E] font-semibold">
                                    {ev.zone_name}
                                  </span>
                                )}
                              </div>
                              <p className="text-[#44483E] text-[11px] mt-1">{ev.description}</p>
                            </div>
                          </div>
                          <span className="text-[10px] font-mono text-[#747970] whitespace-nowrap">
                            {ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : ''}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* TAB 3: EVIDENCE LOCKER & SHA-256 HASHES */}
              {activeTab === 'evidence' && (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="text-xs font-semibold text-[#747970] uppercase tracking-wider">
                        Preserved Evidence Items
                      </h4>
                      <p className="text-[11px] text-[#747970]">
                        Cryptographically hashed with SHA-256 for tamper-evident border verification
                      </p>
                    </div>
                    <button
                      onClick={() => setShowUploadEvidence(true)}
                      className="flex items-center gap-1.5 px-4 py-2 bg-[#5F7F24] hover:bg-[#4E6B1D] text-white rounded-full text-xs font-semibold shadow-xs transition-colors cursor-pointer"
                    >
                      <Upload className="w-3.5 h-3.5" /> Attach Evidence File
                    </button>
                  </div>

                  {(!selectedCase.evidence_items || selectedCase.evidence_items.length === 0) ? (
                    <div className="p-10 text-center text-[#747970] text-xs bg-[#EEF1EC]/40 rounded-2xl border border-[#C4C8C0]/40 space-y-2">
                      <FolderLock className="w-8 h-8 text-[#C4C8C0] mx-auto" />
                      <p>No evidence files attached to this case yet.</p>
                      <button
                        onClick={() => setShowUploadEvidence(true)}
                        className="px-4 py-2 bg-[#5F7F24] text-white rounded-full text-xs font-semibold cursor-pointer hover:bg-[#4E6B1D] shadow-xs"
                      >
                        Upload first item
                      </button>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {selectedCase.evidence_items.map((evi) => {
                        const vResult = verificationMap[evi.id];
                        return (
                          <div
                            key={evi.id}
                            className="p-4 bg-[#EEF1EC]/30 border border-[#C4C8C0]/50 rounded-2xl space-y-3 hover:bg-[#EEF1EC]/60 transition-colors"
                          >
                            <div className="flex items-start justify-between gap-3">
                              <div className="flex items-center gap-3">
                                <div className="p-2.5 bg-[#E4EFC8] text-[#1B260D] rounded-xl">
                                  <FileText className="w-4 h-4" />
                                </div>
                                <div>
                                  <div className="flex items-center gap-2">
                                    <h5 className="font-semibold text-xs text-[#1A1C19]">{evi.title}</h5>
                                    <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-[#EEF1EC] text-[#44483E]">
                                      {evi.evidence_type}
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-[#747970] mt-0.5">
                                    {evi.description || 'No description'} • {evi.file_size_bytes || 0} bytes
                                  </p>
                                </div>
                              </div>

                              {/* Integrity Verify Action */}
                              <div className="flex items-center gap-2">
                                {vResult ? (
                                  vResult.is_valid ? (
                                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#ABF5B4] text-[#0A3818] text-[11px] font-bold border border-[#286B3A]/30">
                                      <FileCheck className="w-3.5 h-3.5" /> VERIFIED
                                    </span>
                                  ) : (
                                    <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FFDAD6] text-[#410002] text-[11px] font-bold border border-[#BA1A1A]/30">
                                      <FileX className="w-3.5 h-3.5" /> TAMPERED
                                    </span>
                                  )
                                ) : (
                                  <button
                                    onClick={() => handleVerifyEvidence(evi.id)}
                                    disabled={verifyingId === evi.id}
                                    className="px-3 py-1.5 rounded-full bg-white border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] text-[#1A1C19] text-xs font-semibold transition-colors cursor-pointer"
                                  >
                                    {verifyingId === evi.id ? 'Checking...' : 'Verify Hash'}
                                  </button>
                                )}

                                {evi.file_url && (
                                  <a
                                    href={`${API_BASE}${evi.file_url}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="p-1.5 text-[#747970] hover:text-[#1A1C19] hover:bg-[#EEF1EC] rounded-lg"
                                    title="View File"
                                  >
                                    <Eye className="w-4 h-4" />
                                  </a>
                                )}
                              </div>
                            </div>

                            {/* SHA-256 Hash Display Card */}
                            <div className="p-3 bg-[#EEF1EC] rounded-xl text-[#1A1C19] font-mono text-[11px] flex items-center justify-between gap-2 border border-[#C4C8C0]/40">
                              <div className="flex items-center gap-2 truncate">
                                <Lock className="w-3.5 h-3.5 text-[#5F7F24] shrink-0" />
                                <span className="text-[#747970] text-[10px] uppercase font-bold">SHA-256:</span>
                                <span className="text-[#1A1C19] truncate">{evi.sha256_checksum || 'None'}</span>
                              </div>
                              {evi.sha256_checksum && (
                                <button
                                  onClick={() => handleCopyHash(evi.sha256_checksum!, evi.id)}
                                  className="p-1 hover:bg-[#E7EAE5] rounded text-[#747970] hover:text-[#1A1C19] transition-colors cursor-pointer shrink-0"
                                  title="Copy SHA-256 Checksum"
                                >
                                  {copiedHashId === evi.id ? (
                                    <Check className="w-3.5 h-3.5 text-[#286B3A]" />
                                  ) : (
                                    <Copy className="w-3.5 h-3.5" />
                                  )}
                                </button>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-4 border-t border-[#C4C8C0]/60 bg-[#EEF1EC]/50 flex items-center justify-between text-xs text-[#747970] font-mono">
              <span>Preserved: {new Date(selectedCase.created_at).toLocaleString()}</span>
              <button
                onClick={() => setSelectedCase(null)}
                className="px-5 py-2 rounded-full bg-white hover:bg-[#EEF1EC] text-[#1A1C19] font-semibold transition-colors cursor-pointer border border-[#C4C8C0]/60"
              >
                Close Dossier
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Create Case Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-lg w-full overflow-hidden">
            <div className="px-6 py-5 border-b border-[#C4C8C0]/60 flex items-center justify-between bg-[#EEF1EC]/60">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-[#E4EFC8] text-[#1B260D] rounded-xl">
                  <FolderLock className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-base text-[#1A1C19]">Open New Investigation Case</h3>
              </div>
              <button onClick={() => setShowCreateModal(false)} className="text-[#747970] hover:text-[#1A1C19] cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateCase} className="p-6 space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Case Title *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Nighttime Corridors Infiltration Sector 9"
                  value={createTitle}
                  onChange={(e) => setCreateTitle(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Priority Level</label>
                <select
                  value={createPriority}
                  onChange={(e) => setCreatePriority(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs font-semibold text-[#1A1C19] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                >
                  <option value="CRITICAL">Critical</option>
                  <option value="HIGH">High</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="LOW">Low</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Lead Investigator</label>
                <input
                  type="text"
                  value={createInvestigator}
                  onChange={(e) => setCreateInvestigator(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Incident Summary</label>
                <textarea
                  rows={3}
                  placeholder="Briefly describe the border incident or breach context..."
                  value={createDescription}
                  onChange={(e) => setCreateDescription(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#C4C8C0]/60">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-full border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] text-[#44483E] font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creatingCase}
                  className="px-5 py-2.5 rounded-full bg-[#5F7F24] hover:bg-[#4E6B1D] text-white font-semibold shadow-xs disabled:opacity-50 cursor-pointer"
                >
                  {creatingCase ? 'Opening...' : 'Create Case'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Upload Evidence Modal */}
      {showUploadEvidence && selectedCase && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] border border-[#C4C8C0]/60 shadow-2xl max-w-md w-full overflow-hidden">
            <div className="px-6 py-5 border-b border-[#C4C8C0]/60 flex items-center justify-between bg-[#EEF1EC]/60">
              <h3 className="font-bold text-base text-[#1A1C19]">Attach Evidence Item</h3>
              <button onClick={() => setShowUploadEvidence(false)} className="text-[#747970] hover:text-[#1A1C19] cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleUploadEvidence} className="p-6 space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Evidence Title *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Suspect Vehicle Snapshot Frame #850"
                  value={evidenceTitle}
                  onChange={(e) => setEvidenceTitle(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Evidence Type</label>
                <select
                  value={evidenceType}
                  onChange={(e) => setEvidenceType(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs font-semibold text-[#1A1C19] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                >
                  <option value="SNAPSHOT">Snapshot Image (JPG/PNG)</option>
                  <option value="ANNOTATED_VIDEO">Annotated Video Clip (MP4)</option>
                  <option value="ANPR_RECORD">ANPR License Plate Data</option>
                  <option value="FACE_RECORD">Face Recognition Match</option>
                  <option value="BEHAVIOR_OBSERVATION">Behavioral Analytic Log</option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Select File *</label>
                <input
                  type="file"
                  required
                  onChange={(e) => setEvidenceFile(e.target.files?.[0] || null)}
                  className="w-full p-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div>
                <label className="block font-semibold text-[#44483E] mb-1">Description</label>
                <textarea
                  rows={2}
                  placeholder="Additional context or notes..."
                  value={evidenceDescription}
                  onChange={(e) => setEvidenceDescription(e.target.value)}
                  className="w-full px-3.5 py-2.5 bg-[#EEF1EC]/40 border border-[#C4C8C0]/60 rounded-xl text-xs text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:ring-2 focus:ring-[#5F7F24]/30"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#C4C8C0]/60">
                <button
                  type="button"
                  onClick={() => setShowUploadEvidence(false)}
                  className="px-4 py-2 rounded-full border border-[#C4C8C0]/60 hover:bg-[#EEF1EC] text-[#44483E] font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploadingEvidence}
                  className="px-5 py-2.5 rounded-full bg-[#5F7F24] hover:bg-[#4E6B1D] text-white font-semibold shadow-xs disabled:opacity-50 cursor-pointer"
                >
                  {uploadingEvidence ? 'Preserving...' : 'Upload & Compute Hash'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
