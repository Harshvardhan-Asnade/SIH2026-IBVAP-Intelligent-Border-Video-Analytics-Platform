import axios from 'axios';
import type {
  VideoAnalysisJob,
  VideoAnalysisConfig,
  VideoZone,
  VideoAnalysisResults,
  VideoAnalysisProgress,
  VideoAnalysisListResponse,
} from '../types/video_analysis';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: `${API_URL}/api/v1/video-analysis`,
});

export const videoAnalysisApi = {
  async uploadVideo(
    file: File,
    onUploadProgress?: (progressEvent: any) => void
  ): Promise<VideoAnalysisJob> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await client.post<VideoAnalysisJob>('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress,
    });
    return response.data;
  },

  async startAnalysis(
    analysisId: string,
    config?: VideoAnalysisConfig,
    zones?: VideoZone[]
  ): Promise<VideoAnalysisJob> {
    const response = await client.post<VideoAnalysisJob>(`/${analysisId}/start`, {
      configuration: config,
      zones: zones || [],
    });
    return response.data;
  },

  async cancelAnalysis(analysisId: string): Promise<VideoAnalysisJob> {
    const response = await client.post<VideoAnalysisJob>(`/${analysisId}/cancel`);
    return response.data;
  },

  async getAnalysis(analysisId: string): Promise<VideoAnalysisJob> {
    const response = await client.get<VideoAnalysisJob>(`/${analysisId}`);
    return response.data;
  },

  async getProgress(analysisId: string): Promise<VideoAnalysisProgress> {
    const response = await client.get<VideoAnalysisProgress>(`/${analysisId}/progress`);
    return response.data;
  },

  async getResults(analysisId: string): Promise<VideoAnalysisResults> {
    const response = await client.get<VideoAnalysisResults>(`/${analysisId}/results`);
    return response.data;
  },

  async listJobs(params?: {
    status_filter?: string;
    page?: number;
    page_size?: number;
  }): Promise<VideoAnalysisListResponse> {
    const response = await client.get<VideoAnalysisListResponse>('', { params });
    return response.data;
  },

  async deleteJob(analysisId: string): Promise<void> {
    await client.delete(`/${analysisId}`);
  },

  getVideoUrl(analysisId: string): string {
    return `${API_URL}/api/v1/video-analysis/${analysisId}/video`;
  },

  getThumbnailUrl(analysisId: string): string {
    return `${API_URL}/api/v1/video-analysis/${analysisId}/thumbnail`;
  },
};
