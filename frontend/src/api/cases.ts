import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface CaseEvidenceItem {
  id: string;
  case_id: string;
  event_id?: string | null;
  evidence_type: string;
  title: string;
  description?: string | null;
  file_path?: string | null;
  file_url?: string | null;
  file_size_bytes?: number;
  mime_type?: string | null;
  sha256_checksum?: string | null;
  metadata_json?: Record<string, any> | null;
  captured_at: string;
  created_at: string;
}

export interface InvestigationCase {
  id: string;
  case_number: string;
  title: string;
  description: string;
  status: 'OPEN' | 'INVESTIGATING' | 'PENDING_REVIEW' | 'CLOSED';
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  lead_investigator?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  closed_at?: string | null;
  events_count: number;
  evidence_count: number;
  events?: any[];
  evidence_items?: CaseEvidenceItem[];
}

export interface CaseListResponse {
  items: InvestigationCase[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface IntegrityVerificationResult {
  evidence_id: string;
  title: string;
  status: 'VERIFIED' | 'INTEGRITY_VIOLATION' | 'FILE_NOT_FOUND';
  is_valid: boolean;
  expected_sha256?: string | null;
  computed_sha256?: string | null;
  file_size_bytes?: number;
  verified_at?: string;
  message: string;
}

export const casesApi = {
  async listCases(params?: {
    status?: string;
    priority?: string;
    search?: string;
    page?: number;
    page_size?: number;
  }): Promise<CaseListResponse> {
    const res = await axios.get<CaseListResponse>(`${API_BASE}/api/v1/cases`, { params });
    return res.data;
  },

  async getCase(caseId: string): Promise<InvestigationCase> {
    const res = await axios.get<InvestigationCase>(`${API_BASE}/api/v1/cases/${caseId}`);
    return res.data;
  },

  async createCase(payload: {
    title: string;
    description?: string;
    priority?: string;
    lead_investigator?: string;
    notes?: string;
    initial_event_ids?: string[];
  }): Promise<InvestigationCase> {
    const res = await axios.post<InvestigationCase>(`${API_BASE}/api/v1/cases`, payload);
    return res.data;
  },

  async updateCase(
    caseId: string,
    payload: {
      title?: string;
      description?: string;
      status?: string;
      priority?: string;
      lead_investigator?: string;
      notes?: string;
    }
  ): Promise<InvestigationCase> {
    const res = await axios.patch<InvestigationCase>(`${API_BASE}/api/v1/cases/${caseId}`, payload);
    return res.data;
  },

  async linkEvent(caseId: string, eventId: string): Promise<InvestigationCase> {
    const res = await axios.post<InvestigationCase>(`${API_BASE}/api/v1/cases/${caseId}/events`, {
      event_id: eventId,
    });
    return res.data;
  },

  async unlinkEvent(caseId: string, eventId: string): Promise<InvestigationCase> {
    const res = await axios.delete<InvestigationCase>(`${API_BASE}/api/v1/cases/${caseId}/events/${eventId}`);
    return res.data;
  },

  async uploadEvidence(caseId: string, formData: FormData): Promise<CaseEvidenceItem> {
    const res = await axios.post<CaseEvidenceItem>(
      `${API_BASE}/api/v1/cases/${caseId}/evidence`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    );
    return res.data;
  },

  async verifyEvidence(caseId: string, evidenceId: string): Promise<IntegrityVerificationResult> {
    const res = await axios.get<IntegrityVerificationResult>(
      `${API_BASE}/api/v1/cases/${caseId}/evidence/${evidenceId}/verify`
    );
    return res.data;
  },

  async getReport(caseId: string): Promise<any> {
    const res = await axios.get(`${API_BASE}/api/v1/cases/${caseId}/report`);
    return res.data;
  },

  getHtmlReportUrl(caseId: string): string {
    return `${API_BASE}/api/v1/cases/${caseId}/report/html`;
  },

  getCsvExportUrl(caseId: string): string {
    return `${API_BASE}/api/v1/cases/${caseId}/export/csv`;
  },

  async getHistoricalAnalytics(): Promise<any> {
    const res = await axios.get(`${API_BASE}/api/v1/cases/analytics/historical`);
    return res.data;
  },
};
