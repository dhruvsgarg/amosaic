# src/amosaic/pipelines/random.py

from .base import Pipeline
from ..planner import RandomPlanner
from ..core.orchestration import Orchestrator
from ..core.components import ComponentRegistry as Registry
from ..core.monitoring import log_execution_context, log_data_flow, log_performance
import logging
import time
from typing import List

# Set up logging
logger = logging.getLogger(__name__)


class RandomPipeline(Pipeline):
    """
    Baseline 0: pick 1 random component per required capability from the registry.
    """

    def __init__(self, registry: Registry, component_capabilities_needed: List[str]):
        """
        Initialize RandomPipeline with required component capabilities.

        Args:
            registry: Component registry containing available components
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
        """
        logger.info("Initializing RandomPipeline")

        # Registry holds all components for all brands
        self.registry = registry
        self.component_capabilities_needed = component_capabilities_needed

        log_execution_context(
            "RandomPipeline initialization",
            total_components=len(registry.components),
            available_components=list(registry.components.keys()),
            required_capabilities=component_capabilities_needed,
        )

        logger.info("Creating RandomPlanner")
        self.planner = RandomPlanner(registry)

        logger.info("Creating Orchestrator")
        self.orchestrator = Orchestrator(registry)

        logger.info("RandomPipeline initialization complete")

    def run(self, user_input: str) -> dict:
        """
        1. Wrap user_input into initial state.
        2. Ask RandomPlanner for a plan (list of component IDs).
        3. Execute via the Orchestrator (LangGraph + logging).
        """
        start_time = time.time()
        logger.info("RandomPipeline executing")

        log_execution_context(
            "Pipeline execution start",
            user_input_length=len(user_input),
            user_input=user_input,
            required_capabilities=self.component_capabilities_needed,
        )

        # Create initial state
        state = {"user_input": user_input, "trace": []}
        log_data_flow("Initial state created", f"keys: {list(state.keys())}")

        # Get plan from RandomPlanner
        logger.info("Requesting plan from RandomPlanner")
        plan = self.planner.plan(user_input, state, self.component_capabilities_needed)
        logger.info(f"Received plan from RandomPlanner: {plan}")

        # Execute plan via Orchestrator
        logger.info(f"Executing plan via orchestrator: {plan}")
        final_state = self.orchestrator.execute(plan, state)

        execution_time = time.time() - start_time

        logger.info("RandomPipeline execution completed")
        log_performance(
            "RandomPipeline execution",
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
        logger.info("RandomPipeline.evaluate called - delegating to benchmark script")
        raise NotImplementedError("Use the benchmark's evaluate script.")
