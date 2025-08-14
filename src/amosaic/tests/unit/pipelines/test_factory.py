"""
Tests for clean pipeline factory implementations.

Tests the focused factory classes and main PipelineFactory
that create clean pipeline implementations.
"""

import pytest
from unittest.mock import Mock, patch

from src.amosaic.pipelines.factory import (
    StaticPipelineFactory,
    GreedyPipelineFactory,
    RandomPipelineFactory,
    PipelineFactory,
    create_pipeline_from_config,
    validate_pipeline_config,
)
from src.amosaic.pipelines.configs import (
    StaticPipelineConfig,
    GreedyPipelineConfig,
    RandomPipelineConfig,
)
from src.amosaic.pipelines.implementations import (
    StaticPipeline,
    GreedyPipeline,
    RandomPipeline,
)
from src.amosaic.core.components import ComponentRegistry


class TestStaticPipelineFactory:
    """Test StaticPipelineFactory"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.factory = StaticPipelineFactory(self.registry)

    def test_initialization(self):
        """Test factory initialization"""
        assert self.factory.registry == self.registry

    def test_get_supported_types(self):
        """Test getting supported pipeline types"""
        types = self.factory.get_supported_types()
        assert types == ["static"]

    @patch("src.amosaic.pipelines.factory.StaticPipeline")
    def test_create_pipeline_basic(self, mock_pipeline_class):
        """Test basic pipeline creation"""
        config_dict = {
            "type": "static",
            "name": "test_pipeline",
            "component_plan": ["comp1", "comp2"],
        }

        mock_pipeline = Mock(spec=StaticPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config_dict)

        assert result == mock_pipeline
        mock_pipeline_class.assert_called_once()

        # Check that StaticPipelineConfig was created with correct values
        call_args = mock_pipeline_class.call_args
        config = call_args[0][0]  # First positional argument
        assert isinstance(config, StaticPipelineConfig)
        assert config.name == "test_pipeline"
        assert config.component_plan == ["comp1", "comp2"]

    @patch("src.amosaic.pipelines.factory.StaticPipeline")
    def test_create_pipeline_with_defaults(self, mock_pipeline_class):
        """Test pipeline creation with default values"""
        config_dict = {"type": "static"}

        mock_pipeline = Mock(spec=StaticPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config_dict)

        call_args = mock_pipeline_class.call_args
        config = call_args[0][0]
        assert config.name == "static_pipeline"  # Default value
        assert config.component_plan == []  # Default value
        assert config.execution_strategy == "sequential"  # Default value

    def test_dict_to_config_complete(self):
        """Test complete dictionary to config conversion"""
        config_dict = {
            "type": "static",
            "name": "full_static",
            "version": "2.0.0",
            "description": "Full static pipeline",
            "component_plan": ["comp1", "comp2", "comp3"],
            "execution_strategy": "parallel",
            "error_handling": "continue",
            "timeout_seconds": 30.0,
            "initial_state": {"mode": "test"},
            "state_transformations": {"output": "result"},
            "validate_plan": False,
            "required_capabilities": ["nlp", "vision"],
            "planner_config": {"param1": "value1"},
            "orchestrator_config": {"param2": "value2"},
            "evaluation_config": {"param3": "value3"},
            "monitoring_config": {"param4": "value4"},
        }

        config = self.factory._dict_to_config(config_dict)

        assert isinstance(config, StaticPipelineConfig)
        assert config.type == "static"
        assert config.name == "full_static"
        assert config.version == "2.0.0"
        assert config.description == "Full static pipeline"
        assert config.component_plan == ["comp1", "comp2", "comp3"]
        assert config.execution_strategy == "parallel"
        assert config.error_handling == "continue"
        assert config.timeout_seconds == 30.0
        assert config.initial_state == {"mode": "test"}
        assert config.state_transformations == {"output": "result"}
        assert config.validate_plan is False
        assert config.required_capabilities == ["nlp", "vision"]
        assert config.planner_config == {"param1": "value1"}
        assert config.orchestrator_config == {"param2": "value2"}
        assert config.evaluation_config == {"param3": "value3"}
        assert config.monitoring_config == {"param4": "value4"}


class TestGreedyPipelineFactory:
    """Test GreedyPipelineFactory"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.factory = GreedyPipelineFactory(self.registry)

    def test_get_supported_types(self):
        """Test getting supported pipeline types"""
        types = self.factory.get_supported_types()
        assert types == ["greedy"]

    @patch("src.amosaic.pipelines.factory.GreedyPipeline")
    def test_create_pipeline_basic(self, mock_pipeline_class):
        """Test basic greedy pipeline creation"""
        config_dict = {
            "type": "greedy",
            "name": "test_greedy",
            "required_capabilities": ["nlp", "vision"],
            "max_components_per_capability": 2,
        }

        mock_pipeline = Mock(spec=GreedyPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config_dict)

        assert result == mock_pipeline

        call_args = mock_pipeline_class.call_args
        config = call_args[0][0]
        assert isinstance(config, GreedyPipelineConfig)
        assert config.name == "test_greedy"
        assert config.required_capabilities == ["nlp", "vision"]
        assert config.max_components_per_capability == 2

    def test_dict_to_config_with_filters(self):
        """Test config conversion with component filters"""
        config_dict = {
            "type": "greedy",
            "required_capabilities": ["nlp"],
            "search_query": "process text",
            "component_filters": {
                "tags": ["fast"],
                "exclude_patterns": ["slow"],
                "include_patterns": ["quick"],
            },
            "selection_criteria": {"score_threshold": 0.8},
        }

        config = self.factory._dict_to_config(config_dict)

        assert config.required_capabilities == ["nlp"]
        assert config.search_query == "process text"
        assert config.component_filters == {
            "tags": ["fast"],
            "exclude_patterns": ["slow"],
            "include_patterns": ["quick"],
        }
        assert config.selection_criteria == {"score_threshold": 0.8}


class TestRandomPipelineFactory:
    """Test RandomPipelineFactory"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.factory = RandomPipelineFactory(self.registry)

    def test_get_supported_types(self):
        """Test getting supported pipeline types"""
        types = self.factory.get_supported_types()
        assert types == ["random"]

    @patch("src.amosaic.pipelines.factory.RandomPipeline")
    def test_create_pipeline_with_seed(self, mock_pipeline_class):
        """Test random pipeline creation with seed"""
        config_dict = {
            "type": "random",
            "name": "test_random",
            "required_capabilities": ["nlp"],
            "seed": 42,
            "components_per_capability": 2,
        }

        mock_pipeline = Mock(spec=RandomPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config_dict)

        call_args = mock_pipeline_class.call_args
        config = call_args[0][0]
        assert isinstance(config, RandomPipelineConfig)
        assert config.name == "test_random"
        assert config.seed == 42
        assert config.components_per_capability == 2
        assert config.error_handling == "continue"  # Default for random

    def test_dict_to_config_defaults(self):
        """Test random config with defaults"""
        config_dict = {"type": "random"}

        config = self.factory._dict_to_config(config_dict)

        assert config.name == "random_pipeline"
        assert config.seed is None
        assert config.components_per_capability == 1
        assert config.error_handling == "continue"


class TestPipelineFactory:
    """Test main PipelineFactory"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.factory = PipelineFactory(self.registry)

    def test_initialization_registers_factories(self):
        """Test that initialization registers all pipeline factories"""
        supported_types = self.factory.get_supported_types()

        assert "static" in supported_types
        assert "greedy" in supported_types
        assert "random" in supported_types
        assert len(supported_types) == 3

    @patch("src.amosaic.pipelines.factory.StaticPipeline")
    def test_create_static_pipeline(self, mock_pipeline_class):
        """Test creating static pipeline through main factory"""
        config = {"type": "static", "name": "test_static", "component_plan": ["comp1"]}

        mock_pipeline = Mock(spec=StaticPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config)

        assert result == mock_pipeline
        mock_pipeline_class.assert_called_once()

    @patch("src.amosaic.pipelines.factory.GreedyPipeline")
    def test_create_greedy_pipeline(self, mock_pipeline_class):
        """Test creating greedy pipeline through main factory"""
        config = {
            "type": "greedy",
            "name": "test_greedy",
            "required_capabilities": ["nlp"],
        }

        mock_pipeline = Mock(spec=GreedyPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config)

        assert result == mock_pipeline

    @patch("src.amosaic.pipelines.factory.RandomPipeline")
    def test_create_random_pipeline(self, mock_pipeline_class):
        """Test creating random pipeline through main factory"""
        config = {
            "type": "random",
            "name": "test_random",
            "required_capabilities": ["vision"],
        }

        mock_pipeline = Mock(spec=RandomPipeline)
        mock_pipeline_class.return_value = mock_pipeline

        result = self.factory.create_pipeline(config)

        assert result == mock_pipeline

    def test_create_pipeline_missing_type(self):
        """Test error when pipeline type is missing"""
        config = {"name": "no_type_pipeline"}

        with pytest.raises(
            ValueError, match="Pipeline configuration must specify 'type'"
        ):
            self.factory.create_pipeline(config)

    def test_create_pipeline_unsupported_type(self):
        """Test error when pipeline type is unsupported"""
        config = {"type": "unsupported_type"}

        with pytest.raises(
            ValueError, match="Unsupported pipeline type: unsupported_type"
        ):
            self.factory.create_pipeline(config)

    def test_validate_config_valid_static(self):
        """Test validation of valid static pipeline config"""
        # Mock registry to return components
        mock_comp = Mock()
        self.registry.get_component.return_value = mock_comp

        config = {
            "type": "static",
            "component_plan": ["comp1", "comp2"],
            "required_capabilities": ["nlp"],
        }

        # Mock search to return results for capabilities
        self.registry.search_components.return_value = [{"component_id": "nlp_comp"}]

        result = self.factory.validate_config(config)

        assert result["valid"] is True
        assert len(result["errors"]) == 0

    def test_validate_config_static_missing_components(self):
        """Test validation when static pipeline components don't exist"""

        # Mock registry to raise error for missing components
        def mock_get_component(comp_id):
            if comp_id == "missing_comp":
                raise ValueError("Component not found")
            return Mock()

        self.registry.get_component.side_effect = mock_get_component

        config = {"type": "static", "component_plan": ["comp1", "missing_comp"]}

        result = self.factory.validate_config(config)

        assert result["valid"] is False
        assert any(
            "Component not found in registry: missing_comp" in error
            for error in result["errors"]
        )

    def test_validate_config_greedy_missing_capabilities(self):
        """Test validation when greedy pipeline has no required capabilities"""
        config = {
            "type": "greedy",
            "name": "test_greedy",
            # Missing required_capabilities
        }

        result = self.factory.validate_config(config)

        assert result["valid"] is False
        assert any(
            "greedy pipeline requires 'required_capabilities'" in error
            for error in result["errors"]
        )

    def test_validate_config_missing_type(self):
        """Test validation when type is missing"""
        config = {"name": "no_type"}

        result = self.factory.validate_config(config)

        assert result["valid"] is False
        assert "Missing required field: 'type'" in result["errors"]

    def test_validate_config_capability_warnings(self):
        """Test validation warnings for missing capabilities"""
        config = {"type": "greedy", "required_capabilities": ["nonexistent_capability"]}

        # Mock search to return no results
        self.registry.search_components.return_value = []

        result = self.factory.validate_config(config)

        assert any(
            "No components found for required capability: nonexistent_capability"
            in warning
            for warning in result["warnings"]
        )


class TestConvenienceFunctions:
    """Test convenience functions"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)

    @patch("src.amosaic.pipelines.factory.PipelineFactory")
    def test_create_pipeline_from_config(self, mock_factory_class):
        """Test create_pipeline_from_config convenience function"""
        mock_factory = Mock()
        mock_pipeline = Mock()
        mock_factory.create_pipeline.return_value = mock_pipeline
        mock_factory_class.return_value = mock_factory

        config = {"type": "static", "name": "test"}

        result = create_pipeline_from_config(config, self.registry)

        assert result == mock_pipeline
        mock_factory_class.assert_called_once_with(self.registry)
        mock_factory.create_pipeline.assert_called_once_with(config)

    @patch("src.amosaic.pipelines.factory.PipelineFactory")
    def test_validate_pipeline_config(self, mock_factory_class):
        """Test validate_pipeline_config convenience function"""
        mock_factory = Mock()
        mock_validation = {"valid": True, "errors": [], "warnings": []}
        mock_factory.validate_config.return_value = mock_validation
        mock_factory_class.return_value = mock_factory

        config = {"type": "greedy", "required_capabilities": ["nlp"]}

        result = validate_pipeline_config(config, self.registry)

        assert result == mock_validation
        mock_factory_class.assert_called_once_with(self.registry)
        mock_factory.validate_config.assert_called_once_with(config)
