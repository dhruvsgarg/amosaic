"""
Global test fixtures and configuration for AMosaic test suite.

This file provides shared fixtures that are available to all tests
without explicit imports.
"""

import pytest
from unittest.mock import Mock, MagicMock
from pathlib import Path
import tempfile
import yaml
from typing import Dict, Any, List


@pytest.fixture
def mock_registry():
    """Mock registry for unit tests - matches new ComponentRegistry structure"""
    registry = Mock()
    registry.components = {}  # Dict structure to match ComponentRegistry
    registry.get.return_value = Mock()
    registry.get_component.return_value = Mock()  # New method name
    registry.get_components_by_capability.return_value = []
    registry.list_components.return_value = []
    registry.get_capabilities.return_value = []
    return registry


@pytest.fixture
def sample_workflow_state():
    """Standard workflow state for testing"""
    return {
        "user_input": "test query",
        "intent": 0,
        "trace": [],
        "timestamp": "2024-01-01T00:00:00Z",
    }


@pytest.fixture
def mock_component():
    """Generic mock component for testing"""
    component = Mock()
    component.execute.return_value = {"processed": True}
    component.capabilities = ["test_capability"]
    component.id = "test_component"
    component.name = "Test Component"
    component.version = "1.0.0"
    return component


@pytest.fixture
def temp_config_file(tmp_path):
    """Temporary configuration file for testing"""
    config_file = tmp_path / "test_config.yaml"
    config_content = {
        "registry": {"component_paths": []},
        "pipeline": {"type": "generic"},
        "monitoring": {"enabled": False},
    }
    config_file.write_text(yaml.dump(config_content))
    return str(config_file)


@pytest.fixture
def temp_component_file(tmp_path):
    """Temporary component metadata file for testing"""
    component_file = tmp_path / "test_component.yaml"
    component_content = {
        "id": "test_component",
        "name": "Test Component",
        "version": "1.0.0",
        "capabilities": ["test_capability"],
        "input_schema": {"user_input": "string"},
        "output_schema": {"result": "string"},
        "tags": ["test"],
        "author": "test_author",
    }
    component_file.write_text(yaml.dump(component_content))
    return str(component_file)


@pytest.fixture
def mock_component_meta():
    """Mock component metadata for testing"""
    meta = Mock()
    meta.id = "test_component"
    meta.name = "Test Component"
    meta.version = "1.0.0"
    meta.capabilities = ["test_capability"]
    meta.input_schema = {"user_input": "string"}
    meta.output_schema = {"result": "string"}
    meta.static_params = {}
    meta.instantiate.return_value = Mock()
    return meta


@pytest.fixture
def sample_test_data():
    """Sample test data for various test scenarios"""
    return {
        "queries": [
            "Find running shoes",
            "What is the weather like?",
            "Book a flight to Paris",
        ],
        "expected_intents": [0, 1, 2],
        "expected_entities": [["running", "shoes"], ["weather"], ["flight", "Paris"]],
    }


@pytest.fixture
def mock_langgraph_state():
    """Mock LangGraph state for testing orchestrator"""
    from typing_extensions import TypedDict, NotRequired

    class MockState(TypedDict):
        user_input: str
        intent: int
        trace: List[Dict[str, Any]]
        named_entities: NotRequired[List[str]]
        retrieved_products: NotRequired[List[Any]]

    return MockState


@pytest.fixture(scope="session")
def test_config():
    """Global test configuration"""
    return {
        "testing": True,
        "log_level": "DEBUG",
        "monitoring": {"enabled": False},
        "performance": {
            "unit_test_timeout": 1.0,
            "integration_test_timeout": 10.0,
            "e2e_test_timeout": 30.0,
        },
    }


@pytest.fixture
def mock_logger():
    """Mock logger for testing logging functionality"""
    logger = Mock()
    logger.info = Mock()
    logger.warning = Mock()
    logger.error = Mock()
    logger.debug = Mock()
    return logger


@pytest.fixture
def cleanup_temp_files():
    """Fixture to cleanup temporary files after tests"""
    temp_files = []

    def _add_temp_file(file_path):
        temp_files.append(file_path)

    yield _add_temp_file

    # Cleanup
    for file_path in temp_files:
        try:
            Path(file_path).unlink()
        except FileNotFoundError:
            pass


# Performance testing fixtures
@pytest.fixture
def performance_timer():
    """Timer fixture for performance testing"""
    import time

    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None

        def start(self):
            self.start_time = time.time()

        def stop(self):
            self.end_time = time.time()

        def elapsed(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None

    return Timer()


# Pytest configuration hooks
def pytest_configure(config):
    """Configure pytest with custom settings"""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test names"""
    for item in items:
        # Mark slow tests
        if "slow" in item.name or "performance" in item.name:
            item.add_marker(pytest.mark.slow)

        # Mark integration tests
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)

        # Mark e2e tests
        if "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)

        # Mark unit tests
        if "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
