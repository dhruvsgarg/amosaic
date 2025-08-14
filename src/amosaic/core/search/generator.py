"""
AMosaic Core Configuration Generator

This module provides enhanced configuration generation functionality, consolidating
and improving the original generator.py with better modularity and extensibility.

Key Improvements:
- Clean separation of concerns
- Enhanced filtering and constraint handling
- Better integration with core component system
- Configurable generation strategies
- Comprehensive validation
"""

import itertools
import logging
import time
from typing import List, Dict, Any, Optional, Tuple, Set, Callable

# Import core interfaces
from .interfaces import AgentConfig, ComponentMapping
from ..monitoring import get_logger
from ..components import ComponentRegistry

logger = get_logger(__name__)


class GenerationConfig:
    """Configuration for the configuration generator"""

    def __init__(
        self,
        default_pipeline_types: List[str] = None,
        enable_validation: bool = True,
        enable_filtering: bool = True,
        max_combinations: Optional[int] = None,
        enable_optimization: bool = True,
        enable_caching: bool = True,
    ):
        self.default_pipeline_types = default_pipeline_types or ["manual"]
        self.enable_validation = enable_validation
        self.enable_filtering = enable_filtering
        self.max_combinations = max_combinations
        self.enable_optimization = enable_optimization
        self.enable_caching = enable_caching


class ConfigurationGenerator:
    """
    Enhanced configuration generator for agent search.

    This class provides comprehensive generation of agent configurations based on
    available components, with improved filtering, validation, and extensibility.

    Key Features:
    - Multiple generation strategies
    - Advanced filtering and constraint handling
    - Configuration validation
    - Performance optimization
    - Integration with core component system
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: Optional[GenerationConfig] = None,
    ):
        """
        Initialize the configuration generator.

        Args:
            registry: Component registry for accessing available components
            component_mapping: Capability to role mapping configuration
            config: Generator configuration
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.config = config or GenerationConfig()

        # Generation cache
        self._generation_cache = {} if self.config.enable_caching else None

        # Validation functions
        self._validation_functions = []
        self._filter_functions = []

    def register_validation_function(self, func: Callable[[AgentConfig], bool]):
        """Register a custom validation function"""
        self._validation_functions.append(func)
        logger.debug(f"Registered validation function: {func.__name__}")

    def register_filter_function(self, func: Callable[[Dict[str, str]], bool]):
        """Register a custom filter function for component combinations"""
        self._filter_functions.append(func)
        logger.debug(f"Registered filter function: {func.__name__}")

    def generate_all_configurations(
        self,
        target_brand: Optional[str] = None,
        exclude_target_brand_components: bool = True,
        pipeline_types: Optional[List[str]] = None,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> List[AgentConfig]:
        """
        Generate all possible component combinations.

        Args:
            target_brand: Target brand for generation
            exclude_target_brand_components: Whether to exclude target brand components
            pipeline_types: List of pipeline types to generate for
            constraints: Additional constraints for generation

        Returns:
            List of generated configurations
        """
        if pipeline_types is None:
            pipeline_types = self.config.default_pipeline_types

        # Check cache if enabled
        cache_key = None
        if self._generation_cache is not None:
            cache_key = self._create_cache_key(
                target_brand,
                exclude_target_brand_components,
                pipeline_types,
                constraints,
            )
            if cache_key in self._generation_cache:
                logger.debug("Using cached configuration generation")
                return self._generation_cache[cache_key]

        logger.info(f"Generating configurations for pipeline types: {pipeline_types}")
        start_time = time.time()

        try:
            # Group components by capability
            components_by_capability = self._group_components_by_capability(
                exclude_target_brand_components, target_brand, constraints
            )

            # Generate configurations
            configurations = self._generate_configurations(
                components_by_capability, pipeline_types, constraints
            )

            # Apply validation if enabled
            if self.config.enable_validation:
                configurations = self._validate_configurations(configurations)

            # Apply optimization if enabled
            if self.config.enable_optimization:
                configurations = self._optimize_configurations(configurations)

            generation_time = time.time() - start_time
            logger.info(
                f"Generated {len(configurations)} configurations in {generation_time:.2f}s"
            )

            # Cache result if enabled
            if self._generation_cache is not None and cache_key is not None:
                self._generation_cache[cache_key] = configurations

            return configurations

        except Exception as e:
            generation_time = time.time() - start_time
            logger.error(
                f"Configuration generation failed after {generation_time:.2f}s: {str(e)}"
            )
            raise

    def _group_components_by_capability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, List[str]]:
        """Group available components by their capabilities"""

        components_by_capability = {}

        for capability in self.component_mapping.required_capabilities:
            # Get components for this capability from registry
            capability_components = self.registry.get_components_by_capability(
                capability
            )

            # Extract component IDs from ComponentMetadata objects
            component_ids = [comp.id for comp in capability_components]

            # Apply brand filtering
            if exclude_target_brand_components and target_brand:
                component_ids = self._filter_brand_components(
                    component_ids, target_brand, exclude=True
                )

            # Apply custom filters
            if self.config.enable_filtering:
                component_ids = self._apply_component_filters(component_ids, capability)

            # Apply constraint-based filtering
            if constraints:
                component_ids = self._apply_constraint_filters(
                    component_ids, capability, constraints
                )

            components_by_capability[capability] = component_ids
            logger.debug(f"Capability '{capability}': {len(component_ids)} components")

        return components_by_capability

    def _filter_brand_components(
        self,
        component_ids: List[str],
        target_brand: str,
        exclude: bool = True,
    ) -> List[str]:
        """Filter components based on brand"""

        filtered_ids = []
        for component_id in component_ids:
            # Get component metadata
            component_metadata = self.registry.get_metadata(component_id)
            if component_metadata is None:
                continue

            # Check if component is brand-specific
            is_brand_component = self._is_brand_component(
                component_metadata, target_brand
            )

            if exclude and not is_brand_component:
                filtered_ids.append(component_id)
            elif not exclude and is_brand_component:
                filtered_ids.append(component_id)

        return filtered_ids

    def _is_brand_component(self, component_metadata, target_brand: str) -> bool:
        """Check if a component is specific to a brand"""
        # Check component name, tags, or other metadata for brand indicators
        brand_indicators = [target_brand.lower(), f"{target_brand.lower()}_"]

        component_name = component_metadata.name.lower()
        component_tags = [tag.lower() for tag in component_metadata.tags]

        for indicator in brand_indicators:
            if indicator in component_name or any(
                indicator in tag for tag in component_tags
            ):
                return True

        return False

    def _apply_component_filters(
        self,
        component_ids: List[str],
        capability: str,
    ) -> List[str]:
        """Apply custom component filters"""

        filtered_ids = []
        for component_id in component_ids:
            component_metadata = self.registry.get(component_id)
            if component_metadata is None:
                continue

            # Apply all registered filter functions
            include_component = True
            for filter_func in self._filter_functions:
                try:
                    if not filter_func(
                        {
                            "component_id": component_id,
                            "capability": capability,
                            "metadata": component_metadata,
                        }
                    ):
                        include_component = False
                        break
                except Exception as e:
                    logger.warning(f"Filter function failed for {component_id}: {e}")
                    include_component = False
                    break

            if include_component:
                filtered_ids.append(component_id)

        return filtered_ids

    def _apply_constraint_filters(
        self,
        component_ids: List[str],
        capability: str,
        constraints: Dict[str, Any],
    ) -> List[str]:
        """Apply constraint-based filters"""

        # Handle version constraints
        if "min_version" in constraints or "max_version" in constraints:
            component_ids = self._filter_by_version(component_ids, constraints)

        # Handle performance constraints
        if "min_performance" in constraints:
            component_ids = self._filter_by_performance(component_ids, constraints)

        # Handle tag constraints
        if "required_tags" in constraints:
            component_ids = self._filter_by_tags(
                component_ids, constraints["required_tags"]
            )

        # Handle excluded components
        if "excluded_components" in constraints:
            excluded = set(constraints["excluded_components"])
            component_ids = [cid for cid in component_ids if cid not in excluded]

        return component_ids

    def _filter_by_version(
        self,
        component_ids: List[str],
        constraints: Dict[str, Any],
    ) -> List[str]:
        """Filter components by version constraints"""
        # TODO: Implement version filtering
        return component_ids

    def _filter_by_performance(
        self,
        component_ids: List[str],
        constraints: Dict[str, Any],
    ) -> List[str]:
        """Filter components by performance constraints"""
        # TODO: Implement performance filtering
        return component_ids

    def _filter_by_tags(
        self,
        component_ids: List[str],
        required_tags: List[str],
    ) -> List[str]:
        """Filter components by required tags"""

        filtered_ids = []
        for component_id in component_ids:
            component_metadata = self.registry.get(component_id)
            if component_metadata is None:
                continue

            component_tags = set(component_metadata.tags)
            required_tags_set = set(required_tags)

            if required_tags_set.issubset(component_tags):
                filtered_ids.append(component_id)

        return filtered_ids

    def _generate_configurations(
        self,
        components_by_capability: Dict[str, List[str]],
        pipeline_types: List[str],
        constraints: Optional[Dict[str, Any]] = None,
    ) -> List[AgentConfig]:
        """Generate configurations from component combinations"""

        configurations = []

        # Create ordered list of capabilities and their components
        capabilities = self.component_mapping.required_capabilities
        capability_components = [components_by_capability[cap] for cap in capabilities]

        # Check if we have components for all capabilities
        if any(not components for components in capability_components):
            logger.warning("Some capabilities have no available components")
            return []

        # Calculate total combinations
        total_combinations = 1
        for components in capability_components:
            total_combinations *= len(components)

        # Apply max combinations limit
        if (
            self.config.max_combinations
            and total_combinations > self.config.max_combinations
        ):
            logger.warning(
                f"Total combinations ({total_combinations}) exceeds limit "
                f"({self.config.max_combinations}). Consider adding constraints."
            )
            return []

        logger.info(f"Generating {total_combinations} component combinations")

        # Generate all combinations
        for combo in itertools.product(*capability_components):
            # Build components dictionary mapping roles to component IDs
            components_dict = {}
            for i, capability in enumerate(capabilities):
                role = self.component_mapping.get_role_for_capability(capability)
                component_id = combo[i]
                components_dict[role] = component_id

            # Apply combination filters
            if self.config.enable_filtering and not self._validate_combination(
                components_dict
            ):
                continue

            # Create configurations for each pipeline type
            for pipeline_type in pipeline_types:
                config = AgentConfig(
                    pipeline_type=pipeline_type,
                    components=components_dict,
                    brand=constraints.get("target_brand") if constraints else None,
                    search_strategy="generated",  # Will be updated by search strategy
                )
                configurations.append(config)

        return configurations

    def _validate_combination(self, components_dict: Dict[str, str]) -> bool:
        """Validate a component combination"""

        # Apply all registered filter functions
        for filter_func in self._filter_functions:
            try:
                if not filter_func(components_dict):
                    return False
            except Exception as e:
                logger.warning(f"Combination validation failed: {e}")
                return False

        return True

    def _validate_configurations(
        self, configurations: List[AgentConfig]
    ) -> List[AgentConfig]:
        """Validate generated configurations"""

        if not self._validation_functions:
            return configurations

        validated_configs = []
        for config in configurations:
            is_valid = True

            for validation_func in self._validation_functions:
                try:
                    if not validation_func(config):
                        is_valid = False
                        break
                except Exception as e:
                    logger.warning(
                        f"Configuration validation failed for {config.id}: {e}"
                    )
                    is_valid = False
                    break

            if is_valid:
                validated_configs.append(config)

        logger.info(
            f"Validated {len(validated_configs)}/{len(configurations)} configurations"
        )
        return validated_configs

    def _optimize_configurations(
        self, configurations: List[AgentConfig]
    ) -> List[AgentConfig]:
        """Optimize configuration list"""

        # Remove duplicate configurations
        unique_configs = self._remove_duplicates(configurations)

        # Sort by some criteria (e.g., estimated performance)
        # TODO: Implement intelligent sorting

        return unique_configs

    def _remove_duplicates(
        self, configurations: List[AgentConfig]
    ) -> List[AgentConfig]:
        """Remove duplicate configurations"""

        seen_signatures = set()
        unique_configs = []

        for config in configurations:
            signature = self._create_config_signature(config)
            if signature not in seen_signatures:
                seen_signatures.add(signature)
                unique_configs.append(config)

        if len(unique_configs) < len(configurations):
            logger.info(
                f"Removed {len(configurations) - len(unique_configs)} duplicate configurations"
            )

        return unique_configs

    def _create_config_signature(self, config: AgentConfig) -> str:
        """Create a signature for configuration deduplication"""

        # Create a deterministic signature based on configuration
        signature_parts = [
            config.pipeline_type,
            config.brand or "none",
        ]

        # Add sorted component mappings
        if config.components:
            component_parts = [f"{k}:{v}" for k, v in sorted(config.components.items())]
            signature_parts.extend(component_parts)

        return "|".join(signature_parts)

    def _create_cache_key(
        self,
        target_brand: Optional[str],
        exclude_target_brand_components: bool,
        pipeline_types: List[str],
        constraints: Optional[Dict[str, Any]],
    ) -> str:
        """Create a cache key for generation results"""
        import hashlib

        # Create a deterministic hash based on parameters
        key_data = f"{target_brand}_{exclude_target_brand_components}_{pipeline_types}_{constraints}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def get_generation_statistics(self) -> Dict[str, Any]:
        """Get generator statistics"""

        cache_size = len(self._generation_cache) if self._generation_cache else 0

        return {
            "cache_enabled": self.config.enable_caching,
            "cache_size": cache_size,
            "validation_functions": len(self._validation_functions),
            "filter_functions": len(self._filter_functions),
            "max_combinations_limit": self.config.max_combinations,
            "optimization_enabled": self.config.enable_optimization,
        }
