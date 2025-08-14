"""
AMosaic Search Strategy Factory

This module provides a factory system for creating and managing search strategies,
replacing the fragmented approach with a unified strategy creation system.

Key Components:
- StrategyFactory: Main factory for creating strategies
- Strategy auto-discovery and registration
- Configuration validation and defaults
- Strategy recommendation system

This consolidates strategy creation logic that was scattered across multiple files.
"""

import logging
from typing import Dict, Any, Optional, List, Type
import importlib
import inspect

from .base import (
    BaseSearchStrategy,
    SearchStrategyConfig,
    StrategyRegistry,
    get_strategy_registry,
    register_strategy,
)
from ...monitoring import get_logger

logger = get_logger(__name__)


class StrategyFactory:
    """
    Factory for creating and managing search strategies.

    This provides a centralized factory system for creating search strategies
    with proper configuration validation and error handling.

    Key Features:
    - Automatic strategy discovery and registration
    - Configuration validation and defaults
    - Strategy recommendation based on context
    - Error handling and fallback strategies
    """

    def __init__(self, registry: Optional[StrategyRegistry] = None):
        """
        Initialize the strategy factory.

        Args:
            registry: Optional strategy registry (uses global if not provided)
        """
        self.registry = registry or get_strategy_registry()
        self._auto_discovery_attempted = False
        self._strategy_recommendations = {}

        logger.info("Strategy factory initialized")

    def create_strategy(
        self,
        strategy_type: str,
        config: Optional[SearchStrategyConfig] = None,
        **kwargs,
    ) -> BaseSearchStrategy:
        """
        Create a search strategy instance.

        Args:
            strategy_type: Type of strategy to create
            config: Optional configuration for the strategy
            **kwargs: Additional parameters for strategy creation

        Returns:
            Configured strategy instance
        """
        # Auto-discover strategies if not done yet
        if not self._auto_discovery_attempted:
            self._auto_discover_strategies()

        # Validate strategy type
        if strategy_type not in self.registry.list_strategies():
            available = self.registry.list_strategies()
            raise ValueError(
                f"Unknown strategy type: {strategy_type}. Available: {available}"
            )

        # Create default config if not provided
        if config is None:
            config = SearchStrategyConfig(strategy_type=strategy_type)
        else:
            # Update config with strategy type
            config.strategy_type = strategy_type

        # Validate configuration
        self._validate_config(strategy_type, config)

        # Create strategy instance
        try:
            strategy = self.registry.create_strategy(strategy_type, **kwargs)

            # Apply configuration if the strategy supports it
            if hasattr(strategy, "configure"):
                strategy.configure(config)

            logger.info(f"Created strategy: {strategy_type}")
            return strategy

        except Exception as e:
            logger.error(f"Failed to create strategy {strategy_type}: {str(e)}")
            raise

    def create_strategy_from_config(
        self,
        config: SearchStrategyConfig,
        **kwargs,
    ) -> BaseSearchStrategy:
        """
        Create a strategy from a configuration object.

        Args:
            config: Strategy configuration
            **kwargs: Additional parameters

        Returns:
            Configured strategy instance
        """
        return self.create_strategy(
            strategy_type=config.strategy_type,
            config=config,
            **kwargs,
        )

    def get_recommended_strategy(
        self,
        context: Dict[str, Any],
    ) -> str:
        """
        Get a recommended strategy based on context.

        Args:
            context: Context information for recommendation

        Returns:
            Recommended strategy name
        """
        # Simple recommendation logic (can be enhanced)
        test_set_size = context.get("test_set_size", 0)
        budget = context.get("budget")
        time_constraint = context.get("time_constraint")

        # Fast strategies for large test sets or time constraints
        if time_constraint == "fast" or test_set_size > 1000:
            return "similarity_based"

        # Comprehensive strategies for small test sets
        if test_set_size < 10:
            return "exhaustive"

        # Balanced approach for medium test sets
        if budget and budget < 20:
            return "greedy"

        # Default recommendation
        return "hybrid_similarity"

    def get_strategy_recommendations(
        self,
        context: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        Get multiple strategy recommendations with reasoning.

        Args:
            context: Context information

        Returns:
            List of strategy recommendations with reasoning
        """
        recommendations = []

        # Analyze context
        test_set_size = context.get("test_set_size", 0)
        budget = context.get("budget")
        time_constraint = context.get("time_constraint")
        accuracy_requirement = context.get("accuracy_requirement", "medium")

        # Generate recommendations
        if accuracy_requirement == "high":
            recommendations.append(
                {
                    "strategy": "exhaustive",
                    "confidence": 0.9,
                    "reasoning": "High accuracy requirement suggests comprehensive search",
                    "estimated_time": "high",
                    "estimated_accuracy": "high",
                }
            )

        if time_constraint == "fast":
            recommendations.append(
                {
                    "strategy": "similarity_based",
                    "confidence": 0.8,
                    "reasoning": "Fast time constraint requires efficient strategy",
                    "estimated_time": "low",
                    "estimated_accuracy": "medium",
                }
            )

        if budget and budget < 50:
            recommendations.append(
                {
                    "strategy": "greedy",
                    "confidence": 0.7,
                    "reasoning": "Limited budget suggests greedy optimization",
                    "estimated_time": "medium",
                    "estimated_accuracy": "medium-high",
                }
            )

        # Default recommendation
        if not recommendations:
            recommendations.append(
                {
                    "strategy": "hybrid_similarity",
                    "confidence": 0.6,
                    "reasoning": "Balanced approach for general use cases",
                    "estimated_time": "medium",
                    "estimated_accuracy": "medium-high",
                }
            )

        # Sort by confidence
        recommendations.sort(key=lambda x: x["confidence"], reverse=True)

        return recommendations

    def validate_strategy_config(
        self,
        strategy_type: str,
        config: SearchStrategyConfig,
    ) -> List[str]:
        """
        Validate a strategy configuration.

        Args:
            strategy_type: Type of strategy
            config: Configuration to validate

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        try:
            self._validate_config(strategy_type, config)
        except ValueError as e:
            errors.append(str(e))

        return errors

    def _validate_config(
        self,
        strategy_type: str,
        config: SearchStrategyConfig,
    ):
        """Internal configuration validation"""

        # Basic validation
        if config.budget is not None and config.budget <= 0:
            raise ValueError("Budget must be positive")

        if config.max_iterations is not None and config.max_iterations <= 0:
            raise ValueError("Max iterations must be positive")

        if config.timeout_seconds is not None and config.timeout_seconds <= 0:
            raise ValueError("Timeout must be positive")

        # Strategy-specific validation
        if strategy_type == "exhaustive":
            if config.budget is not None and config.budget > 1000:
                logger.warning(
                    f"Large budget ({config.budget}) for exhaustive search may be slow"
                )

        elif strategy_type == "greedy":
            if config.budget is None:
                logger.warning("Greedy search works better with a defined budget")

        elif strategy_type in ["similarity_based", "hybrid_similarity"]:
            if config.similarity_threshold < 0.1:
                logger.warning("Very low similarity threshold may include poor matches")

    def _auto_discover_strategies(self):
        """Automatically discover and register strategies"""
        self._auto_discovery_attempted = True

        try:
            # Import strategy modules to trigger registration
            strategy_modules = [
                "src.amosaic.core.search.strategies.exhaustive",
                "src.amosaic.core.search.strategies.similarity",
                "src.amosaic.core.search.strategies.greedy",
                "src.amosaic.core.search.strategies.iterative",
                "src.amosaic.core.search.strategies.llm",
            ]

            for module_name in strategy_modules:
                try:
                    importlib.import_module(module_name)
                    logger.debug(f"Imported strategy module: {module_name}")
                except ImportError as e:
                    logger.debug(f"Could not import strategy module {module_name}: {e}")

            logger.info(
                f"Auto-discovered {len(self.registry.list_strategies())} strategies"
            )

        except Exception as e:
            logger.warning(f"Strategy auto-discovery failed: {e}")

    def get_available_strategies(self) -> List[Dict[str, Any]]:
        """Get information about all available strategies"""

        # Ensure auto-discovery has been attempted
        if not self._auto_discovery_attempted:
            self._auto_discover_strategies()

        strategies = []
        for strategy_name in self.registry.list_strategies():
            try:
                info = self.registry.get_strategy_info(strategy_name)
                strategies.append(info)
            except Exception as e:
                logger.warning(f"Could not get info for strategy {strategy_name}: {e}")

        return strategies

    def get_factory_stats(self) -> Dict[str, Any]:
        """Get factory statistics"""
        return {
            "available_strategies": len(self.registry.list_strategies()),
            "strategy_names": self.registry.list_strategies(),
            "auto_discovery_attempted": self._auto_discovery_attempted,
            "registry_type": type(self.registry).__name__,
        }


# Global factory instance
_global_factory = StrategyFactory()


def create_strategy(
    strategy_type: str,
    config: Optional[SearchStrategyConfig] = None,
    **kwargs,
) -> BaseSearchStrategy:
    """Create a strategy using the global factory"""
    return _global_factory.create_strategy(strategy_type, config, **kwargs)


def get_recommended_strategy(context: Dict[str, Any]) -> str:
    """Get a recommended strategy using the global factory"""
    return _global_factory.get_recommended_strategy(context)


def get_available_strategies() -> List[Dict[str, Any]]:
    """Get available strategies using the global factory"""
    return _global_factory.get_available_strategies()


def get_strategy_factory() -> StrategyFactory:
    """Get the global strategy factory"""
    return _global_factory
