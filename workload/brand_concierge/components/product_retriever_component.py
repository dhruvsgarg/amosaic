"""
Brand Concierge Product Retriever Component

Workload-specific implementation of ComponentInterface for product retrieval.
This component is specific to the brand_concierge workload and uses 
the existing retriever logic.
"""

import logging
from typing import Dict, Any, List, Tuple
import sys
from pathlib import Path

# Add the src directory to path for core imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "src"))

from amosaic.interfaces.component import ComponentInterface, ComponentMetadata

# Import the existing retriever classes from the same directory
sys.path.insert(0, str(Path(__file__).parent))
from retrievers import ProductRetriever, S4HybridRetriever

logger = logging.getLogger(__name__)


class ProductRetrieverComponent(ComponentInterface):
    """
    Native product retriever component that directly implements ComponentInterface.

    This component uses the existing ProductRetriever and HybridRetriever classes
    and provides the new interface without requiring separate files.
    """

    def __init__(self, metadata: ComponentMetadata):
        """
        Initialize product retriever with metadata.

        Args:
            metadata: Component metadata containing strategy and other parameters
        """
        self.metadata = metadata
        self._retriever = None
        self._initialized = False
        self.strategy = metadata.get_static_param("strategy", "s1")
        # Note: brand is no longer used as retrievers should be brand-agnostic

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute product retrieval on the input state.

        Args:
            state: Dictionary containing 'user_input', 'intent', 'entities' and other state variables

        Returns:
            Dictionary with 'products' field added
        """
        if not self._initialized:
            logger.info(
                f"Initializing product retriever on first use: {self.metadata.id}"
            )
            self.initialize()
            if not self._initialized:
                logger.error(
                    f"Product retriever failed to initialize for {self.metadata.id}"
                )
                state["products"] = []
                return state

        user_input = state.get("user_input", "")
        intent = state.get("intent", -1)

        # Use standardized entity key with fallback to legacy key
        entities = state.get("entities", state.get("named_entities", []))

        if not user_input:
            logger.warning(f"No user_input found in state for {self.metadata.id}")
            state["products"] = []
            return state

        try:
            # Retrieve products using the configured strategy
            # ProductRetriever expects a state dictionary
            retriever_state = {
                "user_input": user_input,
                "intent": intent,
                "named_entities": entities,
            }
            result_state = self._retriever(retriever_state)

            # The ProductRetriever returns the modified state with 'retrieved_products' key
            # Copy the products from the result state to our state
            state["products"] = result_state.get("retrieved_products", [])
            # Also store in 'retrieved_products' for backward compatibility with run.py
            state["retrieved_products"] = result_state.get("retrieved_products", [])

            logger.info(
                f"Product retrieval completed for {self.metadata.id}: "
                f"strategy={self.strategy}, found {len(state['products'])} products"
            )

            return state

        except Exception as e:
            logger.error(f"Error in product retrieval for {self.metadata.id}: {e}")
            state["products"] = []
            return state

    def validate_input(self, state: Dict[str, Any]) -> bool:
        """
        Validate that the state contains required inputs.
        Uses standardized key checking with fallback to legacy keys.

        Args:
            state: Input state dictionary

        Returns:
            True if state is valid for product retrieval
        """
        if not isinstance(state, dict):
            return False

        # Check required fields using standardized approach
        has_user_input = "user_input" in state and isinstance(state["user_input"], str)
        has_intent = "intent" in state

        # Check for entities using standardized key or legacy key
        has_entities = (
            "entities" in state and isinstance(state["entities"], list)
        ) or ("named_entities" in state and isinstance(state["named_entities"], list))

        return has_user_input and has_intent and has_entities

    def get_metadata(self) -> ComponentMetadata:
        """Get component metadata."""
        return self.metadata

    def initialize(self) -> None:
        """Initialize the product retriever."""
        if self._initialized:
            return

        try:
            # Create product retriever with strategy parameter (brand-agnostic)
            self._retriever = ProductRetriever(
                brand="gap", strategy=self.strategy
            )  # Using gap as default brand
            self._initialized = True
            logger.info(
                f"Successfully initialized product retriever: {self.metadata.id} (strategy: {self.strategy})"
            )

        except Exception as e:
            logger.error(
                f"Failed to initialize product retriever {self.metadata.id}: {e}"
            )
            logger.error(f"Traceback: {e}")

            # Fallback: try S4HybridRetriever
            try:
                self._retriever = S4HybridRetriever(
                    brand="gap", strategy=self.strategy  # Using gap as default brand
                )
                self._initialized = True
                logger.info(
                    f"Initialized product retriever with fallback HybridRetriever: {self.metadata.id}"
                )

            except Exception as fallback_error:
                logger.error(
                    f"Fallback retriever initialization also failed: {fallback_error}"
                )
                self._initialized = False
