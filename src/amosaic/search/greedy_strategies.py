"""
Greedy Search Strategies - Phase 2 Implementation

Extends existing search strategies with greedy (dynamic) component selection.
All strategies maintain backward compatibility by inheriting from existing ones.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .strategies import HybridSimilaritySearchStrategy
from .new_strategies import ImprovedHybridSimilarityStrategy
from .core import AgentConfig, SearchMetrics, ComponentMapping
from .evaluator import ConfigurationEvaluator
from .iterative_greedy import IterativeGreedySearcher


logger = logging.getLogger(__name__)


class GreedyHybridSimilarityStrategy(HybridSimilaritySearchStrategy):
    """
    Greedy version of HybridSimilaritySearchStrategy.

    Uses dynamic component selection during execution instead of
    pre-generating all configurations. Inherits all similarity logic
    from the parent class but changes execution mode to greedy.
    """

    execution_mode: str = "greedy"  # Override to use greedy execution

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        logger.info(
            "🚀 Initialized GreedyHybridSimilarityStrategy with dynamic component selection"
        )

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
        """
        Execute greedy hybrid similarity search.

        Key difference from parent: Uses greedy execution mode for dynamic
        component selection during workflow execution.
        """
        start_time = time.time()
        metrics = SearchMetrics(strategy_used=f"GreedyHybridSimilarityStrategy")

        logger.info("🔍 Starting GreedyHybridSimilarityStrategy search")
        logger.info(f"   Task prompt: {task_prompt[:100]}...")
        logger.info(f"   Test set size: {len(test_set)}")
        logger.info(f"   Target brand: {target_brand}")
        logger.info(f"   Budget: {budget}")
        logger.info(f"   Execution mode: GREEDY (dynamic selection)")

        # For greedy strategy, we create a single configuration that will use
        # dynamic component selection during execution
        greedy_config = AgentConfig(
            pipeline_type="manual",  # Use manual pipeline type as base
            brand=target_brand or "unknown",
            components={},  # Empty - components will be selected dynamically
            search_strategy="GreedyHybridSimilarityStrategy",
        )

        configs_to_evaluate = [greedy_config]

        # Split test set for similarity assessment and evaluation
        similarity_test_size = min(5, len(test_set) // 4) if len(test_set) > 8 else 1
        similarity_test_set = test_set[:similarity_test_size]
        remaining_test_set = test_set[similarity_test_size:]

        logger.info(
            f"Using {len(similarity_test_set)} tests for greedy selection, {len(remaining_test_set)} for evaluation"
        )

        # Use iterative greedy search instead of single configuration
        if not dry_run and remaining_test_set:
            evaluator = ConfigurationEvaluator(
                registry,
                component_mapping,
                self.intent_mapper,
                self.product_extractor,
                self.heuristic_rules,
                exclude_target_brand_components=exclude_target_brand_components,
                target_brand=target_brand,
            )

            # Use subset of test cases for iterative learning (budget efficiency)
            learning_test_set = similarity_test_set[:3]  # Use 2-3 cases for learning
            learning_ground_truth = (
                ground_truth_data[: len(learning_test_set)]
                if ground_truth_data
                else None
            )

            # Create iterative searcher with simple strategy (static properties only)
            searcher = IterativeGreedySearcher(
                registry=registry,
                component_mapping=component_mapping,
                evaluator=evaluator,
                budget=budget or 8,  # Default budget of 8 iterations
                exploration_rate=0.3,
                use_dynamic_properties=False,  # Simple greedy: static only
                exclude_target_brand_components=exclude_target_brand_components,
                target_brand=target_brand,
            )

            # Execute iterative search
            try:
                best_config, search_metadata = searcher.search(
                    task_prompt=task_prompt,
                    test_subset=learning_test_set,
                    ground_truth_subset=learning_ground_truth,
                    target_brand=target_brand,
                )

                if best_config:
                    # Evaluate best config on full test set for final metrics
                    logger.info("🔬 Evaluating best configuration on full test set")
                    final_config = evaluator.evaluate_configuration(
                        best_config,
                        remaining_test_set,
                        (
                            ground_truth_data[len(learning_test_set) :]
                            if ground_truth_data
                            else None
                        ),
                        task_prompt=task_prompt,
                        execution_mode="greedy",
                    )

                    # Update metrics
                    metrics.best_accuracy = final_config.f1_score or 0.0
                    metrics.total_configurations_tried = search_metadata[
                        "configurations_tested"
                    ]

                    # Add evaluation record with search trajectory
                    evaluation_record = {
                        "config_index": 0,
                        "cumulative_time_s": time.time() - start_time,
                        "success": True,
                        "f1_score": final_config.f1_score or 0.0,
                        "components": final_config.components,
                        "is_f1_improvement": True,
                        "improvement_reason": f"Iterative greedy search completed ({search_metadata['iterations_completed']} iterations)",
                        "search_trajectory": search_metadata["trajectory"],
                        "component_performances": search_metadata[
                            "component_performances"
                        ],
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    logger.info(
                        f"🎉 Greedy strategy achieved F1: {metrics.best_accuracy:.3f}"
                    )
                    logger.info(
                        f"📊 Search trajectory: {len(search_metadata['trajectory'])} configurations tested"
                    )

                    # Log the search trajectory with more details
                    logger.info(f"\n📈 GREEDY HYBRID SIMILARITY - SEARCH TRAJECTORY:")
                    for i, step in enumerate(search_metadata["trajectory"]):
                        marker = (
                            "🏆"
                            if i
                            == search_metadata["trajectory"].index(
                                max(
                                    search_metadata["trajectory"],
                                    key=lambda x: x["f1_score"],
                                )
                            )
                            else "  "
                        )
                        logger.info(
                            f"{marker} Step {i+1}: F1={step['f1_score']:.3f}, Latency={step['latency']:.2f}s"
                        )
                        logger.info(f"     Components: {step['components']}")

                    logger.info(f"\n🧮 COMPONENT INSIGHTS:")
                    for comp_id, perf in search_metadata[
                        "component_performances"
                    ].items():
                        logger.info(
                            f"   {comp_id}: {perf['tests']} tests, avg F1={perf['avg_f1']:.3f}, success={perf['success_rate']:.1%}"
                        )

                    metrics.search_duration_seconds = time.time() - start_time
                    return [final_config], metrics

            except Exception as e:
                logger.error(f"Failed to execute iterative greedy search: {e}")
                # Fallback to empty result
                return [], metrics

        # Set workflow vertex mappings for dry run configurations
        for config in configs_to_evaluate:
            if (
                not hasattr(config, "workflow_vertex_mapping")
                or not config.workflow_vertex_mapping
            ):
                config.workflow_vertex_mapping = {"greedy": "dynamic_selection"}

        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"🏁 GreedyHybridSimilarityStrategy completed in {metrics.search_duration_seconds:.2f}s"
        )

        return configs_to_evaluate, metrics


class GreedyImprovedHybridSimilarityStrategy(ImprovedHybridSimilarityStrategy):
    """
    Greedy version of ImprovedHybridSimilarityStrategy.

    Uses dynamic component selection during execution with enhanced
    similarity-based heuristics for component selection.
    """

    execution_mode: str = "greedy"  # Override to use greedy execution

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        logger.info(
            "🚀 Initialized GreedyImprovedHybridSimilarityStrategy with enhanced dynamic selection"
        )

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
        """
        Execute improved greedy hybrid similarity search.

        Combines dynamic component selection with enhanced similarity
        scoring and intelligent component coordination.
        """
        start_time = time.time()
        metrics = SearchMetrics(strategy_used=f"GreedyImprovedHybridSimilarityStrategy")

        logger.info("🔍 Starting GreedyImprovedHybridSimilarityStrategy search")
        logger.info(f"   Task prompt: {task_prompt[:100]}...")
        logger.info(f"   Test set size: {len(test_set)}")
        logger.info(f"   Target brand: {target_brand}")
        logger.info(f"   Budget: {budget}")
        logger.info(
            f"   Execution mode: GREEDY ENHANCED (intelligent dynamic selection)"
        )

        # For improved greedy strategy, create configuration with enhanced settings
        greedy_config = AgentConfig(
            pipeline_type="manual",  # Use manual pipeline type as base
            brand=target_brand or "unknown",
            components={},  # Empty - components will be selected dynamically
            search_strategy="GreedyImprovedHybridSimilarityStrategy",
        )

        configs_to_evaluate = [greedy_config]

        # Enhanced test set splitting for better similarity assessment
        similarity_test_size = min(8, len(test_set) // 3) if len(test_set) > 12 else 2
        similarity_test_set = test_set[:similarity_test_size]
        remaining_test_set = test_set[similarity_test_size:]

        logger.info(
            f"Using {len(similarity_test_set)} tests for enhanced greedy selection, {len(remaining_test_set)} for evaluation"
        )

        # Use enhanced iterative greedy search with dynamic properties
        if not dry_run and remaining_test_set:
            evaluator = ConfigurationEvaluator(
                registry,
                component_mapping,
                self.intent_mapper,
                self.product_extractor,
                self.heuristic_rules,
                exclude_target_brand_components=exclude_target_brand_components,
                target_brand=target_brand,
            )

            # Use larger subset for enhanced learning
            learning_test_set = similarity_test_set[
                :5
            ]  # Use more cases for better learning
            learning_ground_truth = (
                ground_truth_data[: len(learning_test_set)]
                if ground_truth_data
                else None
            )

            # Create enhanced iterative searcher with dynamic properties
            searcher = IterativeGreedySearcher(
                registry=registry,
                component_mapping=component_mapping,
                evaluator=evaluator,
                budget=budget or 12,  # Larger budget for enhanced search
                exploration_rate=0.25,  # Less exploration, more exploitation
                use_dynamic_properties=True,  # Enhanced: use dynamic properties
                exclude_target_brand_components=exclude_target_brand_components,
                target_brand=target_brand,
            )

            # Execute enhanced iterative search
            try:
                best_config, search_metadata = searcher.search(
                    task_prompt=task_prompt,
                    test_subset=learning_test_set,
                    ground_truth_subset=learning_ground_truth,
                    target_brand=target_brand,
                )

                if best_config:
                    # Evaluate best config on full test set for final metrics
                    logger.info(
                        "🔬 Evaluating best enhanced configuration on full test set"
                    )
                    final_config = evaluator.evaluate_configuration(
                        best_config,
                        remaining_test_set,
                        (
                            ground_truth_data[len(learning_test_set) :]
                            if ground_truth_data
                            else None
                        ),
                        task_prompt=task_prompt,
                        execution_mode="greedy",
                    )

                    # Update metrics with enhanced scoring
                    metrics.best_accuracy = final_config.f1_score or 0.0
                    metrics.total_configurations_tried = search_metadata[
                        "configurations_tested"
                    ]

                    # Add evaluation record with enhanced trajectory
                    evaluation_record = {
                        "config_index": 0,
                        "cumulative_time_s": time.time() - start_time,
                        "success": True,
                        "f1_score": final_config.f1_score or 0.0,
                        "components": final_config.components,
                        "is_f1_improvement": True,
                        "improvement_reason": f"Enhanced iterative greedy search completed ({search_metadata['iterations_completed']} iterations)",
                        "search_trajectory": search_metadata["trajectory"],
                        "component_performances": search_metadata[
                            "component_performances"
                        ],
                        "enhanced_features": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    logger.info(
                        f"🎉 Enhanced greedy strategy achieved F1: {metrics.best_accuracy:.3f}"
                    )
                    logger.info(
                        f"📊 Enhanced search trajectory: {len(search_metadata['trajectory'])} configurations tested"
                    )

                    # Log the enhanced search trajectory with more details
                    logger.info(f"\n📈 ENHANCED GREEDY SIMILARITY - SEARCH TRAJECTORY:")
                    for i, step in enumerate(search_metadata["trajectory"]):
                        marker = (
                            "🏆"
                            if i
                            == search_metadata["trajectory"].index(
                                max(
                                    search_metadata["trajectory"],
                                    key=lambda x: x["f1_score"],
                                )
                            )
                            else "  "
                        )
                        logger.info(
                            f"{marker} Enhanced Step {i+1}: F1={step['f1_score']:.3f}, Latency={step['latency']:.2f}s"
                        )
                        logger.info(f"     Components: {step['components']}")

                    logger.info(f"\n🧮 ENHANCED COMPONENT INSIGHTS:")
                    for comp_id, perf in search_metadata[
                        "component_performances"
                    ].items():
                        logger.info(
                            f"   {comp_id}: {perf['tests']} tests, avg F1={perf['avg_f1']:.3f}, success={perf['success_rate']:.1%}"
                        )

                    metrics.search_duration_seconds = time.time() - start_time
                    return [final_config], metrics

            except Exception as e:
                logger.error(f"Failed to execute enhanced iterative greedy search: {e}")
                # Fallback to empty result
                return [], metrics

        # Set workflow vertex mappings for dry run configurations
        for config in configs_to_evaluate:
            if (
                not hasattr(config, "workflow_vertex_mapping")
                or not config.workflow_vertex_mapping
            ):
                config.workflow_vertex_mapping = {
                    "enhanced_greedy": "intelligent_dynamic_selection"
                }

        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"🏁 GreedyImprovedHybridSimilarityStrategy completed in {metrics.search_duration_seconds:.2f}s"
        )

        return configs_to_evaluate, metrics
