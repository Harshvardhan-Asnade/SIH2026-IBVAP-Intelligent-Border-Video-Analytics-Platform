import axios from 'axios';
import type {
  Vehicle,
  VehicleDetail,
  VehicleSighting,
  VehicleListResponse,
  VehicleStats,
  VehicleFilterParams,
} from '../types/vehicle';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export const vehiclesApi = {
  async listVehicles(params?: VehicleFilterParams): Promise<VehicleListResponse> {
    const res = await axios.get<VehicleListResponse>(`${API_BASE}/api/v1/vehicles`, { params });
    return res.data;
  },

  async getVehicle(vehicleId: string): Promise<VehicleDetail> {
    const res = await axios.get<VehicleDetail>(`${API_BASE}/api/v1/vehicles/${vehicleId}`);
    return res.data;
  },

  async getVehicleHistory(vehicleId: string, limit: number = 100): Promise<VehicleSighting[]> {
    const res = await axios.get<VehicleSighting[]>(`${API_BASE}/api/v1/vehicles/${vehicleId}/history`, {
      params: { limit },
    });
    return res.data;
  },

  async getVehicleEvents(vehicleId: string, limit: number = 50): Promise<any[]> {
    const res = await axios.get<any[]>(`${API_BASE}/api/v1/vehicles/${vehicleId}/events`, {
      params: { limit },
    });
    return res.data;
  },

  async searchVehicles(query: string, limit: number = 10): Promise<Vehicle[]> {
    const res = await axios.get<Vehicle[]>(`${API_BASE}/api/v1/vehicles/search`, {
      params: { q: query, limit },
    });
    return res.data;
  },

  async updateVehicle(
    vehicleId: string,
    data: { status?: string; notes?: string; vehicle_type?: string }
  ): Promise<Vehicle> {
    const res = await axios.patch<Vehicle>(`${API_BASE}/api/v1/vehicles/${vehicleId}`, data);
    return res.data;
  },

  async deleteVehicle(vehicleId: string): Promise<void> {
    await axios.delete(`${API_BASE}/api/v1/vehicles/${vehicleId}`);
  },

  async getStats(): Promise<VehicleStats> {
    const res = await axios.get<VehicleStats>(`${API_BASE}/api/v1/vehicles/stats`);
    return res.data;
  },
};
