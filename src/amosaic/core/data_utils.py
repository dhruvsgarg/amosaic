"""
AMosaic Core Data Utilities

Generic utilities for pipeline data access. Workload-specific utilities
should be implemented in their respective workload directories.
"""

from typing import Dict, Any, Optional


class PipelineDataExtractor:
    """Generic utility class for extracting data from pipeline results"""

    @staticmethod
    def extract_final_state(result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract the final execution state from a pipeline result.

        Handles the nested structure: result -> final_state -> final_state (if exists)

        Args:
            result: Pipeline execution result dictionary

        Returns:
            The inner execution state dictionary
        """
        if not isinstance(result, dict):
            return {}

        # Navigate through nested final_state structures
        final_state_key = "final_state"
        if final_state_key not in result:
            return result

        final_state = result[final_state_key]

        # Handle PipelineResult object or nested dict
        if hasattr(final_state, "final_state"):
            return final_state.final_state or {}
        elif isinstance(final_state, dict) and final_state_key in final_state:
            return final_state[final_state_key] or {}
        else:
            return final_state or {}

    @staticmethod
    def extract_from_state(
        state: Dict[str, Any],
        key: str,
        fallback_keys: Optional[list] = None,
        default_value: Any = None,
    ) -> Any:
        """
        Generic method to extract value from state with fallback keys.

        Args:
            state: State dictionary
            key: Primary key to look for
            fallback_keys: List of fallback keys to try
            default_value: Default value if no key found

        Returns:
            Value from state or default
        """
        if not isinstance(state, dict):
            return default_value

        # Try primary key first
        if key in state:
            return state[key]

        # Try fallback keys
        if fallback_keys:
            for fallback_key in fallback_keys:
                if fallback_key in state:
                    return state[fallback_key]

        return default_value
