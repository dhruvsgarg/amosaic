"""
Core Execution Engine

Extracted from the original Orchestrator class, this module provides
the core workflow execution logic with clean interfaces and better
separation of concerns.
"""

from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import logging
import time
from ..interfaces.component import Component, ComponentStatus
from ..interfaces.pipeline import PipelineResult

logger = logging.getLogger(__name__)


@dataclass
class ExecutionConfig:
    """Configuration for execution engine"""

    max_execution_time: Optional[float] = None
    enable_logging: bool = True
    enable_monitoring: bool = True
    enable_tracing: bool = True
    parallel_execution: bool = False
    error_strategy: str = "fail_fast"  # "fail_fast", "continue", "retry"
    retry_count: int = 0
    timeout_per_component: Optional[float] = None


@dataclass
class ExecutionContext:
    """Context information for execution"""

    execution_id: str
    user_input: str
    plan: List[str]
    config: ExecutionConfig
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_time: Optional[float] = None
    end_time: Optional[float] = None

    def get_execution_time(self) -> Optional[float]:
        """Get total execution time"""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return None


class ExecutionEngine(ABC):
    """
    Abstract execution engine interface.

    Defines the contract for executing workflows composed of components.
    Different implementations can provide different execution strategies
    (sequential, parallel, graph-based, etc.)
    """

    def __init__(self, config: ExecutionConfig):
        """
        Initialize execution engine with configuration.

        Args:
            config: Execution configuration
        """
        self.config = config
        self._execution_count = 0
        self._performance_stats = {}

    @abstractmethod
    def execute(
        self,
        plan: List[str],
        initial_state: Dict[str, Any],
        components: Dict[str, Component],
        context: Optional[ExecutionContext] = None,
    ) -> PipelineResult:
        """
        Execute a plan using available components.

        Args:
            plan: List of component IDs to execute
            initial_state: Initial workflow state
            components: Dictionary of available components by ID
            context: Optional execution context

        Returns:
            Pipeline execution result
        """
        pass

    def validate_plan(self, plan: List[str], components: Dict[str, Component]) -> bool:
        """
        Validate that a plan can be executed with available components.

        Args:
            plan: List of component IDs
            components: Available components

        Returns:
            True if plan is valid, False otherwise
        """
        for comp_id in plan:
            if comp_id not in components:
                logger.error(f"Component {comp_id} not found in available components")
                return False
        return True

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get execution performance statistics"""
        return {
            "execution_count": self._execution_count,
            "performance_stats": self._performance_stats.copy(),
        }

    def reset_stats(self):
        """Reset performance statistics"""
        self._execution_count = 0
        self._performance_stats.clear()


class SequentialExecutionEngine(ExecutionEngine):
    """
    Sequential execution engine that executes components one by one.

    This is the default execution strategy, similar to the original
    Orchestrator but with cleaner interfaces and better error handling.
    """

    def execute(
        self,
        plan: List[str],
        initial_state: Dict[str, Any],
        components: Dict[str, Component],
        context: Optional[ExecutionContext] = None,
    ) -> PipelineResult:
        """Execute plan sequentially"""

        # Validate inputs
        if not self.validate_plan(plan, components):
            return PipelineResult(
                status="error",
                final_state=initial_state,
                plan=plan,
                execution_metadata={"error": "Invalid plan"},
                error_message="Plan validation failed",
            )

        if not plan:
            logger.warning("Empty plan provided")
            return PipelineResult(
                status="success",
                final_state=initial_state,
                plan=[],
                execution_metadata={"warning": "Empty plan"},
            )

        # Initialize execution context
        if context is None:
            context = ExecutionContext(
                execution_id=f"exec_{int(time.time())}_{self._execution_count}",
                user_input=initial_state.get("user_input", ""),
                plan=plan,
                config=self.config,
            )

        context.start_time = time.time()
        self._execution_count += 1

        # Initialize state with tracing if enabled
        current_state = initial_state.copy()
        if self.config.enable_tracing and "trace" not in current_state:
            current_state["trace"] = []

        execution_metadata = {
            "execution_id": context.execution_id,
            "plan_length": len(plan),
            "components_executed": [],
            "component_timings": {},
        }

        logger.info(f"Starting sequential execution: {context.execution_id}")
        logger.info(f"Plan: {plan}")

        # Execute components sequentially
        for i, comp_id in enumerate(plan):
            logger.info(f"Executing component {i+1}/{len(plan)}: {comp_id}")

            try:
                component = components[comp_id]

                # Check timeout
                if (
                    context.start_time
                    and self.config.max_execution_time
                    and time.time() - context.start_time
                    > self.config.max_execution_time
                ):
                    error_msg = (
                        f"Execution timeout after {self.config.max_execution_time}s"
                    )
                    logger.error(error_msg)
                    return self._create_error_result(
                        current_state, plan, execution_metadata, error_msg, context
                    )

                # Execute component with timing
                comp_start_time = time.time()
                current_state = component.execute(current_state)
                comp_end_time = time.time()
                comp_execution_time = comp_end_time - comp_start_time

                # Record execution metadata
                execution_metadata["components_executed"].append(comp_id)
                execution_metadata["component_timings"][comp_id] = comp_execution_time

                # Update performance stats
                if comp_id not in self._performance_stats:
                    self._performance_stats[comp_id] = {
                        "execution_count": 0,
                        "total_time": 0.0,
                        "average_time": 0.0,
                        "success_count": 0,
                        "failure_count": 0,
                    }

                stats = self._performance_stats[comp_id]
                stats["execution_count"] += 1
                stats["total_time"] += comp_execution_time
                stats["average_time"] = stats["total_time"] / stats["execution_count"]
                stats["success_count"] += 1

                logger.info(
                    f"Component {comp_id} executed successfully in {comp_execution_time:.3f}s"
                )

            except Exception as e:
                error_msg = f"Component {comp_id} execution failed: {str(e)}"
                logger.error(error_msg, exc_info=True)

                # Update failure stats
                if comp_id in self._performance_stats:
                    self._performance_stats[comp_id]["failure_count"] += 1

                # Handle error based on strategy
                if self.config.error_strategy == "fail_fast":
                    return self._create_error_result(
                        current_state, plan, execution_metadata, error_msg, context
                    )
                elif self.config.error_strategy == "continue":
                    # Add error to trace and continue
                    if self.config.enable_tracing and "trace" in current_state:
                        current_state["trace"].append(
                            {
                                "component_id": comp_id,
                                "error": str(e),
                                "timestamp": time.time(),
                                "status": "failed",
                            }
                        )
                    continue
                # For retry strategy, implement retry logic here

        # Finalize execution
        context.end_time = time.time()
        execution_metadata["execution_time"] = context.get_execution_time()
        execution_metadata["success"] = True

        logger.info(f"Sequential execution completed: {context.execution_id}")
        logger.info(
            f"Total execution time: {execution_metadata['execution_time']:.3f}s"
        )

        return PipelineResult(
            status="success",
            final_state=current_state,
            plan=plan,
            execution_metadata=execution_metadata,
            execution_time=execution_metadata["execution_time"],
        )

    def _create_error_result(
        self,
        current_state: Dict[str, Any],
        plan: List[str],
        execution_metadata: Dict[str, Any],
        error_message: str,
        context: ExecutionContext,
    ) -> PipelineResult:
        """Create error result with proper metadata"""
        context.end_time = time.time()
        execution_metadata["execution_time"] = context.get_execution_time()
        execution_metadata["success"] = False
        execution_metadata["error"] = error_message

        return PipelineResult(
            status="error",
            final_state=current_state,
            plan=plan,
            execution_metadata=execution_metadata,
            error_message=error_message,
            execution_time=execution_metadata.get("execution_time"),
        )


class ParallelExecutionEngine(ExecutionEngine):
    """
    Parallel execution engine for independent components.

    This engine can execute components in parallel when they don't
    have dependencies on each other's outputs.
    """

    def __init__(self, config: ExecutionConfig, max_workers: int = 4):
        """
        Initialize parallel execution engine.

        Args:
            config: Execution configuration
            max_workers: Maximum number of parallel workers
        """
        super().__init__(config)
        self.max_workers = max_workers

    def execute(
        self,
        plan: List[str],
        initial_state: Dict[str, Any],
        components: Dict[str, Component],
        context: Optional[ExecutionContext] = None,
    ) -> PipelineResult:
        """Execute plan with parallel execution where possible"""

        # For now, fall back to sequential execution
        # TODO: Implement dependency analysis and parallel execution
        sequential_engine = SequentialExecutionEngine(self.config)
        return sequential_engine.execute(plan, initial_state, components, context)


class ExecutionEngineFactory:
    """Factory for creating execution engines"""

    @staticmethod
    def create_engine(
        engine_type: str, config: ExecutionConfig, **kwargs
    ) -> ExecutionEngine:
        """
        Create execution engine of specified type.

        Args:
            engine_type: Type of engine ("sequential", "parallel")
            config: Execution configuration
            **kwargs: Additional engine-specific parameters

        Returns:
            Configured execution engine
        """
        if engine_type == "sequential":
            return SequentialExecutionEngine(config)
        elif engine_type == "parallel":
            max_workers = kwargs.get("max_workers", 4)
            return ParallelExecutionEngine(config, max_workers)
        else:
            raise ValueError(f"Unknown execution engine type: {engine_type}")

    @staticmethod
    def get_supported_engines() -> List[str]:
        """Get list of supported engine types"""
        return ["sequential", "parallel"]


# Execution state management utilities
class ExecutionStateManager:
    """Manages execution state and provides utilities for state manipulation"""

    @staticmethod
    def create_initial_state(user_input: str, **kwargs) -> Dict[str, Any]:
        """Create initial execution state"""
        state = {"user_input": user_input, "trace": [], "timestamp": time.time()}
        state.update(kwargs)
        return state

    @staticmethod
    def validate_state(state: Dict[str, Any], required_keys: List[str]) -> bool:
        """Validate that state contains required keys"""
        return all(key in state for key in required_keys)

    @staticmethod
    def merge_states(
        base_state: Dict[str, Any], update_state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge two states, with update_state taking precedence"""
        result = base_state.copy()
        result.update(update_state)

        # Special handling for trace - merge lists
        if "trace" in base_state and "trace" in update_state:
            result["trace"] = base_state["trace"] + update_state["trace"]

        return result
