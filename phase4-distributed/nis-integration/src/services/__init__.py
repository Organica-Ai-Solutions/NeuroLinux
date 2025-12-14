#!/usr/bin/env python3
"""
NIS Protocol v4.1 - Services Module
Provides cognitive AI, consciousness, protocol bridge, and other enhanced services for universal AI coordination
"""

from .consciousness_service import (
    ConsciousnessService,
    ConsciousnessLevel,
    BiasType,
    EthicalFramework,
    ConsciousnessMetrics,
    BiasDetectionResult,
    EthicalAnalysis,
    create_consciousness_service
)

from .protocol_bridge_service import (
    ProtocolBridgeService,
    ProtocolType,
    MessageFormat,
    BridgeConfiguration,
    NISMessage,
    MCPTool,
    ATOAMessage,
    create_protocol_bridge_service
)

from .cognitive_service import (
    UnifiedCognitiveService,
    create_cognitive_service,
    # Consciousness (unified)
    ConsciousnessService as UnifiedConsciousnessService,
    ConsciousnessState,
    # Meta-cognition
    MetaCognitiveProcessor,
    CognitiveProcess,
    # Physics
    PhysicsAgent,
    PhysicsDomain,
    PHYSICS_CONSTANTS,
    # Executor
    AutonomousExecutor,
    ExecutionStrategy,
    TaskStatus,
    ExecutionTask,
    # Simulator
    ScenarioSimulator,
    ScenarioType,
    # First Contact
    FirstContactProtocol,
    ContactPhase,
    IntelligenceType,
    # Token Efficiency
    TokenEfficiencySystem,
    # Deep Agent
    DeepAgentSystem,
    SkillType,
    # Safety
    AlignmentSafetySystem,
    SafetyLevel
)

__all__ = [
    # Unified Cognitive Service (v4.1)
    'UnifiedCognitiveService',
    'create_cognitive_service',
    'UnifiedConsciousnessService',
    'ConsciousnessState',
    'MetaCognitiveProcessor',
    'CognitiveProcess',
    'PhysicsAgent',
    'PhysicsDomain',
    'PHYSICS_CONSTANTS',
    'AutonomousExecutor',
    'ExecutionStrategy',
    'TaskStatus',
    'ExecutionTask',
    'ScenarioSimulator',
    'ScenarioType',
    'FirstContactProtocol',
    'ContactPhase',
    'IntelligenceType',
    'TokenEfficiencySystem',
    'DeepAgentSystem',
    'SkillType',
    'AlignmentSafetySystem',
    'SafetyLevel',
    
    # Legacy Consciousness Service (v3.1)
    'ConsciousnessService',
    'ConsciousnessLevel',
    'BiasType',
    'EthicalFramework',
    'ConsciousnessMetrics',
    'BiasDetectionResult',
    'EthicalAnalysis',
    'create_consciousness_service',
    
    # Protocol Bridge Service
    'ProtocolBridgeService',
    'ProtocolType',
    'MessageFormat',
    'BridgeConfiguration',
    'NISMessage',
    'MCPTool',
    'ATOAMessage',
    'create_protocol_bridge_service'
]