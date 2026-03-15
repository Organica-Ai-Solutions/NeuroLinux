"use client"

import { useState, useEffect, useRef, useCallback } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Progress } from "@/components/ui/progress"
import {
  BrainCircuit, RefreshCw, Play, Cpu, Zap, Eye, Activity,
  CheckCircle2, XCircle, Loader2, ChevronRight, Bot, Rocket,
  StopCircle, Info, Music, Wifi, WifiOff,
} from "lucide-react"
import YoloFeed, { type YoloResult } from "@/components/vision/YoloFeed"
import MusicReactiveDance from "@/components/dance/MusicReactiveDance"

// ── URL helpers ────────────────────────────────────────────────────────────────
const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
const NIS     = () => `http://${getHost()}:8000`   // YOLO, cookoff, events, autonomous, cosmos-dance
const AGENT   = () => `http://${getHost()}:8085`   // camera, arm hardware
const NIS_WS  = () => `ws://${getHost()}:8000`     // WebSocket on NIS

// ── Types ─────────────────────────────────────────────────────────────────────
interface H100Service {
  healthy: boolean
  error?: string
  detail?: { status?: string; model?: string; lora?: string; ready?: boolean; gpu?: { name: string; total_gb: number; free_gb: number } }
}

interface CookoffStatus {
  status: string
  h100_services: {
    reason2:       H100Service
    predict25:     H100Service
    transfer25:    H100Service
    vla_xarm?:     H100Service
    speech2action?: H100Service
  }
  timestamp: number
}

// WebSocket /ws/task message types
interface WsMsg {
  id:      number
  ts:      string
  type:    string             // connected | task_start | scene | cosmos | arm_step | pick_start | pick_done | done | error | aborted | ping
  color:   string
  icon:    string
  text:    string
  raw:     Record<string, unknown>
}

// WebSocket /ws/telemetry
interface TelemData {
  arm:   { positions: Record<string, number>; connected: boolean; mode?: string; temperature?: number }
  scene: { n: number; detections: { label: string; cx: number; cy: number; conf: number }[]; scene_context: string }
  ts:    number
}

type StageState = "idle" | "active" | "done" | "error"

const STAGE_META = [
  { id: "perception", label: "PERCEPTION", icon: Eye,          desc: "Camera → Scene" },
  { id: "reasoning",  label: "REASON",     icon: BrainCircuit, desc: "Cosmos Reason 2" },
  { id: "physics",    label: "PHYSICS",    icon: Zap,          desc: "NIS PINN" },
  { id: "execution",  label: "EXECUTE",    icon: Bot,          desc: "xArm 1S" },
]

// NIS system context (mirrors NIS_SYSTEM_PROMPT from cookoff.py)
const NIS_CONTEXT = {
  model:    "Cosmos Reason2 · NIS Protocol v4.0.1",
  hardware: "xArm 1S · 6 servos · USB HID · Raspberry Pi 5",
  camera:   "C270 HD 1280×720 top-down",
  gripper:  "S1: 100=open  700=grip",
  lateral:  "S2: 380=left  500=center  620=right",
  reach:    "S6: 500=normal  875=bowl",
  role:     "Analyze scene → decide picks → verify completion",
}

// Cosmos-driven quick prompts — no hardcoded commands, natural language only
const QUICK_PROMPTS = [
  "Pick up everything on the table",
  "What do you see in the workspace?",
  "Perform a dance",
  "Go home",
  "Count the objects on the table",
  "Inspect the workspace and describe it",
  "Open the gripper",
  "Push any object you see to the left",
]

// ── Stage indicator ────────────────────────────────────────────────────────────
function StageNode({ stage, state, isLast }: { stage: typeof STAGE_META[0]; state: StageState; isLast: boolean }) {
  const Icon = stage.icon
  const ring =
    state === "done"   ? "border-green-500 bg-green-500/10" :
    state === "active" ? "border-yellow-400 bg-yellow-400/10 animate-pulse" :
    state === "error"  ? "border-red-500 bg-red-500/10" :
    "border-muted bg-muted/20"
  const textColor =
    state === "done"   ? "text-green-400" :
    state === "active" ? "text-yellow-300" :
    state === "error"  ? "text-red-400" : "text-muted-foreground"

  return (
    <div className="flex items-center gap-1">
      <div className="flex flex-col items-center gap-1">
        <div className={`rounded-lg border-2 p-2 ${ring} transition-all duration-500`}>
          {state === "active" ? <Loader2 className={`h-5 w-5 ${textColor} animate-spin`} />
          : state === "done"  ? <CheckCircle2 className="h-5 w-5 text-green-400" />
          : state === "error" ? <XCircle className="h-5 w-5 text-red-400" />
          :                     <Icon className={`h-5 w-5 ${textColor}`} />}
        </div>
        <span className={`text-[10px] font-bold tracking-wide ${textColor}`}>{stage.label}</span>
        <span className="text-[9px] text-muted-foreground">{stage.desc}</span>
      </div>
      {!isLast && <ChevronRight className={`h-4 w-4 mx-1 mb-4 ${state === "done" ? "text-green-500" : "text-muted-foreground/40"}`} />}
    </div>
  )
}

// ── WS message renderer ────────────────────────────────────────────────────────
function wsMsgStyle(type: string): { color: string; icon: string } {
  switch (type) {
    case "connected":  return { color: "#4af", icon: "⚡" }
    case "task_start": return { color: "#4af", icon: "▶" }
    case "scene":      return { color: "#4cf", icon: "👁" }
    case "cosmos":     return { color: "#c4f", icon: "🧠" }
    case "bin":        return { color: "#a8f", icon: "🥣" }
    case "arm_step":   return { color: "#ff8", icon: "🤖" }
    case "pick_start": return { color: "#fa8", icon: "🎯" }
    case "pick_done":  return { color: "#4f8", icon: "✅" }
    case "done":       return { color: "#4f8", icon: "🏆" }
    case "error":      return { color: "#f44", icon: "⚠" }
    case "aborted":    return { color: "#fa4", icon: "⬛" }
    default:           return { color: "#888", icon: "●" }
  }
}

function wsFormatMsg(msg: Record<string, unknown>): string {
  const t = msg.type as string
  switch (t) {
    case "connected":  return String(msg.message ?? "NIS WebSocket ready")
    case "task_start": return `Task: "${msg.task}" | execute=${msg.execute}`
    case "scene": {
      const n = msg.n as number
      if (n === -1 || msg.status === "scanning") return "YOLO: scanning scene…"
      const dets = (msg.detections as {label:string;conf:number}[]) ?? []
      const count = n ?? dets.length
      if (count === 0) return `YOLO: no detections — ${String(msg.scene_context ?? "").slice(0, 60)}`
      return `YOLO: ${count} obj — ${dets.slice(0, 5).map(d => `${d.label}(${(d.conf*100).toFixed(0)}%)`).join(" ")}`
    }
    case "cosmos": {
      if (msg.status === "thinking") return "Cosmos Reason2 analyzing scene…"
      if (msg.status === "fallback") return `Cosmos fallback — ${String(msg.message ?? "using YOLO detections")}`
      const action  = msg.action  ? `action=${msg.action}` : ""
      const targets = msg.n_targets != null ? ` · ${msg.n_targets} targets` : ""
      const summary = msg.summary ? ` — ${String(msg.summary).slice(0, 80)}` : ""
      return `${action}${targets}${summary}`.trim() || "Cosmos ready"
    }
    case "bin": {
      const found = msg.found ? `bowl found @ cx=${msg.cx} (${msg.label})` : `bowl NOT found — using fixed pose`
      return `BIN: ${found}`
    }
    case "arm_step": {
      const err = msg.error ? ` — ${String(msg.error).slice(0, 60)}` : ""
      return `${msg.step}: ${msg.ok ? "✓" : "✗"}${err}`
    }
    case "pick_start": return `PICK #${msg.n}/${msg.of}: ${msg.target} @ cx=${msg.cx}`
    case "pick_done":  return `PICKED ${msg.target}: ${msg.ok ? `✓ (${msg.picks_ok}/${msg.of} done)` : "✗ failed"}`
    case "done": {
      if (msg.picks_total != null) return `DONE: ${msg.picks_ok ?? 0}/${msg.picks_total} picks · clear=${msg.table_clear}`
      const act = msg.action ? ` [${msg.action}]` : ""
      const resp = msg.response ? ` — ${String(msg.response).slice(0, 120)}` : ""
      const okStr = msg.ok != null ? ` · ok=${msg.ok}` : ""
      return `DONE${act}${resp}${okStr}`
    }
    case "error":      return `ERROR: ${msg.message}`
    case "aborted":    return "Aborted by user"
    default:           return JSON.stringify(msg).slice(0, 120)
  }
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function CosmosPage() {
  // H100 status
  const [status, setStatus] = useState<CookoffStatus | null>(null)

  // Pipeline stages
  const [stages, setStages] = useState<Record<string, StageState>>({
    perception: "idle", reasoning: "idle", physics: "idle", execution: "idle",
  })
  const [elapsedMs, setElapsedMs] = useState<number | null>(null)
  const timerRef  = useRef<ReturnType<typeof setInterval> | null>(null)
  const startRef  = useRef<number>(0)

  // WebSocket task
  const wsRef        = useRef<WebSocket | null>(null)
  const [wsConnected, setWsConnected]   = useState(false)
  const [wsRunning,   setWsRunning]     = useState(false)
  const [wsMessages,  setWsMessages]    = useState<WsMsg[]>([])
  const [wsTask,      setWsTask]        = useState("")
  const [wsExecute,   setWsExecute]     = useState(true)
  const wsMsgId    = useRef(0)
  const wsFeedRef  = useRef<HTMLDivElement>(null)

  // WebSocket telemetry
  const wsTelemRef   = useRef<WebSocket | null>(null)
  const [telem,       setTelem]         = useState<TelemData | null>(null)
  const [telemOn,     setTelemOn]       = useState(false)

  // Autonomous challenge
  const evtSrcRef    = useRef<EventSource | null>(null)
  const autoAbortRef = useRef<AbortController | null>(null)
  const autoEventId  = useRef(0)
  const autoFeedRef  = useRef<HTMLDivElement>(null)
  type AutoEvent = { id: number; color: string; icon: string; text: string; ts: string }
  const [autoRunning, setAutoRunning]   = useState(false)
  const [autoFeed,    setAutoFeed]      = useState<AutoEvent[]>([])
  const [autoState,   setAutoState]     = useState("IDLE")
  const [autoPicks,   setAutoPicks]     = useState("0/0")
  const [autoRetries, setAutoRetries]   = useState(0)
  const [autoTime,    setAutoTime]      = useState("--")
  const [autoSim,     setAutoSim]       = useState(false)
  const [autoConf,    setAutoConf]      = useState("0.08")
  const [autoSweep,   setAutoSweep]     = useState("--")
  const [autoTask,    setAutoTask]      = useState("")
  const [cosmosScene,      setCosmosScene]      = useState<string | null>(null)
  const [cosmosSceneFrame, setCosmosSceneFrame] = useState<string | null>(null)   // annotated_b64 from /yolo/reason
  const [sceneLoading,     setSceneLoading]     = useState(false)

  // Live annotated stream (/yolo/stream-frame)
  const streamImgRef      = useRef<HTMLImageElement>(null)
  const streamIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const [liveStream, setLiveStream] = useState(false)

  // Cookoff frame — snapshot shown in command panel when Cosmos analyzes scene
  const [cookoffFrame, setCookoffFrame] = useState<string | null>(null)

  // Cosmos Predict 2.5 — video preview before arm execution
  const [predictPrompt,   setPredictPrompt]   = useState("")
  const [predictLoading,  setPredictLoading]  = useState(false)
  const [predictVideoB64, setPredictVideoB64] = useState<string | null>(null)
  const [predictMeta,     setPredictMeta]     = useState<{duration_s:number;latency_ms:number;fps:number} | null>(null)
  const [predictError,    setPredictError]    = useState<string | null>(null)
  const predictVideoRef = useRef<HTMLVideoElement>(null)

  const cosmosReasoningId = useRef<number>(-1)

  // Cosmos dance (Cosmos-driven)
  const [danceRunning, setDanceRunning] = useState(false)
  const [danceTask,    setDanceTask]    = useState("perform a dance that matches the scene energy")
  const [danceStatus,  setDanceStatus]  = useState<{running:boolean;moves_completed:number;last_beat?:{bpm:number;genre:string;vibe:string};last_move?:{move:string}} | null>(null)

  // NIS context card
  const [showContext, setShowContext]   = useState(false)

  // Latest annotated frame from YOLO (could be used for snapshot display)
  const cameraFrameRef = useRef<string | null>(null)

  // ── H100 health ───────────────────────────────────────────────────────────
  const fetchStatus = useCallback(async () => {
    try {
      const r = await fetch(`${NIS()}/cookoff/status`, { signal: AbortSignal.timeout(8000) })
      if (r.ok) setStatus(await r.json())
    } catch { /* offline */ }
  }, [])

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, 20_000)
    return () => clearInterval(id)
  }, [fetchStatus])

  // ── WebSocket task: connect ────────────────────────────────────────────────
  const wsConnect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return
    const ws = new WebSocket(`${NIS_WS()}/cookoff/ws/task`)
    wsRef.current = ws

    ws.onopen = () => setWsConnected(true)
    ws.onclose = () => { setWsConnected(false); setWsRunning(false) }
    ws.onerror = () => { setWsConnected(false); setWsRunning(false) }

    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data) as Record<string, unknown>
        const type = String(msg.type ?? "unknown")
        if (type === "ping") return

        const { color, icon } = wsMsgStyle(type)
        const text = wsFormatMsg(msg)
        const ts   = new Date().toISOString().slice(11, 19)
        const id   = wsMsgId.current++

        setWsMessages(m => [...m.slice(-399), { id, ts, type, color, icon, text, raw: msg }])
        setTimeout(() => wsFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }), 30)

        // Drive pipeline stages
        if (type === "task_start") {
          setStages({ perception: "active", reasoning: "idle", physics: "idle", execution: "idle" })
          startRef.current = Date.now()
          timerRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 100)
          setWsRunning(true)
        }
        if (type === "scene") {
          setStages(s => ({ ...s, perception: "done", reasoning: "active" }))
          // Capture annotated frame when Cosmos sees the scene
          const af = (msg as Record<string,unknown>).annotated_b64 as string | undefined
          if (af) setCookoffFrame(af)
          else if (cameraFrameRef.current) setCookoffFrame(cameraFrameRef.current)
        }
        if (type === "cosmos") {
          if ((msg.status as string) === "thinking") {
            setStages(s => ({ ...s, reasoning: "active" }))
          } else {
            setStages(s => ({ ...s, reasoning: "done", physics: "active" }))
            // NOTE: auto-predict-video disabled — causes 504 timeouts during live arm tasks
          }
        }
        if (type === "bin")        setStages(s => ({ ...s, physics: (msg.found ? "done" : "active") }))
        if (type === "arm_step")   setStages(s => ({ ...s, physics: "done", execution: "active" }))
        if (type === "pick_start") setStages(s => ({ ...s, execution: "active" }))
        if (type === "done" || type === "aborted") {
          const ok = type === "done"
          setStages(s => ({ ...s, execution: ok ? "done" : "idle" }))
          setWsRunning(false)
          if (timerRef.current) clearInterval(timerRef.current)
          setElapsedMs(Date.now() - startRef.current)
        }
        if (type === "error") {
          setStages({ perception: "error", reasoning: "error", physics: "idle", execution: "idle" })
          setWsRunning(false)
          if (timerRef.current) clearInterval(timerRef.current)
          setElapsedMs(Date.now() - startRef.current)
        }
      } catch { /* ignore */ }
    }
  }, [])

  useEffect(() => {
    wsConnect()
    return () => { wsRef.current?.close() }
  }, [wsConnect])

  const wsSend = (task: string) => {
    if (!task.trim()) return
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      wsConnect()
      setTimeout(() => wsSend(task), 600)
      return
    }
    wsRef.current.send(JSON.stringify({ task: task.trim(), execute: wsExecute }))
    setWsMessages([])
    setStages({ perception: "idle", reasoning: "idle", physics: "idle", execution: "idle" })
    setElapsedMs(null)
  }

  const wsAbort = () => {
    wsRef.current?.send(JSON.stringify({ cmd: "abort" }))
  }

  // ── WebSocket telemetry ────────────────────────────────────────────────────
  const telemConnect = useCallback(() => {
    if (wsTelemRef.current?.readyState === WebSocket.OPEN) return
    const ws = new WebSocket(`${NIS_WS()}/cookoff/ws/telemetry`)
    wsTelemRef.current = ws
    ws.onmessage = (e) => {
      try {
        const d = JSON.parse(e.data)
        if (d.type === "telemetry") setTelem(d as TelemData)
      } catch { /* ignore */ }
    }
    ws.onclose = () => { setTelemOn(false); wsTelemRef.current = null }
  }, [])

  const toggleTelem = () => {
    if (telemOn) {
      wsTelemRef.current?.close(); wsTelemRef.current = null; setTelemOn(false); setTelem(null)
    } else {
      telemConnect(); setTelemOn(true)
    }
  }

  useEffect(() => () => { wsTelemRef.current?.close() }, [])

  // ── Cosmos-driven dance ────────────────────────────────────────────────────
  const startDance = async () => {
    if (danceRunning) {
      await fetch(`${NIS()}/cosmos-dance/stop`, { method: "POST" }).catch(() => {})
      setDanceRunning(false)
      return
    }
    setDanceRunning(true)

    // Step 1: Ask Cosmos what dance style fits the current scene
    const cosmosQuery = danceTask.trim() ||
      "What dance style is most appropriate for this robotic workspace scene? Choose one from: reggaeton, cumbia, bachata, salsa. Just say the genre name."
    let genre: "reggaeton" | "cumbia" | "bachata" | "salsa" = "reggaeton"
    let bpm   = 88
    try {
      const planR = await fetch(`${NIS()}/cookoff/robot-plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: cosmosQuery }),
        signal: AbortSignal.timeout(15_000),
      })
      if (planR.ok) {
        const pd = await planR.json()
        const text = (pd.cosmos_reasoning?.reasoning_chain ?? pd.cosmos_reasoning?.answer ?? "").toLowerCase()
        if (text.includes("cumbia"))       { genre = "cumbia";   bpm = 130 }
        else if (text.includes("bachata")) { genre = "bachata";  bpm = 125 }
        else if (text.includes("salsa"))   { genre = "salsa";    bpm = 170 }
        else                               { genre = "reggaeton"; bpm = 88 }
      }
    } catch { /* fallback to reggaeton */ }

    // Step 2: Start dance with Cosmos-chosen genre on NIS :8000
    try {
      await fetch(`${NIS()}/cosmos-dance/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bpm, energy: 0.18, moves: 16 }),
      })
      const poll = setInterval(async () => {
        try {
          const r = await fetch(`${NIS()}/cosmos-dance/status`)
          if (r.ok) {
            const d = await r.json()
            setDanceStatus(d)
            if (!d.running) { setDanceRunning(false); clearInterval(poll) }
          }
        } catch { clearInterval(poll); setDanceRunning(false) }
      }, 800)
    } catch { setDanceRunning(false) }
  }

  // ── Autonomous challenge ───────────────────────────────────────────────────
  const autoAppend = (color: string, icon: string, text: string) => {
    const ts = new Date().toISOString().slice(11, 19)
    setAutoFeed(f => [...f.slice(-299), { id: autoEventId.current++, color, icon, text, ts }])
    setTimeout(() => autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }), 30)
  }

  const renderAutoEvent = (d: Record<string, unknown>) => {
    const ev = (d.event ?? "") as string
    if (d.topic === "heartbeat") return

    if (ev === "reasoning_start") {
      const id = autoEventId.current++
      cosmosReasoningId.current = id
      const ts = new Date().toISOString().slice(11, 19)
      setAutoFeed(f => [...f.slice(-299), { id, color: "#c4f", icon: "🧠", text: "Cosmos reasoning…", ts }])
      setTimeout(() => autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }), 30)
      return
    }
    if (ev === "reasoning_token") {
      const sentence = String(d.sentence ?? d.accumulated ?? "").trim()
      if (!sentence || cosmosReasoningId.current < 0) return
      setAutoFeed(f => f.map(ev =>
        ev.id === cosmosReasoningId.current
          ? { ...ev, text: ev.text === "Cosmos reasoning…" ? sentence : ev.text + " " + sentence }
          : ev
      ))
      setTimeout(() => autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }), 30)
      return
    }
    if (ev === "reasoning_done") {
      const full = String(d.full ?? "").trim()
      if (full) setAutoFeed(f => f.map(ev => ev.id === cosmosReasoningId.current ? { ...ev, text: full } : ev))
      return
    }

    let color = "#666", icon = "●", text = ""
    switch (ev) {
      case "autonomous_start":
        color = "#4af"; icon = "▶"
        text = `SWEEP STARTED: ${d.task ?? ""} execute_arm=${d.execute_arm}`
        setAutoState("RUNNING"); setAutoPicks("0/0"); setAutoRetries(0); setAutoTime("--"); setAutoSweep("--")
        break
      case "sweep_start":
        color = "#4af"; icon = "🔄"
        text = `SWEEP ${d.sweep_n}/${d.max_sweeps} — ${d.successful_picks ?? 0} picks so far`
        setAutoSweep(`${d.sweep_n}/${d.max_sweeps}`)
        break
      case "autonomous_scan":
        color = "#4cf"; icon = "👁"
        text = `SCAN sweep=${d.sweep ?? d.loop_pick}: ${d.n_lighters} lighters` +
          (d.n_scan1 != null ? ` (s1=${d.n_scan1} s2=${d.n_scan2})` : "") +
          ` | ${String(d.scene ?? "").slice(0, 55)}`
        break
      case "cosmos_positions":
        color = "#a8f"; icon = "📍"
        text = `${d.n} target${Number(d.n) !== 1 ? "s" : ""} identified — ${
          ((d.positions as {cx:number;cy:number;label:string}[]) ?? [])
            .map(p => `${p.label}@(${p.cx},${p.cy})`).join("  ")
        }`
        break
      case "picking":
        color = "#ff8"; icon = "🤖"
        text = `PICK #${d.pick_n}: yolo_cx=${d.yolo_cx} cosmos_cx=${d.cosmos_cx ?? "?"} → ${d.place}`
        break
      case "pick_attempt":
        color = d.disappeared ? "#4f8" : "#fa4"; icon = d.disappeared ? "✓" : "⟳"
        text = `attempt=${d.attempt} s6=${d.s6} → ${d.disappeared ? "PICKED!" : "miss — retry"}`
        break
      case "pick_success":
        color = "#4f8"; icon = "✅"
        text = `PICKED #${d.pick_n ?? ""} (${String(d.label ?? "lighter")}) — total=${d.successful_picks}`
        setAutoPicks(`${d.successful_picks}/${d.picks_total ?? "?"}`)
        break
      case "no_progress":
        color = "#fa8"; icon = "⚠"
        text = `No progress in sweep ${d.sweep_n}`
        break
      case "final_check":
        color = "#a8f"; icon = "🔍"
        text = `Final check: ${d.n_remaining ?? 0} remaining | ${String(d.reasoning ?? "").slice(0, 60)}`
        break
      case "table_clear":
        color = "#4f8"; icon = "🏆"
        text = "TABLE CLEAR — all lighters picked!"
        setAutoState("CLEAR ✅")
        break
      case "autonomous_done":
        color = d.table_clear ? "#4f8" : "#f84"; icon = d.table_clear ? "✅" : "⚠"
        text = `DONE: ${d.picks_success}/${d.picks_total} | sweeps=${d.sweeps ?? 1} | clear=${d.table_clear} | ${d.latency_ms}ms`
        setAutoState(d.table_clear ? "CLEAR ✅" : "INCOMPLETE ⚠")
        setAutoPicks(`${d.picks_success}/${d.picks_total}`)
        setAutoRetries(Number(d.total_retries ?? 0))
        setAutoTime(`${d.latency_ms}ms`)
        break
      default:
        if (d.topic === "arm")   { color = "#888"; icon = "🦾"; text = `ARM: ${ev} ${JSON.stringify(d).slice(0, 60)}` }
        else if (d.topic === "error") { color = "#f44"; icon = "⚠"; text = `ERROR: ${String(d.msg ?? JSON.stringify(d)).slice(0, 80)}` }
        else { text = JSON.stringify(d).slice(0, 80) }
    }
    if (text) autoAppend(color, icon, text)
  }

  // Cosmos Predict 2.5 — generate video preview of an action
  const generatePreview = async (promptOverride?: string) => {
    const prompt = (promptOverride || predictPrompt).trim()
    if (!prompt) return
    setPredictLoading(true)
    setPredictVideoB64(null)
    setPredictMeta(null)
    setPredictError(null)
    try {
      const body: Record<string, unknown> = {
        prompt,
        num_frames:          25,
        fps:                 10,
        num_inference_steps: 25,
        guidance_scale:      7.0,
      }
      // Include latest annotated frame if we have one
      if (cameraFrameRef.current) body.image_b64 = cameraFrameRef.current
      const r = await fetch(`${NIS()}/cookoff/predict-video`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(130_000),
      })
      const d = await r.json()
      if (!r.ok) { setPredictError(d.detail ?? JSON.stringify(d)); return }
      setPredictVideoB64(d.video_b64)
      setPredictMeta({ duration_s: d.duration_s, latency_ms: d.latency_ms, fps: d.fps })
      // Auto-play
      setTimeout(() => {
        if (predictVideoRef.current) {
          predictVideoRef.current.src = `data:video/mp4;base64,${d.video_b64}`
          predictVideoRef.current.load()
          predictVideoRef.current.play().catch(() => {})
        }
      }, 100)
    } catch (e) {
      setPredictError(String(e))
    } finally {
      setPredictLoading(false)
    }
  }

  // Live annotated stream — poll /yolo/stream-frame at 2fps
  const startLiveStream = useCallback(() => {
    if (streamIntervalRef.current) return
    setLiveStream(true)
    const tick = () => {
      if (streamImgRef.current)
        streamImgRef.current.src = `${NIS()}/yolo/stream-frame?t=${Date.now()}`
    }
    tick()
    streamIntervalRef.current = setInterval(tick, 500)
  }, [])

  const stopLiveStream = useCallback(() => {
    if (streamIntervalRef.current) { clearInterval(streamIntervalRef.current); streamIntervalRef.current = null }
    setLiveStream(false)
  }, [])

  // Annotated stream off by default — YoloFeed is the primary feed

  // Cosmos scene — /yolo/reason returns annotated_b64 + R2 text
  const fetchCosmosScene = async () => {
    setSceneLoading(true)
    setCosmosScene(null)
    setCosmosSceneFrame(null)
    try {
      const r = await fetch(`${NIS()}/yolo/reason`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: "Describe the workspace scene. What objects do you see, where are they, and what action should the robot take?", conf: 0.10 }),
        signal: AbortSignal.timeout(35_000),
      })
      const d = await r.json()
      setCosmosScene(d.r2_response ?? d.reasoning ?? d.description ?? JSON.stringify(d).slice(0, 400))
      if (d.annotated_b64) setCosmosSceneFrame(d.annotated_b64)
      // Also snapshot into cookoff frame
      if (d.annotated_b64) setCookoffFrame(d.annotated_b64)
    } catch (e) {
      setCosmosScene(`Error: ${e}`)
    } finally {
      setSceneLoading(false)
    }
  }

  const startAutonomous = async () => {
    if (autoRunning) return
    const ctrl = new AbortController()
    autoAbortRef.current = ctrl
    setAutoRunning(true)
    setAutoFeed([])
    setAutoState("STARTING...")
    setAutoPicks("0/0"); setAutoRetries(0); setAutoTime("--"); setAutoSweep("--")
    const conf = parseFloat(autoConf || "0.08")

    const es = new EventSource(`${NIS()}/events/stream?topics=cookoff,arm`)
    evtSrcRef.current = es
    es.onmessage = (e) => {
      try { renderAutoEvent(JSON.parse(e.data)) } catch { /* ignore */ }
    }
    es.onerror = () => { autoAppend("#f44", "⚡", "SSE stream interrupted") }

    try {
      const res = await fetch(`${NIS()}/autonomous/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task: autoTask.trim() || "scan the workspace, identify all objects, and decide the best pick-and-place actions", execute_arm: !autoSim, max_picks: 10, max_retries: 3, conf }),
        signal: ctrl.signal,
      })
      const d = await res.json()
      if (d.ok === false) {
        autoAppend("#f44", "❌", `Run failed: ${d.error ?? JSON.stringify(d).slice(0, 80)}`)
        setAutoState("ERROR")
      }
    } catch (e) {
      autoAppend("#f44", "❌", `Request error: ${e}`)
      setAutoState("ERROR")
    } finally {
      setAutoRunning(false)
      es.close(); evtSrcRef.current = null
    }
  }

  const stopAutonomous = () => {
    autoAbortRef.current?.abort()
    autoAbortRef.current = null
    evtSrcRef.current?.close(); evtSrcRef.current = null
    setAutoRunning(false); setAutoState("STOPPED")
    autoAppend("#fa8", "⬛", "Stopped by user")
  }

  useEffect(() => () => { evtSrcRef.current?.close() }, [])

  // ── Computed helpers ───────────────────────────────────────────────────────
  const reason2 = status?.h100_services?.reason2
  const gpu     = reason2?.detail?.gpu

  return (
    <div className="space-y-4 p-1">

      {/* ── Live YOLO Vision ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-sm flex items-center gap-2">
              <Eye className="h-4 w-4 text-green-400" />
              Live Vision
              <Badge variant="outline" className="text-xs font-mono text-green-400 border-green-500/30">YOLO + GDINO + World</Badge>
            </CardTitle>
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="outline"
                className={`gap-1 h-6 text-xs px-2 ${liveStream ? "border-green-500/60 text-green-400 bg-green-500/10" : "border-border text-muted-foreground"}`}
                onClick={liveStream ? stopLiveStream : startLiveStream}
              >
                {liveStream ? <><Activity className="h-3 w-3 animate-pulse" /> Annotated LIVE</> : <><Eye className="h-3 w-3" /> Show Annotated</>}
              </Button>
              <Badge variant="outline" className="text-[10px] text-muted-foreground">NIS :8000/yolo/stream-frame</Badge>
            </div>
          </div>
          <CardDescription className="text-xs">
            YOLOv8 + Grounding DINO + YOLO-World · HSV color labels · ByteTrack · scene → Cosmos R2
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-3 space-y-2">
          {liveStream && (
            <div className="relative rounded-md overflow-hidden border border-green-500/20 bg-black">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                ref={streamImgRef}
                alt="YOLO annotated stream"
                className="w-full object-contain max-h-64"
                onError={() => { if (streamImgRef.current) streamImgRef.current.alt = "Stream unavailable" }}
              />
              <div className="absolute top-1 left-1 flex items-center gap-1 rounded bg-black/70 px-1.5 py-0.5 text-[10px] text-green-400 font-mono">
                <span className="h-1.5 w-1.5 rounded-full bg-green-400 animate-pulse inline-block" />
                YOLO annotated · 2fps
              </div>
            </div>
          )}
          <YoloFeed
            nisUrl={NIS()}
            targets="lighter,bottle,cup,box,bin,person,chair,remote,phone,vase,bowl,knife,scissors,spoon,laptop,mouse"
            conf={0.10}
            pollMs={2000}
            autoStart={true}
            compact={false}
            onDetect={(r: YoloResult) => {
              cameraFrameRef.current = r.annotated_b64 || r.raw_b64 || null
            }}
          />
        </CardContent>
      </Card>

      {/* ── NIS Context (collapsible) ── */}
      <Card>
        <CardHeader
          className="pb-2 pt-3 px-4 cursor-pointer select-none"
          onClick={() => setShowContext(s => !s)}
        >
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Info className="h-4 w-4 text-muted-foreground" />
              NIS System Context
              <Badge variant="outline" className="text-[10px]">Cosmos Reason2 grounding</Badge>
            </CardTitle>
            <span className="text-xs text-muted-foreground">{showContext ? "▲ collapse" : "▼ expand"}</span>
          </div>
        </CardHeader>
        {showContext && (
          <CardContent className="px-4 pb-3">
            <div className="grid grid-cols-2 gap-1.5 text-xs font-mono">
              {Object.entries(NIS_CONTEXT).map(([k, v]) => (
                <div key={k} className="flex gap-2 rounded-md bg-muted/30 border px-2 py-1">
                  <span className="text-muted-foreground/60 shrink-0 w-16">{k}</span>
                  <span className="text-green-400">{v}</span>
                </div>
              ))}
            </div>
            <p className="text-[10px] text-muted-foreground mt-2">
              This context is injected as system prompt into every Cosmos Reason2 call via NIS_SYSTEM_PROMPT in cookoff.py.
            </p>
          </CardContent>
        )}
      </Card>

      {/* ── H100 Stack + Pipeline ── */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <Cpu className="h-4 w-4" /> H100 Stack
              </CardTitle>
              <div className="flex items-center gap-2">
                {gpu && (
                  <span className="text-xs text-muted-foreground font-mono">
                    {gpu.free_gb.toFixed(0)}/{gpu.total_gb.toFixed(0)} GB free
                  </span>
                )}
                <Button variant="outline" size="sm" className="h-6 px-2 text-xs" onClick={fetchStatus}>
                  <RefreshCw className="h-3 w-3" />
                </Button>
              </div>
            </div>
          </CardHeader>
          <CardContent className="px-4 pb-3">
            {status ? (
              <div className="flex flex-col gap-1.5">
                {([
                  ["reason2",       "Reason 2 · 8B+LoRA",       ":8100"],
                  ["predict25",     "Predict 2.5 · V2W",         ":8200"],
                  ["transfer25",    "Transfer 2.5",               ":8300"],
                  ["vla_xarm",      "VLA xArm · motor",          ":8500"],
                  ["speech2action", "Speech2Action",              ":8600"],
                ] as [string, string, string][]).map(([key, label, port]) => {
                  const svc = status.h100_services?.[key as keyof typeof status.h100_services]
                  const ok  = svc?.healthy
                  return (
                    <div key={key} className={`flex items-center gap-2 rounded border px-2 py-1 text-xs ${ok ? "border-green-500/30 bg-green-500/5" : "border-muted bg-muted/20"}`}>
                      <span className={`h-2 w-2 rounded-full ${ok ? "bg-green-500 animate-pulse" : "bg-muted-foreground/40"}`} />
                      <span className={ok ? "text-green-400 font-medium" : "text-muted-foreground"}>{label}</span>
                      <span className="text-muted-foreground/60 font-mono ml-auto">{port}</span>
                    </div>
                  )
                })}
                {gpu && (
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-xs text-muted-foreground">VRAM</span>
                    <div className="flex-1"><Progress value={(gpu.free_gb / gpu.total_gb) * 100} className="h-1.5" /></div>
                    <span className="text-xs text-green-400 font-mono">{gpu.free_gb.toFixed(1)} GB free</span>
                  </div>
                )}
              </div>
            ) : (
              <span className="text-xs text-muted-foreground animate-pulse">Checking H100 services…</span>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm">Pipeline</CardTitle>
            <CardDescription className="text-xs">Cosmos Reason2 decides every action — no hardcoded commands</CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-3">
            <div className="flex items-start flex-wrap gap-1">
              {STAGE_META.map((s, i) => (
                <StageNode key={s.id} stage={s} state={stages[s.id] ?? "idle"} isLast={i === STAGE_META.length - 1} />
              ))}
            </div>
            {elapsedMs != null && (
              <p className="text-xs text-muted-foreground mt-2 font-mono">
                {wsRunning ? `⟳ ${(elapsedMs / 1000).toFixed(1)}s` : `✓ ${(elapsedMs / 1000).toFixed(1)}s`}
              </p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* ── WebSocket Task Panel (primary interface) ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-sm flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-primary" />
              Cosmos Command
              <Badge variant="outline" className="text-xs font-mono text-cyan-400 border-cyan-500/30">
                /ws/task
              </Badge>
              <span className={`h-2 w-2 rounded-full ${wsConnected ? "bg-green-500 animate-pulse" : "bg-red-500"}`} />
            </CardTitle>
            <div className="flex items-center gap-2">
              {wsConnected
                ? <Badge className="text-xs bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">● Connected</Badge>
                : <Button size="sm" variant="outline" className="h-7 text-xs" onClick={wsConnect}>Reconnect</Button>
              }
              <label className="flex items-center gap-1.5 text-xs text-muted-foreground cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={wsExecute}
                  onChange={e => setWsExecute(e.target.checked)}
                  className="rounded accent-green-500"
                  disabled={wsRunning}
                />
                Execute ARM
              </label>
            </div>
          </div>
          <CardDescription className="text-xs">
            Natural language → Cosmos decides action (pick · dance · describe · count · home · inspect) → real-time arm feedback
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-3">

          {/* Command input */}
          <form
            onSubmit={e => { e.preventDefault(); wsSend(wsTask); setWsTask("") }}
            className="flex gap-2"
          >
            <Input
              value={wsTask}
              onChange={e => setWsTask(e.target.value)}
              placeholder="Tell Cosmos what to do… e.g. 'Pick up everything' or 'What do you see?'"
              className="flex-1 text-sm h-9"
              disabled={wsRunning}
            />
            <Button
              type="submit"
              className="gap-1.5 bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-500 hover:to-blue-500 h-9"
              disabled={!wsTask.trim() || wsRunning}
            >
              {wsRunning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            </Button>
            <Button
              type="button"
              variant="outline"
              className="h-9 border-red-500/50 text-red-400 hover:bg-red-500/10"
              onClick={wsAbort}
              disabled={!wsRunning}
            >
              <StopCircle className="h-4 w-4" />
            </Button>
          </form>

          {/* Quick prompts — natural language, Cosmos decides intent */}
          <div className="flex flex-wrap gap-1">
            {QUICK_PROMPTS.map(p => (
              <button
                key={p}
                className="text-[10px] px-2 py-0.5 rounded border border-primary/30 text-primary/70 hover:bg-primary/10 disabled:opacity-40 transition-colors"
                onClick={() => { setWsTask(p); wsSend(p) }}
                disabled={wsRunning}
              >
                {p}
              </button>
            ))}
          </div>

          {/* Live WS message feed */}
          <div
            ref={wsFeedRef}
            className="h-64 overflow-y-auto rounded-md border border-border bg-[#06060f] px-3 py-2 space-y-0.5"
          >
            {wsMessages.length === 0 ? (
              <p className="text-xs text-muted-foreground/40 font-mono pt-1">
                {wsConnected
                  ? "Connected — type a task and press Enter, or click a quick prompt above"
                  : "Connecting to /ws/task…"}
              </p>
            ) : (
              wsMessages.map(m => (
                <div key={m.id} className="flex gap-2 text-[11px] font-mono leading-[1.55] border-b border-white/5 pb-0.5">
                  <span className="text-muted-foreground/50 shrink-0 pt-px">{m.ts}</span>
                  <span style={{ color: m.color }} className="shrink-0 pt-px">{m.icon}</span>
                  <span style={{ color: m.color }} className="break-words min-w-0 whitespace-pre-wrap">{m.text}</span>
                </div>
              ))
            )}
          </div>

          {/* Annotated frame — shows what Cosmos analyzed */}
          {cookoffFrame && (
            <div className="flex gap-3 items-start rounded-md border border-cyan-500/20 bg-cyan-500/5 p-2">
              <div className="shrink-0 w-36 rounded overflow-hidden border border-cyan-500/20 bg-black">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={`data:image/jpeg;base64,${cookoffFrame}`}
                  alt="Cosmos analyzed frame"
                  className="w-full object-contain"
                />
                <p className="text-center text-[9px] text-cyan-400/60 font-mono py-0.5">Cosmos analyzed this</p>
              </div>
              <div className="text-[10px] text-cyan-200/60 font-mono">
                <p className="text-cyan-400 font-semibold mb-1">Last frame Cosmos analyzed</p>
                <p>Annotated YOLO detections sent to Cosmos R2 as visual input.</p>
                <p className="mt-1 text-cyan-400/50">Click &quot;What does Cosmos see?&quot; to refresh.</p>
              </div>
            </div>
          )}

          {/* Quick info */}
          <div className="flex flex-wrap gap-1.5 text-[10px] text-muted-foreground">
            <span className="rounded border border-cyan-500/30 bg-cyan-500/5 text-cyan-400 px-1.5 py-0.5">👁 SCENE</span>
            <span className="rounded border border-purple-500/30 bg-purple-500/5 text-purple-400 px-1.5 py-0.5">🧠 COSMOS</span>
            <span className="rounded border border-yellow-500/30 bg-yellow-500/5 text-yellow-400 px-1.5 py-0.5">🤖 ARM</span>
            <span className="rounded border border-green-500/30 bg-green-500/5 text-green-400 px-1.5 py-0.5">✅ DONE</span>
            <span className="ml-auto font-mono text-muted-foreground/60">→ NIS :8000/cookoff/ws/task</span>
          </div>
        </CardContent>
      </Card>

      {/* ── Cosmos Predict 2.5 — Video Preview ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-sm flex items-center gap-2">
              <Cpu className="h-4 w-4 text-orange-400" />
              Cosmos Predict 2.5
              <Badge variant="outline" className="text-xs font-mono text-orange-400 border-orange-500/30">video2world · :8200</Badge>
              {predictLoading && <Badge className="text-xs bg-orange-500/20 text-orange-300 border-orange-500/30 animate-pulse">Generating…</Badge>}
            </CardTitle>
            <Badge variant="outline" className="text-[10px] text-muted-foreground">
              NIS :8000/cookoff/predict-video
            </Badge>
          </div>
          <CardDescription className="text-xs">
            World-model video generation — see what Cosmos predicts will happen before the arm moves
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-3">
          {/* Prompt input + manual trigger */}
          <div className="flex gap-2">
            <input
              value={predictPrompt}
              onChange={e => setPredictPrompt(e.target.value)}
              onKeyDown={e => e.key === "Enter" && !predictLoading && generatePreview()}
              placeholder="Describe the action — auto-filled when Cosmos decides · or type manually"
              className="flex-1 h-8 rounded border border-input bg-background px-3 text-xs font-mono text-muted-foreground placeholder:text-muted-foreground/40"
              disabled={predictLoading}
            />
            <Button
              size="sm"
              className="gap-1.5 h-8 text-xs bg-orange-600/80 hover:bg-orange-600 text-white shrink-0"
              onClick={() => generatePreview()}
              disabled={predictLoading || !predictPrompt.trim()}
            >
              {predictLoading
                ? <><Loader2 className="h-3 w-3 animate-spin" /> Generating (~30s)</>
                : <><Play className="h-3 w-3" /> Preview Action</>}
            </Button>
          </div>

          {/* Quick preset prompts */}
          <div className="flex flex-wrap gap-1.5">
            {[
              "robot arm picks up the lighter and places it in the bin",
              "robot arm opens gripper and returns to home position",
              "robot arm waves back and forth in a greeting gesture",
              "robot arm pushes all objects on the table to the left",
            ].map(p => (
              <button
                key={p}
                onClick={() => { setPredictPrompt(p); generatePreview(p) }}
                disabled={predictLoading}
                className="text-[10px] rounded border border-orange-500/20 bg-orange-500/5 text-orange-300/70 hover:text-orange-300 hover:bg-orange-500/10 px-2 py-0.5 font-mono transition-colors disabled:opacity-40"
              >
                {p.slice(0, 40)}…
              </button>
            ))}
          </div>

          {/* Error */}
          {predictError && (
            <div className="rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs text-red-300 font-mono">
              {predictError}
            </div>
          )}

          {/* Video output */}
          {(predictVideoB64 || predictLoading) && (
            <div className="rounded-md border border-orange-500/20 bg-black overflow-hidden">
              {predictLoading ? (
                <div className="h-48 flex flex-col items-center justify-center gap-3 text-muted-foreground">
                  <Loader2 className="h-8 w-8 animate-spin text-orange-400" />
                  <p className="text-xs font-mono text-orange-300/70">Cosmos Predict 2.5 generating world model…</p>
                  <p className="text-[10px] text-muted-foreground/50">25 frames · 10fps · 25 diffusion steps</p>
                </div>
              ) : predictVideoB64 ? (
                <div>
                  {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
                  <video
                    ref={predictVideoRef}
                    loop
                    autoPlay
                    playsInline
                    controls
                    className="w-full max-h-64 object-contain"
                  />
                  {predictMeta && (
                    <div className="flex items-center gap-4 px-3 py-1.5 text-[10px] font-mono text-orange-300/60 border-t border-orange-500/10">
                      <span>duration: {predictMeta.duration_s}s</span>
                      <span>fps: {predictMeta.fps}</span>
                      <span>latency: {(predictMeta.latency_ms / 1000).toFixed(1)}s</span>
                      <span className="ml-auto text-orange-400/40">Cosmos Predict 2.5 · video2world</span>
                    </div>
                  )}
                </div>
              ) : null}
            </div>
          )}

          {!predictVideoB64 && !predictLoading && !predictError && (
            <p className="text-xs text-muted-foreground/40 font-mono">
              Auto-triggers when Cosmos R2 decides an action · or type a prompt and click Preview Action
            </p>
          )}
        </CardContent>
      </Card>

      {/* ── Telemetry + Dance ── */}
      <div className="grid gap-4 lg:grid-cols-2">

        {/* Live ARM Telemetry */}
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <Activity className="h-4 w-4 text-cyan-400" />
                Live Telemetry
                <Badge variant="outline" className="text-xs font-mono text-cyan-400 border-cyan-500/30">/ws/telemetry</Badge>
              </CardTitle>
              <Button
                size="sm"
                className={`h-7 px-3 text-xs gap-1 ${telemOn
                  ? "bg-red-600/80 hover:bg-red-600 text-white"
                  : "bg-cyan-600/80 hover:bg-cyan-600 text-white"}`}
                onClick={toggleTelem}
              >
                {telemOn ? <><WifiOff className="h-3 w-3" /> Stop</> : <><Wifi className="h-3 w-3" /> Start</>}
              </Button>
            </div>
            <CardDescription className="text-xs">500ms arm servo positions + live scene detections</CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-3 space-y-2">
            {telem ? (
              <>
                {/* Servo positions */}
                <div className="grid grid-cols-3 gap-1">
                  {Object.entries(telem.arm?.positions ?? {}).map(([k, v]) => (
                    <div key={k} className="flex items-center justify-between rounded border border-border bg-muted/20 px-2 py-1 text-xs font-mono">
                      <span className="text-muted-foreground">S{k}</span>
                      <span className={`font-bold ${
                        (k === "1" && v > 500) ? "text-yellow-400" :
                        (k === "6" && v > 700) ? "text-orange-400" : "text-green-400"
                      }`}>{v}</span>
                    </div>
                  ))}
                </div>
                <div className="flex gap-2 text-xs">
                  <Badge variant={telem.arm?.connected ? "default" : "destructive"} className="text-[10px]">
                    ARM: {telem.arm?.connected ? "✓ connected" : "✗ offline"}
                  </Badge>
                  {telem.arm?.mode && <Badge variant="secondary" className="text-[10px]">{telem.arm.mode}</Badge>}
                  {telem.scene?.n != null && (
                    <Badge variant="outline" className="text-[10px]">👁 {telem.scene.n} objects</Badge>
                  )}
                </div>
                {telem.scene?.scene_context && (
                  <p className="text-[10px] font-mono text-green-400/80 bg-muted/30 rounded px-2 py-1 leading-relaxed">
                    {telem.scene.scene_context.slice(0, 200)}
                  </p>
                )}
              </>
            ) : (
              <p className="text-xs text-muted-foreground">{telemOn ? "Connecting…" : "Click Start to stream arm telemetry"}</p>
            )}
          </CardContent>
        </Card>

        {/* Cosmos-driven Dance */}
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <Music className="h-4 w-4 text-pink-400" />
                Cosmos Dance
                <Badge variant="outline" className="text-[10px] text-pink-400 border-pink-500/30">Reason2 decides genre</Badge>
              </CardTitle>
              <Button
                size="sm"
                className={`h-7 px-3 text-xs gap-1 ${danceRunning
                  ? "bg-red-600/80 hover:bg-red-600 text-white"
                  : "bg-pink-600/80 hover:bg-pink-600 text-white"}`}
                onClick={startDance}
              >
                {danceRunning
                  ? <><Loader2 className="h-3 w-3 animate-spin" /> Dancing…</>
                  : <><Music className="h-3 w-3" /> Ask Cosmos</>}
              </Button>
            </div>
            <CardDescription className="text-xs">
              Cosmos chooses dance genre based on the scene — no hardcoded style
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-3 space-y-2">
            <Input
              value={danceTask}
              onChange={e => setDanceTask(e.target.value)}
              className="text-xs h-7"
              placeholder="dance task for Cosmos…"
              disabled={danceRunning}
            />
            {danceStatus && (
              <div className="text-xs font-mono space-y-1">
                {danceStatus.last_beat && (
                  <div className="flex gap-3 rounded border border-pink-500/30 bg-pink-500/5 px-2 py-1">
                    <span className="text-pink-400 font-bold">{danceStatus.last_beat.genre}</span>
                    <span className="text-muted-foreground">{danceStatus.last_beat.bpm} BPM</span>
                    <span className="text-pink-300/60">{danceStatus.last_beat.vibe}</span>
                    <span className="ml-auto text-muted-foreground">moves: {danceStatus.moves_completed}</span>
                  </div>
                )}
                {danceStatus.last_move && (
                  <p className="text-[10px] text-muted-foreground">
                    last: {danceStatus.last_move.move}
                  </p>
                )}
              </div>
            )}
            <div className="mt-1">
              <MusicReactiveDance nisUrl={NIS()} />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* ── Autonomous Challenge ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-sm flex items-center gap-2">
              <Rocket className="h-4 w-4 text-cyan-400" />
              Autonomous Sweep
              <Badge variant="outline" className="text-xs font-mono text-cyan-400 border-cyan-500/30">SSE · /events/stream</Badge>
            </CardTitle>
            <div className="flex items-center gap-2 flex-wrap">
              <Button
                size="sm"
                className="gap-1.5 bg-green-600/80 hover:bg-green-600 text-white h-7 text-xs"
                onClick={startAutonomous}
                disabled={autoRunning}
              >
                {autoRunning ? <><Loader2 className="h-3 w-3 animate-spin" /> Running…</> : <><Play className="h-3 w-3" /> START</>}
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="gap-1.5 border-red-500/50 text-red-400 hover:bg-red-500/10 h-7 text-xs"
                onClick={stopAutonomous}
                disabled={!autoRunning}
              >
                <StopCircle className="h-3 w-3" /> STOP
              </Button>
              <label className="flex items-center gap-1.5 text-xs text-muted-foreground cursor-pointer select-none">
                <input type="checkbox" checked={autoSim} onChange={e => setAutoSim(e.target.checked)} className="rounded accent-cyan-500" disabled={autoRunning} />
                SIM
              </label>
              <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                conf:
                <input
                  type="number" value={autoConf} onChange={e => setAutoConf(e.target.value)}
                  step={0.01} min={0.01} max={0.5} disabled={autoRunning}
                  className="w-14 h-6 rounded border border-input bg-background px-2 text-xs font-mono"
                />
              </label>
            </div>
          </div>
          <CardDescription className="text-xs">
            YOLO scan → Cosmos sees the scene → decides targets + sequence → per-object IK pick · SSE live feed
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-2">
          {/* Goal input + scene inspect */}
          <div className="flex gap-2 items-center">
            <input
              value={autoTask}
              onChange={e => setAutoTask(e.target.value)}
              disabled={autoRunning}
              placeholder="Leave blank — Cosmos scans scene and decides · or type a goal"
              className="flex-1 h-7 rounded border border-input bg-background px-2 text-xs font-mono text-muted-foreground placeholder:text-muted-foreground/40"
            />
            <Button
              size="sm"
              variant="outline"
              className="gap-1 h-7 text-xs border-violet-500/40 text-violet-400 hover:bg-violet-500/10 shrink-0"
              onClick={fetchCosmosScene}
              disabled={sceneLoading}
            >
              {sceneLoading ? <Loader2 className="h-3 w-3 animate-spin" /> : <Eye className="h-3 w-3" />}
              What does Cosmos see?
            </Button>
          </div>
          {(cosmosScene || cosmosSceneFrame) && (
            <div className="rounded-md border border-violet-500/20 bg-violet-500/5 overflow-hidden">
              <div className={`flex gap-0 ${cosmosSceneFrame ? "flex-row" : "flex-col"}`}>
                {cosmosSceneFrame && (
                  <div className="shrink-0 w-48 border-r border-violet-500/20 bg-black">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={`data:image/jpeg;base64,${cosmosSceneFrame}`}
                      alt="Cosmos annotated scene"
                      className="w-full object-contain"
                    />
                    <p className="text-center text-[9px] text-violet-400/60 font-mono py-0.5">what Cosmos sees</p>
                  </div>
                )}
                <div className="px-3 py-2 text-xs text-violet-200/80 font-mono whitespace-pre-wrap leading-relaxed overflow-y-auto max-h-48">
                  <span className="text-violet-400 font-semibold">Cosmos R2: </span>{cosmosScene}
                </div>
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-4 rounded-md border border-border bg-muted/20 px-3 py-2 text-xs font-mono">
            <span className="text-muted-foreground">State: <span className={`font-bold ${
              autoState.startsWith("CLEAR") ? "text-green-400" :
              autoState === "RUNNING" || autoState === "STARTING..." ? "text-yellow-400 animate-pulse" :
              autoState === "ERROR" ? "text-red-400" :
              autoState === "STOPPED" ? "text-orange-400" : "text-muted-foreground"
            }`}>{autoState}</span></span>
            <span className="text-muted-foreground">Sweep: <span className="text-cyan-400">{autoSweep}</span></span>
            <span className="text-muted-foreground">Picks: <span className="text-green-400">{autoPicks}</span></span>
            <span className="text-muted-foreground">Retries: <span className="text-white">{autoRetries}</span></span>
            <span className="text-muted-foreground">Time: <span className="text-white">{autoTime}</span></span>
          </div>

          <div ref={autoFeedRef} className="h-72 overflow-y-auto rounded-md border border-border bg-[#080810] px-3 py-2 space-y-0.5">
            {autoFeed.length === 0 ? (
              <p className="text-xs text-muted-foreground/40 font-mono pt-1">
                Press START to begin autonomous sweep — Cosmos reasoning appears here live
              </p>
            ) : (
              autoFeed.map(ev => (
                <div key={ev.id} className="flex gap-2 text-[11px] font-mono leading-[1.55] border-b border-white/5 pb-0.5">
                  <span className="text-muted-foreground/50 shrink-0 pt-px">{ev.ts}</span>
                  <span style={{ color: ev.color }} className="shrink-0 pt-px">{ev.icon}</span>
                  <span style={{ color: ev.color }} className="break-words min-w-0 whitespace-pre-wrap">{ev.text}</span>
                </div>
              ))
            )}
          </div>

          <div className="flex flex-wrap gap-1.5 text-[10px] text-muted-foreground">
            <span className="rounded border border-cyan-500/30 bg-cyan-500/5 text-cyan-400 px-1.5 py-0.5">👁 SCAN</span>
            <span className="rounded border border-purple-500/30 bg-purple-500/5 text-purple-400 px-1.5 py-0.5">🧠 COSMOS</span>
            <span className="rounded border border-violet-500/30 bg-violet-500/5 text-violet-300 px-1.5 py-0.5">📍 TARGETS</span>
            <span className="rounded border border-yellow-500/30 bg-yellow-500/5 text-yellow-400 px-1.5 py-0.5">🤖 PICK</span>
            <span className="rounded border border-green-500/30 bg-green-500/5 text-green-400 px-1.5 py-0.5">✅ DONE</span>
            <span className="ml-auto font-mono text-muted-foreground/60">→ NIS :8000/events/stream</span>
          </div>
        </CardContent>
      </Card>

    </div>
  )
}
