// NeuroLinux API Client
// Agent API (port 8085) is the primary interface - always available
// Hardware API (port 8080) is secondary - may be unavailable
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    const hostname = window.location.hostname;
    return `http://${hostname}:8085`; // Agent API - primary
  }
  return process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8085';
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

  // Dashboard — uses Agent API /system for real Pi data
  async getDashboard(): Promise<DashboardData> {
    try {
      const sys = await this.fetch<{
        cpu_pct: number;
        mem_pct: number;
        disk_pct: number;
        disk: string;
        temp: string;
        temp_c: number;
        uptime: string;
        uptime_sec: number;
        hostname: string;
        xarm: { detected: boolean; port: string; simulation: boolean };
        camera: { detected: boolean };
        services: Record<string, string>;
        timestamp: number;
      }>('/system');

      const activeServices = Object.values(sys.services ?? {}).filter((v) => v === 'active').length;
      const hasXarm   = sys.xarm?.detected   ? 1 : 0;
      const hasCamera = sys.camera?.detected ? 1 : 0;

      return {
        system: {
          cpu_usage:     sys.cpu_pct    ?? 0,
          memory_usage:  sys.mem_pct    ?? 0,
          disk_usage:    sys.disk_pct   ?? 0,
          network_in:    0,
          network_out:   0,
          active_agents: activeServices,
          total_agents:  Object.keys(sys.services ?? {}).length,
          active_devices: hasXarm + hasCamera,
          total_devices:  2,
          uptime:        sys.uptime_sec ?? 0,
        },
        agents: Object.entries(sys.services ?? {}).map(([name, status]) => ({
          id:         name,
          name:       name.replace('neurolinux-', '').replace(/-/g, ' '),
          type:       'service',
          status:     status === 'active'     ? 'active'
                    : status === 'activating' ? 'idle'
                    : 'error',
          lastActive: new Date().toISOString(),
        })),
        devices: [
          ...(sys.xarm?.detected ? [{
            id: 'xarm',
            name: `xArm 1S (${sys.xarm.simulation ? 'SIM' : sys.xarm.port ?? 'physical'})`,
            platform: 'Serial',
            status: 'online' as const,
            ip: 'local',
            lastSeen: new Date().toISOString(),
          }] : []),
          ...(sys.camera?.detected ? [{
            id: 'camera', name: 'Pi Camera', platform: 'CSI',
            status: 'online' as const, ip: 'local', lastSeen: new Date().toISOString(),
          }] : []),
        ],
        recentActivity: [
          {
            id: '1', type: 'system',
            message: `${sys.hostname} — up ${sys.uptime} — CPU ${sys.cpu_pct}% — ${sys.temp}`,
            timestamp: new Date().toISOString(),
          },
          {
            id: '2', type: 'hardware',
            message: `Disk: ${sys.disk} — Mem: ${sys.mem_pct}%`,
            timestamp: new Date().toISOString(),
          },
          {
            id: '3', type: 'services',
            message: `Services: ${activeServices}/${Object.keys(sys.services ?? {}).length} active`,
            timestamp: new Date().toISOString(),
          },
        ],
      };
    } catch (err) {
      console.warn('Agent /system unavailable:', err);
      return {
        system: {
          cpu_usage: 0, memory_usage: 0, disk_usage: 0,
          network_in: 0, network_out: 0, active_agents: 0,
          total_agents: 0, active_devices: 0, total_devices: 0, uptime: 0,
        },
        agents: [],
        devices: [],
        recentActivity: [],
      };
    }
  }

  // Agents
  async getAgents(): Promise<Agent[]> {
    try {
      const raw = await this.fetch<Agent[] | { agents: Agent[] }>('/agents/list');
      return Array.isArray(raw) ? raw : (raw.agents ?? []);
    } catch {
      console.warn('Failed to fetch agents from API');
      return [];
    }
  }

  async getAgent(id: string): Promise<Agent> {
    return this.fetch<Agent>(`/agents/${id}`);
  }

  // Devices
  async getDevices(): Promise<Device[]> {
    try {
      const raw = await this.fetch<Device[] | { devices: Device[] }>('/devices');
      return Array.isArray(raw) ? raw : (raw.devices ?? []);
    } catch {
      console.warn('Failed to fetch devices from API');
      return [];
    }
  }

  async getDevice(id: string): Promise<Device> {
    return this.fetch<Device>(`/devices/${id}`);
  }

  // System
  async getSystemMetrics(): Promise<SystemMetrics> {
    try {
      return await this.fetch<SystemMetrics>('/system/metrics');
    } catch {
      console.warn('Failed to fetch system metrics from API');
      return {
        cpu_usage: 0, memory_usage: 0, disk_usage: 0,
        network_in: 0, network_out: 0, active_agents: 0,
        total_agents: 0, active_devices: 0, total_devices: 0, uptime: 0
      };
    }
  }

  // Health check — agent API
  async healthCheck(): Promise<{ status: string; version: string }> {
    try {
      return await this.fetch('/health');
    } catch {
      return { status: 'disconnected', version: '1.0.0' };
    }
  }

}

export const api = new NISProtocolAPI();
export default api;
