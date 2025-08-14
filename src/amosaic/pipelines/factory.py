"""
Pipeline Factory

Clean factory implementation for creating focused pipeline types.
Each pipeline type has its own configuration and implementation.
"""

from typing import Dict, List, Any, Type
import logging

from ..interfaces.pipeline import (
    Pipeline,
    PipelineFactory as PipelineFactoryInterface,
    PipelineConfig,
)
from ..core.components import ComponentRegistry
from .configs import StaticPipelineConfig, GreedyPipelineConfig, RandomPipelineConfig
from .implementations import StaticPipeline, GreedyPipeline, RandomPipeline

logger = logging.getLogger(__name__)


class StaticPipelineFactory(PipelineFactoryInterface):
    """Factory for creating static pipelines"""

    def __init__(self, registry: ComponentRegistry):
        self.registry = registry

    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """Create a static pipeline from configuration"""
        pipeline_config = self._dict_to_config(config)
        return StaticPipeline(pipeline_config, self.registry)

    def get_supported_types(self) -> List[str]:
        return ["static"]

    def _dict_to_config(self, config_dict: Dict[str, Any]) -> StaticPipelineConfig:
        """Convert dictionary configuration to StaticPipelineConfig"""
        return StaticPipelineConfig(
            type=config_dict.get("type", "static"),
            planner_config=config_dict.get("planner_config", {}),
            orchestrator_config=config_dict.get("orchestrator_config", {}),
            evaluation_config=config_dict.get("evaluation_config", {}),
            monitoring_config=config_dict.get("monitoring_config", {}),
            name=config_dict.get("name", "static_pipeline"),
            version=config_dict.get("version", "1.0.0"),
            description=config_dict.get(
                "description", "Static pipeline with predefined sequence"
            ),
            component_plan=config_dict.get("component_plan", []),
            execution_strategy=config_dict.get("execution_strategy", "sequential"),
            error_handling=config_dict.get("error_handling", "fail_fast"),
            timeout_seconds=config_dict.get("timeout_seconds"),
            initial_state=config_dict.get("initial_state", {}),
            state_transformations=config_dict.get("state_transformations", {}),
            validate_plan=config_dict.get("validate_plan", True),
            required_capabilities=config_dict.get("required_capabilities", []),
        )


class GreedyPipelineFactory(PipelineFactoryInterface):
    """Factory for creating greedy pipelines"""

    def __init__(self, registry: ComponentRegistry):
        self.registry = registry

    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """Create a greedy pipeline from configuration"""
        pipeline_config = self._dict_to_config(config)
        return GreedyPipeline(pipeline_config, self.registry)

    def get_supported_types(self) -> List[str]:
        return ["greedy"]

    def _dict_to_config(self, config_dict: Dict[str, Any]) -> GreedyPipelineConfig:
        """Convert dictionary configuration to GreedyPipelineConfig"""
        return GreedyPipelineConfig(
            type=config_dict.get("type", "greedy"),
            planner_config=config_dict.get("planner_config", {}),
            orchestrator_config=config_dict.get("orchestrator_config", {}),
            evaluation_config=config_dict.get("evaluation_config", {}),
            monitoring_config=config_dict.get("monitoring_config", {}),
            name=config_dict.get("name", "greedy_pipeline"),
            version=config_dict.get("version", "1.0.0"),
            description=config_dict.get(
                "description", "Greedy pipeline with capability-based selection"
            ),
            required_capabilities=config_dict.get("required_capabilities", []),
            selection_criteria=config_dict.get("selection_criteria", {}),
            search_query=config_dict.get("search_query"),
            component_filters=config_dict.get("component_filters", {}),
            max_components_per_capability=config_dict.get(
                "max_components_per_capability", 1
            ),
            execution_strategy=config_dict.get("execution_strategy", "sequential"),
            error_handling=config_dict.get("error_handling", "fail_fast"),
            timeout_seconds=config_dict.get("timeout_seconds"),
            initial_state=config_dict.get("initial_state", {}),
        )


class RandomPipelineFactory(PipelineFactoryInterface):
    """Factory for creating random pipelines"""

    def __init__(self, registry: ComponentRegistry):
        self.registry = registry

    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """Create a random pipeline from configuration"""
        pipeline_config = self._dict_to_config(config)
        return RandomPipeline(pipeline_config, self.registry)

    def get_supported_types(self) -> List[str]:
        return ["random"]

    def _dict_to_config(self, config_dict: Dict[str, Any]) -> RandomPipelineConfig:
        """Convert dictionary configuration to RandomPipelineConfig"""
        return RandomPipelineConfig(
            type=config_dict.get("type", "random"),
            planner_config=config_dict.get("planner_config", {}),
            orchestrator_config=config_dict.get("orchestrator_config", {}),
            evaluation_config=config_dict.get("evaluation_config", {}),
            monitoring_config=config_dict.get("monitoring_config", {}),
            name=config_dict.get("name", "random_pipeline"),
            version=config_dict.get("version", "1.0.0"),
            description=config_dict.get(
                "description", "Random pipeline for testing and baseline"
            ),
            required_capabilities=config_dict.get("required_capabilities", []),
            components_per_capability=config_dict.get("components_per_capability", 1),
            seed=config_dict.get("seed"),
            component_filters=config_dict.get("component_filters", {}),
            execution_strategy=config_dict.get("execution_strategy", "sequential"),
            error_handling=config_dict.get("error_handling", "continue"),
            timeout_seconds=config_dict.get("timeout_seconds"),
            initial_state=config_dict.get("initial_state", {}),
        )


class PipelineFactory:
    """
    Main pipeline factory that delegates to specific pipeline factories.

    This factory provides a unified interface for creating any type of pipeline
    while maintaining clean separation of concerns for each pipeline type.
    """

    def __init__(self, registry: ComponentRegistry):
        """Initialize the main pipeline factory"""
        self.registry = registry
        self._factories: Dict[str, PipelineFactoryInterface] = {}

        # Register all pipeline factories
        self._register_factories()

    def _register_factories(self):
        """Register all available pipeline factories"""
        factories = [
            StaticPipelineFactory(self.registry),
            GreedyPipelineFactory(self.registry),
            RandomPipelineFactory(self.registry),
        ]

        for factory in factories:
            for pipeline_type in factory.get_supported_types():
                self._factories[pipeline_type] = factory
                logger.debug(f"Registered factory for pipeline type: {pipeline_type}")

    def create_pipeline(self, config: Dict[str, Any]) -> Pipeline:
        """
        Create a pipeline from configuration.

        Args:
            config: Pipeline configuration dictionary

        Returns:
            Configured pipeline instance

        Raises:
            ValueError: If pipeline type is not supported
        """
        pipeline_type = config.get("type")
        if not pipeline_type:
            raise ValueError("Pipeline configuration must specify 'type'")

        if pipeline_type not in self._factories:
            supported_types = list(self._factories.keys())
            raise ValueError(
                f"Unsupported pipeline type: {pipeline_type}. "
                f"Supported types: {supported_types}"
            )

        factory = self._factories[pipeline_type]
        pipeline = factory.create_pipeline(config)

        logger.info(
            f"Created {pipeline_type} pipeline: {config.get('name', 'unnamed')}"
        )
        return pipeline

    def get_supported_types(self) -> List[str]:
        """Get all supported pipeline types"""
        return list(self._factories.keys())

    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate pipeline configuration.

        Args:
            config: Pipeline configuration dictionary

        Returns:
            Validation result with errors and warnings
        """
        validation_result = {"valid": True, "errors": [], "warnings": []}

        # Check required fields
        if "type" not in config:
            validation_result["errors"].append("Missing required field: 'type'")
            validation_result["valid"] = False
            return validation_result

        pipeline_type = config["type"]
        if pipeline_type not in self._factories:
            supported_types = list(self._factories.keys())
            validation_result["errors"].append(
                f"Unsupported pipeline type: {pipeline_type}. "
                f"Supported types: {supported_types}"
            )
            validation_result["valid"] = False
            return validation_result

        # Validate required capabilities exist in registry
        required_capabilities = config.get("required_capabilities", [])
        for capability in required_capabilities:
            results = self.registry.search_components(
                capabilities=[capability], top_k=1
            )
            if not results:
                validation_result["warnings"].append(
                    f"No components found for required capability: {capability}"
                )

        # Type-specific validation
        if pipeline_type == "static":
            component_plan = config.get("component_plan", [])
            if not component_plan:
                validation_result["warnings"].append(
                    "Static pipeline has empty component_plan"
                )

            # Check if components exist
            for component_id in component_plan:
                try:
                    self.registry.get_component(component_id)
                except ValueError:
                    validation_result["errors"].append(
                        f"Component not found in registry: {component_id}"
                    )
                    validation_result["valid"] = False

        elif pipeline_type in ["greedy", "random"]:
            if not required_capabilities:
                validation_result["errors"].append(
                    f"{pipeline_type} pipeline requires 'required_capabilities'"
                )
                validation_result["valid"] = False

        return validation_result


# Convenience functions for backward compatibility and ease of use
def create_pipeline_from_config(
    config: Dict[str, Any], registry: ComponentRegistry
) -> Pipeline:
    """
    Create a pipeline from configuration.

    Args:
        config: Pipeline configuration dictionary
        registry: Component registry

    Returns:
        Configured pipeline instance
    """
    factory = PipelineFactory(registry)
    return factory.create_pipeline(config)


def validate_pipeline_config(
    config: Dict[str, Any], registry: ComponentRegistry
) -> Dict[str, Any]:
    """
    Validate pipeline configuration.

    Args:
        config: Pipeline configuration dictionary
        registry: Component registry

    Returns:
        Validation result
    """
    factory = PipelineFactory(registry)
    return factory.validate_config(config)
