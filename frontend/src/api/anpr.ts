import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface ANPRRecord {
  id: string;
  source_type: 'LIVE' | 'VIDEO_ANALYSIS';
  camera_id?: string | null;
  analysis_id?: string | null;
  vehicle_track_id?: number | null;
  vehicle_type: string;
  plate_text: string;
  raw_text?: string | null;
  confidence: number;
  bbox?: number[] | null;
  crop_path?: string | null;
  crop_url?: string | null;
  timestamp: string;
  video_timestamp_sec?: number | null;
  created_at: string;
}

export interface ANPRListResponse {
  items: ANPRRecord[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ANPRStats {
  total_records: number;
  high_confidence_records: number;
  medium_low_confidence_records: number;
  unique_plates: number;
  latest_record?: ANPRRecord | null;
}

export const anprApi = {
  async listRecords(params?: {
    plate_text?: string;
    camera_id?: string;
    analysis_id?: string;
    source_type?: string;
    min_confidence?: number;
    page?: number;
    page_size?: number;
  }): Promise<ANPRListResponse> {
    const res = await axios.get<ANPRListResponse>(`${API_BASE}/api/v1/anpr/records`, { params });
    return res.data;
  },

  async getRecord(recordId: string): Promise<ANPRRecord> {
    const res = await axios.get<ANPRRecord>(`${API_BASE}/api/v1/anpr/records/${recordId}`);
    return res.data;
  },

  async getStats(): Promise<ANPRStats> {
    const res = await axios.get<ANPRStats>(`${API_BASE}/api/v1/anpr/stats`);
    return res.data;
  },

  async deleteRecord(recordId: string): Promise<void> {
    await axios.delete(`${API_BASE}/api/v1/anpr/records/${recordId}`);
  },
};
