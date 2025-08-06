"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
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
from .greedy_strategies import (
    GreedyHybridSimilarityStrategy,
    GreedyImprovedHybridSimilarityStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Available strategies
        available_strategies = [
            "exhaustive_search",
            "input_similarity",
            "enhanced_similarity",
            "hybrid_similarity",
            "llm_agentsquare",
            "llm_dynamic_registry",
            "improved_hybrid_similarity",
            "greedy_hybrid_similarity",
            "greedy_improved_hybrid_similarity",
        ]

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "llm_agentsquare":
            strategy = LLMAgentSquareStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "llm_dynamic_registry":
            strategy = LLMDynamicRegistryStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "improved_hybrid_similarity":
            strategy = ImprovedHybridSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "greedy_hybrid_similarity":
            strategy = GreedyHybridSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "greedy_improved_hybrid_similarity":
            strategy = GreedyImprovedHybridSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(
                f"Unknown search strategy: '{search_strategy}'. "
                f"Available strategies: {', '.join(available_strategies)}. "
                f"Strategy descriptions:\n"
                f"  - exhaustive_search: Systematic evaluation of all possible combinations\n"
                f"  - input_similarity: Pure input distribution comparison\n"
                f"  - enhanced_similarity: Multi-factor similarity (top 2 brands)\n"
                f"  - hybrid_similarity: Similarity-guided comprehensive search\n"
                f"  - llm_agentsquare: LLM-based iterative component selection (AgentSquare baseline)\n"
                f"  - llm_dynamic_registry: LLM with dynamic registry context for better selection\n"
                f"  - improved_hybrid_similarity: Hybrid similarity with dynamic field integration\n"
                f"  - greedy_hybrid_similarity: Greedy dynamic component selection with similarity guidance\n"
                f"  - greedy_improved_hybrid_similarity: Advanced greedy strategy with dynamic field integration"
            )

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )
