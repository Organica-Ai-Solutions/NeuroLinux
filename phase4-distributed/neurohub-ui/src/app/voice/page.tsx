"use client"

import { useState, useEffect } from "react"
import { VoiceControl } from "@/components/voice/VoiceControl"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Mic, Radio, Zap, MessageSquare } from "lucide-react"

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
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/5 p-4 text-sm space-y-2">
          <p className="text-amber-300 font-semibold">⚠️ Microphone blocked on HTTP.</p>
          <p className="text-amber-200/80">
            Browsers require HTTPS or <code className="bg-black/20 px-1 rounded">localhost</code> for mic access.
            Use <strong>http://localhost:3000/voice</strong> from this PC, or use{" "}
            <strong className="text-blue-400">Mode B (Pi Mic)</strong> below — no browser mic needed.
          </p>
          <div className="rounded-md border border-blue-500/30 bg-blue-500/5 px-3 py-2 flex items-start gap-2 mt-1">
            <Radio className="h-4 w-4 text-blue-400 mt-0.5 shrink-0" />
            <div className="text-blue-200/80 text-xs">
              <strong className="text-blue-400">Mode B — Pi Mic:</strong> NIS records directly from the C270
              webcam mic (ALSA hw:1,0), transcribes via Whisper on Pi, then sends the command to Cosmos.
              Click <em>Record Xs from Pi</em> in the Voice Control card below.
            </div>
          </div>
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
              <p>• <strong>Mode A (Browser):</strong> Requires HTTPS or localhost — Chrome/Edge</p>
              <p>• <strong>Mode B (Pi Mic):</strong> Records from C270 webcam mic via NIS. Works on any browser over HTTP. No permission dialog.</p>
              <p>• <strong>Wake Word:</strong> Say &quot;Hey Neuro&quot; then your command (Mode A)</p>
              <p>• <strong>TTS:</strong> Enable for audio responses from the browser speaker</p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  )
}
