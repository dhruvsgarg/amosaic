"""
Brand Concierge Component Loader

This module provides a bridge between the brand_concierge YAML component cards
and the new ComponentRegistry architecture. It reads the legacy YAML format
and registers components as ComponentMetadata objects.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, List
import logging

from amosaic.interfaces.component import ComponentMetadata
from amosaic.core.components import ComponentRegistry

logger = logging.getLogger(__name__)


class BrandConciergeComponentLoader:
    """
    Loads brand_concierge YAML component cards and registers them with ComponentRegistry.

    This bridges the gap between the old YAML card format and the new
    ComponentRegistry architecture.
    """

    def __init__(self, cards_directory: str):
        """
        Initialize the component loader.

        Args:
            cards_directory: Path to directory containing component YAML cards
        """
        self.cards_directory = Path(cards_directory)

    def load_components_from_cards(self, registry: ComponentRegistry) -> int:
        """
        Load all component cards from the cards directory and register them.

        Args:
            registry: ComponentRegistry to register components with

        Returns:
            Number of components successfully loaded
        """
        if not self.cards_directory.exists():
            logger.warning(f"Cards directory does not exist: {self.cards_directory}")
            return 0

        loaded_count = 0

        for card_file in self.cards_directory.glob("*.yaml"):
            try:
                if self._load_single_card(card_file, registry):
                    loaded_count += 1
            except Exception as e:
                logger.error(f"Failed to load component card {card_file}: {e}")

        logger.info(f"Loaded {loaded_count} components from {self.cards_directory}")
        return loaded_count

    def _load_single_card(self, card_file: Path, registry: ComponentRegistry) -> bool:
        """
        Load a single component card and register it.

        Args:
            card_file: Path to YAML card file
            registry: ComponentRegistry to register with

        Returns:
            True if successfully loaded, False otherwise
        """
        try:
            with open(card_file, "r") as f:
                card_data = yaml.safe_load(f)

            # Convert card format to ComponentMetadata format
            metadata = self._convert_card_to_metadata(card_data)

            # Use the metadata's instantiate method to create component instance
            try:
                # This will create a LegacyComponentAdapter that wraps the real component
                component_instance = metadata.instantiate()
                # Register the component instance directly
                registry.components[metadata.id] = component_instance
                logger.info(f"Created component adapter for: {metadata.id}")
            except Exception as e:
                logger.warning(f"Failed to create component adapter {metadata.id}: {e}")
                logger.info(f"Registering metadata only for {metadata.id}")
                # Fallback to registering just metadata
                registry.register_component_metadata(metadata)

            logger.debug(f"Loaded component: {metadata.id}")
            return True

        except Exception as e:
            logger.error(f"Error loading card {card_file}: {e}")
            return False

    def _convert_card_to_metadata(self, card_data: Dict[str, Any]) -> ComponentMetadata:
        """
        Convert brand_concierge card format to ComponentMetadata.

        Args:
            card_data: Raw YAML card data

        Returns:
            ComponentMetadata object
        """
        # Extract required fields
        component_id = card_data.get("id")
        if not component_id:
            raise ValueError("Component card missing required 'id' field")

        name = card_data.get("name", component_id)
        version = card_data.get("version", "1.0.0")
        capabilities = card_data.get("capabilities", [])

        # Handle schema fields - provide defaults if missing
        input_schema = card_data.get("input_schema", {"type": "object"})
        output_schema = card_data.get("output_schema", {"type": "object"})

        # Extract optional fields
        static_params = card_data.get("static_params", {})
        tags = card_data.get("tags", [])
        author = card_data.get("author", "unknown")
        description = card_data.get("description", "")

        # Add component_path to static_params if present
        if "component_path" in card_data:
            static_params["component_path"] = card_data["component_path"]

        metadata = ComponentMetadata(
            id=component_id,
            name=name,
            version=version,
            capabilities=capabilities,
            input_schema=input_schema,
            output_schema=output_schema,
            static_params=static_params,
            tags=tags,
            author=author,
            description=description,
        )

        # Set implementation_path from component_path for ComponentManager
        if "component_path" in static_params:
            metadata.implementation_path = static_params["component_path"]

        return metadata


def create_registry_with_brand_components(config_path: str) -> ComponentRegistry:
    """
    Create a ComponentRegistry and load all brand_concierge components.

    This is a convenience function that handles the complete setup.

    Args:
        config_path: Path to registry configuration YAML

    Returns:
        ComponentRegistry with all brand components loaded
    """
    # Load the registry from config
    registry = ComponentRegistry.from_config_file(config_path)

    # Load the config to get the cards directory
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    cards_dir = config.get("card_directory", "workload/brand_concierge/cards")

    # Load components from cards
    loader = BrandConciergeComponentLoader(cards_dir)
    component_count = loader.load_components_from_cards(registry)

    logger.info(f"Created registry with {component_count} brand_concierge components")
    return registry
