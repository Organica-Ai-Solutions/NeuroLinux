"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Input } from "@/components/ui/input"
import { Cpu, Play, Pause, RotateCcw, Activity, Clock, Layers, Brain, Sparkles, MessageSquare, RefreshCw, Send } from "lucide-react"

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}
const API_BASE = getApiBase()

interface NISStatus {
  status: string
  version: string
  modular_routes: number
  pattern: string
}

interface Consciousness {
  thresholds?: {
    consciousness: number
    bias: number
    ethics: number
  }
  evolution?: {
    enabled: boolean
    total_evolutions: number
  }
  genesis?: {
    enabled: boolean
    total_agents_created: number
  }
}

export default function NeuroKernelPage() {
  const [nisStatus, setNisStatus] = useState<NISStatus | null>(null)
  const [consciousness, setConsciousness] = useState<Consciousness | null>(null)
  const [agents, setAgents] = useState<Array<{ id: string; name: string; status: string; type?: string; lastActive?: string }>>([])
  const [chatMessage, setChatMessage] = useState("")
  const [chatResponse, setChatResponse] = useState("")
  const [loading, setLoading] = useState(false)
  const [taskGoal, setTaskGoal] = useState("")

  const fetchData = async () => {
    try {
      const [nisResp, agentsResp] = await Promise.all([
        fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) }),
        fetch(`${API_BASE}/agents/list`, { signal: AbortSignal.timeout(5000) }),
      ])
      
      if (nisResp.ok) {
        const nisRaw = await nisResp.json()
        setNisStatus({
          status: nisRaw.status ?? 'healthy',
          version: nisRaw.version ?? '4.0',
          modular_routes: nisRaw.modular_routes ?? (nisRaw.routes?.length ?? 0),
          pattern: nisRaw.pattern ?? 'modular',
        })
      }
      if (agentsResp.ok) {
        const agentsRaw = await agentsResp.json()
        setAgents(Array.isArray(agentsRaw) ? agentsRaw : (agentsRaw.agents ?? []))
      }
    } catch (error) {
      console.error("Failed to fetch data:", error)
    }
  }

  useEffect(() => {
    fetchData()
    const interval = setInterval(fetchData, 10000)
    return () => clearInterval(interval)
  }, [])

  const sendChat = async () => {
    if (!chatMessage.trim()) return
    setLoading(true)
    setChatResponse("Thinking...")
    
    try {
      const resp = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: chatMessage }),
        signal: AbortSignal.timeout(20000),
      })
      const data = await resp.json()
      setChatResponse(data.response || data.content || data.result || data.error || JSON.stringify(data))
    } catch (error) {
      setChatResponse("Error: Could not reach NIS Protocol")
    } finally {
      setLoading(false)
    }
  }

  const [taskResult, setTaskResult] = useState<string>("")

  const createTask = async () => {
    if (!taskGoal.trim()) return
    setLoading(true)
    setTaskResult("Processing task...")
    
    try {
      const resp = await fetch(`${API_BASE}/system/shell`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: taskGoal }),
        signal: AbortSignal.timeout(30000),
      })
      const data = await resp.json()
      if (data.output) {
        setTaskResult(data.output)
      } else if (data.result) {
        setTaskResult(typeof data.result === 'string' ? data.result : JSON.stringify(data.result, null, 2))
      } else {
        setTaskResult(JSON.stringify(data, null, 2))
      }
    } catch (error) {
      setTaskResult("Error: Could not execute task")
    } finally {
      setLoading(false)
    }
  }

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400)
    const hours = Math.floor((seconds % 86400) / 3600)
    return `${days}d ${hours}h`
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NeuroKernel</h2>
          <p className="text-muted-foreground">
            Agentic AI OS - Control your system with natural language
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={async () => {
            try {
              await fetch(`${API_BASE}/system/shell`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: 'systemctl status nis-protocol' })
              })
              alert('Status checked')
            } catch { alert('Failed to send command') }
          }}>
            <Pause className="mr-2 h-4 w-4" />
            Pause All
          </Button>
          <Button variant="outline" onClick={async () => {
            try {
              await fetch(`${API_BASE}/system/shell`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: 'sudo systemctl restart nis-protocol' })
              })
              alert('Restart command sent - refreshing...')
              setTimeout(() => window.location.reload(), 2000)
            } catch { alert('Failed to send command') }
          }}>
            <RotateCcw className="mr-2 h-4 w-4" />
            Restart
          </Button>
          <Button onClick={() => fetchData()}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Refresh
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">NIS Protocol</CardTitle>
            <Cpu className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${nisStatus?.status === 'healthy' ? 'text-green-500' : 'text-red-500'}`}>
              {nisStatus?.status || 'Loading...'}
            </div>
            <p className="text-xs text-muted-foreground">v{nisStatus?.version || '4.0'}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Agents</CardTitle>
            <Layers className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{agents.length}</div>
            <p className="text-xs text-muted-foreground">{agents.filter(a => a.status === 'active').length} active</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Consciousness</CardTitle>
            <Brain className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{consciousness?.thresholds?.consciousness || 0.7}</div>
            <p className="text-xs text-muted-foreground">Threshold</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Routes</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{nisStatus?.modular_routes || 0}</div>
            <p className="text-xs text-muted-foreground">{nisStatus?.pattern || 'modular'}</p>
          </CardContent>
        </Card>
      </div>

      {/* Agentic AI Chat Interface */}
      <Card className="border-primary/50">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="h-5 w-5 text-primary" />
            Agentic AI Control
          </CardTitle>
          <CardDescription>
            Control your system with natural language. Try: &quot;system status&quot;, &quot;list services&quot;, &quot;temperature&quot;, &quot;take snapshot&quot;, &quot;run command uptime&quot;
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            <Input
              placeholder="Tell the AI what to do... (e.g., 'restart neurohub-ui', 'cpu usage', 'help')"
              value={chatMessage}
              onChange={(e) => setChatMessage(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && sendChat()}
              className="font-mono"
            />
            <Button onClick={sendChat} disabled={loading}>
              <Send className="h-4 w-4" />
            </Button>
          </div>
          {chatResponse && (
            <div className="p-4 bg-muted rounded-lg border-l-4 border-primary">
              <p className="text-sm whitespace-pre-wrap font-mono">{chatResponse}</p>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("system status"); }}>system status</Badge>
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("list services"); }}>list services</Badge>
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("temperature"); }}>temperature</Badge>
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("list agents"); }}>list agents</Badge>
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("camera status"); }}>camera status</Badge>
            <Badge variant="outline" className="cursor-pointer hover:bg-primary/10" onClick={() => { setChatMessage("help"); }}>help</Badge>
          </div>
        </CardContent>
      </Card>

      {/* Autonomous Task */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-5 w-5" />
            Autonomous Task
          </CardTitle>
          <CardDescription>Create an autonomous AI task</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex gap-2">
            <Input
              placeholder="Enter task goal (e.g., 'Analyze system performance')"
              value={taskGoal}
              onChange={(e) => setTaskGoal(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && createTask()}
            />
            <Button onClick={createTask} disabled={loading}>
              <Play className="h-4 w-4 mr-2" />
              {loading ? 'Running...' : 'Run'}
            </Button>
          </div>
          {taskResult && (
            <div className="p-4 bg-muted rounded-lg border-l-4 border-yellow-500 max-h-64 overflow-auto">
              <p className="text-sm whitespace-pre-wrap font-mono">{taskResult}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Agent Table */}
      <Card>
        <CardHeader>
          <CardTitle>Active Agents</CardTitle>
          <CardDescription>NIS Protocol registered agents</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="grid grid-cols-4 text-sm font-medium text-muted-foreground border-b pb-2">
              <span>Agent</span>
              <span>Type</span>
              <span>Status</span>
              <span>Last Active</span>
            </div>
            {agents.map((agent) => (
              <div key={agent.id} className="grid grid-cols-4 items-center text-sm">
                <span className="font-medium">{agent.name}</span>
                <span className="text-muted-foreground">{agent.type}</span>
                <Badge variant={agent.status === 'active' ? 'default' : 'secondary'}>
                  <span className={`mr-1 h-2 w-2 rounded-full ${agent.status === 'active' ? 'bg-green-500' : 'bg-yellow-500'}`} />
                  {agent.status}
                </Badge>
                <span className="text-muted-foreground text-xs">
                  {agent.lastActive ? new Date(agent.lastActive).toLocaleTimeString() : 'N/A'}
                </span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Brain className="h-5 w-5" />
              Consciousness System
            </CardTitle>
            <CardDescription>AI consciousness thresholds</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Consciousness</span>
              <span className="font-mono">{consciousness?.thresholds?.consciousness || 0.7}</span>
            </div>
            <div className="flex justify-between">
              <span>Bias Detection</span>
              <span className="font-mono">{consciousness?.thresholds?.bias || 0.3}</span>
            </div>
            <div className="flex justify-between">
              <span>Ethics</span>
              <span className="font-mono">{consciousness?.thresholds?.ethics || 0.8}</span>
            </div>
            <div className="flex justify-between">
              <span>Evolution</span>
              <Badge variant={consciousness?.evolution?.enabled ? "default" : "secondary"}>
                {consciousness?.evolution?.enabled ? "Enabled" : "Disabled"}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span>Genesis</span>
              <Badge variant={consciousness?.genesis?.enabled ? "default" : "secondary"}>
                {consciousness?.genesis?.enabled ? "Enabled" : "Disabled"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Capabilities</CardTitle>
            <CardDescription>Available NIS Protocol features</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Robotics</span>
              <Badge variant="default">Kinematics, TMR</Badge>
            </div>
            <div className="flex justify-between">
              <span>Vision</span>
              <Badge variant="default">YOLO Enabled</Badge>
            </div>
            <div className="flex justify-between">
              <span>Data Collector</span>
              <Badge variant="default">76K+ Trajectories</Badge>
            </div>
            <div className="flex justify-between">
              <span>Memory</span>
              <Badge variant="default">ChromaDB</Badge>
            </div>
            <div className="flex justify-between">
              <span>Reasoning</span>
              <Badge variant="default">Multi-perspective</Badge>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
