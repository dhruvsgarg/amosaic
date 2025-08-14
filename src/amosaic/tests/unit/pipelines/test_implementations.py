"""
Tests for clean pipeline implementations.

Tests the StaticPipeline, GreedyPipeline, and RandomPipeline implementations
that properly leverage the new architecture components.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
import time

from src.amosaic.pipelines.implementations import (
    StaticPipeline,
    GreedyPipeline,
    RandomPipeline,
)
from src.amosaic.pipelines.configs import (
    StaticPipelineConfig,
    GreedyPipelineConfig,
    RandomPipelineConfig,
)
from src.amosaic.core.components import ComponentRegistry
from src.amosaic.core.execution_engine import ExecutionEngine
from src.amosaic.core.state_manager import StateManager
from src.amosaic.core.validation_engine import ValidationEngine
from src.amosaic.interfaces.component import ComponentInterface, ComponentMetadata


class MockComponentInterface(ComponentInterface):
    """Mock component for testing"""

    def __init__(self, component_id: str):
        self.component_id = component_id

    def execute(self, state: dict, **kwargs) -> dict:
        return {**state, f"{self.component_id}_executed": True}

    def get_metadata(self) -> ComponentMetadata:
        return ComponentMetadata(
            id=self.component_id,
            name=f"Mock {self.component_id}",
            description=f"Mock component {self.component_id}",
            capabilities=["test"],
            tags=["mock"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        )

    def validate_input(self, input_data: dict) -> bool:
        return True


class TestStaticPipeline:
    """Test StaticPipeline implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.config = StaticPipelineConfig(
            name="test_static",
            component_plan=["comp1", "comp2"],
            execution_strategy="sequential",
        )

        # Mock components
        self.mock_comp1 = MockComponentInterface("comp1")
        self.mock_comp2 = MockComponentInterface("comp2")

        def mock_get_component(comp_id):
            if comp_id == "comp1":
                return self.mock_comp1
            elif comp_id == "comp2":
                return self.mock_comp2
            raise ValueError(f"Component {comp_id} not found")

        self.registry.get_component.side_effect = mock_get_component

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StateManager")
    @patch("src.amosaic.pipelines.implementations.ValidationEngine")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    def test_initialization(
        self,
        mock_planner_class,
        mock_validation_class,
        mock_state_class,
        mock_factory_class,
    ):
        """Test StaticPipeline initialization"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine

        pipeline = StaticPipeline(self.config, self.registry)

        assert pipeline.config == self.config
        assert pipeline.registry == self.registry

        # Verify components were initialized
        mock_state_class.assert_called_once()
        mock_validation_class.assert_called_once()
        mock_factory_class.create_engine.assert_called_once()
        mock_planner_class.assert_called_once()

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    @patch("time.time")
    def test_run_success(self, mock_time, mock_planner_class, mock_factory_class):
        """Test successful pipeline execution"""
        # Setup mocks
        mock_time.return_value = 1.0
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return the component plan
        mock_planner.create_plan.return_value = ["comp1", "comp2"]

        # Mock execution engine
        final_state = {
            "user_input": "test input",
            "trace": ["comp1", "comp2"],
            "comp1_executed": True,
            "comp2_executed": True,
        }
        mock_execution_engine.execute.return_value = final_state

        pipeline = StaticPipeline(self.config, self.registry)
        result = pipeline.run("test input")

        # Verify result structure
        assert result["status"] == "success"
        assert result["final_state"] == final_state
        assert result["plan"] == ["comp1", "comp2"]
        assert "execution_metadata" in result
        assert result["execution_metadata"]["pipeline_type"] == "static"
        assert result["execution_metadata"]["pipeline_name"] == "test_static"

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    @patch("time.time")
    def test_run_no_plan_created(
        self, mock_time, mock_planner_class, mock_factory_class
    ):
        """Test pipeline execution when no plan is created"""
        mock_time.return_value = 1.0
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return empty plan
        mock_planner.create_plan.return_value = []

        pipeline = StaticPipeline(self.config, self.registry)
        result = pipeline.run("test input")

        assert result["status"] == "error"
        assert result["error"] == "No execution plan created"
        assert result["plan"] == []

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    def test_run_component_not_found(self, mock_planner_class, mock_factory_class):
        """Test pipeline execution when component is not found"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return plan with invalid component
        mock_planner.create_plan.return_value = ["comp1", "invalid_comp"]

        # Mock registry to return None for invalid component
        def mock_get_component(comp_id):
            if comp_id == "comp1":
                return self.mock_comp1
            return None  # Return None for invalid component

        self.registry.get.side_effect = mock_get_component

        pipeline = StaticPipeline(self.config, self.registry)
        result = pipeline.run("test input")

        assert result["status"] == "error"
        assert "No valid components found for execution" in result["error"]

    def test_get_required_capabilities(self):
        """Test getting required capabilities"""
        config = StaticPipelineConfig(required_capabilities=["nlp", "vision"])

        with patch(
            "src.amosaic.pipelines.implementations.ExecutionEngineFactory"
        ), patch("src.amosaic.pipelines.implementations.StaticPlanner"):
            pipeline = StaticPipeline(config, self.registry)
            capabilities = pipeline.get_required_capabilities()

            assert capabilities == ["nlp", "vision"]
            # Ensure it's a copy, not the original
            capabilities.append("audio")
            assert pipeline.get_required_capabilities() == ["nlp", "vision"]

    def test_evaluate(self):
        """Test pipeline result evaluation"""
        with patch(
            "src.amosaic.pipelines.implementations.ExecutionEngineFactory"
        ), patch("src.amosaic.pipelines.implementations.StaticPlanner"):
            pipeline = StaticPipeline(self.config, self.registry)

            results = [
                {
                    "status": "success",
                    "plan": ["comp1", "comp2"],
                    "execution_metadata": {"execution_time": 1.5},
                },
                {
                    "status": "error",
                    "plan": ["comp1"],
                    "execution_metadata": {"execution_time": 0.5},
                },
            ]

            evaluation = pipeline.evaluate(results)

            assert evaluation["pipeline_type"] == "static"
            assert evaluation["total_executions"] == 2
            assert evaluation["successful_executions"] == 1
            assert evaluation["failed_executions"] == 1
            assert evaluation["success_rate"] == 0.5
            assert evaluation["average_execution_time"] == 1.0


class TestGreedyPipeline:
    """Test GreedyPipeline implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.config = GreedyPipelineConfig(
            name="test_greedy", required_capabilities=["nlp", "vision"]
        )

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StateManager")
    @patch("src.amosaic.pipelines.implementations.ValidationEngine")
    @patch("src.amosaic.pipelines.implementations.GreedyPlanner")
    def test_initialization(
        self,
        mock_planner_class,
        mock_validation_class,
        mock_state_class,
        mock_factory_class,
    ):
        """Test GreedyPipeline initialization"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine

        pipeline = GreedyPipeline(self.config, self.registry)

        assert pipeline.config == self.config
        assert pipeline.registry == self.registry

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.GreedyPlanner")
    @patch("time.time")
    def test_run_success(self, mock_time, mock_planner_class, mock_factory_class):
        """Test successful greedy pipeline execution"""
        mock_time.return_value = 1.0
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return selected components
        mock_planner.create_plan.return_value = ["nlp_comp", "vision_comp"]

        # Mock components
        mock_nlp = MockComponentInterface("nlp_comp")
        mock_vision = MockComponentInterface("vision_comp")

        def mock_get_component(comp_id):
            if comp_id == "nlp_comp":
                return mock_nlp
            elif comp_id == "vision_comp":
                return mock_vision
            raise ValueError(f"Component {comp_id} not found")

        self.registry.get_component.side_effect = mock_get_component

        # Mock execution result
        final_state = {
            "user_input": "process image with text",
            "trace": ["nlp_comp", "vision_comp"],
            "nlp_comp_executed": True,
            "vision_comp_executed": True,
        }
        mock_execution_engine.execute.return_value = final_state

        pipeline = GreedyPipeline(self.config, self.registry)
        result = pipeline.run("process image with text")

        assert result["status"] == "success"
        assert result["final_state"] == final_state
        assert result["plan"] == ["nlp_comp", "vision_comp"]

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.GreedyPlanner")
    def test_run_no_suitable_components(self, mock_planner_class, mock_factory_class):
        """Test greedy pipeline when no suitable components found"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return empty plan (no suitable components)
        mock_planner.create_plan.return_value = []

        pipeline = GreedyPipeline(self.config, self.registry)
        result = pipeline.run("test input")

        assert result["status"] == "error"
        assert (
            "No suitable components found for required capabilities" in result["error"]
        )


class TestRandomPipeline:
    """Test RandomPipeline implementation"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.config = RandomPipelineConfig(
            name="test_random",
            required_capabilities=["nlp"],
            seed=42,  # For deterministic testing
        )

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StateManager")
    @patch("src.amosaic.pipelines.implementations.ValidationEngine")
    @patch("src.amosaic.pipelines.implementations.RandomPlanner")
    def test_initialization(
        self,
        mock_planner_class,
        mock_validation_class,
        mock_state_class,
        mock_factory_class,
    ):
        """Test RandomPipeline initialization"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine

        pipeline = RandomPipeline(self.config, self.registry)

        assert pipeline.config == self.config
        assert pipeline.registry == self.registry

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.RandomPlanner")
    @patch("time.time")
    def test_run_success(self, mock_time, mock_planner_class, mock_factory_class):
        """Test successful random pipeline execution"""
        mock_time.return_value = 1.0
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine
        mock_planner = Mock()
        mock_planner_class.return_value = mock_planner

        # Mock planner to return randomly selected component
        mock_planner.create_plan.return_value = ["random_nlp_comp"]

        # Mock component
        mock_comp = MockComponentInterface("random_nlp_comp")
        self.registry.get_component.return_value = mock_comp

        # Mock execution result
        final_state = {
            "user_input": "test random",
            "trace": ["random_nlp_comp"],
            "random_nlp_comp_executed": True,
        }
        mock_execution_engine.execute.return_value = final_state

        pipeline = RandomPipeline(self.config, self.registry)
        result = pipeline.run("test random")

        assert result["status"] == "success"
        assert result["final_state"] == final_state
        assert result["plan"] == ["random_nlp_comp"]

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.RandomPlanner")
    def test_evaluate_with_diversity_metrics(
        self, mock_planner_class, mock_factory_class
    ):
        """Test random pipeline evaluation with diversity metrics"""
        mock_execution_engine = Mock(spec=ExecutionEngine)
        mock_factory_class.create_engine.return_value = mock_execution_engine

        pipeline = RandomPipeline(self.config, self.registry)

        # Mock results with different component selections
        results = [
            {
                "status": "success",
                "plan": ["comp1", "comp2"],
                "execution_metadata": {"execution_time": 1.0},
            },
            {
                "status": "success",
                "plan": ["comp1", "comp3"],
                "execution_metadata": {"execution_time": 1.5},
            },
            {
                "status": "success",
                "plan": ["comp2", "comp3"],
                "execution_metadata": {"execution_time": 1.2},
            },
        ]

        evaluation = pipeline.evaluate(results)

        assert evaluation["pipeline_type"] == "random"
        assert "random_metrics" in evaluation
        assert "component_diversity" in evaluation["random_metrics"]
        assert "unique_components" in evaluation["random_metrics"]
        assert "total_component_selections" in evaluation["random_metrics"]

        # Should have 3 unique components (comp1, comp2, comp3) out of 6 total selections
        assert evaluation["random_metrics"]["unique_components"] == 3
        assert evaluation["random_metrics"]["total_component_selections"] == 6
        assert evaluation["random_metrics"]["component_diversity"] == 0.5  # 3/6


class TestPipelineBaseCommonMethods:
    """Test common methods mixed into pipeline implementations"""

    def setup_method(self):
        """Set up test fixtures"""
        self.registry = Mock(spec=ComponentRegistry)
        self.config = StaticPipelineConfig()

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    def test_get_components_success(self, mock_planner_class, mock_factory_class):
        """Test successful component retrieval"""
        mock_comp1 = MockComponentInterface("comp1")
        mock_comp2 = MockComponentInterface("comp2")

        def mock_get_component(comp_id):
            if comp_id == "comp1":
                return mock_comp1
            elif comp_id == "comp2":
                return mock_comp2
            return None  # Return None instead of raising exception

        self.registry.get.side_effect = mock_get_component

        pipeline = StaticPipeline(self.config, self.registry)
        components = pipeline._get_components(["comp1", "comp2"])

        assert len(components) == 2
        assert components["comp1"] == mock_comp1
        assert components["comp2"] == mock_comp2

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    def test_get_components_failure(self, mock_planner_class, mock_factory_class):
        """Test component retrieval when component not found"""

        def mock_get_component(comp_id):
            if comp_id == "comp1":
                return MockComponentInterface("comp1")
            return None  # Return None instead of raising exception

        self.registry.get.side_effect = mock_get_component

        pipeline = StaticPipeline(self.config, self.registry)
        components = pipeline._get_components(["comp1", "nonexistent"])

        # Should return empty dict when any component is not found
        assert components == {}

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    @patch("time.time")
    def test_create_success_result(
        self, mock_time, mock_planner_class, mock_factory_class
    ):
        """Test creation of success result"""
        mock_time.return_value = 2.5  # current_time

        pipeline = StaticPipeline(self.config, self.registry)
        final_state = {"result": "success"}
        plan = ["comp1", "comp2"]

        result = pipeline._create_success_result(final_state, plan, 0.0)

        assert result["status"] == "success"
        assert result["final_state"] == final_state
        assert result["plan"] == plan
        assert result["execution_metadata"]["execution_time"] == 2.5
        assert result["execution_metadata"]["components_executed"] == 2

    @patch("src.amosaic.pipelines.implementations.ExecutionEngineFactory")
    @patch("src.amosaic.pipelines.implementations.StaticPlanner")
    @patch("time.time")
    def test_create_error_result(
        self, mock_time, mock_planner_class, mock_factory_class
    ):
        """Test creation of error result"""
        mock_time.return_value = 1.0  # current_time

        pipeline = StaticPipeline(self.config, self.registry)
        initial_state = {"input": "test"}
        plan = ["comp1"]

        result = pipeline._create_error_result("Test error", initial_state, plan, 0.0)

        assert result["status"] == "error"
        assert result["error"] == "Test error"
        assert result["final_state"] == initial_state
        assert result["plan"] == plan
        assert result["execution_metadata"]["execution_time"] == 1.0
