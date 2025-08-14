"""
Registry Configuration Manager

Provides configuration-driven component registry management,
including discovery, loading, and validation of components
based on configuration files.
"""

from typing import Dict, Any, List, Optional, Set, Union
from pathlib import Path
from dataclasses import dataclass, field
import logging
from ..core.component_manager import ComponentManager, ComponentLoadConfig
from ..core.validation_engine import ValidationEngine
from ..interfaces.config import ConfigManager, ConfigValidationResult
from .schemas import SchemaValidator
from .loaders import ConfigLoaderFactory

logger = logging.getLogger(__name__)


@dataclass
class ComponentDiscoveryConfig:
    """Configuration for component discovery"""

    enabled: bool = True
    paths: List[str] = field(default_factory=list)
    patterns: List[str] = field(default_factory=lambda: ["*.yaml", "*.yml"])
    recursive: bool = True
    auto_reload: bool = False
    exclude_patterns: List[str] = field(default_factory=list)

    def add_path(self, path: str):
        """Add a discovery path"""
        if path not in self.paths:
            self.paths.append(path)

    def add_pattern(self, pattern: str):
        """Add a file pattern"""
        if pattern not in self.patterns:
            self.patterns.append(pattern)

    def add_exclude_pattern(self, pattern: str):
        """Add an exclude pattern"""
        if pattern not in self.exclude_patterns:
            self.exclude_patterns.append(pattern)


@dataclass
class RegistryValidationConfig:
    """Configuration for registry validation"""

    strict: bool = False
    on_load: bool = True
    schema_validation: bool = True
    fail_on_invalid: bool = False

    def to_component_load_config(self) -> ComponentLoadConfig:
        """Convert to ComponentLoadConfig"""
        return ComponentLoadConfig(
            validate_on_load=self.on_load,
            cache_components=True,  # Default to caching
            auto_reload=False,  # Will be set by discovery config
        )


@dataclass
class RegistryCachingConfig:
    """Configuration for registry caching"""

    enabled: bool = True
    ttl: Optional[float] = None  # Time to live in seconds, None = no expiration
    max_size: Optional[int] = None  # Maximum cache size, None = unlimited

    def is_expired(self, timestamp: float) -> bool:
        """Check if a cache entry is expired"""
        if self.ttl is None:
            return False

        import time

        return time.time() - timestamp > self.ttl


class RegistryConfigManager:
    """
    Configuration-driven registry manager.

    Manages component registries based on configuration files,
    providing automatic discovery, loading, and validation
    of components.
    """

    def __init__(self, config_manager: Optional[ConfigManager] = None):
        """
        Initialize registry config manager.

        Args:
            config_manager: Configuration manager to use
        """
        self.config_manager = config_manager or ConfigManager()
        self.validation_engine = ValidationEngine()
        self.component_managers: Dict[str, ComponentManager] = {}
        self.registry_configs: Dict[str, Dict[str, Any]] = {}

        # Register default loaders
        self._register_default_loaders()

    def _register_default_loaders(self):
        """Register default configuration loaders"""
        yaml_loader = ConfigLoaderFactory.create_loader("yaml")
        json_loader = ConfigLoaderFactory.create_loader("json")

        self.config_manager.register_loader(yaml_loader)
        self.config_manager.register_loader(json_loader)

    def load_registry_config(
        self, config_source: Union[str, Path, Dict[str, Any]]
    ) -> str:
        """
        Load registry configuration from source.

        Args:
            config_source: Path to config file or config dictionary

        Returns:
            Registry name/ID

        Raises:
            ConfigurationError: If loading or validation fails
        """

        # Load configuration
        config, validation_result = self.config_manager.load_and_validate(
            config_source, "registry"
        )

        if not validation_result.is_valid:
            error_msg = (
                f"Registry configuration validation failed: {validation_result.errors}"
            )
            logger.error(error_msg)
            raise ValueError(error_msg)

        # Additional schema validation
        schema_errors = SchemaValidator.validate_registry_config(config)
        if schema_errors:
            error_msg = f"Registry schema validation failed: {schema_errors}"
            logger.error(error_msg)
            raise ValueError(error_msg)

        registry_name = config.get("name", "default")

        # Store configuration
        self.registry_configs[registry_name] = config

        # Create component manager
        component_manager = self._create_component_manager(config)
        self.component_managers[registry_name] = component_manager

        # Perform component discovery if enabled
        if config.get("discovery", {}).get("enabled", True):
            self._discover_components(registry_name, config)

        # Load explicit component definitions
        if "components" in config:
            self._load_explicit_components(registry_name, config["components"])

        logger.info(f"Loaded registry configuration: {registry_name}")
        return registry_name

    def _create_component_manager(self, config: Dict[str, Any]) -> ComponentManager:
        """Create component manager from configuration"""

        # Extract validation config
        validation_config = config.get("validation", {})
        reg_validation = RegistryValidationConfig(
            strict=validation_config.get("strict", False),
            on_load=validation_config.get("on_load", True),
            schema_validation=validation_config.get("schema_validation", True),
            fail_on_invalid=validation_config.get("fail_on_invalid", False),
        )

        # Extract discovery config for auto-reload setting
        discovery_config = config.get("discovery", {})
        auto_reload = discovery_config.get("auto_reload", False)

        # Create component load config
        load_config = reg_validation.to_component_load_config()
        load_config.auto_reload = auto_reload

        # Extract caching config
        caching_config = config.get("caching", {})
        load_config.cache_components = caching_config.get("enabled", True)

        return ComponentManager(load_config)

    def _discover_components(self, registry_name: str, config: Dict[str, Any]):
        """Discover components based on configuration"""

        discovery_config = config.get("discovery", {})
        if not discovery_config.get("enabled", True):
            return

        # Extract discovery settings
        disc_config = ComponentDiscoveryConfig(
            enabled=discovery_config.get("enabled", True),
            paths=discovery_config.get("paths", []),
            patterns=discovery_config.get("patterns", ["*.yaml", "*.yml"]),
            recursive=discovery_config.get("recursive", True),
            auto_reload=discovery_config.get("auto_reload", False),
            exclude_patterns=discovery_config.get("exclude_patterns", []),
        )

        if not disc_config.paths:
            logger.warning(
                f"No discovery paths specified for registry: {registry_name}"
            )
            return

        component_manager = self.component_managers[registry_name]
        discovered_count = 0

        for path_str in disc_config.paths:
            path = Path(path_str).expanduser().resolve()

            if not path.exists():
                logger.warning(f"Discovery path does not exist: {path}")
                continue

            try:
                # Use component discovery from core module
                from ..core.component_manager import ComponentDiscovery

                component_files = ComponentDiscovery.find_component_files(
                    path, disc_config.patterns, disc_config.recursive
                )

                # Filter out excluded patterns
                if disc_config.exclude_patterns:
                    component_files = self._filter_excluded_files(
                        component_files, disc_config.exclude_patterns
                    )

                # Load components
                for file_path in component_files:
                    try:
                        component = component_manager.load_component(file_path)
                        discovered_count += 1
                        logger.debug(
                            f"Discovered component: {component.get_id()} from {file_path}"
                        )
                    except Exception as e:
                        logger.error(f"Failed to load component from {file_path}: {e}")

                        # Check if we should fail on invalid components
                        validation_config = config.get("validation", {})
                        if validation_config.get("fail_on_invalid", False):
                            raise

            except Exception as e:
                logger.error(f"Failed to discover components in {path}: {e}")
                raise

        logger.info(
            f"Discovered {discovered_count} components for registry: {registry_name}"
        )

    def _filter_excluded_files(
        self, files: List[Path], exclude_patterns: List[str]
    ) -> List[Path]:
        """Filter out files matching exclude patterns"""
        import fnmatch

        filtered_files = []

        for file_path in files:
            excluded = False

            for pattern in exclude_patterns:
                if fnmatch.fnmatch(str(file_path), pattern) or fnmatch.fnmatch(
                    file_path.name, pattern
                ):
                    excluded = True
                    break

            if not excluded:
                filtered_files.append(file_path)

        return filtered_files

    def _load_explicit_components(
        self, registry_name: str, components_config: Dict[str, Any]
    ):
        """Load explicitly defined components"""

        component_manager = self.component_managers[registry_name]
        loaded_count = 0

        for comp_id, comp_def in components_config.items():
            try:
                if isinstance(comp_def, str):
                    # Component definition is a file path
                    component = component_manager.load_component(comp_def)
                elif isinstance(comp_def, dict):
                    # Inline component definition
                    # Validate the component definition
                    schema_errors = SchemaValidator.validate_component_config(comp_def)
                    if schema_errors:
                        logger.error(
                            f"Component {comp_id} validation failed: {schema_errors}"
                        )
                        continue

                    component = component_manager.load_component(comp_def)
                else:
                    logger.error(
                        f"Invalid component definition for {comp_id}: {type(comp_def)}"
                    )
                    continue

                loaded_count += 1
                logger.debug(f"Loaded explicit component: {component.get_id()}")

            except Exception as e:
                logger.error(f"Failed to load explicit component {comp_id}: {e}")

                # Check if we should fail on invalid components
                config = self.registry_configs[registry_name]
                validation_config = config.get("validation", {})
                if validation_config.get("fail_on_invalid", False):
                    raise

        logger.info(
            f"Loaded {loaded_count} explicit components for registry: {registry_name}"
        )

    def get_registry(self, registry_name: str) -> Optional[ComponentManager]:
        """Get component manager for a registry"""
        return self.component_managers.get(registry_name)

    def list_registries(self) -> List[str]:
        """List all loaded registry names"""
        return list(self.component_managers.keys())

    def get_registry_config(self, registry_name: str) -> Optional[Dict[str, Any]]:
        """Get configuration for a registry"""
        return self.registry_configs.get(registry_name)

    def reload_registry(self, registry_name: str):
        """Reload a registry from its configuration"""

        if registry_name not in self.registry_configs:
            raise ValueError(f"Registry not found: {registry_name}")

        config = self.registry_configs[registry_name]

        # Clear existing component manager
        if registry_name in self.component_managers:
            self.component_managers[registry_name].clear_cache()
            del self.component_managers[registry_name]

        # Recreate component manager
        component_manager = self._create_component_manager(config)
        self.component_managers[registry_name] = component_manager

        # Rediscover components
        if config.get("discovery", {}).get("enabled", True):
            self._discover_components(registry_name, config)

        # Reload explicit components
        if "components" in config:
            self._load_explicit_components(registry_name, config["components"])

        logger.info(f"Reloaded registry: {registry_name}")

    def validate_registry(self, registry_name: str) -> Dict[str, Any]:
        """
        Validate all components in a registry.

        Args:
            registry_name: Name of registry to validate

        Returns:
            Validation summary with results for each component
        """

        if registry_name not in self.component_managers:
            raise ValueError(f"Registry not found: {registry_name}")

        component_manager = self.component_managers[registry_name]

        # Get all components
        component_ids = component_manager.list_components()
        validation_results = {}

        for comp_id in component_ids:
            component = component_manager.get_component(comp_id)
            if component:
                result = self.validation_engine.validate_component(component)
                validation_results[comp_id] = result

        # Generate summary
        summary = self.validation_engine.get_validation_summary(validation_results)

        logger.info(f"Validated registry {registry_name}: {summary}")
        return {
            "registry": registry_name,
            "summary": summary,
            "results": validation_results,
        }

    def get_registry_statistics(self, registry_name: str) -> Dict[str, Any]:
        """Get statistics for a registry"""

        if registry_name not in self.component_managers:
            raise ValueError(f"Registry not found: {registry_name}")

        component_manager = self.component_managers[registry_name]
        config = self.registry_configs[registry_name]

        stats = component_manager.get_component_statistics()

        # Add registry-specific information
        stats.update(
            {
                "registry_name": registry_name,
                "registry_version": config.get("version", "unknown"),
                "discovery_enabled": config.get("discovery", {}).get("enabled", False),
                "discovery_paths": config.get("discovery", {}).get("paths", []),
                "validation_strict": config.get("validation", {}).get("strict", False),
                "caching_enabled": config.get("caching", {}).get("enabled", True),
            }
        )

        return stats

    def search_components(
        self,
        query: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        registries: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for components across registries.

        Args:
            query: Text query to match against component names/descriptions
            capabilities: Required capabilities
            tags: Required tags
            registries: Specific registries to search (None = all)

        Returns:
            List of matching components with metadata
        """

        if registries is None:
            registries = self.list_registries()

        results = []

        for registry_name in registries:
            if registry_name not in self.component_managers:
                continue

            component_manager = self.component_managers[registry_name]

            # Get all components in this registry
            for comp_id in component_manager.list_components():
                component = component_manager.get_component(comp_id)
                if not component:
                    continue

                metadata = component.metadata

                # Apply filters
                if capabilities:
                    if not all(cap in metadata.capabilities for cap in capabilities):
                        continue

                if tags:
                    if not all(tag in metadata.tags for tag in tags):
                        continue

                if query:
                    # Simple text search in name and description
                    search_text = f"{metadata.name} {metadata.description}".lower()
                    if query.lower() not in search_text:
                        continue

                # Add to results
                results.append(
                    {
                        "registry": registry_name,
                        "component_id": comp_id,
                        "name": metadata.name,
                        "version": metadata.version,
                        "capabilities": metadata.capabilities,
                        "tags": metadata.tags,
                        "description": metadata.description,
                        "author": metadata.author,
                    }
                )

        return results
