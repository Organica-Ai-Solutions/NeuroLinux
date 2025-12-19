"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Slider } from "@/components/ui/slider"
import { 
  ArrowUp, ArrowDown, ArrowLeft, ArrowRight, 
  Square, AlertTriangle, Grip, Hand,
  Gauge, RotateCcw, Target, Zap
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

export default function RoboticsPage() {
  const [speed, setSpeed] = useState(50)
  const [status, setStatus] = useState<string>("")
  const [canConnected, setCanConnected] = useState(false)
  const [loading, setLoading] = useState<string | null>(null)

  const sendCommand = async (message: string) => {
    setLoading(message)
    try {
      const res = await fetch(`${API_BASE_URL}/v4/agentic/command?message=${encodeURIComponent(message)}`, {
        method: "POST"
      })
      const data = await res.json()
      setStatus(data.response || data.message || JSON.stringify(data))
      if (message.includes("can")) {
        setCanConnected(data.success && data.connected !== false)
      }
    } catch (e) {
      setStatus(`Error: ${e}`)
    } finally {
      setLoading(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Robotics Control</h2>
          <p className="text-muted-foreground">Control motors, arm, and gripper</p>
        </div>
        <Badge variant={canConnected ? "default" : "secondary"}>
          {canConnected ? "CAN Connected" : "CAN Disconnected"}
        </Badge>
      </div>

      {/* Status Display */}
      {status && (
        <Card>
          <CardContent className="pt-4">
            <pre className="text-sm whitespace-pre-wrap">{status}</pre>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        {/* Movement Control */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Target className="h-5 w-5" />
              Movement Control
            </CardTitle>
            <CardDescription>Control robot movement direction</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-3 gap-2 max-w-[200px] mx-auto">
              <div />
              <Button 
                size="lg" 
                onClick={() => sendCommand("move forward")}
                disabled={loading !== null}
              >
                <ArrowUp className="h-6 w-6" />
              </Button>
              <div />
              <Button 
                size="lg" 
                onClick={() => sendCommand("turn left")}
                disabled={loading !== null}
              >
                <ArrowLeft className="h-6 w-6" />
              </Button>
              <Button 
                size="lg" 
                variant="destructive"
                onClick={() => sendCommand("motor stop")}
                disabled={loading !== null}
              >
                <Square className="h-6 w-6" />
              </Button>
              <Button 
                size="lg" 
                onClick={() => sendCommand("turn right")}
                disabled={loading !== null}
              >
                <ArrowRight className="h-6 w-6" />
              </Button>
              <div />
              <Button 
                size="lg" 
                onClick={() => sendCommand("move backward")}
                disabled={loading !== null}
              >
                <ArrowDown className="h-6 w-6" />
              </Button>
              <div />
            </div>
          </CardContent>
        </Card>

        {/* Speed Control */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Gauge className="h-5 w-5" />
              Speed Control
            </CardTitle>
            <CardDescription>Adjust motor speed (0-255)</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-4">
              <Slider
                value={[speed]}
                onValueChange={(v) => setSpeed(v[0])}
                max={255}
                step={1}
                className="flex-1"
              />
              <span className="w-12 text-right font-mono">{speed}</span>
            </div>
            <Button 
              className="w-full"
              onClick={() => sendCommand(`set speed ${speed}`)}
              disabled={loading !== null}
            >
              Set Speed
            </Button>
          </CardContent>
        </Card>

        {/* Gripper Control */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Hand className="h-5 w-5" />
              Gripper Control
            </CardTitle>
            <CardDescription>Open and close the gripper</CardDescription>
          </CardHeader>
          <CardContent className="flex gap-4">
            <Button 
              className="flex-1"
              variant="outline"
              onClick={() => sendCommand("open gripper")}
              disabled={loading !== null}
            >
              <Grip className="h-4 w-4 mr-2" />
              Open
            </Button>
            <Button 
              className="flex-1"
              onClick={() => sendCommand("close gripper")}
              disabled={loading !== null}
            >
              <Hand className="h-4 w-4 mr-2" />
              Close
            </Button>
          </CardContent>
        </Card>

        {/* Emergency & CAN */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Zap className="h-5 w-5" />
              System Control
            </CardTitle>
            <CardDescription>CAN bus and emergency controls</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-4">
              <Button 
                variant="outline"
                className="flex-1"
                onClick={() => sendCommand("connect can")}
                disabled={loading !== null}
              >
                <RotateCcw className="h-4 w-4 mr-2" />
                Connect CAN
              </Button>
              <Button 
                variant="outline"
                className="flex-1"
                onClick={() => sendCommand("can status")}
                disabled={loading !== null}
              >
                CAN Status
              </Button>
            </div>
            <Button 
              variant="destructive"
              className="w-full"
              size="lg"
              onClick={() => sendCommand("emergency stop")}
              disabled={loading !== null}
            >
              <AlertTriangle className="h-5 w-5 mr-2" />
              EMERGENCY STOP
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
