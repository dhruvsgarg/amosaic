"""
Consolidated Component Wrapper

This module consolidates the component wrapping functionality from the original
component_wrapper.py file with enhancements for better monitoring integration.

Key Features:
- Component execution monitoring and metrics collection
- Method wrapping for performance tracking
- Integration with the core monitoring system
- Error handling and logging
- Configurable wrapping behavior
"""

import time
import logging
import functools
import inspect
from typing import Any, Dict, Optional, Callable, Type
from dataclasses import dataclass

from ..monitoring import get_logger, PerformanceTracker

logger = logging.getLogger(__name__)


@dataclass
class WrapperConfig:
    """Configuration for component wrapper behavior"""

    # Monitoring settings
    enable_monitoring: bool = True
    enable_performance_tracking: bool = True
    enable_method_logging: bool = True

    # Wrapping settings
    wrap_private_methods: bool = False
    wrap_special_methods: bool = True

    # Performance settings
    track_memory_usage: bool = False
    track_execution_time: bool = True

    # Logging settings
    log_method_calls: bool = True
    log_method_results: bool = False
    log_level: str = "INFO"


class ComponentWrapper:
    """
    Component wrapper that provides monitoring, performance tracking,
    and logging capabilities for AMosaic components.

    This wrapper consolidates functionality from the original component_wrapper.py
    and integrates with the core monitoring system.
    """

    def __init__(
        self,
        component_instance: Any,
        component_id: str,
        component_type: str,
        config: Optional[WrapperConfig] = None,
    ):
        """
        Initialize component wrapper.

        Args:
            component_instance: The component instance to wrap
            component_id: Unique identifier for the component
            component_type: Type/category of the component
            config: Wrapper configuration
        """
        self.component_instance = component_instance
        self.component_id = component_id
        self.component_type = component_type
        self.config = config or WrapperConfig()

        # Initialize monitoring
        self.logger = get_logger(f"amosaic.components.{component_id}")
        self.performance_tracker = (
            PerformanceTracker() if self.config.enable_performance_tracking else None
        )

        # Execution statistics
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.last_execution_time = 0.0
        self.error_count = 0

        # Wrap methods
        self._wrap_methods()

        if self.config.log_method_calls:
            logger.info(f"Wrapped component {component_id} of type {component_type}")

    def _wrap_methods(self):
        """Wrap all relevant methods of the component instance"""

        # Methods that the wrapper defines itself - don't wrap these
        wrapper_methods = {
            'get_execution_stats', 'get_performance_metrics', 'reset_stats',
            '_wrap_methods', '_create_wrapped_method', '_execute_with_monitoring',
            '_safe_format_result', '__init__', '__call__', '__getattr__', '__repr__'
        }

        for attr_name in dir(self.component_instance):
            # Skip methods that the wrapper defines itself
            if attr_name in wrapper_methods:
                continue
                
            # Skip private methods unless configured
            if attr_name.startswith("_") and not self.config.wrap_private_methods:
                if attr_name != "__call__" or not self.config.wrap_special_methods:
                    continue

            attr = getattr(self.component_instance, attr_name)
            if (
                callable(attr)
                and not attr_name.startswith("__")
                or attr_name == "__call__"
            ):
                wrapped_method = self._create_wrapped_method(attr, attr_name)
                setattr(self, attr_name, wrapped_method)

        # Special handling for __call__ method
        if hasattr(self.component_instance, "__call__"):
            self._has_call_method = True

    def __call__(self, *args, **kwargs):
        """Make ComponentWrapper callable if the wrapped component is callable"""
        if not hasattr(self, "_has_call_method"):
            raise TypeError(f"'{type(self).__name__}' object is not callable")

        return self._execute_with_monitoring(
            self.component_instance.__call__, "__call__", *args, **kwargs
        )

    def _create_wrapped_method(self, method: Callable, method_name: str) -> Callable:
        """Create a wrapped version of a method with monitoring"""

        @functools.wraps(method)
        def wrapped_method(*args, **kwargs):
            return self._execute_with_monitoring(method, method_name, *args, **kwargs)

        return wrapped_method

    def _execute_with_monitoring(
        self, method: Callable, method_name: str, *args, **kwargs
    ) -> Any:
        """Execute method with comprehensive monitoring"""

        # Start tracking
        start_time = time.time()
        self.execution_count += 1
        execution_id = f"{self.component_id}.{method_name}.{self.execution_count}"

        # Start performance tracking
        if self.performance_tracker:
            self.performance_tracker.start_timer(execution_id)

        # Log method call
        if self.config.log_method_calls:
            self.logger.info(
                f"🚀 Executing {method_name}",
                component_id=self.component_id,
                execution_id=execution_id,
            )

        try:
            # Execute the method
            result = method(*args, **kwargs)

            # Calculate execution time
            execution_time = time.time() - start_time
            self.last_execution_time = execution_time
            self.total_execution_time += execution_time

            # End performance tracking
            if self.performance_tracker:
                self.performance_tracker.end_timer(
                    execution_id,
                    tags={
                        "component_id": self.component_id,
                        "component_type": self.component_type,
                        "method": method_name,
                        "status": "success",
                    },
                )

            # Log successful completion
            if self.config.log_method_calls:
                self.logger.info(
                    f"✅ Completed {method_name} ({execution_time:.3f}s)",
                    component_id=self.component_id,
                    execution_time=execution_time,
                    execution_id=execution_id,
                )

            # Log result if configured
            if self.config.log_method_results:
                self.logger.debug(
                    f"Result: {self._safe_format_result(result)}",
                    execution_id=execution_id,
                )

            return result

        except Exception as e:
            # Calculate execution time
            execution_time = time.time() - start_time
            self.last_execution_time = execution_time
            self.total_execution_time += execution_time
            self.error_count += 1

            # End performance tracking with error
            if self.performance_tracker:
                self.performance_tracker.end_timer(
                    execution_id,
                    tags={
                        "component_id": self.component_id,
                        "component_type": self.component_type,
                        "method": method_name,
                        "status": "error",
                    },
                )

            # Log error
            self.logger.error(
                f"❌ Failed {method_name} ({execution_time:.3f}s): {str(e)}",
                component_id=self.component_id,
                execution_time=execution_time,
                execution_id=execution_id,
                error=str(e),
            )

            # Re-raise the exception
            raise

    def _safe_format_result(self, result: Any, max_length: int = 200) -> str:
        """Safely format result for logging"""
        try:
            result_str = str(result)
            if len(result_str) > max_length:
                return result_str[: max_length - 3] + "..."
            return result_str
        except Exception:
            return "<unformattable result>"

    def get_execution_stats(self) -> Dict[str, Any]:
        """Get execution statistics for this component"""
        return {
            "component_id": self.component_id,
            "component_type": self.component_type,
            "execution_count": self.execution_count,
            "total_execution_time": self.total_execution_time,
            "average_execution_time": (
                self.total_execution_time / self.execution_count
                if self.execution_count > 0
                else 0.0
            ),
            "last_execution_time": self.last_execution_time,
            "error_count": self.error_count,
            "success_rate": (
                (self.execution_count - self.error_count) / self.execution_count
                if self.execution_count > 0
                else 0.0
            ),
        }

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get detailed performance metrics"""
        stats = self.get_execution_stats()

        if self.performance_tracker:
            performance_summary = self.performance_tracker.get_summary()
            stats["performance_metrics"] = performance_summary

        return stats

    def reset_stats(self):
        """Reset execution statistics"""
        self.execution_count = 0
        self.total_execution_time = 0.0
        self.last_execution_time = 0.0
        self.error_count = 0

        if self.performance_tracker:
            self.performance_tracker.reset()

        logger.info(f"Reset statistics for component {self.component_id}")

    def __getattr__(self, name: str) -> Any:
        """Delegate attribute access to the wrapped component"""
        try:
            return getattr(self.component_instance, name)
        except AttributeError:
            raise AttributeError(
                f"'{type(self).__name__}' object has no attribute '{name}'"
            )

    def __repr__(self) -> str:
        """String representation of the wrapper"""
        return (
            f"ComponentWrapper(id={self.component_id}, "
            f"type={self.component_type}, "
            f"executions={self.execution_count})"
        )


def wrap_component(
    component_instance: Any,
    component_id: str,
    component_type: str = "unknown",
    config: Optional[WrapperConfig] = None,
) -> ComponentWrapper:
    """
    Convenience function to wrap a component instance.

    Args:
        component_instance: The component to wrap
        component_id: Unique identifier for the component
        component_type: Type/category of the component
        config: Wrapper configuration

    Returns:
        Wrapped component instance
    """
    return ComponentWrapper(
        component_instance=component_instance,
        component_id=component_id,
        component_type=component_type,
        config=config,
    )


def create_wrapper_factory(config: WrapperConfig) -> Callable:
    """
    Create a factory function for creating wrappers with specific configuration.

    Args:
        config: Default wrapper configuration

    Returns:
        Factory function that creates wrappers
    """

    def wrapper_factory(
        component_instance: Any, component_id: str, component_type: str = "unknown"
    ) -> ComponentWrapper:
        return ComponentWrapper(
            component_instance=component_instance,
            component_id=component_id,
            component_type=component_type,
            config=config,
        )

    return wrapper_factory
