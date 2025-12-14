"use client";

import { useState, useRef, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ScrollArea } from "@/components/ui/scroll-area";
import { 
  Send, 
  Bot, 
  User, 
  Brain, 
  Zap,
  Settings2,
  Loader2,
  Shield,
  Sparkles
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8008";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  provider?: string;
  model?: string;
  tokens?: number;
  cognitiveAnalysis?: {
    consciousness_level?: string;
    safety_level?: string;
    proceed?: boolean;
  };
  timestamp: Date;
}

interface Provider {
  id: string;
  name: string;
  icon: string;
}

const PROVIDERS: Provider[] = [
  { id: "auto", name: "Auto (Best Available)", icon: "🎯" },
  { id: "bitnet", name: "BitNet (Local)", icon: "🧠" },
  { id: "llamacpp", name: "llama.cpp (Local)", icon: "🦙" },
  { id: "ollama", name: "Ollama (Local)", icon: "🦙" },
  { id: "openai", name: "OpenAI", icon: "🤖" },
  { id: "anthropic", name: "Anthropic", icon: "🧬" },
  { id: "google", name: "Google AI", icon: "🔍" },
  { id: "mistral", name: "Mistral", icon: "🌬️" },
  { id: "groq", name: "Groq", icon: "⚡" },
];

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [provider, setProvider] = useState("auto");
  const [useCognitive, setUseCognitive] = useState(false);
  const [maxTokens, setMaxTokens] = useState(500);
  const [showSettings, setShowSettings] = useState(false);
  const [availableProviders, setAvailableProviders] = useState<string[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchProviders();
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const fetchProviders = async () => {
    try {
      const response = await fetch(`${API_BASE}/llm/providers`);
      if (response.ok) {
        const data = await response.json();
        setAvailableProviders(data.providers || []);
      }
    } catch (error) {
      console.error("Failed to fetch providers:", error);
    }
  };

  const sendMessage = async () => {
    if (!input.trim() || loading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: "user",
      content: input,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: input,
          provider: provider === "auto" ? undefined : provider,
          max_tokens: maxTokens,
          use_cognitive: useCognitive,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        
        const assistantMessage: Message = {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: data.response,
          provider: data.provider,
          model: data.model,
          tokens: data.tokens_used,
          cognitiveAnalysis: data.cognitive_analysis,
          timestamp: new Date(),
        };

        setMessages((prev) => [...prev, assistantMessage]);
      } else {
        const error = await response.text();
        setMessages((prev) => [
          ...prev,
          {
            id: (Date.now() + 1).toString(),
            role: "assistant",
            content: `Error: ${error}`,
            timestamp: new Date(),
          },
        ]);
      }
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          role: "assistant",
          content: `Connection error: ${error}`,
          timestamp: new Date(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="container mx-auto p-6 h-[calc(100vh-4rem)] flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Bot className="h-8 w-8" />
            NeuroLinux Chat
          </h1>
          <p className="text-muted-foreground">
            Unified LLM access with cognitive processing
          </p>
        </div>
        <Button
          variant="outline"
          size="icon"
          onClick={() => setShowSettings(!showSettings)}
        >
          <Settings2 className="h-4 w-4" />
        </Button>
      </div>

      {/* Settings Panel */}
      {showSettings && (
        <Card className="mb-4">
          <CardContent className="pt-4">
            <div className="grid gap-4 sm:grid-cols-4">
              <div className="space-y-2">
                <Label>Provider</Label>
                <Select value={provider} onValueChange={setProvider}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {PROVIDERS.map((p) => (
                      <SelectItem 
                        key={p.id} 
                        value={p.id}
                        disabled={p.id !== "auto" && !availableProviders.includes(p.id)}
                      >
                        <span className="flex items-center gap-2">
                          <span>{p.icon}</span>
                          {p.name}
                          {p.id !== "auto" && availableProviders.includes(p.id) && (
                            <Badge variant="secondary" className="ml-1 text-xs">Available</Badge>
                          )}
                        </span>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Max Tokens</Label>
                <Select value={maxTokens.toString()} onValueChange={(v) => setMaxTokens(parseInt(v))}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="100">100</SelectItem>
                    <SelectItem value="250">250</SelectItem>
                    <SelectItem value="500">500</SelectItem>
                    <SelectItem value="1000">1000</SelectItem>
                    <SelectItem value="2000">2000</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>Cognitive Processing</Label>
                <div className="flex items-center space-x-2 pt-2">
                  <Switch
                    checked={useCognitive}
                    onCheckedChange={setUseCognitive}
                  />
                  <Label className="text-sm text-muted-foreground">
                    {useCognitive ? "Enabled" : "Disabled"}
                  </Label>
                </div>
              </div>

              <div className="space-y-2">
                <Label>Available Providers</Label>
                <div className="flex flex-wrap gap-1 pt-2">
                  {availableProviders.length > 0 ? (
                    availableProviders.map((p) => (
                      <Badge key={p} variant="outline" className="text-xs">
                        {p}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-sm text-muted-foreground">Loading...</span>
                  )}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Chat Area */}
      <Card className="flex-1 flex flex-col overflow-hidden">
        <ScrollArea className="flex-1 p-4" ref={scrollRef}>
          {messages.length === 0 ? (
            <div className="h-full flex items-center justify-center text-center">
              <div className="space-y-4">
                <Bot className="h-16 w-16 mx-auto text-muted-foreground" />
                <div>
                  <h3 className="font-semibold text-lg">Welcome to NeuroLinux Chat</h3>
                  <p className="text-muted-foreground max-w-md">
                    Chat with any LLM provider. Local models (BitNet, llama.cpp) work offline.
                    Enable cognitive processing for consciousness and safety analysis.
                  </p>
                </div>
                <div className="flex justify-center gap-2">
                  <Badge variant="secondary">
                    <Zap className="h-3 w-3 mr-1" />
                    Local First
                  </Badge>
                  <Badge variant="secondary">
                    <Brain className="h-3 w-3 mr-1" />
                    Cognitive AI
                  </Badge>
                  <Badge variant="secondary">
                    <Shield className="h-3 w-3 mr-1" />
                    Safety Checks
                  </Badge>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex gap-3 ${
                    message.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {message.role === "assistant" && (
                    <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  
                  <div
                    className={`max-w-[80%] rounded-lg p-3 ${
                      message.role === "user"
                        ? "bg-primary text-primary-foreground"
                        : "bg-muted"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{message.content}</p>
                    
                    {message.role === "assistant" && (message.provider || message.cognitiveAnalysis) && (
                      <div className="mt-2 pt-2 border-t border-border/50 flex flex-wrap gap-2 text-xs">
                        {message.provider && (
                          <Badge variant="outline" className="text-xs">
                            {message.provider}/{message.model}
                          </Badge>
                        )}
                        {message.tokens && (
                          <Badge variant="outline" className="text-xs">
                            {message.tokens} tokens
                          </Badge>
                        )}
                        {message.cognitiveAnalysis && (
                          <>
                            <Badge variant="outline" className="text-xs">
                              <Brain className="h-3 w-3 mr-1" />
                              {message.cognitiveAnalysis.consciousness_level}
                            </Badge>
                            <Badge 
                              variant={message.cognitiveAnalysis.safety_level === "safe" ? "default" : "destructive"}
                              className="text-xs"
                            >
                              <Shield className="h-3 w-3 mr-1" />
                              {message.cognitiveAnalysis.safety_level}
                            </Badge>
                          </>
                        )}
                      </div>
                    )}
                  </div>

                  {message.role === "user" && (
                    <div className="w-8 h-8 rounded-full bg-secondary flex items-center justify-center">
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
          )}
        </ScrollArea>

        {/* Input Area */}
        <div className="p-4 border-t">
          <div className="flex gap-2">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Type your message..."
              disabled={loading}
              className="flex-1"
            />
            <Button onClick={sendMessage} disabled={loading || !input.trim()}>
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </Button>
          </div>
          <div className="flex items-center gap-4 mt-2 text-xs text-muted-foreground">
            <span className="flex items-center gap-1">
              <Sparkles className="h-3 w-3" />
              Provider: {provider === "auto" ? "Auto" : provider}
            </span>
            {useCognitive && (
              <span className="flex items-center gap-1">
                <Brain className="h-3 w-3" />
                Cognitive: On
              </span>
            )}
            <span>Max: {maxTokens} tokens</span>
          </div>
        </div>
      </Card>
    </div>
  );
}
