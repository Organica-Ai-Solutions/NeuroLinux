"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Wrench, 
  Terminal, 
  FileText, 
  Cpu, 
  Activity,
  Play,
  RefreshCw
} from "lucide-react"

const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

interface Tool {
  name: string
  description: string
  parameters: Record<string, string>
}

interface ToolResult {
  success: boolean
  tool: string
  result?: Record<string, unknown>
  error?: string
}

const toolIcons: Record<string, React.ElementType> = {
  'shell_execute': Terminal,
  'file_read': FileText,
  'system_info': Cpu,
  'process_list': Activity,
}

export default function ToolsPage() {
  const [tools, setTools] = useState<Tool[]>([])
  const [loading, setLoading] = useState(true)
  const [mcpStatus, setMcpStatus] = useState<'online' | 'offline'>('offline')
  const [selectedTool, setSelectedTool] = useState<string | null>(null)
  const [command, setCommand] = useState('')
  const [path, setPath] = useState('')
  const [result, setResult] = useState<ToolResult | null>(null)
  const [executing, setExecuting] = useState(false)

  useEffect(() => {
    fetchTools()
  }, [])

  const STATIC_TOOLS: Tool[] = [
    { name: 'shell_execute', description: 'Run a shell command on the Pi', parameters: { command: 'string' } },
    { name: 'system_info',   description: 'Get Pi system information',       parameters: {} },
    { name: 'process_list',  description: 'List running processes',           parameters: {} },
    { name: 'file_read',     description: 'Read a file from the Pi',          parameters: { path: 'string' } },
  ]

  const fetchTools = async () => {
    try {
      const API_BASE = getApiBase()
      const resp = await fetch(`${API_BASE}/mcp/tools`, { signal: AbortSignal.timeout(4000) })
      if (resp.ok) {
        const data = await resp.json()
        setTools(data.tools || STATIC_TOOLS)
        setMcpStatus('online')
      } else {
        setTools(STATIC_TOOLS)
        setMcpStatus('offline')
      }
    } catch (e) {
      console.error('Failed to fetch tools:', e)
      setTools(STATIC_TOOLS)
      setMcpStatus('offline')
    } finally {
      setLoading(false)
    }
  }

  const executeTool = async (toolName: string) => {
    setExecuting(true)
    setResult(null)
    
    try {
      const API_BASE = getApiBase()

      // Try MCP invoke first, fall back to NIS system/shell
      let resp: Response | null = null
      let data: Record<string, unknown> = {}

      try {
        let url = `${API_BASE}/mcp/invoke?tool=${toolName}`
        if (toolName === 'shell_execute' && command) url += `&command=${encodeURIComponent(command)}`
        else if (toolName === 'file_read' && path) url += `&path=${encodeURIComponent(path)}`
        resp = await fetch(url, { method: 'POST', signal: AbortSignal.timeout(4000) })
        if (resp.ok) data = await resp.json()
      } catch { /* MCP not available */ }

      if (!resp?.ok) {
        // Fall back to /system/shell
        let cmd = command
        if (toolName === 'system_info') cmd = 'uname -a && cat /proc/cpuinfo | head -20'
        else if (toolName === 'process_list') cmd = 'ps aux --sort=-%cpu | head -20'
        else if (toolName === 'file_read' && path) cmd = `cat ${path}`
        else if (!cmd) cmd = 'echo "no command"'

        const shellResp = await fetch(`${API_BASE}/system/shell`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ command: cmd }),
          signal: AbortSignal.timeout(10000),
        })
        data = shellResp.ok ? await shellResp.json() : { error: `HTTP ${shellResp.status}` }
        setResult({ success: shellResp.ok, tool: toolName, result: data })
      } else {
        setResult(data as { success: boolean; tool: string; result?: Record<string, unknown>; error?: string })
      }
    } catch (e) {
      setResult({ success: false, tool: toolName, error: String(e) })
    } finally {
      setExecuting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">MCP Tools</h2>
          <p className="text-muted-foreground">
            Execute tools via Model Context Protocol
          </p>
        </div>
        <div className="flex items-center gap-4">
          <Badge variant={mcpStatus === 'online' ? 'default' : 'destructive'}>
            MCP Server: {mcpStatus}
          </Badge>
          <Button variant="outline" onClick={fetchTools}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Refresh
          </Button>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Wrench className="h-5 w-5" />
              Available Tools
            </CardTitle>
            <CardDescription>
              {tools.length} tools available for execution
            </CardDescription>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="text-muted-foreground">Loading tools...</div>
            ) : (
              <div className="space-y-2">
                {tools.map((tool) => {
                  const Icon = toolIcons[tool.name] || Wrench
                  return (
                    <div
                      key={tool.name}
                      className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                        selectedTool === tool.name 
                          ? 'border-primary bg-primary/5' 
                          : 'hover:bg-muted'
                      }`}
                      onClick={() => setSelectedTool(tool.name)}
                    >
                      <div className="flex items-center gap-3">
                        <Icon className="h-5 w-5 text-muted-foreground" />
                        <div>
                          <div className="font-medium">{tool.name}</div>
                          <div className="text-sm text-muted-foreground">
                            {tool.description}
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Play className="h-5 w-5" />
              Execute Tool
            </CardTitle>
            <CardDescription>
              {selectedTool ? `Configure and run: ${selectedTool}` : 'Select a tool to execute'}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {selectedTool === 'shell_execute' && (
              <div className="space-y-2">
                <label className="text-sm font-medium">Command</label>
                <Input
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                  placeholder="e.g., uptime, df -h, ps aux"
                />
              </div>
            )}
            
            {selectedTool === 'file_read' && (
              <div className="space-y-2">
                <label className="text-sm font-medium">File Path</label>
                <Input
                  value={path}
                  onChange={(e) => setPath(e.target.value)}
                  placeholder="e.g., /etc/hostname"
                />
              </div>
            )}

            <Button 
              onClick={() => selectedTool && executeTool(selectedTool)}
              disabled={!selectedTool || executing}
              className="w-full"
            >
              {executing ? 'Executing...' : 'Execute Tool'}
            </Button>

            {result && (
              <div className="mt-4">
                <div className="flex items-center gap-2 mb-2">
                  <Badge variant={result.success ? 'default' : 'destructive'}>
                    {result.success ? 'Success' : 'Failed'}
                  </Badge>
                  <span className="text-sm text-muted-foreground">{result.tool}</span>
                </div>
                <ScrollArea className="h-[200px] rounded-md border bg-black p-4">
                  <pre className="text-xs text-green-400 font-mono whitespace-pre-wrap">
                    {JSON.stringify(result.result || result.error, null, 2)}
                  </pre>
                </ScrollArea>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Quick Actions</CardTitle>
          <CardDescription>Common tool executions</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {[
              { tool: 'system_info', label: 'System Info' },
              { tool: 'process_list', label: 'Process List' },
              { tool: 'shell_execute', label: 'Uptime', cmd: 'uptime' },
              { tool: 'shell_execute', label: 'Disk Usage', cmd: 'df -h' },
              { tool: 'shell_execute', label: 'Memory', cmd: 'free -h' },
              { tool: 'file_read', label: 'Hostname', path: '/etc/hostname' },
            ].map((action, i) => (
              <Button
                key={i}
                variant="outline"
                size="sm"
                disabled={executing}
                onClick={async () => {
                  if (action.cmd) setCommand(action.cmd)
                  if (action.path) setPath(action.path)
                  setSelectedTool(action.tool)
                  setExecuting(true)
                  try {
                    const API_BASE = getApiBase()
                    // Map tool action to shell command
                    const cmd = action.cmd
                      ?? (action.tool === 'system_info' ? 'uname -a && cat /proc/cpuinfo | head -10' : null)
                      ?? (action.tool === 'process_list' ? 'ps aux --sort=-%cpu | head -15' : null)
                      ?? (action.path ? `cat ${action.path}` : 'echo "no command"')
                    const shellResp = await fetch(`${API_BASE}/system/shell`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ command: cmd }),
                      signal: AbortSignal.timeout(10000),
                    })
                    const data = shellResp.ok ? await shellResp.json() : { error: `HTTP ${shellResp.status}` }
                    setResult({ success: shellResp.ok, tool: action.tool, result: data })
                  } catch (e) {
                    setResult({ success: false, tool: action.tool, error: String(e) })
                  } finally {
                    setExecuting(false)
                  }
                }}
              >
                {action.label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
