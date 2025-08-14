"""
AMosaic Core Configuration Evaluator

This module provides enhanced configuration evaluation functionality, consolidating
and improving the original evaluator.py with better modularity and error handling.

Key Improvements:
- Clean separation of concerns
- Enhanced error handling and recovery
- Better integration with core monitoring
- Configurable evaluation strategies
- Comprehensive metrics collection
"""

import time
import logging
from typing import List, Dict, Any, Optional, Union

# Import core interfaces
from .interfaces import AgentConfig, ComponentMapping
from ..monitoring import get_logger
from ..components import ComponentRegistry

# Import new pipeline system (clean architecture)
from ...pipelines.implementations import StaticPipeline, GreedyPipeline, RandomPipeline
from ...pipelines.configs import (
    StaticPipelineConfig,
    GreedyPipelineConfig,
    RandomPipelineConfig,
)
from ...pipelines.factory import create_pipeline_from_config

logger = get_logger(__name__)


class EvaluationConfig:
    """Configuration for the configuration evaluator"""

    def __init__(
        self,
        default_execution_mode: str = "static",
        enable_detailed_metrics: bool = True,
        enable_error_recovery: bool = True,
        timeout_seconds: Optional[int] = None,
        enable_caching: bool = True,
        parallel_evaluation: bool = False,
    ):
        self.default_execution_mode = default_execution_mode
        self.enable_detailed_metrics = enable_detailed_metrics
        self.enable_error_recovery = enable_error_recovery
        self.timeout_seconds = timeout_seconds
        self.enable_caching = enable_caching
        self.parallel_evaluation = parallel_evaluation


class ConfigurationEvaluator:
    """
    Enhanced configuration evaluator for agent search.

    This class provides comprehensive evaluation of agent configurations against
    test data, with improved error handling, monitoring, and extensibility.

    Key Features:
    - Multiple evaluation strategies
    - Comprehensive error handling and recovery
    - Detailed metrics collection
    - Configurable evaluation behavior
    - Integration with core monitoring system
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: Optional[EvaluationConfig] = None,
        intent_mapper=None,
        product_extractor=None,
        heuristic_rules: Optional[Dict[str, Any]] = None,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ):
        """
        Initialize the configuration evaluator.

        Args:
            registry: Component registry for accessing components
            component_mapping: Capability to role mapping configuration
            config: Evaluator configuration
            intent_mapper: Interface for mapping intent IDs to labels
            product_extractor: Interface for extracting product names
            heuristic_rules: Optional heuristic rules
            exclude_target_brand_components: Whether to exclude target brand components
            target_brand: Target brand for evaluation
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.config = config or EvaluationConfig()

        # Use-case specific interfaces
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.heuristic_rules = heuristic_rules or {}
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

        # Pipeline mapping (new architecture)
        self._pipeline_mapping = {
            "manual": self._get_static_pipeline,  # Manual -> Static (predefined components)
            "static": self._get_static_pipeline,
            "random": self._get_random_pipeline,
            "greedy": self._get_greedy_pipeline,
        }

        # Evaluation cache
        self._evaluation_cache = {} if self.config.enable_caching else None

    def _get_static_pipeline(self, component_config=None):
        """Get static pipeline instance (replaces manual pipeline)"""
        try:
            # Convert component config to component plan
            component_plan = []
            if component_config and isinstance(component_config, dict):
                # Extract component IDs from the configuration
                # The order should match the capability flow: intent -> NER -> retrieval
                capability_order = ["intent_classifier", "ner", "retriever"]
                for capability in capability_order:
                    if capability in component_config:
                        component_plan.append(component_config[capability])
                    elif (
                        capability == "ner"
                        and "named_entity_recognition" in component_config
                    ):
                        # Handle capability name variations
                        component_plan.append(
                            component_config["named_entity_recognition"]
                        )
                    elif capability == "retriever" and "retrieval" in component_config:
                        # Handle capability name variations
                        component_plan.append(component_config["retrieval"])

            config = StaticPipelineConfig(
                name="static_evaluation_pipeline",
                required_capabilities=self.component_mapping.required_capabilities,
                component_plan=component_plan,
            )
            return StaticPipeline(config, self.registry)
        except Exception as e:
            logger.warning(f"Failed to create StaticPipeline: {e}")
            return None

    def _get_random_pipeline(self):
        """Get random pipeline instance"""
        try:
            config = RandomPipelineConfig(
                name="random_evaluation_pipeline",
                required_capabilities=self.component_mapping.required_capabilities,
                components_per_capability=1,  # Select one component per capability
            )
            return RandomPipeline(config, self.registry)
        except Exception as e:
            logger.warning(f"Failed to create RandomPipeline: {e}")
            return None

    def _get_greedy_pipeline(self):
        """Get greedy pipeline instance"""
        try:
            config = GreedyPipelineConfig(
                name="greedy_evaluation_pipeline",
                required_capabilities=self.component_mapping.required_capabilities,
                search_query="Brand assistant evaluation",
            )
            return GreedyPipeline(config, self.registry)
        except Exception as e:
            logger.warning(f"Failed to create GreedyPipeline: {e}")
            return None

    def evaluate_configuration(
        self,
        config: AgentConfig,
        test_set: List[str],
        ground_truth_data: Optional[List[Dict]] = None,
        task_prompt: str = "",
        execution_mode: Optional[str] = None,
    ) -> AgentConfig:
        """
        Evaluate a single configuration against test data.

        Args:
            config: Configuration to evaluate
            test_set: List of test cases
            ground_truth_data: Optional ground truth data for evaluation
            task_prompt: Task description
            execution_mode: Execution mode (defaults to config default)

        Returns:
            Configuration with evaluation results populated
        """
        if execution_mode is None:
            execution_mode = self.config.default_execution_mode

        # Check cache if enabled
        cache_key = None
        if self._evaluation_cache is not None:
            cache_key = self._create_cache_key(config, test_set, execution_mode)
            if cache_key in self._evaluation_cache:
                logger.debug(f"Using cached evaluation for config: {config.id}")
                return self._evaluation_cache[cache_key]

        start_time = time.time()
        logger.debug(f"Evaluating configuration: {config.id}")

        try:
            # Create pipeline instance with component configuration
            pipeline_getter = self._pipeline_mapping.get(config.pipeline_type)
            if pipeline_getter is None:
                raise ValueError(f"Unknown pipeline type: {config.pipeline_type}")

            # For static/manual pipelines, pass the component configuration
            if config.pipeline_type in ["manual", "static"]:
                pipeline = pipeline_getter(component_config=config.components)
            else:
                pipeline = pipeline_getter()

            if pipeline is None:
                raise ValueError(f"Could not create pipeline: {config.pipeline_type}")

            # Execute evaluation
            evaluated_config = self._execute_evaluation(
                config,
                pipeline,
                test_set,
                ground_truth_data,
                task_prompt,
                execution_mode,
            )

            # Update timing information
            evaluation_time = time.time() - start_time
            if hasattr(evaluated_config, "evaluation_time"):
                evaluated_config.evaluation_time = evaluation_time

            # Cache result if enabled
            if self._evaluation_cache is not None and cache_key is not None:
                self._evaluation_cache[cache_key] = evaluated_config

            logger.debug(
                f"Configuration evaluation completed in {evaluation_time:.2f}s"
            )
            return evaluated_config

        except Exception as e:
            evaluation_time = time.time() - start_time
            logger.error(
                f"Configuration evaluation failed after {evaluation_time:.2f}s: {str(e)}"
            )

            if self.config.enable_error_recovery:
                return self._handle_evaluation_error(config, e)
            else:
                raise

    def _execute_evaluation(
        self,
        config: AgentConfig,
        pipeline,
        test_set: List[str],
        ground_truth_data: Optional[List[Dict]],
        task_prompt: str,
        execution_mode: str,
    ) -> AgentConfig:
        """Execute the actual evaluation logic"""

        # This is where we'd implement the core evaluation logic
        # For now, we'll maintain compatibility with the original implementation

        # Set up the configuration for the pipeline
        pipeline_config = {
            "components": config.components,
            "brand": config.brand,
            "search_strategy": config.search_strategy,
        }

        # Apply heuristic rules if available
        if config.pipeline_type in self.heuristic_rules:
            pipeline_config.update(self.heuristic_rules[config.pipeline_type])

        # Execute pipeline (new interface uses 'run' instead of 'execute')
        results = []
        for test_case in test_set:
            try:
                result = pipeline.run(
                    user_input=test_case,
                    config=pipeline_config,
                    task_prompt=task_prompt,
                )
                results.append(result)
            except Exception as e:
                logger.warning(f"Test case execution failed: {str(e)}")
                results.append({"error": str(e)})

        # Calculate metrics
        metrics = self._calculate_metrics(results, ground_truth_data)

        # Update configuration with results
        evaluated_config = config  # Create a copy in real implementation
        evaluated_config.metrics = metrics
        evaluated_config.results = results

        # Update individual metric attributes if available
        if "precision" in metrics:
            evaluated_config.precision = metrics["precision"]
        if "recall" in metrics:
            evaluated_config.recall = metrics["recall"]
        if "f1_score" in metrics:
            evaluated_config.f1_score = metrics["f1_score"]
            logger.info(f"Set AgentConfig.f1_score = {metrics['f1_score']:.3f}")

        return evaluated_config

    def _calculate_metrics(
        self,
        results: List[Dict],
        ground_truth_data: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        """Calculate evaluation metrics"""
        logger.info(
            f"_calculate_metrics called with {len(results)} results, ground_truth: {ground_truth_data is not None}"
        )

        metrics = {
            "total_tests": len(results),
            "successful_tests": sum(1 for r in results if "error" not in r),
            "error_rate": (
                sum(1 for r in results if "error" in r) / len(results) if results else 0
            ),
        }

        # Add detailed metrics if enabled
        if self.config.enable_detailed_metrics:
            metrics.update(
                {
                    "execution_times": [r.get("execution_time", 0) for r in results],
                    "memory_usage": [r.get("memory_usage", 0) for r in results],
                    "component_usage": self._analyze_component_usage(results),
                }
            )

        # Calculate domain-specific metrics if ground truth is available
        logger.info(
            f"Checking domain metrics: ground_truth_data={bool(ground_truth_data)}, product_extractor={self.product_extractor is not None}"
        )
        if ground_truth_data and self.product_extractor:
            logger.info("Calling _calculate_domain_metrics")
            domain_metrics = self._calculate_domain_metrics(results, ground_truth_data)
            metrics.update(domain_metrics)
        else:
            logger.info("Skipping domain metrics calculation")

        return metrics

    def _calculate_domain_metrics(
        self,
        results: List[Dict],
        ground_truth_data: List[Dict],
    ) -> Dict[str, Any]:
        """Calculate domain-specific metrics using the product extractor"""

        if not self.product_extractor:
            logger.info("Product extractor is None - returning empty metrics")
            return {}

        # Extract products from results and ground truth
        extracted_products = []
        for i, result in enumerate(results):
            if "error" not in result:
                products = self.product_extractor.extract_products(result)
                logger.info(
                    f"Test case {i+1}: Extracted {len(products)} products from result"
                )
                logger.info(
                    f"  Result keys: {list(result.keys()) if isinstance(result, dict) else type(result)}"
                )
                if isinstance(result, dict) and len(result) > 0:
                    # Show a sample of the result content to understand the structure
                    for key, value in list(result.items())[:3]:
                        logger.info(
                            f"    {key}: {str(value)[:200]}..."
                        )  # First 200 chars
                logger.info(
                    f"  Products: {products[:3] if len(products) > 3 else products}"
                )  # Show first 3
                extracted_products.append(products)
            else:
                logger.info(
                    f"Test case {i+1}: Error in result - {result.get('error', 'Unknown error')}"
                )
                extracted_products.append([])

        ground_truth_products = []
        for i, gt in enumerate(ground_truth_data):
            products = self.product_extractor.extract_products(gt)
            logger.info(f"Ground truth {i+1}: Extracted {len(products)} products")
            logger.info(
                f"  GT keys: {list(gt.keys()) if isinstance(gt, dict) else type(gt)}"
            )
            logger.info(
                f"  GT Products: {products[:3] if len(products) > 3 else products}"
            )  # Show first 3
            ground_truth_products.append(products)

        # Calculate precision, recall, F1
        total_precision = 0
        total_recall = 0
        total_f1 = 0
        valid_cases = 0

        for pred, truth in zip(extracted_products, ground_truth_products):
            if pred or truth:  # Only count cases with predictions or ground truth
                precision, recall, f1 = self._calculate_prf1(pred, truth)
                total_precision += precision
                total_recall += recall
                total_f1 += f1
                valid_cases += 1

        if valid_cases > 0:
            avg_precision = total_precision / valid_cases
            avg_recall = total_recall / valid_cases
            avg_f1 = total_f1 / valid_cases

            logger.info(f"Final aggregation: {valid_cases} valid cases")
            logger.info(
                f"  Total P/R/F1: {total_precision:.3f}/{total_recall:.3f}/{total_f1:.3f}"
            )
            logger.info(
                f"  Average P/R/F1: {avg_precision:.3f}/{avg_recall:.3f}/{avg_f1:.3f}"
            )

            return {
                "precision": avg_precision,
                "recall": avg_recall,
                "f1_score": avg_f1,
                "valid_cases": valid_cases,
            }

        return {"precision": 0, "recall": 0, "f1_score": 0, "valid_cases": 0}

    def _calculate_prf1(self, predicted: List, ground_truth: List) -> tuple:
        """Calculate precision, recall, and F1 score"""
        if not predicted and not ground_truth:
            return 1.0, 1.0, 1.0

        if not predicted:
            logger.info(f"F1 calc: No predictions, returning 0.0, 0.0, 0.0")
            return 0.0, 0.0, 0.0

        if not ground_truth:
            logger.info(f"F1 calc: No ground truth, returning 0.0, 0.0, 0.0")
            return 0.0, 0.0, 0.0

        predicted_set = set(predicted)
        ground_truth_set = set(ground_truth)

        intersection = predicted_set.intersection(ground_truth_set)

        # Debug logging
        logger.info(
            f"F1 calc: Predicted ({len(predicted_set)}): {list(predicted_set)[:3]}..."
        )
        logger.info(
            f"F1 calc: Ground truth ({len(ground_truth_set)}): {list(ground_truth_set)[:3]}..."
        )
        logger.info(
            f"F1 calc: Intersection ({len(intersection)}): {list(intersection)}"
        )

        precision = len(intersection) / len(predicted_set) if predicted_set else 0
        recall = len(intersection) / len(ground_truth_set) if ground_truth_set else 0

        if precision + recall == 0:
            f1 = 0
        else:
            f1 = 2 * (precision * recall) / (precision + recall)

        logger.info(
            f"F1 calc: Precision: {precision:.3f}, Recall: {recall:.3f}, F1: {f1:.3f}"
        )

        return precision, recall, f1

    def _analyze_component_usage(self, results: List[Dict]) -> Dict[str, Any]:
        """Analyze component usage patterns in results"""
        # TODO: Implement component usage analysis
        return {"analysis_pending": True}

    def _handle_evaluation_error(
        self, config: AgentConfig, error: Exception
    ) -> AgentConfig:
        """Handle evaluation errors with recovery strategies"""
        logger.warning(
            f"Handling evaluation error for config {config.id}: {str(error)}"
        )

        # Create a failed configuration with error information
        failed_config = config  # Create a copy in real implementation
        failed_config.metrics = {
            "error": str(error),
            "evaluation_failed": True,
            "total_tests": 0,
            "successful_tests": 0,
            "error_rate": 1.0,
        }
        failed_config.results = []

        return failed_config

    def _create_cache_key(
        self,
        config: AgentConfig,
        test_set: List[str],
        execution_mode: str,
    ) -> str:
        """Create a cache key for evaluation results"""
        import hashlib

        # Create a deterministic hash based on config and test set
        key_data = f"{config.id}_{len(test_set)}_{execution_mode}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def evaluate_configurations(
        self,
        configs: List[AgentConfig],
        test_set: List[str],
        ground_truth_data: Optional[List[Dict]] = None,
        task_prompt: str = "",
        execution_mode: Optional[str] = None,
    ) -> List[AgentConfig]:
        """
        Evaluate multiple configurations.

        Args:
            configs: List of configurations to evaluate
            test_set: List of test cases
            ground_truth_data: Optional ground truth data
            task_prompt: Task description
            execution_mode: Execution mode

        Returns:
            List of evaluated configurations
        """
        logger.info(f"Evaluating {len(configs)} configurations")

        evaluated_configs = []
        for i, config in enumerate(configs):
            logger.debug(f"Evaluating configuration {i+1}/{len(configs)}: {config.id}")

            evaluated_config = self.evaluate_configuration(
                config=config,
                test_set=test_set,
                ground_truth_data=ground_truth_data,
                task_prompt=task_prompt,
                execution_mode=execution_mode,
            )
            evaluated_configs.append(evaluated_config)

        logger.info(f"Completed evaluation of {len(configs)} configurations")
        return evaluated_configs

    def get_evaluation_statistics(self) -> Dict[str, Any]:
        """Get evaluator statistics"""
        cache_size = len(self._evaluation_cache) if self._evaluation_cache else 0

        return {
            "cache_enabled": self.config.enable_caching,
            "cache_size": cache_size,
            "error_recovery_enabled": self.config.enable_error_recovery,
            "detailed_metrics_enabled": self.config.enable_detailed_metrics,
            "supported_pipeline_types": list(self._pipeline_mapping.keys()),
        }
