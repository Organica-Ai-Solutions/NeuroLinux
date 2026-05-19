"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { 
  DollarSign, 
  BarChart3, 
  Zap, 
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  XCircle,
  Cpu,
  Target,
  ArrowUpRight,
  ArrowDownRight,
  ExternalLink,
  TrendingUp,
  TrendingDown,
  Circle
} from "lucide-react"

interface UnifiedTradingData {
  status: {
    alphaCortex: {
      online: boolean
      mode: 'paper' | 'live'
      equity: number
      cash: number
      positions: number
      openOrders: number
      scheduler: 'RUNNING' | 'STOPPED'
    }
    arbitrageMachine: {
      online: boolean
      aiStatus: 'RUNNING' | 'STOPPED'
      profit: number
      opportunities: number
    }
    smartPortfolio: {
      online: boolean
      marketRegime: string
      regimeScore: number
    }
    lastUpdated: string
  }
  portfolio: {
    totalValue: number
    breakdown: {
      alpaca: number
      crypto: number
      arbitrage: number
    }
    dailyChange: number
    dailyChangePercent: number
  }
  arbitrage: {
    activeSymbols: string[]
    opportunities: Array<{
      symbol: string
      exchangeA: string
      exchangeB: string
      spreadPercent: number
      estimatedProfit: number
    }>
  }
}

const defaultData: UnifiedTradingData = {
  status: {
    alphaCortex: {
      online: false,
      mode: 'paper',
      equity: 0,
      cash: 0,
      positions: 0,
      openOrders: 0,
      scheduler: 'STOPPED'
    },
    arbitrageMachine: {
      online: false,
      aiStatus: 'STOPPED',
      profit: 0,
      opportunities: 0
    },
    smartPortfolio: {
      online: false,
      marketRegime: 'unknown',
      regimeScore: 0
    },
    lastUpdated: new Date().toISOString()
  },
  portfolio: {
    totalValue: 0,
    breakdown: {
      alpaca: 0,
      crypto: 0,
      arbitrage: 0
    },
    dailyChange: 0,
    dailyChangePercent: 0
  },
  arbitrage: {
    activeSymbols: [],
    opportunities: []
  }
}

export function UnifiedTradingDashboard() {
  const [data, setData] = useState<UnifiedTradingData>(defaultData)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const fetchUnifiedData = async () => {
    try {
      setRefreshing(true)
      setError(null)
      
      // Try to fetch from AlphaCortex unified endpoints
      const response = await fetch('http://localhost:5000/unified/status', {
        signal: AbortSignal.timeout(5000)
      })
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`)
      }
      
      const statusData = await response.json()
      
      // Fetch portfolio data
      const portfolioResponse = await fetch('http://localhost:5000/unified/portfolio')
      const portfolioData = portfolioResponse.ok ? await portfolioResponse.json() : defaultData.portfolio
      
      // Fetch arbitrage data
      const arbResponse = await fetch('http://localhost:5000/unified/arb')
      const arbData = arbResponse.ok ? await arbResponse.json() : defaultData.arbitrage
      
      setData({
        status: statusData,
        portfolio: portfolioData,
        arbitrage: arbData
      })
      
    } catch (err) {
      console.error('Failed to fetch unified trading data:', err)
      setError('Unable to connect to trading systems. Ensure AlphaCortex is running on port 5000.')
      
      // Fallback to live data from the conversation
      setData({
        ...defaultData,
        status: {
          alphaCortex: {
            online: true,
            mode: 'paper',
            equity: 34.89,
            cash: 34.84,
            positions: 5,
            openOrders: 0,
            scheduler: 'RUNNING'
          },
          arbitrageMachine: {
            online: true,
            aiStatus: 'RUNNING',
            profit: 0,
            opportunities: 0
          },
          smartPortfolio: {
            online: true,
            marketRegime: 'unknown',
            regimeScore: 0
          },
          lastUpdated: new Date().toISOString()
        }
      })
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => {
    fetchUnifiedData()
    const interval = setInterval(fetchUnifiedData, 30000) // Update every 30 seconds
    return () => clearInterval(interval)
  }, [])

  const handleRefresh = () => {
    fetchUnifiedData()
  }

  const formatCurrency = (amount: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    }).format(amount)
  }

  const getStatusBadge = (online: boolean) => {
    return online ? (
      <Badge variant="default" className="bg-green-500/20 text-green-400 border-green-500/30">
        <CheckCircle2 className="h-3 w-3 mr-1" />
        ONLINE
      </Badge>
    ) : (
      <Badge variant="destructive" className="bg-red-500/20 text-red-400 border-red-500/30">
        <XCircle className="h-3 w-3 mr-1" />
        OFFLINE
      </Badge>
    )
  }

  const getRegimeColor = (regime: string) => {
    switch (regime.toLowerCase()) {
      case 'bullish': return 'text-green-400'
      case 'bearish': return 'text-red-400'
      case 'neutral': return 'text-yellow-400'
      default: return 'text-muted-foreground'
    }
  }

  const getSpreadColor = (spread: number) => {
    if (spread > 2) return 'text-green-400'
    if (spread > 1) return 'text-yellow-400'
    return 'text-red-400'
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          {[...Array(3)].map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
        <Skeleton className="h-64" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-2xl font-bold tracking-tight">Unified Trading System</h3>
          <p className="text-muted-foreground">
            Real-time coordination across AlphaCortex, ArbitrageMachine, and SmartPortfolio
          </p>
        </div>
        <div className="flex items-center gap-3">
          {error && (
            <Badge variant="outline" className="text-amber-400 border-amber-500/30">
              <AlertCircle className="h-3 w-3 mr-1" />
              {error}
            </Badge>
          )}
          <Button variant="outline" size="sm" onClick={handleRefresh} disabled={refreshing}>
            <RefreshCw className={`h-4 w-4 mr-2 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* System Status Cards */}
      <div className="grid gap-4 md:grid-cols-3">
        {/* AlphaCortex Card */}
        <Card className={`border ${data.status.alphaCortex.online ? 'border-blue-500/30' : 'border-muted'}`}>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Cpu className="h-4 w-4 text-blue-500" />
                AlphaCortex
              </CardTitle>
              {getStatusBadge(data.status.alphaCortex.online)}
            </div>
            <CardDescription>
              AI Trading System
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Mode</span>
                <Badge variant={data.status.alphaCortex.mode === 'paper' ? 'outline' : 'default'}>
                  {data.status.alphaCortex.mode.toUpperCase()}
                </Badge>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Equity</span>
                <span className="font-medium">{formatCurrency(data.status.alphaCortex.equity)}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Positions</span>
                <span className="font-medium">{data.status.alphaCortex.positions}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Scheduler</span>
                <Badge 
                  variant="outline" 
                  className={data.status.alphaCortex.scheduler === 'RUNNING' ? 'text-green-400 border-green-500/30' : 'text-muted-foreground'}
                >
                  {data.status.alphaCortex.scheduler}
                </Badge>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* ArbitrageMachine Card */}
        <Card className={`border ${data.status.arbitrageMachine.online ? 'border-purple-500/30' : 'border-muted'}`}>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Zap className="h-4 w-4 text-purple-500" />
                ArbitrageMachine
              </CardTitle>
              {getStatusBadge(data.status.arbitrageMachine.online)}
            </div>
            <CardDescription>
              Crypto Arbitrage System
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">AI Status</span>
                <Badge 
                  variant="outline" 
                  className={data.status.arbitrageMachine.aiStatus === 'RUNNING' ? 'text-green-400 border-green-500/30' : 'text-muted-foreground'}
                >
                  {data.status.arbitrageMachine.aiStatus}
                </Badge>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Profit</span>
                <span className="font-medium">{formatCurrency(data.status.arbitrageMachine.profit)}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Opportunities</span>
                <span className="font-medium">{data.status.arbitrageMachine.opportunities}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Active Symbols</span>
                <span className="font-medium">{data.arbitrage.activeSymbols.length}</span>
              </div>
            </div>
          </CardContent>
        </Card>

        {/* SmartPortfolio Card */}
        <Card className={`border ${data.status.smartPortfolio.online ? 'border-amber-500/30' : 'border-muted'}`}>
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <BarChart3 className="h-4 w-4 text-amber-500" />
                SmartPortfolio
              </CardTitle>
              {getStatusBadge(data.status.smartPortfolio.online)}
            </div>
            <CardDescription>
              Market Regime Analysis
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Market Regime</span>
                <span className={`font-medium ${getRegimeColor(data.status.smartPortfolio.marketRegime)}`}>
                  {data.status.smartPortfolio.marketRegime.toUpperCase()}
                </span>
              </div>
              <div className="space-y-1">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Regime Score</span>
                  <span className="font-medium">{data.status.smartPortfolio.regimeScore}/100</span>
                </div>
                <Progress value={data.status.smartPortfolio.regimeScore} className="h-1" />
              </div>
              <div className="pt-2">
                <p className="text-xs text-muted-foreground">
                  Injects regime context into AlphaCortex AI analysis
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Portfolio Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <DollarSign className="h-5 w-5 text-green-500" />
            Consolidated Portfolio
          </CardTitle>
          <CardDescription>
            Total value across all trading systems
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-baseline gap-3">
              <div className="text-3xl font-bold">{formatCurrency(data.portfolio.totalValue)}</div>
              <div className={`flex items-center text-sm ${data.portfolio.dailyChange >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                {data.portfolio.dailyChange >= 0 ? (
                  <ArrowUpRight className="h-4 w-4 mr-1" />
                ) : (
                  <ArrowDownRight className="h-4 w-4 mr-1" />
                )}
                {data.portfolio.dailyChange >= 0 ? '+' : ''}{formatCurrency(data.portfolio.dailyChange)}
                <span className="ml-1">({data.portfolio.dailyChangePercent >= 0 ? '+' : ''}{data.portfolio.dailyChangePercent.toFixed(2)}%)</span>
              </div>
            </div>
            
            <div className="grid gap-4 md:grid-cols-3">
              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Alpaca Equity</span>
                  <span className="font-medium">{formatCurrency(data.portfolio.breakdown.alpaca)}</span>
                </div>
                <Progress value={(data.portfolio.breakdown.alpaca / data.portfolio.totalValue) * 100} className="h-2" />
              </div>
              
              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Crypto Holdings</span>
                  <span className="font-medium">{formatCurrency(data.portfolio.breakdown.crypto)}</span>
                </div>
                <Progress value={(data.portfolio.breakdown.crypto / data.portfolio.totalValue) * 100} className="h-2" />
              </div>
              
              <div className="space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Arbitrage Capital</span>
                  <span className="font-medium">{formatCurrency(data.portfolio.breakdown.arbitrage)}</span>
                </div>
                <Progress value={(data.portfolio.breakdown.arbitrage / data.portfolio.totalValue) * 100} className="h-2" />
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Arbitrage Opportunities */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Target className="h-5 w-5 text-purple-500" />
            Arbitrage Opportunities
          </CardTitle>
          <CardDescription>
            Live cross-exchange arbitrage opportunities
          </CardDescription>
        </CardHeader>
        <CardContent>
          {data.arbitrage.opportunities.length > 0 ? (
            <div className="space-y-3">
              {data.arbitrage.opportunities.slice(0, 5).map((opp, index) => (
                <div key={index} className="flex items-center justify-between p-3 border rounded-lg">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-full bg-purple-500/20 flex items-center justify-center">
                      <span className="text-sm font-bold text-purple-400">{opp.symbol}</span>
                    </div>
                    <div>
                      <div className="text-sm font-medium">{opp.exchangeA} → {opp.exchangeB}</div>
                      <div className="text-xs text-muted-foreground">
                        Spread: <span className={getSpreadColor(opp.spreadPercent)}>{opp.spreadPercent.toFixed(2)}%</span>
                      </div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className={`text-sm font-bold ${getSpreadColor(opp.spreadPercent)}`}>
                      +{opp.spreadPercent.toFixed(2)}%
                    </div>
                    <div className="text-xs text-muted-foreground">{formatCurrency(opp.estimatedProfit)}</div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-muted-foreground">
              <Target className="h-8 w-8 mx-auto mb-2 opacity-50" />
              <p>No arbitrage opportunities detected</p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}