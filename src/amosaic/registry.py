# registry.py
from typing import List, Optional
from pathlib import Path
import yaml
import numpy as np
import importlib.util
import os
import logging
from .logging import log_execution_context, log_data_flow, _safe_format_value

# Set up logging
logger = logging.getLogger(__name__)


class ComponentMeta:
    """
    Holds static + learned metadata for one component.
    """

    def __init__(self, card_path: str):
        logger.info(f"Loading component metadata from {card_path}")
        # load YAML card
        with open(card_path) as f:
            data = yaml.safe_load(f)
        self.id = data["id"]
        self.version = data["version"]
        self.input_schema = data["input_schema"]
        self.output_schema = data["output_schema"]
        # placeholder: load or compute mu+, mu-, cluster weights
        self.mu_plus = np.array(data.get("mu_plus", []))
        self.component_path = data.get("component_path", None)
        self.model_path = data.get("model_path", None)

        # Load additional metadata fields for different component types
        self.brand = data.get("brand", None)
        self.capabilities = data.get("capabilities", [])
        self.class_name = data.get("class_name", None)

        # Component-specific metadata
        self.retrieval_strategy = data.get("retrieval_strategy", None)
        self.top_k = data.get("strategy_config", {}).get("top_k", 5)
        self.description = data.get("description", "")

        # Store all data for potential future access
        self._raw_data = data

        log_execution_context(
            f"Component {self.id} loaded",
            version=self.version,
            brand=self.brand,
            capabilities=self.capabilities,
            has_model_path=bool(self.model_path),
            component_path=self.component_path,
        )

    def instantiate(self):
        """
        Dynamically load and instantiate the component.
        """
        logger.info(f"Instantiating component {self.id}")

        if not self.component_path:
            raise ValueError(f"No component_path specified for {self.id}")

        logger.info(f"Loading component module from {self.component_path}")
        # Load the component module dynamically
        spec = importlib.util.spec_from_file_location(
            f"component_{self.id}", self.component_path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        # Determine component type and instantiation method based on ID and available metadata
        component_instance = None

        # Handle Intent Classifier components
        if "intent_classifier" in self.id:
            class_name = (
                self.id.replace("_intent_classifier", "").title() + "IntentClassifier"
            )
            if hasattr(module, "IntentClassifier"):
                # Use generic IntentClassifier class
                component_class = getattr(module, "IntentClassifier")
                logger.info(f"Using generic IntentClassifier class for {self.id}")
            elif hasattr(module, class_name):
                component_class = getattr(module, class_name)
                logger.info(f"Using specific class {class_name} for {self.id}")
            else:
                raise ValueError(
                    f"Could not find IntentClassifier component class in {self.component_path}"
                )

            # Instantiate with model path if provided
            if self.model_path:
                log_execution_context(
                    f"Instantiating {self.id}",
                    with_model_path=True,
                    model_path=self.model_path,
                )
                component_instance = component_class(self.model_path)
            else:
                log_execution_context(f"Instantiating {self.id}", with_model_path=False)
                component_instance = component_class()

        # Handle NER components
        elif "ner" in self.id:
            if hasattr(module, "NERExtractor"):
                component_class = getattr(module, "NERExtractor")
                logger.info(f"Using NERExtractor class for {self.id}")

                # For NER, we may need brand information
                brand = getattr(self, "brand", None)
                if brand and brand != "common":
                    log_execution_context(
                        f"Instantiating {self.id}",
                        component_type="NER",
                        brand=brand,
                    )
                    component_instance = component_class(brand=brand)
                else:
                    log_execution_context(
                        f"Instantiating {self.id}",
                        component_type="NER",
                        brand="generic",
                    )
                    component_instance = component_class()
            else:
                raise ValueError(
                    f"Could not find NERExtractor component class in {self.component_path}"
                )

        # Handle Retriever components
        elif "retriever" in self.id:
            if hasattr(module, "ProductRetriever"):
                component_class = getattr(module, "ProductRetriever")
                logger.info(f"Using ProductRetriever class for {self.id}")

                # For strategy-based retrievers, extract strategy from component ID
                if self.id.startswith("s") and any(
                    c in self.id for c in ["1", "2", "3", "4"]
                ):
                    # Extract strategy from ID (e.g., "s4_retriever" -> "s4")
                    strategy = self.id.split("_")[0]
                    # Brand comes from planner or fallback to 'gap'
                    # Ensure brand is never None
                    brand = getattr(self, "brand", None)
                    if brand is None or brand == "":
                        brand = "gap"  # Safe fallback
                    elif not isinstance(brand, str):
                        brand = str(brand)  # Convert to string if needed
                else:
                    # Legacy brand-specific retriever support
                    brand = getattr(self, "brand", "unknown")
                    strategy = getattr(self, "retrieval_strategy", "s1")
                    # Ensure brand is never None for legacy support
                    if brand is None:
                        brand = "unknown"

                top_k = getattr(self, "top_k", 5)

                log_execution_context(
                    f"Instantiating {self.id}",
                    component_type="ProductRetriever",
                    brand=brand,
                    strategy=strategy,
                    top_k=top_k,
                    card_type=(
                        "strategy-based"
                        if self.id.startswith("s")
                        else "brand-specific"
                    ),
                )
                component_instance = component_class(
                    brand=brand, strategy=strategy, top_k=top_k
                )
            else:
                raise ValueError(
                    f"Could not find ProductRetriever component class in {self.component_path}"
                )

        # Fallback for other component types
        else:
            # Try to find a class based on component metadata
            class_name = getattr(self, "class_name", None)
            if class_name and hasattr(module, class_name):
                component_class = getattr(module, class_name)
                logger.info(f"Using specified class {class_name} for {self.id}")
                component_instance = component_class()
            else:
                raise ValueError(
                    f"Unknown component type or missing class specification for {self.id}"
                )

        if component_instance is None:
            raise ValueError(f"Failed to instantiate component {self.id}")

        logger.info(f"Successfully instantiated component {self.id}")
        return component_instance


class Registry:
    """
    Loads component cards from a folder, builds embeddings index,
    and provides search().
    """

    def __init__(self, card_paths: List[str]):
        logger.info(f"Initializing registry with {len(card_paths)} component cards")
        self.components = []

        successful_loads = 0
        for card_path in card_paths:
            try:
                component = ComponentMeta(card_path)
                self.components.append(component)
                successful_loads += 1
                logger.info(f"Successfully loaded component: {component.id}")
            except Exception as e:
                logger.error(f"Failed to load component from {card_path}: {e}")

        log_data_flow(
            "Registry initialization complete",
            f"loaded {successful_loads}/{len(card_paths)} components: {_safe_format_value([c.id for c in self.components])}",
        )

    @classmethod
    def from_config(cls, config_path: str):
        logger.info(f"Loading registry from config: {config_path}")

        # read YAML config to get card directory path
        with open(config_path) as f:
            cfg = yaml.safe_load(f)
        card_dir = cfg["card_directory"]

        logger.info(f"Looking for component cards in directory: {card_dir}")
        # collect all .yaml files
        paths = [str(p) for p in Path(card_dir).glob("*.yaml")]

        log_data_flow(
            "Component discovery",
            f"found {len(paths)} YAML files: {_safe_format_value([Path(p).name for p in paths])}",
        )

        return cls(paths)

    def get(self, component_id: str) -> ComponentMeta:
        """
        Get a component by ID.
        """
        logger.info(f"Retrieving component: {component_id}")
        for comp in self.components:
            if comp.id == component_id:
                logger.info(f"Found component: {component_id}")
                return comp

        logger.error(f"Component '{component_id}' not found in registry")
        available_components = [c.id for c in self.components]
        log_data_flow(
            "Available components", f"{_safe_format_value(available_components)}"
        )
        raise ValueError(f"Component '{component_id}' not found in registry")

    def search(self, query_emb: np.ndarray, top_k: int = 5, schema_filter=None):
        log_execution_context(
            "Registry search",
            top_k=top_k,
            schema_filter=schema_filter,
            query_shape=query_emb.shape if query_emb is not None else None,
        )
        # TODO: return top_k ComponentMeta by cosine(query_emb, mu_plus)
        results = self.components[:top_k]
        log_data_flow(
            "Search results",
            f"returned {len(results)} components: {_safe_format_value([c.id for c in results])}",
        )
        return results
