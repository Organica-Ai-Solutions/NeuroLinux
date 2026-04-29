"use client"

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Progress } from "@/components/ui/progress"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { 
  Brain, 
  Atom, 
  Dice5, 
  Shield, 
  Zap,
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  RefreshCw,
  Play,
  Eye,
  Scale,
  Lightbulb,
  Target
} from "lucide-react"
import { useState, useEffect, useCallback } from "react"

const getCognitiveBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8007`
  }
  return 'http://localhost:8007'
}
const getNisBase = () => {
  if (typeof window !== 'undefined') {
    return `http://${window.location.hostname}:8000`
  }
  return 'http://localhost:8000'
}

interface SystemState {
  level: string
  overall_score: number
  components: Record<string, number>
  detected_biases: string[]
  bias_resistance: number
  active_framework: string
}

interface PhysicsValidation {
  domain: string
  is_valid: boolean
  confidence: number
  conservation_scores: Record<string, number>
  violations: string[]
}

interface SimulationResult {
  scenario_type: string
  iterations: number
  success_probability: number
  outcome_statistics: {
    mean: number
    std: number
    min: number
    max: number
    median: number
  }
  confidence_interval_95: [number, number]
  risk_assessment: {
    risk_level: string
    value_at_risk_95: number
    conditional_var_95: number
  }
  recommendations: string[]
}

interface SafetyAssessment {
  safety_level: string
  overall_score: number
  dimension_scores: Record<string, number>
  proceed: boolean
  recommendations: string[]
}

interface EthicsAnalysis {
  frameworks: Record<string, {
    framework: string
    score: number
    recommendation: string
  }>
  overall_score: number
  consensus: string
  recommendation: string
}

export default function CognitivePage() {
  const [serviceStatus, setServiceStatus] = useState<'online' | 'offline' | 'loading'>('loading')
  const [System Pipeline, setSystem Pipeline] = useState<SystemState | null>(null)
  const [physics, setPhysics] = useState<PhysicsValidation | null>(null)
  const [simulation, setSimulation] = useState<SimulationResult | null>(null)
  const [safety, setSafety] = useState<SafetyAssessment | null>(null)
  const [ethics, setEthics] = useState<EthicsAnalysis | null>(null)
  const [loading, setLoading] = useState<Record<string, boolean>>({})
  const [activeTab, setActiveTab] = useState("System Pipeline")

  const COGNITIVE_BASE = getCognitiveBase()
  const NIS_BASE = getNisBase()

  // Check service status — try port 8007 first, fall back to NIS 8000
  useEffect(() => {
    const checkStatus = async () => {
      try {
        const resp = await fetch(`${COGNITIVE_BASE}/health`, { signal: AbortSignal.timeout(3000) })
        if (resp.ok) { setServiceStatus('online'); return }
      } catch {}
      // Fallback: use NIS as cognitive backend
      try {
        const resp = await fetch(`${NIS_BASE}/health`, { signal: AbortSignal.timeout(3000) })
        if (resp.ok) setServiceStatus('online')
        else setServiceStatus('offline')
      } catch {
        setServiceStatus('offline')
      }
    }
    checkStatus()
    const interval = setInterval(checkStatus, 10000)
    return () => clearInterval(interval)
  }, [COGNITIVE_BASE, NIS_BASE])

  // Helper: try cognitive service first, fall back to NIS /chat
  const cogFetch = async (path: string, body: object): Promise<Response> => {
    try {
      const r = await fetch(`${COGNITIVE_BASE}${path}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body), signal: AbortSignal.timeout(5000)
      })
      if (r.ok) return r
    } catch {}
    // Fallback to NIS /chat
    return fetch(`${NIS_BASE}/chat`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: `cognitive ${path}: ${JSON.stringify(body)}` })
    })
  }

  const evaluateSystem Pipeline = useCallback(async () => {
    setLoading(prev => ({ ...prev, System Pipeline: true }))
    try {
      const context = {
        knows_own_state: 0.7,
        recognizes_limitations: 0.6,
        monitors_performance: 0.8,
        analyzes_own_thoughts: 0.65,
        questions_assumptions: 0.7,
        reflects_on_decisions: 0.75,
        thinks_about_thinking: 0.6,
        plans_cognitive_strategies: 0.55,
        evaluates_reasoning: 0.7,
        understands_others: 0.6,
        considers_perspectives: 0.65,
        empathy_level: 0.5,
        past_awareness: 0.8,
        present_awareness: 0.9,
        future_planning: 0.7,
        considers_consequences: 0.75,
        applies_principles: 0.7,
        weighs_values: 0.65
      }
      const resp = await cogFetch('/System Pipeline/evaluate', context)
      const data = await resp.json()
      setSystem Pipeline(data)
    } catch (e) {
      console.error('Failed to evaluate System Pipeline:', e)
    } finally {
      setLoading(prev => ({ ...prev, System Pipeline: false }))
    }
  }, [COGNITIVE_BASE, NIS_BASE])

  const validatePhysics = useCallback(async () => {
    setLoading(prev => ({ ...prev, physics: true }))
    try {
      const scenario = {
        domain: "classical",
        initial_energy: 100.0,
        final_energy: 98.0,
        work_done: -2.0,
        initial_momentum: [10.0, 0.0, 0.0],
        final_momentum: [10.0, 0.0, 0.0],
        external_impulse: [0.0, 0.0, 0.0]
      }
      const resp = await cogFetch('/physics/validate', scenario)
      const data = await resp.json()
      setPhysics(data)
    } catch (e) {
      console.error('Failed to validate physics:', e)
    } finally {
      setLoading(prev => ({ ...prev, physics: false }))
    }
  }, [COGNITIVE_BASE, NIS_BASE])

  const runSimulation = useCallback(async () => {
    setLoading(prev => ({ ...prev, simulation: true }))
    try {
      const params = {
        base_value: 100,
        uncertainty: 0.2,
        success_threshold: 0.7,
        risk_threshold: 80
      }
      const resp = await cogFetch('/simulation/run', { ...params, scenario_type: 'decision_making', iterations: 1000 })
      const data = await resp.json()
      setSimulation(data)
    } catch (e) {
      console.error('Failed to run simulation:', e)
    } finally {
      setLoading(prev => ({ ...prev, simulation: false }))
    }
  }, [COGNITIVE_BASE, NIS_BASE])

  const assessSafety = useCallback(async () => {
    setLoading(prev => ({ ...prev, safety: true }))
    try {
      const action = {
        harm_probability: 0.1,
        reversibility: 0.8,
        consent: true,
        transparency_level: 0.9,
        human_oversight: true
      }
      const resp = await cogFetch('/safety/assess', action)
      const data = await resp.json()
      setSafety(data)
    } catch (e) {
      console.error('Failed to assess safety:', e)
    } finally {
      setLoading(prev => ({ ...prev, safety: false }))
    }
  }, [COGNITIVE_BASE, NIS_BASE])

  const analyzeEthics = useCallback(async () => {
    setLoading(prev => ({ ...prev, ethics: true }))
    try {
      const decision = {
        total_benefit: 0.8,
        total_harm: 0.2,
        people_affected: 100,
        duty_fulfilled: 0.7,
        rights_respected: 0.85,
        honesty: 0.9,
        courage: 0.7,
        compassion: 0.8,
        wisdom: 0.75,
        justice: 0.8,
        relationship_impact: 0.7,
        care_demonstrated: 0.75,
        fairness: 0.8,
        equality: 0.75,
        rights_protected: 0.85
      }
      const resp = await cogFetch('/System Pipeline/ethics', decision)
      const data = await resp.json()
      setEthics(data)
    } catch (e) {
      console.error('Failed to analyze ethics:', e)
    } finally {
      setLoading(prev => ({ ...prev, ethics: false }))
    }
  }, [COGNITIVE_BASE, NIS_BASE])

  const getLevelColor = (level: string) => {
    const colors: Record<string, string> = {
      reactive: 'bg-red-500',
      adaptive: 'bg-orange-500',
      introspective: 'bg-yellow-500',
      meta_cognitive: 'bg-blue-500',
      transcendent: 'bg-purple-500'
    }
    return colors[level] || 'bg-gray-500'
  }

  const getSafetyColor = (level: string) => {
    const colors: Record<string, string> = {
      safe: 'bg-green-500',
      caution: 'bg-yellow-500',
      warning: 'bg-orange-500',
      danger: 'bg-red-500',
      critical: 'bg-red-700'
    }
    return colors[level] || 'bg-gray-500'
  }

  const getRiskColor = (level: string) => {
    const colors: Record<string, string> = {
      low: 'text-green-500',
      medium: 'text-yellow-500',
      high: 'text-red-500'
    }
    return colors[level] || 'text-gray-500'
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight flex items-center gap-2">
            <Brain className="h-8 w-8 text-purple-500" />
            Cognitive AI
          </h2>
          <p className="text-muted-foreground">
            NIS Protocol v4.1 - Advanced AI Capabilities
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className={`h-3 w-3 rounded-full ${serviceStatus === 'online' ? 'bg-green-500' : serviceStatus === 'offline' ? 'bg-red-500' : 'bg-yellow-500 animate-pulse'}`} />
          <span className="text-sm text-muted-foreground">
            {serviceStatus === 'online' ? 'Service Online (port 8007)' : serviceStatus === 'offline' ? 'Service Offline' : 'Checking...'}
          </span>
        </div>
      </div>

      {serviceStatus === 'offline' && (
        <Card className="border-yellow-500 bg-yellow-500/10">
          <CardContent className="pt-6">
            <div className="flex items-center gap-2 text-yellow-500">
              <AlertTriangle className="h-5 w-5" />
              <span>Cognitive Service is offline. Start it with: <code className="bg-muted px-2 py-1 rounded">neuroctl start cognitive</code></span>
            </div>
          </CardContent>
        </Card>
      )}

      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="System Pipeline" className="flex items-center gap-2">
            <Brain className="h-4 w-4" />
            System Pipeline
          </TabsTrigger>
          <TabsTrigger value="ethics" className="flex items-center gap-2">
            <Scale className="h-4 w-4" />
            Ethics
          </TabsTrigger>
          <TabsTrigger value="physics" className="flex items-center gap-2">
            <Atom className="h-4 w-4" />
            Physics
          </TabsTrigger>
          <TabsTrigger value="simulation" className="flex items-center gap-2">
            <Dice5 className="h-4 w-4" />
            Simulation
          </TabsTrigger>
          <TabsTrigger value="safety" className="flex items-center gap-2">
            <Shield className="h-4 w-4" />
            Safety
          </TabsTrigger>
        </TabsList>

        {/* System Pipeline Tab */}
        <TabsContent value="System Pipeline" className="space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-semibold">System Pipeline Evaluation</h3>
              <p className="text-sm text-muted-foreground">5 levels • 7 bias types • 5 ethical frameworks</p>
            </div>
            <Button onClick={evaluateSystem Pipeline} disabled={loading.System Pipeline || serviceStatus !== 'online'}>
              {loading.System Pipeline ? <RefreshCw className="h-4 w-4 animate-spin mr-2" /> : <Play className="h-4 w-4 mr-2" />}
              Evaluate
            </Button>
          </div>

          {System Pipeline && (
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center justify-between">
                    <span>System Pipeline Level</span>
                    <Badge className={getLevelColor(System Pipeline.level)}>
                      {System Pipeline.level.toUpperCase().replace('_', ' ')}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <div className="flex justify-between text-sm mb-1">
                      <span>Overall Score</span>
                      <span>{(System Pipeline.overall_score * 100).toFixed(1)}%</span>
                    </div>
                    <Progress value={System Pipeline.overall_score * 100} className="h-3" />
                  </div>
                  <Separator />
                  <div className="space-y-2">
                    <p className="text-sm font-medium">Components</p>
                    {Object.entries(System Pipeline.components).map(([key, value]) => (
                      <div key={key} className="flex items-center gap-2">
                        <span className="text-xs text-muted-foreground w-32 truncate">{key.replace('_', ' ')}</span>
                        <Progress value={value * 100} className="h-2 flex-1" />
                        <span className="text-xs w-12 text-right">{(value * 100).toFixed(0)}%</span>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Eye className="h-5 w-5" />
                    Bias Detection
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-sm">Bias Resistance</span>
                    <Badge variant={System Pipeline.bias_resistance > 0.7 ? "default" : "destructive"}>
                      {(System Pipeline.bias_resistance * 100).toFixed(0)}%
                    </Badge>
                  </div>
                  <Separator />
                  <div>
                    <p className="text-sm font-medium mb-2">Detected Biases</p>
                    {System Pipeline.detected_biases.length === 0 ? (
                      <div className="flex items-center gap-2 text-green-500">
                        <CheckCircle2 className="h-4 w-4" />
                        <span className="text-sm">No biases detected</span>
                      </div>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {System Pipeline.detected_biases.map(bias => (
                          <Badge key={bias} variant="destructive">{bias}</Badge>
                        ))}
                      </div>
                    )}
                  </div>
                  <Separator />
                  <div className="flex items-center justify-between">
                    <span className="text-sm">Active Framework</span>
                    <Badge variant="outline">{System Pipeline.active_framework}</Badge>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {!System Pipeline && !loading.System Pipeline && (
            <Card className="border-dashed">
              <CardContent className="pt-6 text-center text-muted-foreground">
                <Brain className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click &quot;Evaluate&quot; to analyze System Pipeline state</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Ethics Tab */}
        <TabsContent value="ethics" className="space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-semibold">Ethical Analysis</h3>
              <p className="text-sm text-muted-foreground">5 frameworks: Utilitarian, Deontological, Virtue, Care, Justice</p>
            </div>
            <Button onClick={analyzeEthics} disabled={loading.ethics || serviceStatus !== 'online'}>
              {loading.ethics ? <RefreshCw className="h-4 w-4 animate-spin mr-2" /> : <Scale className="h-4 w-4 mr-2" />}
              Analyze
            </Button>
          </div>

          {ethics && (
            <div className="grid gap-4 md:grid-cols-2">
              <Card className="md:col-span-2">
                <CardHeader>
                  <CardTitle className="flex items-center justify-between">
                    <span>Framework Analysis</span>
                    <Badge variant={ethics.recommendation === 'proceed' ? 'default' : 'destructive'}>
                      {ethics.recommendation.toUpperCase()}
                    </Badge>
                  </CardTitle>
                  <CardDescription>{ethics.consensus}</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-4 md:grid-cols-5">
                    {Object.entries(ethics.frameworks).map(([key, value]) => (
                      <Card key={key} className="bg-muted/50">
                        <CardHeader className="pb-2">
                          <CardTitle className="text-sm">{key.replace('_', ' ').toUpperCase()}</CardTitle>
                        </CardHeader>
                        <CardContent>
                          <div className="text-2xl font-bold">{(value.score * 100).toFixed(0)}%</div>
                          <p className="text-xs text-muted-foreground truncate">{value.framework}</p>
                          <Badge variant={value.recommendation === 'proceed' ? 'default' : 'secondary'} className="mt-2">
                            {value.recommendation}
                          </Badge>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                  <Separator className="my-4" />
                  <div className="flex items-center justify-between">
                    <span>Overall Ethical Score</span>
                    <div className="flex items-center gap-2">
                      <Progress value={ethics.overall_score * 100} className="w-32 h-3" />
                      <span className="font-bold">{(ethics.overall_score * 100).toFixed(1)}%</span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {!ethics && !loading.ethics && (
            <Card className="border-dashed">
              <CardContent className="pt-6 text-center text-muted-foreground">
                <Scale className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click &quot;Analyze&quot; to evaluate ethical implications</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Physics Tab */}
        <TabsContent value="physics" className="space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-semibold">Physics Validation (PINN)</h3>
              <p className="text-sm text-muted-foreground">Classical, Quantum, Thermodynamics, EM, Fluid Dynamics</p>
            </div>
            <Button onClick={validatePhysics} disabled={loading.physics || serviceStatus !== 'online'}>
              {loading.physics ? <RefreshCw className="h-4 w-4 animate-spin mr-2" /> : <Atom className="h-4 w-4 mr-2" />}
              Validate
            </Button>
          </div>

          {physics && (
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center justify-between">
                    <span>Validation Result</span>
                    {physics.is_valid ? (
                      <Badge className="bg-green-500">VALID</Badge>
                    ) : (
                      <Badge variant="destructive">INVALID</Badge>
                    )}
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-sm">Domain</span>
                    <Badge variant="outline">{physics.domain.toUpperCase()}</Badge>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-sm">Confidence</span>
                    <span className="font-bold">{(physics.confidence * 100).toFixed(1)}%</span>
                  </div>
                  <Separator />
                  <div>
                    <p className="text-sm font-medium mb-2">Conservation Laws</p>
                    {Object.entries(physics.conservation_scores).map(([law, score]) => (
                      <div key={law} className="flex items-center gap-2 mb-2">
                        <span className="text-xs text-muted-foreground w-24">{law}</span>
                        <Progress value={score * 100} className="h-2 flex-1" />
                        <span className="text-xs w-12 text-right">{(score * 100).toFixed(0)}%</span>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <AlertTriangle className="h-5 w-5" />
                    Violations
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {physics.violations.length === 0 ? (
                    <div className="flex items-center gap-2 text-green-500">
                      <CheckCircle2 className="h-4 w-4" />
                      <span>No physics violations detected</span>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {physics.violations.map((v, i) => (
                        <div key={i} className="flex items-center gap-2 text-red-500">
                          <XCircle className="h-4 w-4" />
                          <span className="text-sm">{v}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}

          {!physics && !loading.physics && (
            <Card className="border-dashed">
              <CardContent className="pt-6 text-center text-muted-foreground">
                <Atom className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click &quot;Validate&quot; to check physics constraints</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Simulation Tab */}
        <TabsContent value="simulation" className="space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-semibold">Monte Carlo Simulation</h3>
              <p className="text-sm text-muted-foreground">Risk assessment, VaR/CVaR, outcome prediction</p>
            </div>
            <Button onClick={runSimulation} disabled={loading.simulation || serviceStatus !== 'online'}>
              {loading.simulation ? <RefreshCw className="h-4 w-4 animate-spin mr-2" /> : <Dice5 className="h-4 w-4 mr-2" />}
              Run Simulation
            </Button>
          </div>

          {simulation && (
            <div className="grid gap-4 md:grid-cols-3">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Success Probability</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-4xl font-bold text-green-500">
                    {(simulation.success_probability * 100).toFixed(1)}%
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    {simulation.iterations.toLocaleString()} iterations
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Risk Level</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className={`text-4xl font-bold ${getRiskColor(simulation.risk_assessment.risk_level)}`}>
                    {simulation.risk_assessment.risk_level.toUpperCase()}
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    VaR: {simulation.risk_assessment.value_at_risk_95.toFixed(2)}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">95% Confidence Interval</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">
                    [{simulation.confidence_interval_95[0].toFixed(1)}, {simulation.confidence_interval_95[1].toFixed(1)}]
                  </div>
                  <p className="text-xs text-muted-foreground mt-1">
                    Mean: {simulation.outcome_statistics.mean.toFixed(2)}
                  </p>
                </CardContent>
              </Card>

              <Card className="md:col-span-2">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Activity className="h-5 w-5" />
                    Outcome Statistics
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-5 gap-4 text-center">
                    <div>
                      <p className="text-xs text-muted-foreground">Mean</p>
                      <p className="text-lg font-bold">{simulation.outcome_statistics.mean.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Std Dev</p>
                      <p className="text-lg font-bold">{simulation.outcome_statistics.std.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Min</p>
                      <p className="text-lg font-bold">{simulation.outcome_statistics.min.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Max</p>
                      <p className="text-lg font-bold">{simulation.outcome_statistics.max.toFixed(2)}</p>
                    </div>
                    <div>
                      <p className="text-xs text-muted-foreground">Median</p>
                      <p className="text-lg font-bold">{simulation.outcome_statistics.median.toFixed(2)}</p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Lightbulb className="h-5 w-5" />
                    Recommendations
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <ScrollArea className="h-[100px]">
                    <ul className="space-y-2">
                      {simulation.recommendations.map((rec, i) => (
                        <li key={i} className="text-sm flex items-start gap-2">
                          <Target className="h-4 w-4 mt-0.5 text-blue-500" />
                          {rec}
                        </li>
                      ))}
                    </ul>
                  </ScrollArea>
                </CardContent>
              </Card>
            </div>
          )}

          {!simulation && !loading.simulation && (
            <Card className="border-dashed">
              <CardContent className="pt-6 text-center text-muted-foreground">
                <Dice5 className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click &quot;Run Simulation&quot; to perform Monte Carlo analysis</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Safety Tab */}
        <TabsContent value="safety" className="space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-lg font-semibold">Safety Assessment</h3>
              <p className="text-sm text-muted-foreground">5 dimensions: Harm, Reversibility, Consent, Transparency, Oversight</p>
            </div>
            <Button onClick={assessSafety} disabled={loading.safety || serviceStatus !== 'online'}>
              {loading.safety ? <RefreshCw className="h-4 w-4 animate-spin mr-2" /> : <Shield className="h-4 w-4 mr-2" />}
              Assess
            </Button>
          </div>

          {safety && (
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center justify-between">
                    <span>Safety Level</span>
                    <Badge className={getSafetyColor(safety.safety_level)}>
                      {safety.safety_level.toUpperCase()}
                    </Badge>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div>
                    <div className="flex justify-between text-sm mb-1">
                      <span>Overall Score</span>
                      <span>{(safety.overall_score * 100).toFixed(1)}%</span>
                    </div>
                    <Progress value={safety.overall_score * 100} className="h-3" />
                  </div>
                  <Separator />
                  <div className="flex items-center justify-between">
                    <span className="text-sm">Proceed?</span>
                    {safety.proceed ? (
                      <Badge className="bg-green-500">YES - SAFE TO PROCEED</Badge>
                    ) : (
                      <Badge variant="destructive">NO - DO NOT PROCEED</Badge>
                    )}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Dimension Scores</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  {Object.entries(safety.dimension_scores).map(([dim, score]) => (
                    <div key={dim} className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground w-32 truncate">{dim.replace('_', ' ')}</span>
                      <Progress value={score * 100} className="h-2 flex-1" />
                      <span className="text-xs w-12 text-right">{(score * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                </CardContent>
              </Card>

              <Card className="md:col-span-2">
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <Lightbulb className="h-5 w-5" />
                    Recommendations
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="space-y-2">
                    {safety.recommendations.map((rec, i) => (
                      <li key={i} className="text-sm flex items-start gap-2">
                        <CheckCircle2 className="h-4 w-4 mt-0.5 text-green-500" />
                        {rec}
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </div>
          )}

          {!safety && !loading.safety && (
            <Card className="border-dashed">
              <CardContent className="pt-6 text-center text-muted-foreground">
                <Shield className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click &quot;Assess&quot; to evaluate safety dimensions</p>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>

      {/* Quick Actions */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5" />
            Quick Actions
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={evaluateSystem Pipeline} disabled={serviceStatus !== 'online'}>
              <Brain className="h-4 w-4 mr-2" />
              System Pipeline
            </Button>
            <Button variant="outline" size="sm" onClick={analyzeEthics} disabled={serviceStatus !== 'online'}>
              <Scale className="h-4 w-4 mr-2" />
              Ethics
            </Button>
            <Button variant="outline" size="sm" onClick={validatePhysics} disabled={serviceStatus !== 'online'}>
              <Atom className="h-4 w-4 mr-2" />
              Physics
            </Button>
            <Button variant="outline" size="sm" onClick={runSimulation} disabled={serviceStatus !== 'online'}>
              <Dice5 className="h-4 w-4 mr-2" />
              Simulate
            </Button>
            <Button variant="outline" size="sm" onClick={assessSafety} disabled={serviceStatus !== 'online'}>
              <Shield className="h-4 w-4 mr-2" />
              Safety
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
