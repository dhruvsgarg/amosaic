"""
AMosaic Core Search Module

This module provides the consolidated search functionality, replacing the fragmented
search system with a clean, modular architecture.

Key Components:
- SearchEngine: Main search coordinator (replaces searcher.py)
- ConfigurationEvaluator: Configuration evaluation logic
- ConfigurationGenerator: Configuration generation logic
- SearchTracker: Search progress and statistics tracking
- Strategies: Pluggable search strategy implementations

Architecture:
    core/search/
    ├── engine.py           # Main search coordinator
    ├── evaluator.py        # Configuration evaluation
    ├── generator.py        # Configuration generation  
    ├── tracker.py          # Progress tracking
    └── strategies/         # Strategy implementations
        ├── base.py         # Abstract base classes
        ├── exhaustive.py   # Exhaustive search
        ├── similarity.py   # Similarity-based search
        ├── greedy.py       # Greedy optimization
        ├── iterative.py    # Iterative improvement
        ├── llm.py          # LLM-powered strategies
        └── factory.py      # Strategy factory/registry
"""

# Import our new self-contained interfaces - no more dependency on old search.core!
from .interfaces import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    SimilarityCalculator,
    ConfigurationTemplates,
    SearchStrategy,
    ConfigurationValidator,
    ConfigurationSignature,
)

# Import main search functionality
from .engine import SearchEngine
from .evaluator import ConfigurationEvaluator
from .generator import ConfigurationGenerator
from .tracker import SearchTracker

# Strategy system
from .strategies import (
    BaseSearchStrategy,
    SearchStrategyConfig,
    create_strategy,
    get_available_strategies,
    ExhaustiveSearchStrategy,
    InputSimilaritySearchStrategy,
    IterativeGreedySearchStrategy,
    ImprovedIterativeGreedySearchStrategy,
)

__all__ = [
    # Core interfaces and data structures
    "AgentConfig",
    "ComponentMapping",
    "SearchMetrics",
    "IntentMapper",
    "ProductExtractor",
    "ComponentSelector",
    "ProgressTracker",
    "SimilarityCalculator",
    "ConfigurationTemplates",
    "SearchStrategy",
    "ConfigurationValidator",
    "ConfigurationSignature",
    # Main search functionality
    "SearchEngine",
    "ConfigurationEvaluator",
    "ConfigurationGenerator",
    "SearchTracker",
    # Strategy system
    "BaseSearchStrategy",
    "SearchStrategyConfig",
    "create_strategy",
    "get_available_strategies",
    "ExhaustiveSearchStrategy",
    "InputSimilaritySearchStrategy",
    "IterativeGreedySearchStrategy",
    "ImprovedIterativeGreedySearchStrategy",
]
