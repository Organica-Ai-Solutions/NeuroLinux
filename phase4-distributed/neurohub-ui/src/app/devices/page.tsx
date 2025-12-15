"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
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
  Power,
  Loader2,
  Search,
  X,
  AlertCircle
} from "lucide-react"
import { type Device } from "@/lib/api"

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

// Dynamic API URL
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}

// Federation service for device discovery
const getFederationBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8002`
  }
  return 'http://localhost:8002'
}

export default function DevicesPage() {
  const [devices, setDevices] = useState<Device[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedDevice, setSelectedDevice] = useState<Device | null>(null)
  const [showAddDialog, setShowAddDialog] = useState(false)
  const [searchFilter, setSearchFilter] = useState('')
  const [activeTab, setActiveTab] = useState('all')
  
  // Add device form state
  const [newDeviceName, setNewDeviceName] = useState('')
  const [newDeviceIp, setNewDeviceIp] = useState('')
  const [addingDevice, setAddingDevice] = useState(false)

  const fetchDevices = async () => {
    try {
      setError(null)
      const API_BASE = getApiBase()
      const FEDERATION_BASE = getFederationBase()
      
      // Try multiple endpoints
      let data: Device[] = []
      
      // Try NIS integration first
      try {
        const resp = await fetch(`${API_BASE}/v4/devices`, { signal: AbortSignal.timeout(5000) })
        if (resp.ok) {
          data = await resp.json()
        }
      } catch {
        // Try federation service
        try {
          const fedResp = await fetch(`${FEDERATION_BASE}/devices`, { signal: AbortSignal.timeout(5000) })
          if (fedResp.ok) {
            const fedData = await fedResp.json()
            // Transform federation format to Device format
            data = (fedData.devices || []).map((d: any) => ({
              id: d.device_id || d.id,
              name: d.name || d.device_id,
              platform: d.platform || 'raspberrypi5',
              status: d.status || 'offline',
              ip: d.address || d.ip || 'unknown',
              lastSeen: d.last_seen || new Date().toISOString(),
              metrics: d.metrics || null
            }))
          }
        } catch {
          // Both failed
        }
      }
      
      setDevices(data)
      if (data.length > 0 && !selectedDevice) {
        setSelectedDevice(data[0])
      }
      
      if (data.length === 0) {
        setError('No devices found. Start device discovery or add a device manually.')
      }
    } catch (err) {
      setError('Failed to connect to backend services')
      console.error("Failed to fetch devices:", err)
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  const handleRefresh = async () => {
    setRefreshing(true)
    await fetchDevices()
  }

  const [discoveryRunning, setDiscoveryRunning] = useState(false)
  const [deviceHealth, setDeviceHealth] = useState<Record<string, 'checking' | 'healthy' | 'unhealthy'>>({})

  // Start mDNS discovery
  const startDiscovery = async () => {
    const FEDERATION_BASE = getFederationBase()
    try {
      setDiscoveryRunning(true)
      await fetch(`${FEDERATION_BASE}/discovery/start`, { method: 'POST' })
      // Poll for new devices
      setTimeout(fetchDevices, 3000)
      setTimeout(() => setDiscoveryRunning(false), 10000)
    } catch (err) {
      setError('Failed to start discovery')
      setDiscoveryRunning(false)
    }
  }

  // Check device health
  const checkDeviceHealth = async (device: Device) => {
    setDeviceHealth(prev => ({ ...prev, [device.id]: 'checking' }))
    try {
      const resp = await fetch(`http://${device.ip}:8002/health`, { 
        signal: AbortSignal.timeout(3000) 
      })
      setDeviceHealth(prev => ({ 
        ...prev, 
        [device.id]: resp.ok ? 'healthy' : 'unhealthy' 
      }))
    } catch {
      setDeviceHealth(prev => ({ ...prev, [device.id]: 'unhealthy' }))
    }
  }

  // Check all devices health
  const checkAllHealth = async () => {
    for (const device of devices) {
      await checkDeviceHealth(device)
    }
  }

  // Send command to device
  const sendDeviceCommand = async (device: Device, command: string) => {
    try {
      const resp = await fetch(`http://${device.ip}:8080/v4/nis/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: command })
      })
      if (resp.ok) {
        const data = await resp.json()
        alert(`Command sent: ${data.response || 'OK'}`)
      } else {
        alert('Command failed')
      }
    } catch {
      alert('Failed to connect to device')
    }
  }

  const handleAddDevice = async () => {
    if (!newDeviceName || !newDeviceIp) {
      alert('Please enter device name and IP address')
      return
    }
    
    setAddingDevice(true)
    try {
      const FEDERATION_BASE = getFederationBase()
      const resp = await fetch(`${FEDERATION_BASE}/devices/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_id: `manual-${Date.now()}`,
          name: newDeviceName,
          address: newDeviceIp,
          port: 8002
        })
      })
      
      if (resp.ok) {
        setShowAddDialog(false)
        setNewDeviceName('')
        setNewDeviceIp('')
        await fetchDevices()
      } else {
        const errData = await resp.json().catch(() => ({}))
        alert(`Failed to add device: ${errData.detail || resp.statusText}`)
      }
    } catch (err) {
      alert('Failed to connect to federation service')
    } finally {
      setAddingDevice(false)
    }
  }

  useEffect(() => {
    fetchDevices()
    // Auto-refresh every 30 seconds
    const interval = setInterval(fetchDevices, 30000)
    return () => clearInterval(interval)
  }, [])
  
  // Filter devices based on search and tab
  const filteredDevices = devices.filter(d => {
    const matchesSearch = searchFilter === '' || 
      d.name.toLowerCase().includes(searchFilter.toLowerCase()) ||
      d.ip.toLowerCase().includes(searchFilter.toLowerCase())
    
    const matchesTab = activeTab === 'all' ||
      (activeTab === 'raspberrypi' && d.platform.includes('raspberry')) ||
      (activeTab === 'jetson' && d.platform.includes('jetson')) ||
      (activeTab === 'x86' && d.platform.includes('x86'))
    
    return matchesSearch && matchesTab
  })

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
          {/* Search Filter */}
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search devices..."
              value={searchFilter}
              onChange={(e) => setSearchFilter(e.target.value)}
              className="pl-9 w-64"
            />
            {searchFilter && (
              <button
                onClick={() => setSearchFilter('')}
                className="absolute right-3 top-1/2 -translate-y-1/2"
              >
                <X className="h-4 w-4 text-muted-foreground hover:text-foreground" />
              </button>
            )}
          </div>
          <Button variant="outline" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={`mr-2 h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Refreshing...' : 'Refresh'}
          </Button>
          <Button variant="outline" onClick={startDiscovery} disabled={discoveryRunning}>
            <Wifi className={`mr-2 h-4 w-4 ${discoveryRunning ? 'animate-pulse' : ''}`} />
            {discoveryRunning ? 'Discovering...' : 'Discover'}
          </Button>
          <Button variant="outline" onClick={checkAllHealth}>
            <Server className="mr-2 h-4 w-4" />
            Check Health
          </Button>
          <Button onClick={() => setShowAddDialog(true)}>
            <Plus className="mr-2 h-4 w-4" />
            Add Device
          </Button>
        </div>
      </div>

      {/* Add Device Dialog */}
      {showAddDialog && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Add Device</CardTitle>
              <CardDescription>Manually register a NeuroLinux device</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="deviceName">Device Name</Label>
                <Input
                  id="deviceName"
                  placeholder="e.g., Pi5-Robot-01"
                  value={newDeviceName}
                  onChange={(e) => setNewDeviceName(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="deviceIp">IP Address</Label>
                <Input
                  id="deviceIp"
                  placeholder="e.g., 192.168.1.100"
                  value={newDeviceIp}
                  onChange={(e) => setNewDeviceIp(e.target.value)}
                />
              </div>
              <div className="flex gap-2 pt-4">
                <Button variant="outline" className="flex-1" onClick={() => setShowAddDialog(false)}>
                  Cancel
                </Button>
                <Button className="flex-1" onClick={handleAddDevice} disabled={addingDevice}>
                  {addingDevice ? (
                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Adding...</>
                  ) : (
                    <><Plus className="mr-2 h-4 w-4" /> Add Device</>
                  )}
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Error State */}
      {error && (
        <Card className="border-yellow-500/50 bg-yellow-500/10">
          <CardContent className="flex items-center gap-3 py-4">
            <AlertCircle className="h-5 w-5 text-yellow-500" />
            <p className="text-sm text-yellow-500">{error}</p>
            <Button variant="outline" size="sm" className="ml-auto" onClick={handleRefresh}>
              Retry
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Loading State */}
      {loading && (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
        </div>
      )}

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

      {!loading && (
      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList>
          <TabsTrigger value="all">All Devices ({devices.length})</TabsTrigger>
          <TabsTrigger value="raspberrypi">
            🍓 Raspberry Pi ({devices.filter(d => d.platform.includes('raspberry')).length})
          </TabsTrigger>
          <TabsTrigger value="jetson">
            🟢 Jetson ({devices.filter(d => d.platform.includes('jetson')).length})
          </TabsTrigger>
          <TabsTrigger value="x86">
            💻 x86-64 ({devices.filter(d => d.platform.includes('x86')).length})
          </TabsTrigger>
        </TabsList>

        <TabsContent value={activeTab} className="space-y-4">
          {filteredDevices.length === 0 ? (
            <Card>
              <CardContent className="flex flex-col items-center justify-center py-12 text-center">
                <Server className="h-12 w-12 text-muted-foreground mb-4" />
                <p className="text-lg font-medium">No devices found</p>
                <p className="text-sm text-muted-foreground mt-1">
                  {searchFilter ? 'Try a different search term' : 'Add a device or start discovery'}
                </p>
              </CardContent>
            </Card>
          ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {filteredDevices.map((device) => {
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
                    <div className="flex gap-2">
                      {deviceHealth[device.id] && (
                        <Badge variant={deviceHealth[device.id] === 'healthy' ? 'default' : deviceHealth[device.id] === 'checking' ? 'secondary' : 'destructive'}>
                          {deviceHealth[device.id] === 'checking' ? '...' : deviceHealth[device.id] === 'healthy' ? '✓' : '✗'}
                        </Badge>
                      )}
                      <Badge variant={device.status === 'online' ? 'default' : device.status === 'warning' ? 'secondary' : 'outline'}>
                        <span className={`mr-1 h-2 w-2 rounded-full ${statusColors[device.status]}`} />
                        {device.status}
                      </Badge>
                    </div>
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
          )}
        </TabsContent>
      </Tabs>
      )}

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
