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

  // Mock data for development
  private getMockDashboard(): DashboardData {
    return {
      system: this.getMockMetrics(),
      agents: this.getMockAgents(),
      devices: this.getMockDevices(),
      recentActivity: [
        { id: '1', type: 'agent', message: 'Vision Agent processed 150 frames', timestamp: new Date().toISOString() },
        { id: '2', type: 'device', message: 'Pi5-Robot-01 connected', timestamp: new Date(Date.now() - 60000).toISOString() },
        { id: '3', type: 'system', message: 'Autonomous evolution cycle completed', timestamp: new Date(Date.now() - 120000).toISOString() },
        { id: '4', type: 'agent', message: 'Robotics Agent calibrated motors', timestamp: new Date(Date.now() - 180000).toISOString() },
      ],
    };
  }

  private getMockMetrics(): SystemMetrics {
    return {
      cpu_usage: Math.floor(Math.random() * 30) + 15,
      memory_usage: Math.floor(Math.random() * 40) + 30,
      disk_usage: 45,
      network_in: Math.floor(Math.random() * 100),
      network_out: Math.floor(Math.random() * 50),
      active_agents: 3,
      total_agents: 5,
      active_devices: 2,
      total_devices: 4,
      uptime: 86400,
    };
  }

  private getMockAgents(): Agent[] {
    return [
      { id: '1', name: 'Robotics Agent', type: 'embodiment', status: 'active', lastActive: new Date().toISOString(), metrics: { cpu: 25, memory: 512, tasks: 12 } },
      { id: '2', name: 'Vision Agent', type: 'embodiment', status: 'active', lastActive: new Date().toISOString(), metrics: { cpu: 45, memory: 1024, tasks: 150 } },
      { id: '3', name: 'Data Collector', type: 'embodiment', status: 'active', lastActive: new Date().toISOString(), metrics: { cpu: 10, memory: 256, tasks: 76000 } },
      { id: '4', name: 'Reasoning Agent', type: 'cognitive', status: 'idle', lastActive: new Date(Date.now() - 300000).toISOString(), metrics: { cpu: 5, memory: 128, tasks: 0 } },
      { id: '5', name: 'Memory Agent', type: 'cognitive', status: 'active', lastActive: new Date().toISOString(), metrics: { cpu: 15, memory: 2048, tasks: 8 } },
    ];
  }

  private getMockDevices(): Device[] {
    return [
      { id: '1', name: 'Pi5-Robot-01', platform: 'raspberrypi5', status: 'online', ip: '192.168.1.101', lastSeen: new Date().toISOString(), metrics: { cpu: 35, memory: 60, disk: 45, temperature: 52 } },
      { id: '2', name: 'Pi5-Drone-02', platform: 'raspberrypi5', status: 'online', ip: '192.168.1.102', lastSeen: new Date().toISOString(), metrics: { cpu: 55, memory: 70, disk: 30, temperature: 58 } },
      { id: '3', name: 'Jetson-Vision-01', platform: 'jetson-orin-nano', status: 'offline', ip: '192.168.1.103', lastSeen: new Date(Date.now() - 3600000).toISOString(), metrics: { cpu: 0, memory: 0, disk: 50, temperature: 35 } },
      { id: '4', name: 'Edge-Server-01', platform: 'x86-64', status: 'warning', ip: '192.168.1.104', lastSeen: new Date().toISOString(), metrics: { cpu: 85, memory: 90, disk: 75, temperature: 68 } },
    ];
  }
}

export const api = new NISProtocolAPI();
export default api;
