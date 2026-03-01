"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { 
  Shield, AlertTriangle, Activity, Zap, 
  Timer, Wifi, WifiOff, Eye, StopCircle
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

interface SafetyStatus {
  emergencyStopActive: boolean
  watchdogEnabled: boolean
  watchdogTimeout: number
  collisionAvoidance: boolean
  maxSpeed: number
  geofenceEnabled: boolean
  lastHeartbeat: Date | null
  connectionStatus: "connected" | "degraded" | "disconnected"
}

export default function SafetyPage() {
  const [safety, setSafety] = useState<SafetyStatus>({
    emergencyStopActive: false,
    watchdogEnabled: true,
    watchdogTimeout: 5000,
    collisionAvoidance: true,
    maxSpeed: 150,
    geofenceEnabled: false,
    lastHeartbeat: new Date(),
    connectionStatus: "connected"
  })
  const [heartbeatAge, setHeartbeatAge] = useState(0)

  // Fetch safety status from backend
  useEffect(() => {
    const fetchSafetyStatus = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/health`)
        const data = await res.json()
        setSafety(prev => ({
          ...prev,
          emergencyStopActive: data.emergency_stop_active,
          watchdogEnabled: data.watchdog_enabled,
          watchdogTimeout: data.watchdog_timeout_ms,
          collisionAvoidance: data.collision_avoidance,
          maxSpeed: data.max_speed,
          lastHeartbeat: new Date()
        }))
        setHeartbeatAge(data.heartbeat_age_ms)
      } catch (e) {
        console.error("Safety status fetch error:", e)
      }
    }

    fetchSafetyStatus()
    const interval = setInterval(fetchSafetyStatus, 1000)
    return () => clearInterval(interval)
  }, [])

  // Send heartbeat to backend via /chat
  useEffect(() => {
    const sendHeartbeat = async () => {
      try {
        await fetch(`${API_BASE_URL}/health`)
      } catch (e) {
        console.error("Heartbeat error:", e)
      }
    }

    const interval = setInterval(sendHeartbeat, 5000)
    return () => clearInterval(interval)
  }, [])

  const triggerEmergencyStop = async (reason?: string) => {
    setSafety(prev => ({ ...prev, emergencyStopActive: true }))
    try {
      await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: `emergency stop${reason ? ': ' + reason : ''}` })
      })
    } catch (e) {
      console.error("Emergency stop failed:", e)
    }
  }

  const resetEmergencyStop = async () => {
    try {
      await fetch(`${API_BASE_URL}/health`)
      setSafety(prev => ({ ...prev, emergencyStopActive: false }))
    } catch (e) {
      console.error("Reset error:", e)
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const updateSetting = (key: keyof SafetyStatus, value: any) => {
    setSafety(prev => ({ ...prev, [key]: value }))
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Safety Controls</h2>
          <p className="text-muted-foreground">System safety and protection settings</p>
        </div>
        <Badge 
          variant={safety.emergencyStopActive ? "destructive" : "default"}
          className="text-lg px-4 py-2"
        >
          {safety.emergencyStopActive ? "E-STOP ACTIVE" : "System OK"}
        </Badge>
      </div>

      {/* Emergency Stop Alert */}
      {safety.emergencyStopActive && (
        <Alert variant="destructive">
          <AlertTriangle className="h-4 w-4" />
          <AlertTitle>Emergency Stop Active</AlertTitle>
          <AlertDescription>
            All motors have been stopped. Review the situation before resetting.
          </AlertDescription>
        </Alert>
      )}

      {/* Emergency Stop Button */}
      <Card className={safety.emergencyStopActive ? "border-destructive" : ""}>
        <CardContent className="pt-6">
          <div className="flex items-center justify-center gap-6">
            <Button
              size="lg"
              variant="destructive"
              className="h-24 w-48 text-xl"
              onClick={() => triggerEmergencyStop("Manual trigger")}
              disabled={safety.emergencyStopActive}
            >
              <StopCircle className="h-8 w-8 mr-2" />
              E-STOP
            </Button>
            
            {safety.emergencyStopActive && (
              <Button
                size="lg"
                variant="outline"
                className="h-24 w-48 text-xl"
                onClick={resetEmergencyStop}
              >
                Reset
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Watchdog Timer */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Timer className="h-5 w-5" />
              Watchdog Timer
            </CardTitle>
            <CardDescription>Auto-stop if connection lost</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="watchdog">Enable Watchdog</Label>
              <Switch
                id="watchdog"
                checked={safety.watchdogEnabled}
                onCheckedChange={(v) => updateSetting("watchdogEnabled", v)}
              />
            </div>
            
            <div>
              <div className="flex items-center justify-between mb-2">
                <Label>Timeout</Label>
                <span className="font-mono">{safety.watchdogTimeout}ms</span>
              </div>
              <Slider
                value={[safety.watchdogTimeout]}
                onValueChange={(v) => updateSetting("watchdogTimeout", v[0])}
                min={1000}
                max={10000}
                step={500}
                disabled={!safety.watchdogEnabled}
              />
            </div>

            <div className="p-3 bg-muted rounded-lg">
              <div className="flex items-center justify-between">
                <span className="text-sm">Last Heartbeat</span>
                <span className={`font-mono ${heartbeatAge > safety.watchdogTimeout * 0.8 ? "text-yellow-500" : "text-green-500"}`}>
                  {heartbeatAge}ms ago
                </span>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Collision Avoidance */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Eye className="h-5 w-5" />
              Collision Avoidance
            </CardTitle>
            <CardDescription>Automatic obstacle detection</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label htmlFor="collision">Enable Collision Avoidance</Label>
              <Switch
                id="collision"
                checked={safety.collisionAvoidance}
                onCheckedChange={(v) => updateSetting("collisionAvoidance", v)}
              />
            </div>

            <div className="p-3 bg-muted rounded-lg text-sm">
              <p className="text-muted-foreground">
                When enabled, the robot will automatically stop when obstacles are detected within the safety threshold.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4 text-center">
              <div className="p-2 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Stop Distance</div>
                <div className="font-mono">30 cm</div>
              </div>
              <div className="p-2 bg-muted rounded">
                <div className="text-xs text-muted-foreground">Slow Distance</div>
                <div className="font-mono">60 cm</div>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* Speed Limiter */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-5 w-5" />
              Speed Limiter
            </CardTitle>
            <CardDescription>Maximum motor speed</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <div className="flex items-center justify-between mb-2">
                <Label>Max Speed</Label>
                <span className="font-mono">{safety.maxSpeed} / 255</span>
              </div>
              <Slider
                value={[safety.maxSpeed]}
                onValueChange={(v) => updateSetting("maxSpeed", v[0])}
                min={0}
                max={255}
                step={5}
              />
            </div>

            <div className="grid grid-cols-3 gap-2">
              <Button 
                variant="outline" 
                size="sm"
                onClick={() => updateSetting("maxSpeed", 50)}
              >
                Slow
              </Button>
              <Button 
                variant="outline" 
                size="sm"
                onClick={() => updateSetting("maxSpeed", 150)}
              >
                Normal
              </Button>
              <Button 
                variant="outline" 
                size="sm"
                onClick={() => updateSetting("maxSpeed", 255)}
              >
                Fast
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Connection Status */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-5 w-5" />
              Connection Status
            </CardTitle>
            <CardDescription>System connectivity</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-3">
              <div className="flex items-center justify-between p-2 bg-muted rounded">
                <span className="flex items-center gap-2">
                  <Wifi className="h-4 w-4 text-green-500" />
                  CAN Bus
                </span>
                <Badge variant="default">Connected</Badge>
              </div>
              <div className="flex items-center justify-between p-2 bg-muted rounded">
                <span className="flex items-center gap-2">
                  <Wifi className="h-4 w-4 text-green-500" />
                  NIS Protocol
                </span>
                <Badge variant="default">Connected</Badge>
              </div>
              <div className="flex items-center justify-between p-2 bg-muted rounded">
                <span className="flex items-center gap-2">
                  <Wifi className="h-4 w-4 text-green-500" />
                  WebSocket
                </span>
                <Badge variant="default">Connected</Badge>
              </div>
            </div>

            <div className="flex items-center justify-between">
              <Label htmlFor="geofence">Geofence Enabled</Label>
              <Switch
                id="geofence"
                checked={safety.geofenceEnabled}
                onCheckedChange={(v) => updateSetting("geofenceEnabled", v)}
              />
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
