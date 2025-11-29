"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Cpu, Play, Pause, RotateCcw, Activity, Clock, Layers } from "lucide-react"

const processes = [
  { pid: 1, name: 'neurokernel', status: 'running', cpu: 5, memory: 128, uptime: '2d 4h' },
  { pid: 234, name: 'agent-scheduler', status: 'running', cpu: 12, memory: 256, uptime: '2d 4h' },
  { pid: 567, name: 'ipc-broker', status: 'running', cpu: 3, memory: 64, uptime: '2d 4h' },
  { pid: 890, name: 'watchdog', status: 'running', cpu: 1, memory: 32, uptime: '2d 4h' },
  { pid: 1234, name: 'robotics-agent', status: 'running', cpu: 25, memory: 512, uptime: '1d 12h' },
  { pid: 1567, name: 'vision-agent', status: 'running', cpu: 45, memory: 1024, uptime: '1d 12h' },
  { pid: 1890, name: 'data-collector', status: 'running', cpu: 10, memory: 256, uptime: '1d 12h' },
]

export default function NeuroKernelPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">NeuroKernel</h2>
          <p className="text-muted-foreground">
            Rust-based agent process manager and scheduler
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline">
            <Pause className="mr-2 h-4 w-4" />
            Pause All
          </Button>
          <Button variant="outline">
            <RotateCcw className="mr-2 h-4 w-4" />
            Restart
          </Button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Kernel Status</CardTitle>
            <Cpu className="h-4 w-4 text-green-500" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-500">Running</div>
            <p className="text-xs text-muted-foreground">PID 1</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Processes</CardTitle>
            <Layers className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{processes.length}</div>
            <p className="text-xs text-muted-foreground">All healthy</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Uptime</CardTitle>
            <Clock className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">2d 4h</div>
            <p className="text-xs text-muted-foreground">Since last restart</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">IPC Messages</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">1.2K/s</div>
            <p className="text-xs text-muted-foreground">ZeroMQ</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Process Table</CardTitle>
          <CardDescription>Active NeuroKernel processes</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="grid grid-cols-6 text-sm font-medium text-muted-foreground border-b pb-2">
              <span>PID</span>
              <span>Process</span>
              <span>Status</span>
              <span>CPU</span>
              <span>Memory</span>
              <span>Uptime</span>
            </div>
            {processes.map((proc) => (
              <div key={proc.pid} className="grid grid-cols-6 items-center text-sm">
                <span className="font-mono">{proc.pid}</span>
                <span className="font-medium">{proc.name}</span>
                <Badge variant="outline" className="w-fit">
                  <span className="mr-1 h-2 w-2 rounded-full bg-green-500" />
                  {proc.status}
                </Badge>
                <div className="flex items-center gap-2">
                  <Progress value={proc.cpu} className="h-2 w-16" />
                  <span className="text-muted-foreground">{proc.cpu}%</span>
                </div>
                <span>{proc.memory} MB</span>
                <span className="text-muted-foreground">{proc.uptime}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Scheduler</CardTitle>
            <CardDescription>Agent scheduling configuration</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Algorithm</span>
              <span className="font-mono">Priority-based</span>
            </div>
            <div className="flex justify-between">
              <span>Time Slice</span>
              <span className="font-mono">10ms</span>
            </div>
            <div className="flex justify-between">
              <span>Max Agents</span>
              <span className="font-mono">32</span>
            </div>
            <div className="flex justify-between">
              <span>Preemption</span>
              <Badge variant="secondary">Enabled</Badge>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>IPC Configuration</CardTitle>
            <CardDescription>Inter-process communication</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between">
              <span>Protocol</span>
              <span className="font-mono">ZeroMQ</span>
            </div>
            <div className="flex justify-between">
              <span>Socket Type</span>
              <span className="font-mono">ROUTER/DEALER</span>
            </div>
            <div className="flex justify-between">
              <span>Buffer Size</span>
              <span className="font-mono">64 KB</span>
            </div>
            <div className="flex justify-between">
              <span>Encryption</span>
              <Badge variant="secondary">CurveZMQ</Badge>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
