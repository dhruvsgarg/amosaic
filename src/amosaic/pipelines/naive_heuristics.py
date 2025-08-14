from .base import Pipeline
from ..planner import HeuristicPlanner
from ..core.orchestration import Orchestrator
from ..core.components import ComponentRegistry as Registry
from ..core.monitoring import log_execution_context, log_data_flow, log_performance
import logging
import time
from typing import List, Dict

# Set up logging
logger = logging.getLogger(__name__)


class NaiveHeuristicsPipeline(Pipeline):
    """
    Heuristic pipeline: select components based on configurable keyword matching rules.
    Uses scoring to select the best matching component for each capability.
    """

    def __init__(
        self,
        registry: Registry,
        component_capabilities_needed: List[str],
        heuristic_rules: Dict[str, List[str]],
        fallback_keyword: str = None,
    ):
        """
        Initialize NaiveHeuristicsPipeline with required component capabilities and heuristic rules.

        Args:
            registry: Component registry containing available components
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
            heuristic_rules: Dict mapping keywords to trigger words (e.g., {"gucci": ["luxury", "expensive"], "gap": ["casual", "basic"]})
            fallback_keyword: Fallback keyword if no rules match (optional)
        """
        logger.info("Initializing NaiveHeuristicsPipeline")

        self.registry = registry
        self.component_capabilities_needed = component_capabilities_needed
        self.heuristic_rules = heuristic_rules
        self.fallback_keyword = fallback_keyword

        log_execution_context(
            "NaiveHeuristicsPipeline initialization",
            total_components=len(registry.components),
            available_components=[
                c.get_metadata().id for c in registry.components.values()
            ],
            required_capabilities=component_capabilities_needed,
            heuristic_rules_count=len(heuristic_rules),
            rule_keywords=sum(len(keywords) for keywords in heuristic_rules.values()),
            fallback_keyword=fallback_keyword,
        )

        logger.info("Creating HeuristicPlanner")
        self.planner = HeuristicPlanner(registry)

        logger.info("Creating Orchestrator")
        self.orchestrator = Orchestrator(registry)

        logger.info("NaiveHeuristicsPipeline initialization complete")

    def run(self, user_input: str) -> dict:
        """
        1. Wrap user_input into initial state.
        2. Ask HeuristicPlanner for a plan (list of component IDs).
        3. Execute via the Orchestrator (LangGraph + logging).
        """
        start_time = time.time()
        logger.info("NaiveHeuristicsPipeline executing")

        log_execution_context(
            "Pipeline execution start",
            user_input_length=len(user_input),
            user_input=user_input,
            required_capabilities=self.component_capabilities_needed,
            heuristic_rules_count=len(self.heuristic_rules),
        )

        # Create initial state
        state = {"user_input": user_input, "trace": []}
        log_data_flow("Initial state created", f"keys: {list(state.keys())}")

        # Get plan from HeuristicPlanner
        logger.info("Requesting plan from HeuristicPlanner")
        plan = self.planner.plan(
            user_input,
            state,
            self.component_capabilities_needed,
            self.heuristic_rules,
            self.fallback_keyword,
        )
        logger.info(f"Received plan from HeuristicPlanner: {plan}")

        # Execute plan via Orchestrator
        logger.info(f"Executing plan via orchestrator: {plan}")
        final_state = self.orchestrator.execute(plan, state)

        # Add metadata about the selection process
        final_state["selection_method"] = "heuristic_rules"

        # Extract selected keywords/brands for test compatibility
        selected_keywords = state.get("heuristic_selected_keywords", [])
        if selected_keywords:
            # For brand_concierge workload, the first selected keyword is typically the brand
            selected_brand = selected_keywords[0]
            final_state["selected_brand"] = selected_brand
            logger.info(f"Selected brand for metadata: {selected_brand}")
        else:
            final_state["selected_brand"] = "unknown"
            logger.warning("No keywords selected, setting selected_brand to 'unknown'")

        execution_time = time.time() - start_time

        logger.info("NaiveHeuristicsPipeline execution completed")
        log_performance(
            "NaiveHeuristicsPipeline",
            execution_time=execution_time,
            selected_components=plan if plan else "None",
            selected_brand=final_state.get("selected_brand", "unknown"),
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
        logger.info(
            "NaiveHeuristicsPipeline.evaluate called - delegating to benchmark script"
        )
        raise NotImplementedError("Use the benchmark's evaluate script.")
