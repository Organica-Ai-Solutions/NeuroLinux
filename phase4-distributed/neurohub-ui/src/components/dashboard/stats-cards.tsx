"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Cpu, MemoryStick, HardDrive, Activity, Bot, Server } from "lucide-react"
import { Progress } from "@/components/ui/progress"

interface StatsCardsProps {
  metrics: {
    cpu_usage: number
    memory_usage: number
    disk_usage: number
    active_agents: number
    total_agents: number
    active_devices: number
    total_devices: number
    uptime: number
  }
}

export function StatsCards({ metrics }: StatsCardsProps) {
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

  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">CPU Usage</CardTitle>
          <Cpu className={`h-4 w-4 ${getStatusColor(metrics.cpu_usage)}`} />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{metrics.cpu_usage}%</div>
          <Progress value={metrics.cpu_usage} className="mt-2" />
          <p className="text-xs text-muted-foreground mt-2">
            System load average
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
          <CardTitle className="text-sm font-medium">Memory Usage</CardTitle>
          <MemoryStick className={`h-4 w-4 ${getStatusColor(metrics.memory_usage)}`} />
        </CardHeader>
        <CardContent>
          <div className="text-2xl font-bold">{metrics.memory_usage}%</div>
          <Progress value={metrics.memory_usage} className="mt-2" />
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
            {metrics.active_agents}/{metrics.total_agents}
          </div>
          <Progress 
            value={(metrics.active_agents / metrics.total_agents) * 100} 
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
            {metrics.active_devices}/{metrics.total_devices}
          </div>
          <Progress 
            value={(metrics.active_devices / metrics.total_devices) * 100} 
            className="mt-2" 
          />
          <p className="text-xs text-muted-foreground mt-2">
            Uptime: {formatUptime(metrics.uptime)}
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
