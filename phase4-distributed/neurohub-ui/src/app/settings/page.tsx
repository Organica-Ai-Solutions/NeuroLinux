"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { Separator } from "@/components/ui/separator"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Badge } from "@/components/ui/badge"
import { 
  Settings, 
  Server, 
  Shield, 
  Bell, 
  Palette,
  Save,
  RefreshCw,
  CheckCircle,
  XCircle
} from "lucide-react"

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

export default function SettingsPage() {
  const [apiEndpoint, setApiEndpoint] = useState('http://localhost:8080')
  const [nisEndpoint, setNisEndpoint] = useState('http://localhost:8000')
  const [connectionStatus, setConnectionStatus] = useState<'idle' | 'testing' | 'success' | 'error'>('idle')
  const [systemInfo, setSystemInfo] = useState<any>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    // Fetch system info on load
    fetch(`${API_BASE}/v4/system/metrics`)
      .then(r => r.json())
      .then(d => setSystemInfo(d))
      .catch(() => {})
  }, [])

  const testConnection = async () => {
    setConnectionStatus('testing')
    try {
      const resp = await fetch(`${apiEndpoint}/health`)
      if (resp.ok) {
        setConnectionStatus('success')
      } else {
        setConnectionStatus('error')
      }
    } catch {
      setConnectionStatus('error')
    }
  }

  const saveSettings = async () => {
    setSaving(true)
    try {
      // Save to localStorage for now
      localStorage.setItem('neurolinux_api_endpoint', apiEndpoint)
      localStorage.setItem('neurolinux_nis_endpoint', nisEndpoint)
      alert('Settings saved!')
    } finally {
      setSaving(false)
    }
  }
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Settings</h2>
        <p className="text-muted-foreground">
          Configure NeuroLinux and NIS Protocol settings
        </p>
      </div>

      <Tabs defaultValue="general" className="space-y-4">
        <TabsList>
          <TabsTrigger value="general">
            <Settings className="mr-2 h-4 w-4" />
            General
          </TabsTrigger>
          <TabsTrigger value="api">
            <Server className="mr-2 h-4 w-4" />
            API
          </TabsTrigger>
          <TabsTrigger value="security">
            <Shield className="mr-2 h-4 w-4" />
            Security
          </TabsTrigger>
          <TabsTrigger value="notifications">
            <Bell className="mr-2 h-4 w-4" />
            Notifications
          </TabsTrigger>
          <TabsTrigger value="appearance">
            <Palette className="mr-2 h-4 w-4" />
            Appearance
          </TabsTrigger>
        </TabsList>

        <TabsContent value="general" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>System Information</CardTitle>
              <CardDescription>
                NeuroLinux and NIS Protocol version information
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>NeuroLinux Version</Label>
                  <Input value="0.5.0-alpha" disabled />
                </div>
                <div className="space-y-2">
                  <Label>NIS Protocol Version</Label>
                  <Input value="4.0.0" disabled />
                </div>
                <div className="space-y-2">
                  <Label>CPU Usage</Label>
                  <Input value={systemInfo ? `${systemInfo.cpu_usage?.toFixed(1)}%` : 'Loading...'} disabled />
                </div>
                <div className="space-y-2">
                  <Label>Memory Usage</Label>
                  <Input value={systemInfo ? `${systemInfo.memory_usage?.toFixed(1)}%` : 'Loading...'} disabled />
                </div>
                <div className="space-y-2">
                  <Label>Temperature</Label>
                  <Input value={systemInfo ? `${systemInfo.temperature?.toFixed(1)}°C` : 'Loading...'} disabled />
                </div>
                <div className="space-y-2">
                  <Label>Target Platform</Label>
                  <Input value="Raspberry Pi 5" disabled />
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Dashboard Settings</CardTitle>
              <CardDescription>
                Configure dashboard behavior
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Auto-refresh</Label>
                  <p className="text-sm text-muted-foreground">
                    Automatically refresh dashboard data
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Real-time charts</Label>
                  <p className="text-sm text-muted-foreground">
                    Enable live updating charts
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="space-y-2">
                <Label>Refresh Interval (seconds)</Label>
                <Input type="number" defaultValue="30" className="w-32" />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="api" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>NIS Protocol API</CardTitle>
              <CardDescription>
                Configure API connection settings
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label>NeuroLinux Core API</Label>
                <Input value={apiEndpoint} onChange={e => setApiEndpoint(e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label>NIS Protocol API</Label>
                <Input value={nisEndpoint} onChange={e => setNisEndpoint(e.target.value)} />
              </div>
              <div className="flex items-center gap-2">
                <Label>Connection Status:</Label>
                {connectionStatus === 'idle' && <Badge variant="outline">Not tested</Badge>}
                {connectionStatus === 'testing' && <Badge variant="outline">Testing...</Badge>}
                {connectionStatus === 'success' && <Badge className="bg-green-500"><CheckCircle className="h-3 w-3 mr-1" />Connected</Badge>}
                {connectionStatus === 'error' && <Badge variant="destructive"><XCircle className="h-3 w-3 mr-1" />Failed</Badge>}
              </div>
              <div className="flex gap-2">
                <Button variant="outline" onClick={testConnection} disabled={connectionStatus === 'testing'}>
                  <RefreshCw className="mr-2 h-4 w-4" />
                  Test Connection
                </Button>
                <Button onClick={saveSettings} disabled={saving}>
                  <Save className="mr-2 h-4 w-4" />
                  {saving ? 'Saving...' : 'Save'}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>WebSocket Settings</CardTitle>
              <CardDescription>
                Configure real-time communication
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label>WebSocket URL</Label>
                <Input defaultValue="ws://localhost:8000/ws" />
              </div>
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Enable WebSocket</Label>
                  <p className="text-sm text-muted-foreground">
                    Use WebSocket for real-time updates
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="security" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Authentication</CardTitle>
              <CardDescription>
                Configure security settings
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Require Authentication</Label>
                  <p className="text-sm text-muted-foreground">
                    Require login to access dashboard
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Two-Factor Authentication</Label>
                  <p className="text-sm text-muted-foreground">
                    Enable 2FA for additional security
                  </p>
                </div>
                <Switch />
              </div>
              <Separator />
              <div className="space-y-2">
                <Label>Session Timeout (minutes)</Label>
                <Input type="number" defaultValue="60" className="w-32" />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="notifications" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Notification Preferences</CardTitle>
              <CardDescription>
                Configure how you receive alerts
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Agent Alerts</Label>
                  <p className="text-sm text-muted-foreground">
                    Notify when agents go offline or error
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Device Alerts</Label>
                  <p className="text-sm text-muted-foreground">
                    Notify when devices disconnect
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Performance Alerts</Label>
                  <p className="text-sm text-muted-foreground">
                    Notify on high CPU/memory usage
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Sound Notifications</Label>
                  <p className="text-sm text-muted-foreground">
                    Play sound for critical alerts
                  </p>
                </div>
                <Switch />
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="appearance" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Theme</CardTitle>
              <CardDescription>
                Customize the dashboard appearance
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Dark Mode</Label>
                  <p className="text-sm text-muted-foreground">
                    Use dark theme
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Compact Mode</Label>
                  <p className="text-sm text-muted-foreground">
                    Reduce spacing for more content
                  </p>
                </div>
                <Switch />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Animations</Label>
                  <p className="text-sm text-muted-foreground">
                    Enable UI animations
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
