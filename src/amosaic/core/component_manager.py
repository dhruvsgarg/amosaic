"""
Component Manager

Extracted from the original Registry class, this module provides
component lifecycle management, loading, and metadata handling
with clean interfaces and better separation of concerns.
"""

from typing import Dict, List, Any, Optional, Union, Set
from pathlib import Path
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import yaml
import json
import logging
import importlib.util
import os
from ..interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
    ComponentValidationResult,
    ComponentValidator,
    ComponentFactory,
    ComponentRegistry,
)

logger = logging.getLogger(__name__)


@dataclass
class ComponentLoadConfig:
    """Configuration for component loading"""

    validate_on_load: bool = True
    cache_components: bool = True
    auto_reload: bool = False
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
    optional_fields: Set[str] = field(
        default_factory=lambda: {
            "workflow_components",
            "static_params",
            "description",
            "dependencies",
        }
    )


class ComponentLoader(ABC):
    """Abstract component loader interface"""

    @abstractmethod
    def load_component(self, source: Union[str, Path, Dict[str, Any]]) -> Component:
        """
        Load component from source.

        Args:
            source: Component source (file path, dict, etc.)

        Returns:
            Loaded component
        """
        pass

    @abstractmethod
    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """
        Check if loader supports the given source.

        Args:
            source: Source to check

        Returns:
            True if supported, False otherwise
        """
        pass


class YAMLComponentLoader(ComponentLoader):
    """Component loader for YAML card files"""

    def __init__(self, config: ComponentLoadConfig):
        """
        Initialize YAML component loader.

        Args:
            config: Loading configuration
        """
        self.config = config
        self._cache: Dict[str, Component] = {}

    def load_component(self, source: Union[str, Path, Dict[str, Any]]) -> Component:
        """Load component from YAML file or dictionary"""

        if isinstance(source, dict):
            metadata_dict = source
            source_path = None
        else:
            source_path = Path(source)
            if not source_path.exists():
                raise FileNotFoundError(f"Component file not found: {source_path}")

            # Check cache
            cache_key = str(source_path)
            if self.config.cache_components and cache_key in self._cache:
                return self._cache[cache_key]

            # Load from file
            with open(source_path, "r") as f:
                metadata_dict = yaml.safe_load(f)

        # Create metadata
        metadata = self._create_metadata(metadata_dict, source_path)

        # Validate if required
        if self.config.validate_on_load:
            validation_result = ComponentValidator.validate_metadata(metadata)
            if not validation_result.is_valid:
                raise ValueError(
                    f"Component validation failed: {validation_result.errors}"
                )

        # Create implementation
        implementation = self._create_implementation(metadata, metadata_dict)

        # Create component
        component = Component(metadata, implementation)

        # Cache if enabled
        if self.config.cache_components and source_path:
            self._cache[str(source_path)] = component

        return component

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if source is supported"""
        if isinstance(source, dict):
            return True

        path = Path(source)
        return path.suffix.lower() in [".yaml", ".yml"]

    def _create_metadata(
        self, data: Dict[str, Any], source_path: Optional[Path]
    ) -> ComponentMetadata:
        """Create component metadata from loaded data"""

        # Extract required fields
        metadata = ComponentMetadata(
            id=data["id"],
            name=data["name"],
            version=data["version"],
            capabilities=data["capabilities"],
            input_schema=data["input_schema"],
            output_schema=data["output_schema"],
            tags=data.get("tags", []),
            author=data.get("author", "unknown"),
            description=data.get("description", ""),
            dependencies=data.get("dependencies", []),
        )

        # Add static parameters if present
        if "static_params" in data:
            metadata.static_params = data["static_params"]

        return metadata

    def _create_implementation(
        self, metadata: ComponentMetadata, data: Dict[str, Any]
    ) -> ComponentInterface:
        """Create component implementation"""

        # For now, create a basic implementation that loads from the component file
        # In a full implementation, this would handle different component types
        return BasicComponentImplementation(metadata, data)

    def clear_cache(self):
        """Clear component cache"""
        self._cache.clear()


class BasicComponentImplementation(ComponentInterface):
    """Basic component implementation for loaded components"""

    def __init__(self, metadata: ComponentMetadata, data: Dict[str, Any]):
        """
        Initialize basic component implementation.

        Args:
            metadata: Component metadata
            data: Raw component data
        """
        self.metadata = metadata
        self.data = data
        self._component_function = None
        self._initialized = False

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute component logic"""

        if not self._initialized:
            self.initialize()

        if self._component_function is None:
            raise RuntimeError(
                f"Component {self.metadata.id} has no executable function"
            )

        try:
            # Execute the component function
            return self._component_function(state)
        except Exception as e:
            logger.error(f"Component {self.metadata.id} execution failed: {e}")
            raise

    def validate_input(self, state: Dict[str, Any]) -> bool:
        """Validate input state against component requirements"""

        # Basic validation against input schema
        input_schema = self.metadata.input_schema

        # Check required fields
        if "required" in input_schema:
            for field in input_schema["required"]:
                if field not in state:
                    logger.warning(f"Required field {field} missing from state")
                    return False

        # TODO: Add more sophisticated schema validation
        return True

    def get_metadata(self) -> ComponentMetadata:
        """Get component metadata"""
        return self.metadata

    def initialize(self) -> None:
        """Initialize component (load implementation)"""

        if self._initialized:
            return

        # Try to load component implementation
        self._component_function = self._load_component_function()
        self._initialized = True

    def _load_component_function(self):
        """Load the actual component function"""

        # This is a simplified version - in reality, this would:
        # 1. Look for a Python file with the same name as the component
        # 2. Load the module dynamically
        # 3. Find the main component function
        # 4. Return the function

        # For now, return a mock function
        def mock_component(state):
            logger.info(f"Executing mock component: {self.metadata.id}")
            # Add some basic tracing
            if "trace" in state:
                state["trace"].append(
                    {
                        "component_id": self.metadata.id,
                        "status": "executed",
                        "timestamp": __import__("time").time(),
                    }
                )
            return state

        return mock_component


class ComponentManager:
    """
    Core component manager that handles component lifecycle,
    loading, validation, and registry management.
    """

    def __init__(self, config: ComponentLoadConfig):
        """
        Initialize component manager.

        Args:
            config: Component loading configuration
        """
        self.config = config
        self.registry = ComponentRegistry()
        self.loaders: List[ComponentLoader] = []
        self._component_paths: Dict[str, Path] = {}
        self._metadata_cache: Dict[str, ComponentMetadata] = {}

        # Register default loaders
        self.register_loader(YAMLComponentLoader(config))

    def register_loader(self, loader: ComponentLoader):
        """Register a component loader"""
        self.loaders.append(loader)
        logger.info(f"Registered component loader: {type(loader).__name__}")

    def load_component(self, source: Union[str, Path, Dict[str, Any]]) -> Component:
        """
        Load component using registered loaders.

        Args:
            source: Component source

        Returns:
            Loaded component

        Raises:
            ValueError: If no suitable loader found
        """

        for loader in self.loaders:
            if loader.supports_source(source):
                component = loader.load_component(source)

                # Register component
                self.registry.register_component(component)

                # Track source path
                if isinstance(source, (str, Path)):
                    self._component_paths[component.get_id()] = Path(source)

                logger.info(f"Loaded component: {component.get_id()}")
                return component

        raise ValueError(f"No suitable loader found for source: {source}")

    def load_components_from_directory(
        self, directory: Path, pattern: str = "*.yaml"
    ) -> List[Component]:
        """
        Load all components from a directory.

        Args:
            directory: Directory to scan
            pattern: File pattern to match

        Returns:
            List of loaded components
        """

        directory = Path(directory)
        if not directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        components = []
        for file_path in directory.glob(pattern):
            try:
                component = self.load_component(file_path)
                components.append(component)
            except Exception as e:
                logger.error(f"Failed to load component from {file_path}: {e}")
                if self.config.validate_on_load:
                    raise

        logger.info(f"Loaded {len(components)} components from {directory}")
        return components

    def get_component(self, component_id: str) -> Optional[Component]:
        """Get component by ID"""
        return self.registry.get_component(component_id)

    def get_components_by_capability(self, capability: str) -> List[Component]:
        """Get components that have a specific capability"""
        return self.registry.get_components_by_capability(capability)

    def list_components(self) -> List[str]:
        """List all component IDs"""
        return self.registry.list_component_ids()

    def get_all_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        return self.registry.get_all_capabilities()

    def validate_component(self, component_id: str) -> ComponentValidationResult:
        """
        Validate a specific component.

        Args:
            component_id: Component ID to validate

        Returns:
            Validation result
        """

        component = self.get_component(component_id)
        if not component:
            result = ComponentValidationResult(is_valid=False)
            result.add_error(f"Component not found: {component_id}")
            return result

        # Validate metadata
        metadata_result = ComponentValidator.validate_metadata(component.metadata)

        # Validate implementation
        impl_result = ComponentValidator.validate_implementation(
            component.implementation
        )

        # Combine results
        combined_result = ComponentValidationResult(
            is_valid=metadata_result.is_valid and impl_result.is_valid
        )
        combined_result.errors.extend(metadata_result.errors)
        combined_result.errors.extend(impl_result.errors)
        combined_result.warnings.extend(metadata_result.warnings)
        combined_result.warnings.extend(impl_result.warnings)

        return combined_result

    def validate_all_components(self) -> Dict[str, ComponentValidationResult]:
        """
        Validate all registered components.

        Returns:
            Dictionary mapping component IDs to validation results
        """

        results = {}
        for comp_id in self.list_components():
            results[comp_id] = self.validate_component(comp_id)

        return results

    def reload_component(self, component_id: str) -> Optional[Component]:
        """
        Reload a component from its source.

        Args:
            component_id: Component ID to reload

        Returns:
            Reloaded component or None if not found
        """

        if component_id not in self._component_paths:
            logger.warning(f"No source path found for component: {component_id}")
            return None

        source_path = self._component_paths[component_id]

        try:
            # Clear cache for this component
            for loader in self.loaders:
                if hasattr(loader, "clear_cache"):
                    loader.clear_cache()

            # Reload component
            component = self.load_component(source_path)
            logger.info(f"Reloaded component: {component_id}")
            return component

        except Exception as e:
            logger.error(f"Failed to reload component {component_id}: {e}")
            return None

    def get_component_statistics(self) -> Dict[str, Any]:
        """Get statistics about registered components"""

        components = [self.get_component(comp_id) for comp_id in self.list_components()]
        components = [c for c in components if c is not None]

        # Capability distribution
        capability_counts = {}
        for component in components:
            for capability in component.get_capabilities():
                capability_counts[capability] = capability_counts.get(capability, 0) + 1

        # Version distribution
        version_counts = {}
        for component in components:
            version = component.metadata.version
            version_counts[version] = version_counts.get(version, 0) + 1

        return {
            "total_components": len(components),
            "total_capabilities": len(self.get_all_capabilities()),
            "capability_distribution": capability_counts,
            "version_distribution": version_counts,
            "component_ids": [c.get_id() for c in components],
        }

    def clear_cache(self):
        """Clear all caches"""
        self._metadata_cache.clear()
        for loader in self.loaders:
            if hasattr(loader, "clear_cache"):
                loader.clear_cache()


# Component discovery utilities
class ComponentDiscovery:
    """Utilities for discovering components in the filesystem"""

    @staticmethod
    def find_component_files(
        root_directory: Path, patterns: List[str] = None, recursive: bool = True
    ) -> List[Path]:
        """
        Find component files in directory tree.

        Args:
            root_directory: Root directory to search
            patterns: File patterns to match (default: ["*.yaml", "*.yml"])
            recursive: Whether to search recursively

        Returns:
            List of component file paths
        """

        if patterns is None:
            patterns = ["*.yaml", "*.yml"]

        root_directory = Path(root_directory)
        component_files = []

        for pattern in patterns:
            if recursive:
                component_files.extend(root_directory.rglob(pattern))
            else:
                component_files.extend(root_directory.glob(pattern))

        return sorted(component_files)

    @staticmethod
    def scan_for_components(
        directories: List[Path], manager: ComponentManager, patterns: List[str] = None
    ) -> Dict[str, List[Component]]:
        """
        Scan multiple directories for components and load them.

        Args:
            directories: List of directories to scan
            manager: Component manager to use for loading
            patterns: File patterns to match

        Returns:
            Dictionary mapping directory paths to loaded components
        """

        results = {}

        for directory in directories:
            try:
                component_files = ComponentDiscovery.find_component_files(
                    directory, patterns
                )
                components = []

                for file_path in component_files:
                    try:
                        component = manager.load_component(file_path)
                        components.append(component)
                    except Exception as e:
                        logger.error(f"Failed to load component from {file_path}: {e}")

                results[str(directory)] = components
                logger.info(f"Discovered {len(components)} components in {directory}")

            except Exception as e:
                logger.error(f"Failed to scan directory {directory}: {e}")
                results[str(directory)] = []

        return results
