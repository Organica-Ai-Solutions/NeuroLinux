"use client"

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Terminal, Send, Trash2 } from "lucide-react"
import { useState, useRef, useEffect } from "react"

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

export default function TerminalPage() {
  const [command, setCommand] = useState("")
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState([
    { type: 'system', text: 'NeuroLinux Terminal v0.5.0' },
    { type: 'system', text: 'Connected to Agentic AI OS' },
    { type: 'system', text: 'Type commands or natural language. Try: "help", "system status", "list agents"' },
  ])
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [history])

  const executeCommand = async (cmd: string) => {
    setLoading(true)
    setHistory(prev => [...prev, { type: 'input', text: `$ ${cmd}` }])
    
    try {
      // Use the agentic AI to process commands
      const response = await fetch(`${API_BASE}/v4/nis/chat?message=${encodeURIComponent(cmd)}`, {
        method: 'POST'
      })
      const data = await response.json()
      
      // Parse the response
      const output = data.response || data.error || JSON.stringify(data)
      
      // Split multi-line output
      const lines = output.split('\n')
      setHistory(prev => [
        ...prev,
        ...lines.map((line: string) => ({ type: 'output', text: line }))
      ])
    } catch (error) {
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
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              placeholder="Enter command..."
              className="flex-1 bg-transparent border-none text-zinc-300 font-mono focus-visible:ring-0"
            />
            <Button type="submit" size="sm">
              <Send className="h-4 w-4" />
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Quick Commands</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {[
              'system status',
              'list services',
              'list agents',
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
    </div>
  )
}
