"""
Unit tests for the State Manager module.

Tests the ExecutionState, StateValidator, StateTransformer, and StateManager
functionality in the core.state_manager module.
"""

import pytest
import time
from unittest.mock import Mock, patch
from typing import Dict, Any, Set

from src.amosaic.core.state_manager import (
    ExecutionState,
    StateValidationLevel,
    StateValidator,
    BasicStateValidator,
    SchemaStateValidator,
    StateTransformer,
    StateNormalizer,
    StateFieldFilter,
    StateFieldMapper,
    StateManager,
)


class TestExecutionState:
    """Test ExecutionState dataclass"""

    def test_execution_state_creation(self):
        """Test creating ExecutionState with required fields"""
        state = ExecutionState(user_input="test input")

        assert state.user_input == "test input"
        assert state.intent is None
        assert state.trace == []
        assert isinstance(state.timestamp, float)
        assert state.timestamp > 0
        assert state.named_entities is None
        assert state.execution_id is None
        assert state.metadata == {}

    def test_execution_state_with_optional_fields(self):
        """Test creating ExecutionState with optional fields"""
        state = ExecutionState(
            user_input="test input",
            intent=5,
            named_entities=["entity1", "entity2"],
            execution_id="exec_123",
        )

        assert state.user_input == "test input"
        assert state.intent == 5
        assert state.named_entities == ["entity1", "entity2"]
        assert state.execution_id == "exec_123"

    def test_to_dict_conversion(self):
        """Test converting ExecutionState to dictionary"""
        state = ExecutionState(
            user_input="test input",
            intent=3,
            named_entities=["test"],
            execution_id="exec_456",
        )
        state.metadata["custom_field"] = "custom_value"

        result_dict = state.to_dict()

        assert result_dict["user_input"] == "test input"
        assert result_dict["intent"] == 3
        assert result_dict["named_entities"] == ["test"]
        assert result_dict["execution_id"] == "exec_456"
        assert result_dict["custom_field"] == "custom_value"
        assert "trace" in result_dict
        assert "timestamp" in result_dict

    def test_from_dict_creation(self):
        """Test creating ExecutionState from dictionary"""
        data = {
            "user_input": "test input",
            "intent": 2,
            "trace": [{"step": 1}],
            "custom_field": "custom_value",
        }

        state = ExecutionState.from_dict(data)

        assert state.user_input == "test input"
        assert state.intent == 2
        assert state.trace == [{"step": 1}]
        assert state.metadata["custom_field"] == "custom_value"

    def test_update_from_dict(self):
        """Test updating ExecutionState from dictionary"""
        state = ExecutionState(user_input="original input", intent=1)

        updates = {
            "intent": 2,
            "named_entities": ["new_entity"],
            "new_field": "new_value",
        }

        updated_state = state.update_from_dict(updates)

        # Original state unchanged
        assert state.intent == 1
        assert state.named_entities is None

        # Updated state has changes
        assert updated_state.intent == 2
        assert updated_state.named_entities == ["new_entity"]
        assert updated_state.metadata["new_field"] == "new_value"
        assert updated_state.user_input == "original input"  # Preserved

    def test_add_trace_entry(self):
        """Test adding trace entries"""
        state = ExecutionState(user_input="test input")

        entry1 = {"component_id": "comp1", "status": "success"}
        entry2 = {"component_id": "comp2", "status": "failed"}

        state.add_trace_entry(entry1)
        state.add_trace_entry(entry2)

        assert len(state.trace) == 2
        assert state.trace[0]["component_id"] == "comp1"
        assert state.trace[1]["component_id"] == "comp2"
        assert "timestamp" in state.trace[0]
        assert "timestamp" in state.trace[1]

    def test_get_trace_for_component(self):
        """Test getting trace entries for specific component"""
        state = ExecutionState(user_input="test input")

        state.add_trace_entry({"component_id": "comp1", "status": "success"})
        state.add_trace_entry({"component_id": "comp2", "status": "failed"})
        state.add_trace_entry({"component_id": "comp1", "status": "retry"})

        comp1_traces = state.get_trace_for_component("comp1")
        comp2_traces = state.get_trace_for_component("comp2")
        comp3_traces = state.get_trace_for_component("comp3")

        assert len(comp1_traces) == 2
        assert len(comp2_traces) == 1
        assert len(comp3_traces) == 0
        assert comp1_traces[0]["status"] == "success"
        assert comp1_traces[1]["status"] == "retry"


class TestBasicStateValidator:
    """Test BasicStateValidator"""

    def test_validator_with_default_fields(self):
        """Test validator with default required fields"""
        validator = BasicStateValidator()

        valid_state = {"user_input": "test"}
        invalid_state = {"other_field": "value"}

        assert validator.validate(valid_state) is True
        assert validator.validate(invalid_state) is False

    def test_validator_with_custom_fields(self):
        """Test validator with custom required fields"""
        required_fields = {"user_input", "intent", "trace"}
        validator = BasicStateValidator(required_fields=required_fields)

        valid_state = {"user_input": "test", "intent": 1, "trace": []}
        invalid_state = {"user_input": "test", "intent": 1}  # Missing trace

        assert validator.validate(valid_state) is True
        assert validator.validate(invalid_state) is False

    def test_get_validation_errors(self):
        """Test getting validation errors"""
        required_fields = {"user_input", "intent"}
        validator = BasicStateValidator(required_fields=required_fields)

        invalid_state = {"other_field": "value"}
        errors = validator.get_validation_errors(invalid_state)

        assert len(errors) == 2
        assert any("user_input" in error for error in errors)
        assert any("intent" in error for error in errors)


class TestSchemaStateValidator:
    """Test SchemaStateValidator"""

    def test_validator_without_jsonschema(self):
        """Test validator fallback when jsonschema not available"""
        schema = {"type": "object", "properties": {"user_input": {"type": "string"}}}

        # Mock the import to raise ImportError
        import builtins

        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == "jsonschema":
                raise ImportError("No module named 'jsonschema'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=mock_import):
            validator = SchemaStateValidator(schema)

            # Should fall back to basic validation
            assert validator.validate({"user_input": "test"}) is True
            assert validator.validate({"other_field": "value"}) is False

    def test_validator_with_jsonschema(self):
        """Test validator with jsonschema available"""
        schema = {"type": "object", "properties": {"user_input": {"type": "string"}}}

        with patch("builtins.__import__") as mock_import:
            mock_jsonschema = Mock()
            mock_validator = Mock()
            mock_validator.is_valid.return_value = True
            mock_jsonschema.Draft7Validator.return_value = mock_validator

            # Configure mock import to return our mock jsonschema
            def side_effect(name, *args, **kwargs):
                if name == "jsonschema":
                    return mock_jsonschema
                return __import__(name, *args, **kwargs)

            mock_import.side_effect = side_effect

            validator = SchemaStateValidator(schema)
            result = validator.validate({"user_input": "test"})

            assert result is True
            mock_validator.is_valid.assert_called_once()


class TestStateTransformers:
    """Test StateTransformer implementations"""

    def test_state_normalizer(self):
        """Test StateNormalizer transformer"""
        normalizer = StateNormalizer()

        # Test missing trace field
        state1 = {"user_input": "test"}
        result1 = normalizer.transform(state1)
        assert "trace" in result1
        assert isinstance(result1["trace"], list)

        # Test missing timestamp
        state2 = {"user_input": "test", "trace": []}
        result2 = normalizer.transform(state2)
        assert "timestamp" in result2

        # Test user_input normalization
        state3 = {"user_input": "  test input  ", "trace": []}
        result3 = normalizer.transform(state3)
        assert result3["user_input"] == "test input"

    def test_state_field_filter(self):
        """Test StateFieldFilter transformer"""
        allowed_fields = {"user_input", "intent"}
        filter_transformer = StateFieldFilter(allowed_fields)

        state = {
            "user_input": "test",
            "intent": 1,
            "trace": [{"step": 1}],
            "other_field": "value",
        }

        result = filter_transformer.transform(state)

        assert "user_input" in result
        assert "intent" in result
        assert "trace" not in result
        assert "other_field" not in result

    def test_state_field_mapper(self):
        """Test StateFieldMapper transformer"""
        field_mapping = {"old_field": "new_field", "user_input": "input"}
        mapper = StateFieldMapper(field_mapping)

        state = {
            "user_input": "test",
            "old_field": "old_value",
            "unchanged_field": "unchanged_value",
        }

        result = mapper.transform(state)

        assert "input" in result
        assert "new_field" in result
        assert "unchanged_field" in result
        assert result["input"] == "test"
        assert result["new_field"] == "old_value"
        assert "user_input" not in result
        assert "old_field" not in result


class TestStateManager:
    """Test StateManager main class"""

    def test_state_manager_initialization(self):
        """Test StateManager initialization with different configurations"""
        # Default initialization
        manager1 = StateManager()
        assert manager1.validation_level == StateValidationLevel.BASIC
        assert manager1.validator is not None
        assert len(manager1.transformers) == 0

        # Custom initialization
        transformers = [StateNormalizer()]
        manager2 = StateManager(
            validation_level=StateValidationLevel.STRICT,
            transformers=transformers,
        )
        assert manager2.validation_level == StateValidationLevel.STRICT
        assert len(manager2.transformers) == 1

    def test_create_initial_state(self):
        """Test creating initial state"""
        manager = StateManager()

        state = manager.create_initial_state("test input", custom_field="custom_value")

        assert isinstance(state, ExecutionState)
        assert state.user_input == "test input"
        assert state.metadata["custom_field"] == "custom_value"
        assert state.execution_id is not None

    def test_create_initial_state_validation_failure(self):
        """Test initial state creation with validation failure"""
        # Create validator that always fails
        mock_validator = Mock()
        mock_validator.validate.return_value = False
        mock_validator.get_validation_errors.return_value = ["Test error"]

        manager = StateManager(validator=mock_validator)

        with pytest.raises(ValueError, match="Invalid initial state"):
            manager.create_initial_state("test input")

    def test_validate_state(self):
        """Test state validation"""
        manager = StateManager(validation_level=StateValidationLevel.BASIC)

        valid_state = {"user_input": "test"}
        invalid_state = {"other_field": "value"}

        assert manager.validate_state(valid_state) is True
        assert manager.validate_state(invalid_state) is False

    def test_validate_state_none_level(self):
        """Test state validation with NONE level"""
        manager = StateManager(validation_level=StateValidationLevel.NONE)

        # Should always return True
        assert manager.validate_state({}) is True
        assert manager.validate_state({"any": "data"}) is True

    def test_get_validation_errors(self):
        """Test getting validation errors"""
        manager = StateManager(validation_level=StateValidationLevel.BASIC)

        invalid_state = {"other_field": "value"}
        errors = manager.get_validation_errors(invalid_state)

        assert len(errors) > 0
        assert any("user_input" in error for error in errors)

    def test_transform_state(self):
        """Test state transformation"""
        transformers = [StateNormalizer()]
        manager = StateManager(transformers=transformers)

        state = {"user_input": "  test  "}
        result = manager.transform_state(state)

        assert result["user_input"] == "test"
        assert "trace" in result
        assert "timestamp" in result

    def test_transform_state_error_handling(self):
        """Test state transformation error handling"""
        # Create transformer that raises exception
        failing_transformer = Mock()
        failing_transformer.transform.side_effect = Exception("Transform error")

        manager = StateManager(transformers=[failing_transformer])

        state = {"user_input": "test"}
        result = manager.transform_state(state)

        # Should return original state on error
        assert result == state

    def test_update_state_dict_input(self):
        """Test updating state with dictionary input"""
        manager = StateManager()

        current_state = {"user_input": "original", "trace": [{"step": 1}]}
        updates = {"intent": 2, "trace": [{"step": 2}]}

        result = manager.update_state(current_state, updates)

        assert result["user_input"] == "original"
        assert result["intent"] == 2
        assert len(result["trace"]) == 2  # Merged traces

    def test_update_state_execution_state_input(self):
        """Test updating state with ExecutionState input"""
        manager = StateManager()

        current_state = ExecutionState(user_input="original")
        current_state.add_trace_entry({"step": 1})
        updates = {"intent": 2, "trace": [{"step": 2}]}

        result = manager.update_state(current_state, updates)

        assert result["user_input"] == "original"
        assert result["intent"] == 2
        assert len(result["trace"]) == 2

    def test_update_state_validation_failure(self):
        """Test update state with validation failure"""
        # Create validator that fails on updates
        mock_validator = Mock()
        mock_validator.validate.return_value = False  # Always fail
        mock_validator.get_validation_errors.return_value = ["Update error"]

        manager = StateManager(validator=mock_validator)

        current_state = {"user_input": "test"}
        updates = {"invalid_field": "value"}

        with pytest.raises(ValueError, match="State validation failed after update"):
            manager.update_state(current_state, updates, validate=True)

    def test_merge_states(self):
        """Test merging multiple states"""
        manager = StateManager()

        state1 = {"user_input": "test", "field1": "value1", "trace": [{"step": 1}]}
        state2 = {"intent": 2, "field2": "value2", "trace": [{"step": 2}]}
        state3 = {"field1": "overridden", "field3": "value3"}

        result = manager.merge_states(state1, state2, state3)

        assert result["user_input"] == "test"
        assert result["intent"] == 2
        assert result["field1"] == "overridden"  # Later state overrides
        assert result["field2"] == "value2"
        assert result["field3"] == "value3"
        assert len(result["trace"]) == 2  # Traces merged

    def test_merge_states_empty(self):
        """Test merging with no states"""
        manager = StateManager()

        result = manager.merge_states()
        assert result == {}

    def test_state_history_tracking(self):
        """Test state history tracking"""
        manager = StateManager()
        manager.enable_history(True)

        state1 = manager.create_initial_state("test input")
        state2_dict = manager.update_state(state1, {"intent": 1})

        history = manager.get_state_history()
        assert len(history) == 2  # Initial state + update

        # Clear history
        manager.clear_history()
        history_after_clear = manager.get_state_history()
        assert len(history_after_clear) == 0

    def test_state_history_disabled(self):
        """Test state history when disabled"""
        manager = StateManager()
        manager.enable_history(False)

        state = manager.create_initial_state("test input")
        manager.update_state(state, {"intent": 1})

        history = manager.get_state_history()
        assert len(history) == 0

    def test_get_state_summary(self):
        """Test getting state summary"""
        manager = StateManager()

        state = {
            "user_input": "test input",
            "intent": 1,
            "trace": [{"step": 1}, {"step": 2}],
            "named_entities": ["entity1", "entity2"],
            "metadata": {"key": "value"},
        }

        summary = manager.get_state_summary(state)

        assert summary["keys"] == list(state.keys())
        assert summary["user_input_length"] == len("test input")
        assert summary["trace_entries"] == 2
        assert summary["named_entities_type"] == "list"
        assert summary["named_entities_length"] == 2
        assert summary["metadata_type"] == "dict"
        assert summary["metadata_keys"] == 1


class TestStateManagerIntegration:
    """Integration tests for StateManager with different configurations"""

    def test_full_workflow_with_transformers_and_validation(self):
        """Test complete workflow with transformers and validation"""
        transformers = [
            StateNormalizer(),
            StateFieldFilter({"user_input", "intent", "trace", "timestamp"}),
        ]
        manager = StateManager(
            validation_level=StateValidationLevel.STRICT,
            transformers=transformers,
        )
        manager.enable_history(True)

        # Create initial state
        initial_state = manager.create_initial_state(
            "  test input  ", custom_field="custom"
        )

        # Update state
        updated_state = manager.update_state(
            initial_state, {"intent": 1, "extra_field": "extra"}
        )

        # Verify transformations applied
        assert updated_state["user_input"] == "test input"  # Normalized
        assert "intent" in updated_state
        assert "trace" in updated_state
        assert "timestamp" in updated_state
        assert "extra_field" not in updated_state  # Filtered out
        assert "custom_field" not in updated_state  # Filtered out

        # Verify history tracked
        history = manager.get_state_history()
        assert len(history) == 2

    def test_error_recovery_and_logging(self):
        """Test error recovery and logging behavior"""
        # Create failing transformer
        failing_transformer = Mock()
        failing_transformer.transform.side_effect = Exception("Transform failed")

        manager = StateManager(transformers=[failing_transformer])

        # Should not raise exception, should log error and continue
        state = {"user_input": "test"}
        result = manager.transform_state(state)

        # Should return original state
        assert result == state

    def test_custom_validator_integration(self):
        """Test integration with custom validator"""
        # Create custom validator that requires specific fields
        custom_validator = BasicStateValidator({"user_input", "session_id"})
        manager = StateManager(validator=custom_validator)

        # Should fail validation without session_id
        with pytest.raises(ValueError):
            manager.create_initial_state("test input")

        # Should succeed with session_id
        state = manager.create_initial_state("test input", session_id="session_123")
        assert state.metadata["session_id"] == "session_123"
