"use client"

import { useState, useEffect, useRef } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Badge } from "@/components/ui/badge"
import { BrainCircuit, Send, RefreshCw, Cpu, Zap, ArrowRight } from "lucide-react"
import { API_CONFIG } from "@/config/api"

const getHost = () => typeof window !== 'undefined' ? window.location.hostname : 'localhost'
const COSMOS_BASE = (API_CONFIG as { COSMOS_API?: string }).COSMOS_API || `http://${getHost()}:8009`
const NIS_BASE = API_CONFIG.AI_API || `http://${getHost()}:8000`

interface StackStatus {
  reason: { url: string; available: boolean }
  predict: { url: string; available: boolean }
  transfer: { url: string; available: boolean }
}

interface ReasonResult {
  reasoning_chain?: string
  action_plan?: string[]
  confidence?: number
  mode?: string
  latency_ms?: number
  error?: string
}

export default function CosmosPage() {
  const [command, setCommand] = useState("")
  const [loading, setLoading] = useState(false)
  const [stackStatus, setStackStatus] = useState<{ mode: string; cosmos_stack: StackStatus } | null>(null)
  const [result, setResult] = useState<ReasonResult | null>(null)
  const [history, setHistory] = useState<{ cmd: string; result: ReasonResult }[]>([])
  const scrollRef = useRef<HTMLDivElement>(null)

  const suggestions = [
    "Pick up the red cube",
    "Place the cube in the green zone",
    "Wave hello",
    "Return home",
  ]

  useEffect(() => {
    fetchStatus()
  }, [])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" })
  }, [history])

  const fetchStatus = async () => {
    try {
      const r = await fetch(`${COSMOS_BASE}/status`)
      if (r.ok) {
        const data = await r.json()
        setStackStatus(data)
      } else {
        setStackStatus({ mode: "offline", cosmos_stack: { reason: { url: COSMOS_BASE, available: false }, predict: { url: "", available: false }, transfer: { url: "", available: false } } })
      }
    } catch {
      setStackStatus({ mode: "offline", cosmos_stack: { reason: { url: COSMOS_BASE, available: false }, predict: { url: "", available: false }, transfer: { url: "", available: false } } })
    }
  }

  const runReason = async (cmd: string) => {
    setLoading(true)
    setResult(null)
    try {
      let data: ReasonResult
      const r = await fetch(`${COSMOS_BASE}/reason`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: cmd, robot_state: {} }),
      })
      if (r.ok) {
        data = await r.json()
      } else {
        const cookoff = await fetch(`${NIS_BASE}/cookoff/robot-plan`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query: cmd, robot_state: {} }),
        })
        if (cookoff.ok) {
          const c = await cookoff.json()
          data = {
            reasoning_chain: c.cosmos_reasoning?.reasoning_chain || "",
            action_plan: c.action_recommendations || [],
            confidence: c.combined_confidence,
            mode: "nis",
          }
        } else {
          data = { error: "Cosmos agent and NIS Protocol unavailable" }
        }
      }
      setResult(data)
      setHistory((prev) => [...prev, { cmd, result: data }])
    } catch (e) {
      const err = { error: String(e) }
      setResult(err)
      setHistory((prev) => [...prev, { cmd, result: err }])
    } finally {
      setLoading(false)
    }
  }

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!command.trim() || loading) return
    runReason(command.trim())
    setCommand("")
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight flex items-center gap-2">
            <BrainCircuit className="h-8 w-8 text-primary" />
            Cosmos Cookoff
          </h2>
          <p className="text-muted-foreground">
            Natural language → Cosmos Reason 2 → NIS PINN Physics → xArm
          </p>
        </div>
        <Button variant="outline" onClick={fetchStatus}>
          <RefreshCw className="mr-2 h-4 w-4" />
          Refresh Status
        </Button>
      </div>

      {/* Stack Status */}
      {stackStatus && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Full Cosmos Stack (H100)</CardTitle>
            <CardDescription>Reason 2 (8100) • Predict 2.5 (8200) • Transfer 2.5 (8300)</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {["reason", "predict", "transfer"].map((k) => {
              const s = stackStatus.cosmos_stack?.[k as keyof StackStatus]
              return (
                <Badge key={k} variant={s?.available ? "default" : "secondary"} className="gap-1">
                  <span className={`h-2 w-2 rounded-full ${s?.available ? "bg-green-500" : "bg-muted-foreground"}`} />
                  {k}
                </Badge>
              )
            })}
            <Badge variant="outline">{stackStatus.mode}</Badge>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Command Input & Result */}
        <Card>
          <CardHeader>
            <CardTitle>Natural Language Command</CardTitle>
            <CardDescription>Type a command for the robot. Cosmos Reason 2 will generate an action plan.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleSubmit} className="flex gap-2">
              <Input
                value={command}
                onChange={(e) => setCommand(e.target.value)}
                placeholder="e.g. Pick up the red cube..."
                className="flex-1"
                disabled={loading}
              />
              <Button type="submit" disabled={loading}>
                <Send className="h-4 w-4" />
              </Button>
            </form>
            <div className="flex flex-wrap gap-2">
              {suggestions.map((s) => (
                <Button key={s} variant="outline" size="sm" onClick={() => runReason(s)} disabled={loading}>
                  {s}
                </Button>
              ))}
            </div>
            {loading && <p className="text-sm text-muted-foreground animate-pulse">Cosmos Reason 2 thinking...</p>}
            {result && (
              <div className="space-y-3 rounded-lg border p-4 bg-muted/30">
                {result.error ? (
                  <p className="text-destructive text-sm">{result.error}</p>
                ) : (
                  <>
                    {result.reasoning_chain && (
                      <div>
                        <p className="text-xs font-medium text-muted-foreground mb-1">Reasoning Chain</p>
                        <p className="text-sm">{result.reasoning_chain}</p>
                      </div>
                    )}
                    {result.action_plan && result.action_plan.length > 0 && (
                      <div>
                        <p className="text-xs font-medium text-muted-foreground mb-1">Action Plan</p>
                        <div className="flex flex-wrap gap-2">
                          {result.action_plan.map((a, i) => (
                            <Badge key={i} variant="secondary">{i + 1}. {a}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                    <div className="flex gap-4 text-xs text-muted-foreground">
                      {result.confidence != null && <span>Confidence: {(result.confidence * 100).toFixed(0)}%</span>}
                      {result.latency_ms != null && <span>Latency: {result.latency_ms.toFixed(0)}ms</span>}
                      {result.mode && <span>Mode: {result.mode}</span>}
                    </div>
                  </>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        {/* History */}
        <Card>
          <CardHeader>
            <CardTitle>Command History</CardTitle>
            <CardDescription>Recent Cosmos Reason 2 executions</CardDescription>
          </CardHeader>
          <CardContent>
            <ScrollArea ref={scrollRef} className="h-[300px]">
              <div className="space-y-3">
                {history.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No commands yet. Try one above.</p>
                ) : (
                  history.slice().reverse().map((h, i) => (
                    <div key={i} className="rounded border p-3 text-sm">
                      <p className="font-mono text-primary mb-1">&gt; {h.cmd}</p>
                      {h.result.error ? (
                        <p className="text-destructive text-xs">{h.result.error}</p>
                      ) : (
                        <p className="text-muted-foreground text-xs">
                          {h.result.action_plan?.join(" → ") || h.result.reasoning_chain?.slice(0, 80) + "..."}
                        </p>
                      )}
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
