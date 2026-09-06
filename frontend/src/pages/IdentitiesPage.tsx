import React, { useEffect, useState, useRef } from 'react';
import {
  Users,
  UserPlus,
  ShieldCheck,
  Search,
  Trash2,
  RefreshCw,
  Camera,
  X,
  Radio,
  UserX,
} from 'lucide-react';
import { facesApi } from '../api/faces';
import type {
  PersonIdentity,
  FaceRecognitionRecord,
  FaceRecognitionStats,
} from '../api/faces';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const IdentitiesPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'gallery' | 'logs'>('gallery');
  const [identities, setIdentities] = useState<PersonIdentity[]>([]);
  const [logs, setLogs] = useState<FaceRecognitionRecord[]>([]);
  const [stats, setStats] = useState<FaceRecognitionStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');

  // Enrollment Modal state
  const [isEnrollOpen, setIsEnrollOpen] = useState(false);
  const [enrollName, setEnrollName] = useState('');
  const [enrollCategory, setEnrollCategory] = useState('AUTHORIZED_STAFF');
  const [enrollRef, setEnrollRef] = useState('');
  const [enrollNotes, setEnrollNotes] = useState('');
  const [enrollFile, setEnrollFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [enrollLoading, setEnrollLoading] = useState(false);
  const [enrollError, setEnrollError] = useState<string | null>(null);

  // Inspector modal
  const [selectedRecord, setSelectedRecord] = useState<FaceRecognitionRecord | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadData = async () => {
    try {
      setLoading(true);
      const [idRes, logsRes, statsRes] = await Promise.all([
        facesApi.listIdentities({
          category: categoryFilter === 'ALL' ? undefined : categoryFilter,
          search: searchQuery || undefined,
        }),
        facesApi.listRecognitionRecords({ page_size: 20 }),
        facesApi.getStats(),
      ]);
      setIdentities(idRes.items);
      setLogs(logsRes.items);
      setStats(statsRes);
    } catch (err) {
      console.error('Failed to load face recognition data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [categoryFilter]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadData();
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setEnrollFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      setEnrollError(null);
    }
  };

  const handleEnrollSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!enrollFile) {
      setEnrollError('Please select a front-facing portrait photograph.');
      return;
    }
    if (!enrollName.trim()) {
      setEnrollError('Please provide individual display name.');
      return;
    }

    try {
      setEnrollLoading(true);
      setEnrollError(null);
      const formData = new FormData();
      formData.append('display_name', enrollName.trim());
      formData.append('category', enrollCategory);
      if (enrollRef.trim()) formData.append('external_reference', enrollRef.trim());
      if (enrollNotes.trim()) formData.append('notes', enrollNotes.trim());
      formData.append('file', enrollFile);

      await facesApi.enrollIdentity(formData);
      setIsEnrollOpen(false);
      setEnrollName('');
      setEnrollRef('');
      setEnrollNotes('');
      setEnrollFile(null);
      setPreviewUrl(null);
      loadData();
    } catch (err: any) {
      setEnrollError(err.response?.data?.detail || err.message || 'Failed to enroll identity');
    } finally {
      setEnrollLoading(false);
    }
  };

  const handleDeleteIdentity = async (id: string) => {
    if (!confirm('Are you sure you want to remove this person from the registered identity gallery?')) return;
    try {
      await facesApi.deleteIdentity(id);
      setIdentities((prev) => prev.filter((i) => i.id !== id));
      loadData();
    } catch (err) {
      console.error('Failed to delete identity:', err);
    }
  };

  const handleToggleActive = async (id: string, current: boolean) => {
    try {
      const updated = await facesApi.updateIdentity(id, { active: !current });
      setIdentities((prev) => prev.map((item) => (item.id === id ? updated : item)));
    } catch (err) {
      console.error('Failed to toggle status:', err);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header Banner */}
      <div className="bg-white border border-[#C4C8C0]/60 rounded-2xl p-6 text-[#1A1C19] shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <div className="w-8 h-8 rounded-full bg-[#E4EFC8] text-[#5F7F24] flex items-center justify-center">
              <Users className="w-4 h-4" />
            </div>
            <span className="text-xs text-[#747970] font-mono">BIOMETRIC SURVEILLANCE DIRECTORY</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-[#1A1C19] flex items-center gap-2.5">
            Identity Gallery & Face Watchlist
          </h1>
          <p className="text-xs text-[#44483E] mt-1 max-w-2xl leading-relaxed">
            Controlled personnel enrollment, 128-dimensional illumination-invariant facial embedding matching,
            personnel track identification, and security watchlist monitoring.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={() => setIsEnrollOpen(true)}
            className="flex items-center gap-2 px-5 py-2.5 bg-[#5F7F24] hover:bg-[#526F1E] text-white rounded-full text-xs font-semibold shadow-xs transition-colors cursor-pointer"
          >
            <UserPlus className="w-4 h-4" />
            <span>Enroll Identity</span>
          </button>

          <button
            onClick={loadData}
            disabled={loading}
            className="p-2.5 bg-[#EEF1EC] hover:bg-[#E7EAE5] border border-[#C4C8C0]/60 disabled:opacity-50 text-[#1A1C19] rounded-full transition-colors cursor-pointer"
            title="Refresh Data"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* KPI Stats Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
          <div className="p-3 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
            <Users className="w-5 h-5" />
          </div>
          <div>
            <p className="text-[11px] text-[#747970] font-semibold uppercase">Enrolled Personnel</p>
            <p className="text-2xl font-bold font-mono text-[#1A1C19] mt-0.5">{stats?.enrolled_identities ?? '-'}</p>
          </div>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
          <div className="p-3 bg-[#ABF5B4] text-[#0A3818] rounded-full">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <p className="text-[11px] text-[#747970] font-semibold uppercase">Verified Face Matches</p>
            <p className="text-2xl font-bold font-mono text-[#286B3A] mt-0.5">{stats?.known_matches ?? '-'}</p>
          </div>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
          <div className="p-3 bg-[#FFDDAF] text-[#8A5700] rounded-full">
            <UserX className="w-5 h-5" />
          </div>
          <div>
            <p className="text-[11px] text-[#747970] font-semibold uppercase">Unknown Faces</p>
            <p className="text-2xl font-bold font-mono text-[#8A5700] mt-0.5">{stats?.unknown_faces ?? '-'}</p>
          </div>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-[#C4C8C0]/60 shadow-xs flex items-center gap-4">
          <div className="p-3 bg-[#CCE5FF] text-[#001D32] rounded-full">
            <Radio className="w-5 h-5" />
          </div>
          <div className="truncate">
            <p className="text-[11px] text-[#747970] font-semibold uppercase">Latest Match</p>
            <p className="text-base font-bold text-[#1A1C19] mt-0.5 truncate">
              {stats?.latest_match?.identity_name || 'None'}
            </p>
          </div>
        </div>
      </div>

      {/* Tab Switcher & Filters */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#C4C8C0]/40 pb-4">
        <div className="flex items-center gap-1.5 bg-[#EEF1EC] p-1.5 rounded-full border border-[#C4C8C0]/60">
          <button
            onClick={() => setActiveTab('gallery')}
            className={`px-4 py-2 rounded-full text-xs font-semibold transition-colors cursor-pointer border ${
              activeTab === 'gallery'
                ? 'bg-white text-[#1A1C19] border-[#C4C8C0]/60 shadow-xs'
                : 'text-[#44483E] hover:text-[#1A1C19] border-transparent'
            }`}
          >
            Registered Gallery ({identities.length})
          </button>
          <button
            onClick={() => setActiveTab('logs')}
            className={`px-4 py-2 rounded-full text-xs font-semibold transition-colors cursor-pointer border ${
              activeTab === 'logs'
                ? 'bg-white text-[#1A1C19] border-[#C4C8C0]/60 shadow-xs'
                : 'text-[#44483E] hover:text-[#1A1C19] border-transparent'
            }`}
          >
            Surveillance Log ({logs.length})
          </button>
        </div>

        {activeTab === 'gallery' && (
          <div className="flex flex-wrap items-center gap-3">
            <form onSubmit={handleSearch} className="relative">
              <Search className="w-3.5 h-3.5 text-[#747970] absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search name..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-9 pr-3.5 py-2 text-xs border border-[#C4C8C0] rounded-xl bg-white text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
              />
            </form>

            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="py-2 px-3.5 text-xs font-semibold border border-[#C4C8C0] rounded-xl bg-white text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
            >
              <option value="ALL">All Categories</option>
              <option value="AUTHORIZED_STAFF">Authorized Staff</option>
              <option value="OFFICER">Officers</option>
              <option value="VIP">VIP</option>
              <option value="WATCHLIST">Watchlist</option>
              <option value="SUSPECT">Suspect</option>
            </select>
          </div>
        )}
      </div>

      {/* Main Content Areas */}
      {activeTab === 'gallery' ? (
        <div>
          {loading && identities.length === 0 ? (
            <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 p-12 text-center">
              <RefreshCw className="w-8 h-8 text-[#5F7F24] animate-spin mx-auto mb-3" />
              <p className="text-sm text-[#44483E] font-medium">Loading Identity Gallery...</p>
            </div>
          ) : identities.length === 0 ? (
            <div className="bg-white rounded-2xl border border-dashed border-[#C4C8C0] p-12 text-center">
              <Users className="w-12 h-12 text-[#C4C8C0] mx-auto mb-3" />
              <p className="text-base font-bold text-[#1A1C19]">No Enrolled Identities</p>
              <p className="text-xs text-[#747970] mt-1 max-w-md mx-auto leading-relaxed">
                No border personnel or watchlist identities are currently enrolled. Click "Enroll Identity" to add authorized officers.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {identities.map((item) => {
                const isWatch = item.category === 'WATCHLIST' || item.category === 'SUSPECT';
                const isAuth = item.category === 'AUTHORIZED_STAFF' || item.category === 'OFFICER';

                return (
                  <div
                    key={item.id}
                    className={`bg-white rounded-2xl border ${
                      !item.active ? 'opacity-50 border-[#C4C8C0]/40' : 'border-[#C4C8C0]/60 hover:border-[#5F7F24] shadow-xs'
                    } p-4 flex flex-col justify-between transition-all`}
                  >
                    <div>
                      {/* Photo Thumbnail */}
                      <div className="relative rounded-xl overflow-hidden bg-[#F8F9F6] aspect-square flex items-center justify-center mb-3 border border-[#C4C8C0]/40">
                        {item.face_image_url ? (
                          <img
                            src={`${API_BASE}${item.face_image_url}`}
                            alt={item.display_name}
                            className="w-full h-full object-cover"
                            onError={(e) => {
                              (e.target as HTMLElement).style.display = 'none';
                            }}
                          />
                        ) : (
                          <Users className="w-12 h-12 text-[#C4C8C0]" />
                        )}

                        <span
                          className={`absolute top-2 right-2 px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                            isWatch
                              ? 'bg-[#FFDAD6] text-[#410002]'
                              : isAuth
                              ? 'bg-[#ABF5B4] text-[#0A3818]'
                              : 'bg-[#CCE5FF] text-[#001D32]'
                          }`}
                        >
                          {item.category.replace('_', ' ')}
                        </span>
                      </div>

                      <h3 className="font-bold text-sm text-[#1A1C19] truncate">{item.display_name}</h3>
                      {item.external_reference && (
                        <p className="text-xs font-mono text-[#747970] mt-0.5">Ref: {item.external_reference}</p>
                      )}
                      {item.notes && <p className="text-xs text-[#44483E] mt-1 line-clamp-2 leading-relaxed">{item.notes}</p>}
                    </div>

                    <div className="flex items-center justify-between pt-3 mt-3 border-t border-[#C4C8C0]/30 text-xs">
                      <button
                        onClick={() => handleToggleActive(item.id, item.active)}
                        className={`font-semibold text-xs transition-colors cursor-pointer ${
                          item.active ? 'text-[#286B3A] hover:underline' : 'text-[#747970]'
                        }`}
                      >
                        {item.active ? '● Active' : '○ Deactivated'}
                      </button>

                      <button
                        onClick={() => handleDeleteIdentity(item.id)}
                        className="p-1.5 text-[#747970] hover:text-[#BA1A1A] rounded-lg hover:bg-[#FFDAD6]/50 transition-colors cursor-pointer"
                        title="Delete Identity"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        /* Surveillance Recognition Logs */
        <div className="bg-white rounded-2xl border border-[#C4C8C0]/60 overflow-hidden shadow-xs">
          <div className="p-4 bg-[#EEF1EC] border-b border-[#C4C8C0]/40 flex items-center justify-between">
            <h3 className="text-sm font-bold text-[#1A1C19]">Recent Facial Detections</h3>
            <span className="text-xs text-[#1B260D] font-mono font-semibold bg-[#E4EFC8] px-2.5 py-0.5 rounded-full">
              Real-time Feed
            </span>
          </div>

          {logs.length === 0 ? (
            <div className="p-12 text-center text-xs text-[#747970]">No facial recognition logs recorded yet.</div>
          ) : (
            <div className="divide-y divide-[#C4C8C0]/30">
              {logs.map((log) => {
                const isKnown = log.match_status === 'KNOWN';
                const isLow = log.match_status === 'LOW_CONFIDENCE';
                const confPct = Math.round(log.confidence * 100);

                return (
                  <div
                    key={log.id}
                    onClick={() => setSelectedRecord(log)}
                    className="p-4 hover:bg-[#F3F5F0] flex items-center justify-between gap-4 cursor-pointer transition-colors"
                  >
                    <div className="flex items-center gap-3.5">
                      {/* Face crop */}
                      <div className="w-11 h-11 rounded-xl overflow-hidden bg-[#F8F9F6] shrink-0 border border-[#C4C8C0]/60">
                        {log.face_crop_url ? (
                          <img
                            src={`${API_BASE}${log.face_crop_url}`}
                            alt="Face"
                            className="w-full h-full object-cover"
                          />
                        ) : (
                          <Users className="w-full h-full p-2.5 text-[#747970]" />
                        )}
                      </div>

                      <div>
                        <p className="text-xs font-semibold text-[#1A1C19] flex items-center gap-2">
                          {log.identity_name}
                          {log.person_track_id && (
                            <span className="text-[10px] text-[#747970] font-mono">Track #{log.person_track_id}</span>
                          )}
                        </p>
                        <p className="text-[11px] text-[#747970] mt-0.5">
                          {log.source_type === 'LIVE' ? 'Live Camera' : 'Video Analysis'}
                          {log.camera_id && ` • ${log.camera_id}`}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                          isKnown
                            ? 'bg-[#ABF5B4] text-[#0A3818]'
                            : isLow
                            ? 'bg-[#FFDDAF] text-[#8A5700]'
                            : 'bg-[#EEF1EC] text-[#44483E]'
                        }`}
                      >
                        {log.match_status} ({confPct}%)
                      </span>

                      <span className="text-xs text-[#747970] font-mono">
                        {new Date(log.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Enroll Identity Modal */}
      {isEnrollOpen && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] max-w-md w-full overflow-hidden shadow-2xl border border-[#C4C8C0]/60 animate-in fade-in zoom-in duration-150">
            <div className="p-5 bg-[#EEF1EC] text-[#1A1C19] flex items-center justify-between border-b border-[#C4C8C0]/40">
              <div className="flex items-center gap-2.5">
                <div className="p-2 bg-[#E4EFC8] text-[#5F7F24] rounded-full">
                  <UserPlus className="w-4 h-4" />
                </div>
                <h3 className="font-bold text-sm text-[#1A1C19]">Enroll New Identity</h3>
              </div>
              <button
                onClick={() => setIsEnrollOpen(false)}
                className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-black/5 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleEnrollSubmit} className="p-6 space-y-4">
              {enrollError && (
                <div className="p-3 bg-[#FFDAD6] border border-[#BA1A1A]/30 rounded-xl text-xs text-[#410002] font-medium">
                  {enrollError}
                </div>
              )}

              {/* Photo Upload Box */}
              <div>
                <label className="block text-xs font-semibold text-[#44483E] mb-1.5">
                  Portrait Photograph (Front Facing)
                </label>
                <div
                  onClick={() => fileInputRef.current?.click()}
                  className="cursor-pointer border-2 border-dashed border-[#C4C8C0] hover:border-[#5F7F24] rounded-2xl p-4 text-center bg-[#F8F9F6] hover:bg-[#E4EFC8]/20 transition-all flex flex-col items-center justify-center gap-2"
                >
                  {previewUrl ? (
                    <img src={previewUrl} alt="Preview" className="w-24 h-24 object-cover rounded-xl shadow-md border border-[#C4C8C0]" />
                  ) : (
                    <>
                      <div className="w-10 h-10 rounded-full bg-[#E4EFC8] text-[#5F7F24] flex items-center justify-center">
                        <Camera className="w-5 h-5" />
                      </div>
                      <p className="text-xs text-[#1A1C19] font-medium">Click to select photo</p>
                      <p className="text-[10px] text-[#747970]">JPEG, PNG minimum 80x80 pixels</p>
                    </>
                  )}
                  <input
                    type="file"
                    ref={fileInputRef}
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handleFileChange}
                    className="hidden"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#44483E] mb-1">Full Name / Callsign</label>
                <input
                  type="text"
                  required
                  value={enrollName}
                  onChange={(e) => setEnrollName(e.target.value)}
                  placeholder="e.g. Inspector Rajesh Kumar"
                  className="w-full px-3.5 py-2 text-xs bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#44483E] mb-1">Security Category</label>
                  <select
                    value={enrollCategory}
                    onChange={(e) => setEnrollCategory(e.target.value)}
                    className="w-full px-3 py-2 text-xs bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] focus:outline-hidden focus:border-[#5F7F24]"
                  >
                    <option value="AUTHORIZED_STAFF">Authorized Staff</option>
                    <option value="OFFICER">Officer</option>
                    <option value="VIP">VIP</option>
                    <option value="WATCHLIST">Watchlist</option>
                    <option value="SUSPECT">Suspect</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#44483E] mb-1">Badge / Ref ID</label>
                  <input
                    type="text"
                    value={enrollRef}
                    onChange={(e) => setEnrollRef(e.target.value)}
                    placeholder="e.g. BSF-9012"
                    className="w-full px-3.5 py-2 text-xs bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#44483E] mb-1">Notes / Description</label>
                <textarea
                  value={enrollNotes}
                  onChange={(e) => setEnrollNotes(e.target.value)}
                  rows={2}
                  placeholder="Operational clearance details..."
                  className="w-full px-3.5 py-2 text-xs bg-[#F8F9F6] border border-[#C4C8C0] rounded-xl text-[#1A1C19] placeholder-[#747970] focus:outline-hidden focus:border-[#5F7F24]"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#C4C8C0]/40">
                <button
                  type="button"
                  onClick={() => setIsEnrollOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-[#44483E] hover:text-[#1A1C19] rounded-full hover:bg-[#EEF1EC] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={enrollLoading}
                  className="px-5 py-2.5 bg-[#5F7F24] hover:bg-[#526F1E] disabled:opacity-50 text-white rounded-full text-xs font-semibold shadow-xs cursor-pointer"
                >
                  {enrollLoading ? 'Enrolling...' : 'Confirm Enrollment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Observation Details Modal */}
      {selectedRecord && (
        <div className="fixed inset-0 z-50 bg-black/40 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-[28px] max-w-md w-full overflow-hidden shadow-2xl border border-[#C4C8C0]/60">
            <div className="p-5 bg-[#EEF1EC] text-[#1A1C19] flex items-center justify-between border-b border-[#C4C8C0]/40">
              <h3 className="font-bold text-sm text-[#1A1C19]">Face Recognition Observation</h3>
              <button
                onClick={() => setSelectedRecord(null)}
                className="p-1.5 text-[#747970] hover:text-[#1A1C19] rounded-full hover:bg-black/5 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {selectedRecord.face_crop_url && (
                <div className="rounded-2xl overflow-hidden bg-[#F8F9F6] flex items-center justify-center max-h-48 border border-[#C4C8C0]/40">
                  <img
                    src={`${API_BASE}${selectedRecord.face_crop_url}`}
                    alt="Detected Face"
                    className="max-h-48 object-contain"
                  />
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 text-xs bg-[#F8F9F6] p-4 rounded-xl border border-[#C4C8C0]/40">
                <div>
                  <span className="text-[#747970] block text-[10px] uppercase font-semibold">Identity</span>
                  <span className="font-bold text-[#1A1C19] text-sm mt-0.5 block">{selectedRecord.identity_name}</span>
                </div>
                <div>
                  <span className="text-[#747970] block text-[10px] uppercase font-semibold">Status</span>
                  <span className="font-bold text-[#386A8F] text-sm mt-0.5 block">{selectedRecord.match_status}</span>
                </div>
                <div>
                  <span className="text-[#747970] block text-[10px] uppercase font-semibold">Confidence</span>
                  <span className="font-bold text-[#286B3A] text-sm mt-0.5 block">
                    {Math.round(selectedRecord.confidence * 100)}%
                  </span>
                </div>
                <div>
                  <span className="text-[#747970] block text-[10px] uppercase font-semibold">Track ID</span>
                  <span className="font-mono text-[#1A1C19] text-sm mt-0.5 block">
                    {selectedRecord.person_track_id ? `#${selectedRecord.person_track_id}` : 'N/A'}
                  </span>
                </div>
                <div className="col-span-2 pt-1 border-t border-[#C4C8C0]/30">
                  <span className="text-[#747970] block text-[10px] uppercase font-semibold">Observed At</span>
                  <span className="text-[#1A1C19] font-mono text-xs mt-0.5 block">{new Date(selectedRecord.timestamp).toLocaleString()}</span>
                </div>
              </div>
            </div>

            <div className="p-4 bg-[#EEF1EC] border-t border-[#C4C8C0]/40 flex justify-end">
              <button
                onClick={() => setSelectedRecord(null)}
                className="px-5 py-2 bg-white hover:bg-[#F8F9F6] text-[#1A1C19] rounded-full text-xs font-semibold border border-[#C4C8C0]/60 cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
