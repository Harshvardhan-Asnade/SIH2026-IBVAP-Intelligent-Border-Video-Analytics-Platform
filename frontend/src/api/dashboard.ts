import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface CameraKPI {
  total: number;
  active: number;
  inactive: number;
  deactivated: number;
}

export interface StreamKPI {
  active_streams: number;
  total_frames_received: number;
  avg_fps: number;
}

export interface AIKPI {
  status: string;
  model_name: string;
  active_profile?: string;
  profile_display_name?: string;
  active_workers: number;
  total_detections: number;
}

export interface AlertKPI {
  unresolved: number;
  new: number;
  high_critical: number;
}

export interface InvestigationKPI {
  total_jobs: number;
  completed: number;
  processing: number;
}

export interface DashboardKPIResponse {
  timestamp: string;
  cameras: CameraKPI;
  streams: StreamKPI;
  ai: AIKPI;
  alerts: AlertKPI;
  investigations: InvestigationKPI;
  total_events: number;
}

export interface DashboardActivityItem {
  id: string;
  item_type: string;
  title: string;
  description: string;
  severity: string;
  status: string;
  source_type: string;
  source_name?: string | null;
  timestamp: string;
  action_target_id?: string | null;
}

export interface DashboardActivityResponse {
  items: DashboardActivityItem[];
  total: number;
}

export interface DashboardMapCamera {
  id: string;
  name: string;
  location_description?: string | null;
  location_lat?: number | null;
  location_lng?: number | null;
  camera_type: string;
  status: string;
  is_streaming: boolean;
  ai_active: boolean;
  recent_threat_level: string;
  active_alerts_count: number;
}

export interface DashboardMapResponse {
  cameras: DashboardMapCamera[];
  total: number;
}

export const dashboardApi = {
  getKPIs: async (): Promise<DashboardKPIResponse> => {
    const res = await axios.get<DashboardKPIResponse>(`${API_BASE}/api/v1/dashboard/kpi`);
    return res.data;
  },

  getActivity: async (limit: number = 25): Promise<DashboardActivityResponse> => {
    const res = await axios.get<DashboardActivityResponse>(`${API_BASE}/api/v1/dashboard/activity`, {
      params: { limit },
    });
    return res.data;
  },

  getMap: async (): Promise<DashboardMapResponse> => {
    const res = await axios.get<DashboardMapResponse>(`${API_BASE}/api/v1/dashboard/map`);
    return res.data;
  },
};
