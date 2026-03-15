"use client"

/**
 * MusicReactiveDance — Real-time AI music-reactive arm choreography
 *
 * Flow:
 *   Browser mic → Web Audio API → BPM/energy analysis → POST /cosmos-dance/music-react
 *   → Cosmos Reason2 picks the move → xArm executes
 *
 * No preprogrammed sequences. Cosmos R2 decides every single move.
 */

import { useEffect, useRef, useState, useCallback } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Loader2, Zap, Square, Music, BrainCircuit } from "lucide-react"

interface DanceReactResult {
  move:    string
  source:  "cosmos_r2" | "fallback" | "silence" | string
  arm_ok:  boolean
  beat: {
    bpm:         number
    energy:      number
    genre:       string
    vibe:        string
    onset_count: number
  }
}

interface MoveEntry {
  move:   string
  source: string
  bpm:    number
  genre:  string
  t:      number
}

interface Props {
  nisUrl: string
}

const SOURCE_COLOR: Record<string, string> = {
  cosmos_r2: "text-green-400",
  fallback:  "text-yellow-400",
  silence:   "text-muted-foreground",
}

export default function MusicReactiveDance({ nisUrl }: Props) {
  const [listening,    setListening]    = useState(false)
  const [micError,     setMicError]     = useState<string | null>(null)
  const [micBlockedOnHttp, setMicBlockedOnHttp] = useState(false)
  const [lastResult,   setLastResult]   = useState<DanceReactResult | null>(null)
  const [history,      setHistory]      = useState<MoveEntry[]>([])
  const [aiPicks,      setAiPicks]      = useState(0)
  const [totalMoves,   setTotalMoves]   = useState(0)
  const [demoRunning,  setDemoRunning]  = useState(false)
  const [demoStatus,   setDemoStatus]   = useState<{moves_completed:number; last_beat?:{bpm:number;vibe:string}; last_move?:{move:string;source:string}} | null>(null)

  useEffect(() => {
    setMicBlockedOnHttp(!window.isSecureContext && window.location.hostname !== "localhost")
  }, [])

  const audioCtxRef    = useRef<AudioContext | null>(null)
  const streamRef      = useRef<MediaStream | null>(null)
  const analyserRef    = useRef<AnalyserNode | null>(null)
  const loopRef        = useRef<ReturnType<typeof setTimeout> | null>(null)
  const bpmHistoryRef  = useRef<number[]>([])
  const lastOnsetRef   = useRef<number>(0)
  const onsetTimesRef  = useRef<number[]>([])
  const sendingRef     = useRef(false)

  // ── Web Audio BPM + energy analysis ────────────────────────────────────────
  const analyzeBeat = useCallback((analyser: AnalyserNode): { bpm: number; energy: number } => {
    const buf = new Float32Array(analyser.fftSize)
    analyser.getFloatTimeDomainData(buf)

    // RMS energy
    const energy = Math.sqrt(buf.reduce((s, x) => s + x * x, 0) / buf.length)

    // Simple onset detection: large positive energy jump
    const now = Date.now()
    if (energy > 0.04 && now - lastOnsetRef.current > 150) {
      onsetTimesRef.current.push(now)
      lastOnsetRef.current = now
      // Keep only last 16 onsets
      if (onsetTimesRef.current.length > 16) onsetTimesRef.current.shift()
    }

    // BPM from inter-onset intervals
    let bpm = 100
    const times = onsetTimesRef.current
    if (times.length >= 4) {
      const intervals: number[] = []
      for (let i = 1; i < times.length; i++) intervals.push(times[i] - times[i - 1])
      const sorted = [...intervals].sort((a, b) => a - b)
      const medMs  = sorted[Math.floor(sorted.length / 2)]
      const raw    = medMs > 10 ? 60000 / medMs : 100
      // Tempo octave correction
      let corrected = raw
      const hist = bpmHistoryRef.current
      if (hist.length > 2) {
        const medHist = [...hist].sort((a, b) => a - b)[Math.floor(hist.length / 2)]
        if (corrected > medHist * 1.7) corrected /= 2
        if (corrected < medHist * 0.6) corrected *= 2
      }
      bpm = Math.max(60, Math.min(220, corrected))
      bpmHistoryRef.current.push(bpm)
      if (bpmHistoryRef.current.length > 12) bpmHistoryRef.current.shift()
    }

    return { bpm: Math.round(bpm * 10) / 10, energy: Math.round(energy * 10000) / 10000 }
  }, [])

  // ── Send beat to NIS → Cosmos R2 → arm ─────────────────────────────────────
  const sendBeat = useCallback(async (bpm: number, energy: number) => {
    if (sendingRef.current) return  // don't pile up requests
    sendingRef.current = true
    try {
      const r = await fetch(`${nisUrl}/cosmos-dance/music-react`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bpm, energy, execute: true }),
        signal: AbortSignal.timeout(3000),
      })
      if (r.ok) {
        const d: DanceReactResult = await r.json()
        setLastResult(d)
        if (d.move && d.move !== "home") {
          const entry: MoveEntry = {
            move:   d.move,
            source: d.source,
            bpm:    d.beat?.bpm ?? bpm,
            genre:  d.beat?.genre ?? "?",
            t:      Date.now(),
          }
          setHistory(h => [entry, ...h].slice(0, 20))
          setTotalMoves(n => n + 1)
          if (d.source === "cosmos_r2") setAiPicks(n => n + 1)
        }
      }
    } catch {
      // silent — stay on beat
    } finally {
      sendingRef.current = false
    }
  }, [nisUrl])

  // ── Main audio loop ─────────────────────────────────────────────────────────
  const startLoop = useCallback((analyser: AnalyserNode) => {
    const INTERVAL_MS = 380  // ~2.6 beats/sec analysis rate

    const tick = async () => {
      if (!analyserRef.current) return
      const { bpm, energy } = analyzeBeat(analyser)
      await sendBeat(bpm, energy)
      loopRef.current = setTimeout(tick, INTERVAL_MS)
    }
    loopRef.current = setTimeout(tick, INTERVAL_MS)
  }, [analyzeBeat, sendBeat])

  // ── Start browser mic listening ─────────────────────────────────────────────
  const startListening = useCallback(async () => {
    setMicError(null)
    // Browser blocks mic on HTTP (non-localhost). Only HTTPS or localhost allowed.
    const isSecure = typeof window !== "undefined" && (window.isSecureContext || window.location.hostname === "localhost")
    if (!isSecure) {
      setMicError("Microphone requires HTTPS or localhost. Use http://localhost:3000 or enable Pi Mic mode below.")
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false })
      streamRef.current = stream

      const ctx      = new AudioContext({ sampleRate: 22050 })
      const source   = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize        = 2048
      analyser.smoothingTimeConstant = 0.6
      source.connect(analyser)

      audioCtxRef.current  = ctx
      analyserRef.current  = analyser

      bpmHistoryRef.current  = []
      onsetTimesRef.current  = []
      lastOnsetRef.current   = 0
      setAiPicks(0)
      setTotalMoves(0)
      setHistory([])
      setListening(true)

      startLoop(analyser)
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : String(e)
      const blocked = /not allowed|permission denied|NotAllowedError/i.test(msg)
      setMicError(blocked
        ? "Mic blocked: Allow microphone in browser (padlock → Site settings → Microphone)"
        : `Mic error: ${msg}`)
    }
  }, [startLoop])

  // ── Stop listening ──────────────────────────────────────────────────────────
  const stopListening = useCallback(() => {
    if (loopRef.current)    clearTimeout(loopRef.current)
    if (streamRef.current)  streamRef.current.getTracks().forEach(t => t.stop())
    if (audioCtxRef.current) audioCtxRef.current.close().catch(() => {})
    analyserRef.current  = null
    audioCtxRef.current  = null
    streamRef.current    = null
    setListening(false)
  }, [])

  useEffect(() => () => { stopListening() }, [stopListening])

  // ── Pi mic demo mode (server-side Cosmos-driven demo, no browser mic) ────────
  const startPiMicDemo = useCallback(async (genre: "reggaeton"|"cumbia"|"bachata"|"salsa") => {
    const bpmMap    = { reggaeton: 88, cumbia: 130, bachata: 125, salsa: 170 }
    const energyMap = { reggaeton: 0.18, cumbia: 0.14, bachata: 0.12, salsa: 0.22 }
    setDemoRunning(true)
    setDemoStatus(null)
    try {
      await fetch(`${nisUrl}/cosmos-dance/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bpm: bpmMap[genre], energy: energyMap[genre], moves: 32 }),
      })
      const poll = setInterval(async () => {
        try {
          const r = await fetch(`${nisUrl}/cosmos-dance/status`)
          if (r.ok) {
            const d = await r.json()
            setDemoStatus(d)
            if (!d.running) { setDemoRunning(false); clearInterval(poll) }
          }
        } catch { clearInterval(poll); setDemoRunning(false) }
      }, 600)
    } catch { setDemoRunning(false) }
  }, [nisUrl])

  const startFixedDemo = useCallback(async (genre: "reggaeton"|"cumbia"|"bachata"|"salsa") => {
    const bpmMap = { reggaeton: 88, cumbia: 130, bachata: 125, salsa: 170 }
    const energyMap = { reggaeton: 0.18, cumbia: 0.14, bachata: 0.12, salsa: 0.22 }
    setDemoRunning(true)
    setDemoStatus(null)
    try {
      await fetch(`${nisUrl}/cosmos-dance/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bpm: bpmMap[genre], energy: energyMap[genre], moves: 16 }),
      })
      const poll = setInterval(async () => {
        try {
          const r = await fetch(`${nisUrl}/cosmos-dance/status`)
          if (r.ok) {
            const d = await r.json()
            setDemoStatus(d)
            if (!d.running) { setDemoRunning(false); clearInterval(poll) }
          }
        } catch { clearInterval(poll); setDemoRunning(false) }
      }, 600)
    } catch { setDemoRunning(false) }
  }, [nisUrl])

  const stopAll = useCallback(async () => {
    stopListening()
    await fetch(`${nisUrl}/cosmos-dance/stop`, { method: "POST" }).catch(() => {})
    setDemoRunning(false)
  }, [nisUrl, stopListening])

  const aiPct = totalMoves > 0 ? Math.round((aiPicks / totalMoves) * 100) : 0

  return (
    <Card>
      <CardHeader className="pb-2 pt-3 px-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <CardTitle className="text-sm flex items-center gap-2">
            <Music className="h-4 w-4 text-pink-400" />
            Dancing Arm — AI Music Reactive
            {(listening || demoRunning) && (
              <Badge variant="outline" className="text-xs font-mono text-pink-400 border-pink-500/30 animate-pulse">
                ● LIVE
              </Badge>
            )}
          </CardTitle>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className="text-[10px] font-mono text-green-400 border-green-500/30">
              <BrainCircuit className="h-2.5 w-2.5 mr-1" />Cosmos R2 choreographer
            </Badge>
            {totalMoves > 0 && (
              <Badge variant="secondary" className="text-[10px]">
                {aiPicks}/{totalMoves} AI picks ({aiPct}%)
              </Badge>
            )}
          </div>
        </div>
        <CardDescription className="text-xs">
          Real music in → BPM + energy detected → Cosmos Reason2 picks every move → xArm reacts. No preprogrammed sequences.
        </CardDescription>
      </CardHeader>

      <CardContent className="px-4 pb-4 space-y-3">

        {/* ── HTTP mic block notice (client-only to avoid hydration mismatch) ───── */}
        {micBlockedOnHttp && (
          <div className="rounded-md border border-amber-500/50 bg-amber-500/10 p-2 text-amber-200/90 text-[10px]">
            <strong>Microphone blocked on HTTP.</strong> Use <code className="bg-black/20 px-1 rounded">http://localhost:3000</code> from this PC, or use <strong>Mode B (Pi Mic)</strong> below — no browser mic needed.
          </div>
        )}

        {/* ── Mode A: Browser mic → AI → arm ──────────────────────────── */}
        <div className="rounded-md border border-pink-500/30 bg-pink-500/5 p-3 space-y-2">
          <p className="text-xs font-semibold text-pink-400 uppercase tracking-wide flex items-center gap-1">
            <Music className="h-3 w-3" /> Mode A — Browser Mic → Cosmos R2 → xArm
          </p>
          <p className="text-[10px] text-muted-foreground">
            Play music near your device. Browser captures it, analyzes BPM/energy in real-time, sends to Cosmos Reason2 which picks each servo move. Requires HTTPS or localhost.
          </p>
          {micError && <p className="text-[10px] text-red-400">{micError}</p>}
          {!listening ? (
            <Button
              className="w-full gap-2 bg-pink-600/80 hover:bg-pink-600 text-white"
              onClick={startListening}
              disabled={demoRunning}
            >
              <Music className="h-4 w-4" /> Start Listening — Arm Reacts to Music
            </Button>
          ) : (
            <Button
              className="w-full gap-2 bg-red-600/80 hover:bg-red-600 text-white"
              onClick={stopListening}
            >
              <Square className="h-4 w-4" /> Stop Listening
            </Button>
          )}
        </div>

        {/* ── Live beat HUD ────────────────────────────────────────────── */}
        {lastResult && listening && (
          <div className="rounded-md bg-muted/30 border px-3 py-2 space-y-1">
            <div className="flex flex-wrap gap-3 text-xs">
              <span className="text-muted-foreground">
                BPM: <span className="text-yellow-400 font-mono font-bold">{lastResult.beat?.bpm ?? "—"}</span>
              </span>
              <span className="text-muted-foreground">
                Energy: <span className="text-orange-400 font-mono">{lastResult.beat?.energy?.toFixed(3) ?? "—"}</span>
              </span>
              <span className="text-muted-foreground">
                Vibe: <span className="text-cyan-400">{lastResult.beat?.vibe ?? "—"}</span>
              </span>
              <span className="text-muted-foreground">
                Move: <span className="text-green-400 font-mono font-bold">{lastResult.move}</span>
              </span>
              <span className={`font-mono text-[10px] ${SOURCE_COLOR[lastResult.source] ?? "text-muted-foreground"}`}>
                [{lastResult.source}]
              </span>
            </div>
          </div>
        )}

        {/* ── Mode B: Pi mic + AI (no browser mic needed) ─────────────── */}
        <div className="rounded-md border border-purple-500/30 bg-purple-500/5 p-3 space-y-2">
          <p className="text-xs font-semibold text-purple-400 uppercase tracking-wide flex items-center gap-1">
            <Zap className="h-3 w-3" /> Mode B — Pi Mic → Cosmos R2 → xArm
          </p>
          <p className="text-[10px] text-muted-foreground">
            Pi's C270 mic captures music, analyses beat, Cosmos Reason2 picks every move.
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(["reggaeton","cumbia","bachata","salsa"] as const).map(g => (
              <Button
                key={g}
                size="sm"
                variant="outline"
                className="text-xs h-7 border-purple-500/30 hover:bg-purple-500/10"
                disabled={demoRunning || listening}
                onClick={() => startPiMicDemo(g)}
              >
                {g === "reggaeton" ? "🎵" : g === "cumbia" ? "🎶" : g === "bachata" ? "🎸" : "🥁"} {g}
              </Button>
            ))}
          </div>
        </div>

        {/* ── Mode C: Fixed BPM demo (AI still picks moves) ───────────── */}
        <div className="rounded-md border border-muted p-3 space-y-2">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-1">
            <BrainCircuit className="h-3 w-3" /> Mode C — Fixed BPM Demo (AI picks moves)
          </p>
          <p className="text-[10px] text-muted-foreground">No mic needed — set BPM, Cosmos R2 still picks every move in real-time.</p>
          <div className="flex flex-wrap gap-1.5">
            {(["reggaeton","cumbia","bachata","salsa"] as const).map(g => (
              <Button
                key={g}
                size="sm"
                variant="outline"
                className="text-xs h-7"
                disabled={demoRunning || listening}
                onClick={() => startFixedDemo(g)}
              >
                {g === "reggaeton" ? "🎵 88bpm" : g === "cumbia" ? "🎶 130bpm" : g === "bachata" ? "🎸 125bpm" : "🥁 170bpm"}
              </Button>
            ))}
          </div>
        </div>

        {/* ── Stop all ────────────────────────────────────────────────── */}
        {(listening || demoRunning) && (
          <Button
            variant="destructive"
            className="w-full gap-2"
            onClick={stopAll}
          >
            <Square className="h-4 w-4" /> Stop Everything
          </Button>
        )}

        {/* ── Pi demo status ───────────────────────────────────────────── */}
        {demoStatus && (
          <div className="rounded-md bg-muted/30 border px-3 py-2 space-y-1">
            <div className="flex flex-wrap gap-3 text-xs">
              <span className="text-muted-foreground">
                Moves: <span className="text-pink-400 font-mono font-bold">{demoStatus.moves_completed}</span>
              </span>
              {demoStatus.last_beat && (
                <>
                  <span className="text-muted-foreground">BPM: <span className="text-yellow-400 font-mono">{demoStatus.last_beat.bpm}</span></span>
                  <span className="text-muted-foreground">Vibe: <span className="text-cyan-400">{demoStatus.last_beat.vibe}</span></span>
                </>
              )}
              {demoStatus.last_move && (
                <span className="text-muted-foreground">
                  Move: <span className="text-green-400 font-mono">{demoStatus.last_move.move}</span>
                  {" "}
                  <span className={`text-[10px] ${SOURCE_COLOR[demoStatus.last_move.source] ?? ""}`}>
                    [{demoStatus.last_move.source}]
                  </span>
                </span>
              )}
            </div>
          </div>
        )}

        {/* ── Move history ─────────────────────────────────────────────── */}
        {history.length > 0 && (
          <div className="space-y-1">
            <p className="text-[10px] text-muted-foreground uppercase tracking-wide">Live move log</p>
            <div className="flex flex-wrap gap-1">
              {history.slice(0, 12).map((e, i) => (
                <span
                  key={i}
                  className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${
                    e.source === "cosmos_r2"
                      ? "border-green-500/40 text-green-400 bg-green-500/5"
                      : "border-yellow-500/30 text-yellow-400 bg-yellow-500/5"
                  }`}
                  title={`${e.genre} · ${e.bpm}bpm · ${e.source}`}
                >
                  {e.move}
                </span>
              ))}
            </div>
          </div>
        )}

        <p className="text-[10px] text-muted-foreground">
          Every move chosen by Cosmos Reason2 in real-time · fallback to genre table when H100 offline ·{" "}
          {listening ? `${totalMoves} moves · ${aiPct}% AI` : "idle"}
        </p>
      </CardContent>
    </Card>
  )
}
