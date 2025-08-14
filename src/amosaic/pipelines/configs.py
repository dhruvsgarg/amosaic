"""
Pipeline Configuration Classes

Clean, typed configuration classes for different pipeline types.
Each pipeline has its own focused configuration structure.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from ..interfaces.pipeline import PipelineConfig


@dataclass
class StaticPipelineConfig(PipelineConfig):
    """Configuration for static pipeline execution"""

    # Pipeline type (inherited field with default)
    type: str = "static"

    # Pipeline metadata
    name: str = "static_pipeline"
    version: str = "1.0.0"
    description: str = "Static pipeline with predefined component sequence"

    # Static execution plan
    component_plan: List[str] = field(default_factory=list)

    # Execution settings
    execution_strategy: str = "sequential"  # sequential, parallel
    error_handling: str = "fail_fast"  # fail_fast, continue, skip
    timeout_seconds: Optional[float] = None

    # State management
    initial_state: Dict[str, Any] = field(default_factory=dict)
    state_transformations: Dict[str, str] = field(default_factory=dict)

    # Validation
    validate_plan: bool = True
    required_capabilities: List[str] = field(default_factory=list)


@dataclass
class GreedyPipelineConfig(PipelineConfig):
    """Configuration for greedy pipeline execution"""

    # Pipeline type (inherited field with default)
    type: str = "greedy"

    # Pipeline metadata
    name: str = "greedy_pipeline"
    version: str = "1.0.0"
    description: str = "Greedy pipeline with capability-based component selection"

    # Component selection
    required_capabilities: List[str] = field(default_factory=list)
    selection_criteria: Dict[str, Any] = field(default_factory=dict)

    # Search and filtering
    search_query: Optional[str] = None
    component_filters: Dict[str, Any] = field(default_factory=dict)
    max_components_per_capability: int = 1

    # Execution settings
    execution_strategy: str = "sequential"
    error_handling: str = "fail_fast"
    timeout_seconds: Optional[float] = None

    # State management
    initial_state: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RandomPipelineConfig(PipelineConfig):
    """Configuration for random pipeline execution"""

    # Pipeline type (inherited field with default)
    type: str = "random"

    # Pipeline metadata
    name: str = "random_pipeline"
    version: str = "1.0.0"
    description: str = "Random pipeline for testing and baseline comparison"

    # Component selection
    required_capabilities: List[str] = field(default_factory=list)
    components_per_capability: int = 1

    # Randomization
    seed: Optional[int] = None
    component_filters: Dict[str, Any] = field(default_factory=dict)

    # Execution settings
    execution_strategy: str = "sequential"
    error_handling: str = "continue"  # More forgiving for testing
    timeout_seconds: Optional[float] = None

    # State management
    initial_state: Dict[str, Any] = field(default_factory=dict)
