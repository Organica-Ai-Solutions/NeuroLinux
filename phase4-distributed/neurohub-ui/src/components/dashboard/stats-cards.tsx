"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Cpu, MemoryStick, HardDrive, Activity, Bot, Server, Thermometer, Wifi } from "lucide-react"
import { Progress } from "@/components/ui/progress"
import { Badge } from "@/components/ui/badge"

interface StatsCardsProps {
  metrics?: {
    cpu_usage: number
    memory_usage: number
    disk_usage: number
    temperature?: number
    active_agents: number
    total_agents: number
    active_devices: number
    total_devices: number
    uptime: number
  }
}

// Default values to prevent undefined errors - all zeros until real data loads
const defaultMetrics = {
  cpu_usage: 0,
  memory_usage: 0,
  disk_usage: 0,
  temperature: 0,
  active_agents: 0,
  total_agents: 0,
  active_devices: 0,
  total_devices: 0,
  uptime: 0,
}

export function StatsCards({ metrics = defaultMetrics }: StatsCardsProps) {
  // Ensure metrics is never undefined
  const m = metrics || defaultMetrics
  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400)
    const hours = Math.floor((seconds % 86400) / 3600)
    return `${days}d ${hours}h`
  }

  const getStatusColor = (value: number) => {
    if (value < 50) return "text-green-500"
    if (value < 80) return "text-yellow-500"
    return "text-red-500"
  }

  const getTempColor = (temp: number) => {
    if (temp < 50) return "text-green-500"
    if (temp < 70) return "text-yellow-500"
    return "text-red-500"
  }

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">CPU Usage</CardTitle>
          <Cpu className={`h-4 w-4 ${getStatusColor(m.cpu_usage)}`} />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{m.cpu_usage}%</div>
          <Progress value={m.cpu_usage} className="mt-2" />
          <p className="text-xs text-muted-foreground mt-2">
            System load average
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Memory Usage</CardTitle>
          <MemoryStick className={`h-4 w-4 ${getStatusColor(m.memory_usage)}`} />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{m.memory_usage}%</div>
          <Progress value={m.memory_usage} className="mt-2" />
          <p className="text-xs text-muted-foreground mt-2">
            RAM utilization
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Active Agents</CardTitle>
          <Bot className="h-4 w-4 text-blue-500" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {m.active_agents}/{m.total_agents}
          </div>
          <Progress 
            value={m.total_agents > 0 ? (m.active_agents / m.total_agents) * 100 : 0} 
            className="mt-2" 
          />
          <p className="text-xs text-muted-foreground mt-2">
            NIS Protocol agents
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Edge Devices</CardTitle>
          <Server className="h-4 w-4 text-purple-500" />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">
            {m.active_devices}/{m.total_devices}
          </div>
          <Progress 
            value={m.total_devices > 0 ? (m.active_devices / m.total_devices) * 100 : 0} 
            className="mt-2" 
          />
          <p className="text-xs text-muted-foreground mt-2">
            Uptime: {formatUptime(m.uptime)}
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Temperature</CardTitle>
          <Thermometer className={`h-4 w-4 ${getTempColor(m.temperature || 45)}`} />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{m.temperature || 45}°C</div>
          <Progress value={((m.temperature || 45) / 85) * 100} className="mt-2" />
          <p className="text-xs text-muted-foreground mt-2">
            CPU thermal status
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
