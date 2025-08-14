"""
Brand Concierge Data Utilities

Workload-specific utilities for data extraction and transformation
in the brand concierge use case.
"""

from typing import Dict, List, Any
from .constants import (
    PipelineStateKeys,
    PipelineResultKeys,
    GroundTruthKeys,
    DeprecatedKeys,
)

# Import generic utilities from core
try:
    from src.amosaic.core.data_utils import (
        PipelineDataExtractor as CorePipelineDataExtractor,
    )
except ImportError:
    # Fallback if core utils not available
    CorePipelineDataExtractor = None


class BrandConciergePipelineDataExtractor:
    """Brand concierge specific data extraction utilities"""

    @staticmethod
    def extract_products(
        data: Dict[str, Any], is_ground_truth: bool = False
    ) -> List[str]:
        """
        Extract product list from data using brand concierge specific key lookup.

        Args:
            data: Data dictionary (pipeline result or ground truth)
            is_ground_truth: Whether this is ground truth data

        Returns:
            List of product names (raw, not processed)
        """
        if not isinstance(data, dict):
            return []

        # For pipeline results, first extract the final state
        if not is_ground_truth and CorePipelineDataExtractor:
            inner_state = CorePipelineDataExtractor.extract_final_state(data)
        else:
            inner_state = data

        # Define key priority order for brand concierge
        if is_ground_truth:
            key_priority = [GroundTruthKeys.PRODUCTS]  # Ground truth uses 'items'
        else:
            key_priority = [
                PipelineStateKeys.PRODUCTS,  # Standard key
                DeprecatedKeys.RETRIEVED_PRODUCTS,  # Legacy key
                DeprecatedKeys.RECOMMENDATIONS,  # Legacy key
                DeprecatedKeys.PRODUCT_RESULTS,  # Legacy key
            ]

        # Try each key in priority order
        for key in key_priority:
            if key in inner_state and isinstance(inner_state[key], list):
                return inner_state[key]

        # Fallback: try top-level keys for backward compatibility
        if not is_ground_truth:
            for key in key_priority:
                if key in data and isinstance(data[key], list):
                    return data[key]

        return []

    @staticmethod
    def extract_entities(state: Dict[str, Any]) -> List[Any]:
        """
        Extract entities from pipeline state using brand concierge key lookup.

        Args:
            state: Pipeline execution state

        Returns:
            List of entities
        """
        if not isinstance(state, dict):
            return []

        # Try standard key first
        if PipelineStateKeys.ENTITIES in state:
            entities = state[PipelineStateKeys.ENTITIES]
            return entities if isinstance(entities, list) else []

        # Fallback to legacy key
        if DeprecatedKeys.NAMED_ENTITIES in state:
            entities = state[DeprecatedKeys.NAMED_ENTITIES]
            return entities if isinstance(entities, list) else []

        return []

    @staticmethod
    def extract_intent(state: Dict[str, Any]) -> Any:
        """
        Extract intent from pipeline state.

        Args:
            state: Pipeline execution state

        Returns:
            Intent value (usually int or string)
        """
        if not isinstance(state, dict):
            return None

        return state.get(PipelineStateKeys.INTENT)

    @staticmethod
    def extract_user_input(state: Dict[str, Any]) -> str:
        """
        Extract user input from pipeline state.

        Args:
            state: Pipeline execution state

        Returns:
            User input string
        """
        if not isinstance(state, dict):
            return ""

        return state.get(PipelineStateKeys.USER_INPUT, "")

    @staticmethod
    def is_ground_truth_data(data: Dict[str, Any]) -> bool:
        """
        Determine if data is ground truth format for brand concierge.

        Args:
            data: Data dictionary

        Returns:
            True if this appears to be ground truth data
        """
        return (
            isinstance(data, dict)
            and GroundTruthKeys.INTENT in data
            and GroundTruthKeys.PRODUCTS in data
        )


class BrandConciergeStateNormalizer:
    """Utility for normalizing pipeline state to use brand concierge standardized keys"""

    @staticmethod
    def normalize_component_output(state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize component output state to use standardized keys.

        Args:
            state: Component output state

        Returns:
            Normalized state with standardized keys
        """
        if not isinstance(state, dict):
            return {}

        normalized = state.copy()

        # Normalize entity keys
        if (
            DeprecatedKeys.NAMED_ENTITIES in normalized
            and PipelineStateKeys.ENTITIES not in normalized
        ):
            normalized[PipelineStateKeys.ENTITIES] = normalized[
                DeprecatedKeys.NAMED_ENTITIES
            ]
            # Keep the old key for backward compatibility during transition

        # Normalize product keys
        for old_key in [
            DeprecatedKeys.RETRIEVED_PRODUCTS,
            DeprecatedKeys.RECOMMENDATIONS,
            DeprecatedKeys.PRODUCT_RESULTS,
        ]:
            if old_key in normalized and PipelineStateKeys.PRODUCTS not in normalized:
                normalized[PipelineStateKeys.PRODUCTS] = normalized[old_key]
                # Keep the old key for backward compatibility during transition
                break

        return normalized
