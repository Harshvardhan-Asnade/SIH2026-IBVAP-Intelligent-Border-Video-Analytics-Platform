export interface Track {
  camera_id: string;
  track_id: number;
  object_type: string;
  confidence: number;
  bbox: [number, number, number, number];
  timestamp: string;
  frame_number: number;
  age: number;
  time_since_update: number;
  trajectory: [number, number][];
  state: 'NEW' | 'ACTIVE' | 'LOST' | 'EXPIRED';
  metadata?: Record<string, any>;
}

export interface RecentTracksResponse {
  total: number;
  items: Track[];
}

export interface CameraTrackingStatus {
  camera_id: string;
  tracker_type: string;
  active_tracks: number;
  total_tracks_created: number;
  tracks_expired: number;
  average_track_age: number;
  detections_processed: number;
  tracking_fps: number;
  avg_latency_ms: number;
  last_update_timestamp?: string | null;
}

export interface AllTrackingStatus {
  tracker_type: string;
  active_tracks_total: number;
  total_tracks_created: number;
  active_camera_trackers: number;
  cameras: CameraTrackingStatus[];
}
