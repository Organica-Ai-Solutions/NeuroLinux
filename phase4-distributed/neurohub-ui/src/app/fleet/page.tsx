"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Radio, Wifi, WifiOff, Plus, RefreshCw,
  Monitor, Battery, Send
} from "lucide-react"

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

const mockDevices: Device[] = [
  {
    id: "neuro-001",
    name: "NeuroLinux Primary",
    hostname: "NeuroLinux.local",
    ip: "192.168.1.100",
    port: 8080,
    status: "online",
    type: "robot",
    battery: 78,
    lastSeen: new Date(),
    capabilities: ["motor", "camera", "can", "ai"]
  },
  {
    id: "neuro-002",
    name: "Drone Alpha",
    hostname: "neuro-drone-1.local",
    ip: "192.168.1.101",
    port: 8080,
    status: "online",
    type: "drone",
    battery: 92,
    lastSeen: new Date(),
    capabilities: ["motor", "camera", "gps", "imu"]
  },
  {
    id: "neuro-003",
    name: "Sensor Node",
    hostname: "neuro-sensor.local",
    ip: "192.168.1.102",
    port: 8080,
    status: "offline",
    type: "sensor",
    lastSeen: new Date(Date.now() - 300000),
    capabilities: ["temperature", "humidity", "motion"]
  }
]

export default function FleetPage() {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [devices, setDevices] = useState<Device[]>(mockDevices)
  const [selectedDevice, setSelectedDevice] = useState<Device | null>(null)
  const [scanning, setScanning] = useState(false)
  const [command, setCommand] = useState("")

  const scanNetwork = async () => {
    setScanning(true)
    // Simulate network scan
    await new Promise(r => setTimeout(r, 2000))
    setScanning(false)
  }

  const sendCommandToDevice = async (device: Device, cmd: string) => {
    try {
      const res = await fetch(`http://${device.ip}:8000/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: cmd })
      })
      const data = await res.json()
      alert(`Response from ${device.name}: ${data.response || JSON.stringify(data)}`)
    } catch (e) {
      alert(`Failed to send command to ${device.name}: ${e}`)
    }
  }

  const getStatusColor = (status: string) => {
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
          <Button variant="outline" onClick={scanNetwork} disabled={scanning}>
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
              {devices.filter(d => d.status === "online").length} of {devices.length} online
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[400px]">
              <div className="space-y-2">
                {devices.map(device => (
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
                ))}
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
                    {selectedDevice.capabilities.map(cap => (
                      <Badge key={cap} variant="outline">{cap}</Badge>
                    ))}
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
