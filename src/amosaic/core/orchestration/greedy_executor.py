"""
Greedy Workflow Executor

Implements iterative greedy component selection and execution for dynamic workflows.
This replaces the old search.workflow_executor module with a cleaner implementation
that integrates with our new ComponentRegistry and Orchestrator architecture.
"""

import logging
import time
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from ..components import ComponentRegistry
from ..search.interfaces import ComponentMapping
from .orchestrator import Orchestrator, OrchestratorConfig
from ...planner import GreedyPlanner

logger = logging.getLogger(__name__)


@dataclass
class GreedyExecutionConfig:
    """Configuration for greedy workflow execution"""

    max_iterations: int = 3
    similarity_threshold: float = 0.7
    enable_component_scoring: bool = True
    exclude_target_brand_components: bool = True
    target_brand: Optional[str] = None


class GreedyWorkflowExecutor:
    """
    Executes workflows using iterative greedy component selection.

    This executor:
    1. Analyzes the task prompt and current state
    2. Dynamically selects the best components for each capability
    3. Executes components using the Orchestrator
    4. Learns from execution results to improve future selections
    """

    def __init__(
        self,
        registry: ComponentRegistry,
        component_mapping: ComponentMapping,
        config: Optional[GreedyExecutionConfig] = None,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ):
        """
        Initialize the greedy workflow executor.

        Args:
            registry: Component registry containing available components
            component_mapping: Mapping of capabilities to roles
            config: Execution configuration
            exclude_target_brand_components: Whether to exclude target brand components
            target_brand: Target brand to exclude (if exclude_target_brand_components is True)
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.config = config or GreedyExecutionConfig()
        self.config.exclude_target_brand_components = exclude_target_brand_components
        self.config.target_brand = target_brand

        # Initialize orchestrator for component execution
        orchestrator_config = OrchestratorConfig(
            enable_logging=True,
            enable_monitoring=True,
            enable_tracing=True,
        )
        self.orchestrator = Orchestrator(registry, orchestrator_config)

        # Initialize greedy planner for dynamic component selection
        self.planner = GreedyPlanner(registry)

        # Track component performance for learning
        self.component_performance = {}

        logger.info("Initialized GreedyWorkflowExecutor")

    def execute_workflow(
        self,
        components: Dict[str, str],  # May be empty for fully dynamic selection
        initial_state: Dict[str, Any],
        task_prompt: str,
    ) -> Dict[str, Any]:
        """
        Execute a workflow using greedy component selection.

        Args:
            components: Pre-selected components (may be empty for dynamic selection)
            initial_state: Initial workflow state
            task_prompt: Task description for component selection

        Returns:
            Final workflow state after execution
        """
        logger.info("Starting greedy workflow execution")
        logger.info(f"Task prompt: {task_prompt}")
        logger.info(f"Pre-selected components: {components}")
        logger.info(f"Initial state keys: {list(initial_state.keys())}")

        start_time = time.time()

        try:
            # If components are pre-selected, use them directly
            if components:
                logger.info("Using pre-selected components")
                selected_components = components
            else:
                # Dynamic component selection using greedy approach
                logger.info("Performing dynamic greedy component selection")
                selected_components = self._select_components_greedily(
                    task_prompt, initial_state
                )

            logger.info(f"Selected components: {selected_components}")

            # Convert component selection to execution plan
            execution_plan = list(selected_components.values())
            logger.info(f"Execution plan: {execution_plan}")

            # Execute the plan using orchestrator
            final_state = self.orchestrator.execute(execution_plan, initial_state)

            # Add metadata about the greedy selection
            final_state["selected_components"] = selected_components
            final_state["_greedy_selected_components"] = selected_components
            final_state["greedy_execution_time"] = time.time() - start_time
            final_state["task_prompt"] = task_prompt

            logger.info("Greedy workflow execution completed successfully")
            return final_state

        except Exception as e:
            logger.error(f"Greedy workflow execution failed: {e}")
            # Return initial state with error information
            error_state = initial_state.copy()
            error_state["error"] = str(e)
            error_state["execution_failed"] = True
            error_state["selected_components"] = components
            return error_state

    def _select_components_greedily(
        self,
        task_prompt: str,
        current_state: Dict[str, Any],
    ) -> Dict[str, str]:
        """
        Select components using greedy approach based on task prompt and current state.

        Args:
            task_prompt: Description of the task
            current_state: Current workflow state

        Returns:
            Dictionary mapping roles to selected component IDs
        """
        logger.info("Starting greedy component selection")

        selected_components = {}

        # For each required capability, select the best component
        for capability in self.component_mapping.required_capabilities:
            role = self.component_mapping.get_role_for_capability(capability)

            logger.info(
                f"Selecting component for capability: {capability} (role: {role})"
            )

            # Get all components that have this capability
            candidate_components = []
            for comp_id, component in self.registry.components.items():
                metadata = component.get_metadata()
                if capability in metadata.capabilities:
                    # Apply target brand exclusion if configured
                    if (
                        self.config.exclude_target_brand_components
                        and self.config.target_brand
                        and self.config.target_brand.lower() in comp_id.lower()
                    ):
                        logger.debug(f"Excluding target brand component: {comp_id}")
                        continue
                    candidate_components.append(comp_id)

            if not candidate_components:
                logger.warning(f"No components found for capability: {capability}")
                continue

            # Score and select the best component
            best_component = self._score_and_select_component(
                candidate_components, capability, task_prompt, current_state
            )

            if best_component:
                selected_components[role] = best_component
                logger.info(f"Selected {best_component} for {role}")
            else:
                logger.warning(f"Failed to select component for {role}")

        return selected_components

    def _score_and_select_component(
        self,
        candidates: List[str],
        capability: str,
        task_prompt: str,
        current_state: Dict[str, Any],
    ) -> Optional[str]:
        """
        Score candidate components and select the best one.

        This is a simplified scoring approach. In a more sophisticated implementation,
        this could use ML models, similarity metrics, or learned preferences.

        Args:
            candidates: List of candidate component IDs
            capability: Required capability
            task_prompt: Task description
            current_state: Current state

        Returns:
            Best component ID or None if no good candidate
        """
        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0]

        logger.info(f"Scoring {len(candidates)} candidates for {capability}")

        # Simple scoring based on component metadata and past performance
        component_scores = {}

        for comp_id in candidates:
            score = 0.0

            # Get component metadata
            component = self.registry.components[comp_id]
            metadata = component.get_metadata()

            # Score based on component name relevance to task
            if any(
                keyword in comp_id.lower() for keyword in task_prompt.lower().split()
            ):
                score += 0.3

            # Score based on capability specificity (more specific is better)
            if len(metadata.capabilities) == 1:
                score += 0.2  # Specialized components
            elif len(metadata.capabilities) <= 3:
                score += 0.1  # Focused components

            # Score based on past performance (if available)
            if comp_id in self.component_performance:
                perf = self.component_performance[comp_id]
                score += perf.get("success_rate", 0.0) * 0.3

            # Prefer generic components for broader compatibility
            if "generic" in comp_id.lower():
                score += 0.1

            component_scores[comp_id] = score
            logger.debug(f"Component {comp_id} scored {score:.3f}")

        # Select the highest scoring component
        best_component = max(component_scores, key=component_scores.get)
        best_score = component_scores[best_component]

        logger.info(f"Selected {best_component} with score {best_score:.3f}")
        return best_component

    def update_component_performance(
        self, component_id: str, success: bool, execution_time: float, **metrics
    ):
        """
        Update performance tracking for a component.

        Args:
            component_id: Component that was executed
            success: Whether execution was successful
            execution_time: Time taken to execute
            **metrics: Additional performance metrics
        """
        if component_id not in self.component_performance:
            self.component_performance[component_id] = {
                "total_executions": 0,
                "successful_executions": 0,
                "total_time": 0.0,
                "success_rate": 0.0,
                "avg_execution_time": 0.0,
            }

        perf = self.component_performance[component_id]
        perf["total_executions"] += 1
        perf["total_time"] += execution_time

        if success:
            perf["successful_executions"] += 1

        # Update derived metrics
        perf["success_rate"] = perf["successful_executions"] / perf["total_executions"]
        perf["avg_execution_time"] = perf["total_time"] / perf["total_executions"]

        # Add custom metrics
        for key, value in metrics.items():
            perf[key] = value

        logger.debug(f"Updated performance for {component_id}: {perf}")


class StaticWorkflowExecutor:
    """
    Simple executor for static component configurations.

    This is used when components are pre-selected and no greedy selection is needed.
    """

    def __init__(
        self, registry: ComponentRegistry, component_mapping: ComponentMapping
    ):
        """Initialize static workflow executor."""
        self.registry = registry
        self.component_mapping = component_mapping

        # Initialize orchestrator for component execution
        orchestrator_config = OrchestratorConfig(
            enable_logging=True,
            enable_monitoring=True,
        )
        self.orchestrator = Orchestrator(registry, orchestrator_config)

    def execute_workflow(
        self,
        components: Dict[str, str],
        initial_state: Dict[str, Any],
        task_prompt: str,
    ) -> Dict[str, Any]:
        """
        Execute workflow with static component selection.

        Args:
            components: Pre-selected components mapping roles to component IDs
            initial_state: Initial workflow state
            task_prompt: Task description

        Returns:
            Final workflow state
        """
        logger.info("Executing static workflow")
        logger.info(f"Components: {components}")

        # Convert component selection to execution plan
        execution_plan = list(components.values())

        # Execute using orchestrator
        final_state = self.orchestrator.execute(execution_plan, initial_state)

        # Add metadata
        final_state["selected_components"] = components
        final_state["task_prompt"] = task_prompt

        return final_state
