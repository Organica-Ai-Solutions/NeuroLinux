"use client"

import { useState } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Input as _Input } from "@/components/ui/input"
import { Label as _Label } from "@/components/ui/label"
void _Input
void _Label
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { ScrollArea } from "@/components/ui/scroll-area"
import { 
  Play, Pause, Trash2, Clock, Calendar,
  Zap, FileText
} from "lucide-react"
import { API_BASE_URL } from "@/config/api"

interface Automation {
  id: string
  name: string
  description: string
  commands: string[]
  trigger: "manual" | "schedule" | "event"
  schedule?: string
  event?: string
  enabled: boolean
  lastRun?: string
}

interface ScheduledTask {
  id: string
  name: string
  cron: string
  command: string
  enabled: boolean
  nextRun?: string
}

const defaultAutomations: Automation[] = [
  {
    id: "patrol",
    name: "Patrol Mode",
    description: "Move in a square pattern scanning the area",
    commands: ["connect can", "move forward", "turn left", "move forward", "turn left", "move forward", "turn left", "move forward", "motor stop"],
    trigger: "manual",
    enabled: true
  },
  {
    id: "scan",
    name: "360° Scan",
    description: "Rotate and capture images in all directions",
    commands: ["take snapshot", "turn right", "take snapshot", "turn right", "take snapshot", "turn right", "take snapshot"],
    trigger: "manual",
    enabled: true
  },
  {
    id: "home",
    name: "Return Home",
    description: "Return to starting position",
    commands: ["motor stop", "arm position 0 0 0", "close gripper"],
    trigger: "manual",
    enabled: true
  },
  {
    id: "calibrate",
    name: "Calibration Sequence",
    description: "Run motor and sensor calibration",
    commands: ["connect can", "set speed 50", "move forward", "motor stop", "move backward", "motor stop", "open gripper", "close gripper"],
    trigger: "manual",
    enabled: true
  }
]

const defaultScheduledTasks: ScheduledTask[] = [
  { id: "1", name: "Health Check", cron: "*/5 * * * *", command: "status", enabled: true, nextRun: "5 min" },
  { id: "2", name: "Temperature Monitor", cron: "*/10 * * * *", command: "temperature", enabled: true, nextRun: "10 min" },
  { id: "3", name: "Hourly Snapshot", cron: "0 * * * *", command: "take snapshot", enabled: false, nextRun: "1 hour" }
]

export default function AutomationPage() {
  const [automations] = useState<Automation[]>(defaultAutomations)
  const [scheduledTasks, setScheduledTasks] = useState<ScheduledTask[]>(defaultScheduledTasks)
  const [runningAutomation, setRunningAutomation] = useState<string | null>(null)
  const [output, setOutput] = useState<string[]>([])
  const [newCommand] = useState("")
  void newCommand

  const runAutomation = async (automation: Automation) => {
    setRunningAutomation(automation.id)
    setOutput([`▶ Starting: ${automation.name}`])

    for (const cmd of automation.commands) {
      setOutput(prev => [...prev, `> ${cmd}`])
      try {
        const res = await fetch(`${API_BASE_URL}/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: cmd }),
          signal: AbortSignal.timeout(15000),
        })
        const data = await res.json()
        setOutput(prev => [...prev, `  ${data.response || data.content || "OK"}`])
        await new Promise(r => setTimeout(r, 1000)) // Delay between commands
      } catch (e) {
        setOutput(prev => [...prev, `  ✗ Error: ${e}`])
      }
    }

    setOutput(prev => [...prev, `✓ Completed: ${automation.name}`])
    setRunningAutomation(null)
  }

  const stopAutomation = () => {
    setRunningAutomation(null)
    setOutput(prev => [...prev, "⚠ Automation stopped by user"])
    // Send emergency stop
    fetch(`${API_BASE_URL}/chat`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: "emergency stop" }) })
  }

  const toggleTask = (id: string) => {
    setScheduledTasks(tasks => 
      tasks.map(t => t.id === id ? { ...t, enabled: !t.enabled } : t)
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight">Automation</h2>
        <p className="text-muted-foreground">Saved scripts and scheduled tasks</p>
      </div>

      <Tabs defaultValue="scripts" className="space-y-4">
        <TabsList>
          <TabsTrigger value="scripts">
            <Zap className="h-4 w-4 mr-2" />
            Automation Scripts
          </TabsTrigger>
          <TabsTrigger value="scheduled">
            <Calendar className="h-4 w-4 mr-2" />
            Scheduled Tasks
          </TabsTrigger>
          <TabsTrigger value="output">
            <FileText className="h-4 w-4 mr-2" />
            Output Log
          </TabsTrigger>
        </TabsList>

        <TabsContent value="scripts" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {automations.map(automation => (
              <Card key={automation.id}>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-lg">{automation.name}</CardTitle>
                    <Badge variant={automation.enabled ? "default" : "secondary"}>
                      {automation.trigger}
                    </Badge>
                  </div>
                  <CardDescription>{automation.description}</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="text-xs text-muted-foreground mb-3">
                    {automation.commands.length} commands
                  </div>
                  <div className="flex gap-2">
                    {runningAutomation === automation.id ? (
                      <Button variant="destructive" onClick={stopAutomation}>
                        <Pause className="h-4 w-4 mr-2" />
                        Stop
                      </Button>
                    ) : (
                      <Button 
                        onClick={() => runAutomation(automation)}
                        disabled={runningAutomation !== null}
                      >
                        <Play className="h-4 w-4 mr-2" />
                        Run
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        <TabsContent value="scheduled" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Scheduled Tasks</CardTitle>
              <CardDescription>Cron-based automated commands</CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {scheduledTasks.map(task => (
                  <div key={task.id} className="flex items-center justify-between p-3 border rounded-lg">
                    <div className="flex items-center gap-4">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => toggleTask(task.id)}
                      >
                        {task.enabled ? (
                          <Play className="h-4 w-4 text-green-500" />
                        ) : (
                          <Pause className="h-4 w-4 text-muted-foreground" />
                        )}
                      </Button>
                      <div>
                        <div className="font-medium">{task.name}</div>
                        <div className="text-sm text-muted-foreground">
                          <code className="bg-muted px-1 rounded">{task.cron}</code>
                          {" → "}
                          <code className="bg-muted px-1 rounded">{task.command}</code>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      {task.enabled && (
                        <div className="text-sm text-muted-foreground flex items-center gap-1">
                          <Clock className="h-3 w-3" />
                          Next: {task.nextRun}
                        </div>
                      )}
                      <Button variant="ghost" size="sm">
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="output">
          <Card>
            <CardHeader>
              <CardTitle>Automation Output</CardTitle>
              <CardDescription>Real-time execution log</CardDescription>
            </CardHeader>
            <CardContent>
              <ScrollArea className="h-[400px] w-full rounded-md border p-4">
                <pre className="text-sm font-mono">
                  {output.length > 0 ? output.join("\n") : "No automation output yet. Run an automation to see results."}
                </pre>
              </ScrollArea>
              <Button 
                variant="outline" 
                className="mt-4"
                onClick={() => setOutput([])}
              >
                Clear Log
              </Button>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
