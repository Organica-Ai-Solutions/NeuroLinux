"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Badge } from "@/components/ui/badge"
import { Activity, Cpu, MemoryStick, Network, HardDrive, Thermometer, RefreshCw } from "lucide-react"
import { SystemChart } from "@/components/dashboard/system-chart"
import { Button } from "@/components/ui/button"

interface Metrics {
  cpu_usage: number
  memory_usage: number
  disk_usage: number
  temperature: number
  uptime: number
  network_in: number
  network_out: number
  cpu_cores?: number
  cpu_freq?: number
  memory_total_gb?: number
  disk_total_gb?: number
  per_core_usage?: number[]
}

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

export default function TelemetryPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [history, setHistory] = useState<Metrics[]>([])
  const [memoryBreakdown, setMemoryBreakdown] = useState<{ name: string; usage: number }[]>([])

  const fetchMetrics = async () => {
    try {
      const resp = await fetch(`${API_BASE}/v4/system/metrics`)
      const data = await resp.json()
      setMetrics(data)
      setHistory(prev => [...prev.slice(-29), data])
      
      // Fetch memory breakdown if available
      if (data.memory_breakdown) {
        setMemoryBreakdown(data.memory_breakdown)
      }
    } catch (error) {
      console.error("Failed to fetch metrics:", error)
    }
  }

  useEffect(() => {
    fetchMetrics()
    const interval = setInterval(fetchMetrics, 3000)
    return () => clearInterval(interval)
  }, [])

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400)
    const hours = Math.floor((seconds % 86400) / 3600)
    const mins = Math.floor((seconds % 3600) / 60)
    return `${days}d ${hours}h ${mins}m`
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Telemetry</h2>
          <p className="text-muted-foreground">
            Real-time system metrics and performance monitoring
          </p>
        </div>
        <Button variant="outline" onClick={fetchMetrics}>
          <RefreshCw className="mr-2 h-4 w-4" />
          Refresh
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-5">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">CPU Load</CardTitle>
            <Cpu className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics?.cpu_usage || 0}%</div>
            <p className="text-xs text-muted-foreground">{metrics?.cpu_cores || '?'} cores @ {metrics?.cpu_freq ? `${(metrics.cpu_freq / 1000).toFixed(1)}GHz` : '?'}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Memory</CardTitle>
            <MemoryStick className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics?.memory_usage || 0}%</div>
            <p className="text-xs text-muted-foreground">of {metrics?.memory_total_gb?.toFixed(1) || '?'} GB</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Disk</CardTitle>
            <HardDrive className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{metrics?.disk_usage || 0}%</div>
            <p className="text-xs text-muted-foreground">{metrics?.disk_total_gb ? `${metrics.disk_total_gb.toFixed(0)} GB` : 'Storage'}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Temperature</CardTitle>
            <Thermometer className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${(metrics?.temperature || 0) > 70 ? 'text-red-500' : (metrics?.temperature || 0) > 55 ? 'text-yellow-500' : ''}`}>
              {metrics?.temperature || 0}°C
            </div>
            <p className="text-xs text-muted-foreground">CPU temp</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Uptime</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatUptime(metrics?.uptime || 0)}</div>
            <p className="text-xs text-muted-foreground">since boot</p>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="overview" className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="cpu">CPU</TabsTrigger>
          <TabsTrigger value="memory">Memory</TabsTrigger>
          <TabsTrigger value="network">Network</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <SystemChart />
        </TabsContent>

        <TabsContent value="cpu">
          <Card>
            <CardHeader>
              <CardTitle>CPU Metrics</CardTitle>
              <CardDescription>Per-core utilization and temperature</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid gap-4 md:grid-cols-4">
                {(metrics?.per_core_usage || Array(metrics?.cpu_cores || 4).fill(0)).map((usage, core) => (
                  <div key={core} className="space-y-2">
                    <div className="flex justify-between">
                      <span className="text-sm">Core {core}</span>
                      <Badge variant="outline">{typeof usage === 'number' ? usage.toFixed(0) : 0}%</Badge>
                    </div>
                    <div className="h-2 bg-muted rounded-full overflow-hidden">
                      <div 
                        className="h-full bg-primary" 
                        style={{ width: `${typeof usage === 'number' ? usage : 0}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="memory">
          <Card>
            <CardHeader>
              <CardTitle>Memory Allocation</CardTitle>
              <CardDescription>RAM usage by component</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {memoryBreakdown.length > 0 ? memoryBreakdown.map((item) => (
                  <div key={item.name} className="flex items-center justify-between">
                    <span className="text-sm">{item.name}</span>
                    <span className="text-sm font-medium">{item.usage.toFixed(2)} GB</span>
                  </div>
                )) : (
                  <p className="text-sm text-muted-foreground">Memory breakdown not available</p>
                )}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="network">
          <Card>
            <CardHeader>
              <CardTitle>Network Traffic</CardTitle>
              <CardDescription>Inbound and outbound data</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span>Total Received</span>
                  <span className="font-medium">{metrics?.network_in?.toFixed(1) || 0} MB</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Total Sent</span>
                  <span className="font-medium">{metrics?.network_out?.toFixed(1) || 0} MB</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Interface</span>
                  <span className="font-medium">eth0 / wlan0</span>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
