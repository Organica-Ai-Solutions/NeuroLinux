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
  Loader2, MessageSquare, Settings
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

  const processCommand = async (command: string) => {
    if (!command.trim()) return

    setStatus("processing")
    
    // Add user message
    const userMsg: VoiceMessage = {
      id: Date.now().toString(),
      type: "user",
      text: command,
      timestamp: new Date()
    }
    setMessages(prev => [...prev, userMsg])

    try {
      const res = await fetch(`${API_BASE_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: command }),
        signal: AbortSignal.timeout(15000),
      })
      const data = await res.json()
      const response = data.response || data.message || data.content || "Command executed"

      // Add assistant message
      const assistantMsg: VoiceMessage = {
        id: (Date.now() + 1).toString(),
        type: "assistant",
        text: response,
        timestamp: new Date()
      }
      setMessages(prev => [...prev, assistantMsg])

      // Speak response if TTS enabled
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
