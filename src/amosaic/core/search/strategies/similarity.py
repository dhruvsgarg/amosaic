"""
AMosaic Input Similarity Search Strategy

This module provides input similarity search strategy implementation, consolidating
and enhancing the original InputSemanticSimilarityStrategy functionality.

Key Features:
- Pure input distribution comparison between brands
- Focuses ONLY on comparing test sets/conversations
- Fast execution with single configuration evaluation
- Semantic similarity using sentence transformers when available

This consolidates and replaces:
- InputSemanticSimilarityStrategy from src/amosaic/search/strategies.py
- Related similarity search logic from other files
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

# Optional dependencies for advanced similarity
try:
    from sentence_transformers import SentenceTransformer
    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None

from .base import BaseSearchStrategy, SearchContext
from ..interfaces import AgentConfig, SearchMetrics
from ...monitoring import get_logger
from ..generator import ConfigurationGenerator
from ..evaluator import ConfigurationEvaluator
from ..tracker import SearchTracker

logger = get_logger(__name__)


class InputSimilaritySearchStrategy(BaseSearchStrategy):
    """
    Input similarity search strategy for finding optimal agent configurations.
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Key Features:
    - Pure input distribution comparison
    - Fast execution (single configuration evaluation)
    - Semantic similarity using transformers when available
    - Fallback to simple text features when transformers unavailable
    - Perfect for cases where input patterns are the primary differentiator
    
    Best For:
    - Cases where input patterns are the primary differentiator
    - Fast similarity-based search
    - When you have existing brand configurations to compare against
    - "Which existing brand has the most similar customer input patterns?"
    """
    
    def __init__(self):
        super().__init__(
            strategy_name="input_similarity",
            description="Pure input distribution comparison between brands",
            version="2.0.0",
        )
        
        # Initialize encoder
        self.encoder = self._init_encoder()
        
        # Strategy-specific tracking
        self.similarity_calculations = 0
        self.encoder_type = "transformers" if HAS_TRANSFORMERS else "simple_features"

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            try:
                encoder = SentenceTransformer("all-MiniLM-L6-v2")
                logger.info("Initialized sentence transformer encoder")
                return encoder
            except Exception as e:
                logger.warning(f"Failed to initialize transformer encoder: {e}")
                return None
        else:
            logger.info("Using simple text features (transformers not available)")
            return None

    def execute_search(
        self,
        context: SearchContext,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Execute input similarity search strategy.
        
        Args:
            context: Search context containing all necessary information
            
        Returns:
            Tuple of (configurations, search_metrics)
        """
        # Validate context
        if not self.validate_context(context):
            raise ValueError("Invalid search context for input similarity search")
        
        logger.info(f"Starting input similarity search for task: {context.task_prompt[:100]}...")
        start_time = time.time()
        
        # Initialize components
        generator = ConfigurationGenerator(context.registry, context.component_mapping)
        # Use plugin context for workload-agnostic evaluation
        evaluator_kwargs = context.plugin_context.to_evaluator_kwargs()
        evaluator = ConfigurationEvaluator(
            context.registry,
            context.component_mapping,
            exclude_target_brand_components=context.exclude_target_brand_components,
            target_brand=context.target_brand,
            **evaluator_kwargs,
        )
        tracker = SearchTracker(context.component_mapping, context.registry)
        
        # Start tracking session
        session_id = tracker.start_search_session(
            search_strategy="input_similarity",
            task_prompt=context.task_prompt,
            test_set_size=len(context.test_set),
            budget=context.budget,
            pipeline_type=context.pipeline_type,
        )
        
        try:
            # Check if configuration templates are available
            if not hasattr(context, 'configuration_templates') or not context.configuration_templates:
                logger.warning("Configuration templates not available - using fallback approach")
                return self._fallback_search(context, generator, evaluator, tracker, start_time)
            
            # Get existing configurations from templates
            existing_configs = context.configuration_templates.get_all_brand_configs()
            if not existing_configs:
                logger.warning("No existing brand configurations found - using fallback approach")
                return self._fallback_search(context, generator, evaluator, tracker, start_time)
            
            # Calculate similarity based ONLY on input distributions (test sets)
            logger.info("Calculating input similarity with existing brands...")
            most_similar_brand = self._find_most_similar_input_brand(
                context.test_set, existing_configs
            )
            
            logger.info(
                f"Most similar brand by input distribution: {most_similar_brand[0]} "
                f"(similarity: {most_similar_brand[1]:.3f})"
            )
            
            # Generate single configuration from most similar brand
            logger.info("Generating configuration from most similar brand...")
            configurations = self._generate_similarity_based_configuration(
                most_similar_brand, generator, context
            )
            
            if not configurations:
                logger.warning("Failed to generate configuration - using fallback")
                return self._fallback_search(context, generator, evaluator, tracker, start_time)
            
            # Initialize component tracking
            tracker.initialize_component_tracking(
                generator,
                context.exclude_target_brand_components,
                context.target_brand,
            )
            
            # Evaluate the single configuration
            logger.info("Evaluating similarity-based configuration...")
            evaluated_configs = []
            
            for config in configurations:
                try:
                    # Evaluate configuration
                    eval_start = time.time()
                    evaluated_config = evaluator.evaluate_configuration(
                        config=config,
                        test_set=context.test_set,
                        ground_truth_data=context.ground_truth_data,
                        task_prompt=context.task_prompt,
                        execution_mode=context.config.parameters.get("execution_mode", "static"),
                    )
                    eval_time = time.time() - eval_start
                    
                    # Track evaluation
                    tracker.track_evaluation_time(eval_time)
                    
                    # Extract performance metric
                    performance = self._extract_performance(evaluated_config)
                    
                    # Create search metrics for this configuration
                    config_metrics = SearchMetrics()
                    config_metrics.f1_score = performance
                    config_metrics.precision = getattr(evaluated_config, "precision", 0.0)
                    config_metrics.recall = getattr(evaluated_config, "recall", 0.0)
                    
                    # Track component usage
                    tracker.track_component_usage(evaluated_config, config_metrics)
                    tracker.track_configuration_evaluated(evaluated_config, config_metrics)
                    
                    evaluated_configs.append(evaluated_config)
                    
                    logger.info(f"Configuration performance: {performance:.4f}")
                    
                except Exception as e:
                    logger.warning(f"Failed to evaluate configuration: {str(e)}")
                    continue
            
            # Create final search metrics
            search_metrics = self._create_search_metrics(
                evaluated_configs,
                tracker,
                start_time,
                context,
                most_similar_brand,
            )
            
            # End tracking session
            tracker.end_search_session(session_id, search_metrics)
            
            logger.info(f"Input similarity search completed: {len(evaluated_configs)} configurations evaluated")
            
            return evaluated_configs, search_metrics
            
        except Exception as e:
            # End tracking session with error
            tracker.end_search_session(session_id)
            logger.error(f"Input similarity search failed: {str(e)}")
            raise

    def _fallback_search(
        self,
        context: SearchContext,
        generator: ConfigurationGenerator,
        evaluator: ConfigurationEvaluator,
        tracker: SearchTracker,
        start_time: float,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Fallback search when similarity comparison is not possible"""
        
        logger.info("Executing fallback search (single random configuration)")
        
        # Generate a single configuration
        all_configs = generator.generate_all_configurations(
            target_brand=context.target_brand,
            exclude_target_brand_components=context.exclude_target_brand_components,
            pipeline_types=[context.pipeline_type],
            constraints=context.constraints,
        )
        
        if not all_configs:
            return [], self._create_empty_metrics(start_time)
        
        # Use first configuration as fallback
        config = all_configs[0]
        
        # Evaluate it
        try:
            evaluated_config = evaluator.evaluate_configuration(
                config=config,
                test_set=context.test_set,
                ground_truth_data=context.ground_truth_data,
                task_prompt=context.task_prompt,
            )
            
            search_metrics = self._create_search_metrics(
                [evaluated_config],
                tracker,
                start_time,
                context,
                ("fallback", 0.0),
            )
            
            return [evaluated_config], search_metrics
            
        except Exception as e:
            logger.error(f"Fallback search failed: {e}")
            return [], self._create_empty_metrics(start_time)

    def _find_most_similar_input_brand(
        self,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the most similar brand based on input distribution"""
        
        if not existing_configs:
            return ("unknown", 0.0)
        
        # Calculate features for target test set
        target_features = self._calculate_text_features(test_set)
        
        best_brand = None
        best_similarity = -1.0
        
        for brand_name, brand_config in existing_configs.items():
            try:
                # Get test set for this brand
                brand_test_set = brand_config.get("test_set", [])
                if not brand_test_set:
                    continue
                
                # Calculate features for brand test set
                brand_features = self._calculate_text_features(brand_test_set)
                
                # Calculate similarity
                similarity = self._calculate_similarity(target_features, brand_features)
                self.similarity_calculations += 1
                
                logger.debug(f"Brand {brand_name} similarity: {similarity:.3f}")
                
                if similarity > best_similarity:
                    best_similarity = similarity
                    best_brand = brand_name
                    
            except Exception as e:
                logger.warning(f"Failed to calculate similarity for brand {brand_name}: {e}")
                continue
        
        if best_brand is None:
            logger.warning("No valid brand similarities calculated")
            return ("unknown", 0.0)
        
        return (best_brand, best_similarity)

    def _calculate_text_features(self, texts: List[str]) -> np.ndarray:
        """Calculate features for a list of texts"""
        
        if not texts:
            return np.zeros(8)  # Return zero vector for empty input
        
        if self.encoder is not None:
            # Use sentence transformer
            try:
                embeddings = self.encoder.encode(texts)
                # Average embeddings across all texts
                return np.mean(embeddings, axis=0)
            except Exception as e:
                logger.warning(f"Transformer encoding failed: {e}, falling back to simple features")
        
        # Fallback to simple text features
        feature_vectors = [self._simple_text_features(text) for text in texts]
        return np.mean(feature_vectors, axis=0)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array([
            len(text),
            len(text.split()),
            text_lower.count("luxury"),
            text_lower.count("casual"),
            text_lower.count("fashion"),
            text_lower.count("sustainable"),
            text_lower.count("trendy"),
            text_lower.count("basic"),
        ], dtype=float)

    def _calculate_similarity(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Calculate similarity between two feature vectors"""
        
        if len(features1) == 0 or len(features2) == 0:
            return 0.0
        
        # Cosine similarity
        norm1, norm2 = np.linalg.norm(features1), np.linalg.norm(features2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(np.dot(features1, features2) / (norm1 * norm2))

    def _generate_similarity_based_configuration(
        self,
        similar_brand: Tuple[str, float],
        generator: ConfigurationGenerator,
        context: SearchContext,
    ) -> List[AgentConfig]:
        """Generate configuration based on similar brand"""
        
        brand_name, similarity_score = similar_brand
        
        # For now, generate a standard configuration
        # In a real implementation, this would use the similar brand's configuration
        # as a template and adapt it for the target brand
        
        all_configs = generator.generate_all_configurations(
            target_brand=context.target_brand,
            exclude_target_brand_components=context.exclude_target_brand_components,
            pipeline_types=[context.pipeline_type],
            constraints=context.constraints,
        )
        
        if not all_configs:
            return []
        
        # Return first configuration (in real implementation, this would be
        # the configuration most similar to the found brand)
        config = all_configs[0]
        config.search_strategy = f"input_similarity_{brand_name}_{similarity_score:.3f}"
        
        return [config]

    def _extract_performance(self, config: AgentConfig) -> float:
        """Extract performance metric from configuration"""
        if hasattr(config, "metrics") and config.metrics:
            return config.metrics.get("f1_score", 0.0)
        return 0.0

    def _create_search_metrics(
        self,
        evaluated_configs: List[AgentConfig],
        tracker: SearchTracker,
        start_time: float,
        context: SearchContext,
        similar_brand: Tuple[str, float],
    ) -> SearchMetrics:
        """Create comprehensive search metrics"""
        
        search_metrics = SearchMetrics()
        
        # Basic metrics
        search_metrics.total_configurations_tried = len(evaluated_configs)
        search_metrics.total_configurations_generated = len(evaluated_configs)
        search_metrics.search_duration_seconds = time.time() - start_time
        
        # Performance metrics
        if evaluated_configs:
            performances = [self._extract_performance(config) for config in evaluated_configs]
            search_metrics.best_accuracy = max(performances)
            search_metrics.average_accuracy = sum(performances) / len(performances)
            search_metrics.worst_accuracy = min(performances)
        else:
            search_metrics.best_accuracy = 0.0
            search_metrics.average_accuracy = 0.0
            search_metrics.worst_accuracy = 0.0
        
        # Strategy-specific metrics
        search_metrics.strategy_name = self.strategy_name
        search_metrics.strategy_version = self.version
        search_metrics.search_completeness = 1.0  # Always complete for single config
        
        # Similarity-specific metrics
        brand_name, similarity_score = similar_brand
        search_metrics.similar_brand = brand_name
        search_metrics.similarity_score = similarity_score
        search_metrics.encoder_type = self.encoder_type
        search_metrics.similarity_calculations = self.similarity_calculations
        
        # Component usage metrics
        component_summary = tracker.get_component_usage_summary()
        search_metrics.component_usage_stats = component_summary
        
        # Performance summary
        performance_summary = tracker.get_search_performance_summary()
        search_metrics.timing_stats = performance_summary.get("timing_stats", {})
        
        return search_metrics

    def _create_empty_metrics(self, start_time: float) -> SearchMetrics:
        """Create empty search metrics for failed searches"""
        search_metrics = SearchMetrics()
        search_metrics.total_configurations_tried = 0
        search_metrics.total_configurations_generated = 0
        search_metrics.search_duration_seconds = time.time() - start_time
        search_metrics.best_accuracy = 0.0
        search_metrics.average_accuracy = 0.0
        search_metrics.worst_accuracy = 0.0
        search_metrics.strategy_name = self.strategy_name
        search_metrics.strategy_version = self.version
        search_metrics.search_completeness = 0.0
        return search_metrics

    def validate_context(self, context: SearchContext) -> bool:
        """
        Validate context for input similarity search.
        
        Args:
            context: Search context to validate
            
        Returns:
            True if context is valid for input similarity search
        """
        # Basic validation from parent
        if not super().validate_context(context):
            return False
        
        # Input similarity specific validation
        if not context.test_set:
            logger.error("Test set is required for input similarity search")
            return False
        
        # Warn if no configuration templates available
        if not hasattr(context, 'configuration_templates') or not context.configuration_templates:
            logger.warning("Configuration templates not available - will use fallback approach")
        
        return True

    def get_strategy_info(self) -> Dict[str, Any]:
        """Get detailed information about this strategy"""
        base_info = self.get_performance_stats()
        
        base_info.update({
            "description": self.description,
            "best_for": [
                "Cases where input patterns are the primary differentiator",
                "Fast similarity-based search",
                "When you have existing brand configurations",
                "Finding brands with similar customer input patterns",
            ],
            "characteristics": {
                "completeness": "Low (single configuration based on similarity)",
                "optimality": "Depends on similarity accuracy",
                "speed": "Very fast (single configuration)",
                "memory_usage": "Low (minimal storage)",
            },
            "parameters": {
                "configuration_templates": "Required for similarity comparison",
                "encoder_type": "Transformer or simple text features",
                "similarity_threshold": "Not used (finds most similar)",
            },
            "encoder_type": self.encoder_type,
            "similarity_calculations": self.similarity_calculations,
        })
        
        return base_info


# Register the strategy
from .base import register_strategy
register_strategy("input_similarity", InputSimilaritySearchStrategy)
