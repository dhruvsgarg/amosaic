"""
State Manager

Provides workflow state management, validation, and transformation utilities.
Extracted from the original execution logic with improved interfaces.
"""

from typing import Dict, List, Any, Optional, Union, Set, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import copy
import time
import logging
from enum import Enum

logger = logging.getLogger(__name__)


class StateValidationLevel(Enum):
    """Levels of state validation"""

    NONE = "none"
    BASIC = "basic"
    STRICT = "strict"
    CUSTOM = "custom"


@dataclass
class ExecutionState:
    """
    Standardized execution state structure.

    This replaces the TypedDict approach from the original Orchestrator
    with a more flexible and extensible dataclass.
    """

    # Core execution fields
    user_input: str
    intent: Optional[int] = None
    trace: List[Dict[str, Any]] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    # Component output fields (dynamically added during execution)
    named_entities: Optional[List[str]] = None
    categorized_entities: Optional[Dict[str, List[str]]] = None
    retrieved_products: Optional[List[Any]] = None
    retrieval_strategy: Optional[str] = None

    # Metadata
    execution_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for component execution"""
        result = {
            "user_input": self.user_input,
            "trace": self.trace,
            "timestamp": self.timestamp,
        }

        # Add optional fields if present
        if self.intent is not None:
            result["intent"] = self.intent
        if self.named_entities is not None:
            result["named_entities"] = self.named_entities
        if self.categorized_entities is not None:
            result["categorized_entities"] = self.categorized_entities
        if self.retrieved_products is not None:
            result["retrieved_products"] = self.retrieved_products
        if self.retrieval_strategy is not None:
            result["retrieval_strategy"] = self.retrieval_strategy
        if self.execution_id is not None:
            result["execution_id"] = self.execution_id

        # Add metadata
        result.update(self.metadata)

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExecutionState":
        """Create ExecutionState from dictionary"""

        # Extract known fields
        known_fields = {
            "user_input",
            "intent",
            "trace",
            "timestamp",
            "named_entities",
            "categorized_entities",
            "retrieved_products",
            "retrieval_strategy",
            "execution_id",
        }

        kwargs = {}
        metadata = {}

        for key, value in data.items():
            if key in known_fields:
                kwargs[key] = value
            else:
                metadata[key] = value

        kwargs["metadata"] = metadata
        return cls(**kwargs)

    def update_from_dict(self, data: Dict[str, Any]) -> "ExecutionState":
        """Update state from dictionary, returning new instance"""
        current_dict = self.to_dict()
        current_dict.update(data)
        return ExecutionState.from_dict(current_dict)

    def add_trace_entry(self, entry: Dict[str, Any]) -> None:
        """Add entry to execution trace"""
        if "timestamp" not in entry:
            entry["timestamp"] = time.time()
        self.trace.append(entry)

    def get_trace_for_component(self, component_id: str) -> List[Dict[str, Any]]:
        """Get trace entries for specific component"""
        return [
            entry for entry in self.trace if entry.get("component_id") == component_id
        ]


class StateValidator(ABC):
    """Abstract state validator interface"""

    @abstractmethod
    def validate(self, state: Dict[str, Any]) -> bool:
        """
        Validate state.

        Args:
            state: State to validate

        Returns:
            True if valid, False otherwise
        """
        pass

    @abstractmethod
    def get_validation_errors(self, state: Dict[str, Any]) -> List[str]:
        """
        Get validation errors for state.

        Args:
            state: State to validate

        Returns:
            List of validation error messages
        """
        pass


class BasicStateValidator(StateValidator):
    """Basic state validator that checks required fields"""

    def __init__(self, required_fields: Set[str] = None):
        """
        Initialize basic validator.

        Args:
            required_fields: Set of required field names
        """
        self.required_fields = required_fields or {"user_input"}

    def validate(self, state: Dict[str, Any]) -> bool:
        """Validate that all required fields are present"""
        return all(field in state for field in self.required_fields)

    def get_validation_errors(self, state: Dict[str, Any]) -> List[str]:
        """Get list of missing required fields"""
        missing_fields = [field for field in self.required_fields if field not in state]
        return [f"Missing required field: {field}" for field in missing_fields]


class SchemaStateValidator(StateValidator):
    """State validator that validates against JSON schema"""

    def __init__(self, schema: Dict[str, Any]):
        """
        Initialize schema validator.

        Args:
            schema: JSON schema for validation
        """
        self.schema = schema
        self._validator = None

        # Try to import jsonschema if available
        try:
            import jsonschema

            self._validator = jsonschema.Draft7Validator(schema)
        except ImportError:
            logger.warning("jsonschema not available, falling back to basic validation")

    def validate(self, state: Dict[str, Any]) -> bool:
        """Validate state against schema"""
        if self._validator is None:
            # Fall back to basic validation
            return "user_input" in state

        return self._validator.is_valid(state)

    def get_validation_errors(self, state: Dict[str, Any]) -> List[str]:
        """Get schema validation errors"""
        if self._validator is None:
            return ["Schema validation not available"]

        errors = []
        for error in self._validator.iter_errors(state):
            errors.append(
                f"Schema error at {'.'.join(str(p) for p in error.path)}: {error.message}"
            )

        return errors


class StateTransformer(ABC):
    """Abstract state transformer interface"""

    @abstractmethod
    def transform(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform state.

        Args:
            state: Input state

        Returns:
            Transformed state
        """
        pass


class StateManager:
    """
    Core state manager for workflow execution.

    Handles state validation, transformation, and lifecycle management
    throughout the execution process.
    """

    def __init__(
        self,
        validation_level: StateValidationLevel = StateValidationLevel.BASIC,
        validator: Optional[StateValidator] = None,
        transformers: Optional[List[StateTransformer]] = None,
    ):
        """
        Initialize state manager.

        Args:
            validation_level: Level of validation to perform
            validator: Custom validator (overrides validation_level)
            transformers: List of state transformers to apply
        """
        self.validation_level = validation_level
        self.transformers = transformers or []

        # Set up validator
        if validator is not None:
            self.validator = validator
        elif validation_level == StateValidationLevel.BASIC:
            self.validator = BasicStateValidator()
        elif validation_level == StateValidationLevel.STRICT:
            self.validator = BasicStateValidator({"user_input", "trace", "timestamp"})
        else:
            self.validator = None

        self._state_history: List[Dict[str, Any]] = []
        self._enable_history = False

    def enable_history(self, enable: bool = True):
        """Enable or disable state history tracking"""
        self._enable_history = enable
        if not enable:
            self._state_history.clear()

    def create_initial_state(self, user_input: str, **kwargs) -> ExecutionState:
        """
        Create initial execution state.

        Args:
            user_input: User input string
            **kwargs: Additional state fields

        Returns:
            Initial execution state
        """

        state = ExecutionState(
            user_input=user_input,
            timestamp=time.time(),
            execution_id=kwargs.get("execution_id", f"exec_{int(time.time())}"),
        )

        # Add any additional fields
        for key, value in kwargs.items():
            if key != "execution_id":  # Already handled
                state.metadata[key] = value

        # Validate initial state
        state_dict = state.to_dict()
        if not self.validate_state(state_dict):
            errors = self.get_validation_errors(state_dict)
            raise ValueError(f"Invalid initial state: {errors}")

        # Track history
        if self._enable_history:
            self._state_history.append(copy.deepcopy(state_dict))

        logger.info(f"Created initial state for execution: {state.execution_id}")
        return state

    def validate_state(self, state: Dict[str, Any]) -> bool:
        """
        Validate state.

        Args:
            state: State to validate

        Returns:
            True if valid, False otherwise
        """

        if self.validation_level == StateValidationLevel.NONE:
            return True

        if self.validator is None:
            return True

        return self.validator.validate(state)

    def get_validation_errors(self, state: Dict[str, Any]) -> List[str]:
        """
        Get validation errors for state.

        Args:
            state: State to validate

        Returns:
            List of validation error messages
        """

        if self.validator is None:
            return []

        return self.validator.get_validation_errors(state)

    def transform_state(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply transformers to state.

        Args:
            state: Input state

        Returns:
            Transformed state
        """

        result = copy.deepcopy(state)

        for transformer in self.transformers:
            try:
                result = transformer.transform(result)
            except Exception as e:
                logger.error(f"State transformation failed: {e}")
                # Continue with untransformed state
                break

        return result

    def update_state(
        self,
        current_state: Union[Dict[str, Any], ExecutionState],
        updates: Dict[str, Any],
        validate: bool = True,
    ) -> Dict[str, Any]:
        """
        Update state with new values.

        Args:
            current_state: Current state
            updates: Updates to apply
            validate: Whether to validate updated state

        Returns:
            Updated state dictionary

        Raises:
            ValueError: If validation fails
        """

        # Convert to dict if needed
        if isinstance(current_state, ExecutionState):
            state_dict = current_state.to_dict()
        else:
            state_dict = copy.deepcopy(current_state)

        # Apply updates
        state_dict.update(updates)

        # Handle special case for trace merging
        has_trace_in_current = (
            isinstance(current_state, ExecutionState)
            and current_state.trace is not None
        ) or (isinstance(current_state, dict) and "trace" in current_state)

        if "trace" in updates and has_trace_in_current:
            if isinstance(current_state, ExecutionState):
                original_trace = current_state.trace
            else:
                original_trace = current_state.get("trace", [])

            # If updates contains trace, merge them
            if isinstance(updates["trace"], list):
                state_dict["trace"] = original_trace + updates["trace"]

        # Apply transformers
        state_dict = self.transform_state(state_dict)

        # Validate if requested
        if validate and not self.validate_state(state_dict):
            errors = self.get_validation_errors(state_dict)
            raise ValueError(f"State validation failed after update: {errors}")

        # Track history
        if self._enable_history:
            self._state_history.append(copy.deepcopy(state_dict))

        return state_dict

    def merge_states(self, *states: Dict[str, Any]) -> Dict[str, Any]:
        """
        Merge multiple states into one.

        Args:
            *states: States to merge (later states override earlier ones)

        Returns:
            Merged state
        """

        if not states:
            return {}

        result = copy.deepcopy(states[0])

        for state in states[1:]:
            for key, value in state.items():
                if key == "trace" and key in result:
                    # Merge trace lists
                    if isinstance(result[key], list) and isinstance(value, list):
                        result[key].extend(value)
                    else:
                        result[key] = value
                else:
                    result[key] = value

        return result

    def get_state_history(self) -> List[Dict[str, Any]]:
        """Get state history (if enabled)"""
        return copy.deepcopy(self._state_history)

    def clear_history(self):
        """Clear state history"""
        self._state_history.clear()

    def get_state_summary(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get summary of state for logging/debugging.

        Args:
            state: State to summarize

        Returns:
            State summary
        """

        summary = {
            "keys": list(state.keys()),
            "user_input_length": len(state.get("user_input", "")),
            "trace_entries": len(state.get("trace", [])),
            "timestamp": state.get("timestamp"),
            "execution_id": state.get("execution_id"),
        }

        # Add type information for complex fields
        for key, value in state.items():
            if key not in summary:
                if isinstance(value, (list, dict)):
                    summary[f"{key}_type"] = type(value).__name__
                    if isinstance(value, list):
                        summary[f"{key}_length"] = len(value)
                    elif isinstance(value, dict):
                        summary[f"{key}_keys"] = len(value)

        return summary


# State transformation utilities
class StateNormalizer(StateTransformer):
    """Transformer that normalizes state fields"""

    def transform(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize state fields"""
        result = copy.deepcopy(state)

        # Ensure trace is a list
        if "trace" not in result:
            result["trace"] = []
        elif not isinstance(result["trace"], list):
            result["trace"] = []

        # Ensure timestamp is present
        if "timestamp" not in result:
            result["timestamp"] = time.time()

        # Normalize user_input
        if "user_input" in result and isinstance(result["user_input"], str):
            result["user_input"] = result["user_input"].strip()

        return result


class StateFieldFilter(StateTransformer):
    """Transformer that filters state fields"""

    def __init__(self, allowed_fields: Set[str]):
        """
        Initialize field filter.

        Args:
            allowed_fields: Set of allowed field names
        """
        self.allowed_fields = allowed_fields

    def transform(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Filter state to only include allowed fields"""
        return {
            key: value for key, value in state.items() if key in self.allowed_fields
        }


class StateFieldMapper(StateTransformer):
    """Transformer that maps field names"""

    def __init__(self, field_mapping: Dict[str, str]):
        """
        Initialize field mapper.

        Args:
            field_mapping: Dictionary mapping old field names to new names
        """
        self.field_mapping = field_mapping

    def transform(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Map field names according to mapping"""
        result = {}

        for key, value in state.items():
            new_key = self.field_mapping.get(key, key)
            result[new_key] = value

        return result
