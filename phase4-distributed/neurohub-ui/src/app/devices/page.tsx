"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { 
  Server, 
  Cpu, 
  HardDrive, 
  Thermometer, 
  Wifi,
  WifiOff,
  RefreshCw,
  Plus,
  Terminal,
  Power
} from "lucide-react"
import { api, type Device } from "@/lib/api"

const platformInfo: Record<string, { name: string; icon: string; color: string }> = {
  'raspberrypi5': { name: 'Raspberry Pi 5', icon: '🍓', color: 'text-pink-500' },
  'jetson-orin-nano': { name: 'Jetson Orin Nano', icon: '🟢', color: 'text-green-500' },
  'x86-64': { name: 'x86-64', icon: '💻', color: 'text-blue-500' },
}

const statusColors: Record<string, string> = {
  online: "bg-green-500",
  offline: "bg-gray-500",
  warning: "bg-yellow-500",
}

export default function DevicesPage() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedDevice, setSelectedDevice] = useState<Device | null>(null)

  useEffect(() => {
    const fetchDevices = async () => {
      try {
        const data = await api.getDevices()
        setDevices(data)
        if (data.length > 0) setSelectedDevice(data[0])
      } catch (error) {
        console.error("Failed to fetch devices:", error)
      } finally {
        setLoading(false)
      }
    }

    fetchDevices()
  }, [])

  const onlineDevices = devices.filter(d => d.status === 'online')
  const offlineDevices = devices.filter(d => d.status === 'offline')

  const getStatusColor = (value: number) => {
    if (value < 50) return "text-green-500"
    if (value < 80) return "text-yellow-500"
    return "text-red-500"
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Edge Devices</h2>
          <p className="text-muted-foreground">
            NeuroLinux devices running NIS Protocol
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline">
            <RefreshCw className="mr-2 h-4 w-4" />
            Refresh
          </Button>
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            Add Device
          </Button>
        </div>
      </div>

      {/* Quick Stats */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Devices</CardTitle>
            <Server className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{devices.length}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Online</CardTitle>
            <Wifi className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">{onlineDevices.length}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Offline</CardTitle>
            <WifiOff className="h-4 w-4 text-gray-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-gray-500">{offlineDevices.length}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Warnings</CardTitle>
            <Thermometer className="h-4 w-4 text-yellow-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-yellow-500">
              {devices.filter(d => d.status === 'warning').length}
            </div>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="all" className="space-y-4">
        <TabsList>
          <TabsTrigger value="all">All Devices</TabsTrigger>
          <TabsTrigger value="raspberrypi">Raspberry Pi</TabsTrigger>
          <TabsTrigger value="jetson">Jetson</TabsTrigger>
          <TabsTrigger value="x86">x86-64</TabsTrigger>
        </TabsList>

        <TabsContent value="all" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {devices.map((device) => {
              const platform = platformInfo[device.platform] || { name: device.platform, icon: '📟', color: 'text-gray-500' }
              return (
                <Card 
                  key={device.id}
                  className={`cursor-pointer transition-all hover:border-primary ${
                    selectedDevice?.id === device.id ? 'border-primary' : ''
                  }`}
                  onClick={() => setSelectedDevice(device)}
                >
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <div className="flex items-center gap-3">
                      <span className="text-2xl">{platform.icon}</span>
                      <div>
                        <CardTitle className="text-base">{device.name}</CardTitle>
                        <CardDescription>{platform.name} • {device.ip}</CardDescription>
                      </div>
                    </div>
                    <Badge variant={device.status === 'online' ? 'default' : device.status === 'warning' ? 'secondary' : 'outline'}>
                      <span className={`mr-1 h-2 w-2 rounded-full ${statusColors[device.status]}`} />
                      {device.status}
                    </Badge>
                  </CardHeader>
                  <CardContent>
                    {device.status === 'online' && device.metrics ? (
                      <div className="grid grid-cols-4 gap-4">
                        <div className="space-y-1">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <Cpu className="h-3 w-3" />
                            CPU
                          </div>
                          <p className={`text-sm font-medium ${getStatusColor(device.metrics.cpu)}`}>
                            {device.metrics.cpu}%
                          </p>
                          <Progress value={device.metrics.cpu} className="h-1" />
                        </div>
                        <div className="space-y-1">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <Server className="h-3 w-3" />
                            RAM
                          </div>
                          <p className={`text-sm font-medium ${getStatusColor(device.metrics.memory)}`}>
                            {device.metrics.memory}%
                          </p>
                          <Progress value={device.metrics.memory} className="h-1" />
                        </div>
                        <div className="space-y-1">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <HardDrive className="h-3 w-3" />
                            Disk
                          </div>
                          <p className={`text-sm font-medium ${getStatusColor(device.metrics.disk)}`}>
                            {device.metrics.disk}%
                          </p>
                          <Progress value={device.metrics.disk} className="h-1" />
                        </div>
                        <div className="space-y-1">
                          <div className="flex items-center gap-1 text-xs text-muted-foreground">
                            <Thermometer className="h-3 w-3" />
                            Temp
                          </div>
                          <p className={`text-sm font-medium ${device.metrics.temperature > 70 ? 'text-red-500' : device.metrics.temperature > 55 ? 'text-yellow-500' : 'text-green-500'}`}>
                            {device.metrics.temperature}°C
                          </p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-muted-foreground">
                        Last seen: {new Date(device.lastSeen).toLocaleString()}
                      </p>
                    )}
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </TabsContent>

        <TabsContent value="raspberrypi">
          <div className="grid gap-4 md:grid-cols-2">
            {devices.filter(d => d.platform === 'raspberrypi5').map(device => (
              <Card key={device.id}>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    🍓 {device.name}
                  </CardTitle>
                  <CardDescription>{device.ip}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="jetson">
          <div className="grid gap-4 md:grid-cols-2">
            {devices.filter(d => d.platform === 'jetson-orin-nano').map(device => (
              <Card key={device.id}>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    🟢 {device.name}
                  </CardTitle>
                  <CardDescription>{device.ip}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="x86">
          <div className="grid gap-4 md:grid-cols-2">
            {devices.filter(d => d.platform === 'x86-64').map(device => (
              <Card key={device.id}>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    💻 {device.name}
                  </CardTitle>
                  <CardDescription>{device.ip}</CardDescription>
                </CardHeader>
              </Card>
            ))}
          </div>
        </TabsContent>
      </Tabs>

      {/* Device Details */}
      {selectedDevice && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <span className="text-3xl">
                  {platformInfo[selectedDevice.platform]?.icon || '📟'}
                </span>
                <div>
                  <CardTitle>{selectedDevice.name}</CardTitle>
                  <CardDescription>
                    {platformInfo[selectedDevice.platform]?.name} • {selectedDevice.ip}
                  </CardDescription>
                </div>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" onClick={() => window.open(`/terminal`, '_self')}>
                  <Terminal className="mr-2 h-4 w-4" />
                  Terminal
                </Button>
                <Button variant="outline" size="sm" onClick={async () => {
                  if (confirm('Reboot this device?')) {
                    const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
                    await fetch(`${apiBase}/v4/nis/chat?message=reboot`, { method: 'POST' })
                    alert('Reboot command sent')
                  }
                }}>
                  <RefreshCw className="mr-2 h-4 w-4" />
                  Reboot
                </Button>
                <Button variant="destructive" size="sm" onClick={async () => {
                  if (confirm('Shutdown this device? This will power off the system.')) {
                    const apiBase2 = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
                    await fetch(`${apiBase2}/v4/nis/chat?message=shutdown`, { method: 'POST' })
                    alert('Shutdown command sent')
                  }
                }}>
                  <Power className="mr-2 h-4 w-4" />
                  Shutdown
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-5">
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Status</p>
                <Badge variant={selectedDevice.status === 'online' ? 'default' : 'outline'}>
                  {selectedDevice.status}
                </Badge>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Platform</p>
                <p className="font-medium">{platformInfo[selectedDevice.platform]?.name}</p>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">IP Address</p>
                <p className="font-medium font-mono">{selectedDevice.ip}</p>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Last Seen</p>
                <p className="font-medium">
                  {new Date(selectedDevice.lastSeen).toLocaleString()}
                </p>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">NIS Protocol</p>
                <p className="font-medium">v4.0.0</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
