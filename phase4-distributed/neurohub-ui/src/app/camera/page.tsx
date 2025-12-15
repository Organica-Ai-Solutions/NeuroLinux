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
  Maximize2,
  Eye,
  Target,
  Crosshair,
  Play,
  Pause,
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

const getApiBase = () => {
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

  const fetchStatus = async () => {
    const API_BASE = getApiBase()
    try {
      const resp = await fetch(`${API_BASE}/v4/camera/status`)
      const data = await resp.json()
      setStatus(data)
    } catch (error) {
      console.error("Failed to fetch camera status:", error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchStatus()
    const interval = setInterval(fetchStatus, 5000)
    return () => clearInterval(interval)
  }, [])

  const captureSnapshot = async () => {
    const API_BASE = getApiBase()
    setCapturing(true)
    try {
      const timestamp = Date.now()
      setSnapshotUrl(`${API_BASE}/v4/camera/snapshot?t=${timestamp}`)
    } catch (error) {
      console.error("Failed to capture snapshot:", error)
    } finally {
      setCapturing(false)
    }
  }

  const startStreaming = async () => {
    setStreaming(true)
    // Start polling for real detections from vision service
    pollDetections()
  }

  const pollDetections = async () => {
    const API_BASE = getApiBase()
    const VISION_PORT = 8004 // NeuroLinux Vision Service
    const visionBase = `http://${typeof window !== 'undefined' ? window.location.hostname : 'localhost'}:${VISION_PORT}`
    
    const poll = async () => {
      if (!streaming) return
      
      try {
        // Try to get real detections from vision service
        const resp = await fetch(`${visionBase}/detect`, { 
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ confidence_threshold: settings.confidenceThreshold })
        })
        
        if (resp.ok) {
          const data = await resp.json()
          if (data.detections && Array.isArray(data.detections)) {
            const realDetections: DetectedObject[] = data.detections.map((det: any) => ({
              class: det.class_name || det.class || 'unknown',
              confidence: det.confidence || 0,
              bbox: det.bbox || [0, 0, 100, 100],
              tracked: det.track_id !== undefined
            }))
            setDetections(realDetections)
          }
        }
      } catch (error) {
        console.log('Vision service not available, waiting...')
        // Don't show mock data - just show empty until real service responds
      }
      
      // Continue polling while streaming
      if (streaming) {
        setTimeout(poll, 500) // Poll every 500ms
      }
    }
    
    poll()
  }

  const stopStreaming = () => {
    setStreaming(false)
    setDetections([])
  }

  // Effect to manage polling lifecycle
  useEffect(() => {
    if (streaming) {
      pollDetections()
    }
    return () => {
      // Cleanup handled by streaming state check in poll function
    }
  }, [streaming])

  const runYoloDetection = async () => {
    const API_BASE = getApiBase()
    try {
      const resp = await fetch(`${API_BASE}/v4/nis/chat?message=detect%20objects`, { method: 'POST' })
      const data = await resp.json()
      alert(data.response || 'Detection complete')
    } catch (e) {
      console.error('Detection failed:', e)
    }
  }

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
        <div className="flex gap-2">
          <Badge variant={status?.detected ? "default" : "destructive"}>
            {status?.detected ? "Camera Online" : "Camera Offline"}
          </Badge>
          <Button variant="outline" size="sm" onClick={fetchStatus}>
            <RefreshCw className="h-4 w-4" />
          </Button>
        </div>
      </div>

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
                      <img 
                        src={`${getApiBase()}/v4/camera/stream`}
                        alt="Live Camera Feed"
                        className="w-full h-full object-contain"
                        onError={(e) => {
                          const img = e.target as HTMLImageElement;
                          img.style.display = 'none';
                          // Show error overlay
                          const parent = img.parentElement;
                          if (parent && !parent.querySelector('.stream-error')) {
                            const errorDiv = document.createElement('div');
                            errorDiv.className = 'stream-error absolute inset-0 flex flex-col items-center justify-center text-center p-4';
                            errorDiv.innerHTML = `
                              <div class="text-red-500 text-6xl mb-4">📷</div>
                              <div class="text-white text-lg font-bold mb-2">Camera Stream Unavailable</div>
                              <div class="text-gray-400 text-sm max-w-md">
                                The Pi Camera 3 is detected but experiencing I/O errors.<br/>
                                <span class="text-yellow-500">Check the ribbon cable connection.</span>
                              </div>
                            `;
                            parent.appendChild(errorDiv);
                          }
                        }}
                        onLoad={(e) => {
                          (e.target as HTMLImageElement).style.display = 'block';
                        }}
                      />
                      <div className="absolute top-2 left-2 bg-red-600 text-white text-xs px-2 py-1 rounded flex items-center gap-1">
                        <span className="w-2 h-2 bg-white rounded-full animate-pulse"></span>
                        LIVE • {settings.resolution} @ {settings.fps}fps
                      </div>
                      {/* Detection overlays - these come from the stream with YOLO */}
                      {detections.map((det, i) => (
                        <div
                          key={i}
                          className="absolute border-2 border-green-500"
                          style={{
                            left: det.bbox[0],
                            top: det.bbox[1],
                            width: det.bbox[2],
                            height: det.bbox[3],
                          }}
                        >
                          <span className="absolute -top-6 left-0 bg-green-500 text-black text-xs px-1 rounded">
                            {det.class} {(det.confidence * 100).toFixed(0)}%
                            {det.tracked && " 🎯"}
                          </span>
                        </div>
                      ))}
                    </>
                  ) : snapshotUrl ? (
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
                    <img 
                      src={`${getApiBase()}/v4/camera/stream/detection`}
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
                <div className="pt-4 border-t">
                  <Button variant="outline" className="w-full">
                    <RefreshCw className="mr-2 h-4 w-4" /> Reset to Defaults
                  </Button>
                </div>
              </CardContent>
            </Card>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  )
}
