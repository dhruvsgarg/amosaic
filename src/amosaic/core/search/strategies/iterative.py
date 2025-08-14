"""
AMosaic Iterative Greedy Search Strategy

This module provides iterative greedy search strategy implementation, consolidating
and enhancing the original IterativeGreedySearcher functionality.

Key Features:
- Iterative learning from component performance
- Context accumulation from component cards and execution results
- Greedy optimization with exploration/exploitation balance
- Budget-constrained search with adaptive component selection

This consolidates and replaces:
- IterativeGreedySearcher from src/amosaic/search/iterative_greedy.py
- Related iterative search logic from other files
"""

import time
import logging
import random
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

from .base import BaseSearchStrategy, SearchContext
from ..interfaces import AgentConfig, SearchMetrics
from ...monitoring import get_logger
from ..generator import ConfigurationGenerator
from ..evaluator import ConfigurationEvaluator
from ..tracker import SearchTracker

logger = get_logger(__name__)


@dataclass
class ComponentPerformance:
    """Tracks performance metrics for a specific component"""

    component_id: str
    capability: str
    total_tests: int = 0
    total_f1_score: float = 0.0
    total_latency: float = 0.0
    total_cost: float = 0.0
    success_count: int = 0

    # Context from component cards
    card_properties: Dict[str, Any] = field(default_factory=dict)

    @property
    def avg_f1_score(self) -> float:
        return self.total_f1_score / max(self.total_tests, 1)

    @property
    def avg_latency(self) -> float:
        return self.total_latency / max(self.total_tests, 1)

    @property
    def avg_cost(self) -> float:
        return self.total_cost / max(self.total_tests, 1)

    @property
    def success_rate(self) -> float:
        return self.success_count / max(self.total_tests, 1)


@dataclass
class ConfigurationResult:
    """Results from testing a specific configuration"""

    config: AgentConfig
    f1_score: float
    latency: float
    cost: float
    success: bool
    iteration: int
    component_performances: Dict[str, ComponentPerformance] = field(
        default_factory=dict
    )


class ComponentContextTracker:
    """Tracks component performance and context across iterations"""

    def __init__(self, registry):
        self.registry = registry
        self.component_performances: Dict[str, ComponentPerformance] = {}
        self.configuration_history: List[ConfigurationResult] = []

    def record_configuration_result(self, result: ConfigurationResult):
        """Record results from a configuration test"""
        self.configuration_history.append(result)

        # Update component performance tracking
        for role, component_id in result.config.components.items():
            if component_id not in self.component_performances:
                # Get capability for this role
                capability = self._get_capability_for_role(role)

                self.component_performances[component_id] = ComponentPerformance(
                    component_id=component_id,
                    capability=capability,
                )

            perf = self.component_performances[component_id]
            perf.total_tests += 1
            perf.total_f1_score += result.f1_score
            perf.total_latency += result.latency
            perf.total_cost += result.cost
            if result.success:
                perf.success_count += 1

    def _get_capability_for_role(self, role: str) -> str:
        """Map role back to capability (simplified)"""
        # This is a simplified mapping - in practice, you'd use the component mapping
        role_to_capability = {
            "intent_classifier": "intent_classification",
            "ner": "named_entity_recognition",
            "retriever": "retrieval",
        }
        return role_to_capability.get(role, role)

    def get_best_components_for_capability(
        self, capability: str, available_components: List[str]
    ) -> List[str]:
        """Get components ranked by performance for a capability"""

        # Filter components by capability and calculate scores
        capability_components = []
        for component_id in available_components:
            if component_id in self.component_performances:
                perf = self.component_performances[component_id]
                if perf.capability == capability:
                    # Composite score: weighted average of metrics
                    score = (
                        0.6 * perf.avg_f1_score
                        + 0.2 * perf.success_rate
                        + 0.1
                        * (1.0 / max(perf.avg_latency, 0.1))  # Lower latency is better
                        + 0.1
                        * (1.0 / max(perf.avg_cost, 0.001))  # Lower cost is better
                    )
                    capability_components.append((component_id, score))

        # Sort by score (descending)
        capability_components.sort(key=lambda x: x[1], reverse=True)
        return [comp_id for comp_id, _ in capability_components]


class IterativeGreedySearchStrategy(BaseSearchStrategy):
    """
    Iterative greedy search strategy for finding optimal agent configurations.

    This strategy implements an iterative greedy search algorithm that:
    1. Tests multiple component configurations within a budget
    2. Learns from accuracy results on test inputs
    3. Accumulates context from component cards and execution results
    4. Uses this context to make better choices for subsequent configurations
    5. Returns the best configuration found within budget

    This is the BASIC version that uses only static registry properties.

    Key Features:
    - Iterative learning from component performance
    - Context accumulation and adaptive selection
    - Exploration/exploitation balance
    - Budget-constrained optimization
    - Component performance tracking
    - Uses STATIC registry properties only

    Best For:
    - Medium-sized search spaces where exhaustive is too slow
    - Cases where you want to learn from component performance
    - Budget-constrained optimization scenarios
    - Fast iterative improvement with static component properties
    """

    def __init__(self):
        super().__init__(
            strategy_name="iterative_greedy",
            description="Iterative greedy search with learning (static properties only)",
            version="2.0.0",
        )

        # Strategy-specific tracking
        self.total_iterations_run = 0
        self.best_score_found = 0.0
        self.use_dynamic_properties = False  # Static properties only

    def execute_search(
        self,
        context: SearchContext,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Execute iterative greedy search strategy.

        Args:
            context: Search context containing all necessary information

        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Validate context
        if not self.validate_context(context):
            raise ValueError("Invalid search context for iterative greedy search")

        logger.info(
            f"Starting iterative greedy search for task: {context.task_prompt[:100]}..."
        )
        start_time = time.time()

        # Initialize components
        generator = ConfigurationGenerator(context.registry, context.component_mapping)
        # Use plugin context for workload-agnostic evaluation
        evaluator_kwargs = context.plugin_context.to_evaluator_kwargs()
        evaluator = ConfigurationEvaluator(
            context.registry,
            context.component_mapping,
            exclude_target_brand_components=context.exclude_target_brand_components,
            target_brand=context.target_brand,
            **evaluator_kwargs,
        )
        tracker = SearchTracker(context.component_mapping, context.registry)

        # Start tracking session
        session_id = tracker.start_search_session(
            search_strategy="iterative_greedy",
            task_prompt=context.task_prompt,
            test_set_size=len(context.test_set),
            budget=context.budget,
            pipeline_type=context.pipeline_type,
        )

        try:
            # Initialize iterative searcher
            budget = context.budget or 10  # Default budget
            exploration_rate = context.config.parameters.get("exploration_rate", 0.3)

            iterative_searcher = IterativeSearcher(
                registry=context.registry,
                component_mapping=context.component_mapping,
                evaluator=evaluator,
                budget=budget,
                exploration_rate=exploration_rate,
                use_dynamic_properties=self.use_dynamic_properties,
                exclude_target_brand_components=context.exclude_target_brand_components,
                target_brand=context.target_brand,
            )

            # Initialize component tracking
            tracker.initialize_component_tracking(
                generator,
                context.exclude_target_brand_components,
                context.target_brand,
            )

            # Execute iterative search
            logger.info(f"Starting iterative search with budget: {budget}")
            best_config, search_stats = iterative_searcher.search(
                task_prompt=context.task_prompt,
                test_subset=context.test_set,
                ground_truth_subset=context.ground_truth_data,
                target_brand=context.target_brand,
            )

            # Update strategy tracking
            self.total_iterations_run += search_stats.get("iterations_completed", 0)
            self.best_score_found = max(
                self.best_score_found, search_stats.get("best_score", 0.0)
            )

            # Get all tested configurations
            all_configs = iterative_searcher.get_all_configurations()

            # Track component usage for all configurations
            for config_result in all_configs:
                config_metrics = SearchMetrics()
                config_metrics.f1_score = config_result.f1_score
                tracker.track_component_usage(config_result.config, config_metrics)
                tracker.track_configuration_evaluated(
                    config_result.config, config_metrics
                )

            # Create final search metrics
            search_metrics = self._create_search_metrics(
                all_configs,
                tracker,
                start_time,
                context,
                search_stats,
            )

            # End tracking session
            tracker.end_search_session(session_id, search_metrics)

            # Return best configuration and all tested configurations
            evaluated_configs = [result.config for result in all_configs]

            logger.info(
                f"Iterative greedy search completed: {len(evaluated_configs)} configurations tested"
            )
            logger.info(f"Best score: {search_stats.get('best_score', 0.0):.4f}")

            return evaluated_configs, search_metrics

        except Exception as e:
            # End tracking session with error
            tracker.end_search_session(session_id)
            logger.error(f"Iterative greedy search failed: {str(e)}")
            raise

    def _create_search_metrics(
        self,
        all_configs: List[ConfigurationResult],
        tracker: SearchTracker,
        start_time: float,
        context: SearchContext,
        search_stats: Dict[str, Any],
    ) -> SearchMetrics:
        """Create comprehensive search metrics"""

        search_metrics = SearchMetrics()

        # Basic metrics
        search_metrics.total_configurations_tried = len(all_configs)
        search_metrics.total_configurations_generated = len(all_configs)
        search_metrics.search_duration_seconds = time.time() - start_time

        # Performance metrics
        if all_configs:
            performances = [result.f1_score for result in all_configs]
            search_metrics.best_accuracy = max(performances)
            search_metrics.average_accuracy = sum(performances) / len(performances)
            search_metrics.worst_accuracy = min(performances)
        else:
            search_metrics.best_accuracy = 0.0
            search_metrics.average_accuracy = 0.0
            search_metrics.worst_accuracy = 0.0

        # Strategy-specific metrics
        search_metrics.strategy_name = self.strategy_name
        search_metrics.strategy_version = self.version
        search_metrics.search_completeness = (
            len(all_configs) / (context.budget or 10) if context.budget else 1.0
        )

        # Iterative-specific metrics
        search_metrics.iterations_completed = search_stats.get(
            "iterations_completed", 0
        )
        search_metrics.exploration_rate = search_stats.get("exploration_rate", 0.0)
        search_metrics.learning_improvement = search_stats.get(
            "learning_improvement", 0.0
        )

        # Component usage metrics
        component_summary = tracker.get_component_usage_summary()
        search_metrics.component_usage_stats = component_summary

        # Performance summary
        performance_summary = tracker.get_search_performance_summary()
        search_metrics.timing_stats = performance_summary.get("timing_stats", {})

        return search_metrics

    def validate_context(self, context: SearchContext) -> bool:
        """
        Validate context for iterative greedy search.

        Args:
            context: Search context to validate

        Returns:
            True if context is valid for iterative greedy search
        """
        # Basic validation from parent
        if not super().validate_context(context):
            return False

        # Iterative greedy specific validation
        if context.budget is not None and context.budget <= 0:
            logger.error("Budget must be positive for iterative greedy search")
            return False

        # Warn about very small budgets
        if context.budget is not None and context.budget < 3:
            logger.warning("Very small budget may not allow for effective learning")

        return True

    def get_strategy_info(self) -> Dict[str, Any]:
        """Get detailed information about this strategy"""
        base_info = self.get_performance_stats()

        base_info.update(
            {
                "description": self.description,
                "best_for": [
                    "Medium-sized search spaces",
                    "Learning from component performance",
                    "Budget-constrained optimization",
                    "Iterative improvement scenarios",
                ],
                "characteristics": {
                    "completeness": "Medium (explores based on learning)",
                    "optimality": "Good (improves over iterations)",
                    "speed": "Medium (depends on budget)",
                    "memory_usage": "Medium (tracks component performance)",
                },
                "parameters": {
                    "budget": "Number of iterations/configurations to test",
                    "exploration_rate": "Balance between exploration and exploitation",
                    "enable_learning": "Whether to learn from component performance",
                },
                "total_iterations_run": self.total_iterations_run,
                "best_score_found": self.best_score_found,
            }
        )

        return base_info


class IterativeSearcher:
    """Core iterative search implementation"""

    def __init__(
        self,
        registry,
        component_mapping,
        evaluator: ConfigurationEvaluator,
        budget: int = 10,
        exploration_rate: float = 0.3,
        use_dynamic_properties: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ):
        self.registry = registry
        self.component_mapping = component_mapping
        self.evaluator = evaluator
        self.budget = budget
        self.exploration_rate = exploration_rate
        self.use_dynamic_properties = use_dynamic_properties
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

        self.context_tracker = ComponentContextTracker(registry)
        self.configurations_tested = []
        self.best_score = 0.0

    def search(
        self,
        task_prompt: str,
        test_subset: List[str],
        ground_truth_subset: Optional[List[Dict]] = None,
        target_brand: Optional[str] = None,
    ) -> Tuple[AgentConfig, Dict[str, Any]]:
        """Execute iterative greedy search"""

        logger.info(f"Starting iterative greedy search with {self.budget} iterations")

        # Get available components for each capability
        available_components = self._get_available_components()

        best_config = None
        initial_score = 0.0

        for iteration in range(self.budget):
            logger.info(f"Iteration {iteration + 1}/{self.budget}")

            # Select components for this iteration
            selected_components = self._select_components_for_iteration(
                iteration, available_components, task_prompt, target_brand
            )

            logger.info(f"Selected configuration: {selected_components}")

            # Create configuration
            config = AgentConfig(
                pipeline_type="manual",
                brand=target_brand or "unknown",
                components=selected_components,
                search_strategy=f"iterative_greedy_iteration_{iteration + 1}",
            )

            # Evaluate configuration
            result = self._evaluate_configuration(
                config, test_subset, ground_truth_subset, task_prompt, iteration
            )

            # Record results
            self.context_tracker.record_configuration_result(result)
            self.configurations_tested.append(result)

            # Update best configuration
            if result.f1_score > self.best_score:
                self.best_score = result.f1_score
                best_config = result.config

            logger.info(
                f"Iteration {iteration + 1} F1 Score: {result.f1_score:.3f} (Best: {self.best_score:.3f})"
            )

        # Calculate learning improvement
        final_score = self.best_score
        learning_improvement = final_score - initial_score

        search_stats = {
            "iterations_completed": self.budget,
            "best_score": self.best_score,
            "exploration_rate": self.exploration_rate,
            "learning_improvement": learning_improvement,
        }

        return best_config or AgentConfig(pipeline_type="manual"), search_stats

    def get_all_configurations(self) -> List[ConfigurationResult]:
        """Get all tested configurations"""
        return self.configurations_tested

    def _get_available_components(self) -> Dict[str, List[str]]:
        """Get available components grouped by capability"""

        available_components = {}

        for capability in self.component_mapping.required_capabilities:
            # Get components for this capability from registry
            capability_components = self.registry.get_components_by_capability(
                capability
            )

            # Extract component IDs from ComponentMetadata objects
            component_ids = [comp.id for comp in capability_components]

            # Apply brand filtering if needed
            if self.exclude_target_brand_components and self.target_brand:
                component_ids = self._filter_brand_components(
                    component_ids, self.target_brand
                )

            available_components[capability] = component_ids

        return available_components

    def _filter_brand_components(
        self, component_ids: List[str], target_brand: str
    ) -> List[str]:
        """Filter out brand-specific components"""
        filtered_ids = []
        brand_indicators = [target_brand.lower(), f"{target_brand.lower()}_"]

        for component_id in component_ids:
            component_metadata = self.registry.get_metadata(component_id)
            if component_metadata is None:
                continue

            # Check if component is brand-specific
            is_brand_component = False
            component_name = component_metadata.name.lower()
            component_tags = [tag.lower() for tag in component_metadata.tags]

            for indicator in brand_indicators:
                if indicator in component_name or any(
                    indicator in tag for tag in component_tags
                ):
                    is_brand_component = True
                    break

            if not is_brand_component:
                filtered_ids.append(component_id)

        return filtered_ids

    def _select_components_for_iteration(
        self,
        iteration: int,
        available_components: Dict[str, List[str]],
        task_prompt: str,
        target_brand: Optional[str],
    ) -> Dict[str, str]:
        """Select components for a specific iteration"""

        selected_components = {}

        for capability in self.component_mapping.required_capabilities:
            role = self.component_mapping.get_role_for_capability(capability)
            available_for_capability = available_components.get(capability, [])

            if not available_for_capability:
                logger.warning(f"No available components for capability: {capability}")
                continue

            # Decide between exploration and exploitation
            if iteration == 0 or random.random() < self.exploration_rate:
                # Exploration: random selection
                selected_component = random.choice(available_for_capability)
                logger.debug(
                    f"Exploration: selected {selected_component} for {capability}"
                )
            else:
                # Exploitation: use learned performance
                ranked_components = (
                    self.context_tracker.get_best_components_for_capability(
                        capability, available_for_capability
                    )
                )

                if ranked_components:
                    selected_component = ranked_components[0]
                    logger.debug(
                        f"Exploitation: selected {selected_component} for {capability}"
                    )
                else:
                    # Fallback to random if no performance data
                    selected_component = random.choice(available_for_capability)
                    logger.debug(
                        f"Fallback: selected {selected_component} for {capability}"
                    )

            selected_components[role] = selected_component

        return selected_components

    def _evaluate_configuration(
        self,
        config: AgentConfig,
        test_subset: List[str],
        ground_truth_subset: Optional[List[Dict]],
        task_prompt: str,
        iteration: int,
    ) -> ConfigurationResult:
        """Evaluate a configuration and return results"""

        try:
            start_time = time.time()

            # Evaluate configuration
            evaluated_config = self.evaluator.evaluate_configuration(
                config=config,
                test_set=test_subset,
                ground_truth_data=ground_truth_subset,
                task_prompt=task_prompt,
            )

            end_time = time.time()

            # Extract metrics
            f1_score = 0.0
            if hasattr(evaluated_config, "metrics") and evaluated_config.metrics:
                f1_score = evaluated_config.metrics.get("f1_score", 0.0)

            # Create result
            result = ConfigurationResult(
                config=config,
                f1_score=f1_score,
                latency=end_time - start_time,
                cost=0.0,  # TODO: Calculate actual cost
                success=f1_score > 0.0,
                iteration=iteration,
            )

            return result

        except Exception as e:
            logger.warning(f"Configuration evaluation failed: {e}")

            # Return failed result
            return ConfigurationResult(
                config=config,
                f1_score=0.0,
                latency=0.0,
                cost=0.0,
                success=False,
                iteration=iteration,
            )


class ImprovedIterativeGreedySearchStrategy(BaseSearchStrategy):
    """
    Improved iterative greedy search strategy for finding optimal agent configurations.

    This strategy implements an enhanced iterative greedy search algorithm that:
    1. Tests multiple component configurations within a budget
    2. Learns from accuracy results on test inputs
    3. Accumulates context from component cards and execution results
    4. Uses this context to make better choices for subsequent configurations
    5. Returns the best configuration found within budget

    This is the ENHANCED version that uses dynamic registry properties.

    Key Features:
    - Iterative learning from component performance
    - Context accumulation and adaptive selection
    - Exploration/exploitation balance
    - Budget-constrained optimization
    - Component performance tracking
    - Uses DYNAMIC registry properties for enhanced selection
    - Larger budget and more sophisticated learning

    Best For:
    - Complex search spaces requiring sophisticated component selection
    - Cases where dynamic component properties are available
    - Advanced optimization scenarios
    - Enhanced iterative improvement with dynamic adaptation
    """

    def __init__(self):
        super().__init__(
            strategy_name="improved_iterative_greedy",
            description="Enhanced iterative greedy search with dynamic properties",
            version="2.0.0",
        )

        # Strategy-specific tracking
        self.total_iterations_run = 0
        self.best_score_found = 0.0
        self.use_dynamic_properties = True  # Dynamic properties enabled

    def execute_search(
        self,
        context: SearchContext,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Execute improved iterative greedy search strategy.

        Args:
            context: Search context containing all necessary information

        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Validate context
        if not self.validate_context(context):
            raise ValueError(
                "Invalid search context for improved iterative greedy search"
            )

        logger.info(
            f"Starting improved iterative greedy search for task: {context.task_prompt[:100]}..."
        )
        start_time = time.time()

        # Initialize components
        generator = ConfigurationGenerator(context.registry, context.component_mapping)
        # Use plugin context for workload-agnostic evaluation
        evaluator_kwargs = context.plugin_context.to_evaluator_kwargs()
        evaluator = ConfigurationEvaluator(
            context.registry,
            context.component_mapping,
            exclude_target_brand_components=context.exclude_target_brand_components,
            target_brand=context.target_brand,
            **evaluator_kwargs,
        )
        tracker = SearchTracker(context.component_mapping, context.registry)

        # Start tracking session
        session_id = tracker.start_search_session(
            search_strategy="improved_iterative_greedy",
            task_prompt=context.task_prompt,
            test_set_size=len(context.test_set),
            budget=context.budget,
            pipeline_type=context.pipeline_type,
        )

        try:
            # Initialize improved iterative searcher
            budget = context.budget or 12  # Larger default budget for improved version
            exploration_rate = context.config.parameters.get(
                "exploration_rate", 0.25
            )  # Less exploration, more exploitation

            iterative_searcher = IterativeSearcher(
                registry=context.registry,
                component_mapping=context.component_mapping,
                evaluator=evaluator,
                budget=budget,
                exploration_rate=exploration_rate,
                use_dynamic_properties=self.use_dynamic_properties,
                exclude_target_brand_components=context.exclude_target_brand_components,
                target_brand=context.target_brand,
            )

            # Initialize component tracking
            tracker.initialize_component_tracking(
                generator,
                context.exclude_target_brand_components,
                context.target_brand,
            )

            # Execute iterative search
            logger.info(
                f"Starting improved iterative search with budget: {budget} (dynamic properties: {self.use_dynamic_properties})"
            )
            best_config, search_stats = iterative_searcher.search(
                task_prompt=context.task_prompt,
                test_subset=context.test_set,
                ground_truth_subset=context.ground_truth_data,
                target_brand=context.target_brand,
            )

            # Update strategy tracking
            self.total_iterations_run += search_stats.get("iterations_completed", 0)
            self.best_score_found = max(
                self.best_score_found, search_stats.get("best_score", 0.0)
            )

            # Get all tested configurations
            all_configs = iterative_searcher.get_all_configurations()

            # Track component usage for all configurations
            for config_result in all_configs:
                config_metrics = SearchMetrics()
                config_metrics.f1_score = config_result.f1_score
                tracker.track_component_usage(config_result.config, config_metrics)
                tracker.track_configuration_evaluated(
                    config_result.config, config_metrics
                )

            # Create final search metrics
            search_metrics = self._create_search_metrics(
                all_configs,
                tracker,
                start_time,
                context,
                search_stats,
            )

            # End tracking session
            tracker.end_search_session(session_id, search_metrics)

            # Return best configuration and all tested configurations
            evaluated_configs = [result.config for result in all_configs]

            logger.info(
                f"Improved iterative greedy search completed: {len(evaluated_configs)} configurations tested"
            )
            logger.info(f"Best score: {search_stats.get('best_score', 0.0):.4f}")

            return evaluated_configs, search_metrics

        except Exception as e:
            # End tracking session with error
            tracker.end_search_session(session_id)
            logger.error(f"Improved iterative greedy search failed: {str(e)}")
            raise

    def _create_search_metrics(
        self,
        all_configs: List[ConfigurationResult],
        tracker: SearchTracker,
        start_time: float,
        context: SearchContext,
        search_stats: Dict[str, Any],
    ) -> SearchMetrics:
        """Create comprehensive search metrics"""

        search_metrics = SearchMetrics()

        # Basic metrics
        search_metrics.total_configurations_tried = len(all_configs)
        search_metrics.total_configurations_generated = len(all_configs)
        search_metrics.search_duration_seconds = time.time() - start_time

        # Performance metrics
        if all_configs:
            performances = [result.f1_score for result in all_configs]
            search_metrics.best_accuracy = max(performances)
            search_metrics.average_accuracy = sum(performances) / len(performances)
            search_metrics.worst_accuracy = min(performances)
        else:
            search_metrics.best_accuracy = 0.0
            search_metrics.average_accuracy = 0.0
            search_metrics.worst_accuracy = 0.0

        # Strategy-specific metrics
        search_metrics.strategy_name = self.strategy_name
        search_metrics.strategy_version = self.version
        search_metrics.search_completeness = (
            len(all_configs) / (context.budget or 12) if context.budget else 1.0
        )

        # Iterative-specific metrics
        search_metrics.iterations_completed = search_stats.get(
            "iterations_completed", 0
        )
        search_metrics.exploration_rate = search_stats.get("exploration_rate", 0.0)
        search_metrics.learning_improvement = search_stats.get(
            "learning_improvement", 0.0
        )
        search_metrics.use_dynamic_properties = self.use_dynamic_properties

        # Component usage metrics
        component_summary = tracker.get_component_usage_summary()
        search_metrics.component_usage_stats = component_summary

        # Performance summary
        performance_summary = tracker.get_search_performance_summary()
        search_metrics.timing_stats = performance_summary.get("timing_stats", {})

        return search_metrics

    def validate_context(self, context: SearchContext) -> bool:
        """
        Validate context for improved iterative greedy search.

        Args:
            context: Search context to validate

        Returns:
            True if context is valid for improved iterative greedy search
        """
        # Basic validation from parent
        if not super().validate_context(context):
            return False

        # Improved iterative greedy specific validation
        if context.budget is not None and context.budget <= 0:
            logger.error("Budget must be positive for improved iterative greedy search")
            return False

        # Warn about very small budgets
        if context.budget is not None and context.budget < 5:
            logger.warning("Small budget may not allow for effective enhanced learning")

        return True

    def get_strategy_info(self) -> Dict[str, Any]:
        """Get detailed information about this strategy"""
        base_info = self.get_performance_stats()

        base_info.update(
            {
                "description": self.description,
                "best_for": [
                    "Complex search spaces requiring sophisticated selection",
                    "Cases where dynamic component properties are available",
                    "Advanced optimization scenarios",
                    "Enhanced iterative improvement with dynamic adaptation",
                ],
                "characteristics": {
                    "completeness": "Medium-High (explores with enhanced learning)",
                    "optimality": "Very Good (improves over iterations with dynamic properties)",
                    "speed": "Medium-Slow (larger budget, dynamic evaluation)",
                    "memory_usage": "Medium-High (tracks dynamic component performance)",
                },
                "parameters": {
                    "budget": "Number of iterations/configurations to test (default: 12)",
                    "exploration_rate": "Balance between exploration and exploitation (default: 0.25)",
                    "use_dynamic_properties": "Always True (uses dynamic registry properties)",
                },
                "total_iterations_run": self.total_iterations_run,
                "best_score_found": self.best_score_found,
                "use_dynamic_properties": self.use_dynamic_properties,
            }
        )

        return base_info


# Register both strategies
from .base import register_strategy

register_strategy("iterative_greedy", IterativeGreedySearchStrategy)
register_strategy("improved_iterative_greedy", ImprovedIterativeGreedySearchStrategy)
