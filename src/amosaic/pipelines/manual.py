# src/amosaic/pipelines/manual.py

from .base import Pipeline
from ..planner import ManualPlanner
from ..core.orchestration import Orchestrator
from ..core.components import ComponentRegistry as Registry
from ..core.monitoring import log_execution_context, log_data_flow, log_performance
import logging
import time
from typing import List, Dict

# Set up logging
logger = logging.getLogger(__name__)


class ManualPipeline(Pipeline):
    """
    Manual selection pipeline: select specific components based on capabilities and keyword matching.
    """

    def __init__(
        self,
        registry: Registry,
        component_capabilities_needed: List[str],
        keyword: str,
        components_config: Dict[str, str] = None,
    ):
        """
        Initialize ManualPipeline with required component capabilities and keyword.

        Args:
            registry: Component registry containing available components
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
            keyword: Keyword to match in component metadata (e.g., brand name like "gucci")
            components_config: Optional dict mapping capability to component_id (e.g., {"ner": "gucci_optimized_ner"})
        """
        logger.info(f"Initializing ManualPipeline with keyword: {keyword}")
        if components_config:
            logger.info(f"Using manual component configuration: {components_config}")

        self.registry = registry
        self.component_capabilities_needed = component_capabilities_needed
        self.keyword = keyword
        self.components_config = components_config  # Store the manual configuration

        log_execution_context(
            "ManualPipeline initialization",
            total_components=len(registry.components),
            available_components=[
                c.get_metadata().id for c in registry.components.values()
            ],
            required_capabilities=component_capabilities_needed,
            keyword=keyword,
        )

        logger.info("Creating ManualPlanner")
        self.planner = ManualPlanner(registry)

        logger.info("Creating Orchestrator")
        self.orchestrator = Orchestrator(registry)

        logger.info(f"ManualPipeline initialization complete for keyword: {keyword}")

    def run(self, user_input: str) -> dict:
        """
        1. Wrap user_input into initial state.
        2. Ask ManualPlanner for a plan (list of component IDs).
        3. Execute via the Orchestrator (LangGraph + logging).
        """
        start_time = time.time()
        logger.info(f"ManualPipeline executing with keyword '{self.keyword}'")

        log_execution_context(
            "Pipeline execution start",
            keyword=self.keyword,
            user_input_length=len(user_input),
            user_input=user_input,
            required_capabilities=self.component_capabilities_needed,
        )

        # Create initial state
        state = {"user_input": user_input, "trace": []}
        log_data_flow("Initial state created", f"keys: {list(state.keys())}")

        # Get plan from ManualPlanner
        logger.info("Requesting plan from ManualPlanner")
        plan = self.planner.plan(
            user_input,
            state,
            self.component_capabilities_needed,
            self.keyword,
            self.components_config,
        )
        logger.info(f"Received plan from ManualPlanner: {plan}")

        # Execute plan via Orchestrator
        logger.info(f"Executing plan via orchestrator: {plan}")
        final_state = self.orchestrator.execute(plan, state)

        execution_time = time.time() - start_time

        logger.info("ManualPipeline execution completed")
        log_performance(
            f"ManualPipeline ({self.keyword})",
            execution_time=execution_time,
            selected_components=plan if plan else "None",
            final_intent=final_state.get("intent", "Not set"),
            trace_length=len(final_state.get("trace", [])),
            result_keys=list(final_state.keys()),
        )

        return final_state

    def evaluate(self, results: list, labels: list):
        """
        Task‑specific evaluation: compare results[i]['intent'] vs labels[i].
        Implement in benchmarks/evaluate.py
        """
        logger.info("ManualPipeline.evaluate called - delegating to benchmark script")
        raise NotImplementedError("Use the benchmark's evaluate script.")
