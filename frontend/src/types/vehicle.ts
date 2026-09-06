export interface VehicleSighting {
  id: string;
  vehicle_id: string;
  source_type: 'LIVE' | 'VIDEO_ANALYSIS';
  camera_id?: string | null;
  analysis_id?: string | null;
  track_id?: number | null;
  plate_number?: string | null;
  plate_confidence?: number | null;
  vehicle_type: string;
  bbox?: number[] | null;
  crop_path?: string | null;
  timestamp: string;
  video_timestamp_sec?: number | null;
  created_at: string;
}

export interface Vehicle {
  id: string;
  plate_number?: string | null;
  plate_confidence?: number | null;
  vehicle_type: string;
  camera_id?: string | null;
  analysis_id?: string | null;
  status: 'ACTIVE' | 'EXITED' | 'FLAGGED';
  first_seen: string;
  last_seen: string;
  last_bbox?: number[] | null;
  last_track_id?: number | null;
  crop_path?: string | null;
  total_sightings: number;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface VehicleDetail extends Vehicle {
  sightings: VehicleSighting[];
  recent_events: Array<{
    id: string;
    event_type: string;
    severity: string;
    status: string;
    description: string;
    timestamp: string | null;
    camera_id?: string | null;
    zone_name?: string | null;
  }>;
  recent_anpr: Array<{
    id: string;
    plate_text: string;
    confidence: number;
    timestamp: string | null;
    camera_id?: string | null;
    crop_path?: string | null;
  }>;
}

export interface VehicleListResponse {
  items: Vehicle[];
  total: number;
  page: number;
  page_size: number;
}

export interface VehicleStats {
  total_vehicles: number;
  active_vehicles: number;
  identified_with_plate: number;
  total_sightings: number;
  by_type: Record<string, number>;
}

export interface VehicleFilterParams {
  plate_number?: string;
  vehicle_type?: string;
  camera_id?: string;
  status?: string;
  start_time?: string;
  end_time?: string;
  page?: number;
  page_size?: number;
}
