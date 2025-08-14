"""
Brand Concierge NER Processor Component

Workload-specific implementation of ComponentInterface for named entity recognition.
This component uses the consolidated NER logic from ner.py following the new architecture.
"""

import logging
from typing import Dict, Any, List
import sys
from pathlib import Path

# Add the src directory to path for core imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "src"))

from amosaic.interfaces.component import ComponentInterface, ComponentMetadata

# Import the consolidated NER functionality
# Use absolute import to avoid issues with dynamic loading
import importlib.util
import os


def _import_ner_module():
    """Dynamically import the NER module to avoid relative import issues"""
    ner_path = os.path.join(os.path.dirname(__file__), "ner.py")
    spec = importlib.util.spec_from_file_location("ner", ner_path)
    ner_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ner_module)
    return ner_module


# Import NER functions
_ner_module = _import_ner_module()
extract_named_entities = _ner_module.extract_named_entities
NERExtractor = _ner_module.NERExtractor
_safe_format_entities = _ner_module._safe_format_entities

logger = logging.getLogger(__name__)


class NERProcessorComponent(ComponentInterface):
    """
    Native NER processor component that implements ComponentInterface.

    Uses the consolidated 4-bucket NER system from ner.py for actual processing.
    """

    def __init__(self, metadata: ComponentMetadata):
        """
        Initialize NER processor with metadata.

        Args:
            metadata: Component metadata containing brand and other parameters
        """
        self.metadata = metadata
        self._ner_extractor = None
        self._initialized = False
        self.brand = metadata.get_static_param("brand", "generic")
        self.variant = metadata.get_static_param("variant", "auto")

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute NER processing on the input state using consolidated NER logic.

        Args:
            state: Dictionary containing 'user_input' and other state variables

        Returns:
            Dictionary with 'named_entities' field added
        """
        if not self._initialized:
            logger.info(f"Initializing NER processor on first use: {self.metadata.id}")
            self.initialize()
            if not self._initialized:
                logger.error(
                    f"NER processor failed to initialize for {self.metadata.id}"
                )
                state["named_entities"] = []
                return state

        user_input = state.get("user_input", "")
        if not user_input:
            logger.warning(f"No user_input found in state for {self.metadata.id}")
            state["named_entities"] = []
            return state

        try:
            # Use the consolidated extract_named_entities function
            entities = extract_named_entities(
                query=user_input, brand=self.brand, variant=self.variant
            )

            # Store in 'named_entities' as the standard key
            state["named_entities"] = entities

            logger.info(
                f"NER processing completed for {self.metadata.id}: "
                f"brand={self.brand}, variant={self.variant}, "
                f"input='{user_input[:50]}...' -> {len(entities)} entities"
            )

            return state

        except Exception as e:
            logger.error(f"Error in NER processing for {self.metadata.id}: {e}")
            state["named_entities"] = []
            return state

    def validate_input(self, state: Dict[str, Any]) -> bool:
        """
        Validate that the state contains required inputs.

        Args:
            state: Input state dictionary

        Returns:
            True if state is valid for NER processing
        """
        return "user_input" in state and isinstance(state["user_input"], str)

    def get_metadata(self) -> ComponentMetadata:
        """Get component metadata."""
        return self.metadata

    def initialize(self) -> None:
        """Initialize the NER processor."""
        if self._initialized:
            return

        try:
            # Initialize using the consolidated NER system
            self._ner_extractor = NERExtractor(brand=self.brand, variant=self.variant)
            self._initialized = True
            logger.info(
                f"Successfully initialized NER processor: {self.metadata.id} "
                f"(brand: {self.brand}, variant: {self.variant})"
            )

        except Exception as e:
            logger.error(f"Failed to initialize NER processor {self.metadata.id}: {e}")
            self._initialized = False
