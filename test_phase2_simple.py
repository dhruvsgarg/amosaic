#!/usr/bin/env python3
"""
Phase 2: Simplified Integration Test for Greedy Search Strategies

Focus on testing the core architecture without complex registry dependencies.
"""

import sys
import logging
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def test_imports_and_architecture():
    """Test that all new components can be imported and have correct structure"""
    print("\n" + "=" * 70)
    print("📦 TESTING IMPORTS AND ARCHITECTURE")
    print("=" * 70)

    try:
        # Test core imports
        print("✅ Testing core imports...")
        from amosaic.search.core import SearchStrategy, ComponentMapping, AgentConfig

        # Test workflow executor imports
        print("✅ Testing workflow executor imports...")
        from amosaic.search.workflow_executor import (
            WorkflowExecutor,
            StaticWorkflowExecutor,
            GreedyWorkflowExecutor,
            create_workflow_executor,
            ComponentCompatibilityChecker,
            GreedyComponentSelector,
        )

        # Test pipeline imports
        print("✅ Testing pipeline imports...")
        from amosaic.pipelines.greedy import GreedyPipeline

        # Test strategy imports
        print("✅ Testing strategy imports...")
        from amosaic.search.strategies import HybridSimilaritySearchStrategy
        from amosaic.search.greedy_strategies import (
            GreedyHybridSimilarityStrategy,
            GreedyImprovedHybridSimilarityStrategy,
        )

        print("✅ All imports successful!")
        return True

    except ImportError as e:
        print(f"❌ Import failed: {e}")
        return False


def test_execution_mode_defaults():
    """Test that execution modes are set correctly"""
    print("\n" + "=" * 70)
    print("⚙️  TESTING EXECUTION MODE DEFAULTS")
    print("=" * 70)

    try:
        from amosaic.search.strategies import HybridSimilaritySearchStrategy
        from amosaic.search.greedy_strategies import (
            GreedyHybridSimilarityStrategy,
            GreedyImprovedHybridSimilarityStrategy,
        )

        # Test original strategy defaults to static
        original_strategy = HybridSimilaritySearchStrategy()
        assert hasattr(original_strategy, "execution_mode")
        assert original_strategy.execution_mode == "static"
        print(
            f"✅ HybridSimilaritySearchStrategy execution_mode: {original_strategy.execution_mode}"
        )

        # Test greedy strategies default to greedy
        greedy_strategy = GreedyHybridSimilarityStrategy()
        assert hasattr(greedy_strategy, "execution_mode")
        assert greedy_strategy.execution_mode == "greedy"
        print(
            f"✅ GreedyHybridSimilarityStrategy execution_mode: {greedy_strategy.execution_mode}"
        )

        return True

    except Exception as e:
        print(f"❌ Execution mode test failed: {e}")
        return False


def test_workflow_executor_factory():
    """Test workflow executor factory method"""
    print("\n" + "=" * 70)
    print("🏭 TESTING WORKFLOW EXECUTOR FACTORY")
    print("=" * 70)

    try:
        from amosaic.search.workflow_executor import (
            create_workflow_executor,
            StaticWorkflowExecutor,
            GreedyWorkflowExecutor,
        )
        from amosaic.search.core import ComponentMapping

        # Mock component mapping
        component_mapping = ComponentMapping(
            required_capabilities=["test"], capability_to_role_mapping={"test": "test"}
        )

        # Test static executor creation
        static_executor = create_workflow_executor("static", None, component_mapping)
        assert isinstance(static_executor, StaticWorkflowExecutor)
        assert static_executor.orchestrator is None  # Should be None for testing
        print("✅ StaticWorkflowExecutor created successfully")

        # Test greedy executor creation
        greedy_executor = create_workflow_executor("greedy", None, component_mapping)
        assert isinstance(greedy_executor, GreedyWorkflowExecutor)
        assert greedy_executor.component_selector is None  # Should be None for testing
        print("✅ GreedyWorkflowExecutor created successfully")

        # Test default fallback to static
        default_executor = create_workflow_executor("unknown", None, component_mapping)
        assert isinstance(default_executor, StaticWorkflowExecutor)
        print("✅ Unknown mode defaults to StaticWorkflowExecutor")

        return True

    except Exception as e:
        print(f"❌ Workflow executor factory test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_compatibility_checker_logic():
    """Test component compatibility checker logic without real components"""
    print("\n" + "=" * 70)
    print("🔍 TESTING COMPATIBILITY CHECKER LOGIC")
    print("=" * 70)

    try:
        from amosaic.search.workflow_executor import ComponentCompatibilityInfo

        # Create mock component info
        intent_classifier_info = ComponentCompatibilityInfo(
            component_id="test_intent_classifier",
            input_properties={"user_input"},
            output_properties={"intent", "confidence"},
            required_inputs={"user_input"},
        )

        ner_info = ComponentCompatibilityInfo(
            component_id="test_ner",
            input_properties={"user_input", "intent"},
            output_properties={"entities", "entity_types"},
            required_inputs={"user_input", "intent"},
        )

        # Test compatibility
        can_connect = ner_info.can_receive_from(intent_classifier_info)
        print(f"✅ NER can receive from intent classifier: {can_connect}")
        assert can_connect, "NER should be able to receive from intent classifier"

        # Test incompatible components
        incompatible_ner = ComponentCompatibilityInfo(
            component_id="incompatible_ner",
            input_properties={"user_input", "missing_field"},
            output_properties={"entities"},
            required_inputs={"user_input", "missing_field"},
        )

        cannot_connect = incompatible_ner.can_receive_from(intent_classifier_info)
        print(
            f"✅ Incompatible NER cannot receive from intent classifier: {not cannot_connect}"
        )
        assert not cannot_connect, "Incompatible NER should not be able to connect"

        return True

    except Exception as e:
        print(f"❌ Compatibility checker test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_greedy_pipeline_structure():
    """Test that GreedyPipeline has correct structure"""
    print("\n" + "=" * 70)
    print("🚀 TESTING GREEDY PIPELINE STRUCTURE")
    print("=" * 70)

    try:
        from amosaic.pipelines.greedy import GreedyPipeline
        from amosaic.pipelines.base import Pipeline
        from amosaic.search.core import ComponentMapping

        # Test that GreedyPipeline inherits from Pipeline
        assert issubclass(GreedyPipeline, Pipeline)
        print("✅ GreedyPipeline inherits from Pipeline base class")

        # Test initialization (without real registry)
        component_mapping = ComponentMapping(
            required_capabilities=["test"], capability_to_role_mapping={"test": "test"}
        )

        # This should work without real registry for structure testing
        try:
            pipeline = GreedyPipeline(
                registry=None,  # We won't actually use it
                component_mapping=component_mapping,
                task_prompt="Test prompt",
            )
            # Should succeed in initialization but have None executor components
            assert pipeline.registry is None
            assert pipeline.executor is not None
            assert pipeline.executor.component_selector is None
            print("✅ GreedyPipeline initialization structure is correct")
        except Exception as e:
            print(f"❌ Unexpected error in GreedyPipeline structure: {e}")
            raise e

        return True

    except Exception as e:
        print(f"❌ GreedyPipeline structure test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_configuration_evaluator_signature():
    """Test that ConfigurationEvaluator has the updated signature"""
    print("\n" + "=" * 70)
    print("📊 TESTING CONFIGURATION EVALUATOR SIGNATURE")
    print("=" * 70)

    try:
        from amosaic.search.evaluator import ConfigurationEvaluator
        import inspect

        # Check evaluate_configuration method signature
        method = getattr(ConfigurationEvaluator, "evaluate_configuration")
        sig = inspect.signature(method)

        # Check for new parameters
        params = list(sig.parameters.keys())
        print(f"✅ evaluate_configuration parameters: {params}")

        assert "task_prompt" in params, "task_prompt parameter missing"
        assert "execution_mode" in params, "execution_mode parameter missing"

        # Check default values
        task_prompt_param = sig.parameters["task_prompt"]
        execution_mode_param = sig.parameters["execution_mode"]

        assert (
            task_prompt_param.default == ""
        ), "task_prompt should default to empty string"
        assert (
            execution_mode_param.default == "static"
        ), "execution_mode should default to static"

        print("✅ ConfigurationEvaluator signature updated correctly")

        return True

    except Exception as e:
        print(f"❌ ConfigurationEvaluator signature test failed: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """Run simplified Phase 2 architecture tests"""
    print("Phase 2: Simplified Architecture Integration Tests")
    print("=" * 70)

    tests = [
        ("Imports and Architecture", test_imports_and_architecture),
        ("Execution Mode Defaults", test_execution_mode_defaults),
        ("Workflow Executor Factory", test_workflow_executor_factory),
        ("Compatibility Checker Logic", test_compatibility_checker_logic),
        ("Greedy Pipeline Structure", test_greedy_pipeline_structure),
        ("ConfigurationEvaluator Signature", test_configuration_evaluator_signature),
    ]

    results = []

    for test_name, test_func in tests:
        print(f"\n🧪 Running {test_name} test...")
        try:
            success = test_func()
            results.append((test_name, success))
            if success:
                print(f"✅ {test_name}: PASSED")
            else:
                print(f"❌ {test_name}: FAILED")
        except Exception as e:
            print(f"💥 {test_name}: CRASHED - {e}")
            results.append((test_name, False))

    # Summary
    print("\n" + "=" * 70)
    print("📊 PHASE 2 ARCHITECTURE TEST SUMMARY")
    print("=" * 70)

    passed = sum(1 for _, success in results if success)
    total = len(results)

    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"   {test_name}: {status}")

    print(f"\n🎯 Overall: {passed}/{total} tests passed")

    if passed == total:
        print(f"\n🎉 ALL ARCHITECTURE TESTS PASSED!")
        print("✅ Phase 2 implementation architecture is solid")
        print("✅ Backward compatibility maintained")
        print("✅ New greedy strategies properly structured")
        print("✅ WorkflowExecutor abstraction working")
        print("✅ Ready for real component testing!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} tests failed")
        print("Phase 2 architecture needs fixes")
        return 1


if __name__ == "__main__":
    sys.exit(main())
