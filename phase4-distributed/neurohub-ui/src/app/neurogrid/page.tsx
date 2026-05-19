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
  msgsRouted: number
}

// SVG Mesh Topology component
function MeshTopology({ nodes }: { nodes: GridNode[] }) {
  const width = 500
  const height = 500
  const cx = width / 2
  const cy = height / 2
  const radius = 160
  const nodeR = 28

  const leader = nodes.find(n => n.role === 'leader') ?? nodes[0]
  const workers = nodes.filter(n => n.role !== 'leader')

  type NodePos = { node: GridNode; x: number; y: number }
  const positions: NodePos[] = []

  if (leader) {
    positions.push({ node: leader, x: cx, y: cy })
  }

  workers.forEach((node, i) => {
    const angle = (2 * Math.PI * i) / workers.length - Math.PI / 2
    positions.push({
      node,
      x: cx + radius * Math.cos(angle),
      y: cy + radius * Math.sin(angle),
    })
  })

  const leaderPos = positions.find(p => p.node.role === 'leader')

  return (
    <svg
      width="100%"
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      style={{ display: 'block' }}
    >
      <style>{`
        @keyframes pulse-ring {
          0% { r: ${nodeR}; opacity: 0.6; }
          100% { r: ${nodeR + 12}; opacity: 0; }
        }
        .pulse-circle {
          animation: pulse-ring 1.8s ease-out infinite;
        }
      `}</style>

      {/* Lines from each worker back to leader */}
      {leaderPos && positions
        .filter(p => p.node.role !== 'leader')
        .map(p => (
          <line
            key={`line-${p.node.id}`}
            x1={leaderPos.x}
            y1={leaderPos.y}
            x2={p.x}
            y2={p.y}
            stroke={p.node.status === 'connected' ? '#22c55e' : '#6b7280'}
            strokeWidth={1.5}
            strokeDasharray={p.node.status === 'connected' ? undefined : '5,4'}
            opacity={0.5}
          />
        ))}

      {/* Nodes */}
      {positions.map(({ node, x, y }) => {
        const isConnected = node.status === 'connected'
        const isLeader = node.role === 'leader'
        const fillColor = isConnected ? '#22c55e' : '#6b7280'

        return (
          <g key={node.id}>
            {/* Animated pulse ring for connected nodes */}
            {isConnected && (
              <circle
                className="pulse-circle"
                cx={x}
                cy={y}
                r={nodeR}
                fill="none"
                stroke="#22c55e"
                strokeWidth={2}
              />
            )}

            {/* Gold ring for leader */}
            {isLeader && (
              <circle
                cx={x}
                cy={y}
                r={nodeR + 5}
                fill="none"
                stroke="#eab308"
                strokeWidth={3}
              />
            )}

            {/* Main node circle */}
            <circle
              cx={x}
              cy={y}
              r={nodeR}
              fill={fillColor}
              opacity={isConnected ? 0.9 : 0.5}
            />

            {/* Node label */}
            <text
              x={x}
              y={y + nodeR + 16}
              textAnchor="middle"
              fontSize={13}
              fontFamily="monospace"
              fill="currentColor"
              opacity={0.85}
            >
              {node.name.length > 12 ? node.name.slice(0, 12) + '…' : node.name}
            </text>

            {/* Role badge text inside circle */}
            <text
              x={x}
              y={y + 5}
              textAnchor="middle"
              fontSize={10}
              fontFamily="sans-serif"
              fontWeight="bold"
              fill="white"
            >
              {isLeader ? 'LEAD' : 'W'}
            </text>
          </g>
        )
      })}
    </svg>
  )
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
        latency: d.latency || (d.status === 'online' ? 1 : null),
        ip: d.ip,
        platform: d.platform
      }))

      setNodes(gridNodes)

      // Try fetching /neurogrid/status first for live Raft stats
      let raftData: { current_term?: number; committed_index?: number; applied_index?: number; leader?: string } | null = null
      try {
        const raftResp = await fetch(`${API_BASE}/neurogrid/status`, { signal: AbortSignal.timeout(5000) })
        if (raftResp.ok) {
          raftData = await raftResp.json()
        }
      } catch {
        // Raft endpoint not available, fall back to health
      }

      // Fetch grid status from /health
      try {
        const healthResp = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(5000) })
        if (healthResp.ok) {
          const healthData = await healthResp.json()
          setGridStatus({
            consensus: 'Raft',
            consensus_status: healthData.status ?? 'healthy',
            protocol: 'NIS',
            protocol_extra: `v${healthData.version ?? '4.0'}`,
            current_term: raftData?.current_term ?? 1,
            leader: raftData?.leader ?? healthData.node_id ?? 'pi-node',
            committed_index: raftData?.committed_index ?? 0,
            applied_index: raftData?.applied_index ?? 0,
            msgsRouted: healthData.messages_routed ?? 0,
          })
        }
      } catch {
        // Grid status not available
      }
    } catch (error) {
      console.error('Failed to fetch nodes:', error)
      setNodes([])
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    fetchNodes()
    const interval = setInterval(fetchNodes, 10000)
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
            <CardTitle className="text-sm font-medium">Online / Total</CardTitle>
            <Shield className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">
              {connectedNodes.length}/{nodes.length}
            </div>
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
            <CardTitle className="text-sm font-medium">Node Count</CardTitle>
            <Globe className="h-4 w-4 text-blue-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{nodes.length}</div>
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
          {loading ? (
            <div className="flex items-center justify-center h-32 text-muted-foreground">
              Loading topology...
            </div>
          ) : nodes.length === 0 ? (
            <div className="flex items-center justify-center h-32 text-muted-foreground">
              No nodes available
            </div>
          ) : (
            <MeshTopology nodes={nodes} />
          )}

          {/* Detail table below SVG */}
          {nodes.length > 0 && (
            <div className="grid gap-3 md:grid-cols-2 mt-6">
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
          )}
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
                  <span className="font-mono">
                    {gridStatus?.msgsRouted !== undefined ? gridStatus.msgsRouted.toLocaleString() : '--'}
                  </span>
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
