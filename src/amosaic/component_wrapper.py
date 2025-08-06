"""
Component wrapper for capturing execution metrics and integrating with monitoring system.
"""

import time
import logging
import functools
import inspect
from typing import Any, Dict, Optional, Callable, Type
from .monitoring import get_monitor

logger = logging.getLogger(__name__)


class ComponentWrapper:
    """Wrapper that captures component execution metrics."""

    def __init__(self, component_instance: Any, component_id: str, component_type: str):
        self.component_instance = component_instance
        self.component_id = component_id
        self.component_type = component_type
        self.monitor = get_monitor()

        # Wrap all callable methods
        self._wrap_methods()

        logger.info(f"Wrapped component {component_id} of type {component_type}")

    def _wrap_methods(self):
        """Wrap all callable methods of the component instance."""
        for attr_name in dir(self.component_instance):
            if attr_name.startswith("_"):
                continue  # Skip __call__ here, handle it separately

            attr = getattr(self.component_instance, attr_name)
            if callable(attr):
                wrapped_method = self._create_wrapped_method(attr, attr_name)
                setattr(self, attr_name, wrapped_method)

        # Special handling for __call__ - define it as a proper method
        if hasattr(self.component_instance, "__call__"):
            self._has_call_method = True

    def __call__(self, *args, **kwargs):
        """Make ComponentWrapper callable if the wrapped component is callable."""
        if not hasattr(self, "_has_call_method"):
            raise TypeError(f"'{type(self).__name__}' object is not callable")

        if not self.monitor:
            # No monitoring available, just call original method
            return self.component_instance(*args, **kwargs)

        # Prepare input data for logging
        input_data = self._serialize_inputs(args, kwargs, "__call__")

        # Log component start
        event_id = self.monitor.log_component_start(
            component_id=self.component_id,
            component_type=self.component_type,
            input_data=input_data,
            metadata={"method": "__call__"},
        )

        start_time = time.time()

        try:
            # Execute the original method
            result = self.component_instance(*args, **kwargs)

            # Calculate duration
            duration_ms = (time.time() - start_time) * 1000

            # Prepare output data for logging
            output_data = self._serialize_output(result, "__call__")

            # Log successful completion
            self.monitor.log_component_end(
                component_id=self.component_id,
                component_type=self.component_type,
                event_id=event_id,
                duration_ms=duration_ms,
                output_data=output_data,
                metadata={"method": "__call__"},
            )

            return result

        except Exception as e:
            # Log error
            self.monitor.log_component_error(
                component_id=self.component_id,
                component_type=self.component_type,
                event_id=event_id,
                error_info=str(e),
                metadata={"method": "__call__"},
            )
            raise

    def _create_wrapped_method(
        self, original_method: Callable, method_name: str
    ) -> Callable:
        """Create a wrapped version of a method that captures metrics."""

        @functools.wraps(original_method)
        def wrapped_method(*args, **kwargs):
            if not self.monitor:
                # No monitoring available, just call original method
                return original_method(*args, **kwargs)

            # Prepare input data for logging
            input_data = self._serialize_inputs(args, kwargs, method_name)

            # Log component start
            event_id = self.monitor.log_component_start(
                component_id=self.component_id,
                component_type=self.component_type,
                input_data=input_data,
                metadata={"method": method_name},
            )

            start_time = time.time()

            try:
                # Execute the original method
                result = original_method(*args, **kwargs)

                # Calculate duration
                duration_ms = (time.time() - start_time) * 1000

                # Prepare output data for logging
                output_data = self._serialize_output(result, method_name)

                # Log successful completion
                self.monitor.log_component_end(
                    component_id=self.component_id,
                    component_type=self.component_type,
                    event_id=event_id,
                    duration_ms=duration_ms,
                    output_data=output_data,
                    metadata={"method": method_name},
                )

                return result

            except Exception as e:
                # Log error
                self.monitor.log_component_error(
                    component_id=self.component_id,
                    component_type=self.component_type,
                    event_id=event_id,
                    error_info=str(e),
                    metadata={"method": method_name, "error_type": type(e).__name__},
                )

                # Re-raise the exception
                raise

        return wrapped_method

    def _serialize_inputs(
        self, args: tuple, kwargs: dict, method_name: str
    ) -> Dict[str, Any]:
        """Serialize method inputs for logging."""
        try:
            # Generic serialization for any component type
            input_data = {
                "method": method_name,
                "args_count": len(args),
                "kwargs_keys": list(kwargs.keys()) if kwargs else [],
                "total_params": len(args) + len(kwargs),
            }

            # Capture first argument if it's a basic type or small collection
            if args:
                first_arg = args[0]
                if isinstance(first_arg, (str, int, float, bool)):
                    input_data["first_arg"] = (
                        first_arg
                        if len(str(first_arg)) < 1000
                        else f"<large_{type(first_arg).__name__}>"
                    )
                elif isinstance(first_arg, (list, dict)):
                    input_data["first_arg_type"] = type(first_arg).__name__
                    input_data["first_arg_size"] = len(first_arg)
                    if len(str(first_arg)) < 500:
                        input_data["first_arg_sample"] = first_arg
                else:
                    input_data["first_arg_type"] = type(first_arg).__name__

            # Capture kwargs generically
            for key, value in kwargs.items():
                if isinstance(value, (str, int, float, bool)):
                    input_data[f"param_{key}"] = (
                        value
                        if len(str(value)) < 1000
                        else f"<large_{type(value).__name__}>"
                    )
                elif isinstance(value, (list, dict)):
                    input_data[f"param_{key}_type"] = type(value).__name__
                    input_data[f"param_{key}_size"] = len(value)
                    if len(str(value)) < 500:
                        input_data[f"param_{key}_sample"] = value
                else:
                    input_data[f"param_{key}_type"] = type(value).__name__

            return input_data

        except Exception as e:
            logger.warning(
                f"Failed to serialize inputs for {self.component_id}.{method_name}: {e}"
            )
            return {"method": method_name, "serialization_error": str(e)}

    def _serialize_output(self, result: Any, method_name: str) -> Dict[str, Any]:
        """Serialize method output for logging."""
        try:
            output_data = {
                "method": method_name,
                "result_type": type(result).__name__,
            }

            # Generic output pattern capture based on result type
            if isinstance(result, (str, int, float, bool)):
                output_data["result_value"] = (
                    result
                    if len(str(result)) < 1000
                    else f"<large_{type(result).__name__}>"
                )
            elif isinstance(result, dict):
                output_data["result_keys"] = list(result.keys())
                output_data["result_key_count"] = len(result)

                # Capture all dict fields generically
                for key, value in result.items():
                    if isinstance(value, (str, int, float, bool)):
                        output_data[f"field_{key}"] = (
                            value
                            if len(str(value)) < 1000
                            else f"<large_{type(value).__name__}>"
                        )
                    elif isinstance(value, list):
                        output_data[f"field_{key}_type"] = "list"
                        output_data[f"field_{key}_count"] = len(value)
                        if value and len(str(value[:3])) < 500:
                            output_data[f"field_{key}_sample"] = value[:3]
                    elif isinstance(value, dict):
                        output_data[f"field_{key}_type"] = "dict"
                        output_data[f"field_{key}_keys"] = list(value.keys())
                    else:
                        output_data[f"field_{key}_type"] = type(value).__name__

            elif isinstance(result, list):
                output_data["result_count"] = len(result)
                if result:
                    output_data["result_item_type"] = type(result[0]).__name__
                    if len(str(result[:3])) < 500:
                        output_data["result_sample"] = result[:3]
            else:
                output_data["result_summary"] = str(result)[:200] if result else None

            return output_data

        except Exception as e:
            logger.warning(
                f"Failed to serialize output for {self.component_id}.{method_name}: {e}"
            )
            return {
                "method": method_name,
                "result_type": type(result).__name__,
                "serialization_error": str(e),
            }

    def __getattr__(self, name):
        """Delegate attribute access to the wrapped component."""
        return getattr(self.component_instance, name)


def wrap_component(
    component_instance: Any, component_id: str, component_type: str
) -> ComponentWrapper:
    """Create a wrapped version of a component instance."""
    return ComponentWrapper(component_instance, component_id, component_type)


def auto_wrap_from_registry(
    registry, component_ids: Optional[list] = None
) -> Dict[str, ComponentWrapper]:
    """Automatically wrap components from a registry."""
    wrapped_components = {}

    if component_ids is None:
        # Wrap all components in registry
        component_ids = [comp.id for comp in registry.components]

    for component_id in component_ids:
        try:
            # Get component metadata
            component_meta = registry.get(component_id)

            # Instantiate the component
            component_instance = component_meta.instantiate()

            # Determine component type generically from capabilities or ID
            component_type = "component"
            if component_meta.capabilities:
                # Use first capability as component type
                component_type = component_meta.capabilities[0].replace("_", "-")

            # Wrap the component
            wrapped = wrap_component(component_instance, component_id, component_type)
            wrapped_components[component_id] = wrapped

            logger.info(f"Auto-wrapped component {component_id} ({component_type})")

        except Exception as e:
            logger.error(f"Failed to auto-wrap component {component_id}: {e}")

    return wrapped_components


class WorkflowContext:
    """Context manager for tracking workflow execution."""

    def __init__(self, workflow_id: str):
        self.workflow_id = workflow_id
        self.monitor = get_monitor()

    def __enter__(self):
        if self.monitor:
            self.monitor.workflow_tracker.start_workflow(self.workflow_id)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.monitor:
            self.monitor.workflow_tracker.end_workflow(self.workflow_id)
