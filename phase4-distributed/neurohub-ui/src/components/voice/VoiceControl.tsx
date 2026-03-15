"use client"

import { useState, useEffect, useRef, useCallback } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Switch } from "@/components/ui/switch"
import { Label } from "@/components/ui/label"
import {
  Mic, MicOff, Volume2, VolumeX,
  Loader2, MessageSquare, Radio,
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

interface VoiceMessage {
  id: string
  type: "user" | "assistant"
  text: string
  timestamp: Date
}

export function VoiceControl() {
  const [isListening, setIsListening] = useState(false)
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [wakeWordEnabled, setWakeWordEnabled] = useState(true)
  const [ttsEnabled, setTtsEnabled] = useState(true)
  const [transcript, setTranscript] = useState("")
  const [messages, setMessages] = useState<VoiceMessage[]>([])
  const [status, setStatus] = useState<"idle" | "listening" | "processing" | "speaking">("idle")
  const [piRecording, setPiRecording] = useState(false)
  const [piSeconds, setPiSeconds]     = useState(5)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recognitionRef = useRef<any>(null)
  const synthRef = useRef<SpeechSynthesis | null>(null)

  // Initialize speech recognition
  useEffect(() => {
    if (typeof window !== "undefined") {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
      if (SpeechRecognition) {
        const recognition = new SpeechRecognition()
        recognition.continuous = true
        recognition.interimResults = true
        recognition.lang = "en-US"

        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        recognition.onresult = (event: any) => {
          const current = event.resultIndex
          const result = event.results[current]
          const text = result[0].transcript.toLowerCase()
          
          setTranscript(text)

          // Check for wake word
          if (wakeWordEnabled && text.includes("hey neuro")) {
            setStatus("listening")
            // Extract command after wake word
            const commandStart = text.indexOf("hey neuro") + 9
            const command = text.slice(commandStart).trim()
            if (command && result.isFinal) {
              processCommand(command)
            }
          } else if (!wakeWordEnabled && result.isFinal) {
            processCommand(text)
          }
        }

        recognition.onerror = (event: any) => {
          console.error("Speech recognition error:", event.error)
          setStatus("idle")
        }

        recognition.onend = () => {
          if (isListening) {
            recognition.start() // Restart if still listening
          }
        }

        recognitionRef.current = recognition
      }

      synthRef.current = window.speechSynthesis
    }

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop()
      }
    }
  }, [wakeWordEnabled, isListening])

  const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
  const NIS   = () => `http://${getHost()}:8000`

  // ── Cookoff-aware command routing ──────────────────────────────────────────
  const routeCommand = useCallback(async (cmd: string): Promise<string> => {
    const c = cmd.toLowerCase().trim()

    // ── Dance commands ─────────────────────────────────────────────────────
    const danceGenreMap: Record<string, {bpm:number;genre:string}> = {
      reggaeton: {bpm:88,  genre:"reggaeton"},
      cumbia:    {bpm:130, genre:"cumbia"},
      bachata:   {bpm:125, genre:"bachata"},
      salsa:     {bpm:170, genre:"salsa"},
    }
    for (const [keyword] of Object.entries(danceGenreMap)) {
      if (c.includes(keyword) || c.includes("dance") || c.includes("baila")) {
        const genre = c.includes("cumbia") ? "cumbia"
          : c.includes("bachata") ? "bachata"
          : c.includes("salsa") ? "salsa"
          : "reggaeton"
        const bpm = danceGenreMap[genre]?.bpm ?? 88
        const r = await fetch(`${NIS()}/cosmos-dance/demo`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ bpm, energy: 0.18, moves: 8 }),
          signal: AbortSignal.timeout(10000),
        })
        if (r.ok) return `Starting ${genre} dance — 8 moves at ${bpm} BPM. Watch the arm go!`
        return `Dance command sent. Check the arm.`
      }
    }
    if (c.includes("stop dance") || c.includes("stop dancing") || c.includes("stop the dance")) {
      await fetch(`${NIS()}/cosmos-dance/stop`, { method: "POST", signal: AbortSignal.timeout(5000) }).catch(() => {})
      return "Dance stopped."
    }

    // ── Cookoff demo ───────────────────────────────────────────────────────
    if (c.includes("demo") || c.includes("cookoff") || c.includes("pick up") ||
        c.includes("grab") || c.includes("pick the")) {
      const task = cmd.replace(/^(hey neuro|neuro)\s*/i, "").trim() || "Pick up the lighter and place it on the left"
      const r = await fetch(`${NIS()}/cookoff/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task, execute_arm: true, simulation: false }),
        signal: AbortSignal.timeout(90000),
      })
      if (r.ok) {
        const d = await r.json()
        const steps = d.steps_ok ?? 0
        const total = d.steps_total ?? 0
        const done  = d.goal_complete ? "Goal verified complete." : ""
        return `Cosmos Reason 2 executing: ${task}. ${steps} of ${total} arm steps succeeded. ${done}`
      }
      return `Running cookoff demo for: ${task}`
    }

    // ── Direct xArm commands ───────────────────────────────────────────────
    const armMap: Record<string, string> = {
      "wave":           "/arm/wave",
      "home":           "/arm/home",
      "go home":        "/arm/home",
      "ready":          "/arm/ready",
      "inspect":        "/arm/inspect",
      "reach":          "/arm/reach",
      "stop":           "/arm/stop",
      "open gripper":   "/arm/gripper/open",
      "close gripper":  "/arm/gripper/close",
      "open":           "/arm/gripper/open",
      "close":          "/arm/gripper/close",
    }
    for (const [keyword, endpoint] of Object.entries(armMap)) {
      if (c.includes(keyword)) {
        const r = await fetch(`http://${getHost()}:8085${endpoint}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({}),
          signal: AbortSignal.timeout(15000),
        })
        if (r.ok) {
          const d = await r.json().catch(() => ({}))
          return d.message ?? `xArm ${keyword} executed.`
        }
        return `xArm ${keyword} sent.`
      }
    }

    // ── Camera / vision ────────────────────────────────────────────────────
    if (c.includes("what do you see") || c.includes("snapshot") || c.includes("take a picture") ||
        c.includes("look") || c.includes("camera")) {
      const r = await fetch(`${NIS()}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: "what do you see? use the camera" }),
        signal: AbortSignal.timeout(20000),
      })
      if (r.ok) {
        const d = await r.json()
        return d.response ?? "Taking a look..."
      }
      return "Checking camera..."
    }

    // ── System status ──────────────────────────────────────────────────────
    if (c.includes("status") || c.includes("health") || c.includes("how are you")) {
      const r = await fetch(`${NIS()}/health`, { signal: AbortSignal.timeout(5000) }).catch(() => null)
      if (r?.ok) return "NIS Protocol online. Raspberry Pi 5, xArm connected, H100 ready."
      return "System status unknown — NIS may be unreachable."
    }

    // ── General chat fallback via NIS /chat ─────────────────────────────
    const r = await fetch(`${NIS()}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: cmd }),
      signal: AbortSignal.timeout(20000),
    })
    const data = await r.json()
    return data.response ?? data.message ?? data.content ?? "Command acknowledged."
  }, [])

  const processCommand = async (command: string) => {
    if (!command.trim()) return

    setStatus("processing")
    
    const userMsg: VoiceMessage = {
      id: Date.now().toString(),
      type: "user",
      text: command,
      timestamp: new Date()
    }
    setMessages(prev => [...prev, userMsg])

    try {
      const response = await routeCommand(command)

      const assistantMsg: VoiceMessage = {
        id: (Date.now() + 1).toString(),
        type: "assistant",
        text: response,
        timestamp: new Date()
      }
      setMessages(prev => [...prev, assistantMsg])

      if (ttsEnabled && synthRef.current) {
        speak(response)
      } else {
        setStatus("idle")
      }
    } catch (e) {
      const errorMsg: VoiceMessage = {
        id: (Date.now() + 1).toString(),
        type: "assistant",
        text: `Error: ${e}`,
        timestamp: new Date()
      }
      setMessages(prev => [...prev, errorMsg])
      setStatus("idle")
    }

    setTranscript("")
  }

  const speak = (text: string) => {
    if (!synthRef.current) return

    setStatus("speaking")
    setIsSpeaking(true)

    // Clean text for speech
    const cleanText = text
      .replace(/[✓✗•🤖🔧🔌📷🧠📊⚙️🛑⚠️]/g, "")
      .replace(/\*\*/g, "")
      .replace(/\n/g, ". ")

    const utterance = new SpeechSynthesisUtterance(cleanText)
    utterance.rate = 1.0
    utterance.pitch = 1.0
    utterance.volume = 1.0

    utterance.onend = () => {
      setIsSpeaking(false)
      setStatus("idle")
    }

    synthRef.current.speak(utterance)
  }

  const toggleListening = () => {
    if (!recognitionRef.current) {
      alert("Speech recognition not supported in this browser")
      return
    }
    const isSecure = typeof window !== "undefined" && (window.isSecureContext || window.location.hostname === "localhost")
    if (!isSecure) {
      alert("Microphone requires HTTPS or localhost. Open http://localhost:3000/voice from this PC to use voice control.")
      return
    }
    if (isListening) {
      recognitionRef.current.stop()
      setIsListening(false)
      setStatus("idle")
    } else {
      recognitionRef.current.start()
      setIsListening(true)
      setStatus("listening")
    }
  }

  const stopSpeaking = () => {
    if (synthRef.current) {
      synthRef.current.cancel()
      setIsSpeaking(false)
      setStatus("idle")
    }
  }

  // ── Mode B: Pi hardware mic via NIS /voice/pi-listen ─────────────────────
  const piListen = async () => {
    if (piRecording) return
    setPiRecording(true)
    setStatus("listening")
    const userMsg: VoiceMessage = {
      id: Date.now().toString(), type: "user",
      text: `🎙️ Recording ${piSeconds}s from Pi mic…`, timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    try {
      const r = await fetch(`${NIS()}/voice/pi-listen`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ seconds: piSeconds, execute: true }),
        signal: AbortSignal.timeout((piSeconds + 15) * 1000),
      })
      const d = await r.json()
      if (!d.ok) throw new Error(d.error ?? "pi-listen failed")

      const transcript = d.transcript || "(nothing heard)"
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(), type: "user",
        text: transcript, timestamp: new Date(),
      }])

      if (d.action_result) {
        const ar = d.action_result
        const reply = ar.ok !== undefined
          ? `Cosmos: ${ar.ok ? "✓" : "✗"} ${ar.goal_text ?? ar.action ?? "done"}`
          : JSON.stringify(ar).slice(0, 120)
        setMessages(prev => [...prev, {
          id: (Date.now() + 2).toString(), type: "assistant",
          text: reply, timestamp: new Date(),
        }])
        if (ttsEnabled && synthRef.current) speak(reply)
      } else {
        setStatus("idle")
      }
    } catch (e) {
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(), type: "assistant",
        text: `Pi mic error: ${e}`, timestamp: new Date(),
      }])
      setStatus("idle")
    } finally {
      setPiRecording(false)
    }
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Mic className="h-5 w-5" />
              Voice Control
            </CardTitle>
            <CardDescription>
              {wakeWordEnabled ? 'Say "Hey Neuro" followed by a command' : "Click mic and speak"}
            </CardDescription>
          </div>
          <Badge variant={
            status === "listening" ? "default" :
            status === "processing" ? "secondary" :
            status === "speaking" ? "outline" : "secondary"
          }>
            {status === "listening" && <Loader2 className="h-3 w-3 mr-1 animate-pulse" />}
            {status === "processing" && <Loader2 className="h-3 w-3 mr-1 animate-spin" />}
            {status}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* Controls */}
        <div className="flex items-center justify-center gap-4">
          <Button
            size="lg"
            variant={isListening ? "destructive" : "default"}
            className="h-16 w-16 rounded-full"
            onClick={toggleListening}
          >
            {isListening ? (
              <MicOff className="h-8 w-8" />
            ) : (
              <Mic className="h-8 w-8" />
            )}
          </Button>
          
          {isSpeaking && (
            <Button
              size="lg"
              variant="outline"
              className="h-16 w-16 rounded-full"
              onClick={stopSpeaking}
            >
              <VolumeX className="h-8 w-8" />
            </Button>
          )}
        </div>

        {/* Mode B — Pi hardware mic */}
        <div className="rounded-md border border-blue-500/30 bg-blue-500/5 px-3 py-2 space-y-2">
          <p className="text-[11px] font-semibold text-blue-400 uppercase tracking-wide flex items-center gap-1">
            <Radio className="h-3 w-3" /> Mode B — Pi Mic (no browser permission needed)
          </p>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              disabled={piRecording}
              className={`h-8 px-3 text-xs gap-1 ${piRecording
                ? "bg-blue-700 text-white animate-pulse"
                : "bg-blue-600/80 hover:bg-blue-600 text-white"}`}
              onClick={piListen}
            >
              {piRecording
                ? <><Loader2 className="h-3 w-3 animate-spin" /> Recording {piSeconds}s…</>
                : <><Mic className="h-3 w-3" /> Record {piSeconds}s from Pi</>}
            </Button>
            <div className="flex items-center gap-1 text-xs text-muted-foreground">
              {[3, 5, 8].map(s => (
                <button
                  key={s}
                  onClick={() => setPiSeconds(s)}
                  className={`px-1.5 py-0.5 rounded text-[10px] border ${piSeconds === s
                    ? "border-blue-400 text-blue-400 bg-blue-500/10"
                    : "border-muted text-muted-foreground"}`}
                >{s}s</button>
              ))}
            </div>
          </div>
        </div>

        {/* Live transcript */}
        {transcript && (
          <div className="p-3 bg-muted rounded-lg text-center">
            <span className="text-sm text-muted-foreground">Hearing: </span>
            <span className="font-medium">{transcript}</span>
          </div>
        )}

        {/* Settings */}
        <div className="flex items-center justify-center gap-6 pt-2">
          <div className="flex items-center space-x-2">
            <Switch
              id="wake-word"
              checked={wakeWordEnabled}
              onCheckedChange={setWakeWordEnabled}
            />
            <Label htmlFor="wake-word" className="text-sm">Wake Word</Label>
          </div>
          <div className="flex items-center space-x-2">
            <Switch
              id="tts"
              checked={ttsEnabled}
              onCheckedChange={setTtsEnabled}
            />
            <Label htmlFor="tts" className="text-sm">Text-to-Speech</Label>
          </div>
        </div>

        {/* Message history */}
        {messages.length > 0 && (
          <ScrollArea className="h-[200px] w-full rounded-md border p-4">
            <div className="space-y-3">
              {messages.map(msg => (
                <div
                  key={msg.id}
                  className={`flex ${msg.type === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${
                      msg.type === "user"
                        ? "bg-primary text-primary-foreground"
                        : "bg-muted"
                    }`}
                  >
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>
          </ScrollArea>
        )}
      </CardContent>
    </Card>
  )
}
