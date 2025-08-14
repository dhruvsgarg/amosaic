"""
Clean Pipeline Implementations

Focused pipeline implementations that properly leverage the new architecture:
- ComponentRegistry for component discovery
- ExecutionEngine for execution
- StateManager for state handling  
- ValidationEngine for validation
- Dedicated planners for component selection
"""

from typing import Dict, List, Any, Optional
import logging
import time

from ..interfaces.pipeline import Pipeline, PipelineResult
from ..core.components import ComponentRegistry
from ..core.execution_engine import (
    ExecutionEngine,
    ExecutionEngineFactory,
    ExecutionConfig,
)
from ..core.state_manager import StateManager, StateValidationLevel
from ..core.validation_engine import ValidationEngine
from .configs import StaticPipelineConfig, GreedyPipelineConfig, RandomPipelineConfig
from .planners import StaticPlanner, GreedyPlanner, RandomPlanner

logger = logging.getLogger(__name__)


class StaticPipeline(Pipeline):
    """
    Static pipeline that executes a predefined sequence of components.

    Perfect for:
    - Known, fixed workflows
    - Deterministic execution
    - Testing and validation
    - Production workflows with stable component sequences
    """

    def __init__(self, config: StaticPipelineConfig, registry: ComponentRegistry):
        """
        Initialize static pipeline with proper architecture composition.

        Args:
            config: Static pipeline configuration
            registry: Component registry
        """
        super().__init__(config)
        self.config = config
        self.registry = registry

        # Initialize core components
        self.state_manager = StateManager(validation_level=StateValidationLevel.BASIC)
        self.validation_engine = ValidationEngine()

        # Initialize execution engine
        execution_config = ExecutionConfig(
            error_strategy=config.error_handling,
            max_execution_time=config.timeout_seconds,
            parallel_execution=(config.execution_strategy == "parallel"),
        )
        self.execution_engine = ExecutionEngineFactory.create_engine(
            config.execution_strategy, execution_config
        )

        # Initialize planner
        self.planner = StaticPlanner(registry, self.validation_engine)

        logger.info(f"Initialized StaticPipeline: {config.name}")

    def run(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """
        Execute the static pipeline.

        Args:
            user_input: User input string
            **kwargs: Additional execution parameters

        Returns:
            Execution results
        """
        start_time = time.time()
        logger.info(f"Executing StaticPipeline: {self.config.name}")

        try:
            # Create initial state
            initial_state = self._create_initial_state(user_input, **kwargs)

            # Create execution plan
            plan = self.planner.create_plan(user_input, initial_state, self.config)

            if not plan:
                return self._create_error_result(
                    "No execution plan created", initial_state, [], start_time
                )

            logger.info(f"Executing plan: {plan}")

            # Get components for execution
            components = self._get_components(plan)
            if not components:
                return self._create_error_result(
                    "No valid components found for execution",
                    initial_state,
                    plan,
                    start_time,
                )

            # Execute the plan
            final_state = self.execution_engine.execute(plan, initial_state, components)

            return self._create_success_result(final_state, plan, start_time)

        except Exception as e:
            logger.error(f"StaticPipeline execution failed: {e}")
            return self._create_error_result(
                str(e),
                initial_state if "initial_state" in locals() else {},
                plan if "plan" in locals() else [],
                start_time,
            )

    def evaluate(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Evaluate static pipeline results"""
        return self._evaluate_results(results, "static")

    def get_required_capabilities(self) -> List[str]:
        """Get required capabilities for this pipeline"""
        return self.config.required_capabilities.copy()

    def _create_initial_state(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """Create initial execution state"""
        state = {
            "user_input": user_input,
            "trace": [],
            **self.config.initial_state,
            **kwargs,
        }

        # Apply state transformations
        for key, transformation in self.config.state_transformations.items():
            if transformation.startswith("${") and transformation.endswith("}"):
                var_name = transformation[2:-1]
                if var_name in kwargs:
                    state[key] = kwargs[var_name]
                elif var_name == "user_input":
                    state[key] = user_input

        return state


class GreedyPipeline(Pipeline):
    """
    Greedy pipeline that dynamically selects components based on capabilities.

    Perfect for:
    - Dynamic workflows
    - Context-aware component selection
    - Adaptive execution based on input
    - Production workflows requiring flexibility
    """

    def __init__(self, config: GreedyPipelineConfig, registry: ComponentRegistry):
        """Initialize greedy pipeline"""
        super().__init__(config)
        self.config = config
        self.registry = registry

        # Initialize core components
        self.state_manager = StateManager(validation_level=StateValidationLevel.BASIC)
        self.validation_engine = ValidationEngine()

        # Initialize execution engine
        execution_config = ExecutionConfig(
            error_strategy=config.error_handling,
            max_execution_time=config.timeout_seconds,
            parallel_execution=(config.execution_strategy == "parallel"),
        )
        self.execution_engine = ExecutionEngineFactory.create_engine(
            config.execution_strategy, execution_config
        )

        # Initialize planner
        self.planner = GreedyPlanner(registry, self.validation_engine)

        logger.info(f"Initialized GreedyPipeline: {config.name}")

    def run(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """Execute the greedy pipeline"""
        start_time = time.time()
        logger.info(f"Executing GreedyPipeline: {self.config.name}")

        try:
            # Create initial state
            initial_state = self._create_initial_state(user_input, **kwargs)

            # Create execution plan using greedy selection
            plan = self.planner.create_plan(user_input, initial_state, self.config)

            if not plan:
                return self._create_error_result(
                    "No suitable components found for required capabilities",
                    initial_state,
                    [],
                    start_time,
                )

            logger.info(f"Executing greedy plan: {plan}")

            # Get components for execution
            components = self._get_components(plan)
            if not components:
                return self._create_error_result(
                    "Selected components are not available",
                    initial_state,
                    plan,
                    start_time,
                )

            # Execute the plan
            final_state = self.execution_engine.execute(plan, initial_state, components)

            return self._create_success_result(final_state, plan, start_time)

        except Exception as e:
            logger.error(f"GreedyPipeline execution failed: {e}")
            return self._create_error_result(
                str(e),
                initial_state if "initial_state" in locals() else {},
                plan if "plan" in locals() else [],
                start_time,
            )

    def evaluate(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Evaluate greedy pipeline results"""
        return self._evaluate_results(results, "greedy")

    def get_required_capabilities(self) -> List[str]:
        """Get required capabilities for this pipeline"""
        return self.config.required_capabilities.copy()

    def _create_initial_state(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """Create initial execution state"""
        return {
            "user_input": user_input,
            "trace": [],
            **self.config.initial_state,
            **kwargs,
        }


class RandomPipeline(Pipeline):
    """
    Random pipeline that randomly selects components for each capability.

    Perfect for:
    - Testing and baseline comparison
    - Exploring component combinations
    - Stress testing
    - Research and experimentation
    """

    def __init__(self, config: RandomPipelineConfig, registry: ComponentRegistry):
        """Initialize random pipeline"""
        super().__init__(config)
        self.config = config
        self.registry = registry

        # Initialize core components
        self.state_manager = StateManager(validation_level=StateValidationLevel.BASIC)
        self.validation_engine = ValidationEngine()

        # Initialize execution engine
        execution_config = ExecutionConfig(
            error_strategy=config.error_handling,
            max_execution_time=config.timeout_seconds,
            parallel_execution=(config.execution_strategy == "parallel"),
        )
        self.execution_engine = ExecutionEngineFactory.create_engine(
            config.execution_strategy, execution_config
        )

        # Initialize planner
        self.planner = RandomPlanner(registry, self.validation_engine)

        logger.info(f"Initialized RandomPipeline: {config.name}")

    def run(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """Execute the random pipeline"""
        start_time = time.time()
        logger.info(f"Executing RandomPipeline: {self.config.name}")

        try:
            # Create initial state
            initial_state = self._create_initial_state(user_input, **kwargs)

            # Create execution plan using random selection
            plan = self.planner.create_plan(user_input, initial_state, self.config)

            if not plan:
                return self._create_error_result(
                    "No components available for random selection",
                    initial_state,
                    [],
                    start_time,
                )

            logger.info(f"Executing random plan: {plan}")

            # Get components for execution
            components = self._get_components(plan)
            if not components:
                return self._create_error_result(
                    "Randomly selected components are not available",
                    initial_state,
                    plan,
                    start_time,
                )

            # Execute the plan
            final_state = self.execution_engine.execute(plan, initial_state, components)

            return self._create_success_result(final_state, plan, start_time)

        except Exception as e:
            logger.error(f"RandomPipeline execution failed: {e}")
            return self._create_error_result(
                str(e),
                initial_state if "initial_state" in locals() else {},
                plan if "plan" in locals() else [],
                start_time,
            )

    def evaluate(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Evaluate random pipeline results"""
        evaluation = self._evaluate_results(results, "random")

        # Add random-specific metrics
        if results:
            # Analyze component diversity
            all_components = []
            for result in results:
                all_components.extend(result.get("plan", []))

            unique_components = len(set(all_components))
            total_components = len(all_components)

            evaluation["random_metrics"] = {
                "component_diversity": unique_components / max(total_components, 1),
                "unique_components": unique_components,
                "total_component_selections": total_components,
            }

        return evaluation

    def get_required_capabilities(self) -> List[str]:
        """Get required capabilities for this pipeline"""
        return self.config.required_capabilities.copy()

    def _create_initial_state(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """Create initial execution state"""
        return {
            "user_input": user_input,
            "trace": [],
            **self.config.initial_state,
            **kwargs,
        }


# Common methods for all pipeline implementations
class PipelineBase:
    """Base class with common pipeline methods"""

    def _get_components(self, plan: List[str]) -> Dict[str, Any]:
        """Get component instances for execution plan"""
        components = {}
        for component_id in plan:
            try:
                component = self.registry.get(component_id)
                if component is None:
                    logger.error(f"Component {component_id} not found in registry")
                    return {}
                components[component_id] = component
            except Exception as e:
                logger.error(f"Error getting component {component_id}: {e}")
                return {}
        return components

    def _create_success_result(
        self, final_state: Dict[str, Any], plan: List[str], start_time: float
    ) -> Dict[str, Any]:
        """Create successful execution result"""
        execution_time = time.time() - start_time

        return {
            "status": "success",
            "final_state": final_state,
            "plan": plan,
            "execution_metadata": {
                "execution_time": execution_time,
                "pipeline_type": self.config.type,
                "pipeline_name": self.config.name,
                "components_executed": len(plan),
            },
        }

    def _create_error_result(
        self,
        error: str,
        initial_state: Dict[str, Any],
        plan: List[str],
        start_time: float,
    ) -> Dict[str, Any]:
        """Create error execution result"""
        execution_time = time.time() - start_time

        return {
            "status": "error",
            "error": error,
            "final_state": initial_state,
            "plan": plan,
            "execution_metadata": {
                "execution_time": execution_time,
                "pipeline_type": self.config.type,
                "pipeline_name": self.config.name,
                "error_type": type(Exception).__name__,
            },
        }

    def _evaluate_results(
        self, results: List[Dict[str, Any]], pipeline_type: str
    ) -> Dict[str, Any]:
        """Common result evaluation logic"""
        if not results:
            return {"error": "No results to evaluate"}

        successful = [r for r in results if r.get("status") == "success"]
        failed = [r for r in results if r.get("status") == "error"]

        execution_times = [
            r.get("execution_metadata", {}).get("execution_time", 0) for r in results
        ]

        # Component usage analysis
        component_usage = {}
        for result in results:
            for component_id in result.get("plan", []):
                component_usage[component_id] = component_usage.get(component_id, 0) + 1

        return {
            "pipeline_type": pipeline_type,
            "total_executions": len(results),
            "successful_executions": len(successful),
            "failed_executions": len(failed),
            "success_rate": len(successful) / len(results),
            "average_execution_time": (
                sum(execution_times) / len(execution_times) if execution_times else 0
            ),
            "component_usage": component_usage,
            "execution_times": {
                "min": min(execution_times) if execution_times else 0,
                "max": max(execution_times) if execution_times else 0,
                "avg": (
                    sum(execution_times) / len(execution_times)
                    if execution_times
                    else 0
                ),
            },
        }


# Mix in the common methods
StaticPipeline.__bases__ = (Pipeline, PipelineBase)
GreedyPipeline.__bases__ = (Pipeline, PipelineBase)
RandomPipeline.__bases__ = (Pipeline, PipelineBase)
