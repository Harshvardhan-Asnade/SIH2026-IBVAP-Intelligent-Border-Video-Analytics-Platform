export type StreamState = 'ACTIVE' | 'INACTIVE' | 'STARTING' | 'STOPPING' | 'ERROR' | 'RECONNECTING';

export interface StreamResolution {
  width: number;
  height: number;
}

export interface StreamStatus {
  camera_id: string;
  status: StreamState;
  fps: number;
  frames_received: number;
  resolution: StreamResolution;
  last_frame_timestamp?: string | null;
  reconnect_count: number;
  error_message?: string | null;
  uptime_seconds: number;
}

export interface StreamActionResponse {
  camera_id: string;
  status: string;
  message: string;
}

export interface AllStreamsStatusResponse {
  active_streams: number;
  streams: StreamStatus[];
}
