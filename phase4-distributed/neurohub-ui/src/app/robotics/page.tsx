"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Slider } from "@/components/ui/slider"
import {
  Hand, AlertTriangle, Grip, Gauge, RotateCcw,
  Zap, ChevronUp, ChevronDown, Home, Waves,
  Wifi, WifiOff
} from "lucide-react"

const getAgentBase = () => {
  if (typeof window !== "undefined") {
    return `http://${window.location.hostname}:8085`
  }
  return "http://localhost:8085"
}

interface ArmStatus {
  detected: boolean
  port: string | null
}

export default function RoboticsPage() {
  const [speed, setSpeed] = useState(500)
  const [status, setStatus] = useState<string>("")
  const [loading, setLoading] = useState<string | null>(null)
  const [armStatus, setArmStatus] = useState<ArmStatus>({ detected: false, port: null })
  const [servoAngles, setServoAngles] = useState<number[]>([0, 0, 0, 0, 0, 0])
  const [agentBase, setAgentBase] = useState("http://localhost:8085")

  useEffect(() => {
    setAgentBase(getAgentBase())
    checkStatus()
  }, [])

  const checkStatus = async () => {
    try {
      const base = getAgentBase()
      const r = await fetch(`${base}/health`, { signal: AbortSignal.timeout(5000) })
      if (r.ok) {
        const d = await r.json()
        setArmStatus({ detected: !!d.xarm, port: d.xarm })
      }
    } catch {
      setArmStatus({ detected: false, port: null })
    }
  }

  const ARM_CMDS: Record<string, string> = {
    "xarm home": "/arm/home",
    wave: "/arm/wave",
    "open gripper": "/arm/gripper/open",
    "close gripper": "/arm/gripper/close",
    lift: "/arm/named/lift",
    lower: "/arm/named/hover",
    emergency: "/arm/home",
  }

  const chatCmd = async (message: string, label: string) => {
    setLoading(label)
    setStatus("")
    try {
      const endpoint = ARM_CMDS[message] ?? "/arm/home"
      const r = await fetch(`${agentBase}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ speed }),
        signal: AbortSignal.timeout(15000),
      })
      const d = await r.json()
      setStatus(d.status ?? d.response ?? JSON.stringify(d))
      setArmStatus((prev) => ({ ...prev, detected: r.ok }))
    } catch (e) {
      setStatus(`Error: ${e}`)
    } finally {
      setLoading(null)
    }
  }

  const moveServo = async (servoId: number, angle: number) => {
    const label = `servo${servoId}`
    setLoading(label)
    try {
      const r = await fetch(`${agentBase}/arm/set_servo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ servo_id: servoId, angle, speed }),
        signal: AbortSignal.timeout(10000),
      })
      const d = await r.json()
      if (r.ok) {
        const newAngles = [...servoAngles]
        newAngles[servoId - 1] = angle
        setServoAngles(newAngles)
        setStatus(`Servo ${servoId} moved to ${angle}° at speed ${speed}`)
      } else {
        setStatus(`Error: ${d.detail ?? JSON.stringify(d)}`)
      }
    } catch (e) {
      setStatus(`Connection error: ${e}`)
    } finally {
      setLoading(null)
    }
  }

  const runSequence = async (steps: { servo: number; angle: number; delay?: number }[]) => {
    setLoading("sequence")
    try {
      const r = await fetch(`${agentBase}/arm/sequence`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ steps: steps.map((s) => ({ ...s, speed })) }),
        signal: AbortSignal.timeout(20000),
      })
      const d = await r.json()
      setStatus(`Sequence: ${d.steps_executed ?? d.executed ?? 0} steps executed.`)
    } catch (e) {
      setStatus(`Sequence error: ${e}`)
    } finally {
      setLoading(null)
    }
  }

  const isLoading = loading !== null

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Robotics Control</h2>
          <p className="text-muted-foreground">
            Direct xArm control via NeuroLinux Agent API (port 8085)
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge
            variant={armStatus.detected ? "default" : "secondary"}
            className="flex items-center gap-1"
          >
            {armStatus.detected ? (
              <><Wifi className="h-3 w-3" /> xArm: {armStatus.port}</>
            ) : (
              <><WifiOff className="h-3 w-3" /> xArm: Not detected</>
            )}
          </Badge>
          <Button variant="outline" size="sm" onClick={checkStatus}>
            <RotateCcw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Status */}
      {status && (
        <Card>
          <CardContent className="pt-4">
            <p className="text-sm whitespace-pre-wrap font-mono">{status}</p>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {/* Quick Actions */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-5 w-5" />
              Quick Actions
            </CardTitle>
            <CardDescription>One-tap arm commands</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2">
            <Button
              onClick={() => chatCmd("xarm home", "home")}
              disabled={isLoading}
              variant="outline"
              className="flex items-center gap-1"
            >
              <Home className="h-4 w-4" />
              Home
            </Button>
            <Button
              onClick={() => chatCmd("wave", "wave")}
              disabled={isLoading}
              variant="outline"
              className="flex items-center gap-1"
            >
              <Waves className="h-4 w-4" />
              Wave
            </Button>
            <Button
              onClick={() => chatCmd("open gripper", "open")}
              disabled={isLoading}
              variant="outline"
              className="flex items-center gap-1"
            >
              <Grip className="h-4 w-4" />
              Open
            </Button>
            <Button
              onClick={() => chatCmd("close gripper", "close")}
              disabled={isLoading}
              className="flex items-center gap-1"
            >
              <Hand className="h-4 w-4" />
              Grab
            </Button>
            <Button
              onClick={() => chatCmd("lift", "lift")}
              disabled={isLoading}
              variant="outline"
              className="flex items-center gap-1"
            >
              <ChevronUp className="h-4 w-4" />
              Lift
            </Button>
            <Button
              onClick={() => chatCmd("lower", "lower")}
              disabled={isLoading}
              variant="outline"
              className="flex items-center gap-1"
            >
              <ChevronDown className="h-4 w-4" />
              Lower
            </Button>
          </CardContent>
        </Card>

        {/* Speed Control */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Gauge className="h-5 w-5" />
              Speed Control
            </CardTitle>
            <CardDescription>Servo speed (100–1000ms)</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-4">
              <Slider
                value={[speed]}
                onValueChange={(v) => setSpeed(v[0])}
                min={100}
                max={1000}
                step={50}
                className="flex-1"
              />
              <span className="w-14 text-right font-mono text-sm">{speed}ms</span>
            </div>
            <div className="flex gap-2">
              {[200, 500, 800].map((s) => (
                <Button
                  key={s}
                  size="sm"
                  variant={speed === s ? "default" : "outline"}
                  onClick={() => setSpeed(s)}
                  className="flex-1 text-xs"
                >
                  {s === 200 ? "Fast" : s === 500 ? "Normal" : "Slow"}
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Sequences */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Waves className="h-5 w-5" />
              Sequences
            </CardTitle>
            <CardDescription>Multi-step arm routines</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            <Button
              className="w-full"
              variant="outline"
              disabled={isLoading}
              onClick={() =>
                runSequence([
                  { servo: 1, angle: 45 },
                  { servo: 2, angle: 90 },
                  { servo: 3, angle: 45 },
                  { servo: 4, angle: 0 },
                  { servo: 5, angle: 0 },
                  { servo: 6, angle: 90 },
                ])
              }
            >
              Pick Position
            </Button>
            <Button
              className="w-full"
              variant="outline"
              disabled={isLoading}
              onClick={() =>
                runSequence([
                  { servo: 6, angle: 0 },
                  { servo: 3, angle: 90, delay: 0.5 },
                  { servo: 1, angle: 90, delay: 0.5 },
                  { servo: 6, angle: 90, delay: 0.5 },
                ])
              }
            >
              Grab and Lift
            </Button>
            <Button
              className="w-full"
              variant="outline"
              disabled={isLoading}
              onClick={() =>
                runSequence([
                  { servo: 2, angle: 90, delay: 0.4 },
                  { servo: 2, angle: 30, delay: 0.4 },
                  { servo: 2, angle: 90, delay: 0.4 },
                  { servo: 2, angle: 30, delay: 0.4 },
                  { servo: 2, angle: 0, delay: 0.4 },
                ])
              }
            >
              Wave Sequence
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Individual Servo Control */}
      <Card>
        <CardHeader>
          <CardTitle>Individual Servo Control</CardTitle>
          <CardDescription>
            Fine-tune each of the 6 servos (0°–180°)
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((id) => {
              const labels = ["Base Rotate", "Shoulder", "Elbow", "Wrist Pitch", "Wrist Roll", "Gripper"]
              return (
                <div key={id} className="space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium">Servo {id} — {labels[id - 1]}</span>
                    <span className="font-mono text-muted-foreground">{servoAngles[id - 1]}°</span>
                  </div>
                  <div className="flex gap-2">
                    <Slider
                      value={[servoAngles[id - 1]]}
                      onValueChange={(v) => {
                        const a = [...servoAngles]; a[id - 1] = v[0]; setServoAngles(a)
                      }}
                      max={180}
                      step={5}
                      className="flex-1"
                      disabled={isLoading}
                    />
                    <Button
                      size="sm"
                      disabled={isLoading}
                      onClick={() => moveServo(id, servoAngles[id - 1])}
                      className="w-12 text-xs"
                    >
                      {loading === `servo${id}` ? "..." : "Go"}
                    </Button>
                  </div>
                </div>
              )
            })}
          </div>
        </CardContent>
      </Card>

      {/* Emergency Stop */}
      <Button
        variant="destructive"
        size="lg"
        className="w-full"
        onClick={() => chatCmd("xarm home", "emergency")}
        disabled={isLoading}
      >
        <AlertTriangle className="h-5 w-5 mr-2" />
        EMERGENCY STOP (Return to Home)
      </Button>
    </div>
  )
}
