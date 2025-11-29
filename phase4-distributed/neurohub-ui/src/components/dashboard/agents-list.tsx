"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Bot, Eye, Database, Brain, Cog } from "lucide-react"
import type { Agent } from "@/lib/api"

interface AgentsListProps {
  agents: Agent[]
}

const agentIcons: Record<string, React.ElementType> = {
  'Robotics Agent': Cog,
  'Vision Agent': Eye,
  'Data Collector': Database,
  'Reasoning Agent': Brain,
  'Memory Agent': Brain,
}

const statusColors: Record<string, string> = {
  active: "bg-green-500",
  idle: "bg-yellow-500",
  error: "bg-red-500",
  offline: "bg-gray-500",
}

const statusBadgeVariants: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  active: "default",
  idle: "secondary",
  error: "destructive",
  offline: "outline",
}

export function AgentsList({ agents }: AgentsListProps) {
  return (
    <Card className="col-span-1">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Bot className="h-5 w-5" />
          NIS Agents
        </CardTitle>
        <CardDescription>
          Active agents in the NIS Protocol v4.0 system
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[300px]">
          <div className="space-y-4">
            {agents.map((agent) => {
              const Icon = agentIcons[agent.name] || Bot
              return (
                <div
                  key={agent.id}
                  className="flex items-center justify-between p-3 rounded-lg border bg-card hover:bg-accent transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <Avatar className="h-10 w-10">
                      <AvatarFallback className="bg-primary/10">
                        <Icon className="h-5 w-5 text-primary" />
                      </AvatarFallback>
                    </Avatar>
                    <div>
                      <p className="text-sm font-medium">{agent.name}</p>
                      <p className="text-xs text-muted-foreground">
                        {agent.type} • {agent.metrics?.tasks || 0} tasks
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="text-right text-xs text-muted-foreground">
                      <p>CPU: {agent.metrics?.cpu || 0}%</p>
                      <p>RAM: {agent.metrics?.memory || 0}MB</p>
                    </div>
                    <Badge variant={statusBadgeVariants[agent.status]}>
                      <span className={`mr-1 h-2 w-2 rounded-full ${statusColors[agent.status]}`} />
                      {agent.status}
                    </Badge>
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
