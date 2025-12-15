// NIS Protocol v4.0 API Client
// Use port 8080 for NeuroLinux Metrics API (real system data)
// Dynamically determine API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    // In browser - use same hostname but port 8080
    const hostname = window.location.hostname;
    return `http://${hostname}:8080`;
  }
  return process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8080';
};
const API_BASE = getApiBase();

export interface Agent {
  id: string;
  name: string;
  type: string;
  status: 'active' | 'idle' | 'error' | 'offline';
  lastActive: string;
  metrics?: {
    cpu: number;
    memory: number;
    tasks: number;
  };
}

export interface Device {
  id: string;
  name: string;
  platform: string;
  status: 'online' | 'offline' | 'warning';
  ip: string;
  lastSeen: string;
  metrics?: {
    cpu: number;
    memory: number;
    disk: number;
    temperature: number;
  };
}

export interface SystemMetrics {
  cpu_usage: number;
  memory_usage: number;
  disk_usage: number;
  network_in: number;
  network_out: number;
  active_agents: number;
  total_agents: number;
  active_devices: number;
  total_devices: number;
  uptime: number;
}

export interface DashboardData {
  system: SystemMetrics;
  agents: Agent[];
  devices: Device[];
  recentActivity: {
    id: string;
    type: string;
    message: string;
    timestamp: string;
  }[];
}

class NISProtocolAPI {
  private baseUrl: string;

  constructor(baseUrl: string = API_BASE) {
    this.baseUrl = baseUrl;
  }

  async fetch<T>(endpoint: string, options?: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
    });

    if (!response.ok) {
      throw new Error(`API Error: ${response.status}`);
    }

    return response.json();
  }

  // Dashboard
  async getDashboard(): Promise<DashboardData> {
    try {
      return await this.fetch<DashboardData>('/v4/dashboard/complete');
    } catch {
      console.warn('Failed to fetch dashboard from API');
      // Return empty structure instead of mock
      return {
        system: {
          cpu_usage: 0, memory_usage: 0, disk_usage: 0,
          network_in: 0, network_out: 0, active_agents: 0,
          total_agents: 0, active_devices: 0, total_devices: 0, uptime: 0
        },
        agents: [],
        devices: [],
        recentActivity: []
      };
    }
  }

  // Agents
  async getAgents(): Promise<Agent[]> {
    try {
      return await this.fetch<Agent[]>('/v4/agents');
    } catch {
      console.warn('Failed to fetch agents from API');
      return [];
    }
  }

  async getAgent(id: string): Promise<Agent> {
    return this.fetch<Agent>(`/v4/agents/${id}`);
  }

  // Devices
  async getDevices(): Promise<Device[]> {
    try {
      return await this.fetch<Device[]>('/v4/devices');
    } catch {
      // Don't return mock data - let the UI handle the error state
      console.warn('Failed to fetch devices from API');
      return [];
    }
  }

  async getDevice(id: string): Promise<Device> {
    return this.fetch<Device>(`/v4/devices/${id}`);
  }

  // System
  async getSystemMetrics(): Promise<SystemMetrics> {
    try {
      return await this.fetch<SystemMetrics>('/v4/system/metrics');
    } catch {
      console.warn('Failed to fetch system metrics from API');
      return {
        cpu_usage: 0, memory_usage: 0, disk_usage: 0,
        network_in: 0, network_out: 0, active_agents: 0,
        total_agents: 0, active_devices: 0, total_devices: 0, uptime: 0
      };
    }
  }

  // Health check
  async healthCheck(): Promise<{ status: string; version: string }> {
    try {
      return await this.fetch('/health');
    } catch {
      return { status: 'disconnected', version: '4.0.0' };
    }
  }

}

export const api = new NISProtocolAPI();
export default api;
