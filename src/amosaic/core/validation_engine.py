"""
Validation Engine

Provides comprehensive validation for components, states, plans, and configurations.
Extracted from various validation logic throughout the codebase.
"""

from typing import Dict, List, Any, Optional, Union, Set, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import logging
from enum import Enum
from ..interfaces.component import Component, ComponentMetadata

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity levels for validation issues"""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ValidationIssue:
    """Individual validation issue"""

    severity: ValidationSeverity
    message: str
    component_id: Optional[str] = None
    field_name: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)

    def is_error(self) -> bool:
        """Check if issue is an error or critical"""
        return self.severity in [ValidationSeverity.ERROR, ValidationSeverity.CRITICAL]


@dataclass
class ValidationResult:
    """Result of validation operation"""

    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)

    def add_issue(self, severity: ValidationSeverity, message: str, **kwargs):
        """Add validation issue"""
        issue = ValidationIssue(severity=severity, message=message, **kwargs)
        self.issues.append(issue)

        # Mark as invalid if error or critical
        if issue.is_error():
            self.is_valid = False

    def add_error(self, message: str, **kwargs):
        """Add error issue"""
        self.add_issue(ValidationSeverity.ERROR, message, **kwargs)

    def add_warning(self, message: str, **kwargs):
        """Add warning issue"""
        self.add_issue(ValidationSeverity.WARNING, message, **kwargs)

    def add_info(self, message: str, **kwargs):
        """Add info issue"""
        self.add_issue(ValidationSeverity.INFO, message, **kwargs)

    def get_errors(self) -> List[ValidationIssue]:
        """Get all error and critical issues"""
        return [issue for issue in self.issues if issue.is_error()]

    def get_warnings(self) -> List[ValidationIssue]:
        """Get all warning issues"""
        return [
            issue
            for issue in self.issues
            if issue.severity == ValidationSeverity.WARNING
        ]

    def merge(self, other: "ValidationResult"):
        """Merge another validation result into this one"""
        self.issues.extend(other.issues)
        if not other.is_valid:
            self.is_valid = False
        self.context.update(other.context)


class Validator(ABC):
    """Abstract validator interface"""

    @abstractmethod
    def validate(
        self, target: Any, context: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """
        Validate target object.

        Args:
            target: Object to validate
            context: Optional validation context

        Returns:
            Validation result
        """
        pass


class ComponentValidator(Validator):
    """Validator for component metadata and implementation"""

    def __init__(self, strict_mode: bool = False):
        """
        Initialize component validator.

        Args:
            strict_mode: Whether to use strict validation rules
        """
        self.strict_mode = strict_mode
        self.required_fields = {
            "id": str,
            "name": str,
            "version": str,
            "capabilities": list,
            "input_schema": dict,
            "output_schema": dict,
            "author": str,
            "tags": list,
        }
        self.optional_fields = {
            "description": str,
            "dependencies": list,
            "static_params": dict,
        }

    def validate(
        self, target: Component, context: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """Validate component"""
        result = ValidationResult(is_valid=True)

        # Validate metadata
        metadata_result = self.validate_metadata(target.metadata)
        result.merge(metadata_result)

        # Validate implementation
        impl_result = self.validate_implementation(target.implementation)
        result.merge(impl_result)

        # Cross-validation between metadata and implementation
        cross_result = self.validate_consistency(target)
        result.merge(cross_result)

        return result

    def validate_metadata(self, metadata: ComponentMetadata) -> ValidationResult:
        """Validate component metadata"""
        result = ValidationResult(is_valid=True)

        # Check required fields
        for field_name, field_type in self.required_fields.items():
            if not hasattr(metadata, field_name):
                result.add_error(
                    f"Missing required field: {field_name}", field_name=field_name
                )
                continue

            value = getattr(metadata, field_name)
            if value is None:
                result.add_error(
                    f"Required field cannot be None: {field_name}",
                    field_name=field_name,
                )
                continue

            if not isinstance(value, field_type):
                result.add_error(
                    f"Field {field_name} must be of type {field_type.__name__}, got {type(value).__name__}",
                    field_name=field_name,
                )

        # Validate field contents
        if hasattr(metadata, "id"):
            if not isinstance(metadata.id, str) or not metadata.id.strip():
                result.add_error(
                    "Component ID must be a non-empty string", field_name="id"
                )

        if hasattr(metadata, "name"):
            if not isinstance(metadata.name, str) or not metadata.name.strip():
                result.add_error(
                    "Component name must be a non-empty string", field_name="name"
                )

        if hasattr(metadata, "capabilities") and metadata.capabilities:
            if not isinstance(metadata.capabilities, list):
                result.add_error(
                    "Capabilities must be a list", field_name="capabilities"
                )
            else:
                for i, cap in enumerate(metadata.capabilities):
                    if not isinstance(cap, str) or not cap.strip():
                        result.add_error(
                            f"Capability {i} must be a non-empty string",
                            field_name="capabilities",
                        )

        if hasattr(metadata, "version") and metadata.version:
            if not self._is_valid_version(metadata.version):
                result.add_warning(
                    f"Version format may be invalid: {metadata.version}",
                    field_name="version",
                )

        # Validate schemas
        if hasattr(metadata, "input_schema") and metadata.input_schema:
            schema_result = self._validate_schema(metadata.input_schema, "input_schema")
            result.merge(schema_result)

        if hasattr(metadata, "output_schema") and metadata.output_schema:
            schema_result = self._validate_schema(
                metadata.output_schema, "output_schema"
            )
            result.merge(schema_result)

        return result

    def validate_implementation(self, implementation) -> ValidationResult:
        """Validate component implementation"""
        result = ValidationResult(is_valid=True)

        # Check required methods
        required_methods = ["execute", "validate_input", "get_metadata"]
        for method_name in required_methods:
            if not hasattr(implementation, method_name):
                result.add_error(
                    f"Missing required method: {method_name}",
                    context={"method": method_name},
                )
            elif not callable(getattr(implementation, method_name)):
                result.add_error(
                    f"Method {method_name} is not callable",
                    context={"method": method_name},
                )

        # Check optional methods
        optional_methods = ["initialize", "cleanup", "get_status"]
        for method_name in optional_methods:
            if hasattr(implementation, method_name) and not callable(
                getattr(implementation, method_name)
            ):
                result.add_warning(
                    f"Method {method_name} exists but is not callable",
                    context={"method": method_name},
                )

        return result

    def validate_consistency(self, component: Component) -> ValidationResult:
        """Validate consistency between metadata and implementation"""
        result = ValidationResult(is_valid=True)

        try:
            # Check if implementation metadata matches component metadata
            impl_metadata = component.implementation.get_metadata()

            if impl_metadata.id != component.metadata.id:
                result.add_warning(
                    f"Implementation metadata ID ({impl_metadata.id}) doesn't match component ID ({component.metadata.id})"
                )

            if impl_metadata.version != component.metadata.version:
                result.add_info(
                    f"Implementation version ({impl_metadata.version}) differs from component version ({component.metadata.version})"
                )

        except Exception as e:
            result.add_error(f"Failed to validate consistency: {str(e)}")

        return result

    def _is_valid_version(self, version: str) -> bool:
        """Check if version string follows semantic versioning"""
        import re

        # Simple semantic version pattern: X.Y.Z
        pattern = r"^\d+\.\d+\.\d+(?:-[a-zA-Z0-9]+)?$"
        return bool(re.match(pattern, version))

    def _validate_schema(
        self, schema: Dict[str, Any], schema_name: str
    ) -> ValidationResult:
        """Validate JSON schema structure"""
        result = ValidationResult(is_valid=True)

        if not isinstance(schema, dict):
            result.add_error(
                f"{schema_name} must be a dictionary", field_name=schema_name
            )
            return result

        # Basic schema structure validation
        if "type" in schema and schema["type"] not in [
            "object",
            "array",
            "string",
            "number",
            "integer",
            "boolean",
        ]:
            result.add_warning(
                f"Unknown schema type in {schema_name}: {schema['type']}",
                field_name=schema_name,
            )

        if "properties" in schema and not isinstance(schema["properties"], dict):
            result.add_error(
                f"Schema properties must be a dictionary in {schema_name}",
                field_name=schema_name,
            )

        if "required" in schema:
            if not isinstance(schema["required"], list):
                result.add_error(
                    f"Schema required field must be a list in {schema_name}",
                    field_name=schema_name,
                )
            elif "properties" in schema:
                for req_field in schema["required"]:
                    if req_field not in schema["properties"]:
                        result.add_warning(
                            f"Required field '{req_field}' not found in properties in {schema_name}",
                            field_name=schema_name,
                        )

        return result


class StateValidator(Validator):
    """Validator for execution states"""

    def __init__(
        self, required_fields: Set[str] = None, schema: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize state validator.

        Args:
            required_fields: Set of required field names
            schema: Optional JSON schema for validation
        """
        self.required_fields = required_fields or {"user_input"}
        self.schema = schema

    def validate(
        self, target: Dict[str, Any], context: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """Validate execution state"""
        result = ValidationResult(is_valid=True)

        # Check required fields
        for field in self.required_fields:
            if field not in target:
                result.add_error(f"Missing required field: {field}", field_name=field)
            elif target[field] is None:
                result.add_error(
                    f"Required field cannot be None: {field}", field_name=field
                )

        # Validate specific field types
        if "user_input" in target:
            if not isinstance(target["user_input"], str):
                result.add_error("user_input must be a string", field_name="user_input")
            elif not target["user_input"].strip():
                result.add_warning(
                    "user_input is empty or whitespace only", field_name="user_input"
                )

        if "trace" in target:
            if not isinstance(target["trace"], list):
                result.add_error("trace must be a list", field_name="trace")
            else:
                for i, entry in enumerate(target["trace"]):
                    if not isinstance(entry, dict):
                        result.add_error(
                            f"trace entry {i} must be a dictionary", field_name="trace"
                        )

        if "timestamp" in target:
            if not isinstance(target["timestamp"], (int, float)):
                result.add_error("timestamp must be a number", field_name="timestamp")

        # Schema validation if available
        if self.schema:
            schema_result = self._validate_against_schema(target)
            result.merge(schema_result)

        return result

    def _validate_against_schema(self, state: Dict[str, Any]) -> ValidationResult:
        """Validate state against JSON schema"""
        result = ValidationResult(is_valid=True)

        try:
            import jsonschema

            validator = jsonschema.Draft7Validator(self.schema)

            for error in validator.iter_errors(state):
                path = ".".join(str(p) for p in error.path) if error.path else "root"
                result.add_error(f"Schema validation error at {path}: {error.message}")

        except ImportError:
            result.add_warning(
                "jsonschema library not available, skipping schema validation"
            )
        except Exception as e:
            result.add_error(f"Schema validation failed: {str(e)}")

        return result


class PlanValidator(Validator):
    """Validator for execution plans"""

    def __init__(self, available_components: Optional[Dict[str, Component]] = None):
        """
        Initialize plan validator.

        Args:
            available_components: Dictionary of available components
        """
        self.available_components = available_components or {}

    def validate(
        self, target: List[str], context: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """Validate execution plan"""
        result = ValidationResult(is_valid=True)

        if not isinstance(target, list):
            result.add_error("Plan must be a list of component IDs")
            return result

        if not target:
            result.add_warning("Plan is empty")
            return result

        # Check component availability
        for i, comp_id in enumerate(target):
            if not isinstance(comp_id, str):
                result.add_error(
                    f"Plan item {i} must be a string (component ID)",
                    context={"index": i},
                )
                continue

            if comp_id not in self.available_components:
                result.add_error(
                    f"Component not available: {comp_id}",
                    component_id=comp_id,
                    context={"index": i},
                )

        # Check for duplicate components (warning only)
        seen_components = set()
        for i, comp_id in enumerate(target):
            if comp_id in seen_components:
                result.add_warning(
                    f"Duplicate component in plan: {comp_id}",
                    component_id=comp_id,
                    context={"index": i},
                )
            seen_components.add(comp_id)

        # Validate capability dependencies (if context provided)
        if context and "required_capabilities" in context:
            capability_result = self._validate_capabilities(
                target, context["required_capabilities"]
            )
            result.merge(capability_result)

        return result

    def _validate_capabilities(
        self, plan: List[str], required_capabilities: List[str]
    ) -> ValidationResult:
        """Validate that plan components provide required capabilities"""
        result = ValidationResult(is_valid=True)

        available_capabilities = set()
        for comp_id in plan:
            if comp_id in self.available_components:
                component = self.available_components[comp_id]
                available_capabilities.update(component.get_capabilities())

        missing_capabilities = set(required_capabilities) - available_capabilities
        for capability in missing_capabilities:
            result.add_error(f"Required capability not provided by plan: {capability}")

        return result


class ValidationEngine:
    """
    Core validation engine that coordinates different validators.

    Provides a unified interface for validating components, states, plans,
    and other objects throughout the system.
    """

    def __init__(self):
        """Initialize validation engine"""
        self.validators: Dict[str, Validator] = {}
        self.validation_history: List[Dict[str, Any]] = []
        self._enable_history = False

        # Register default validators
        self.register_validator("component", ComponentValidator())
        self.register_validator("state", StateValidator())
        self.register_validator("plan", PlanValidator())

    def register_validator(self, name: str, validator: Validator):
        """Register a validator"""
        self.validators[name] = validator
        logger.info(f"Registered validator: {name}")

    def validate(
        self, validator_name: str, target: Any, context: Optional[Dict[str, Any]] = None
    ) -> ValidationResult:
        """
        Validate target using specified validator.

        Args:
            validator_name: Name of validator to use
            target: Object to validate
            context: Optional validation context

        Returns:
            Validation result
        """

        if validator_name not in self.validators:
            result = ValidationResult(is_valid=False)
            result.add_error(f"Unknown validator: {validator_name}")
            return result

        validator = self.validators[validator_name]
        result = validator.validate(target, context)

        # Track validation history
        if self._enable_history:
            self.validation_history.append(
                {
                    "validator": validator_name,
                    "timestamp": __import__("time").time(),
                    "is_valid": result.is_valid,
                    "issue_count": len(result.issues),
                    "error_count": len(result.get_errors()),
                }
            )

        return result

    def validate_component(
        self, component: Component, strict: bool = False
    ) -> ValidationResult:
        """Validate component with optional strict mode"""
        validator = ComponentValidator(strict_mode=strict)
        return validator.validate(component)

    def validate_state(
        self,
        state: Dict[str, Any],
        required_fields: Optional[Set[str]] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> ValidationResult:
        """Validate execution state with custom requirements"""
        if required_fields is not None or schema is not None:
            # Use custom validator
            validator = StateValidator(required_fields=required_fields, schema=schema)
            result = validator.validate(state)

            # Track history manually if enabled
            if self._enable_history:
                self.validation_history.append(
                    {
                        "validator": "state",
                        "timestamp": __import__("time").time(),
                        "is_valid": result.is_valid,
                        "issue_count": len(result.issues),
                        "error_count": len(result.get_errors()),
                    }
                )
            return result
        else:
            # Use main validate method for history tracking
            return self.validate("state", state)

    def validate_plan(
        self,
        plan: List[str],
        available_components: Optional[Dict[str, Component]] = None,
        required_capabilities: Optional[List[str]] = None,
    ) -> ValidationResult:
        """Validate execution plan with available components"""
        if available_components is not None or required_capabilities is not None:
            # Use custom validator
            validator = PlanValidator(available_components=available_components)
            context = (
                {"required_capabilities": required_capabilities}
                if required_capabilities
                else None
            )
            result = validator.validate(plan, context)

            # Track history manually if enabled
            if self._enable_history:
                self.validation_history.append(
                    {
                        "validator": "plan",
                        "timestamp": __import__("time").time(),
                        "is_valid": result.is_valid,
                        "issue_count": len(result.issues),
                        "error_count": len(result.get_errors()),
                    }
                )
            return result
        else:
            # Use main validate method for history tracking
            return self.validate("plan", plan)

    def validate_all_components(
        self, components: Dict[str, Component]
    ) -> Dict[str, ValidationResult]:
        """Validate all components in collection"""
        results = {}

        for comp_id, component in components.items():
            results[comp_id] = self.validate_component(component)

        return results

    def get_validation_summary(
        self, results: Dict[str, ValidationResult]
    ) -> Dict[str, Any]:
        """Get summary of validation results"""
        total_valid = sum(1 for result in results.values() if result.is_valid)
        total_issues = sum(len(result.issues) for result in results.values())
        total_errors = sum(len(result.get_errors()) for result in results.values())

        return {
            "total_items": len(results),
            "valid_items": total_valid,
            "invalid_items": len(results) - total_valid,
            "total_issues": total_issues,
            "total_errors": total_errors,
            "success_rate": total_valid / len(results) if results else 0.0,
        }

    def enable_history(self, enable: bool = True):
        """Enable or disable validation history tracking"""
        self._enable_history = enable
        if not enable:
            self.validation_history.clear()

    def get_validation_history(self) -> List[Dict[str, Any]]:
        """Get validation history"""
        return self.validation_history.copy()

    def clear_history(self):
        """Clear validation history"""
        self.validation_history.clear()
