"use client"

import { VoiceControl } from "@/components/voice/VoiceControl"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Mic, Volume2, Zap, MessageSquare } from "lucide-react"

export default function VoicePage() {
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Voice Control</h2>
        <p className="text-muted-foreground">Control NeuroLinux with your voice</p>
      </div>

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
                  <Badge variant="outline">Movement</Badge>
                  <span className="text-muted-foreground">&quot;move forward&quot;, &quot;turn left&quot;, &quot;stop&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Status</Badge>
                  <span className="text-muted-foreground">&quot;status&quot;, &quot;temperature&quot;, &quot;can status&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Camera</Badge>
                  <span className="text-muted-foreground">&quot;take snapshot&quot;, &quot;camera status&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">Safety</Badge>
                  <span className="text-muted-foreground">&quot;emergency stop&quot;, &quot;motor stop&quot;</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline">AI</Badge>
                  <span className="text-muted-foreground">&quot;ask AI [question]&quot;, &quot;help&quot;</span>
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
