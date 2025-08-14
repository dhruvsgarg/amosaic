"""
Unit tests for the Validation Engine module.

Tests the ValidationEngine, ComponentValidator, StateValidator, PlanValidator,
and related functionality in the core.validation_engine module.
"""

import pytest
from unittest.mock import Mock, patch
from typing import Dict, Any, Set

from src.amosaic.core.validation_engine import (
    ValidationSeverity,
    ValidationIssue,
    ValidationResult,
    Validator,
    ComponentValidator,
    StateValidator,
    PlanValidator,
    ValidationEngine,
)
from src.amosaic.interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
)


class MockComponentInterface(ComponentInterface):
    """Mock component interface for testing"""

    def __init__(self, component_id: str = "test_component"):
        self.component_id = component_id
        self.metadata = ComponentMetadata(
            id=component_id,
            name=f"Test {component_id}",
            version="1.0.0",
            capabilities=["test"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

    def execute(self, data: Dict[str, Any]) -> Dict[str, Any]:
        return {"result": "test"}

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        return True

    def get_metadata(self) -> ComponentMetadata:
        return self.metadata


class TestValidationIssue:
    """Test ValidationIssue dataclass"""

    def test_validation_issue_creation(self):
        """Test creating ValidationIssue"""
        issue = ValidationIssue(
            severity=ValidationSeverity.ERROR,
            message="Test error",
            component_id="comp1",
            field_name="test_field",
            context={"key": "value"},
        )

        assert issue.severity == ValidationSeverity.ERROR
        assert issue.message == "Test error"
        assert issue.component_id == "comp1"
        assert issue.field_name == "test_field"
        assert issue.context["key"] == "value"

    def test_is_error_method(self):
        """Test is_error method"""
        error_issue = ValidationIssue(ValidationSeverity.ERROR, "Error")
        critical_issue = ValidationIssue(ValidationSeverity.CRITICAL, "Critical")
        warning_issue = ValidationIssue(ValidationSeverity.WARNING, "Warning")
        info_issue = ValidationIssue(ValidationSeverity.INFO, "Info")

        assert error_issue.is_error() is True
        assert critical_issue.is_error() is True
        assert warning_issue.is_error() is False
        assert info_issue.is_error() is False


class TestValidationResult:
    """Test ValidationResult dataclass"""

    def test_validation_result_creation(self):
        """Test creating ValidationResult"""
        result = ValidationResult(is_valid=True)

        assert result.is_valid is True
        assert len(result.issues) == 0
        assert len(result.context) == 0

    def test_add_issue_methods(self):
        """Test adding different types of issues"""
        result = ValidationResult(is_valid=True)

        result.add_error("Error message", component_id="comp1")
        result.add_warning("Warning message", field_name="field1")
        result.add_info("Info message")

        assert result.is_valid is False  # Should be False due to error
        assert len(result.issues) == 3

        errors = result.get_errors()
        warnings = result.get_warnings()

        assert len(errors) == 1
        assert len(warnings) == 1
        assert errors[0].severity == ValidationSeverity.ERROR
        assert warnings[0].severity == ValidationSeverity.WARNING

    def test_merge_validation_results(self):
        """Test merging validation results"""
        result1 = ValidationResult(is_valid=True)
        result1.add_warning("Warning 1")
        result1.context["key1"] = "value1"

        result2 = ValidationResult(is_valid=False)
        result2.add_error("Error 1")
        result2.context["key2"] = "value2"

        result1.merge(result2)

        assert result1.is_valid is False
        assert len(result1.issues) == 2
        assert "key1" in result1.context
        assert "key2" in result1.context


class TestComponentValidator:
    """Test ComponentValidator"""

    def test_component_validator_initialization(self):
        """Test ComponentValidator initialization"""
        validator = ComponentValidator(strict_mode=True)

        assert validator.strict_mode is True
        assert "id" in validator.required_fields
        assert "name" in validator.required_fields
        assert "capabilities" in validator.required_fields

    def test_validate_valid_metadata(self):
        """Test validating valid component metadata"""
        validator = ComponentValidator()
        metadata = ComponentMetadata(
            id="test_component",
            name="Test Component",
            version="1.0.0",
            capabilities=["test_capability"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

        result = validator.validate_metadata(metadata)

        assert result.is_valid is True
        assert len(result.get_errors()) == 0

    def test_validate_invalid_metadata_missing_fields(self):
        """Test validating metadata with missing required fields"""
        validator = ComponentValidator()

        # Create metadata with missing fields by setting them to None
        metadata = ComponentMetadata(
            id="",  # Empty ID
            name="",  # Empty name
            version="1.0.0",
            capabilities=[],
            input_schema={},
            output_schema={},
            tags=[],
            author="",
        )

        result = validator.validate_metadata(metadata)

        assert result.is_valid is False
        errors = result.get_errors()
        assert len(errors) > 0
        assert any("ID must be a non-empty string" in error.message for error in errors)

    def test_validate_invalid_capabilities(self):
        """Test validating metadata with invalid capabilities"""
        validator = ComponentValidator()
        metadata = ComponentMetadata(
            id="test_component",
            name="Test Component",
            version="1.0.0",
            capabilities=["valid_capability", "", "another_valid"],  # Empty capability
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

        result = validator.validate_metadata(metadata)

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("must be a non-empty string" in error.message for error in errors)

    def test_validate_invalid_version_format(self):
        """Test validating metadata with invalid version format"""
        validator = ComponentValidator()
        metadata = ComponentMetadata(
            id="test_component",
            name="Test Component",
            version="invalid_version",  # Invalid version format
            capabilities=["test"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

        result = validator.validate_metadata(metadata)

        # Should have warnings about version format
        warnings = result.get_warnings()
        assert any(
            "Version format may be invalid" in warning.message for warning in warnings
        )

    def test_validate_component_implementation(self):
        """Test validating component implementation"""
        validator = ComponentValidator()
        implementation = MockComponentInterface()

        result = validator.validate_implementation(implementation)

        assert result.is_valid is True
        assert len(result.get_errors()) == 0

    def test_validate_invalid_implementation(self):
        """Test validating invalid implementation"""
        validator = ComponentValidator()

        # Create mock implementation missing required methods
        # Use a simple object without the required methods
        class InvalidImplementation:
            pass

        invalid_implementation = InvalidImplementation()

        result = validator.validate_implementation(invalid_implementation)

        assert result.is_valid is False
        errors = result.get_errors()
        assert len(errors) > 0
        assert any("Missing required method" in error.message for error in errors)

    def test_validate_full_component(self):
        """Test validating complete component"""
        validator = ComponentValidator()
        implementation = MockComponentInterface("test_comp")
        component = Component(implementation.metadata, implementation)

        result = validator.validate(component)

        assert result.is_valid is True

    def test_validate_component_consistency(self):
        """Test validating consistency between metadata and implementation"""
        validator = ComponentValidator()
        implementation = MockComponentInterface("comp1")

        # Create metadata with different ID
        different_metadata = ComponentMetadata(
            id="comp2",  # Different from implementation
            name="Test Component",
            version="2.0.0",  # Different version
            capabilities=["test"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

        component = Component(different_metadata, implementation)
        result = validator.validate_consistency(component)

        warnings = result.get_warnings()
        assert any("metadata ID" in warning.message for warning in warnings)


class TestStateValidator:
    """Test StateValidator"""

    def test_state_validator_initialization(self):
        """Test StateValidator initialization"""
        required_fields = {"user_input", "intent"}
        validator = StateValidator(required_fields=required_fields)

        assert validator.required_fields == required_fields

    def test_validate_valid_state(self):
        """Test validating valid state"""
        validator = StateValidator(required_fields={"user_input"})
        state = {
            "user_input": "test input",
            "trace": [{"step": 1}],
            "timestamp": 1234567890.0,
        }

        result = validator.validate(state)

        assert result.is_valid is True
        assert len(result.get_errors()) == 0

    def test_validate_invalid_state_missing_fields(self):
        """Test validating state with missing required fields"""
        validator = StateValidator(required_fields={"user_input", "intent"})
        state = {"other_field": "value"}

        result = validator.validate(state)

        assert result.is_valid is False
        errors = result.get_errors()
        assert len(errors) >= 2  # Missing user_input and intent
        assert any("user_input" in error.message for error in errors)
        assert any("intent" in error.message for error in errors)

    def test_validate_invalid_field_types(self):
        """Test validating state with invalid field types"""
        validator = StateValidator()
        state = {
            "user_input": 123,  # Should be string
            "trace": "not_a_list",  # Should be list
            "timestamp": "not_a_number",  # Should be number
        }

        result = validator.validate(state)

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("user_input must be a string" in error.message for error in errors)
        assert any("trace must be a list" in error.message for error in errors)
        assert any("timestamp must be a number" in error.message for error in errors)

    def test_validate_empty_user_input(self):
        """Test validating state with empty user input"""
        validator = StateValidator()
        state = {"user_input": "   "}  # Whitespace only

        result = validator.validate(state)

        warnings = result.get_warnings()
        assert any(
            "empty or whitespace only" in warning.message for warning in warnings
        )

    def test_validate_invalid_trace_entries(self):
        """Test validating state with invalid trace entries"""
        validator = StateValidator()
        state = {
            "user_input": "test",
            "trace": [{"step": 1}, "invalid_entry", {"step": 2}],
        }

        result = validator.validate(state)

        assert result.is_valid is False
        errors = result.get_errors()
        assert any(
            "trace entry 1 must be a dictionary" in error.message for error in errors
        )

    @patch("jsonschema.Draft7Validator")
    def test_validate_with_schema(self, mock_validator_class):
        """Test validating state with JSON schema"""
        schema = {"type": "object", "properties": {"user_input": {"type": "string"}}}
        validator = StateValidator(schema=schema)

        mock_validator = Mock()
        mock_validator.iter_errors.return_value = []
        mock_validator_class.return_value = mock_validator

        state = {"user_input": "test"}
        result = validator.validate(state)

        mock_validator.iter_errors.assert_called_once_with(state)


class TestPlanValidator:
    """Test PlanValidator"""

    def test_plan_validator_initialization(self):
        """Test PlanValidator initialization"""
        components = {"comp1": Mock(), "comp2": Mock()}
        validator = PlanValidator(available_components=components)

        assert validator.available_components == components

    def test_validate_valid_plan(self):
        """Test validating valid execution plan"""
        mock_comp1 = Mock()
        mock_comp2 = Mock()
        components = {"comp1": mock_comp1, "comp2": mock_comp2}
        validator = PlanValidator(available_components=components)

        plan = ["comp1", "comp2"]
        result = validator.validate(plan)

        assert result.is_valid is True
        assert len(result.get_errors()) == 0

    def test_validate_invalid_plan_type(self):
        """Test validating plan with invalid type"""
        validator = PlanValidator()
        plan = "not_a_list"

        result = validator.validate(plan)

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("Plan must be a list" in error.message for error in errors)

    def test_validate_empty_plan(self):
        """Test validating empty plan"""
        validator = PlanValidator()
        plan = []

        result = validator.validate(plan)

        warnings = result.get_warnings()
        assert any("Plan is empty" in warning.message for warning in warnings)

    def test_validate_plan_with_unavailable_components(self):
        """Test validating plan with unavailable components"""
        components = {"comp1": Mock()}
        validator = PlanValidator(available_components=components)

        plan = ["comp1", "missing_comp", "another_missing"]
        result = validator.validate(plan)

        assert result.is_valid is False
        errors = result.get_errors()
        assert len(errors) == 2  # Two missing components
        assert any("missing_comp" in error.message for error in errors)
        assert any("another_missing" in error.message for error in errors)

    def test_validate_plan_with_invalid_component_ids(self):
        """Test validating plan with invalid component ID types"""
        validator = PlanValidator()
        plan = ["valid_comp", 123, None, "another_valid"]

        result = validator.validate(plan)

        assert result.is_valid is False
        errors = result.get_errors()
        assert len(errors) >= 2  # Invalid types
        assert any("Plan item 1 must be a string" in error.message for error in errors)

    def test_validate_plan_with_duplicates(self):
        """Test validating plan with duplicate components"""
        components = {"comp1": Mock(), "comp2": Mock()}
        validator = PlanValidator(available_components=components)

        plan = ["comp1", "comp2", "comp1", "comp2"]
        result = validator.validate(plan)

        warnings = result.get_warnings()
        duplicate_warnings = [w for w in warnings if "Duplicate component" in w.message]
        assert len(duplicate_warnings) == 2  # Two duplicates

    def test_validate_plan_capabilities(self):
        """Test validating plan with capability requirements"""
        # Create mock components with capabilities
        mock_comp1 = Mock()
        mock_comp1.get_capabilities.return_value = ["capability1"]
        mock_comp2 = Mock()
        mock_comp2.get_capabilities.return_value = ["capability2"]

        components = {"comp1": mock_comp1, "comp2": mock_comp2}
        validator = PlanValidator(available_components=components)

        plan = ["comp1", "comp2"]
        context = {
            "required_capabilities": ["capability1", "capability3"]
        }  # capability3 missing

        result = validator.validate(plan, context)

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("capability3" in error.message for error in errors)


class TestValidationEngine:
    """Test ValidationEngine main class"""

    def test_validation_engine_initialization(self):
        """Test ValidationEngine initialization"""
        engine = ValidationEngine()

        assert "component" in engine.validators
        assert "state" in engine.validators
        assert "plan" in engine.validators
        assert len(engine.validation_history) == 0

    def test_register_validator(self):
        """Test registering custom validator"""
        engine = ValidationEngine()
        custom_validator = Mock()

        engine.register_validator("custom", custom_validator)

        assert "custom" in engine.validators
        assert engine.validators["custom"] == custom_validator

    def test_validate_with_unknown_validator(self):
        """Test validating with unknown validator"""
        engine = ValidationEngine()

        result = engine.validate("unknown_validator", {})

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("Unknown validator" in error.message for error in errors)

    def test_validate_component_shortcut(self):
        """Test validate_component shortcut method"""
        engine = ValidationEngine()
        implementation = MockComponentInterface()
        component = Component(implementation.metadata, implementation)

        result = engine.validate_component(component, strict=False)

        assert isinstance(result, ValidationResult)

    def test_validate_state_shortcut(self):
        """Test validate_state shortcut method"""
        engine = ValidationEngine()
        state = {"user_input": "test"}

        result = engine.validate_state(state)

        assert isinstance(result, ValidationResult)

    def test_validate_plan_shortcut(self):
        """Test validate_plan shortcut method"""
        engine = ValidationEngine()
        plan = ["comp1", "comp2"]

        result = engine.validate_plan(plan)

        assert isinstance(result, ValidationResult)

    def test_validate_all_components(self):
        """Test validating all components in collection"""
        engine = ValidationEngine()

        impl1 = MockComponentInterface("comp1")
        impl2 = MockComponentInterface("comp2")
        components = {
            "comp1": Component(impl1.metadata, impl1),
            "comp2": Component(impl2.metadata, impl2),
        }

        results = engine.validate_all_components(components)

        assert len(results) == 2
        assert "comp1" in results
        assert "comp2" in results
        assert all(isinstance(result, ValidationResult) for result in results.values())

    def test_get_validation_summary(self):
        """Test getting validation summary"""
        engine = ValidationEngine()

        # Create mock results
        results = {
            "comp1": ValidationResult(is_valid=True),
            "comp2": ValidationResult(is_valid=False),
            "comp3": ValidationResult(is_valid=True),
        }
        results["comp2"].add_error("Test error")

        summary = engine.get_validation_summary(results)

        assert summary["total_items"] == 3
        assert summary["valid_items"] == 2
        assert summary["invalid_items"] == 1
        assert summary["total_errors"] == 1
        assert summary["success_rate"] == 2 / 3

    def test_validation_history_tracking(self):
        """Test validation history tracking"""
        engine = ValidationEngine()
        engine.enable_history(True)

        # Perform some validations
        engine.validate_state({"user_input": "test"})
        engine.validate_plan(["comp1"])

        history = engine.get_validation_history()
        assert len(history) == 2

        # Clear history
        engine.clear_history()
        history_after_clear = engine.get_validation_history()
        assert len(history_after_clear) == 0

    def test_validation_history_disabled(self):
        """Test validation history when disabled"""
        engine = ValidationEngine()
        engine.enable_history(False)

        engine.validate_state({"user_input": "test"})

        history = engine.get_validation_history()
        assert len(history) == 0


class TestValidationEngineIntegration:
    """Integration tests for ValidationEngine"""

    def test_end_to_end_component_validation(self):
        """Test complete component validation workflow"""
        engine = ValidationEngine()

        # Create component with some issues
        metadata = ComponentMetadata(
            id="test_component",
            name="Test Component",
            version="invalid_version_format",  # Will cause warning
            capabilities=["valid_capability", ""],  # Empty capability will cause error
            input_schema={"type": "object"},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )
        implementation = MockComponentInterface()
        component = Component(metadata, implementation)

        result = engine.validate_component(component, strict=True)

        # Should have both errors and warnings
        assert result.is_valid is False
        assert len(result.get_errors()) > 0
        assert len(result.get_warnings()) > 0

    def test_validation_with_custom_requirements(self):
        """Test validation with custom requirements"""
        engine = ValidationEngine()

        # Validate state with custom required fields
        state = {"user_input": "test", "custom_field": "value"}
        required_fields = {"user_input", "intent", "custom_field"}

        result = engine.validate_state(state, required_fields=required_fields)

        assert result.is_valid is False  # Missing intent
        errors = result.get_errors()
        assert any("intent" in error.message for error in errors)

    def test_comprehensive_plan_validation(self):
        """Test comprehensive plan validation with capabilities"""
        engine = ValidationEngine()

        # Create components with different capabilities
        comp1 = Mock()
        comp1.get_capabilities.return_value = ["capability1", "capability2"]
        comp2 = Mock()
        comp2.get_capabilities.return_value = ["capability3"]

        components = {"comp1": comp1, "comp2": comp2}
        plan = ["comp1", "comp2"]
        required_capabilities = ["capability1", "capability3", "missing_capability"]

        result = engine.validate_plan(
            plan=plan,
            available_components=components,
            required_capabilities=required_capabilities,
        )

        assert result.is_valid is False
        errors = result.get_errors()
        assert any("missing_capability" in error.message for error in errors)
