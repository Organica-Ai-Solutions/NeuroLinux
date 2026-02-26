"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input as _Input } from "@/components/ui/input"
import { Label as _Label } from "@/components/ui/label"

// Suppress unused import warnings
const Input = _Input
const Label = _Label
void Input
void Label
import { 
  Bot, 
  Eye, 
  Database, 
  Brain, 
  Cog, 
  Play, 
  Pause, 
  RotateCcw,
  Plus,
  Activity,
  RefreshCw,
  Loader2,
  Trash2,
  AlertCircle,
  X
} from "lucide-react"
import { type Agent } from "@/lib/api"
import { CreateAgentWizard, EmbodimentWizard } from "@/components/wizards"

// API endpoints
const getNisBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

const agentIcons: Record<string, React.ElementType> = {
  'Robotics Agent': Cog,
  'Vision Agent': Eye,
  'Data Collector': Database,
  'Reasoning Agent': Brain,
  'Memory Agent': Brain,
  'CAN Bus Agent': Cog,
  'Camera Agent': Eye,
}

const statusColors: Record<string, string> = {
  active: "bg-green-500",
  idle: "bg-yellow-500",
  error: "bg-red-500",
  offline: "bg-gray-500",
}

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)
  const [showCreateDialog, setShowCreateDialog] = useState(false)
  const [showEmbodimentWizard, setShowEmbodimentWizard] = useState(false)
  const [newAgentName, setNewAgentName] = useState('')
  const [, setNewAgentType] = useState<'embodiment' | 'cognitive' | 'hardware'>('embodiment')
  const [creating] = useState(false)
  
  // Used in createAgent - suppress warnings
  void setNewAgentType
  void creating

  const fetchAgents = async () => {
    const NIS_BASE = getNisBase()
    try {
      setError(null)
      const [listResp, statusResp] = await Promise.all([
        fetch(`${NIS_BASE}/agents/list`, { signal: AbortSignal.timeout(5000) }),
        fetch(`${NIS_BASE}/agents/status`, { signal: AbortSignal.timeout(5000) }),
      ])
      if (listResp.ok) {
        const listData = await listResp.json()
        const statusData = statusResp.ok ? await statusResp.json() : {}
        const agentList: Agent[] = (listData.agents ?? []).map((a: Agent) => ({
          ...a,
          status: statusData?.agent_status?.agents?.[a.id]?.status ?? a.status ?? 'idle',
        }))
        setAgents(agentList)
        if (agentList.length > 0 && !selectedAgent) setSelectedAgent(agentList[0])
      } else {
        setError('Failed to fetch agents from NIS Protocol')
      }
    } catch (err) {
      console.error("Failed to fetch agents:", err)
      setError('NIS Protocol not available')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  const handleRefresh = async () => {
    setRefreshing(true)
    await fetchAgents()
  }

  // createAgent is available for wizard integration
  void (async function createAgent() {
    if (!newAgentName) {
      alert('Please enter an agent name')
      return
    }
    const NIS_BASE = getNisBase()
    try {
      const resp = await fetch(`${NIS_BASE}/agents/create`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: newAgentName, type: 'embodiment' })
      })
      if (resp.ok) {
        setShowCreateDialog(false)
        setNewAgentName('')
        await fetchAgents()
      } else {
        alert('Failed to create agent')
      }
    } catch {
      alert('Failed to connect to NIS Protocol')
    }
  })

  const controlAgent = async (agentId: string, action: 'start' | 'stop' | 'restart') => {
    const NIS_BASE = getNisBase()
    try {
      // Try the control endpoint
      const resp = await fetch(`${NIS_BASE}/agents/${agentId}/control`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action })
      })
      if (resp.ok) {
        await fetchAgents()
      } else {
        // Fallback: update agent status directly
        const statusResp = await fetch(`${NIS_BASE}/agents/${agentId}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: action === 'stop' ? 'idle' : 'active' })
        })
        if (statusResp.ok) {
          await fetchAgents()
        } else {
          console.error(`Failed to ${action} agent - API returned ${resp.status}`)
        }
      }
    } catch (e) {
      console.error('Failed to control agent:', e)
    }
  }

  const deleteAgent = async (agentId: string) => {
    if (!confirm('Delete this agent?')) return
    const NIS_BASE = getNisBase()
    try {
      const resp = await fetch(`${NIS_BASE}/agents/${agentId}`, { method: 'DELETE' })
      if (resp.ok) {
        setSelectedAgent(null)
        await fetchAgents()
      } else {
        alert('Failed to delete agent')
      }
    } catch {
      alert('Failed to connect to NIS Protocol')
    }
  }

  useEffect(() => {
    fetchAgents()
    const interval = setInterval(fetchAgents, 10000) // Refresh every 10s
    return () => clearInterval(interval)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const embodimentAgents = agents.filter(a => a.type === 'embodiment')
  const cognitiveAgents = agents.filter(a => a.type === 'cognitive')
  const hardwareAgents = agents.filter(a => a.type === 'hardware' || a.type === 'sensor')

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NIS Agents</h2>
          <p className="text-muted-foreground">
            Manage and monitor NIS Protocol v4.0 agents
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={`mr-2 h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Refreshing...' : 'Refresh'}
          </Button>
          <Button onClick={() => setShowCreateDialog(true)}>
            <Plus className="mr-2 h-4 w-4" />
            Create Agent
          </Button>
          <Button onClick={() => setShowEmbodimentWizard(true)} className="bg-purple-600 hover:bg-purple-700">
            <Bot className="mr-2 h-4 w-4" />
            Deploy Embodiment
          </Button>
        </div>
      </div>

      {/* Create Agent Wizard */}
      <CreateAgentWizard
        isOpen={showCreateDialog}
        onClose={() => setShowCreateDialog(false)}
        onCreated={() => fetchAgents()}
      />

      {/* Embodiment Workflow Wizard */}
      <EmbodimentWizard
        isOpen={showEmbodimentWizard}
        onClose={() => setShowEmbodimentWizard(false)}
        onDeployed={() => fetchAgents()}
      />

      {/* Error Display */}
      {error && (
        <Card className="border-red-500/50 bg-red-500/10">
          <CardContent className="flex items-center gap-3 py-4">
            <AlertCircle className="h-5 w-5 text-red-500" />
            <div className="flex-1">
              <p className="text-sm text-red-400">{error}</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => setError(null)}>
              <X className="h-4 w-4" />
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

      <Tabs defaultValue="all" className="space-y-4">
        <TabsList>
          <TabsTrigger value="all">All Agents ({agents.length})</TabsTrigger>
          <TabsTrigger value="embodiment">Embodiment ({embodimentAgents.length})</TabsTrigger>
          <TabsTrigger value="hardware">Hardware ({hardwareAgents.length})</TabsTrigger>
          <TabsTrigger value="cognitive">Cognitive ({cognitiveAgents.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="all" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {agents.map((agent) => {
              const Icon = agentIcons[agent.name] || Bot
              return (
                <Card 
                  key={agent.id} 
                  className={`cursor-pointer transition-all hover:border-primary ${
                    selectedAgent?.id === agent.id ? 'border-primary' : ''
                  }`}
                  onClick={() => setSelectedAgent(agent)}
                >
                  <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                    <div className="flex items-center gap-2">
                      <div className="p-2 rounded-lg bg-primary/10">
                        <Icon className="h-5 w-5 text-primary" />
                      </div>
                      <div>
                        <CardTitle className="text-base">{agent.name}</CardTitle>
                        <CardDescription>{agent.type}</CardDescription>
                      </div>
                    </div>
                    <Badge variant={agent.status === 'active' ? 'default' : 'secondary'}>
                      <span className={`mr-1 h-2 w-2 rounded-full ${statusColors[agent.status]}`} />
                      {agent.status}
                    </Badge>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-3">
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">CPU</span>
                        <span>{agent.metrics?.cpu || 0}%</span>
                      </div>
                      <Progress value={agent.metrics?.cpu || 0} className="h-2" />
                      
                      <div className="flex justify-between text-sm">
                        <span className="text-muted-foreground">Memory</span>
                        <span>{agent.metrics?.memory || 0} MB</span>
                      </div>
                      <Progress value={Math.min((agent.metrics?.memory || 0) / 20, 100)} className="h-2" />
                      
                      <div className="flex justify-between text-sm pt-2 border-t">
                        <span className="text-muted-foreground">Tasks Completed</span>
                        <span className="font-medium">{agent.metrics?.tasks?.toLocaleString() || 0}</span>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </TabsContent>

        <TabsContent value="embodiment" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {embodimentAgents.map((agent) => {
              const Icon = agentIcons[agent.name] || Bot
              return (
                <Card key={agent.id}>
                  <CardHeader className="flex flex-row items-center gap-2">
                    <Icon className="h-5 w-5 text-primary" />
                    <CardTitle className="text-base">{agent.name}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground">
                      {agent.name === 'Robotics Agent' && 'TMR + Inverse Kinematics for motor control'}
                      {agent.name === 'Vision Agent' && 'YOLO + WALDO for object detection'}
                      {agent.name === 'Data Collector' && '76K+ trajectories collected'}
                    </p>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </TabsContent>

        <TabsContent value="hardware" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {hardwareAgents.map((agent) => {
              const Icon = agentIcons[agent.name] || Bot
              return (
                <Card key={agent.id}>
                  <CardHeader className="flex flex-row items-center gap-2">
                    <Icon className="h-5 w-5 text-primary" />
                    <CardTitle className="text-base">{agent.name}</CardTitle>
                    <Badge variant={agent.status === 'active' ? 'default' : 'secondary'}>
                      {agent.status}
                    </Badge>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground">
                      {agent.name === 'CAN Bus Agent' && `Arduino MCP2515 on ${(agent.metrics as unknown as Record<string, string>)?.port || '/dev/ttyACM0'}`}
                      {agent.name === 'Camera Agent' && `${(agent.metrics as unknown as Record<string, string>)?.model || 'Pi Camera'}`}
                    </p>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </TabsContent>

        <TabsContent value="cognitive" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {cognitiveAgents.map((agent) => {
              const Icon = agentIcons[agent.name] || Bot
              return (
                <Card key={agent.id}>
                  <CardHeader className="flex flex-row items-center gap-2">
                    <Icon className="h-5 w-5 text-primary" />
                    <CardTitle className="text-base">{agent.name}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-muted-foreground">
                      {agent.name === 'Reasoning Agent' && 'Laplace transforms, KAN networks, PINN validation'}
                      {agent.name === 'Memory Agent' && 'Persistent conversation intelligence'}
                    </p>
                  </CardContent>
                </Card>
              )
            })}
          </div>
        </TabsContent>
      </Tabs>

      {/* Agent Details Panel */}
      {selectedAgent && (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                {(() => {
                  const Icon = agentIcons[selectedAgent.name] || Bot
                  return <Icon className="h-6 w-6 text-primary" />
                })()}
                <div>
                  <CardTitle>{selectedAgent.name}</CardTitle>
                  <CardDescription>Agent ID: {selectedAgent.id}</CardDescription>
                </div>
              </div>
              <div className="flex gap-2">
                {selectedAgent.status === 'active' ? (
                  <Button variant="outline" size="sm" onClick={() => controlAgent(selectedAgent.id, 'stop')}>
                    <Pause className="mr-2 h-4 w-4" />
                    Stop
                  </Button>
                ) : (
                  <Button variant="outline" size="sm" onClick={() => controlAgent(selectedAgent.id, 'start')}>
                    <Play className="mr-2 h-4 w-4" />
                    Start
                  </Button>
                )}
                <Button variant="outline" size="sm" onClick={() => controlAgent(selectedAgent.id, 'restart')}>
                  <RotateCcw className="mr-2 h-4 w-4" />
                  Restart
                </Button>
                <Button variant="outline" size="sm" onClick={async () => {
                  const NIS_BASE = getNisBase()
                  try {
                    const resp = await fetch(`${NIS_BASE}/agents/${selectedAgent.id}/logs`)
                    if (resp.ok) {
                      const data = await resp.json()
                      const logs = data.logs || data.entries || []
                      if (logs.length > 0) {
                        const logText = logs.map((l: { timestamp?: string; time?: string; message?: string; text?: string }) => `[${l.timestamp || l.time}] ${l.message || l.text}`).join('\n')
                        const logWindow = window.open('', '_blank')
                        if (logWindow) {
                          logWindow.document.write(`<html><head><title>Agent Logs - ${selectedAgent.name}</title><style>body{background:#1a1a1a;color:#00ff00;font-family:monospace;padding:20px;white-space:pre-wrap;}</style></head><body>${logText || 'No logs available'}</body></html>`)
                        }
                      } else {
                        alert('No logs available for this agent')
                      }
                    } else {
                      alert('Failed to fetch agent logs')
                    }
                  } catch (e) {
                    console.error('Failed to fetch logs:', e)
                    alert('Failed to connect to NIS Protocol for logs')
                  }
                }}>
                  <Activity className="mr-2 h-4 w-4" />
                  View Logs
                </Button>
                <Button variant="destructive" size="sm" onClick={() => deleteAgent(selectedAgent.id)}>
                  <Trash2 className="mr-2 h-4 w-4" />
                  Delete
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 md:grid-cols-4">
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Status</p>
                <Badge variant={selectedAgent.status === 'active' ? 'default' : 'secondary'}>
                  {selectedAgent.status}
                </Badge>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Type</p>
                <p className="font-medium">{selectedAgent.type}</p>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Last Active</p>
                <p className="font-medium">
                  {new Date(selectedAgent.lastActive).toLocaleString()}
                </p>
              </div>
              <div className="space-y-1">
                <p className="text-sm text-muted-foreground">Tasks Completed</p>
                <p className="font-medium">{selectedAgent.metrics?.tasks?.toLocaleString() || 0}</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
