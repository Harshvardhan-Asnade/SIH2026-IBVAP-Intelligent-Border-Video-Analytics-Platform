export type VideoAnalysisStatus = 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED' | 'CANCELLED';

export interface VideoAnalysisConfig {
  detect_person: boolean;
  detect_vehicle: boolean;
  enable_tracking: boolean;
  enable_zones: boolean;
  confidence_threshold?: number;
  frame_stride?: number;
  batch_size?: number;
  device?: string;
  ai_profile?: 'LIVE_SURVEILLANCE' | 'FORENSIC_HIGH_ACCURACY';
  model_variant?: string;
}

export interface VideoZone {
  id?: string;
  name: string;
  zone_type: 'POLYGON' | 'LINE';
  points: [number, number][]; // Coordinates in original video pixels
  enabled: boolean;
  target_object_types: string[];
  direction?: 'ANY' | 'A_TO_B' | 'B_TO_A';
  dwell_threshold_seconds?: number;
}

export interface VideoAnalysisJob {
  id: string;
  filename: string;
  status: VideoAnalysisStatus;
  file_size_bytes: number;
  mime_type?: string;
  width?: number;
  height?: number;
  source_fps?: number;
  frame_count?: number;
  duration_seconds?: number;
  processed_frames: number;
  progress_percent: number;
  detections_count: number;
  tracks_count: number;
  intrusion_events_count: number;
  persons_detected: number;
  vehicles_detected: number;
  processing_time_seconds: number;
  avg_inference_fps: number;
  error_message?: string | null;
  configuration?: Record<string, any> | null;
  zones?: VideoZone[] | null;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface TimelineEvent {
  timestamp_sec: number;
  timestamp_formatted: string;
  event_type: 'DETECTION' | 'ZONE_ENTRY' | 'ZONE_DWELL' | 'ZONE_EXIT' | 'LINE_CROSSING' | 'LOITERING' | 'ANPR' | 'FACE_RECOGNITION' | string;
  category?: 'SECURITY' | 'INTELLIGENCE' | 'TELEMETRY' | string;
  track_id?: number | null;
  object_type: string;
  zone_name?: string | null;
  description: string;
}

export interface VideoAnalysisResults {
  job_id: string;
  filename: string;
  status: VideoAnalysisStatus;
  duration_seconds: number;
  processing_time_seconds: number;
  avg_inference_fps: number;
  source_fps?: number;
  processing_fps?: number;
  realtime_factor?: number;
  device?: string;
  model_variant?: string;
  ai_profile?: 'LIVE_SURVEILLANCE' | 'FORENSIC_HIGH_ACCURACY' | string;
  profile_display_name?: string;
  model_name?: string;
  total_frames: number;
  processed_frames: number;
  persons_detected: number;
  vehicles_detected: number;
  total_detections: number;
  unique_tracks: number;
  intrusion_events: number;
  security_events_count?: number;
  intelligence_events_count?: number;
  telemetry_count?: number;
  timeline: TimelineEvent[];
  video_url: string;
  thumbnail_url: string;
}

export interface VideoAnalysisProgress {
  id: string;
  filename: string;
  status: VideoAnalysisStatus;
  progress_percent: number;
  frames_total: number;
  frames_processed: number;
  detections_count: number;
  tracks_count: number;
  intrusion_events_count: number;
  current_fps?: number;
  elapsed_seconds?: number;
}

export interface VideoAnalysisListResponse {
  items: VideoAnalysisJob[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
