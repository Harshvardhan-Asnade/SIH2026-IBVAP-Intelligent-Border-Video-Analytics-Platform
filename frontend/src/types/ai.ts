export interface Detection {
  camera_id: string;
  timestamp: string;
  frame_number: number;
  object_type: string;
  confidence: number;
  bbox: [number, number, number, number];
  track_id?: number | null;
  metadata?: Record<string, any>;
}

export interface RecentDetectionsResponse {
  total: number;
  items: Detection[];
}

export interface AIStatusResponse {
  status: 'READY' | 'ERROR' | 'UNINITIALIZED' | 'DEGRADED';
  model_name: string;
  detector_type: string;
  device: string;
  confidence_threshold: number;
  active_workers: number;
  total_frames_inferred: number;
  total_detections_count: number;
  error_message?: string | null;
  active_profile?: 'LIVE_SURVEILLANCE' | 'FORENSIC_HIGH_ACCURACY' | string;
  profile_display_name?: string;
}

export interface AIProfileInfo {
  profile: 'LIVE_SURVEILLANCE' | 'FORENSIC_HIGH_ACCURACY';
  display_name: string;
  model_name: string;
  model_file: string;
  purpose: string;
  recommended_for: string[];
}

export interface CameraAIStatus {
  camera_id: string;
  ai_status: 'ACTIVE' | 'INACTIVE' | 'ERROR' | 'STOPPED';
  frames_received: number;
  frames_inferred: number;
  detections_count: number;
  inference_fps: number;
  avg_latency_ms: number;
  last_inference_timestamp?: string | null;
  error_message?: string | null;
  uptime_seconds: number;
}

export interface AIActionResponse {
  camera_id: string;
  status: string;
  message: string;
}
