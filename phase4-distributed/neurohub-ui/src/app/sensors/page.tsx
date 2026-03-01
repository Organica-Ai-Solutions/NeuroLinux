"use client"

import { useState, useEffect, useCallback } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Button } from "@/components/ui/button"
import {
  Thermometer, Cpu, MemoryStick, HardDrive,
  Wifi, Activity, MapPin, Radio, Gauge, RefreshCw
} from "lucide-react"

const getApiBase = () =>
  typeof window !== "undefined"
    ? `http://${window.location.hostname}:8000`
    : "http://localhost:8000"

interface PiMetrics {
  cpuTemp: number
  cpuUsage: number
  memUsed: number
  memTotal: number
  memPercent: number
  diskUsage: number
  diskTotal: number
  netIn: number
  netOut: number
  uptime: number
  cpuFreq: number
  perCore: number[]
  i2cDevices: string[]
  platform: string
}

const defaults: PiMetrics = {
  cpuTemp: 0, cpuUsage: 0,
  memUsed: 0, memTotal: 0, memPercent: 0,
  diskUsage: 0, diskTotal: 0,
  netIn: 0, netOut: 0, uptime: 0, cpuFreq: 0,
  perCore: [], i2cDevices: [], platform: "Raspberry Pi",
}

function getTempColor(t: number) {
  if (t >= 75) return "text-red-500"
  if (t >= 60) return "text-yellow-500"
  return "text-green-500"
}

function formatUptime(secs: number) {
  const h = Math.floor(secs / 3600)
  const m = Math.floor((secs % 3600) / 60)
  return `${h}h ${m}m`
}

function NotConnectedCard({ title, icon: Icon, description }: { title: string; icon: React.ElementType; description: string }) {
  return (
    <Card className="opacity-60">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          <span className="flex items-center gap-2">
            <Icon className="h-5 w-5" />
            {title}
          </span>
          <Badge variant="outline" className="text-xs">Not Connected</Badge>
        </CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground text-center py-4">
          Hardware sensor not detected on this device.
          <br />
          <span className="text-xs">No I²C / UART device found at startup.</span>
        </p>
      </CardContent>
    </Card>
  )
}

export default function SensorsPage() {
  const [metrics, setMetrics] = useState<PiMetrics>(defaults)
  const [connected, setConnected] = useState(false)
  const [loading, setLoading] = useState(true)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  const fetchMetrics = useCallback(async () => {
    try {
      const API = getApiBase()
      const [sResp, mResp] = await Promise.all([
        fetch(`${API}/sensors`,        { signal: AbortSignal.timeout(5000) }).catch(() => null),
        fetch(`${API}/system/metrics`, { signal: AbortSignal.timeout(5000) }).catch(() => null),
      ])

      const s = sResp?.ok  ? await sResp.json()  : {}
      const m = mResp?.ok  ? await mResp.json()  : {}

      if (!sResp?.ok && !mResp?.ok) { setConnected(false); return }

      setMetrics({
        cpuTemp:    s.temperature?.cpu_c   ?? m.temperature    ?? 0,
        cpuUsage:   s.cpu?.usage_percent   ?? m.cpu_usage      ?? 0,
        memUsed:    s.memory?.used_gb      ?? 0,
        memTotal:   s.memory?.total_gb     ?? m.memory_total_gb ?? 0,
        memPercent: s.memory?.percent      ?? m.memory_usage   ?? 0,
        diskUsage:  m.disk_usage           ?? 0,
        diskTotal:  m.disk_total_gb        ?? 0,
        netIn:      m.network_in           ?? 0,
        netOut:     m.network_out          ?? 0,
        uptime:     m.uptime               ?? 0,
        cpuFreq:    m.cpu_freq             ?? 0,
        perCore:    m.per_core_usage       ?? [],
        i2cDevices: s.i2c_devices          ?? [],
        platform:   s.onboard?.platform    ?? "Raspberry Pi",
      })
      setConnected(true)
      setLastUpdated(new Date())
    } catch {
      setConnected(false)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchMetrics()
    const id = setInterval(fetchMetrics, 2000)
    return () => clearInterval(id)
  }, [fetchMetrics])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Sensors</h2>
          <p className="text-muted-foreground">
            {metrics.platform} · onboard &amp; peripheral sensors
          </p>
        </div>
        <div className="flex items-center gap-2">
          {lastUpdated && (
            <span className="text-xs text-muted-foreground">
              {lastUpdated.toLocaleTimeString()}
            </span>
          )}
          <Badge variant={connected ? "default" : "destructive"}>
            {connected ? "Live" : "Offline"}
          </Badge>
          <Button variant="outline" size="sm" onClick={fetchMetrics} disabled={loading}>
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </Button>
        </div>
      </div>

      {/* ── Onboard System Sensors (REAL DATA) ── */}
      <div>
        <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-3">
          Onboard System Sensors — Live
        </h3>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {/* CPU Temperature */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Thermometer className="h-4 w-4" /> CPU Temperature
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className={`text-3xl font-mono font-bold ${getTempColor(metrics.cpuTemp)}`}>
                {metrics.cpuTemp.toFixed(1)}°C
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {metrics.cpuTemp >= 75 ? "⚠ Throttling risk" :
                 metrics.cpuTemp >= 60 ? "Warm — normal load" : "Cool — healthy"}
              </p>
            </CardContent>
          </Card>

          {/* CPU Usage */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Cpu className="h-4 w-4" /> CPU Usage
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-mono font-bold">
                {metrics.cpuUsage.toFixed(1)}%
              </div>
              <Progress value={metrics.cpuUsage} className="mt-2 h-1.5" />
              <p className="text-xs text-muted-foreground mt-1">
                {metrics.cpuFreq ? `${metrics.cpuFreq} MHz · ` : ""}{metrics.perCore.length} cores
              </p>
            </CardContent>
          </Card>

          {/* Memory */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <MemoryStick className="h-4 w-4" /> Memory
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-mono font-bold">
                {metrics.memPercent.toFixed(0)}%
              </div>
              <Progress value={metrics.memPercent} className="mt-2 h-1.5" />
              <p className="text-xs text-muted-foreground mt-1">
                {metrics.memUsed.toFixed(2)} / {metrics.memTotal.toFixed(2)} GB
              </p>
            </CardContent>
          </Card>

          {/* Disk */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <HardDrive className="h-4 w-4" /> Disk
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-3xl font-mono font-bold">
                {metrics.diskUsage.toFixed(1)}%
              </div>
              <Progress value={metrics.diskUsage} className="mt-2 h-1.5" />
              <p className="text-xs text-muted-foreground mt-1">
                {metrics.diskTotal.toFixed(0)} GB total · {formatUptime(metrics.uptime)} uptime
              </p>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Per-core + Network row */}
      <div className="grid gap-4 md:grid-cols-2">
        {/* Per-core */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Activity className="h-4 w-4" /> Per-Core CPU Usage
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {metrics.perCore.length > 0 ? metrics.perCore.map((v, i) => (
              <div key={i} className="flex items-center gap-3">
                <span className="text-xs text-muted-foreground w-12">Core {i}</span>
                <Progress value={v} className="flex-1 h-2" />
                <span className="text-xs font-mono w-12 text-right">{v.toFixed(1)}%</span>
              </div>
            )) : (
              <p className="text-sm text-muted-foreground">No per-core data available</p>
            )}
          </CardContent>
        </Card>

        {/* Network */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Wifi className="h-4 w-4" /> Network I/O
            </CardTitle>
            <CardDescription>Total since boot</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="p-3 bg-muted rounded text-center">
                <div className="text-xs text-muted-foreground mb-1">↓ Received</div>
                <div className="font-mono text-lg font-bold text-green-500">
                  {metrics.netIn.toFixed(1)} MB
                </div>
              </div>
              <div className="p-3 bg-muted rounded text-center">
                <div className="text-xs text-muted-foreground mb-1">↑ Sent</div>
                <div className="font-mono text-lg font-bold text-blue-500">
                  {metrics.netOut.toFixed(1)} MB
                </div>
              </div>
            </div>
            {metrics.i2cDevices.length > 0 && (
              <div>
                <div className="text-xs font-medium text-muted-foreground mb-1">I²C Devices</div>
                <div className="flex gap-2 flex-wrap">
                  {metrics.i2cDevices.map((d, i) => (
                    <Badge key={i} variant="outline" className="text-xs">{d}</Badge>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* ── Hardware Peripheral Sensors (NOT CONNECTED) ── */}
      <div>
        <h3 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide mb-3">
          Hardware Peripheral Sensors
        </h3>
        <div className="grid gap-4 md:grid-cols-2">
          <NotConnectedCard
            title="IMU / Accelerometer"
            icon={Activity}
            description="MPU-6050 or similar via I²C"
          />
          <NotConnectedCard
            title="GPS Module"
            icon={MapPin}
            description="NEO-6M or similar via UART"
          />
          <NotConnectedCard
            title="Distance Sensors"
            icon={Radio}
            description="HC-SR04 ultrasonic via GPIO"
          />
          <NotConnectedCard
            title="Battery Monitor"
            icon={Gauge}
            description="INA219 or voltage divider via I²C"
          />
        </div>
      </div>
    </div>
  )
}
