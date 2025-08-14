"""
Core interfaces and data structures for the consolidated search system.

This module provides all the interfaces and data classes needed for the
consolidated search system, replacing the old fragmented src.amosaic.search.core.
"""

import time
from typing import List, Dict, Any, Optional, Tuple, Protocol
from dataclasses import dataclass, field
from abc import ABC, abstractmethod


@dataclass
class ComponentMapping:
    """Configuration for workload-specific component requirements and mapping"""

    required_capabilities: List[str]
    capability_to_role_mapping: Dict[str, str] = field(default_factory=dict)

    def get_role_for_capability(self, capability: str) -> str:
        """Get the role name for a given capability"""
        return self.capability_to_role_mapping.get(capability, capability)


@dataclass
class AgentConfig:
    """Generic configuration for an agent"""

    pipeline_type: str
    brand: Optional[str] = None
    components: Optional[Dict[str, str]] = None  # Maps role names to component IDs
    id: Optional[str] = None  # Unique identifier for configuration

    # Product recommendation metrics (primary focus)
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    exact_match_ratio: Optional[float] = None
    jaccard_similarity: Optional[float] = None

    # Supporting metrics
    intent_accuracy: Optional[float] = None
    total_test_cases: Optional[int] = None

    # Performance metrics
    latency_s: Optional[float] = None  # Average latency in seconds
    avg_cost_usd_per_workflow: Optional[float] = (
        None  # Average cost per workflow in USD
    )

    # Component-level metrics
    component_metrics: Optional[Dict[str, Dict[str, float]]] = None

    # Search strategy info
    search_strategy: Optional[str] = None
    search_iteration: Optional[int] = None

    # Evaluation context
    evaluation_timestamp: Optional[float] = None
    evaluation_context: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        """Initialize default values after creation"""
        if self.components is None:
            self.components = {}
        if self.component_metrics is None:
            self.component_metrics = {}
        if self.evaluation_timestamp is None:
            self.evaluation_timestamp = time.time()


@dataclass
class SearchMetrics:
    """Comprehensive metrics for search strategy performance"""

    # Basic search metrics
    total_configurations_tried: int = 0
    total_configurations_generated: int = 0
    total_possible_combinations: int = 0  # Total theoretical combinations possible
    search_duration_seconds: float = 0.0

    # Performance metrics
    best_accuracy: float = 0.0
    average_accuracy: float = 0.0
    worst_accuracy: float = 0.0

    # Strategy-specific metrics
    strategy_name: str = ""
    strategy_version: str = ""
    strategy_config: Dict[str, Any] = field(default_factory=dict)

    # Resource utilization
    peak_memory_usage_mb: float = 0.0
    cpu_time_seconds: float = 0.0

    # Search efficiency
    configurations_per_second: float = 0.0
    improvement_rate: float = 0.0

    # Additional metrics (strategy-specific)
    iterations_completed: Optional[int] = None
    exploration_rate: Optional[float] = None
    learning_improvement: Optional[float] = None

    # Search completeness and efficiency
    search_completeness: Optional[float] = None  # Fraction of search space explored
    duplicate_configs_skipped: Optional[int] = (
        None  # Number of duplicate configurations skipped
    )

    # Strategy-specific attributes
    similar_brand: Optional[str] = None  # For similarity search
    similarity_score: Optional[float] = None  # For similarity search
    encoder_type: Optional[str] = None  # For similarity search
    similarity_calculations: Optional[int] = None  # For similarity search
    component_usage_stats: Optional[Dict[str, Any]] = None
    timing_stats: Optional[Dict[str, Any]] = None
    use_dynamic_properties: Optional[bool] = None  # For improved iterative

    # Best configuration tracking
    best_config_index: Optional[int] = None  # Index of best configuration found


# Protocol interfaces for pluggable components


class IntentMapper(Protocol):
    """Protocol for intent mapping components"""

    def map_intent(self, user_input: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Map user input to structured intent"""
        ...


class ProductExtractor(Protocol):
    """Protocol for product extraction components"""

    def extract_products(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract products from workflow state"""
        ...


class ComponentSelector(Protocol):
    """Protocol for component selection logic"""

    def select_component(
        self, capability: str, available_components: List[str], context: Dict[str, Any]
    ) -> str:
        """Select best component for a capability"""
        ...


class ProgressTracker(Protocol):
    """Protocol for tracking search progress"""

    def update_progress(
        self, current_iteration: int, total_iterations: int, current_best: float
    ) -> None:
        """Update search progress"""
        ...

    def get_progress_summary(self) -> Dict[str, Any]:
        """Get current progress summary"""
        ...


class SimilarityCalculator(Protocol):
    """Protocol for calculating similarity between configurations"""

    def calculate_similarity(self, config1: AgentConfig, config2: AgentConfig) -> float:
        """Calculate similarity between two configurations"""
        ...


class ConfigurationTemplates(Protocol):
    """Protocol for configuration template management"""

    def get_template(self, pipeline_type: str) -> Dict[str, Any]:
        """Get configuration template for pipeline type"""
        ...

    def apply_template(
        self, template: Dict[str, Any], overrides: Dict[str, Any]
    ) -> AgentConfig:
        """Apply template with overrides to create configuration"""
        ...


class SearchStrategy(ABC):
    """Abstract base class for search strategies"""

    @abstractmethod
    def search(
        self,
        component_mapping: ComponentMapping,
        test_inputs: List[str],
        ground_truth: List[Any],
        budget: int,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute search strategy"""
        pass

    @abstractmethod
    def get_strategy_info(self) -> Dict[str, Any]:
        """Get information about this strategy"""
        pass


@dataclass
class ConfigurationValidator:
    """Validator for agent configurations"""

    required_fields: List[str] = field(default_factory=lambda: ["pipeline_type"])

    def validate(self, config: AgentConfig) -> Tuple[bool, List[str]]:
        """Validate configuration and return (is_valid, errors)"""
        errors = []

        for field in self.required_fields:
            if not hasattr(config, field) or getattr(config, field) is None:
                errors.append(f"Missing required field: {field}")

        if config.components:
            for role, component_id in config.components.items():
                if not component_id or not isinstance(component_id, str):
                    errors.append(
                        f"Invalid component ID for role {role}: {component_id}"
                    )

        return len(errors) == 0, errors


@dataclass
class ConfigurationSignature:
    """Signature for identifying unique configurations"""

    pipeline_type: str
    component_ids: Tuple[str, ...]
    brand: Optional[str] = None

    @classmethod
    def from_config(cls, config: AgentConfig) -> "ConfigurationSignature":
        """Create signature from configuration"""
        component_ids = (
            tuple(sorted(config.components.values())) if config.components else ()
        )
        return cls(
            pipeline_type=config.pipeline_type,
            component_ids=component_ids,
            brand=config.brand,
        )

    def __hash__(self) -> int:
        """Make signature hashable for use in sets/dicts"""
        return hash((self.pipeline_type, self.component_ids, self.brand))
