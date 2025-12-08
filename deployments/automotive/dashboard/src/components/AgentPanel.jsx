import React, { useState, useEffect } from 'react'
import { 
  Play, Square, RefreshCw, Cpu, Camera, Mic, 
  Navigation, Activity, CheckCircle, XCircle, 
  Loader2, Settings, Database
} from 'lucide-react'

const AGENT_ICONS = {
  telemetry: Activity,
  obd2: Cpu,
  gps: Navigation,
  camera: Camera,
  voice: Mic,
  logger: Database,
}

const API_URL = import.meta.env.VITE_MANAGER_URL || 'http://localhost:8003'

export default function AgentPanel() {
  const [agents, setAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(null)
  const [error, setError] = useState(null)
  
  const fetchAgents = async () => {
    try {
      const res = await fetch(`${API_URL}/agents`)
      if (res.ok) {
        const data = await res.json()
        setAgents(data.agents || [])
        setError(null)
      } else {
        setError('Failed to fetch agents')
      }
    } catch (e) {
      setError('Agent manager not available')
    } finally {
      setLoading(false)
    }
  }
  
  useEffect(() => {
    fetchAgents()
    const interval = setInterval(fetchAgents, 5000)
    return () => clearInterval(interval)
  }, [])
  
  const startAgent = async (agentId) => {
    setActionLoading(agentId)
    try {
      await fetch(`${API_URL}/agents/${agentId}/start`, { method: 'POST' })
      await fetchAgents()
    } catch (e) {
      console.error('Failed to start agent:', e)
    } finally {
      setActionLoading(null)
    }
  }
  
  const stopAgent = async (agentId) => {
    setActionLoading(agentId)
    try {
      await fetch(`${API_URL}/agents/${agentId}/stop`, { method: 'POST' })
      await fetchAgents()
    } catch (e) {
      console.error('Failed to stop agent:', e)
    } finally {
      setActionLoading(null)
    }
  }
  
  const startAll = async () => {
    setActionLoading('all')
    try {
      await fetch(`${API_URL}/agents/start-all`, { method: 'POST' })
      await fetchAgents()
    } catch (e) {
      console.error('Failed to start all:', e)
    } finally {
      setActionLoading(null)
    }
  }
  
  const stopAll = async () => {
    setActionLoading('all')
    try {
      await fetch(`${API_URL}/agents/stop-all`, { method: 'POST' })
      await fetchAgents()
    } catch (e) {
      console.error('Failed to stop all:', e)
    } finally {
      setActionLoading(null)
    }
  }
  
  const formatUptime = (seconds) => {
    if (!seconds) return '--'
    if (seconds < 60) return `${Math.round(seconds)}s`
    if (seconds < 3600) return `${Math.round(seconds / 60)}m`
    return `${Math.round(seconds / 3600)}h ${Math.round((seconds % 3600) / 60)}m`
  }
  
  if (loading) {
    return (
      <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
        <div className="flex items-center justify-center py-8">
          <Loader2 className="w-6 h-6 animate-spin text-neuro-500" />
        </div>
      </div>
    )
  }
  
  return (
    <div className="bg-gray-900/50 backdrop-blur border border-gray-800 rounded-2xl p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-medium text-gray-400 flex items-center gap-2">
          <Settings className="w-4 h-4" /> Agent Control
        </h3>
        <div className="flex items-center gap-2">
          <button
            onClick={startAll}
            disabled={actionLoading === 'all'}
            className="px-2 py-1 text-xs bg-neuro-500/20 text-neuro-400 rounded hover:bg-neuro-500/30 disabled:opacity-50"
          >
            Start All
          </button>
          <button
            onClick={stopAll}
            disabled={actionLoading === 'all'}
            className="px-2 py-1 text-xs bg-red-500/20 text-red-400 rounded hover:bg-red-500/30 disabled:opacity-50"
          >
            Stop All
          </button>
          <button
            onClick={fetchAgents}
            className="p-1 text-gray-400 hover:text-white"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>
      
      {error ? (
        <div className="text-center py-4 text-gray-500 text-sm">
          <XCircle className="w-8 h-8 mx-auto mb-2 text-red-500/50" />
          {error}
        </div>
      ) : (
        <div className="space-y-2">
          {agents.map((agent) => {
            const Icon = AGENT_ICONS[agent.id] || Cpu
            const isLoading = actionLoading === agent.id
            
            return (
              <div 
                key={agent.id}
                className="flex items-center justify-between p-3 bg-gray-800/50 rounded-lg"
              >
                <div className="flex items-center gap-3">
                  <div className={`p-2 rounded-lg ${
                    agent.running ? 'bg-neuro-500/20' : 'bg-gray-700/50'
                  }`}>
                    <Icon className={`w-4 h-4 ${
                      agent.running ? 'text-neuro-400' : 'text-gray-500'
                    }`} />
                  </div>
                  <div>
                    <p className="text-sm font-medium">{agent.name}</p>
                    <p className="text-xs text-gray-500">
                      {agent.running ? (
                        <>
                          <span className="text-neuro-400">Running</span>
                          {agent.pid && <span> • PID {agent.pid}</span>}
                          {agent.uptime_seconds && (
                            <span> • {formatUptime(agent.uptime_seconds)}</span>
                          )}
                        </>
                      ) : (
                        <span className="text-gray-500">Stopped</span>
                      )}
                    </p>
                  </div>
                </div>
                
                <div className="flex items-center gap-2">
                  {agent.port && (
                    <span className="text-xs text-gray-500">:{agent.port}</span>
                  )}
                  
                  {isLoading ? (
                    <Loader2 className="w-4 h-4 animate-spin text-gray-400" />
                  ) : agent.running ? (
                    <button
                      onClick={() => stopAgent(agent.id)}
                      className="p-1.5 bg-red-500/20 text-red-400 rounded hover:bg-red-500/30"
                      title="Stop"
                    >
                      <Square className="w-3 h-3" />
                    </button>
                  ) : (
                    <button
                      onClick={() => startAgent(agent.id)}
                      className="p-1.5 bg-neuro-500/20 text-neuro-400 rounded hover:bg-neuro-500/30"
                      title="Start"
                    >
                      <Play className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
