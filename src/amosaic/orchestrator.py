# orchestrator.py
from langgraph.graph.state import StateGraph
from langgraph.constants import START, END
from typing import Dict, List, Any, Optional
from .logging import (
    log_node,
    log_edge,
    log_execution_context,
    log_performance,
    log_data_flow,
    _safe_format_value,
)
import logging

# Set up logging
logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Builds a LangGraph from a plan (list of component IDs),
    wraps each node with logging, and runs it.
    """

    def __init__(self, registry):
        log_execution_context(
            "Orchestrator initialization",
            available_components=len(registry.components),
            component_ids=[c.id for c in registry.components],
        )
        self.registry = registry

    def execute(self, plan: List[str], initial_state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a plan using LangGraph.

        Args:
            plan: List of component IDs to execute
            initial_state: Initial state dictionary

        Returns:
            Final state after execution
        """
        logger.info(f"Starting execution with plan: {plan}")
        log_data_flow("Initial state", f"keys: {list(initial_state.keys())}")

        if not plan:
            logger.warning("Empty plan provided, returning initial state")
            return initial_state

        # Create a simple state type for this execution
        from typing_extensions import TypedDict, NotRequired
        from typing import Annotated
        from langgraph.graph.message import add_messages

        class ExecutionState(TypedDict):
            # Core execution state
            user_input: str
            intent: int
            trace: List[Dict[str, Any]]
            # Component output fields (optional - added by components during execution)
            named_entities: NotRequired[List[str]]
            categorized_entities: NotRequired[Dict[str, List[str]]]
            retrieved_products: NotRequired[List[Any]]
            retrieval_strategy: NotRequired[str]

        logger.info("Creating LangGraph state graph")
        # Create the state graph
        builder = StateGraph(ExecutionState)

        # Add nodes for each component in the plan
        prev_node = None
        successful_nodes = 0

        logger.info(f"Setting up {len(plan)} components as graph nodes")
        for i, comp_id in enumerate(plan):
            node_name = f"component_{i}_{comp_id}"
            logger.info(f"Setting up node {i+1}/{len(plan)}: {node_name}")

            try:
                logger.info(f"Retrieving component metadata for: {comp_id}")
                comp_meta = self.registry.get(comp_id)

                logger.info(f"Instantiating component: {comp_id}")
                component_fn = comp_meta.instantiate()

                # Wrap with logging
                logger.info(f"Wrapping component {comp_id} with logging decorator")
                logged_fn = log_node(comp_id)(component_fn)

                logger.info(f"Adding node {node_name} to graph")
                builder.add_node(node_name, logged_fn)

                # Add edges
                if prev_node is None:
                    logger.info(f"Connecting START -> {node_name}")
                    builder.add_edge(START, node_name)
                else:
                    logger.info(f"Connecting {prev_node} -> {node_name}")
                    builder.add_edge(prev_node, node_name)

                prev_node = node_name
                successful_nodes += 1
                logger.info(f"Successfully set up node: {node_name}")

            except Exception as e:
                logger.error(f"Error setting up component {comp_id}: {e}")
                # Skip this component and continue
                continue

        log_data_flow(
            "Graph setup complete",
            f"successfully set up {successful_nodes}/{len(plan)} components",
        )

        # Connect the last node to END
        if prev_node:
            logger.info(f"Connecting final node {prev_node} -> END")
            builder.add_edge(prev_node, END)
        else:
            # No valid components, create a pass-through
            logger.warning("No valid components found, creating passthrough node")

            def passthrough_node(state):
                logger.info("Executing passthrough node (no valid components)")
                return state

            builder.add_node("passthrough", passthrough_node)
            builder.add_edge(START, "passthrough")
            builder.add_edge("passthrough", END)

        # Compile and execute the graph
        try:
            logger.info("Compiling LangGraph")
            graph = builder.compile()

            # Ensure initial_state has required fields
            execution_state = {
                "user_input": initial_state.get("user_input", ""),
                "intent": initial_state.get("intent", 0),
                "trace": initial_state.get("trace", []),
                **initial_state,  # Include any additional fields
            }

            log_execution_context(
                "Execution state prepared",
                user_input_length=len(execution_state["user_input"]),
                state_keys=list(execution_state.keys()),
                initial_intent=execution_state.get("intent", "Not set"),
            )
            logger.info(f"User input: '{execution_state['user_input']}'")

            # Execute the graph
            logger.info("Executing compiled LangGraph")
            result = graph.invoke(execution_state)

            logger.info("Graph execution completed successfully")
            log_data_flow(
                "Execution results",
                f"result_keys: {_safe_format_value(list(result.keys()))} | final_intent: {result.get('intent', 'Not set')} | trace_length: {len(result.get('trace', []))}",
            )

            return result

        except Exception as e:
            logger.error(f"Error executing graph: {e}")
            # Return initial state with error in trace
            initial_state["trace"].append(
                {"error": str(e), "timestamp": __import__("time").time()}
            )
            return initial_state
