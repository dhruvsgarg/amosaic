"""
Metrics calculation logic for agent configuration evaluation.
"""

import logging
from typing import List, Dict, Any, Optional

from .core import AgentConfig, ComponentMapping

logger = logging.getLogger(__name__)


class MetricsCalculator:
    """Calculates comprehensive metrics at both component and workflow levels"""

    def __init__(
        self,
        component_mapping: ComponentMapping,
        intent_mapper=None,
        product_extractor=None,
    ):
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor

    def calculate_metrics(
        self,
        results: List[Dict],
        ground_truth_data: Optional[List[Dict]],
        config: AgentConfig,
    ) -> None:
        """
        Calculate comprehensive metrics at both component and workflow levels.

        Component-level metrics:
        - Intent classifier: accuracy (predicted vs ground truth intent)
        - NER: average entities extracted per input
        - Retriever: avg products retrieved + precision/recall vs ground truth

        Workflow-level metrics:
        - Final pipeline output precision, recall, F1-score vs ground truth
        - Exact match ratio, Jaccard similarity
        """
        logger.info(
            f"   🧮 CALCULATING FINAL METRICS: {len(results)} results vs {len(ground_truth_data or [])} ground truth"
        )
        logger.info(
            f"   📊 Using CUMULATIVE approach: all predictions vs all ground truth combined"
        )

        if not results or not ground_truth_data:
            # Set fallback values for workflow metrics when no ground truth available
            config.total_test_cases = len(
                results
            )  # Number of test cases that were actually run

            # When no ground truth is available, set reasonable defaults
            # These indicate successful execution but no evaluation possible
            config.precision = 0.0  # Cannot calculate precision without ground truth
            config.recall = 0.0  # Cannot calculate recall without ground truth
            config.f1_score = 0.0  # Cannot calculate F1 without ground truth
            config.exact_match_ratio = 0.0
            config.jaccard_similarity = 0.0
            config.intent_accuracy = 0.0

            # Set reasonable component metrics based on actual execution
            if results:
                # Calculate actual component metrics from results
                total_entities_extracted = sum(
                    len(result.get("extracted_entities", [])) for result in results
                )
                total_products_retrieved = sum(
                    len(result.get("retrieved_products", [])) for result in results
                )
                avg_entities_extracted = total_entities_extracted / len(results)
                avg_products_retrieved = total_products_retrieved / len(results)
            else:
                avg_entities_extracted = 0.0
                avg_products_retrieved = 0.0

            # Set component metrics with actual values
            config.component_metrics = {
                "intent_classifier": {
                    "accuracy": 0.0
                },  # Cannot evaluate without ground truth
                "ner": {"avg_entities_extracted": avg_entities_extracted},
                "retriever": {
                    "avg_products_retrieved": avg_products_retrieved,
                    "precision": 0.0,  # Cannot calculate without ground truth
                    "recall": 0.0,  # Cannot calculate without ground truth
                    "f1_score": 0.0,  # Cannot calculate without ground truth
                    "exact_match_ratio": 0.0,
                    "jaccard_similarity": 0.0,
                },
            }
            return

        total = min(len(results), len(ground_truth_data))
        config.total_test_cases = total

        # Initialize counters for workflow metrics
        intent_correct = 0
        all_predicted_products = []
        all_gt_products = []
        exact_matches = 0
        precision_scores = []
        recall_scores = []
        jaccard_scores = []

        # Initialize counters for component metrics
        total_entities_extracted = 0
        total_products_retrieved = 0
        retriever_precision_scores = []
        retriever_recall_scores = []
        retriever_jaccard_scores = []
        retriever_exact_matches = 0

        # Get the intent classifier component ID for correct mapping
        intent_classifier_role = self.component_mapping.get_role_for_capability(
            "intent_classifier"
        )
        intent_classifier_id = config.components.get(intent_classifier_role)

        for i in range(total):
            result = results[i]
            gt = ground_truth_data[i]

            # For greedy execution or when component ID is missing, try to extract from result state
            if not intent_classifier_id and hasattr(result, "get"):
                # Try to extract from the selected components stored in the result
                selected_components = result.get("selected_components", {})
                if selected_components:
                    intent_classifier_id = selected_components.get(
                        intent_classifier_role
                    )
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

            # Component-level: Intent classifier accuracy
            if intent_classifier_id:
                predicted_intent = self._map_intent_id_to_label(
                    result.get("intent"), intent_classifier_id
                )
                gt_intent = gt.get("intent")

                # Debug logging for intent comparison
                if i == 0:  # Only log for first test case to avoid spam
                    logger.info(
                        f"Intent comparison: predicted='{predicted_intent}' vs ground_truth='{gt_intent}'"
                    )

                # Exact intent matching only
                if predicted_intent and gt_intent:
                    if predicted_intent == gt_intent:
                        intent_correct += 1

            # Component-level: NER entities count
            extracted_entities = result.get("named_entities", [])
            total_entities_extracted += len(extracted_entities)

            # Component-level: Retriever metrics
            retrieved_products = result.get("retrieved_products", [])
            total_products_retrieved += len(retrieved_products)

            # Retriever output vs ground truth (component-level)
            if self.product_extractor:
                retriever_predicted_products = [
                    self.product_extractor.extract_product_name(p).strip().lower()
                    for p in retrieved_products
                ]
            else:
                retriever_predicted_products = [
                    str(p).strip().lower() for p in retrieved_products
                ]

            gt_products = [item.strip().lower() for item in gt.get("items", [])]

            # Debug logging to identify the mismatch
            if i == 0:  # Only log for first test case to avoid spam
                logger.info(f"Retrieved products: {retriever_predicted_products}")
                logger.info(f"Ground truth products: {gt_products}")

            if retriever_predicted_products and gt_products:
                # Exact matching only for retriever products
                retriever_predicted_set = set(retriever_predicted_products)
                gt_set = set(gt_products)
                retriever_intersection = retriever_predicted_set.intersection(gt_set)
                retriever_exact_matches += len(retriever_intersection)

                # Per-query retriever metrics
                retriever_precision = (
                    len(retriever_intersection) / len(retriever_predicted_set)
                    if retriever_predicted_set
                    else 0.0
                )
                retriever_recall = (
                    len(retriever_intersection) / len(gt_set) if gt_set else 0.0
                )

                retriever_precision_scores.append(retriever_precision)
                retriever_recall_scores.append(retriever_recall)

                # Retriever Jaccard similarity
                retriever_union = retriever_predicted_set.union(gt_set)
                retriever_jaccard = (
                    len(retriever_intersection) / len(retriever_union)
                    if retriever_union
                    else 0.0
                )
                retriever_jaccard_scores.append(retriever_jaccard)

            # Workflow-level: Final pipeline output metrics (top 5 products)
            workflow_predicted_products = [
                (
                    self.product_extractor.extract_product_name(p).strip().lower()
                    if self.product_extractor
                    else str(p).strip().lower()
                )
                for p in retrieved_products[:5]  # Top 5 for workflow evaluation
            ]

            # Store for overall workflow metrics
            all_predicted_products.extend(workflow_predicted_products)
            all_gt_products.extend(gt_products)

            if workflow_predicted_products and gt_products:
                # Exact matching only for workflow products
                workflow_predicted_set = set(workflow_predicted_products)
                gt_set = set(gt_products)
                workflow_intersection = workflow_predicted_set.intersection(gt_set)
                exact_matches += len(workflow_intersection)

                # Per-query workflow metrics
                workflow_precision = (
                    len(workflow_intersection) / len(workflow_predicted_set)
                    if workflow_predicted_set
                    else 0.0
                )
                workflow_recall = (
                    len(workflow_intersection) / len(gt_set) if gt_set else 0.0
                )

                precision_scores.append(workflow_precision)
                recall_scores.append(workflow_recall)

                # Workflow Jaccard similarity
                workflow_union = workflow_predicted_set.union(gt_set)
                workflow_jaccard = (
                    len(workflow_intersection) / len(workflow_union)
                    if workflow_union
                    else 0.0
                )
                jaccard_scores.append(workflow_jaccard)

        # Calculate component-level metrics
        intent_classifier_accuracy = (
            round(intent_correct / total, 3) if total > 0 else 0.0
        )
        avg_entities_extracted = (
            round(total_entities_extracted / total, 2) if total > 0 else 0.0
        )
        avg_products_retrieved = (
            round(total_products_retrieved / total, 2) if total > 0 else 0.0
        )

        # Retriever component metrics
        retriever_precision = (
            round(sum(retriever_precision_scores) / len(retriever_precision_scores), 3)
            if retriever_precision_scores
            else 0.0
        )
        retriever_recall = (
            round(sum(retriever_recall_scores) / len(retriever_recall_scores), 3)
            if retriever_recall_scores
            else 0.0
        )

        # Retriever F1-score
        if retriever_precision + retriever_recall > 0:
            retriever_f1_score = round(
                2
                * (retriever_precision * retriever_recall)
                / (retriever_precision + retriever_recall),
                3,
            )
        else:
            retriever_f1_score = 0.0

        retriever_jaccard_similarity = (
            round(sum(retriever_jaccard_scores) / len(retriever_jaccard_scores), 3)
            if retriever_jaccard_scores
            else 0.0
        )

        # Retriever exact match ratio
        total_retriever_gt_products = len(all_gt_products)
        retriever_exact_match_ratio = (
            round(retriever_exact_matches / total_retriever_gt_products, 3)
            if total_retriever_gt_products > 0
            else 0.0
        )

        # Store component-level metrics
        config.component_metrics = {
            "intent_classifier": {"accuracy": intent_classifier_accuracy},
            "ner": {"avg_entities_extracted": avg_entities_extracted},
            "retriever": {
                "avg_products_retrieved": avg_products_retrieved,
                "precision": retriever_precision,
                "recall": retriever_recall,
                "f1_score": retriever_f1_score,
                "exact_match_ratio": retriever_exact_match_ratio,
                "jaccard_similarity": retriever_jaccard_similarity,
            },
        }

        # Calculate workflow-level metrics (keep existing logic)
        config.intent_accuracy = (
            intent_classifier_accuracy  # Keep for backward compatibility
        )

        # Workflow product recommendation metrics (CUMULATIVE approach)
        if all_predicted_products and all_gt_products:
            # Convert to sets for proper IR evaluation (removes duplicates)
            all_predicted_set = set(all_predicted_products)
            all_gt_set = set(all_gt_products)

            # Calculate cumulative precision/recall
            true_positives = len(all_predicted_set & all_gt_set)
            config.precision = (
                round(true_positives / len(all_predicted_set), 3)
                if all_predicted_set
                else 0.0
            )
            config.recall = (
                round(true_positives / len(all_gt_set), 3) if all_gt_set else 0.0
            )

            # Log the cumulative calculation for transparency
            logger.info(f"   📊 CUMULATIVE CALCULATION:")
            logger.info(
                f"      All Retrieved Products: {len(all_predicted_products)} items → {len(all_predicted_set)} unique"
            )
            logger.info(
                f"      All Ground Truth Products: {len(all_gt_products)} items → {len(all_gt_set)} unique"
            )
            logger.info(
                f"      True Positives (intersection): {true_positives} products"
            )
            logger.info(
                f"      Precision = {true_positives}/{len(all_predicted_set)} = {config.precision:.3f}"
            )
            logger.info(
                f"      Recall = {true_positives}/{len(all_gt_set)} = {config.recall:.3f}"
            )
        else:
            config.precision = 0.0
            config.recall = 0.0
            logger.info(f"   📊 CUMULATIVE CALCULATION: No products to evaluate")

        # Workflow F1-score from cumulative precision/recall
        if config.precision + config.recall > 0:
            config.f1_score = round(
                2
                * (config.precision * config.recall)
                / (config.precision + config.recall),
                3,
            )
            logger.info(f"      F1-Score = 2*P*R/(P+R) = {config.f1_score:.3f}")
        else:
            config.f1_score = 0.0

        config.jaccard_similarity = (
            round(sum(jaccard_scores) / len(jaccard_scores), 3)
            if jaccard_scores
            else 0.0
        )

        # Workflow exact match ratio (cumulative across all products)
        total_gt_products = len(all_gt_products)
        config.exact_match_ratio = (
            round(exact_matches / total_gt_products, 3)
            if total_gt_products > 0
            else 0.0
        )
        logger.info(
            f"      Exact Match Ratio = {exact_matches}/{total_gt_products} = {config.exact_match_ratio:.3f}"
        )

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
