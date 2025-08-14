"""
Component Interface Definitions

Defines the contracts for component execution, metadata, and lifecycle management.
All components must conform to these interfaces.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from enum import Enum


class ComponentStatus(Enum):
    """Component execution status"""

    READY = "ready"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ComponentMetadata:
    """Component metadata structure"""

    id: str
    name: str
    version: str
    capabilities: List[str]
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    static_params: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    author: str = "unknown"
    description: str = ""
    dependencies: List[str] = field(default_factory=list)

    # Dynamic fields (added during runtime, cleared by clear_dynamic)
    dynamic_fields: Dict[str, Any] = field(default_factory=dict)

    def has_capability(self, capability: str) -> bool:
        """Check if component has a specific capability"""
        return capability in self.capabilities

    def matches_capabilities(self, required_capabilities: List[str]) -> bool:
        """Check if component matches all required capabilities"""
        return all(cap in self.capabilities for cap in required_capabilities)

    def get_static_param(self, key: str, default: Any = None) -> Any:
        """Get a static parameter value"""
        return self.static_params.get(key, default)

    def get_dynamic_field(self, key: str, default: Any = None) -> Any:
        """Get a dynamic field value"""
        return self.dynamic_fields.get(key, default)

    def set_dynamic_field(self, key: str, value: Any):
        """Set a dynamic field value"""
        self.dynamic_fields[key] = value

    def list_dynamic_fields(self) -> List[str]:
        """List all dynamic field names"""
        return list(self.dynamic_fields.keys())

    def clear_dynamic_fields(self):
        """Clear all dynamic fields"""
        self.dynamic_fields.clear()

    @classmethod
    def from_dict(
        cls, data: Dict[str, Any], clear_dynamic: bool = False
    ) -> "ComponentMetadata":
        """
        Create ComponentMetadata from dictionary (loaded from YAML/JSON).

        Args:
            data: Dictionary with component metadata
            clear_dynamic: If True, ignore dynamic fields from data

        Returns:
            ComponentMetadata instance
        """
        # Extract static fields
        static_fields = {
            "id": data.get("id", ""),
            "name": data.get("name", ""),
            "version": data.get("version", "1.0.0"),
            "capabilities": data.get("capabilities", []),
            "input_schema": data.get("input_schema", {}),
            "output_schema": data.get("output_schema", {}),
            "tags": data.get("tags", []),
            "author": data.get("author", "unknown"),
            "description": data.get("description", ""),
            "dependencies": data.get("dependencies", []),
        }

        # Handle static_params
        static_params = data.get("static_params", {}).copy()

        # Move component_path from root level to static_params if it exists
        if "component_path" in data and "component_path" not in static_params:
            static_params["component_path"] = data["component_path"]

        static_fields["static_params"] = static_params

        # Handle dynamic fields
        dynamic_fields = {}
        if not clear_dynamic:
            # Define which fields are considered dynamic (added during runtime)
            dynamic_field_names = {
                "semantic_features",
                "quantitative_metrics",
                "input_analysis",
                "output_analysis",
                "performance_metrics",
                "execution_history",
                "usage_patterns",
                "optimization_insights",
            }

            # Extract dynamic fields from data
            for field_name in dynamic_field_names:
                if field_name in data:
                    dynamic_fields[field_name] = data[field_name]

        static_fields["dynamic_fields"] = dynamic_fields

        return cls(**static_fields)

    def instantiate(self) -> "ComponentInterface":
        """
        Instantiate a component from this metadata.

        Uses native implementations when available, falls back to legacy adapter
        for components that haven't been migrated yet.

        Returns:
            Component instance
        """
        # Use component_path to dynamically load the component class
        component_path = self.get_static_param("component_path")
        if not component_path:
            raise ValueError(
                f"Component {self.id} must specify 'component_path' in static_params"
            )

        # Dynamic import and instantiation
        import importlib.util
        import sys
        from pathlib import Path

        # Convert relative path to absolute path
        if not Path(component_path).is_absolute():
            project_root = Path(__file__).parent.parent.parent.parent
            component_path = project_root / component_path

        # Load the module
        spec = importlib.util.spec_from_file_location(
            "component_module", component_path
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load component from {component_path}")

        module = importlib.util.module_from_spec(spec)
        sys.modules["component_module"] = module
        spec.loader.exec_module(module)

        # Find the component class (should implement ComponentInterface but not be ComponentInterface itself)
        component_class = None
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type)
                and hasattr(attr, "__bases__")
                and any("ComponentInterface" in str(base) for base in attr.__mro__)
                and attr.__name__
                != "ComponentInterface"  # Skip the abstract base class
                and not getattr(attr, "__abstractmethods__", None)
            ):  # Skip abstract classes
                component_class = attr
                break

        if component_class is None:
            raise ImportError(
                f"No ComponentInterface implementation found in {component_path}"
            )

        return component_class(self)


class ComponentInterface(ABC):
    """Abstract interface for all components"""

    @abstractmethod
    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute component logic and return updated state.

        Args:
            state: Current workflow state

        Returns:
            Updated workflow state
        """
        pass

    @abstractmethod
    def validate_input(self, state: Dict[str, Any]) -> bool:
        """
        Validate input state against component requirements.

        Args:
            state: Workflow state to validate

        Returns:
            True if input is valid, False otherwise
        """
        pass

    @abstractmethod
    def get_metadata(self) -> ComponentMetadata:
        """
        Get component metadata.

        Returns:
            Component metadata object
        """
        pass

    def initialize(self) -> None:
        """Initialize component (called once before execution)"""
        pass

    def cleanup(self) -> None:
        """Cleanup component resources (called after execution)"""
        pass

    def get_status(self) -> ComponentStatus:
        """Get current component status"""
        return ComponentStatus.READY


class Component:
    """
    Concrete component wrapper that combines metadata and implementation.

    This class provides a standardized interface for all components
    while allowing flexible implementation strategies.
    """

    def __init__(self, metadata: ComponentMetadata, implementation: ComponentInterface):
        """
        Initialize component with metadata and implementation.

        Args:
            metadata: Component metadata
            implementation: Component implementation
        """
        self.metadata = metadata
        self.implementation = implementation
        self._status = ComponentStatus.READY
        self._execution_count = 0
        self._last_execution_time = None

    def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute component with state validation and error handling.

        Args:
            state: Current workflow state

        Returns:
            Updated workflow state

        Raises:
            ValueError: If input validation fails
            RuntimeError: If execution fails
        """
        # Validate input
        if not self.implementation.validate_input(state):
            raise ValueError(f"Invalid input for component {self.metadata.id}")

        # Update status
        self._status = ComponentStatus.EXECUTING

        try:
            # Execute implementation
            import time

            start_time = time.time()

            result = self.implementation.execute(state)

            end_time = time.time()
            self._last_execution_time = end_time - start_time
            self._execution_count += 1

            # Update status
            self._status = ComponentStatus.COMPLETED

            # Add execution metadata to trace
            if "trace" in result:
                result["trace"].append(
                    {
                        "component_id": self.metadata.id,
                        "execution_time": self._last_execution_time,
                        "timestamp": end_time,
                        "status": "success",
                    }
                )

            return result

        except Exception as e:
            self._status = ComponentStatus.FAILED

            # Add error to trace
            if "trace" in state:
                state["trace"].append(
                    {
                        "component_id": self.metadata.id,
                        "error": str(e),
                        "timestamp": time.time(),
                        "status": "failed",
                    }
                )

            raise RuntimeError(f"Component {self.metadata.id} execution failed: {e}")

    def get_id(self) -> str:
        """Get component ID"""
        return self.metadata.id

    def get_metadata(self) -> ComponentMetadata:
        """Get component metadata (for backward compatibility)"""
        return self.metadata

    def get_capabilities(self) -> List[str]:
        """Get component capabilities"""
        return self.metadata.capabilities

    def get_status(self) -> ComponentStatus:
        """Get current execution status"""
        return self._status

    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution statistics"""
        return {
            "execution_count": self._execution_count,
            "last_execution_time": self._last_execution_time,
            "status": self._status.value,
        }

    def get_dynamic_field(self, key: str, default: Any = None) -> Any:
        """Get a dynamic field value from metadata"""
        return self.metadata.get_dynamic_field(key, default)

    def set_dynamic_field(self, key: str, value: Any):
        """Set a dynamic field value in metadata"""
        self.metadata.set_dynamic_field(key, value)

    def list_dynamic_fields(self) -> List[str]:
        """List all dynamic field names from metadata"""
        return self.metadata.list_dynamic_fields()

    def clear_dynamic_fields(self):
        """Clear all dynamic fields from metadata"""
        self.metadata.clear_dynamic_fields()

    def reset_status(self):
        """Reset component status to ready"""
        self._status = ComponentStatus.READY


class ComponentFactory(ABC):
    """Abstract factory for creating components"""

    @abstractmethod
    def create_component(self, metadata: ComponentMetadata) -> Component:
        """
        Create component from metadata.

        Args:
            metadata: Component metadata

        Returns:
            Configured component instance
        """
        pass

    @abstractmethod
    def supports_component_type(self, component_type: str) -> bool:
        """
        Check if factory supports a component type.

        Args:
            component_type: Component type string

        Returns:
            True if supported, False otherwise
        """
        pass


class ComponentRegistry:
    """Registry for component factories and instances"""

    def __init__(self):
        self._factories: Dict[str, ComponentFactory] = {}
        self._components: Dict[str, Component] = {}

    def register_factory(self, component_type: str, factory: ComponentFactory):
        """Register a component factory"""
        self._factories[component_type] = factory

    def register_component(self, component: Component):
        """Register a component instance"""
        self._components[component.get_id()] = component

    def get_component(self, component_id: str) -> Optional[Component]:
        """Get component by ID"""
        return self._components.get(component_id)

    def get_components_by_capability(self, capability: str) -> List[Component]:
        """Get components that have a specific capability"""
        return [
            comp
            for comp in self._components.values()
            if comp.metadata.has_capability(capability)
        ]

    def list_component_ids(self) -> List[str]:
        """List all registered component IDs"""
        return list(self._components.keys())

    def get_all_capabilities(self) -> List[str]:
        """Get all available capabilities"""
        capabilities = set()
        for component in self._components.values():
            capabilities.update(component.get_capabilities())
        return list(capabilities)


# Component validation schemas
@dataclass
class ComponentValidationResult:
    """Result of component validation"""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def add_error(self, error: str):
        """Add validation error"""
        self.errors.append(error)
        self.is_valid = False

    def add_warning(self, warning: str):
        """Add validation warning"""
        self.warnings.append(warning)


class ComponentValidator:
    """Validates component metadata and implementations"""

    @staticmethod
    def validate_metadata(metadata: ComponentMetadata) -> ComponentValidationResult:
        """Validate component metadata"""
        result = ComponentValidationResult(is_valid=True)

        # Required fields validation
        if not metadata.id:
            result.add_error("Component ID is required")

        if not metadata.name:
            result.add_error("Component name is required")

        if not metadata.version:
            result.add_error("Component version is required")

        if not metadata.capabilities:
            result.add_error("Component must have at least one capability")

        # Schema validation
        if not isinstance(metadata.input_schema, dict):
            result.add_error("Input schema must be a dictionary")

        if not isinstance(metadata.output_schema, dict):
            result.add_error("Output schema must be a dictionary")

        # Capability validation
        for cap in metadata.capabilities:
            if not isinstance(cap, str) or not cap.strip():
                result.add_error(f"Invalid capability: {cap}")

        return result

    @staticmethod
    def validate_implementation(
        implementation: ComponentInterface,
    ) -> ComponentValidationResult:
        """Validate component implementation"""
        result = ComponentValidationResult(is_valid=True)

        # Check required methods
        required_methods = ["execute", "validate_input", "get_metadata"]
        for method in required_methods:
            if not hasattr(implementation, method):
                result.add_error(f"Implementation missing required method: {method}")
            elif not callable(getattr(implementation, method)):
                result.add_error(f"Implementation method not callable: {method}")

        return result
