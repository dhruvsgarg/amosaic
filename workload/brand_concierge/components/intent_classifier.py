# intent_classifier.py
import torch
from transformers import RobertaForSequenceClassification, RobertaTokenizerFast
import logging
import time

# Set up logging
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

    def __init__(self, model_path: str):
        logger.info(f"Initializing IntentClassifier with model path: {model_path}")

        logger.info(f"Loading tokenizer from: {model_path}")
        start_time = time.time()
        self.tokenizer = RobertaTokenizerFast.from_pretrained(model_path)
        tokenizer_load_time = time.time() - start_time
        logger.info(
            f"Tokenizer loaded successfully: {type(self.tokenizer).__name__} | load_time: {tokenizer_load_time:.3f}s"
        )

        logger.info(
            f"Loading RobertaForSequenceClassification model from: {model_path}"
        )
        start_time = time.time()
        self.model = RobertaForSequenceClassification.from_pretrained(model_path)
        model_load_time = time.time() - start_time
        logger.info(
            f"Model loaded successfully: {type(self.model).__name__} | load_time: {model_load_time:.3f}s"
        )

        # Log model configuration details
        logger.info(
            f"Model configuration | num_labels: {self.model.config.num_labels} | hidden_size: {self.model.config.hidden_size} | vocab_size: {self.tokenizer.vocab_size}"
        )

        total_load_time = tokenizer_load_time + model_load_time
        logger.info(
            f"IntentClassifier initialization completed | total_load_time: {total_load_time:.3f}s"
        )

    def __call__(self, state: dict) -> dict:
        logger.info("IntentClassifier processing prediction request")
        start_time = time.time()

        text = state["user_input"]
        logger.info(
            f"Input text | length: {len(text)} chars | preview: '{text[:100]}{'...' if len(text) > 100 else ''}'"
        )

        logger.info("Tokenizing input text")
        tokenize_start = time.time()
        inputs = self.tokenizer(text, return_tensors="pt")
        tokenize_time = time.time() - tokenize_start
        logger.info(
            f"Tokenized input | shape: {inputs['input_ids'].shape} | tokenize_time: {tokenize_time:.4f}s"
        )

        logger.info("Running model inference")
        inference_start = time.time()
        with torch.no_grad():
            outputs = self.model(**inputs)
        inference_time = time.time() - inference_start

        logger.info(
            f"Model output | logits_shape: {outputs.logits.shape} | inference_time: {inference_time:.4f}s"
        )
        intent_id = outputs.logits.argmax().item()
        logger.info(f"Predicted intent ID: {intent_id}")

        # Log confidence scores
        probabilities = torch.softmax(outputs.logits, dim=-1)
        max_confidence = probabilities.max().item()
        top_3_probs, top_3_indices = torch.topk(probabilities, 3)

        # Safely format the lists for logging with improved error handling
        try:
            top_3_indices_list = (
                top_3_indices.squeeze().tolist()
                if top_3_indices.dim() > 0
                else [top_3_indices.item()]
            )
            top_3_probs_list = (
                top_3_probs.squeeze().tolist()
                if top_3_probs.dim() > 0
                else [top_3_probs.item()]
            )
            top_3_probs_formatted = [f"{float(p):.4f}" for p in top_3_probs_list]

            logger.info(
                f"Prediction confidence | max: {max_confidence:.4f} | top_3_intents: {_safe_format_list(top_3_indices_list)} | top_3_probs: {_safe_format_list(top_3_probs_formatted)}"
            )
        except Exception as e:
            logger.warning(f"Error formatting confidence scores for logging: {e}")
            logger.info(
                f"Prediction confidence | max: {max_confidence:.4f} | details: <formatting error>"
            )

        # Update state
        state["intent"] = intent_id

        total_time = time.time() - start_time
        logger.info(
            f"IntentClassifier processing completed | predicted_intent: {intent_id} | confidence: {max_confidence:.4f} | total_time: {total_time:.4f}s"
        )

        return state
