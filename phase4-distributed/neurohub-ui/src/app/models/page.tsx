"use client"

import { useEffect, useState, useRef } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Brain, 
  Download, 
  Upload,
  Cpu,
  HardDrive,
  RefreshCw,
  Play,
  Trash2,
  CheckCircle,
  AlertCircle,
  Loader2,
  Zap,
  Database,
  CloudOff,
  Cloud,
  Send,
  MessageSquare,
  Sparkles,
  Bot,
  User
} from "lucide-react"

const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

interface ModelInfo {
  name: string
  size: string
  memory: string
  parameters: string
  downloaded: boolean
  active: boolean
  version: string
}

interface TrainingStatus {
  is_training: boolean
  training_available: boolean
  total_examples: number
  unused_examples: number
  metrics: {
    total_examples_collected: number
    total_training_sessions: number
    average_quality_score: number
    model_improvement_score: number
    last_training_time: string | null
    next_training_time: string | null
    offline_readiness_score: number
  }
  mobile_bundle: {
    path: string | null
    checksum: string | null
    size_mb: number | null
    version: string
    variant: string
    lora_available: boolean
  }
}

interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
}

export default function ModelsPage() {
  const [models, setModels] = useState<ModelInfo[]>([])
  const [offlineMode, setOfflineMode] = useState(false)
  const [trainingStatus, setTrainingStatus] = useState<TrainingStatus | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const [loading, setLoading] = useState(true)
  const [downloading, setDownloading] = useState<string | null>(null)
  const [training, setTraining] = useState(false)
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([])
  const [chatInput, setChatInput] = useState('')
  const [generating, setGenerating] = useState(false)
  const [bitnetStatus, setBitnetStatus] = useState<{ loaded?: boolean; model?: string; memory?: string; model_loaded?: boolean; model_name?: string; inference_count?: number } | null>(null)
  const chatEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fetchModels()
    fetchTrainingStatus()
    fetchBitnetStatus()
    const interval = setInterval(() => {
      fetchModels()
      fetchTrainingStatus()
      fetchBitnetStatus()
    }, 10000)
    return () => clearInterval(interval)
  }, [])

  const STATIC_MODELS: ModelInfo[] = [
    { name: "BitNet b1.58 700M", size: "140MB", memory: "280MB RAM", parameters: "700M", downloaded: false, active: false, version: "1.58" },
    { name: "BitNet b1.58 1.3B", size: "260MB", memory: "520MB RAM", parameters: "1.3B", downloaded: false, active: false, version: "1.58" },
    { name: "BitNet b1.58 3B",   size: "600MB", memory: "1.2GB RAM", parameters: "3B",   downloaded: false, active: false, version: "1.58" },
  ]

  const fetchModels = async () => {
    try {
      const API_BASE = getApiBase()
      const resp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) })
      if (resp.ok) {
        // /health doesn't return models — use static list
        setModels(STATIC_MODELS)
      }
    } catch (e) {
      console.error('Failed to fetch models:', e)
      setModels(STATIC_MODELS)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatMessages])

  const fetchBitnetStatus = async () => {
    try {
      const API_BASE = getApiBase()
      const resp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) })
      if (resp.ok) {
        const data = await resp.json()
        setBitnetStatus({
          loaded: false,
          model: 'none',
          memory: '--',
          model_loaded: false,
          model_name: 'Not loaded',
          inference_count: data.total_requests ?? 0,
        })
      }
    } catch (e) {
      console.error('Failed to fetch BitNet status:', e)
    }
  }

  const fetchTrainingStatus = async () => {
    try {
      // No dedicated training endpoint on NIS — show placeholder
      setTrainingStatus({
        is_training: false,
        training_available: false,
        total_examples: 0,
        unused_examples: 0,
        metrics: {
          total_examples_collected: 0,
          total_training_sessions: 0,
          average_quality_score: 0,
          model_improvement_score: 0,
          last_training_time: null,
          next_training_time: null,
          offline_readiness_score: 0,
        },
        mobile_bundle: { path: null, checksum: null, size_mb: null, version: '0.0', variant: 'none', lora_available: false },
      })
    } catch (e) {
      console.error('Failed to fetch training status:', e)
    } finally {
      setLoading(false)
    }
  }

  const downloadModel = async (modelName: string) => {
    setDownloading(modelName)
    try {
      const API_BASE = getApiBase()
      // Map model name to model ID
      const modelMap: Record<string, string> = {
        "BitNet b1.58 700M": "bitnet-700m",
        "BitNet b1.58 1.3B": "bitnet-1.3b",
        "BitNet b1.58 3B": "bitnet-3b"
      }
      const modelId = modelMap[modelName] || "bitnet-700m"
      
      const resp = await fetch(`${API_BASE}/health?model=${modelId}`, { method: 'POST' })
      const data = await resp.json()
      
      if (data.success || data.loaded) {
        setModels(prev => prev.map(m => 
          m.name === modelName ? { ...m, downloaded: true, active: true } : { ...m, active: false }
        ))
      } else {
        alert(data.error || 'Failed to load model')
      }
    } catch (e) {
      console.error('Failed to download model:', e)
      alert('Failed to download model - check console for details')
    } finally {
      setDownloading(null)
    }
  }

  const activateModel = async (modelName: string) => {
    try {
      const API_BASE = getApiBase()
      const modelMap: Record<string, string> = {
        "BitNet b1.58 700M": "bitnet-700m",
        "BitNet b1.58 1.3B": "bitnet-1.3b",
        "BitNet b1.58 3B": "bitnet-3b"
      }
      const modelId = modelMap[modelName] || "bitnet-700m"
      
      const resp = await fetch(`${API_BASE}/health?model=${modelId}`, { method: 'POST' })
      const data = await resp.json()
      
      if (data.success || data.loaded) {
        setModels(prev => prev.map(m => ({
          ...m,
          active: m.name === modelName
        })))
        await fetchBitnetStatus()
      }
    } catch (e) {
      console.error('Failed to activate model:', e)
    }
  }

  const deleteModel = async (modelName: string) => {
    if (confirm(`Unload ${modelName}?`)) {
      setModels(prev => prev.map(m =>
        m.name === modelName ? { ...m, downloaded: false, active: false } : m
      ))
    }
  }

  const forceTraining = async () => {
    setTraining(true)
    try {
      alert('BitNet training requires the H100 GPU server. Connect to 172.16.1.83:8100 for training.')
    } finally {
      setTraining(false)
    }
  }

  const sendMessage = async () => {
    if (!chatInput.trim() || generating) return
    
    const userMessage: ChatMessage = {
      role: 'user',
      content: chatInput.trim(),
      timestamp: new Date()
    }
    setChatMessages(prev => [...prev, userMessage])
    setChatInput('')
    setGenerating(true)

    try {
      const API_BASE = getApiBase()
      const params = new URLSearchParams({
        prompt: userMessage.content,
        max_tokens: '256',
        temperature: '0.7'
      })
      const resp = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: userMessage.content }),
        signal: AbortSignal.timeout(30000),
      })
      const data = await resp.json()
      
      const assistantMessage: ChatMessage = {
        role: 'assistant',
        content: data.response || data.content || data.error || 'No response',
        timestamp: new Date()
      }
      setChatMessages(prev => [...prev, assistantMessage])
    } catch {
      setChatMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Error connecting to BitNet service',
        timestamp: new Date()
      }])
    } finally {
      setGenerating(false)
    }
  }

  const toggleOfflineMode = async () => {
    // Offline mode is a UI toggle — no dedicated backend endpoint
    setOfflineMode(prev => !prev)
  }

  const activeModel = models.find(m => m.active)
  const downloadedCount = models.filter(m => m.downloaded).length
  const offlineReadiness = trainingStatus?.metrics?.offline_readiness_score || 0

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">BitNet Models</h2>
          <p className="text-muted-foreground">
            1-bit LLM models for edge AI and offline operation
          </p>
        </div>
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="text-sm">Offline Mode</span>
            <Switch 
              checked={offlineMode} 
              onCheckedChange={toggleOfflineMode}
            />
            {offlineMode ? (
              <Badge variant="default" className="flex items-center gap-1">
                <CloudOff className="h-3 w-3" /> Offline
              </Badge>
            ) : (
              <Badge variant="secondary" className="flex items-center gap-1">
                <Cloud className="h-3 w-3" /> Online
              </Badge>
            )}
          </div>
          <Button variant="outline" size="sm" onClick={fetchTrainingStatus}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Status Cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Active Model</CardTitle>
            <Brain className="h-4 w-4 text-primary" />
          </CardHeader>
          <CardContent>
            <div className="text-lg font-bold">{activeModel?.name || "None"}</div>
            <p className="text-xs text-muted-foreground">{activeModel?.memory || "No model active"}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Downloaded</CardTitle>
            <Download className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">{downloadedCount}/{models.length}</div>
            <p className="text-xs text-muted-foreground">Models available</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Training Examples</CardTitle>
            <Database className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-blue-500">
              {trainingStatus?.total_examples || 0}
            </div>
            <p className="text-xs text-muted-foreground">
              {trainingStatus?.unused_examples || 0} unused
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Offline Readiness</CardTitle>
            <Zap className={`h-4 w-4 ${offlineReadiness > 0.7 ? 'text-green-500' : offlineReadiness > 0.4 ? 'text-yellow-500' : 'text-red-500'}`} />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{(offlineReadiness * 100).toFixed(0)}%</div>
            <Progress value={offlineReadiness * 100} className="mt-1" />
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="chat" className="space-y-4">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="chat">Chat with BitNet</TabsTrigger>
          <TabsTrigger value="models">Available Models</TabsTrigger>
          <TabsTrigger value="training">Online Training</TabsTrigger>
          <TabsTrigger value="deployment">Offline Deployment</TabsTrigger>
        </TabsList>

        {/* Chat Tab */}
        <TabsContent value="chat" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            <Card className="md:col-span-2">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2">
                  <MessageSquare className="h-5 w-5" />
                  BitNet Chat
                  {bitnetStatus?.model_loaded ? (
                    <Badge variant="default" className="ml-2">Model Loaded</Badge>
                  ) : (
                    <Badge variant="secondary" className="ml-2">Simulation Mode</Badge>
                  )}
                </CardTitle>
                <CardDescription>
                  Chat with the local 1-bit LLM - all processing happens on-device
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ScrollArea className="h-[400px] rounded-lg border p-4 mb-4">
                  {chatMessages.length === 0 ? (
                    <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
                      <Sparkles className="h-12 w-12 mb-4 opacity-30" />
                      <p className="text-lg font-medium">Start a conversation</p>
                      <p className="text-sm">Ask BitNet anything - it runs 100% locally!</p>
                    </div>
                  ) : (
                    <div className="space-y-4">
                      {chatMessages.map((msg, i) => (
                        <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                          {msg.role === 'assistant' && (
                            <div className="h-8 w-8 rounded-full bg-primary flex items-center justify-center">
                              <Bot className="h-4 w-4 text-primary-foreground" />
                            </div>
                          )}
                          <div className={`max-w-[80%] rounded-lg p-3 ${
                            msg.role === 'user' 
                              ? 'bg-primary text-primary-foreground' 
                              : 'bg-muted'
                          }`}>
                            <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                            <p className="text-xs opacity-50 mt-1">
                              {msg.timestamp.toLocaleTimeString()}
                            </p>
                          </div>
                          {msg.role === 'user' && (
                            <div className="h-8 w-8 rounded-full bg-secondary flex items-center justify-center">
                              <User className="h-4 w-4" />
                            </div>
                          )}
                        </div>
                      ))}
                      {generating && (
                        <div className="flex gap-3">
                          <div className="h-8 w-8 rounded-full bg-primary flex items-center justify-center">
                            <Bot className="h-4 w-4 text-primary-foreground" />
                          </div>
                          <div className="bg-muted rounded-lg p-3">
                            <Loader2 className="h-4 w-4 animate-spin" />
                          </div>
                        </div>
                      )}
                      <div ref={chatEndRef} />
                    </div>
                  )}
                </ScrollArea>
                <div className="flex gap-2">
                  <Input
                    placeholder="Ask BitNet anything..."
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                    disabled={generating}
                  />
                  <Button onClick={sendMessage} disabled={generating || !chatInput.trim()}>
                    {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">BitNet Status</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Model</span>
                  <span className="font-medium">{bitnetStatus?.model_name || 'Not loaded'}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Status</span>
                  <Badge variant={bitnetStatus?.model_loaded ? 'default' : 'secondary'}>
                    {bitnetStatus?.model_loaded ? 'Ready' : 'Simulation'}
                  </Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Mode</span>
                  <Badge variant={offlineMode ? 'default' : 'secondary'}>
                    {offlineMode ? 'Offline' : 'Online'}
                  </Badge>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Inferences</span>
                  <span className="font-mono">{bitnetStatus?.inference_count || 0}</span>
                </div>
                <div className="pt-3 border-t">
                  <h4 className="font-medium mb-2">Quick Prompts</h4>
                  <div className="space-y-2">
                    {['What is BitNet?', 'Explain offline AI', 'How do you work?'].map(prompt => (
                      <Button 
                        key={prompt} 
                        variant="outline" 
                        size="sm" 
                        className="w-full justify-start text-xs"
                        onClick={() => { setChatInput(prompt); sendMessage(); }}
                      >
                        {prompt}
                      </Button>
                    ))}
                  </div>
                </div>
                <div className="pt-3 border-t">
                  <h4 className="font-medium mb-2">Benefits</h4>
                  <ul className="text-xs text-muted-foreground space-y-1">
                    <li>✓ 100% local processing</li>
                    <li>✓ No internet required</li>
                    <li>✓ Complete privacy</li>
                    <li>✓ $0 per inference</li>
                    <li>✓ &lt;100ms latency</li>
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Models Tab */}
        <TabsContent value="models" className="space-y-4">
          <div className="grid gap-4">
            {models.map((model) => (
              <Card key={model.name} className={model.active ? "border-primary" : ""}>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <Brain className={`h-8 w-8 ${model.active ? 'text-primary' : 'text-muted-foreground'}`} />
                      <div>
                        <CardTitle className="flex items-center gap-2">
                          {model.name}
                          {model.active && <Badge>Active</Badge>}
                          {model.downloaded && !model.active && <Badge variant="secondary">Downloaded</Badge>}
                        </CardTitle>
                        <CardDescription>
                          {model.parameters} parameters • {model.memory} • v{model.version}
                        </CardDescription>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      {!model.downloaded ? (
                        <Button 
                          onClick={() => downloadModel(model.name)}
                          disabled={downloading === model.name}
                        >
                          {downloading === model.name ? (
                            <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Downloading...</>
                          ) : (
                            <><Download className="mr-2 h-4 w-4" /> Download ({model.size})</>
                          )}
                        </Button>
                      ) : (
                        <>
                          {!model.active && (
                            <Button onClick={() => activateModel(model.name)}>
                              <Play className="mr-2 h-4 w-4" /> Activate
                            </Button>
                          )}
                          {model.active && (
                            <Button variant="outline" disabled>
                              <CheckCircle className="mr-2 h-4 w-4" /> Active
                            </Button>
                          )}
                          <Button variant="destructive" size="icon" onClick={() => deleteModel(model.name)}>
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </>
                      )}
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-4 gap-4 text-sm">
                    <div>
                      <span className="text-muted-foreground">Size</span>
                      <p className="font-medium">{model.size}</p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Memory</span>
                      <p className="font-medium">{model.memory}</p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Quantization</span>
                      <p className="font-medium">1-bit (b1.58)</p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Efficiency</span>
                      <p className="font-medium text-green-500">16x smaller</p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          <Card className="bg-muted/50">
            <CardContent className="pt-6">
              <div className="flex items-start gap-4">
                <Zap className="h-8 w-8 text-primary" />
                <div>
                  <h4 className="font-semibold">Why BitNet?</h4>
                  <p className="text-sm text-muted-foreground mt-1">
                    BitNet b1.58 uses 1-bit quantization for weights, reducing memory by 16x while maintaining 
                    competitive performance. This enables running LLMs on edge devices like Raspberry Pi 5 
                    with just 2-4GB RAM, enabling true offline AI capabilities.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* Training Tab */}
        <TabsContent value="training" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Brain className="h-5 w-5" />
                  Online Training Status
                </CardTitle>
                <CardDescription>
                  Fine-tune BitNet with real conversations while online
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <span>Training Available</span>
                  <Badge variant={trainingStatus?.training_available ? "default" : "destructive"}>
                    {trainingStatus?.training_available ? "Yes" : "No"}
                  </Badge>
                </div>
                <div className="flex items-center justify-between">
                  <span>Currently Training</span>
                  <Badge variant={trainingStatus?.is_training ? "default" : "secondary"}>
                    {trainingStatus?.is_training ? "Active" : "Idle"}
                  </Badge>
                </div>
                <div className="flex items-center justify-between">
                  <span>Training Sessions</span>
                  <span className="font-mono">{trainingStatus?.metrics?.total_training_sessions || 0}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Quality Score</span>
                  <span className="font-mono">{((trainingStatus?.metrics?.average_quality_score || 0) * 100).toFixed(1)}%</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Last Training</span>
                  <span className="text-sm text-muted-foreground">
                    {trainingStatus?.metrics?.last_training_time || "Never"}
                  </span>
                </div>
                <Button 
                  className="w-full" 
                  onClick={forceTraining}
                  disabled={training || !trainingStatus?.training_available}
                >
                  {training ? (
                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Training...</>
                  ) : (
                    <><Play className="mr-2 h-4 w-4" /> Force Training Session</>
                  )}
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Database className="h-5 w-5" />
                  Training Data
                </CardTitle>
                <CardDescription>
                  Collected from real conversations
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span>Total Examples</span>
                    <span className="font-mono">{trainingStatus?.total_examples || 0}</span>
                  </div>
                  <Progress value={Math.min(100, ((trainingStatus?.total_examples || 0) / 500) * 100)} />
                  <p className="text-xs text-muted-foreground">Target: 500 examples for optimal training</p>
                </div>
                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span>Unused Examples</span>
                    <span className="font-mono">{trainingStatus?.unused_examples || 0}</span>
                  </div>
                </div>
                <div className="p-4 bg-muted rounded-lg">
                  <h4 className="font-medium mb-2">How Training Works</h4>
                  <ul className="text-sm text-muted-foreground space-y-1">
                    <li>• Conversations are collected while online</li>
                    <li>• Quality assessed by consciousness engine</li>
                    <li>• Physics compliance validated</li>
                    <li>• LoRA fine-tuning for efficiency</li>
                    <li>• Checkpoints saved for offline use</li>
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Deployment Tab */}
        <TabsContent value="deployment" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CloudOff className="h-5 w-5" />
                  Offline Deployment
                </CardTitle>
                <CardDescription>
                  Deploy trained model for offline operation
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <div className="flex justify-between">
                    <span>Offline Readiness</span>
                    <span className="font-bold">{(offlineReadiness * 100).toFixed(0)}%</span>
                  </div>
                  <Progress value={offlineReadiness * 100} />
                </div>
                
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div className="p-3 bg-muted rounded-lg">
                    <span className="text-muted-foreground">Model Improvement</span>
                    <p className="text-lg font-bold">
                      {((trainingStatus?.metrics?.model_improvement_score || 0) * 100).toFixed(0)}%
                    </p>
                  </div>
                  <div className="p-3 bg-muted rounded-lg">
                    <span className="text-muted-foreground">Training Sessions</span>
                    <p className="text-lg font-bold">
                      {trainingStatus?.metrics?.total_training_sessions || 0}
                    </p>
                  </div>
                </div>

                <Button className="w-full" disabled={offlineReadiness < 0.5}>
                  <Upload className="mr-2 h-4 w-4" />
                  Deploy for Offline Use
                </Button>
                
                {offlineReadiness < 0.5 && (
                  <p className="text-xs text-yellow-500 flex items-center gap-1">
                    <AlertCircle className="h-3 w-3" />
                    Need at least 50% readiness to deploy
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <HardDrive className="h-5 w-5" />
                  Mobile Bundle
                </CardTitle>
                <CardDescription>
                  Optimized package for edge devices
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {trainingStatus?.mobile_bundle?.path ? (
                  <>
                    <div className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Variant</span>
                        <span className="font-mono">{trainingStatus.mobile_bundle.variant}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Version</span>
                        <span className="font-mono">{trainingStatus.mobile_bundle.version}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">Size</span>
                        <span className="font-mono">{trainingStatus.mobile_bundle.size_mb} MB</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted-foreground">LoRA</span>
                        <Badge variant={trainingStatus.mobile_bundle.lora_available ? "default" : "secondary"}>
                          {trainingStatus.mobile_bundle.lora_available ? "Included" : "Not included"}
                        </Badge>
                      </div>
                    </div>
                    <Button variant="outline" className="w-full">
                      <Download className="mr-2 h-4 w-4" />
                      Download Bundle
                    </Button>
                  </>
                ) : (
                  <div className="text-center py-8 text-muted-foreground">
                    <HardDrive className="h-12 w-12 mx-auto mb-2 opacity-30" />
                    <p>No mobile bundle available</p>
                    <p className="text-xs">Complete training to generate bundle</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <Card className="bg-muted/50">
            <CardContent className="pt-6">
              <div className="flex items-start gap-4">
                <Cpu className="h-8 w-8 text-primary" />
                <div>
                  <h4 className="font-semibold">Edge Deployment Benefits</h4>
                  <ul className="text-sm text-muted-foreground mt-2 space-y-1">
                    <li>• <strong>Privacy:</strong> All processing stays on device</li>
                    <li>• <strong>Cost:</strong> $0 per inference after deployment</li>
                    <li>• <strong>Latency:</strong> &lt;100ms response time</li>
                    <li>• <strong>Availability:</strong> Works without internet</li>
                    <li>• <strong>Efficiency:</strong> Runs on 2-4GB RAM devices</li>
                  </ul>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
