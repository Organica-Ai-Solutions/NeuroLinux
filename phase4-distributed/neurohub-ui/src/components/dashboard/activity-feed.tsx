"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Activity, Bot, Server, Settings } from "lucide-react"

interface ActivityItem {
  id: string
  type: string
  message: string
  timestamp: string
}

interface ActivityFeedProps {
  activities: ActivityItem[]
}

const typeIcons: Record<string, React.ElementType> = {
  agent: Bot,
  device: Server,
  system: Settings,
}

const typeColors: Record<string, string> = {
  agent: "text-blue-500",
  device: "text-purple-500",
  system: "text-green-500",
}

export function ActivityFeed({ activities }: ActivityFeedProps) {
  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp)
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Activity className="h-5 w-5" />
          Recent Activity
        </CardTitle>
        <CardDescription>
          Latest events from the NIS Protocol system
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[200px]">
          <div className="space-y-4">
            {activities.map((activity) => {
              const Icon = typeIcons[activity.type] || Activity
              return (
                <div key={activity.id} className="flex items-start gap-3">
                  <div className={`mt-0.5 ${typeColors[activity.type]}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="flex-1 space-y-1">
                    <p className="text-sm">{activity.message}</p>
                    <p className="text-xs text-muted-foreground">
                      {formatTime(activity.timestamp)}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}
