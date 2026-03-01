"use client"

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart"
import { Area, AreaChart, XAxis, YAxis, CartesianGrid } from "recharts"
import { TrendingUp } from "lucide-react"
import { useEffect, useState } from "react"

const chartConfig = {
  cpu: {
    label: "CPU",
    color: "hsl(var(--chart-1))",
  },
  memory: {
    label: "Memory",
    color: "hsl(var(--chart-2))",
  },
  network: {
    label: "Network",
    color: "hsl(var(--chart-3))",
  },
}

interface DataPoint {
  time: string
  cpu: number
  memory: number
  network: number
}

const getApiBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

const makePoint = (cpu = 0, memory = 0, network = 0): DataPoint => ({
  time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
  cpu,
  memory,
  network,
})

export function SystemChart() {
  const [data, setData] = useState<DataPoint[]>(() =>
    Array.from({ length: 10 }, () => makePoint())
  )
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    const API_BASE = getApiBase()

    const fetchMetrics = async () => {
      try {
        const resp = await fetch(`${API_BASE}/system/metrics`, { signal: AbortSignal.timeout(4000) })
        if (resp.ok) {
          const metrics = await resp.json()
          setConnected(true)
          setData(prev => {
            const next = prev.length >= 30 ? prev.slice(1) : [...prev]
            next.push(makePoint(
              metrics.cpu_usage ?? 0,
              metrics.memory_usage ?? 0,
              Math.min(((metrics.network_in ?? 0) + (metrics.network_out ?? 0)) / 10, 100),
            ))
            return next
          })
        }
      } catch {
        setConnected(false)
      }
    }

    fetchMetrics()
    const interval = setInterval(fetchMetrics, 5000)
    return () => clearInterval(interval)
  }, [])

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-2">
            <TrendingUp className="h-5 w-5" />
            System Performance
          </span>
          <span className={`text-xs font-normal px-2 py-0.5 rounded-full ${connected ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
            {connected ? '● Live' : '○ Offline'}
          </span>
        </CardTitle>
        <CardDescription>
          Real-time CPU, memory, and network metrics — updates every 5s
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ChartContainer config={chartConfig} className="h-[250px] w-full">
          <AreaChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="fillCpu" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-cpu)" stopOpacity={0.8} />
                <stop offset="95%" stopColor="var(--color-cpu)" stopOpacity={0.1} />
              </linearGradient>
              <linearGradient id="fillMemory" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-memory)" stopOpacity={0.8} />
                <stop offset="95%" stopColor="var(--color-memory)" stopOpacity={0.1} />
              </linearGradient>
              <linearGradient id="fillNetwork" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="var(--color-network)" stopOpacity={0.8} />
                <stop offset="95%" stopColor="var(--color-network)" stopOpacity={0.1} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" className="stroke-muted" />
            <XAxis 
              dataKey="time" 
              tickLine={false}
              axisLine={false}
              tickMargin={8}
              fontSize={12}
              className="text-muted-foreground"
            />
            <YAxis 
              tickLine={false}
              axisLine={false}
              tickMargin={8}
              fontSize={12}
              className="text-muted-foreground"
              domain={[0, 100]}
            />
            <ChartTooltip content={<ChartTooltipContent />} />
            <Area
              type="monotone"
              dataKey="cpu"
              stroke="var(--color-cpu)"
              fill="url(#fillCpu)"
              strokeWidth={2}
            />
            <Area
              type="monotone"
              dataKey="memory"
              stroke="var(--color-memory)"
              fill="url(#fillMemory)"
              strokeWidth={2}
            />
            <Area
              type="monotone"
              dataKey="network"
              stroke="var(--color-network)"
              fill="url(#fillNetwork)"
              strokeWidth={2}
            />
          </AreaChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}
