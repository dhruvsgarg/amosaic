"""
Simplified unit tests for the consolidated search strategies.

Tests core functionality without complex mocking.
"""

import pytest
from unittest.mock import Mock, patch

from src.amosaic.core.search.interfaces import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
)
from src.amosaic.core.search.strategies import (
    BaseSearchStrategy,
    SearchStrategyConfig,
    ExhaustiveSearchStrategy,
    InputSimilaritySearchStrategy,
    IterativeGreedySearchStrategy,
    ImprovedIterativeGreedySearchStrategy,
    create_strategy,
    get_available_strategies,
)


class TestSearchStrategyConfig:
    """Test SearchStrategyConfig data structure"""

    def test_config_creation(self):
        """Test basic config creation"""
        config = SearchStrategyConfig(
            strategy_type="exhaustive", budget=100, pipeline_type="test_pipeline"
        )

        assert config.strategy_type == "exhaustive"
        assert config.budget == 100
        assert config.pipeline_type == "test_pipeline"


class TestStrategyCreation:
    """Test strategy creation and basic properties"""

    def test_exhaustive_strategy_creation(self):
        """Test creating exhaustive search strategy"""
        strategy = ExhaustiveSearchStrategy()
        assert strategy is not None

        info = strategy.get_strategy_info()
        assert info["strategy_name"] == "exhaustive"
        assert "version" in info
        assert "description" in info

    def test_similarity_strategy_creation(self):
        """Test creating similarity search strategy"""
        strategy = InputSimilaritySearchStrategy()
        assert strategy is not None

        info = strategy.get_strategy_info()
        assert info["strategy_name"] == "input_similarity"
        assert "version" in info

    def test_iterative_strategy_creation(self):
        """Test creating iterative greedy strategy"""
        strategy = IterativeGreedySearchStrategy()
        assert strategy is not None

        info = strategy.get_strategy_info()
        assert info["strategy_name"] == "iterative_greedy"
        assert "version" in info

    def test_improved_iterative_strategy_creation(self):
        """Test creating improved iterative strategy"""
        strategy = ImprovedIterativeGreedySearchStrategy()
        assert strategy is not None

        info = strategy.get_strategy_info()
        assert info["strategy_name"] == "improved_iterative_greedy"
        assert "version" in info


class TestStrategyFactory:
    """Test strategy factory functions"""

    def test_get_available_strategies(self):
        """Test getting list of available strategies"""
        strategies = get_available_strategies()

        assert isinstance(strategies, list)
        assert len(strategies) == 4  # Four retained strategies
        # Strategies are returned as dict objects with 'name' key
        strategy_names = [s["name"] for s in strategies]
        assert "exhaustive" in strategy_names
        assert "input_similarity" in strategy_names
        assert "iterative_greedy" in strategy_names
        assert "improved_iterative_greedy" in strategy_names

    def test_create_exhaustive_strategy(self):
        """Test creating exhaustive strategy via factory"""
        config = SearchStrategyConfig(
            strategy_type="exhaustive", budget=100, pipeline_type="test"
        )

        strategy = create_strategy("exhaustive", config)

        assert isinstance(strategy, ExhaustiveSearchStrategy)
        assert strategy.get_strategy_info()["strategy_name"] == "exhaustive"

    def test_create_similarity_strategy(self):
        """Test creating similarity strategy via factory"""
        config = SearchStrategyConfig(
            strategy_type="input_similarity", budget=50, pipeline_type="test"
        )

        strategy = create_strategy("input_similarity", config)

        assert isinstance(strategy, InputSimilaritySearchStrategy)
        assert strategy.get_strategy_info()["strategy_name"] == "input_similarity"

    def test_create_iterative_strategy(self):
        """Test creating iterative strategy via factory"""
        config = SearchStrategyConfig(
            strategy_type="iterative_greedy", budget=75, pipeline_type="test"
        )

        strategy = create_strategy("iterative_greedy", config)

        assert isinstance(strategy, IterativeGreedySearchStrategy)

    def test_create_improved_iterative_strategy(self):
        """Test creating improved iterative strategy via factory"""
        config = SearchStrategyConfig(
            strategy_type="improved_iterative_greedy", budget=100, pipeline_type="test"
        )

        strategy = create_strategy("improved_iterative_greedy", config)

        assert isinstance(strategy, ImprovedIterativeGreedySearchStrategy)

    def test_create_unknown_strategy(self):
        """Test creating unknown strategy raises error"""
        config = SearchStrategyConfig(
            strategy_type="nonexistent_strategy", budget=100, pipeline_type="test"
        )

        with pytest.raises(ValueError, match="Unknown strategy type"):
            create_strategy("nonexistent_strategy", config)


class TestStrategyInterface:
    """Test that all strategies implement the required interface"""

    def test_all_strategies_have_required_methods(self):
        """Test that all strategies implement required methods"""
        strategies = [
            ExhaustiveSearchStrategy(),
            InputSimilaritySearchStrategy(),
            IterativeGreedySearchStrategy(),
            ImprovedIterativeGreedySearchStrategy(),
        ]

        for strategy in strategies:
            # Test that all required methods exist
            assert hasattr(strategy, "search")
            assert hasattr(strategy, "get_strategy_info")
            assert callable(strategy.search)
            assert callable(strategy.get_strategy_info)

            # Test strategy info structure
            info = strategy.get_strategy_info()
            assert isinstance(info, dict)
            assert "strategy_name" in info
            assert "version" in info
            assert "description" in info

    def test_strategy_info_consistency(self):
        """Test that strategy info is consistent"""
        strategy_classes = [
            (ExhaustiveSearchStrategy, "exhaustive"),
            (InputSimilaritySearchStrategy, "input_similarity"),
            (IterativeGreedySearchStrategy, "iterative_greedy"),
            (ImprovedIterativeGreedySearchStrategy, "improved_iterative_greedy"),
        ]

        for strategy_class, expected_name in strategy_classes:
            strategy = strategy_class()
            info = strategy.get_strategy_info()

            assert info["strategy_name"] == expected_name
            assert isinstance(info["version"], str)
            assert len(info["version"]) > 0
            assert isinstance(info["description"], str)
            assert len(info["description"]) > 0


class TestStrategyIntegration:
    """Integration tests for strategy system"""

    def test_strategy_factory_integration(self):
        """Test that factory creates working strategies"""
        strategy_types = [
            "exhaustive",
            "input_similarity",
            "iterative_greedy",
            "improved_iterative_greedy",
        ]

        for strategy_type in strategy_types:
            config = SearchStrategyConfig(
                strategy_type=strategy_type, budget=10, pipeline_type="test"
            )

            # Should create strategy without error
            strategy = create_strategy(strategy_type, config)
            assert strategy is not None

            # Should have correct info
            info = strategy.get_strategy_info()
            assert info["strategy_name"] == strategy_type

    def test_strategy_performance_tracking(self):
        """Test that strategies track performance metrics"""
        strategies = [
            ExhaustiveSearchStrategy(),
            InputSimilaritySearchStrategy(),
            IterativeGreedySearchStrategy(),
            ImprovedIterativeGreedySearchStrategy(),
        ]

        for strategy in strategies:
            info = strategy.get_strategy_info()

            # Should have performance tracking fields
            assert "execution_count" in info
            assert "success_count" in info
            assert "error_count" in info
            assert "total_execution_time" in info

            # Initial values should be zero
            assert info["execution_count"] == 0
            assert info["success_count"] == 0
            assert info["error_count"] == 0
            assert info["total_execution_time"] == 0.0
