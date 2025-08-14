from .base import Pipeline
from ..core.orchestration import Orchestrator
from ..core.components import ComponentRegistry as Registry
from ..core.monitoring import log_execution_context, log_data_flow, log_performance
import logging
import time
import json
import os
from openai import OpenAI

# Set up logging
logger = logging.getLogger(__name__)


class NaiveLLMPipeline(Pipeline):
    """
    Naive Approach 2: LLM-Prompted Search
    Uses an LLM prompted with brand metadata to select the appropriate classifier.

    Demonstrates: Works on short metadata but fails when metadata grows (context window issues).
    """

    def __init__(self, registry: Registry, mock_llm: bool = None):
        logger.info("Initializing NaiveLLMPipeline")

        self.registry = registry
        self.orchestrator = Orchestrator(registry)

        # Try to set up real LLM connection
        self.llm_client = None
        self.llm_model = None
        self.use_mock = True

        if mock_llm is None:
            # Auto-detect: use real LLM if environment variables are set
            endpoint = os.environ.get("LLM_ACCESS_ENDPOINT")
            key = os.environ.get("LLM_ACCESS_KEY")
            model = os.environ.get("LLM_NAME")

            if endpoint and key and model:
                try:
                    self.llm_client = OpenAI(
                        api_key="Bearer " + key,
                        base_url=endpoint,
                    )
                    self.llm_model = model
                    self.use_mock = False
                    logger.info(f"Real LLM configured: {model}")
                except Exception as e:
                    logger.warning(
                        f"Failed to initialize real LLM: {e}, falling back to mock"
                    )
                    self.use_mock = True
            else:
                logger.info("LLM environment variables not set, using mock LLM")
                self.use_mock = True
        else:
            # Explicitly set mock mode
            self.use_mock = mock_llm
            if not mock_llm:
                logger.warning(
                    "Real LLM explicitly requested but may not be configured"
                )

        # Extract brand information from registry including expanded metadata
        self.brand_metadata = {}
        for component in registry.components:
            if "_intent_classifier" in component.id:
                brand = component.id.replace("_intent_classifier", "")

                # Load component card data - now includes extensive metadata
                try:
                    metadata = {
                        "id": component.id,
                        "description": getattr(
                            component, "description", "Intent classifier"
                        ),
                        "brand": brand,
                        "version": getattr(component, "version", "1.0.0"),
                    }

                    # Add extended metadata from expanded cards
                    extended_fields = [
                        "specialization",
                        "target_demographics",
                        "brand_values",
                        "typical_products",
                        "seasonal_focus",
                        "price_range",
                        "geographic_markets",
                        "customer_sentiment",
                        "common_intents",
                    ]

                    for field in extended_fields:
                        if hasattr(component, field):
                            metadata[field] = getattr(component, field)

                    self.brand_metadata[brand] = metadata

                except Exception as e:
                    logger.warning(f"Could not load metadata for {brand}: {e}")

        log_execution_context(
            "NaiveLLMPipeline initialization",
            total_components=len(registry.components),
            available_brands=list(self.brand_metadata.keys()),
            llm_mode="mock" if self.use_mock else "real",
            llm_model=self.llm_model if not self.use_mock else "mock",
        )

        logger.info("NaiveLLMPipeline initialization complete")

    def create_llm_prompt(self, user_input: str) -> str:
        """
        Create an LLM prompt with all brand metadata.
        This will become problematic when metadata grows large.
        """
        prompt = f"""You are helping select the best intent classifier for a user query.

User Query: "{user_input}"

Available Brand Classifiers:
"""

        # Add all brand metadata to prompt - this is where scaling issues occur
        total_chars = len(prompt)
        for brand, metadata in self.brand_metadata.items():
            brand_info = f"""
Brand: {brand.upper()}
ID: {metadata['id']}
Description: {metadata['description']}
Version: {metadata['version']}
"""

            # Add extended metadata fields that cause context window issues
            extended_fields = [
                "specialization",
                "target_demographics",
                "brand_values",
                "typical_products",
                "seasonal_focus",
                "price_range",
                "geographic_markets",
                "customer_sentiment",
                "common_intents",
            ]

            for field in extended_fields:
                if field in metadata:
                    brand_info += (
                        f"{field.replace('_', ' ').title()}: {metadata[field]}\n"
                    )

            prompt += brand_info
            total_chars += len(brand_info)

        prompt += f"""
Based on the user query above, analyze which brand classifier would be most appropriate for handling this customer's intent.

Consider:
- The brand's specialization and target demographic
- The user's language and implied preferences  
- The typical products and services each brand offers

Respond with ONLY the brand name in lowercase (e.g., 'patagonia', 'gucci', 'gap', 'zara').

Brand:"""

        log_data_flow(
            "LLM prompt created",
            f"total_chars: {total_chars}, brands_included: {len(self.brand_metadata)}",
        )

        return prompt, total_chars

    def mock_llm_response(self, prompt: str, user_input: str, total_chars: int) -> str:
        """
        Mock LLM response that simulates both success and failure cases.
        """
        input_lower = user_input.lower()

        # Simulate context window limit (e.g., 4000 characters)
        CONTEXT_LIMIT = 4000

        if total_chars > CONTEXT_LIMIT:
            # Simulate hallucination when context is too long
            logger.warning(
                f"Mock LLM: Context too long ({total_chars} > {CONTEXT_LIMIT}), hallucinating"
            )

            # Return hallucinated/incorrect responses
            hallucinations = ["brandx", "nike", "unknown_brand", "apple"]
            import random

            return random.choice(hallucinations)

        # Normal LLM behavior - good at semantic matching when context is reasonable
        if any(
            word in input_lower
            for word in ["eco", "sustainable", "environment", "green"]
        ):
            return "patagonia"
        elif any(
            word in input_lower
            for word in ["luxury", "expensive", "exclusive", "designer"]
        ):
            return "gucci"
        elif any(
            word in input_lower for word in ["trendy", "fashion", "style", "modern"]
        ):
            return "zara"
        else:
            return "gap"  # Default fallback

    def call_real_llm(self, prompt: str, total_chars: int) -> str:
        """
        Call the real LLM API to get brand selection.
        """
        try:
            logger.info(f"Calling real LLM with prompt of {total_chars} characters")

            chat_response = self.llm_client.chat.completions.create(
                model=self.llm_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a brand selection expert. Analyze user queries and select the most appropriate brand classifier.",
                    },
                    {"role": "user", "content": prompt},
                ],
                max_tokens=50,  # We only need a short brand name response
                temperature=0.1,  # Low temperature for consistent selection
            )

            response = chat_response.choices[0].message.content or ""
            # Extract brand name (should be just the brand name)
            brand = response.strip().lower().replace(".", "").replace(",", "")

            logger.info(f"LLM response: '{response}' -> extracted brand: '{brand}'")
            return brand

        except Exception as e:
            logger.error(f"Real LLM call failed: {e}")
            # Fall back to mock response
            return self.mock_llm_response(prompt, "", total_chars)

    def select_brand_with_llm(self, user_input: str) -> str:
        """
        Use LLM (real or mock) to select the most appropriate brand based on metadata.
        """
        prompt, total_chars = self.create_llm_prompt(user_input)

        if self.use_mock:
            selected_brand = self.mock_llm_response(prompt, user_input, total_chars)
            logger.info(f"Using mock LLM selection: {selected_brand}")
        else:
            selected_brand = self.call_real_llm(prompt, total_chars)
            logger.info(f"Using real LLM selection: {selected_brand}")

        # Validate selection
        if selected_brand not in self.brand_metadata:
            logger.warning(
                f"LLM selected invalid brand '{selected_brand}', falling back to 'gap'"
            )
            original_brand = selected_brand
            selected_brand = "gap"

            log_data_flow(
                "LLM selection validation",
                f"invalid_selection: '{original_brand}', fallback: '{selected_brand}'",
            )

        log_data_flow(
            "LLM selection result",
            f"input: '{user_input}', selected: '{selected_brand}', prompt_chars: {total_chars}, llm_mode: {'mock' if self.use_mock else 'real'}",
        )

        return selected_brand

    def run(self, user_input: str) -> dict:
        """
        1. Use LLM to select brand based on metadata
        2. Execute corresponding intent classifier
        """
        start_time = time.time()
        logger.info("NaiveLLMPipeline executing")

        log_execution_context(
            "Pipeline execution start",
            user_input_length=len(user_input),
            user_input=user_input,
        )

        # Create initial state
        state = {"user_input": user_input, "trace": []}
        log_data_flow("Initial state created", f"keys: {list(state.keys())}")

        # Select brand using LLM (real or mock)
        logger.info(
            f"Using {'real' if not self.use_mock else 'mock'} LLM to select appropriate brand classifier"
        )
        try:
            selected_brand = self.select_brand_with_llm(user_input)
            success = True
        except Exception as e:
            logger.error(f"LLM selection failed: {e}")
            selected_brand = "gap"  # Fallback
            success = False

        # Create component ID for the selected brand
        component_id = f"{selected_brand}_intent_classifier"

        # Verify component exists
        if not any(c.id == component_id for c in self.registry.components):
            logger.error(f"Selected component '{component_id}' not found in registry")
            component_id = self.registry.components[0].id
            success = False

        plan = [component_id]

        log_data_flow(
            "LLM selection result",
            f"selected_brand: {selected_brand}, plan: {plan}, success: {success}",
        )

        # Execute plan via Orchestrator
        logger.info(f"Executing plan via orchestrator: {plan}")
        final_state = self.orchestrator.execute(plan, state)

        # Add metadata about the selection process
        final_state["selected_brand"] = selected_brand
        final_state["selection_method"] = "llm_prompted"
        final_state["llm_selection_success"] = success
        final_state["llm_mode"] = "mock" if self.use_mock else "real"

        execution_time = time.time() - start_time

        logger.info("NaiveLLMPipeline execution completed")
        log_performance(
            "NaiveLLMPipeline",
            execution_time,
            selected_brand=selected_brand,
            selected_component=component_id,
            selection_success=success,
            final_intent=final_state.get("intent", "Not set"),
            trace_length=len(final_state.get("trace", [])),
            result_keys=list(final_state.keys()),
        )

        return final_state

    def evaluate(self, results: list, labels: list):
        """
        Task‑specific evaluation: compare results[i]['intent'] vs labels[i].
        """
        logger.info("NaiveLLMPipeline.evaluate called - delegating to benchmark script")
        raise NotImplementedError("Use the benchmark's evaluate script.")
