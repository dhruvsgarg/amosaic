"""
Configuration generation logic for agent search.
"""

import itertools
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import AgentConfig, ComponentMapping

logger = logging.getLogger(__name__)


class ConfigurationGenerator:
    """Generates agent configurations based on available components"""

    def __init__(self, registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping

    def generate_all_configurations(
        self,
        target_brand: Optional[str] = None,
        exclude_target_brand_components: bool = True,
        pipeline_types: Optional[List[str]] = None,
    ) -> List[AgentConfig]:
        """Generate all possible component combinations"""
        if pipeline_types is None:
            # When components are pre-decided, only manual pipeline makes sense
            # Random and heuristics pipelines ignore the specific component IDs
            pipeline_types = ["manual"]

        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        configurations = []

        # Create ordered list of capabilities and their components
        capabilities = self.component_mapping.required_capabilities
        capability_components = [components_by_capability[cap] for cap in capabilities]

        for combo in itertools.product(*capability_components):
            # Build components dictionary mapping roles to component IDs
            components_dict = {}
            for i, capability in enumerate(capabilities):
                role = self.component_mapping.get_role_for_capability(capability)
                component_id = combo[i]
                components_dict[role] = component_id

            for pipeline_type in pipeline_types:
                config = AgentConfig(
                    pipeline_type=pipeline_type,
                    brand=target_brand or "unknown",
                    components=components_dict,
                    search_strategy="exhaustive_search",
                )
                configurations.append(config)

        return configurations

    def generate_similarity_based_configurations(
        self,
        similar_brands: List[Tuple[str, float]],
        component_selector,
        target_brand: Optional[str] = None,
    ) -> List[AgentConfig]:
        """Generate configurations based on similarity to existing brands"""
        configurations = []

        for brand, similarity_score in similar_brands:
            # Use component selector to choose optimal components for this brand
            components_dict = component_selector.select_components_for_brand(
                brand, self.registry, self.component_mapping.required_capabilities
            )

            config = AgentConfig(
                pipeline_type="manual",
                brand=target_brand or brand,
                components=components_dict,
                search_strategy="enhanced_similarity",
                similarity_score=round(similarity_score, 2),
            )
            configurations.append(config)

        return configurations

    def _group_components_by_capability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Dict[str, List[str]]:
        """Group components by capability with optional brand filtering"""
        components_by_capability = {}
        for capability in self.component_mapping.required_capabilities:
            available_components = []
            for comp in self.registry.components:
                if capability not in comp.capabilities:
                    continue

                # Filter out target brand components if requested
                if (
                    exclude_target_brand_components
                    and target_brand
                    and hasattr(comp, "brand")
                    and comp.brand == target_brand
                ):
                    continue

                available_components.append(comp.id)

            components_by_capability[capability] = available_components
        return components_by_capability

    def calculate_total_combinations(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> int:
        """Calculate total possible combinations from components by capability"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        if not components_by_capability:
            return 0

        total = 1
        for capability, components in components_by_capability.items():
            total *= len(components)

        return total

    def validate_capabilities_availability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Validate that all required capabilities have available components"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        missing_capabilities = []
        for capability in self.component_mapping.required_capabilities:
            available_components = components_by_capability.get(capability, [])
            if not available_components:
                missing_capabilities.append(capability)

        if missing_capabilities:
            filter_desc = (
                f" (excluding target brand '{target_brand}' components)"
                if exclude_target_brand_components and target_brand
                else ""
            )
            raise ValueError(
                f"No components available for required capabilities: {missing_capabilities}{filter_desc}. "
                f"Please ensure components with these capabilities are available in the registry."
            )
