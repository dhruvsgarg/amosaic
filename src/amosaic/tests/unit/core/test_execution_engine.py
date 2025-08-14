"""
Unit tests for ExecutionEngine core module.

Tests the execution engine interfaces, sequential execution,
and performance tracking functionality.
"""

import pytest
import time
from unittest.mock import Mock, patch
from src.amosaic.core.execution_engine import (
    ExecutionEngine,
    SequentialExecutionEngine,
    ExecutionConfig,
    ExecutionContext,
    ExecutionEngineFactory,
    ExecutionStateManager,
)
from src.amosaic.interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
)
from src.amosaic.interfaces.pipeline import PipelineResult


class MockComponentImplementation(ComponentInterface):
    """Mock component implementation for testing"""

    def __init__(
        self, component_id: str, should_fail: bool = False, execution_time: float = 0.1
    ):
        self.component_id = component_id
        self.should_fail = should_fail
        self.execution_time = execution_time
        self.metadata = ComponentMetadata(
            id=component_id,
            name=f"Mock {component_id}",
            version="1.0.0",
            capabilities=["test"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        )

    def execute(self, state):
        time.sleep(self.execution_time)  # Simulate execution time

        if self.should_fail:
            raise RuntimeError(f"Mock component {self.component_id} failed")

        # Don't add to trace here - let the execution engine handle it

        # Add some output
        state[f"{self.component_id}_output"] = f"Output from {self.component_id}"
        return state

    def validate_input(self, state):
        return "user_input" in state

    def get_metadata(self):
        return self.metadata


def create_mock_component(component_id: str, should_fail: bool = False) -> Component:
    """Create mock component for testing"""
    metadata = ComponentMetadata(
        id=component_id,
        name=f"Mock {component_id}",
        version="1.0.0",
        capabilities=["test"],
        input_schema={"type": "object"},
        output_schema={"type": "object"},
    )
    implementation = MockComponentImplementation(component_id, should_fail)
    return Component(metadata, implementation)


class TestExecutionConfig:
    """Test ExecutionConfig dataclass"""

    def test_execution_config_defaults(self):
        config = ExecutionConfig()

        assert config.max_execution_time is None
        assert config.enable_logging is True
        assert config.enable_monitoring is True
        assert config.enable_tracing is True
        assert config.parallel_execution is False
        assert config.error_strategy == "fail_fast"
        assert config.retry_count == 0
        assert config.timeout_per_component is None

    def test_execution_config_custom(self):
        config = ExecutionConfig(
            max_execution_time=30.0,
            enable_logging=False,
            error_strategy="continue",
            retry_count=3,
        )

        assert config.max_execution_time == 30.0
        assert config.enable_logging is False
        assert config.error_strategy == "continue"
        assert config.retry_count == 3


class TestExecutionContext:
    """Test ExecutionContext dataclass"""

    def test_execution_context_creation(self):
        context = ExecutionContext(
            execution_id="test_exec_1",
            user_input="test input",
            plan=["comp1", "comp2"],
            config=ExecutionConfig(),
        )

        assert context.execution_id == "test_exec_1"
        assert context.user_input == "test input"
        assert context.plan == ["comp1", "comp2"]
        assert isinstance(context.config, ExecutionConfig)
        assert context.start_time is None
        assert context.end_time is None

    def test_execution_time_calculation(self):
        context = ExecutionContext(
            execution_id="test_exec_1",
            user_input="test input",
            plan=["comp1"],
            config=ExecutionConfig(),
        )

        # No times set
        assert context.get_execution_time() is None

        # Set times
        context.start_time = 100.0
        context.end_time = 105.5

        assert context.get_execution_time() == 5.5


class TestSequentialExecutionEngine:
    """Test SequentialExecutionEngine implementation"""

    def test_engine_initialization(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        assert engine.config == config
        assert engine._execution_count == 0
        assert engine._performance_stats == {}

    def test_validate_plan_valid(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {
            "comp1": create_mock_component("comp1"),
            "comp2": create_mock_component("comp2"),
        }
        plan = ["comp1", "comp2"]

        assert engine.validate_plan(plan, components) is True

    def test_validate_plan_invalid(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {"comp1": create_mock_component("comp1")}
        plan = ["comp1", "missing_comp"]

        assert engine.validate_plan(plan, components) is False

    def test_execute_empty_plan(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        initial_state = {"user_input": "test"}
        result = engine.execute([], initial_state, {})

        assert isinstance(result, PipelineResult)
        assert result.status == "success"
        assert result.final_state == initial_state
        assert result.plan == []

    def test_execute_single_component(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {"comp1": create_mock_component("comp1")}
        plan = ["comp1"]
        initial_state = {"user_input": "test input", "trace": []}

        result = engine.execute(plan, initial_state, components)

        assert result.status == "success"
        assert "comp1_output" in result.final_state
        assert result.final_state["comp1_output"] == "Output from comp1"
        assert len(result.final_state["trace"]) == 1
        assert result.final_state["trace"][0]["component_id"] == "comp1"
        assert result.execution_time is not None
        assert result.execution_time > 0

    def test_execute_multiple_components(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {
            "comp1": create_mock_component("comp1"),
            "comp2": create_mock_component("comp2"),
            "comp3": create_mock_component("comp3"),
        }
        plan = ["comp1", "comp2", "comp3"]
        initial_state = {"user_input": "test input", "trace": []}

        result = engine.execute(plan, initial_state, components)

        assert result.status == "success"
        assert "comp1_output" in result.final_state
        assert "comp2_output" in result.final_state
        assert "comp3_output" in result.final_state
        assert len(result.final_state["trace"]) == 3

        # Check execution metadata
        assert "components_executed" in result.execution_metadata
        assert result.execution_metadata["components_executed"] == [
            "comp1",
            "comp2",
            "comp3",
        ]
        assert "component_timings" in result.execution_metadata

    def test_execute_component_failure_fail_fast(self):
        config = ExecutionConfig(error_strategy="fail_fast")
        engine = SequentialExecutionEngine(config)

        components = {
            "comp1": create_mock_component("comp1"),
            "comp2": create_mock_component("comp2", should_fail=True),
            "comp3": create_mock_component("comp3"),
        }
        plan = ["comp1", "comp2", "comp3"]
        initial_state = {"user_input": "test input", "trace": []}

        result = engine.execute(plan, initial_state, components)

        assert result.status == "error"
        assert result.error_message is not None
        assert "comp2" in result.error_message
        assert "comp1_output" in result.final_state  # First component succeeded
        assert "comp3_output" not in result.final_state  # Third component not executed

        # Check that only first component was executed
        executed_components = result.execution_metadata.get("components_executed", [])
        assert "comp1" in executed_components
        assert "comp2" not in executed_components  # Failed, so not marked as executed

    def test_execute_component_failure_continue(self):
        config = ExecutionConfig(error_strategy="continue")
        engine = SequentialExecutionEngine(config)

        components = {
            "comp1": create_mock_component("comp1"),
            "comp2": create_mock_component("comp2", should_fail=True),
            "comp3": create_mock_component("comp3"),
        }
        plan = ["comp1", "comp2", "comp3"]
        initial_state = {"user_input": "test input", "trace": []}

        result = engine.execute(plan, initial_state, components)

        assert result.status == "success"  # Continues despite failure
        assert "comp1_output" in result.final_state
        assert "comp3_output" in result.final_state

        # Check trace for failure (there may be multiple failure entries from different layers)
        trace_entries = [
            entry
            for entry in result.final_state["trace"]
            if entry.get("status") == "failed"
        ]
        assert len(trace_entries) >= 1
        assert any(entry["component_id"] == "comp2" for entry in trace_entries)

    def test_performance_stats_tracking(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {"comp1": create_mock_component("comp1")}
        plan = ["comp1"]
        initial_state = {"user_input": "test input", "trace": []}

        # Execute multiple times
        for _ in range(3):
            engine.execute(plan, initial_state, components)

        stats = engine.get_performance_stats()
        assert stats["execution_count"] == 3
        assert "comp1" in stats["performance_stats"]

        comp_stats = stats["performance_stats"]["comp1"]
        assert comp_stats["execution_count"] == 3
        assert comp_stats["success_count"] == 3
        assert comp_stats["failure_count"] == 0
        assert comp_stats["total_time"] > 0
        assert comp_stats["average_time"] > 0

    def test_invalid_plan_validation(self):
        config = ExecutionConfig()
        engine = SequentialExecutionEngine(config)

        components = {"comp1": create_mock_component("comp1")}
        plan = ["comp1", "missing_component"]
        initial_state = {"user_input": "test input"}

        result = engine.execute(plan, initial_state, components)

        assert result.status == "error"
        assert "validation failed" in result.error_message.lower()


class TestExecutionEngineFactory:
    """Test ExecutionEngineFactory"""

    def test_create_sequential_engine(self):
        config = ExecutionConfig()
        engine = ExecutionEngineFactory.create_engine("sequential", config)

        assert isinstance(engine, SequentialExecutionEngine)
        assert engine.config == config

    def test_create_parallel_engine(self):
        config = ExecutionConfig()
        engine = ExecutionEngineFactory.create_engine("parallel", config, max_workers=8)

        # Check that we get a ParallelExecutionEngine (even though it delegates to sequential)
        from src.amosaic.core.execution_engine import ParallelExecutionEngine

        assert isinstance(engine, ParallelExecutionEngine)

    def test_create_unknown_engine(self):
        config = ExecutionConfig()

        with pytest.raises(ValueError, match="Unknown execution engine type"):
            ExecutionEngineFactory.create_engine("unknown", config)

    def test_get_supported_engines(self):
        engines = ExecutionEngineFactory.get_supported_engines()

        assert "sequential" in engines
        assert "parallel" in engines


class TestExecutionStateManager:
    """Test ExecutionStateManager utilities"""

    def test_create_initial_state(self):
        state = ExecutionStateManager.create_initial_state("test input")

        assert state["user_input"] == "test input"
        assert "trace" in state
        assert isinstance(state["trace"], list)
        assert "timestamp" in state
        assert isinstance(state["timestamp"], (int, float))

    def test_create_initial_state_with_kwargs(self):
        state = ExecutionStateManager.create_initial_state(
            "test input", intent=5, custom_field="custom_value"
        )

        assert state["user_input"] == "test input"
        assert state["intent"] == 5
        assert state["custom_field"] == "custom_value"

    def test_validate_state_valid(self):
        state = {"user_input": "test", "required_field": "value"}
        required_keys = ["user_input", "required_field"]

        assert ExecutionStateManager.validate_state(state, required_keys) is True

    def test_validate_state_invalid(self):
        state = {"user_input": "test"}
        required_keys = ["user_input", "missing_field"]

        assert ExecutionStateManager.validate_state(state, required_keys) is False

    def test_merge_states(self):
        state1 = {"user_input": "test", "field1": "value1", "trace": [{"entry": 1}]}
        state2 = {"field2": "value2", "trace": [{"entry": 2}]}

        merged = ExecutionStateManager.merge_states(state1, state2)

        assert merged["user_input"] == "test"
        assert merged["field1"] == "value1"
        assert merged["field2"] == "value2"
        assert len(merged["trace"]) == 2
        assert merged["trace"][0]["entry"] == 1
        assert merged["trace"][1]["entry"] == 2

    def test_merge_states_no_trace(self):
        state1 = {"user_input": "test", "field1": "value1"}
        state2 = {"field2": "value2", "field1": "overridden"}

        merged = ExecutionStateManager.merge_states(state1, state2)

        assert merged["user_input"] == "test"
        assert merged["field1"] == "overridden"  # Later state overrides
        assert merged["field2"] == "value2"
