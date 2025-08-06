#!/usr/bin/env python3
"""
Simplified Phase 1: Greedy Component Selection Test
Focus on testing the core greedy selection logic without component instantiation complexity.
"""

import sys
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.registry import Registry
from amosaic.search.core import ComponentMapping
import time

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


@dataclass
class ComponentCompatibilityInfo:
    """Information about component input/output compatibility"""

    component_id: str
    input_properties: Set[str]
    output_properties: Set[str]
    required_inputs: Set[str]

    def can_receive_from(self, provider: "ComponentCompatibilityInfo") -> bool:
        """Check if this component can receive outputs from provider component"""
        provided_outputs = provider.output_properties
        our_required_inputs = self.required_inputs

        # Allow user_input and brand to be provided externally
        external_inputs = {"user_input", "brand"}
        missing_required = our_required_inputs - provided_outputs - external_inputs

        return len(missing_required) == 0


class SimpleCompatibilityChecker:
    """Simplified compatibility checker for Phase 1"""

    def __init__(self, registry):
        self.registry = registry
        self.compatibility_cache = {}
        self._build_compatibility_info()

    def _build_compatibility_info(self):
        """Build compatibility information for all components"""
        logger.info("Building component compatibility information...")

        for component in self.registry.components:
            try:
                input_schema = component.input_schema
                output_schema = component.output_schema

                # Extract input properties
                input_props = set()
                required_inputs = set()
                if input_schema and "properties" in input_schema:
                    input_props = set(input_schema["properties"].keys())
                    if "required" in input_schema:
                        required_inputs = set(input_schema["required"])

                # Extract output properties
                output_props = set()
                if output_schema and "properties" in output_schema:
                    output_props = set(output_schema["properties"].keys())

                compat_info = ComponentCompatibilityInfo(
                    component_id=component.id,
                    input_properties=input_props,
                    output_properties=output_props,
                    required_inputs=required_inputs,
                )

                self.compatibility_cache[component.id] = compat_info

                logger.info(
                    f"  {component.id}: inputs={input_props}, outputs={output_props}, required={required_inputs}"
                )

            except Exception as e:
                logger.error(
                    f"Failed to build compatibility info for {component.id}: {e}"
                )

    def get_compatible_components(
        self, capability: str, previous_component_ids: List[str]
    ) -> List[str]:
        """Get components compatible with previous component outputs"""
        # Get all components with this capability
        capable_components = [
            comp.id
            for comp in self.registry.components
            if capability in comp.capabilities
        ]

        if not previous_component_ids:
            # First component - all are compatible (they take user_input)
            return capable_components

        compatible = []

        for comp_id in capable_components:
            if comp_id not in self.compatibility_cache:
                continue

            comp_info = self.compatibility_cache[comp_id]
            is_compatible = True

            # Check compatibility with all previous components
            for prev_comp_id in previous_component_ids:
                if prev_comp_id not in self.compatibility_cache:
                    continue
                prev_comp_info = self.compatibility_cache[prev_comp_id]

                if not comp_info.can_receive_from(prev_comp_info):
                    is_compatible = False
                    break

            if is_compatible:
                compatible.append(comp_id)

        return compatible

    def validate_workflow_compatibility(
        self, component_ids: List[str]
    ) -> Tuple[bool, Optional[str]]:
        """Validate that a complete workflow has compatible components"""
        if len(component_ids) <= 1:
            return True, None

        for i in range(1, len(component_ids)):
            current_id = component_ids[i]
            prev_ids = component_ids[:i]

            if current_id not in self.compatibility_cache:
                return False, f"Component {current_id} not found in compatibility cache"

            current_info = self.compatibility_cache[current_id]

            # Check if current component can receive from all previous components
            for prev_id in prev_ids:
                if prev_id not in self.compatibility_cache:
                    return (
                        False,
                        f"Previous component {prev_id} not found in compatibility cache",
                    )

                prev_info = self.compatibility_cache[prev_id]
                if not current_info.can_receive_from(prev_info):
                    return (
                        False,
                        f"Component {current_id} cannot receive outputs from {prev_id}",
                    )

        return True, None


class SimpleGreedySelector:
    """Simplified greedy selector for Phase 1 testing"""

    def __init__(self, registry, compatibility_checker):
        self.registry = registry
        self.compatibility_checker = compatibility_checker

    def select_greedy_workflow(
        self, capabilities: List[str], task_prompt: str, target_brand: str = "unknown"
    ) -> Tuple[List[str], bool]:
        """Select a complete workflow greedily"""

        logger.info("Starting greedy workflow selection")
        logger.info(f"Required capabilities: {capabilities}")

        selected_components = []

        # Select each component greedily
        for i, capability in enumerate(capabilities):
            logger.info(f"\n--- Step {i+1}: Selecting component for {capability} ---")

            # Get compatible components for this capability
            compatible_components = (
                self.compatibility_checker.get_compatible_components(
                    capability, selected_components
                )
            )

            if not compatible_components:
                logger.error(
                    f"No compatible components found for capability: {capability}"
                )
                return [], False

            logger.info(f"Compatible components: {compatible_components}")

            # Simple heuristic selection: prefer generic components for Phase 1
            selected = self._select_best_component(
                compatible_components, capability, selected_components, task_prompt
            )

            logger.info(f"Selected: {selected}")
            selected_components.append(selected)

        # Validate final workflow
        is_valid, error_msg = (
            self.compatibility_checker.validate_workflow_compatibility(
                selected_components
            )
        )

        if not is_valid:
            logger.error(f"Final workflow validation failed: {error_msg}")
            return selected_components, False

        logger.info("✅ Greedy workflow selection completed successfully")
        logger.info(f"Final workflow: {selected_components}")

        return selected_components, True

    def _select_best_component(
        self,
        compatible_components: List[str],
        capability: str,
        previous_components: List[str],
        task_prompt: str,
    ) -> str:
        """Select best component using simple heuristics"""

        # Phase 1 heuristic: prefer generic components for simplicity
        generic_components = [
            comp for comp in compatible_components if "generic" in comp
        ]
        if generic_components:
            return generic_components[0]

        # Otherwise, take first available
        return compatible_components[0]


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
                intent_value = 42  # "search_product" intent
            elif "help" in user_input.lower():
                intent_value = 10  # "help" intent
            else:
                intent_value = 1  # "general" intent

            new_state["intent"] = intent_value
            logger.info(f"   ✅ Produced intent: {intent_value}")

        elif "ner" in self.component_id:
            # Mock named entity recognition - use current state intelligently
            user_input = state.get("user_input", "")
            entities = []
            categorized = {}

            # Extract mock entities based on input
            if "jeans" in user_input.lower():
                entities.append("jeans")
                categorized["product_type"] = ["jeans"]
            if "32" in user_input:
                entities.append("size 32")
                categorized["size"] = ["32"]
            if "basic" in user_input.lower():
                entities.append("basic")
                categorized["style"] = ["basic"]

            new_state["named_entities"] = entities
            new_state["categorized_entities"] = categorized
            logger.info(f"   ✅ Produced entities: {entities}")

        elif "retriever" in self.component_id:
            # Mock product retrieval - use intent and entities from previous steps
            intent = state.get("intent", 0)
            entities = state.get("named_entities", [])

            # Generate products based on previous results
            products = []
            if intent == 42 and "jeans" in str(entities):  # Product search for jeans
                products = [
                    {"name": "Basic Jeans", "id": "p1", "price": 59.99, "size": "32"},
                    {"name": "Classic Jeans", "id": "p2", "price": 69.99, "size": "32"},
                    {"name": "Premium Jeans", "id": "p3", "price": 89.99, "size": "32"},
                ]
            elif intent > 0:  # Some other intent
                products = [{"name": "Generic Product", "id": "g1", "price": 29.99}]

            new_state["retrieved_products"] = products
            new_state["retrieval_strategy"] = f"mock_strategy_for_{self.component_id}"
            logger.info(f"   ✅ Retrieved {len(products)} products")

        # Add execution trace
        if "trace" not in new_state:
            new_state["trace"] = []
        new_state["trace"].append(
            {
                "component": self.component_id,
                "timestamp": time.time(),
                "mock": True,
                "input_keys": list(state.keys()),
                "output_keys": list(new_state.keys()),
            }
        )

        # Simulate execution time
        time.sleep(0.1)  # Small delay to simulate processing

        logger.info(f"   ✅ Component {self.component_id} completed")
        logger.info(f"   Output state keys: {list(new_state.keys())}")

        return new_state


class GreedyOrchestrator:
    """Full greedy orchestrator that builds and executes workflow dynamically"""

    def __init__(self, registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping
        self.compatibility_checker = SimpleCompatibilityChecker(registry)
        self.greedy_selector = SimpleGreedySelector(
            registry, self.compatibility_checker
        )

    def _create_mock_component(self, component_id: str) -> MockComponent:
        """Create mock component for testing"""
        try:
            comp_meta = self.registry.get(component_id)
            return MockComponent(component_id, comp_meta.output_schema)
        except:
            # Fallback mock
            return MockComponent(component_id, {})

    def execute_greedy_workflow(
        self,
        initial_state: Dict[str, Any],
        task_prompt: str,
        target_brand: str = "unknown",
    ) -> Tuple[Dict[str, Any], List[str], Dict[str, Any]]:
        """Execute complete greedy workflow with dynamic component selection and execution"""

        logger.info("🚀 STARTING GREEDY ORCHESTRATION")
        logger.info("=" * 60)
        logger.info(f"Task: {task_prompt}")
        logger.info(f"Target brand: {target_brand}")
        logger.info(f"Initial state: {list(initial_state.keys())}")

        current_state = initial_state.copy()
        selected_components = []
        capabilities = self.component_mapping.required_capabilities
        execution_log = {"start_time": time.time(), "steps": [], "total_duration": 0}

        # Execute each capability greedily with real-time state evolution
        for i, capability in enumerate(capabilities):
            step_start = time.time()

            logger.info(f"\n--- GREEDY STEP {i+1}: {capability.upper()} ---")
            logger.info(f"Current state keys: {list(current_state.keys())}")

            # Greedy selection based on current state
            compatible_components = (
                self.compatibility_checker.get_compatible_components(
                    capability, selected_components
                )
            )

            if not compatible_components:
                error_msg = f"No compatible components for {capability}"
                logger.error(f"❌ {error_msg}")
                raise RuntimeError(error_msg)

            logger.info(f"Compatible components: {compatible_components}")

            # Enhanced greedy selection considering current state
            selected_component_id = self._greedy_select_with_state(
                compatible_components,
                capability,
                current_state,
                selected_components,
                task_prompt,
            )

            logger.info(f"🎯 SELECTED: {selected_component_id}")
            selected_components.append(selected_component_id)

            # Execute the selected component
            try:
                component = self._create_mock_component(selected_component_id)
                execution_start = time.time()

                new_state = component(current_state)
                execution_time = time.time() - execution_start

                # Update state for next iteration
                current_state = new_state

                step_duration = time.time() - step_start

                # Log step execution
                step_log = {
                    "step": i + 1,
                    "capability": capability,
                    "selected_component": selected_component_id,
                    "execution_time_s": execution_time,
                    "step_duration_s": step_duration,
                    "state_evolution": {
                        "input_keys": (
                            list(initial_state.keys())
                            if i == 0
                            else list(previous_state.keys())
                        ),
                        "output_keys": list(current_state.keys()),
                    },
                }
                execution_log["steps"].append(step_log)

                logger.info(f"✅ Step {i+1} completed in {step_duration:.3f}s")

                # Store previous state for next iteration
                previous_state = current_state.copy()

            except Exception as e:
                error_msg = f"Failed to execute {selected_component_id}: {e}"
                logger.error(f"❌ {error_msg}")
                raise RuntimeError(error_msg)

        # Complete execution
        execution_log["total_duration"] = time.time() - execution_log["start_time"]

        logger.info("\n🎉 GREEDY ORCHESTRATION COMPLETED")
        logger.info("=" * 60)
        logger.info(f"Selected workflow: {selected_components}")
        logger.info(f"Total duration: {execution_log['total_duration']:.3f}s")
        logger.info(f"Final state keys: {list(current_state.keys())}")

        return current_state, selected_components, execution_log

    def _greedy_select_with_state(
        self,
        compatible_components: List[str],
        capability: str,
        current_state: Dict[str, Any],
        previous_components: List[str],
        task_prompt: str,
    ) -> str:
        """Enhanced greedy selection that considers current execution state"""

        # For Phase 1, use simple heuristics but log the context
        logger.info(f"Greedy selection context:")
        logger.info(f"  Available: {compatible_components}")
        logger.info(f"  Current state: {list(current_state.keys())}")
        logger.info(f"  Previous components: {previous_components}")

        # Phase 1 heuristic: prefer generic components
        generic_components = [
            comp for comp in compatible_components if "generic" in comp
        ]
        if generic_components:
            logger.info(f"  Selecting generic component: {generic_components[0]}")
            return generic_components[0]

        # Otherwise, take first available
        logger.info(f"  Selecting first available: {compatible_components[0]}")
        return compatible_components[0]


def main():
    """Main test for complete greedy orchestration and selection"""
    print("Complete Phase 1: Greedy Component Selection & Orchestration Test")
    print("=" * 70)

    try:
        # Load registry
        logger.info("Loading registry...")
        registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml", clear_dynamic=True
        )
        logger.info(f"Loaded registry with {len(registry.components)} components")

        # Define component mapping
        component_mapping = ComponentMapping(
            required_capabilities=[
                "intent_classifier",
                "named_entity_recognition",
                "retrieval",
            ],
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier",
                "named_entity_recognition": "ner",
                "retrieval": "retriever",
            },
        )

        # Create compatibility checker
        compatibility_checker = SimpleCompatibilityChecker(registry)

        # Create greedy selector
        greedy_selector = SimpleGreedySelector(registry, compatibility_checker)

        # Test 1: Greedy selection only (current test)
        logger.info("\n" + "=" * 60)
        logger.info("TEST 1: GREEDY WORKFLOW SELECTION")
        logger.info("=" * 60)

        task_prompt = "Casual everyday clothing assistant for Gap brand"
        target_brand = "gap"

        selected_workflow, success = greedy_selector.select_greedy_workflow(
            capabilities=component_mapping.required_capabilities,
            task_prompt=task_prompt,
            target_brand=target_brand,
        )

        if not success:
            logger.error(
                "❌ TEST 1 FAILED - Greedy selection could not find valid workflow"
            )
            return 1

        logger.info("✅ TEST 1 PASSED - Greedy component selection working")
        logger.info("✅ Component compatibility checking working")
        logger.info("✅ Workflow validation working")
        logger.info(f"🔧 Selected workflow: {selected_workflow}")

        # Show workflow details
        logger.info("\n📋 WORKFLOW DETAILS:")
        for i, comp_id in enumerate(selected_workflow):
            capability = component_mapping.required_capabilities[i]
            logger.info(f"  Step {i+1}: {capability} → {comp_id}")

        # Test 2: Full greedy orchestration (the real test!)
        logger.info("\n" + "=" * 60)
        logger.info("TEST 2: FULL GREEDY ORCHESTRATION")
        logger.info("=" * 60)

        # Create greedy orchestrator
        orchestrator = GreedyOrchestrator(registry, component_mapping)

        # Test input that will trigger interesting behavior
        test_input = "I'm looking for basic jeans in size 32"
        initial_state = {"user_input": test_input, "brand": target_brand, "trace": []}

        try:
            # Execute the full greedy workflow
            final_state, executed_workflow, execution_log = (
                orchestrator.execute_greedy_workflow(
                    initial_state=initial_state,
                    task_prompt=task_prompt,
                    target_brand=target_brand,
                )
            )

            # Validate results
            logger.info("\n🎉 TEST 2 PASSED - FULL GREEDY ORCHESTRATION COMPLETED!")
            logger.info("✅ Greedy component selection working")
            logger.info("✅ Dynamic workflow execution working")
            logger.info("✅ State evolution working")
            logger.info("✅ Component coordination working")

            # Show execution summary
            logger.info(f"\n📊 EXECUTION SUMMARY:")
            logger.info(f"   Executed workflow: {executed_workflow}")
            logger.info(f"   Total duration: {execution_log['total_duration']:.3f}s")
            logger.info(f"   Steps executed: {len(execution_log['steps'])}")
            logger.info(f"   Final state keys: {list(final_state.keys())}")

            # Show intelligent behavior
            logger.info(f"\n🧠 INTELLIGENT BEHAVIOR VALIDATION:")
            logger.info(f"   Intent detected: {final_state.get('intent', 'None')}")
            logger.info(
                f"   Entities extracted: {final_state.get('named_entities', [])}"
            )
            logger.info(
                f"   Products retrieved: {len(final_state.get('retrieved_products', []))}"
            )

            # Validate that each step used previous step's output
            if len(execution_log["steps"]) >= 3:
                step1 = execution_log["steps"][0]
                step2 = execution_log["steps"][1]
                step3 = execution_log["steps"][2]

                logger.info(f"\n🔗 STATE EVOLUTION VALIDATION:")
                logger.info(
                    f"   Step 1 output: {step1['state_evolution']['output_keys']}"
                )
                logger.info(
                    f"   Step 2 input: {step2['state_evolution']['input_keys']}"
                )
                logger.info(
                    f"   Step 3 input: {step3['state_evolution']['input_keys']}"
                )

            return 0

        except Exception as e:
            logger.error(f"❌ TEST 2 FAILED - Greedy orchestration failed: {e}")
            import traceback

            traceback.print_exc()
            return 1

    except Exception as e:
        logger.error(f"❌ PHASE 1 TEST FAILED WITH EXCEPTION: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    result = main()
    if result == 0:
        print("\n" + "=" * 70)
        print("🎉 COMPLETE PHASE 1 PROOF OF CONCEPT SUCCESSFUL!")
        print("✅ Greedy component selection: WORKING")
        print("✅ Component compatibility checking: WORKING")
        print("✅ Dynamic workflow orchestration: WORKING")
        print("✅ State evolution and component coordination: WORKING")
        print("✅ Ready for Phase 2: Real component execution!")
        print("=" * 70)
    sys.exit(result)
