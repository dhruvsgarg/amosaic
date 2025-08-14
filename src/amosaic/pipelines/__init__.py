"""
AMosaic Pipelines Module

Clean, modular pipeline implementations that fully leverage the new architecture.

Key Components:
- StaticPipeline: Executes predefined component sequences
- GreedyPipeline: Dynamically selects components based on capabilities  
- RandomPipeline: Randomly selects components for testing and exploration
- PipelineFactory: Unified factory for creating all pipeline types
- Focused planners: StaticPlanner, GreedyPlanner, RandomPlanner

Each pipeline type has its own:
- Configuration class (StaticPipelineConfig, etc.)
- Implementation class (StaticPipeline, etc.)
- Factory class (StaticPipelineFactory, etc.)
- Dedicated planner (StaticPlanner, etc.)

This design fully leverages our new architecture components:
- ComponentRegistry for component discovery
- ExecutionEngine for execution management
- StateManager for state handling
- ValidationEngine for validation
"""

from .base import Pipeline
from .configs import StaticPipelineConfig, GreedyPipelineConfig, RandomPipelineConfig
from .implementations import StaticPipeline, GreedyPipeline, RandomPipeline
from .planners import StaticPlanner, GreedyPlanner, RandomPlanner
from .factory import (
    PipelineFactory,
    StaticPipelineFactory,
    GreedyPipelineFactory,
    RandomPipelineFactory,
    create_pipeline_from_config,
    validate_pipeline_config,
)

__all__ = [
    # Base class
    "Pipeline",
    # Configuration classes
    "StaticPipelineConfig",
    "GreedyPipelineConfig",
    "RandomPipelineConfig",
    # Pipeline implementations
    "StaticPipeline",
    "GreedyPipeline",
    "RandomPipeline",
    # Planner implementations
    "StaticPlanner",
    "GreedyPlanner",
    "RandomPlanner",
    # Factory classes
    "PipelineFactory",
    "StaticPipelineFactory",
    "GreedyPipelineFactory",
    "RandomPipelineFactory",
    # Utility functions
    "create_pipeline_from_config",
    "validate_pipeline_config",
]
