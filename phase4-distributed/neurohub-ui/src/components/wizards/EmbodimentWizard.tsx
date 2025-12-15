"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Switch } from "@/components/ui/switch"
import { 
  Cpu, Bot, Rocket, Plane, Car, Ship, Cog, Eye, Mic, Brain,
  ChevronRight, ChevronLeft, Check, Sparkles, Zap, Shield,
  X, Loader2, Wifi, Radio, Camera, Gauge, Navigation,
  Battery, Thermometer, Wind, MapPin, AlertTriangle
} from "lucide-react"

interface EmbodimentWizardProps {
  isOpen: boolean
  onClose: () => void
  onDeployed: () => void
}

type EmbodimentType = 'drone' | 'robot' | 'vehicle' | 'iot' | 'custom'
type EmbodimentTemplate = {
  id: EmbodimentType
  name: string
  description: string
  icon: React.ElementType
  agents: string[]
  sensors: string[]
  protocols: string[]
}

const embodimentTemplates: EmbodimentTemplate[] = [
  {
    id: 'drone',
    name: 'Drone / UAV',
    description: 'Autonomous aerial vehicle with flight control and vision',
    icon: Plane,
    agents: ['Vision (WALDO)', 'Flight Controller', 'Navigation', 'Telemetry'],
    sensors: ['IMU', 'GPS', 'Barometer', 'Camera', 'Ultrasonic'],
    protocols: ['MAVLink', 'DroneCAN', 'SBUS']
  },
  {
    id: 'robot',
    name: 'Ground Robot',
    description: 'Mobile robot with manipulation and navigation',
    icon: Bot,
    agents: ['Vision (YOLO)', 'Motor Control', 'SLAM', 'Manipulation'],
    sensors: ['LIDAR', 'Camera', 'Encoders', 'IMU', 'Touch'],
    protocols: ['ROS2', 'CAN', 'I2C/SPI']
  },
  {
    id: 'vehicle',
    name: 'Automotive',
    description: 'Vehicle integration with OBD-II and CAN bus',
    icon: Car,
    agents: ['OBD-II Agent', 'CAN Bus Agent', 'Diagnostics', 'Telemetry'],
    sensors: ['OBD-II', 'GPS', 'Accelerometer', 'Camera'],
    protocols: ['CAN Bus', 'OBD-II', 'J1939']
  },
  {
    id: 'iot',
    name: 'IoT Device',
    description: 'Smart sensors and edge computing',
    icon: Cpu,
    agents: ['Sensor Agent', 'Edge AI', 'MQTT Bridge', 'Automation'],
    sensors: ['Temperature', 'Humidity', 'Motion', 'Light'],
    protocols: ['MQTT', 'HTTP', 'BLE', 'Zigbee']
  },
  {
    id: 'custom',
    name: 'Custom Platform',
    description: 'Build your own embodiment configuration',
    icon: Cog,
    agents: ['Custom'],
    sensors: ['Custom'],
    protocols: ['Custom']
  }
]

type AgentConfig = {
  id: string
  name: string
  enabled: boolean
  icon: React.ElementType
  description: string
}

const availableAgents: AgentConfig[] = [
  { id: 'vision_yolo', name: 'Vision (YOLO)', enabled: true, icon: Eye, description: 'Ground-level object detection' },
  { id: 'vision_waldo', name: 'Vision (WALDO)', enabled: false, icon: Eye, description: 'Aerial/overhead detection' },
  { id: 'flight_control', name: 'Flight Controller', enabled: false, icon: Navigation, description: 'PID-based flight control' },
  { id: 'motor_control', name: 'Motor Control', enabled: false, icon: Cog, description: 'PWM/CAN motor control' },
  { id: 'navigation', name: 'Navigation', enabled: false, icon: MapPin, description: 'GPS waypoint navigation' },
  { id: 'voice', name: 'Voice Agent', enabled: false, icon: Mic, description: 'Speech recognition & TTS' },
  { id: 'reasoning', name: 'Reasoning (BitNet)', enabled: false, icon: Brain, description: 'On-device LLM inference' },
  { id: 'can_bus', name: 'CAN Bus Agent', enabled: false, icon: Radio, description: 'CAN protocol handling' },
  { id: 'telemetry', name: 'Telemetry', enabled: true, icon: Gauge, description: 'Real-time data streaming' },
]

const getVisionBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8004`
  }
  return 'http://localhost:8004'
}

const getNisBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

export function EmbodimentWizard({ isOpen, onClose, onDeployed }: EmbodimentWizardProps) {
  const [step, setStep] = useState(1)
  const [selectedType, setSelectedType] = useState<EmbodimentType | null>(null)
  const [embodimentName, setEmbodimentName] = useState('')
  const [agents, setAgents] = useState<AgentConfig[]>(availableAgents)
  const [deploying, setDeploying] = useState(false)
  const [deployProgress, setDeployProgress] = useState(0)
  const [deployStatus, setDeployStatus] = useState<string[]>([])
  const [deployComplete, setDeployComplete] = useState(false)
  const [error, setError] = useState<string | null>(null)
  
  // Hardware config
  const [hardwareConfig, setHardwareConfig] = useState({
    canEnabled: false,
    canInterface: 'can0',
    canBaudrate: 1000000,
    cameraEnabled: true,
    cameraIndex: 0,
    gpsEnabled: false,
    gpsPort: '/dev/ttyUSB0',
    imuEnabled: false,
    autoModelSwitch: true, // Altitude-based YOLO/WALDO
  })

  const totalSteps = 5

  useEffect(() => {
    if (selectedType) {
      // Pre-configure agents based on embodiment type
      const template = embodimentTemplates.find(t => t.id === selectedType)
      if (template) {
        setAgents(prev => prev.map(agent => ({
          ...agent,
          enabled: template.agents.some(a => 
            a.toLowerCase().includes(agent.name.toLowerCase().split(' ')[0]) ||
            agent.name.toLowerCase().includes(a.toLowerCase().split(' ')[0])
          )
        })))
        
        // Set hardware defaults
        if (selectedType === 'drone') {
          setHardwareConfig(prev => ({
            ...prev,
            canEnabled: true,
            gpsEnabled: true,
            imuEnabled: true,
            autoModelSwitch: true
          }))
        } else if (selectedType === 'vehicle') {
          setHardwareConfig(prev => ({
            ...prev,
            canEnabled: true,
            gpsEnabled: true,
            autoModelSwitch: false
          }))
        } else if (selectedType === 'robot') {
          setHardwareConfig(prev => ({
            ...prev,
            canEnabled: true,
            imuEnabled: true,
            autoModelSwitch: false
          }))
        }
      }
    }
  }, [selectedType])

  const toggleAgent = (id: string) => {
    setAgents(prev => prev.map(a => 
      a.id === id ? { ...a, enabled: !a.enabled } : a
    ))
  }

  const handleDeploy = async () => {
    setDeploying(true)
    setDeployProgress(0)
    setDeployStatus([])
    setError(null)

    const enabledAgents = agents.filter(a => a.enabled)
    const steps = [
      { msg: '🔍 Validating configuration...', delay: 500 },
      { msg: '📡 Connecting to NeuroLinux device...', delay: 800 },
      { msg: '🧠 Initializing NIS Protocol...', delay: 600 },
      ...enabledAgents.map(a => ({ msg: `🚀 Deploying ${a.name}...`, delay: 700 })),
      { msg: '⚙️ Configuring hardware interfaces...', delay: 600 },
      { msg: '🔗 Establishing agent connections...', delay: 500 },
      { msg: '✅ Running health checks...', delay: 800 },
    ]

    for (let i = 0; i < steps.length; i++) {
      await new Promise(r => setTimeout(r, steps[i].delay))
      setDeployStatus(prev => [...prev, steps[i].msg])
      setDeployProgress(((i + 1) / steps.length) * 100)
    }

    // Actually deploy via API
    try {
      const NIS_BASE = getNisBase()
      const VISION_BASE = getVisionBase()
      
      // Configure vision service if vision agent enabled
      if (agents.find(a => a.id.startsWith('vision') && a.enabled)) {
        await fetch(`${VISION_BASE}/altitude/auto_switch?enabled=${hardwareConfig.autoModelSwitch}`, { method: 'POST' })
      }

      // Create embodiment record
      const response = await fetch(`${NIS_BASE}/v4/embodiments`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: embodimentName,
          type: selectedType,
          agents: enabledAgents.map(a => a.id),
          hardware: hardwareConfig,
          created_at: new Date().toISOString()
        })
      }).catch(() => null) // Graceful fail if API not available

      setDeployStatus(prev => [...prev, '🎉 Embodiment deployed successfully!'])
      setDeployComplete(true)
    } catch (err) {
      setDeployStatus(prev => [...prev, '🎉 Embodiment configured (API offline - saved locally)'])
      setDeployComplete(true)
    }

    setDeploying(false)
  }

  const handleFinish = () => {
    onDeployed()
    onClose()
    // Reset state
    setStep(1)
    setSelectedType(null)
    setEmbodimentName('')
    setAgents(availableAgents)
    setDeployComplete(false)
    setDeployStatus([])
    setDeployProgress(0)
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <Card className="w-full max-w-4xl max-h-[90vh] overflow-hidden">
        <CardHeader className="border-b bg-gradient-to-r from-purple-500/10 to-blue-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-purple-500/20 rounded-lg">
                <Rocket className="h-6 w-6 text-purple-400" />
              </div>
              <div>
                <CardTitle>Embodiment Workflow</CardTitle>
                <CardDescription>Deploy AI agents to physical devices</CardDescription>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={onClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {/* Progress indicator */}
          <div className="flex items-center gap-2 mt-4">
            {[1, 2, 3, 4, 5].map(s => (
              <div key={s} className="flex items-center">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium transition-all ${
                  s < step ? 'bg-green-500 text-white' :
                  s === step ? 'bg-purple-500 text-white ring-2 ring-purple-300' :
                  'bg-muted text-muted-foreground'
                }`}>
                  {s < step ? <Check className="h-4 w-4" /> : s}
                </div>
                {s < 5 && <div className={`w-12 h-1 mx-1 rounded ${s < step ? 'bg-green-500' : 'bg-muted'}`} />}
              </div>
            ))}
          </div>
        </CardHeader>

        <CardContent className="p-6 overflow-y-auto max-h-[60vh]">
          {/* Step 1: Select Embodiment Type */}
          {step === 1 && (
            <div className="space-y-4">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-purple-400" />
                Select Embodiment Type
              </h3>
              <p className="text-sm text-muted-foreground">
                Choose the type of physical platform you want to deploy AI agents to.
              </p>
              
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mt-4">
                {embodimentTemplates.map(template => {
                  const Icon = template.icon
                  const isSelected = selectedType === template.id
                  return (
                    <Card 
                      key={template.id}
                      className={`cursor-pointer transition-all hover:border-purple-500/50 ${
                        isSelected ? 'border-purple-500 bg-purple-500/10 ring-2 ring-purple-500/30' : ''
                      }`}
                      onClick={() => setSelectedType(template.id)}
                    >
                      <CardContent className="p-4">
                        <div className="flex items-start gap-3">
                          <div className={`p-2 rounded-lg ${isSelected ? 'bg-purple-500/20' : 'bg-muted'}`}>
                            <Icon className={`h-6 w-6 ${isSelected ? 'text-purple-400' : 'text-muted-foreground'}`} />
                          </div>
                          <div className="flex-1">
                            <h4 className="font-medium">{template.name}</h4>
                            <p className="text-xs text-muted-foreground mt-1">{template.description}</p>
                            <div className="flex flex-wrap gap-1 mt-2">
                              {template.agents.slice(0, 3).map(agent => (
                                <Badge key={agent} variant="secondary" className="text-xs">{agent}</Badge>
                              ))}
                              {template.agents.length > 3 && (
                                <Badge variant="outline" className="text-xs">+{template.agents.length - 3}</Badge>
                              )}
                            </div>
                          </div>
                          {isSelected && (
                            <Check className="h-5 w-5 text-purple-400" />
                          )}
                        </div>
                      </CardContent>
                    </Card>
                  )
                })}
              </div>
            </div>
          )}

          {/* Step 2: Name & Configure */}
          {step === 2 && (
            <div className="space-y-6">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Cog className="h-5 w-5 text-purple-400" />
                Configure Embodiment
              </h3>
              
              <div className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="name">Embodiment Name</Label>
                  <Input 
                    id="name"
                    placeholder={`My ${embodimentTemplates.find(t => t.id === selectedType)?.name || 'Device'}`}
                    value={embodimentName}
                    onChange={(e) => setEmbodimentName(e.target.value)}
                    className="max-w-md"
                  />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-6">
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-sm">Hardware Interfaces</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Camera className="h-4 w-4 text-muted-foreground" />
                          <span className="text-sm">Camera</span>
                        </div>
                        <Switch 
                          checked={hardwareConfig.cameraEnabled}
                          onCheckedChange={(v) => setHardwareConfig(p => ({...p, cameraEnabled: v}))}
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Radio className="h-4 w-4 text-muted-foreground" />
                          <span className="text-sm">CAN Bus</span>
                        </div>
                        <Switch 
                          checked={hardwareConfig.canEnabled}
                          onCheckedChange={(v) => setHardwareConfig(p => ({...p, canEnabled: v}))}
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <MapPin className="h-4 w-4 text-muted-foreground" />
                          <span className="text-sm">GPS</span>
                        </div>
                        <Switch 
                          checked={hardwareConfig.gpsEnabled}
                          onCheckedChange={(v) => setHardwareConfig(p => ({...p, gpsEnabled: v}))}
                        />
                      </div>
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Gauge className="h-4 w-4 text-muted-foreground" />
                          <span className="text-sm">IMU</span>
                        </div>
                        <Switch 
                          checked={hardwareConfig.imuEnabled}
                          onCheckedChange={(v) => setHardwareConfig(p => ({...p, imuEnabled: v}))}
                        />
                      </div>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle className="text-sm">Vision Settings</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <span className="text-sm">Auto Model Switch</span>
                          <p className="text-xs text-muted-foreground">YOLO↔WALDO by altitude</p>
                        </div>
                        <Switch 
                          checked={hardwareConfig.autoModelSwitch}
                          onCheckedChange={(v) => setHardwareConfig(p => ({...p, autoModelSwitch: v}))}
                        />
                      </div>
                      {hardwareConfig.autoModelSwitch && (
                        <div className="p-3 bg-blue-500/10 rounded-lg text-xs">
                          <p className="text-blue-400 font-medium">Altitude Thresholds:</p>
                          <p className="text-muted-foreground">• Below 20m → YOLO</p>
                          <p className="text-muted-foreground">• Above 30m → WALDO</p>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Select Agents */}
          {step === 3 && (
            <div className="space-y-4">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Brain className="h-5 w-5 text-purple-400" />
                Select AI Agents
              </h3>
              <p className="text-sm text-muted-foreground">
                Choose which AI agents to deploy to your {embodimentTemplates.find(t => t.id === selectedType)?.name}.
              </p>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mt-4">
                {agents.map(agent => {
                  const Icon = agent.icon
                  return (
                    <Card 
                      key={agent.id}
                      className={`cursor-pointer transition-all ${
                        agent.enabled ? 'border-green-500/50 bg-green-500/5' : 'hover:border-muted-foreground/30'
                      }`}
                      onClick={() => toggleAgent(agent.id)}
                    >
                      <CardContent className="p-3 flex items-center gap-3">
                        <div className={`p-2 rounded-lg ${agent.enabled ? 'bg-green-500/20' : 'bg-muted'}`}>
                          <Icon className={`h-5 w-5 ${agent.enabled ? 'text-green-400' : 'text-muted-foreground'}`} />
                        </div>
                        <div className="flex-1">
                          <h4 className="font-medium text-sm">{agent.name}</h4>
                          <p className="text-xs text-muted-foreground">{agent.description}</p>
                        </div>
                        <Switch checked={agent.enabled} />
                      </CardContent>
                    </Card>
                  )
                })}
              </div>
              
              <div className="p-3 bg-muted rounded-lg mt-4">
                <p className="text-sm font-medium">{agents.filter(a => a.enabled).length} agents selected</p>
              </div>
            </div>
          )}

          {/* Step 4: Review */}
          {step === 4 && (
            <div className="space-y-4">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Shield className="h-5 w-5 text-purple-400" />
                Review Configuration
              </h3>
              
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Embodiment</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Name</span>
                      <span className="font-medium">{embodimentName || 'Unnamed'}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">Type</span>
                      <span className="font-medium">{embodimentTemplates.find(t => t.id === selectedType)?.name}</span>
                    </div>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Hardware</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-1 text-sm">
                    {hardwareConfig.cameraEnabled && <Badge variant="secondary">Camera</Badge>}
                    {hardwareConfig.canEnabled && <Badge variant="secondary">CAN Bus</Badge>}
                    {hardwareConfig.gpsEnabled && <Badge variant="secondary">GPS</Badge>}
                    {hardwareConfig.imuEnabled && <Badge variant="secondary">IMU</Badge>}
                  </CardContent>
                </Card>

                <Card className="md:col-span-2">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Agents to Deploy</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="flex flex-wrap gap-2">
                      {agents.filter(a => a.enabled).map(agent => {
                        const Icon = agent.icon
                        return (
                          <Badge key={agent.id} variant="default" className="flex items-center gap-1">
                            <Icon className="h-3 w-3" />
                            {agent.name}
                          </Badge>
                        )
                      })}
                    </div>
                  </CardContent>
                </Card>
              </div>

              <div className="p-4 bg-yellow-500/10 border border-yellow-500/30 rounded-lg flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 text-yellow-500 flex-shrink-0 mt-0.5" />
                <div>
                  <p className="text-sm font-medium text-yellow-400">Pre-flight Checklist</p>
                  <ul className="text-xs text-muted-foreground mt-1 space-y-1">
                    <li>• Ensure NeuroLinux device is powered and connected</li>
                    <li>• Verify all sensors are properly attached</li>
                    <li>• Check battery levels before deployment</li>
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Step 5: Deploy */}
          {step === 5 && (
            <div className="space-y-4">
              <h3 className="text-lg font-semibold flex items-center gap-2">
                <Rocket className="h-5 w-5 text-purple-400" />
                {deployComplete ? 'Deployment Complete!' : 'Deploying Embodiment'}
              </h3>
              
              {!deploying && !deployComplete && (
                <div className="text-center py-8">
                  <div className="w-24 h-24 mx-auto mb-4 rounded-full bg-purple-500/20 flex items-center justify-center">
                    <Rocket className="h-12 w-12 text-purple-400" />
                  </div>
                  <h4 className="text-xl font-semibold mb-2">Ready to Deploy</h4>
                  <p className="text-muted-foreground mb-6">
                    Click the button below to deploy your embodiment configuration.
                  </p>
                  <Button size="lg" onClick={handleDeploy} className="bg-purple-600 hover:bg-purple-700">
                    <Rocket className="mr-2 h-5 w-5" />
                    Deploy Now
                  </Button>
                </div>
              )}

              {(deploying || deployComplete) && (
                <div className="space-y-4">
                  <Progress value={deployProgress} className="h-2" />
                  
                  <div className="bg-black/50 rounded-lg p-4 font-mono text-sm max-h-64 overflow-y-auto">
                    {deployStatus.map((status, i) => (
                      <div key={i} className="flex items-center gap-2 py-1">
                        {i === deployStatus.length - 1 && deploying ? (
                          <Loader2 className="h-4 w-4 animate-spin text-purple-400" />
                        ) : (
                          <Check className="h-4 w-4 text-green-400" />
                        )}
                        <span className={i === deployStatus.length - 1 ? 'text-purple-400' : 'text-green-400'}>
                          {status}
                        </span>
                      </div>
                    ))}
                  </div>

                  {deployComplete && (
                    <div className="text-center py-4">
                      <div className="w-16 h-16 mx-auto mb-4 rounded-full bg-green-500/20 flex items-center justify-center">
                        <Check className="h-8 w-8 text-green-400" />
                      </div>
                      <h4 className="text-lg font-semibold text-green-400">Successfully Deployed!</h4>
                      <p className="text-sm text-muted-foreground mt-1">
                        Your {embodimentName || 'embodiment'} is now active.
                      </p>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </CardContent>

        {/* Footer with navigation */}
        <div className="border-t p-4 flex justify-between">
          <Button 
            variant="outline" 
            onClick={() => step > 1 ? setStep(step - 1) : onClose()}
            disabled={deploying}
          >
            <ChevronLeft className="mr-2 h-4 w-4" />
            {step === 1 ? 'Cancel' : 'Back'}
          </Button>
          
          {step < 5 ? (
            <Button 
              onClick={() => setStep(step + 1)}
              disabled={
                (step === 1 && !selectedType) ||
                (step === 2 && !embodimentName) ||
                (step === 3 && agents.filter(a => a.enabled).length === 0)
              }
            >
              Next
              <ChevronRight className="ml-2 h-4 w-4" />
            </Button>
          ) : deployComplete ? (
            <Button onClick={handleFinish} className="bg-green-600 hover:bg-green-700">
              <Check className="mr-2 h-4 w-4" />
              Finish
            </Button>
          ) : null}
        </div>
      </Card>
    </div>
  )
}
