"use client"

/**
 * YoloFeed — live YOLO object detection feed component.
 *
 * Polls NIS /yolo/detect every `pollMs` ms.
 * Shows annotated JPEG (bboxes drawn server-side) + detection badges.
 * Feeds the latest scene_context + annotated frame upstream via onDetect().
 */

import { useEffect, useRef, useState, useCallback } from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Eye, EyeOff, Loader2, RefreshCw, Zap } from "lucide-react"

export interface YoloDetection {
  label:  string
  conf:   number
  cx:     number
  cy:     number
  x1:     number; y1: number; x2: number; y2: number
  w:      number; h:  number
  pct_x:  number; pct_y: number
}

export interface YoloResult {
  ok:            boolean
  detections:    YoloDetection[]
  annotated_b64: string
  raw_b64:       string
  scene_context: string
  n:             number
  latency_ms:    number
  model:         string
  frame_w:       number
  frame_h:       number
  error?:        string
}

interface Props {
  nisUrl:       string               // e.g. "http://192.168.1.163:8000"
  targets?:     string               // comma-sep object hints
  conf?:        number               // detection confidence 0–1
  pollMs?:      number               // polling interval in ms (default 1500)
  autoStart?:   boolean
  compact?:     boolean              // compact layout for embedding in cards
  onDetect?:    (result: YoloResult) => void
  className?:   string
}

const CONF_DEFAULT    = 0.20
const POLL_DEFAULT    = 1500
const TARGETS_DEFAULT = "lighter,bottle,cup,box,bin,person,chair,remote,phone"

const LABEL_COLORS: Record<string, string> = {
  lighter:  "border-yellow-500/60 text-yellow-400 bg-yellow-500/10",
  bottle:   "border-blue-500/60   text-blue-400   bg-blue-500/10",
  cup:      "border-cyan-500/60   text-cyan-400   bg-cyan-500/10",
  person:   "border-red-500/60    text-red-400    bg-red-500/10",
  box:      "border-orange-500/60 text-orange-400 bg-orange-500/10",
  bin:      "border-stone-500/60  text-stone-400  bg-stone-500/10",
  chair:    "border-purple-500/60 text-purple-400 bg-purple-500/10",
  default:  "border-green-500/60  text-green-400  bg-green-500/10",
}

function labelColor(label: string) {
  return LABEL_COLORS[label.toLowerCase()] ?? LABEL_COLORS.default
}

export default function YoloFeed({
  nisUrl,
  targets   = TARGETS_DEFAULT,
  conf      = CONF_DEFAULT,
  pollMs    = POLL_DEFAULT,
  autoStart = false,
  compact   = false,
  onDetect,
  className = "",
}: Props) {
  const [running,    setRunning]    = useState(autoStart)
  const [result,     setResult]     = useState<YoloResult | null>(null)
  const [loading,    setLoading]    = useState(false)
  const [yoloReady,  setYoloReady]  = useState<boolean | null>(null)
  const [error,      setError]      = useState<string | null>(null)
  const intervalRef  = useRef<ReturnType<typeof setInterval> | null>(null)
  const abortRef     = useRef<AbortController | null>(null)

  // ── Check YOLO status on mount ────────────────────────────────────────────
  useEffect(() => {
    fetch(`${nisUrl}/yolo/status`, { signal: AbortSignal.timeout(5000) })
      .then(r => r.json())
      .then(d => setYoloReady(d.ready === true))
      .catch(() => setYoloReady(false))
  }, [nisUrl])

  // ── Poll detect ───────────────────────────────────────────────────────────
  const detect = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)
    try {
      const params = new URLSearchParams({
        targets: targets,
        conf:    String(conf),
      })
      const r = await fetch(`${nisUrl}/yolo/detect?${params}`, {
        signal: ctrl.signal,
      })
      if (!r.ok) throw new Error(`HTTP ${r.status}`)
      const d: YoloResult = await r.json()
      setResult(d)
      setError(null)
      onDetect?.(d)
    } catch (e: unknown) {
      if (e instanceof Error && e.name !== "AbortError") {
        setError(String(e))
      }
    } finally {
      setLoading(false)
    }
  }, [nisUrl, targets, conf, onDetect])

  // ── Start / stop polling ──────────────────────────────────────────────────
  useEffect(() => {
    if (running) {
      detect()
      intervalRef.current = setInterval(detect, pollMs)
    } else {
      if (intervalRef.current) clearInterval(intervalRef.current)
      if (abortRef.current)    abortRef.current.abort()
    }
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
      if (abortRef.current)    abortRef.current.abort()
    }
  }, [running, pollMs, detect])

  const toggle = () => setRunning(r => !r)

  const statusBadge = () => {
    if (yoloReady === null)  return <Badge variant="secondary" className="text-xs animate-pulse">Checking...</Badge>
    if (yoloReady === false) return <Badge variant="destructive" className="text-xs">YOLO not ready</Badge>
    if (running)             return <Badge className="text-xs bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">● LIVE</Badge>
    return                          <Badge variant="secondary" className="text-xs">Paused</Badge>
  }

  return (
    <div className={`space-y-2 ${className}`}>
      {/* ── Header row ─────────────────────────────────────────────────── */}
      <div className="flex items-center gap-2 flex-wrap">
        {statusBadge()}
        {result && (
          <span className="text-xs text-muted-foreground font-mono">
            {result.n} object{result.n !== 1 ? "s" : ""} · {result.latency_ms}ms · {result.model}
          </span>
        )}
        {loading && <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />}
        <div className="ml-auto flex gap-1">
          <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={detect} disabled={loading}>
            <RefreshCw className="h-3 w-3" />
          </Button>
          <Button
            size="sm"
            className={`h-7 px-3 text-xs gap-1 ${running ? "bg-red-600/80 hover:bg-red-600 text-white" : "bg-green-600/80 hover:bg-green-600 text-white"}`}
            onClick={toggle}
          >
            {running ? <><EyeOff className="h-3 w-3" /> Stop</> : <><Eye className="h-3 w-3" /> Start YOLO</>}
          </Button>
        </div>
      </div>

      {/* ── Annotated camera frame ─────────────────────────────────────── */}
      <div className={`relative rounded-lg overflow-hidden bg-black ${compact ? "aspect-video max-h-48" : "aspect-video"}`}>
        {result?.annotated_b64 ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`data:image/jpeg;base64,${result.annotated_b64}`}
            alt="YOLO annotated frame"
            className="w-full h-full object-contain"
          />
        ) : result?.raw_b64 ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`data:image/jpeg;base64,${result.raw_b64}`}
            alt="Camera frame"
            className="w-full h-full object-contain"
          />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-muted-foreground/40 gap-2">
            <Zap className="h-10 w-10" />
            <p className="text-xs">Press Start YOLO to begin detection</p>
          </div>
        )}

        {/* overlay: detection count HUD */}
        {running && result && (
          <div className="absolute bottom-2 left-2 right-2 flex items-center justify-between">
            <span className="text-[10px] bg-black/70 text-green-400 font-mono px-2 py-0.5 rounded">
              YOLOv8n · {result.n} obj{result.n !== 1 ? "s" : ""} · {result.frame_w}×{result.frame_h}
            </span>
            {loading && (
              <span className="text-[10px] bg-black/70 text-yellow-400 font-mono px-2 py-0.5 rounded animate-pulse">
                detecting...
              </span>
            )}
          </div>
        )}
      </div>

      {/* ── Error ─────────────────────────────────────────────────────── */}
      {error && (
        <p className="text-xs text-destructive font-mono truncate">{error}</p>
      )}

      {/* ── Detection list ─────────────────────────────────────────────── */}
      {result && result.detections.length > 0 && (
        <div className="space-y-1">
          <p className="text-[10px] text-muted-foreground uppercase tracking-wide font-semibold">
            Detections ({result.detections.length})
          </p>
          {compact ? (
            <div className="flex flex-wrap gap-1">
              {result.detections.slice(0, 8).map((d, i) => (
                <span
                  key={i}
                  className={`inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded border ${labelColor(d.label)}`}
                >
                  {d.label} {(d.conf * 100).toFixed(0)}%
                </span>
              ))}
              {result.detections.length > 8 && (
                <span className="text-[10px] text-muted-foreground">+{result.detections.length - 8} more</span>
              )}
            </div>
          ) : (
            <ScrollArea className="max-h-36">
              <div className="space-y-1">
                {result.detections.map((d, i) => (
                  <div key={i} className={`flex items-center justify-between px-2 py-1 rounded border text-xs ${labelColor(d.label)}`}>
                    <span className="font-semibold">{d.label}</span>
                    <span className="font-mono text-[10px] opacity-70">
                      [{d.cx},{d.cy}] {d.w}×{d.h}px
                    </span>
                    <span className="font-mono font-semibold">{(d.conf * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </div>
      )}

      {/* ── Scene context (for R2 grounding) ─────────────────────────── */}
      {!compact && result?.scene_context && result.detections.length > 0 && (
        <div className="rounded-md bg-muted/30 border px-2 py-1.5">
          <p className="text-[10px] text-muted-foreground uppercase tracking-wide mb-0.5">Scene context → Cosmos R2</p>
          <p className="text-[10px] font-mono text-green-400 leading-relaxed">{result.scene_context}</p>
        </div>
      )}
    </div>
  )
}
