"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Shield, Key, Lock, AlertTriangle, CheckCircle, Users } from "lucide-react"

const securityEvents = [
  { id: 1, type: 'success', message: 'API key rotated successfully', time: '2 min ago' },
  { id: 2, type: 'success', message: 'TLS certificate renewed', time: '1 hour ago' },
  { id: 3, type: 'warning', message: 'Failed login attempt from 192.168.1.200', time: '3 hours ago' },
  { id: 4, type: 'success', message: 'Firewall rules updated', time: '1 day ago' },
]

export default function SecurityPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Security</h2>
          <p className="text-muted-foreground">
            System security and access control
          </p>
        </div>
        <Button>
          <Shield className="mr-2 h-4 w-4" />
          Security Scan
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
            <CardTitle className="text-sm font-medium">Active Sessions</CardTitle>
            <Users className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">3</div>
            <p className="text-xs text-muted-foreground">Authenticated users</p>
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

      <Card>
        <CardHeader>
          <CardTitle>NASA-Grade Redundancy</CardTitle>
          <CardDescription>Triple Modular Redundancy (TMR) status</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-3">
            {['Primary', 'Secondary', 'Tertiary'].map((node, i) => (
              <div key={node} className="p-4 rounded-lg border">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-medium">{node} Node</span>
                  <Badge variant="outline" className="text-green-500">Healthy</Badge>
                </div>
                <div className="space-y-1 text-sm text-muted-foreground">
                  <p>Watchdog: Active</p>
                  <p>Last sync: {i + 1}ms ago</p>
                  <p>Consensus: Agreed</p>
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
