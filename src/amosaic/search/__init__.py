"""
Agent configuration search package.
Generic, extensible search functionality for finding optimal agent configurations.
"""

from .core import (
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

from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .metrics import MetricsCalculator
from .tracker import SearchTracker
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)
from .new_strategies import (
    LLMAgentSquareStrategy,
    LLMDynamicRegistryStrategy,
    ImprovedHybridSimilarityStrategy,
)
from .searcher import AgentConfigSearcher, search_agent_config

__all__ = [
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
    "ConfigurationGenerator",
    "ConfigurationEvaluator",
    "MetricsCalculator",
    "SearchTracker",
    "ExhaustiveSearchStrategy",
    "InputSemanticSimilarityStrategy",
    "SimilarityBasedSearchStrategy",
    "HybridSimilaritySearchStrategy",
    "LLMAgentSquareStrategy",
    "LLMDynamicRegistryStrategy",
    "ImprovedHybridSimilarityStrategy",
    "AgentConfigSearcher",
    "search_agent_config",
]
