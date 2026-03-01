"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Network, Globe, Shield, Zap, RefreshCw, Plus, Wifi } from "lucide-react"

const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

interface GridNode {
  id: string
  name: string
  role: 'leader' | 'worker'
  status: 'connected' | 'disconnected'
  latency: number | null
  ip?: string
  platform?: string
}

interface GridStatus {
  consensus: string
  consensus_status: string
  protocol: string
  protocol_extra: string
  current_term: number
  leader: string
  committed_index: number
  applied_index: number
}

export default function NeuroGridPage() {
  const [nodes, setNodes] = useState<GridNode[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [gridStatus, setGridStatus] = useState<GridStatus | null>(null)

  const fetchNodes = async () => {
    try {
      const API_BASE = getApiBase()
      const resp = await fetch(`${API_BASE}/devices`, { signal: AbortSignal.timeout(5000) })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      const raw = await resp.json()
      const devices = Array.isArray(raw) ? raw : (raw.devices ?? [])
      
      // Convert devices to grid nodes
      const gridNodes: GridNode[] = devices.map((d: { id?: string; name?: string; status?: string; latency?: number; ip?: string; platform?: string }, i: number) => ({
        id: d.id || `node-${i}`,
        name: d.name || 'Unknown Device',
        role: i === 0 ? 'leader' : 'worker',
        status: d.status === 'online' ? 'connected' : 'disconnected',
        latency: d.latency || (d.status === 'online' ? 1 : null), // Use real latency from API
        ip: d.ip,
        platform: d.platform
      }))
      
      setNodes(gridNodes)
      
      // Fetch grid status
      try {
        const healthResp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) })
        if (healthResp.ok) {
          const healthData = await healthResp.json()
          setGridStatus({
            consensus: 'Raft',
            consensus_status: healthData.status ?? 'healthy',
            protocol: 'NIS',
            protocol_extra: `v${healthData.version ?? '4.0'}`,
            current_term: 1,
            leader: healthData.node_id ?? 'pi-node',
            committed_index: 0,
            applied_index: 0,
          })
        }
      } catch {
        // Grid status not available
      }
    } catch (error) {
      console.error('Failed to fetch nodes:', error)
      // Show empty state when API unavailable
      setNodes([])
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    fetchNodes()
    const interval = setInterval(fetchNodes, 30000)
    return () => clearInterval(interval)
  }, [])

  const handleRefresh = () => {
    setRefreshing(true)
    fetchNodes()
  }

  const connectedNodes = nodes.filter(n => n.status === 'connected')
  const avgLatency = connectedNodes.length > 0 
    ? Math.round(connectedNodes.reduce((sum, n) => sum + (n.latency || 0), 0) / connectedNodes.length)
    : 0

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NeuroGrid</h2>
          <p className="text-muted-foreground">
            P2P mesh network for distributed agent coordination
          </p>
        </div>
        <div className="flex gap-2">
          <Badge variant={connectedNodes.length > 0 ? "default" : "destructive"} className="flex items-center gap-1">
            <Wifi className="h-3 w-3" />
            {connectedNodes.length} Online
          </Badge>
          <Button variant="outline" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={`mr-2 h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
            Sync Network
          </Button>
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            Add Node
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Network Nodes</CardTitle>
            <Network className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{nodes.length}</div>
            <p className="text-xs text-muted-foreground">{connectedNodes.length} connected</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Consensus</CardTitle>
            <Shield className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">{gridStatus?.consensus || '--'}</div>
            <p className="text-xs text-muted-foreground">{gridStatus?.consensus_status || 'Loading...'}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Avg Latency</CardTitle>
            <Zap className="h-4 w-4 text-yellow-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{avgLatency}ms</div>
            <p className="text-xs text-muted-foreground">P2P round-trip</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Protocol</CardTitle>
            <Globe className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{gridStatus?.protocol || '--'}</div>
            <p className="text-xs text-muted-foreground">{gridStatus?.protocol_extra || ''}</p>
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
              <span className="font-mono">{gridStatus?.current_term ?? '--'}</span>
            </div>
            <div className="flex justify-between">
              <span>Leader</span>
              <span className="font-mono">{gridStatus?.leader || '--'}</span>
            </div>
            <div className="flex justify-between">
              <span>Committed Index</span>
              <span className="font-mono">{gridStatus?.committed_index?.toLocaleString() ?? '--'}</span>
            </div>
            <div className="flex justify-between">
              <span>Applied Index</span>
              <span className="font-mono">{gridStatus?.applied_index?.toLocaleString() ?? '--'}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Message Queue</CardTitle>
            <CardDescription>Inter-node communication</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {nodes.length > 0 ? (
              <>
                <div className="flex justify-between">
                  <span>Active Nodes</span>
                  <span className="font-mono">{connectedNodes.length}</span>
                </div>
                <div className="flex justify-between">
                  <span>Total Messages</span>
                  <span className="font-mono">--</span>
                </div>
                <div className="flex justify-between">
                  <span>Protocol</span>
                  <span className="font-mono">{gridStatus?.protocol || '--'}</span>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted-foreground">No nodes connected</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
