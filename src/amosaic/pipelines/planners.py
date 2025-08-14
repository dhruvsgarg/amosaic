"""
Pipeline Planners

Clean planner implementations that leverage ComponentRegistry for
intelligent component selection and planning.
"""

from typing import Dict, List, Any, Optional
import logging
import random
from abc import ABC, abstractmethod

from ..core.components import ComponentRegistry
from ..core.validation_engine import ValidationEngine, ValidationResult
from .configs import StaticPipelineConfig, GreedyPipelineConfig, RandomPipelineConfig

logger = logging.getLogger(__name__)


class PipelinePlanner(ABC):
    """Abstract base class for pipeline planners"""

    def __init__(
        self, registry: ComponentRegistry, validation_engine: ValidationEngine
    ):
        """
        Initialize planner with registry and validation engine.

        Args:
            registry: Component registry for component discovery
            validation_engine: Engine for plan validation
        """
        self.registry = registry
        self.validation_engine = validation_engine

    @abstractmethod
    def create_plan(
        self, user_input: str, state: Dict[str, Any], config: Any
    ) -> List[str]:
        """
        Create execution plan for the pipeline.

        Args:
            user_input: User input string
            state: Current execution state
            config: Pipeline configuration

        Returns:
            List of component IDs to execute
        """
        pass

    def validate_plan(self, plan: List[str], config: Any) -> ValidationResult:
        """
        Validate the created plan.

        Args:
            plan: List of component IDs
            config: Pipeline configuration

        Returns:
            Validation result
        """
        # Extract required capabilities from config if available
        required_capabilities = None
        if hasattr(config, "required_capabilities"):
            required_capabilities = config.required_capabilities

        # Get available components from registry
        available_components = {}
        if hasattr(self, "registry") and self.registry:
            try:
                # Get all components from registry
                for comp_id in plan:
                    try:
                        component = self.registry.get(comp_id)
                        if component is not None:
                            available_components[comp_id] = component
                    except Exception:
                        # Component not found - validation will catch this
                        pass
            except Exception:
                # If registry access fails, validation will catch missing components
                pass

        return self.validation_engine.validate_plan(
            plan,
            available_components=available_components,
            required_capabilities=required_capabilities,
        )


class StaticPlanner(PipelinePlanner):
    """
    Static planner that uses a predefined component sequence.

    This planner is perfect for workflows with known, fixed sequences
    and provides deterministic, reproducible execution.
    """

    def create_plan(
        self, user_input: str, state: Dict[str, Any], config: StaticPipelineConfig
    ) -> List[str]:
        """Create plan from predefined component sequence"""
        logger.info(
            f"Creating static plan with {len(config.component_plan)} components"
        )

        plan = config.component_plan.copy()

        if config.validate_plan:
            validation = self.validate_plan(plan, config)
            if not validation.is_valid:
                error_messages = [issue.message for issue in validation.get_errors()]
                logger.warning(f"Plan validation failed: {error_messages}")
                # Filter out invalid components
                valid_plan = []
                for component_id in plan:
                    try:
                        component = self.registry.get(component_id)
                        if component is not None:
                            valid_plan.append(component_id)
                        else:
                            logger.warning(
                                f"Component {component_id} not found, skipping"
                            )
                    except Exception:
                        logger.warning(f"Component {component_id} not found, skipping")
                plan = valid_plan

        logger.info(f"Static plan created: {plan}")
        return plan


class GreedyPlanner(PipelinePlanner):
    """
    Greedy planner that selects components based on capabilities and context.

    This planner leverages the ComponentRegistry's search and scoring capabilities
    to intelligently select the best components for each required capability.
    """

    def create_plan(
        self, user_input: str, state: Dict[str, Any], config: GreedyPipelineConfig
    ) -> List[str]:
        """Create plan using greedy component selection"""
        logger.info(
            f"Creating greedy plan for capabilities: {config.required_capabilities}"
        )

        plan = []

        for capability in config.required_capabilities:
            selected_components = self._select_components_for_capability(
                capability, user_input, state, config
            )
            plan.extend(selected_components)

        logger.info(f"Greedy plan created: {plan}")
        return plan

    def _select_components_for_capability(
        self,
        capability: str,
        user_input: str,
        state: Dict[str, Any],
        config: GreedyPipelineConfig,
    ) -> List[str]:
        """Select best components for a specific capability"""

        # Use ComponentRegistry's advanced search
        search_results = self.registry.search_components(
            query=config.search_query or user_input,
            capabilities=[capability],
            tags=config.component_filters.get("tags", []),
            top_k=config.max_components_per_capability
            * 3,  # Get more options for filtering
            strict_match=False,
        )

        if not search_results:
            logger.warning(f"No components found for capability: {capability}")
            return []

        # Apply additional filtering
        filtered_components = self._apply_component_filters(
            search_results, config.component_filters
        )

        # Select top components based on scoring
        selected = []
        for result in filtered_components[: config.max_components_per_capability]:
            selected.append(result["component_id"])
            logger.debug(
                f"Selected {result['component_id']} for {capability} "
                f"(score: {result['score']:.3f})"
            )

        return selected

    def _apply_component_filters(
        self, search_results: List[Dict[str, Any]], filters: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Apply additional filtering to search results"""

        if not filters:
            return search_results

        filtered = []
        for result in search_results:
            component_id = result["component_id"]
            metadata = result["metadata"]

            # Apply exclude filters
            exclude_patterns = filters.get("exclude_patterns", [])
            if any(pattern in component_id.lower() for pattern in exclude_patterns):
                continue

            # Apply include filters
            include_patterns = filters.get("include_patterns", [])
            if include_patterns and not any(
                pattern in component_id.lower() for pattern in include_patterns
            ):
                continue

            # Apply tag filters
            required_tags = filters.get("required_tags", [])
            if required_tags and not all(tag in metadata.tags for tag in required_tags):
                continue

            excluded_tags = filters.get("excluded_tags", [])
            if excluded_tags and any(tag in metadata.tags for tag in excluded_tags):
                continue

            filtered.append(result)

        return filtered


class RandomPlanner(PipelinePlanner):
    """
    Random planner that randomly selects components for each capability.

    This planner is useful for testing, baseline comparison, and exploring
    different component combinations.
    """

    def __init__(
        self, registry: ComponentRegistry, validation_engine: ValidationEngine
    ):
        super().__init__(registry, validation_engine)
        self._random = random.Random()

    def create_plan(
        self, user_input: str, state: Dict[str, Any], config: RandomPipelineConfig
    ) -> List[str]:
        """Create plan using random component selection"""
        logger.info(
            f"Creating random plan for capabilities: {config.required_capabilities}"
        )

        if config.seed is not None:
            self._random.seed(config.seed)
            logger.debug(f"Using random seed: {config.seed}")

        plan = []

        for capability in config.required_capabilities:
            selected_components = self._select_random_components_for_capability(
                capability, config
            )
            plan.extend(selected_components)

        logger.info(f"Random plan created: {plan}")
        return plan

    def _select_random_components_for_capability(
        self, capability: str, config: RandomPipelineConfig
    ) -> List[str]:
        """Randomly select components for a specific capability"""

        # Get all components with this capability
        search_results = self.registry.search_components(
            capabilities=[capability],
            top_k=100,  # Get many options for random selection
            strict_match=False,
        )

        if not search_results:
            logger.warning(f"No components found for capability: {capability}")
            return []

        # Apply filters
        filtered_components = self._apply_component_filters(
            search_results, config.component_filters
        )

        if not filtered_components:
            logger.warning(
                f"No components remaining after filtering for capability: {capability}"
            )
            return []

        # Randomly select components
        num_to_select = min(config.components_per_capability, len(filtered_components))
        selected_results = self._random.sample(filtered_components, num_to_select)

        selected = [result["component_id"] for result in selected_results]
        logger.debug(f"Randomly selected {selected} for capability: {capability}")

        return selected

    def _apply_component_filters(
        self, search_results: List[Dict[str, Any]], filters: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Apply filtering (reuse from GreedyPlanner)"""

        if not filters:
            return search_results

        filtered = []
        for result in search_results:
            component_id = result["component_id"]
            metadata = result["metadata"]

            # Apply exclude patterns
            exclude_patterns = filters.get("exclude_patterns", [])
            if any(pattern in component_id.lower() for pattern in exclude_patterns):
                continue

            # Apply include patterns
            include_patterns = filters.get("include_patterns", [])
            if include_patterns and not any(
                pattern in component_id.lower() for pattern in include_patterns
            ):
                continue

            filtered.append(result)

        return filtered
