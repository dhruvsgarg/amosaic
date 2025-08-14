"""
Pipeline Interface Definitions

Defines the contracts for pipeline execution, configuration, and evaluation.
All pipeline implementations must conform to these interfaces.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class PipelineConfig:
    """Configuration for pipeline execution"""

    type: str
    planner_config: Dict[str, Any] = field(default_factory=dict)
    orchestrator_config: Dict[str, Any] = field(default_factory=dict)
    evaluation_config: Dict[str, Any] = field(default_factory=dict)
    monitoring_config: Dict[str, Any] = field(default_factory=dict)


class Pipeline(ABC):
    """
    Abstract pipeline interface for workflow execution.

    A pipeline coordinates planning, orchestration, and evaluation
    to execute complete workflows from user input to results.
    """

    def __init__(self, config: PipelineConfig):
        """
        Initialize pipeline with configuration.

        Args:
            config: Pipeline configuration
        """
        self.config = config

    @abstractmethod
    def run(self, user_input: str, **kwargs) -> Dict[str, Any]:
        """
        Execute the pipeline with given input.

        Args:
            user_input: User input string
            **kwargs: Additional execution parameters

        Returns:
            Dictionary containing:
            - status: "success" or "error"
            - final_state: Final workflow state
            - plan: Execution plan used
            - execution_metadata: Metadata about execution
        """
        pass

    @abstractmethod
    def evaluate(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Evaluate pipeline results against metrics.

        Args:
            results: List of pipeline execution results

        Returns:
            Dictionary containing evaluation metrics
        """
        pass

    @abstractmethod
    def get_required_capabilities(self) -> List[str]:
        """
        Get list of required component capabilities.

        Returns:
            List of capability strings required by this pipeline
        """
        pass

    def get_config(self) -> PipelineConfig:
        """Get pipeline configuration"""
        return self.config

    def validate_input(self, user_input: str, **kwargs) -> bool:
        """
        Validate input before execution.

        Args:
            user_input: User input to validate
            **kwargs: Additional parameters to validate

        Returns:
            True if input is valid, False otherwise
        """
        return isinstance(user_input, str) and len(user_input.strip()) > 0


class PipelineFactory(ABC):
    """Abstract factory for creating pipelines"""

    @abstractmethod
    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """
        Create pipeline from configuration.

        Args:
            config: Pipeline configuration dictionary

        Returns:
            Configured pipeline instance
        """
        pass

    @abstractmethod
    def get_supported_types(self) -> List[str]:
        """
        Get list of supported pipeline types.

        Returns:
            List of pipeline type strings this factory supports
        """
        pass


class PipelineRegistry:
    """Registry for pipeline factories"""

    def __init__(self):
        self._factories: Dict[str, PipelineFactory] = {}

    def register_factory(self, pipeline_type: str, factory: PipelineFactory):
        """Register a pipeline factory for a type"""
        self._factories[pipeline_type] = factory

    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """Create pipeline using registered factories"""
        pipeline_type = config.get("type", "generic")

        if pipeline_type not in self._factories:
            raise ValueError(f"Unknown pipeline type: {pipeline_type}")

        factory = self._factories[pipeline_type]
        return factory.create_pipeline(config)

    def get_supported_types(self) -> List[str]:
        """Get all supported pipeline types"""
        return list(self._factories.keys())


# Pipeline execution result schema
@dataclass
class PipelineResult:
    """Standardized pipeline execution result"""

    status: str  # "success", "error", "timeout"
    final_state: Dict[str, Any]
    plan: List[str]
    execution_metadata: Dict[str, Any]
    error_message: Optional[str] = None
    execution_time: Optional[float] = None

    def is_successful(self) -> bool:
        """Check if execution was successful"""
        return self.status == "success"

    def get_trace(self) -> List[Dict[str, Any]]:
        """Get execution trace from final state"""
        return self.final_state.get("trace", [])


# Pipeline evaluation result schema
@dataclass
class EvaluationResult:
    """Standardized pipeline evaluation result"""

    total_executions: int
    successful_executions: int
    success_rate: float
    average_execution_time: float
    metrics: Dict[str, Any] = field(default_factory=dict)

    def add_metric(self, name: str, value: Any):
        """Add a custom metric"""
        self.metrics[name] = value

    def get_metric(self, name: str, default: Any = None) -> Any:
        """Get a custom metric value"""
        return self.metrics.get(name, default)
