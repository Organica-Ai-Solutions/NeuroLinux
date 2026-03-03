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
import YoloFeed, { type YoloResult, type YoloDetection } from "@/components/vision/YoloFeed"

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

// Agent runs on port 8085 — has /camera/snapshot and /camera/stream
const getAgentBase = () => {
  if (typeof window !== 'undefined') return `http://${window.location.hostname}:8085`
  return 'http://localhost:8085'
}
const getNisBase = () => {
  if (typeof window !== 'undefined') return `http://${window.location.hostname}:8000`
  return 'http://localhost:8000'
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
  const [yoloResult,  setYoloResult]  = useState<YoloResult | null>(null)
  const [yoloDetections, setYoloDetections] = useState<YoloDetection[]>([])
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
    const AGENT = getAgentBase()
    try {
      const resp = await fetch(`${AGENT}/camera/status`, { signal: AbortSignal.timeout(4000) })
      if (!resp.ok) throw new Error('Agent not responding')
      const data = await resp.json()
      setVisionServiceAvailable(true)
      setVisionServiceRunning(data.available || false)
      setStatus({
        detected: data.available || false,
        device: data.opencv ? '/dev/video0' : null,
        model: data.picamera2 ? 'PiCamera2' : data.opencv ? 'OpenCV' : null,
        streaming: false,
        resolution: '640x480',
        fps: 10
      })
      setError(null)
      setStreamError(false)
    } catch (err) {
      console.error("Failed to fetch camera status:", err)
      setVisionServiceAvailable(false)
      setVisionServiceRunning(false)
      setError('Agent not reachable on port 8085')
      setStatus(null)
    } finally {
      setLoading(false)
    }
  }

  const startVisionService = async () => { await fetchStatus() }
  const stopVisionService  = async () => { stopStreaming() }

  useEffect(() => {
    fetchStatus()
    const interval = setInterval(fetchStatus, 5000)
    return () => clearInterval(interval)
  }, [])

  const captureSnapshot = async () => {
    const AGENT = getAgentBase()
    setCapturing(true)
    try {
      const resp = await fetch(`${AGENT}/camera/snapshot`, { signal: AbortSignal.timeout(8000) })
      if (resp.ok) {
        const data = await resp.json()
        if (data.image_base64) {
          setSnapshotUrl(`data:image/jpeg;base64,${data.image_base64}`)
        } else {
          setError(data.error || 'No image returned')
        }
      } else {
        setError('Snapshot failed')
      }
    } catch (err) {
      console.error("Snapshot failed:", err)
      setError('Agent not responding')
    } finally {
      setCapturing(false)
    }
  }

  const startStreaming = async () => {
    setStreamError(false)
    setStreaming(true)
    streamingRef.current = true
  }

  const pollDetections = async () => { /* no-op: detections not available from agent */ }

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
    setCapturing(true)
    try {
      const params = new URLSearchParams({ targets: 'lighter,bottle,cup,box,bin,person,chair,remote,phone,scissors,knife,spoon,fork', conf: '0.20' })
      const r = await fetch(`${getAgentBase()}/yolo/detect?${params}`, { signal: AbortSignal.timeout(12000) })
      if (r.ok) {
        const d: YoloResult = await r.json()
        setYoloResult(d)
        setYoloDetections(d.detections)
        if (d.annotated_b64) setSnapshotUrl(`data:image/jpeg;base64,${d.annotated_b64}`)
        setDetections(d.detections.map(det => ({ class: det.label, confidence: det.conf, bbox: [det.x1, det.y1, det.x2, det.y2] as [number,number,number,number] })))
      }
    } catch (e) {
      setError(`YOLO detect failed: ${e}`)
    } finally {
      setCapturing(false)
    }
  }

  const saveSettings = async () => {
    localStorage.setItem('neurolinux_vision_settings', JSON.stringify(settings))
    alert('Settings saved!')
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
                Cannot connect to NeuroLinux agent on port 8085.
              </p>
              <code className="text-xs text-red-200 bg-red-900/30 px-2 py-1 rounded mt-1 inline-block">
                systemctl status neurolinux-agent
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
                      {/* MJPEG Stream from agent :8085/camera/stream */}
                      {!streamError ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img 
                          src={`${getAgentBase()}/camera/stream`}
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
                        LIVE • agent:8085 • ~10fps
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

          {/* Live YOLO feed — polls NIS /yolo/detect, draws bboxes server-side */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2">
                <Eye className="h-5 w-5 text-green-400" />
                Live YOLO Detection
                <Badge variant="outline" className="text-xs font-mono text-green-400 border-green-500/30">YOLOv8n · AGENT :8085</Badge>
              </CardTitle>
              <CardDescription>
                Real-time object detection — bounding boxes drawn server-side by NIS YOLO route
              </CardDescription>
            </CardHeader>
            <CardContent>
              <YoloFeed
                nisUrl={getAgentBase()}
                targets="lighter,bottle,cup,box,bin,person,chair,remote,phone,scissors,knife,spoon,fork,laptop,mouse,clock,vase,book"
                conf={settings.confidenceThreshold}
                pollMs={1500}
                autoStart={settings.yoloEnabled}
                compact={false}
                onDetect={(r: YoloResult) => {
                  setYoloResult(r)
                  setYoloDetections(r.detections)
                  if (r.annotated_b64) setSnapshotUrl(`data:image/jpeg;base64,${r.annotated_b64}`)
                  setDetections(r.detections.map(d => ({
                    class: d.label,
                    confidence: d.conf,
                    bbox: [d.x1, d.y1, d.x2, d.y2] as [number,number,number,number]
                  })))
                }}
              />
            </CardContent>
          </Card>

          {/* Detection settings + latest result stats */}
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Settings className="h-4 w-4" />
                  Detection Settings
                </CardTitle>
                <CardDescription className="text-xs">Adjust confidence, snap once, or use continuous polling above</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm">Enable Detection</span>
                  <Switch checked={settings.yoloEnabled} onCheckedChange={(v) => setSettings(s => ({...s, yoloEnabled: v}))} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm">Confidence: {(settings.confidenceThreshold * 100).toFixed(0)}%</label>
                  <Progress value={settings.confidenceThreshold * 100} />
                  <div className="flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => { setSettings(s => ({...s, confidenceThreshold: Math.max(0.05, s.confidenceThreshold - 0.05)})) }}>-5%</Button>
                    <Button size="sm" variant="outline" onClick={() => { setSettings(s => ({...s, confidenceThreshold: Math.min(0.9, s.confidenceThreshold + 0.05)})) }}>+5%</Button>
                  </div>
                </div>
                <Button className="w-full gap-2" onClick={runYoloDetection} disabled={capturing}>
                  {capturing
                    ? <><Loader2 className="h-4 w-4 animate-spin" /> Detecting...</>
                    : <><Zap className="h-4 w-4" /> Snap + Detect Once</>
                  }
                </Button>
                {yoloResult && (
                  <div className="text-xs text-muted-foreground space-y-0.5 pt-1 border-t">
                    <p>Model: <span className="font-mono text-green-400">{yoloResult.model}</span></p>
                    <p>Frame: <span className="font-mono">{yoloResult.frame_w}×{yoloResult.frame_h}</span></p>
                    <p>Latency: <span className="font-mono">{yoloResult.latency_ms}ms</span></p>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Detected Objects</CardTitle>
                <CardDescription className="text-xs">{yoloDetections.length} objects · {detections.length} total</CardDescription>
              </CardHeader>
              <CardContent>
                {yoloDetections.length > 0 ? (
                  <div className="space-y-1.5">
                    {yoloDetections.map((det, i) => {
                      const Icon = classIcons[det.label] ?? classIcons.default
                      return (
                        <div key={i} className="flex items-center justify-between p-2 rounded border text-xs">
                          <div className="flex items-center gap-2">
                            <Icon className="h-3.5 w-3.5 shrink-0" />
                            <span className="font-medium capitalize">{det.label}</span>
                            <span className="text-muted-foreground font-mono text-[10px]">[{det.cx},{det.cy}]</span>
                          </div>
                          <Badge className="text-[10px]">{(det.conf * 100).toFixed(0)}%</Badge>
                        </div>
                      )
                    })}
                  </div>
                ) : (
                  <div className="text-center text-muted-foreground py-8">
                    <Eye className="h-10 w-10 mx-auto mb-2 opacity-30" />
                    <p className="text-sm">No detections yet</p>
                    <p className="text-xs">Start YOLO above or press Snap</p>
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
