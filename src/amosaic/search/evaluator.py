"""
Configuration evaluation logic for agent search.
"""

import time
import logging
from typing import List, Dict, Any, Optional

from .core import AgentConfig, ComponentMapping
from ..pipelines.manual import ManualPipeline
from ..pipelines.random import RandomPipeline
from ..pipelines.greedy import GreedyPipeline
from ..pipelines.naive_heuristics import NaiveHeuristicsPipeline

logger = logging.getLogger(__name__)


class ConfigurationEvaluator:
    """Evaluates agent configurations against test data"""

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper=None,
        product_extractor=None,
        heuristic_rules=None,
        exclude_target_brand_components: bool = True,
        target_brand: str = None,
    ):
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.heuristic_rules = heuristic_rules or {}
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

    def evaluate_configuration(
        self,
        config: AgentConfig,
        test_set: List[str],
        ground_truth_data: Optional[List[Dict]] = None,
        task_prompt: str = "",
        execution_mode: str = "static",
    ) -> AgentConfig:
        """Evaluate a single configuration against test data"""

        start_time = time.time()

        logger.info(
            f"🔬 EVALUATING CONFIG: {config.pipeline_type} pipeline for {config.brand}"
        )
        logger.info(f"   Components: {config.components}")

        # Create pipeline
        pipeline = self._create_pipeline(config, task_prompt, execution_mode)
        config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(config)

        logger.info(f"   Workflow mapping: {config.workflow_vertex_mapping}")

        # Run tests with individual comparisons and cumulative metrics tracking
        results = []
        individual_latencies = []
        individual_costs = []

        # Initialize cumulative metrics counters (for final calculation)
        cumulative_intent_correct = 0
        cumulative_all_predicted_products = (
            []
        )  # All retrieved products across all tests
        cumulative_all_gt_products = []  # All ground truth products across all tests

        logger.info(f"   Running {len(test_set)} test cases...")

        for i, test_input in enumerate(test_set):
            try:
                # Clear test case start logging
                logger.info(
                    f"   🧪 TEST CASE {i+1}/{len(test_set)}: Starting evaluation"
                )
                logger.info(
                    f"       Input: '{test_input[:100]}{'...' if len(test_input) > 100 else ''}'"
                )

                test_start = time.time()
                result = pipeline.run(test_input)
                test_end = time.time()

                # Record actual execution time
                execution_time_s = test_end - test_start
                individual_latencies.append(execution_time_s)

                # Extract result details
                intent = result.get("intent", "None")
                entities = result.get("named_entities", [])
                retrieved_products = result.get("retrieved_products", [])

                logger.info(f"       ⚡ Execution time: {execution_time_s:.3f}s")
                logger.info(f"       🎯 Intent: {intent}")
                logger.info(
                    f"       🏷️  Entities: {len(entities)} extracted: {entities[:3]}{'...' if len(entities) > 3 else ''}"
                )
                logger.info(f"       📦 Products: {len(retrieved_products)} retrieved")
                if retrieved_products and self.product_extractor:
                    product_names = [
                        self.product_extractor.extract_product_name(p)
                        for p in retrieved_products[:3]
                    ]
                    logger.info(f"       🔝 Top products: {product_names}")

                results.append(result)

                # Individual test case comparison with ground truth
                if ground_truth_data and i < len(ground_truth_data):
                    gt = ground_truth_data[i]
                    test_metrics = self._compare_individual_test_result(
                        result, gt, config, i + 1
                    )

                    # Update cumulative counters for final metrics calculation
                    if test_metrics["intent_correct"]:
                        cumulative_intent_correct += 1

                    # Accumulate all products for cumulative precision/recall calculation
                    cumulative_all_predicted_products.extend(
                        test_metrics["predicted_products"]
                    )
                    cumulative_all_gt_products.extend(test_metrics["gt_products"])

                    # Show progressive metrics every 3 tests or at the end
                    if (i + 1) % 3 == 0 or i == len(test_set) - 1:
                        intent_acc = (
                            cumulative_intent_correct / (i + 1) if (i + 1) > 0 else 0.0
                        )

                        # Calculate cumulative precision/recall so far
                        if (
                            cumulative_all_predicted_products
                            and cumulative_all_gt_products
                        ):
                            predicted_set = set(cumulative_all_predicted_products)
                            gt_set = set(cumulative_all_gt_products)

                            true_positives = len(predicted_set & gt_set)
                            cumulative_precision = (
                                true_positives / len(predicted_set)
                                if predicted_set
                                else 0.0
                            )
                            cumulative_recall = (
                                true_positives / len(gt_set) if gt_set else 0.0
                            )
                            cumulative_f1 = (
                                2
                                * cumulative_precision
                                * cumulative_recall
                                / (cumulative_precision + cumulative_recall)
                                if (cumulative_precision + cumulative_recall) > 0
                                else 0.0
                            )
                        else:
                            cumulative_precision = cumulative_recall = cumulative_f1 = (
                                0.0
                            )

                        logger.info(f"       📊 CUMULATIVE METRICS after {i+1} tests:")
                        logger.info(
                            f"           Intent Accuracy: {intent_acc:.3f} ({cumulative_intent_correct}/{i+1})"
                        )
                        logger.info(
                            f"           Total Products: Retrieved={len(cumulative_all_predicted_products)}, GroundTruth={len(cumulative_all_gt_products)}"
                        )
                        logger.info(
                            f"           Cumulative P={cumulative_precision:.3f}, R={cumulative_recall:.3f}, F1={cumulative_f1:.3f}"
                        )

                # Calculate cost per workflow run (simplified model)
                base_cost = 0.001  # Base cost per workflow
                complexity_cost = len(result.get("retrieved_products", [])) * 0.0001
                individual_costs.append(base_cost + complexity_cost)

                logger.info(f"   ✅ TEST CASE {i+1} completed successfully")

            except Exception as e:
                logger.warning(f"   ❌ TEST CASE {i+1} failed: {e}")
                continue

        # For greedy execution, extract and record selected components from results BEFORE metrics calculation
        if execution_mode == "greedy" and results:
            # Look for greedy selected components in the first result (they should be consistent)
            first_result = results[0]
            greedy_selected = first_result.get("_greedy_selected_components", {})

            if greedy_selected:
                logger.info(
                    f"🔧 Recording greedy-selected components: {greedy_selected}"
                )
                # Update config.components with the dynamically selected components
                config.components = greedy_selected.copy()
                # Also create workflow vertex mapping for the selected components
                config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(
                    config
                )
                logger.info(
                    f"   Updated workflow mapping: {config.workflow_vertex_mapping}"
                )
            else:
                logger.warning("⚠️ No greedy selected components found in results")

        # Calculate comprehensive final metrics (now with correct component info for greedy)
        logger.info(
            f"   🧮 CALCULATING FINAL METRICS for all {len(results)} test results..."
        )
        self._calculate_final_metrics(results, ground_truth_data, config)

        # Latency metrics (all in seconds, 2 decimal places)
        if individual_latencies:
            config.latency_s = round(
                sum(individual_latencies) / len(individual_latencies), 2
            )
            config.total_latency_s = round(sum(individual_latencies), 2)
        else:
            config.latency_s = 0.0
            config.total_latency_s = 0.0

        # Cost metrics
        if individual_costs:
            config.avg_cost_usd_per_workflow = round(
                sum(individual_costs) / len(individual_costs), 4
            )
            config.total_cost_usd = round(sum(individual_costs), 4)
        else:
            config.avg_cost_usd_per_workflow = 0.0
            config.total_cost_usd = 0.0

        # Log final calculated metrics
        logger.info(f"   📊 FINAL METRICS:")
        logger.info(
            f"      Precision: {config.precision:.3f}, Recall: {config.recall:.3f}, F1: {config.f1_score:.3f}"
        )
        logger.info(f"      Intent Accuracy: {config.intent_accuracy:.3f}")
        logger.info(
            f"      Latency: {config.latency_s:.2f}s, Cost: ${config.avg_cost_usd_per_workflow:.4f}"
        )
        if hasattr(config, "component_metrics") and config.component_metrics:
            for comp_type, metrics in config.component_metrics.items():
                logger.info(f"      {comp_type}: {metrics}")

        return config

    def _create_pipeline(
        self, config: AgentConfig, task_prompt: str = "", execution_mode: str = "static"
    ):
        """Create pipeline based on configuration and execution mode"""

        # Check if we should use greedy execution mode
        if execution_mode == "greedy":
            logger.info(f"Creating GreedyPipeline for dynamic component selection")
            return GreedyPipeline(
                registry=self.registry,
                component_mapping=self.component_mapping,
                task_prompt=task_prompt,
                components_config=config.components,
                exclude_target_brand_components=self.exclude_target_brand_components,
                target_brand=self.target_brand,
            )

        # Default to existing static pipeline types
        if config.pipeline_type == "manual":
            return ManualPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
                keyword=config.brand or "gap",
                components_config=config.components,  # Pass the actual component configuration
            )
        elif config.pipeline_type == "random":
            return RandomPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
            )
        elif config.pipeline_type == "heuristics":
            return NaiveHeuristicsPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
                heuristic_rules=self.heuristic_rules,
                fallback_keyword="gap",
            )
        else:
            raise ValueError(f"Unknown pipeline type: {config.pipeline_type}")

    def _create_workflow_vertex_mapping(self, config: AgentConfig) -> Dict[str, str]:
        """Create workflow vertex mapping"""
        vertex_mapping = {}

        for i, (role, comp_id) in enumerate(config.components.items()):
            if comp_id:
                vertex_id = f"component_{i}_{comp_id}"
                vertex_mapping[vertex_id] = comp_id

        return vertex_mapping

    def _compare_individual_test_result(
        self, result: Dict, ground_truth: Dict, config: AgentConfig, test_num: int
    ) -> Dict:
        """Compare individual test result with ground truth and return metrics"""

        # Get the intent classifier component ID for correct mapping
        intent_classifier_role = self.component_mapping.get_role_for_capability(
            "intent_classifier"
        )
        intent_classifier_id = config.components.get(intent_classifier_role)

        # For greedy execution or when component ID is missing, try to extract from result state
        if not intent_classifier_id and hasattr(result, "get"):
            # Try to extract from the selected components stored in the result
            selected_components = result.get("selected_components", {})
            if selected_components:
                intent_classifier_id = selected_components.get(intent_classifier_role)
                logger.debug(
                    f"Extracted intent classifier from result state: {intent_classifier_id}"
                )

            # If still not found, try workflow_vertex_mapping but use dynamic lookup
            if not intent_classifier_id and config.workflow_vertex_mapping:
                # Look for any intent classifier in the mapping (not hardcoded brand-specific one)
                for vertex_id, comp_id in config.workflow_vertex_mapping.items():
                    if "intent_classifier" in comp_id:
                        intent_classifier_id = comp_id
                        logger.debug(
                            f"Found intent classifier in workflow mapping: {intent_classifier_id}"
                        )
                        break

        # Intent comparison
        predicted_intent = self._map_intent_id_to_label(
            result.get("intent"), intent_classifier_id
        )
        gt_intent = ground_truth.get("intent")
        intent_correct = (
            predicted_intent == gt_intent if predicted_intent and gt_intent else False
        )

        # Product comparison
        retrieved_products = result.get("retrieved_products", [])
        if self.product_extractor:
            predicted_product_names = [
                self.product_extractor.extract_product_name(p).strip().lower()
                for p in retrieved_products
            ]
        else:
            predicted_product_names = [
                str(p).strip().lower() for p in retrieved_products
            ]

        gt_product_names = [
            item.strip().lower() for item in ground_truth.get("items", [])
        ]

        # Calculate precision, recall, F1 for this test
        precision = None
        recall = None
        f1 = None

        if predicted_product_names and gt_product_names:
            predicted_set = set(predicted_product_names)
            gt_set = set(gt_product_names)

            true_positives = len(predicted_set & gt_set)
            precision = true_positives / len(predicted_set) if predicted_set else 0.0
            recall = true_positives / len(gt_set) if gt_set else 0.0
            f1 = (
                (2 * precision * recall) / (precision + recall)
                if (precision + recall) > 0
                else 0.0
            )

        # Log individual comparison results
        logger.info(f"       🔍 GROUND TRUTH COMPARISON:")
        logger.info(
            f"           Intent: predicted='{predicted_intent}' vs gt='{gt_intent}' ({'✅' if intent_correct else '❌'})"
        )
        logger.info(
            f"           Products: predicted={predicted_product_names[:3]}{'...' if len(predicted_product_names) > 3 else ''}"
        )
        logger.info(
            f"           Products: ground_truth={gt_product_names[:3]}{'...' if len(gt_product_names) > 3 else ''}"
        )
        if precision is not None:
            logger.info(
                f"           Metrics: P={precision:.3f}, R={recall:.3f}, F1={f1:.3f}"
            )

        return {
            "intent_correct": intent_correct,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "predicted_intent": predicted_intent,
            "gt_intent": gt_intent,
            "predicted_products": predicted_product_names,
            "gt_products": gt_product_names,
        }

    def _map_intent_id_to_label(self, intent_id, component_id: str):
        """Convert intent ID to label using the intent mapper"""
        if self.intent_mapper:
            return self.intent_mapper.get_intent_label(component_id, intent_id)

        # Fallback if no intent mapper provided
        if isinstance(intent_id, str):
            return intent_id
        if intent_id is None:
            return "default"
        return str(intent_id)

    def _calculate_final_metrics(
        self,
        results: List[Dict],
        ground_truth_data: Optional[List[Dict]],
        config: AgentConfig,
    ) -> None:
        """Calculate comprehensive metrics at both component and workflow levels"""
        from .metrics import MetricsCalculator

        calculator = MetricsCalculator(
            self.component_mapping, self.intent_mapper, self.product_extractor
        )
        calculator.calculate_metrics(results, ground_truth_data, config)
