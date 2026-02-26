"use client"

import { useState, useEffect, useCallback, useRef } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { ScrollArea } from "@/components/ui/scroll-area"
import {
  Bot, Home, Hand, Package, ArrowRight, ArrowLeft, ArrowUp,
  Search, Grip, RotateCcw, StopCircle, Loader2, CheckCircle2,
  XCircle, Activity, RefreshCw, Zap, BrainCircuit, ChevronDown, ChevronUp
} from "lucide-react"

const getHost = () => typeof window !== "undefined" ? window.location.hostname : "localhost"
const AGENT  = () => `http://${getHost()}:8085`
const NIS    = () => `http://${getHost()}:8000`

// Timeout-aware fetch — wave needs 25s, others 10s
async function fetchWithTimeout(url: string, opts: RequestInit, timeoutMs = 10_000) {
  const ctrl = new AbortController()
  const id = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    return await fetch(url, { ...opts, signal: ctrl.signal })
  } finally {
    clearTimeout(id)
  }
}

// ── Types ─────────────────────────────────────────────────────────────────────
interface ArmStatus {
  detected: boolean
  simulation: boolean
  port?: string
  error?: string
}

interface CommandResult {
  cmd: string
  endpoint: string
  ok: boolean
  simulation?: boolean
  error?: string
  ts: number
}

interface VLADemoResult {
  ok: boolean
  plan_source: string
  action_plan: string[]
  h100_reasoning: string[]
  reasoning: string
  steps_ok: number
  steps_total: number
  latency_ms: number
  error?: string
}

// ── Named positions ────────────────────────────────────────────────────────────
// All go to AGENT :8085 directly — NIS proxies are slower
// Valid named positions from NAMED_POSITIONS dict in neurolinux_agent.py:
// home, ready, park, reach_forward, reach_left, reach_right,
// pick_table, inspect, wave_up, wave_side, grip_open, grip_close
const POSITIONS = [
  { name: "home",          label: "Home",          icon: Home,        endpoint: "/arm/home",               color: "default",   timeoutMs: 10_000 },
  { name: "ready",         label: "Ready",         icon: Activity,    endpoint: "/arm/named/ready",         color: "secondary", timeoutMs: 10_000 },
  { name: "park",          label: "Park",          icon: ArrowUp,     endpoint: "/arm/named/park",          color: "secondary", timeoutMs: 10_000 },
  { name: "reach_forward", label: "Reach Fwd",     icon: ArrowRight,  endpoint: "/arm/named/reach_forward", color: "secondary", timeoutMs: 10_000 },
  { name: "reach_left",    label: "Reach Left",    icon: ArrowLeft,   endpoint: "/arm/named/reach_left",    color: "secondary", timeoutMs: 10_000 },
  { name: "reach_right",   label: "Reach Right",   icon: ArrowRight,  endpoint: "/arm/named/reach_right",   color: "secondary", timeoutMs: 10_000 },
  { name: "pick_table",    label: "Pick Table",    icon: Package,     endpoint: "/arm/named/pick_table",    color: "secondary", timeoutMs: 10_000 },
  { name: "inspect",       label: "Inspect",       icon: Search,      endpoint: "/arm/named/inspect",       color: "secondary", timeoutMs: 10_000 },
  { name: "grip_open",     label: "Grip Open",     icon: Grip,        endpoint: "/arm/gripper/open",        color: "outline",   timeoutMs: 8_000  },
  { name: "grip_close",    label: "Grip Close",    icon: Grip,        endpoint: "/arm/gripper/close",       color: "outline",   timeoutMs: 8_000  },
] as const

const SEQUENCES = [
  { name: "wave",          label: "Wave",          icon: Hand,        endpoint: "/arm/wave",               desc: "Full wave routine (async ~20s)",     timeoutMs: 25_000 },
  { name: "pick_and_place",label: "Pick & Place",  icon: Package,     endpoint: "/arm/pick_and_place",     desc: "Pick → transport → place → home",    timeoutMs: 30_000 },
  { name: "stop",          label: "STOP",          icon: StopCircle,  endpoint: "/arm/stop",               desc: "Emergency stop",                    timeoutMs: 5_000  },
] as const

// ── Arm Status Card ────────────────────────────────────────────────────────────
function ArmStatusCard({ status }: { status: ArmStatus | null }) {
  if (!status) return (
    <div className="flex items-center gap-2 text-xs text-muted-foreground animate-pulse">
      <Loader2 className="h-3 w-3 animate-spin" /> Checking arm...
    </div>
  )
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <span className={`h-2.5 w-2.5 rounded-full ${status.detected ? "bg-green-500" : "bg-red-500"}`} />
      <span className={status.detected ? "text-green-400 font-semibold" : "text-red-400 font-semibold"}>
        {status.detected ? "CONNECTED" : "DISCONNECTED"}
      </span>
      {status.simulation && (
        <Badge variant="secondary" className="text-xs">SIM MODE</Badge>
      )}
      {!status.simulation && status.detected && (
        <Badge className="text-xs bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">
          PHYSICAL
        </Badge>
      )}
      {status.port && (
        <span className="text-muted-foreground font-mono">{status.port}</span>
      )}
    </div>
  )
}

// ── Command Log Entry ──────────────────────────────────────────────────────────
function LogEntry({ item }: { item: CommandResult }) {
  const dt = new Date(item.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })
  return (
    <div className={`flex items-center gap-2 rounded-md border px-3 py-1.5 text-xs ${
      item.ok ? "border-green-500/20" : "border-red-500/20"
    }`}>
      {item.ok
        ? <CheckCircle2 className="h-3 w-3 text-green-400 shrink-0" />
        : <XCircle className="h-3 w-3 text-red-400 shrink-0" />
      }
      <span className="font-mono text-primary shrink-0">{item.cmd}</span>
      <span className="text-muted-foreground truncate">{item.endpoint}</span>
      {item.simulation && <Badge variant="secondary" className="text-[10px]">sim</Badge>}
      {item.error && <span className="text-destructive truncate">{item.error}</span>}
      <span className="text-muted-foreground/60 ml-auto shrink-0 font-mono">{dt}</span>
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function ArmPage() {
  const [armStatus, setArmStatus]     = useState<ArmStatus | null>(null)
  const [loading, setLoading]         = useState<string | null>(null)
  const [log, setLog]                 = useState<CommandResult[]>([])
  const [vlaResult, setVlaResult]     = useState<VLADemoResult | null>(null)
  const [vlaExpanded, setVlaExpanded] = useState(true)

  // Fetch arm status — agent /health returns xarm_simulation, xarm_port (flat keys)
  const fetchStatus = useCallback(async () => {
    try {
      const r = await fetchWithTimeout(`${AGENT()}/health`, {}, 5_000)
      if (r.ok) {
        const d = await r.json()
        // Agent returns flat: xarm_simulation, xarm_port, xarm_detected
        // OR nested: xarm.simulation, xarm.port
        const sim  = d?.xarm_simulation  ?? d?.xarm?.simulation  ?? true
        const port = d?.xarm_port        ?? d?.xarm?.port        ?? ""
        const det  = d?.xarm_detected    ?? d?.xarm?.detected    ?? !sim
        setArmStatus({ detected: det, simulation: sim, port })
      }
    } catch { /* offline */ }
  }, [])

  useEffect(() => {
    fetchStatus()
    const id = setInterval(fetchStatus, 8_000)
    return () => clearInterval(id)
  }, [fetchStatus])

  // Execute arm command — all go to AGENT :8085 directly
  const exec = useCallback(async (label: string, endpoint: string, timeoutMs = 10_000) => {
    if (loading) return
    setLoading(endpoint)
    try {
      const r = await fetchWithTimeout(`${AGENT()}${endpoint}`, { method: "POST" }, timeoutMs)
      const d = r.ok ? await r.json() : { ok: false, error: `HTTP ${r.status}` }
      const entry: CommandResult = {
        cmd:        label,
        endpoint,
        ok:         d?.ok ?? r.ok,
        simulation: d?.simulation ?? d?.xarm_simulation,
        error:      d?.error ?? (r.ok ? undefined : `HTTP ${r.status}`),
        ts:         Date.now(),
      }
      setLog(prev => [entry, ...prev].slice(0, 50))
      setTimeout(fetchStatus, 600)
    } catch (e) {
      const isTimeout = String(e).includes("abort")
      setLog(prev => [
        { cmd: label, endpoint, ok: false,
          error: isTimeout ? "timeout — command may still be running" : String(e),
          ts: Date.now() },
        ...prev,
      ].slice(0, 50))
    } finally {
      setLoading(null)
    }
  }, [loading, fetchStatus])

  return (
    <div className="space-y-4 p-1">

      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bot className="h-7 w-7 text-primary" />
            xArm Control
            <Badge variant="outline" className="text-xs font-mono">Hiwonder xArm 1S</Badge>
          </h2>
          <p className="text-sm text-muted-foreground">
            Direct control · LX-16A servo bus · /dev/ttyAMA10
          </p>
        </div>
        <div className="flex items-center gap-3">
          <ArmStatusCard status={armStatus} />
          <Button variant="outline" size="sm" onClick={fetchStatus}>
            <RefreshCw className="h-3 w-3" />
          </Button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">

        {/* Named Positions */}
        <Card className="lg:col-span-2">
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm flex items-center gap-2">
              <Zap className="h-4 w-4" /> Named Positions
            </CardTitle>
            <CardDescription className="text-xs">
              11 calibrated positions — instant move
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4">
            <div className="grid grid-cols-3 gap-2">
              {POSITIONS.map((p) => {
                const Icon = p.icon
                const busy = loading === p.endpoint
                return (
                  <Button
                    key={p.name}
                    variant={p.color as "default" | "secondary" | "outline"}
                    size="sm"
                    className="h-10 flex-col gap-0.5 text-xs"
                    onClick={() => exec(p.label, p.endpoint, p.timeoutMs)}
                    disabled={!!loading}
                  >
                    {busy
                      ? <Loader2 className="h-4 w-4 animate-spin" />
                      : <Icon className="h-4 w-4" />
                    }
                    {p.label}
                  </Button>
                )
              })}
            </div>
          </CardContent>
        </Card>

        {/* Sequences */}
        <Card>
          <CardHeader className="pb-2 pt-3 px-4">
            <CardTitle className="text-sm flex items-center gap-2">
              <Activity className="h-4 w-4" /> Sequences
            </CardTitle>
            <CardDescription className="text-xs">
              Multi-step arm routines
            </CardDescription>
          </CardHeader>
          <CardContent className="px-4 pb-4 space-y-2">
            {SEQUENCES.map((s) => {
              const Icon = s.icon
              const busy = loading === s.endpoint
              const isStop = s.name === "stop"
              return (
                <Button
                  key={s.name}
                  variant={isStop ? "destructive" : "default"}
                  size="sm"
                  className="w-full justify-start gap-2 h-12"
                  onClick={() => exec(s.label, s.endpoint, s.timeoutMs)}
                  disabled={!!loading && !isStop}
                >
                  {busy
                    ? <Loader2 className="h-4 w-4 animate-spin shrink-0" />
                    : <Icon className="h-4 w-4 shrink-0" />
                  }
                  <div className="text-left">
                    <div className="font-semibold text-xs">{s.label}</div>
                    <div className={`text-[10px] opacity-70`}>{s.desc}</div>
                  </div>
                </Button>
              )
            })}

            {/* Home shortcut always visible */}
            <Button
              variant="outline"
              size="sm"
              className="w-full justify-start gap-2 mt-2"
              onClick={() => exec("Home", "/arm/home", 10_000)}
              disabled={!!loading}
            >
              <RotateCcw className="h-4 w-4 shrink-0" />
              <span className="text-xs">Return Home</span>
            </Button>

            {/* VLA Demo — H100 Cosmos Reason2 + physical execution */}
            <Button
              variant="secondary"
              size="sm"
              className="w-full justify-start gap-2 mt-1 border border-primary/30"
              onClick={async () => {
                if (loading) return
                setLoading("/demo/run")
                setVlaResult(null)
                try {
                  const r = await fetchWithTimeout(
                    `${NIS()}/demo/run`,
                    { method: "POST", headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({
                        task: "wave hello to the audience, then pick up the red cube and place it in the bin",
                        execute_arm: true, simulation: false
                      }) },
                    240_000
                  )
                  const d = r.ok ? await r.json() : { ok: false, error: `HTTP ${r.status}` }
                  setVlaResult(d)
                  setVlaExpanded(true)
                  setLog(prev => [{
                    cmd: "VLA Demo", endpoint: "/demo/run",
                    ok: d?.ok ?? false, simulation: d?.execution?.simulation,
                    error: d?.error, ts: Date.now()
                  }, ...prev].slice(0, 50))
                  setTimeout(fetchStatus, 1000)
                } catch (e) {
                  const err = String(e)
                  setVlaResult({ ok: false, plan_source: "", action_plan: [], h100_reasoning: [],
                    reasoning: "", steps_ok: 0, steps_total: 0, latency_ms: 0, error: err })
                  setLog(prev => [{ cmd: "VLA Demo", endpoint: "/demo/run",
                    ok: false, error: err, ts: Date.now() }, ...prev].slice(0, 50))
                } finally { setLoading(null) }
              }}
              disabled={!!loading}
            >
              {loading === "/demo/run"
                ? <Loader2 className="h-4 w-4 shrink-0 animate-spin" />
                : <BrainCircuit className="h-4 w-4 shrink-0 text-primary" />}
              <div className="text-left">
                <div className="text-xs font-semibold">VLA Demo</div>
                <div className="text-[10px] opacity-70">H100 Reason2 → wave→inspect→pick→home</div>
              </div>
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* VLA Demo Result */}
      {vlaResult && (
        <Card className={`border ${vlaResult.ok ? "border-green-500/30" : "border-red-500/30"}`}>
          <CardHeader className="pb-2 pt-3 px-4">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm flex items-center gap-2">
                <BrainCircuit className="h-4 w-4 text-primary" />
                VLA Demo Result
                <Badge variant="outline" className={`text-xs ${vlaResult.ok ? "text-green-400 border-green-500/30" : "text-red-400 border-red-500/30"}`}>
                  {vlaResult.ok ? `${vlaResult.steps_ok}/${vlaResult.steps_total} OK` : "FAILED"}
                </Badge>
                {vlaResult.plan_source && (
                  <Badge variant="secondary" className="text-xs font-mono">{vlaResult.plan_source}</Badge>
                )}
                {vlaResult.latency_ms > 0 && (
                  <span className="text-xs text-muted-foreground font-mono">{(vlaResult.latency_ms/1000).toFixed(1)}s</span>
                )}
              </CardTitle>
              <Button variant="ghost" size="sm" className="h-6 w-6 p-0"
                onClick={() => setVlaExpanded(e => !e)}>
                {vlaExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              </Button>
            </div>
          </CardHeader>
          {vlaExpanded && (
            <CardContent className="px-4 pb-4 space-y-3">
              {vlaResult.error && (
                <p className="text-xs text-destructive font-mono">{vlaResult.error}</p>
              )}
              {vlaResult.action_plan?.length > 0 && (
                <div>
                  <p className="text-xs text-muted-foreground mb-1">Execution</p>
                  <div className="flex flex-wrap gap-1.5">
                    {vlaResult.action_plan.map((act, i) => (
                      <Badge key={i} className="text-xs bg-green-500/10 text-green-400 border-green-500/20">
                        {i+1}. {act}
                      </Badge>
                    ))}
                  </div>
                </div>
              )}
              {vlaResult.h100_reasoning?.length > 0 && (
                <div>
                  <p className="text-xs text-muted-foreground mb-1">H100 Actions Detected</p>
                  <div className="flex flex-wrap gap-1.5">
                    {vlaResult.h100_reasoning.map((act, i) => (
                      <Badge key={i} variant="secondary" className="text-xs font-mono">{act}</Badge>
                    ))}
                  </div>
                </div>
              )}
              {vlaResult.reasoning && (
                <div>
                  <p className="text-xs text-muted-foreground mb-1">H100 Reasoning</p>
                  <ScrollArea className="h-20">
                    <p className="text-xs text-muted-foreground font-mono leading-relaxed whitespace-pre-wrap">
                      {vlaResult.reasoning}
                    </p>
                  </ScrollArea>
                </div>
              )}
            </CardContent>
          )}
        </Card>
      )}

      {/* Command Log */}
      <Card>
        <CardHeader className="pb-2 pt-3 px-4">
          <div className="flex items-center justify-between">
            <CardTitle className="text-sm">Command Log</CardTitle>
            <Button
              variant="ghost"
              size="sm"
              className="h-6 text-xs text-muted-foreground"
              onClick={() => setLog([])}
              disabled={log.length === 0}
            >
              Clear
            </Button>
          </div>
        </CardHeader>
        <CardContent className="px-4 pb-4">
          {log.length === 0 ? (
            <p className="text-xs text-muted-foreground">No commands yet.</p>
          ) : (
            <ScrollArea className="h-48">
              <div className="space-y-1.5">
                {log.map((item, i) => (
                  <LogEntry key={i} item={item} />
                ))}
              </div>
            </ScrollArea>
          )}
        </CardContent>
      </Card>

    </div>
  )
}
