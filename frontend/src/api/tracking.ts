import axios from 'axios';
import type {
  AllTrackingStatus,
  CameraTrackingStatus,
  RecentTracksResponse,
} from '../types/tracking';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const trackingApi = {
  async getTrackingStatus(): Promise<AllTrackingStatus> {
    const response = await client.get<AllTrackingStatus>('/tracking/status');
    return response.data;
  },

  async getCameraTrackingStatus(cameraId: string): Promise<CameraTrackingStatus> {
    const response = await client.get<CameraTrackingStatus>(`/tracking/status/${cameraId}`);
    return response.data;
  },

  async getRecentTracks(params?: {
    camera_id?: string;
    object_type?: string;
    track_id?: number;
    limit?: number;
  }): Promise<RecentTracksResponse> {
    const response = await client.get<RecentTracksResponse>('/tracking/recent', { params });
    return response.data;
  },
};
