"""
Learning Layer Agents

This module contains agents responsible for learning and adaptation in the NIS Protocol.
"""

from .neuroplasticity_agent import NeuroplasticityAgent
from .learning_agent import LearningAgent
from .optimizer_agent import OptimizerAgent
from .autonomous_learning_system import (
    AutonomousLearningSystem,
    KnowledgeBase,
    CuriosityEngine,
    ExperimentManager,
    KnowledgeGap,
    Question,
    Experiment,
    Finding,
    create_autonomous_learning_system
)

__all__ = [
    "NeuroplasticityAgent",
    "LearningAgent",
    "OptimizerAgent",
    "AutonomousLearningSystem",
    "KnowledgeBase",
    "CuriosityEngine",
    "ExperimentManager",
    "KnowledgeGap",
    "Question",
    "Experiment",
    "Finding",
    "create_autonomous_learning_system"
] 