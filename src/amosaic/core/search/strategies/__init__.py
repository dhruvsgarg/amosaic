"""
AMosaic Core Search Strategies Module

This module provides a consolidated, clean implementation of all search strategies,
replacing the fragmented approach with a unified plugin architecture.

Consolidation Strategy:
- strategies.py → exhaustive.py (classic strategies)
- new_strategies.py → similarity.py + llm.py (newer approaches)
- greedy_strategies.py → greedy.py (greedy optimization)
- iterative_greedy.py → iterative.py (iterative improvement)
- strategies/ → Enhanced as the core system

Key Components:
- BaseSearchStrategy: Abstract base for all strategies
- StrategyFactory: Dynamic strategy creation and registration
- Concrete Strategy Implementations: Clean, focused implementations
- Configuration System: Declarative strategy configuration

Usage:
    from amosaic.core.search.strategies import create_strategy, SearchStrategyConfig
    
    config = SearchStrategyConfig(
        strategy_type="exhaustive",
        pipeline_type="my_pipeline", 
        budget=50,
        parameters={"enable_early_stopping": True}
    )
    
    strategy = create_strategy("exhaustive", config)
    results = strategy.search(context)
"""

# Base classes and factory
from .base import (
    BaseSearchStrategy,
    SearchStrategyConfig,
    SearchContext,
    StrategyRegistry,
    register_strategy,
    get_strategy,
    create_strategy as create_strategy_instance,
    list_strategies,
    get_strategy_registry,
)

from .factory import (
    StrategyFactory,
    create_strategy,
    get_recommended_strategy,
    get_available_strategies,
    get_strategy_factory,
)

# Strategy implementations (import to trigger registration)
from .exhaustive import ExhaustiveSearchStrategy
from .similarity import InputSimilaritySearchStrategy
from .iterative import (
    IterativeGreedySearchStrategy,
    ImprovedIterativeGreedySearchStrategy,
)

__all__ = [
    # Base system
    "BaseSearchStrategy",
    "SearchStrategyConfig",
    "SearchContext",
    "StrategyRegistry",
    "register_strategy",
    "get_strategy",
    "create_strategy_instance",
    "list_strategies",
    "get_strategy_registry",
    # Factory system
    "StrategyFactory",
    "create_strategy",
    "get_recommended_strategy",
    "get_available_strategies",
    "get_strategy_factory",
    # Strategy implementations
    "ExhaustiveSearchStrategy",
    "InputSimilaritySearchStrategy",
    "IterativeGreedySearchStrategy",
    "ImprovedIterativeGreedySearchStrategy",
    # Additional strategies (to be added as implemented)
    # "SimilarityBasedSearchStrategy",
    # "HybridSimilarityStrategy",
    # "GreedySearchStrategy",
    # "GreedyHybridStrategy",
    # "IterativeSearchStrategy",
    # "IterativeGreedyStrategy",
    # "LLMAgentSquareStrategy",
    # "LLMDynamicRegistryStrategy",
]
