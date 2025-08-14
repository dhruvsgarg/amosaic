"""
Brand Concierge Intent Classifier Component

Workload-specific implementation of ComponentInterface for intent classification.
This component is specific to the brand_concierge workload and consolidates 
the original IntentClassifier logic.
"""

import logging
from typing import Dict, Any
import sys
from pathlib import Path
import torch
from transformers import RobertaForSequenceClassification, RobertaTokenizerFast
import time

# Add the src directory to path for core imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "src"))

from amosaic.interfaces.component import ComponentInterface, ComponentMetadata

logger = logging.getLogger(__name__)


def _safe_format_list(lst):
    """Safely format a list for logging"""
    try:
        if hasattr(lst, "tolist"):
            # Handle tensor objects
            return str(lst.tolist())
        elif isinstance(lst, (list, tuple)):
            # Convert all elements to string to avoid any formatting issues
            return str([str(item) for item in lst])
        else:
            return str(lst)
    except Exception as e:
        # Fallback to simple string representation
        return f"<list conversion error: {e}>"


class IntentClassifier:
    """
    Wraps a fine-tuned BERT model for 23-way intent classification.
    """

    def __init__(self, model_path):
        """
        Initialize the intent classifier.

        Args:
            model_path: Path to the directory containing the fine-tuned model
        """
        self.model_path = model_path
        self.model = None
        self.tokenizer = None
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Load model and tokenizer
        self._load_model()

    def _load_model(self):
        """Load the fine-tuned model and tokenizer"""
        try:
            logger.info(f"Loading intent classification model from {self.model_path}")
            self.model = RobertaForSequenceClassification.from_pretrained(
                self.model_path
            )
            self.tokenizer = RobertaTokenizerFast.from_pretrained(self.model_path)
            self.model.to(self.device)
            self.model.eval()
            logger.info(
                f"Successfully loaded intent classification model on {self.device}"
            )
        except Exception as e:
            logger.error(f"Failed to load intent classification model: {e}")
            raise

    def __call__(self, text):
        """
        Classify the intent of the given text.

        Args:
            text: Input text to classify

        Returns:
            int: Predicted intent class (0-22)
        """
        if self.model is None or self.tokenizer is None:
            logger.error("Model not loaded")
            return -1

        try:
            start_time = time.time()

            # Tokenize input
            inputs = self.tokenizer(
                text, return_tensors="pt", truncation=True, padding=True, max_length=512
            )
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # Get prediction
            with torch.no_grad():
                outputs = self.model(**inputs)
                predictions = torch.nn.functional.softmax(outputs.logits, dim=-1)
                predicted_class = torch.argmax(predictions, dim=-1).item()

            end_time = time.time()
            logger.debug(f"Intent classification took {end_time - start_time:.4f}s")
            logger.debug(f"Input: {text}")
            logger.debug(f"Predicted intent: {predicted_class}")
            logger.debug(
                f"Prediction probabilities: {_safe_format_list(predictions[0])}"
            )

            return predicted_class

        except Exception as e:
            logger.error(f"Error during intent classification: {e}")
            return -1


class IntentClassifierComponent(ComponentInterface):
    """
    Native intent classifier component that directly implements ComponentInterface.

    This component consolidates the IntentClassifier class and provides the new interface
    without requiring separate files.
    """

    def __init__(self, metadata: ComponentMetadata):
        """
        Initialize intent classifier with metadata.

        Args:
            metadata: Component metadata containing model_path and other parameters
        """
        self.metadata = metadata
        self._classifier = None
        self._initialized = False
        self.model_path = metadata.get_static_param("model_path")

        if not self.model_path:
            raise ValueError(
                f"model_path required for IntentClassifier component {metadata.id}"
            )

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute intent classification on the input state.

        Args:
            state: Dictionary containing 'user_input' and other state variables

        Returns:
            Dictionary with 'intent' field added
        """
        if not self._initialized:
            logger.info(
                f"Initializing intent classifier on first use: {self.metadata.id}"
            )
            self.initialize()
            if not self._initialized:
                logger.error(
                    f"Intent classifier failed to initialize for {self.metadata.id}"
                )
                state["intent"] = -1
                return state

        user_input = state.get("user_input", "")
        if not user_input:
            logger.warning(f"No user_input found in state for {self.metadata.id}")
            state["intent"] = -1
            return state

        try:
            # Classify intent
            intent = self._classifier(user_input)
            state["intent"] = intent

            logger.info(
                f"Intent classification completed for {self.metadata.id}: "
                f"input='{user_input}' -> intent={intent}"
            )

            return state

        except Exception as e:
            logger.error(f"Error in intent classification for {self.metadata.id}: {e}")
            state["intent"] = -1
            return state

    def validate_input(self, state: Dict[str, Any]) -> bool:
        """
        Validate that the state contains required inputs.

        Args:
            state: Input state dictionary

        Returns:
            True if state is valid for intent classification
        """
        return "user_input" in state and isinstance(state["user_input"], str)

    def get_metadata(self) -> ComponentMetadata:
        """Get component metadata."""
        return self.metadata

    def initialize(self) -> None:
        """Initialize the intent classifier."""
        if self._initialized:
            return

        try:
            # Create and initialize the IntentClassifier
            self._classifier = IntentClassifier(self.model_path)
            self._initialized = True
            logger.info(
                f"Successfully initialized native intent classifier: {self.metadata.id}"
            )

        except Exception as e:
            logger.error(
                f"Failed to initialize intent classifier {self.metadata.id}: {e}"
            )
            logger.error(f"Traceback: {e}")
            self._initialized = False
