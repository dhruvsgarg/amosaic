"""
AMosaic Core Search Engine

This module provides the main search coordination functionality, consolidating and
enhancing the original searcher.py with improved modularity and extensibility.

Key Improvements:
- Clean separation of concerns
- Enhanced configuration system
- Better integration with core monitoring
- Pluggable strategy architecture
- Comprehensive error handling
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple, Union

# Import core interfaces
from .interfaces import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies.base import SearchStrategyConfig

# Import core monitoring
from ..monitoring import get_logger

# Import component system
from ..components import ComponentRegistry

logger = get_logger(__name__)


class SearchEngineConfig:
    """Configuration for the search engine"""

    def __init__(
        self,
        default_strategy: str = "exhaustive_search",
        enable_monitoring: bool = True,
        enable_progress_tracking: bool = True,
        max_search_time: Optional[int] = None,
        enable_caching: bool = True,
        parallel_execution: bool = False,
    ):
        self.default_strategy = default_strategy
        self.enable_monitoring = enable_monitoring
        self.enable_progress_tracking = enable_progress_tracking
        self.max_search_time = max_search_time
        self.enable_caching = enable_caching
        self.parallel_execution = parallel_execution


class SearchEngine:
    """
    Main search engine for finding optimal agent configurations.

    This class provides a clean, modular interface for searching agent configurations
    using pluggable strategies and interfaces. It consolidates and enhances the
    functionality from the original fragmented search system.

    Key Features:
    - Pluggable search strategies
    - Use-case agnostic interfaces
    - Comprehensive monitoring and tracking
    - Configuration-driven behavior
    - Enhanced error handling
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: Optional[SearchEngineConfig] = None,
        plugin_context: Optional["PluginContext"] = None,
    ):
        """
        Initialize the search engine with generic plugin context.

        Args:
            registry: Component registry for discovering available components
            component_mapping: Capability to role mapping configuration
            config: Engine configuration (optional)
            plugin_context: Generic plugin context for workload-specific behavior
        """
        from .plugins import PluginContext, DefaultEvaluationPlugin

        self.registry = registry
        self.component_mapping = component_mapping
        self.config = config or SearchEngineConfig()

        # Generic plugin system for workload-agnostic extensibility
        self.plugin_context = plugin_context or PluginContext(
            evaluation_plugin=DefaultEvaluationPlugin()
        )

        # Strategy registry (will be populated as we migrate strategies)
        self._strategy_registry = {}
        self._initialize_default_strategies()

    def _initialize_default_strategies(self):
        """Initialize the default strategy registry"""
        # Import our consolidated 4-strategy system
        try:
            from .strategies import (
                ExhaustiveSearchStrategy,
                InputSimilaritySearchStrategy,
                IterativeGreedySearchStrategy,
                ImprovedIterativeGreedySearchStrategy,
            )

            self._strategy_registry.update(
                {
                    "exhaustive": ExhaustiveSearchStrategy,
                    "input_similarity": InputSimilaritySearchStrategy,
                    "iterative_greedy": IterativeGreedySearchStrategy,
                    "improved_iterative_greedy": ImprovedIterativeGreedySearchStrategy,
                }
            )
            logger.info("Successfully loaded consolidated 4-strategy search system")
        except ImportError as e:
            logger.error(f"Could not import consolidated search strategies: {e}")
            # Fallback to empty registry
            pass

    def get_available_strategies(self) -> List[str]:
        """Get list of available search strategies"""
        return list(self._strategy_registry.keys())

    def register_strategy(self, name: str, strategy_class):
        """Register a new search strategy"""
        self._strategy_registry[name] = strategy_class
        logger.info(f"Registered search strategy: {name}")

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = None,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        pipeline_type: str = "manual",
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method provides a clean, extensible interface for searching agent
        configurations using pluggable strategies and interfaces.

        Args:
            task_prompt: Description of the task/use case
            test_set: List of test cases for evaluation
            search_strategy: Name of the search strategy to use
            budget: Optional budget constraint for search
            constraints: Optional constraints for the search
            ground_truth_data: Optional ground truth for evaluation
            dry_run: Whether to perform a dry run without actual execution
            exclude_target_brand_components: Whether to exclude target brand components
            target_brand: Target brand for brand-specific searches
            pipeline_type: Type of pipeline being searched for
            **kwargs: Additional strategy-specific parameters

        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Use default strategy if not specified
        if search_strategy is None:
            search_strategy = self.config.default_strategy

        # Validate strategy
        if search_strategy not in self._strategy_registry:
            raise ValueError(
                f"Unknown search strategy: {search_strategy}. "
                f"Available strategies: {list(self._strategy_registry.keys())}"
            )

        # Start monitoring if enabled
        start_time = time.time()
        if self.config.enable_monitoring:
            logger.info(f"Starting search with strategy: {search_strategy}")
            logger.info(f"Task prompt: {task_prompt}")
            logger.info(f"Test set size: {len(test_set)}")

        try:
            # Get strategy class and instantiate (strategies have parameterless constructors)
            strategy_class = self._strategy_registry[search_strategy]
            strategy = strategy_class()

            # Create search configuration
            search_config = SearchStrategyConfig(
                strategy_type=search_strategy,
                budget=budget,
                pipeline_type=pipeline_type,
                **kwargs,
            )

            # Execute search with clean plugin context
            configs, metrics = strategy.search(
                task_prompt=task_prompt,
                test_set=test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                config=search_config,
                constraints=constraints,
                ground_truth_data=ground_truth_data,
                dry_run=dry_run,
                target_brand=target_brand,
                plugin_context=self.plugin_context,
            )

            # Update metrics with engine-level information
            search_time = time.time() - start_time
            if hasattr(metrics, "search_time"):
                metrics.search_time = search_time

            if self.config.enable_monitoring:
                logger.info(f"Search completed in {search_time:.2f} seconds")
                logger.info(f"Found {len(configs)} configurations")

            return configs, metrics

        except Exception as e:
            search_time = time.time() - start_time
            logger.error(f"Search failed after {search_time:.2f} seconds: {str(e)}")
            raise

    def validate_configuration(self, config: AgentConfig) -> bool:
        """Validate a configuration against current constraints"""
        # TODO: Implement configuration validation
        return True

    def get_search_statistics(self) -> Dict[str, Any]:
        """Get search engine statistics"""
        return {
            "available_strategies": len(self._strategy_registry),
            "strategy_names": list(self._strategy_registry.keys()),
            "config": {
                "default_strategy": self.config.default_strategy,
                "monitoring_enabled": self.config.enable_monitoring,
                "progress_tracking_enabled": self.config.enable_progress_tracking,
            },
        }


# Convenience function for backward compatibility and ease of use
def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry: ComponentRegistry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    plugin_context: Optional["PluginContext"] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for performing agent configuration search.

    This function provides a simple interface for one-off searches without
    needing to instantiate a SearchEngine object.

    Args:
        task_prompt: Description of the task/use case
        test_set: List of test cases for evaluation
        registry: Component registry
        component_mapping: Capability to role mapping
        search_strategy: Name of the search strategy to use
        plugin_context: Generic plugin context for workload-specific behavior
        **kwargs: Additional parameters

    Returns:
        Tuple of (configurations, search_metrics)
    """
    engine = SearchEngine(
        registry=registry,
        component_mapping=component_mapping,
        plugin_context=plugin_context,
    )

    return engine.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        **kwargs,
    )
