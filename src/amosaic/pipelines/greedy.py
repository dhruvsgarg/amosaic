# src/amosaic/pipelines/greedy.py

from .base import Pipeline
from ..core.components import ComponentRegistry as Registry
from ..core.monitoring import log_execution_context, log_data_flow, log_performance
from ..core.orchestration.greedy_executor import (
    GreedyWorkflowExecutor,
    StaticWorkflowExecutor,
)
from ..core.search.interfaces import ComponentMapping
import logging
import time
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class GreedyPipeline(Pipeline):
    """
    Greedy selection pipeline: dynamically selects components during execution
    using the GreedyWorkflowExecutor.
    """

    def __init__(
        self,
        registry: Registry,
        component_capabilities_needed: List[str],
        task_prompt: str = "General brand assistant",
        components_config: Optional[Dict[str, str]] = None,
        exclude_target_brand_components: bool = True,
        target_brand: str = None,
    ):
        """
        Initialize GreedyPipeline with component capabilities and task prompt.

        Args:
            registry: Component registry containing available components
            component_capabilities_needed: List of required capabilities
            task_prompt: Task description for similarity-based selection
            components_config: Optional initial component hints (mostly ignored in greedy mode)
        """
        logger.info("Initializing GreedyPipeline for dynamic component selection")
        if components_config:
            logger.info(
                f"Component hints provided (may be ignored): {components_config}"
            )

        self.registry = registry
        self.component_capabilities_needed = component_capabilities_needed
        self.task_prompt = task_prompt
        self.components_config = components_config
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

        # Create ComponentMapping for compatibility
        component_mapping = ComponentMapping(
            required_capabilities=component_capabilities_needed
        )

        log_execution_context(
            "GreedyPipeline initialization",
            total_components=len(registry.components) if registry else 0,
            available_components=(
                [c.get_metadata().id for c in registry.components.values()]
                if registry
                else []
            ),
            required_capabilities=component_capabilities_needed,
            task_prompt=task_prompt,
        )

        logger.info("Creating GreedyWorkflowExecutor")
        self.executor = GreedyWorkflowExecutor(
            registry,
            component_mapping,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
        )

        logger.info("GreedyPipeline initialization complete")

    def run(self, user_input: str) -> dict:
        """
        Execute greedy workflow:
        1. Create initial state with user input
        2. Use GreedyWorkflowExecutor for dynamic component selection and execution
        3. Return final state
        """
        start_time = time.time()
        logger.info("GreedyPipeline executing with dynamic component selection")

        log_execution_context(
            "Greedy pipeline execution start",
            user_input_length=len(user_input),
            user_input=user_input,
            required_capabilities=self.component_capabilities_needed,
            task_prompt=self.task_prompt,
        )

        # Create initial state
        state = {"user_input": user_input, "trace": []}
        log_data_flow("Initial state created", f"keys: {list(state.keys())}")

        # Execute greedy workflow
        if self.components_config:
            logger.info(
                f"Executing CONTROLLED workflow with preset components: {self.components_config}"
            )
            # When components are preset, use static execution to test exact configuration
            component_mapping = ComponentMapping(
                required_capabilities=self.component_capabilities_needed
            )
            static_executor = StaticWorkflowExecutor(self.registry, component_mapping)
            final_state = static_executor.execute_workflow(
                components=self.components_config,
                initial_state=state,
                task_prompt=self.task_prompt,
            )
            # Store the preset components as if they were "selected" by greedy
            final_state["selected_components"] = self.components_config
            final_state["_greedy_selected_components"] = self.components_config
        else:
            logger.info("Executing greedy workflow with dynamic selection")
            try:
                if self.registry is None:
                    raise RuntimeError(
                        "Cannot execute greedy workflow: No registry available"
                    )

                final_state = self.executor.execute_workflow(
                    components={},  # Empty for dynamic selection
                    initial_state=state,
                    task_prompt=self.task_prompt,
                )
            except Exception as e:
                logger.error(f"Greedy workflow execution failed: {e}")
                # Return initial state with error indicator
                final_state = state.copy()
                final_state["error"] = str(e)
                final_state["execution_failed"] = True

        execution_time = time.time() - start_time

        # Extract selected components from final state for recording
        selected_components = final_state.get("selected_components", {})
        if selected_components:
            logger.info(
                f"🔧 Components selected during greedy execution: {selected_components}"
            )
            # Store selected components in the final state for the evaluator to access
            final_state["_greedy_selected_components"] = selected_components
        else:
            logger.warning("⚠️ No selected_components found in final state")

        logger.info("GreedyPipeline execution completed")
        log_performance(
            f"GreedyPipeline",
            execution_time=execution_time,
            selected_components=(
                list(selected_components.values()) if selected_components else "none"
            ),
            final_intent=final_state.get("intent", "Not set"),
            trace_length=len(final_state.get("trace", [])),
            result_keys=list(final_state.keys()),
        )

        return final_state

    def evaluate(self, results: list, labels: list):
        """
        Task-specific evaluation: compare results vs labels.
        Implement in benchmarks/evaluate.py
        """
        logger.info("GreedyPipeline.evaluate called - delegating to benchmark script")
        raise NotImplementedError("Use the benchmark's evaluate script.")
