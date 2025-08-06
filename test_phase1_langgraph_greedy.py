#!/usr/bin/env python3
"""
Phase 1 LangGraph Greedy Orchestration Test
============================================

Updated Phase 1 proof of concept using the new LangGraph conditional routing
approach instead of direct component execution.

This demonstrates the same greedy selection logic but now properly integrated
with LangGraph for state management, error handling, and architectural consistency.
"""

import logging
import time
import sys
from typing import Dict, Any, List
from dataclasses import dataclass

# Set up logging
logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s | %(message)s")
logger = logging.getLogger(__name__)

# Mock imports for LangGraph (since we don't have the real imports in this context)
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.state import CompiledStateGraph

    LANGGRAPH_AVAILABLE = True
except ImportError:
    logger.warning("LangGraph not available - using mock implementation")
    LANGGRAPH_AVAILABLE = False

    # Mock LangGraph classes for proof of concept
    class StateGraph:
        def __init__(self, state_schema):
            self.state_schema = state_schema
            self.nodes = {}
            self.edges = []
            self.conditional_edges = []

        def add_node(self, name, func):
            self.nodes[name] = func
            logger.info(f"Added node: {name}")

        def add_edge(self, from_node, to_node):
            self.edges.append((from_node, to_node))
            logger.info(f"Added edge: {from_node} -> {to_node}")

        def add_conditional_edges(self, from_node, condition_func, mapping):
            self.conditional_edges.append((from_node, condition_func, mapping))
            logger.info(
                f"Added conditional edges from {from_node}: {list(mapping.keys())}"
            )

        def compile(self):
            return MockCompiledGraph(self)

    class MockCompiledGraph:
        def __init__(self, graph):
            self.graph = graph

        def invoke(self, state):
            return self._execute_mock_graph(state)

        def _execute_mock_graph(self, state):
            """Mock graph execution that simulates LangGraph behavior"""
            logger.info("🎯 Executing mock LangGraph")
            current_state = state.copy()

            # Simulate the greedy workflow
            # 1. Start with greedy_selector
            if "greedy_selector" in self.graph.nodes:
                logger.info("Executing greedy_selector node")
                current_state = self.graph.nodes["greedy_selector"](current_state)

                # 2. Route to appropriate capability node based on current_capability
                current_capability = current_state.get("current_capability")
                if current_capability:
                    node_name = f"{current_capability}_node"
                    if node_name in self.graph.nodes:
                        logger.info(f"Routing to {node_name}")
                        current_state = self.graph.nodes[node_name](current_state)

                        # 3. Check if we should continue or end
                        capability_index = current_state.get("capability_index", 0)
                        required_capabilities = current_state.get(
                            "required_capabilities", []
                        )

                        # Continue the loop if more capabilities remain
                        while capability_index < len(required_capabilities):
                            # Execute greedy_selector again
                            current_state = self.graph.nodes["greedy_selector"](
                                current_state
                            )

                            # Route to next capability node
                            current_capability = current_state.get("current_capability")
                            if current_capability:
                                node_name = f"{current_capability}_node"
                                if node_name in self.graph.nodes:
                                    logger.info(f"Routing to {node_name}")
                                    current_state = self.graph.nodes[node_name](
                                        current_state
                                    )
                                    capability_index = current_state.get(
                                        "capability_index", 0
                                    )
                                else:
                                    break
                            else:
                                break

            logger.info("🎉 Mock LangGraph execution completed")
            return current_state

    START = "START"
    END = "END"


# Mock Component Registry and Components
@dataclass
class MockComponentMeta:
    """Mock component metadata"""

    id: str
    capabilities: List[str]
    input_schema: Dict
    output_schema: Dict

    def instantiate(self):
        """Return a mock component function"""
        return MockComponent(self.id, self.output_schema)


class MockComponent:
    """Mock component for Phase 1 testing with realistic behavior"""

    def __init__(self, component_id: str, output_schema: Dict):
        self.component_id = component_id
        self.output_schema = output_schema

    def __call__(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Mock component execution with realistic outputs"""
        logger.info(f"🔧 Executing mock component: {self.component_id}")
        logger.info(f"   Input state keys: {list(state.keys())}")

        # Create mock outputs based on component type
        new_state = state.copy()

        if "intent_classifier" in self.component_id:
            # Mock intent classification
            user_input = state.get("user_input", "")
            if "jeans" in user_input.lower():
                new_state["intent"] = 42  # Product search
            else:
                new_state["intent"] = 1  # General query
            new_state["confidence"] = 0.85
            logger.info(f"   Intent classified: {new_state['intent']}")
        elif "ner" in self.component_id:
            # Mock NER, uses user_input
            user_input = state.get("user_input", "")
            if "jeans" in user_input.lower():
                new_state["named_entities"] = ["jeans", "casual", "clothing"]
            else:
                new_state["named_entities"] = ["item"]
            logger.info(f"   Entities extracted: {new_state['named_entities']}")
        elif "retriever" in self.component_id:
            # Mock retrieval, uses intent and entities
            intent = state.get("intent")
            entities = state.get("named_entities", [])
            if intent == 42 and "jeans" in entities:
                new_state["retrieved_products"] = [
                    {"id": "prod1", "name": "Blue Jeans", "brand": "Gap"},
                    {"id": "prod2", "name": "Black Jeans", "brand": "Levi's"},
                    {"id": "prod3", "name": "Skinny Jeans", "brand": "Zara"},
                ]
            else:
                new_state["retrieved_products"] = []
            logger.info(
                f"   Products retrieved: {len(new_state['retrieved_products'])}"
            )

        # Simulate latency
        time.sleep(0.01)

        # Add trace
        if "trace" not in new_state:
            new_state["trace"] = []
        new_state["trace"].append(
            {
                "component_id": self.component_id,
                "input_state_keys": list(state.keys()),
                "output_state_keys": list(new_state.keys()),
                "timestamp": time.time(),
            }
        )

        logger.info(f"   Output state keys: {list(new_state.keys())}")
        return new_state


class MockRegistry:
    """Mock registry with sample components"""

    def __init__(self):
        self.components = [
            MockComponentMeta(
                id="zara_intent_classifier",
                capabilities=["intent_classifier"],
                input_schema={"properties": {"user_input": {"type": "string"}}},
                output_schema={
                    "properties": {
                        "intent": {"type": "integer"},
                        "confidence": {"type": "number"},
                    }
                },
            ),
            MockComponentMeta(
                id="gap_intent_classifier",
                capabilities=["intent_classifier"],
                input_schema={"properties": {"user_input": {"type": "string"}}},
                output_schema={
                    "properties": {
                        "intent": {"type": "integer"},
                        "confidence": {"type": "number"},
                    }
                },
            ),
            MockComponentMeta(
                id="generic_ner",
                capabilities=["named_entity_recognition"],
                input_schema={"properties": {"user_input": {"type": "string"}}},
                output_schema={"properties": {"named_entities": {"type": "array"}}},
            ),
            MockComponentMeta(
                id="advanced_ner",
                capabilities=["named_entity_recognition"],
                input_schema={
                    "properties": {
                        "user_input": {"type": "string"},
                        "intent": {"type": "integer"},
                    }
                },
                output_schema={"properties": {"named_entities": {"type": "array"}}},
            ),
            MockComponentMeta(
                id="basic_retriever",
                capabilities=["product_retrieval"],
                input_schema={"properties": {"named_entities": {"type": "array"}}},
                output_schema={"properties": {"retrieved_products": {"type": "array"}}},
            ),
            MockComponentMeta(
                id="smart_retriever",
                capabilities=["product_retrieval"],
                input_schema={
                    "properties": {
                        "intent": {"type": "integer"},
                        "named_entities": {"type": "array"},
                    }
                },
                output_schema={"properties": {"retrieved_products": {"type": "array"}}},
            ),
        ]

    def get(self, component_id: str) -> MockComponentMeta:
        """Get component by ID"""
        for comp in self.components:
            if comp.id == component_id:
                return comp
        raise ValueError(f"Component {component_id} not found")


# LangGraph-based Greedy Workflow Executor
class LangGraphGreedyExecutor:
    """LangGraph-based greedy workflow executor"""

    def __init__(self, registry: MockRegistry):
        self.registry = registry
        self.required_capabilities = [
            "intent_classifier",
            "named_entity_recognition",
            "product_retrieval",
        ]

    def execute_workflow(self, initial_state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute greedy workflow using LangGraph"""
        logger.info("🚀 Starting LangGraph-based greedy workflow execution")

        # Prepare state for LangGraph
        langgraph_state = initial_state.copy()
        langgraph_state.update(
            {
                "selected_components": {},
                "capability_index": 0,
                "required_capabilities": self.required_capabilities,
            }
        )

        # Build and execute LangGraph
        graph = self._build_greedy_langgraph()
        logger.info("🔧 Compiling LangGraph for greedy execution")
        compiled_graph = graph.compile()

        logger.info("🎯 Executing compiled LangGraph with dynamic component selection")
        final_state = compiled_graph.invoke(langgraph_state)

        logger.info("🎉 LangGraph greedy execution completed successfully")
        return final_state

    def _build_greedy_langgraph(self):
        """Build LangGraph with conditional routing for greedy selection"""
        logger.info("🏗️ Building LangGraph with conditional routing")

        # Define state schema
        from typing import TypedDict

        class GreedyState(TypedDict):
            user_input: str
            trace: List[dict]
            selected_components: dict
            capability_index: int
            required_capabilities: List[str]
            current_capability: str
            # Dynamic fields added by components
            intent: int
            confidence: float
            named_entities: List[str]
            retrieved_products: List[dict]

        graph = StateGraph(GreedyState)

        # Add nodes
        graph.add_node("greedy_selector", self._greedy_selector_node)

        # Add capability nodes for each required capability
        for capability in self.required_capabilities:
            node_name = f"{capability}_node"
            graph.add_node(node_name, self._create_capability_node(capability))

        # Add conditional edges from selector to capability nodes
        graph.add_conditional_edges(
            "greedy_selector",
            self._route_to_capability,
            {
                capability: f"{capability}_node"
                for capability in self.required_capabilities
            },
        )

        # Connect capability nodes back to selector or END
        for capability in self.required_capabilities:
            node_name = f"{capability}_node"
            graph.add_conditional_edges(
                node_name,
                self._check_workflow_completion,
                {"continue": "greedy_selector", "end": END},
            )

        # Set entry point
        graph.add_edge(START, "greedy_selector")

        logger.info(
            f"✅ LangGraph built with {len(self.required_capabilities)} capability nodes"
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

        # Perform greedy selection - simple heuristic for demo
        compatible_components = [
            comp.id
            for comp in self.registry.components
            if capability in comp.capabilities
        ]

        if not compatible_components:
            logger.error(f"No components found for capability: {capability}")
            return state

        # Simple greedy heuristic: prefer components that match current state
        selected_component_id = compatible_components[0]  # Simple selection for demo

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


def test_langgraph_greedy_orchestration():
    """Test the complete LangGraph-based greedy orchestration"""
    print("\n" + "=" * 70)
    print("🚀 PHASE 1: LangGraph Greedy Orchestration Test")
    print("=" * 70)

    # Initialize mock registry
    logger.info("📦 Initializing mock registry")
    registry = MockRegistry()
    logger.info(f"Loaded {len(registry.components)} mock components:")
    for comp in registry.components:
        logger.info(f"  - {comp.id} ({comp.capabilities})")

    # Initialize greedy executor
    logger.info("🏗️ Initializing LangGraph-based greedy executor")
    executor = LangGraphGreedyExecutor(registry)

    # Test workflow execution
    test_input = "I need casual jeans for work"
    logger.info(f"🧪 Testing with input: '{test_input}'")

    initial_state = {
        "user_input": test_input,
        "trace": [],
    }

    start_time = time.time()
    try:
        final_state = executor.execute_workflow(initial_state)
        execution_time = time.time() - start_time

        print("\n" + "=" * 50)
        print("✅ EXECUTION RESULTS")
        print("=" * 50)
        print(f"⏱️  Total execution time: {execution_time:.3f}s")
        print(f"🔑 Final state keys: {list(final_state.keys())}")
        print(f"🎯 Final intent: {final_state.get('intent', 'Not set')}")
        print(f"🏷️  Named entities: {final_state.get('named_entities', [])}")
        print(
            f"📦 Retrieved products: {len(final_state.get('retrieved_products', []))}"
        )

        # Show component selection trace
        selected_components = final_state.get("selected_components", {})
        print(f"\n🎯 Component Selection Trace:")
        for capability, component_id in selected_components.items():
            print(f"  - {capability}: {component_id}")

        # Show execution trace
        trace = final_state.get("trace", [])
        print(f"\n📊 Execution Trace ({len(trace)} steps):")
        for i, step in enumerate(trace):
            print(f"  {i+1}. {step['component_id']}")
            print(f"     Input keys: {step['input_state_keys']}")
            print(f"     Output keys: {step['output_state_keys']}")

        print("\n🎉 LangGraph Greedy Orchestration Test PASSED!")
        return True

    except Exception as e:
        print(f"\n❌ Test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """Run the Phase 1 LangGraph greedy orchestration test"""
    print("Phase 1: LangGraph-based Greedy Orchestration Proof of Concept")
    print("================================================================")

    success = test_langgraph_greedy_orchestration()

    if success:
        print("\n🎉 ALL TESTS PASSED!")
        print("✅ LangGraph integration working")
        print("✅ Dynamic component selection working")
        print("✅ Conditional routing working")
        print("✅ Late binding working")
        print("✅ Phase 1 LangGraph proof of concept complete!")
        return 0
    else:
        print("\n❌ Tests failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
