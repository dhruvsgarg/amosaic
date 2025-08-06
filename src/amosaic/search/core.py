"""
Core data structures and interfaces for agent configuration search.
"""

import time
from typing import List, Dict, Any, Optional, Tuple, Protocol
from dataclasses import dataclass
from abc import ABC, abstractmethod


@dataclass
class ComponentMapping:
    """Configuration for workload-specific component requirements and mapping"""

    required_capabilities: List[str]
    capability_to_role_mapping: Dict[
        str, str
    ]  # Maps capability names to role names in components dict

    def get_role_for_capability(self, capability: str) -> str:
        """Get the role name for a given capability"""
        return self.capability_to_role_mapping.get(capability, capability)


@dataclass
class AgentConfig:
    """Generic configuration for an agent"""

    pipeline_type: str
    brand: Optional[str] = None
    components: Optional[Dict[str, str]] = None  # Maps role names to component IDs

    # Product recommendation metrics (primary focus)
    precision: Optional[float] = None  # How many recommended products are correct
    recall: Optional[float] = None  # How many correct products were recommended
    f1_score: Optional[float] = None  # Harmonic mean of precision and recall
    exact_match_ratio: Optional[float] = None  # Ratio of exact product name matches
    jaccard_similarity: Optional[float] = (
        None  # Intersection over union of product sets
    )

    # Supporting metrics
    intent_accuracy: Optional[float] = (
        None  # Intent classification accuracy (secondary)
    )
    total_test_cases: Optional[int] = None  # Total number of test cases evaluated

    # Component-level metrics
    component_metrics: Optional[Dict[str, Dict[str, float]]] = (
        None  # Per-component performance metrics
    )

    # Timing metrics (in seconds)
    latency_s: Optional[float] = None  # Average latency per workflow in seconds
    total_latency_s: Optional[float] = None  # Total latency for all test runs

    # Cost metrics
    avg_cost_usd_per_workflow: Optional[float] = (
        None  # Average cost per single workflow
    )
    total_cost_usd: Optional[float] = None  # Total cost for all test runs

    # Search metadata
    search_strategy: Optional[str] = None
    similarity_score: Optional[float] = None
    workflow_vertex_mapping: Optional[Dict[str, str]] = None

    def __post_init__(self):
        if self.components is None:
            self.components = {}


@dataclass
class SearchMetrics:
    """Essential search metrics with trajectory tracking"""

    total_configurations_tried: int = 0
    search_duration_seconds: float = 0.0
    best_accuracy: float = 0.0
    best_config_index: int = -1
    strategy_used: str = ""
    duplicate_configs_skipped: int = 0
    total_possible_combinations: Optional[int] = None

    # Trajectory tracking
    config_evaluations: Optional[List[Dict[str, Any]]] = None

    # Component usage statistics
    component_usage_stats: Optional[Dict[str, Dict[str, int]]] = (
        None  # {capability: {component_id: count}}
    )
    unique_component_candidates: Optional[Dict[str, List[str]]] = (
        None  # {capability: [component_ids]}
    )

    def __post_init__(self):
        if self.config_evaluations is None:
            self.config_evaluations = []
        if self.component_usage_stats is None:
            self.component_usage_stats = {}
        if self.unique_component_candidates is None:
            self.unique_component_candidates = {}


class IntentMapper(Protocol):
    """Protocol for intent ID to label mapping"""

    def get_intent_label(self, component_id: str, intent_id: Any) -> str:
        """Get intent label for a given component and intent ID"""
        ...


class ProductExtractor(Protocol):
    """Protocol for extracting product names from various formats"""

    def extract_product_name(self, product) -> str:
        """Extract product name from product data"""
        ...


class ComponentSelector(Protocol):
    """Protocol for use-case specific component selection"""

    def select_components_for_brand(
        self, brand: str, registry, capabilities: List[str]
    ) -> Dict[str, str]:
        """Select optimal components for a brand"""
        ...


class ProgressTracker(Protocol):
    """Protocol for tracking and saving search progress"""

    def save_incremental_progress(
        self,
        evaluated_configs: List[AgentConfig],
        metrics: SearchMetrics,
        brand: str,
        strategy: str,
        dry_run: bool = False,
    ) -> None:
        """Save incremental progress"""
        ...


class SimilarityCalculator(Protocol):
    """Protocol for calculating similarity between task prompts"""

    def calculate_similarity(
        self, new_prompt: str, existing_prompts: Dict[str, str]
    ) -> List[Tuple[str, float]]:
        """Calculate similarity scores between new prompt and existing ones"""
        ...


class ConfigurationTemplates(Protocol):
    """Protocol for providing configuration templates"""

    def get_brand_config(self, brand: str) -> Optional[Dict[str, Any]]:
        """Get configuration template for a brand"""
        ...

    def get_all_brand_configs(self) -> Dict[str, Dict[str, Any]]:
        """Get all available configuration templates"""
        ...


class SearchStrategy(ABC):
    """Abstract base class for search strategies"""

    execution_mode: str = "static"  # Default to static for backward compatibility

    @abstractmethod
    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute the search strategy"""
        ...


class ConfigurationValidator:
    """Validates that configurations satisfy constraints"""

    @staticmethod
    def satisfies_constraints(
        config: AgentConfig, constraints: Optional[Dict[str, Any]]
    ) -> bool:
        """Check if configuration satisfies constraints"""
        if not constraints:
            return True

        # Check latency constraint (convert seconds to milliseconds)
        if (
            constraints.get("max_latency_ms")
            and config.latency_s
            and (config.latency_s * 1000) > constraints["max_latency_ms"]
        ):
            return False

        # Check cost constraint
        if (
            constraints.get("max_cost_per_run_usd")
            and config.avg_cost_usd_per_workflow
            and config.avg_cost_usd_per_workflow > constraints["max_cost_per_run_usd"]
        ):
            return False

        # Check F1-score constraint
        if (
            constraints.get("min_f1_score")
            and config.f1_score
            and config.f1_score < constraints["min_f1_score"]
        ):
            return False

        return True


class ConfigurationSignature:
    """Generates unique signatures for configurations to detect duplicates"""

    @staticmethod
    def get_signature(config: AgentConfig) -> str:
        """Generate unique signature for configuration to detect duplicates"""
        # Sort components by role name for consistent signatures
        components_str = "|".join(
            f"{role}:{comp_id}" for role, comp_id in sorted(config.components.items())
        )
        return f"{config.pipeline_type}|{config.brand}|{components_str}"
