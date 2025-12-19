"use client";

import { useState, useEffect } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Progress } from "@/components/ui/progress";
import { 
  Key, 
  Plus, 
  Trash2, 
  RefreshCw, 
  Cloud, 
  HardDrive, 
  Shield,
  Eye,
  EyeOff,
  Check,
  X,
  Zap,
  Crown,
  Building2
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8007";

interface APIKey {
  provider: string;
  source: string;
  masked_key: string;
  is_valid: boolean;
  usage_count?: number;
  tokens_used?: number;
}

interface Subscription {
  tier: string;
  quota: number;
  quota_used: number;
  quota_remaining: number;
  features: {
    own_keys: boolean;
    pooled_keys: boolean;
    priority_support: boolean;
    sla: boolean;
  };
}

const PROVIDERS = [
  { id: "openai", name: "OpenAI", icon: "🤖", color: "bg-green-500" },
  { id: "anthropic", name: "Anthropic", icon: "🧠", color: "bg-orange-500" },
  { id: "google", name: "Google AI", icon: "🔍", color: "bg-blue-500" },
  { id: "mistral", name: "Mistral", icon: "🌬️", color: "bg-purple-500" },
  { id: "groq", name: "Groq", icon: "⚡", color: "bg-yellow-500" },
];

const TIERS = {
  free: { name: "Free", icon: Zap, color: "text-gray-500", quota: "0" },
  pro: { name: "Pro", icon: Crown, color: "text-yellow-500", quota: "100K/mo" },
  enterprise: { name: "Enterprise", icon: Building2, color: "text-purple-500", quota: "Unlimited" },
};

export default function KeysSettingsPage() {
  const [keys, setKeys] = useState<APIKey[]>([]);
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [showAddKey, setShowAddKey] = useState(false);
  const [newKeyProvider, setNewKeyProvider] = useState("");
  const [newKeyValue, setNewKeyValue] = useState("");
  const [showKey, setShowKey] = useState<string | null>(null);
  const [hubEnabled, setHubEnabled] = useState(true);

  useEffect(() => {
    fetchKeys();
    fetchSubscription();
  }, []);

  const fetchKeys = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/keys/list`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (response.ok) {
        const data = await response.json();
        setKeys(data);
      }
    } catch (error) {
      console.error("Failed to fetch keys:", error);
    } finally {
      setLoading(false);
    }
  };

  const fetchSubscription = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/keys/subscription`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (response.ok) {
        const data = await response.json();
        setSubscription(data);
      }
    } catch (error) {
      console.error("Failed to fetch subscription:", error);
    }
  };

  const getToken = () => {
    return localStorage.getItem("auth_token") || "demo_token";
  };

  const handleAddKey = async () => {
    if (!newKeyProvider || !newKeyValue) return;

    try {
      const response = await fetch(`${API_BASE}/api/keys/add`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify({ provider: newKeyProvider, key: newKeyValue }),
      });

      if (response.ok) {
        setNewKeyProvider("");
        setNewKeyValue("");
        setShowAddKey(false);
        fetchKeys();
      }
    } catch (error) {
      console.error("Failed to add key:", error);
    }
  };

  const handleRemoveKey = async (provider: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/keys/${provider}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${getToken()}` },
      });

      if (response.ok) {
        fetchKeys();
      }
    } catch (error) {
      console.error("Failed to remove key:", error);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    try {
      const response = await fetch(`${API_BASE}/api/keys/sync`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (response.ok) {
        fetchKeys();
        fetchSubscription();
      }
    } catch (error) {
      console.error("Failed to sync:", error);
    } finally {
      setSyncing(false);
    }
  };

  const localKeys = keys.filter((k) => k.source === "user");
  const hubKeys = keys.filter((k) => k.source === "pooled");
  const tierInfo = subscription ? TIERS[subscription.tier as keyof typeof TIERS] : TIERS.free;
  const TierIcon = tierInfo.icon;

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Key className="h-8 w-8" />
            LLM API Keys
          </h1>
          <p className="text-muted-foreground mt-1">
            Manage your API keys for cloud LLM providers
          </p>
        </div>
        <Button onClick={handleSync} disabled={syncing}>
          <RefreshCw className={`h-4 w-4 mr-2 ${syncing ? "animate-spin" : ""}`} />
          Sync with Hub
        </Button>
      </div>

      {/* Subscription Card */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <TierIcon className={`h-6 w-6 ${tierInfo.color}`} />
              <div>
                <CardTitle className="text-xl">{tierInfo.name} Plan</CardTitle>
                <CardDescription>
                  {subscription?.tier === "free"
                    ? "Bring your own API keys"
                    : subscription?.tier === "pro"
                    ? "100,000 tokens/month pooled access"
                    : "Unlimited pooled access with SLA"}
                </CardDescription>
              </div>
            </div>
            {subscription?.tier === "free" && (
              <Button variant="outline">
                <Crown className="h-4 w-4 mr-2 text-yellow-500" />
                Upgrade to Pro
              </Button>
            )}
          </div>
        </CardHeader>
        {subscription && subscription.tier !== "free" && (
          <CardContent>
            <div className="space-y-2">
              <div className="flex justify-between text-sm">
                <span>Token Usage</span>
                <span>
                  {subscription.quota_used.toLocaleString()} / {subscription.quota === -1 ? "∞" : subscription.quota.toLocaleString()}
                </span>
              </div>
              <Progress
                value={subscription.quota === -1 ? 0 : (subscription.quota_used / subscription.quota) * 100}
                className="h-2"
              />
              <p className="text-xs text-muted-foreground">
                {subscription.quota_remaining === -1
                  ? "Unlimited tokens remaining"
                  : `${subscription.quota_remaining.toLocaleString()} tokens remaining this month`}
              </p>
            </div>
          </CardContent>
        )}
      </Card>

      <Tabs defaultValue="local" className="space-y-4">
        <TabsList>
          <TabsTrigger value="local" className="flex items-center gap-2">
            <HardDrive className="h-4 w-4" />
            Your Keys ({localKeys.length})
          </TabsTrigger>
          <TabsTrigger value="hub" className="flex items-center gap-2">
            <Cloud className="h-4 w-4" />
            Hub Keys ({hubKeys.length})
          </TabsTrigger>
          <TabsTrigger value="settings" className="flex items-center gap-2">
            <Shield className="h-4 w-4" />
            Settings
          </TabsTrigger>
        </TabsList>

        {/* Local Keys Tab */}
        <TabsContent value="local" className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Your API Keys</CardTitle>
                  <CardDescription>
                    Keys stored securely on your device. Never shared with NIS Hub.
                  </CardDescription>
                </div>
                <Button onClick={() => setShowAddKey(true)}>
                  <Plus className="h-4 w-4 mr-2" />
                  Add Key
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {showAddKey && (
                <div className="mb-6 p-4 border rounded-lg bg-muted/50">
                  <h4 className="font-medium mb-3">Add New API Key</h4>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-2">
                      <Label>Provider</Label>
                      <Select value={newKeyProvider} onValueChange={setNewKeyProvider}>
                        <SelectTrigger>
                          <SelectValue placeholder="Select provider" />
                        </SelectTrigger>
                        <SelectContent>
                          {PROVIDERS.map((p) => (
                            <SelectItem key={p.id} value={p.id}>
                              <span className="flex items-center gap-2">
                                <span>{p.icon}</span>
                                {p.name}
                              </span>
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-2">
                      <Label>API Key</Label>
                      <Input
                        type="password"
                        placeholder="sk-..."
                        value={newKeyValue}
                        onChange={(e) => setNewKeyValue(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="flex gap-2 mt-4">
                    <Button onClick={handleAddKey} disabled={!newKeyProvider || !newKeyValue}>
                      <Check className="h-4 w-4 mr-2" />
                      Save Key
                    </Button>
                    <Button variant="outline" onClick={() => setShowAddKey(false)}>
                      <X className="h-4 w-4 mr-2" />
                      Cancel
                    </Button>
                  </div>
                </div>
              )}

              {localKeys.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <Key className="h-12 w-12 mx-auto mb-3 opacity-50" />
                  <p>No API keys configured</p>
                  <p className="text-sm">Add your own keys to use cloud LLM providers</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {localKeys.map((key) => {
                    const provider = PROVIDERS.find((p) => p.id === key.provider);
                    return (
                      <div
                        key={key.provider}
                        className="flex items-center justify-between p-4 border rounded-lg"
                      >
                        <div className="flex items-center gap-3">
                          <div className={`w-10 h-10 rounded-full ${provider?.color || "bg-gray-500"} flex items-center justify-center text-white text-lg`}>
                            {provider?.icon || "?"}
                          </div>
                          <div>
                            <div className="font-medium">{provider?.name || key.provider}</div>
                            <div className="text-sm text-muted-foreground flex items-center gap-2">
                              <code className="bg-muted px-2 py-0.5 rounded">
                                {showKey === key.provider ? key.masked_key : "••••••••••••"}
                              </code>
                              <button
                                onClick={() => setShowKey(showKey === key.provider ? null : key.provider)}
                                className="text-muted-foreground hover:text-foreground"
                              >
                                {showKey === key.provider ? (
                                  <EyeOff className="h-4 w-4" />
                                ) : (
                                  <Eye className="h-4 w-4" />
                                )}
                              </button>
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-4">
                          <div className="text-right text-sm">
                            <div className="text-muted-foreground">
                              {key.usage_count || 0} requests
                            </div>
                            <div className="text-muted-foreground">
                              {(key.tokens_used || 0).toLocaleString()} tokens
                            </div>
                          </div>
                          <Badge variant={key.is_valid ? "default" : "destructive"}>
                            {key.is_valid ? "Valid" : "Invalid"}
                          </Badge>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => handleRemoveKey(key.provider)}
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Hub Keys Tab */}
        <TabsContent value="hub" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>NIS Hub Pooled Keys</CardTitle>
              <CardDescription>
                {subscription?.tier === "free"
                  ? "Upgrade to Pro to access Organica's pooled API keys"
                  : "Shared API keys provided by Organica AI Solutions"}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {subscription?.tier === "free" ? (
                <div className="text-center py-8">
                  <Crown className="h-12 w-12 mx-auto mb-3 text-yellow-500" />
                  <h3 className="font-semibold text-lg mb-2">Upgrade to Pro</h3>
                  <p className="text-muted-foreground mb-4 max-w-md mx-auto">
                    Get access to pooled API keys for OpenAI, Anthropic, and more.
                    No need to manage your own keys.
                  </p>
                  <div className="flex justify-center gap-4">
                    <Card className="w-48 p-4 border-2 border-yellow-500/50">
                      <div className="text-center">
                        <Crown className="h-8 w-8 mx-auto mb-2 text-yellow-500" />
                        <div className="font-bold text-lg">Pro</div>
                        <div className="text-2xl font-bold">$9.99</div>
                        <div className="text-sm text-muted-foreground">/month</div>
                        <ul className="text-sm mt-3 space-y-1 text-left">
                          <li>✓ 100K tokens/month</li>
                          <li>✓ All providers</li>
                          <li>✓ Email support</li>
                        </ul>
                      </div>
                    </Card>
                    <Card className="w-48 p-4 border-2 border-purple-500/50">
                      <div className="text-center">
                        <Building2 className="h-8 w-8 mx-auto mb-2 text-purple-500" />
                        <div className="font-bold text-lg">Enterprise</div>
                        <div className="text-2xl font-bold">Custom</div>
                        <div className="text-sm text-muted-foreground">pricing</div>
                        <ul className="text-sm mt-3 space-y-1 text-left">
                          <li>✓ Unlimited tokens</li>
                          <li>✓ Dedicated keys</li>
                          <li>✓ SLA guarantee</li>
                        </ul>
                      </div>
                    </Card>
                  </div>
                </div>
              ) : hubKeys.length === 0 ? (
                <div className="text-center py-8 text-muted-foreground">
                  <Cloud className="h-12 w-12 mx-auto mb-3 opacity-50" />
                  <p>No hub keys synced</p>
                  <p className="text-sm">Click &quot;Sync with Hub&quot; to fetch available keys</p>
                </div>
              ) : (
                <div className="space-y-3">
                  {hubKeys.map((key) => {
                    const provider = PROVIDERS.find((p) => p.id === key.provider);
                    return (
                      <div
                        key={key.provider}
                        className="flex items-center justify-between p-4 border rounded-lg bg-muted/30"
                      >
                        <div className="flex items-center gap-3">
                          <div className={`w-10 h-10 rounded-full ${provider?.color || "bg-gray-500"} flex items-center justify-center text-white text-lg`}>
                            {provider?.icon || "?"}
                          </div>
                          <div>
                            <div className="font-medium flex items-center gap-2">
                              {provider?.name || key.provider}
                              <Badge variant="secondary" className="text-xs">
                                <Cloud className="h-3 w-3 mr-1" />
                                Pooled
                              </Badge>
                            </div>
                            <div className="text-sm text-muted-foreground">
                              Managed by Organica AI Solutions
                            </div>
                          </div>
                        </div>
                        <Badge variant={key.is_valid ? "default" : "destructive"}>
                          {key.is_valid ? "Available" : "Unavailable"}
                        </Badge>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* Settings Tab */}
        <TabsContent value="settings" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Key Management Settings</CardTitle>
              <CardDescription>Configure how API keys are managed and used</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">NIS Hub Integration</div>
                  <div className="text-sm text-muted-foreground">
                    Sync keys and usage with NIS Hub cloud
                  </div>
                </div>
                <Switch checked={hubEnabled} onCheckedChange={setHubEnabled} />
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">Preferred Provider</div>
                  <div className="text-sm text-muted-foreground">
                    Default provider for LLM requests
                  </div>
                </div>
                <Select defaultValue="bitnet">
                  <SelectTrigger className="w-48">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="bitnet">BitNet (Local)</SelectItem>
                    <SelectItem value="llamacpp">llama.cpp (Local)</SelectItem>
                    <SelectItem value="ollama">Ollama (Local)</SelectItem>
                    {PROVIDERS.map((p) => (
                      <SelectItem key={p.id} value={p.id}>
                        {p.icon} {p.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">Auto-Sync</div>
                  <div className="text-sm text-muted-foreground">
                    Automatically sync with hub every 24 hours
                  </div>
                </div>
                <Switch defaultChecked />
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">Usage Tracking</div>
                  <div className="text-sm text-muted-foreground">
                    Track token usage per provider
                  </div>
                </div>
                <Switch defaultChecked />
              </div>

              <div className="pt-4 border-t">
                <h4 className="font-medium mb-3">Fallback Order</h4>
                <p className="text-sm text-muted-foreground mb-3">
                  When the preferred provider is unavailable, try these in order:
                </p>
                <div className="flex flex-wrap gap-2">
                  {["BitNet", "llama.cpp", "Ollama", "OpenAI", "Anthropic", "Google"].map(
                    (provider, i) => (
                      <Badge key={provider} variant="outline" className="cursor-move">
                        {i + 1}. {provider}
                      </Badge>
                    )
                  )}
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-destructive">Danger Zone</CardTitle>
              <CardDescription>Irreversible actions</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">Clear All Keys</div>
                  <div className="text-sm text-muted-foreground">
                    Remove all stored API keys from this device
                  </div>
                </div>
                <Button variant="destructive" size="sm">
                  Clear All
                </Button>
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium">Disconnect from Hub</div>
                  <div className="text-sm text-muted-foreground">
                    Unlink this device from NIS Hub
                  </div>
                </div>
                <Button variant="outline" size="sm">
                  Disconnect
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
