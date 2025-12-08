/**
 * NeuroLinux API Service
 * Connects to NIS Hub and local vehicle
 */

import axios, { AxiosInstance } from 'axios';
import { io, Socket } from 'socket.io-client';

export interface VehicleTelemetry {
  speed: number;
  rpm: number;
  coolantTemp: number;
  fuelLevel: number;
  batteryVoltage: number;
  engineLoad: number;
  throttle: number;
  location?: {
    lat: number;
    lng: number;
    heading: number;
  };
  timestamp: string;
}

export interface MaintenanceAlert {
  component: string;
  severity: 'info' | 'warning' | 'critical';
  message: string;
  estimatedRemaining?: string;
  confidence: number;
  timestamp: string;
}

export interface VehicleStatus {
  connected: boolean;
  lastSeen: string;
  overallHealth: number;
  alerts: MaintenanceAlert[];
}

class NeuroLinuxAPI {
  private hubClient: AxiosInstance;
  private localClient: AxiosInstance | null = null;
  private socket: Socket | null = null;
  private deviceId: string = '';
  
  constructor() {
    // NIS Hub API
    this.hubClient = axios.create({
      baseURL: 'https://hub.neurolinux.io/api/v1',
      timeout: 10000,
    });
  }
  
  setAuthToken(token: string) {
    this.hubClient.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }
  
  setDeviceId(id: string) {
    this.deviceId = id;
  }
  
  // Connect to local vehicle when on same network
  connectLocal(ip: string, port: number = 8000) {
    this.localClient = axios.create({
      baseURL: `http://${ip}:${port}`,
      timeout: 5000,
    });
  }
  
  // WebSocket connection for real-time telemetry
  connectWebSocket(url: string, onTelemetry: (data: VehicleTelemetry) => void) {
    this.socket = io(url, {
      transports: ['websocket'],
      query: { deviceId: this.deviceId },
    });
    
    this.socket.on('connect', () => {
      console.log('WebSocket connected');
    });
    
    this.socket.on('telemetry', (data: VehicleTelemetry) => {
      onTelemetry(data);
    });
    
    this.socket.on('disconnect', () => {
      console.log('WebSocket disconnected');
    });
    
    return this.socket;
  }
  
  disconnectWebSocket() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
  }
  
  // Vehicle Status
  async getVehicleStatus(): Promise<VehicleStatus> {
    // Try local first, fall back to hub
    if (this.localClient) {
      try {
        const resp = await this.localClient.get('/status');
        return resp.data;
      } catch (e) {
        // Fall through to hub
      }
    }
    
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/status`);
    return resp.data;
  }
  
  // Telemetry
  async getLatestTelemetry(): Promise<VehicleTelemetry> {
    if (this.localClient) {
      try {
        const resp = await this.localClient.get('/telemetry/latest');
        return resp.data;
      } catch (e) {
        // Fall through
      }
    }
    
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/telemetry/latest`);
    return resp.data;
  }
  
  async getTelemetryHistory(hours: number = 24): Promise<VehicleTelemetry[]> {
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/telemetry/history`, {
      params: { hours },
    });
    return resp.data;
  }
  
  // Maintenance
  async getMaintenanceReport(): Promise<any> {
    if (this.localClient) {
      try {
        const resp = await this.localClient.get('/maintenance/report');
        return resp.data;
      } catch (e) {
        // Fall through
      }
    }
    
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/maintenance/report`);
    return resp.data;
  }
  
  async getAlerts(): Promise<MaintenanceAlert[]> {
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/alerts`);
    return resp.data.alerts;
  }
  
  // Location
  async getLocation(): Promise<{ lat: number; lng: number; heading: number }> {
    if (this.localClient) {
      try {
        const resp = await this.localClient.get('/gps/location');
        return resp.data;
      } catch (e) {
        // Fall through
      }
    }
    
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/location`);
    return resp.data;
  }
  
  async getLocationHistory(hours: number = 24): Promise<any[]> {
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/location/history`, {
      params: { hours },
    });
    return resp.data;
  }
  
  // Commands
  async sendCommand(command: string, params?: any): Promise<any> {
    const resp = await this.hubClient.post(`/vehicles/${this.deviceId}/commands`, {
      command,
      params,
    });
    return resp.data;
  }
  
  // Trips
  async getTrips(limit: number = 10): Promise<any[]> {
    const resp = await this.hubClient.get(`/vehicles/${this.deviceId}/trips`, {
      params: { limit },
    });
    return resp.data;
  }
}

export const api = new NeuroLinuxAPI();
export default api;
