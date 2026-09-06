import axios from 'axios';
import type {
  Zone,
  ZoneCreateInput,
  ZoneUpdateInput,
  ZoneListResponse,
  RecentIntrusionEventsResponse,
} from '../types/zone';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const zoneApi = {
  listZones: async (params?: {
    camera_id?: string;
    enabled?: boolean;
    zone_type?: string;
  }): Promise<ZoneListResponse> => {
    const response = await client.get<ZoneListResponse>('/zones', { params });
    return response.data;
  },

  getZone: async (zoneId: string): Promise<Zone> => {
    const response = await client.get<Zone>(`/zones/${zoneId}`);
    return response.data;
  },

  createZone: async (data: ZoneCreateInput): Promise<Zone> => {
    const response = await client.post<Zone>('/zones', data);
    return response.data;
  },

  updateZone: async (zoneId: string, data: ZoneUpdateInput): Promise<Zone> => {
    const response = await client.patch<Zone>(`/zones/${zoneId}`, data);
    return response.data;
  },

  deleteZone: async (zoneId: string): Promise<void> => {
    await client.delete(`/zones/${zoneId}`);
  },

  getRecentEvents: async (params?: {
    camera_id?: string;
    zone_id?: string;
    event_type?: string;
    track_id?: number;
    limit?: number;
  }): Promise<RecentIntrusionEventsResponse> => {
    const response = await client.get<RecentIntrusionEventsResponse>('/zones/events/recent', {
      params,
    });
    return response.data;
  },
};
