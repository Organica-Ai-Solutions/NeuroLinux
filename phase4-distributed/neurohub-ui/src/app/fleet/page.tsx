"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Radio, Wifi, WifiOff, Plus, RefreshCw,
  Monitor, Battery, Send
} from "lucide-react"
import { API_CONFIG } from "@/config/api"

interface Device {
  id: string
  name: string
  hostname: string
  ip: string
  port: number
  status: "online" | "offline" | "busy"
  type: "robot" | "drone" | "vehicle" | "sensor"
  battery?: number
  lastSeen: Date
  capabilities: string[]
}

interface ApiDevice {
  id: string
  name: string
  status: string
  ip: string
  platform?: string
  latency?: number
  hostname?: string
  port?: number
  battery?: number
  capabilities?: string[]
}

interface CommandLogEntry {
  device: string
  cmd: string
  response: string
  time: Date
}

function inferType(name: string, platform?: string): Device["type"] {
  const haystack = `${name} ${platform ?? ""}`.toLowerCase()
  if (haystack.includes("drone")) return "drone"
  if (haystack.includes("sensor")) return "sensor"
  if (haystack.includes("vehicle")) return "vehicle"
  return "robot"
}

function mapApiDevice(d: ApiDevice): Device {
  return {
    id: d.id,
    name: d.name,
    hostname: d.hostname ?? `${d.id}.local`,
    ip: d.ip,
    port: d.port ?? 8080,
    status: (d.status === "online" || d.status === "offline" || d.status === "busy")
      ? d.status
      : "offline",
    type: inferType(d.name, d.platform),
    battery: d.battery,
    lastSeen: new Date(),
    capabilities: d.capabilities ?? [],
  }
}

export default function FleetPage() {
  const [devices, setDevices] = useState<Device[]>([])
  const [selectedDevice, setSelectedDevice] = useState<Device | null>(null)
  const [scanning, setScanning] = useState(false)
  const [loading, setLoading] = useState(true)
  const [fetchError, setFetchError] = useState(false)
  const [command, setCommand] = useState("")
  const [commandLog, setCommandLog] = useState<CommandLogEntry[]>([])

  const fetchDevices = async () => {
    try {
      const res = await fetch(`${API_CONFIG.HARDWARE_API}/v4/devices`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      const raw: ApiDevice[] = Array.isArray(data) ? data : (data.devices ?? [])
      setDevices(raw.map(mapApiDevice))
      setFetchError(false)
    } catch {
      setFetchError(true)
      setDevices([])
    }
  }

  useEffect(() => {
    fetchDevices().finally(() => setLoading(false))
  }, [])

  const scanNetwork = async () => {
    setScanning(true)
    try {
      const res = await fetch(`${API_CONFIG.HARDWARE_API}/v4/devices/scan`, {
        method: "POST",
      })
      if (!res.ok) {
        // 404 or other error — fall back to re-fetching the device list
        await fetchDevices()
      } else {
        const data = await res.json()
        const raw: ApiDevice[] = Array.isArray(data) ? data : (data.devices ?? [])
        setDevices(raw.map(mapApiDevice))
        setFetchError(false)
      }
    } catch {
      // Network error — fall back to re-fetching
      await fetchDevices()
    } finally {
      setScanning(false)
    }
  }

  const sendCommandToDevice = async (device: Device, cmd: string) => {
    let response: string
    try {
      const res = await fetch(`http://${device.ip}:8000/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: cmd })
      })
      const data = await res.json()
      response = data.response ?? JSON.stringify(data)
    } catch (e) {
      response = `Error: ${e instanceof Error ? e.message : String(e)}`
    }
    setCommandLog(prev => [
      { device: device.name, cmd, response, time: new Date() },
      ...prev,
    ].slice(0, 5))
  }

  const getStatusColor = (status: string): "default" | "secondary" | "destructive" | "outline" => {
    switch (status) {
      case "online": return "default"
      case "busy": return "secondary"
      default: return "destructive"
    }
  }

  const getTypeIcon = (type: string) => {
    switch (type) {
      case "drone": return "🚁"
      case "vehicle": return "🚗"
      case "sensor": return "📡"
      default: return "🤖"
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Fleet Management</h2>
          <p className="text-muted-foreground">Multi-device discovery and control</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={scanNetwork} disabled={scanning || loading}>
            <RefreshCw className={`h-4 w-4 mr-2 ${scanning ? "animate-spin" : ""}`} />
            {scanning ? "Scanning..." : "Scan Network"}
          </Button>
          <Button>
            <Plus className="h-4 w-4 mr-2" />
            Add Device
          </Button>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        {/* Device List */}
        <Card className="md:col-span-1">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Radio className="h-5 w-5" />
              Discovered Devices
            </CardTitle>
            <CardDescription>
              {loading
                ? "Loading devices…"
                : `${devices.filter(d => d.status === "online").length} of ${devices.length} online`}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[400px]">
              <div className="space-y-2">
                {loading ? (
                  <>
                    <Skeleton className="h-16 w-full rounded-lg" />
                    <Skeleton className="h-16 w-full rounded-lg" />
                    <Skeleton className="h-16 w-full rounded-lg" />
                  </>
                ) : fetchError ? (
                  <div className="flex flex-col items-center justify-center h-[300px] gap-3 text-muted-foreground">
                    <WifiOff className="h-8 w-8" />
                    <p className="text-sm text-center">Could not reach hardware API.</p>
                    <p className="text-xs text-center">Connect to hardware and scan the network.</p>
                    <Button variant="outline" size="sm" onClick={scanNetwork} disabled={scanning}>
                      <RefreshCw className={`h-4 w-4 mr-2 ${scanning ? "animate-spin" : ""}`} />
                      Retry
                    </Button>
                  </div>
                ) : devices.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-[300px] gap-3 text-muted-foreground">
                    <Radio className="h-8 w-8" />
                    <p className="text-sm">No devices found.</p>
                    <Button variant="outline" size="sm" onClick={scanNetwork} disabled={scanning}>
                      <RefreshCw className={`h-4 w-4 mr-2 ${scanning ? "animate-spin" : ""}`} />
                      Scan Network
                    </Button>
                  </div>
                ) : (
                  devices.map(device => (
                    <div
                      key={device.id}
                      className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                        selectedDevice?.id === device.id ? "border-primary bg-muted" : "hover:bg-muted/50"
                      }`}
                      onClick={() => setSelectedDevice(device)}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-xl">{getTypeIcon(device.type)}</span>
                          <div>
                            <div className="font-medium">{device.name}</div>
                            <div className="text-xs text-muted-foreground">{device.hostname}</div>
                          </div>
                        </div>
                        <Badge variant={getStatusColor(device.status)}>
                          {device.status}
                        </Badge>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>

        {/* Device Details */}
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Monitor className="h-5 w-5" />
              {selectedDevice ? selectedDevice.name : "Select a Device"}
            </CardTitle>
            <CardDescription>
              {selectedDevice ? `${selectedDevice.ip}:${selectedDevice.port}` : "Click on a device to view details"}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {selectedDevice ? (
              <div className="space-y-6">
                {/* Device Info */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="text-xs text-muted-foreground">Status</div>
                    <div className="flex items-center gap-2 mt-1">
                      {selectedDevice.status === "online" ? (
                        <Wifi className="h-4 w-4 text-green-500" />
                      ) : (
                        <WifiOff className="h-4 w-4 text-red-500" />
                      )}
                      <span className="capitalize">{selectedDevice.status}</span>
                    </div>
                  </div>
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="text-xs text-muted-foreground">Type</div>
                    <div className="flex items-center gap-2 mt-1">
                      <span>{getTypeIcon(selectedDevice.type)}</span>
                      <span className="capitalize">{selectedDevice.type}</span>
                    </div>
                  </div>
                  {selectedDevice.battery !== undefined && (
                    <div className="p-3 bg-muted rounded-lg">
                      <div className="text-xs text-muted-foreground">Battery</div>
                      <div className="flex items-center gap-2 mt-1">
                        <Battery className="h-4 w-4" />
                        <span>{selectedDevice.battery}%</span>
                      </div>
                    </div>
                  )}
                  <div className="p-3 bg-muted rounded-lg">
                    <div className="text-xs text-muted-foreground">Last Seen</div>
                    <div className="text-sm mt-1">
                      {selectedDevice.lastSeen.toLocaleTimeString()}
                    </div>
                  </div>
                </div>

                {/* Capabilities */}
                <div>
                  <div className="text-sm font-medium mb-2">Capabilities</div>
                  <div className="flex flex-wrap gap-2">
                    {selectedDevice.capabilities.length > 0
                      ? selectedDevice.capabilities.map(cap => (
                          <Badge key={cap} variant="outline">{cap}</Badge>
                        ))
                      : <span className="text-xs text-muted-foreground">None reported</span>
                    }
                  </div>
                </div>

                {/* Send Command */}
                <div>
                  <div className="text-sm font-medium mb-2">Send Command</div>
                  <div className="flex gap-2">
                    <Input
                      placeholder="Enter command (e.g., status, move forward)"
                      value={command}
                      onChange={(e) => setCommand(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && command) {
                          sendCommandToDevice(selectedDevice, command)
                          setCommand("")
                        }
                      }}
                    />
                    <Button
                      onClick={() => {
                        if (command) {
                          sendCommandToDevice(selectedDevice, command)
                          setCommand("")
                        }
                      }}
                      disabled={selectedDevice.status !== "online"}
                    >
                      <Send className="h-4 w-4" />
                    </Button>
                  </div>

                  {/* Command Log */}
                  {commandLog.length > 0 && (
                    <div className="mt-3 space-y-1">
                      {commandLog.map((entry, i) => (
                        <div key={i} className="font-mono text-xs bg-muted rounded px-2 py-1 leading-snug">
                          <span className="text-muted-foreground">[{entry.time.toLocaleTimeString()}] </span>
                          <span className="text-primary">{entry.device} &gt;</span>
                          <span className="ml-1">{entry.cmd}</span>
                          <span className="text-muted-foreground"> → {entry.response}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Quick Actions */}
                <div>
                  <div className="text-sm font-medium mb-2">Quick Actions</div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => sendCommandToDevice(selectedDevice, "status")}
                      disabled={selectedDevice.status !== "online"}
                    >
                      Status
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => sendCommandToDevice(selectedDevice, "help")}
                      disabled={selectedDevice.status !== "online"}
                    >
                      Help
                    </Button>
                    <Button
                      variant="destructive"
                      size="sm"
                      onClick={() => sendCommandToDevice(selectedDevice, "emergency stop")}
                      disabled={selectedDevice.status !== "online"}
                    >
                      E-Stop
                    </Button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                Select a device from the list to view details and send commands
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
