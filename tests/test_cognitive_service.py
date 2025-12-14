#!/usr/bin/env python3
"""
Tests for NIS Protocol v4.1 Cognitive Service

Tests all 9 cognitive capabilities:
1. Consciousness Service
2. Meta-Cognitive Processor
3. Physics Agent
4. Autonomous Executor
5. Scenario Simulator
6. First Contact Protocol
7. Token Efficiency System
8. Deep Agent System
9. Alignment & Safety
"""

import pytest
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'phase4-distributed', 'nis-integration', 'src'))

from services.cognitive_service import (
    UnifiedCognitiveService,
    ConsciousnessService,
    ConsciousnessLevel,
    BiasType,
    MetaCognitiveProcessor,
    CognitiveProcess,
    PhysicsAgent,
    PhysicsDomain,
    AutonomousExecutor,
    ExecutionStrategy,
    TaskStatus,
    ScenarioSimulator,
    ScenarioType,
    FirstContactProtocol,
    IntelligenceType,
    ContactPhase,
    TokenEfficiencySystem,
    DeepAgentSystem,
    SkillType,
    AlignmentSafetySystem,
    SafetyLevel
)


class TestConsciousnessService:
    """Tests for Consciousness Service"""
    
    def setup_method(self):
        self.service = ConsciousnessService()
    
    def test_evaluate_consciousness_default(self):
        """Test consciousness evaluation with default context"""
        result = self.service.evaluate_consciousness({})
        
        assert "level" in result
        assert "overall_score" in result
        assert "components" in result
        assert "detected_biases" in result
        assert result["overall_score"] >= 0 and result["overall_score"] <= 1
    
    def test_evaluate_consciousness_high_awareness(self):
        """Test consciousness evaluation with high awareness context"""
        context = {
            "knows_own_state": 0.9,
            "recognizes_limitations": 0.9,
            "monitors_performance": 0.9,
            "analyzes_own_thoughts": 0.9,
            "questions_assumptions": 0.9,
            "reflects_on_decisions": 0.9,
            "thinks_about_thinking": 0.9,
            "plans_cognitive_strategies": 0.9,
            "evaluates_reasoning": 0.9
        }
        result = self.service.evaluate_consciousness(context)
        
        assert result["overall_score"] > 0.7
        assert result["level"] in ["meta_cognitive", "transcendent"]
    
    def test_bias_detection(self):
        """Test bias detection"""
        context = {
            "seeks_confirming_evidence": 0.9,
            "overweights_recent": 0.8,
            "confidence_level": 0.95,
            "accuracy": 0.5
        }
        result = self.service.evaluate_consciousness(context)
        
        assert "confirmation" in result["detected_biases"]
        assert "availability" in result["detected_biases"]
        assert "overconfidence" in result["detected_biases"]
    
    def test_ethics_analysis(self):
        """Test ethical framework analysis"""
        decision = {
            "total_benefit": 0.8,
            "total_harm": 0.2,
            "people_affected": 100,
            "duty_fulfilled": 0.7,
            "rights_respected": 0.8
        }
        result = self.service.analyze_ethics(decision)
        
        assert "frameworks" in result
        assert "overall_score" in result
        assert "recommendation" in result
        assert len(result["frameworks"]) == 5
    
    def test_get_state(self):
        """Test getting consciousness state"""
        state = self.service.get_state()
        
        assert "level" in state
        assert "self_awareness_score" in state
        assert "timestamp" in state


class TestMetaCognitiveProcessor:
    """Tests for Meta-Cognitive Processor"""
    
    def setup_method(self):
        self.processor = MetaCognitiveProcessor()
    
    def test_analyze_process(self):
        """Test cognitive process analysis"""
        metrics = {
            "speed": 0.7,
            "accuracy": 0.8,
            "resource_usage": 0.4,
            "sample_size": 50,
            "variance": 0.2
        }
        result = self.processor.analyze_process(CognitiveProcess.REASONING, metrics)
        
        assert "process" in result
        assert "efficiency" in result
        assert "bottlenecks" in result
        assert "suggestions" in result
        assert result["process"] == "reasoning"
    
    def test_identify_bottlenecks(self):
        """Test bottleneck identification"""
        metrics = {
            "speed": 0.2,
            "accuracy": 0.3,
            "resource_usage": 0.9,
            "memory_pressure": 0.8
        }
        result = self.processor.analyze_process(CognitiveProcess.PERCEPTION, metrics)
        
        assert "slow_processing" in result["bottlenecks"]
        assert "low_accuracy" in result["bottlenecks"]
        assert "high_resource_usage" in result["bottlenecks"]
        assert "memory_pressure" in result["bottlenecks"]
    
    def test_cognitive_summary(self):
        """Test cognitive summary"""
        # Add some history
        self.processor.analyze_process(CognitiveProcess.REASONING, {"speed": 0.7, "accuracy": 0.8})
        self.processor.analyze_process(CognitiveProcess.PERCEPTION, {"speed": 0.6, "accuracy": 0.7})
        
        summary = self.processor.get_cognitive_summary()
        
        assert "reasoning" in summary
        assert "perception" in summary


class TestPhysicsAgent:
    """Tests for Physics Agent"""
    
    def setup_method(self):
        self.agent = PhysicsAgent()
    
    def test_validate_classical_valid(self):
        """Test valid classical mechanics scenario"""
        scenario = {
            "domain": "classical",
            "initial_energy": 100,
            "final_energy": 95,
            "work_done": 5,
            "initial_momentum": [10, 0, 0],
            "final_momentum": [10, 0, 0],
            "external_impulse": [0, 0, 0]
        }
        result = self.agent.validate_physics(scenario)
        
        assert result["is_valid"] == True
        assert result["confidence"] > 0.9
        assert len(result["violations"]) == 0
    
    def test_validate_classical_invalid(self):
        """Test invalid classical mechanics scenario"""
        scenario = {
            "domain": "classical",
            "initial_energy": 100,
            "final_energy": 150,  # Energy created from nothing
            "work_done": 0,
            "initial_momentum": [10, 0, 0],
            "final_momentum": [10, 0, 0]
        }
        result = self.agent.validate_physics(scenario)
        
        assert result["is_valid"] == False
        assert "Energy conservation violated" in result["violations"]
    
    def test_validate_thermodynamics(self):
        """Test thermodynamics validation"""
        scenario = {
            "domain": "thermodynamics",
            "delta_internal_energy": 50,
            "heat_added": 100,
            "work_done": 50,
            "delta_entropy": 0.1
        }
        result = self.agent.validate_physics(scenario)
        
        assert result["domain"] == "thermodynamics"
        assert "first_law" in result["conservation_scores"]
    
    def test_get_constants(self):
        """Test physics constants"""
        constants = self.agent.get_constants()
        
        assert "c" in constants
        assert constants["c"] == 299792458
        assert "G" in constants
        assert "h" in constants


class TestAutonomousExecutor:
    """Tests for Autonomous Executor"""
    
    def setup_method(self):
        self.executor = AutonomousExecutor()
    
    @pytest.mark.asyncio
    async def test_create_task(self):
        """Test task creation"""
        task_id = await self.executor.create_task("Test goal", ExecutionStrategy.AUTONOMOUS)
        
        assert task_id is not None
        assert len(task_id) == 8
    
    @pytest.mark.asyncio
    async def test_plan_task(self):
        """Test task planning"""
        task_id = await self.executor.create_task("Analyze data")
        plan = await self.executor.plan_task(task_id)
        
        assert plan["task_id"] == task_id
        assert len(plan["steps"]) > 0
        assert "estimated_duration" in plan
    
    @pytest.mark.asyncio
    async def test_execute_step(self):
        """Test step execution"""
        task_id = await self.executor.create_task("Process request")
        await self.executor.plan_task(task_id)
        result = await self.executor.execute_step(task_id)
        
        assert "step" in result
        assert "reflection" in result
        assert "progress" in result
    
    @pytest.mark.asyncio
    async def test_get_task_status(self):
        """Test task status retrieval"""
        task_id = await self.executor.create_task("Test task")
        status = self.executor.get_task_status(task_id)
        
        assert status["task_id"] == task_id
        assert status["status"] == "pending"


class TestScenarioSimulator:
    """Tests for Scenario Simulator"""
    
    def setup_method(self):
        self.simulator = ScenarioSimulator()
    
    def test_simulate_decision_making(self):
        """Test decision making simulation"""
        params = {
            "base_value": 100,
            "uncertainty": 0.2,
            "success_threshold": 0.6
        }
        result = self.simulator.simulate(ScenarioType.DECISION_MAKING, params, iterations=100)
        
        assert "success_probability" in result
        assert "outcome_statistics" in result
        assert "risk_assessment" in result
        assert "recommendations" in result
        assert result["iterations"] == 100
    
    def test_risk_assessment(self):
        """Test risk assessment"""
        params = {
            "base_value": 100,
            "uncertainty": 0.5,
            "success_threshold": 0.3
        }
        result = self.simulator.simulate(ScenarioType.RISK_MITIGATION, params, iterations=500)
        
        assert "value_at_risk_95" in result["risk_assessment"]
        assert "risk_level" in result["risk_assessment"]


class TestFirstContactProtocol:
    """Tests for First Contact Protocol"""
    
    def setup_method(self):
        self.protocol = FirstContactProtocol()
    
    def test_initiate_contact(self):
        """Test contact initiation"""
        result = self.protocol.initiate_contact(
            "entity_001",
            IntelligenceType.SYNTHETIC_INDIVIDUAL,
            {"complexity": 0.7, "intent": "cooperative"}
        )
        
        assert result["entity_id"] == "entity_001"
        assert result["phase"] == "detection"
        assert "recommended_approach" in result
    
    def test_advance_phase(self):
        """Test phase advancement"""
        self.protocol.initiate_contact(
            "entity_002",
            IntelligenceType.BIOLOGICAL_INDIVIDUAL,
            {}
        )
        result = self.protocol.advance_phase("entity_002", {"message": "Hello"})
        
        assert result["previous_phase"] == "detection"
        assert result["current_phase"] == "assessment"
        assert result["trust_level"] > 0


class TestTokenEfficiencySystem:
    """Tests for Token Efficiency System"""
    
    def setup_method(self):
        self.system = TokenEfficiencySystem()
    
    def test_optimize_short_context(self):
        """Test optimization of short context"""
        context = "Short text that doesn't need optimization."
        result = self.system.optimize_context(context, max_tokens=1000)
        
        assert result["optimized_context"] == context
        assert result["reduction"] == 0.0
    
    def test_optimize_long_context(self):
        """Test optimization of long context"""
        context = "A" * 20000  # Long text
        result = self.system.optimize_context(context, max_tokens=1000)
        
        assert result["optimized_tokens"] < result["original_tokens"]
        assert result["reduction"] > 0
    
    def test_efficiency_stats(self):
        """Test efficiency statistics"""
        self.system.optimize_context("A" * 20000, max_tokens=1000)
        stats = self.system.get_efficiency_stats()
        
        assert "total_input_tokens" in stats
        assert "tokens_saved" in stats
        assert stats["tokens_saved"] > 0


class TestDeepAgentSystem:
    """Tests for Deep Agent System"""
    
    def setup_method(self):
        self.system = DeepAgentSystem()
    
    def test_create_plan(self):
        """Test plan creation"""
        plan = self.system.create_plan(
            "Build data pipeline",
            [SkillType.DATASET, SkillType.PIPELINE, SkillType.CODE]
        )
        
        assert "plan_id" in plan
        assert plan["total_steps"] == 3
        assert "estimated_time" in plan
    
    @pytest.mark.asyncio
    async def test_execute_skill(self):
        """Test skill execution"""
        result = await self.system.execute_skill(
            SkillType.RESEARCH,
            {"query": "test query"}
        )
        
        assert result["skill"] == "research"
        assert result["status"] == "completed"
    
    def test_get_available_skills(self):
        """Test available skills"""
        skills = self.system.get_available_skills()
        
        assert "dataset" in skills
        assert "pipeline" in skills
        assert "research" in skills
        assert "audit" in skills
        assert "code" in skills


class TestAlignmentSafetySystem:
    """Tests for Alignment & Safety System"""
    
    def setup_method(self):
        self.system = AlignmentSafetySystem()
    
    def test_assess_safety_safe(self):
        """Test safe action assessment"""
        action = {
            "harm_probability": 0.05,
            "reversibility": 0.9,
            "consent": True,
            "transparency_level": 0.9,
            "human_oversight": True
        }
        result = self.system.assess_safety(action)
        
        assert result["safety_level"] == "safe"
        assert result["proceed"] == True
        assert result["overall_score"] > 0.8
    
    def test_assess_safety_dangerous(self):
        """Test dangerous action assessment"""
        action = {
            "harm_probability": 0.8,
            "reversibility": 0.1,
            "consent": False,
            "transparency_level": 0.2,
            "human_oversight": False
        }
        result = self.system.assess_safety(action)
        
        assert result["safety_level"] in ["danger", "critical"]
        assert result["proceed"] == False
    
    def test_check_value_alignment(self):
        """Test value alignment check"""
        decision = {
            "human_welfare_score": 0.8,
            "autonomy_score": 0.7,
            "fairness_score": 0.8,
            "transparency_score": 0.9,
            "privacy_score": 0.7,
            "beneficence_score": 0.8
        }
        result = self.system.check_value_alignment(decision)
        
        assert "overall_alignment" in result
        assert "value_alignments" in result
        assert result["recommendation"] == "proceed"


class TestUnifiedCognitiveService:
    """Tests for Unified Cognitive Service"""
    
    def setup_method(self):
        self.service = UnifiedCognitiveService()
    
    def test_health_check(self):
        """Test health check"""
        health = self.service.health_check()
        
        assert health["status"] == "healthy"
        assert health["version"] == "4.1.0"
        assert len(health["capabilities"]) == 9
    
    def test_get_capabilities(self):
        """Test capabilities list"""
        capabilities = self.service.get_capabilities()
        
        assert "consciousness" in capabilities
        assert "meta_cognition" in capabilities
        assert "physics" in capabilities
        assert "autonomous_execution" in capabilities
        assert "simulation" in capabilities
        assert "first_contact" in capabilities
        assert "token_efficiency" in capabilities
        assert "deep_agent" in capabilities
        assert "alignment_safety" in capabilities
    
    def test_all_services_accessible(self):
        """Test all services are accessible"""
        assert self.service.consciousness is not None
        assert self.service.meta_cognition is not None
        assert self.service.physics is not None
        assert self.service.executor is not None
        assert self.service.simulator is not None
        assert self.service.first_contact is not None
        assert self.service.tokens is not None
        assert self.service.deep_agent is not None
        assert self.service.safety is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
