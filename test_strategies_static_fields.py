#!/usr/bin/env python3
"""
Test script to validate that all search strategies work with only static fields.
This ensures fair comparison between strategies without dynamic field contamination.
"""

import sys
import os
import json
import time
from pathlib import Path
from typing import Dict, List, Any

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from amosaic import disable_monitoring
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class StrategyTester:
    """Test all search strategies with clean static-only registry"""

    STRATEGIES_TO_TEST = [
        "input_similarity",
        "enhanced_similarity",
        "exhaustive_search",
        "hybrid_similarity",
        "llm_agentsquare",
        "llm_dynamic_registry",
        "improved_hybrid_similarity",
    ]

    def __init__(self):
        print("🧪 Initializing Strategy Tester with Static Fields Only")

        # Disable monitoring for clean testing
        disable_monitoring()

        # Initialize components
        self._setup_components()
        self._setup_test_data()

    def _setup_components(self):
        """Setup components with clean static-only registry"""
        print("🔧 Loading registry with cleared dynamic fields...")

        # Load registry with cleared dynamic fields - this is the key change
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml",
            clear_dynamic=True,  # 🎯 Only static fields for fair comparison
        )

        print(f"✅ Registry loaded with {len(self.registry.components)} components")

        # Verify all components have only static fields
        dynamic_field_count = 0
        for comp in self.registry.components:
            dynamic_fields = comp.list_dynamic_fields()
            dynamic_field_count += len(dynamic_fields)
            if dynamic_fields:
                print(f"⚠️  Component {comp.id} has dynamic fields: {dynamic_fields}")

        if dynamic_field_count == 0:
            print("✅ All components have only static fields - fair comparison ensured")
        else:
            print(
                f"⚠️  Found {dynamic_field_count} total dynamic fields across components"
            )

        # Component mapping
        self.component_mapping = ComponentMapping(
            required_capabilities=[
                "intent_classifier",
                "named_entity_recognition",
                "retrieval",
            ],
            capability_to_role_mapping={
                "intent_classifier": "intent_classifier",
                "named_entity_recognition": "ner",
                "retrieval": "retriever",
            },
        )

        # Brand-specific utilities
        self.brand_mappings = BrandConciergeMappings()
        self.intent_mapper = BrandConciergeIntentMapper()
        self.product_extractor = BrandConciergeProductExtractor()
        self.component_selector = BrandConciergeComponentSelector()

    def _setup_test_data(self):
        """Setup minimal test data"""
        self.brand = "gap"
        self.task_prompt = (
            "Casual everyday clothing and family apparel assistant for Gap brand"
        )
        self.test_set = [
            "I'm looking for basic jeans in size 32",
            "What casual shirts do you have for work?",
            "Do you have kids clothing on sale?",
            "I need affordable everyday basics",
            "What's your size range for women's clothing?",
        ]

        # Minimal ground truth for testing
        self.ground_truth_data = [
            {"intent": "product_search", "items": ["jeans"]},
            {"intent": "product_search", "items": ["shirts"]},
            {"intent": "product_search", "items": ["kids_clothing"]},
            {"intent": "product_search", "items": ["basics"]},
            {"intent": "size_inquiry", "items": ["women_clothing"]},
        ]

    def test_strategy(self, strategy_id: str) -> Dict[str, Any]:
        """Test a single strategy"""
        print(f"\n{'='*60}")
        print(f"🎯 TESTING STRATEGY: {strategy_id}")
        print(f"{'='*60}")

        start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            # Execute search in dry run mode for quick testing
            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=5,  # Small budget for quick testing
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,
                dry_run=True,  # 🧪 Dry run for quick validation
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            duration = time.time() - start_time

            # Validate results
            success = True
            issues = []

            if not configs:
                success = False
                issues.append("No configurations generated")

            # Check that all configs have required fields
            for i, config in enumerate(configs):
                if not config.components:
                    success = False
                    issues.append(f"Config {i} missing components")
                if not config.pipeline_type:
                    success = False
                    issues.append(f"Config {i} missing pipeline_type")
                if (
                    not hasattr(config, "workflow_vertex_mapping")
                    or not config.workflow_vertex_mapping
                ):
                    success = False
                    issues.append(f"Config {i} missing workflow mapping")

            result = {
                "strategy_id": strategy_id,
                "success": success,
                "duration": duration,
                "configs_generated": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "strategy_used": metrics.strategy_used,
                "issues": issues,
                "configs": [
                    {
                        "pipeline_type": c.pipeline_type,
                        "brand": c.brand,
                        "components": c.components,
                        "similarity_score": getattr(c, "similarity_score", None),
                    }
                    for c in configs[:3]  # Show first 3 configs
                ],
            }

            if success:
                print(f"✅ {strategy_id}: PASSED")
                print(f"   Generated {len(configs)} configurations in {duration:.2f}s")
                print(f"   Evaluations: {metrics.total_configurations_tried}")
                print(f"   Strategy used: {metrics.strategy_used}")
                if (
                    configs
                    and hasattr(configs[0], "similarity_score")
                    and configs[0].similarity_score
                ):
                    print(f"   Best similarity: {configs[0].similarity_score:.3f}")
            else:
                print(f"❌ {strategy_id}: FAILED")
                for issue in issues:
                    print(f"   • {issue}")

            return result

        except Exception as e:
            duration = time.time() - start_time
            print(f"❌ {strategy_id}: FAILED with exception")
            print(f"   Error: {str(e)}")
            import traceback

            print(f"   Traceback: {traceback.format_exc()}")

            return {
                "strategy_id": strategy_id,
                "success": False,
                "duration": duration,
                "error": str(e),
                "traceback": traceback.format_exc(),
            }

    def run_all_tests(self) -> Dict[str, Any]:
        """Run tests for all strategies"""
        print("🚀 STARTING STRATEGY VALIDATION WITH STATIC FIELDS ONLY")
        print("=" * 70)

        suite_start_time = time.time()
        results = {}

        for strategy_id in self.STRATEGIES_TO_TEST:
            results[strategy_id] = self.test_strategy(strategy_id)

        suite_duration = time.time() - suite_start_time

        # Generate summary
        successful = [s for s, r in results.items() if r["success"]]
        failed = [s for s, r in results.items() if not r["success"]]

        summary = {
            "total_strategies": len(self.STRATEGIES_TO_TEST),
            "successful": len(successful),
            "failed": len(failed),
            "success_rate": len(successful) / len(self.STRATEGIES_TO_TEST),
            "total_duration": suite_duration,
            "successful_strategies": successful,
            "failed_strategies": failed,
            "detailed_results": results,
        }

        # Print summary
        print(f"\n{'='*70}")
        print("📊 STRATEGY VALIDATION SUMMARY")
        print(f"{'='*70}")
        print(f"✅ Successful: {len(successful)}/{len(self.STRATEGIES_TO_TEST)}")
        print(f"❌ Failed: {len(failed)}/{len(self.STRATEGIES_TO_TEST)}")
        print(f"📈 Success Rate: {summary['success_rate']*100:.1f}%")
        print(f"⏱️  Total Duration: {suite_duration:.2f}s")

        if successful:
            print(f"\n🎉 SUCCESSFUL STRATEGIES:")
            for strategy in successful:
                result = results[strategy]
                print(
                    f"   • {strategy}: {result['configs_generated']} configs in {result['duration']:.2f}s"
                )

        if failed:
            print(f"\n⚠️  FAILED STRATEGIES:")
            for strategy in failed:
                result = results[strategy]
                if "error" in result:
                    print(f"   • {strategy}: {result['error']}")
                else:
                    print(f"   • {strategy}: {', '.join(result['issues'])}")

        # Save results
        output_file = "strategy_validation_results.json"
        with open(output_file, "w") as f:
            json.dump(summary, f, indent=2, default=str)
        print(f"\n📁 Detailed results saved to: {output_file}")

        return summary


def main():
    """Main test execution"""
    tester = StrategyTester()
    summary = tester.run_all_tests()

    # Return appropriate exit code
    if summary["success_rate"] == 1.0:
        print("\n🎉 ALL STRATEGIES PASSED - Ready for production!")
        return 0
    else:
        print(
            f"\n⚠️  {summary['failed']} STRATEGIES FAILED - Review issues before proceeding"
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
