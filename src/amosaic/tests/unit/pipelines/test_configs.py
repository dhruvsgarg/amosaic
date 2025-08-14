"""
Tests for pipeline configuration classes.

Tests the configuration dataclasses for different pipeline types,
ensuring they properly inherit from PipelineConfig and have
appropriate defaults and validation.
"""

import pytest
from dataclasses import fields
from typing import get_type_hints

from src.amosaic.pipelines.configs import (
    StaticPipelineConfig,
    GreedyPipelineConfig,
    RandomPipelineConfig,
)
from src.amosaic.interfaces.pipeline import PipelineConfig


class TestStaticPipelineConfig:
    """Test StaticPipelineConfig dataclass"""

    def test_inheritance(self):
        """Test that StaticPipelineConfig inherits from PipelineConfig"""
        assert issubclass(StaticPipelineConfig, PipelineConfig)

    def test_default_values(self):
        """Test default values for StaticPipelineConfig"""
        config = StaticPipelineConfig()

        assert config.name == "static_pipeline"
        assert config.version == "1.0.0"
        assert (
            config.description == "Static pipeline with predefined component sequence"
        )
        assert config.component_plan == []
        assert config.execution_strategy == "sequential"
        assert config.error_handling == "fail_fast"
        assert config.timeout_seconds is None
        assert config.initial_state == {}
        assert config.state_transformations == {}
        assert config.validate_plan is True
        assert config.required_capabilities == []

    def test_custom_values(self):
        """Test StaticPipelineConfig with custom values"""
        config = StaticPipelineConfig(
            name="custom_static",
            version="2.0.0",
            component_plan=["comp1", "comp2"],
            execution_strategy="parallel",
            error_handling="continue",
            timeout_seconds=30.0,
            initial_state={"key": "value"},
            state_transformations={"output": "result"},
            validate_plan=False,
            required_capabilities=["nlp", "vision"],
        )

        assert config.name == "custom_static"
        assert config.version == "2.0.0"
        assert config.component_plan == ["comp1", "comp2"]
        assert config.execution_strategy == "parallel"
        assert config.error_handling == "continue"
        assert config.timeout_seconds == 30.0
        assert config.initial_state == {"key": "value"}
        assert config.state_transformations == {"output": "result"}
        assert config.validate_plan is False
        assert config.required_capabilities == ["nlp", "vision"]

    def test_field_types(self):
        """Test field types are correctly annotated"""
        type_hints = get_type_hints(StaticPipelineConfig)

        assert type_hints["component_plan"].__origin__ is list
        assert type_hints["component_plan"].__args__[0] is str
        assert type_hints["execution_strategy"] is str
        # Check Optional[float] type
        import typing

        assert hasattr(type_hints["timeout_seconds"], "__origin__")
        assert type_hints["timeout_seconds"].__origin__ is typing.Union


class TestGreedyPipelineConfig:
    """Test GreedyPipelineConfig dataclass"""

    def test_inheritance(self):
        """Test that GreedyPipelineConfig inherits from PipelineConfig"""
        assert issubclass(GreedyPipelineConfig, PipelineConfig)

    def test_default_values(self):
        """Test default values for GreedyPipelineConfig"""
        config = GreedyPipelineConfig()

        assert config.name == "greedy_pipeline"
        assert config.version == "1.0.0"
        assert (
            config.description
            == "Greedy pipeline with capability-based component selection"
        )
        assert config.required_capabilities == []
        assert config.selection_criteria == {}
        assert config.search_query is None
        assert config.component_filters == {}
        assert config.max_components_per_capability == 1
        assert config.execution_strategy == "sequential"
        assert config.error_handling == "fail_fast"
        assert config.timeout_seconds is None
        assert config.initial_state == {}

    def test_custom_values(self):
        """Test GreedyPipelineConfig with custom values"""
        config = GreedyPipelineConfig(
            name="custom_greedy",
            required_capabilities=["nlp", "vision"],
            selection_criteria={"score_threshold": 0.8},
            search_query="process image",
            component_filters={"tags": ["fast"], "exclude_patterns": ["slow"]},
            max_components_per_capability=2,
            execution_strategy="parallel",
            error_handling="continue",
            timeout_seconds=60.0,
            initial_state={"mode": "production"},
        )

        assert config.name == "custom_greedy"
        assert config.required_capabilities == ["nlp", "vision"]
        assert config.selection_criteria == {"score_threshold": 0.8}
        assert config.search_query == "process image"
        assert config.component_filters == {
            "tags": ["fast"],
            "exclude_patterns": ["slow"],
        }
        assert config.max_components_per_capability == 2
        assert config.execution_strategy == "parallel"
        assert config.error_handling == "continue"
        assert config.timeout_seconds == 60.0
        assert config.initial_state == {"mode": "production"}


class TestRandomPipelineConfig:
    """Test RandomPipelineConfig dataclass"""

    def test_inheritance(self):
        """Test that RandomPipelineConfig inherits from PipelineConfig"""
        assert issubclass(RandomPipelineConfig, PipelineConfig)

    def test_default_values(self):
        """Test default values for RandomPipelineConfig"""
        config = RandomPipelineConfig()

        assert config.name == "random_pipeline"
        assert config.version == "1.0.0"
        assert (
            config.description == "Random pipeline for testing and baseline comparison"
        )
        assert config.required_capabilities == []
        assert config.components_per_capability == 1
        assert config.seed is None
        assert config.component_filters == {}
        assert config.execution_strategy == "sequential"
        assert config.error_handling == "continue"  # More forgiving for testing
        assert config.timeout_seconds is None
        assert config.initial_state == {}

    def test_custom_values(self):
        """Test RandomPipelineConfig with custom values"""
        config = RandomPipelineConfig(
            name="custom_random",
            required_capabilities=["nlp", "audio"],
            components_per_capability=3,
            seed=42,
            component_filters={"exclude_patterns": ["deprecated"]},
            execution_strategy="parallel",
            error_handling="fail_fast",
            timeout_seconds=45.0,
            initial_state={"experiment_id": "exp_001"},
        )

        assert config.name == "custom_random"
        assert config.required_capabilities == ["nlp", "audio"]
        assert config.components_per_capability == 3
        assert config.seed == 42
        assert config.component_filters == {"exclude_patterns": ["deprecated"]}
        assert config.execution_strategy == "parallel"
        assert config.error_handling == "fail_fast"
        assert config.timeout_seconds == 45.0
        assert config.initial_state == {"experiment_id": "exp_001"}

    def test_seed_determinism(self):
        """Test that same seed produces same configuration behavior"""
        config1 = RandomPipelineConfig(seed=123)
        config2 = RandomPipelineConfig(seed=123)
        config3 = RandomPipelineConfig(seed=456)

        assert config1.seed == config2.seed
        assert config1.seed != config3.seed


class TestConfigCommonBehavior:
    """Test common behavior across all config classes"""

    @pytest.mark.parametrize(
        "config_class",
        [StaticPipelineConfig, GreedyPipelineConfig, RandomPipelineConfig],
    )
    def test_all_configs_have_base_fields(self, config_class):
        """Test that all configs have required base fields"""
        config = config_class()

        # Check PipelineConfig base fields exist
        assert hasattr(config, "type")
        assert hasattr(config, "planner_config")
        assert hasattr(config, "orchestrator_config")
        assert hasattr(config, "evaluation_config")
        assert hasattr(config, "monitoring_config")

        # Check common pipeline fields exist
        assert hasattr(config, "name")
        assert hasattr(config, "version")
        assert hasattr(config, "description")
        assert hasattr(config, "execution_strategy")
        assert hasattr(config, "error_handling")
        assert hasattr(config, "initial_state")

    @pytest.mark.parametrize(
        "config_class,expected_type",
        [
            (StaticPipelineConfig, "static"),
            (GreedyPipelineConfig, "greedy"),
            (RandomPipelineConfig, "random"),
        ],
    )
    def test_default_type_values(self, config_class, expected_type):
        """Test that each config has correct default type"""
        config = config_class()
        assert config.type == expected_type

    def test_config_serialization(self):
        """Test that configs can be converted to dictionaries"""
        configs = [
            StaticPipelineConfig(component_plan=["comp1", "comp2"]),
            GreedyPipelineConfig(required_capabilities=["nlp"]),
            RandomPipelineConfig(seed=42),
        ]

        for config in configs:
            # Should be able to convert to dict (for JSON serialization)
            config_dict = config.__dict__
            assert isinstance(config_dict, dict)
            assert "name" in config_dict
            assert "type" in config_dict
