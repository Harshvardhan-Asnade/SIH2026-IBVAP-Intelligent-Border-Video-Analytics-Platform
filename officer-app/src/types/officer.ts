export type IncidentSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
export type IncidentStatus = 'NEW' | 'ACKNOWLEDGED' | 'RESPONDING' | 'ESCALATED' | 'RESOLVED';

export interface IncidentAuditLog {
  id: string;
  incident_id: string;
  actor_id: string;
  action: string;
  notes: string | null;
  timestamp: string;
  extra_data?: Record<string, any> | null;
}

export interface OfficerIncident {
  id: string;
  event_id: string;
  alert_id?: string | null;
  event_type: string;
  source_type: string;
  severity: IncidentSeverity;
  status: IncidentStatus;
  object_type: string;
  track_id?: number | null;
  camera_id?: string | null;
  camera_name?: string | null;
  zone_id?: string | null;
  zone_name?: string | null;
  timestamp: string;
  confidence?: number | null;
  reason?: string | null;
  explanation?: string | null;
  description: string;
  evidence_url?: string | null;
  snapshot_path?: string | null;
  plate_number?: string | null;
  vehicle_id?: string | null;
  assigned_to?: string | null;
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  response_started_at?: string | null;
  escalated_by?: string | null;
  escalated_to?: string | null;
  escalated_at?: string | null;
  escalation_reason?: string | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  resolution_notes?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export interface OfficerIncidentDetail extends OfficerIncident {
  timeline: IncidentAuditLog[];
}

export interface OfficerIncidentListResponse {
  items: OfficerIncident[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface IncidentStats {
  total_active: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  unacknowledged_count: number;
  responding_count: number;
  escalated_count: number;
}
