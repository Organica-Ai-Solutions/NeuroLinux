"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Network, Globe, Shield, Zap, RefreshCw } from "lucide-react"

export default function NeuroGridPage() {
  const nodes = [
    { id: 'node-1', name: 'Pi5-Robot-01', role: 'worker', status: 'connected', latency: 12 },
    { id: 'node-2', name: 'Pi5-Drone-02', role: 'worker', status: 'connected', latency: 18 },
    { id: 'node-3', name: 'Hub-Server', role: 'leader', status: 'connected', latency: 2 },
    { id: 'node-4', name: 'Edge-Gateway', role: 'worker', status: 'disconnected', latency: null },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NeuroGrid</h2>
          <p className="text-muted-foreground">
            P2P mesh network for distributed agent coordination
          </p>
        </div>
        <Button>
          <RefreshCw className="mr-2 h-4 w-4" />
          Sync Network
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Network Nodes</CardTitle>
            <Network className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">4</div>
            <p className="text-xs text-muted-foreground">3 connected</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Consensus</CardTitle>
            <Shield className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">Raft</div>
            <p className="text-xs text-muted-foreground">Leader elected</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Latency</CardTitle>
            <Zap className="h-4 w-4 text-yellow-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">11ms</div>
            <p className="text-xs text-muted-foreground">P2P round-trip</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Protocol</CardTitle>
            <Globe className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">libp2p</div>
            <p className="text-xs text-muted-foreground">+ ZeroMQ</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Network Topology</CardTitle>
          <CardDescription>Connected nodes in the NeuroGrid mesh</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2">
            {nodes.map((node) => (
              <div 
                key={node.id}
                className="flex items-center justify-between p-4 rounded-lg border"
              >
                <div className="flex items-center gap-3">
                  <div className={`h-3 w-3 rounded-full ${
                    node.status === 'connected' ? 'bg-green-500' : 'bg-gray-500'
                  }`} />
                  <div>
                    <p className="font-medium">{node.name}</p>
                    <p className="text-sm text-muted-foreground">{node.id}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <Badge variant={node.role === 'leader' ? 'default' : 'secondary'}>
                    {node.role}
                  </Badge>
                  {node.latency && (
                    <span className="text-sm text-muted-foreground">
                      {node.latency}ms
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Raft Consensus</CardTitle>
            <CardDescription>Distributed coordination status</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Current Term</span>
              <span className="font-mono">42</span>
            </div>
            <div className="flex justify-between">
              <span>Leader</span>
              <span className="font-mono">Hub-Server</span>
            </div>
            <div className="flex justify-between">
              <span>Committed Index</span>
              <span className="font-mono">1,247</span>
            </div>
            <div className="flex justify-between">
              <span>Last Heartbeat</span>
              <span className="font-mono">2ms ago</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Message Queue</CardTitle>
            <CardDescription>Inter-node communication</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Messages/sec</span>
              <span className="font-mono">1,234</span>
            </div>
            <div className="flex justify-between">
              <span>Queue Depth</span>
              <span className="font-mono">12</span>
            </div>
            <div className="flex justify-between">
              <span>Dropped</span>
              <span className="font-mono text-green-500">0</span>
            </div>
            <div className="flex justify-between">
              <span>Protocol</span>
              <span className="font-mono">ZeroMQ</span>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
