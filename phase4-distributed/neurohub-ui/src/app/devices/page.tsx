"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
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
import { AddDeviceWizard } from "@/components/wizards"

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
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

const getAgentBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8085`
  }
  return 'http://localhost:8085'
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
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [addingDevice, setAddingDevice] = useState(false)

  const fetchDevices = async () => {
    try {
      setError(null)
      const API_BASE = getApiBase()
      const data: Device[] = []

      // ── 1. Pi (self) — NIS health + metrics ──────────────────────────────
      try {
        const [hResp, mResp] = await Promise.all([
          fetch(`${API_BASE}/health`,         { signal: AbortSignal.timeout(5000) }),
          fetch(`${API_BASE}/system/metrics`, { signal: AbortSignal.timeout(5000) }),
        ])
        const h = hResp.ok  ? await hResp.json()  : {}
        const m = mResp.ok  ? await mResp.json()  : {}
        data.push({
          id:       'pi-primary',
          name:     `NeuroLinux Pi (Primary) — NIS v${h.version ?? '4.0'}`,
          platform: 'raspberrypi5',
          status:   hResp.ok ? 'online' : 'offline',
          ip:       window.location.hostname,
          lastSeen: new Date().toISOString(),
          metrics:  mResp.ok ? {
            cpu:         m.cpu_usage         ?? 0,
            memory:      m.memory_usage      ?? 0,
            disk:        m.disk_usage        ?? 0,
            temperature: m.temperature       ?? 0,
          } : undefined,
        } as unknown as Device)
      } catch { /* Pi unreachable */ }

      // ── 2. Agent :8085 ───────────────────────────────────────────────────
      try {
        const r = await fetch(`${getAgentBase()}/health`, { signal: AbortSignal.timeout(4000) })
        const a = r.ok ? await r.json() : {}
        data.push({
          id:       'pi-agent',
          name:     `NeuroLinux Agent${a.version ? ' v'+a.version : ''}`,
          platform: 'raspberrypi5',
          status:   r.ok ? 'online' : 'offline',
          ip:       `${window.location.hostname}:8085`,
          lastSeen: new Date().toISOString(),
          metrics:  undefined,
        } as unknown as Device)
      } catch {
        data.push({ id:'pi-agent', name:'NeuroLinux Agent', platform:'raspberrypi5', status:'offline', ip:`${window.location.hostname}:8085`, lastSeen: new Date().toISOString(), metrics: undefined } as unknown as Device)
      }

      // ── 3. H100 GPU Server (via NIS shell curl) ──────────────────────────
      try {
        const shellResp = await fetch(`${API_BASE}/system/shell`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cmd: 'curl -s --max-time 4 http://172.16.1.83:8100/health 2>/dev/null || echo \'{}\'' }),
          signal: AbortSignal.timeout(8000),
        })
        const shell = shellResp.ok ? await shellResp.json() : {}
        const h100raw = JSON.parse((shell.output || '{}').trim())
        const h100ok = !h100raw.error && !!h100raw.status
        data.push({
          id:       'h100-gpu',
          name:     'H100 GPU Server (8× H100 SXM5)',
          platform: 'x86-64',
          status:   h100ok ? 'online' : 'offline',
          ip:       '172.16.1.83:8100',
          lastSeen: new Date().toISOString(),
          metrics:  undefined,
        } as unknown as Device)
      } catch {
        data.push({ id:'h100-gpu', name:'H100 GPU Server (8× H100 SXM5)', platform:'x86-64', status:'offline', ip:'172.16.1.83:8100', lastSeen: new Date().toISOString(), metrics: undefined } as unknown as Device)
      }

      setDevices(data)
      if (data.length > 0 && !selectedDevice) setSelectedDevice(data[0])
    } catch (err) {
      setError('Failed to connect to NIS Protocol')
      console.error('Failed to fetch devices:', err)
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

  // Refresh all devices
  const startDiscovery = async () => {
    try {
      setDiscoveryRunning(true)
      await fetchDevices()
    } finally {
      setDiscoveryRunning(false)
    }
  }

  // Check device health via NIS
  const checkDeviceHealth = async (device: Device) => {
    setDeviceHealth(prev => ({ ...prev, [device.id]: 'checking' }))
    try {
      const base = device.id === 'pi-agent'
        ? getAgentBase()
        : device.id === 'h100-gpu'
          ? null  // checked via NIS shell
          : getApiBase()
      if (!base) { setDeviceHealth(prev => ({ ...prev, [device.id]: 'unhealthy' })); return }
      const resp = await fetch(`${base}/health`, { signal: AbortSignal.timeout(4000) })
      setDeviceHealth(prev => ({ ...prev, [device.id]: resp.ok ? 'healthy' : 'unhealthy' }))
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

  // Send command via NIS /chat
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const sendDeviceCommand = async (_device: Device, command: string) => {
    try {
      const resp = await fetch(`${getApiBase()}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: command })
      })
      if (resp.ok) {
        const data = await resp.json()
        alert(`Response: ${data.response || 'OK'}`)
      } else {
        alert('Command failed')
      }
    } catch {
      alert('Failed to connect to NIS Protocol')
    }
  }

  // handleAddDevice - local state only (no federation service)
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const handleAddDevice = async () => {
    if (!newDeviceName || !newDeviceIp) {
      alert('Please enter device name and IP address')
      return
    }
    setAddingDevice(true)
    try {
      // Add as a local device entry
      const newDev = {
        id: `manual-${Date.now()}`,
        name: newDeviceName,
        platform: 'x86-64',
        status: 'offline',
        ip: newDeviceIp,
        lastSeen: new Date().toISOString(),
        metrics: undefined,
      } as unknown as Device
      setDevices(prev => [...prev, newDev])
      setShowAddDialog(false)
      setNewDeviceName('')
      setNewDeviceIp('')
    } finally {
      setAddingDevice(false)
    }
  }

  useEffect(() => {
    fetchDevices()
    // Auto-refresh every 30 seconds
    const interval = setInterval(fetchDevices, 30000)
    return () => clearInterval(interval)
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

      {/* Add Device Wizard */}
      <AddDeviceWizard
        isOpen={showAddDialog}
        onClose={() => setShowAddDialog(false)}
        onAdded={() => fetchDevices()}
      />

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
                    await fetch(`${getApiBase()}/system/shell`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cmd: 'sudo reboot' }) })
                    alert('Reboot command sent')
                  }
                }}>
                  <RefreshCw className="mr-2 h-4 w-4" />
                  Reboot
                </Button>
                <Button variant="destructive" size="sm" onClick={async () => {
                  if (confirm('Shutdown this device? This will power off the system.')) {
                    await fetch(`${getApiBase()}/system/shell`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cmd: 'sudo shutdown now' }) })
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
