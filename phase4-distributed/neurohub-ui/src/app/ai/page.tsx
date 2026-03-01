"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Input } from "@/components/ui/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Progress } from "@/components/ui/progress"
import { 
  Brain, Eye, MessageSquare, Cpu,
  Camera, Sparkles, Zap
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

interface DetectedObject {
  label: string
  confidence: number
  bbox: [number, number, number, number]
}

export default function AIPage() {
  const [chatInput, setChatInput] = useState("")
  const [chatHistory, setChatHistory] = useState<{role: string, content: string}[]>([])
  const [loading, setLoading] = useState(false)
  const [detections, setDetections] = useState<DetectedObject[]>([])
  const [modelStatus] = useState({
    llm: { loaded: true, name: "BitNet 1.58b", memory: "1.2GB" },
    vision: { loaded: true, name: "YOLOv8n", memory: "45MB" },
    stt: { loaded: false, name: "Whisper Tiny", memory: "150MB" },
    tts: { loaded: true, name: "Piper", memory: "80MB" }
  })

  const sendChat = async () => {
    if (!chatInput.trim()) return
    
    const userMessage = chatInput
    setChatInput("")
    setChatHistory(prev => [...prev, { role: "user", content: userMessage }])
    setLoading(true)

    try {
      const res = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userMessage }),
        signal: AbortSignal.timeout(20000),
      })
      const data = await res.json()
      setChatHistory(prev => [...prev, { role: "assistant", content: data.response || data.content || "No response" }])
    } catch (e) {
      setChatHistory(prev => [...prev, { role: "assistant", content: `Error: ${e}` }])
    } finally {
      setLoading(false)
    }
  }

  const runVisionDetection = async () => {
    setLoading(true)
    try {
      // Take snapshot via agent, then try YOLO detection
      const snapResp = await fetch(`${API_BASE_URL}/camera/snapshot`, { method: "POST", signal: AbortSignal.timeout(8000) }).catch(() => null)
      if (snapResp?.ok) {
        const snapData = await snapResp.json()
        const detResp = await fetch(`${API_BASE_URL}/yolo/detect`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image: snapData.image }),
          signal: AbortSignal.timeout(10000),
        }).catch(() => null)
        if (detResp?.ok) {
          const detData = await detResp.json()
          setDetections(detData.detections ?? detData.objects ?? [])
        } else {
          setDetections([{ label: "snapshot taken", confidence: 1.0, bbox: [0, 0, 0, 0] }])
        }
      } else {
        setDetections([{ label: "camera unavailable", confidence: 0, bbox: [0, 0, 0, 0] }])
      }
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">AI Integration</h2>
        <p className="text-muted-foreground">Local LLM, Vision AI, and autonomous capabilities</p>
      </div>

      {/* Model Status */}
      <div className="grid gap-4 md:grid-cols-4">
        {Object.entries(modelStatus).map(([key, model]) => (
          <Card key={key}>
            <CardContent className="pt-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-medium capitalize">{key}</div>
                  <div className="text-xs text-muted-foreground">{model.name}</div>
                </div>
                <Badge variant={model.loaded ? "default" : "secondary"}>
                  {model.loaded ? "Loaded" : "Unloaded"}
                </Badge>
              </div>
              <div className="text-xs text-muted-foreground mt-2">
                Memory: {model.memory}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Tabs defaultValue="chat" className="space-y-4">
        <TabsList>
          <TabsTrigger value="chat">
            <MessageSquare className="h-4 w-4 mr-2" />
            AI Chat
          </TabsTrigger>
          <TabsTrigger value="vision">
            <Eye className="h-4 w-4 mr-2" />
            Vision AI
          </TabsTrigger>
          <TabsTrigger value="autonomous">
            <Zap className="h-4 w-4 mr-2" />
            Autonomous
          </TabsTrigger>
        </TabsList>

        <TabsContent value="chat">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Brain className="h-5 w-5" />
                Local LLM Chat
              </CardTitle>
              <CardDescription>Chat with BitNet running locally on the Pi</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <ScrollArea className="h-[300px] w-full rounded-md border p-4">
                {chatHistory.length === 0 ? (
                  <div className="text-center text-muted-foreground py-8">
                    Start a conversation with the local AI
                  </div>
                ) : (
                  <div className="space-y-4">
                    {chatHistory.map((msg, i) => (
                      <div
                        key={i}
                        className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                      >
                        <div
                          className={`max-w-[80%] rounded-lg px-4 py-2 ${
                            msg.role === "user"
                              ? "bg-primary text-primary-foreground"
                              : "bg-muted"
                          }`}
                        >
                          {msg.content}
                        </div>
                      </div>
                    ))}
                    {loading && (
                      <div className="flex justify-start">
                        <div className="bg-muted rounded-lg px-4 py-2">
                          <Sparkles className="h-4 w-4 animate-pulse" />
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </ScrollArea>
              <div className="flex gap-2">
                <Input
                  placeholder="Ask the AI anything..."
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && sendChat()}
                  disabled={loading}
                />
                <Button onClick={sendChat} disabled={loading}>
                  Send
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="vision">
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Camera className="h-5 w-5" />
                  Camera Feed
                </CardTitle>
                <CardDescription>Live camera with object detection</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="aspect-video bg-muted rounded-lg flex items-center justify-center relative overflow-hidden">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img 
                    src={`${API_BASE_URL}/camera/stream`}
                    alt="Camera feed"
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      (e.target as HTMLImageElement).style.display = 'none'
                    }}
                  />
                  <div className="absolute inset-0 flex items-center justify-center">
                    <Camera className="h-12 w-12 text-muted-foreground" />
                  </div>
                </div>
                <Button className="w-full mt-4" onClick={runVisionDetection} disabled={loading}>
                  <Eye className="h-4 w-4 mr-2" />
                  Run Detection
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Detected Objects</CardTitle>
                <CardDescription>YOLO object detection results</CardDescription>
              </CardHeader>
              <CardContent>
                {detections.length === 0 ? (
                  <div className="text-center text-muted-foreground py-8">
                    Run detection to see results
                  </div>
                ) : (
                  <div className="space-y-3">
                    {detections.map((obj, i) => (
                      <div key={i} className="p-3 bg-muted rounded-lg">
                        <div className="flex items-center justify-between mb-2">
                          <span className="font-medium capitalize">{obj.label}</span>
                          <Badge variant="outline">
                            {(obj.confidence * 100).toFixed(1)}%
                          </Badge>
                        </div>
                        <Progress value={obj.confidence * 100} />
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="autonomous">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Zap className="h-5 w-5" />
                Autonomous Tasks
              </CardTitle>
              <CardDescription>AI-driven autonomous operations</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <Button variant="outline" className="h-24 flex-col">
                  <Eye className="h-6 w-6 mb-2" />
                  <span>Explore & Map</span>
                  <span className="text-xs text-muted-foreground">Autonomous exploration</span>
                </Button>
                <Button variant="outline" className="h-24 flex-col">
                  <Camera className="h-6 w-6 mb-2" />
                  <span>Object Search</span>
                  <span className="text-xs text-muted-foreground">Find specific objects</span>
                </Button>
                <Button variant="outline" className="h-24 flex-col">
                  <Brain className="h-6 w-6 mb-2" />
                  <span>Learn Environment</span>
                  <span className="text-xs text-muted-foreground">Build spatial memory</span>
                </Button>
                <Button variant="outline" className="h-24 flex-col">
                  <Cpu className="h-6 w-6 mb-2" />
                  <span>Self-Optimize</span>
                  <span className="text-xs text-muted-foreground">Tune parameters</span>
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
