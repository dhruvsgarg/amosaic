"""
Consolidated Component Registry

This module consolidates the component registry functionality from the original
registry.py file with enhancements for better integration with the core architecture.

Key Features:
- Configuration-driven component discovery
- Advanced search and filtering capabilities  
- Component metadata management and validation
- Performance monitoring and caching
- Clean integration with the core orchestration system
"""

from typing import List, Optional, Dict, Any, Union, Set, TYPE_CHECKING
from dataclasses import dataclass, field
from pathlib import Path
import logging
import yaml
import json

from ...interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
    ComponentValidationResult,
    ComponentValidator,
    ComponentFactory,
    ComponentRegistry as IComponentRegistry,
)

logger = logging.getLogger(__name__)


@dataclass
class RegistryConfig:
    """Configuration for component registry behavior"""

    # Discovery settings
    component_paths: List[str] = field(default_factory=list)
    auto_discovery: bool = True
    recursive_discovery: bool = True

    # Validation settings
    validate_on_load: bool = True
    strict_validation: bool = False

    # Performance settings
    cache_components: bool = True
    lazy_loading: bool = False

    # Filtering settings
    allowed_component_types: Optional[List[str]] = None
    blocked_component_types: Optional[List[str]] = None
    required_capabilities: Optional[List[str]] = None


class ComponentRegistry(IComponentRegistry):
    """
    Consolidated component registry providing configuration-driven
    component discovery, management, and search capabilities.

    This registry consolidates functionality from the original registry.py
    and integrates cleanly with the core orchestration system.
    """

    def __init__(
        self, config: Optional[RegistryConfig] = None, registry_name: str = "default"
    ):
        """
        Initialize component registry.

        Args:
            config: Registry configuration
            registry_name: Name for this registry instance
        """
        self.registry_name = registry_name
        self.config = config or RegistryConfig()

        # Component storage
        self.components: Dict[str, ComponentInterface] = {}
        self._metadata_cache: Dict[str, ComponentMetadata] = {}
        self._component_factories: Dict[str, ComponentFactory] = {}

        # Performance tracking
        self._access_count: Dict[str, int] = {}
        self._load_times: Dict[str, float] = {}

        # Dynamic field management
        self._clear_dynamic: bool = False

        logger.info(f"Initialized ComponentRegistry: {registry_name}")

        # Auto-discover components if configured
        if self.config.auto_discovery and self.config.component_paths:
            self.discover_components()

    @classmethod
    def from_config_file(
        cls,
        config_path: str,
        registry_name: str = "default",
        clear_dynamic: bool = False,
    ) -> "ComponentRegistry":
        """
        Create registry from configuration file.

        Args:
            config_path: Path to configuration file
            registry_name: Name for this registry instance
            clear_dynamic: If True, clear dynamic fields from loaded components

        Returns:
            Configured registry instance
        """
        logger.info(f"Loading ComponentRegistry from file: {config_path}")

        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Registry config file not found: {config_path}")

        with open(config_file, "r") as f:
            if config_file.suffix.lower() == ".yaml":
                config_data = yaml.safe_load(f)
            else:
                config_data = json.load(f)

        # Convert config data to RegistryConfig
        registry_config = RegistryConfig(**config_data.get("registry", {}))

        # Create registry instance
        registry = cls(config=registry_config, registry_name=registry_name)

        # Store clear_dynamic setting for component loading
        registry._clear_dynamic = clear_dynamic

        return registry

    def discover_components(self) -> int:
        """
        Discover components from configured paths.

        Returns:
            Number of components discovered
        """
        logger.info(
            f"Discovering components in {len(self.config.component_paths)} paths"
        )

        discovered_count = 0

        for path_str in self.config.component_paths:
            path = Path(path_str)
            if not path.exists():
                logger.warning(f"Component path does not exist: {path}")
                continue

            if path.is_file():
                # Single component file
                if self._discover_component_file(path):
                    discovered_count += 1
            else:
                # Directory of components
                discovered_count += self._discover_component_directory(path)

        logger.info(f"Discovered {discovered_count} components")
        return discovered_count

    def _discover_component_directory(self, directory: Path) -> int:
        """Discover components in a directory"""
        count = 0

        # Look for metadata files - accept all YAML files as potential component cards
        for metadata_file in directory.glob(
            "**/*.yaml" if self.config.recursive_discovery else "*.yaml"
        ):
            # Skip disabled directory and any file that starts with "." or "_"
            if (
                "disabled" in str(metadata_file)
                or metadata_file.name.startswith(".")
                or metadata_file.name.startswith("_")
            ):
                continue

            if self._discover_component_file(metadata_file):
                count += 1

        # Look for JSON metadata files - accept all JSON files as potential component cards
        for metadata_file in directory.glob(
            "**/*.json" if self.config.recursive_discovery else "*.json"
        ):
            # Skip disabled directory and any file that starts with "." or "_"
            if (
                "disabled" in str(metadata_file)
                or metadata_file.name.startswith(".")
                or metadata_file.name.startswith("_")
            ):
                continue

            if self._discover_component_file(metadata_file):
                count += 1

        return count

    def _discover_component_file(self, metadata_file: Path) -> bool:
        """Discover and load a single component from metadata file"""
        try:
            logger.debug(f"Loading component metadata from: {metadata_file}")

            with open(metadata_file, "r") as f:
                if metadata_file.suffix.lower() == ".yaml":
                    metadata_dict = yaml.safe_load(f)
                else:
                    metadata_dict = json.load(f)

            # Create component metadata with clear_dynamic setting
            metadata = ComponentMetadata.from_dict(
                metadata_dict, clear_dynamic=self._clear_dynamic
            )

            # Validate component if required
            if self.config.validate_on_load:
                validation_result = self._validate_component_metadata(metadata)
                if not validation_result.is_valid:
                    if self.config.strict_validation:
                        logger.error(
                            f"Component validation failed: {metadata.id} - {validation_result.errors}"
                        )
                        return False
                    else:
                        logger.warning(
                            f"Component validation warnings: {metadata.id} - {validation_result.warnings}"
                        )

            # Check filters
            if not self._passes_filters(metadata):
                logger.debug(f"Component filtered out: {metadata.id}")
                return False

            # Register component with full instantiation
            self.register_component(metadata)
            logger.debug(f"Registered component: {metadata.id}")

            return True

        except Exception as e:
            logger.error(f"Failed to load component from {metadata_file}: {e}")
            return False

    def register_component_metadata(self, metadata: ComponentMetadata):
        """
        Register component metadata in the registry.
        For testing purposes - stores metadata without instantiating the component.
        """
        # Cache metadata
        self._metadata_cache[metadata.id] = metadata

        # For metadata-only registration (tests), store the metadata directly
        # without instantiating the component
        self.components[metadata.id] = metadata

        # Initialize access tracking
        self._access_count[metadata.id] = 0

    def register_component(self, metadata: ComponentMetadata):
        """
        Register component with full instantiation in the registry.
        For production use - instantiates the actual component implementation.
        """
        from ...interfaces.component import Component

        # Cache metadata
        self._metadata_cache[metadata.id] = metadata

        # Create component implementation using the metadata's instantiate method
        implementation = metadata.instantiate()

        # Create proper component wrapper
        component = Component(metadata, implementation)

        # Register the component wrapper (not raw metadata)
        self.components[metadata.id] = component

        # Initialize access tracking
        self._access_count[metadata.id] = 0

    def get(self, component_id: str) -> Optional["Component"]:
        """
        Get component by ID.

        Args:
            component_id: Component identifier

        Returns:
            Component wrapper object

        Raises:
            KeyError: If component not found
        """
        if component_id not in self.components:
            raise KeyError(f"Component not found: {component_id}")

        # Track access
        self._access_count[component_id] = self._access_count.get(component_id, 0) + 1

        return self.components[component_id]

    def get_metadata(self, component_id: str) -> Optional[ComponentMetadata]:
        """
        Get component metadata by ID.

        Args:
            component_id: Component identifier

        Returns:
            Component metadata

        Raises:
            KeyError: If component not found
        """
        if component_id not in self.components:
            raise KeyError(f"Component not found: {component_id}")

        # Get from cache first
        if component_id in self._metadata_cache:
            return self._metadata_cache[component_id]

        # Get from component
        component = self.components[component_id]
        if hasattr(component, "metadata"):
            return component.metadata

        # If it's stored as metadata directly (testing mode)
        if isinstance(component, ComponentMetadata):
            return component

        return None

    def list_components(self) -> List[str]:
        """List all registered component IDs"""
        return list(self.components.keys())

    def search_components(
        self,
        capabilities: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        component_type: Optional[str] = None,
        name_pattern: Optional[str] = None,
    ) -> List[ComponentInterface]:
        """
        Search for components matching criteria.

        Args:
            capabilities: Required capabilities
            tags: Required tags
            component_type: Component type filter
            name_pattern: Name pattern to match

        Returns:
            List of matching components
        """
        results = []

        for component in self.components.values():
            metadata = component  # component is now ComponentMetadata directly

            # Check capabilities
            if capabilities:
                if not all(cap in metadata.capabilities for cap in capabilities):
                    continue

            # Check tags
            if tags:
                if not all(tag in metadata.tags for tag in tags):
                    continue

            # Check component type (using tags as component type categories)
            if component_type:
                if component_type not in metadata.tags:
                    continue

            # Check name pattern
            if name_pattern:
                import re

                if not re.search(name_pattern, metadata.name, re.IGNORECASE):
                    continue

            results.append(component)

        return results

    def get_components_by_capability(self, capability: str) -> List[ComponentMetadata]:
        """Get all components that provide a specific capability"""
        results = []
        for component_id, component in self.components.items():
            # Handle both ComponentMetadata (tests) and Component (production) objects
            if hasattr(component, "metadata"):
                # Production: Component object with metadata attribute
                capabilities = component.metadata.capabilities
                metadata = component.metadata
            else:
                # Tests: Raw ComponentMetadata object
                capabilities = component.capabilities
                metadata = component

            if capability in capabilities:
                results.append(metadata)

        return results

    def get_statistics(self) -> Dict[str, Any]:
        """Get registry statistics"""
        component_names = set()
        total_capabilities = set()

        for comp in self.components.values():
            # Handle both ComponentMetadata (tests) and Component (production) objects
            if hasattr(comp, "metadata"):
                # Production: Component object with metadata attribute
                component_names.add(comp.metadata.name)
                total_capabilities.update(comp.metadata.capabilities)
            else:
                # Tests: Raw ComponentMetadata object
                component_names.add(comp.name)
                total_capabilities.update(comp.capabilities)

        return {
            "total_components": len(self.components),
            "component_names": list(component_names),
            "total_capabilities": list(total_capabilities),
            "access_counts": self._access_count.copy(),
            "load_times": self._load_times.copy(),
            "registry_name": self.registry_name,
            "config": self.config.__dict__,
        }

    def _validate_component_metadata(
        self, metadata: ComponentMetadata
    ) -> ComponentValidationResult:
        """Validate component metadata"""
        errors = []
        warnings = []

        # Required fields validation
        if not metadata.id:
            errors.append("Component ID is required")
        if not metadata.name:
            errors.append("Component name is required")
        if not metadata.capabilities:
            warnings.append("Component has no capabilities defined")

        # Schema validation
        if not metadata.input_schema:
            warnings.append("No input schema defined")
        if not metadata.output_schema:
            warnings.append("No output schema defined")

        return ComponentValidationResult(
            is_valid=len(errors) == 0, errors=errors, warnings=warnings
        )

    def _passes_filters(self, metadata: ComponentMetadata) -> bool:
        """Check if component passes configured filters"""

        # Component type filters
        if self.config.allowed_component_types:
            if metadata.component_type not in self.config.allowed_component_types:
                return False

        if self.config.blocked_component_types:
            if metadata.component_type in self.config.blocked_component_types:
                return False

        # Required capabilities filter
        if self.config.required_capabilities:
            if not all(
                cap in metadata.capabilities
                for cap in self.config.required_capabilities
            ):
                return False

        return True

    def reload_components(self):
        """Reload all components from configured paths"""
        logger.info("Reloading all components")

        # Clear current components
        self.components.clear()
        self._metadata_cache.clear()
        self._access_count.clear()

        # Rediscover components
        self.discover_components()

    def export_registry(self, output_path: str):
        """Export registry metadata to file"""
        export_data = {
            "registry_name": self.registry_name,
            "config": self.config.__dict__,
            "components": {
                comp_id: comp.metadata.to_dict()
                for comp_id, comp in self.components.items()
            },
            "statistics": self.get_statistics(),
        }

        output_file = Path(output_path)
        with open(output_file, "w") as f:
            if output_file.suffix.lower() == ".yaml":
                yaml.dump(export_data, f, default_flow_style=False)
            else:
                json.dump(export_data, f, indent=2)

        logger.info(f"Registry exported to: {output_path}")
