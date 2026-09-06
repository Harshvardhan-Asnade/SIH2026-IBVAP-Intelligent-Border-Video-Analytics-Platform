export type CameraStatus = 'ACTIVE' | 'INACTIVE' | 'ERROR' | 'DEACTIVATED';

export type CameraType = 'FIXED' | 'PTZ' | 'THERMAL' | 'DOME' | 'PANORAMIC';

export interface Camera {
  id: string;
  name: string;
  rtsp_url: string;
  location_lat?: number | null;
  location_lng?: number | null;
  location_description?: string | null;
  camera_type: string;
  status: CameraStatus;
  active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CameraCreateInput {
  name: string;
  rtsp_url: string;
  location_lat?: number | null;
  location_lng?: number | null;
  location_description?: string | null;
  camera_type?: string;
}

export interface CameraUpdateInput {
  name?: string;
  rtsp_url?: string;
  location_lat?: number | null;
  location_lng?: number | null;
  location_description?: string | null;
  camera_type?: string;
}

export interface CameraListResponse {
  items: Camera[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  code: string;
  message: string;
  details?: Record<string, any>;
}
