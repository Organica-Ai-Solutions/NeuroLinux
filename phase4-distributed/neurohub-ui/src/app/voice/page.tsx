"use client"

import { useState, useEffect } from "react"
import { VoiceControl } from "@/components/voice/VoiceControl"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Mic, Volume2, Zap, MessageSquare } from "lucide-react"

export default function VoicePage() {
  const [isInsecure, setIsInsecure] = useState(false)
  useEffect(() => {
    setIsInsecure(!window.isSecureContext && window.location.hostname !== "localhost")
  }, [])
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Voice Control</h2>
        <p className="text-muted-foreground">Control NeuroLinux with your voice</p>
      </div>

      {isInsecure && (
        <div className="rounded-lg border border-amber-500/50 bg-amber-500/10 p-4 text-amber-200/90 text-sm">
          <strong>Microphone blocked on HTTP.</strong> Browsers require HTTPS or <code className="bg-black/20 px-1 rounded">localhost</code> for mic access. From this PC, open <code className="bg-black/20 px-1 rounded">http://localhost:3000/voice</code> (same network) or set up the Pi as a hosts entry so you can reach it via <code className="bg-black/20 px-1 rounded">neurolinux.local</code>.
        </div>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        <VoiceControl />

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Zap className="h-5 w-5" />
                Quick Commands
              </CardTitle>
              <CardDescription>Common voice commands</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-2 text-sm">
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Cookoff</Badge>
                  <span className="text-muted-foreground">&quot;pick up the lighter&quot;, &quot;run the demo&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Dance</Badge>
                  <span className="text-muted-foreground">&quot;dance reggaeton&quot;, &quot;baila cumbia&quot;, &quot;do salsa&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">xArm</Badge>
                  <span className="text-muted-foreground">&quot;wave&quot;, &quot;go home&quot;, &quot;open gripper&quot;, &quot;stop&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Vision</Badge>
                  <span className="text-muted-foreground">&quot;what do you see&quot;, &quot;take a picture&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Status</Badge>
                  <span className="text-muted-foreground">&quot;status&quot;, &quot;how are you&quot;</span>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MessageSquare className="h-5 w-5" />
                Usage Tips
              </CardTitle>
            </CardHeader>
            <CardContent className="text-sm text-muted-foreground space-y-2">
              <p>• <strong>Wake Word Mode:</strong> Say &quot;Hey Neuro&quot; followed by your command</p>
              <p>• <strong>Direct Mode:</strong> Disable wake word to speak commands directly</p>
              <p>• <strong>TTS:</strong> Enable text-to-speech for audio responses</p>
              <p>• <strong>Browser:</strong> Works best in Chrome/Edge with microphone permission</p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
