"""
Unit tests for the current Orchestrator class.

These tests establish baseline coverage for the existing orchestrator
before refactoring to ensure no functionality is lost.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

# Import the current orchestrator
from amosaic.core.orchestration import Orchestrator


class TestOrchestrator:
    """Test cases for the current Orchestrator implementation"""

    def test_init_with_registry(self, mock_registry):
        """Test orchestrator initialization with registry"""
        orchestrator = Orchestrator(mock_registry)
        assert orchestrator.registry == mock_registry

    def test_execute_empty_plan_returns_initial_state(
        self, mock_registry, sample_workflow_state
    ):
        """Test that empty plan returns initial state unchanged"""
        orchestrator = Orchestrator(mock_registry)

        result = orchestrator.execute([], sample_workflow_state)

        assert result == sample_workflow_state

    def test_execute_empty_plan_logs_warning(
        self, mock_registry, sample_workflow_state, mock_logger
    ):
        """Test that empty plan logs appropriate warning"""
        with patch("amosaic.core.orchestration.orchestrator.logger", mock_logger):
            orchestrator = Orchestrator(mock_registry)

            orchestrator.execute([], sample_workflow_state)

            mock_logger.warning.assert_called_with(
                "Empty plan provided, returning initial state"
            )

    @pytest.mark.integration
    def test_execute_logs_execution_context(self, mock_registry):
        """Test that orchestrator logs execution context on initialization"""
        with patch(
            "amosaic.core.orchestration.orchestrator.log_execution_context"
        ) as mock_log:
            orchestrator = Orchestrator(mock_registry)

            mock_log.assert_called_once()
            call_args = mock_log.call_args[0]
            assert "Orchestrator initialization" in call_args

    def test_execute_handles_component_not_found(
        self, mock_registry, sample_workflow_state, mock_logger
    ):
        """Test that execution handles missing components gracefully"""
        mock_registry.get.return_value = None

        with patch("amosaic.core.orchestration.orchestrator.logger", mock_logger):
            orchestrator = Orchestrator(mock_registry)
            plan = ["nonexistent_component"]

            with patch(
                "amosaic.core.orchestration.orchestrator.StateGraph"
            ) as mock_state_graph:
                mock_builder = Mock()
                mock_graph = Mock()
                mock_graph.invoke.return_value = sample_workflow_state
                mock_builder.compile.return_value = mock_graph
                mock_state_graph.return_value = mock_builder

                result = orchestrator.execute(plan, sample_workflow_state)

                # Should handle gracefully and continue
                assert result is not None

    def test_execute_handles_exception_gracefully(
        self, mock_registry, sample_workflow_state, mock_logger
    ):
        """Test that execution handles exceptions and returns initial state with error"""
        mock_registry.get.side_effect = Exception("Test exception")

        with patch("amosaic.core.orchestration.orchestrator.logger", mock_logger):
            orchestrator = Orchestrator(mock_registry)
            plan = ["test_component"]

            result = orchestrator.execute(plan, sample_workflow_state)

            # Should return initial state with error in trace
            assert "trace" in result
            assert len(result["trace"]) > 0
            assert "error" in result["trace"][-1]
            mock_logger.error.assert_called()

    def test_execute_preserves_required_state_fields(self, mock_registry):
        """Test that execution preserves required state fields"""
        orchestrator = Orchestrator(mock_registry)

        # Test with minimal state
        minimal_state = {"user_input": "test", "intent": 0, "trace": []}

        with patch(
            "amosaic.core.orchestration.orchestrator.StateGraph"
        ) as mock_state_graph:
            mock_builder = Mock()
            mock_graph = Mock()
            mock_graph.invoke.return_value = minimal_state
            mock_builder.compile.return_value = mock_graph
            mock_state_graph.return_value = mock_builder

            result = orchestrator.execute([], minimal_state)

            # Required fields should be preserved
            assert "user_input" in result
            assert "intent" in result
            assert "trace" in result

    def test_execute_with_additional_state_fields(self, mock_registry):
        """Test that execution preserves additional state fields"""
        orchestrator = Orchestrator(mock_registry)

        # Test with additional fields
        extended_state = {
            "user_input": "test",
            "intent": 0,
            "trace": [],
            "custom_field": "custom_value",
            "named_entities": ["entity1", "entity2"],
        }

        with patch(
            "amosaic.core.orchestration.orchestrator.StateGraph"
        ) as mock_state_graph:
            mock_builder = Mock()
            mock_graph = Mock()
            mock_graph.invoke.return_value = extended_state
            mock_builder.compile.return_value = mock_graph
            mock_state_graph.return_value = mock_builder

            result = orchestrator.execute([], extended_state)

            # Additional fields should be preserved
            assert result["custom_field"] == "custom_value"
            assert result["named_entities"] == ["entity1", "entity2"]

    @pytest.mark.slow
    def test_execute_performance_with_multiple_components(
        self, mock_registry, sample_workflow_state, performance_timer
    ):
        """Test execution performance with multiple components"""
        # Setup multiple mock components
        for i in range(5):
            mock_component = Mock()
            mock_component.instantiate.return_value = lambda state: {
                **state,
                f"processed_{i}": True,
            }

        mock_registry.get.return_value = mock_component

        orchestrator = Orchestrator(mock_registry)
        plan = [f"component_{i}" for i in range(5)]

        with patch(
            "amosaic.core.orchestration.orchestrator.StateGraph"
        ) as mock_state_graph:
            mock_builder = Mock()
            mock_graph = Mock()
            mock_graph.invoke.return_value = sample_workflow_state
            mock_builder.compile.return_value = mock_graph
            mock_state_graph.return_value = mock_builder

            performance_timer.start()
            result = orchestrator.execute(plan, sample_workflow_state)
            performance_timer.stop()

            # Performance assertion - should complete quickly
            assert (
                performance_timer.elapsed() < 1.0
            ), f"Execution took {performance_timer.elapsed()}s, expected <1.0s"
            assert result is not None


class TestOrchestratorIntegration:
    """Integration tests for orchestrator with real components"""

    @pytest.mark.integration
    def test_orchestrator_with_real_registry_structure(self):
        """Test orchestrator with a more realistic registry structure"""
        # This test will be expanded when we have the real registry refactored
        pass

    @pytest.mark.integration
    def test_orchestrator_logging_integration(self):
        """Test orchestrator integration with logging system"""
        # Test that all logging calls work correctly
        pass
