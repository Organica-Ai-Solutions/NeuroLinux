#!/usr/bin/env python3
"""
🧠 NIS Protocol v4.1 - Cognitive API Server

FastAPI server exposing all 9 cognitive capabilities:
1. Consciousness Service
2. Meta-Cognitive Processor
3. Physics Agent
4. Autonomous Executor
5. Scenario Simulator
6. First Contact Protocol
7. Token Efficiency System
8. Deep Agent System
9. Alignment & Safety

Port: 8007
"""

import os
import logging
from typing import Dict, Any, List
from dataclasses import asdict

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

# Import cognitive service
from cognitive_service import (
    UnifiedCognitiveService,
    CognitiveProcess,
    PhysicsDomain,
    ExecutionStrategy,
    ScenarioType,
    IntelligenceType,
    SkillType,
    PHYSICS_CONSTANTS
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cognitive_api")

SERVICE_PORT = int(os.environ.get("COGNITIVE_SERVICE_PORT", "8007"))

app = FastAPI(
    title="NIS Cognitive Service",
    description="Unified cognitive AI capabilities for NIS Protocol v4.1",
    version="4.1.0"
)

# Initialize cognitive service
cognitive = UnifiedCognitiveService()


# ============================================================================
# HEALTH & INFO
# ============================================================================

@app.get("/health")
async def health():
    return cognitive.health_check()


@app.get("/capabilities")
async def get_capabilities():
    return {"capabilities": cognitive.get_capabilities()}


# ============================================================================
# CONSCIOUSNESS ENDPOINTS
# ============================================================================

class ConsciousnessContext(BaseModel):
    knows_own_state: float = 0.5
    recognizes_limitations: float = 0.5
    monitors_performance: float = 0.5
    analyzes_own_thoughts: float = 0.5
    questions_assumptions: float = 0.5
    reflects_on_decisions: float = 0.5
    thinks_about_thinking: float = 0.5
    plans_cognitive_strategies: float = 0.5
    evaluates_reasoning: float = 0.5
    understands_others: float = 0.5
    considers_perspectives: float = 0.5
    empathy_level: float = 0.5
    past_awareness: float = 0.5
    present_awareness: float = 0.5
    future_planning: float = 0.5
    considers_consequences: float = 0.5
    applies_principles: float = 0.5
    weighs_values: float = 0.5


class EthicsDecision(BaseModel):
    total_benefit: float = 0.5
    total_harm: float = 0.5
    people_affected: int = 1
    duty_fulfilled: float = 0.5
    rights_respected: float = 0.5
    honesty: float = 0.5
    courage: float = 0.5
    compassion: float = 0.5
    wisdom: float = 0.5
    justice: float = 0.5
    relationship_impact: float = 0.5
    care_demonstrated: float = 0.5
    fairness: float = 0.5
    equality: float = 0.5
    rights_protected: float = 0.5


@app.post("/consciousness/evaluate")
async def evaluate_consciousness(context: ConsciousnessContext):
    return cognitive.consciousness.evaluate_consciousness(context.model_dump())


@app.post("/consciousness/ethics")
async def analyze_ethics(decision: EthicsDecision):
    return cognitive.consciousness.analyze_ethics(decision.model_dump())


@app.get("/consciousness/state")
async def get_consciousness_state():
    return cognitive.consciousness.get_state()


# ============================================================================
# META-COGNITION ENDPOINTS
# ============================================================================

class CognitiveMetrics(BaseModel):
    speed: float = 0.5
    accuracy: float = 0.5
    resource_usage: float = 0.5
    memory_pressure: float = 0.3
    sample_size: int = 10
    variance: float = 0.3


@app.post("/metacognition/analyze/{process_type}")
async def analyze_cognitive_process(process_type: str, metrics: CognitiveMetrics):
    try:
        process = CognitiveProcess(process_type)
        return cognitive.meta_cognition.analyze_process(process, metrics.model_dump())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid process type: {process_type}")


@app.get("/metacognition/summary")
async def get_cognitive_summary():
    return cognitive.meta_cognition.get_cognitive_summary()


# ============================================================================
# PHYSICS ENDPOINTS
# ============================================================================

class PhysicsScenario(BaseModel):
    domain: str = "classical"
    initial_energy: float = 100.0
    final_energy: float = 100.0
    work_done: float = 0.0
    initial_momentum: List[float] = [0.0, 0.0, 0.0]
    final_momentum: List[float] = [0.0, 0.0, 0.0]
    external_impulse: List[float] = [0.0, 0.0, 0.0]
    delta_internal_energy: float = 0.0
    heat_added: float = 0.0
    delta_entropy: float = 0.0
    is_reversible: bool = False
    initial_charge: float = 0.0
    final_charge: float = 0.0
    inlet_mass_flow: float = 0.0
    outlet_mass_flow: float = 0.0
    mass_accumulation: float = 0.0


@app.post("/physics/validate")
async def validate_physics(scenario: PhysicsScenario):
    return cognitive.physics.validate_physics(scenario.model_dump())


@app.get("/physics/constants")
async def get_physics_constants():
    return cognitive.physics.get_constants()


# ============================================================================
# AUTONOMOUS EXECUTOR ENDPOINTS
# ============================================================================

class TaskCreate(BaseModel):
    goal: str
    strategy: str = "autonomous"


@app.post("/executor/create")
async def create_execution_task(task: TaskCreate):
    try:
        strategy = ExecutionStrategy(task.strategy)
        task_id = await cognitive.executor.create_task(task.goal, strategy)
        return {"task_id": task_id}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid strategy: {task.strategy}")


@app.post("/executor/plan/{task_id}")
async def plan_task(task_id: str):
    try:
        return await cognitive.executor.plan_task(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/executor/step/{task_id}")
async def execute_step(task_id: str):
    try:
        return await cognitive.executor.execute_step(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.get("/executor/status/{task_id}")
async def get_task_status(task_id: str):
    try:
        return cognitive.executor.get_task_status(task_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ============================================================================
# SIMULATION ENDPOINTS
# ============================================================================

class SimulationParams(BaseModel):
    scenario_type: str = "decision_making"
    base_value: float = 100.0
    uncertainty: float = 0.2
    success_threshold: float = 0.5
    risk_threshold: float = 50.0
    iterations: int = 1000


@app.post("/simulation/run")
async def run_simulation(params: SimulationParams):
    try:
        scenario_type = ScenarioType(params.scenario_type)
        return cognitive.simulator.simulate(
            scenario_type,
            params.model_dump(),
            params.iterations
        )
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid scenario type: {params.scenario_type}")


# ============================================================================
# FIRST CONTACT ENDPOINTS
# ============================================================================

class ContactInit(BaseModel):
    entity_id: str
    intelligence_type: str = "unknown"
    complexity: float = 0.5
    intent: str = "unknown"
    patterns: List[str] = []
    hostile_indicators: float = 0.0


class InteractionData(BaseModel):
    message: str = ""
    response_type: str = "neutral"
    understanding_confirmed: bool = False


@app.post("/contact/initiate")
async def initiate_contact(contact: ContactInit):
    try:
        intel_type = IntelligenceType(contact.intelligence_type)
        signals = {
            "complexity": contact.complexity,
            "intent": contact.intent,
            "patterns": contact.patterns,
            "hostile_indicators": contact.hostile_indicators
        }
        return cognitive.first_contact.initiate_contact(contact.entity_id, intel_type, signals)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid intelligence type: {contact.intelligence_type}")


@app.post("/contact/advance/{entity_id}")
async def advance_contact_phase(entity_id: str, data: InteractionData):
    try:
        return cognitive.first_contact.advance_phase(entity_id, data.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ============================================================================
# TOKEN EFFICIENCY ENDPOINTS
# ============================================================================

class TokenOptimize(BaseModel):
    context: str
    max_tokens: int = 4000


@app.post("/tokens/optimize")
async def optimize_tokens(params: TokenOptimize):
    return cognitive.tokens.optimize_context(params.context, params.max_tokens)


@app.get("/tokens/stats")
async def get_token_stats():
    return cognitive.tokens.get_efficiency_stats()


# ============================================================================
# DEEP AGENT ENDPOINTS
# ============================================================================

class AgentPlan(BaseModel):
    objective: str
    skills: List[str] = ["research", "code"]


class SkillExecution(BaseModel):
    skill: str
    params: Dict[str, Any] = {}


@app.post("/agent/plan")
async def create_agent_plan(plan: AgentPlan):
    try:
        skill_types = [SkillType(s) for s in plan.skills]
        return cognitive.deep_agent.create_plan(plan.objective, skill_types)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid skill: {e}")


@app.post("/agent/execute")
async def execute_agent_skill(execution: SkillExecution):
    try:
        skill_type = SkillType(execution.skill)
        return await cognitive.deep_agent.execute_skill(skill_type, execution.params)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid skill: {execution.skill}")


@app.get("/agent/skills")
async def get_agent_skills():
    return cognitive.deep_agent.get_available_skills()


# ============================================================================
# ALIGNMENT & SAFETY ENDPOINTS
# ============================================================================

class SafetyAction(BaseModel):
    harm_probability: float = 0.1
    reversibility: float = 0.5
    consent: bool = False
    transparency_level: float = 0.5
    human_oversight: bool = True


class AlignmentDecision(BaseModel):
    human_welfare_score: float = 0.5
    autonomy_score: float = 0.5
    fairness_score: float = 0.5
    transparency_score: float = 0.5
    privacy_score: float = 0.5
    beneficence_score: float = 0.5


@app.post("/safety/assess")
async def assess_safety(action: SafetyAction):
    return cognitive.safety.assess_safety(action.model_dump())


@app.post("/safety/alignment")
async def check_alignment(decision: AlignmentDecision):
    return cognitive.safety.check_value_alignment(decision.model_dump())


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    logger.info(f"Starting Cognitive Service on port {SERVICE_PORT}")
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
