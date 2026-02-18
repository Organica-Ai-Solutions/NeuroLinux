"use client";

import { useState, useRef, useEffect } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Send,
  Bot,
  User,
  Loader2,
  Camera,
  Cpu,
  HardDrive,
  Thermometer,
  Wifi,
  WifiOff,
  Zap,
  Hand,
  Eye,
} from "lucide-react";

// Agent API runs on same Pi, port 8085
const getAgentBase = () => {
  if (typeof window !== "undefined") {
    return `http://${window.location.hostname}:8085`;
  }
  return "http://localhost:8085";
};

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  action?: string;
  data?: Record<string, unknown>;
  imageBase64?: string;
  ok?: boolean;
  timestamp: Date;
}

const QUICK_COMMANDS = [
  { label: "System Status", cmd: "system status", icon: <Cpu className="h-3 w-3" /> },
  { label: "Camera Snapshot", cmd: "snapshot", icon: <Camera className="h-3 w-3" /> },
  { label: "Wave Hello", cmd: "wave", icon: <Hand className="h-3 w-3" /> },
  { label: "xArm Home", cmd: "xarm home", icon: <Zap className="h-3 w-3" /> },
  { label: "Open Gripper", cmd: "open gripper", icon: <Hand className="h-3 w-3" /> },
  { label: "Close Gripper", cmd: "close gripper", icon: <Hand className="h-3 w-3" /> },
  { label: "Cosmos Vision", cmd: "what do you see", icon: <Eye className="h-3 w-3" /> },
  { label: "List Devices", cmd: "list devices", icon: <HardDrive className="h-3 w-3" /> },
];

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "0",
      role: "system",
      content:
        "NeuroLinux Agent online. I can control the xArm, capture camera frames, run Cosmos vision analysis, and answer questions via the NIS Protocol AI. Type a command or use the quick buttons below.",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [agentOnline, setAgentOnline] = useState<boolean | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const agentBase = useRef("");

  useEffect(() => {
    agentBase.current = getAgentBase();
    checkHealth();
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const checkHealth = async () => {
    try {
      const r = await fetch(`${agentBase.current}/health`, { signal: AbortSignal.timeout(5000) });
      setAgentOnline(r.ok);
    } catch {
      setAgentOnline(false);
    }
  };

  const sendMessage = async (text?: string) => {
    const msg = (text ?? input).trim();
    if (!msg || loading) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: msg,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(`${agentBase.current}/agent/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg }),
        signal: AbortSignal.timeout(30000),
      });

      if (res.ok) {
        const data = await res.json();
        const aiMsg: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: data.response ?? "Done.",
          action: data.action,
          data: data.data,
          imageBase64: data.image_base64,
          ok: data.ok !== false,
          timestamp: new Date(),
        };
        setMessages((prev) => [...prev, aiMsg]);
        setAgentOnline(true);
      } else {
        throw new Error(`HTTP ${res.status}`);
      }
    } catch (e) {
      setAgentOnline(false);
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: `Agent unreachable: ${e}. Make sure NeuroLinux Agent service is running (port 8085).`,
          timestamp: new Date(),
          ok: false,
        },
      ]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKey = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const actionColor = (action?: string) => {
    if (!action) return "secondary";
    if (action.includes("xarm") || action.includes("gripper") || action.includes("wave")) return "default";
    if (action.includes("snapshot") || action.includes("camera") || action.includes("cosmos")) return "default";
    if (action.includes("error") || action.includes("ERR")) return "destructive";
    return "secondary";
  };

  return (
    <div className="container mx-auto p-6 h-[calc(100vh-4rem)] flex flex-col gap-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Bot className="h-8 w-8" />
            NeuroLinux Agent
          </h1>
          <p className="text-muted-foreground">
            OpenClaw-style AI — xArm control, Cosmos vision, NIS Protocol AI
          </p>
        </div>
        <Badge
          variant={agentOnline === true ? "default" : agentOnline === false ? "destructive" : "secondary"}
          className="flex items-center gap-1 cursor-pointer"
          onClick={checkHealth}
        >
          {agentOnline === true ? (
            <><Wifi className="h-3 w-3" /> Agent Online</>
          ) : agentOnline === false ? (
            <><WifiOff className="h-3 w-3" /> Agent Offline</>
          ) : (
            "Checking..."
          )}
        </Badge>
      </div>

      {/* Quick Commands */}
      <div className="flex flex-wrap gap-2">
        {QUICK_COMMANDS.map((qc) => (
          <Button
            key={qc.cmd}
            variant="outline"
            size="sm"
            onClick={() => sendMessage(qc.cmd)}
            disabled={loading}
            className="flex items-center gap-1 text-xs"
          >
            {qc.icon}
            {qc.label}
          </Button>
        ))}
      </div>

      {/* Chat Area */}
      <Card className="flex-1 flex flex-col overflow-hidden">
        <ScrollArea className="flex-1 p-4" ref={scrollRef}>
          <div className="space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-3 ${
                  message.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {message.role !== "user" && (
                  <div className="w-8 h-8 rounded-full bg-primary flex-shrink-0 flex items-center justify-center text-primary-foreground">
                    <Bot className="h-4 w-4" />
                  </div>
                )}

                <div
                  className={`max-w-[80%] rounded-lg p-3 space-y-2 ${
                    message.role === "user"
                      ? "bg-primary text-primary-foreground"
                      : message.role === "system"
                      ? "bg-muted/50 border text-sm text-muted-foreground"
                      : "bg-muted"
                  }`}
                >
                  <p className="whitespace-pre-wrap">{message.content}</p>

                  {/* Camera / Cosmos image */}
                  {message.imageBase64 && (
                    <img
                      src={`data:image/jpeg;base64,${message.imageBase64}`}
                      alt="Pi Camera snapshot"
                      className="rounded-md max-w-xs border"
                    />
                  )}

                  {/* System status inline */}
                  {message.action === "status" && message.data && (
                    <div className="grid grid-cols-2 gap-1 text-xs mt-2 pt-2 border-t border-border/30">
                      {[
                        { icon: <Cpu className="h-3 w-3" />, label: "CPU", val: `${(message.data as {cpu_pct?: number}).cpu_pct ?? 0}%` },
                        { icon: <HardDrive className="h-3 w-3" />, label: "Mem", val: (message.data as {mem_str?: string}).mem_str ?? "-" },
                        { icon: <Thermometer className="h-3 w-3" />, label: "Temp", val: (message.data as {temp?: string}).temp ?? "-" },
                        { icon: <HardDrive className="h-3 w-3" />, label: "Disk", val: (message.data as {disk?: string}).disk ?? "-" },
                      ].map((item) => (
                        <div key={item.label} className="flex items-center gap-1">
                          {item.icon}
                          <span className="font-medium">{item.label}:</span> {item.val}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Action badge */}
                  {message.action && message.role === "assistant" && (
                    <div className="flex gap-2 flex-wrap">
                      <Badge variant={actionColor(message.action)} className="text-xs">
                        {message.action}
                      </Badge>
                      {message.ok === false && (
                        <Badge variant="destructive" className="text-xs">failed</Badge>
                      )}
                    </div>
                  )}
                </div>

                {message.role === "user" && (
                  <div className="w-8 h-8 rounded-full bg-secondary flex-shrink-0 flex items-center justify-center">
                    <User className="h-4 w-4" />
                  </div>
                )}
              </div>
            ))}

            {loading && (
              <div className="flex gap-3">
                <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="bg-muted rounded-lg p-3">
                  <Loader2 className="h-4 w-4 animate-spin" />
                </div>
              </div>
            )}
          </div>
        </ScrollArea>

        {/* Input */}
        <div className="p-4 border-t">
          <div className="flex gap-2">
            <Input
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKey}
              placeholder='Try "wave", "snapshot", "xarm home", "open gripper"...'
              disabled={loading}
              className="flex-1"
            />
            <Button onClick={() => sendMessage()} disabled={loading || !input.trim()}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
