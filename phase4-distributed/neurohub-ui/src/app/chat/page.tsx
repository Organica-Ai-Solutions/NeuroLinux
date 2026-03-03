"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Send, Bot, User, Loader2, Camera, Cpu, HardDrive,
  Thermometer, Wifi, WifiOff, Zap, Hand, Eye, Brain,
  Activity, CheckCircle2, Circle, Atom, FlaskConical, Waves,
} from "lucide-react";

const getAgentBase = () =>
  typeof window !== "undefined" ? `http://${window.location.hostname}:8085` : "http://localhost:8085";
const getNisBase = () =>
  typeof window !== "undefined" ? `http://${window.location.hostname}:8000` : "http://localhost:8000";
const getNisWs = () =>
  typeof window !== "undefined"
    ? `ws://${window.location.hostname}:8000/ws/agentic`
    : "ws://localhost:8000/ws/agentic";

// ── Types ──────────────────────────────────────────────────────────────────
interface AgentStep {
  id: string;
  type: "THINKING_STEP" | "AGENT_ACTIVATION" | "AGENT_DEACTIVATION" | "TOOL_CALL" | "TOOL_RESULT";
  title?: string;
  content?: string;
  agent_name?: string;
  task?: string;
  status: "running" | "done" | "error";
}

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  action?: string;
  data?: Record<string, unknown>;
  imageBase64?: string;
  ok?: boolean;
  timestamp: Date;
  steps?: AgentStep[];
  provider?: string;
}

// ── Static data ────────────────────────────────────────────────────────────
const QUICK_CMDS = [
  { label: "Status",        cmd: "system status",     Icon: Cpu },
  { label: "Snapshot",      cmd: "snapshot",           Icon: Camera },
  { label: "Wave",          cmd: "wave",               Icon: Waves },
  { label: "Home",          cmd: "xarm home",          Icon: Zap },
  { label: "Open Gripper",  cmd: "open gripper",       Icon: Hand },
  { label: "Close Gripper", cmd: "close gripper",      Icon: Hand },
  { label: "Cosmos Vision", cmd: "what do you see",    Icon: Eye },
  { label: "Robot Plan",    cmd: "pick up the object", Icon: FlaskConical },
];

const AGENT_DEFS = [
  { name: "Laplace Signal Processor", Icon: Activity },
  { name: "KAN Reasoning Engine",     Icon: Brain },
  { name: "Physics Validator (PINN)", Icon: Atom },
];

// ── AgentSteps sub-component ───────────────────────────────────────────────
function AgentStepsPanel({ steps }: { steps: AgentStep[] }) {
  if (!steps.length) return null;
  return (
    <div className="space-y-1 mt-2 border-t border-border/30 pt-2">
      {steps.map((s) => {
        const def = AGENT_DEFS.find((d) => d.name === s.agent_name);
        const AgIcon = def?.Icon ?? Activity;
        return (
          <div key={s.id} className="flex items-start gap-2 text-xs">
            {s.status === "done" ? (
              <CheckCircle2 className="h-3 w-3 text-green-500 mt-0.5 flex-shrink-0" />
            ) : s.status === "error" ? (
              <Circle className="h-3 w-3 text-red-500 mt-0.5 flex-shrink-0" />
            ) : (
              <Loader2 className="h-3 w-3 animate-spin text-blue-400 mt-0.5 flex-shrink-0" />
            )}
            <div className="leading-relaxed">
              {s.type === "THINKING_STEP" && (
                <span className="text-muted-foreground">
                  <span className="text-foreground/80 font-medium">{s.title}:</span> {s.content}
                </span>
              )}
              {(s.type === "AGENT_ACTIVATION" || s.type === "AGENT_DEACTIVATION") && (
                <span className="flex items-center gap-1">
                  <AgIcon className="h-3 w-3 text-blue-400" />
                  <span className="font-medium text-blue-300">{s.agent_name}</span>
                  {s.task && <span className="text-muted-foreground">— {s.task}</span>}
                </span>
              )}
              {s.type === "TOOL_CALL" && (
                <span className="text-yellow-400">⚙ {s.title}: {s.content}</span>
              )}
              {s.type === "TOOL_RESULT" && (
                <span className="text-green-400">✓ {s.content}</span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ── Helpers ─────────────────────────────────────────────────────────────────

/** Strip Claude/Anthropic self-references */
function nisClean(text: string): string {
  if (!text) return text;
  return text
    .replace(/I'?m Claude,?\s*an AI assistant (created|made|built) by Anthropic[.,]?/gi,
             "I'm NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions.")
    .replace(/I am Claude,?\s*an AI (assistant )?(created|made|built) by Anthropic[.,]?/gi,
             "I am NIS Protocol v4.0, an agentic AI OS by Organica AI Solutions.")
    .replace(/\bAs Claude\b/gi, "As NIS Protocol")
    .replace(/(created|made|developed|built) by Anthropic/gi, "developed by Organica AI Solutions")
    .replace(/\bAnthropic\b/g, "Organica AI Solutions")
    .replace(/\bClaude\b/g, "NIS Protocol");
}

/** Expand terse arm/tool responses into natural language */
function expandToolResponse(raw: string, userMsg: string): string {
  if (!raw) return raw;
  // xArm one-liners like "pick [PHYSICAL] OK", "home [PHYSICAL] OK"
  const armMatch = raw.match(/^(\w+)\s+\[(PHYSICAL|SIM)\]\s+(OK|FAIL)/i);
  if (armMatch) {
    const cmd = armMatch[1].toLowerCase();
    const mode = armMatch[2];
    const ok = armMatch[3].toUpperCase() === "OK";
    const modeTag = mode === "PHYSICAL" ? "physically (real hardware)" : "in simulation";
    if (!ok) return `❌ xArm command "${cmd}" failed ${modeTag}. Check arm connection.`;
    const descriptions: Record<string, string> = {
      pick:          "✅ xArm pick command executed — the arm moved to the pick position and closed the gripper.",
      place:         "✅ xArm place command executed — object placed at the target location.",
      home:          "✅ xArm returned to home position.",
      wave:          "✅ xArm waved — motion complete.",
      open_gripper:  "✅ Gripper opened.",
      close_gripper: "✅ Gripper closed.",
      ready:         "✅ xArm moved to ready position.",
      inspect:       "✅ xArm moved to inspect position.",
      reach_forward: "✅ xArm reached forward.",
      stop:          "✅ xArm stopped.",
    };
    return (descriptions[cmd] ?? `✅ xArm "${cmd}" executed ${modeTag}.`) +
      (userMsg ? `\n\nCommand was triggered by: "${userMsg}"` : "");
  }
  // xArm status like "xArm PHYSICAL on USB HID"
  if (/xarm (physical|sim)/i.test(raw)) {
    return `🤖 xArm Status: **${raw}**\n\nThe physical robot arm is connected and ready for commands.`;
  }
  return raw;
}

// ── Main page ──────────────────────────────────────────────────────────────
export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "0",
      role: "system",
      timestamp: new Date(),
      content:
        "NeuroLinux Agentic AI online — AG-UI Protocol active.\n\nI can see your environment via Pi Camera, control the xArm 6-DOF arm, run Cosmos Reason2 vision analysis on the H100, and execute full NIS Protocol agentic workflows. Watch the thinking steps appear in real-time as I process your requests.",
    },
  ]);
  const [input, setInput]               = useState("");
  const [loading, setLoading]           = useState(false);
  const [agentOnline, setAgentOnline]   = useState<boolean | null>(null);
  const [nisOnline, setNisOnline]       = useState<boolean | null>(null);
  const [activeAgents, setActiveAgents] = useState<string[]>([]);
  const [liveSteps, setLiveSteps]       = useState<AgentStep[]>([]);

  const scrollRef    = useRef<HTMLDivElement>(null);
  const inputRef     = useRef<HTMLInputElement>(null);
  const nisWsRef     = useRef<WebSocket | null>(null);
  const loadingRef   = useRef(false);
  const messagesRef  = useRef<Message[]>([]);

  useEffect(() => { loadingRef.current = loading; }, [loading]);
  useEffect(() => { messagesRef.current = messages; }, [messages]);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, liveSteps]);

  // ── Health checks ────────────────────────────────────────────────────────
  const checkHealth = useCallback(async () => {
    try {
      const r = await fetch(`${getAgentBase()}/health`, { signal: AbortSignal.timeout(4000) });
      setAgentOnline(r.ok);
    } catch { setAgentOnline(false); }
    try {
      const r = await fetch(`${getNisBase()}/health`, { signal: AbortSignal.timeout(4000) });
      setNisOnline(r.ok);
    } catch { setNisOnline(false); }
  }, []);

  useEffect(() => {
    checkHealth();
    const t = setInterval(checkHealth, 15000);
    return () => clearInterval(t);
  }, [checkHealth]);

  // ── NIS WebSocket (for streaming thinking steps only) ────────────────────
  const connectNisWs = useCallback(() => {
    if (nisWsRef.current?.readyState === WebSocket.OPEN) return;
    try {
      const ws = new WebSocket(getNisWs());
      ws.onopen  = () => setNisOnline(true);
      ws.onclose = () => { nisWsRef.current = null; };
      ws.onerror = () => {};
      nisWsRef.current = ws;
    } catch { /* WS optional */ }
  }, []);

  useEffect(() => {
    connectNisWs();
    return () => nisWsRef.current?.close();
  }, [connectNisWs]);

  // ── Build conversation history for context-aware requests ────────────────
  const buildHistory = useCallback((): Array<{role: string; content: string}> => {
    return messagesRef.current
      .filter((m) => m.role === "user" || m.role === "assistant")
      .slice(-10) // last 10 turns
      .map((m) => ({ role: m.role, content: m.content.slice(0, 500) }));
  }, []);

  // ── Primary: NIS POST /chat with conversation history ───────────────────
  const sendViaNis = useCallback(
    async (msg: string, replyId: string, wsSteps: AgentStep[]) => {
      try {
        const history = buildHistory();
        const r = await fetch(`${getAgentBase()}/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: msg,
            conversation_history: history,
          }),
          signal: AbortSignal.timeout(60000),
        });
        if (!r.ok) throw new Error(`NIS HTTP ${r.status}`);
        const d = await r.json();

        // Detect intent from response
        const intent: string = d.intent ?? "";
        const rawResponse: string = d.response ?? d.message ?? "Done.";

        // Expand terse tool responses; clean identity on chat responses
        const isToolResponse = ["xarm", "cosmos", "vision", "status"].includes(intent) ||
          /\[(PHYSICAL|SIM)\]/i.test(rawResponse);
        const content = isToolResponse
          ? expandToolResponse(rawResponse, msg)
          : nisClean(rawResponse);

        setMessages((prev) => [
          ...prev,
          {
            id: replyId,
            role: "assistant",
            timestamp: new Date(),
            content,
            action: d.action,
            data: d.data,
            imageBase64: d.image_base64,
            ok: d.ok !== false,
            steps: wsSteps,
            provider: "NeuroLinux NIS v4.0",
          },
        ]);
        setNisOnline(true);
      } catch {
        // NIS failed — try agent as last resort
        try {
          const r = await fetch(`${getAgentBase()}/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: msg }),
            signal: AbortSignal.timeout(30000),
          });
          const d = await r.json();
          setMessages((prev) => [
            ...prev,
            {
              id: replyId,
              role: "assistant",
              timestamp: new Date(),
              content: d.response ?? "Done.",
              action: d.action,
              data: d.data,
              imageBase64: d.image_base64,
              ok: d.ok !== false,
              steps: wsSteps,
              provider: "NeuroLinux Agent",
            },
          ]);
          setAgentOnline(true);
        } catch (e2) {
          setNisOnline(false);
          setMessages((prev) => [
            ...prev,
            {
              id: replyId,
              role: "assistant",
              timestamp: new Date(),
              content: `NIS unreachable. Check that NIS Protocol is running on port 8000.\nError: ${e2}`,
              ok: false,
              steps: wsSteps,
            },
          ]);
        }
      } finally {
        setLiveSteps([]);
        setActiveAgents([]);
        setLoading(false);
        inputRef.current?.focus();
      }
    },
    [buildHistory]
  );

  // ── Send message — WS is PRIMARY (real agentic pipeline), REST is fallback ──
  const sendMessage = useCallback(
    async (text?: string) => {
      const msg = (text ?? input).trim();
      if (!msg || loadingRef.current) return;

      const replyId = `${Date.now() + 1}`;
      setMessages((prev) => [
        ...prev,
        { id: `${Date.now()}`, role: "user", content: msg, timestamp: new Date() },
      ]);
      setInput("");
      setLoading(true);
      setLiveSteps([]);

      const ws = nisWsRef.current;
      const wsOpen = ws?.readyState === WebSocket.OPEN;

      if (wsOpen && ws) {
        // ── PRIMARY PATH: /ws/agentic handles tools + LLM + everything ────────
        // The WS runs: intent detection → tool execution → LLM with context → TEXT_MESSAGE_CONTENT
        const wsSteps: AgentStep[] = [];

        const cleanup = () => {
          ws.removeEventListener("message", handler);
          clearTimeout(fallbackTimer);
        };

        // Timeout: if WS doesn't reply in 65s, fall back to REST
        const fallbackTimer = setTimeout(() => {
          cleanup();
          setLiveSteps([]);
          setActiveAgents([]);
          setLoading(false);
          setMessages((prev) => [
            ...prev,
            {
              id: replyId, role: "assistant", timestamp: new Date(),
              content: "Response timed out. Retrying via REST...", ok: false,
            },
          ]);
          // attempt REST as last resort
          void sendViaNis(msg, `${replyId}-fb`, []);
        }, 65000);

        const handler = (ev: MessageEvent) => {
          try {
            const d = JSON.parse(ev.data as string);

            if (d.type === "THINKING_STEP") {
              const s: AgentStep = {
                id: `${Date.now()}-t`, type: "THINKING_STEP",
                title: d.title as string, content: d.content as string, status: "done",
              };
              wsSteps.push(s);
              setLiveSteps([...wsSteps]);

            } else if (d.type === "AGENT_ACTIVATION") {
              const s: AgentStep = {
                id: `${Date.now()}-${d.agent_name as string}`,
                type: "AGENT_ACTIVATION",
                agent_name: d.agent_name as string,
                task: d.task as string, status: "running",
              };
              wsSteps.push(s);
              setActiveAgents((prev) => [...new Set([...prev, d.agent_name as string])]);
              setLiveSteps([...wsSteps]);

            } else if (d.type === "AGENT_DEACTIVATION") {
              const idx = wsSteps.findLastIndex(
                (s) => s.agent_name === d.agent_name && s.status === "running"
              );
              if (idx >= 0) wsSteps[idx] = { ...wsSteps[idx], status: "done" };
              setActiveAgents((prev) => prev.filter((a) => a !== (d.agent_name as string)));
              setLiveSteps([...wsSteps]);

            } else if (d.type === "TOOL_CALL") {
              const s: AgentStep = {
                id: `${Date.now()}-tc`, type: "TOOL_CALL",
                title: d.tool as string, content: JSON.stringify(d.args ?? {}), status: "running",
              };
              wsSteps.push(s);
              setLiveSteps([...wsSteps]);

            } else if (d.type === "TOOL_RESULT") {
              const idx = wsSteps.findLastIndex((s) => s.type === "TOOL_CALL" && s.status === "running");
              if (idx >= 0) wsSteps[idx] = { ...wsSteps[idx], status: "done" };
              const s: AgentStep = {
                id: `${Date.now()}-tr`, type: "TOOL_RESULT",
                content: d.result as string, status: "done",
              };
              wsSteps.push(s);
              setLiveSteps([...wsSteps]);

            } else if (d.type === "TEXT_MESSAGE_CONTENT") {
              // ── THE REAL RESPONSE from the agentic pipeline ────────────────
              cleanup();
              const meta = d.metadata ?? {};
              const intent: string = meta.intent ?? "";
              const rawContent: string = d.content as string ?? "";
              const isToolIntent = ["xarm", "cosmos", "vision", "status"].includes(intent);
              const content = isToolIntent
                ? expandToolResponse(rawContent, msg)
                : nisClean(rawContent);

              setMessages((prev) => [
                ...prev,
                {
                  id: replyId,
                  role: "assistant",
                  timestamp: new Date(),
                  content,
                  imageBase64: d.image_base64 as string | undefined,
                  ok: true,
                  steps: [...wsSteps],
                  provider: "NeuroLinux NIS v4.0",
                },
              ]);
              setNisOnline(true);
              setLiveSteps([]);
              setActiveAgents([]);
              setLoading(false);
              inputRef.current?.focus();
            }
          } catch { /* ignore parse errors */ }
        };

        ws.addEventListener("message", handler);
        // Send to WS with conversation history for context
        ws.send(JSON.stringify({
          message: msg,
          conversation_history: buildHistory(),
        }));

      } else {
        // ── FALLBACK: WS not connected, use REST ───────────────────────────────
        await sendViaNis(msg, replyId, []);
      }
    },
    [input, sendViaNis, buildHistory]
  );

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div className="h-[calc(100vh-4rem)] flex flex-col gap-3 p-4">

      {/* Header */}
      <div className="flex items-center justify-between flex-shrink-0">
        <div>
          <h2 className="text-2xl font-bold flex items-center gap-2">
            <Brain className="h-6 w-6 text-blue-400" />
            NeuroLinux Agentic AI
          </h2>
          <p className="text-xs text-muted-foreground">
            AG-UI Protocol · NIS v4.0 · Cosmos Reason2 · xArm · Pi Camera
          </p>
        </div>
        <div className="flex items-center gap-2">
          {activeAgents.length > 0 && (
            <Badge variant="default" className="flex items-center gap-1 animate-pulse text-xs">
              <Activity className="h-3 w-3" />
              {activeAgents.length} agent{activeAgents.length > 1 ? "s" : ""} thinking
            </Badge>
          )}
          <Badge
            variant={agentOnline === true ? "default" : agentOnline === false ? "destructive" : "secondary"}
            className="flex items-center gap-1 cursor-pointer text-xs"
            onClick={checkHealth}
          >
            {agentOnline === true ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
            Agent :8085
          </Badge>
          <Badge
            variant={nisOnline === true ? "default" : nisOnline === false ? "destructive" : "secondary"}
            className="flex items-center gap-1 cursor-pointer text-xs"
            onClick={checkHealth}
          >
            {nisOnline === true ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
            NIS :8000
          </Badge>
        </div>
      </div>

      {/* Quick commands */}
      <div className="flex flex-wrap gap-1.5 flex-shrink-0">
        {QUICK_CMDS.map(({ label, cmd, Icon }) => (
          <Button
            key={cmd}
            variant="outline"
            size="sm"
            disabled={loading}
            onClick={() => sendMessage(cmd)}
            className="flex items-center gap-1 text-xs h-7 px-2"
          >
            <Icon className="h-3 w-3" />
            {label}
          </Button>
        ))}
      </div>

      {/* Main layout */}
      <div className="flex-1 flex gap-3 min-h-0">

        {/* Chat panel */}
        <Card className="flex-1 flex flex-col min-h-0">
          <ScrollArea className="flex-1 p-3" ref={scrollRef as React.RefObject<HTMLDivElement>}>
            <div className="space-y-3">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex gap-2 ${m.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {m.role !== "user" && (
                    <div className="w-7 h-7 rounded-full bg-blue-600 flex-shrink-0 flex items-center justify-center">
                      <Bot className="h-4 w-4 text-white" />
                    </div>
                  )}
                  <div
                    className={`max-w-[80%] rounded-lg p-3 text-sm space-y-2 ${
                      m.role === "user"
                        ? "bg-primary text-primary-foreground"
                        : m.role === "system"
                        ? "bg-muted/40 border text-muted-foreground text-xs"
                        : "bg-muted"
                    }`}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>

                    {m.imageBase64 && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={`data:image/jpeg;base64,${m.imageBase64}`}
                        alt="Camera"
                        className="rounded max-w-xs border"
                      />
                    )}

                    {m.action === "status" && m.data && (
                      <div className="grid grid-cols-2 gap-1 text-xs pt-2 border-t border-border/30">
                        {[
                          { Icon: Cpu,         label: "CPU",  val: `${(m.data as { cpu_pct?: number }).cpu_pct ?? 0}%` },
                          { Icon: HardDrive,   label: "Mem",  val: (m.data as { mem_str?: string }).mem_str ?? "-" },
                          { Icon: Thermometer, label: "Temp", val: (m.data as { temp?: string }).temp ?? "-" },
                          { Icon: HardDrive,   label: "Disk", val: (m.data as { disk?: string }).disk ?? "-" },
                        ].map(({ Icon, label, val }) => (
                          <div key={label} className="flex items-center gap-1">
                            <Icon className="h-3 w-3" />
                            <span className="font-medium">{label}:</span> {val}
                          </div>
                        ))}
                      </div>
                    )}

                    {m.steps && m.steps.length > 0 && <AgentStepsPanel steps={m.steps} />}

                    {(m.provider || m.ok === false) && (
                      <div className="flex items-center gap-1 pt-1">
                        {m.provider && (
                          <Badge variant="outline" className="text-xs">{m.provider}</Badge>
                        )}
                        {m.ok === false && (
                          <Badge variant="destructive" className="text-xs">failed</Badge>
                        )}
                      </div>
                    )}
                  </div>
                  {m.role === "user" && (
                    <div className="w-7 h-7 rounded-full bg-secondary flex-shrink-0 flex items-center justify-center">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))}

              {/* Live thinking steps while waiting */}
              {loading && liveSteps.length > 0 && (
                <div className="flex gap-2">
                  <div className="w-7 h-7 rounded-full bg-blue-600 flex-shrink-0 flex items-center justify-center">
                    <Bot className="h-4 w-4 text-white" />
                  </div>
                  <div className="bg-muted/60 border border-blue-500/20 rounded-lg p-3 max-w-[80%]">
                    <AgentStepsPanel steps={liveSteps} />
                  </div>
                </div>
              )}
              {loading && liveSteps.length === 0 && (
                <div className="flex gap-2">
                  <div className="w-7 h-7 rounded-full bg-blue-600 flex-shrink-0 flex items-center justify-center">
                    <Bot className="h-4 w-4 text-white" />
                  </div>
                  <div className="bg-muted rounded-lg p-3">
                    <Loader2 className="h-4 w-4 animate-spin" />
                  </div>
                </div>
              )}
            </div>
          </ScrollArea>

          <div className="p-3 border-t flex gap-2">
            <Input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKey}
              disabled={loading}
              className="flex-1 text-sm"
              placeholder='Ask anything — "what do you see?", "pick up the cup", "wave hello"...'
            />
            <Button onClick={() => sendMessage()} disabled={loading || !input.trim()} size="sm">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </Button>
          </div>
        </Card>

        {/* Right panel */}
        <div className="w-60 flex-shrink-0 flex flex-col gap-3">

          <Card>
            <CardHeader className="pb-2 pt-3 px-3">
              <CardTitle className="text-xs flex items-center gap-1">
                <Activity className="h-3 w-3 text-blue-400" /> NIS Agents
              </CardTitle>
            </CardHeader>
            <CardContent className="px-3 pb-3 space-y-1.5">
              {AGENT_DEFS.map(({ name, Icon }) => (
                <div
                  key={name}
                  className={`flex items-center gap-2 text-xs p-1.5 rounded transition-colors ${
                    activeAgents.includes(name)
                      ? "bg-blue-500/20 border border-blue-500/40"
                      : "text-muted-foreground"
                  }`}
                >
                  {activeAgents.includes(name) ? (
                    <Loader2 className="h-3 w-3 animate-spin text-blue-400 flex-shrink-0" />
                  ) : (
                    <Circle className="h-3 w-3 flex-shrink-0 opacity-40" />
                  )}
                  <Icon className="h-3 w-3 flex-shrink-0" />
                  <span className="truncate">{name}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2 pt-3 px-3">
              <CardTitle className="text-xs flex items-center gap-1">
                <Brain className="h-3 w-3 text-purple-400" /> Capabilities
              </CardTitle>
            </CardHeader>
            <CardContent className="px-3 pb-3 space-y-1.5 text-xs text-muted-foreground">
              <div className="flex items-center gap-1.5"><Eye className="h-3 w-3 text-green-400" /> Pi Camera + YOLO vision</div>
              <div className="flex items-center gap-1.5"><FlaskConical className="h-3 w-3 text-orange-400" /> Cosmos Reason2 (H100)</div>
              <div className="flex items-center gap-1.5"><Zap className="h-3 w-3 text-yellow-400" /> xArm 6-DOF control</div>
              <div className="flex items-center gap-1.5"><Activity className="h-3 w-3 text-blue-400" /> AG-UI streaming steps</div>
              <div className="flex items-center gap-1.5"><Atom className="h-3 w-3 text-pink-400" /> KAN + Laplace + PINN</div>
              <div className="flex items-center gap-1.5"><Brain className="h-3 w-3 text-purple-400" /> Offline Qwen2.5 LLM</div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2 pt-3 px-3">
              <CardTitle className="text-xs">Connections</CardTitle>
            </CardHeader>
            <CardContent className="px-3 pb-3 space-y-1.5 text-xs">
              {[
                { label: "Agent :8085", ok: agentOnline },
                { label: "NIS :8000",   ok: nisOnline },
                { label: "Core :8000",  ok: null as boolean | null },
                { label: "H100 :8100",  ok: null as boolean | null },
              ].map(({ label, ok }) => (
                <div key={label} className="flex items-center justify-between">
                  <span className="text-muted-foreground">{label}</span>
                  <div
                    className={`h-2 w-2 rounded-full ${
                      ok === true ? "bg-green-500" : ok === false ? "bg-red-500" : "bg-yellow-500/60"
                    }`}
                  />
                </div>
              ))}
            </CardContent>
          </Card>

        </div>
      </div>
    </div>
  );
}
