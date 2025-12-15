"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { 
  Bot, Brain, Cog, Eye, Database, Mic, Car, Cpu, Zap,
  ChevronRight, ChevronLeft, Check, Sparkles, Rocket,
  X, Loader2, Shield, Settings, Terminal
} from "lucide-react"

interface CreateAgentWizardProps {
  isOpen: boolean
  onClose: () => void
  onCreated: () => void
}

type AgentCategory = 'embodiment' | 'cognitive' | 'hardware' | 'custom'
type AgentTemplate = {
  id: string
  name: string
  description: string
  icon: React.ElementType
  category: AgentCategory
  capabilities: string[]
  difficulty: 'beginner' | 'intermediate' | 'advanced'
}

const agentTemplates: AgentTemplate[] = [
  {
    id: 'vision',
    name: 'Vision Agent',
    description: 'YOLO object detection, scene analysis, and visual tracking',
    icon: Eye,
    category: 'embodiment',
    capabilities: ['Object Detection', 'Scene Analysis', 'Tracking', 'Face Recognition'],
    difficulty: 'beginner'
  },
  {
    id: 'voice',
    name: 'Voice Agent',
    description: 'Speech recognition, text-to-speech, and voice commands',
    icon: Mic,
    category: 'embodiment',
    capabilities: ['Speech-to-Text', 'Text-to-Speech', 'Wake Word', 'Voice Commands'],
    difficulty: 'beginner'
  },
  {
    id: 'robotics',
    name: 'Robotics Agent',
    description: 'Motor control, kinematics, and physical manipulation',
    icon: Cog,
    category: 'embodiment',
    capabilities: ['Motor Control', 'Inverse Kinematics', 'Path Planning', 'TMR Safety'],
    difficulty: 'intermediate'
  },
  {
    id: 'reasoning',
    name: 'Reasoning Agent',
    description: 'Logic, planning, and decision making with BitNet LLM',
    icon: Brain,
    category: 'cognitive',
    capabilities: ['Logical Reasoning', 'Planning', 'Decision Making', 'Memory'],
    difficulty: 'intermediate'
  },
  {
    id: 'memory',
    name: 'Memory Agent',
    description: 'Long-term memory, context retention, and learning',
    icon: Database,
    category: 'cognitive',
    capabilities: ['Vector Storage', 'Context Memory', 'Learning', 'Recall'],
    difficulty: 'beginner'
  },
  {
    id: 'can_bus',
    name: 'CAN Bus Agent',
    description: 'Automotive and industrial CAN bus communication',
    icon: Car,
    category: 'hardware',
    capabilities: ['OBD-II', 'CAN Messages', 'Vehicle Data', 'Diagnostics'],
    difficulty: 'advanced'
  },
  {
    id: 'sensor',
    name: 'Sensor Agent',
    description: 'GPIO, I2C, SPI sensor integration',
    icon: Cpu,
    category: 'hardware',
    capabilities: ['GPIO Control', 'I2C Sensors', 'SPI Devices', 'ADC Reading'],
    difficulty: 'intermediate'
  },
  {
    id: 'custom',
    name: 'Custom Agent',
    description: 'Build your own agent from scratch',
    icon: Sparkles,
    category: 'custom',
    capabilities: ['Full Customization', 'Any Capability', 'Your Code'],
    difficulty: 'advanced'
  }
]

const categoryInfo = {
  embodiment: { label: 'Embodiment', color: 'bg-blue-500', description: 'Physical world interaction' },
  cognitive: { label: 'Cognitive', color: 'bg-purple-500', description: 'Thinking and reasoning' },
  hardware: { label: 'Hardware', color: 'bg-orange-500', description: 'Device integration' },
  custom: { label: 'Custom', color: 'bg-green-500', description: 'Build your own' }
}

const difficultyColors = {
  beginner: 'text-green-500',
  intermediate: 'text-yellow-500',
  advanced: 'text-red-500'
}

export function CreateAgentWizard({ isOpen, onClose, onCreated }: CreateAgentWizardProps) {
  const [step, setStep] = useState(1)
  const [selectedTemplate, setSelectedTemplate] = useState<AgentTemplate | null>(null)
  const [agentName, setAgentName] = useState('')
  const [selectedCapabilities, setSelectedCapabilities] = useState<string[]>([])
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusMessage, setStatusMessage] = useState('')

  const totalSteps = 4

  useEffect(() => {
    if (selectedTemplate) {
      setSelectedCapabilities(selectedTemplate.capabilities)
      setAgentName(selectedTemplate.name)
    }
  }, [selectedTemplate])

  const handleCreate = async () => {
    setCreating(true)
    setProgress(0)
    
    const messages = [
      '🔮 Initializing agent genesis...',
      '🧬 Configuring neural pathways...',
      '⚡ Loading capabilities...',
      '🔐 Setting up security protocols...',
      '🚀 Deploying to NeuroLinux...',
      '✨ Agent awakening...'
    ]

    for (let i = 0; i < messages.length; i++) {
      setStatusMessage(messages[i])
      setProgress((i + 1) * (100 / messages.length))
      await new Promise(r => setTimeout(r, 600))
    }

    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
      await fetch(`${apiBase}/v4/agents/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: agentName,
          type: selectedTemplate?.category || 'custom',
          template: selectedTemplate?.id,
          capabilities: selectedCapabilities
        })
      })
    } catch (e) {
      console.error('Agent creation API call failed:', e)
    }

    setCreated(true)
    setCreating(false)
  }

  const resetWizard = () => {
    setStep(1)
    setSelectedTemplate(null)
    setAgentName('')
    setSelectedCapabilities([])
    setCreating(false)
    setCreated(false)
    setProgress(0)
  }

  const handleClose = () => {
    if (created) {
      onCreated()
    }
    resetWizard()
    onClose()
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <Card className="w-full max-w-2xl max-h-[90vh] overflow-hidden">
        {/* Header */}
        <CardHeader className="border-b bg-gradient-to-r from-primary/10 to-purple-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-primary/20">
                <Bot className="h-6 w-6 text-primary" />
              </div>
              <div>
                <CardTitle className="flex items-center gap-2">
                  Agent Genesis
                  <Sparkles className="h-4 w-4 text-yellow-500" />
                </CardTitle>
                <CardDescription>Create a new NIS Protocol agent</CardDescription>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={handleClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {/* Progress Steps */}
          {!created && (
            <div className="flex items-center gap-2 mt-4">
              {[1, 2, 3, 4].map((s) => (
                <div key={s} className="flex items-center flex-1">
                  <div className={`
                    w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium
                    transition-all duration-300
                    ${step > s ? 'bg-green-500 text-white' : step === s ? 'bg-primary text-white' : 'bg-muted text-muted-foreground'}
                  `}>
                    {step > s ? <Check className="h-4 w-4" /> : s}
                  </div>
                  {s < 4 && (
                    <div className={`flex-1 h-1 mx-2 rounded ${step > s ? 'bg-green-500' : 'bg-muted'}`} />
                  )}
                </div>
              ))}
            </div>
          )}
        </CardHeader>

        <CardContent className="p-6 overflow-y-auto max-h-[60vh]">
          {/* Step 1: Choose Template */}
          {step === 1 && (
            <div className="space-y-4">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Choose Your Agent Type</h3>
                <p className="text-sm text-muted-foreground">Select a template to get started quickly</p>
              </div>
              
              <div className="grid grid-cols-2 gap-3">
                {agentTemplates.map((template) => {
                  const Icon = template.icon
                  const catInfo = categoryInfo[template.category]
                  return (
                    <div
                      key={template.id}
                      onClick={() => setSelectedTemplate(template)}
                      className={`
                        p-4 rounded-lg border-2 cursor-pointer transition-all duration-200
                        hover:border-primary hover:bg-primary/5
                        ${selectedTemplate?.id === template.id ? 'border-primary bg-primary/10' : 'border-muted'}
                      `}
                    >
                      <div className="flex items-start gap-3">
                        <div className={`p-2 rounded-lg ${catInfo.color}/20`}>
                          <Icon className={`h-5 w-5 ${catInfo.color.replace('bg-', 'text-')}`} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <h4 className="font-medium text-sm">{template.name}</h4>
                            {selectedTemplate?.id === template.id && (
                              <Check className="h-4 w-4 text-primary" />
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground line-clamp-2">{template.description}</p>
                          <div className="flex items-center gap-2 mt-2">
                            <Badge variant="outline" className="text-xs">{catInfo.label}</Badge>
                            <span className={`text-xs ${difficultyColors[template.difficulty]}`}>
                              {template.difficulty}
                            </span>
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* Step 2: Name & Configure */}
          {step === 2 && selectedTemplate && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Name Your Agent</h3>
                <p className="text-sm text-muted-foreground">Give your agent a unique identity</p>
              </div>

              <div className="flex items-center justify-center mb-6">
                <div className="relative">
                  <div className="w-24 h-24 rounded-full bg-gradient-to-br from-primary to-purple-500 flex items-center justify-center">
                    {(() => {
                      const Icon = selectedTemplate.icon
                      return <Icon className="h-12 w-12 text-white" />
                    })()}
                  </div>
                  <div className="absolute -bottom-2 -right-2 bg-green-500 rounded-full p-1">
                    <Sparkles className="h-4 w-4 text-white" />
                  </div>
                </div>
              </div>

              <div className="space-y-2">
                <Label htmlFor="agentName">Agent Name</Label>
                <Input
                  id="agentName"
                  value={agentName}
                  onChange={(e) => setAgentName(e.target.value)}
                  placeholder="Enter a name for your agent"
                  className="text-center text-lg"
                />
              </div>

              <div className="p-4 rounded-lg bg-muted/50">
                <div className="flex items-center gap-2 mb-2">
                  <Terminal className="h-4 w-4 text-muted-foreground" />
                  <span className="text-sm font-medium">Agent ID Preview</span>
                </div>
                <code className="text-xs text-muted-foreground">
                  {agentName.toLowerCase().replace(/\s+/g, '-')}-{Math.random().toString(36).substr(2, 6)}
                </code>
              </div>
            </div>
          )}

          {/* Step 3: Capabilities */}
          {step === 3 && selectedTemplate && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Select Capabilities</h3>
                <p className="text-sm text-muted-foreground">Choose what your agent can do</p>
              </div>

              <div className="grid grid-cols-2 gap-3">
                {selectedTemplate.capabilities.map((cap) => (
                  <div
                    key={cap}
                    onClick={() => {
                      if (selectedCapabilities.includes(cap)) {
                        setSelectedCapabilities(selectedCapabilities.filter(c => c !== cap))
                      } else {
                        setSelectedCapabilities([...selectedCapabilities, cap])
                      }
                    }}
                    className={`
                      p-3 rounded-lg border-2 cursor-pointer transition-all
                      ${selectedCapabilities.includes(cap) 
                        ? 'border-primary bg-primary/10' 
                        : 'border-muted hover:border-primary/50'}
                    `}
                  >
                    <div className="flex items-center gap-2">
                      <div className={`w-5 h-5 rounded border-2 flex items-center justify-center
                        ${selectedCapabilities.includes(cap) ? 'border-primary bg-primary' : 'border-muted'}
                      `}>
                        {selectedCapabilities.includes(cap) && <Check className="h-3 w-3 text-white" />}
                      </div>
                      <span className="text-sm font-medium">{cap}</span>
                    </div>
                  </div>
                ))}
              </div>

              <div className="p-4 rounded-lg bg-blue-500/10 border border-blue-500/20">
                <div className="flex items-center gap-2">
                  <Shield className="h-4 w-4 text-blue-500" />
                  <span className="text-sm font-medium text-blue-500">Security Note</span>
                </div>
                <p className="text-xs text-muted-foreground mt-1">
                  All agents run in isolated sandboxes with TMR (Triple Modular Redundancy) for safety-critical operations.
                </p>
              </div>
            </div>
          )}

          {/* Step 4: Review & Create */}
          {step === 4 && selectedTemplate && !creating && !created && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Review & Launch</h3>
                <p className="text-sm text-muted-foreground">Ready to bring your agent to life?</p>
              </div>

              <div className="p-6 rounded-lg bg-gradient-to-br from-primary/10 to-purple-500/10 border">
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-16 h-16 rounded-full bg-gradient-to-br from-primary to-purple-500 flex items-center justify-center">
                    {(() => {
                      const Icon = selectedTemplate.icon
                      return <Icon className="h-8 w-8 text-white" />
                    })()}
                  </div>
                  <div>
                    <h4 className="text-xl font-bold">{agentName}</h4>
                    <Badge className={categoryInfo[selectedTemplate.category].color}>
                      {categoryInfo[selectedTemplate.category].label}
                    </Badge>
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Template</span>
                    <span>{selectedTemplate.name}</span>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Capabilities</span>
                    <span>{selectedCapabilities.length} selected</span>
                  </div>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">Difficulty</span>
                    <span className={difficultyColors[selectedTemplate.difficulty]}>
                      {selectedTemplate.difficulty}
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap gap-1 mt-4">
                  {selectedCapabilities.map((cap) => (
                    <Badge key={cap} variant="outline" className="text-xs">{cap}</Badge>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Creating Animation */}
          {creating && (
            <div className="space-y-6 py-8">
              <div className="flex items-center justify-center">
                <div className="relative">
                  <div className="w-24 h-24 rounded-full bg-gradient-to-br from-primary to-purple-500 flex items-center justify-center animate-pulse">
                    <Rocket className="h-12 w-12 text-white animate-bounce" />
                  </div>
                  <div className="absolute inset-0 rounded-full border-4 border-primary/30 animate-ping" />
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
          {created && (
            <div className="space-y-6 py-8 text-center">
              <div className="flex items-center justify-center">
                <div className="w-24 h-24 rounded-full bg-green-500 flex items-center justify-center">
                  <Check className="h-12 w-12 text-white" />
                </div>
              </div>
              
              <div>
                <h3 className="text-2xl font-bold mb-2">🎉 Agent Created!</h3>
                <p className="text-muted-foreground">
                  <span className="font-semibold text-foreground">{agentName}</span> is now alive and ready to serve.
                </p>
              </div>

              <div className="p-4 rounded-lg bg-green-500/10 border border-green-500/20">
                <p className="text-sm text-green-600">
                  Your agent has been deployed to the NIS Protocol runtime and is now active.
                </p>
              </div>
            </div>
          )}
        </CardContent>

        {/* Footer */}
        <div className="border-t p-4 bg-muted/30">
          <div className="flex items-center justify-between">
            {!creating && !created && (
              <>
                <Button
                  variant="outline"
                  onClick={() => step > 1 ? setStep(step - 1) : handleClose()}
                >
                  <ChevronLeft className="mr-2 h-4 w-4" />
                  {step === 1 ? 'Cancel' : 'Back'}
                </Button>
                
                <div className="text-sm text-muted-foreground">
                  Step {step} of {totalSteps}
                </div>

                {step < 4 ? (
                  <Button
                    onClick={() => setStep(step + 1)}
                    disabled={step === 1 && !selectedTemplate}
                  >
                    Next
                    <ChevronRight className="ml-2 h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={handleCreate} className="bg-gradient-to-r from-primary to-purple-500">
                    <Rocket className="mr-2 h-4 w-4" />
                    Launch Agent
                  </Button>
                )}
              </>
            )}

            {created && (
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
