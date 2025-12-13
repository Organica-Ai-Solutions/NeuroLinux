"use client"

import { useEffect, useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Plug, 
  Unplug, 
  Send, 
  Trash2,
  RefreshCw,
  Activity
} from "lucide-react"

interface CANMessage {
  timestamp: string
  id: string
  data: string
  length: number
}

interface CANStatus {
  connected: boolean
  interface_type: string
  port: string | null
  arduino_detected: boolean
  socketcan_available: boolean
  messages_received?: number
}

// Dynamic API URL based on current hostname
const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}
const API_BASE = getApiBase()

export default function CANBusPage() {
  const [status, setStatus] = useState<CANStatus | null>(null)
  const [messages, setMessages] = useState<CANMessage[]>([])
  const [loading, setLoading] = useState(true)
  const [sendId, setSendId] = useState("0x100")
  const [sendData, setSendData] = useState("01020304")
  const [sending, setSending] = useState(false)

  const fetchStatus = async () => {
    try {
      const resp = await fetch(`${API_BASE}/v4/can/status`)
      const data = await resp.json()
      setStatus(data)
    } catch (error) {
      console.error("Failed to fetch CAN status:", error)
    }
  }

  const fetchMessages = async () => {
    try {
      const resp = await fetch(`${API_BASE}/v4/can/messages?limit=50`)
      const data = await resp.json()
      setMessages(data.messages || [])
    } catch (error) {
      console.error("Failed to fetch CAN messages:", error)
    }
  }

  useEffect(() => {
    const init = async () => {
      await fetchStatus()
      await fetchMessages()
      setLoading(false)
    }
    init()

    // Poll for updates
    const interval = setInterval(() => {
      fetchStatus()
      fetchMessages()
    }, 2000)

    return () => clearInterval(interval)
  }, [])

  const handleConnect = async () => {
    try {
      const resp = await fetch(`${API_BASE}/v4/can/connect`, { method: 'POST' })
      const data = await resp.json()
      setStatus(prev => prev ? { ...prev, connected: data.connected } : null)
    } catch (error) {
      console.error("Failed to connect:", error)
    }
  }

  const handleDisconnect = async () => {
    try {
      const resp = await fetch(`${API_BASE}/v4/can/disconnect`, { method: 'POST' })
      const data = await resp.json()
      setStatus(prev => prev ? { ...prev, connected: false } : null)
    } catch (error) {
      console.error("Failed to disconnect:", error)
    }
  }

  const handleSend = async () => {
    setSending(true)
    try {
      const msgId = parseInt(sendId, 16)
      const resp = await fetch(`${API_BASE}/v4/can/send?msg_id=${msgId}&data=${sendData}`, {
        method: 'POST'
      })
      const data = await resp.json()
      if (data.success) {
        // Refresh messages
        await fetchMessages()
      }
    } catch (error) {
      console.error("Failed to send:", error)
    } finally {
      setSending(false)
    }
  }

  const clearMessages = () => {
    setMessages([])
  }

  if (loading) {
    return <div className="flex items-center justify-center h-64">Loading...</div>
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">CAN Bus Control</h2>
          <p className="text-muted-foreground">
            Manage CAN bus communication with Arduino MCP2515
          </p>
        </div>
        <Button variant="outline" onClick={fetchStatus}>
          <RefreshCw className="mr-2 h-4 w-4" />
          Refresh
        </Button>
      </div>

      {/* Status Cards */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Connection</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-2">
              <Badge variant={status?.connected ? "default" : "secondary"}>
                {status?.connected ? "Connected" : "Disconnected"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Interface</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{status?.interface_type || "none"}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Port</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-lg font-mono">{status?.port || "N/A"}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium">Messages</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold">{messages.length}</p>
          </CardContent>
        </Card>
      </div>

      {/* Hardware Detection */}
      <Card>
        <CardHeader>
          <CardTitle>Hardware Detection</CardTitle>
          <CardDescription>Available CAN interfaces</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex gap-4">
            <div className="flex items-center gap-2">
              <div className={`h-3 w-3 rounded-full ${status?.arduino_detected ? 'bg-green-500' : 'bg-gray-400'}`} />
              <span>Arduino (USB)</span>
              {status?.arduino_detected && <span className="text-sm text-muted-foreground">/dev/ttyACM0</span>}
            </div>
            <div className="flex items-center gap-2">
              <div className={`h-3 w-3 rounded-full ${status?.socketcan_available ? 'bg-green-500' : 'bg-gray-400'}`} />
              <span>SocketCAN</span>
            </div>
          </div>
          
          <div className="flex gap-2 mt-4">
            {!status?.connected ? (
              <Button onClick={handleConnect} disabled={!status?.arduino_detected}>
                <Plug className="mr-2 h-4 w-4" />
                Connect
              </Button>
            ) : (
              <Button variant="destructive" onClick={handleDisconnect}>
                <Unplug className="mr-2 h-4 w-4" />
                Disconnect
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        {/* Send Message */}
        <Card>
          <CardHeader>
            <CardTitle>Send CAN Message</CardTitle>
            <CardDescription>Transmit a CAN frame</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-2">
              <Label htmlFor="msg-id">Message ID (hex)</Label>
              <Input
                id="msg-id"
                placeholder="0x100"
                value={sendId}
                onChange={(e) => setSendId(e.target.value)}
                className="font-mono"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="msg-data">Data (hex, max 8 bytes)</Label>
              <Input
                id="msg-data"
                placeholder="01020304"
                value={sendData}
                onChange={(e) => setSendData(e.target.value)}
                className="font-mono"
                maxLength={16}
              />
            </div>
            <Button 
              onClick={handleSend} 
              disabled={!status?.connected || sending}
              className="w-full"
            >
              <Send className="mr-2 h-4 w-4" />
              {sending ? "Sending..." : "Send Message"}
            </Button>
          </CardContent>
        </Card>

        {/* Message Log */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Message Log</CardTitle>
              <CardDescription>Recent CAN messages</CardDescription>
            </div>
            <Button variant="ghost" size="sm" onClick={clearMessages}>
              <Trash2 className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent>
            <ScrollArea className="h-[300px]">
              {messages.length === 0 ? (
                <div className="flex items-center justify-center h-full text-muted-foreground">
                  <Activity className="mr-2 h-4 w-4" />
                  No messages yet
                </div>
              ) : (
                <div className="space-y-2">
                  {messages.slice().reverse().map((msg, i) => (
                    <div key={i} className="flex items-center gap-2 text-sm font-mono p-2 bg-muted rounded">
                      <span className="text-muted-foreground">
                        {new Date(msg.timestamp).toLocaleTimeString()}
                      </span>
                      <Badge variant="outline">{msg.id}</Badge>
                      <span className="flex-1">{msg.data}</span>
                      <span className="text-muted-foreground">[{msg.length}]</span>
                    </div>
                  ))}
                </div>
              )}
            </ScrollArea>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
