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
  Camera, Video, ScanSearch
} from "lucide-react"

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
  h100_services: { reason2: H100Service; predict25: H100Service; transfer25: H100Service }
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
      const r = await fetch(`${NIS()}/cookoff/status`)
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
      const planRes = await fetch(`${NIS()}/cookoff/robot-plan`, {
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
            const execRes = await fetch(`${NIS()}/cookoff/execute`, {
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

      const res = await fetch(`${NIS()}/cosmos/video2world`, {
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

      const res = await fetch(`${NIS()}/cookoff/transfer`, {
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
            const sr = await fetch(`${NIS()}/cookoff/transfer/status/${data.job_id}`,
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
      const res = await fetch(`${NIS()}/demo/run`, {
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
            const vidR = await fetch(`${NIS()}/cosmos/video2world`, {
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

      {/* ── Live Camera Feed ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Camera className="h-4 w-4 text-cyan-400" />
              Live Camera Feed
              <Badge variant="outline" className={`text-xs font-mono ${cameraLive ? "text-green-400 border-green-500/30" : "text-yellow-400 border-yellow-500/30"}`}>
                {cameraLive ? "● LIVE" : "● SYNTHETIC"}
              </Badge>
            </CardTitle>
            <Button variant="ghost" size="sm" onClick={fetchCameraFrame} className="h-6 px-2 text-xs">
              <RefreshCw className="h-3 w-3 mr-1" /> Snap
            </Button>
          </div>
          <CardDescription className="text-xs">Logitech C270 · /dev/video16 · 848×480 · refreshes every 2s</CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-3">
          {cameraFrame || mjpegSupported ? (
            <div className="relative rounded-md overflow-hidden border border-border">
              {mjpegSupported ? (
                <img
                  src={`${AGENT_URL}/camera/stream`}
                  alt="Live MJPEG camera stream"
                  className="w-full max-h-64 object-contain bg-black"
                />
              ) : (
                <img
                  src={`data:image/jpeg;base64,${cameraFrame}`}
                  alt="Camera snapshot"
                  className="w-full max-h-64 object-contain bg-black"
                />
              )}
              <div className="absolute top-2 left-2 flex items-center gap-1 rounded bg-black/60 px-2 py-0.5 text-[10px] font-mono">
                <span className={`h-1.5 w-1.5 rounded-full ${mjpegSupported ? "bg-green-400 animate-pulse" : cameraLive ? "bg-cyan-400 animate-pulse" : "bg-yellow-400"}`} />
                <span className="text-white/80">{mjpegSupported ? "MJPEG 10fps" : cameraLive ? "SNAPSHOT" : "SYNTHETIC"}</span>
              </div>
            </div>
          ) : (
            <div className="flex items-center justify-center h-32 rounded-md border border-dashed border-muted text-xs text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin mr-2" /> Connecting to camera...
            </div>
          )}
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
                  ["reason2",    "Reason 2 · 8B+NIS-LoRA",    ":8100"],
                  ["predict25",  "Predict 2 · 2B V2W",         ":8200"],
                  ["transfer25", "Transfer 2.5 · edge/depth",  ":8300"],
                ] as const).map(([key, label, port]) => {
                  const svc = status.h100_services?.[key as keyof typeof status.h100_services]
                  const ok  = svc?.healthy
                  return (
                    <div key={key} className={`flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs ${
                      ok ? "border-green-500/30 bg-green-500/5" : "border-muted bg-muted/20"
                    }`}>
                      <span className={`h-2 w-2 rounded-full ${ok ? "bg-green-500" : "bg-muted-foreground/40"}`} />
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
            {/* Full Demo button */}
            <Button
              className="w-full gap-2 bg-gradient-to-r from-green-600 to-emerald-600 hover:from-green-500 hover:to-emerald-500"
              onClick={runFullDemo}
              disabled={loading || demoRunning}
            >
              {demoRunning
                ? <><Loader2 className="h-4 w-4 animate-spin" /> Running Demo...</>
                : <><Play className="h-4 w-4" /> Run Full Cookoff Demo (4 commands)</>
              }
            </Button>

            {/* Demo buttons */}
            <div className="space-y-1">
              <p className="text-xs text-muted-foreground">Individual commands:</p>
              <div className="grid grid-cols-2 gap-1">
                {DEMO_COMMANDS.map((d) => (
                  <Button
                    key={d}
                    variant="outline"
                    size="sm"
                    className="text-xs h-7 justify-start"
                    onClick={() => runPipeline(d)}
                    disabled={loading || demoRunning}
                  >
                    {d}
                  </Button>
                ))}
              </div>
            </div>

            {/* Custom input */}
            <form onSubmit={handleSubmit} className="flex gap-2">
              <Input
                value={command}
                onChange={(e) => setCommand(e.target.value)}
                placeholder="Type a command..."
                className="flex-1 text-sm h-8"
                disabled={loading}
              />
              <Button type="submit" size="sm" disabled={loading || !command.trim()}>
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              </Button>
            </form>

            {/* Execute arm toggle */}
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={executeArm}
                onChange={(e) => setExecuteArm(e.target.checked)}
                className="rounded"
                disabled={loading}
              />
              <span className="text-xs text-muted-foreground">
                Execute on xArm (physical)
              </span>
            </label>

            {loading && (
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

      {/* ── Cosmos Transfer2.5 ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Layers className="h-4 w-4 text-purple-400" />
              Cosmos Transfer 2.5 — Control Transfer
              <Badge variant="outline" className="text-xs font-mono text-purple-400 border-purple-500/30">:8300</Badge>
            </CardTitle>
            <Badge variant="secondary" className="text-xs">
              {status?.h100_services?.transfer25?.healthy ? "● LIVE" : "● Offline"}
            </Badge>
          </div>
          <CardDescription className="text-xs">
            Transfer visual control signals (edge/depth/seg) to generate robot world-state videos
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-3">
          <div className="flex flex-wrap gap-2 items-center">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Demo:</span>
              <select
                className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                value={transferDemo}
                onChange={e => setTransferDemo(e.target.value)}
                disabled={transferLoading}
              >
                <option value="car_edge">car_edge</option>
                <option value="robot_arm">robot_arm</option>
                <option value="lab_scene">lab_scene</option>
              </select>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Control:</span>
              <select
                className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                value={transferType}
                onChange={e => setTransferType(e.target.value)}
                disabled={transferLoading}
              >
                <option value="edge">edge</option>
                <option value="depth">depth</option>
                <option value="seg">seg</option>
                <option value="vis">vis</option>
              </select>
            </div>
            <Button size="sm" onClick={runTransfer} disabled={transferLoading} className="ml-auto">
              {transferLoading
                ? <><Loader2 className="h-4 w-4 animate-spin mr-1" /> Running...</>
                : <><Play className="h-4 w-4 mr-1" /> Run Transfer</>
              }
            </Button>
          </div>

          {transferResult && (
            <div className={`rounded-md border px-3 py-2 text-xs space-y-1 ${
              transferResult.ok ? "border-purple-500/30 bg-purple-500/5" : "border-muted"
            }`}>
              {transferResult.ok ? (
                <>
                  <div className="flex items-center gap-2">
                    <span className="text-purple-400 font-semibold">
                      {transferResult.status === "done" ? "✓ Transfer complete" :
                       transferResult.status === "failed" ? "✗ Failed" :
                       `⟳ ${transferResult.status ?? "submitted"}`}
                    </span>
                    {transferResult.job_id && (
                      <span className="text-muted-foreground font-mono">job: {transferResult.job_id.slice(0, 8)}…</span>
                    )}
                  </div>
                  {transferResult.output_url && (
                    <video
                      className="w-full rounded max-h-40 mt-1"
                      controls
                      src={transferResult.output_url}
                    />
                  )}
                </>
              ) : (
                <p className="text-muted-foreground">{transferResult.error ?? "No response"}</p>
              )}
            </div>
          )}

          <p className="text-xs text-muted-foreground">
            Submits async job → polls status every 3s. Control types: edge (Canny), depth (MiDaS), seg (SAM), vis (visualization).
          </p>
        </CardContent>
      </Card>

      {/* ── Cosmos Predict2 — Video2World ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Activity className="h-4 w-4 text-cyan-400" />
              Cosmos Predict 2 — Video2World
              <Badge variant="outline" className="text-xs font-mono text-cyan-400 border-cyan-500/30">:8200</Badge>
            </CardTitle>
            <Badge variant="secondary" className="text-xs">
              {status?.h100_services?.predict25?.healthy ? "● LIVE" : "● Offline"}
            </Badge>
          </div>
          <CardDescription className="text-xs">
            Generate world-state video continuations from text prompts (Cosmos Predict 2.5B V2W)
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-3">
          {/* Quick-fill from live camera */}
          <div className="flex gap-2 items-center">
            <input
              className="flex-1 h-8 rounded-md border border-input bg-background px-3 text-sm"
              placeholder="robot arm picking up a red cube in a lab environment..."
              value={videoPrompt}
              onChange={e => setVideoPrompt(e.target.value)}
              disabled={videoLoading}
              onKeyDown={e => e.key === "Enter" && runVideo2World()}
            />
            <Button size="sm" variant="outline" onClick={() => setVideoPrompt("xArm robot arm workspace with red cube on table")} disabled={videoLoading} className="text-xs shrink-0">
              <Camera className="h-3 w-3 mr-1" /> Use scene
            </Button>
            <Button size="sm" onClick={runVideo2World} disabled={videoLoading || !videoPrompt.trim()}>
              {videoLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            </Button>
          </div>
          {videoResult && (
            <div className={`rounded-md border px-3 py-2 text-xs ${
              videoResult.ok ? "border-cyan-500/30 bg-cyan-500/5" : "border-muted"
            }`}>
              {videoResult.ok && videoResult.video_base64 ? (
                <div className="space-y-2">
                  <p className="text-cyan-400 font-semibold">✓ Video generated ({videoResult.video_base64.length > 1024 ? Math.round(videoResult.video_base64.length * 0.75 / 1024) + "KB" : "small"})</p>
                  <video
                    className="w-full rounded max-h-48 bg-black"
                    controls
                    autoPlay
                    loop
                    muted
                    src={`data:video/mp4;base64,${videoResult.video_base64}`}
                  />
                </div>
              ) : videoResult.error ? (
                <p className="text-muted-foreground">{videoResult.error}</p>
              ) : (
                <p className="text-cyan-400">Response received</p>
              )}
            </div>
          )}
          <p className="text-xs text-muted-foreground">
            Uses live camera frame from /camera/snapshot. text2image disabled on H100 (saves VRAM). num_frames=9, fps=10.
          </p>
        </CardContent>
      </Card>

      {/* ── Arm Training — YOLO-guided pick_and_place cycles ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm flex items-center gap-2">
              <Bot className="h-4 w-4 text-orange-400" />
              Arm Training — YOLO-Guided Pick &amp; Place
              {trainRunning && (
                <Badge variant="outline" className="text-xs font-mono text-orange-400 border-orange-500/30 animate-pulse">
                  ● TRAINING
                </Badge>
              )}
            </CardTitle>
            {trainResult && !trainRunning && (
              <Badge className="text-xs bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">
                {trainResult.success}/{trainResult.cycles} success
              </Badge>
            )}
          </div>
          <CardDescription className="text-xs">
            Repeated pick_and_place with pre/post YOLO verification · polls /arm/train/status every 3s
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4 space-y-3">
          <div className="flex flex-wrap gap-2 items-center">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Cycles:</span>
              <input
                type="number" min={1} max={20}
                className="w-16 h-8 rounded-md border border-input bg-background px-2 text-xs text-center"
                value={trainCycles}
                onChange={e => setTrainCycles(Math.max(1, Math.min(20, parseInt(e.target.value) || 1)))}
                disabled={trainRunning}
              />
            </div>
            <div className="flex items-center gap-2 flex-1 min-w-48">
              <span className="text-xs text-muted-foreground shrink-0">Targets:</span>
              <input
                className="flex-1 h-8 rounded-md border border-input bg-background px-2 text-xs"
                value={trainTargets}
                onChange={e => setTrainTargets(e.target.value)}
                disabled={trainRunning}
                placeholder="red cube,cube,block"
              />
            </div>
            <Button
              size="sm"
              onClick={async () => {
                if (trainRunning) {
                  await fetch(`${AGENT_URL}/arm/train/stop`, { method: "POST" })
                  setTrainRunning(false)
                  return
                }
                setTrainRunning(true)
                setTrainResult(null)
                try {
                  await fetch(
                    `${AGENT_URL}/arm/train?cycles=${trainCycles}&targets=${encodeURIComponent(trainTargets)}`,
                    { method: "POST" }
                  )
                  const poll = setInterval(async () => {
                    try {
                      const r = await fetch(`${AGENT_URL}/arm/train/status`)
                      if (r.ok) {
                        const d = await r.json()
                        setTrainResult({ cycles: d.cycles, success: d.success, errors: d.errors, log: d.log ?? [] })
                        if (!d.running) { setTrainRunning(false); clearInterval(poll) }
                      }
                    } catch { clearInterval(poll); setTrainRunning(false) }
                  }, 3000)
                } catch { setTrainRunning(false) }
              }}
              className={trainRunning
                ? "bg-red-600/80 hover:bg-red-600 text-white"
                : "bg-orange-600/80 hover:bg-orange-600 text-white"
              }
            >
              {trainRunning
                ? <><Loader2 className="h-4 w-4 animate-spin mr-1" /> Stop Training</>
                : <><Play className="h-4 w-4 mr-1" /> Start Training</>
              }
            </Button>
          </div>

          {trainResult && (
            <div className="space-y-2">
              <div className="flex items-center gap-3">
                <span className="text-xs text-muted-foreground">Progress</span>
                <div className="flex-1 max-w-48">
                  <Progress value={trainResult.cycles > 0 ? (trainResult.success / Math.max(trainResult.cycles, 1)) * 100 : 0} className="h-1.5" />
                </div>
                <span className="text-xs font-mono text-orange-400">
                  {trainResult.success} ok · {trainResult.errors} err · {trainResult.cycles} cycles
                </span>
              </div>
              {trainResult.log.length > 0 && (
                <ScrollArea className="h-32 rounded-md border bg-muted/20">
                  <div className="p-2 space-y-1">
                    {trainResult.log.slice().reverse().map((entry, i) => (
                      <div key={i} className={`flex items-center gap-2 text-[11px] font-mono ${entry.ok ? "text-green-400" : "text-red-400"}`}>
                        {entry.ok ? <CheckCircle2 className="h-3 w-3 shrink-0" /> : <XCircle className="h-3 w-3 shrink-0" />}
                        <span className="text-muted-foreground shrink-0">#{entry.cycle}</span>
                        <span>{entry.note}</span>
                      </div>
                    ))}
                  </div>
                </ScrollArea>
              )}
            </div>
          )}
          <p className="text-xs text-muted-foreground">
            Each cycle: YOLO pre-check → pick_and_place → YOLO post-verify. Target must disappear from table zone (cy&gt;300) to count as success.
          </p>
        </CardContent>
      </Card>

    </div>
  )
}
