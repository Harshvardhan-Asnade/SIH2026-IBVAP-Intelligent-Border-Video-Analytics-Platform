import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface PersonIdentity {
  id: string;
  display_name: string;
  category: 'AUTHORIZED_STAFF' | 'WATCHLIST' | 'SUSPECT' | 'VIP' | 'OFFICER';
  external_reference?: string | null;
  face_image_path?: string | null;
  face_image_url?: string | null;
  active: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PersonIdentityListResponse {
  items: PersonIdentity[];
  total: number;
}

export interface FaceRecognitionRecord {
  id: string;
  source_type: 'LIVE' | 'VIDEO_ANALYSIS';
  camera_id?: string | null;
  analysis_id?: string | null;
  person_track_id?: number | null;
  identity_id?: string | null;
  identity_name: string;
  match_status: 'KNOWN' | 'UNKNOWN' | 'LOW_CONFIDENCE';
  confidence: number;
  bbox?: number[] | null;
  face_crop_path?: string | null;
  face_crop_url?: string | null;
  timestamp: string;
  video_timestamp_sec?: number | null;
  created_at: string;
}

export interface FaceRecognitionListResponse {
  items: FaceRecognitionRecord[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface FaceRecognitionStats {
  total_scanned: number;
  known_matches: number;
  unknown_faces: number;
  low_confidence: number;
  enrolled_identities: number;
  latest_match?: FaceRecognitionRecord | null;
}

export const facesApi = {
  async listIdentities(params?: {
    category?: string;
    active_only?: boolean;
    search?: string;
  }): Promise<PersonIdentityListResponse> {
    const res = await axios.get<PersonIdentityListResponse>(`${API_BASE}/api/v1/identities`, { params });
    return res.data;
  },

  async enrollIdentity(formData: FormData): Promise<PersonIdentity> {
    const res = await axios.post<PersonIdentity>(`${API_BASE}/api/v1/identities/enroll`, formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return res.data;
  },

  async getIdentity(id: string): Promise<PersonIdentity> {
    const res = await axios.get<PersonIdentity>(`${API_BASE}/api/v1/identities/${id}`);
    return res.data;
  },

  async updateIdentity(id: string, payload: Partial<PersonIdentity>): Promise<PersonIdentity> {
    const res = await axios.patch<PersonIdentity>(`${API_BASE}/api/v1/identities/${id}`, payload);
    return res.data;
  },

  async deleteIdentity(id: string): Promise<void> {
    await axios.delete(`${API_BASE}/api/v1/identities/${id}`);
  },

  async listRecognitionRecords(params?: {
    match_status?: string;
    identity_id?: string;
    camera_id?: string;
    analysis_id?: string;
    source_type?: string;
    page?: number;
    page_size?: number;
  }): Promise<FaceRecognitionListResponse> {
    const res = await axios.get<FaceRecognitionListResponse>(`${API_BASE}/api/v1/face-recognition/records`, { params });
    return res.data;
  },

  async getStats(): Promise<FaceRecognitionStats> {
    const res = await axios.get<FaceRecognitionStats>(`${API_BASE}/api/v1/face-recognition/stats`);
    return res.data;
  },
};
