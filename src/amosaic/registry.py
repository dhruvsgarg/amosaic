# registry.py
from typing import List, Optional, Dict, Any
from pathlib import Path
import yaml
import numpy as np
import importlib.util
import os
import logging
import json
from .logging import log_execution_context, log_data_flow, _safe_format_value
from .monitoring_config import is_monitoring_enabled, get_monitoring_config

# Set up logging
logger = logging.getLogger(__name__)

# Required static fields that must be present in every card
REQUIRED_STATIC_FIELDS = {
    "id": str,
    "name": str,
    "capabilities": list,
    "input_schema": dict,
    "output_schema": dict,
    "version": str,
    "tags": list,
    "author": str,
}

# Optional static fields for agent cards
OPTIONAL_STATIC_FIELDS = {
    "workflow_components": list,  # For agent cards
}

# Additional static fields that can be component-specific
COMPONENT_STATIC_FIELDS = {
    "static_params": dict,  # Component-specific static parameters (e.g., model_path for intent classifiers)
}


class ComponentMeta:
    """
    Holds static + dynamic metadata for one component.
    """

    def __init__(self, card_path: str, clear_dynamic: bool = False):
        logger.info(f"Loading component metadata from {card_path}")
        self.card_path = card_path

        # Load static card data
        with open(card_path) as f:
            static_data = yaml.safe_load(f)

        # Validate required static fields
        self._validate_static_fields(static_data, card_path)

        # Store static fields
        self.id = static_data["id"]
        self.name = static_data["name"]
        self.version = static_data["version"]
        self.input_schema = static_data["input_schema"]
        self.output_schema = static_data["output_schema"]
        self.capabilities = static_data["capabilities"]
        self.tags = static_data["tags"]
        self.author = static_data["author"]

        # Store optional fields if present
        self.workflow_components = static_data.get("workflow_components")

        # Store component-specific static parameters
        self.static_params = static_data.get("static_params", {})

        # Initialize dynamic fields and handle persistence
        if clear_dynamic:
            # Only keep static fields and save to YAML
            self._dynamic_fields = {}
            self._save_yaml_with_static_only()
        else:
            # Load all fields from YAML (including any existing dynamic fields)
            self._load_all_fields_from_yaml(static_data)

        # Store all data for potential future access
        self._all_data = self.get_all_fields()

        log_execution_context(
            f"Component {self.id} loaded",
            version=self.version,
            capabilities=self.capabilities,
            has_dynamic_fields=len(self._dynamic_fields) > 0,
            dynamic_fields_count=len(self._dynamic_fields),
        )

    def _load_all_fields_from_yaml(self, static_data: Dict[str, Any]):
        """Load all fields from YAML, separating static from dynamic"""
        self._dynamic_fields = {}

        # Any field not in static fields (required, optional, or component-specific) is considered dynamic
        all_static_fields = (
            set(REQUIRED_STATIC_FIELDS.keys())
            | set(OPTIONAL_STATIC_FIELDS.keys())
            | set(COMPONENT_STATIC_FIELDS.keys())
        )
        for key, value in static_data.items():
            if key not in all_static_fields:
                self._dynamic_fields[key] = value

        if self._dynamic_fields:
            logger.info(
                f"Loaded {len(self._dynamic_fields)} dynamic fields from YAML for {self.id}"
            )

    def _save_yaml_with_static_only(self):
        """Save YAML file with only static fields"""
        static_data = {
            "id": self.id,
            "name": self.name,
            "capabilities": self.capabilities,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "version": self.version,
            "tags": self.tags,
            "author": self.author,
        }

        # Add optional fields if present
        if self.workflow_components is not None:
            static_data["workflow_components"] = self.workflow_components

        # Add component-specific static parameters if present
        if self.static_params:
            static_data["static_params"] = self.static_params

        try:
            with open(self.card_path, "w") as f:
                yaml.dump(static_data, f, default_flow_style=False, sort_keys=False)
            logger.info(f"Saved static-only YAML for {self.id}")
        except Exception as e:
            logger.error(f"Failed to save static-only YAML for {self.id}: {e}")
            raise

    def _save_yaml_with_all_fields(self):
        """Save YAML file with both static and dynamic fields"""
        all_data = self.get_all_fields()

        try:
            with open(self.card_path, "w") as f:
                yaml.dump(all_data, f, default_flow_style=False, sort_keys=False)
            logger.info(
                f"Saved complete YAML with {len(self._dynamic_fields)} dynamic fields for {self.id}"
            )
        except Exception as e:
            logger.error(f"Failed to save complete YAML for {self.id}: {e}")
            raise

    def _validate_static_fields(self, data: Dict[str, Any], card_path: str):
        """Validate that all required static fields are present and of correct type"""
        missing_fields = []
        invalid_types = []

        for field, expected_type in REQUIRED_STATIC_FIELDS.items():
            if field not in data:
                missing_fields.append(field)
            elif not isinstance(data[field], expected_type):
                invalid_types.append(
                    f"{field} (expected {expected_type.__name__}, got {type(data[field]).__name__})"
                )

        if missing_fields or invalid_types:
            error_msg = f"Component card validation failed for {card_path}:\n"
            if missing_fields:
                error_msg += f"Missing required fields: {missing_fields}\n"
            if invalid_types:
                error_msg += f"Invalid field types: {invalid_types}\n"
            error_msg += f"Required fields: {list(REQUIRED_STATIC_FIELDS.keys())}"

            logger.error(error_msg)
            raise ValueError(error_msg)

    def get_dynamic_field(self, field_name: str, default=None):
        """Get a dynamic field value"""
        return self._dynamic_fields.get(field_name, default)

    def set_dynamic_field(self, field_name: str, value: Any):
        """Set a dynamic field value and save to YAML"""
        # Prevent overwriting static fields
        if field_name in REQUIRED_STATIC_FIELDS:
            raise ValueError(
                f"Cannot set dynamic field '{field_name}' - it's a required static field"
            )

        self._dynamic_fields[field_name] = value
        self._save_yaml_with_all_fields()
        logger.info(f"Set dynamic field '{field_name}' for component {self.id}")

    def list_dynamic_fields(self) -> List[str]:
        """List all dynamic field names"""
        return list(self._dynamic_fields.keys())

    def get_all_fields(self) -> Dict[str, Any]:
        """Get all fields (static + dynamic) as a dictionary"""
        result = {
            "id": self.id,
            "name": self.name,
            "capabilities": self.capabilities,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "version": self.version,
            "tags": self.tags,
            "author": self.author,
        }

        # Add optional fields if present
        if self.workflow_components is not None:
            result["workflow_components"] = self.workflow_components

        # Add component-specific static parameters if present
        if self.static_params:
            result["static_params"] = self.static_params

        result.update(self._dynamic_fields)
        return result

    def instantiate(self, enable_monitoring: Optional[bool] = None):
        """
        Dynamically load and instantiate the component.
        If enable_monitoring is None, uses global monitoring config.
        """
        logger.info(f"Instantiating component {self.id}")

        component_path = self.get_dynamic_field("component_path")
        if not component_path:
            raise ValueError(f"No component_path specified for {self.id}")

        logger.info(f"Loading component module from {component_path}")
        # Load the component module dynamically
        spec = importlib.util.spec_from_file_location(
            f"component_{self.id}", component_path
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
                    f"Could not find IntentClassifier component class in {component_path}"
                )

            # Instantiate with model path if provided (check static_params first, then dynamic fields)
            model_path = self.static_params.get("model_path") or self.get_dynamic_field(
                "model_path"
            )
            if model_path:
                log_execution_context(
                    f"Instantiating {self.id}",
                    with_model_path=True,
                    model_path=model_path,
                )
                component_instance = component_class(model_path)
            else:
                log_execution_context(f"Instantiating {self.id}", with_model_path=False)
                # Intent classifiers require model_path as a mandatory parameter
                raise ValueError(
                    f"model_path is required for intent classifier {self.id} but not found in static_params or dynamic fields"
                )

        # Handle NER components
        elif "ner" in self.id:
            if hasattr(module, "NERExtractor"):
                component_class = getattr(module, "NERExtractor")
                logger.info(f"Using NERExtractor class for {self.id}")

                # For NER, we may need brand information
                brand = self.get_dynamic_field("brand")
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
                    f"Could not find NERExtractor component class in {component_path}"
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
                    brand = self.get_dynamic_field("brand")
                    if brand is None or brand == "":
                        brand = "gap"  # Safe fallback
                    elif not isinstance(brand, str):
                        brand = str(brand)  # Convert to string if needed
                else:
                    # Legacy brand-specific retriever support
                    brand = self.get_dynamic_field("brand", "unknown")
                    strategy = self.get_dynamic_field("retrieval_strategy", "s1")
                    # Ensure brand is never None for legacy support
                    if brand is None:
                        brand = "unknown"

                top_k = self.get_dynamic_field("top_k", 5)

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
                    f"Could not find ProductRetriever component class in {component_path}"
                )

        # Fallback for other component types
        else:
            # Try to find a class based on component metadata
            class_name = self.get_dynamic_field("class_name")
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

        # Wrap with monitoring if enabled
        monitoring_enabled = (
            enable_monitoring
            if enable_monitoring is not None
            else is_monitoring_enabled()
        )
        if monitoring_enabled:
            from .component_wrapper import wrap_component
            from .monitoring import get_monitor

            if get_monitor():
                # Determine component type from capabilities
                component_type = "component"
                if self.capabilities:
                    component_type = self.capabilities[0].replace("_", "-")

                wrapped_instance = wrap_component(
                    component_instance, self.id, component_type
                )
                logger.info(
                    f"Successfully instantiated and wrapped component {self.id}"
                )
                return wrapped_instance

        logger.info(f"Successfully instantiated component {self.id}")
        return component_instance


class Registry:
    """
    Loads component cards from a folder, builds embeddings index,
    and provides search().
    """

    def __init__(self, card_paths: List[str], clear_dynamic: bool = False):
        logger.info(
            f"Initializing registry with {len(card_paths)} component cards (clear_dynamic={clear_dynamic})"
        )
        self.components = []

        successful_loads = 0
        failed_loads = []
        for card_path in card_paths:
            try:
                component = ComponentMeta(card_path, clear_dynamic=clear_dynamic)
                self.components.append(component)
                successful_loads += 1
                logger.info(f"Successfully loaded component: {component.id}")
            except Exception as e:
                logger.error(f"Failed to load component from {card_path}: {e}")
                failed_loads.append((card_path, str(e)))

        log_data_flow(
            "Registry initialization complete",
            f"loaded {successful_loads}/{len(card_paths)} components: {_safe_format_value([c.id for c in self.components])}",
        )

        if failed_loads:
            logger.warning(f"Failed to load {len(failed_loads)} components:")
            for path, error in failed_loads:
                logger.warning(f"  {path}: {error}")

    @classmethod
    def from_config(cls, config_path: str, clear_dynamic: bool = False):
        logger.info(
            f"Loading registry from config: {config_path} (clear_dynamic={clear_dynamic})"
        )

        # read YAML config to get card directory path
        with open(config_path) as f:
            cfg = yaml.safe_load(f)
        card_dir = cfg["card_directory"]
        component_dir = cfg.get("component_directory", "")

        logger.info(f"Looking for component cards in directory: {card_dir}")
        logger.info(f"Component implementations directory: {component_dir}")

        # collect all .yaml files
        paths = [str(p) for p in Path(card_dir).glob("*.yaml")]

        log_data_flow(
            "Component discovery",
            f"found {len(paths)} YAML files: {_safe_format_value([Path(p).name for p in paths])}",
        )

        # Create registry instance
        registry = cls(paths, clear_dynamic=clear_dynamic)

        # Set component_path for each component based on its capabilities
        if component_dir:
            registry._set_component_paths(component_dir)

        return registry

    def _set_component_paths(self, component_dir: str):
        """Automatically set component_path for components based on their capabilities"""
        logger.info(
            f"Setting component paths based on component directory: {component_dir}"
        )

        # Mapping from capabilities to component files
        capability_to_file = {
            "intent_classifier": "intent_classifier.py",
            "named_entity_recognition": "ner.py",
            "product_retrieval": "retrievers.py",
            "retrieval": "retrievers.py",
        }

        updated_count = 0
        for component in self.components:
            if component.capabilities:
                # Use the first capability to determine the component file
                primary_capability = component.capabilities[0]

                if primary_capability in capability_to_file:
                    component_file = capability_to_file[primary_capability]
                    component_path = f"{component_dir}/{component_file}"

                    # Set the component_path as a dynamic field
                    component.set_dynamic_field("component_path", component_path)
                    logger.info(
                        f"Set component_path for {component.id}: {component_path}"
                    )
                    updated_count += 1
                else:
                    logger.warning(
                        f"No component file mapping for capability: {primary_capability} (component: {component.id})"
                    )

        logger.info(
            f"Successfully set component_path for {updated_count}/{len(self.components)} components"
        )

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
