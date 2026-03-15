"use client"

/**
 * YoloFeed — live YOLO object detection feed component.
 *
 * Polls NIS /yolo/detect every `pollMs` ms.
 * Shows annotated JPEG (bboxes drawn server-side) + detection badges.
 * Handles color-prefixed labels: "blue_lighter", "yellow_cup", etc.
 * Feeds latest scene_context + annotated frame upstream via onDetect().
 */

import { useEffect, useRef, useState, useCallback } from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Eye, EyeOff, Loader2, RefreshCw, Zap } from "lucide-react"

export interface YoloDetection {
  label:  string
  color?: string          // from _classify_bbox_color: "blue"|"yellow"|"red"|...
  conf:   number
  cx:     number
  cy:     number
  x1:     number; y1: number; x2: number; y2: number
  w:      number; h:  number
  pct_x:  number; pct_y: number
  track_id?: number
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
  nisUrl:       string               // NIS Protocol URL e.g. "http://192.168.1.163:8000"
  targets?:     string               // comma-sep object hints
  conf?:        number               // detection confidence 0–1
  pollMs?:      number               // polling interval in ms (default 1500)
  autoStart?:   boolean
  compact?:     boolean              // compact layout for embedding in cards
  onDetect?:    (result: YoloResult) => void
  className?:   string
}

const CONF_DEFAULT    = 0.10
const POLL_DEFAULT    = 1500
const TARGETS_DEFAULT = "lighter,bottle,cup,box,bin,person,chair,remote,phone,vase,bowl"

// Base label → badge style
const BASE_COLORS: Record<string, string> = {
  lighter:  "border-yellow-500/60 text-yellow-400 bg-yellow-500/10",
  bottle:   "border-yellow-500/60 text-yellow-400 bg-yellow-500/10",
  cup:      "border-cyan-500/60   text-cyan-400   bg-cyan-500/10",
  person:   "border-red-500/60    text-red-400    bg-red-500/10",
  box:      "border-orange-500/60 text-orange-400 bg-orange-500/10",
  bin:      "border-stone-500/60  text-stone-400  bg-stone-500/10",
  bowl:     "border-stone-500/60  text-stone-400  bg-stone-500/10",
  chair:    "border-purple-500/60 text-purple-400 bg-purple-500/10",
  default:  "border-green-500/60  text-green-400  bg-green-500/10",
}

// Color prefix → badge style (handles "blue_lighter", "yellow_cup", etc.)
const COLOR_PREFIX: Record<string, string> = {
  blue:   "border-blue-500/60    text-blue-400    bg-blue-500/10",
  red:    "border-red-500/60     text-red-400     bg-red-500/10",
  green:  "border-green-500/60   text-green-400   bg-green-500/10",
  yellow: "border-yellow-500/60  text-yellow-400  bg-yellow-500/10",
  orange: "border-orange-500/60  text-orange-400  bg-orange-500/10",
  purple: "border-purple-500/60  text-purple-400  bg-purple-500/10",
  white:  "border-slate-300/60   text-slate-300   bg-slate-300/10",
  black:  "border-slate-600/60   text-slate-500   bg-slate-600/10",
  cyan:   "border-cyan-500/60    text-cyan-400    bg-cyan-500/10",
  pink:   "border-pink-500/60    text-pink-400    bg-pink-500/10",
}

function labelStyle(label: string, colorField?: string): string {
  const l = label.toLowerCase()
  // Direct match
  if (BASE_COLORS[l]) return BASE_COLORS[l]
  // Color field from server-side classification
  if (colorField && COLOR_PREFIX[colorField]) return COLOR_PREFIX[colorField]
  // Color-prefixed label: "blue_lighter", "yellow_cup"
  const prefixMatch = l.match(/^(blue|red|green|yellow|orange|purple|white|black|cyan|pink)_/)
  if (prefixMatch) return COLOR_PREFIX[prefixMatch[1]] ?? BASE_COLORS.default
  // Base noun after prefix
  const base = l.split("_").pop() ?? l
  return BASE_COLORS[base] ?? BASE_COLORS.default
}

/** Display label: show color dot + stripped noun for readability */
function displayLabel(label: string): string {
  const prefixMatch = label.match(/^(blue|red|green|yellow|orange|purple|white|black|cyan|pink)_(.*)/i)
  if (prefixMatch) return `${prefixMatch[1][0].toUpperCase()}${prefixMatch[1].slice(1)} ${prefixMatch[2]}`
  return label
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
  const [running,   setRunning]   = useState(autoStart)
  const [result,    setResult]    = useState<YoloResult | null>(null)
  const [loading,   setLoading]   = useState(false)
  const [yoloReady, setYoloReady] = useState<boolean | null>(null)
  const [error,     setError]     = useState<string | null>(null)
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const abortRef    = useRef<AbortController | null>(null)

  // Poll YOLO status until ready
  useEffect(() => {
    let cancelled = false
    const poll = async () => {
      while (!cancelled) {
        try {
          const r = await fetch(`${nisUrl}/yolo/status`, { signal: AbortSignal.timeout(6000) })
          const d = await r.json()
          if (d.ready === true) { setYoloReady(true); return }
        } catch {}
        await new Promise(res => setTimeout(res, 4000))
      }
    }
    poll()
    return () => { cancelled = true }
  }, [nisUrl])

  const detect = useCallback(async () => {
    if (abortRef.current) abortRef.current.abort()
    const ctrl = new AbortController()
    abortRef.current = ctrl
    setLoading(true)
    try {
      const params = new URLSearchParams({ targets, conf: String(conf) })
      const r = await fetch(`${nisUrl}/yolo/detect?${params}`, { signal: ctrl.signal })
      if (!r.ok) throw new Error(`HTTP ${r.status}`)
      const d: YoloResult = await r.json()
      setResult(d)
      setError(null)
      onDetect?.(d)
    } catch (e: unknown) {
      if (e instanceof Error && e.name !== "AbortError") setError(String(e))
    } finally {
      setLoading(false)
    }
  }, [nisUrl, targets, conf, onDetect])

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
    if (!yoloReady)          return <Badge variant="destructive" className="text-xs">YOLO offline</Badge>
    if (running)             return <Badge className="text-xs bg-green-500/20 text-green-400 border-green-500/30 hover:bg-green-500/20">● LIVE</Badge>
    return                          <Badge variant="secondary" className="text-xs">Paused</Badge>
  }

  return (
    <div className={`space-y-2 ${className}`}>
      {/* Header */}
      <div className="flex items-center gap-2 flex-wrap">
        {statusBadge()}
        {result && (
          <span className="text-xs text-muted-foreground font-mono">
            {result.n} obj{result.n !== 1 ? "s" : ""} · {result.latency_ms}ms · {result.model ?? "yolov8"}
          </span>
        )}
        {loading && <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />}
        <div className="ml-auto flex gap-1">
          <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={detect} disabled={loading}>
            <RefreshCw className="h-3 w-3" />
          </Button>
          <Button
            size="sm"
            className={`h-7 px-3 text-xs gap-1 ${running
              ? "bg-red-600/80 hover:bg-red-600 text-white"
              : "bg-green-600/80 hover:bg-green-600 text-white"}`}
            onClick={toggle}
          >
            {running ? <><EyeOff className="h-3 w-3" /> Stop</> : <><Eye className="h-3 w-3" /> Start YOLO</>}
          </Button>
        </div>
      </div>

      {/* Camera frame */}
      <div className={`relative rounded-lg overflow-hidden bg-black ${compact ? "aspect-video max-h-48" : "aspect-video"}`}>
        {result?.annotated_b64 ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={`data:image/jpeg;base64,${result.annotated_b64}`} alt="YOLO" className="w-full h-full object-contain" />
        ) : result?.raw_b64 ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={`data:image/jpeg;base64,${result.raw_b64}`} alt="Camera" className="w-full h-full object-contain" />
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center text-muted-foreground/40 gap-2">
            <Zap className="h-10 w-10" />
            <p className="text-xs">Press Start YOLO to begin detection</p>
          </div>
        )}

        {/* HUD */}
        {running && result && (
          <div className="absolute bottom-2 left-2 right-2 flex items-center justify-between">
            <span className="text-[10px] bg-black/70 text-green-400 font-mono px-2 py-0.5 rounded">
              {result.model ?? "YOLOv8"} · {result.n} obj · {result.frame_w}×{result.frame_h}
            </span>
            {loading && (
              <span className="text-[10px] bg-black/70 text-yellow-400 font-mono px-2 py-0.5 rounded animate-pulse">
                detecting…
              </span>
            )}
          </div>
        )}
      </div>

      {error && <p className="text-xs text-destructive font-mono truncate">{error}</p>}

      {/* Detections */}
      {result && result.detections.length > 0 && (
        <div className="space-y-1">
          <p className="text-[10px] text-muted-foreground uppercase tracking-wide font-semibold">
            Detections ({result.detections.length})
          </p>
          {compact ? (
            <div className="flex flex-wrap gap-1">
              {result.detections.slice(0, 10).map((d, i) => (
                <span
                  key={i}
                  className={`inline-flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded border ${labelStyle(d.label, d.color)}`}
                >
                  {displayLabel(d.label)} {(d.conf * 100).toFixed(0)}%
                </span>
              ))}
              {result.detections.length > 10 && (
                <span className="text-[10px] text-muted-foreground">+{result.detections.length - 10}</span>
              )}
            </div>
          ) : (
            <ScrollArea className="max-h-36">
              <div className="space-y-1">
                {result.detections.map((d, i) => (
                  <div
                    key={i}
                    className={`flex items-center justify-between px-2 py-1 rounded border text-xs ${labelStyle(d.label, d.color)}`}
                  >
                    <span className="font-semibold">{displayLabel(d.label)}</span>
                    <span className="font-mono text-[10px] opacity-70">
                      [{d.cx},{d.cy}] {d.w}×{d.h}px
                      {d.track_id != null && d.track_id >= 0 && ` #${d.track_id}`}
                    </span>
                    <span className="font-mono font-semibold">{(d.conf * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            </ScrollArea>
          )}
        </div>
      )}

      {/* Scene context */}
      {!compact && result?.scene_context && result.detections.length > 0 && (
        <div className="rounded-md bg-muted/30 border px-2 py-1.5">
          <p className="text-[10px] text-muted-foreground uppercase tracking-wide mb-0.5">Scene → Cosmos R2</p>
          <p className="text-[10px] font-mono text-green-400 leading-relaxed">{result.scene_context}</p>
        </div>
      )}
    </div>
  )
}
