"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Server, Cpu, Thermometer } from "lucide-react"
import type { Device } from "@/lib/api"

interface DevicesListProps {
  devices: Device[]
}

const platformIcons: Record<string, string> = {
  'raspberrypi5': '🍓',
  'jetson-orin-nano': '🟢',
  'x86-64': '💻',
}

const statusColors: Record<string, string> = {
  online: "bg-green-500",
  offline: "bg-gray-500",
  warning: "bg-yellow-500",
}

const statusBadgeVariants: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  online: "default",
  offline: "outline",
  warning: "secondary",
}

export function DevicesList({ devices }: DevicesListProps) {
  const formatLastSeen = (timestamp: string) => {
    const date = new Date(timestamp)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMins = Math.floor(diffMs / 60000)
    
    if (diffMins < 1) return "Just now"
    if (diffMins < 60) return `${diffMins}m ago`
    const diffHours = Math.floor(diffMins / 60)
    if (diffHours < 24) return `${diffHours}h ago`
    return `${Math.floor(diffHours / 24)}d ago`
  }

  return (
    <Card className="col-span-1">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Server className="h-5 w-5" />
          Edge Devices
        </CardTitle>
        <CardDescription>
          NeuroLinux devices running NIS Protocol
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[300px]">
          <div className="space-y-4">
            {devices.map((device) => (
              <div
                key={device.id}
                className="flex items-center justify-between p-3 rounded-lg border bg-card hover:bg-accent transition-colors"
              >
                <div className="flex items-center gap-3">
                  <Avatar className="h-10 w-10">
                    <AvatarFallback className="text-lg">
                      {platformIcons[device.platform] || '📟'}
                    </AvatarFallback>
                  </Avatar>
                  <div>
                    <p className="text-sm font-medium">{device.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {device.ip} • {formatLastSeen(device.lastSeen)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  {device.status === 'online' && device.metrics && (
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <div className="flex items-center gap-1">
                        <Cpu className="h-3 w-3" />
                        {device.metrics.cpu}%
                      </div>
                      <div className="flex items-center gap-1">
                        <Thermometer className="h-3 w-3" />
                        {device.metrics.temperature}°C
                      </div>
                    </div>
                  )}
                  <Badge variant={statusBadgeVariants[device.status]}>
                    <span className={`mr-1 h-2 w-2 rounded-full ${statusColors[device.status]}`} />
                    {device.status}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}
