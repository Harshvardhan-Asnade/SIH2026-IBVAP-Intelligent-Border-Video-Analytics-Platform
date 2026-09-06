export type EventStatus = 'NEW' | 'ACKNOWLEDGED' | 'INVESTIGATING' | 'RESOLVED';
export type AlertStatus = 'NEW' | 'ACKNOWLEDGED' | 'RESOLVED';
export type EventSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type EventSourceType = 'LIVE' | 'VIDEO_ANALYSIS';

export interface SecurityEvent {
  id: string;
  event_type: string;
  source_type: EventSourceType;
  camera_id?: string | null;
  analysis_id?: string | null;
  zone_id?: string | null;
  zone_name?: string | null;
  track_id?: number | null;
  object_type: string;
  timestamp: string;
  video_timestamp_sec?: number | null;
  severity: EventSeverity;
  status: EventStatus;
  description: string;
  extra_data?: Record<string, any> | null;
  created_at: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
}

export interface SecurityAlert {
  id: string;
  event_id: string;
  severity: EventSeverity;
  status: AlertStatus;
  title: string;
  message: string;
  created_at: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  event?: SecurityEvent | null;
}

export interface EventListResponse {
  items: SecurityEvent[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AlertListResponse {
  items: SecurityAlert[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EventSummary {
  total_events: number;
  unresolved_alerts: number;
  by_severity: Record<string, number>;
  by_status: Record<string, number>;
  by_source: Record<string, number>;
}

export interface WebSocketAlertMessage {
  type: 'NEW_ALERT';
  alert: {
    id: string;
    event_id: string;
    severity: EventSeverity;
    status: AlertStatus;
    title: string;
    message: string;
    created_at?: string | null;
  };
  event: {
    id: string;
    event_type: string;
    source_type: EventSourceType;
    camera_id?: string | null;
    analysis_id?: string | null;
    zone_name?: string | null;
    track_id?: number | null;
    object_type: string;
    severity: EventSeverity;
    status: EventStatus;
    description: string;
    timestamp?: string | null;
    video_timestamp_sec?: number | null;
  };
}
