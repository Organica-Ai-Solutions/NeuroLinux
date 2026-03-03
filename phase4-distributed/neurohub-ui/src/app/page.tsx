"use client"

import { useEffect, useState, useCallback } from "react"
import { StatsCards } from "@/components/dashboard/stats-cards"
import { AgentsList } from "@/components/dashboard/agents-list"
import { DevicesList } from "@/components/dashboard/devices-list"
import { ActivityFeed } from "@/components/dashboard/activity-feed"
import { SystemChart } from "@/components/dashboard/system-chart"
import { api, type DashboardData } from "@/lib/api"
import { Skeleton } from "@/components/ui/skeleton"
import { Badge } from "@/components/ui/badge"
import { Wifi, WifiOff, RefreshCw, Zap, Target, CheckCircle2, Shield, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import Link from "next/link"

// Empty default data - will be populated from API
const defaultData: DashboardData = {
  system: {
    cpu_usage: 0,
    memory_usage: 0,
    disk_usage: 0,
    network_in: 0,
    network_out: 0,
    active_agents: 0,
    total_agents: 0,
    active_devices: 0,
    total_devices: 0,
    uptime: 0,
  },
  agents: [],
  devices: [],
  recentActivity: [],
}

interface AutonomySnap {
  running:  boolean
  queue:    { status: string }[]
  stats:    { tasks_completed: number; tasks_failed: number }
  goal:     { goal: string | null; completions: number }
  watchdog: Record<string, { up: boolean | null }>
}

const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
const NIS = () => `http://${getHost()}:8085`

export default function Dashboard() {
  const [data, setData] = useState<DashboardData>(defaultData)
  const [loading, setLoading] = useState(true)
  const [mounted, setMounted] = useState(false)
  const [connected, setConnected] = useState(false)
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [autonomy, setAutonomy] = useState<AutonomySnap | null>(null)

  const fetchAutonomy = useCallback(async () => {
    try {
      const r = await fetch(`${NIS()}/autonomy/status`)
      if (r.ok) setAutonomy(await r.json())
    } catch { /* offline */ }
  }, [])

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
    fetchAutonomy()
    const interval = setInterval(fetchData, 10000)
    const aiInterval = setInterval(fetchAutonomy, 8000)
    return () => { clearInterval(interval); clearInterval(aiInterval) }
  }, [mounted, fetchAutonomy])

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

      {/* Autonomy Engine Status */}
      <Card className={`border ${
        autonomy?.running
          ? "border-yellow-500/30 bg-yellow-500/5"
          : "border-muted bg-muted/5"
      }`}>
        <CardContent className="px-4 py-3">
          <div className="flex items-center justify-between flex-wrap gap-3">
            <div className="flex items-center gap-3">
              <Zap className={`h-4 w-4 ${autonomy?.running ? "text-yellow-400" : "text-muted-foreground"}`} />
              <div>
                <p className="text-sm font-semibold flex items-center gap-2">
                  Autonomy Engine
                  <Badge
                    variant="outline"
                    className={`text-[10px] ${
                      autonomy?.running
                        ? "text-green-400 border-green-500/30 animate-pulse"
                        : "text-muted-foreground"
                    }`}
                  >
                    {autonomy ? (autonomy.running ? "RUNNING" : "STOPPED") : "offline"}
                  </Badge>
                </p>
                <p className="text-xs text-muted-foreground">
                  {autonomy
                    ? `${autonomy.stats.tasks_completed} done · ${(autonomy.queue ?? []).filter(t => t.status !== "done").length} queued`
                    : "Start NIS to enable autonomous operation"}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              {autonomy?.goal.goal && (
                <div className="flex items-center gap-1.5 text-xs">
                  <Target className="h-3 w-3 text-green-400" />
                  <span className="text-green-400 max-w-[180px] truncate">{autonomy.goal.goal}</span>
                  <span className="text-muted-foreground">({autonomy.goal.completions} steps)</span>
                </div>
              )}
              {autonomy && (
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Shield className="h-3 w-3" />
                  <span>
                    {Object.values(autonomy.watchdog).filter(s => s.up).length}/
                    {Object.values(autonomy.watchdog).length} services up
                  </span>
                </div>
              )}
              <Link href="/autonomy">
                <Button variant="outline" size="sm" className="text-xs h-7 gap-1">
                  Open <ChevronRight className="h-3 w-3" />
                </Button>
              </Link>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Activity Feed */}
      <ActivityFeed activities={safeData.recentActivity} />
    </div>
  )
}
