"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison

    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.

    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(
            test_set, existing_configs
        )

        logger.info(
            f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})"
        )

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)"
                    )
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(
                        f"   Input Similarity Score: {config.similarity_score:.3f}"
                    )
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "input_similarity",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for input similarity search: {e}"
                )
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator

        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(
                evaluated_configs[0], constraints
            ):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""

        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None

        logger.info("🔍 Comparing input distributions:")

        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    " ".join(brand_config["test_set"])
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            logger.info(f"  {brand}: {similarity:.3f} similarity")

            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand

        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors

    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution)
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)

    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [
            (brand, score) for brand, score, _ in similarity_scores[:2]
        ]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "hybrid_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)
