import axios from 'axios';
import type {
  SecurityEvent,
  SecurityAlert,
  EventListResponse,
  AlertListResponse,
  EventSummary,
} from '../types/events';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const client = axios.create({
  baseURL: API_URL,
});

export const eventsApi = {
  async listEvents(params?: {
    status?: string;
    severity?: string;
    event_type?: string;
    source_type?: string;
    camera_id?: string;
    analysis_id?: string;
    page?: number;
    page_size?: number;
  }): Promise<EventListResponse> {
    const response = await client.get<EventListResponse>('/api/v1/events', { params });
    return response.data;
  },

  async getEvent(eventId: string): Promise<SecurityEvent> {
    const response = await client.get<SecurityEvent>(`/api/v1/events/${eventId}`);
    return response.data;
  },

  async acknowledgeEvent(eventId: string): Promise<SecurityEvent> {
    const response = await client.post<SecurityEvent>(`/api/v1/events/${eventId}/acknowledge`);
    return response.data;
  },

  async investigateEvent(eventId: string): Promise<SecurityEvent> {
    const response = await client.post<SecurityEvent>(`/api/v1/events/${eventId}/investigate`);
    return response.data;
  },

  async resolveEvent(eventId: string): Promise<SecurityEvent> {
    const response = await client.post<SecurityEvent>(`/api/v1/events/${eventId}/resolve`);
    return response.data;
  },

  async deleteEvent(eventId: string): Promise<void> {
    await client.delete(`/api/v1/events/${eventId}`);
  },

  async listAlerts(params?: {
    status?: string;
    severity?: string;
    page?: number;
    page_size?: number;
  }): Promise<AlertListResponse> {
    const response = await client.get<AlertListResponse>('/api/v1/alerts', { params });
    return response.data;
  },

  async getAlert(alertId: string): Promise<SecurityAlert> {
    const response = await client.get<SecurityAlert>(`/api/v1/alerts/${alertId}`);
    return response.data;
  },

  async acknowledgeAlert(alertId: string): Promise<SecurityAlert> {
    const response = await client.post<SecurityAlert>(`/api/v1/alerts/${alertId}/acknowledge`);
    return response.data;
  },

  async resolveAlert(alertId: string): Promise<SecurityAlert> {
    const response = await client.post<SecurityAlert>(`/api/v1/alerts/${alertId}/resolve`);
    return response.data;
  },

  async getSummary(): Promise<EventSummary> {
    const response = await client.get<EventSummary>('/api/v1/events/summary');
    return response.data;
  },

  getWebSocketUrl(): string {
    const wsBase = API_URL.replace(/^http/, 'ws');
    return `${wsBase}/api/v1/events/ws`;
  },
};
