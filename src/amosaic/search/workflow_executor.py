"""
Workflow Execution Abstraction - Phase 2 Implementation

Provides both static (current) and greedy (dynamic) workflow execution 
while maintaining backward compatibility with existing code.
"""

import time
import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass

from ..orchestrator import Orchestrator
from ..registry import Registry
from .core import ComponentMapping


logger = logging.getLogger(__name__)


class WorkflowExecutor(ABC):
    """Abstract base class for workflow executors"""

    def __init__(self, registry: Registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping

    @abstractmethod
    def execute_workflow(
        self, components: Dict[str, str], initial_state: Dict[str, Any], **kwargs
    ) -> Dict[str, Any]:
        """Execute workflow with given components and return final state"""
        pass


class StaticWorkflowExecutor(WorkflowExecutor):
    """
    Static workflow executor - uses current Orchestrator approach.
    Maintains 100% backward compatibility with existing pipelines.
    """

    def __init__(self, registry: Registry, component_mapping: ComponentMapping):
        super().__init__(registry, component_mapping)
        if registry is not None:
            self.orchestrator = Orchestrator(registry)
        else:
            self.orchestrator = None  # For testing purposes

    def execute_workflow(
        self, components: Dict[str, str], initial_state: Dict[str, Any], **kwargs
    ) -> Dict[str, Any]:
        """Execute static workflow using existing Orchestrator"""
        logger.info("🔧 Executing STATIC workflow (current implementation)")

        if self.orchestrator is None:
            raise RuntimeError(
                "Cannot execute workflow: No orchestrator available (registry is None)"
            )

        # Convert component mapping to plan (list of component IDs)
        plan = []
        for capability in self.component_mapping.required_capabilities:
            component_id = components.get(capability)
            if component_id:
                plan.append(component_id)

        logger.info(f"Static plan: {plan}")

        # Execute using existing orchestrator
        return self.orchestrator.execute(plan, initial_state)


@dataclass
class ComponentCompatibilityInfo:
    """Information about component input/output compatibility"""

    component_id: str
    input_properties: Set[str]
    output_properties: Set[str]
    required_inputs: Set[str]

    def can_receive_from(self, provider: "ComponentCompatibilityInfo") -> bool:
        """Check if this component can receive input from the provider"""
        # All required inputs must be satisfied by either:
        # 1. Provider's outputs, OR
        # 2. External inputs (user_input, brand)
        external_inputs = {"user_input", "brand"}
        available_inputs = provider.output_properties.union(external_inputs)
        return self.required_inputs.issubset(available_inputs)


class ComponentCompatibilityChecker:
    """Handles component input/output compatibility validation"""

    def __init__(self, registry: Registry):
        self.registry = registry
        self._compatibility_cache = {}

    def get_compatibility_info(self, component_id: str) -> ComponentCompatibilityInfo:
        """Get compatibility info for a component"""
        if component_id in self._compatibility_cache:
            return self._compatibility_cache[component_id]

        comp_meta = self.registry.get(component_id)

        # Parse input/output properties from component metadata
        input_properties = set()
        output_properties = set()
        required_inputs = set()

        # Access input_schema and output_schema directly from ComponentMeta
        input_schema = comp_meta.input_schema
        output_schema = comp_meta.output_schema

        if input_schema and "properties" in input_schema:
            input_properties = set(input_schema["properties"].keys())
            if "required" in input_schema:
                required_inputs = set(input_schema["required"])

        if output_schema and "properties" in output_schema:
            output_properties = set(output_schema["properties"].keys())

        info = ComponentCompatibilityInfo(
            component_id=component_id,
            input_properties=input_properties,
            output_properties=output_properties,
            required_inputs=required_inputs,
        )

        self._compatibility_cache[component_id] = info
        return info

    def get_compatible_components(
        self, capability: str, previous_component: Optional[str] = None
    ) -> List[str]:
        """Get components compatible with the previous component's output"""
        available_components = [
            comp.id
            for comp in self.registry.components
            if capability in comp.capabilities
        ]

        if previous_component is None:
            # First component - all are compatible
            return available_components

        # Filter by compatibility
        compatible = []
        provider_info = self.get_compatibility_info(previous_component)

        for component_id in available_components:
            receiver_info = self.get_compatibility_info(component_id)
            if receiver_info.can_receive_from(provider_info):
                compatible.append(component_id)

        return compatible


class GreedyComponentSelector:
    """Intelligent greedy component selection with similarity heuristics"""

    def __init__(
        self,
        registry: Registry,
        compatibility_checker: ComponentCompatibilityChecker,
        exclude_target_brand_components: bool = True,
        target_brand: str = None,
    ):
        self.registry = registry
        self.compatibility_checker = compatibility_checker
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

    def select_next_component(
        self,
        capability: str,
        current_state: Dict[str, Any],
        previous_components: List[str],
        task_prompt: str,
        **kwargs,
    ) -> Optional[str]:
        """Select the best next component based on greedy heuristics"""

        previous_component = previous_components[-1] if previous_components else None
        compatible_components = self.compatibility_checker.get_compatible_components(
            capability, previous_component
        )

        if not compatible_components:
            logger.error(f"No compatible components found for capability: {capability}")
            return None

        if len(compatible_components) == 1:
            return compatible_components[0]

        # Smart greedy heuristic: brand-aware selection
        selected_component = self._select_best_component_for_context(
            compatible_components, capability, task_prompt, current_state
        )

        logger.info(
            f"Selected {selected_component} from {len(compatible_components)} compatible options: {compatible_components}"
        )
        return selected_component

    def _select_best_component_for_context(
        self,
        compatible_components: List[str],
        capability: str,
        task_prompt: str,
        current_state: Dict[str, Any],
    ) -> str:
        """Select the best component based on brand/context matching with equal weighting and brand filtering"""
        import random

        # Extract brand from task prompt or current state
        brand = None
        task_lower = task_prompt.lower() if task_prompt else ""

        # Check for brand in task prompt
        brand_keywords = {
            "gap": ["gap", "casual", "family", "everyday"],
            "zara": ["zara", "fashion", "trendy", "style"],
            "gucci": ["gucci", "luxury", "premium", "high-end"],
            "patagonia": ["patagonia", "outdoor", "sustainable", "eco"],
        }

        for brand_name, keywords in brand_keywords.items():
            if any(keyword in task_lower for keyword in keywords):
                brand = brand_name
                break

        # If no brand detected, check current state or use target brand
        if not brand:
            brand = current_state.get(
                "brand", current_state.get("keyword", self.target_brand or "gap")
            )

        logger.info(f"🎯 Detected brand context: {brand} for capability: {capability}")

        # Filter out target brand components if exclude flag is set
        filtered_components = compatible_components[:]
        if self.exclude_target_brand_components and self.target_brand:
            # Remove components that contain the target brand name
            filtered_components = [
                c
                for c in compatible_components
                if not (
                    self.target_brand in c
                    and c != f"generic_{self.target_brand}_"
                    and "generic" not in c
                )
            ]

            if len(filtered_components) < len(compatible_components):
                excluded = set(compatible_components) - set(filtered_components)
                logger.info(f"🚫 Excluded target brand components: {excluded}")

        # If all components were filtered out, use original list (safety fallback)
        if not filtered_components:
            logger.warning("⚠️ All components filtered out, using original list")
            filtered_components = compatible_components

        # Use equal weighting for all remaining components
        selected = random.choice(filtered_components)
        logger.info(
            f"🎲 Selected component with equal weighting: {selected} from {len(filtered_components)} options"
        )

        return selected


class GreedyWorkflowExecutor(WorkflowExecutor):
    """
    Greedy workflow executor - uses LangGraph with dynamic component selection.
    Creates a conditional LangGraph where capability nodes are resolved at runtime.
    """

    def __init__(
        self,
        registry: Registry,
        component_mapping: ComponentMapping,
        exclude_target_brand_components: bool = True,
        target_brand: str = None,
    ):
        super().__init__(registry, component_mapping)
        if registry is not None:
            self.compatibility_checker = ComponentCompatibilityChecker(registry)
            self.component_selector = GreedyComponentSelector(
                registry,
                self.compatibility_checker,
                exclude_target_brand_components=exclude_target_brand_components,
                target_brand=target_brand,
            )
            # Import LangGraph components
            try:
                from langgraph.graph import StateGraph, START, END
                from langgraph.graph.state import CompiledStateGraph

                self.StateGraph = StateGraph
                self.START = START
                self.END = END
                self.CompiledStateGraph = CompiledStateGraph
            except ImportError:
                logger.error(
                    "LangGraph not available - falling back to direct execution"
                )
                self.StateGraph = None
        else:
            self.compatibility_checker = None  # For testing purposes
            self.component_selector = None  # For testing purposes
            self.StateGraph = None

    def execute_workflow(
        self,
        components: Dict[str, str],
        initial_state: Dict[str, Any],
        task_prompt: str = "",
        **kwargs,
    ) -> Dict[str, Any]:
        """Execute greedy workflow using LangGraph with conditional routing"""
        logger.info("🚀 Executing GREEDY workflow with LangGraph (dynamic selection)")
        logger.info(
            "✅ LANGGRAPH EXECUTION: Using proper LangGraph-based greedy execution"
        )

        if self.component_selector is None:
            raise RuntimeError(
                "Cannot execute greedy workflow: No component selector available (registry is None)"
            )

        # Prepare state for LangGraph execution
        langgraph_state = initial_state.copy()
        langgraph_state.update(
            {
                "selected_components": {},
                "capability_index": 0,
                "task_prompt": task_prompt,
                "required_capabilities": self.component_mapping.required_capabilities,
            }
        )

        if self.StateGraph is None:
            # Fallback to direct execution if LangGraph not available
            logger.warning("LangGraph not available, falling back to direct execution")
            return self._execute_direct_fallback(langgraph_state)

        # Build and execute LangGraph
        try:
            graph = self._build_greedy_langgraph()
            logger.info("🔧 Compiling LangGraph for greedy execution")
            compiled_graph = graph.compile()

            logger.info(
                "🎯 Executing compiled LangGraph with dynamic component selection"
            )
            final_state = compiled_graph.invoke(langgraph_state)

            logger.info("🎉 Greedy LangGraph execution completed successfully")
            return final_state

        except Exception as e:
            logger.error(f"LangGraph execution failed: {e}")
            logger.warning("Falling back to direct execution")
            return self._execute_direct_fallback(langgraph_state)

    def _build_greedy_langgraph(self):
        """Build LangGraph with conditional routing for greedy selection"""
        logger.info("🏗️ Building LangGraph with conditional routing")

        # Define state schema
        from typing import TypedDict, List

        class GreedyState(TypedDict):
            user_input: str
            trace: List[dict]
            selected_components: dict
            capability_index: int
            task_prompt: str
            required_capabilities: List[str]
            # Dynamic fields added by components
            intent: int
            confidence: float
            named_entities: List[str]
            retrieved_products: List[dict]

        graph = self.StateGraph(GreedyState)

        # Add nodes
        graph.add_node("greedy_selector", self._greedy_selector_node)

        # Add capability nodes for each required capability
        for capability in self.component_mapping.required_capabilities:
            node_name = f"{capability}_node"
            graph.add_node(node_name, self._create_capability_node(capability))

        # Add conditional edges from selector to capability nodes
        graph.add_conditional_edges(
            "greedy_selector",
            self._route_to_capability,
            {
                capability: f"{capability}_node"
                for capability in self.component_mapping.required_capabilities
            },
        )

        # Connect capability nodes back to selector or END
        for capability in self.component_mapping.required_capabilities:
            node_name = f"{capability}_node"
            graph.add_conditional_edges(
                node_name,
                self._check_workflow_completion,
                {"continue": "greedy_selector", "end": self.END},
            )

        # Set entry point
        graph.add_edge(self.START, "greedy_selector")

        logger.info(
            f"✅ LangGraph built with {len(self.component_mapping.required_capabilities)} capability nodes"
        )
        return graph

    def _greedy_selector_node(self, state):
        """LangGraph node that performs greedy component selection"""
        capability_index = state.get("capability_index", 0)
        required_capabilities = state["required_capabilities"]

        if capability_index >= len(required_capabilities):
            logger.info("🏁 All capabilities processed")
            return state

        capability = required_capabilities[capability_index]
        logger.info(
            f"🎯 Greedy selection for capability: {capability} (step {capability_index + 1})"
        )

        # Perform greedy selection
        selected_components = list(state.get("selected_components", {}).values())
        selected_component_id = self.component_selector.select_next_component(
            capability=capability,
            current_state=state,
            previous_components=selected_components,
            task_prompt=state.get("task_prompt", ""),
        )

        if selected_component_id is None:
            error_msg = f"No compatible component found for capability: {capability}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        # Update state with selection
        state["selected_components"][capability] = selected_component_id
        state["current_capability"] = capability
        logger.info(f"✅ Selected {selected_component_id} for {capability}")

        return state

    def _create_capability_node(self, capability):
        """Create a capability node that executes the selected component"""

        def capability_node(state):
            logger.info(f"🔧 Executing {capability} node")

            # Get the selected component for this capability
            selected_component_id = state["selected_components"].get(capability)
            if not selected_component_id:
                logger.error(f"No component selected for {capability}")
                return state

            logger.info(f"🎯 Instantiating selected component: {selected_component_id}")

            try:
                # Instantiate and execute the selected component
                comp_meta = self.registry.get(selected_component_id)
                component_fn = comp_meta.instantiate()

                execution_start = time.time()
                result_state = component_fn(state)
                execution_time = time.time() - execution_start

                logger.info(
                    f"✅ {selected_component_id} executed in {execution_time:.3f}s"
                )
                logger.info(
                    f"State evolution: {list(state.keys())} → {list(result_state.keys())}"
                )

                # Increment capability index for next iteration
                result_state["capability_index"] = state.get("capability_index", 0) + 1

                return result_state

            except Exception as e:
                logger.error(f"❌ Failed to execute {selected_component_id}: {e}")
                # Continue with original state but mark the error
                state["execution_error"] = str(e)
                state["capability_index"] = state.get("capability_index", 0) + 1
                return state

        return capability_node

    def _route_to_capability(self, state):
        """Route to the appropriate capability node"""
        current_capability = state.get("current_capability")
        logger.info(f"🔀 Routing to {current_capability}_node")
        return current_capability

    def _check_workflow_completion(self, state):
        """Check if workflow is complete or should continue"""
        capability_index = state.get("capability_index", 0)
        required_capabilities = state["required_capabilities"]

        if capability_index >= len(required_capabilities):
            logger.info("🏁 Workflow complete - routing to END")
            return "end"
        else:
            logger.info(
                f"⏭️ More capabilities to process - continuing to next selection"
            )
            return "continue"

    def _execute_direct_fallback(self, state):
        """Fallback to direct execution if LangGraph fails"""
        logger.warning(
            "⚠️  🔄 FALLBACK EXECUTION: Using direct fallback instead of LangGraph!"
        )
        logger.warning(
            "⚠️  This should NOT happen in normal greedy execution - investigate why LangGraph failed"
        )

        current_state = state.copy()
        selected_components = []
        selected_components_dict = (
            {}
        )  # Track components by capability (consistent with LangGraph)
        capabilities = self.component_mapping.required_capabilities

        # Execute each capability sequentially with greedy selection
        for i, capability in enumerate(capabilities):
            logger.info(f"\n--- Direct Step {i+1}: Selecting for {capability} ---")

            # Select next component based on current state
            selected_component_id = self.component_selector.select_next_component(
                capability=capability,
                current_state=current_state,
                previous_components=selected_components,
                task_prompt=state.get("task_prompt", ""),
            )

            if selected_component_id is None:
                error_msg = (
                    f"No compatible component found for capability: {capability}"
                )
                logger.error(error_msg)
                raise RuntimeError(error_msg)

            selected_components.append(selected_component_id)
            selected_components_dict[capability] = (
                selected_component_id  # Store by capability
            )
            logger.info(f"Selected component: {selected_component_id}")

            # Execute the selected component
            try:
                comp_meta = self.registry.get(selected_component_id)
                component_fn = comp_meta.instantiate()

                execution_start = time.time()
                result_state = component_fn(current_state)
                execution_time = time.time() - execution_start

                logger.info(f"Component executed in {execution_time:.3f}s")

                # Update current state for next component
                current_state = result_state

            except Exception as e:
                logger.error(
                    f"Failed to execute component {selected_component_id}: {e}"
                )
                current_state["execution_error"] = str(e)
                break

        # ✅ CRITICAL FIX: Store selected components in final state for GreedyPipeline to access
        current_state["selected_components"] = selected_components_dict
        logger.info(f"🎉 Direct workflow completed: {selected_components}")
        logger.info(
            f"🔧 Stored selected components in state: {selected_components_dict}"
        )

        return current_state


def create_workflow_executor(
    execution_mode: str,
    registry: Registry,
    component_mapping: ComponentMapping,
    exclude_target_brand_components: bool = True,
    target_brand: str = None,
) -> WorkflowExecutor:
    """Factory method to create the appropriate workflow executor"""

    if execution_mode == "greedy":
        logger.info("Creating GreedyWorkflowExecutor")
        return GreedyWorkflowExecutor(
            registry,
            component_mapping,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
        )
    elif execution_mode == "static":
        logger.info("Creating StaticWorkflowExecutor")
        return StaticWorkflowExecutor(registry, component_mapping)
    else:
        # Default to static for backward compatibility
        logger.info(f"Unknown execution mode '{execution_mode}', defaulting to static")
        return StaticWorkflowExecutor(registry, component_mapping)
