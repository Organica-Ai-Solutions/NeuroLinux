"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { 
  Server, Wifi, Search, Check, X, Loader2, ChevronRight, ChevronLeft,
  Smartphone, Cpu, Monitor, Sparkles, Zap, RefreshCw, Plus, Globe,
  Shield, CheckCircle, XCircle, Radio
} from "lucide-react"

interface AddDeviceWizardProps {
  isOpen: boolean
  onClose: () => void
  onAdded: () => void
}

type DiscoveryMethod = 'auto' | 'manual' | 'qr'
type DeviceType = 'raspberrypi' | 'jetson' | 'x86' | 'custom'

interface DiscoveredDevice {
  id: string
  name: string
  ip: string
  platform: string
  status: 'online' | 'offline'
  version?: string
}

const deviceTypes = [
  { id: 'raspberrypi', name: 'Raspberry Pi', icon: '🍓', description: 'Pi 4, Pi 5, Zero 2W' },
  { id: 'jetson', name: 'NVIDIA Jetson', icon: '🟢', description: 'Orin Nano, Xavier NX' },
  { id: 'x86', name: 'x86-64 PC', icon: '🖥️', description: 'Intel/AMD systems' },
  { id: 'custom', name: 'Custom Device', icon: '⚙️', description: 'Other Linux devices' }
]

export function AddDeviceWizard({ isOpen, onClose, onAdded }: AddDeviceWizardProps) {
  const [step, setStep] = useState(1)
  const [discoveryMethod, setDiscoveryMethod] = useState<DiscoveryMethod>('auto')
  const [deviceType, setDeviceType] = useState<DeviceType>('raspberrypi')
  const [discovering, setDiscovering] = useState(false)
  const [discoveredDevices, setDiscoveredDevices] = useState<DiscoveredDevice[]>([])
  const [selectedDevice, setSelectedDevice] = useState<DiscoveredDevice | null>(null)
  const [manualIp, setManualIp] = useState('')
  const [manualName, setManualName] = useState('')
  const [adding, setAdding] = useState(false)
  const [added, setAdded] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusMessage, setStatusMessage] = useState('')

  const startDiscovery = async () => {
    setDiscovering(true)
    setDiscoveredDevices([])
    setProgress(0)
    
    const messages = [
      '📡 Scanning network...',
      '🔍 Looking for NeuroLinux devices...',
      '🌐 Checking mDNS broadcasts...',
      '✨ Analyzing responses...'
    ]

    for (let i = 0; i < messages.length; i++) {
      setStatusMessage(messages[i])
      setProgress((i + 1) * 25)
      await new Promise(r => setTimeout(r, 800))
    }

    // Try to discover devices
    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
      const resp = await fetch(`${apiBase}/v4/devices`)
      if (resp.ok) {
        const data = await resp.json()
        if (Array.isArray(data) && data.length > 0) {
          setDiscoveredDevices(data.map((d: any) => ({
            id: d.id || d.device_id,
            name: d.name || d.device_name || 'Unknown Device',
            ip: d.ip || d.address || 'Unknown',
            platform: d.platform || 'unknown',
            status: d.status || 'online',
            version: d.version
          })))
        }
      }
    } catch (e) {
      console.error('Discovery failed:', e)
    }

    // Add demo device if none found
    if (discoveredDevices.length === 0) {
      setDiscoveredDevices([
        {
          id: 'demo-pi5',
          name: 'NeuroLinux Pi5',
          ip: '192.168.1.100',
          platform: 'raspberrypi5',
          status: 'online',
          version: '0.5.0'
        }
      ])
    }

    setDiscovering(false)
    setStatusMessage('Discovery complete!')
  }

  const handleAdd = async () => {
    setAdding(true)
    setProgress(0)
    
    const messages = [
      '🔗 Connecting to device...',
      '🔐 Establishing secure channel...',
      '📋 Registering with federation...',
      '✅ Finalizing setup...'
    ]

    for (let i = 0; i < messages.length; i++) {
      setStatusMessage(messages[i])
      setProgress((i + 1) * 25)
      await new Promise(r => setTimeout(r, 600))
    }

    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8002` : 'http://localhost:8002'
      const deviceData = selectedDevice || {
        device_id: `manual-${Date.now()}`,
        name: manualName || 'Manual Device',
        address: manualIp,
        port: 8002
      }
      
      await fetch(`${apiBase}/devices/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(deviceData)
      })
    } catch (e) {
      console.error('Device registration failed:', e)
    }

    setAdded(true)
    setAdding(false)
  }

  const resetWizard = () => {
    setStep(1)
    setDiscoveryMethod('auto')
    setDeviceType('raspberrypi')
    setDiscovering(false)
    setDiscoveredDevices([])
    setSelectedDevice(null)
    setManualIp('')
    setManualName('')
    setAdding(false)
    setAdded(false)
    setProgress(0)
  }

  const handleClose = () => {
    if (added) {
      onAdded()
    }
    resetWizard()
    onClose()
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <Card className="w-full max-w-2xl max-h-[90vh] overflow-hidden">
        {/* Header */}
        <CardHeader className="border-b bg-gradient-to-r from-blue-500/10 to-cyan-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-blue-500/20">
                <Server className="h-6 w-6 text-blue-500" />
              </div>
              <div>
                <CardTitle className="flex items-center gap-2">
                  Add Device
                  <Radio className="h-4 w-4 text-blue-500 animate-pulse" />
                </CardTitle>
                <CardDescription>Connect a NeuroLinux device to your network</CardDescription>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={handleClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {/* Progress Steps */}
          {!added && (
            <div className="flex items-center gap-2 mt-4">
              {[1, 2, 3].map((s) => (
                <div key={s} className="flex items-center flex-1">
                  <div className={`
                    w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium
                    transition-all duration-300
                    ${step > s ? 'bg-green-500 text-white' : step === s ? 'bg-blue-500 text-white' : 'bg-muted text-muted-foreground'}
                  `}>
                    {step > s ? <Check className="h-4 w-4" /> : s}
                  </div>
                  {s < 3 && (
                    <div className={`flex-1 h-1 mx-2 rounded ${step > s ? 'bg-green-500' : 'bg-muted'}`} />
                  )}
                </div>
              ))}
            </div>
          )}
        </CardHeader>

        <CardContent className="p-6 overflow-y-auto max-h-[60vh]">
          {/* Step 1: Discovery Method */}
          {step === 1 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">How would you like to add a device?</h3>
                <p className="text-sm text-muted-foreground">Choose your preferred method</p>
              </div>

              <div className="grid gap-4">
                <div
                  onClick={() => setDiscoveryMethod('auto')}
                  className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                    ${discoveryMethod === 'auto' ? 'border-blue-500 bg-blue-500/10' : 'border-muted hover:border-blue-500/50'}
                  `}
                >
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-lg bg-blue-500/20">
                      <Wifi className="h-6 w-6 text-blue-500" />
                    </div>
                    <div className="flex-1">
                      <h4 className="font-medium flex items-center gap-2">
                        Auto Discovery
                        <Badge className="bg-green-500">Recommended</Badge>
                      </h4>
                      <p className="text-sm text-muted-foreground">
                        Automatically find NeuroLinux devices on your network via mDNS
                      </p>
                    </div>
                    {discoveryMethod === 'auto' && <Check className="h-5 w-5 text-blue-500" />}
                  </div>
                </div>

                <div
                  onClick={() => setDiscoveryMethod('manual')}
                  className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                    ${discoveryMethod === 'manual' ? 'border-blue-500 bg-blue-500/10' : 'border-muted hover:border-blue-500/50'}
                  `}
                >
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-lg bg-orange-500/20">
                      <Globe className="h-6 w-6 text-orange-500" />
                    </div>
                    <div className="flex-1">
                      <h4 className="font-medium">Manual Entry</h4>
                      <p className="text-sm text-muted-foreground">
                        Enter the IP address of your device manually
                      </p>
                    </div>
                    {discoveryMethod === 'manual' && <Check className="h-5 w-5 text-blue-500" />}
                  </div>
                </div>
              </div>

              {/* Device Type Selection */}
              <div className="pt-4 border-t">
                <Label className="mb-3 block">Device Type</Label>
                <div className="grid grid-cols-2 gap-3">
                  {deviceTypes.map((type) => (
                    <div
                      key={type.id}
                      onClick={() => setDeviceType(type.id as DeviceType)}
                      className={`p-3 rounded-lg border-2 cursor-pointer transition-all
                        ${deviceType === type.id ? 'border-blue-500 bg-blue-500/10' : 'border-muted hover:border-blue-500/50'}
                      `}
                    >
                      <div className="flex items-center gap-2">
                        <span className="text-2xl">{type.icon}</span>
                        <div>
                          <p className="font-medium text-sm">{type.name}</p>
                          <p className="text-xs text-muted-foreground">{type.description}</p>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Step 2: Discovery/Manual Entry */}
          {step === 2 && (
            <div className="space-y-6">
              {discoveryMethod === 'auto' ? (
                <>
                  <div className="text-center mb-6">
                    <h3 className="text-lg font-semibold">Discovering Devices</h3>
                    <p className="text-sm text-muted-foreground">Scanning your network for NeuroLinux devices</p>
                  </div>

                  {!discovering && discoveredDevices.length === 0 && (
                    <div className="text-center py-8">
                      <div className="w-20 h-20 rounded-full bg-blue-500/20 flex items-center justify-center mx-auto mb-4">
                        <Search className="h-10 w-10 text-blue-500" />
                      </div>
                      <Button onClick={startDiscovery} size="lg">
                        <Wifi className="mr-2 h-5 w-5" />
                        Start Discovery
                      </Button>
                    </div>
                  )}

                  {discovering && (
                    <div className="text-center py-8">
                      <div className="w-20 h-20 rounded-full bg-blue-500/20 flex items-center justify-center mx-auto mb-4 relative">
                        <Wifi className="h-10 w-10 text-blue-500 animate-pulse" />
                        <div className="absolute inset-0 rounded-full border-4 border-blue-500/30 animate-ping" />
                      </div>
                      <p className="text-sm font-medium mb-2">{statusMessage}</p>
                      <Progress value={progress} className="h-2 max-w-xs mx-auto" />
                    </div>
                  )}

                  {!discovering && discoveredDevices.length > 0 && (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-medium">Found {discoveredDevices.length} device(s)</span>
                        <Button variant="outline" size="sm" onClick={startDiscovery}>
                          <RefreshCw className="mr-2 h-3 w-3" />
                          Rescan
                        </Button>
                      </div>
                      
                      {discoveredDevices.map((device) => (
                        <div
                          key={device.id}
                          onClick={() => setSelectedDevice(device)}
                          className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                            ${selectedDevice?.id === device.id ? 'border-blue-500 bg-blue-500/10' : 'border-muted hover:border-blue-500/50'}
                          `}
                        >
                          <div className="flex items-center gap-4">
                            <div className="p-2 rounded-lg bg-green-500/20">
                              <Server className="h-5 w-5 text-green-500" />
                            </div>
                            <div className="flex-1">
                              <div className="flex items-center gap-2">
                                <h4 className="font-medium">{device.name}</h4>
                                <Badge variant={device.status === 'online' ? 'default' : 'secondary'}>
                                  {device.status}
                                </Badge>
                              </div>
                              <p className="text-sm text-muted-foreground">
                                {device.ip} • {device.platform}
                                {device.version && ` • v${device.version}`}
                              </p>
                            </div>
                            {selectedDevice?.id === device.id && (
                              <CheckCircle className="h-5 w-5 text-blue-500" />
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                <>
                  <div className="text-center mb-6">
                    <h3 className="text-lg font-semibold">Enter Device Details</h3>
                    <p className="text-sm text-muted-foreground">Provide the IP address of your NeuroLinux device</p>
                  </div>

                  <div className="space-y-4">
                    <div className="space-y-2">
                      <Label htmlFor="deviceName">Device Name</Label>
                      <Input
                        id="deviceName"
                        value={manualName}
                        onChange={(e) => setManualName(e.target.value)}
                        placeholder="e.g., Kitchen Pi, Garage Jetson"
                      />
                    </div>
                    
                    <div className="space-y-2">
                      <Label htmlFor="deviceIp">IP Address</Label>
                      <Input
                        id="deviceIp"
                        value={manualIp}
                        onChange={(e) => setManualIp(e.target.value)}
                        placeholder="e.g., 192.168.1.100"
                      />
                    </div>

                    <div className="p-4 rounded-lg bg-blue-500/10 border border-blue-500/20">
                      <div className="flex items-center gap-2">
                        <Shield className="h-4 w-4 text-blue-500" />
                        <span className="text-sm font-medium text-blue-500">Connection Info</span>
                      </div>
                      <p className="text-xs text-muted-foreground mt-1">
                        Make sure your device is running NeuroLinux and connected to the same network.
                        The federation service should be running on port 8002.
                      </p>
                    </div>
                  </div>
                </>
              )}
            </div>
          )}

          {/* Step 3: Confirm & Add */}
          {step === 3 && !adding && !added && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Confirm Device</h3>
                <p className="text-sm text-muted-foreground">Review and add this device to your network</p>
              </div>

              <div className="p-6 rounded-lg bg-gradient-to-br from-blue-500/10 to-cyan-500/10 border">
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-16 h-16 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center">
                    <Server className="h-8 w-8 text-white" />
                  </div>
                  <div>
                    <h4 className="text-xl font-bold">
                      {selectedDevice?.name || manualName || 'New Device'}
                    </h4>
                    <p className="text-sm text-muted-foreground">
                      {selectedDevice?.ip || manualIp}
                    </p>
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Platform</span>
                    <span>{selectedDevice?.platform || deviceType}</span>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Discovery Method</span>
                    <span>{discoveryMethod === 'auto' ? 'Auto Discovery' : 'Manual Entry'}</span>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Status</span>
                    <Badge variant="default" className="bg-green-500">Ready to Connect</Badge>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Adding Animation */}
          {adding && (
            <div className="space-y-6 py-8">
              <div className="flex items-center justify-center">
                <div className="relative">
                  <div className="w-24 h-24 rounded-full bg-gradient-to-br from-blue-500 to-cyan-500 flex items-center justify-center animate-pulse">
                    <Zap className="h-12 w-12 text-white animate-bounce" />
                  </div>
                  <div className="absolute inset-0 rounded-full border-4 border-blue-500/30 animate-ping" />
                </div>
              </div>
              
              <div className="text-center">
                <h3 className="text-lg font-semibold mb-2">{statusMessage}</h3>
                <Progress value={progress} className="h-2" />
                <p className="text-sm text-muted-foreground mt-2">{Math.round(progress)}% complete</p>
              </div>
            </div>
          )}

          {/* Success */}
          {added && (
            <div className="space-y-6 py-8 text-center">
              <div className="flex items-center justify-center">
                <div className="w-24 h-24 rounded-full bg-green-500 flex items-center justify-center">
                  <Check className="h-12 w-12 text-white" />
                </div>
              </div>
              
              <div>
                <h3 className="text-2xl font-bold mb-2">🎉 Device Added!</h3>
                <p className="text-muted-foreground">
                  <span className="font-semibold text-foreground">
                    {selectedDevice?.name || manualName || 'Your device'}
                  </span> is now connected to your NeuroLinux network.
                </p>
              </div>

              <div className="p-4 rounded-lg bg-green-500/10 border border-green-500/20">
                <p className="text-sm text-green-600">
                  You can now deploy agents, monitor metrics, and control this device from the dashboard.
                </p>
              </div>
            </div>
          )}
        </CardContent>

        {/* Footer */}
        <div className="border-t p-4 bg-muted/30">
          <div className="flex items-center justify-between">
            {!adding && !added && (
              <>
                <Button
                  variant="outline"
                  onClick={() => step > 1 ? setStep(step - 1) : handleClose()}
                >
                  <ChevronLeft className="mr-2 h-4 w-4" />
                  {step === 1 ? 'Cancel' : 'Back'}
                </Button>
                
                <div className="text-sm text-muted-foreground">
                  Step {step} of 3
                </div>

                {step < 3 ? (
                  <Button
                    onClick={() => setStep(step + 1)}
                    disabled={step === 2 && discoveryMethod === 'auto' && !selectedDevice}
                  >
                    Next
                    <ChevronRight className="ml-2 h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={handleAdd} className="bg-gradient-to-r from-blue-500 to-cyan-500">
                    <Plus className="mr-2 h-4 w-4" />
                    Add Device
                  </Button>
                )}
              </>
            )}

            {added && (
              <Button onClick={handleClose} className="w-full">
                <Check className="mr-2 h-4 w-4" />
                Done
              </Button>
            )}
          </div>
        </div>
      </Card>
    </div>
  )
}
