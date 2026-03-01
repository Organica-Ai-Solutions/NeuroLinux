"use client"

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Badge } from "@/components/ui/badge"
import { Terminal, Send, Trash2, History, Shield, Clock } from "lucide-react"
import { useState, useRef, useEffect, useCallback } from "react"

// Dynamic API URL based on current hostname
const getNisBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

interface AuditEntry {
  id: string
  timestamp: string
  command: string
  action: string
  safety_level: string
  success: boolean
}

export default function TerminalPage() {
  const [command, setCommand] = useState("")
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState([
    { type: 'system', text: 'NeuroLinux Terminal v0.5.2' },
    { type: 'system', text: 'Connected to Agentic AI OS with Audit Logging' },
    { type: 'system', text: 'Type commands or natural language. Try: "help", "system status", "Pick up the red cube"' },
  ])
  const [commandHistory, setCommandHistory] = useState<string[]>([])
  const [historyIndex, setHistoryIndex] = useState(-1)
  const [auditLog, setAuditLog] = useState<AuditEntry[]>([])
  const scrollRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [history])

  // Populate audit log from executed commands
  const addAuditEntry = (cmd: string, success: boolean) => {
    setAuditLog(prev => [{
      id: Date.now().toString(),
      timestamp: new Date().toISOString(),
      command: cmd,
      action: cmd.split(' ')[0],
      safety_level: ['sudo','rm','kill','shutdown'].some(d => cmd.includes(d)) ? 'critical' : 'safe',
      success
    }, ...prev.slice(0, 49)])
  }

  // Handle up/down arrow for command history
  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      if (commandHistory.length > 0 && historyIndex < commandHistory.length - 1) {
        const newIndex = historyIndex + 1
        setHistoryIndex(newIndex)
        setCommand(commandHistory[commandHistory.length - 1 - newIndex])
      }
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      if (historyIndex > 0) {
        const newIndex = historyIndex - 1
        setHistoryIndex(newIndex)
        setCommand(commandHistory[commandHistory.length - 1 - newIndex])
      } else if (historyIndex === 0) {
        setHistoryIndex(-1)
        setCommand('')
      }
    }
  }, [commandHistory, historyIndex])

  const executeCommand = async (cmd: string) => {
    setLoading(true)
    setHistory(prev => [...prev, { type: 'input', text: `$ ${cmd}` }])
    
    // Add to command history
    setCommandHistory(prev => [...prev, cmd])
    setHistoryIndex(-1)
    
    try {
      // Use the agentic AI to process commands
      const response = await fetch(`${getNisBase()}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: cmd }),
        signal: AbortSignal.timeout(90000),
      })
      const data = await response.json()
      
      // Show safety level and audit ID
      if (data.audit_id) {
        setHistory(prev => [...prev, { type: 'system', text: `[${data.safety_level || 'safe'}] audit:${data.audit_id}` }])
      }
      
      // Parse the response
      const output = data.response || data.error || JSON.stringify(data)
      addAuditEntry(cmd, true)
      const lines = output.split('\n')
      setHistory(prev => [
        ...prev,
        ...lines.map((line: string) => ({ type: 'output', text: line }))
      ])
    } catch (error) {
      addAuditEntry(cmd, false)
      setHistory(prev => [...prev, { type: 'error', text: `Error: ${error}` }])
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!command.trim() || loading) return
    executeCommand(command)
    setCommand("")
  }

  const clearHistory = () => {
    setHistory([
      { type: 'system', text: 'Terminal cleared' },
      { type: 'system', text: 'Type "help" for available commands' },
    ])
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Terminal</h2>
          <p className="text-muted-foreground">
            Execute commands on NeuroLinux system
          </p>
        </div>
        <Button variant="outline" onClick={clearHistory}>
          <Trash2 className="mr-2 h-4 w-4" />
          Clear
        </Button>
      </div>

      <Card className="bg-black border-zinc-800">
        <CardHeader className="border-b border-zinc-800 py-3">
          <CardTitle className="flex items-center gap-2 text-sm text-zinc-400">
            <Terminal className="h-4 w-4" />
            neurolinux@localhost
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <ScrollArea className="h-[500px] p-4" ref={scrollRef}>
            <div className="font-mono text-sm space-y-1">
              {history.map((line, i) => (
                <div 
                  key={i} 
                  className={
                    line.type === 'system' ? 'text-yellow-500' :
                    line.type === 'input' ? 'text-green-500' :
                    line.type === 'error' ? 'text-red-500' :
                    'text-zinc-300'
                  }
                >
                  {line.text}
                </div>
              ))}
              {loading && <div className="text-blue-400 animate-pulse">Processing...</div>}
            </div>
          </ScrollArea>
          <form onSubmit={handleSubmit} className="border-t border-zinc-800 p-4 flex gap-2">
            <span className="text-green-500 font-mono">$</span>
            <Input
              ref={inputRef}
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Enter command... (↑↓ for history)"
              className="flex-1 bg-transparent border-none text-zinc-300 font-mono focus-visible:ring-0"
            />
            <Button type="submit" size="sm">
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Terminal className="h-4 w-4" />
              Quick Commands
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {[
                'system status',
                'list services',
                'list agents',
                'Pick up the red cube',
                'Wave hello',
                'Return home',
                'temperature',
                'cpu usage',
                'memory usage',
                'camera status',
                'run command uptime',
                'run command df -h',
                'help',
              ].map((cmd) => (
                <Button 
                  key={cmd} 
                  variant="outline" 
                  size="sm"
                  onClick={() => executeCommand(cmd)}
                  disabled={loading}
                >
                  {cmd}
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <History className="h-4 w-4" />
              Audit Log
            </CardTitle>
            <CardDescription>Recent command executions with safety levels</CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[200px]">
              <div className="space-y-2">
                {auditLog.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No audit entries yet</p>
                ) : (
                  auditLog.map((entry) => (
                    <div key={entry.id} className="flex items-center justify-between p-2 rounded border text-sm">
                      <div className="flex items-center gap-2">
                        <Badge variant={
                          entry.safety_level === 'safe' ? 'default' :
                          entry.safety_level === 'privileged' ? 'secondary' :
                          entry.safety_level === 'critical' ? 'destructive' : 'outline'
                        }>
                          {entry.safety_level}
                        </Badge>
                        <span className="font-mono text-xs truncate max-w-[150px]">{entry.command}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        {entry.success ? (
                          <Shield className="h-3 w-3 text-green-500" />
                        ) : (
                          <Shield className="h-3 w-3 text-red-500" />
                        )}
                        <span className="text-xs text-muted-foreground">
                          {new Date(entry.timestamp).toLocaleTimeString()}
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
