"""
AMosaic Core Module

This module contains the core execution engine and component management
logic extracted from the original Orchestrator and Registry classes.

Key Components:
- ExecutionEngine: Core workflow execution logic
- ComponentManager: Component lifecycle and metadata management
- StateManager: Workflow state management
- ValidationEngine: Input/output validation logic
"""

from .execution_engine import ExecutionEngine, ExecutionConfig
from .component_manager import ComponentManager, ComponentLoader
from .state_manager import StateManager, ExecutionState
from .validation_engine import ValidationEngine, ValidationResult

__all__ = [
    "ExecutionEngine",
    "ExecutionConfig",
    "ComponentManager",
    "ComponentLoader",
    "StateManager",
    "ExecutionState",
    "ValidationEngine",
    "ValidationResult",
]
