"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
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
  Activity
} from "lucide-react"
import { api, type Agent } from "@/lib/api"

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
  const [selectedAgent, setSelectedAgent] = useState<Agent | null>(null)

  useEffect(() => {
    const fetchAgents = async () => {
      try {
        const data = await api.getAgents()
        setAgents(data)
        if (data.length > 0) setSelectedAgent(data[0])
      } catch (error) {
        console.error("Failed to fetch agents:", error)
      } finally {
        setLoading(false)
      }
    }

    fetchAgents()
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
        <Button onClick={async () => {
          const name = prompt('Agent name:')
          if (!name) return
          const type = prompt('Agent type (embodiment/cognitive/hardware):') || 'embodiment'
          try {
            const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8080` : 'http://localhost:8080'
            await fetch(`${apiBase}/v4/nis/agents/create?name=${encodeURIComponent(name)}&agent_type=${type}`, { method: 'POST' })
            alert(`Agent "${name}" creation requested via Genesis`)
            window.location.reload()
          } catch (e) {
            alert('Failed to create agent')
          }
        }}>
          <Plus className="mr-2 h-4 w-4" />
          Create Agent
        </Button>
      </div>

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
                      {agent.name === 'CAN Bus Agent' && `Arduino MCP2515 on ${(agent.metrics as any)?.port || '/dev/ttyACM0'}`}
                      {agent.name === 'Camera Agent' && `${(agent.metrics as any)?.model || 'Pi Camera'}`}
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
                <Button variant="outline" size="sm">
                  <Pause className="mr-2 h-4 w-4" />
                  Pause
                </Button>
                <Button variant="outline" size="sm">
                  <RotateCcw className="mr-2 h-4 w-4" />
                  Restart
                </Button>
                <Button size="sm">
                  <Activity className="mr-2 h-4 w-4" />
                  View Logs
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
