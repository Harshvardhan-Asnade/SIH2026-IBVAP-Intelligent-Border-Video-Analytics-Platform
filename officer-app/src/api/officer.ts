import axios from 'axios';
import type {
  OfficerIncident,
  OfficerIncidentDetail,
  OfficerIncidentListResponse,
  IncidentStats,
  IncidentAuditLog,
} from '../types/officer';

const api = axios.create({
  baseURL: '/api/v1/officer',
  timeout: 10000,
});

export const fetchIncidents = async (params?: {
  status?: string;
  severity?: string;
  camera_id?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}): Promise<OfficerIncidentListResponse> => {
  const res = await api.get<OfficerIncidentListResponse>('/incidents', { params });
  return res.data;
};

export const fetchIncidentStats = async (): Promise<IncidentStats> => {
  const res = await api.get<IncidentStats>('/incidents/stats');
  return res.data;
};

export const fetchIncidentDetail = async (incidentId: string): Promise<OfficerIncidentDetail> => {
  const res = await api.get<OfficerIncidentDetail>(`/incidents/${incidentId}`);
  return res.data;
};

export const acknowledgeIncident = async (
  incidentId: string,
  officerName: string,
  notes?: string
): Promise<OfficerIncident> => {
  const res = await api.post<OfficerIncident>(`/incidents/${incidentId}/acknowledge`, {
    officer_name: officerName,
    notes,
  });
  return res.data;
};

export const respondIncident = async (
  incidentId: string,
  officerName: string,
  unitId?: string,
  notes?: string
): Promise<OfficerIncident> => {
  const res = await api.post<OfficerIncident>(`/incidents/${incidentId}/respond`, {
    officer_name: officerName,
    unit_id: unitId,
    notes,
  });
  return res.data;
};

export const assignIncident = async (
  incidentId: string,
  assignedTo: string,
  officerName: string,
  notes?: string
): Promise<OfficerIncident> => {
  const res = await api.post<OfficerIncident>(`/incidents/${incidentId}/assign`, {
    assigned_to: assignedTo,
    officer_name: officerName,
    notes,
  });
  return res.data;
};

export const escalateIncident = async (
  incidentId: string,
  officerName: string,
  escalatedTo: string,
  reason: string
): Promise<OfficerIncident> => {
  const res = await api.post<OfficerIncident>(`/incidents/${incidentId}/escalate`, {
    officer_name: officerName,
    escalated_to: escalatedTo,
    reason,
  });
  return res.data;
};

export const resolveIncident = async (
  incidentId: string,
  officerName: string,
  resolutionSummary: string
): Promise<OfficerIncident> => {
  const res = await api.post<OfficerIncident>(`/incidents/${incidentId}/resolve`, {
    officer_name: officerName,
    resolution_summary: resolutionSummary,
  });
  return res.data;
};

export const addIncidentComment = async (
  incidentId: string,
  officerName: string,
  comment: string
): Promise<IncidentAuditLog> => {
  const res = await api.post<IncidentAuditLog>(`/incidents/${incidentId}/comment`, {
    officer_name: officerName,
    comment,
  });
  return res.data;
};

export const fetchTimeline = async (incidentId: string): Promise<IncidentAuditLog[]> => {
  const res = await api.get<IncidentAuditLog[]>(`/incidents/${incidentId}/timeline`);
  return res.data;
};
