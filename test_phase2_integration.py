#!/usr/bin/env python3
"""
Phase 2: Integration Test for Greedy Search Strategies

Tests both backward compatibility and new greedy functionality.
"""

import sys
import os
import logging
import time
from pathlib import Path
from typing import Dict, List, Any

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

try:
    from amosaic.registry import Registry
    from amosaic.search.core import ComponentMapping, SearchMetrics
    from amosaic.search.evaluator import ConfigurationEvaluator
    
    # Existing strategies (for backward compatibility testing)
    from amosaic.search.strategies import HybridSimilaritySearchStrategy
    from amosaic.search.new_strategies import ImprovedHybridSimilarityStrategy
    
    # New greedy strategies
    from amosaic.search.greedy_strategies import (
        GreedyHybridSimilarityStrategy,
        GreedyImprovedHybridSimilarityStrategy
    )
    
    # Test workflow executor directly
    from amosaic.search.workflow_executor import (
        StaticWorkflowExecutor,
        GreedyWorkflowExecutor,
        create_workflow_executor
    )
    
except ImportError as e:
    print(f"❌ Import failed: {e}")
    print("Make sure you're running from the project root directory")
    sys.exit(1)

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def test_backward_compatibility():
    """Test that existing strategies still work unchanged"""
    print("\n" + "=" * 70)
    print("🔄 TESTING BACKWARD COMPATIBILITY")
    print("=" * 70)
    
    try:
        # Load registry and component mapping
        print("Loading registry and component mapping...")
        registry = Registry.from_config("workload/brand_concierge/configs/registry_config.yaml")
        
        component_mapping = ComponentMapping(
            required_capabilities=["intent_classifier", "named_entity_recognition", "retrieval"],
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier",
                "named_entity_recognition": "named_entity_recognition", 
                "retrieval": "retrieval"
            }
        )
        
        # Test data
        test_set = [
            "I need casual jeans for everyday wear",
            "Looking for professional business attire",
            "Show me summer dresses under $100"
        ]
        
        task_prompt = "Fashion assistant for Gap brand"
        
        print("\n📊 Testing Original HybridSimilaritySearchStrategy...")
        
        # Test original strategy
        original_strategy = HybridSimilaritySearchStrategy()
        
        # Ensure it uses static execution by default
        assert hasattr(original_strategy, 'execution_mode')
        assert original_strategy.execution_mode == "static"
        print(f"✅ Default execution mode: {original_strategy.execution_mode}")
        
        # Test dry run execution
        configs, metrics = original_strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            budget=3,
            dry_run=True,
            target_brand="gap"
        )
        
        print(f"✅ Original strategy returned {len(configs)} configurations")
        print(f"✅ Search completed in {metrics.search_duration_seconds:.3f}s")
        print(f"✅ Strategy used: {metrics.strategy_used}")
        
        return True
        
    except Exception as e:
        print(f"❌ Backward compatibility test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_workflow_executors():
    """Test WorkflowExecutor abstraction directly"""
    print("\n" + "=" * 70)
    print("🔧 TESTING WORKFLOW EXECUTORS")
    print("=" * 70)
    
    try:
        # Load registry and component mapping
        registry = Registry.from_config("workload/brand_concierge/configs/registry_config.yaml")
        
        component_mapping = ComponentMapping(
            required_capabilities=["intent_classifier", "named_entity_recognition", "retrieval"],
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier",
                "named_entity_recognition": "named_entity_recognition", 
                "retrieval": "retrieval"
            }
        )
        
        # Test configuration
        components = {
            "intent_classifier": "generic_intent_classifier",
            "named_entity_recognition": "generic_cross_brand_ner",
            "retrieval": "s4_retriever"
        }
        
        initial_state = {"user_input": "I need casual jeans for work", "trace": []}
        task_prompt = "Fashion assistant for professional wear"
        
        print("\n🔧 Testing StaticWorkflowExecutor...")
        static_executor = create_workflow_executor("static", registry, component_mapping)
        assert isinstance(static_executor, StaticWorkflowExecutor)
        print("✅ StaticWorkflowExecutor created successfully")
        
        print("\n🚀 Testing GreedyWorkflowExecutor...")  
        greedy_executor = create_workflow_executor("greedy", registry, component_mapping)
        assert isinstance(greedy_executor, GreedyWorkflowExecutor)
        print("✅ GreedyWorkflowExecutor created successfully")
        
        # Test compatibility checker in greedy executor
        checker = greedy_executor.compatibility_checker
        intent_classifiers = checker.get_compatible_components("intent_classifier")
        print(f"✅ Found {len(intent_classifiers)} intent classifiers")
        
        ner_components = checker.get_compatible_components("named_entity_recognition", "generic_intent_classifier")
        print(f"✅ Found {len(ner_components)} NER components compatible with intent classifier")
        
        return True
        
    except Exception as e:
        print(f"❌ Workflow executor test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_greedy_strategies():
    """Test new greedy strategies"""
    print("\n" + "=" * 70)
    print("🚀 TESTING GREEDY STRATEGIES")
    print("=" * 70)
    
    try:
        # Load registry and component mapping
        registry = Registry.from_config("workload/brand_concierge/configs/registry_config.yaml")
        
        component_mapping = ComponentMapping(
            required_capabilities=["intent_classifier", "named_entity_recognition", "retrieval"],
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier",
                "named_entity_recognition": "named_entity_recognition", 
                "retrieval": "retrieval"
            }
        )
        
        # Test data
        test_set = [
            "I need casual jeans for everyday wear",
            "Looking for professional business attire"
        ]
        
        task_prompt = "Fashion assistant for Gap brand"
        
        print("\n🔍 Testing GreedyHybridSimilarityStrategy...")
        
        # Test greedy strategy
        greedy_strategy = GreedyHybridSimilarityStrategy()
        
        # Check execution mode
        assert hasattr(greedy_strategy, 'execution_mode')
        assert greedy_strategy.execution_mode == "greedy"
        print(f"✅ Execution mode: {greedy_strategy.execution_mode}")
        
        # Test dry run execution  
        configs, metrics = greedy_strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            budget=1,  # Only 1 config for greedy
            dry_run=True,
            target_brand="gap"
        )
        
        print(f"✅ Greedy strategy returned {len(configs)} configurations")
        print(f"✅ Search completed in {metrics.search_duration_seconds:.3f}s")
        print(f"✅ Strategy used: {metrics.strategy_used}")
        
        # Verify greedy config structure
        if configs:
            config = configs[0] 
            print(f"✅ Greedy config brand: {config.brand}")
            print(f"✅ Greedy config strategy: {config.search_strategy}")
            print(f"✅ Greedy config components: {config.components}")  # Should be empty for dynamic selection
        
        print("\n🎯 Testing GreedyImprovedHybridSimilarityStrategy...")
        
        # Test improved greedy strategy
        improved_greedy_strategy = GreedyImprovedHybridSimilarityStrategy()
        
        # Check execution mode
        assert improved_greedy_strategy.execution_mode == "greedy"
        print(f"✅ Execution mode: {improved_greedy_strategy.execution_mode}")
        
        # Test dry run execution
        configs2, metrics2 = improved_greedy_strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            budget=1,
            dry_run=True,
            target_brand="gap"
        )
        
        print(f"✅ Improved greedy strategy returned {len(configs2)} configurations")
        print(f"✅ Search completed in {metrics2.search_duration_seconds:.3f}s")
        print(f"✅ Strategy used: {metrics2.strategy_used}")
        
        return True
        
    except Exception as e:
        print(f"❌ Greedy strategies test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_configuration_evaluator_integration():
    """Test ConfigurationEvaluator with both static and greedy modes"""
    print("\n" + "=" * 70)
    print("🔬 TESTING CONFIGURATION EVALUATOR INTEGRATION")
    print("=" * 70)
    
    try:
        # Load registry and component mapping
        registry = Registry.from_config("workload/brand_concierge/configs/registry_config.yaml")
        
        component_mapping = ComponentMapping(
            required_capabilities=["intent_classifier"],  # Single component for faster testing
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier"
            }
        )
        
        evaluator = ConfigurationEvaluator(registry, component_mapping)
        
        # Test configuration
        from amosaic.search.core import AgentConfig
        test_config = AgentConfig(
            pipeline_type="manual",
            brand="gap",
            components={"intent_classifier": "generic_intent_classifier"}
        )
        
        test_set = ["I need casual jeans"]
        task_prompt = "Fashion assistant"
        
        print("\n📊 Testing STATIC execution mode...")
        start_time = time.time()
        static_result = evaluator.evaluate_configuration(
            test_config,
            test_set,
            task_prompt=task_prompt,
            execution_mode="static"
        )
        static_time = time.time() - start_time
        
        print(f"✅ Static evaluation completed in {static_time:.3f}s")
        print(f"✅ Static result keys: {list(static_result.__dict__.keys())}")
        
        print("\n🚀 Testing GREEDY execution mode...")
        start_time = time.time()
        greedy_result = evaluator.evaluate_configuration(
            test_config,
            test_set,
            task_prompt=task_prompt,
            execution_mode="greedy" 
        )
        greedy_time = time.time() - start_time
        
        print(f"✅ Greedy evaluation completed in {greedy_time:.3f}s")
        print(f"✅ Greedy result keys: {list(greedy_result.__dict__.keys())}")
        
        # Compare results
        print(f"\n📈 PERFORMANCE COMPARISON:")
        print(f"   Static execution: {static_time:.3f}s")
        print(f"   Greedy execution: {greedy_time:.3f}s")
        print(f"   Speed difference: {abs(static_time - greedy_time):.3f}s")
        
        return True
        
    except Exception as e:
        print(f"❌ ConfigurationEvaluator integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all Phase 2 integration tests"""
    print("Phase 2: Greedy Search Strategy Integration Tests")
    print("=" * 70)
    
    tests = [
        ("Backward Compatibility", test_backward_compatibility),
        ("Workflow Executors", test_workflow_executors), 
        ("Greedy Strategies", test_greedy_strategies),
        ("ConfigurationEvaluator Integration", test_configuration_evaluator_integration),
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
    print("📊 PHASE 2 INTEGRATION TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"   {test_name}: {status}")
    
    print(f"\n🎯 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        print("✅ Backward compatibility maintained")
        print("✅ Greedy strategies working")
        print("✅ Integration successful")
        print("✅ Phase 2 implementation complete!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} tests failed")
        print("Phase 2 needs additional work")
        return 1


if __name__ == "__main__":
    sys.exit(main())