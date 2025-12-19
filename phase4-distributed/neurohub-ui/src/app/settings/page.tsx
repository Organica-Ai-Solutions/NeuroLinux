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
  XCircle,
  Download,
  AlertTriangle,
  HardDrive
} from "lucide-react"
import { Progress } from "@/components/ui/progress"

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

interface OTAHealth {
  healthy: boolean
  checks: Array<{ name: string; value: number | boolean; threshold?: number; passed: boolean }>
  blocking_issues: string[]
}

interface SettingsState {
  apiEndpoint: string
  nisEndpoint: string
  wsEndpoint: string
  autoRefresh: boolean
  refreshInterval: number
  realtimeCharts: boolean
  requireAuth: boolean
  twoFactorAuth: boolean
  sessionTimeout: number
  agentAlerts: boolean
  deviceAlerts: boolean
  performanceAlerts: boolean
  soundNotifications: boolean
  darkMode: boolean
  compactMode: boolean
  animations: boolean
}

const defaultSettings: SettingsState = {
  apiEndpoint: 'http://localhost:8080',
  nisEndpoint: 'http://localhost:8000',
  wsEndpoint: 'ws://localhost:8000/ws',
  autoRefresh: true,
  refreshInterval: 30,
  realtimeCharts: true,
  requireAuth: true,
  twoFactorAuth: false,
  sessionTimeout: 60,
  agentAlerts: true,
  deviceAlerts: true,
  performanceAlerts: true,
  soundNotifications: false,
  darkMode: true,
  compactMode: false,
  animations: true
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<SettingsState>(defaultSettings)
  const [connectionStatus, setConnectionStatus] = useState<'idle' | 'testing' | 'success' | 'error'>('idle')
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [systemInfo, setSystemInfo] = useState<any>(null)
  const [saving, setSaving] = useState(false)
  const [otaHealth, setOtaHealth] = useState<OTAHealth | null>(null)
  const [checkingUpdates, setCheckingUpdates] = useState(false)
  const [updateAvailable, setUpdateAvailable] = useState(false)
  const [hasChanges, setHasChanges] = useState(false)

  // Load settings from localStorage on mount
  useEffect(() => {
    const saved = localStorage.getItem('neurolinux_settings')
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        setSettings({ ...defaultSettings, ...parsed })
      } catch {}
    }
  }, [])

  // Track changes
  const updateSetting = <K extends keyof SettingsState>(key: K, value: SettingsState[K]) => {
    setSettings(prev => ({ ...prev, [key]: value }))
    setHasChanges(true)
  }

  useEffect(() => {
    // Fetch system info on load
    fetch(`${API_BASE}/v4/system/metrics`)
      .then(r => r.json())
      .then(d => setSystemInfo(d))
      .catch(() => {})
    
    // Fetch OTA health
    fetch(`${API_BASE}/v4/ota/health`)
      .then(r => r.json())
      .then(d => setOtaHealth(d))
      .catch(() => {})
  }, [])

  const checkForUpdates = async () => {
    setCheckingUpdates(true)
    try {
      const resp = await fetch(`${API_BASE}/v4/ota/check`)
      const data = await resp.json()
      setUpdateAvailable(data.updates_available || false)
    } catch (e) {
      console.error('Failed to check for updates:', e)
    } finally {
      setCheckingUpdates(false)
    }
  }

  const requestUpdate = async (component: string) => {
    try {
      const resp = await fetch(`${API_BASE}/v4/ota/update?component=${component}`, { method: 'POST' })
      const data = await resp.json()
      if (data.confirmation_id) {
        alert(`Update requested. Confirmation ID: ${data.confirmation_id}\n\nConfirm within ${data.expires_in_seconds}s to proceed.`)
      } else if (data.error) {
        alert(`Update blocked: ${data.error}\n${data.blocking_issues?.join(', ') || ''}`)
      }
    } catch (e) {
      alert('Failed to request update')
    }
  }

  const testConnection = async () => {
    setConnectionStatus('testing')
    try {
      const resp = await fetch(`${settings.apiEndpoint}/health`, { signal: AbortSignal.timeout(5000) })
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
      // Save to localStorage
      localStorage.setItem('neurolinux_settings', JSON.stringify(settings))
      setHasChanges(false)
      
      // Also try to save to backend if available
      try {
        await fetch(`${settings.apiEndpoint}/v4/settings`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(settings)
        })
      } catch {
        // Backend save failed, but localStorage succeeded
      }
      
      alert('Settings saved!')
    } finally {
      setSaving(false)
    }
  }

  const resetSettings = () => {
    if (confirm('Reset all settings to defaults?')) {
      setSettings(defaultSettings)
      setHasChanges(true)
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
          <TabsTrigger value="updates">
            <Download className="mr-2 h-4 w-4" />
            Updates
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
                <Switch checked={settings.autoRefresh} onCheckedChange={v => updateSetting('autoRefresh', v)} />
              </div>
              <Separator />
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <Label>Real-time charts</Label>
                  <p className="text-sm text-muted-foreground">
                    Enable live updating charts
                  </p>
                </div>
                <Switch checked={settings.realtimeCharts} onCheckedChange={v => updateSetting('realtimeCharts', v)} />
              </div>
              <Separator />
              <div className="space-y-2">
                <Label>Refresh Interval (seconds)</Label>
                <Input type="number" value={settings.refreshInterval} onChange={e => updateSetting('refreshInterval', parseInt(e.target.value) || 30)} className="w-32" />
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
                <Input value={settings.apiEndpoint} onChange={e => updateSetting('apiEndpoint', e.target.value)} />
              </div>
              <div className="space-y-2">
                <Label>NIS Protocol API</Label>
                <Input value={settings.nisEndpoint} onChange={e => updateSetting('nisEndpoint', e.target.value)} />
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
                <Button onClick={saveSettings} disabled={saving || !hasChanges}>
                  <Save className="mr-2 h-4 w-4" />
                  {saving ? 'Saving...' : hasChanges ? 'Save Changes' : 'Saved'}
                </Button>
                <Button variant="outline" onClick={resetSettings}>
                  Reset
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
                <Input value={settings.wsEndpoint} onChange={e => updateSetting('wsEndpoint', e.target.value)} />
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

        <TabsContent value="updates" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <HardDrive className="h-5 w-5" />
                System Health
              </CardTitle>
              <CardDescription>
                Health checks must pass before OTA updates can proceed
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {otaHealth ? (
                <>
                  <div className="flex items-center gap-2 mb-4">
                    {otaHealth.healthy ? (
                      <Badge className="bg-green-500"><CheckCircle className="h-3 w-3 mr-1" />Healthy</Badge>
                    ) : (
                      <Badge variant="destructive"><AlertTriangle className="h-3 w-3 mr-1" />Unhealthy</Badge>
                    )}
                    <span className="text-sm text-muted-foreground">
                      {otaHealth.checks.filter(c => c.passed).length}/{otaHealth.checks.length} checks passed
                    </span>
                  </div>
                  <div className="space-y-3">
                    {otaHealth.checks.map((check, i) => (
                      <div key={i} className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          {check.passed ? (
                            <CheckCircle className="h-4 w-4 text-green-500" />
                          ) : (
                            <XCircle className="h-4 w-4 text-red-500" />
                          )}
                          <span className="text-sm">{check.name.replace(/_/g, ' ')}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          {typeof check.value === 'number' && check.threshold && (
                            <>
                              <Progress value={check.value} className="w-24 h-2" />
                              <span className="text-xs text-muted-foreground w-16">
                                {check.value.toFixed(1)}% / {check.threshold}%
                              </span>
                            </>
                          )}
                          {typeof check.value === 'boolean' && (
                            <Badge variant={check.value ? 'default' : 'secondary'}>
                              {check.value ? 'Active' : 'Inactive'}
                            </Badge>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                  {otaHealth.blocking_issues.length > 0 && (
                    <div className="mt-4 p-3 bg-red-500/10 rounded-lg">
                      <p className="text-sm font-medium text-red-500">Blocking Issues:</p>
                      <ul className="text-sm text-red-400 list-disc list-inside">
                        {otaHealth.blocking_issues.map((issue, i) => (
                          <li key={i}>{issue}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-sm text-muted-foreground">Loading health status...</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Download className="h-5 w-5" />
                OTA Updates
              </CardTitle>
              <CardDescription>
                Over-the-air updates with health-gating and rollback support
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium">Current Version</p>
                  <p className="text-sm text-muted-foreground">v0.5.1</p>
                </div>
                <Button variant="outline" onClick={checkForUpdates} disabled={checkingUpdates}>
                  <RefreshCw className={`mr-2 h-4 w-4 ${checkingUpdates ? 'animate-spin' : ''}`} />
                  {checkingUpdates ? 'Checking...' : 'Check for Updates'}
                </Button>
              </div>
              
              {updateAvailable && (
                <div className="p-3 bg-blue-500/10 rounded-lg">
                  <p className="text-sm font-medium text-blue-500">Update Available!</p>
                </div>
              )}

              <Separator />

              <div className="space-y-2">
                <Label>Update Components</Label>
                <div className="flex flex-wrap gap-2">
                  {['neurolinux-core', 'neurohub-ui', 'nis-protocol', 'bitnet-service'].map(component => (
                    <Button 
                      key={component}
                      variant="outline" 
                      size="sm"
                      onClick={() => requestUpdate(component)}
                      disabled={!otaHealth?.healthy}
                    >
                      <Download className="mr-2 h-3 w-3" />
                      {component}
                    </Button>
                  ))}
                </div>
                {!otaHealth?.healthy && (
                  <p className="text-xs text-muted-foreground">
                    Updates disabled - system health check failed
                  </p>
                )}
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
