"use client"

import { useEffect, useState } from "react"
import { StatsCards } from "@/components/dashboard/stats-cards"
import { AgentsList } from "@/components/dashboard/agents-list"
import { DevicesList } from "@/components/dashboard/devices-list"
import { ActivityFeed } from "@/components/dashboard/activity-feed"
import { SystemChart } from "@/components/dashboard/system-chart"
import { api, type DashboardData } from "@/lib/api"
import { Skeleton } from "@/components/ui/skeleton"
import { Badge } from "@/components/ui/badge"
import { Wifi, WifiOff, RefreshCw } from "lucide-react"
import { Button } from "@/components/ui/button"

// Default mock data to prevent hydration issues
const defaultData: DashboardData = {
  system: {
    cpu_usage: 25,
    memory_usage: 45,
    disk_usage: 40,
    network_in: 50,
    network_out: 25,
    active_agents: 3,
    total_agents: 5,
    active_devices: 1,
    total_devices: 1,
    uptime: 86400,
  },
  agents: [
    { id: '1', name: 'Robotics Agent', type: 'embodiment', status: 'active', lastActive: new Date().toISOString() },
    { id: '2', name: 'Vision Agent', type: 'embodiment', status: 'active', lastActive: new Date().toISOString() },
    { id: '3', name: 'CAN Bus Agent', type: 'hardware', status: 'active', lastActive: new Date().toISOString() },
  ],
  devices: [
    { id: '1', name: 'NeuroLinux-Pi5', platform: 'raspberrypi5', status: 'online', ip: '192.168.1.162', lastSeen: new Date().toISOString() },
  ],
  recentActivity: [
    { id: '1', type: 'system', message: 'NeuroLinux Control Panel started', timestamp: new Date().toISOString() },
    { id: '2', type: 'agent', message: 'CAN Bus Agent connected to Arduino', timestamp: new Date().toISOString() },
  ],
}

export default function Dashboard() {
  const [data, setData] = useState<DashboardData>(defaultData)
  const [loading, setLoading] = useState(true)
  const [mounted, setMounted] = useState(false)
  const [connected, setConnected] = useState(false)
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null)
  const [refreshing, setRefreshing] = useState(false)

  // Prevent hydration mismatch
  useEffect(() => {
    setMounted(true)
  }, [])

  useEffect(() => {
    if (!mounted) return
    
    const fetchData = async () => {
      try {
        const dashboardData = await api.getDashboard()
        setData(dashboardData)
        setConnected(true)
        setLastUpdate(new Date())
      } catch (error) {
        console.error("Failed to fetch dashboard data:", error)
        setConnected(false)
      } finally {
        setLoading(false)
        setRefreshing(false)
      }
    }

    fetchData()
    
    // Refresh every 10 seconds for more real-time feel
    const interval = setInterval(fetchData, 10000)
    return () => clearInterval(interval)
  }, [mounted])

  const handleRefresh = async () => {
    setRefreshing(true)
    try {
      const dashboardData = await api.getDashboard()
      setData(dashboardData)
      setConnected(true)
      setLastUpdate(new Date())
    } catch {
      setConnected(false)
    } finally {
      setRefreshing(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
        <Skeleton className="h-[300px]" />
        <div className="grid gap-6 md:grid-cols-2">
          <Skeleton className="h-[400px]" />
          <Skeleton className="h-[400px]" />
        </div>
      </div>
    )
  }

  // Always have data now due to defaultData, so this check is just for safety
  if (!mounted) {
    return (
      <div className="space-y-6">
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      </div>
    )
  }

  // Ensure all data properties exist with fallbacks
  const safeData = {
    system: data?.system || defaultData.system,
    agents: data?.agents || defaultData.agents,
    devices: data?.devices || defaultData.devices,
    recentActivity: data?.recentActivity || defaultData.recentActivity,
  }

  return (
    <div className="space-y-6">
      {/* Header with connection status */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Dashboard</h2>
          <p className="text-muted-foreground">
            NeuroLinux System Overview
          </p>
        </div>
        <div className="flex items-center gap-4">
          <Badge variant={connected ? "default" : "destructive"} className="flex items-center gap-1">
            {connected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
            {connected ? "Connected" : "Disconnected"}
          </Badge>
          {lastUpdate && (
            <span className="text-xs text-muted-foreground">
              Updated {lastUpdate.toLocaleTimeString()}
            </span>
          )}
          <Button variant="outline" size="sm" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={`h-4 w-4 mr-2 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Stats Cards */}
      <StatsCards metrics={safeData.system} />

      {/* System Performance Chart */}
      <SystemChart />

      {/* Agents and Devices */}
      <div className="grid gap-6 md:grid-cols-2">
        <AgentsList agents={safeData.agents} />
        <DevicesList devices={safeData.devices} />
      </div>

      {/* Activity Feed */}
      <ActivityFeed activities={safeData.recentActivity} />
    </div>
  )
}
