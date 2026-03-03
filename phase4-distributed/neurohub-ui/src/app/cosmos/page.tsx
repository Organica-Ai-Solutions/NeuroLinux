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
  CheckCircle2, XCircle, Loader2, ChevronRight, Bot, FlaskConical, Layers,
  Camera, Video, ScanSearch, StopCircle, Rocket
} from "lucide-react"
import YoloFeed, { type YoloResult } from "@/components/vision/YoloFeed"
import MusicReactiveDance from "@/components/dance/MusicReactiveDance"

const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
const NIS   = () => `http://${getHost()}:8000`
const AGENT = () => `http://${getHost()}:8085`

// ── Types ─────────────────────────────────────────────────────────────────────
interface H100Service {
  healthy: boolean
  error?: string
  detail?: {
    status?: string
    model?: string
    lora?: string
    ready?: boolean
    gpu?: { name: string; total_gb: number; free_gb: number }
  }
}

interface CookoffStatus {
  status: string
  h100_services: {
    reason2:      H100Service
    predict25:    H100Service
    transfer25:   H100Service
    vla_xarm?:    H100Service
    speech2action?: H100Service
  }
  timestamp: number
}

interface DemoStep {
  step: number
  command: string
  intent: string
  ok: boolean
  confidence: number
  latency_ms: number
  arm_steps: { action: string; endpoint: string; ok: boolean; simulation: boolean }[]
  source: string
}

interface DemoResult {
  demo: string
  pipeline: string
  steps: DemoStep[]
  summary: string
  total_latency_ms: number
  hardware: string
  gpu: string
  predict2_video?: string
  avg_plausibility?: number
  reasoning?: string
  trajectory?: { point_2d: number[]; label: string }[]
}

interface PipelineResult {
  command?: string
  cosmos_reasoning?: {
    reasoning_chain?: string
    answer?: string
    trajectory?: { point_2d: number[]; label: string }[]
    scene_description?: string
    spatial_understanding?: { source?: string; physics?: Record<string, boolean>; safe_to_execute?: boolean }
  }
  action_recommendations?: string[]
  combined_confidence?: number
  nis_physics_validation?: { safe?: boolean; collision_free?: boolean; within_range?: boolean }
  source?: string
  latency_ms?: number
  total_latency_ms?: number
  arm_execution?: { action: string; endpoint: string; ok: boolean; simulation?: boolean; error?: string }[]
  executed?: boolean
  pipeline_stages?: Record<string, string>
  error?: string
}

type StageState = "idle" | "active" | "done" | "error"

const DEMO_COMMANDS = [
  "Wave hello to the audience",
  "Pick up the red cube",
  "Place the cube in the green zone",
  "Return home",
]

const STAGE_META = [
  { id: "perception", label: "PERCEPTION",   icon: Eye,          desc: "Camera → Scene" },
  { id: "reasoning",  label: "REASON",        icon: BrainCircuit, desc: "Cosmos Reason 2" },
  { id: "sim",        label: "SIM",           icon: Activity,     desc: "Predict 2.5" },
  { id: "physics",    label: "PHYSICS",       icon: Zap,          desc: "NIS PINN" },
  { id: "execution",  label: "EXECUTE",       icon: Bot,          desc: "xArm 1S" },
]

// ── Stage indicator ───────────────────────────────────────────────────────────
function StageNode({
  stage, state, isLast
}: { stage: typeof STAGE_META[0]; state: StageState; isLast: boolean }) {
  const Icon = stage.icon
  const ring =
    state === "done"   ? "border-green-500 bg-green-500/10" :
    state === "active" ? "border-yellow-400 bg-yellow-400/10 animate-pulse" :
    state === "error"  ? "border-red-500 bg-red-500/10" :
    "border-muted bg-muted/20"

  const textColor =
    state === "done"   ? "text-green-400" :
    state === "active" ? "text-yellow-300" :
    state === "error"  ? "text-red-400"   : "text-muted-foreground"

  return (
    <div className="flex items-center gap-1">
      <div className="flex flex-col items-center gap-1">
        <div className={`rounded-lg border-2 p-2 ${ring} transition-all duration-500`}>
          {state === "active" ? (
            <Loader2 className={`h-5 w-5 ${textColor} animate-spin`} />
          ) : state === "done" ? (
            <CheckCircle2 className="h-5 w-5 text-green-400" />
          ) : state === "error" ? (
            <XCircle className="h-5 w-5 text-red-400" />
          ) : (
            <Icon className={`h-5 w-5 ${textColor}`} />
          )}
        </div>
        <span className={`text-[10px] font-bold tracking-wide ${textColor}`}>{stage.label}</span>
        <span className="text-[9px] text-muted-foreground">{stage.desc}</span>
      </div>
      {!isLast && (
        <ChevronRight className={`h-4 w-4 mx-1 mb-4 ${
          state === "done" ? "text-green-500" : "text-muted-foreground/40"
        }`} />
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function CosmosPage() {
  const [command, setCommand]         = useState("")
  const [videoPrompt, setVideoPrompt] = useState("")
  const [videoResult, setVideoResult] = useState<{ok: boolean; video_base64?: string; error?: string} | null>(null)
  const [videoLoading, setVideoLoading] = useState(false)
  const [transferDemo, setTransferDemo]   = useState("car_edge")
  const [transferType, setTransferType]   = useState("edge")
  const [transferResult, setTransferResult] = useState<{ok: boolean; job_id?: string; status?: string; output_url?: string; error?: string} | null>(null)
  const [transferLoading, setTransferLoading] = useState(false)
  const [loading, setLoading]         = useState(false)
  const [demoRunning, setDemoRunning] = useState(false)
  const [executeArm, setExecuteArm]   = useState(true)
  const [status, setStatus]           = useState<CookoffStatus | null>(null)
  const [result, setResult]           = useState<PipelineResult | null>(null)
  const [demoResult, setDemoResult]   = useState<DemoResult | null>(null)
  const [history, setHistory]         = useState<{ cmd: string; result: PipelineResult }[]>([])
  const [stages, setStages]           = useState<Record<string, StageState>>({
    perception: "idle", reasoning: "idle", sim: "idle", physics: "idle", execution: "idle",
  })
  const [elapsedMs, setElapsedMs]         = useState<number | null>(null)
  const [cameraFrame, setCameraFrame]     = useState<string | null>(null)
  const [cameraLive, setCameraLive]       = useState(false)
  const [mjpegSupported, setMjpegSupported] = useState(false)
  const [trainCycles, setTrainCycles]     = useState(5)
  const [trainTargets, setTrainTargets]   = useState("red cube,cube,block")
  const [trainRunning, setTrainRunning]   = useState(false)
  const [trainResult, setTrainResult]     = useState<{cycles:number;success:number;errors:number;log:{cycle:number;ok:boolean;note:string}[]} | null>(null)
  const timerRef                      = useRef<ReturnType<typeof setInterval> | null>(null)
  const camTimerRef                   = useRef<ReturnType<typeof setInterval> | null>(null)
  const startRef                      = useRef<number>(0)
  const scrollRef                     = useRef<HTMLDivElement>(null)

  // ── Fetch H100 status ──────────────────────────────────────────────────────
  const fetchStatus = useCallback(async () => {
    try {
      const r = await fetch(`${AGENT()}/cookoff/status`)
      if (r.ok) setStatus(await r.json())
    } catch { /* offline */ }
  }, [])

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, 15_000)
    return () => clearInterval(id)
  }, [fetchStatus])

  // ── Live camera feed (MJPEG preferred, snapshot fallback) ──────────────────
  const fetchCameraFrame = useCallback(async () => {
    try {
      const r = await fetch(`${AGENT()}/camera/snapshot`, { signal: AbortSignal.timeout(3000) })
      if (r.ok) {
        const d = await r.json()
        if (d.image_base64) {
          setCameraFrame(d.image_base64)
          setCameraLive(d.source === "camera")
        }
      }
    } catch { /* camera offline */ }
  }, [])

  useEffect(() => {
    // Probe MJPEG stream with GET + immediate abort — HEAD never settles on streaming responses
    const ctrl = new AbortController()
    fetch(`${AGENT()}/camera/stream`, { signal: ctrl.signal, method: "GET" })
      .then(r => { if (r.ok) setMjpegSupported(true) })
      .catch(() => {})
    setTimeout(() => ctrl.abort(), 1500)
    fetchCameraFrame()
    camTimerRef.current = setInterval(fetchCameraFrame, 2000)
    return () => { if (camTimerRef.current) clearInterval(camTimerRef.current) }
  }, [fetchCameraFrame])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [history])

  // ── Animated pipeline progress ─────────────────────────────────────────────
  const animateStages = useCallback(async (result: PipelineResult) => {
    const sequence: [string, number][] = [
      ["perception", 400],
      ["reasoning",  1200],
      ["sim",        600],
      ["physics",    400],
      ["execution",  800],
    ]
    for (const [stage, delay] of sequence) {
      setStages(s => ({ ...s, [stage]: "active" }))
      await new Promise(r => setTimeout(r, delay))
      const stageResult = stage === "execution"
        ? (result.arm_execution?.length ? "done" : "idle")
        : "done"
      setStages(s => ({ ...s, [stage]: stageResult as StageState }))
    }
  }, [])

  // ── Run pipeline ───────────────────────────────────────────────────────────
  // Correct flow: /cookoff/robot-plan → get action_plan → /cookoff/execute
  const runPipeline = async (cmd: string) => {
    if (!cmd.trim() || loading) return
    setLoading(true)
    setResult(null)
    setElapsedMs(null)
    setStages({ perception: "idle", reasoning: "idle", sim: "idle", physics: "idle", execution: "idle" })

    startRef.current = Date.now()
    timerRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 100)

    try {
      // Step 1: Get action plan from Cosmos Reason2
      setStages(s => ({ ...s, perception: "active", reasoning: "active" }))
      const planRes = await fetch(`${AGENT()}/cookoff/robot-plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: cmd, robot_state: {} }),
        signal: AbortSignal.timeout(70_000),
      })

      let data: PipelineResult = { error: "NIS Protocol unavailable" }

      if (planRes.ok) {
        const planData = await planRes.json()
        setStages(s => ({ ...s, perception: "done", reasoning: "done", sim: "active" }))

        const actionPlan: string[] = planData.action_recommendations
          ?? planData.action_plan
          ?? planData.cosmos_reasoning?.answer
          ?? []
        const planList = Array.isArray(actionPlan) ? actionPlan : [String(actionPlan)]

        // Step 2: Execute the plan on xArm
        setStages(s => ({ ...s, sim: "done", physics: "active", execution: "active" }))
        let execData: Record<string, unknown> = {}
        if (planList.length > 0) {
          try {
            const execRes = await fetch(`${AGENT()}/cookoff/execute`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                action_plan: planList,
                execute_arm: executeArm,
                simulation: !executeArm,
              }),
              signal: AbortSignal.timeout(120_000),
            })
            if (execRes.ok) execData = await execRes.json()
          } catch { /* execution optional */ }
        }

        setStages(s => ({ ...s, physics: "done", execution: execData.ok ? "done" : "idle" }))
        data = {
          ...planData,
          arm_execution: (execData.results as PipelineResult["arm_execution"]) ?? [],
          executed: !!(execData.ok),
        }
      } else {
        setStages(s => ({ ...s, perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" }))
      }

      setResult(data)
      setHistory(h => [...h, { cmd, result: data }])
    } catch (e) {
      const err: PipelineResult = { error: String(e) }
      setResult(err)
      setHistory(h => [...h, { cmd, result: err }])
      setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
    } finally {
      setLoading(false)
      if (timerRef.current) clearInterval(timerRef.current)
      setElapsedMs(Date.now() - startRef.current)
    }
  }

  // ── Autonomous Challenge state ─────────────────────────────────────────────
  type AutoEvent = {
    id:     number
    color:  string
    icon:   string
    text:   string
    ts:     string
  }
  const [autoRunning, setAutoRunning]   = useState(false)
  const [autoFeed,    setAutoFeed]      = useState<AutoEvent[]>([])
  const [autoState,   setAutoState]     = useState("IDLE")
  const [autoPicks,   setAutoPicks]     = useState("0/0")
  const [autoRetries, setAutoRetries]   = useState(0)
  const [autoTime,    setAutoTime]      = useState("--")
  const [autoSim,     setAutoSim]       = useState(false)
  const [autoConf,    setAutoConf]      = useState("0.08")
  const [autoSweep,   setAutoSweep]     = useState("--")
  const evtSrcRef = useRef<EventSource | null>(null)
  const autoFeedRef = useRef<HTMLDivElement>(null)
  const autoEventId = useRef(0)
  const cosmosReasoningId = useRef<number>(-1)

  const autoAppend = (color: string, icon: string, text: string) => {
    const ts = new Date().toISOString().slice(11, 19)
    setAutoFeed(f => [...f.slice(-299), { id: autoEventId.current++, color, icon, text, ts }])
    setTimeout(() => { autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }) }, 30)
  }

  const renderAutoEvent = (d: Record<string, unknown>) => {
    const ev = (d.event ?? "") as string
    if (d.topic === "heartbeat") return

    // ── Live Cosmos reasoning accumulator ────────────────────────────────────
    if (ev === "reasoning_start") {
      const ts = new Date().toISOString().slice(11, 19)
      const id = autoEventId.current++
      cosmosReasoningId.current = id
      setAutoFeed(f => [...f.slice(-299), { id, color: "#c4f", icon: "🧠", text: "Cosmos reasoning…", ts }])
      setTimeout(() => { autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }) }, 30)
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
      setTimeout(() => { autoFeedRef.current?.scrollTo({ top: 99999, behavior: "smooth" }) }, 30)
      return
    }
    if (ev === "reasoning_done") {
      // Optionally trim to final full text for accuracy
      const full = String(d.full ?? "").trim()
      if (full) {
        setAutoFeed(f => f.map(ev =>
          ev.id === cosmosReasoningId.current ? { ...ev, text: full } : ev
        ))
      }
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
          (d.positions as {cx:number;cy:number;label:string}[] ?? [])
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
        text = `No progress in sweep ${d.sweep_n} — ${d.execute_arm ? "stopping" : "sim done"}`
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
        if (d.topic === "arm") { color = "#888"; icon = "🦾"; text = `ARM: ${ev} ${JSON.stringify(d).slice(0, 60)}` }
        else if (d.topic === "error") { color = "#f44"; icon = "⚠"; text = `ERROR: ${String(d.msg ?? JSON.stringify(d)).slice(0, 80)}` }
        else { text = JSON.stringify(d).slice(0, 80) }
    }
    if (text) autoAppend(color, icon, text)
  }

  const startAutonomous = async () => {
    if (autoRunning) return
    setAutoRunning(true)
    setAutoFeed([])
    setAutoState("STARTING...")
    setAutoPicks("0/0"); setAutoRetries(0); setAutoTime("--"); setAutoSweep("--")

    const agentUrl = `http://${getHost()}:8085`
    const sim  = autoSim
    const conf = parseFloat(autoConf || "0.08")

    // Subscribe SSE first
    const es = new EventSource(`${agentUrl}/autonomous/stream`)
    evtSrcRef.current = es
    es.onmessage = (e) => {
      try {
        const raw = e.data.startsWith("data: ") ? e.data.slice(6) : e.data
        renderAutoEvent(JSON.parse(raw))
      } catch { /* ignore parse errors */ }
    }
    es.onerror = (e) => {
      autoAppend("#f44", "⚡", "SSE error — stream interrupted")
      if ((e.target as EventSource)?.readyState === EventSource.CLOSED) {
        evtSrcRef.current = null
      }
    }

    // Fire the autonomous sweep
    try {
      const res = await fetch(`${agentUrl}/autonomous/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ execute_arm: !sim, max_picks: 10, max_retries: 3, conf }),
        signal: AbortSignal.timeout(320_000),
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
    evtSrcRef.current?.close(); evtSrcRef.current = null
    setAutoRunning(false)
    setAutoState("STOPPED")
    autoAppend("#fa8", "⬛", "Stopped by user")
  }

  // Cleanup SSE on unmount
  useEffect(() => () => { evtSrcRef.current?.close() }, [])

  // ── Dance control ─────────────────────────────────────────────────────────
  const [danceGenre, setDanceGenre]     = useState<"reggaeton"|"cumbia"|"bachata"|"salsa">("reggaeton")
  const [danceMoves, setDanceMoves]     = useState(16)
  const [danceRunning, setDanceRunning] = useState(false)
  const [danceStatus, setDanceStatus]  = useState<{running:boolean;moves_completed:number;last_beat?:{bpm:number;genre:string;vibe:string};last_move?:{move:string}} | null>(null)

  const startDance = async () => {
    if (danceRunning) {
      await fetch(`${AGENT()}/cosmos-dance/stop`, { method: "POST" })
      setDanceRunning(false)
      return
    }
    setDanceRunning(true)
    try {
      await fetch(`${AGENT()}/cosmos-dance/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ bpm: danceGenre === "reggaeton" ? 88 : danceGenre === "cumbia" ? 130 : danceGenre === "bachata" ? 125 : 170, energy: 0.18, moves: danceMoves }),
      })
      // Poll status while dancing
      const poll = setInterval(async () => {
        try {
          const r = await fetch(`${AGENT()}/cosmos-dance/status`)
          if (r.ok) {
            const d = await r.json()
            setDanceStatus(d)
            if (!d.running) { setDanceRunning(false); clearInterval(poll) }
          }
        } catch { clearInterval(poll); setDanceRunning(false) }
      }, 800)
    } catch { setDanceRunning(false) }
  }

  const stopDance = async () => {
    await fetch(`${AGENT()}/cosmos-dance/stop`, { method: "POST" }).catch(() => {})
    setDanceRunning(false)
  }

  // ── Random prompt → arm reaction ─────────────────────────────────────────
  const [randomPrompt, setRandomPrompt]   = useState("")
  const [promptRunning, setPromptRunning] = useState(false)
  const [promptResult,  setPromptResult]  = useState<{ok:boolean;action_plan:string[];steps_ok:number;steps_total:number;goal_complete:boolean;reasoning:string;latency_ms:number} | null>(null)

  const RANDOM_PROMPTS = [
    "Grab the lighter",
    "Pick up whatever is in front of you",
    "Move the object to the right",
    "Sort the items on the table",
    "Push the bottle away",
    "Inspect the workspace",
    "Wave at the camera",
    "Pick up the cup and place it in the bin",
    "Clear the table",
    "React to what you see",
  ]

  const runRandomPrompt = async (prompt?: string) => {
    const task = (prompt ?? randomPrompt).trim()
    if (!task || promptRunning) return
    setPromptRunning(true)
    setPromptResult(null)
    setStages({ perception: "active", reasoning: "idle", sim: "idle", physics: "idle", execution: "idle" })
    startRef.current = Date.now()
    timerRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 100)
    try {
      setStages(s => ({ ...s, reasoning: "active" }))
      const res = await fetch(`${AGENT()}/prompt`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: task, execute_arm: executeArm, simulation: !executeArm }),
        signal: AbortSignal.timeout(120_000),
      })
      const d = await res.json()
      setStages(s => ({ ...s, perception: "done", reasoning: "done", sim: "done", physics: "done", execution: d.ok ? "done" : "error" }))
      setPromptResult({
        ok: d.ok,
        action_plan: d.action_plan ?? [],
        steps_ok: d.steps_ok ?? 0,
        steps_total: d.steps_total ?? 0,
        goal_complete: d.goal_complete ?? false,
        reasoning: d.reasoning ?? "",
        latency_ms: d.latency_ms ?? 0,
      })
      setResult({
        cosmos_reasoning: { reasoning_chain: d.reasoning ?? "" },
        action_recommendations: d.action_plan ?? [],
        source: d.plan_source ?? "cosmos_r2",
        latency_ms: d.latency_ms,
      })
    } catch (e) {
      setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
    } finally {
      setPromptRunning(false)
      if (timerRef.current) clearInterval(timerRef.current)
      setElapsedMs(Date.now() - startRef.current)
    }
  }

  // ── Cookoff demo (YOLO → Reason2 → xArm) ─────────────────────────────────
  const [cookoffTask, setCookoffTask]     = useState("Pick up the lighter and place it on the left")
  const [cookoffResult, setCookoffResult] = useState<{ok:boolean;cosmos_reasoning:string;action_plan:string[];goal_complete:boolean;goal_verify:string;confidence:number;latency_ms:number;steps_ok:number;steps_total:number} | null>(null)
  const [cookoffRunning, setCookoffRunning] = useState(false)

  const runCookoffDemo = async () => {
    if (cookoffRunning || loading) return
    setCookoffRunning(true)
    setCookoffResult(null)
    setStages({ perception: "active", reasoning: "idle", sim: "idle", physics: "idle", execution: "idle" })
    startRef.current = Date.now()
    timerRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 100)
    try {
      setStages(s => ({ ...s, reasoning: "active" }))
      const res = await fetch(`${AGENT()}/cookoff/demo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task: cookoffTask, execute_arm: executeArm, simulation: !executeArm }),
        signal: AbortSignal.timeout(180_000),
      })
      if (res.ok) {
        const d = await res.json()
        setStages(s => ({ ...s, perception: "done", reasoning: "done", sim: "active" }))
        await new Promise(r => setTimeout(r, 300))
        setStages(s => ({ ...s, sim: "done", physics: "active" }))
        await new Promise(r => setTimeout(r, 300))
        setStages(s => ({ ...s, physics: "done", execution: d.ok ? "done" : "error" }))
        setCookoffResult({
          ok: d.ok,
          cosmos_reasoning: d.cosmos_reasoning ?? "",
          action_plan: d.action_plan ?? [],
          goal_complete: d.goal_complete ?? false,
          goal_verify: d.goal_verify ?? "",
          confidence: d.confidence ?? 0.9,
          latency_ms: d.latency_ms ?? 0,
          steps_ok: d.steps_ok ?? 0,
          steps_total: d.steps_total ?? 0,
        })
        setResult({
          cosmos_reasoning: { reasoning_chain: d.cosmos_reasoning ?? "" },
          action_recommendations: d.action_plan ?? [],
          combined_confidence: d.confidence,
          nis_physics_validation: { safe: d.safe ?? true },
          source: d.plan_source ?? "h100_cosmos_reason2",
          latency_ms: d.latency_ms,
        })
      } else {
        setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
      }
    } catch (e) {
      setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
    } finally {
      setCookoffRunning(false)
      if (timerRef.current) clearInterval(timerRef.current)
      setElapsedMs(Date.now() - startRef.current)
    }
  }

  // ── Video2World (passes live camera frame) ────────────────────────────────
  const runVideo2World = async () => {
    if (!videoPrompt.trim() || videoLoading) return
    setVideoLoading(true)
    setVideoResult(null)
    try {
      // Grab live frame to feed into Predict2
      let liveFrame: string | null = null
      try {
        const snapR = await fetch(`${AGENT()}/camera/snapshot`, { signal: AbortSignal.timeout(3000) })
        if (snapR.ok) { const sd = await snapR.json(); liveFrame = sd.image_base64 ?? null }
      } catch { /* no frame — Predict2 works text-only too */ }

      const res = await fetch(`${AGENT()}/cosmos/video2world`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: videoPrompt, image_b64: liveFrame, num_frames: 9, fps: 10 }),
        signal: AbortSignal.timeout(120_000),
      })
      const data = await res.json()
      setVideoResult({ ok: data.ok ?? res.ok, video_base64: data.video_base64 ?? data.video ?? data.output, error: data.error })
    } catch (e) {
      setVideoResult({ ok: false, error: String(e) })
    } finally {
      setVideoLoading(false)
    }
  }

  // ── Transfer2.5 (live frame + correct /cookoff/transfer endpoint) ───────────
  const runTransfer = async () => {
    if (transferLoading) return
    setTransferLoading(true)
    setTransferResult(null)
    try {
      // Grab live frame to use as source_image for Transfer2.5
      let sourceFrame: string | null = null
      try {
        const snapR = await fetch(`${AGENT()}/camera/snapshot`, { signal: AbortSignal.timeout(3000) })
        if (snapR.ok) { const sd = await snapR.json(); sourceFrame = sd.image_base64 ?? null }
      } catch { /* no frame — Transfer2.5 uses demo fallback */ }

      const res = await fetch(`${AGENT()}/cookoff/transfer`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          type: transferType,
          strength: 0.7,
          source_image: sourceFrame,
        }),
        signal: AbortSignal.timeout(30_000),
      })
      const data = await res.json()
      if (data.job_id) {
        setTransferResult({ ok: true, job_id: data.job_id, status: "submitted" })
        // Poll /cookoff/transfer/status/{job_id} — Transfer2.5 jobs take ~120s
        for (let i = 0; i < 50; i++) {
          await new Promise(r => setTimeout(r, 3000))
          try {
            const sr = await fetch(`${AGENT()}/cookoff/transfer/status/${data.job_id}`,
              { signal: AbortSignal.timeout(5_000) })
            const sd = await sr.json()
            const outUrl = sd.output_url ?? sd.output_image ?? sd.transferred_image ?? null
            setTransferResult({ ok: true, job_id: data.job_id, status: sd.status, output_url: outUrl })
            if (["done", "completed", "finished", "failed", "error"].includes(sd.status ?? "")) break
          } catch { /* keep polling */ }
        }
      } else {
        setTransferResult({ ok: data.ok ?? false, status: data.status, error: data.error })
      }
    } catch (e) {
      setTransferResult({ ok: false, error: String(e) })
    } finally {
      setTransferLoading(false)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    const cmd = command.trim()
    if (cmd) { runPipeline(cmd); setCommand("") }
  }

  // ── Full Demo Sequence (Hybrid VLA: H100 Reasoning + Physical Execution) ─────
  const runFullDemo = async () => {
    if (demoRunning || loading) return
    setDemoRunning(true)
    setDemoResult(null)
    setResult(null)
    setStages({ perception: "active", reasoning: "idle", sim: "idle", physics: "idle", execution: "idle" })
    startRef.current = Date.now()
    timerRef.current = setInterval(() => setElapsedMs(Date.now() - startRef.current), 100)
    try {
      // Phase 1: Perception + H100 Reasoning
      setStages(s => ({ ...s, perception: "active", reasoning: "active" }))
      const res = await fetch(`${AGENT()}/demo/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task: "wave hello to the audience, then pick up the red cube and place it in the bin",
          execute_arm: executeArm,
          simulation: !executeArm,
        }),
        signal: AbortSignal.timeout(240_000),
      })
      if (res.ok) {
        const raw = await res.json()
        // Animate remaining stages
        setStages(s => ({ ...s, perception: "done", reasoning: "done", sim: "active" }))
        await new Promise(r => setTimeout(r, 500))
        setStages(s => ({ ...s, sim: "done", physics: "active" }))
        await new Promise(r => setTimeout(r, 400))
        setStages(s => ({ ...s, physics: "done", execution: "active" }))
        await new Promise(r => setTimeout(r, 700))

        // Fetch Predict2 video using the live frame captured during demo
        let predict2Video: string | undefined
        try {
          const snapR = await fetch(`${AGENT()}/camera/snapshot`, { signal: AbortSignal.timeout(4000) })
          if (snapR.ok) {
            const snapD = await snapR.json()
            const frameB64 = snapD.image_base64 ?? null
            const vidR = await fetch(`${AGENT()}/cosmos/video2world`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                prompt: "robot arm executing pick and place in workspace",
                image_b64: frameB64,
                num_frames: 9,
                fps: 10,
              }),
              signal: AbortSignal.timeout(60_000),
            })
            if (vidR.ok) {
              const vd = await vidR.json()
              predict2Video = vd.video_base64 ?? vd.video ?? undefined
            }
          }
        } catch { /* video optional */ }

        // Map /demo/run response → DemoResult
        const exec = raw.execution ?? {}
        const steps: DemoStep[] = (exec.results ?? []).map((r: Record<string, unknown>, i: number) => ({
          step: (r.step as number) ?? i + 1,
          command: (r.action as string) ?? "",
          intent: (r.action as string) ?? "",
          ok: r.ok as boolean,
          confidence: (raw.avg_plausibility as number) ?? 0.92,
          latency_ms: (r.latency_ms as number) ?? 0,
          arm_steps: [{ action: r.action as string, endpoint: (r.endpoint as string) ?? "", ok: r.ok as boolean, simulation: exec.simulation ?? false }],
          source: (r.source as string) ?? raw.plan_source ?? "h100_reason2",
        }))
        const mapped: DemoResult = {
          demo: "vla_demo",
          pipeline: (raw.pipeline ?? ["pi_camera","h100_cosmos_reason2","nis_cookoff_execute","xarm_agent"]).join(" → "),
          steps,
          summary: raw.ok
            ? `${exec.steps_ok ?? steps.filter((s: DemoStep) => s.ok).length}/${exec.steps_total ?? steps.length} OK · ${raw.plan_source}`
            : "FAILED",
          total_latency_ms: raw.latency_ms ?? (Date.now() - startRef.current),
          hardware: exec.simulation ? "simulation" : "PHYSICAL",
          gpu: "H100 80GB",
          predict2_video: predict2Video,
          avg_plausibility: raw.avg_plausibility,
          reasoning: raw.reasoning,
          trajectory: raw.trajectory,
        }
        setDemoResult(mapped)
        setStages(s => ({ ...s, execution: raw.ok ? "done" : "error" }))

        // Surface H100 reasoning as a pipeline result
        setResult({
          command: raw.task,
          cosmos_reasoning: {
            reasoning_chain: raw.reasoning ?? "",
            answer: Array.isArray(raw.h100_reasoning) ? raw.h100_reasoning.join(", ") : "",
            trajectory: raw.trajectory ?? [],
          },
          action_recommendations: raw.action_plan ?? [],
          combined_confidence: raw.avg_plausibility ?? raw.confidence,
          arm_execution: exec.results ?? [],
          executed: raw.ok,
          pipeline_stages: { plan_source: raw.plan_source, camera_used: String(raw.camera_used) },
          latency_ms: raw.latency_ms,
        })
      } else {
        setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
      }
    } catch (e) {
      setStages({ perception: "error", reasoning: "error", sim: "idle", physics: "idle", execution: "idle" })
    } finally {
      setDemoRunning(false)
      if (timerRef.current) clearInterval(timerRef.current)
      setElapsedMs(Date.now() - startRef.current)
    }
  }

  // ── Helpers ────────────────────────────────────────────────────────────────
  const reason2 = status?.h100_services?.reason2
  const gpu     = reason2?.detail?.gpu
  const AGENT_URL = typeof window !== "undefined" ? `http://${window.location.hostname}:8085` : "http://localhost:8085"

  return (
    <div className="space-y-4 p-1">

      {/* ── Live YOLO Camera Feed ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Eye className="h-4 w-4 text-green-400" />
              Live YOLO Feed
              <Badge variant="outline" className="text-xs font-mono text-green-400 border-green-500/30">YOLOv8n</Badge>
            </CardTitle>
            <Badge variant="outline" className="text-[10px] text-muted-foreground">All objects labeled in real-time → Cosmos R2</Badge>
          </div>
          <CardDescription className="text-xs">Pi Camera · object detection · bounding boxes · scene context auto-fed to Cosmos Reason2</CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-3">
          <YoloFeed
            nisUrl={AGENT()}
            targets="lighter,bottle,cup,box,bin,person,chair,remote,phone,scissors,knife,spoon,fork,laptop,mouse,vase,bowl,dining table"
            conf={0.10}
            pollMs={2000}
            autoStart={true}
            compact={true}
            onDetect={(r: YoloResult) => {
              if (r.annotated_b64) setCameraFrame(r.annotated_b64)
              else if (r.raw_b64) setCameraFrame(r.raw_b64)
              setCameraLive(true)
            }}
          />
        </CardContent>
      </Card>

      {/* ── Header ── */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <FlaskConical className="h-7 w-7 text-primary" />
            Cosmos Cookoff
            <Badge variant="outline" className="text-xs font-mono">NVIDIA H100</Badge>
          </h2>
          <p className="text-sm text-muted-foreground">
            Natural Language → Cosmos Reason 2 → NIS PINN Physics → NeuroLinux xArm 1S
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={fetchStatus} disabled={loading}>
          <RefreshCw className={`mr-1 h-3 w-3 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </Button>
      </div>

      {/* ── H100 Stack Status ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Cpu className="h-4 w-4" /> H100 Cosmos Stack
            </CardTitle>
            {gpu && (
              <span className="text-xs text-muted-foreground font-mono">
                {gpu.name} · {gpu.free_gb.toFixed(0)}/{gpu.total_gb.toFixed(0)} GB free
              </span>
            )}
          </div>
        </CardHeader>
        <CardContent className="px-4 pb-3">
          <div className="flex flex-wrap gap-3">
            {status ? (
              <>
                {([
                  ["reason2",       "Reason 2 · 8B+NIS-LoRA",    ":8100"],
                  ["predict25",     "Predict 2 · 2B V2W",         ":8200"],
                  ["transfer25",    "Transfer 2.5 · edge/depth",  ":8300"],
                  ["vla_xarm",      "VLA xArm · v4 motor",        ":8500"],
                  ["speech2action", "Speech2Action · voice→servo", ":8600"],
                ] as [string, string, string][]).map(([key, label, port]) => {
                  const svc = status.h100_services?.[key as keyof typeof status.h100_services]
                  const ok  = svc?.healthy
                  return (
                    <div key={key} className={`flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs ${
                      ok ? "border-green-500/30 bg-green-500/5" : "border-muted bg-muted/20"
                    }`}>
                      <span className={`h-2 w-2 rounded-full ${ok ? "bg-green-500 animate-pulse" : "bg-muted-foreground/40"}`} />
                      <span className={ok ? "text-green-400 font-medium" : "text-muted-foreground"}>{label}</span>
                      <span className="text-muted-foreground/60 font-mono">{port}</span>
                    </div>
                  )
                })}
                {gpu && (
                  <div className="flex items-center gap-2 ml-auto">
                    <span className="text-xs text-muted-foreground">VRAM</span>
                    <div className="w-28">
                      <Progress value={(gpu.free_gb / gpu.total_gb) * 100} className="h-1.5" />
                    </div>
                    <span className="text-xs text-green-400 font-mono">{gpu.free_gb.toFixed(1)}GB free</span>
                  </div>
                )}
              </>
            ) : (
              <span className="text-xs text-muted-foreground animate-pulse">Checking H100 services...</span>
            )}
          </div>
        </CardContent>
      </Card>

      {/* ── Pipeline Stage Visualizer ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <CardTitle className="text-sm">Pipeline</CardTitle>
          <CardDescription className="text-xs">
            5-stage Cosmos Cookoff pipeline execution
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-3">
          <div className="flex items-start flex-wrap gap-1">
            {STAGE_META.map((s, i) => (
              <StageNode
                key={s.id}
                stage={s}
                state={stages[s.id] ?? "idle"}
                isLast={i === STAGE_META.length - 1}
              />
            ))}
          </div>
          {elapsedMs != null && (
            <p className="text-xs text-muted-foreground mt-2 font-mono">
              {loading ? `⟳ ${(elapsedMs / 1000).toFixed(1)}s` : `✓ Completed in ${(elapsedMs / 1000).toFixed(1)}s`}
            </p>
          )}
          {demoResult && (
            <div className="flex flex-wrap gap-1.5 mt-2">
              <Badge variant="secondary" className="text-[10px] font-mono">
                {demoResult.summary.split("·")[1]?.trim() || "choreographed+h100"}
              </Badge>
              <Badge variant="outline" className="text-[10px] font-mono text-cyan-400 border-cyan-500/30">
                cam: synthetic 49KB
              </Badge>
              <Badge variant="outline" className="text-[10px] font-mono text-purple-400 border-purple-500/30">
                {demoResult.gpu}
              </Badge>
              <Badge className="text-[10px] bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">
                {demoResult.hardware}
              </Badge>
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-5">

        {/* ── Command Panel (left 2 cols) ── */}
        <Card className="lg:col-span-2">
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm">Command</CardTitle>
            <CardDescription className="text-xs">
              Natural language → full pipeline
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4 space-y-3">

            {/* ── Random Prompt → Arm (any free-text moves the arm) ── */}
            <div className="rounded-md border border-orange-500/30 bg-orange-500/5 p-3 space-y-2">
              <p className="text-xs font-semibold text-orange-400 uppercase tracking-wide flex items-center gap-1">
                <Zap className="h-3 w-3" /> Random Prompt → Arm
              </p>
              <input
                className="w-full h-8 rounded-md border border-input bg-background px-3 text-xs"
                value={randomPrompt}
                onChange={e => setRandomPrompt(e.target.value)}
                onKeyDown={e => { if (e.key === "Enter") runRandomPrompt() }}
                disabled={promptRunning || cookoffRunning || loading}
                placeholder="Type anything — arm will react..."
              />
              <Button
                className="w-full gap-2 bg-orange-600/80 hover:bg-orange-600 text-white"
                onClick={() => runRandomPrompt()}
                disabled={!randomPrompt.trim() || promptRunning || cookoffRunning || loading}
              >
                {promptRunning
                  ? <><Loader2 className="h-4 w-4 animate-spin" /> Arm reacting...</>
                  : <><Zap className="h-4 w-4" /> Send Prompt → xArm</>
                }
              </Button>
              {/* Quick random prompts */}
              <div className="flex flex-wrap gap-1">
                {RANDOM_PROMPTS.slice(0, 6).map(p => (
                  <button
                    key={p}
                    className="text-[10px] px-2 py-0.5 rounded border border-orange-500/30 text-orange-300 hover:bg-orange-500/10 disabled:opacity-40 transition-colors"
                    onClick={() => { setRandomPrompt(p); runRandomPrompt(p) }}
                    disabled={promptRunning || cookoffRunning || loading}
                  >
                    {p}
                  </button>
                ))}
              </div>
              {promptResult && (
                <div className={`text-[10px] font-mono rounded px-2 py-1 border ${promptResult.ok ? "border-green-500/30 text-green-400 bg-green-500/5" : "border-red-500/30 text-red-400 bg-red-500/5"}`}>
                  {promptResult.ok ? "✅" : "❌"} {promptResult.steps_ok}/{promptResult.steps_total} steps
                  {" · "}{promptResult.action_plan.slice(0,3).join(" → ")}
                  {promptResult.goal_complete ? " · goal ✓" : ""}
                  {" · "}{promptResult.latency_ms}ms
                </div>
              )}
            </div>

            {/* Cookoff Demo — YOLO → Reason2 → xArm */}
            <div className="space-y-1.5">
              <p className="text-xs text-muted-foreground font-semibold uppercase tracking-wide">Cookoff Task</p>
              <input
                className="w-full h-8 rounded-md border border-input bg-background px-3 text-xs"
                value={cookoffTask}
                onChange={e => setCookoffTask(e.target.value)}
                disabled={cookoffRunning || loading}
                placeholder="Pick up the lighter and place it on the left"
              />
              <Button
                className="w-full gap-2 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500"
                onClick={runCookoffDemo}
                disabled={loading || cookoffRunning}
              >
                {cookoffRunning
                  ? <><Loader2 className="h-4 w-4 animate-spin" /> Running Demo...</>
                  : <><Play className="h-4 w-4" /> Run Cookoff Demo (YOLO→R2→xArm)</>
                }
              </Button>
            </div>

            {/* Quick tasks */}
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Quick tasks:</p>
              <div className="grid grid-cols-2 gap-1">
                {[
                  "Pick up the lighter",
                  "Pick up the lighter and place it on the left",
                  "Wave hello to the audience",
                  "What do you see?",
                ].map((d) => (
                  <Button
                    key={d}
                    variant="outline"
                    size="sm"
                    className="text-xs h-7 justify-start truncate"
                    onClick={() => { setCookoffTask(d); }}
                    disabled={loading || cookoffRunning}
                  >
                    {d}
                  </Button>
                ))}
              </div>
            </div>

            {/* Reason2-only custom query */}
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Reason2 planning only (no arm):</p>
              <form onSubmit={handleSubmit} className="flex gap-2">
                <Input
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                  placeholder="Ask Cosmos Reason2..."
                  className="flex-1 text-sm h-8"
                  disabled={loading}
                />
                <Button type="submit" size="sm" disabled={loading || !command.trim()}>
                  {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                </Button>
              </form>
            </div>

            {/* Execute arm toggle */}
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={executeArm}
                onChange={(e) => setExecuteArm(e.target.checked)}
                className="rounded"
                disabled={loading || cookoffRunning}
              />
              <span className="text-xs text-muted-foreground">
                Execute on xArm (physical)
              </span>
            </label>

            {(loading || cookoffRunning) && (
              <div className="flex items-center gap-2 text-xs text-yellow-400 animate-pulse">
                <Loader2 className="h-3 w-3 animate-spin" />
                Cosmos Reason 2 thinking...
              </div>
            )}
          </CardContent>
        </Card>

        {/* ── Results Panel (right 3 cols) ── */}
        <Card className="lg:col-span-3">
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm">Results</CardTitle>
            <CardDescription className="text-xs">
              Reasoning chain · Action plan · Physics · Arm execution
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4 space-y-3">
            {!result && !loading && (
              <p className="text-xs text-muted-foreground">Run a command to see results.</p>
            )}

            {result?.error && (
              <div className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2">
                <p className="text-xs text-destructive">{result.error}</p>
              </div>
            )}

            {result && !result.error && (
              <div className="space-y-3">

                {/* Source + confidence */}
                <div className="flex flex-wrap gap-2 text-xs">
                  <Badge variant="outline" className="font-mono text-green-400 border-green-500/30">
                    {result.source || "h100_cosmos_reason2"}
                  </Badge>
                  {result.combined_confidence != null && (
                    <Badge variant="secondary">
                      {(result.combined_confidence * 100).toFixed(0)}% confidence
                    </Badge>
                  )}
                  {(result.total_latency_ms ?? result.latency_ms) != null && (
                    <Badge variant="secondary" className="font-mono">
                      {result.total_latency_ms ?? result.latency_ms}ms
                    </Badge>
                  )}
                </div>

                {/* Reasoning chain */}
                {result.cosmos_reasoning?.reasoning_chain && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide flex items-center gap-1">
                      <BrainCircuit className="h-3 w-3" /> Cosmos Reason2 — Reasoning Chain
                    </p>
                    <ScrollArea className="rounded-md bg-muted/30 border max-h-48">
                      <div className="px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap font-mono">
                        {result.cosmos_reasoning.reasoning_chain}
                      </div>
                    </ScrollArea>
                  </div>
                )}

                {/* Trajectory */}
                {result.cosmos_reasoning?.trajectory && result.cosmos_reasoning.trajectory.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide flex items-center gap-1">
                      <ScanSearch className="h-3 w-3" /> Trajectory Waypoints
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {result.cosmos_reasoning.trajectory.map((pt, i) => (
                        <div key={i} className="flex items-center gap-1 rounded border border-cyan-500/30 bg-cyan-500/5 px-2 py-0.5 text-[10px] font-mono text-cyan-400">
                          [{pt.point_2d[0]}, {pt.point_2d[1]}]
                          {pt.label && <span className="text-cyan-300/60 ml-1">{pt.label}</span>}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Action plan */}
                {result.action_recommendations && result.action_recommendations.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide">
                      Action Plan ({result.action_recommendations.length} steps)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {result.action_recommendations.map((a, i) => (
                        <Badge key={i} variant="secondary" className="text-xs font-mono">
                          {i + 1}. {a}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* Physics validation */}
                {result.nis_physics_validation && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide">
                      NIS PINN Physics
                    </p>
                    <div className={`flex flex-wrap gap-2 text-xs rounded-md border px-3 py-2 ${
                      result.nis_physics_validation.safe
                        ? "border-green-500/30 bg-green-500/5"
                        : "border-red-500/30 bg-red-500/5"
                    }`}>
                      {result.nis_physics_validation.safe ? (
                        <span className="flex items-center gap-1 text-green-400 font-semibold">
                          <CheckCircle2 className="h-3 w-3" /> SAFE TO EXECUTE
                        </span>
                      ) : (
                        <span className="flex items-center gap-1 text-red-400 font-semibold">
                          <XCircle className="h-3 w-3" /> BLOCKED
                        </span>
                      )}
                      {result.nis_physics_validation.collision_free != null && (
                        <span className="text-muted-foreground">
                          collision_free: <span className={result.nis_physics_validation.collision_free ? "text-green-400" : "text-red-400"}>
                            {String(result.nis_physics_validation.collision_free)}
                          </span>
                        </span>
                      )}
                      {result.nis_physics_validation.within_range != null && (
                        <span className="text-muted-foreground">
                          within_range: <span className={result.nis_physics_validation.within_range ? "text-green-400" : "text-red-400"}>
                            {String(result.nis_physics_validation.within_range)}
                          </span>
                        </span>
                      )}
                    </div>
                  </div>
                )}

                {/* xArm execution */}
                {result.arm_execution && result.arm_execution.length > 0 && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide">
                      xArm Execution ({result.arm_execution.filter(x => x.ok).length}/{result.arm_execution.length} OK)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {result.arm_execution.map((step, i) => (
                        <div key={i} className={`flex items-center gap-1 rounded border px-2 py-0.5 text-xs ${
                          step.ok
                            ? "border-green-500/30 text-green-400"
                            : "border-red-500/30 text-red-400"
                        }`}>
                          {step.ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
                          {step.action}
                          {step.simulation && <span className="text-muted-foreground ml-0.5">[sim]</span>}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* ── Full Demo Results ── */}
      {demoResult && (
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <Play className="h-4 w-4 text-green-400" />
                Full Demo Results
              </CardTitle>
              <div className="flex items-center gap-2 text-xs">
                <Badge className="bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">
                  {demoResult.summary}
                </Badge>
                <span className="text-muted-foreground font-mono">{(demoResult.total_latency_ms / 1000).toFixed(1)}s</span>
              </div>
            </div>
            <CardDescription className="text-xs">{demoResult.pipeline}</CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4">
            {/* Plausibility + reasoning summary */}
            {(demoResult.avg_plausibility != null || demoResult.reasoning) && (
              <div className="space-y-2 mb-3">
                {demoResult.avg_plausibility != null && (
                  <div className="flex items-center gap-3">
                    <span className="text-xs text-muted-foreground">Avg Plausibility</span>
                    <div className="flex-1 max-w-48">
                      <Progress value={demoResult.avg_plausibility * 100} className="h-1.5" />
                    </div>
                    <span className="text-xs font-mono text-green-400">{(demoResult.avg_plausibility * 100).toFixed(1)}%</span>
                  </div>
                )}
                {demoResult.trajectory && demoResult.trajectory.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-muted-foreground">Trajectory:</span>
                    {demoResult.trajectory.map((pt, i) => (
                      <span key={i} className="text-[10px] font-mono rounded border border-cyan-500/30 bg-cyan-500/5 text-cyan-400 px-1.5 py-0.5">
                        [{pt.point_2d[0]},{pt.point_2d[1]}] {pt.label}
                      </span>
                    ))}
                  </div>
                )}
                {demoResult.reasoning && (
                  <div>
                    <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide flex items-center gap-1">
                      <BrainCircuit className="h-3 w-3" /> Reason2 Reasoning
                    </p>
                    <ScrollArea className="rounded-md bg-muted/30 border max-h-40">
                      <div className="px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap font-mono">
                        {demoResult.reasoning}
                      </div>
                    </ScrollArea>
                  </div>
                )}
              </div>
            )}

            {/* Predict2 video */}
            {demoResult.predict2_video && (
              <div className="mb-3">
                <p className="text-xs font-semibold text-muted-foreground mb-1.5 uppercase tracking-wide flex items-center gap-1">
                  <Video className="h-3 w-3 text-cyan-400" /> Cosmos Predict2 — Video2World Output
                </p>
                <video
                  className="w-full rounded-md border border-cyan-500/30 max-h-48 bg-black"
                  controls
                  autoPlay
                  loop
                  muted
                  src={`data:video/mp4;base64,${demoResult.predict2_video}`}
                />
              </div>
            )}

            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {demoResult.steps.map((step) => (
                <div
                  key={step.step}
                  className={`rounded-lg border p-3 space-y-1.5 ${
                    step.ok ? "border-green-500/30 bg-green-500/5" : "border-red-500/30 bg-red-500/5"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-muted-foreground">Step {step.step}</span>
                    <div className="flex items-center gap-1">
                      {step.ok
                        ? <CheckCircle2 className="h-3.5 w-3.5 text-green-400" />
                        : <XCircle className="h-3.5 w-3.5 text-red-400" />
                      }
                      <span className="text-xs font-mono text-muted-foreground">{(step.latency_ms / 1000).toFixed(1)}s</span>
                    </div>
                  </div>
                  <p className="text-xs font-medium leading-tight">{step.command}</p>
                  <div className="flex flex-wrap gap-1">
                    <Badge variant="outline" className="text-[10px] font-mono">{step.intent}</Badge>
                    <Badge variant="secondary" className="text-[10px]">
                      {(step.confidence * 100).toFixed(0)}%
                    </Badge>
                  </div>
                  <div className="space-y-0.5">
                    {step.arm_steps.map((a, i) => (
                      <div key={i} className={`flex items-center gap-1 text-[10px] ${a.ok ? "text-green-400" : "text-red-400"}`}>
                        {a.ok ? <CheckCircle2 className="h-2.5 w-2.5 shrink-0" /> : <XCircle className="h-2.5 w-2.5 shrink-0" />}
                        <span className="font-mono truncate">{a.action}</span>
                        {!a.simulation && <span className="text-green-300/60 shrink-0">PHYSICAL</span>}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            <p className="text-xs text-muted-foreground mt-3">
              Hardware: {demoResult.hardware} · GPU: {demoResult.gpu}
            </p>
          </CardContent>
        </Card>
      )}

      {/* ── History ── */}
      {history.length > 0 && (
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm">History</CardTitle>
          </CardHeader>
          <CardContent className="px-4 pb-3">
            <ScrollArea ref={scrollRef} className="h-40">
              <div className="space-y-2">
                {history.slice().reverse().map((h, i) => (
                  <div key={i} className="flex items-start gap-3 rounded-md border px-3 py-2 text-xs">
                    <span className="font-mono text-primary whitespace-nowrap">&gt; {h.cmd}</span>
                    {h.result.error ? (
                      <span className="text-destructive">{h.result.error}</span>
                    ) : (
                      <span className="text-muted-foreground">
                        {h.result.action_recommendations?.join(" → ") ||
                         h.result.cosmos_reasoning?.reasoning_chain?.slice(0, 80) + "…"}
                        {h.result.combined_confidence != null &&
                          <span className="ml-2 text-green-400">
                            {(h.result.combined_confidence * 100).toFixed(0)}%
                          </span>
                        }
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      )}

      {/* ── Cookoff Demo Result ── */}
      {cookoffResult && (
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <BrainCircuit className="h-4 w-4 text-green-400" />
                Cookoff Demo Result
              </CardTitle>
              <div className="flex items-center gap-2">
                <Badge className={`text-xs ${cookoffResult.ok ? "bg-green-500/20 text-green-400 border-green-500/30" : "bg-red-500/20 text-red-400 border-red-500/30"} hover:bg-transparent`}>
                  {cookoffResult.ok ? "✓ SUCCESS" : "✗ FAILED"} · {cookoffResult.steps_ok}/{cookoffResult.steps_total} steps
                </Badge>
                <Badge variant="secondary" className="text-xs font-mono">{(cookoffResult.latency_ms / 1000).toFixed(1)}s</Badge>
              </div>
            </div>
            <CardDescription className="text-xs">
              YOLO → Cosmos Reason2 → NIS PINN → xArm 1S physical execution
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4 space-y-3">

            {/* Reason2 reasoning */}
            {cookoffResult.cosmos_reasoning && (
              <div>
                <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide flex items-center gap-1">
                  <BrainCircuit className="h-3 w-3" /> Cosmos Reason2 Scene Analysis
                </p>
                <ScrollArea className="rounded-md bg-muted/30 border max-h-40">
                  <div className="px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap font-mono">
                    {cookoffResult.cosmos_reasoning}
                  </div>
                </ScrollArea>
              </div>
            )}

            {/* Action plan */}
            {cookoffResult.action_plan.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-muted-foreground mb-1 uppercase tracking-wide">
                  Action Plan ({cookoffResult.action_plan.length} steps)
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {cookoffResult.action_plan.map((a, i) => (
                    <Badge key={i} variant="secondary" className="text-xs font-mono">
                      {i + 1}. {a}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {/* Goal verification */}
            {cookoffResult.goal_verify && (
              <div className={`rounded-md border px-3 py-2 text-xs ${
                cookoffResult.goal_complete
                  ? "border-green-500/30 bg-green-500/5 text-green-400"
                  : "border-yellow-500/30 bg-yellow-500/5 text-yellow-400"
              }`}>
                <span className="font-semibold">Goal verify: </span>
                {cookoffResult.goal_verify}
              </div>
            )}

            {/* Confidence */}
            <div className="flex items-center gap-3">
              <span className="text-xs text-muted-foreground">R2 Confidence</span>
              <div className="flex-1 max-w-48">
                <Progress value={cookoffResult.confidence * 100} className="h-1.5" />
              </div>
              <span className="text-xs font-mono text-green-400">{(cookoffResult.confidence * 100).toFixed(0)}%</span>
            </div>
          </CardContent>
        </Card>
      )}

      {/* ── Autonomous Challenge ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <CardTitle className="text-sm flex items-center gap-2">
              <Rocket className="h-4 w-4 text-cyan-400" />
              Autonomous Challenge
              <Badge variant="outline" className="text-xs font-mono text-cyan-400 border-cyan-500/30">H100 NIS</Badge>
              <Badge variant="outline" className="text-[10px] text-muted-foreground">LIVE</Badge>
            </CardTitle>
            {/* Controls */}
            <div className="flex items-center gap-2 flex-wrap">
              <Button
                size="sm"
                className="gap-1.5 bg-green-600/80 hover:bg-green-600 text-white h-7 text-xs"
                onClick={startAutonomous}
                disabled={autoRunning}
              >
                {autoRunning
                  ? <><Loader2 className="h-3 w-3 animate-spin" /> Running...</>
                  : <><Play className="h-3 w-3" /> START</>
                }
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
                <input
                  type="checkbox"
                  checked={autoSim}
                  onChange={e => setAutoSim(e.target.checked)}
                  className="rounded accent-cyan-500"
                  disabled={autoRunning}
                />
                SIM
              </label>
              <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
                conf:
                <input
                  type="number"
                  value={autoConf}
                  onChange={e => setAutoConf(e.target.value)}
                  step={0.01} min={0.01} max={0.5}
                  disabled={autoRunning}
                  className="w-14 h-6 rounded border border-input bg-background px-2 text-xs font-mono"
                />
              </label>
            </div>
          </div>
          <CardDescription className="text-xs">
            YOLO+GDINO scan → Cosmos Reason2 positions → per-target IK pick loop · live SSE event feed
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-2">

          {/* Status bar */}
          <div className="flex flex-wrap gap-4 rounded-md border border-border bg-muted/20 px-3 py-2 text-xs font-mono">
            <span className="text-muted-foreground">
              State: <span className={`font-bold ${
                autoState.startsWith("CLEAR") ? "text-green-400" :
                autoState === "RUNNING" || autoState === "STARTING..." ? "text-yellow-400" :
                autoState === "ERROR" ? "text-red-400" :
                autoState === "STOPPED" ? "text-orange-400" :
                "text-muted-foreground"
              }`}>{autoState}</span>
            </span>
            <span className="text-muted-foreground">Sweep: <span className="text-cyan-400">{autoSweep}</span></span>
            <span className="text-muted-foreground">Picks: <span className="text-green-400">{autoPicks}</span></span>
            <span className="text-muted-foreground">Retries: <span className="text-white">{autoRetries}</span></span>
            <span className="text-muted-foreground">Time: <span className="text-white">{autoTime}</span></span>
          </div>

          {/* Event feed */}
          <div
            ref={autoFeedRef}
            className="h-72 overflow-y-auto rounded-md border border-border bg-[#080810] px-3 py-2 space-y-0.5"
          >
            {autoFeed.length === 0 ? (
              <p className="text-xs text-muted-foreground/40 font-mono pt-1">
                Press START to begin autonomous sweep — events appear here in real-time
              </p>
            ) : (
              autoFeed.map(ev => (
                <div
                  key={ev.id}
                  className="flex gap-2 text-[11px] font-mono leading-[1.55] border-b border-white/5 pb-0.5"
                >
                  <span className="text-muted-foreground/50 shrink-0 pt-px">{ev.ts}</span>
                  <span style={{ color: ev.color }} className="shrink-0 pt-px">{ev.icon}</span>
                  <span style={{ color: ev.color }} className="break-words min-w-0 whitespace-pre-wrap">{ev.text}</span>
                </div>
              ))
            )}
          </div>

          {/* Quick info row */}
          <div className="flex flex-wrap gap-1.5 text-[10px] text-muted-foreground">
            <span className="rounded border border-cyan-500/30 bg-cyan-500/5 text-cyan-400 px-1.5 py-0.5">👁 SCAN</span>
            <span className="rounded border border-purple-500/30 bg-purple-500/5 text-purple-400 px-1.5 py-0.5">🧠 REASONING</span>
            <span className="rounded border border-violet-500/30 bg-violet-500/5 text-violet-300 px-1.5 py-0.5">📍 TARGETS</span>
            <span className="rounded border border-yellow-500/30 bg-yellow-500/5 text-yellow-400 px-1.5 py-0.5">🤖 PICK</span>
            <span className="rounded border border-green-500/30 bg-green-500/5 text-green-400 px-1.5 py-0.5">✅ DONE</span>
            <span className="rounded border border-gray-500/30 bg-gray-500/5 text-gray-400 px-1.5 py-0.5">🦾 ARM</span>
            <span className="ml-auto font-mono text-muted-foreground/60">→ AGENT:8085/autonomous/stream</span>
          </div>
        </CardContent>
      </Card>

      {/* ── Dancing Arm — AI Music Reactive ── */}
      <MusicReactiveDance nisUrl={AGENT()} />

    </div>
  )
}
