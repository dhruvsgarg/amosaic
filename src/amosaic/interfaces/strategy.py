"""
Strategy Interface Definitions

Defines the contracts for search strategies, planning algorithms, and optimization methods.
All strategy implementations must conform to these interfaces.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum


class StrategyType(Enum):
    """Types of strategies"""

    PLANNING = "planning"
    SEARCH = "search"
    OPTIMIZATION = "optimization"
    EVALUATION = "evaluation"


@dataclass
class StrategyConfig:
    """Configuration for strategy execution"""

    type: str
    name: str = ""
    parameters: Dict[str, Any] = field(default_factory=dict)
    constraints: Dict[str, Any] = field(default_factory=dict)
    optimization_goals: List[str] = field(default_factory=list)

    def get_parameter(self, key: str, default: Any = None) -> Any:
        """Get a strategy parameter"""
        return self.parameters.get(key, default)

    def get_constraint(self, key: str, default: Any = None) -> Any:
        """Get a strategy constraint"""
        return self.constraints.get(key, default)


@dataclass
class StrategyResult:
    """Result of strategy execution"""

    success: bool
    result: Any
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_time: Optional[float] = None
    iterations: Optional[int] = None

    def add_metadata(self, key: str, value: Any):
        """Add metadata to result"""
        self.metadata[key] = value


class Strategy(ABC):
    """
    Abstract strategy interface for planning and optimization algorithms.

    Strategies are responsible for making decisions about component selection,
    execution order, and optimization of workflows.
    """

    def __init__(self, config: StrategyConfig):
        """
        Initialize strategy with configuration.

        Args:
            config: Strategy configuration
        """
        self.config = config

    @abstractmethod
    def execute(self, context: Dict[str, Any]) -> StrategyResult:
        """
        Execute the strategy with given context.

        Args:
            context: Execution context containing relevant data

        Returns:
            Strategy execution result
        """
        pass

    @abstractmethod
    def get_strategy_type(self) -> StrategyType:
        """
        Get the type of this strategy.

        Returns:
            Strategy type enum
        """
        pass

    def validate_context(self, context: Dict[str, Any]) -> bool:
        """
        Validate execution context.

        Args:
            context: Context to validate

        Returns:
            True if context is valid, False otherwise
        """
        return isinstance(context, dict)

    def get_config(self) -> StrategyConfig:
        """Get strategy configuration"""
        return self.config


class PlanningStrategy(Strategy):
    """
    Abstract planning strategy for component selection and ordering.

    Planning strategies determine which components to use and in what order
    to execute them based on user input and available capabilities.
    """

    @abstractmethod
    def plan(
        self,
        user_input: str,
        state: Dict[str, Any],
        available_components: List[Any],
        required_capabilities: List[str],
    ) -> List[str]:
        """
        Generate execution plan for given input and requirements.

        Args:
            user_input: User input string
            state: Current workflow state
            available_components: List of available components
            required_capabilities: List of required capabilities

        Returns:
            List of component IDs in execution order
        """
        pass

    def get_strategy_type(self) -> StrategyType:
        """Get strategy type"""
        return StrategyType.PLANNING

    def execute(self, context: Dict[str, Any]) -> StrategyResult:
        """Execute planning strategy"""
        try:
            plan = self.plan(
                context.get("user_input", ""),
                context.get("state", {}),
                context.get("available_components", []),
                context.get("required_capabilities", []),
            )

            return StrategyResult(
                success=True, result=plan, metadata={"plan_length": len(plan)}
            )
        except Exception as e:
            return StrategyResult(
                success=False, result=None, metadata={"error": str(e)}
            )


class SearchStrategy(Strategy):
    """
    Abstract search strategy for optimization and exploration.

    Search strategies explore different configurations, component combinations,
    or parameter settings to find optimal solutions.
    """

    @abstractmethod
    def search(
        self,
        search_space: Dict[str, Any],
        objective_function: callable,
        constraints: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Any, float]:
        """
        Search for optimal solution in given space.

        Args:
            search_space: Definition of search space
            objective_function: Function to optimize
            constraints: Optional constraints on search

        Returns:
            Tuple of (best_solution, best_score)
        """
        pass

    def get_strategy_type(self) -> StrategyType:
        """Get strategy type"""
        return StrategyType.SEARCH

    def execute(self, context: Dict[str, Any]) -> StrategyResult:
        """Execute search strategy"""
        try:
            solution, score = self.search(
                context.get("search_space", {}),
                context.get("objective_function"),
                context.get("constraints"),
            )

            return StrategyResult(
                success=True,
                result={"solution": solution, "score": score},
                metadata={"final_score": score},
            )
        except Exception as e:
            return StrategyResult(
                success=False, result=None, metadata={"error": str(e)}
            )


class EvaluationStrategy(Strategy):
    """
    Abstract evaluation strategy for assessing performance and quality.

    Evaluation strategies define how to measure the success and quality
    of workflow executions and component performances.
    """

    @abstractmethod
    def evaluate(
        self,
        results: List[Dict[str, Any]],
        ground_truth: Optional[List[Dict[str, Any]]] = None,
        metrics: Optional[List[str]] = None,
    ) -> Dict[str, float]:
        """
        Evaluate results against ground truth and metrics.

        Args:
            results: List of execution results to evaluate
            ground_truth: Optional ground truth for comparison
            metrics: Optional list of specific metrics to compute

        Returns:
            Dictionary of metric names to scores
        """
        pass

    def get_strategy_type(self) -> StrategyType:
        """Get strategy type"""
        return StrategyType.EVALUATION

    def execute(self, context: Dict[str, Any]) -> StrategyResult:
        """Execute evaluation strategy"""
        try:
            scores = self.evaluate(
                context.get("results", []),
                context.get("ground_truth"),
                context.get("metrics"),
            )

            return StrategyResult(
                success=True, result=scores, metadata={"num_metrics": len(scores)}
            )
        except Exception as e:
            return StrategyResult(
                success=False, result=None, metadata={"error": str(e)}
            )


class StrategyFactory(ABC):
    """Abstract factory for creating strategies"""

    @abstractmethod
    def create_strategy(self, config: StrategyConfig) -> Strategy:
        """
        Create strategy from configuration.

        Args:
            config: Strategy configuration

        Returns:
            Configured strategy instance
        """
        pass

    @abstractmethod
    def get_supported_types(self) -> List[str]:
        """
        Get list of supported strategy types.

        Returns:
            List of strategy type strings this factory supports
        """
        pass


class StrategyRegistry:
    """Registry for strategy factories and instances"""

    def __init__(self):
        self._factories: Dict[str, StrategyFactory] = {}
        self._strategies: Dict[str, Strategy] = {}

    def register_factory(self, strategy_type: str, factory: StrategyFactory):
        """Register a strategy factory"""
        self._factories[strategy_type] = factory

    def register_strategy(self, name: str, strategy: Strategy):
        """Register a strategy instance"""
        self._strategies[name] = strategy

    def create_strategy(self, config: StrategyConfig) -> Strategy:
        """Create strategy using registered factories"""
        strategy_type = config.type

        if strategy_type not in self._factories:
            raise ValueError(f"Unknown strategy type: {strategy_type}")

        factory = self._factories[strategy_type]
        return factory.create_strategy(config)

    def get_strategy(self, name: str) -> Optional[Strategy]:
        """Get strategy by name"""
        return self._strategies.get(name)

    def get_supported_types(self) -> List[str]:
        """Get all supported strategy types"""
        return list(self._factories.keys())


# Strategy composition for complex algorithms
class CompositeStrategy(Strategy):
    """
    Composite strategy that combines multiple strategies.

    Allows for complex algorithms that use multiple strategies
    in sequence or with different decision criteria.
    """

    def __init__(self, config: StrategyConfig, strategies: List[Strategy]):
        """
        Initialize composite strategy.

        Args:
            config: Strategy configuration
            strategies: List of component strategies
        """
        super().__init__(config)
        self.strategies = strategies

    def execute(self, context: Dict[str, Any]) -> StrategyResult:
        """Execute all component strategies"""
        results = []
        combined_metadata = {}

        for i, strategy in enumerate(self.strategies):
            result = strategy.execute(context)
            results.append(result)
            combined_metadata[f"strategy_{i}"] = result.metadata

            # If any strategy fails, return failure
            if not result.success:
                return StrategyResult(
                    success=False, result=results, metadata=combined_metadata
                )

        return StrategyResult(success=True, result=results, metadata=combined_metadata)

    def get_strategy_type(self) -> StrategyType:
        """Get strategy type (from first strategy)"""
        if self.strategies:
            return self.strategies[0].get_strategy_type()
        return StrategyType.OPTIMIZATION


# Strategy performance tracking
@dataclass
class StrategyPerformance:
    """Performance metrics for strategy execution"""

    strategy_name: str
    execution_count: int = 0
    total_execution_time: float = 0.0
    success_count: int = 0
    failure_count: int = 0
    average_score: Optional[float] = None

    def add_execution(
        self, execution_time: float, success: bool, score: Optional[float] = None
    ):
        """Record a strategy execution"""
        self.execution_count += 1
        self.total_execution_time += execution_time

        if success:
            self.success_count += 1
        else:
            self.failure_count += 1

        if score is not None:
            if self.average_score is None:
                self.average_score = score
            else:
                # Running average
                self.average_score = (
                    self.average_score * (self.success_count - 1) + score
                ) / self.success_count

    def get_success_rate(self) -> float:
        """Get success rate"""
        if self.execution_count == 0:
            return 0.0
        return self.success_count / self.execution_count

    def get_average_execution_time(self) -> float:
        """Get average execution time"""
        if self.execution_count == 0:
            return 0.0
        return self.total_execution_time / self.execution_count
