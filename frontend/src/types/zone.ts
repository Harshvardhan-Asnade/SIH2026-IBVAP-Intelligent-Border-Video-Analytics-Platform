export interface ZoneGeometry {
  type: 'polygon' | 'line';
  points: [number, number][];
}

export interface ZoneConfiguration {
  target_object_types: string[];
  direction: 'ANY' | 'A_TO_B' | 'B_TO_A';
  dwell_threshold_seconds: number;
}

export interface Zone {
  id: string;
  camera_id: string;
  name: string;
  zone_type: 'POLYGON' | 'LINE';
  geometry: ZoneGeometry;
  enabled: boolean;
  configuration: ZoneConfiguration;
  created_at: string;
  updated_at: string;
}

export interface ZoneCreateInput {
  camera_id: string;
  name: string;
  zone_type: 'POLYGON' | 'LINE';
  geometry: ZoneGeometry;
  enabled?: boolean;
  configuration?: Partial<ZoneConfiguration>;
}

export interface ZoneUpdateInput {
  name?: string;
  zone_type?: 'POLYGON' | 'LINE';
  geometry?: ZoneGeometry;
  enabled?: boolean;
  configuration?: Partial<ZoneConfiguration>;
}

export interface ZoneListResponse {
  total: number;
  items: Zone[];
}

export type IntrusionEventType = 'ZONE_ENTRY' | 'ZONE_EXIT' | 'ZONE_DWELL' | 'LINE_CROSSING';

export interface IntrusionEvent {
  id: string;
  camera_id: string;
  zone_id: string;
  zone_name: string;
  track_id: number;
  object_type: string;
  event_type: IntrusionEventType;
  timestamp: string;
  position: [number, number];
  dwell_duration_seconds: number;
  metadata?: Record<string, any>;
}

export interface RecentIntrusionEventsResponse {
  total: number;
  items: IntrusionEvent[];
}
