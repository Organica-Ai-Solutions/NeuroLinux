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
    return `http://${window.location.hostname}:8080`
  }
  return 'http://localhost:8080'
}

export function SystemChart() {
  const [data, setData] = useState<DataPoint[]>([])

  useEffect(() => {
    const API_BASE = getApiBase()
    
    // Fetch real metrics from API
    const fetchMetrics = async () => {
      try {
        const resp = await fetch(`${API_BASE}/v4/system/metrics`)
        if (resp.ok) {
          const metrics = await resp.json()
          setData(prev => {
            const newData = prev.length >= 30 ? [...prev.slice(1)] : [...prev]
            newData.push({
              time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
              cpu: metrics.cpu_usage || 0,
              memory: metrics.memory_usage || 0,
              network: (metrics.network_in || 0) + (metrics.network_out || 0),
            })
            return newData
          })
        }
      } catch (error) {
        console.error('Failed to fetch metrics for chart:', error)
      }
    }

    // Initial fetch
    fetchMetrics()

    // Update every 5 seconds with real data
    const interval = setInterval(fetchMetrics, 5000)

    return () => clearInterval(interval)
  }, [])

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <TrendingUp className="h-5 w-5" />
          System Performance
        </CardTitle>
        <CardDescription>
          Real-time CPU, memory, and network metrics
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
