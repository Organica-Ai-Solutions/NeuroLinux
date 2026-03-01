"use client"

import { useState, useEffect, useRef, useCallback } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Progress } from "@/components/ui/progress"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Zap, Square, Play, BrainCircuit, Target, Shield, Activity,
  CheckCircle2, XCircle, Loader2, AlertTriangle, Eye, Mic,
  RefreshCw, Trash2, ChevronRight, Bot, Radio, Database, FlameKindling
} from "lucide-react"

const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
const NIS = () => `http://${getHost()}:8000`

// ── Types ─────────────────────────────────────────────────────────────────────
interface TaskEntry {
  id:          string
  description: string
  priority:    string
  source:      string
  status:      string
  ok?:         boolean
  latency_ms?: number
  created_at?: number
  result?:     Record<string, unknown>
}

interface WatchdogService {
  up:         boolean | null
  last_check: number | null
  failures:   number
  restarts:   number
}

interface NISContext {
  last_task:        { desc: string; ok: boolean; ts: number } | null
  last_goal:        string | null
  last_scene:       string | null
  tasks_lifetime:   number
  session_count:    number
  updated_at:       number | null
}

interface EngineStatus {
  running:        boolean
  queue:          TaskEntry[]
  goal:           { goal: string | null; completions: number; last_action: string | null; set_at: number | null }
  watchdog:       Record<string, WatchdogService>
  stats:          { tasks_completed: number; tasks_failed: number; events_received: number; started_at: number | null }
  recent_history: TaskEntry[]
  context:        NISContext | null
  uptime_s:       number
}

interface LiveEvent {
  type:    string
  data:    Record<string, unknown>
  ts:      number
}

const PRIORITY_COLOR: Record<string, string> = {
  critical: "text-red-400 border-red-500/40",
  high:     "text-orange-400 border-orange-500/40",
  normal:   "text-blue-400 border-blue-500/40",
  low:      "text-muted-foreground border-muted",
}

const SOURCE_ICON: Record<string, React.ReactNode> = {
  yolo_trigger:   <Eye className="h-3 w-3 text-cyan-400" />,
  voice_trigger:  <Mic className="h-3 w-3 text-purple-400" />,
  goal_loop:      <Target className="h-3 w-3 text-green-400" />,
  user:           <Bot className="h-3 w-3 text-blue-400" />,
  engine:         <BrainCircuit className="h-3 w-3 text-yellow-400" />,
  sensor_trigger: <Activity className="h-3 w-3 text-orange-400" />,
}

const QUICK_TASKS = [
  { label: "🏠 Home arm",        desc: "Move arm to home position",             priority: "normal" },
  { label: "🔍 Inspect scene",   desc: "Inspect the workspace and report",      priority: "normal" },
  { label: "🤏 Pick lighter",    desc: "Pick up the lighter and place it in the bin", priority: "high" },
  { label: "👋 Wave",            desc: "Wave the arm",                          priority: "low"    },
  { label: "🎵 Dance reggaeton", desc: "Dance to reggaeton music",              priority: "normal" },
  { label: "🎶 Dance cumbia",    desc: "Dance to cumbia music",                 priority: "normal" },
]

export default function AutonomyPage() {
  const [status,       setStatus]       = useState<EngineStatus | null>(null)
  const [loading,      setLoading]      = useState(false)
  const [taskInput,    setTaskInput]    = useState("")
  const [taskPriority, setTaskPriority] = useState("normal")
  const [taskRunning,  setTaskRunning]  = useState(false)
  const [goalInput,    setGoalInput]    = useState("")
  const [goalRunning,  setGoalRunning]  = useState(false)
  const [liveEvents,   setLiveEvents]   = useState<LiveEvent[]>([])
  const [sseConnected, setSseConnected] = useState(false)
  const [history,      setHistory]      = useState<TaskEntry[]>([])

  const pollRef   = useRef<ReturnType<typeof setInterval> | null>(null)
  const esRef     = useRef<EventSource | null>(null)
  const eventsRef = useRef<HTMLDivElement>(null)

  // ── Fetch status ────────────────────────────────────────────────────────────
  const fetchStatus = useCallback(async () => {
    try {
      const r = await fetch(`${NIS()}/autonomy/status`)
      if (r.ok) setStatus(await r.json())
    } catch { /* offline */ }
  }, [])

  const fetchHistory = useCallback(async () => {
    try {
      const r = await fetch(`${NIS()}/autonomy/history?limit=30`)
      if (r.ok) {
        const d = await r.json()
        setHistory(d.history || [])
      }
    } catch { /* offline */ }
  }, [])

  // ── SSE live events ─────────────────────────────────────────────────────────
  useEffect(() => {
    const connect = () => {
      if (esRef.current) esRef.current.close()
      const es = new EventSource(`${NIS()}/autonomy/stream`)
      esRef.current = es

      es.onopen = () => setSseConnected(true)
      es.onerror = () => { setSseConnected(false); setTimeout(connect, 5000) }

      const handleEvent = (type: string) => (e: MessageEvent) => {
        try {
          const data = JSON.parse(e.data)
          const event: LiveEvent = { type, data, ts: Date.now() }
          setLiveEvents(prev => [event, ...prev].slice(0, 60))
          // Trigger status refresh on important events
          if (["task_done","task_started","engine_started","engine_stopped",
               "service_down","service_up","goal_set"].includes(type)) {
            fetchStatus()
            if (type === "task_done") fetchHistory()
          }
        } catch { /* bad parse */ }
      }

      const eventTypes = ["connected","engine_started","engine_stopped","task_queued",
        "task_started","task_thinking","task_done","goal_set","service_down",
        "service_up","service_restarted","event_received"]
      eventTypes.forEach(t => es.addEventListener(t, handleEvent(t)))
    }
    connect()
    fetchStatus()
    fetchHistory()
    pollRef.current = setInterval(fetchStatus, 5000)
    return () => {
      esRef.current?.close()
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [fetchStatus, fetchHistory])

  // Auto-scroll events
  useEffect(() => {
    if (eventsRef.current) eventsRef.current.scrollTop = 0
  }, [liveEvents])

  // ── Actions ─────────────────────────────────────────────────────────────────
  const toggleEngine = async () => {
    setLoading(true)
    try {
      const action = status?.running ? "stop" : "start"
      await fetch(`${NIS()}/autonomy/${action}`, { method: "POST" })
      await fetchStatus()
    } finally { setLoading(false) }
  }

  const submitTask = async (desc?: string, pri?: string) => {
    const description = desc ?? taskInput.trim()
    if (!description) return
    setTaskRunning(true)
    try {
      await fetch(`${NIS()}/autonomy/task`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description, priority: pri ?? taskPriority, source: "user", execute_arm: true }),
      })
      setTaskInput("")
      await fetchStatus()
    } finally { setTaskRunning(false) }
  }

  const submitGoal = async () => {
    if (!goalInput.trim()) return
    setGoalRunning(true)
    try {
      await fetch(`${NIS()}/autonomy/goal`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ goal: goalInput.trim() }),
      })
      setGoalInput("")
      await fetchStatus()
    } finally { setGoalRunning(false) }
  }

  const clearGoal = async () => {
    await fetch(`${NIS()}/autonomy/goal`, { method: "DELETE" })
    await fetchStatus()
  }

  const activeQueue  = status?.queue.filter(t => t.status !== "done") ?? []
  const runningTasks = activeQueue.filter(t => t.status === "running")
  const queuedTasks  = activeQueue.filter(t => t.status === "queued")
  const isRunning    = status?.running ?? false

  return (
    <div className="p-4 space-y-4 max-w-6xl mx-auto">

      {/* ── Header ── */}
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Zap className="h-5 w-5 text-yellow-400" />
            NIS Autonomy Engine
          </h1>
          <p className="text-xs text-muted-foreground mt-0.5">
            Continuous self-directed operation · event-driven reactions · self-healing · goal pursuit
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge
            variant="outline"
            className={`text-xs font-mono ${sseConnected ? "text-green-400 border-green-500/30" : "text-muted-foreground"}`}
          >
            <Radio className="h-2.5 w-2.5 mr-1" />
            {sseConnected ? "LIVE" : "connecting…"}
          </Badge>
          <Button
            size="sm"
            disabled={loading}
            className={isRunning
              ? "bg-red-600/80 hover:bg-red-600 text-white gap-1"
              : "bg-green-600/80 hover:bg-green-600 text-white gap-1"}
            onClick={toggleEngine}
          >
            {loading
              ? <Loader2 className="h-4 w-4 animate-spin" />
              : isRunning
                ? <><Square className="h-3.5 w-3.5" /> Stop Engine</>
                : <><Play className="h-3.5 w-3.5" /> Start Engine</>
            }
          </Button>
          <Button size="sm" variant="outline" onClick={fetchStatus}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* ── Stats row ── */}
      {status && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Status",     value: isRunning ? "RUNNING" : "STOPPED",
              color: isRunning ? "text-green-400" : "text-muted-foreground" },
            { label: "Completed",  value: status.stats.tasks_completed, color: "text-blue-400" },
            { label: "Failed",     value: status.stats.tasks_failed,    color: "text-red-400" },
            { label: "Events",     value: status.stats.events_received, color: "text-cyan-400" },
          ].map(s => (
            <Card key={s.label} className="py-0">
              <CardContent className="px-3 py-2.5">
                <p className="text-[10px] text-muted-foreground uppercase tracking-wide">{s.label}</p>
                <p className={`text-lg font-mono font-bold ${s.color}`}>{s.value}</p>
                {s.label === "Status" && isRunning && (
                  <p className="text-[10px] text-muted-foreground">
                    {Math.floor(status.uptime_s / 60)}m {Math.floor(status.uptime_s % 60)}s
                  </p>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {/* ── Left column ── */}
        <div className="space-y-4">

          {/* Task injection */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <Bot className="h-4 w-4 text-blue-400" /> Inject Task
              </CardTitle>
              <CardDescription className="text-xs">
                Cosmos R2 plans it · xArm executes it · engine stays running
              </CardDescription>
            </CardHeader>
            <CardContent className="px-4 pb-4 space-y-3">
              <div className="flex gap-2">
                <Input
                  className="text-sm h-9"
                  placeholder="Pick up the red lighter and place it left…"
                  value={taskInput}
                  onChange={e => setTaskInput(e.target.value)}
                  onKeyDown={e => e.key === "Enter" && submitTask()}
                />
                <select
                  className="h-9 rounded-md border border-input bg-background px-2 text-xs shrink-0"
                  value={taskPriority}
                  onChange={e => setTaskPriority(e.target.value)}
                >
                  <option value="critical">🔴 Critical</option>
                  <option value="high">🟠 High</option>
                  <option value="normal">🔵 Normal</option>
                  <option value="low">⚪ Low</option>
                </select>
                <Button
                  size="sm" className="shrink-0 gap-1"
                  disabled={!taskInput.trim() || taskRunning}
                  onClick={() => submitTask()}
                >
                  {taskRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ChevronRight className="h-3.5 w-3.5" />}
                </Button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {QUICK_TASKS.map(qt => (
                  <Button
                    key={qt.label}
                    variant="outline"
                    size="sm"
                    className="text-xs h-7"
                    onClick={() => submitTask(qt.desc, qt.priority)}
                  >
                    {qt.label}
                  </Button>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Persistent Goal */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <Target className="h-4 w-4 text-green-400" /> Persistent Goal
              </CardTitle>
              <CardDescription className="text-xs">
                Engine pursues this autonomously — Cosmos R2 plans each step · survives restarts
              </CardDescription>
            </CardHeader>
            <CardContent className="px-4 pb-4 space-y-3">
              {status?.goal.goal ? (
                <div className="rounded-md border border-green-500/30 bg-green-500/5 px-3 py-2 space-y-1">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold text-green-400 flex items-center gap-1">
                      <Target className="h-3 w-3" /> Active Goal
                    </p>
                    <Button variant="ghost" size="sm" className="h-6 px-2 text-xs text-muted-foreground" onClick={clearGoal}>
                      <Trash2 className="h-3 w-3 mr-1" /> clear
                    </Button>
                  </div>
                  <p className="text-sm font-medium">{status.goal.goal}</p>
                  <div className="flex gap-4 text-[10px] text-muted-foreground">
                    <span>Steps done: <span className="text-green-400 font-mono">{status.goal.completions}</span></span>
                    {status.goal.last_action && (
                      <span>Last: <span className="text-cyan-400">{status.goal.last_action}</span></span>
                    )}
                  </div>
                </div>
              ) : (
                <div className="flex gap-2">
                  <Input
                    className="text-sm h-9"
                    placeholder="Keep the lighter in the bin at all times…"
                    value={goalInput}
                    onChange={e => setGoalInput(e.target.value)}
                    onKeyDown={e => e.key === "Enter" && submitGoal()}
                  />
                  <Button
                    size="sm" className="shrink-0 gap-1 bg-green-600/80 hover:bg-green-600 text-white"
                    disabled={!goalInput.trim() || goalRunning}
                    onClick={submitGoal}
                  >
                    {goalRunning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Target className="h-3.5 w-3.5" />}
                  </Button>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Watchdog */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <Shield className="h-4 w-4 text-yellow-400" /> Watchdog — Self-Healing
              </CardTitle>
              <CardDescription className="text-xs">
                Monitors all services · auto-restarts systemd units when down
              </CardDescription>
            </CardHeader>
            <CardContent className="px-4 pb-4">
              {status?.watchdog ? (
                <div className="space-y-1.5">
                  {Object.entries(status.watchdog).map(([name, svc]) => (
                    <div key={name} className="flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        {svc.up === null
                          ? <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
                          : svc.up
                            ? <CheckCircle2 className="h-3 w-3 text-green-400" />
                            : <XCircle className="h-3 w-3 text-red-400" />
                        }
                        <span className="font-mono">{name}</span>
                      </div>
                      <div className="flex items-center gap-3 text-muted-foreground">
                        {svc.failures > 0 && (
                          <span className="text-red-400">{svc.failures} fail{svc.failures !== 1 ? "s" : ""}</span>
                        )}
                        {svc.restarts > 0 && (
                          <span className="text-yellow-400">{svc.restarts} restart{svc.restarts !== 1 ? "s" : ""}</span>
                        )}
                        {svc.last_check && (
                          <span>{Math.round((Date.now()/1000) - svc.last_check)}s ago</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">No watchdog data yet.</p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* ── Right column ── */}
        <div className="space-y-4">

          {/* Task queue */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm flex items-center gap-2">
                  <Activity className="h-4 w-4 text-orange-400" /> Task Queue
                </CardTitle>
                <div className="flex gap-1.5">
                  {runningTasks.length > 0 && (
                    <Badge className="text-[10px] bg-orange-500/20 text-orange-400 border-orange-500/30 hover:bg-transparent animate-pulse">
                      {runningTasks.length} running
                    </Badge>
                  )}
                  {queuedTasks.length > 0 && (
                    <Badge variant="secondary" className="text-[10px]">
                      {queuedTasks.length} queued
                    </Badge>
                  )}
                </div>
              </div>
            </CardHeader>
            <CardContent className="px-4 pb-4">
              {activeQueue.length === 0 ? (
                <p className="text-xs text-muted-foreground">Queue empty — engine idle.</p>
              ) : (
                <div className="space-y-1.5">
                  {activeQueue.slice(0, 8).map(t => (
                    <div
                      key={t.id}
                      className={`rounded-md border px-3 py-2 text-xs space-y-0.5 ${
                        t.status === "running"
                          ? "border-orange-500/40 bg-orange-500/5"
                          : "border-muted bg-muted/10"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5 min-w-0">
                          {t.status === "running"
                            ? <Loader2 className="h-3 w-3 animate-spin text-orange-400 shrink-0" />
                            : <div className="h-1.5 w-1.5 rounded-full bg-muted-foreground shrink-0" />
                          }
                          <span className="font-medium truncate">{t.description}</span>
                        </div>
                        <div className="flex items-center gap-1 shrink-0">
                          {SOURCE_ICON[t.source] ?? <Bot className="h-3 w-3" />}
                          <Badge variant="outline" className={`text-[9px] ${PRIORITY_COLOR[t.priority] ?? ""}`}>
                            {t.priority}
                          </Badge>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Live event stream */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <Radio className="h-4 w-4 text-cyan-400" />
                Live Event Stream
                {sseConnected && (
                  <span className="h-1.5 w-1.5 rounded-full bg-green-400 animate-pulse" />
                )}
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-4">
              <ScrollArea className="h-52">
                <div ref={eventsRef} className="space-y-1">
                  {liveEvents.length === 0 ? (
                    <p className="text-xs text-muted-foreground">Waiting for events…</p>
                  ) : (
                    liveEvents.map((e, i) => (
                      <div key={i} className="flex items-start gap-2 text-[10px] font-mono">
                        <span className="text-muted-foreground shrink-0">
                          {new Date(e.ts).toLocaleTimeString("en", { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" })}
                        </span>
                        <span className={`shrink-0 ${
                          e.type.includes("down")    ? "text-red-400" :
                          e.type.includes("done")    ? (e.data.ok ? "text-green-400" : "text-red-400") :
                          e.type.includes("started") ? "text-yellow-400" :
                          e.type.includes("up")      ? "text-green-400" :
                          "text-cyan-400"
                        }`}>
                          {e.type}
                        </span>
                        <span className="text-muted-foreground truncate">
                          {e.data.description as string
                            ?? e.data.service as string
                            ?? e.data.goal as string
                            ?? e.data.plan as string
                            ?? e.data.event as string
                            ?? ""}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </ScrollArea>
            </CardContent>
          </Card>

          {/* Completed history */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-green-400" /> Recent History
              </CardTitle>
            </CardHeader>
            <CardContent className="px-4 pb-4">
              <ScrollArea className="h-48">
                {history.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No completed tasks yet.</p>
                ) : (
                  <div className="space-y-1.5">
                    {[...history].reverse().slice(0, 20).map((t, i) => (
                      <div key={i} className="flex items-center gap-2 text-xs">
                        {t.ok
                          ? <CheckCircle2 className="h-3 w-3 text-green-400 shrink-0" />
                          : <XCircle className="h-3 w-3 text-red-400 shrink-0" />
                        }
                        <span className="truncate flex-1">{t.description}</span>
                        <div className="flex items-center gap-1.5 shrink-0">
                          {SOURCE_ICON[t.source] ?? null}
                          {t.latency_ms != null && (
                            <span className="text-muted-foreground font-mono text-[10px]">
                              {(t.latency_ms / 1000).toFixed(1)}s
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </ScrollArea>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* ── Event Triggers panel ── */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <CardTitle className="text-sm flex items-center gap-2">
            <Zap className="h-4 w-4 text-pink-400" /> Manual Event Triggers
          </CardTitle>
          <CardDescription className="text-xs">
            Simulate events the engine reacts to — same as YOLO/voice/sensor firing in production
          </CardDescription>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          <div className="flex flex-wrap gap-2">
            {[
              { event: "yolo_detection", label: "🎯 YOLO: lighter detected",
                payload: { detections: [{ label: "lighter", conf: 0.82, cx: 320, cy: 240 }], scene: "lighter on table" } },
              { event: "voice_command",  label: "🎙️ Voice: pick up lighter",
                payload: { text: "Pick up the lighter" } },
              { event: "voice_command",  label: "🎙️ Voice: dance cumbia",
                payload: { text: "Dance cumbia" } },
              { event: "sensor_spike",   label: "⚡ Sensor spike",
                payload: { sensor: "proximity", value: 0.95 } },
            ].map(t => (
              <Button
                key={t.label}
                variant="outline"
                size="sm"
                className="text-xs h-8"
                onClick={async () => {
                  await fetch(`${NIS()}/autonomy/trigger`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ event: t.event, payload: t.payload }),
                  })
                  await fetchStatus()
                }}
              >
                {t.label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* ── NIS Context + Failure Memory row ── */}
      {status?.context && (
        <div className="grid gap-4 md:grid-cols-2">

          {/* Inter-session context */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <Database className="h-4 w-4 text-indigo-400" /> Inter-Session Memory
              </CardTitle>
              <CardDescription className="text-xs">
                Survives NIS restarts · feeds into every R2 plan
              </CardDescription>
            </CardHeader>
            <CardContent className="px-4 pb-4 space-y-2">
              <div className="grid grid-cols-2 gap-2">
                {[
                  { label: "Sessions",      value: status.context.session_count,   color: "text-indigo-400" },
                  { label: "Lifetime Tasks", value: status.context.tasks_lifetime, color: "text-blue-400"   },
                ].map(s => (
                  <div key={s.label} className="rounded border border-muted bg-muted/10 px-2.5 py-1.5">
                    <p className="text-[10px] text-muted-foreground uppercase tracking-wide">{s.label}</p>
                    <p className={`text-base font-mono font-bold ${s.color}`}>{s.value}</p>
                  </div>
                ))}
              </div>
              {status.context.last_task && (
                <div className="rounded border border-muted bg-muted/10 px-2.5 py-1.5 space-y-0.5">
                  <p className="text-[10px] text-muted-foreground uppercase tracking-wide">Last Task</p>
                  <div className="flex items-center gap-1.5">
                    {status.context.last_task.ok
                      ? <CheckCircle2 className="h-3 w-3 text-green-400 shrink-0" />
                      : <XCircle className="h-3 w-3 text-red-400 shrink-0" />
                    }
                    <span className="text-xs truncate">{status.context.last_task.desc}</span>
                  </div>
                </div>
              )}
              {status.context.last_scene && (
                <div className="rounded border border-muted bg-muted/10 px-2.5 py-1.5">
                  <p className="text-[10px] text-muted-foreground uppercase tracking-wide">Last Scene</p>
                  <p className="text-xs text-cyan-400 truncate">{status.context.last_scene}</p>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Failure memory */}
          <Card>
            <CardHeader className="pb-2 pt-3 px-4">
              <CardTitle className="text-sm flex items-center gap-2">
                <FlameKindling className="h-4 w-4 text-red-400" /> Failure Memory
              </CardTitle>
              <CardDescription className="text-xs">
                Last {status.stats.tasks_failed} failures · R2 avoids repeating these
              </CardDescription>
            </CardHeader>
            <CardContent className="px-4 pb-4">
              {status.stats.tasks_failed === 0 ? (
                <div className="flex items-center gap-2 text-xs text-green-400">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  No failures recorded
                </div>
              ) : (
                <div className="space-y-1.5">
                  {status.recent_history
                    .filter(t => !t.ok)
                    .slice(0, 6)
                    .map((t, i) => (
                      <div key={i} className="rounded border border-red-500/20 bg-red-500/5 px-2.5 py-1.5 text-xs">
                        <div className="flex items-center gap-1.5">
                          <XCircle className="h-3 w-3 text-red-400 shrink-0" />
                          <span className="truncate">{t.description}</span>
                        </div>
                        {t.result?.error != null && (() => {
                          const errMsg = String(t.result!.error)
                          return <p className="text-[10px] text-muted-foreground mt-0.5 pl-4 truncate">{errMsg}</p>
                        })()}
                      </div>
                    ))
                  }
                  <p className="text-[10px] text-muted-foreground pt-1">
                    {status.stats.tasks_failed} total failures · stored in failure_memory.json on Pi
                  </p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* ── Alert banner when NIS is down ── */}
      {!status && (
        <Card className="border-yellow-500/30 bg-yellow-500/5">
          <CardContent className="px-4 py-3 flex items-center gap-3">
            <AlertTriangle className="h-4 w-4 text-yellow-400 shrink-0" />
            <p className="text-xs text-yellow-400">
              Cannot reach NIS Protocol at {NIS()}. Start NIS with{" "}
              <code className="font-mono bg-muted px-1 rounded">sudo systemctl start nis-protocol</code>
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
