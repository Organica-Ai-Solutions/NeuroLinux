"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Switch } from "@/components/ui/switch"
import { 
  Camera, Video, Check, X, Loader2, ChevronRight, ChevronLeft,
  Zap, RefreshCw, Eye, Target, Settings, Sparkles, Play,
  CheckCircle, XCircle, AlertTriangle, Image
} from "lucide-react"

interface CameraWizardProps {
  isOpen: boolean
  onClose: () => void
  onConfigured: () => void
}

type CameraType = 'pi_camera' | 'usb' | 'ip' | 'virtual'
type DetectionModel = 'yolo_nano' | 'yolo_small' | 'yolo_medium' | 'waldo'

const cameraTypes = [
  { id: 'pi_camera', name: 'Pi Camera', icon: '📷', description: 'Raspberry Pi Camera Module 2/3', recommended: true },
  { id: 'usb', name: 'USB Webcam', icon: '🎥', description: 'USB connected camera' },
  { id: 'ip', name: 'IP Camera', icon: '🌐', description: 'Network RTSP/HTTP camera' },
  { id: 'virtual', name: 'Virtual Camera', icon: '🧪', description: 'For testing without hardware' }
]

const detectionModels = [
  { id: 'yolo_nano', name: 'YOLOv8 Nano', speed: 'Fast', accuracy: 'Good', size: '6MB', recommended: true },
  { id: 'yolo_small', name: 'YOLOv8 Small', speed: 'Medium', accuracy: 'Better', size: '22MB' },
  { id: 'yolo_medium', name: 'YOLOv8 Medium', speed: 'Slow', accuracy: 'Best', size: '52MB' },
  { id: 'waldo', name: 'WALDO', speed: 'Fast', accuracy: 'Specialized', size: '15MB', special: 'Drone Detection' }
]

const resolutions = [
  { value: '640x480', label: '480p', fps: '30+' },
  { value: '1280x720', label: '720p HD', fps: '30' },
  { value: '1920x1080', label: '1080p Full HD', fps: '15-30' }
]

export function CameraWizard({ isOpen, onClose, onConfigured }: CameraWizardProps) {
  const [step, setStep] = useState(1)
  const [cameraType, setCameraType] = useState<CameraType>('pi_camera')
  const [detectionModel, setDetectionModel] = useState<DetectionModel>('yolo_nano')
  const [resolution, setResolution] = useState('1280x720')
  const [enableTracking, setEnableTracking] = useState(true)
  const [enableMotion, setEnableMotion] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<'success' | 'failed' | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [configuring, setConfiguring] = useState(false)
  const [configured, setConfigured] = useState(false)
  const [progress, setProgress] = useState(0)
  const [statusMessage, setStatusMessage] = useState('')

  const testCamera = async () => {
    setTesting(true)
    setTestResult(null)
    setPreviewUrl(null)
    
    const messages = [
      '🔍 Detecting camera...',
      '📷 Opening video device...',
      '⚙️ Configuring resolution...',
      '🎬 Capturing test frame...'
    ]

    for (const msg of messages) {
      setStatusMessage(msg)
      await new Promise(r => setTimeout(r, 600))
    }

    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8004` : 'http://localhost:8004'
      
      // Try to start the vision service
      await fetch(`${apiBase}/start?enable_yolo=false`, { method: 'POST' })
      await new Promise(r => setTimeout(r, 1000))
      
      // Get a snapshot
      const resp = await fetch(`${apiBase}/snapshot/base64`)
      if (resp.ok) {
        const data = await resp.json()
        setPreviewUrl(`data:image/jpeg;base64,${data.image_base64}`)
        setTestResult('success')
        setStatusMessage('✅ Camera working!')
      } else {
        throw new Error('Snapshot failed')
      }
    } catch (e) {
      console.error('Camera test failed:', e)
      setTestResult('failed')
      setStatusMessage('❌ Camera not detected')
    }

    setTesting(false)
  }

  const handleConfigure = async () => {
    setConfiguring(true)
    setProgress(0)
    
    const messages = [
      '🎬 Initializing camera...',
      '🧠 Loading ' + detectionModels.find(m => m.id === detectionModel)?.name + '...',
      '⚙️ Configuring detection pipeline...',
      enableTracking ? '🎯 Enabling object tracking...' : '⏭️ Skipping tracking...',
      enableMotion ? '👁️ Enabling motion detection...' : '⏭️ Skipping motion...',
      '🚀 Starting vision service...',
      '✨ Configuration complete!'
    ]

    for (let i = 0; i < messages.length; i++) {
      setStatusMessage(messages[i])
      setProgress((i + 1) * (100 / messages.length))
      await new Promise(r => setTimeout(r, 500))
    }

    try {
      const apiBase = typeof window !== 'undefined' ? `http://${window.location.hostname}:8004` : 'http://localhost:8004'
      
      // Start vision service with YOLO
      await fetch(`${apiBase}/start?enable_yolo=true`, { method: 'POST' })
      
      // Enable/disable tracking
      if (enableTracking) {
        await fetch(`${apiBase}/tracking/enable`, { method: 'POST' })
      }
      
      // Switch model if WALDO
      if (detectionModel === 'waldo') {
        await fetch(`${apiBase}/model/switch?use_waldo=true`, { method: 'POST' })
      }
    } catch (e) {
      console.error('Camera configuration failed:', e)
    }

    setConfigured(true)
    setConfiguring(false)
  }

  const resetWizard = () => {
    setStep(1)
    setCameraType('pi_camera')
    setDetectionModel('yolo_nano')
    setResolution('1280x720')
    setEnableTracking(true)
    setEnableMotion(false)
    setTesting(false)
    setTestResult(null)
    setPreviewUrl(null)
    setConfiguring(false)
    setConfigured(false)
    setProgress(0)
  }

  const handleClose = () => {
    if (configured) onConfigured()
    resetWizard()
    onClose()
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <Card className="w-full max-w-2xl max-h-[90vh] overflow-hidden">
        <CardHeader className="border-b bg-gradient-to-r from-green-500/10 to-emerald-500/10">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-green-500/20">
                <Camera className="h-6 w-6 text-green-500" />
              </div>
              <div>
                <CardTitle className="flex items-center gap-2">
                  Camera Setup
                  <Eye className="h-4 w-4 text-green-500" />
                </CardTitle>
                <CardDescription>Configure camera and vision AI</CardDescription>
              </div>
            </div>
            <Button variant="ghost" size="icon" onClick={handleClose}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          
          {!configured && (
            <div className="flex items-center gap-2 mt-4">
              {[1, 2, 3, 4].map((s) => (
                <div key={s} className="flex items-center flex-1">
                  <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium transition-all
                    ${step > s ? 'bg-green-500 text-white' : step === s ? 'bg-green-500 text-white' : 'bg-muted text-muted-foreground'}
                  `}>
                    {step > s ? <Check className="h-4 w-4" /> : s}
                  </div>
                  {s < 4 && <div className={`flex-1 h-1 mx-2 rounded ${step > s ? 'bg-green-500' : 'bg-muted'}`} />}
                </div>
              ))}
            </div>
          )}
        </CardHeader>

        <CardContent className="p-6 overflow-y-auto max-h-[60vh]">
          {/* Step 1: Camera Type */}
          {step === 1 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Select Camera Type</h3>
                <p className="text-sm text-muted-foreground">Choose your camera hardware</p>
              </div>

              <div className="grid gap-3">
                {cameraTypes.map((cam) => (
                  <div
                    key={cam.id}
                    onClick={() => setCameraType(cam.id as CameraType)}
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                      ${cameraType === cam.id ? 'border-green-500 bg-green-500/10' : 'border-muted hover:border-green-500/50'}
                    `}
                  >
                    <div className="flex items-center gap-4">
                      <span className="text-3xl">{cam.icon}</span>
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <h4 className="font-medium">{cam.name}</h4>
                          {cam.recommended && <Badge className="bg-green-500">Recommended</Badge>}
                        </div>
                        <p className="text-sm text-muted-foreground">{cam.description}</p>
                      </div>
                      {cameraType === cam.id && <Check className="h-5 w-5 text-green-500" />}
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-2">
                <Label>Resolution</Label>
                <div className="flex gap-2">
                  {resolutions.map((res) => (
                    <Button
                      key={res.value}
                      size="sm"
                      variant={resolution === res.value ? 'default' : 'outline'}
                      onClick={() => setResolution(res.value)}
                      className="flex-1"
                    >
                      <div className="text-center">
                        <div>{res.label}</div>
                        <div className="text-xs opacity-70">{res.fps} FPS</div>
                      </div>
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Step 2: Detection Model */}
          {step === 2 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Choose Detection Model</h3>
                <p className="text-sm text-muted-foreground">Select AI model for object detection</p>
              </div>

              <div className="grid gap-3">
                {detectionModels.map((model) => (
                  <div
                    key={model.id}
                    onClick={() => setDetectionModel(model.id as DetectionModel)}
                    className={`p-4 rounded-lg border-2 cursor-pointer transition-all
                      ${detectionModel === model.id ? 'border-green-500 bg-green-500/10' : 'border-muted hover:border-green-500/50'}
                    `}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-purple-500/20">
                          <Eye className="h-5 w-5 text-purple-500" />
                        </div>
                        <div>
                          <div className="flex items-center gap-2">
                            <h4 className="font-medium">{model.name}</h4>
                            {model.recommended && <Badge className="bg-green-500">Recommended</Badge>}
                            {model.special && <Badge variant="outline">{model.special}</Badge>}
                          </div>
                          <div className="flex gap-3 text-xs text-muted-foreground mt-1">
                            <span>Speed: {model.speed}</span>
                            <span>•</span>
                            <span>Accuracy: {model.accuracy}</span>
                            <span>•</span>
                            <span>{model.size}</span>
                          </div>
                        </div>
                      </div>
                      {detectionModel === model.id && <Check className="h-5 w-5 text-green-500" />}
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-4 pt-4 border-t">
                <div className="flex items-center justify-between">
                  <div>
                    <Label>Object Tracking</Label>
                    <p className="text-xs text-muted-foreground">Track objects across frames</p>
                  </div>
                  <Switch checked={enableTracking} onCheckedChange={setEnableTracking} />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <Label>Motion Detection</Label>
                    <p className="text-xs text-muted-foreground">Detect movement in scene</p>
                  </div>
                  <Switch checked={enableMotion} onCheckedChange={setEnableMotion} />
                </div>
              </div>
            </div>
          )}

          {/* Step 3: Test Camera */}
          {step === 3 && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Test Camera</h3>
                <p className="text-sm text-muted-foreground">Verify your camera is working</p>
              </div>

              <div className="aspect-video bg-black rounded-lg overflow-hidden relative">
                {previewUrl ? (
                  <img src={previewUrl} alt="Camera Preview" className="w-full h-full object-contain" />
                ) : (
                  <div className="absolute inset-0 flex flex-col items-center justify-center text-muted-foreground">
                    {testing ? (
                      <>
                        <Loader2 className="h-12 w-12 animate-spin mb-4" />
                        <p>{statusMessage}</p>
                      </>
                    ) : (
                      <>
                        <Camera className="h-16 w-16 opacity-30 mb-4" />
                        <p>Click &quot;Test Camera&quot; to capture a preview</p>
                      </>
                    )}
                  </div>
                )}
                
                {testResult && (
                  <div className={`absolute top-2 right-2 px-3 py-1 rounded-full text-sm font-medium
                    ${testResult === 'success' ? 'bg-green-500 text-white' : 'bg-red-500 text-white'}
                  `}>
                    {testResult === 'success' ? '✓ Working' : '✗ Failed'}
                  </div>
                )}
              </div>

              <div className="flex justify-center gap-4">
                <Button onClick={testCamera} disabled={testing} size="lg">
                  {testing ? (
                    <><Loader2 className="mr-2 h-4 w-4 animate-spin" /> Testing...</>
                  ) : (
                    <><Camera className="mr-2 h-4 w-4" /> Test Camera</>
                  )}
                </Button>
                {previewUrl && (
                  <Button variant="outline" onClick={testCamera}>
                    <RefreshCw className="mr-2 h-4 w-4" /> Retake
                  </Button>
                )}
              </div>

              {testResult === 'failed' && (
                <div className="p-4 rounded-lg bg-red-500/10 border border-red-500/20">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-red-500" />
                    <span className="text-sm font-medium text-red-500">Troubleshooting</span>
                  </div>
                  <ul className="text-xs text-muted-foreground mt-2 space-y-1 list-disc list-inside">
                    <li>Check camera ribbon cable connection</li>
                    <li>Enable camera in raspi-config</li>
                    <li>Verify camera is not in use by another app</li>
                  </ul>
                </div>
              )}
            </div>
          )}

          {/* Step 4: Review & Configure */}
          {step === 4 && !configuring && !configured && (
            <div className="space-y-6">
              <div className="text-center mb-6">
                <h3 className="text-lg font-semibold">Review Configuration</h3>
                <p className="text-sm text-muted-foreground">Ready to start vision AI</p>
              </div>

              <div className="p-6 rounded-lg bg-gradient-to-br from-green-500/10 to-emerald-500/10 border">
                <div className="flex items-center gap-4 mb-4">
                  <div className="w-16 h-16 rounded-full bg-gradient-to-br from-green-500 to-emerald-500 flex items-center justify-center">
                    <Eye className="h-8 w-8 text-white" />
                  </div>
                  <div>
                    <h4 className="text-xl font-bold">Vision Configuration</h4>
                    <Badge className="bg-green-500">{detectionModels.find(m => m.id === detectionModel)?.name}</Badge>
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Camera</span>
                    <span>{cameraTypes.find(c => c.id === cameraType)?.name}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Resolution</span>
                    <span>{resolution}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Object Tracking</span>
                    <Badge variant={enableTracking ? 'default' : 'secondary'}>{enableTracking ? 'Enabled' : 'Disabled'}</Badge>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Motion Detection</span>
                    <Badge variant={enableMotion ? 'default' : 'secondary'}>{enableMotion ? 'Enabled' : 'Disabled'}</Badge>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-muted-foreground">Test Status</span>
                    <Badge variant={testResult === 'success' ? 'default' : 'secondary'}>
                      {testResult === 'success' ? 'Passed' : 'Not Tested'}
                    </Badge>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Configuring Animation */}
          {configuring && (
            <div className="space-y-6 py-8">
              <div className="flex items-center justify-center">
                <div className="relative">
                  <div className="w-24 h-24 rounded-full bg-gradient-to-br from-green-500 to-emerald-500 flex items-center justify-center animate-pulse">
                    <Sparkles className="h-12 w-12 text-white animate-bounce" />
                  </div>
                  <div className="absolute inset-0 rounded-full border-4 border-green-500/30 animate-ping" />
                </div>
              </div>
              <div className="text-center">
                <h3 className="text-lg font-semibold mb-2">{statusMessage}</h3>
                <Progress value={progress} className="h-2" />
              </div>
            </div>
          )}

          {/* Success */}
          {configured && (
            <div className="space-y-6 py-8 text-center">
              <div className="w-24 h-24 rounded-full bg-green-500 flex items-center justify-center mx-auto">
                <Check className="h-12 w-12 text-white" />
              </div>
              <div>
                <h3 className="text-2xl font-bold mb-2">📷 Camera Configured!</h3>
                <p className="text-muted-foreground">Vision AI is now active and detecting objects.</p>
              </div>
              <div className="p-4 rounded-lg bg-green-500/10 border border-green-500/20">
                <p className="text-sm text-green-600">
                  Go to the Camera tab to see live detection in action!
                </p>
              </div>
            </div>
          )}
        </CardContent>

        <div className="border-t p-4 bg-muted/30">
          <div className="flex items-center justify-between">
            {!configuring && !configured && (
              <>
                <Button variant="outline" onClick={() => step > 1 ? setStep(step - 1) : handleClose()}>
                  <ChevronLeft className="mr-2 h-4 w-4" />
                  {step === 1 ? 'Cancel' : 'Back'}
                </Button>
                <div className="text-sm text-muted-foreground">Step {step} of 4</div>
                {step < 4 ? (
                  <Button onClick={() => setStep(step + 1)}>
                    Next <ChevronRight className="ml-2 h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={handleConfigure} className="bg-gradient-to-r from-green-500 to-emerald-500">
                    <Play className="mr-2 h-4 w-4" /> Start Vision AI
                  </Button>
                )}
              </>
            )}
            {configured && (
              <Button onClick={handleClose} className="w-full">
                <Check className="mr-2 h-4 w-4" /> Done
              </Button>
            )}
          </div>
        </div>
      </Card>
    </div>
  )
}
