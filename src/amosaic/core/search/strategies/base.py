"""
AMosaic Core Search Strategy Base Classes

This module provides the foundation for all search strategies in the consolidated
AMosaic architecture. It replaces the fragmented approach with a clean, unified
base class system and strategy factory.

Key Components:
- BaseSearchStrategy: Abstract base for all search strategies
- SearchStrategyConfig: Configuration for search strategies
- StrategyFactory: Factory for creating and registering strategies
- Common utilities and interfaces

This consolidates and replaces:
- src/amosaic/search/strategies/base.py (enhanced)
- Fragmented strategy implementations across multiple files
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple, Type, Protocol
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

# Import core interfaces
from ..interfaces import AgentConfig, ComponentMapping, SearchMetrics
from ...monitoring import get_logger
from ...components import ComponentRegistry
from ..plugins import PluginContext, DefaultEvaluationPlugin

logger = get_logger(__name__)


@dataclass
class SearchStrategyConfig:
    """
    Configuration for search strategies.

    This provides a unified configuration system for all search strategies,
    replacing the fragmented configuration approaches.
    """

    # Core search parameters
    strategy_type: str = "exhaustive"
    budget: Optional[int] = None
    max_iterations: Optional[int] = None
    timeout_seconds: Optional[int] = None

    # Pipeline configuration
    pipeline_type: str = "manual"
    default_brand: Optional[str] = None

    # Strategy-specific parameters
    test_fraction: float = 0.1
    exhaustive_fraction: float = 0.5
    similarity_threshold: float = 0.5

    # LLM configuration (for LLM-based strategies)
    llm_processor_type: str = "gpt4o"
    llm_temperature: float = 0.7
    llm_max_tokens: Optional[int] = None

    # Component selection parameters
    exclude_target_brand_components: bool = True
    enable_component_filtering: bool = True

    # Performance and optimization
    enable_caching: bool = True
    enable_parallel_evaluation: bool = False
    enable_early_stopping: bool = False
    early_stopping_threshold: float = 0.95

    # Monitoring and logging
    enable_detailed_logging: bool = False
    enable_progress_tracking: bool = True

    # Strategy-specific parameters (flexible)
    parameters: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Validate configuration after initialization"""
        if self.test_fraction <= 0 or self.test_fraction > 1:
            raise ValueError("test_fraction must be between 0 and 1")
        if self.exhaustive_fraction <= 0 or self.exhaustive_fraction > 1:
            raise ValueError("exhaustive_fraction must be between 0 and 1")
        if self.similarity_threshold < 0 or self.similarity_threshold > 1:
            raise ValueError("similarity_threshold must be between 0 and 1")


class SearchContext:
    """
    Context object passed to search strategies containing all necessary information.

    This provides a clean interface for strategies to access all required components
    and configuration without having a massive parameter list.
    """

    def __init__(
        self,
        task_prompt: str,
        test_set: List[str],
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: SearchStrategyConfig,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        target_brand: Optional[str] = None,
        # Generic plugin system
        plugin_context: Optional[PluginContext] = None,
        **kwargs,
    ):
        self.task_prompt = task_prompt
        self.test_set = test_set
        self.registry = registry
        self.component_mapping = component_mapping
        self.config = config
        self.constraints = constraints or {}
        self.ground_truth_data = ground_truth_data
        self.dry_run = dry_run
        self.target_brand = target_brand
        
        # Generic plugin system for workload-agnostic extensibility
        self.plugin_context = plugin_context or PluginContext(
            evaluation_plugin=DefaultEvaluationPlugin()
        )
        
        self.additional_params = kwargs

        # Derived properties
        self.exclude_target_brand_components = config.exclude_target_brand_components
        self.pipeline_type = config.pipeline_type
        self.budget = config.budget


class BaseSearchStrategy(ABC):
    """
    Abstract base class for all search strategies.

    This provides a clean, unified interface for search strategies, replacing
    the fragmented approach with a consistent base class system.

    Key Features:
    - Consistent interface across all strategies
    - Built-in monitoring and progress tracking
    - Error handling and recovery
    - Performance optimization hooks
    - Extensible configuration system
    """

    def __init__(
        self,
        strategy_name: str,
        description: str = "",
        version: str = "1.0.0",
    ):
        """
        Initialize the base search strategy.

        Args:
            strategy_name: Name of the strategy
            description: Description of the strategy
            version: Version of the strategy implementation
        """
        self.strategy_name = strategy_name
        self.description = description
        self.version = version

        # Performance tracking
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.success_count = 0
        self.error_count = 0

        # Configuration cache
        self._config_cache = {}

        logger.info(f"Initialized search strategy: {strategy_name} v{version}")

    @abstractmethod
    def execute_search(
        self,
        context: SearchContext,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Execute the search strategy.

        This is the main method that each strategy must implement.

        Args:
            context: Search context containing all necessary information

        Returns:
            Tuple of (configurations, search_metrics)
        """
        pass

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: Optional[SearchStrategyConfig] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Public interface for executing search.

        This method provides the public interface and handles common concerns
        like monitoring, error handling, and performance tracking.

        Args:
            task_prompt: Description of the task/use case
            test_set: List of test cases for evaluation
            registry: Component registry
            component_mapping: Capability to role mapping
            config: Search strategy configuration
            **kwargs: Additional parameters

        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Use default config if not provided
        if config is None:
            config = SearchStrategyConfig()

        # Create search context
        context = SearchContext(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            config=config,
            **kwargs,
        )

        # Start monitoring
        start_time = time.time()
        self.execution_count += 1

        if config.enable_detailed_logging:
            logger.info(f"Starting search with strategy: {self.strategy_name}")
            logger.info(f"Task prompt: {task_prompt}")
            logger.info(f"Test set size: {len(test_set)}")
            logger.info(f"Configuration: {config}")

        try:
            # Execute the strategy
            configs, metrics = self.execute_search(context)

            # Update performance tracking
            execution_time = time.time() - start_time
            self.total_execution_time += execution_time
            self.success_count += 1

            # Update metrics with strategy information
            if hasattr(metrics, "strategy_name"):
                metrics.strategy_name = self.strategy_name
            if hasattr(metrics, "execution_time"):
                metrics.execution_time = execution_time

            if config.enable_detailed_logging:
                logger.info(f"Search completed successfully in {execution_time:.2f}s")
                logger.info(f"Found {len(configs)} configurations")

            return configs, metrics

        except Exception as e:
            # Update error tracking
            execution_time = time.time() - start_time
            self.total_execution_time += execution_time
            self.error_count += 1

            logger.error(
                f"Search strategy {self.strategy_name} failed after {execution_time:.2f}s: {str(e)}"
            )
            raise

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics for this strategy"""
        avg_execution_time = (
            self.total_execution_time / self.execution_count
            if self.execution_count > 0
            else 0
        )
        success_rate = (
            self.success_count / self.execution_count if self.execution_count > 0 else 0
        )

        return {
            "strategy_name": self.strategy_name,
            "version": self.version,
            "execution_count": self.execution_count,
            "success_count": self.success_count,
            "error_count": self.error_count,
            "success_rate": success_rate,
            "total_execution_time": self.total_execution_time,
            "avg_execution_time": avg_execution_time,
        }

    def reset_performance_stats(self):
        """Reset performance tracking statistics"""
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.success_count = 0
        self.error_count = 0
        logger.info(f"Reset performance stats for strategy: {self.strategy_name}")

    def validate_context(self, context: SearchContext) -> bool:
        """
        Validate the search context for this strategy.

        Subclasses can override this to add strategy-specific validation.

        Args:
            context: Search context to validate

        Returns:
            True if context is valid, False otherwise
        """
        # Basic validation
        if not context.task_prompt:
            logger.error("Task prompt is required")
            return False

        if not context.test_set:
            logger.error("Test set is required")
            return False

        if context.registry is None:
            logger.error("Registry is required")
            return False

        if context.component_mapping is None:
            logger.error("Component mapping is required")
            return False

        return True

    def __str__(self) -> str:
        return f"{self.strategy_name} v{self.version}"

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.strategy_name}', version='{self.version}')>"


class StrategyRegistry:
    """
    Registry for managing search strategies.

    This provides a centralized registry for all available search strategies,
    replacing the fragmented approach with a unified strategy management system.
    """

    def __init__(self):
        self._strategies: Dict[str, Type[BaseSearchStrategy]] = {}
        self._instances: Dict[str, BaseSearchStrategy] = {}
        logger.info("Strategy registry initialized")

    def register_strategy(
        self,
        strategy_name: str,
        strategy_class: Type[BaseSearchStrategy],
        replace_existing: bool = False,
    ):
        """
        Register a search strategy.

        Args:
            strategy_name: Name to register the strategy under
            strategy_class: Strategy class to register
            replace_existing: Whether to replace existing strategy with same name
        """
        if strategy_name in self._strategies and not replace_existing:
            raise ValueError(f"Strategy '{strategy_name}' is already registered")

        self._strategies[strategy_name] = strategy_class
        logger.info(f"Registered search strategy: {strategy_name}")

    def get_strategy(self, strategy_name: str) -> BaseSearchStrategy:
        """
        Get a strategy instance by name.

        Args:
            strategy_name: Name of the strategy to get

        Returns:
            Strategy instance
        """
        if strategy_name not in self._strategies:
            raise ValueError(
                f"Unknown strategy: {strategy_name}. Available: {list(self._strategies.keys())}"
            )

        # Return cached instance or create new one
        if strategy_name not in self._instances:
            strategy_class = self._strategies[strategy_name]
            self._instances[strategy_name] = strategy_class()

        return self._instances[strategy_name]

    def create_strategy(
        self,
        strategy_name: str,
        **kwargs,
    ) -> BaseSearchStrategy:
        """
        Create a new strategy instance.

        Args:
            strategy_name: Name of the strategy to create
            **kwargs: Additional parameters for strategy construction

        Returns:
            New strategy instance
        """
        if strategy_name not in self._strategies:
            raise ValueError(f"Unknown strategy: {strategy_name}")

        strategy_class = self._strategies[strategy_name]
        return strategy_class(**kwargs)

    def list_strategies(self) -> List[str]:
        """Get list of all registered strategy names"""
        return list(self._strategies.keys())

    def get_strategy_info(self, strategy_name: str) -> Dict[str, Any]:
        """Get information about a registered strategy"""
        if strategy_name not in self._strategies:
            raise ValueError(f"Unknown strategy: {strategy_name}")

        strategy_class = self._strategies[strategy_name]

        # Get instance to access metadata
        if strategy_name in self._instances:
            instance = self._instances[strategy_name]
            return {
                "name": strategy_name,
                "class": strategy_class.__name__,
                "description": getattr(instance, "description", ""),
                "version": getattr(instance, "version", "unknown"),
                "performance_stats": instance.get_performance_stats(),
            }
        else:
            return {
                "name": strategy_name,
                "class": strategy_class.__name__,
                "description": getattr(strategy_class, "__doc__", ""),
                "version": "unknown",
                "performance_stats": None,
            }

    def clear_cache(self):
        """Clear cached strategy instances"""
        self._instances.clear()
        logger.info("Strategy instance cache cleared")


# Global strategy registry
_global_registry = StrategyRegistry()


def register_strategy(
    strategy_name: str,
    strategy_class: Type[BaseSearchStrategy],
    replace_existing: bool = False,
):
    """Register a strategy in the global registry"""
    _global_registry.register_strategy(strategy_name, strategy_class, replace_existing)


def get_strategy(strategy_name: str) -> BaseSearchStrategy:
    """Get a strategy from the global registry"""
    return _global_registry.get_strategy(strategy_name)


def create_strategy(strategy_name: str, **kwargs) -> BaseSearchStrategy:
    """Create a strategy from the global registry"""
    return _global_registry.create_strategy(strategy_name, **kwargs)


def list_strategies() -> List[str]:
    """List all available strategies"""
    return _global_registry.list_strategies()


def get_strategy_registry() -> StrategyRegistry:
    """Get the global strategy registry"""
    return _global_registry
