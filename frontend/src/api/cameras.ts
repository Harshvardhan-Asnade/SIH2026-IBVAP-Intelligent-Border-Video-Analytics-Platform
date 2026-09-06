import axios from 'axios';
import type { Camera, CameraCreateInput, CameraUpdateInput, CameraListResponse } from '../types/camera';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const cameraApi = {
  async listCameras(params?: {
    status?: string;
    active?: boolean;
    search?: string;
    page?: number;
    page_size?: number;
  }): Promise<CameraListResponse> {
    const response = await client.get<CameraListResponse>('/cameras', { params });
    return response.data;
  },

  async getCamera(id: string): Promise<Camera> {
    const response = await client.get<Camera>(`/cameras/${id}`);
    return response.data;
  },

  async createCamera(data: CameraCreateInput): Promise<Camera> {
    const response = await client.post<Camera>('/cameras', data);
    return response.data;
  },

  async updateCamera(id: string, data: CameraUpdateInput): Promise<Camera> {
    const response = await client.patch<Camera>(`/cameras/${id}`, data);
    return response.data;
  },

  async deactivateCamera(id: string): Promise<Camera> {
    const response = await client.post<Camera>(`/cameras/${id}/deactivate`);
    return response.data;
  },

  async activateCamera(id: string): Promise<Camera> {
    const response = await client.post<Camera>(`/cameras/${id}/activate`);
    return response.data;
  },

  async deleteCamera(id: string): Promise<void> {
    await client.delete(`/cameras/${id}`);
  },
};
