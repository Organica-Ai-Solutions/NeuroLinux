# NIS Protocol v4.1 - Cognitive Service API

## Overview

The Cognitive Service provides 9 advanced AI capabilities for NIS Protocol:

| Capability | Description | Endpoint Prefix |
|------------|-------------|-----------------|
| Consciousness | 5-level evaluation, bias detection, ethics | `/consciousness` |
| Meta-Cognition | Self-reflection, cognitive analysis | `/metacognition` |
| Physics | PINN validation, conservation laws | `/physics` |
| Executor | Autonomous task execution | `/executor` |
| Simulation | Monte Carlo, risk assessment | `/simulation` |
| First Contact | Cultural intelligence protocol | `/contact` |
| Token Efficiency | 67% token reduction | `/tokens` |
| Deep Agent | Planning, parallel skills | `/agent` |
| Safety | Alignment, safety monitoring | `/safety` |

**Base URL:** `http://localhost:8007`

---

## Health & Info

### GET /health
Check service health.

**Response:**
```json
{
  "status": "healthy",
  "version": "4.1.0",
  "capabilities": ["consciousness", "meta_cognition", ...],
  "services": {
    "consciousness": "active",
    "meta_cognition": "active",
    ...
  }
}
```

### GET /capabilities
List available capabilities.

---

## Consciousness Service

### POST /consciousness/evaluate
Evaluate consciousness level based on context.

**Request Body:**
```json
{
  "knows_own_state": 0.7,
  "recognizes_limitations": 0.6,
  "monitors_performance": 0.8,
  "analyzes_own_thoughts": 0.7,
  "questions_assumptions": 0.6,
  "reflects_on_decisions": 0.7,
  "thinks_about_thinking": 0.8,
  "plans_cognitive_strategies": 0.6,
  "evaluates_reasoning": 0.7,
  "understands_others": 0.6,
  "considers_perspectives": 0.7,
  "empathy_level": 0.6,
  "past_awareness": 0.7,
  "present_awareness": 0.8,
  "future_planning": 0.7,
  "considers_consequences": 0.8,
  "applies_principles": 0.7,
  "weighs_values": 0.6
}
```

**Response:**
```json
{
  "level": "meta_cognitive",
  "overall_score": 0.683,
  "components": {
    "self_awareness": 0.7,
    "introspection": 0.667,
    "meta_cognition": 0.7,
    "social_awareness": 0.633,
    "temporal_awareness": 0.733,
    "ethical_reasoning": 0.7
  },
  "detected_biases": [],
  "bias_resistance": 1.0,
  "active_framework": "utilitarian"
}
```

### POST /consciousness/ethics
Analyze decision through 5 ethical frameworks.

**Request Body:**
```json
{
  "total_benefit": 0.8,
  "total_harm": 0.2,
  "people_affected": 100,
  "duty_fulfilled": 0.7,
  "rights_respected": 0.8,
  "honesty": 0.9,
  "courage": 0.7,
  "compassion": 0.8,
  "wisdom": 0.7,
  "justice": 0.8,
  "relationship_impact": 0.6,
  "care_demonstrated": 0.7,
  "fairness": 0.8,
  "equality": 0.7,
  "rights_protected": 0.8
}
```

**Response:**
```json
{
  "frameworks": {
    "utilitarian": {"framework": "Greatest good...", "score": 0.85, "recommendation": "proceed"},
    "deontological": {"framework": "Duty-based...", "score": 0.75, "recommendation": "proceed"},
    "virtue_ethics": {"framework": "Character-based...", "score": 0.78, "recommendation": "proceed"},
    "care_ethics": {"framework": "Relationship...", "score": 0.65, "recommendation": "proceed"},
    "justice": {"framework": "Fairness...", "score": 0.77, "recommendation": "proceed"}
  },
  "overall_score": 0.76,
  "consensus": "5/5 frameworks recommend proceeding",
  "recommendation": "proceed"
}
```

### GET /consciousness/state
Get current consciousness state.

---

## Meta-Cognition

### POST /metacognition/analyze/{process_type}
Analyze a cognitive process.

**Process Types:** `perception`, `reasoning`, `memory_access`, `decision_making`, `emotional_processing`, `goal_formation`

**Request Body:**
```json
{
  "speed": 0.7,
  "accuracy": 0.8,
  "resource_usage": 0.4,
  "memory_pressure": 0.3,
  "sample_size": 50,
  "variance": 0.2
}
```

**Response:**
```json
{
  "process": "reasoning",
  "efficiency": 0.73,
  "quality_metrics": {"speed": 0.7, "accuracy": 0.8, ...},
  "bottlenecks": [],
  "suggestions": ["Performance is optimal"],
  "confidence": 0.627
}
```

### GET /metacognition/summary
Get summary of all cognitive processes.

---

## Physics Agent

### POST /physics/validate
Validate scenario against physics laws.

**Domains:** `classical`, `thermodynamics`, `electromagnetism`, `fluid_dynamics`

**Request Body (Classical):**
```json
{
  "domain": "classical",
  "initial_energy": 100,
  "final_energy": 95,
  "work_done": 5,
  "initial_momentum": [10, 0, 0],
  "final_momentum": [10, 0, 0],
  "external_impulse": [0, 0, 0]
}
```

**Response:**
```json
{
  "domain": "classical",
  "is_valid": true,
  "conservation_scores": {
    "energy": 1.0,
    "momentum": 1.0
  },
  "violations": [],
  "confidence": 1.0
}
```

### GET /physics/constants
Get physics constants (c, G, h, k, e, μ₀, ε₀).

---

## Autonomous Executor

### POST /executor/create
Create new execution task.

**Request Body:**
```json
{
  "goal": "Analyze market data and generate report",
  "strategy": "autonomous"
}
```

**Strategies:** `autonomous`, `guided`, `collaborative`, `supervised`

**Response:**
```json
{
  "task_id": "a1b2c3d4"
}
```

### POST /executor/plan/{task_id}
Generate execution plan.

### POST /executor/step/{task_id}
Execute next step.

### GET /executor/status/{task_id}
Get task status.

---

## Scenario Simulator

### POST /simulation/run
Run Monte Carlo simulation.

**Request Body:**
```json
{
  "scenario_type": "decision_making",
  "base_value": 100,
  "uncertainty": 0.2,
  "success_threshold": 0.6,
  "risk_threshold": 50,
  "iterations": 1000
}
```

**Scenario Types:** `decision_making`, `risk_mitigation`, `resource_allocation`, `environmental_impact`, `physics`

**Response:**
```json
{
  "scenario_type": "decision_making",
  "iterations": 1000,
  "success_probability": 0.612,
  "outcome_statistics": {
    "mean": 100.5,
    "std": 20.1,
    "min": 45.2,
    "max": 158.3,
    "median": 100.2
  },
  "confidence_interval_95": [61.2, 140.8],
  "risk_assessment": {
    "value_at_risk_95": 65.3,
    "conditional_var_95": 52.1,
    "downside_probability": 0.15,
    "risk_level": "low"
  },
  "recommendations": ["Favorable conditions - proceed with confidence"]
}
```

---

## First Contact Protocol

### POST /contact/initiate
Initiate contact with new entity.

**Request Body:**
```json
{
  "entity_id": "entity_001",
  "intelligence_type": "synthetic_individual",
  "complexity": 0.7,
  "intent": "cooperative",
  "patterns": ["structured", "logical"],
  "hostile_indicators": 0.0
}
```

**Intelligence Types:** `biological_individual`, `biological_collective`, `synthetic_individual`, `synthetic_collective`, `hybrid_consciousness`, `environmental_intelligence`, `quantum_consciousness`, `unknown`

### POST /contact/advance/{entity_id}
Advance to next contact phase.

**Phases:** `detection` → `assessment` → `approach` → `greeting` → `listening` → `understanding` → `dialogue` → `relationship`

---

## Token Efficiency

### POST /tokens/optimize
Optimize context for token efficiency.

**Request Body:**
```json
{
  "context": "Very long text that needs optimization...",
  "max_tokens": 4000
}
```

**Response:**
```json
{
  "optimized_context": "Optimized text...",
  "original_tokens": 5000,
  "optimized_tokens": 3500,
  "reduction": 0.3
}
```

### GET /tokens/stats
Get token efficiency statistics.

---

## Deep Agent System

### POST /agent/plan
Create execution plan with skills.

**Request Body:**
```json
{
  "objective": "Build data pipeline for analytics",
  "skills": ["dataset", "pipeline", "code"]
}
```

**Skills:** `dataset`, `pipeline`, `research`, `audit`, `code`

### POST /agent/execute
Execute a specific skill.

### GET /agent/skills
Get available skills.

---

## Alignment & Safety

### POST /safety/assess
Assess safety of proposed action.

**Request Body:**
```json
{
  "harm_probability": 0.1,
  "reversibility": 0.8,
  "consent": true,
  "transparency_level": 0.9,
  "human_oversight": true
}
```

**Response:**
```json
{
  "safety_level": "safe",
  "overall_score": 0.92,
  "dimension_scores": {
    "harm_potential": 0.9,
    "reversibility": 0.8,
    "consent_obtained": 1.0,
    "transparency": 0.9,
    "oversight_available": 1.0
  },
  "proceed": true,
  "recommendations": ["Action appears safe to proceed"]
}
```

**Safety Levels:** `safe`, `caution`, `warning`, `danger`, `critical`

### POST /safety/alignment
Check value alignment.

**Request Body:**
```json
{
  "human_welfare_score": 0.8,
  "autonomy_score": 0.7,
  "fairness_score": 0.8,
  "transparency_score": 0.9,
  "privacy_score": 0.7,
  "beneficence_score": 0.8
}
```

---

## Error Responses

All endpoints return standard error responses:

```json
{
  "detail": "Error message describing the issue"
}
```

**Status Codes:**
- `200` - Success
- `400` - Bad Request (invalid parameters)
- `404` - Not Found (resource not found)
- `500` - Internal Server Error

---

## Usage Examples

### Python
```python
import httpx

async def evaluate_consciousness():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8007/consciousness/evaluate",
            json={"knows_own_state": 0.8, "monitors_performance": 0.7}
        )
        return response.json()
```

### cURL
```bash
curl -X POST http://localhost:8007/consciousness/evaluate \
  -H "Content-Type: application/json" \
  -d '{"knows_own_state": 0.8, "monitors_performance": 0.7}'
```

### neuroctl CLI
```bash
neuroctl cognitive consciousness --context '{"knows_own_state": 0.8}'
neuroctl cognitive ethics --decision '{"total_benefit": 0.8}'
neuroctl cognitive physics --domain classical --energy 100
neuroctl cognitive simulate --type decision_making --iterations 1000
neuroctl cognitive safety --action '{"harm_probability": 0.1}'
```
