"""
Test helper functions for AMosaic tests.

Provides utility functions for common test operations like
file creation, mocking, and test data management.
"""

import tempfile
import yaml
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
from unittest.mock import Mock, patch, MagicMock
import time
import os


def create_temp_yaml_file(data: Dict[str, Any], suffix: str = ".yaml") -> str:
    """
    Create a temporary YAML file with given data.

    Args:
        data: Data to write to YAML file
        suffix: File suffix (default: .yaml)

    Returns:
        Path to created temporary file
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False) as f:
        yaml.dump(data, f)
        return f.name


def create_temp_json_file(data: Dict[str, Any], suffix: str = ".json") -> str:
    """
    Create a temporary JSON file with given data.

    Args:
        data: Data to write to JSON file
        suffix: File suffix (default: .json)

    Returns:
        Path to created temporary file
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=suffix, delete=False) as f:
        json.dump(data, f)
        return f.name


def create_temp_directory_with_files(
    files: Dict[str, Union[str, Dict]], base_name: str = "test_dir"
) -> str:
    """
    Create a temporary directory with specified files.

    Args:
        files: Dict mapping filenames to content (str) or data (dict for YAML)
        base_name: Base name for temporary directory

    Returns:
        Path to created temporary directory
    """
    temp_dir = tempfile.mkdtemp(prefix=base_name)

    for filename, content in files.items():
        file_path = Path(temp_dir) / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(content, dict):
            # Write as YAML
            with open(file_path, "w") as f:
                yaml.dump(content, f)
        else:
            # Write as text
            with open(file_path, "w") as f:
                f.write(content)

    return temp_dir


def cleanup_temp_files(*file_paths: str):
    """
    Clean up temporary files.

    Args:
        *file_paths: Paths to files to clean up
    """
    for file_path in file_paths:
        try:
            Path(file_path).unlink()
        except FileNotFoundError:
            pass


def cleanup_temp_directory(dir_path: str):
    """
    Clean up temporary directory and all contents.

    Args:
        dir_path: Path to directory to clean up
    """
    import shutil

    try:
        shutil.rmtree(dir_path)
    except FileNotFoundError:
        pass


def mock_component_with_behavior(
    component_id: str,
    capabilities: List[str],
    execute_behavior: Optional[callable] = None,
    should_fail: bool = False,
):
    """
    Create a mock component with specific behavior.

    Args:
        component_id: Component ID
        capabilities: List of capabilities
        execute_behavior: Custom execute function
        should_fail: Whether execute should raise exception

    Returns:
        Mock component
    """
    component = Mock()
    component.id = component_id
    component.capabilities = capabilities

    if should_fail:
        component.execute.side_effect = Exception(f"Component {component_id} failed")
    elif execute_behavior:
        component.execute.side_effect = execute_behavior
    else:
        # Default behavior: add processed flag
        def default_execute(state):
            return {**state, f"{component_id}_processed": True}

        component.execute.side_effect = default_execute

    return component


def create_mock_registry_with_components(component_specs: List[Dict[str, Any]]):
    """
    Create a mock registry with specified components.

    Args:
        component_specs: List of dicts with 'id', 'capabilities', and optional 'behavior'

    Returns:
        Mock registry
    """
    registry = Mock()
    components = {}

    for spec in component_specs:
        component_id = spec["id"]
        capabilities = spec.get("capabilities", [])
        behavior = spec.get("behavior")
        should_fail = spec.get("should_fail", False)

        component = mock_component_with_behavior(
            component_id, capabilities, behavior, should_fail
        )
        components[component_id] = component

    def get_component(comp_id):
        return components.get(comp_id)

    def get_components_by_capability(capability):
        return [comp for comp in components.values() if capability in comp.capabilities]

    registry.components = list(components.values())
    registry.get.side_effect = get_component
    registry.get_components_by_capability.side_effect = get_components_by_capability
    registry.list_components.return_value = list(components.keys())

    return registry


def measure_execution_time(func, *args, **kwargs):
    """
    Measure execution time of a function.

    Args:
        func: Function to measure
        *args: Function arguments
        **kwargs: Function keyword arguments

    Returns:
        Tuple of (result, execution_time_seconds)
    """
    start_time = time.time()
    result = func(*args, **kwargs)
    end_time = time.time()
    execution_time = end_time - start_time
    return result, execution_time


def create_test_configuration(
    component_paths: List[str] = None,
    pipeline_type: str = "generic",
    planner_type: str = "random",
    monitoring_enabled: bool = False,
) -> Dict[str, Any]:
    """
    Create a test configuration with common settings.

    Args:
        component_paths: List of component paths
        pipeline_type: Type of pipeline
        planner_type: Type of planner
        monitoring_enabled: Whether to enable monitoring

    Returns:
        Configuration dictionary
    """
    if component_paths is None:
        component_paths = []

    return {
        "registry": {
            "component_paths": component_paths,
            "metadata": {"validation": True},
        },
        "pipeline": {
            "type": pipeline_type,
            "planner": {"type": planner_type},
            "orchestrator": {"monitoring_enabled": monitoring_enabled},
            "evaluation": {},
        },
        "monitoring": {"enabled": monitoring_enabled, "level": "INFO"},
    }


def mock_langgraph_execution(return_state: Dict[str, Any]):
    """
    Mock LangGraph execution for testing orchestrator.

    Args:
        return_state: State to return from graph execution

    Returns:
        Context manager for mocking LangGraph
    """

    def mock_graph_execution():
        mock_builder = Mock()
        mock_graph = Mock()
        mock_graph.invoke.return_value = return_state
        mock_builder.compile.return_value = mock_graph
        return mock_builder

    return patch(
        "src.amosaic.orchestrator.StateGraph",
        side_effect=lambda x: mock_graph_execution(),
    )


def assert_log_messages(mock_logger, expected_messages: List[str], level: str = "info"):
    """
    Assert that specific log messages were called.

    Args:
        mock_logger: Mock logger object
        expected_messages: List of expected message substrings
        level: Log level to check (info, warning, error, debug)
    """
    log_method = getattr(mock_logger, level)

    for expected_msg in expected_messages:
        found = False
        for call in log_method.call_args_list:
            if expected_msg in str(call):
                found = True
                break
        assert found, f"Expected log message not found: {expected_msg}"


def create_sample_component_yaml(
    component_id: str, capabilities: List[str], additional_fields: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Create sample component YAML data.

    Args:
        component_id: Component ID
        capabilities: List of capabilities
        additional_fields: Additional fields to include

    Returns:
        Component YAML data as dictionary
    """
    component_data = {
        "id": component_id,
        "name": f"Test {component_id.title()}",
        "version": "1.0.0",
        "capabilities": capabilities,
        "input_schema": {"user_input": "string"},
        "output_schema": {"result": "string"},
        "tags": ["test"],
        "author": "test_author",
    }

    if additional_fields:
        component_data.update(additional_fields)

    return component_data


def wait_for_condition(condition_func, timeout: float = 5.0, interval: float = 0.1):
    """
    Wait for a condition to become true.

    Args:
        condition_func: Function that returns True when condition is met
        timeout: Maximum time to wait in seconds
        interval: Check interval in seconds

    Raises:
        TimeoutError: If condition not met within timeout
    """
    start_time = time.time()

    while time.time() - start_time < timeout:
        if condition_func():
            return
        time.sleep(interval)

    raise TimeoutError(f"Condition not met within {timeout} seconds")


def set_test_environment_variables(env_vars: Dict[str, str]):
    """
    Set environment variables for testing.

    Args:
        env_vars: Dictionary of environment variables to set

    Returns:
        Context manager that restores original values
    """
    original_values = {}

    class EnvContext:
        def __enter__(self):
            for key, value in env_vars.items():
                original_values[key] = os.environ.get(key)
                os.environ[key] = value
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            for key in env_vars.keys():
                if original_values[key] is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = original_values[key]

    return EnvContext()


def create_test_trace_entries(num_entries: int = 3) -> List[Dict[str, Any]]:
    """
    Create sample trace entries for testing.

    Args:
        num_entries: Number of trace entries to create

    Returns:
        List of trace entries
    """
    entries = []
    for i in range(num_entries):
        entries.append(
            {
                "component": f"component_{i}",
                "timestamp": time.time() + i,
                "duration": 0.1 + i * 0.05,
                "status": "success",
            }
        )
    return entries


def verify_test_isolation(test_name: str):
    """
    Verify that test properly isolated its changes.

    Args:
        test_name: Name of test for error reporting

    This is a placeholder for test isolation verification logic.
    """
    # This can be expanded to check for:
    # - Temporary files not cleaned up
    # - Environment variables not restored
    # - Global state not reset
    # - Mock objects not cleared
    pass
