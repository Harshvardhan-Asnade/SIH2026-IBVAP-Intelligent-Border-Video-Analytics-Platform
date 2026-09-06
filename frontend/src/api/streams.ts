import axios from 'axios';
import type { StreamStatus, StreamActionResponse, AllStreamsStatusResponse } from '../types/stream';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const streamApi = {
  async startStream(cameraId: string): Promise<StreamActionResponse> {
    const response = await client.post<StreamActionResponse>(`/streams/${cameraId}/start`);
    return response.data;
  },

  async stopStream(cameraId: string): Promise<StreamActionResponse> {
    const response = await client.post<StreamActionResponse>(`/streams/${cameraId}/stop`);
    return response.data;
  },

  async restartStream(cameraId: string): Promise<StreamActionResponse> {
    const response = await client.post<StreamActionResponse>(`/streams/${cameraId}/restart`);
    return response.data;
  },

  async getStreamStatus(cameraId: string): Promise<StreamStatus> {
    const response = await client.get<StreamStatus>(`/streams/${cameraId}/status`);
    return response.data;
  },

  async getAllStreamStatuses(): Promise<AllStreamsStatusResponse> {
    const response = await client.get<AllStreamsStatusResponse>('/streams/status');
    return response.data;
  },

  getFrameUrl(cameraId: string): string {
    return `${API_URL}/api/v1/streams/${cameraId}/frame?t=${Date.now()}`;
  },
};
