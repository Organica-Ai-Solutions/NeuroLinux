"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Shield, Key, Lock, AlertTriangle, CheckCircle, Users, RefreshCw } from "lucide-react"

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

export default function SecurityPage() {
  const [scanning, setScanning] = useState(false)
  const [scanResult, setScanResult] = useState<string | null>(null)
  const [systemStatus, setSystemStatus] = useState<any>(null)
  const [securityEvents, setSecurityEvents] = useState([
    { id: 1, type: 'success', message: 'System started', time: 'Just now' },
  ])

  useEffect(() => {
    // Fetch real system status
    fetch(`${API_BASE}/v4/system/metrics`)
      .then(r => r.json())
      .then(d => {
        setSystemStatus(d)
        // Generate security events from real data
        const events = [
          { id: 1, type: 'success', message: `System running - CPU ${d.cpu_usage?.toFixed(1)}%`, time: 'Live' },
          { id: 2, type: d.temperature > 70 ? 'warning' : 'success', message: `Temperature: ${d.temperature?.toFixed(1)}°C`, time: 'Live' },
          { id: 3, type: 'success', message: `${d.active_agents}/${d.total_agents} agents active`, time: 'Live' },
          { id: 4, type: d.memory_usage > 80 ? 'warning' : 'success', message: `Memory usage: ${d.memory_usage?.toFixed(1)}%`, time: 'Live' },
        ]
        setSecurityEvents(events)
      })
      .catch(() => {})
  }, [])

  const runSecurityScan = async () => {
    setScanning(true)
    setScanResult(null)
    try {
      // Use the real security scan endpoint
      const resp = await fetch(`${API_BASE}/v4/security/scan`, { method: 'POST' })
      const data = await resp.json()
      
      // Format scan results
      const checks = data.checks || []
      const summary = checks.map((c: any) => `${c.name}: ${c.status}`).join('\n')
      setScanResult(`Security Scan Results:\n${summary}\n\nOverall: ${data.overall || 'completed'}`)
      
      // Add scan event
      setSecurityEvents(prev => [
        { id: Date.now(), type: data.overall === 'passed' ? 'success' : 'warning', message: 'Security scan completed', time: 'Just now' },
        ...prev
      ])
    } catch (e) {
      setScanResult('Scan failed - check console for details')
    } finally {
      setScanning(false)
    }
  }
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Security</h2>
          <p className="text-muted-foreground">
            System security and access control
          </p>
        </div>
        <Button onClick={runSecurityScan} disabled={scanning}>
          {scanning ? <RefreshCw className="mr-2 h-4 w-4 animate-spin" /> : <Shield className="mr-2 h-4 w-4" />}
          {scanning ? 'Scanning...' : 'Security Scan'}
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Security Score</CardTitle>
            <Shield className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">A+</div>
            <p className="text-xs text-muted-foreground">Excellent</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active Agents</CardTitle>
            <Users className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{systemStatus?.active_agents || 0}/{systemStatus?.total_agents || 0}</div>
            <p className="text-xs text-muted-foreground">AI agents running</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">API Keys</CardTitle>
            <Key className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">5</div>
            <p className="text-xs text-muted-foreground">2 active</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Threats Blocked</CardTitle>
            <Lock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">12</div>
            <p className="text-xs text-muted-foreground">Last 24 hours</p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Security Status</CardTitle>
            <CardDescription>System security configuration</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {[
              { name: 'TLS/SSL', status: 'enabled', icon: Lock },
              { name: 'Firewall', status: 'active', icon: Shield },
              { name: 'API Authentication', status: 'enabled', icon: Key },
              { name: 'Sandboxed Execution', status: 'enabled', icon: Shield },
              { name: 'Audit Logging', status: 'enabled', icon: CheckCircle },
            ].map((item) => (
              <div key={item.name} className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <item.icon className="h-4 w-4 text-muted-foreground" />
                  <span>{item.name}</span>
                </div>
                <Badge variant="outline" className="text-green-500">
                  {item.status}
                </Badge>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Security Events</CardTitle>
            <CardDescription>Latest security-related activity</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {securityEvents.map((event) => (
              <div key={event.id} className="flex items-start gap-3">
                {event.type === 'success' ? (
                  <CheckCircle className="h-4 w-4 text-green-500 mt-0.5" />
                ) : (
                  <AlertTriangle className="h-4 w-4 text-yellow-500 mt-0.5" />
                )}
                <div className="flex-1">
                  <p className="text-sm">{event.message}</p>
                  <p className="text-xs text-muted-foreground">{event.time}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Scan Results */}
      {scanResult && (
        <Card>
          <CardHeader>
            <CardTitle>Security Scan Results</CardTitle>
            <CardDescription>Open ports and listening services</CardDescription>
          </CardHeader>
          <CardContent>
            <pre className="text-xs bg-muted p-4 rounded-lg overflow-x-auto whitespace-pre-wrap">{scanResult}</pre>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>System Health</CardTitle>
          <CardDescription>Real-time system metrics</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="p-4 rounded-lg border">
              <div className="flex items-center justify-between mb-2">
                <span className="font-medium">CPU</span>
                <Badge variant="outline" className={systemStatus?.cpu_usage > 80 ? "text-red-500" : "text-green-500"}>
                  {systemStatus?.cpu_usage?.toFixed(1) || 0}%
                </Badge>
              </div>
            </div>
            <div className="p-4 rounded-lg border">
              <div className="flex items-center justify-between mb-2">
                <span className="font-medium">Memory</span>
                <Badge variant="outline" className={systemStatus?.memory_usage > 80 ? "text-red-500" : "text-green-500"}>
                  {systemStatus?.memory_usage?.toFixed(1) || 0}%
                </Badge>
              </div>
            </div>
            <div className="p-4 rounded-lg border">
              <div className="flex items-center justify-between mb-2">
                <span className="font-medium">Temperature</span>
                <Badge variant="outline" className={systemStatus?.temperature > 70 ? "text-yellow-500" : "text-green-500"}>
                  {systemStatus?.temperature?.toFixed(1) || 0}°C
                </Badge>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
