"""
Consolidated Orchestrator

This module combines the best features from the original orchestrator.py
and the new execution_engine.py to provide a unified, configurable
orchestration system.

Key Features:
- LangGraph integration for advanced workflow execution
- Configurable state schemas (no hardcoding)
- Comprehensive logging and monitoring
- Multiple execution strategies
- Clean interface design
"""

from typing import Dict, List, Any, Optional, Type, TypedDict
from dataclasses import dataclass, field
import logging
import time

from langgraph.graph.state import StateGraph
from langgraph.constants import START, END

from ...interfaces.component import Component
from ...interfaces.pipeline import PipelineResult
from ..monitoring.logger import (
    log_node,
    log_edge,
    log_execution_context,
    log_performance,
    log_data_flow,
    _safe_format_value,
)

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorConfig:
    """Configuration for orchestrator behavior"""

    # Execution settings
    max_execution_time: Optional[float] = None
    enable_logging: bool = True
    enable_monitoring: bool = True
    enable_tracing: bool = True
    error_strategy: str = "fail_fast"  # "fail_fast", "continue", "retry"
    retry_count: int = 0

    # State schema settings
    state_schema: Optional[Type[TypedDict]] = None
    required_state_fields: List[str] = field(
        default_factory=lambda: ["user_input", "intent", "trace"]
    )
    optional_state_fields: Dict[str, type] = field(default_factory=dict)

    # LangGraph settings
    use_langgraph: bool = True
    create_passthrough_on_empty: bool = True


class Orchestrator:
    """
    Unified orchestrator that combines LangGraph workflow execution
    with configurable state schemas and comprehensive logging.

    This orchestrator consolidates the functionality from both the
    original orchestrator.py and the new execution_engine.py.
    """

    def __init__(self, registry, config: Optional[OrchestratorConfig] = None):
        """
        Initialize orchestrator with registry and configuration.

        Args:
            registry: Component registry for component lookup and instantiation
            config: Orchestrator configuration (uses defaults if None)
        """
        self.registry = registry
        self.config = config or OrchestratorConfig()

        # Performance tracking
        self._execution_count = 0
        self._performance_stats = {}

        if self.config.enable_logging:
            log_execution_context(
                "Orchestrator initialization",
                available_components=len(registry.components),
                component_ids=list(registry.components.keys()),
                config=self.config.__dict__,
            )

    def execute(self, plan: List[str], initial_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a plan using the configured execution strategy.

        Args:
            plan: List of component IDs to execute
            initial_state: Initial state dictionary

        Returns:
            Final state after execution
        """
        start_time = time.time()
        self._execution_count += 1

        if self.config.enable_logging:
            logger.info(
                f"Starting execution #{self._execution_count} with plan: {plan}"
            )
            log_data_flow("Initial state", f"keys: {list(initial_state.keys())}")

        try:
            # Choose execution strategy based on configuration
            if self.config.use_langgraph:
                result = self._execute_with_langgraph(plan, initial_state)
            else:
                result = self._execute_sequential(plan, initial_state)

            # Track performance
            execution_time = time.time() - start_time
            self._performance_stats[f"execution_{self._execution_count}"] = {
                "duration": execution_time,
                "plan_length": len(plan),
                "success": True,
            }

            if self.config.enable_logging:
                log_performance(
                    "Execution completed",
                    duration=execution_time,
                    plan_length=len(plan),
                    result_keys=list(result.keys()),
                )

            return result

        except Exception as e:
            execution_time = time.time() - start_time
            self._performance_stats[f"execution_{self._execution_count}"] = {
                "duration": execution_time,
                "plan_length": len(plan),
                "success": False,
                "error": str(e),
            }

            logger.error(f"Execution failed: {e}")

            # Return initial state with error trace
            error_state = initial_state.copy()
            if "trace" not in error_state:
                error_state["trace"] = []
            error_state["trace"].append(
                {
                    "error": str(e),
                    "timestamp": time.time(),
                    "execution_id": self._execution_count,
                }
            )

            return error_state

    def _execute_with_langgraph(
        self, plan: List[str], initial_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute plan using LangGraph workflow engine"""

        if not plan:
            if self.config.enable_logging:
                logger.warning("Empty plan provided, returning initial state")
            return initial_state

        # Create or use configured state schema
        ExecutionState = self._create_state_schema()

        if self.config.enable_logging:
            logger.info("Creating LangGraph state graph")

        # Create the state graph
        builder = StateGraph(ExecutionState)

        # Add nodes for each component in the plan
        prev_node = None
        successful_nodes = 0

        if self.config.enable_logging:
            logger.info(f"Setting up {len(plan)} components as graph nodes")

        for i, comp_id in enumerate(plan):
            node_name = f"component_{i}_{comp_id}"

            try:
                if self.config.enable_logging:
                    logger.info(f"Setting up node {i+1}/{len(plan)}: {node_name}")

                # Get component from registry
                component_instance = self.registry.get(comp_id)
                # If it's metadata, instantiate it; if it's already a component instance, use it directly
                if hasattr(component_instance, "instantiate"):
                    component_instance = component_instance.instantiate()

                # Create LangGraph-compatible function with proper closure
                def create_component_fn(comp_instance):
                    def component_fn(state):
                        """LangGraph node function that wraps component execution"""
                        return comp_instance.execute(state)

                    return component_fn

                component_fn = create_component_fn(component_instance)

                # Wrap with logging if enabled
                if self.config.enable_logging:
                    component_fn = log_node(comp_id)(component_fn)

                # Add node to graph
                builder.add_node(node_name, component_fn)

                # Add edges
                if prev_node is None:
                    builder.add_edge(START, node_name)
                    if self.config.enable_logging:
                        log_edge(START, node_name)
                else:
                    builder.add_edge(prev_node, node_name)
                    if self.config.enable_logging:
                        log_edge(prev_node, node_name)

                prev_node = node_name
                successful_nodes += 1

                if self.config.enable_logging:
                    logger.info(f"Successfully set up node: {node_name}")

            except Exception as e:
                logger.error(f"Error setting up component {comp_id}: {e}")

                if self.config.error_strategy == "fail_fast":
                    raise
                # Otherwise continue with next component
                continue

        if self.config.enable_logging:
            log_data_flow(
                "Graph setup complete",
                f"successfully set up {successful_nodes}/{len(plan)} components",
            )

        # Connect the last node to END
        if prev_node:
            builder.add_edge(prev_node, END)
            if self.config.enable_logging:
                log_edge(prev_node, END)
        elif self.config.create_passthrough_on_empty:
            # No valid components, create a pass-through
            if self.config.enable_logging:
                logger.warning("No valid components found, creating passthrough node")

            def passthrough_node(state):
                if self.config.enable_logging:
                    logger.info("Executing passthrough node (no valid components)")
                return state

            builder.add_node("passthrough", passthrough_node)
            builder.add_edge(START, "passthrough")
            builder.add_edge("passthrough", END)
        else:
            raise ValueError("No valid components found and passthrough disabled")

        # Compile and execute the graph
        if self.config.enable_logging:
            logger.info("Compiling LangGraph")

        graph = builder.compile()

        # Prepare execution state
        execution_state = self._prepare_execution_state(initial_state)

        if self.config.enable_logging:
            log_execution_context(
                "Execution state prepared",
                user_input_length=len(execution_state.get("user_input", "")),
                state_keys=list(execution_state.keys()),
                initial_intent=execution_state.get("intent", "Not set"),
            )

        # Execute the graph
        if self.config.enable_logging:
            logger.info("Executing compiled LangGraph")

        result = graph.invoke(execution_state)

        if self.config.enable_logging:
            logger.info("Graph execution completed successfully")
            log_data_flow(
                "Execution results",
                f"result_keys: {_safe_format_value(list(result.keys()))} | "
                f"final_intent: {result.get('intent', 'Not set')} | "
                f"trace_length: {len(result.get('trace', []))}",
            )

        return result

    def _execute_sequential(
        self, plan: List[str], initial_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute plan sequentially without LangGraph"""

        current_state = initial_state.copy()

        if "trace" not in current_state:
            current_state["trace"] = []

        for i, comp_id in enumerate(plan):
            try:
                if self.config.enable_logging:
                    logger.info(f"Executing component {i+1}/{len(plan)}: {comp_id}")

                # Get component from registry
                component_instance = self.registry.get(comp_id)
                # If it's metadata, instantiate it; if it's already a component instance, use it directly
                if hasattr(component_instance, "instantiate"):
                    component_instance = component_instance.instantiate()

                # Create function wrapper with proper closure
                def create_component_fn(comp_instance):
                    def component_fn(state):
                        return comp_instance.execute(state)

                    return component_fn

                component_fn = create_component_fn(component_instance)

                # Execute component
                start_time = time.time()
                current_state = component_fn(current_state)
                execution_time = time.time() - start_time

                # Add to trace
                current_state["trace"].append(
                    {
                        "component_id": comp_id,
                        "execution_time": execution_time,
                        "timestamp": time.time(),
                    }
                )

                if self.config.enable_logging:
                    logger.info(
                        f"Component {comp_id} executed successfully in {execution_time:.3f}s"
                    )

            except Exception as e:
                logger.error(f"Error executing component {comp_id}: {e}")

                # Add error to trace
                current_state["trace"].append(
                    {"component_id": comp_id, "error": str(e), "timestamp": time.time()}
                )

                if self.config.error_strategy == "fail_fast":
                    raise
                # Otherwise continue with next component

        return current_state

    def _create_state_schema(self) -> Type[TypedDict]:
        """Create state schema based on configuration"""

        if self.config.state_schema:
            return self.config.state_schema

        # For now, use a simple dict type to avoid MRO issues with dynamic TypedDict
        # This can be enhanced later when we need strict typing
        return Dict[str, Any]

    def _prepare_execution_state(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare execution state with required fields"""

        execution_state = {}

        # Ensure required fields are present
        for field_name in self.config.required_state_fields:
            if field_name == "user_input":
                execution_state[field_name] = initial_state.get(field_name, "")
            elif field_name == "intent":
                execution_state[field_name] = initial_state.get(field_name, -1)
            elif field_name == "trace":
                execution_state[field_name] = initial_state.get(field_name, [])
            else:
                execution_state[field_name] = initial_state.get(field_name)

        # Add any additional fields from initial state
        for key, value in initial_state.items():
            if key not in execution_state:
                execution_state[key] = value

        return execution_state

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get execution performance statistics"""
        return {
            "execution_count": self._execution_count,
            "performance_stats": self._performance_stats.copy(),
        }

    def reset_stats(self):
        """Reset performance statistics"""
        self._execution_count = 0
        self._performance_stats.clear()

    def validate_plan(self, plan: List[str]) -> bool:
        """
        Validate that a plan can be executed with available components.

        Args:
            plan: List of component IDs

        Returns:
            True if plan is valid, False otherwise
        """
        for comp_id in plan:
            try:
                self.registry.get(comp_id)
            except KeyError:
                logger.error(f"Component {comp_id} not found in registry")
                return False
        return True
