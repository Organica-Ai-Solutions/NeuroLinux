"use client"

import { UnifiedTradingDashboard } from "@/components/trading/unified-trading-dashboard"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ExternalLink, BarChart3, Zap, Cpu, Shield, AlertTriangle } from "lucide-react"
import Link from "next/link"

export default function TradingPage() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Trading Systems</h2>
          <p className="text-muted-foreground">
            Unified dashboard for AI-powered trading systems
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Badge variant="outline" className="text-green-400 border-green-500/30">
            <Shield className="h-3 w-3 mr-1" />
            Paper Trading
          </Badge>
          <Button variant="outline" size="sm" asChild>
            <Link href="https://github.com/Organica-Ai-Solutions" target="_blank">
              <ExternalLink className="h-4 w-4 mr-2" />
              GitHub
            </Link>
          </Button>
        </div>
      </div>

      {/* Warning Banner */}
      <Card className="border-amber-500/30 bg-amber-500/5">
        <CardContent className="px-4 py-3">
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-amber-500 mt-0.5" />
            <div className="space-y-1">
              <p className="text-sm font-medium text-amber-400">Experimental Trading Systems</p>
              <p className="text-xs text-amber-500/80">
                These are development systems for research purposes only. Trading involves substantial risk of loss.
                Start with small amounts and test thoroughly. Monitor system performance closely.
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Unified Trading Dashboard */}
      <UnifiedTradingDashboard />

      {/* Individual System Links */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Cpu className="h-4 w-4 text-blue-500" />
              AlphaCortex
            </CardTitle>
            <CardDescription>
              AI-driven stock trading with DeepSeek LLM
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="text-xs text-muted-foreground">
                Features: Paper trading, Alpaca API integration, AI market analysis, position management
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" className="text-xs" asChild>
                  <Link href="http://localhost:5000" target="_blank">
                    <ExternalLink className="h-3 w-3 mr-1" />
                    Dashboard
                  </Link>
                </Button>
                <Button size="sm" variant="ghost" className="text-xs" asChild>
                  <Link href="http://localhost:5000/unified/status" target="_blank">
                    API Status
                  </Link>
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Zap className="h-4 w-4 text-purple-500" />
              ArbitrageMachine
            </CardTitle>
            <CardDescription>
              Cryptocurrency arbitrage across exchanges
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="text-xs text-muted-foreground">
                Features: Cross-exchange arbitrage, Claude AI integration, flash loans, multi-chain support
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" className="text-xs" asChild>
                  <Link href="http://localhost:8000" target="_blank">
                    <ExternalLink className="h-3 w-3 mr-1" />
                    Dashboard
                  </Link>
                </Button>
                <Button size="sm" variant="ghost" className="text-xs" asChild>
                  <Link href="http://localhost:8000/api/status" target="_blank">
                    API Status
                  </Link>
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <BarChart3 className="h-4 w-4 text-amber-500" />
              SmartPortfolio
            </CardTitle>
            <CardDescription>
              Market regime analysis and portfolio management
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              <div className="text-xs text-muted-foreground">
                Features: Macro market analysis, regime detection, portfolio optimization, risk management
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" className="text-xs" asChild>
                  <Link href="http://localhost:8002" target="_blank">
                    <ExternalLink className="h-3 w-3 mr-1" />
                    Dashboard
                  </Link>
                </Button>
                <Button size="sm" variant="ghost" className="text-xs" asChild>
                  <Link href="http://localhost:8002/api/status" target="_blank">
                    API Status
                  </Link>
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* System Architecture */}
      <Card>
        <CardHeader>
          <CardTitle>System Architecture</CardTitle>
          <CardDescription>
            How the unified trading system coordinates across services
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="grid gap-4 md:grid-cols-3 text-sm">
              <div className="space-y-2">
                <div className="font-medium text-blue-400">AlphaCortex Orchestrator</div>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Polls all 3 services every 30s
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Caches responses for performance
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Provides unified API endpoints
                  </li>
                </ul>
              </div>
              
              <div className="space-y-2">
                <div className="font-medium text-purple-400">Conflict Resolution</div>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    ARB conflict guard prevents overlap
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Skips buying symbols ARB is actively arbing
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Market regime injection into AI analysis
                  </li>
                </ul>
              </div>
              
              <div className="space-y-2">
                <div className="font-medium text-amber-400">Data Flow</div>
                <ul className="space-y-1 text-xs text-muted-foreground">
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Read-only coordination (no writes)
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Each system boots independently
                  </li>
                  <li className="flex items-center gap-1">
                    <div className="w-1.5 h-1.5 rounded-full bg-green-500"></div>
                    Graceful degradation on failures
                  </li>
                </ul>
              </div>
            </div>
            
            <div className="pt-4 border-t">
              <div className="text-xs text-muted-foreground">
                <span className="font-medium">Note:</span> All systems run independently. The orchestrator only reads status and portfolio data.
                This ensures system resilience - if one service fails, others continue operating normally.
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}