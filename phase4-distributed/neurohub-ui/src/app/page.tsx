"use client"

import { useEffect, useState } from "react"
import { StatsCards } from "@/components/dashboard/stats-cards"
import { AgentsList } from "@/components/dashboard/agents-list"
import { DevicesList } from "@/components/dashboard/devices-list"
import { ActivityFeed } from "@/components/dashboard/activity-feed"
import { SystemChart } from "@/components/dashboard/system-chart"
import { api, type DashboardData } from "@/lib/api"
import { Skeleton } from "@/components/ui/skeleton"

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchData = async () => {
      try {
        const dashboardData = await api.getDashboard()
        setData(dashboardData)
      } catch (error) {
        console.error("Failed to fetch dashboard data:", error)
      } finally {
        setLoading(false)
      }
    }

    fetchData()
    
    // Refresh every 30 seconds
    const interval = setInterval(fetchData, 30000)
    return () => clearInterval(interval)
  }, [])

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

  if (!data) {
    return (
      <div className="flex items-center justify-center h-[50vh]">
        <p className="text-muted-foreground">Failed to load dashboard data</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Stats Cards */}
      <StatsCards metrics={data.system} />

      {/* System Performance Chart */}
      <SystemChart />

      {/* Agents and Devices */}
      <div className="grid gap-6 md:grid-cols-2">
        <AgentsList agents={data.agents} />
        <DevicesList devices={data.devices} />
      </div>

      {/* Activity Feed */}
      <ActivityFeed activities={data.recentActivity} />
    </div>
  )
}
