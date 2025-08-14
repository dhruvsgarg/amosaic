"""
Unit tests for Pipeline interface definitions.

Tests the pipeline interface contracts, configuration handling,
and factory patterns.
"""

import pytest
from unittest.mock import Mock
from src.amosaic.interfaces.pipeline import (
    Pipeline,
    PipelineConfig,
    PipelineFactory,
    PipelineRegistry,
    PipelineResult,
    EvaluationResult,
)


class MockPipeline(Pipeline):
    """Mock pipeline implementation for testing"""

    def run(self, user_input: str, **kwargs):
        return {
            "status": "success",
            "final_state": {"user_input": user_input, "processed": True},
            "plan": ["test_component"],
            "execution_metadata": {"test": True},
        }

    def evaluate(self, results):
        return {"accuracy": 0.95, "total_results": len(results)}

    def get_required_capabilities(self):
        return ["test_capability"]


class MockPipelineFactory(PipelineFactory):
    """Mock pipeline factory for testing"""

    def create_pipeline(self, config):
        pipeline_config = PipelineConfig(
            type=config.get("type", "generic"),
            planner_config=config.get("planner", {}),
            orchestrator_config=config.get("orchestrator", {}),
            evaluation_config=config.get("evaluation", {}),
        )
        return MockPipeline(pipeline_config)

    def get_supported_types(self):
        return ["mock", "test"]


class TestPipelineConfig:
    """Test PipelineConfig dataclass"""

    def test_pipeline_config_creation(self):
        config = PipelineConfig(
            type="test",
            planner_config={"type": "random"},
            orchestrator_config={"monitoring": True},
            evaluation_config={"metrics": ["accuracy"]},
        )

        assert config.type == "test"
        assert config.planner_config["type"] == "random"
        assert config.orchestrator_config["monitoring"] is True
        assert config.evaluation_config["metrics"] == ["accuracy"]

    def test_pipeline_config_defaults(self):
        config = PipelineConfig(type="test")

        assert config.type == "test"
        assert config.planner_config == {}
        assert config.orchestrator_config == {}
        assert config.evaluation_config == {}
        assert config.monitoring_config == {}


class TestPipelineInterface:
    """Test Pipeline abstract interface"""

    def test_pipeline_initialization(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        assert pipeline.config == config
        assert pipeline.config.type == "test"

    def test_pipeline_run(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        result = pipeline.run("test input")

        assert result["status"] == "success"
        assert result["final_state"]["user_input"] == "test input"
        assert result["final_state"]["processed"] is True
        assert result["plan"] == ["test_component"]
        assert "execution_metadata" in result

    def test_pipeline_evaluate(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        results = [{"result": 1}, {"result": 2}]
        evaluation = pipeline.evaluate(results)

        assert evaluation["accuracy"] == 0.95
        assert evaluation["total_results"] == 2

    def test_pipeline_get_required_capabilities(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        capabilities = pipeline.get_required_capabilities()

        assert capabilities == ["test_capability"]

    def test_pipeline_get_config(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        retrieved_config = pipeline.get_config()

        assert retrieved_config == config

    def test_pipeline_validate_input_valid(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        assert pipeline.validate_input("valid input") is True
        assert pipeline.validate_input("  valid  ") is True

    def test_pipeline_validate_input_invalid(self):
        config = PipelineConfig(type="test")
        pipeline = MockPipeline(config)

        assert pipeline.validate_input("") is False
        assert pipeline.validate_input("   ") is False
        assert pipeline.validate_input(None) is False
        assert pipeline.validate_input(123) is False


class TestPipelineFactory:
    """Test PipelineFactory abstract interface"""

    def test_factory_create_pipeline(self):
        factory = MockPipelineFactory()
        config = {"type": "mock"}

        pipeline = factory.create_pipeline(config)

        assert isinstance(pipeline, MockPipeline)
        assert pipeline.config.type == "mock"

    def test_factory_get_supported_types(self):
        factory = MockPipelineFactory()

        types = factory.get_supported_types()

        assert "mock" in types
        assert "test" in types


class TestPipelineRegistry:
    """Test PipelineRegistry implementation"""

    def test_registry_initialization(self):
        registry = PipelineRegistry()

        assert len(registry._factories) == 0
        assert len(registry.get_supported_types()) == 0

    def test_registry_register_factory(self):
        registry = PipelineRegistry()
        factory = MockPipelineFactory()

        registry.register_factory("mock", factory)

        assert "mock" in registry._factories
        assert registry._factories["mock"] == factory

    def test_registry_create_pipeline(self):
        registry = PipelineRegistry()
        factory = MockPipelineFactory()
        registry.register_factory("mock", factory)

        config = {"type": "mock"}
        pipeline = registry.create_pipeline(config)

        assert isinstance(pipeline, MockPipeline)
        assert pipeline.config.type == "mock"

    def test_registry_create_pipeline_unknown_type(self):
        registry = PipelineRegistry()

        config = {"type": "unknown"}

        with pytest.raises(ValueError, match="Unknown pipeline type: unknown"):
            registry.create_pipeline(config)

    def test_registry_create_pipeline_default_type(self):
        registry = PipelineRegistry()
        factory = MockPipelineFactory()
        registry.register_factory("generic", factory)

        config = {}  # No type specified
        pipeline = registry.create_pipeline(config)

        assert isinstance(pipeline, MockPipeline)
        assert pipeline.config.type == "generic"

    def test_registry_get_supported_types(self):
        registry = PipelineRegistry()
        factory1 = MockPipelineFactory()
        factory2 = MockPipelineFactory()

        registry.register_factory("type1", factory1)
        registry.register_factory("type2", factory2)

        types = registry.get_supported_types()

        assert "type1" in types
        assert "type2" in types
        assert len(types) == 2


class TestPipelineResult:
    """Test PipelineResult dataclass"""

    def test_pipeline_result_creation(self):
        result = PipelineResult(
            status="success",
            final_state={"processed": True},
            plan=["comp1", "comp2"],
            execution_metadata={"time": 1.5},
        )

        assert result.status == "success"
        assert result.final_state["processed"] is True
        assert result.plan == ["comp1", "comp2"]
        assert result.execution_metadata["time"] == 1.5
        assert result.error_message is None
        assert result.execution_time is None

    def test_pipeline_result_is_successful(self):
        success_result = PipelineResult(
            status="success", final_state={}, plan=[], execution_metadata={}
        )

        error_result = PipelineResult(
            status="error",
            final_state={},
            plan=[],
            execution_metadata={},
            error_message="Test error",
        )

        assert success_result.is_successful() is True
        assert error_result.is_successful() is False

    def test_pipeline_result_get_trace(self):
        trace_data = [{"component": "comp1", "status": "success"}]
        result = PipelineResult(
            status="success",
            final_state={"trace": trace_data},
            plan=[],
            execution_metadata={},
        )

        trace = result.get_trace()

        assert trace == trace_data

    def test_pipeline_result_get_trace_empty(self):
        result = PipelineResult(
            status="success", final_state={}, plan=[], execution_metadata={}
        )

        trace = result.get_trace()

        assert trace == []


class TestEvaluationResult:
    """Test EvaluationResult dataclass"""

    def test_evaluation_result_creation(self):
        result = EvaluationResult(
            total_executions=10,
            successful_executions=8,
            success_rate=0.8,
            average_execution_time=1.5,
        )

        assert result.total_executions == 10
        assert result.successful_executions == 8
        assert result.success_rate == 0.8
        assert result.average_execution_time == 1.5
        assert result.metrics == {}

    def test_evaluation_result_add_metric(self):
        result = EvaluationResult(
            total_executions=5,
            successful_executions=5,
            success_rate=1.0,
            average_execution_time=1.0,
        )

        result.add_metric("accuracy", 0.95)
        result.add_metric("precision", 0.87)

        assert result.metrics["accuracy"] == 0.95
        assert result.metrics["precision"] == 0.87

    def test_evaluation_result_get_metric(self):
        result = EvaluationResult(
            total_executions=5,
            successful_executions=5,
            success_rate=1.0,
            average_execution_time=1.0,
        )

        result.add_metric("accuracy", 0.95)

        assert result.get_metric("accuracy") == 0.95
        assert result.get_metric("precision") is None
        assert result.get_metric("precision", 0.0) == 0.0
