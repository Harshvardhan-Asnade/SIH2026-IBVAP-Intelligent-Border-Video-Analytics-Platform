import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface BehaviorRule {
  rule_id: string;
  name: string;
  rule_type: string;
  description: string;
  enabled: boolean;
  severity: string;
  parameters: Record<string, any>;
}

export interface BehaviorObservation {
  id: string;
  rule_id: string;
  rule_type: string;
  camera_id?: string | null;
  analysis_id?: string | null;
  track_id: number;
  object_type: string;
  zone_id?: string | null;
  zone_name?: string | null;
  confidence?: number;
  reason?: string;
  explanation: string;
  timestamp: string;
  position: [number, number];
  video_timestamp_sec?: number | null;
  metadata: Record<string, any>;
}

export interface BehaviorStats {
  metrics: {
    total_observations: number;
    loitering_count: number;
    repeated_entry_count: number;
    direction_violation_count: number;
    rapid_movement_count: number;
    restricted_zone_count?: number;
  };
  recent_observations: BehaviorObservation[];
}

export const behaviorApi = {
  async getRules(): Promise<BehaviorRule[]> {
    const res = await axios.get<BehaviorRule[]>(`${API_BASE}/api/v1/behavior/rules`);
    return res.data;
  },

  async updateRule(
    ruleId: string,
    data: {
      enabled?: boolean;
      severity?: string;
      parameters?: Record<string, any>;
    }
  ): Promise<BehaviorRule> {
    const res = await axios.put<BehaviorRule>(`${API_BASE}/api/v1/behavior/rules/${ruleId}`, data);
    return res.data;
  },

  async getStats(): Promise<BehaviorStats> {
    const res = await axios.get<BehaviorStats>(`${API_BASE}/api/v1/behavior/stats`);
    return res.data;
  },

  async getEvents(params?: {
    camera_id?: string;
    event_type?: string;
    limit?: number;
  }): Promise<any[]> {
    const res = await axios.get<any[]>(`${API_BASE}/api/v1/behavior/events`, { params });
    return res.data;
  },
};
