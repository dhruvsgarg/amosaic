"""
Brand Concierge specific utilities for agent configuration search.
This module contains all brand-specific logic that was previously embedded in the generic search.py.
"""

import json
import logging
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class BrandConciergeMappings:
    """Brand-specific mappings and configurations for the brand concierge use case

    Implements ConfigurationTemplates interface for providing brand configuration templates.
    """

    # Brand-specific heuristic rules
    HEURISTIC_RULES = {
        "patagonia": [
            "eco",
            "sustainable",
            "environment",
            "green",
            "organic",
            "recycled",
        ],
        "gucci": ["luxury", "expensive", "premium", "exclusive", "designer", "fashion"],
        "gap": ["casual", "basic", "everyday", "simple", "affordable", "classic"],
        "zara": ["trendy", "fashion", "style", "modern", "chic", "contemporary"],
    }

    # NER variant selection mapping for 4-bucket system
    NER_VARIANT_MAPPING = {
        "gucci": "gucci",
        "zara": "zara",
        "patagonia": "patagonia",
        "gap": "zara",  # Gap uses zara variant based on notebook findings
    }

    # Brand configuration templates for similarity-based search
    BRAND_CONFIGURATIONS = {
        "gucci": {
            "task_prompt": "Luxury fashion assistant for high-end designer goods",
            "test_set": ["luxury handbag", "designer collection", "VIP shopping"],
            "brand": "gucci",
        },
        "patagonia": {
            "task_prompt": "Sustainable outdoor gear and environmental fashion assistant",
            "test_set": [
                "eco-friendly gear",
                "sustainable clothing",
                "recycled materials",
            ],
            "brand": "patagonia",
        },
        "gap": {
            "task_prompt": "Casual everyday clothing and basics assistant",
            "test_set": [
                "basic wardrobe",
                "casual clothes",
                "affordable family clothing",
            ],
            "brand": "gap",
        },
        "zara": {
            "task_prompt": "Trendy fast fashion and contemporary style assistant",
            "test_set": ["fashion trends", "stylish contemporary", "latest trends"],
            "brand": "zara",
        },
    }

    @classmethod
    def get_heuristic_rules(cls, brand: str) -> List[str]:
        """Get heuristic rules for a specific brand"""
        return cls.HEURISTIC_RULES.get(brand.lower(), [])

    @classmethod
    def get_ner_variant(cls, brand: str) -> str:
        """Get optimal NER variant for brand"""
        return cls.NER_VARIANT_MAPPING.get(brand.lower(), "generic")

    def get_brand_config(self, brand: str) -> Optional[Dict[str, Any]]:
        """Get brand configuration template - implements ConfigurationTemplates interface"""
        return self.BRAND_CONFIGURATIONS.get(brand.lower())

    def get_all_brand_configs(self) -> Dict[str, Dict[str, Any]]:
        """Get all brand configuration templates - implements ConfigurationTemplates interface"""
        return self.BRAND_CONFIGURATIONS.copy()


class BrandConciergeIntentMapper:
    """Intent mapper specific to brand concierge workload with brand-specific model paths

    Implements IntentMapper interface for mapping intent IDs to labels.
    """

    def __init__(self):
        self._component_mappings = {}  # Cache for loaded mappings

    def get_intent_label(self, component_id: str, intent_id: Any) -> str:
        """Get intent label for a given component and intent ID - implements IntentMapper interface"""
        if isinstance(intent_id, str):
            return intent_id

        if intent_id is None:
            return "default"

        # Load mapping for this component if not cached
        if component_id not in self._component_mappings:
            self._load_component_mapping(component_id)

        mapping = self._component_mappings.get(component_id, {})
        return mapping.get(str(int(intent_id)), "unknown")

    def _load_component_mapping(self, component_id: str) -> None:
        """Load intent mapping for a specific component from brand concierge model paths"""
        try:
            # Extract brand from component_id (e.g., "gap_intent_classifier" -> "gap")
            brand = component_id.replace("_intent_classifier", "")

            # Look for brand-specific model mappings, fallback to common
            possible_paths = [
                f"workload/brand_concierge/models/roberta_intent_{brand}/best_model/label_mappings.json",
                "workload/brand_concierge/models/roberta_intent_common/best_model/label_mappings.json",
            ]

            mapping = {}
            for path in possible_paths:
                try:
                    with open(path, "r") as f:
                        data = json.load(f)
                        mapping = data.get("id2label", {})
                        logger.info(
                            f"Loaded intent mapping for {component_id} from {path}"
                        )
                        break
                except (FileNotFoundError, json.JSONDecodeError) as e:
                    logger.debug(f"Could not load mapping from {path}: {e}")
                    continue

            if not mapping:
                logger.warning(
                    f"No intent mapping found for {component_id}, using empty mapping"
                )

            self._component_mappings[component_id] = mapping

        except Exception as e:
            logger.error(f"Error loading intent mapping for {component_id}: {e}")
            # Fallback to empty mapping
            self._component_mappings[component_id] = {}


class BrandConciergeProductExtractor:
    """Product name extraction logic specific to brand concierge ProductRetriever output

    Implements ProductExtractor interface for extracting product names.
    """

    def extract_product_name(self, product) -> str:
        """Extract product name from various formats (compatible with notebook ProductRetriever output)

        Implements ProductExtractor interface.
        """
        if isinstance(product, tuple) and len(product) >= 2:
            # ProductRetriever returns List[Tuple[Product, float]] format
            product_dict = product[0]
            if isinstance(product_dict, dict):
                return product_dict.get(
                    "Name", product_dict.get("name", str(product_dict))
                )
        elif isinstance(product, dict):
            return product.get("Name", product.get("name", str(product)))
        return str(product).strip()

    def extract_products(self, result) -> List[str]:
        """Extract list of product names from pipeline execution result

        Implements ProductExtractor interface for metrics calculation.
        Uses standardized data extraction utilities for consistency.

        Args:
            result: Pipeline execution result containing retrieved products

        Returns:
            List of product names extracted from the result
        """
        # Import workload-specific utilities
        try:
            from .data_utils import BrandConciergePipelineDataExtractor
        except ImportError:
            # Fallback to legacy extraction if utils not available
            return self._legacy_extract_products(result)

        # Determine if this is ground truth data using workload-specific logic
        is_ground_truth = BrandConciergePipelineDataExtractor.is_ground_truth_data(
            result
        )

        # Use workload-specific extraction
        raw_products = BrandConciergePipelineDataExtractor.extract_products(
            result, is_ground_truth=is_ground_truth
        )

        # Extract product names using existing logic
        products = []
        for product in raw_products:
            name = self.extract_product_name(product)
            if name and name.strip():
                products.append(name.strip())

        return products

    def _legacy_extract_products(self, result) -> List[str]:
        """Legacy product extraction method - kept for backward compatibility"""
        products = []

        # Handle different result formats
        if isinstance(result, dict):
            # First, try to navigate to the actual pipeline state
            # New pipeline format: result['final_state']['final_state']['products']
            inner_state = result

            # Navigate through nested final_state structures
            if "final_state" in result:
                final_state = result["final_state"]

                # Handle PipelineResult object or dict
                if hasattr(final_state, "final_state"):
                    inner_state = final_state.final_state
                elif isinstance(final_state, dict) and "final_state" in final_state:
                    inner_state = final_state["final_state"]
                else:
                    inner_state = final_state

            # Now look for products in the inner state
            product_list = None
            if isinstance(inner_state, dict):
                # Look for products in common keys
                if "products" in inner_state:
                    product_list = inner_state["products"]
                elif "retrieved_products" in inner_state:
                    product_list = inner_state["retrieved_products"]
                elif "recommendations" in inner_state:
                    product_list = inner_state["recommendations"]
                elif "product_results" in inner_state:
                    product_list = inner_state["product_results"]
                elif "items" in inner_state:  # Ground truth format
                    product_list = inner_state["items"]

            # Fallback to top-level keys if nothing found in nested state
            if product_list is None:
                if "products" in result:
                    product_list = result["products"]
                elif "retrieved_products" in result:
                    product_list = result["retrieved_products"]
                elif "recommendations" in result:
                    product_list = result["recommendations"]
                elif "items" in result:  # Ground truth format
                    product_list = result["items"]
                else:
                    # If no clear product list, return empty
                    return []

            # Extract names from each product
            if isinstance(product_list, list):
                for product in product_list:
                    name = self.extract_product_name(product)
                    if name and name.strip():
                        products.append(name.strip())

        return products


class BrandConciergeComponentSelector:
    """Component selection logic specific to brand concierge use case

    Implements ComponentSelector interface for selecting optimal components.
    """

    @staticmethod
    def get_optimal_retriever_strategy(brand: str) -> str:
        """Get default retriever strategy for brand based on notebook patterns"""
        # All brands default to S4 (hybrid) as it performed best in notebook tests
        return "s4"

    def select_components_for_brand(
        self, brand: str, registry, capabilities: List[str]
    ) -> Dict[str, str]:
        """Select optimal components for a brand using strategy cards and 4-bucket NER

        Implements ComponentSelector interface.
        """
        components_dict = {}

        for capability in capabilities:
            if capability == "retrieval":
                # Look for strategy-based retrievers (S1-S4) first
                strategy_components = [
                    c.id
                    for c in registry.components
                    if capability in c.capabilities
                    and c.id.startswith("s")
                    and "retriever" in c.id
                ]

                if strategy_components:
                    # Default to S4 (hybrid) as it performed best in notebook tests
                    preferred_strategy = "s4_retriever"
                    selected_component = next(
                        (
                            comp_id
                            for comp_id in strategy_components
                            if comp_id == preferred_strategy
                        ),
                        strategy_components[0],  # Fallback to first strategy component
                    )
                    components_dict[capability] = selected_component
                else:
                    # Fallback to legacy brand-specific logic
                    matching = [
                        c.id
                        for c in registry.components
                        if capability in c.capabilities and brand in c.id
                    ]
                    components_dict[capability] = matching[0] if matching else None
            else:
                # For non-retrieval capabilities, use brand-specific logic
                matching = [
                    c.id
                    for c in registry.components
                    if capability in c.capabilities and brand in c.id
                ]
                components_dict[capability] = matching[0] if matching else None

        return components_dict


class BrandConciergeProgressTracker:
    """Progress tracking and saving logic specific to brand concierge workload

    Implements ProgressTracker interface for tracking and saving search progress.
    """

    def on_configuration_start(self, config):
        """Called when a configuration evaluation starts

        Args:
            config: The AgentConfig being evaluated
        """
        # This is just a notification method - can be empty for now
        pass

    def save_incremental_progress(
        self,
        evaluated_configs: List,
        metrics,
        brand: str,
        strategy: str,
        dry_run: bool = False,
    ) -> None:
        """Save incremental progress to JSON file for real-time monitoring

        Implements ProgressTracker interface.
        """
        try:
            import time

            # Generate filename similar to final output
            filename = f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}_progress.json"

            # Get best config so far (latest evaluated)
            best_config = evaluated_configs[-1] if evaluated_configs else None

            # Create progress data structure similar to final output
            progress_data = {
                "metadata": {
                    "target_brand": brand,
                    "search_strategy": strategy,
                    "timestamp": time.time(),
                    "search_duration_seconds": getattr(
                        metrics, "search_duration_seconds", 0
                    ),
                    "total_configurations_tried": metrics.total_configurations_tried,
                    "total_possible_combinations": getattr(
                        metrics, "total_possible_combinations", None
                    ),
                    "duplicate_configs_skipped": getattr(
                        metrics, "duplicate_configs_skipped", 0
                    ),
                    "progress_percent": None,  # Will be calculated by monitoring script
                    "last_update": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "IN_PROGRESS",
                },
                "current_best": {
                    "f1_score": (
                        best_config.f1_score
                        if best_config and hasattr(best_config, "f1_score")
                        else None
                    ),
                    "precision": (
                        best_config.precision
                        if best_config and hasattr(best_config, "precision")
                        else None
                    ),
                    "recall": (
                        best_config.recall
                        if best_config and hasattr(best_config, "recall")
                        else None
                    ),
                    "brand": best_config.brand if best_config else None,
                    "pipeline_type": best_config.pipeline_type if best_config else None,
                    "components": best_config.components if best_config else None,
                    "latency_s": (
                        best_config.latency_s
                        if best_config and hasattr(best_config, "latency_s")
                        else None
                    ),
                    "cost_usd": (
                        best_config.avg_cost_usd_per_workflow
                        if best_config
                        and hasattr(best_config, "avg_cost_usd_per_workflow")
                        else None
                    ),
                },
                "configurations_evaluated": len(evaluated_configs),
                "trajectory": metrics.config_evaluations[
                    -10:
                ],  # Last 10 evaluations for monitoring
                "recent_improvements": [
                    eval_record
                    for eval_record in metrics.config_evaluations[-5:]
                    if eval_record.get("is_f1_improvement", False)
                ],
            }

            # Write to file
            with open(filename, "w") as f:
                json.dump(progress_data, f, indent=2, default=str)

        except Exception as e:
            # Don't let incremental saving break the main process
            logger.warning(f"Incremental progress save failed: {e}")
