"use client"

import { useEffect, useState, useRef } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
import { 
  Camera, 
  Video, 
  VideoOff,
  Download,
  RefreshCw,
  Settings,
    Eye,
  Target,
  Crosshair,
  Play,
    Square,
  Zap,
  Box,
  User,
  Car,
  Dog,
  Loader2
} from "lucide-react"

interface CameraStatus {
  detected: boolean
  device: string | null
  model: string | null
  streaming: boolean
  resolution?: string
  fps?: number
}

interface DetectedObject {
  class: string
  confidence: number
  bbox: [number, number, number, number]
  tracked?: boolean
}

interface VisionSettings {
  yoloEnabled: boolean
  waldoEnabled: boolean
  confidenceThreshold: number
  maxDetections: number
  trackingMode: 'none' | 'single' | 'multi'
  modelSize: 'nano' | 'small' | 'medium' | 'large'
  resolution: '640x480' | '1280x720' | '1920x1080'
  fps: number
}

// Vision service runs on port 8004
const getVisionBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8004`
  }
  return 'http://localhost:8004'
}

// NIS integration on port 8080 (for chat commands)
// getNisBase available for future NIS integration
void function getNisBase() {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}

const classIcons: Record<string, React.ElementType> = {
  'person': User,
  'car': Car,
  'dog': Dog,
  'cat': Dog,
  'default': Box
}

export default function CameraPage() {
  const [status, setStatus] = useState<CameraStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [snapshotUrl, setSnapshotUrl] = useState<string | null>(null)
  const [capturing, setCapturing] = useState(false)
  const [streaming, setStreaming] = useState(false)
  const [detections, setDetections] = useState<DetectedObject[]>([])
  const [settings, setSettings] = useState<VisionSettings>({
    yoloEnabled: true,
    waldoEnabled: false,
    confidenceThreshold: 0.5,
    maxDetections: 10,
    trackingMode: 'none',
    modelSize: 'nano',
    resolution: '1280x720',
    fps: 30
  })
  const imgRef = useRef<HTMLImageElement>(null)
  const streamRef = useRef<HTMLImageElement>(null)
  void streamRef

  const [error, setError] = useState<string | null>(null)
  const [visionServiceRunning, setVisionServiceRunning] = useState(false)
  const [visionServiceAvailable, setVisionServiceAvailable] = useState(false)
  const [streamError, setStreamError] = useState(false)
  const streamingRef = useRef(false)

  const fetchStatus = async () => {
    const VISION_BASE = getVisionBase()
    try {
      // Check vision service health first
      const healthResp = await fetch(`${VISION_BASE}/health`, { signal: AbortSignal.timeout(3000) })
      if (!healthResp.ok) throw new Error('Vision service not responding')
      
      setVisionServiceAvailable(true)
      
      // Get full status
      const statusResp = await fetch(`${VISION_BASE}/status`, { signal: AbortSignal.timeout(3000) })
      const data = await statusResp.json()
      
      setStatus({
        detected: data.camera_open || data.cv2_available || false,
        device: data.cv2_available ? '/dev/video0' : null,
        model: data.model_type || null,
        streaming: data.running || false,
        resolution: '1280x720',
        fps: data.fps || 0
      })
      setVisionServiceRunning(data.running || false)
      setError(null)
      setStreamError(false)
    } catch (err) {
      console.error("Failed to fetch camera status:", err)
      setVisionServiceAvailable(false)
      setVisionServiceRunning(false)
      setError('Vision service not available on port 8004')
      setStatus(null)
    } finally {
      setLoading(false)
    }
  }

  // Start vision service
  const startVisionService = async () => {
    const VISION_BASE = getVisionBase()
    try {
      const resp = await fetch(`${VISION_BASE}/start?enable_yolo=true`, { method: 'POST' })
      if (resp.ok) {
        await fetchStatus()
      }
    } catch {
      setError('Failed to start vision service')
    }
  }

  // Stop vision service
  const stopVisionService = async () => {
    const VISION_BASE = getVisionBase()
    try {
      await fetch(`${VISION_BASE}/stop`, { method: 'POST' })
      await fetchStatus()
    } catch (err) {
      console.error('Failed to stop vision service:', err)
    }
  }

  useEffect(() => {
    fetchStatus()
    const interval = setInterval(fetchStatus, 5000)
    return () => clearInterval(interval)
  }, [])

  const captureSnapshot = async () => {
    const VISION_BASE = getVisionBase()
    setCapturing(true)
    try {
      // Get snapshot with detections
      const resp = await fetch(`${VISION_BASE}/snapshot/base64?detect=${settings.yoloEnabled}`)
      if (resp.ok) {
        const data = await resp.json()
        setSnapshotUrl(`data:image/jpeg;base64,${data.image_base64}`)
        if (data.detections) {
          setDetections(data.detections.map((det: { class_name?: string; confidence?: number; bbox?: number[]; track_id?: number }) => ({
            class: det.class_name || 'unknown',
            confidence: det.confidence || 0,
            bbox: det.bbox || [0, 0, 100, 100],
            tracked: det.track_id !== undefined
          })))
        }
      } else {
        setError('Failed to capture snapshot - is vision service running?')
      }
    } catch (err) {
      console.error("Failed to capture snapshot:", err)
      setError('Vision service not responding')
    } finally {
      setCapturing(false)
    }
  }

  const startStreaming = async () => {
    setStreamError(false)
    setDetections([]) // Clear any stale detections
    // First ensure vision service is running
    if (!visionServiceRunning) {
      await startVisionService()
      // Wait a moment for service to start
      await new Promise(r => setTimeout(r, 2000))
      await fetchStatus()
    }
    setStreaming(true)
    streamingRef.current = true
    pollDetections()
  }

  const pollDetections = async () => {
    const VISION_BASE = getVisionBase()
    
    const poll = async () => {
      if (!streamingRef.current) return
      
      try {
        const resp = await fetch(`${VISION_BASE}/detections`, { signal: AbortSignal.timeout(2000) })
        
        if (resp.ok) {
          const data = await resp.json()
          if (data.detections && Array.isArray(data.detections)) {
            setDetections(data.detections.map((det: { class_name?: string; confidence?: number; bbox?: number[]; track_id?: number }) => ({
              class: det.class_name || 'unknown',
              confidence: det.confidence || 0,
              bbox: det.bbox || [0, 0, 100, 100],
              tracked: det.track_id !== undefined
            })))
          }
        }
      } catch {
        // Silent fail - stream image will show error if service is down
      }
      
      if (streamingRef.current) {
        setTimeout(poll, 200) // Poll every 200ms for smoother updates
      }
    }
    
    poll()
  }

  const stopStreaming = () => {
    setStreaming(false)
    streamingRef.current = false
    setDetections([])
  }

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      streamingRef.current = false
    }
  }, [])

  const runYoloDetection = async () => {
    const VISION_BASE = getVisionBase()
    try {
      const resp = await fetch(`${VISION_BASE}/detect`, { method: 'POST' })
      if (resp.ok) {
        const data = await resp.json()
        setDetections(data.detections?.map((det: { class_name?: string; confidence?: number; bbox?: number[]; track_id?: number }) => ({
          class: det.class_name || 'unknown',
          confidence: det.confidence || 0,
          bbox: det.bbox || [0, 0, 100, 100],
          tracked: det.track_id !== undefined
        })) || [])
      } else {
        setError('Detection failed - check if YOLO model is loaded')
      }
    } catch (e) {
      console.error('Detection failed:', e)
      setError('Vision service not responding')
    }
  }

  // Save settings to vision service
  const saveSettings = async () => {
    const VISION_BASE = getVisionBase()
    try {
      // Enable/disable tracking
      if (settings.waldoEnabled) {
        await fetch(`${VISION_BASE}/tracking/enable`, { method: 'POST' })
      } else {
        await fetch(`${VISION_BASE}/tracking/disable`, { method: 'POST' })
      }
      
      // Switch model if needed
      await fetch(`${VISION_BASE}/model/switch?use_waldo=${settings.waldoEnabled}`, { method: 'POST' })
      
      // Store settings locally
      localStorage.setItem('neurolinux_vision_settings', JSON.stringify(settings))
      
      alert('Settings saved!')
    } catch {
      setError('Failed to save settings')
    }
  }

  // Load settings from localStorage on mount
  useEffect(() => {
    const saved = localStorage.getItem('neurolinux_vision_settings')
    if (saved) {
      try {
        setSettings(JSON.parse(saved))
      } catch {}
    }
  }, [])

  const downloadSnapshot = () => {
    if (snapshotUrl) {
      const link = document.createElement('a')
      link.href = snapshotUrl
      link.download = `neurolinux-snapshot-${Date.now()}.jpg`
      link.click()
    }
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64"><Loader2 className="h-8 w-8 animate-spin" /></div>
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Camera & Vision</h2>
          <p className="text-muted-foreground">
            Pi Camera with YOLO detection and WALDO tracking
          </p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <Badge variant={visionServiceAvailable ? (visionServiceRunning ? "default" : "secondary") : "destructive"}>
            {!visionServiceAvailable ? "Service Unavailable" : visionServiceRunning ? "Service Running" : "Service Stopped"}
          </Badge>
          {visionServiceAvailable && (
            <Badge variant={status?.detected ? "default" : "secondary"}>
              {status?.detected ? "Camera Online" : "Camera Offline"}
            </Badge>
          )}
          {visionServiceAvailable ? (
            !visionServiceRunning ? (
              <Button size="sm" onClick={startVisionService}>
                <Play className="mr-2 h-4 w-4" /> Start Service
              </Button>
            ) : (
              <Button variant="outline" size="sm" onClick={stopVisionService}>
                <Square className="mr-2 h-4 w-4" /> Stop Service
              </Button>
            )
          ) : (
            <Button size="sm" variant="outline" onClick={fetchStatus}>
              <RefreshCw className="mr-2 h-4 w-4" /> Check Connection
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={fetchStatus}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Error Display */}
      {error && (
        <Card className="border-red-500/50 bg-red-500/10">
          <CardContent className="flex items-center gap-3 py-4">
            <VideoOff className="h-5 w-5 text-red-500" />
            <div className="flex-1">
              <p className="text-sm text-red-400 font-medium">Vision Service Error</p>
              <p className="text-xs text-red-300">{error}</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => setError(null)}>
              Dismiss
            </Button>
          </CardContent>
        </Card>
      )}

      {/* Service Status Card */}
      {!visionServiceAvailable && !loading && (
        <Card className="border-red-500/50 bg-red-500/10">
          <CardContent className="flex items-center gap-3 py-4">
            <VideoOff className="h-5 w-5 text-red-500" />
            <div className="flex-1">
              <p className="text-sm text-red-400 font-medium">Vision Service Not Available</p>
              <p className="text-xs text-red-300">
                Cannot connect to vision service on port 8004. Start it on your NeuroLinux device:
              </p>
              <code className="text-xs text-red-200 bg-red-900/30 px-2 py-1 rounded mt-1 inline-block">
                python /opt/neurolinux/vision_service.py
              </code>
            </div>
            <Button size="sm" variant="outline" onClick={fetchStatus}>
              <RefreshCw className="mr-2 h-4 w-4" /> Retry Connection
            </Button>
          </CardContent>
        </Card>
      )}

      {visionServiceAvailable && !visionServiceRunning && !loading && (
        <Card className="border-yellow-500/50 bg-yellow-500/10">
          <CardContent className="flex items-center gap-3 py-4">
            <Camera className="h-5 w-5 text-yellow-500" />
            <div className="flex-1">
              <p className="text-sm text-yellow-400 font-medium">Vision Service Not Running</p>
              <p className="text-xs text-yellow-300">Start the vision service to enable camera streaming and YOLO detection</p>
            </div>
            <Button size="sm" onClick={startVisionService}>
              <Play className="mr-2 h-4 w-4" /> Start Vision Service
            </Button>
          </CardContent>
        </Card>
      )}

      <Tabs defaultValue="preview" className="space-y-4">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="preview">Preview</TabsTrigger>
          <TabsTrigger value="detection">YOLO Detection</TabsTrigger>
          <TabsTrigger value="tracking">WALDO Tracking</TabsTrigger>
          <TabsTrigger value="settings">Settings</TabsTrigger>
        </TabsList>

        {/* Preview Tab */}
        <TabsContent value="preview" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            <Card className="md:col-span-2">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center justify-between">
                  <span className="flex items-center gap-2">
                    <Video className="h-5 w-5" />
                    Live Preview
                  </span>
                  <div className="flex gap-2">
                    {streaming ? (
                      <Button variant="destructive" size="sm" onClick={stopStreaming}>
                        <Square className="mr-2 h-4 w-4" /> Stop
                      </Button>
                    ) : (
                      <Button size="sm" onClick={startStreaming} disabled={!status?.detected}>
                        <Play className="mr-2 h-4 w-4" /> Start Stream
                      </Button>
                    )}
                  </div>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="relative aspect-video bg-black rounded-lg overflow-hidden">
                  {streaming ? (
                    <>
                      {/* Real MJPEG Stream from Pi Camera */}
                      {!streamError ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img 
                          src={`${getVisionBase()}/stream?t=${Date.now()}`}
                          alt="Live Camera Feed"
                          className="w-full h-full object-contain"
                          onError={() => setStreamError(true)}
                          onLoad={() => setStreamError(false)}
                        />
                      ) : (
                        <div className="absolute inset-0 flex flex-col items-center justify-center text-center p-4 bg-black">
                          <VideoOff className="h-16 w-16 text-red-500 mb-4" />
                          <p className="text-white text-lg font-bold mb-2">Camera Stream Unavailable</p>
                          <p className="text-gray-400 text-sm max-w-md mb-4">
                            Vision service is not streaming. Make sure the camera is connected and the service is started.
                          </p>
                          <div className="flex gap-2">
                            <Button size="sm" onClick={startVisionService}>
                              <Play className="mr-2 h-4 w-4" /> Start Service
                            </Button>
                            <Button size="sm" variant="outline" onClick={() => { setStreamError(false); fetchStatus(); }}>
                              <RefreshCw className="mr-2 h-4 w-4" /> Retry
                            </Button>
                          </div>
                        </div>
                      )}
                      <div className="absolute top-2 left-2 bg-red-600 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                        <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
                        LIVE • {settings.resolution} @ {settings.fps}fps
                      </div>
                      {/* Detection count indicator - detections are drawn on the stream by vision service */}
                      {detections.length > 0 && (
                        <div className="absolute top-2 right-2 bg-green-600 text-white text-xs px-2 py-1 rounded">
                          {detections.length} objects detected
                        </div>
                      )}
                    </>
                  ) : snapshotUrl ? (
                    /* eslint-disable-next-line @next/next/no-img-element */
                    <img ref={imgRef} src={snapshotUrl} alt="Snapshot" className="w-full h-full object-contain" onError={() => setSnapshotUrl(null)} />
                  ) : (
                    <div className="absolute inset-0 flex items-center justify-center text-muted-foreground">
                      <Camera className="h-16 w-16 opacity-30" />
                    </div>
                  )}
                </div>
                <div className="flex gap-2 mt-4">
                  <Button onClick={captureSnapshot} disabled={!status?.detected || capturing} className="flex-1">
                    <Camera className="mr-2 h-4 w-4" />
                    {capturing ? "Capturing..." : "Capture Snapshot"}
                  </Button>
                  {snapshotUrl && (
                    <Button variant="outline" onClick={downloadSnapshot}>
                      <Download className="mr-2 h-4 w-4" /> Save
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Camera Info</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex justify-between"><span className="text-muted-foreground">Model</span><span>{status?.model || "Unknown"}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Device</span><span className="font-mono">{status?.device || "N/A"}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Resolution</span><span>{settings.resolution}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">FPS</span><span>{settings.fps}</span></div>
                <div className="flex justify-between"><span className="text-muted-foreground">Sensor</span><span>Sony IMX708</span></div>
                <div className="pt-2 border-t">
                  <div className="flex justify-between"><span className="text-muted-foreground">YOLO</span><Badge variant={settings.yoloEnabled ? "default" : "secondary"}>{settings.yoloEnabled ? "On" : "Off"}</Badge></div>
                  <div className="flex justify-between mt-1"><span className="text-muted-foreground">WALDO</span><Badge variant={settings.waldoEnabled ? "default" : "secondary"}>{settings.waldoEnabled ? "On" : "Off"}</Badge></div>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* YOLO Detection Tab */}
        <TabsContent value="detection" className="space-y-4">
          {/* Live Detection Stream */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2">
                <Eye className="h-5 w-5" />
                Live Detection Feed
              </CardTitle>
              <CardDescription>Real-time YOLO detection overlay on camera stream</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="relative aspect-video bg-black rounded-lg overflow-hidden">
                {settings.yoloEnabled ? (
                  <>
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img 
                      src={`${getVisionBase()}/stream`}
                      alt="YOLO Detection Feed"
                      className="w-full h-full object-contain"
                      onError={(e) => {
                        (e.target as HTMLImageElement).src = '';
                      }}
                    />
                    <div className="absolute top-2 left-2 bg-green-600 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                      <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
                      YOLO Active • {settings.modelSize}
                    </div>
                  </>
                ) : (
                  <div className="flex items-center justify-center h-full text-muted-foreground">
                    <div className="text-center">
                      <Eye className="h-16 w-16 mx-auto mb-4 opacity-30" />
                      <p>Enable YOLO detection to see live feed</p>
                    </div>
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Settings className="h-5 w-5" />
                  Detection Settings
                </CardTitle>
                <CardDescription>Configure YOLOv8 detection parameters</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <span>Enable Detection</span>
                  <Switch checked={settings.yoloEnabled} onCheckedChange={(v) => setSettings(s => ({...s, yoloEnabled: v}))} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm">Model Size</label>
                  <div className="flex gap-1">
                    {(['nano', 'small', 'medium', 'large'] as const).map(size => (
                      <Button key={size} size="sm" variant={settings.modelSize === size ? 'default' : 'outline'} onClick={() => setSettings(s => ({...s, modelSize: size}))}>
                        {size}
                      </Button>
                    ))}
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="text-sm">Confidence Threshold: {(settings.confidenceThreshold * 100).toFixed(0)}%</label>
                  <Progress value={settings.confidenceThreshold * 100} />
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => setSettings(s => ({...s, confidenceThreshold: Math.max(0.1, s.confidenceThreshold - 0.1)}))}>-10%</Button>
                    <Button size="sm" variant="outline" onClick={() => setSettings(s => ({...s, confidenceThreshold: Math.min(0.9, s.confidenceThreshold + 0.1)}))}>+10%</Button>
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="text-sm">Max Detections</label>
                  <Input type="number" value={settings.maxDetections} onChange={(e) => setSettings(s => ({...s, maxDetections: parseInt(e.target.value) || 10}))} />
                </div>
                <Button className="w-full" onClick={runYoloDetection} disabled={!settings.yoloEnabled}>
                  <Zap className="mr-2 h-4 w-4" /> Run Detection
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Detected Objects</CardTitle>
                <CardDescription>{detections.length} objects detected</CardDescription>
              </CardHeader>
              <CardContent>
                {detections.length > 0 ? (
                  <div className="space-y-2">
                    {detections.map((det, i) => {
                      const Icon = classIcons[det.class] || classIcons.default
                      return (
                        <div key={i} className="flex items-center justify-between p-2 rounded border">
                          <div className="flex items-center gap-2">
                            <Icon className="h-4 w-4" />
                            <span className="font-medium capitalize">{det.class}</span>
                            {det.tracked && <Badge variant="outline" className="text-xs">Tracking</Badge>}
                          </div>
                          <Badge>{(det.confidence * 100).toFixed(0)}%</Badge>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div className="text-center text-muted-foreground py-8">
                    <Eye className="h-12 w-12 mx-auto mb-2 opacity-30" />
                    <p>No detections yet</p>
                    <p className="text-xs">Start streaming to detect objects</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* WALDO Tracking Tab */}
        <TabsContent value="tracking" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Target className="h-5 w-5" />
                  WALDO Object Tracking
                </CardTitle>
                <CardDescription>Track and follow specific objects across frames</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <span>Enable Tracking</span>
                  <Switch checked={settings.waldoEnabled} onCheckedChange={(v) => setSettings(s => ({...s, waldoEnabled: v}))} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm">Tracking Mode</label>
                  <div className="flex gap-1">
                    {(['none', 'single', 'multi'] as const).map(mode => (
                      <Button key={mode} size="sm" variant={settings.trackingMode === mode ? 'default' : 'outline'} onClick={() => setSettings(s => ({...s, trackingMode: mode}))}>
                        {mode === 'none' ? 'None' : mode === 'single' ? 'Single' : 'Multi'}
                      </Button>
                    ))}
                  </div>
                </div>
                <div className="p-4 bg-muted rounded-lg">
                  <h4 className="font-medium mb-2">WALDO Features</h4>
                  <ul className="text-sm text-muted-foreground space-y-1">
                    <li>• Re-identification across frames</li>
                    <li>• Occlusion handling</li>
                    <li>• Trajectory prediction</li>
                    <li>• Multi-camera fusion ready</li>
                  </ul>
                </div>
                <div className="p-4 bg-blue-500/10 border border-blue-500/30 rounded-lg">
                  <h4 className="font-medium mb-2 text-blue-400">🚁 Altitude-Based Switching</h4>
                  <p className="text-sm text-muted-foreground mb-2">
                    Model automatically switches based on drone altitude:
                  </p>
                  <ul className="text-xs text-muted-foreground space-y-1">
                    <li>• <strong>Below 20m:</strong> YOLO (ground detection)</li>
                    <li>• <strong>Above 30m:</strong> WALDO (aerial detection)</li>
                  </ul>
                  <p className="text-xs text-blue-300 mt-2">
                    Flight controller sends altitude via POST /altitude
                  </p>
                </div>
                <Button className="w-full" disabled={!settings.waldoEnabled}>
                  <Crosshair className="mr-2 h-4 w-4" /> Start Tracking
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Tracked Objects</CardTitle>
              </CardHeader>
              <CardContent>
                {detections.filter(d => d.tracked).length > 0 ? (
                  <div className="space-y-2">
                    {detections.filter(d => d.tracked).map((det, i) => (
                      <div key={i} className="p-3 rounded border border-primary">
                        <div className="flex items-center justify-between">
                          <span className="font-medium capitalize">{det.class}</span>
                          <Badge variant="default">Active</Badge>
                        </div>
                        <div className="text-xs text-muted-foreground mt-1">
                          Position: ({det.bbox[0]}, {det.bbox[1]})
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-center text-muted-foreground py-8">
                    <Target className="h-12 w-12 mx-auto mb-2 opacity-30" />
                    <p>No objects being tracked</p>
                    <p className="text-xs">Click on a detection to start tracking</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Settings Tab */}
        <TabsContent value="settings" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Settings className="h-5 w-5" />
                  Camera Settings
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Resolution</label>
                  <div className="flex gap-1">
                    {(['640x480', '1280x720', '1920x1080'] as const).map(res => (
                      <Button key={res} size="sm" variant={settings.resolution === res ? 'default' : 'outline'} onClick={() => setSettings(s => ({...s, resolution: res}))}>
                        {res === '640x480' ? 'VGA' : res === '1280x720' ? 'HD' : 'FHD'}
                      </Button>
                    ))}
                  </div>
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Frame Rate</label>
                  <div className="flex gap-1">
                    {[15, 30, 60].map(fps => (
                      <Button key={fps} size="sm" variant={settings.fps === fps ? 'default' : 'outline'} onClick={() => setSettings(s => ({...s, fps}))}>
                        {fps} fps
                      </Button>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Vision Pipeline</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">YOLO Detection</p>
                    <p className="text-xs text-muted-foreground">YOLOv8 {settings.modelSize}</p>
                  </div>
                  <Switch checked={settings.yoloEnabled} onCheckedChange={(v) => setSettings(s => ({...s, yoloEnabled: v}))} />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">WALDO Tracking</p>
                    <p className="text-xs text-muted-foreground">{settings.trackingMode} mode</p>
                  </div>
                  <Switch checked={settings.waldoEnabled} onCheckedChange={(v) => setSettings(s => ({...s, waldoEnabled: v}))} />
                </div>
                <div className="pt-4 border-t space-y-2">
                  <Button className="w-full" onClick={saveSettings}>
                    <Settings className="mr-2 h-4 w-4" /> Save Settings
                  </Button>
                  <Button variant="outline" className="w-full" onClick={() => {
                    setSettings({
                      yoloEnabled: true,
                      waldoEnabled: false,
                      confidenceThreshold: 0.5,
                      maxDetections: 10,
                      trackingMode: 'none',
                      modelSize: 'nano',
                      resolution: '1280x720',
                      fps: 30
                    })
                  }}>
                    <RefreshCw className="mr-2 h-4 w-4" /> Reset to Defaults
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Service Info Card */}
          <Card>
            <CardHeader>
              <CardTitle>Vision Service Status</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="text-center p-3 bg-muted rounded-lg">
                  <p className="text-2xl font-bold">{status?.fps?.toFixed(1) || 0}</p>
                  <p className="text-xs text-muted-foreground">FPS</p>
                </div>
                <div className="text-center p-3 bg-muted rounded-lg">
                  <p className="text-2xl font-bold">{detections.length}</p>
                  <p className="text-xs text-muted-foreground">Detections</p>
                </div>
                <div className="text-center p-3 bg-muted rounded-lg">
                  <p className="text-2xl font-bold">{status?.model || 'none'}</p>
                  <p className="text-xs text-muted-foreground">Model</p>
                </div>
                <div className="text-center p-3 bg-muted rounded-lg">
                  <p className="text-2xl font-bold">{visionServiceRunning ? '✓' : '✗'}</p>
                  <p className="text-xs text-muted-foreground">Service</p>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
