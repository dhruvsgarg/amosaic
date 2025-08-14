"""
Tests for pipeline planners.

Tests the planner implementations that handle component selection
and plan creation for different pipeline types.
"""

import pytest
from unittest.mock import Mock, MagicMock
import random

from src.amosaic.pipelines.planners import (
    PipelinePlanner,
    StaticPlanner,
    GreedyPlanner,
    RandomPlanner,
)
from src.amosaic.pipelines.configs import (
    StaticPipelineConfig,
    GreedyPipelineConfig,
    RandomPipelineConfig,
)
from src.amosaic.core.components import ComponentRegistry
from src.amosaic.core.validation_engine import ValidationEngine, ValidationResult
from src.amosaic.interfaces.component import ComponentMetadata


class TestPipelinePlanner:
    """Test the abstract PipelinePlanner base class"""

    def test_abstract_class(self):
        """Test that PipelinePlanner cannot be instantiated directly"""
        registry = Mock(spec=ComponentRegistry)
        validation_engine = Mock(spec=ValidationEngine)

        with pytest.raises(TypeError):
            PipelinePlanner(registry, validation_engine)

    def test_validate_plan_delegation(self):
        """Test that validate_plan delegates to validation engine"""
        registry = Mock(spec=ComponentRegistry)
        validation_engine = Mock(spec=ValidationEngine)
        validation_result = ValidationResult(is_valid=True)
        validation_engine.validate_plan.return_value = validation_result

        # Create a concrete implementation for testing
        class ConcretePlanner(PipelinePlanner):
            def create_plan(self, user_input, state, config):
                return ["comp1", "comp2"]

        planner = ConcretePlanner(registry, validation_engine)
        config = Mock()
        plan = ["comp1", "comp2"]

        result = planner.validate_plan(plan, config)

        assert result == validation_result
        # Check that validate_plan was called with the new signature
        validation_engine.validate_plan.assert_called_once()
        call_args = validation_engine.validate_plan.call_args
        assert call_args[0][0] == plan  # First positional arg is plan
        assert (
            "available_components" in call_args[1]
        )  # Keyword args include available_components
        assert (
            "required_capabilities" in call_args[1]
        )  # Keyword args include required_capabilities


class TestStaticPlanner:
    """Test StaticPlanner implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.validation_engine = Mock(spec=ValidationEngine)
        self.planner = StaticPlanner(self.registry, self.validation_engine)

    def test_initialization(self):
        """Test StaticPlanner initialization"""
        assert self.planner.registry == self.registry
        assert self.planner.validation_engine == self.validation_engine

    def test_create_plan_basic(self):
        """Test basic plan creation from component_plan"""
        config = StaticPipelineConfig(
            component_plan=["comp1", "comp2", "comp3"], validate_plan=False
        )

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == ["comp1", "comp2", "comp3"]

    def test_create_plan_with_validation_success(self):
        """Test plan creation with successful validation"""
        config = StaticPipelineConfig(
            component_plan=["comp1", "comp2"], validate_plan=True
        )

        # Mock successful validation
        validation_result = ValidationResult(is_valid=True)
        self.validation_engine.validate_plan.return_value = validation_result

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == ["comp1", "comp2"]
        self.validation_engine.validate_plan.assert_called_once()

    def test_create_plan_with_validation_failure(self):
        """Test plan creation with validation failure"""
        config = StaticPipelineConfig(
            component_plan=["comp1", "invalid_comp", "comp2"], validate_plan=True
        )

        # Mock validation failure
        validation_result = ValidationResult(is_valid=False)
        validation_result.add_error("Component invalid_comp not found")
        self.validation_engine.validate_plan.return_value = validation_result

        # Mock registry to simulate component availability
        def mock_get_component(comp_id):
            if comp_id == "invalid_comp":
                return None  # Return None for invalid component
            return Mock()

        self.registry.get.side_effect = mock_get_component

        plan = self.planner.create_plan("test input", {}, config)

        # Should filter out invalid components during validation
        assert plan == ["comp1", "comp2"]

    def test_create_plan_empty_component_plan(self):
        """Test plan creation with empty component plan"""
        config = StaticPipelineConfig(component_plan=[], validate_plan=False)

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == []


class TestGreedyPlanner:
    """Test GreedyPlanner implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.validation_engine = Mock(spec=ValidationEngine)
        self.planner = GreedyPlanner(self.registry, self.validation_engine)

    def test_initialization(self):
        """Test GreedyPlanner initialization"""
        assert self.planner.registry == self.registry
        assert self.planner.validation_engine == self.validation_engine

    def test_create_plan_basic(self):
        """Test basic plan creation with required capabilities"""
        config = GreedyPipelineConfig(required_capabilities=["nlp", "vision"])

        # Mock search results
        nlp_results = [{"component_id": "nlp_comp1", "score": 0.9, "metadata": Mock()}]
        vision_results = [
            {"component_id": "vision_comp1", "score": 0.8, "metadata": Mock()}
        ]

        def mock_search(query=None, capabilities=None, **kwargs):
            if capabilities == ["nlp"]:
                return nlp_results
            elif capabilities == ["vision"]:
                return vision_results
            return []

        self.registry.search_components.side_effect = mock_search

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == ["nlp_comp1", "vision_comp1"]
        assert self.registry.search_components.call_count == 2

    def test_create_plan_with_search_query(self):
        """Test plan creation with custom search query"""
        config = GreedyPipelineConfig(
            required_capabilities=["nlp"],
            search_query="process text",
            max_components_per_capability=1,
        )

        search_results = [
            {"component_id": "text_processor", "score": 0.95, "metadata": Mock()}
        ]
        self.registry.search_components.return_value = search_results

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == ["text_processor"]
        self.registry.search_components.assert_called_with(
            query="process text",
            capabilities=["nlp"],
            tags=[],
            top_k=3,  # max_components_per_capability * 3
            strict_match=False,
        )

    def test_create_plan_with_filters(self):
        """Test plan creation with component filters"""
        config = GreedyPipelineConfig(
            required_capabilities=["nlp"],
            component_filters={
                "tags": ["fast"],
                "exclude_patterns": ["slow"],
                "include_patterns": ["quick"],
            },
        )

        # Create mock metadata
        good_metadata = Mock()
        good_metadata.tags = ["fast", "accurate"]

        bad_metadata = Mock()
        bad_metadata.tags = ["slow", "accurate"]

        search_results = [
            {"component_id": "quick_nlp", "score": 0.9, "metadata": good_metadata},
            {"component_id": "slow_nlp", "score": 0.8, "metadata": bad_metadata},
        ]
        self.registry.search_components.return_value = search_results

        plan = self.planner.create_plan("test input", {}, config)

        # Should only include the component that passes all filters
        assert plan == ["quick_nlp"]

    def test_create_plan_no_components_found(self):
        """Test plan creation when no components are found"""
        config = GreedyPipelineConfig(required_capabilities=["nonexistent"])

        self.registry.search_components.return_value = []

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == []

    def test_apply_component_filters(self):
        """Test component filtering logic"""
        metadata1 = Mock()
        metadata1.tags = ["fast", "accurate"]

        metadata2 = Mock()
        metadata2.tags = ["slow", "accurate"]

        search_results = [
            {"component_id": "fast_comp", "metadata": metadata1},
            {"component_id": "slow_comp", "metadata": metadata2},
        ]

        filters = {"exclude_patterns": ["slow"], "required_tags": ["accurate"]}

        filtered = self.planner._apply_component_filters(search_results, filters)

        assert len(filtered) == 1
        assert filtered[0]["component_id"] == "fast_comp"


class TestRandomPlanner:
    """Test RandomPlanner implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.validation_engine = Mock(spec=ValidationEngine)
        self.planner = RandomPlanner(self.registry, self.validation_engine)

    def test_initialization(self):
        """Test RandomPlanner initialization"""
        assert self.planner.registry == self.registry
        assert self.planner.validation_engine == self.validation_engine
        assert hasattr(self.planner, "_random")

    def test_create_plan_basic(self):
        """Test basic random plan creation"""
        config = RandomPipelineConfig(
            required_capabilities=["nlp"],
            components_per_capability=1,
            seed=42,  # For deterministic testing
        )

        search_results = [
            {"component_id": "nlp_comp1", "metadata": Mock()},
            {"component_id": "nlp_comp2", "metadata": Mock()},
            {"component_id": "nlp_comp3", "metadata": Mock()},
        ]
        self.registry.search_components.return_value = search_results

        plan = self.planner.create_plan("test input", {}, config)

        assert len(plan) == 1
        assert plan[0] in ["nlp_comp1", "nlp_comp2", "nlp_comp3"]

    def test_create_plan_deterministic_with_seed(self):
        """Test that same seed produces same results"""
        config = RandomPipelineConfig(
            required_capabilities=["nlp"], components_per_capability=1, seed=123
        )

        search_results = [
            {"component_id": "comp1", "metadata": Mock()},
            {"component_id": "comp2", "metadata": Mock()},
            {"component_id": "comp3", "metadata": Mock()},
        ]
        self.registry.search_components.return_value = search_results

        plan1 = self.planner.create_plan("test input", {}, config)
        plan2 = self.planner.create_plan("test input", {}, config)

        assert plan1 == plan2

    def test_create_plan_multiple_capabilities(self):
        """Test random plan creation with multiple capabilities"""
        config = RandomPipelineConfig(
            required_capabilities=["nlp", "vision"],
            components_per_capability=1,
            seed=456,
        )

        def mock_search(capabilities=None, **kwargs):
            if capabilities == ["nlp"]:
                return [{"component_id": "nlp_comp", "metadata": Mock()}]
            elif capabilities == ["vision"]:
                return [{"component_id": "vision_comp", "metadata": Mock()}]
            return []

        self.registry.search_components.side_effect = mock_search

        plan = self.planner.create_plan("test input", {}, config)

        assert len(plan) == 2
        assert "nlp_comp" in plan
        assert "vision_comp" in plan

    def test_create_plan_with_filters(self):
        """Test random plan creation with filters"""
        config = RandomPipelineConfig(
            required_capabilities=["nlp"],
            component_filters={"exclude_patterns": ["deprecated"]},
            seed=789,
        )

        search_results = [
            {"component_id": "good_comp", "metadata": Mock()},
            {"component_id": "deprecated_comp", "metadata": Mock()},
        ]
        self.registry.search_components.return_value = search_results

        plan = self.planner.create_plan("test input", {}, config)

        # Should exclude deprecated component
        assert plan == ["good_comp"]

    def test_create_plan_no_components_found(self):
        """Test random plan creation when no components found"""
        config = RandomPipelineConfig(required_capabilities=["nonexistent"])

        self.registry.search_components.return_value = []

        plan = self.planner.create_plan("test input", {}, config)

        assert plan == []

    def test_create_plan_more_requested_than_available(self):
        """Test when requesting more components than available"""
        config = RandomPipelineConfig(
            required_capabilities=["nlp"],
            components_per_capability=5,  # Request more than available
        )

        search_results = [
            {"component_id": "comp1", "metadata": Mock()},
            {"component_id": "comp2", "metadata": Mock()},
        ]
        self.registry.search_components.return_value = search_results

        plan = self.planner.create_plan("test input", {}, config)

        # Should return all available components (2), not 5
        assert len(plan) == 2
        assert set(plan) == {"comp1", "comp2"}
