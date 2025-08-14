"""
Simple Component Implementation

Provides a basic component implementation for configuration-based components
like those used in the brand_concierge workload.
"""

import logging
import json
import os
from typing import Dict, Any, List, Tuple
from ...interfaces.component import ComponentInterface, ComponentMetadata

logger = logging.getLogger(__name__)


class SimpleComponent(ComponentInterface):
    """
    Simple component implementation for configuration-based components.

    This component type is used for brand_concierge components that are
    defined via YAML cards and don't have actual Python implementations.
    Instead, they simulate component behavior based on their metadata.
    """

    def __init__(self, metadata: ComponentMetadata):
        """
        Initialize simple component with metadata.

        Args:
            metadata: Component metadata containing configuration
        """
        self.metadata = metadata
        self._initialized = False
        self._catalog_cache = {}
        self._real_component = None

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute component logic based on capabilities.

        This is a simplified execution that simulates component behavior
        based on the component's capabilities and static parameters.

        Args:
            state: Current workflow state

        Returns:
            Updated workflow state
        """
        logger.info(f"Executing simple component: {self.metadata.id}")

        # Initialize if needed
        if not self._initialized:
            self.initialize()

        # Use real component if available
        if self._real_component and hasattr(self._real_component, "__call__"):
            try:
                logger.info(
                    f"Using real component implementation for {self.metadata.id}"
                )
                return self._real_component(state)
            except Exception as e:
                logger.warning(f"Real component failed for {self.metadata.id}: {e}")
                logger.info(f"Falling back to simulation for {self.metadata.id}")

        # Create updated state (fallback simulation)
        updated_state = state.copy()

        # Add trace entry
        if "trace" not in updated_state:
            updated_state["trace"] = []
        updated_state["trace"].append(f"Executed {self.metadata.id}")

        # Simulate component behavior based on capabilities
        for capability in self.metadata.capabilities:
            if capability == "intent_classifier":
                # Simulate intent classification - return integer as per YAML schema
                user_input = state.get("user_input", "")
                # Simple intent classification based on keywords (return integers)
                if any(
                    word in user_input.lower()
                    for word in [
                        "coat",
                        "jacket",
                        "winter",
                        "clothing",
                        "shirt",
                        "pants",
                    ]
                ):
                    updated_state["intent"] = 1  # clothing_search
                elif any(
                    word in user_input.lower()
                    for word in ["shoes", "boots", "sneakers", "footwear"]
                ):
                    updated_state["intent"] = 2  # footwear_search
                elif any(
                    word in user_input.lower()
                    for word in ["skincare", "organic", "beauty", "lotion"]
                ):
                    updated_state["intent"] = 3  # skincare_search
                else:
                    updated_state["intent"] = 0  # general_search

            elif capability == "named_entity_recognition":
                # Simulate NER
                user_input = state.get("user_input", "")
                entities = []
                # Simple entity extraction
                if "winter" in user_input.lower():
                    entities.append({"entity": "season", "value": "winter"})
                if "coat" in user_input.lower() or "jacket" in user_input.lower():
                    entities.append({"entity": "clothing_type", "value": "outerwear"})
                updated_state["named_entities"] = entities

            elif capability == "retrieval":
                # Real product retrieval from catalog
                intent = state.get("intent", 0)
                user_input = state.get("user_input", "")
                brand = self._get_brand()

                # Load catalog data for the brand
                catalog_products = self._load_catalog(brand)

                if catalog_products:
                    # Search products based on intent and user input
                    products = self._search_products(
                        catalog_products, intent, user_input
                    )
                    logger.info(
                        f"Retrieved {len(products)} products for brand {brand}, intent {intent}"
                    )
                else:
                    # Fallback to empty list if no catalog available
                    products = []
                    logger.warning(f"No products found for brand {brand}")

                updated_state["retrieved_products"] = products

        logger.info(f"Simple component {self.metadata.id} execution complete")
        return updated_state

    def validate_input(self, state: Dict[str, Any]) -> bool:
        """
        Validate input state.

        Args:
            state: Workflow state to validate

        Returns:
            True if input is valid, False otherwise
        """
        # Basic validation - ensure user_input is present
        return "user_input" in state and isinstance(state["user_input"], str)

    def get_metadata(self) -> ComponentMetadata:
        """
        Get component metadata.

        Returns:
            Component metadata object
        """
        return self.metadata

    def initialize(self) -> None:
        """Initialize component"""
        logger.debug(f"Initializing simple component: {self.metadata.id}")

        # Try to load real component implementation if available
        self._try_load_real_component()

        self._initialized = True

    def _try_load_real_component(self):
        """Try to load the real component implementation from component_path"""
        try:
            component_path = self.metadata.static_params.get("component_path")
            if not component_path:
                logger.debug(
                    f"No component_path specified for {self.metadata.id}, using simulation"
                )
                return

            # Extract module and class info from path
            # e.g., "workload/brand_concierge/components/intent_classifier.py"
            if component_path.endswith(".py"):
                import importlib.util
                import sys

                # Load the module
                spec = importlib.util.spec_from_file_location(
                    "component_module", component_path
                )
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)

                    # Try to find the appropriate class based on capabilities
                    for capability in self.metadata.capabilities:
                        if capability == "intent_classifier" and hasattr(
                            module, "IntentClassifier"
                        ):
                            model_path = self.metadata.static_params.get("model_path")
                            if model_path:
                                self._real_component = module.IntentClassifier(
                                    model_path
                                )
                                logger.info(
                                    f"Loaded real IntentClassifier for {self.metadata.id}"
                                )
                                return
                        elif capability == "named_entity_recognition" and hasattr(
                            module, "NERProcessor"
                        ):
                            self._real_component = module.NERProcessor()
                            logger.info(
                                f"Loaded real NERProcessor for {self.metadata.id}"
                            )
                            return
                        elif capability == "retrieval" and hasattr(
                            module, "HybridRetriever"
                        ):
                            # For retrieval components, we'll still use simulation for now
                            # as the real retriever might need more complex setup
                            pass

        except Exception as e:
            logger.warning(f"Failed to load real component for {self.metadata.id}: {e}")
            logger.debug(f"Full error details: {str(e)}")
            import traceback

            logger.debug(f"Traceback: {traceback.format_exc()}")
            logger.debug(f"Falling back to simulation for {self.metadata.id}")

    def cleanup(self) -> None:
        """Cleanup component resources"""
        logger.debug(f"Cleaning up simple component: {self.metadata.id}")
        self._initialized = False

    def _get_brand(self) -> str:
        """Extract brand from component ID or metadata"""
        # Try to extract brand from component ID
        component_id = self.metadata.id.lower()
        if "gap" in component_id:
            return "gap"
        elif "zara" in component_id:
            return "zara"
        elif "gucci" in component_id:
            return "gucci"
        elif "patagonia" in component_id:
            return "patagonia"
        else:
            return "gap"  # Default to gap

    def _load_catalog(self, brand: str) -> List[Dict[str, Any]]:
        """Load catalog data for the specified brand"""
        if brand in self._catalog_cache:
            return self._catalog_cache[brand]

        # Find catalog file for the brand
        catalog_dir = "workload/brand_concierge/datasets/catalogues"
        catalog_files = [
            f
            for f in os.listdir(catalog_dir)
            if f.startswith(f"{brand}_catalogue") and f.endswith(".json")
        ]

        if not catalog_files:
            logger.warning(f"No catalog file found for brand: {brand}")
            return []

        catalog_file = os.path.join(catalog_dir, catalog_files[0])
        try:
            with open(catalog_file, "r") as f:
                data = json.load(f)
                products = data.get("products", [])
                self._catalog_cache[brand] = products
                logger.info(f"Loaded {len(products)} products for brand {brand}")
                return products
        except Exception as e:
            logger.error(f"Error loading catalog for {brand}: {e}")
            return []

    def _search_products(
        self,
        products: List[Dict[str, Any]],
        intent: int,
        user_input: str,
        max_results: int = 5,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Search products based on intent and user input"""
        if not products:
            return []

        results = []
        user_input_lower = user_input.lower()

        for product in products:
            score = 0.0
            name = product.get("Name", "").lower()
            description = product.get("Description", "").lower()
            marketing_tags = [tag.lower() for tag in product.get("Marketing Tags", [])]

            # Intent-based scoring
            if intent == 1:  # clothing_search
                if any(
                    word in name or word in description
                    for word in [
                        "shirt",
                        "sweatshirt",
                        "jacket",
                        "coat",
                        "pants",
                        "dress",
                        "top",
                    ]
                ):
                    score += 0.5
            elif intent == 2:  # footwear_search
                if any(
                    word in name or word in description
                    for word in ["shoes", "boots", "sneakers", "sandals"]
                ):
                    score += 0.5
            elif intent == 3:  # skincare_search
                if any(
                    word in name or word in description
                    for word in ["skincare", "lotion", "cream", "serum"]
                ):
                    score += 0.5

            # Keyword matching from user input
            input_words = user_input_lower.split()
            for word in input_words:
                if len(word) > 2:  # Skip very short words
                    if word in name:
                        score += 0.3
                    elif word in description:
                        score += 0.2
                    elif any(word in tag for tag in marketing_tags):
                        score += 0.1

            # Add some randomness for variety
            import random

            score += random.uniform(0, 0.1)

            if score > 0:
                results.append((product, score))

        # Sort by score and return top results
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:max_results]
