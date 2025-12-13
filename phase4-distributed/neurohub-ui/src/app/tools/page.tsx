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
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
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

  const fetchTools = async () => {
    try {
      const API_BASE = getApiBase()
      const resp = await fetch(`${API_BASE}/v4/mcp/tools`)
      const data = await resp.json()
      setTools(data.tools || [])
      setMcpStatus('online')
    } catch (e) {
      console.error('Failed to fetch tools:', e)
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
      let url = `${API_BASE}/v4/mcp/invoke?tool=${toolName}`
      
      if (toolName === 'shell_execute' && command) {
        url += `&command=${encodeURIComponent(command)}`
      } else if (toolName === 'file_read' && path) {
        url += `&path=${encodeURIComponent(path)}`
      }
      
      const resp = await fetch(url, { method: 'POST' })
      const data = await resp.json()
      setResult(data)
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
                  
                  const API_BASE = getApiBase()
                  let url = `${API_BASE}/v4/mcp/invoke?tool=${action.tool}`
                  if (action.cmd) url += `&command=${encodeURIComponent(action.cmd)}`
                  if (action.path) url += `&path=${encodeURIComponent(action.path)}`
                  
                  setExecuting(true)
                  try {
                    const resp = await fetch(url, { method: 'POST' })
                    const data = await resp.json()
                    setResult(data)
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
