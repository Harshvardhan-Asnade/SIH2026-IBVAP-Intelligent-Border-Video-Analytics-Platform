import axios from 'axios';
import type {
  AIStatusResponse,
  CameraAIStatus,
  AIActionResponse,
  RecentDetectionsResponse,
} from '../types/ai';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const aiApi = {
  async getAIStatus(): Promise<AIStatusResponse> {
    const response = await client.get<AIStatusResponse>('/ai/status');
    return response.data;
  },

  async getCameraAIStatus(cameraId: string): Promise<CameraAIStatus> {
    const response = await client.get<CameraAIStatus>(`/ai/status/${cameraId}`);
    return response.data;
  },

  async startCameraAI(cameraId: string): Promise<AIActionResponse> {
    const response = await client.post<AIActionResponse>(`/ai/${cameraId}/start`);
    return response.data;
  },

  async stopCameraAI(cameraId: string): Promise<AIActionResponse> {
    const response = await client.post<AIActionResponse>(`/ai/${cameraId}/stop`);
    return response.data;
  },

  async getRecentDetections(params?: {
    camera_id?: string;
    object_type?: string;
    limit?: number;
  }): Promise<RecentDetectionsResponse> {
    const response = await client.get<RecentDetectionsResponse>('/detections/recent', { params });
    return response.data;
  },
};
