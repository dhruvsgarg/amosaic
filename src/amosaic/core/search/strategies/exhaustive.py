"""
AMosaic Exhaustive Search Strategy

This module provides exhaustive search strategy implementation, consolidating
and enhancing the original exhaustive search functionality.

Key Features:
- Systematic evaluation of all possible component combinations
- Comprehensive result tracking and analysis
- Performance optimization for large search spaces
- Integration with core monitoring and tracking systems

This consolidates and replaces:
- ExhaustiveSearchStrategy from src/amosaic/search/strategies.py
- Related exhaustive search logic from other files
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .base import BaseSearchStrategy, SearchContext
from ..interfaces import AgentConfig, SearchMetrics
from ...monitoring import get_logger
from ..generator import ConfigurationGenerator
from ..evaluator import ConfigurationEvaluator
from ..tracker import SearchTracker

logger = get_logger(__name__)


class ExhaustiveSearchStrategy(BaseSearchStrategy):
    """
    Exhaustive search strategy for finding optimal agent configurations.

    This strategy systematically evaluates all possible component combinations
    to find the globally optimal configuration. It provides the most thorough
    search but may be slow for large search spaces.

    Key Features:
    - Systematic evaluation of all combinations
    - Guaranteed to find global optimum (within search space)
    - Comprehensive result tracking
    - Performance optimization for large spaces
    - Early stopping based on performance thresholds

    Best For:
    - Small to medium search spaces (< 100 combinations)
    - Cases where finding the global optimum is critical
    - Thorough baseline evaluation
    - Research and benchmarking scenarios
    """

    def __init__(self):
        super().__init__(
            strategy_name="exhaustive",
            description="Systematic evaluation of all possible component combinations",
            version="2.0.0",
        )

        # Strategy-specific tracking
        self.total_combinations_evaluated = 0
        self.total_combinations_generated = 0
        self.best_configurations = []

    def execute_search(
        self,
        context: SearchContext,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Execute exhaustive search strategy.

        Args:
            context: Search context containing all necessary information

        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Validate context
        if not self.validate_context(context):
            raise ValueError("Invalid search context for exhaustive search")

        logger.info(
            f"Starting exhaustive search for task: {context.task_prompt[:100]}..."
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
            search_strategy="exhaustive",
            task_prompt=context.task_prompt,
            test_set_size=len(context.test_set),
            budget=context.budget,
            pipeline_type=context.pipeline_type,
        )

        try:
            # Generate all possible configurations
            logger.info("Generating all possible configurations...")
            generation_start = time.time()

            all_configs = generator.generate_all_configurations(
                target_brand=context.target_brand,
                exclude_target_brand_components=context.exclude_target_brand_components,
                pipeline_types=[context.pipeline_type],
                constraints=context.constraints,
            )

            generation_time = time.time() - generation_start
            tracker.track_generation_time(generation_time)
            tracker.track_configuration_generated(all_configs)

            self.total_combinations_generated = len(all_configs)
            logger.info(
                f"Generated {len(all_configs)} configurations in {generation_time:.2f}s"
            )

            # Apply budget constraint if specified
            configs_to_evaluate = all_configs
            if context.budget and len(all_configs) > context.budget:
                logger.info(
                    f"Limiting evaluation to {context.budget} configurations due to budget constraint"
                )
                configs_to_evaluate = all_configs[: context.budget]

            # Early exit if no configurations to evaluate
            if not configs_to_evaluate:
                logger.warning("No configurations to evaluate")
                return [], self._create_empty_metrics(start_time)

            # Initialize component tracking
            tracker.initialize_component_tracking(
                generator,
                context.exclude_target_brand_components,
                context.target_brand,
            )

            # Evaluate configurations
            logger.info(f"Evaluating {len(configs_to_evaluate)} configurations...")
            evaluated_configs = []
            best_performance = 0.0

            for i, config in enumerate(configs_to_evaluate):
                if context.config.enable_detailed_logging and (i + 1) % 10 == 0:
                    logger.info(
                        f"Evaluating configuration {i + 1}/{len(configs_to_evaluate)}"
                    )

                try:
                    # Evaluate configuration
                    eval_start = time.time()
                    evaluated_config = evaluator.evaluate_configuration(
                        config=config,
                        test_set=context.test_set,
                        ground_truth_data=context.ground_truth_data,
                        task_prompt=context.task_prompt,
                        execution_mode=context.config.parameters.get(
                            "execution_mode", "static"
                        ),
                    )
                    eval_time = time.time() - eval_start

                    # Track evaluation
                    tracker.track_evaluation_time(eval_time)

                    # Extract performance metric
                    performance = self._extract_performance(evaluated_config)

                    # Create search metrics for this configuration
                    config_metrics = SearchMetrics()
                    config_metrics.f1_score = performance
                    config_metrics.precision = getattr(
                        evaluated_config, "precision", 0.0
                    )
                    config_metrics.recall = getattr(evaluated_config, "recall", 0.0)

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, config_metrics)
                    tracker.track_configuration_evaluated(
                        evaluated_config, config_metrics
                    )

                    evaluated_configs.append(evaluated_config)

                    # Update best performance
                    if performance > best_performance:
                        best_performance = performance
                        logger.info(f"New best performance: {performance:.4f}")

                    # Early stopping check
                    if (
                        context.config.enable_early_stopping
                        and performance >= context.config.early_stopping_threshold
                    ):
                        logger.info(
                            f"Early stopping triggered at performance {performance:.4f}"
                        )
                        break

                except Exception as e:
                    logger.warning(
                        f"Failed to evaluate configuration {i + 1}: {str(e)}"
                    )
                    continue

            self.total_combinations_evaluated = len(evaluated_configs)

            # Sort configurations by performance
            evaluated_configs.sort(
                key=lambda c: self._extract_performance(c), reverse=True
            )

            # Create final search metrics
            search_metrics = self._create_search_metrics(
                evaluated_configs,
                tracker,
                start_time,
                context,
            )

            # End tracking session
            tracker.end_search_session(session_id, search_metrics)

            logger.info(
                f"Exhaustive search completed: {len(evaluated_configs)} configurations evaluated"
            )
            logger.info(f"Best performance: {best_performance:.4f}")

            return evaluated_configs, search_metrics

        except Exception as e:
            # End tracking session with error
            tracker.end_search_session(session_id)
            logger.error(f"Exhaustive search failed: {str(e)}")
            raise

    def _extract_performance(self, config: AgentConfig) -> float:
        """Extract performance metric from configuration"""
        if hasattr(config, "metrics") and config.metrics:
            return config.metrics.get("f1_score", 0.0)
        return 0.0

    def _create_search_metrics(
        self,
        evaluated_configs: List[AgentConfig],
        tracker: SearchTracker,
        start_time: float,
        context: SearchContext,
    ) -> SearchMetrics:
        """Create comprehensive search metrics"""

        search_metrics = SearchMetrics()

        # Basic metrics
        search_metrics.total_configurations_tried = len(evaluated_configs)
        search_metrics.total_configurations_generated = (
            self.total_combinations_generated
        )
        search_metrics.search_duration_seconds = time.time() - start_time

        # Performance metrics
        if evaluated_configs:
            performances = [
                self._extract_performance(config) for config in evaluated_configs
            ]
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
            len(evaluated_configs) / self.total_combinations_generated
            if self.total_combinations_generated > 0
            else 0.0
        )

        # Component usage metrics
        component_summary = tracker.get_component_usage_summary()
        search_metrics.component_usage_stats = component_summary

        # Performance summary
        performance_summary = tracker.get_search_performance_summary()
        search_metrics.timing_stats = performance_summary.get("timing_stats", {})

        return search_metrics

    def _create_empty_metrics(self, start_time: float) -> SearchMetrics:
        """Create empty search metrics for failed searches"""
        search_metrics = SearchMetrics()
        search_metrics.total_configurations_tried = 0
        search_metrics.total_configurations_generated = 0
        search_metrics.search_duration_seconds = time.time() - start_time
        search_metrics.best_accuracy = 0.0
        search_metrics.average_accuracy = 0.0
        search_metrics.worst_accuracy = 0.0
        search_metrics.strategy_name = self.strategy_name
        search_metrics.strategy_version = self.version
        search_metrics.search_completeness = 0.0
        return search_metrics

    def validate_context(self, context: SearchContext) -> bool:
        """
        Validate context for exhaustive search.

        Args:
            context: Search context to validate

        Returns:
            True if context is valid for exhaustive search
        """
        # Basic validation from parent
        if not super().validate_context(context):
            return False

        # Exhaustive search specific validation
        if context.budget is not None and context.budget <= 0:
            logger.error("Budget must be positive for exhaustive search")
            return False

        # Warn about large search spaces
        if context.budget is None or context.budget > 500:
            logger.warning("Exhaustive search may be slow for large search spaces")

        return True

    def get_strategy_info(self) -> Dict[str, Any]:
        """Get detailed information about this strategy"""
        base_info = self.get_performance_stats()

        base_info.update(
            {
                "description": self.description,
                "best_for": [
                    "Small to medium search spaces",
                    "Finding global optimum",
                    "Thorough baseline evaluation",
                    "Research and benchmarking",
                ],
                "characteristics": {
                    "completeness": "High (evaluates all combinations within budget)",
                    "optimality": "Guaranteed global optimum",
                    "speed": "Slow for large spaces",
                    "memory_usage": "Medium (generates all configs upfront)",
                },
                "parameters": {
                    "budget": "Maximum number of configurations to evaluate",
                    "enable_early_stopping": "Stop early if threshold performance is reached",
                    "early_stopping_threshold": "Performance threshold for early stopping",
                },
                "total_combinations_evaluated": self.total_combinations_evaluated,
                "total_combinations_generated": self.total_combinations_generated,
            }
        )

        return base_info


# Register the strategy
from .base import register_strategy

register_strategy("exhaustive", ExhaustiveSearchStrategy)
