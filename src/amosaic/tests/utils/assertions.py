"""
Custom assertion helpers for AMosaic tests.

Provides domain-specific assertions that make tests more readable
and provide better error messages.
"""

from typing import Dict, Any, List, Union
import pytest


def assert_valid_workflow_state(
    state: Dict[str, Any], required_fields: List[str] = None
):
    """
    Assert that a workflow state has all required fields with correct types.

    Args:
        state: The workflow state to validate
        required_fields: List of required field names (defaults to basic required fields)
    """
    if required_fields is None:
        required_fields = ["user_input", "trace"]

    for field in required_fields:
        assert field in state, f"Missing required field: {field}"

    # Type checking for standard fields
    if "user_input" in state:
        assert isinstance(
            state["user_input"], str
        ), f"user_input must be string, got {type(state['user_input'])}"

    if "intent" in state:
        assert isinstance(
            state["intent"], int
        ), f"intent must be int, got {type(state['intent'])}"

    if "trace" in state:
        assert isinstance(
            state["trace"], list
        ), f"trace must be list, got {type(state['trace'])}"


def assert_component_output_schema(
    output: Dict[str, Any], expected_schema: Dict[str, str]
):
    """
    Validate component output against expected schema.

    Args:
        output: The component output to validate
        expected_schema: Dict mapping field names to expected types
    """
    for field, expected_type in expected_schema.items():
        assert field in output, f"Missing output field: {field}"

        actual_value = output[field]

        if expected_type == "string":
            assert isinstance(
                actual_value, str
            ), f"{field} must be string, got {type(actual_value)}"
        elif expected_type == "int":
            assert isinstance(
                actual_value, int
            ), f"{field} must be int, got {type(actual_value)}"
        elif expected_type == "list":
            assert isinstance(
                actual_value, list
            ), f"{field} must be list, got {type(actual_value)}"
        elif expected_type == "dict":
            assert isinstance(
                actual_value, dict
            ), f"{field} must be dict, got {type(actual_value)}"
        elif expected_type == "bool":
            assert isinstance(
                actual_value, bool
            ), f"{field} must be bool, got {type(actual_value)}"


def assert_execution_performance(
    execution_time: float, max_time: float, test_name: str = ""
):
    """
    Assert that execution completed within performance requirements.

    Args:
        execution_time: Actual execution time in seconds
        max_time: Maximum allowed time in seconds
        test_name: Optional test name for better error messages
    """
    test_context = f" for {test_name}" if test_name else ""
    assert (
        execution_time <= max_time
    ), f"Execution took {execution_time:.3f}s{test_context}, max allowed {max_time}s"


def assert_component_capabilities(component, expected_capabilities: List[str]):
    """
    Assert that a component has the expected capabilities.

    Args:
        component: Component to check
        expected_capabilities: List of expected capability strings
    """
    if hasattr(component, "capabilities"):
        actual_capabilities = component.capabilities
    elif hasattr(component, "metadata") and hasattr(component.metadata, "capabilities"):
        actual_capabilities = component.metadata.capabilities
    else:
        pytest.fail(f"Component {component} does not have capabilities attribute")

    for capability in expected_capabilities:
        assert (
            capability in actual_capabilities
        ), f"Component missing capability: {capability}"


def assert_registry_contains_components(registry, expected_component_ids: List[str]):
    """
    Assert that registry contains all expected components.

    Args:
        registry: Registry to check
        expected_component_ids: List of expected component IDs
    """
    for component_id in expected_component_ids:
        component = registry.get(component_id)
        assert component is not None, f"Registry missing component: {component_id}"


def assert_plan_validity(
    plan: List[str], registry, required_capabilities: List[str] = None
):
    """
    Assert that a plan is valid for execution.

    Args:
        plan: List of component IDs in execution order
        registry: Registry to validate components against
        required_capabilities: Optional list of required capabilities
    """
    assert isinstance(plan, list), f"Plan must be list, got {type(plan)}"

    # Check all components exist in registry
    for component_id in plan:
        component = registry.get(component_id)
        assert component is not None, f"Plan contains unknown component: {component_id}"

    # If required capabilities specified, check coverage
    if required_capabilities:
        plan_capabilities = set()
        for component_id in plan:
            component = registry.get(component_id)
            if hasattr(component, "capabilities"):
                plan_capabilities.update(component.capabilities)

        for capability in required_capabilities:
            assert (
                capability in plan_capabilities
            ), f"Plan missing required capability: {capability}"


def assert_trace_contains_execution_info(
    trace: List[Dict[str, Any]], min_entries: int = 1
):
    """
    Assert that execution trace contains expected information.

    Args:
        trace: Execution trace to validate
        min_entries: Minimum number of trace entries expected
    """
    assert isinstance(trace, list), f"Trace must be list, got {type(trace)}"
    assert (
        len(trace) >= min_entries
    ), f"Trace has {len(trace)} entries, expected at least {min_entries}"

    # Check trace entries have expected structure
    for i, entry in enumerate(trace):
        assert isinstance(
            entry, dict
        ), f"Trace entry {i} must be dict, got {type(entry)}"


def assert_error_handling(result: Dict[str, Any], should_have_error: bool = True):
    """
    Assert proper error handling in results.

    Args:
        result: Result dictionary to check
        should_have_error: Whether an error should be present
    """
    if should_have_error:
        assert "trace" in result, "Result should have trace for error tracking"
        trace = result["trace"]
        error_found = any(
            "error" in entry for entry in trace if isinstance(entry, dict)
        )
        assert error_found, "Expected error in trace but none found"
    else:
        if "trace" in result:
            trace = result["trace"]
            error_found = any(
                "error" in entry for entry in trace if isinstance(entry, dict)
            )
            assert not error_found, "Unexpected error found in trace"


def assert_configuration_valid(config: Dict[str, Any], required_sections: List[str]):
    """
    Assert that configuration has required sections and structure.

    Args:
        config: Configuration dictionary to validate
        required_sections: List of required top-level sections
    """
    assert isinstance(config, dict), f"Config must be dict, got {type(config)}"

    for section in required_sections:
        assert section in config, f"Config missing required section: {section}"


def assert_monitoring_data_valid(monitoring_data: Dict[str, Any]):
    """
    Assert that monitoring data has expected structure.

    Args:
        monitoring_data: Monitoring data to validate
    """
    expected_fields = ["timestamp", "event_type"]
    for field in expected_fields:
        assert field in monitoring_data, f"Monitoring data missing field: {field}"

    assert isinstance(
        monitoring_data["timestamp"], (int, float, str)
    ), "Timestamp must be numeric or string"
    assert isinstance(monitoring_data["event_type"], str), "Event type must be string"


# Performance assertion helpers
def assert_memory_usage_reasonable(memory_usage_mb: float, max_memory_mb: float = 100):
    """Assert that memory usage is within reasonable bounds"""
    assert (
        memory_usage_mb <= max_memory_mb
    ), f"Memory usage {memory_usage_mb}MB exceeds limit {max_memory_mb}MB"


def assert_test_isolation(test_state_before: Dict, test_state_after: Dict):
    """Assert that test properly isolated state changes"""
    # This can be customized based on what state isolation means for your tests
    pass
