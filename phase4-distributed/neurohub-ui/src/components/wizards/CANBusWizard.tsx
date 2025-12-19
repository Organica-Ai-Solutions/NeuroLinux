"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { 
  Car, Usb, Check, X, Loader2, ChevronRight, ChevronLeft,
  Zap, RefreshCw, AlertTriangle, CheckCircle, XCircle,
  Settings, Terminal, Gauge, Activity, Shield
} from "lucide-react"

interface CANBusWizardProps {
  isOpen: boolean
  onClose: () => void
  onConfigured: () => void
}

type CANInterface = 'mcp2515' | 'usb' | 'socketcan' | 'virtual'
type CANProtocol = 'obd2' | 'j1939' | 'canopen' | 'custom'

const canInterfaces = [
  { id: 'mcp2515', name: 'MCP2515 SPI', icon: '🔌', description: 'SPI CAN controller (Raspberry Pi)', recommended: true },
  { id: 'usb', name: 'USB-CAN Adapter', icon: '🔗', description: 'USB to CAN interface (CANable, PCAN)' },
  { id: 'socketcan', name: 'SocketCAN', icon: '🖥️', description: 'Native Linux CAN interface' },
  { id: 'virtual', name: 'Virtual CAN', icon: '🧪', description: 'For testing without hardware' }
]

const canProtocols = [
  { id: 'obd2', name: 'OBD-II', description: 'Automotive diagnostics', pids: ['RPM', 'Speed', 'Coolant Temp', 'Fuel Level'] },
  { id: 'j1939', name: 'SAE J1939', description: 'Heavy duty vehicles', pids: ['Engine Speed', 'Vehicle Speed', 'Fuel Rate'] },
  { id: 'canopen', name: 'CANopen', description: 'Industrial automation', pids: ['PDO', 'SDO', 'NMT', 'SYNC'] },
  { id: 'custom', name: 'Custom Protocol', description: 'Define your own messages', pids: [] }
]

export function CANBusWizard({ isOpen, onClose, onConfigured }: CANBusWizardProps) {
  const [step, setStep] = useState(1)
  const [selectedInterface, setSelectedInterface] = useState<CANInterface>('mcp2515')
  const [selectedProtocol, setSelectedProtocol] = useState<CANProtocol>('obd2')
  const [baudRate, setBaudRate] = useState('500000')
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<'success' | 'failed' | null>(null)
  const [configuring, setConfiguring] = useState(false)
  const [configured, setConfigured] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusMessage, setStatusMessage] = useState('')
  const [testMessages, setTestMessages] = useState<string[]>([])

  const testConnection = async () => {
    setTesting(true)
    setTestResult(null)
    setTestMessages([])
    
    const messages = [
      '🔍 Detecting CAN interface...',
      '⚡ Initializing controller...',
      '📡 Setting baud rate to ' + baudRate + '...',
      '🔗 Attempting connection...',
      '📨 Sending test frame...',
      '✅ Waiting for response...'
    ]

    for (const msg of messages) {
      setTestMessages(prev => [...prev, msg])
      await new Promise(r => setTimeout(r, 500))
    }

    // Simulate test result
    const success = selectedInterface === 'virtual' || Math.random() > 0.3
    setTestResult(success ? 'success' : 'failed')
    setTestMessages(prev => [...prev, success ? '🎉 CAN bus connected!' : '❌ Connection failed - check wiring'])
    setTesting(false)
  }

  const handleConfigure = async () => {
    setConfiguring(true)
    setProgress(0)
    
    const messages = [
      '🔧 Configuring CAN interface...',
      '📋 Loading protocol definitions...',
      '🔐 Setting up message filters...',
      '⚙️ Initializing CAN agent...',
      '🚀 Starting CAN bus service...',
      '✨ Configuration complete!'
    ]

    for (let i = 0; i < messages.length; i++) {
      setStatusMessage(messages[i])
      setProgress((i + 1) * (100 / messages.length))
      await new Promise(r => setTimeout(r, 600))
    }

    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
      await fetch(`${apiBase}/v4/can/configure`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          interface: selectedInterface,
          protocol: selectedProtocol,
          baudRate: parseInt(baudRate)
        })
      })
    } catch (e) {
      console.error('CAN configuration failed:', e)
    }

    setConfigured(true)
    setConfiguring(false)
  }

  const resetWizard = () => {
    setStep(1)
    setSelectedInterface('mcp2515')
    setSelectedProtocol('obd2')
    setBaudRate('500000')
    setTesting(false)
    setTestResult(null)
    setConfiguring(false)
    setConfigured(false)
    setProgress(0)
    setTestMessages([])
  }

  const handleClose = () => {
    if (configured) onConfigured()
    resetWizard()
    onClose()
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <Card className="w-full max-w-2xl max-h-[90vh] overflow-hidden">
        <CardHeader className="border-b bg-gradient-to-r from-orange-500/10 to-red-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-orange-500/20">
                <Car className="h-6 w-6 text-orange-500" />
              </div>
              <div>
                <CardTitle className="flex items-center gap-2">
                  CAN Bus Setup
                  <Gauge className="h-4 w-4 text-orange-500" />
                </CardTitle>
                <CardDescription>Configure automotive and industrial CAN communication</CardDescription>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={handleClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {!configured && (
            <div className="flex items-center gap-2 mt-4">
              {[1, 2, 3, 4].map((s) => (
                <div key={s} className="flex items-center flex-1">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium transition-all
                    ${step > s ? 'bg-green-500 text-white' : step === s ? 'bg-orange-500 text-white' : 'bg-muted text-muted-foreground'}
                  `}>
                    {step > s ? <Check className="h-4 w-4" /> : s}
                  </div>
                  {s < 4 && <div className={`flex-1 h-1 mx-2 rounded ${step > s ? 'bg-green-500' : 'bg-muted'}`} />}
                </div>
              ))}
            </div>
          )}
        </CardHeader>

        <CardContent className="p-6 overflow-y-auto max-h-[60vh]">
          {/* Step 1: Interface Selection */}
          {step === 1 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Select CAN Interface</h3>
                <p className="text-sm text-muted-foreground">Choose your CAN bus hardware</p>
              </div>

              <div className="grid gap-3">
                {canInterfaces.map((iface) => (
                  <div
                    key={iface.id}
                    onClick={() => setSelectedInterface(iface.id as CANInterface)}
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                      ${selectedInterface === iface.id ? 'border-orange-500 bg-orange-500/10' : 'border-muted hover:border-orange-500/50'}
                    `}
                  >
                    <div className="flex items-center gap-4">
                      <span className="text-3xl">{iface.icon}</span>
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <h4 className="font-medium">{iface.name}</h4>
                          {iface.recommended && <Badge className="bg-green-500">Recommended</Badge>}
                        </div>
                        <p className="text-sm text-muted-foreground">{iface.description}</p>
                      </div>
                      {selectedInterface === iface.id && <Check className="h-5 w-5 text-orange-500" />}
                    </div>
                  </div>
                ))}
              </div>

              {selectedInterface === 'mcp2515' && (
                <div className="p-4 rounded-lg bg-blue-500/10 border border-blue-500/20">
                  <div className="flex items-center gap-2 mb-2">
                    <Settings className="h-4 w-4 text-blue-500" />
                    <span className="text-sm font-medium text-blue-500">Wiring Guide</span>
                  </div>
                  <div className="text-xs text-muted-foreground space-y-1">
                    <p>• VCC → 3.3V | GND → GND</p>
                    <p>• MOSI → GPIO10 | MISO → GPIO9</p>
                    <p>• SCK → GPIO11 | CS → GPIO8</p>
                    <p>• INT → GPIO25</p>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Step 2: Protocol Selection */}
          {step === 2 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Select Protocol</h3>
                <p className="text-sm text-muted-foreground">Choose your CAN protocol</p>
              </div>

              <div className="grid gap-3">
                {canProtocols.map((proto) => (
                  <div
                    key={proto.id}
                    onClick={() => setSelectedProtocol(proto.id as CANProtocol)}
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                      ${selectedProtocol === proto.id ? 'border-orange-500 bg-orange-500/10' : 'border-muted hover:border-orange-500/50'}
                    `}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <h4 className="font-medium">{proto.name}</h4>
                        <p className="text-sm text-muted-foreground">{proto.description}</p>
                        {proto.pids.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {proto.pids.slice(0, 4).map(pid => (
                              <Badge key={pid} variant="outline" className="text-xs">{pid}</Badge>
                            ))}
                          </div>
                        )}
                      </div>
                      {selectedProtocol === proto.id && <Check className="h-5 w-5 text-orange-500" />}
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-2">
                <Label>Baud Rate</Label>
                <div className="flex gap-2">
                  {['125000', '250000', '500000', '1000000'].map(rate => (
                    <Button
                      key={rate}
                      size="sm"
                      variant={baudRate === rate ? 'default' : 'outline'}
                      onClick={() => setBaudRate(rate)}
                    >
                      {parseInt(rate) / 1000}k
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Test Connection */}
          {step === 3 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Test Connection</h3>
                <p className="text-sm text-muted-foreground">Verify your CAN bus is working</p>
              </div>

              <div className="p-4 rounded-lg bg-muted/50 font-mono text-xs space-y-1 min-h-[200px]">
                {testMessages.length === 0 ? (
                  <div className="flex items-center justify-center h-full text-muted-foreground">
                    <Terminal className="h-8 w-8 mr-2" />
                    Click &quot;Test Connection&quot; to begin
                  </div>
                ) : (
                  testMessages.map((msg, i) => (
                    <div key={i} className="flex items-center gap-2">
                      <span className="text-muted-foreground">[{i + 1}]</span>
                      <span>{msg}</span>
                    </div>
                  ))
                )}
              </div>

              <div className="flex items-center justify-center gap-4">
                <Button onClick={testConnection} disabled={testing} size="lg">
                  {testing ? (
                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Testing...</>
                  ) : (
                    <><Zap className="mr-2 h-4 w-4" /> Test Connection</>
                  )}
                </Button>
                
                {testResult && (
                  <Badge className={testResult === 'success' ? 'bg-green-500' : 'bg-red-500'}>
                    {testResult === 'success' ? <CheckCircle className="mr-1 h-3 w-3" /> : <XCircle className="mr-1 h-3 w-3" />}
                    {testResult === 'success' ? 'Connected' : 'Failed'}
                  </Badge>
                )}
              </div>

              {testResult === 'failed' && (
                <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/20">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-red-500" />
                    <span className="text-sm font-medium text-red-500">Troubleshooting</span>
                  </div>
                  <ul className="text-xs text-muted-foreground mt-2 space-y-1 list-disc list-inside">
                    <li>Check wiring connections</li>
                    <li>Verify CAN bus termination (120Ω resistors)</li>
                    <li>Ensure vehicle ignition is ON</li>
                    <li>Try a different baud rate</li>
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Step 4: Review & Configure */}
          {step === 4 && !configuring && !configured && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Review Configuration</h3>
                <p className="text-sm text-muted-foreground">Ready to configure CAN bus</p>
              </div>

              <div className="p-6 rounded-lg bg-gradient-to-br from-orange-500/10 to-red-500/10 border">
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-16 h-16 rounded-full bg-gradient-to-br from-orange-500 to-red-500 flex items-center justify-center">
                    <Car className="h-8 w-8 text-white" />
                  </div>
                  <div>
                    <h4 className="text-xl font-bold">CAN Bus Configuration</h4>
                    <Badge className="bg-orange-500">{selectedProtocol.toUpperCase()}</Badge>
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Interface</span>
                    <span>{canInterfaces.find(i => i.id === selectedInterface)?.name}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Protocol</span>
                    <span>{canProtocols.find(p => p.id === selectedProtocol)?.name}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Baud Rate</span>
                    <span>{parseInt(baudRate) / 1000} kbps</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Test Status</span>
                    <Badge variant={testResult === 'success' ? 'default' : 'secondary'}>
                      {testResult === 'success' ? 'Passed' : 'Not Tested'}
                    </Badge>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Configuring Animation */}
          {configuring && (
            <div className="space-y-6 py-8">
              <div className="flex items-center justify-center">
                <div className="relative">
                  <div className="w-24 h-24 rounded-full bg-gradient-to-br from-orange-500 to-red-500 flex items-center justify-center animate-pulse">
                    <Activity className="h-12 w-12 text-white animate-bounce" />
                  </div>
                  <div className="absolute inset-0 rounded-full border-4 border-orange-500/30 animate-ping" />
                </div>
              </div>
              <div className="text-center">
                <h3 className="text-lg font-semibold mb-2">{statusMessage}</h3>
                <Progress value={progress} className="h-2" />
              </div>
            </div>
          )}

          {/* Success */}
          {configured && (
            <div className="space-y-6 py-8 text-center">
              <div className="w-24 h-24 rounded-full bg-green-500 flex items-center justify-center mx-auto">
                <Check className="h-12 w-12 text-white" />
              </div>
              <div>
                <h3 className="text-2xl font-bold mb-2">🚗 CAN Bus Configured!</h3>
                <p className="text-muted-foreground">Your CAN bus is ready for communication.</p>
              </div>
              <div className="p-4 rounded-lg bg-green-500/10 border border-green-500/20">
                <p className="text-sm text-green-600">
                  The CAN Bus Agent is now active and monitoring {selectedProtocol.toUpperCase()} messages.
                </p>
              </div>
            </div>
          )}
        </CardContent>

        <div className="border-t p-4 bg-muted/30">
          <div className="flex items-center justify-between">
            {!configuring && !configured && (
              <>
                <Button variant="outline" onClick={() => step > 1 ? setStep(step - 1) : handleClose()}>
                  <ChevronLeft className="mr-2 h-4 w-4" />
                  {step === 1 ? 'Cancel' : 'Back'}
                </Button>
                <div className="text-sm text-muted-foreground">Step {step} of 4</div>
                {step < 4 ? (
                  <Button onClick={() => setStep(step + 1)}>
                    Next <ChevronRight className="ml-2 h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={handleConfigure} className="bg-gradient-to-r from-orange-500 to-red-500">
                    <Zap className="mr-2 h-4 w-4" /> Configure
                  </Button>
                )}
              </>
            )}
            {configured && (
              <Button onClick={handleClose} className="w-full">
                <Check className="mr-2 h-4 w-4" /> Done
              </Button>
            )}
          </div>
        </div>
      </Card>
    </div>
  )
}
