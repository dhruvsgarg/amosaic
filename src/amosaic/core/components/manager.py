"""
Consolidated Component Manager

This module consolidates and enhances the component management functionality
from the original core/component_manager.py file.

Key Features:
- Component lifecycle management
- Component loading and instantiation
- Metadata validation and processing
- Integration with registry and wrapper systems
- Configuration-driven behavior
"""

from typing import Dict, List, Any, Optional, Union, Set, Type
from pathlib import Path
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import yaml
import json
import logging
import importlib.util
import os

from ...interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
    ComponentValidationResult,
    ComponentValidator,
    ComponentFactory,
)
from .wrapper import ComponentWrapper, WrapperConfig

logger = logging.getLogger(__name__)


@dataclass
class ComponentLoadConfig:
    """Configuration for component loading and management"""

    # Validation settings
    validate_on_load: bool = True
    strict_validation: bool = False

    # Caching settings
    cache_components: bool = True
    cache_metadata: bool = True

    # Loading settings
    auto_reload: bool = False
    lazy_loading: bool = False

    # Wrapping settings
    auto_wrap_components: bool = True
    wrapper_config: Optional[WrapperConfig] = None

    # Required metadata fields
    required_fields: Set[str] = field(
        default_factory=lambda: {
            "id",
            "name",
            "capabilities",
            "input_schema",
            "output_schema",
            "version",
            "tags",
            "author",
        }
    )

    # Optional metadata fields
    optional_fields: Set[str] = field(
        default_factory=lambda: {
            "description",
            "documentation",
            "examples",
            "dependencies",
            "configuration",
            "performance_hints",
        }
    )


class ComponentManager:
    """
    Consolidated component manager providing lifecycle management,
    loading, validation, and integration capabilities.

    This manager consolidates functionality from the original component_manager.py
    and provides enhanced integration with the registry and wrapper systems.
    """

    def __init__(self, config: Optional[ComponentLoadConfig] = None):
        """
        Initialize component manager.

        Args:
            config: Component loading configuration
        """
        self.config = config or ComponentLoadConfig()

        # Component storage
        self._loaded_components: Dict[str, Component] = {}
        self._component_metadata: Dict[str, ComponentMetadata] = {}
        self._component_wrappers: Dict[str, ComponentWrapper] = {}
        self._component_factories: Dict[str, ComponentFactory] = {}

        # Loading cache
        self._module_cache: Dict[str, Any] = {}
        self._validation_cache: Dict[str, ComponentValidationResult] = {}

        # Performance tracking
        self._load_times: Dict[str, float] = {}
        self._load_count: Dict[str, int] = {}

        logger.info("Initialized ComponentManager")

    def load_component(
        self, metadata: ComponentMetadata, force_reload: bool = False
    ) -> Component:
        """
        Load a component from its metadata.

        Args:
            metadata: Component metadata
            force_reload: Force reload even if cached

        Returns:
            Loaded component instance

        Raises:
            ComponentLoadError: If component loading fails
        """
        component_id = metadata.id

        # Check cache
        if not force_reload and component_id in self._loaded_components:
            if self.config.cache_components:
                logger.debug(f"Returning cached component: {component_id}")
                return self._loaded_components[component_id]

        logger.info(f"Loading component: {component_id}")
        start_time = __import__("time").time()

        try:
            # Validate metadata
            if self.config.validate_on_load:
                validation_result = self.validate_component_metadata(metadata)
                if not validation_result.is_valid:
                    if self.config.strict_validation:
                        raise ComponentLoadError(
                            f"Component validation failed: {component_id}",
                            validation_result.errors,
                        )
                    else:
                        logger.warning(f"Component validation warnings: {component_id}")

            # Load component module
            component_module = self._load_component_module(metadata)

            # Get component class
            component_class = self._get_component_class(component_module, metadata)

            # Create component instance
            component_instance = self._instantiate_component(component_class, metadata)

            # Wrap component if configured
            if self.config.auto_wrap_components:
                wrapped_component = self._wrap_component(component_instance, metadata)
                self._component_wrappers[component_id] = wrapped_component
                component_instance = wrapped_component

            # Cache component
            if self.config.cache_components:
                self._loaded_components[component_id] = component_instance
                self._component_metadata[component_id] = metadata

            # Track performance
            load_time = __import__("time").time() - start_time
            self._load_times[component_id] = load_time
            self._load_count[component_id] = self._load_count.get(component_id, 0) + 1

            logger.info(
                f"Successfully loaded component: {component_id} ({load_time:.3f}s)"
            )
            return component_instance

        except Exception as e:
            load_time = __import__("time").time() - start_time
            logger.error(
                f"Failed to load component: {component_id} ({load_time:.3f}s) - {e}"
            )
            raise ComponentLoadError(
                f"Failed to load component: {component_id}", str(e)
            )

    def _load_component_module(self, metadata: ComponentMetadata):
        """Load the Python module containing the component"""

        # Get module path from metadata
        module_path = metadata.implementation_path
        if not module_path:
            raise ComponentLoadError(
                f"No implementation path specified for component: {metadata.id}"
            )

        # Convert relative path to absolute
        if not Path(module_path).is_absolute():
            # Assume relative to component metadata location
            if hasattr(metadata, "_source_file"):
                base_path = Path(metadata._source_file).parent
                module_path = str(base_path / module_path)

        module_file = Path(module_path)
        if not module_file.exists():
            raise ComponentLoadError(f"Component module not found: {module_path}")

        # Check cache
        cache_key = str(module_file.absolute())
        if cache_key in self._module_cache and not self.config.auto_reload:
            return self._module_cache[cache_key]

        # Load module
        try:
            spec = importlib.util.spec_from_file_location(
                f"component_{metadata.id}", module_file
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Cache module
            self._module_cache[cache_key] = module

            return module

        except Exception as e:
            raise ComponentLoadError(f"Failed to load module {module_path}: {e}")

    def _get_component_class(
        self, module, metadata: ComponentMetadata
    ) -> Type[Component]:
        """Get the component class from the loaded module"""

        # Try to get class name from metadata
        class_name = metadata.implementation_class
        if not class_name:
            # Default class name convention
            class_name = f"{metadata.name.replace(' ', '')}Component"

        # Get class from module
        if not hasattr(module, class_name):
            # Try to find any class that inherits from Component
            component_classes = [
                obj
                for name, obj in vars(module).items()
                if isinstance(obj, type)
                and issubclass(obj, Component)
                and obj != Component
            ]

            if len(component_classes) == 1:
                component_class = component_classes[0]
                logger.debug(f"Found component class: {component_class.__name__}")
            elif len(component_classes) > 1:
                raise ComponentLoadError(
                    f"Multiple component classes found in module, specify implementation_class in metadata"
                )
            else:
                raise ComponentLoadError(f"No component class found in module")
        else:
            component_class = getattr(module, class_name)

        # Validate that it's a Component subclass
        if not issubclass(component_class, Component):
            raise ComponentLoadError(f"Class {class_name} is not a Component subclass")

        return component_class

    def _instantiate_component(
        self, component_class: Type[Component], metadata: ComponentMetadata
    ) -> Component:
        """Instantiate the component with appropriate configuration"""

        try:
            # Get component configuration from metadata
            component_config = metadata.configuration or {}

            # Create component instance
            if component_config:
                component_instance = component_class(**component_config)
            else:
                component_instance = component_class()

            # Set metadata on component if it has a metadata attribute
            if hasattr(component_instance, "metadata"):
                component_instance.metadata = metadata

            return component_instance

        except Exception as e:
            raise ComponentLoadError(f"Failed to instantiate component: {e}")

    def _wrap_component(
        self, component_instance: Component, metadata: ComponentMetadata
    ) -> ComponentWrapper:
        """Wrap component with monitoring and performance tracking"""

        wrapper_config = self.config.wrapper_config or WrapperConfig()

        return ComponentWrapper(
            component_instance=component_instance,
            component_id=metadata.id,
            component_type=metadata.component_type,
            config=wrapper_config,
        )

    def validate_component_metadata(
        self, metadata: ComponentMetadata
    ) -> ComponentValidationResult:
        """
        Validate component metadata.

        Args:
            metadata: Component metadata to validate

        Returns:
            Validation result
        """
        # Check cache
        cache_key = f"{metadata.id}:{metadata.version}"
        if cache_key in self._validation_cache:
            return self._validation_cache[cache_key]

        errors = []
        warnings = []

        # Required fields validation
        for field in self.config.required_fields:
            if not hasattr(metadata, field) or not getattr(metadata, field):
                errors.append(f"Missing required field: {field}")

        # Specific field validations
        if metadata.capabilities is not None and len(metadata.capabilities) == 0:
            warnings.append("Component has no capabilities defined")

        if not metadata.input_schema:
            warnings.append("No input schema defined")

        if not metadata.output_schema:
            warnings.append("No output schema defined")

        # Version validation
        if metadata.version:
            try:
                # Simple version format validation
                version_parts = metadata.version.split(".")
                if len(version_parts) < 2 or not all(
                    part.isdigit() for part in version_parts
                ):
                    warnings.append(
                        "Version format may not be semantic (expected: x.y.z)"
                    )
            except Exception:
                warnings.append("Invalid version format")

        # Implementation path validation (if available)
        if hasattr(metadata, "implementation_path") and metadata.implementation_path:
            impl_path = Path(metadata.implementation_path)
            if not impl_path.exists() and not impl_path.is_absolute():
                warnings.append("Implementation path may not exist")

        result = ComponentValidationResult(
            is_valid=len(errors) == 0, errors=errors, warnings=warnings
        )

        # Cache result
        self._validation_cache[cache_key] = result

        return result

    def get_loaded_components(self) -> Dict[str, Component]:
        """Get all currently loaded components"""
        return self._loaded_components.copy()

    def get_component_wrapper(self, component_id: str) -> Optional[ComponentWrapper]:
        """Get the wrapper for a component if it exists"""
        return self._component_wrappers.get(component_id)

    def unload_component(self, component_id: str):
        """Unload a component and clear its cache"""
        if component_id in self._loaded_components:
            del self._loaded_components[component_id]

        if component_id in self._component_metadata:
            del self._component_metadata[component_id]

        if component_id in self._component_wrappers:
            del self._component_wrappers[component_id]

        logger.info(f"Unloaded component: {component_id}")

    def reload_component(self, component_id: str) -> Component:
        """Reload a component (useful for development)"""
        if component_id not in self._component_metadata:
            raise ComponentLoadError(f"Cannot reload unknown component: {component_id}")

        # Clear caches
        self.unload_component(component_id)

        # Clear module cache for this component
        metadata = self._component_metadata[component_id]
        if metadata.implementation_path:
            cache_key = str(Path(metadata.implementation_path).absolute())
            if cache_key in self._module_cache:
                del self._module_cache[cache_key]

        # Reload component
        return self.load_component(metadata, force_reload=True)

    def get_statistics(self) -> Dict[str, Any]:
        """Get component manager statistics"""
        return {
            "loaded_components": len(self._loaded_components),
            "cached_modules": len(self._module_cache),
            "wrapped_components": len(self._component_wrappers),
            "load_times": self._load_times.copy(),
            "load_counts": self._load_count.copy(),
            "config": self.config.__dict__,
        }

    def clear_caches(self):
        """Clear all caches"""
        self._module_cache.clear()
        self._validation_cache.clear()

        if not self.config.cache_components:
            self._loaded_components.clear()
            self._component_metadata.clear()
            self._component_wrappers.clear()

        logger.info("Cleared component manager caches")


class ComponentLoadError(Exception):
    """Exception raised when component loading fails"""

    def __init__(self, message: str, details: Optional[str] = None):
        super().__init__(message)
        self.details = details


class ComponentFactory:
    """Factory for creating component instances"""

    def __init__(self, manager: ComponentManager):
        self.manager = manager

    def create_component(
        self, component_id: str, metadata: ComponentMetadata
    ) -> Component:
        """Create a component instance from metadata"""
        return self.manager.load_component(metadata)

    def create_component_from_config(self, config: Dict[str, Any]) -> Component:
        """Create a component from configuration dictionary"""
        metadata = ComponentMetadata.from_dict(config)
        return self.create_component(metadata.id, metadata)
