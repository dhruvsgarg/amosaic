# Fix ground test set retrieval issue
_Exported on 14/08/2025 at 10:18:40 GMT+5:30 from Cursor (1.4.3)_

---

**User**

I ran the run_full_test_suite.py in the test mode. but i see that it is not retrieving the ground test set from the datasets/test_sets conversations with labeled ground truth of intent and products. It needs to be fixed. 

---

**Cursor**

```python
ground_truth_file = Path("workload/brand_concierge/ground_truth") / f"{self.brand.lower()}_test_ground_truth.json"
```

I can see from the logs that the ground truth data isn't being loaded properly - the evaluation shows "10 results vs 0 ground truth" which explains why all metrics are 0.000. Let me explore the codebase to understand the current structure and fix the ground truth loading.

```python
   ground_truth_file = Path("workload/brand_concierge/ground_truth") / f"{self.brand.lower()}_test_ground_truth.json"
```

```python
   test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
   test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))
```

```json
{
  "test_cases": [
    {
      "conversation_snippet": [
        {
          "speaker": "user",
          "message": "..."
        },
        ...
      ],
      "ground_truth_intent": "AVAILABILITY",
      "ground_truth_items": ["product1", "product2", ...]
    },
    ...
  ]
}
```

Now I understand the issue! The `run_full_search_suite.py` is trying to load ground truth from the wrong location. The actual test datasets with ground truth are stored in `workload/brand_concierge/datasets/test_sets/` in JSON files with conversation snippets and ground truth data.

I can see that other files like `onboard_new_brand.py` have the correct implementation. Let me fix the `run_full_search_suite.py` to use the proper dataset loading:

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "strategy_0": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "strategy_1a": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "strategy_1": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "strategy_2": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()
        
        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)
        
        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}")
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = (
                    "Casual everyday clothing and family apparel assistant for Gap brand"
                )
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]
            
            print(f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases")
            self.ground_truth_data = None
        
        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics"""
        ground_truth_file = Path("workload/brand_concierge/ground_truth") / f"{self.brand.lower()}_test_ground_truth.json"
        
        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, 'r') as f:
                    raw_ground_truth = json.load(f)
                
                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {
                        "intent": entry["intent"],
                        "items": entry["items"]
                    }
                    for entry in raw_ground_truth
                ]
                
                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries")
                    print("   This may cause evaluation issues - consider updating ground truth file")
                else:
                    print(f"✅ Loaded ground truth data: {len(self.ground_truth_data)} test cases")
                    
            except Exception as e:
                print(f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}")
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["strategy_1a", "strategy_1"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_0":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_2":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["strategy_1a", "strategy_1", "strategy_2", "strategy_0"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "strategy_0": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "strategy_1a": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "strategy_1": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "strategy_2": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()
        
        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)
        
        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}")
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = (
                    "Casual everyday clothing and family apparel assistant for Gap brand"
                )
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]
            
            print(f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases")
            self.ground_truth_data = None
        
        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_brand_test_data(self, brand: str, test_size: int = 10):
        """Load test data from brand's test set JSON file"""
        test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
        test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

        if not test_files:
            return None, None

        try:
            with open(test_files[0], "r") as f:
                data = json.load(f)

            # Use larger test size in test mode, smaller in full mode
            max_test_size = test_size if not self.test_mode else min(test_size, 50)
            test_cases = data.get("test_cases", [])[:max_test_size]

            test_set = []
            ground_truth_data = []

            for case in test_cases:
                conversation_text = " ".join(
                    [
                        msg["message"]
                        for msg in case["conversation_snippet"]
                        if msg["speaker"] == "user"
                    ]
                )
                test_set.append(conversation_text)
                ground_truth_data.append(
                    {
                        "intent": case["ground_truth_intent"],
                        "items": case["ground_truth_items"],
                    }
                )

            return test_set, ground_truth_data

        except Exception as e:
            print(f"⚠️  Failed to load test data for {brand}: {e}")
            return None, None

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics (fallback method)"""
        # If ground truth was already loaded from dataset, skip this
        if hasattr(self, 'ground_truth_data') and self.ground_truth_data is not None:
            return
            
        ground_truth_file = Path("workload/brand_concierge/ground_truth") / f"{self.brand.lower()}_test_ground_truth.json"
        
        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, 'r') as f:
                    raw_ground_truth = json.load(f)
                
                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {
                        "intent": entry["intent"],
                        "items": entry["items"]
                    }
                    for entry in raw_ground_truth
                ]
                
                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries")
                    print("   This may cause evaluation issues - consider updating ground truth file")
                else:
                    print(f"✅ Loaded ground truth data from fallback file: {len(self.ground_truth_data)} test cases")
                    
            except Exception as e:
                print(f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}")
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["strategy_1a", "strategy_1"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_0":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_2":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["strategy_1a", "strategy_1", "strategy_2", "strategy_0"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "strategy_0": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "strategy_1a": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "strategy_1": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "strategy_2": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()
        
        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)
        
        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}")
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = (
                    "Casual everyday clothing and family apparel assistant for Gap brand"
                )
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]
            
            print(f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases")
            self.ground_truth_data = None
        
        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_brand_test_data(self, brand: str, test_size: int = None):
        """Load test data from brand's test set JSON file"""
        test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
        test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

        if not test_files:
            return None, None

        try:
            with open(test_files[0], "r") as f:
                data = json.load(f)

            # Set appropriate test size based on mode
            if test_size is None:
                max_test_size = 10 if self.test_mode else 50  # Small in test mode, larger in full mode
            else:
                max_test_size = test_size
                
            test_cases = data.get("test_cases", [])[:max_test_size]

            test_set = []
            ground_truth_data = []

            for case in test_cases:
                conversation_text = " ".join(
                    [
                        msg["message"]
                        for msg in case["conversation_snippet"]
                        if msg["speaker"] == "user"
                    ]
                )
                test_set.append(conversation_text)
                ground_truth_data.append(
                    {
                        "intent": case["ground_truth_intent"],
                        "items": case["ground_truth_items"],
                    }
                )

            return test_set, ground_truth_data

        except Exception as e:
            print(f"⚠️  Failed to load test data for {brand}: {e}")
            return None, None

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics (fallback method)"""
        # If ground truth was already loaded from dataset, skip this
        if hasattr(self, 'ground_truth_data') and self.ground_truth_data is not None:
            return
            
        ground_truth_file = Path("workload/brand_concierge/ground_truth") / f"{self.brand.lower()}_test_ground_truth.json"
        
        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, 'r') as f:
                    raw_ground_truth = json.load(f)
                
                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {
                        "intent": entry["intent"],
                        "items": entry["items"]
                    }
                    for entry in raw_ground_truth
                ]
                
                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries")
                    print("   This may cause evaluation issues - consider updating ground truth file")
                else:
                    print(f"✅ Loaded ground truth data from fallback file: {len(self.ground_truth_data)} test cases")
                    
            except Exception as e:
                print(f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}")
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["strategy_1a", "strategy_1"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_0":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_2":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["strategy_1a", "strategy_1", "strategy_2", "strategy_0"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

Now let me test the fix by running the script to see if it properly loads the ground truth data:

---

**User**

You can use conda activate agmo which has all the required dependencies

---

**Cursor**

Perfect! Let me activate the conda environment and test the fixed ground truth loading:

Perfect! 🎉 The fix worked successfully. I can see from the output that:

**✅ Ground Truth Loading Fixed:**
- The script now properly loads: `"✅ Loaded 10 test cases from dataset for gap"`
- It's reading from the correct location: `workload/brand_concierge/datasets/test_sets/gap_retrieval_testset_*.json`

**✅ All Dry Run Tests Passed:**
- Exhaustive Search: Generated 8 configurations 
- Input Semantic Similarity: Generated 1 configuration
- Enhanced Similarity Search: Generated 2 configurations  
- Hybrid Similarity Search: Generated 5 configurations

## What I Fixed:

1. **Corrected Data Source**: Changed from looking in `workload/brand_concierge/ground_truth/` to the actual dataset files in `workload/brand_concierge/datasets/test_sets/`

2. **Proper Data Extraction**: Added `_load_brand_test_data()` method that:
   - Loads the JSON test dataset file
   - Extracts conversation snippets as test inputs
   - Extracts ground truth intent and items for each test case
   - Returns both test set and ground truth data in the correct format

3. **Fallback Support**: Kept the original fallback mechanism for cases where dataset files aren't available

4. **Test Mode Sizing**: Set appropriate test sizes (10 for test mode, 50 for full mode)

## Next Steps:

Now when you run the full test suite (without `--dry-run-only`), the evaluation metrics should show proper values instead of all zeros because the system has the ground truth data to compare against. The evaluator will be able to calculate:

- Precision, Recall, F1-Score
- Intent Accuracy  
- Exact Match Ratio
- Jaccard Similarity

You can test this by running:
```bash
conda activate agmo && python run_full_search_suite.py --brand gap --test-mode
```

The ground truth integration is now working correctly! 🚀

```shellscript
conda activate agmo && python run_full_search_suite.py --brand gap --test-mode
```

---

**User**

I want the strategy names to be more meaningful and not just strategy_1, 1a, 2 etc. Update the naming across all relevant files for better interpretability

---

**Cursor**

I'll update the strategy names to be more meaningful and descriptive. Based on the code, here are the better names for each strategy:

- `strategy_0` → `exhaustive_search` (systematic evaluation of all combinations)
- `strategy_1a` → `input_similarity` (pure input distribution comparison) 
- `strategy_1` → `enhanced_similarity` (multi-factor similarity with top 2 brands)
- `strategy_2` → `hybrid_similarity` (similarity-guided comprehensive search)

Let me update all the relevant files:

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "exhaustive_search": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "input_similarity": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "enhanced_similarity": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "hybrid_similarity": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()

        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)

        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(
                f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}"
            )
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = "Casual everyday clothing and family apparel assistant for Gap brand"
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]

            print(
                f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases"
            )
            self.ground_truth_data = None

        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_brand_test_data(self, brand: str, test_size: int = None):
        """Load test data from brand's test set JSON file"""
        test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
        test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

        if not test_files:
            return None, None

        try:
            with open(test_files[0], "r") as f:
                data = json.load(f)

            # Set appropriate test size based on mode
            if test_size is None:
                max_test_size = (
                    10 if self.test_mode else 50
                )  # Small in test mode, larger in full mode
            else:
                max_test_size = test_size

            test_cases = data.get("test_cases", [])[:max_test_size]

            test_set = []
            ground_truth_data = []

            for case in test_cases:
                conversation_text = " ".join(
                    [
                        msg["message"]
                        for msg in case["conversation_snippet"]
                        if msg["speaker"] == "user"
                    ]
                )
                test_set.append(conversation_text)
                ground_truth_data.append(
                    {
                        "intent": case["ground_truth_intent"],
                        "items": case["ground_truth_items"],
                    }
                )

            return test_set, ground_truth_data

        except Exception as e:
            print(f"⚠️  Failed to load test data for {brand}: {e}")
            return None, None

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics (fallback method)"""
        # If ground truth was already loaded from dataset, skip this
        if hasattr(self, "ground_truth_data") and self.ground_truth_data is not None:
            return

        ground_truth_file = (
            Path("workload/brand_concierge/ground_truth")
            / f"{self.brand.lower()}_test_ground_truth.json"
        )

        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, "r") as f:
                    raw_ground_truth = json.load(f)

                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {"intent": entry["intent"], "items": entry["items"]}
                    for entry in raw_ground_truth
                ]

                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(
                        f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries"
                    )
                    print(
                        "   This may cause evaluation issues - consider updating ground truth file"
                    )
                else:
                    print(
                        f"✅ Loaded ground truth data from fallback file: {len(self.ground_truth_data)} test cases"
                    )

            except Exception as e:
                print(
                    f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}"
                )
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["strategy_1a", "strategy_1"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_0":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "strategy_2":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["strategy_1a", "strategy_1", "strategy_2", "strategy_0"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "exhaustive_search": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "input_similarity": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "enhanced_similarity": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "hybrid_similarity": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()

        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)

        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(
                f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}"
            )
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = "Casual everyday clothing and family apparel assistant for Gap brand"
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]

            print(
                f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases"
            )
            self.ground_truth_data = None

        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_brand_test_data(self, brand: str, test_size: int = None):
        """Load test data from brand's test set JSON file"""
        test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
        test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

        if not test_files:
            return None, None

        try:
            with open(test_files[0], "r") as f:
                data = json.load(f)

            # Set appropriate test size based on mode
            if test_size is None:
                max_test_size = (
                    10 if self.test_mode else 50
                )  # Small in test mode, larger in full mode
            else:
                max_test_size = test_size

            test_cases = data.get("test_cases", [])[:max_test_size]

            test_set = []
            ground_truth_data = []

            for case in test_cases:
                conversation_text = " ".join(
                    [
                        msg["message"]
                        for msg in case["conversation_snippet"]
                        if msg["speaker"] == "user"
                    ]
                )
                test_set.append(conversation_text)
                ground_truth_data.append(
                    {
                        "intent": case["ground_truth_intent"],
                        "items": case["ground_truth_items"],
                    }
                )

            return test_set, ground_truth_data

        except Exception as e:
            print(f"⚠️  Failed to load test data for {brand}: {e}")
            return None, None

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics (fallback method)"""
        # If ground truth was already loaded from dataset, skip this
        if hasattr(self, "ground_truth_data") and self.ground_truth_data is not None:
            return

        ground_truth_file = (
            Path("workload/brand_concierge/ground_truth")
            / f"{self.brand.lower()}_test_ground_truth.json"
        )

        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, "r") as f:
                    raw_ground_truth = json.load(f)

                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {"intent": entry["intent"], "items": entry["items"]}
                    for entry in raw_ground_truth
                ]

                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(
                        f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries"
                    )
                    print(
                        "   This may cause evaluation issues - consider updating ground truth file"
                    )
                else:
                    print(
                        f"✅ Loaded ground truth data from fallback file: {len(self.ground_truth_data)} test cases"
                    )

            except Exception as e:
                print(
                    f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}"
                )
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["input_similarity", "enhanced_similarity"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "exhaustive_search":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "hybrid_similarity":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["strategy_1a", "strategy_1", "strategy_2", "strategy_0"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

```python
#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump

from amosaic.registry import Registry
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


class FullSearchSuiteRunner:
    """Sequential runner for all search strategies with comprehensive logging"""

    STRATEGY_CONFIGS = {
        "exhaustive_search": {
            "name": "Exhaustive Search",
            "description": "Systematic evaluation of all possible combinations",
            "budget": None,  # Will use all 64 configs
            "test_budget": 8,  # Small test: evaluate 8 random combinations
            "expected_evaluations": 64,
            "test_expected_evaluations": 8,
            "focus": "Complete exploration",
        },
        "input_similarity": {
            "name": "Input Semantic Similarity",
            "description": "Pure input distribution comparison",
            "budget": None,  # Single best match
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Input pattern matching",
        },
        "enhanced_similarity": {
            "name": "Enhanced Similarity Search",
            "description": "Multi-factor similarity (top 2 brands)",
            "budget": None,  # Will generate 2 configs
            "test_budget": None,  # Cannot reduce - always 2 configs
            "expected_evaluations": 2,
            "test_expected_evaluations": 2,
            "focus": "Balanced multi-factor similarity",
        },
        "hybrid_similarity": {
            "name": "Hybrid Similarity Search",
            "description": "Similarity-guided comprehensive search",
            "budget": 20,  # Top 20 most similar configs
            "test_budget": 5,  # Small test: top 5 most similar configs
            "expected_evaluations": 20,
            "test_expected_evaluations": 5,
            "focus": "Smart similarity ranking",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "search_results",
        test_mode: bool = False,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        self.session_dir = (
            self.output_dir / f"{brand}_suite{mode_suffix}_{self.timestamp}"
        )
        self.session_dir.mkdir(exist_ok=True)

        # Initialize components
        self._initialize_components()

        # Results storage
        self.results = {}
        self.execution_log = []

    def _initialize_components(self):
        """Initialize all required components"""
        print("🔧 Initializing components...")

        # Load registry
        self.registry = Registry.from_config(
            "workload/brand_concierge/configs/registry_config.yaml"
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

        # Define brand-specific test data
        self._setup_brand_data()

        # Load ground truth data for evaluation
        self._load_ground_truth_data()

        print("✅ Components initialized successfully")

    def _setup_brand_data(self):
        """Setup brand-specific test data"""
        # Try to load from actual datasets first
        test_set, ground_truth_data = self._load_brand_test_data(self.brand)

        if test_set and ground_truth_data:
            self.test_set = test_set
            self.ground_truth_data = ground_truth_data
            print(
                f"✅ Loaded {len(self.test_set)} test cases from dataset for {self.brand}"
            )
        else:
            # Fallback to hardcoded data if dataset not found
            if self.brand.lower() == "gap":
                self.task_prompt = "Casual everyday clothing and family apparel assistant for Gap brand"
                self.test_set = [
                    "I'm looking for basic jeans in size 32",
                    "What casual shirts do you have for work?",
                    "Do you have kids clothing on sale?",
                    "I need affordable everyday basics",
                    "What's your size range for women's clothing?",
                    "Show me comfortable jeans for daily wear",
                    "I want simple t-shirts that are good quality",
                    "Do you have casual dress pants for office?",
                    "What basics should I get for my wardrobe?",
                    "I need clothes that are versatile and practical",
                ]
            else:
                # Default test data for other brands
                self.task_prompt = (
                    f"Fashion and apparel assistant for {self.brand.title()} brand"
                )
                self.test_set = [
                    f"I'm looking for {self.brand} products",
                    f"What does {self.brand} offer for casual wear?",
                    f"Show me {self.brand} bestsellers",
                    f"I need {self.brand} recommendations",
                    f"What's new from {self.brand}?",
                ]

            print(
                f"⚠️  Using fallback test data for {self.brand} - {len(self.test_set)} test cases"
            )
            self.ground_truth_data = None

        # Set task prompt based on brand
        if self.brand.lower() == "gap":
            self.task_prompt = (
                "Casual everyday clothing and family apparel assistant for Gap brand"
            )
        else:
            self.task_prompt = (
                f"Fashion and apparel assistant for {self.brand.title()} brand"
            )

    def _load_brand_test_data(self, brand: str, test_size: int = None):
        """Load test data from brand's test set JSON file"""
        test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
        test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

        if not test_files:
            return None, None

        try:
            with open(test_files[0], "r") as f:
                data = json.load(f)

            # Set appropriate test size based on mode
            if test_size is None:
                max_test_size = (
                    10 if self.test_mode else 50
                )  # Small in test mode, larger in full mode
            else:
                max_test_size = test_size

            test_cases = data.get("test_cases", [])[:max_test_size]

            test_set = []
            ground_truth_data = []

            for case in test_cases:
                conversation_text = " ".join(
                    [
                        msg["message"]
                        for msg in case["conversation_snippet"]
                        if msg["speaker"] == "user"
                    ]
                )
                test_set.append(conversation_text)
                ground_truth_data.append(
                    {
                        "intent": case["ground_truth_intent"],
                        "items": case["ground_truth_items"],
                    }
                )

            return test_set, ground_truth_data

        except Exception as e:
            print(f"⚠️  Failed to load test data for {brand}: {e}")
            return None, None

    def _load_ground_truth_data(self):
        """Load ground truth data for evaluation metrics (fallback method)"""
        # If ground truth was already loaded from dataset, skip this
        if hasattr(self, "ground_truth_data") and self.ground_truth_data is not None:
            return

        ground_truth_file = (
            Path("workload/brand_concierge/ground_truth")
            / f"{self.brand.lower()}_test_ground_truth.json"
        )

        if ground_truth_file.exists():
            try:
                with open(ground_truth_file, "r") as f:
                    raw_ground_truth = json.load(f)

                # Convert to the format expected by the evaluator
                # The evaluator expects: [{"intent": "...", "items": [...]}, ...]
                # but doesn't need test_input since test_set is provided separately
                self.ground_truth_data = [
                    {"intent": entry["intent"], "items": entry["items"]}
                    for entry in raw_ground_truth
                ]

                # Validate ground truth matches test set length
                if len(self.ground_truth_data) != len(self.test_set):
                    print(
                        f"⚠️  Warning: Ground truth has {len(self.ground_truth_data)} entries but test set has {len(self.test_set)} entries"
                    )
                    print(
                        "   This may cause evaluation issues - consider updating ground truth file"
                    )
                else:
                    print(
                        f"✅ Loaded ground truth data from fallback file: {len(self.ground_truth_data)} test cases"
                    )

            except Exception as e:
                print(
                    f"⚠️  Failed to load ground truth data from {ground_truth_file}: {e}"
                )
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None
        else:
            print(f"⚠️  No ground truth file found at {ground_truth_file}")
            print("   Evaluation metrics will show 0 values without ground truth")
            self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                configs, metrics = search_agent_config(
                    task_prompt=self.task_prompt,
                    test_set=self.test_set,
                    registry=self.registry,
                    component_mapping=self.component_mapping,
                    search_strategy=strategy_id,
                    budget=budget,
                    constraints={
                        "max_latency_ms": 10000,
                        "max_cost_per_run_usd": 1.0,
                        "min_f1_score": 0.01,
                    },
                    ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                    dry_run=True,  # DRY RUN MODE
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
                strategy_config = config  # Save reference to strategy config
                expected_count = (
                    expected_evals  # Use the expected evaluations for current mode
                )
                actual_count = len(configs)

                success = True
                issues = []

                # Check configuration count (allow some flexibility for similarity strategies)
                if strategy_id in ["input_similarity", "enhanced_similarity"]:
                    # These depend on similarity matching, so exact count may vary
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "exhaustive_search":
                    # Should generate all combinations or budget limit
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")
                elif strategy_id == "hybrid_similarity":
                    # Should respect budget
                    if actual_count == 0:
                        success = False
                        issues.append(f"No configurations generated")

                # Check that all configs have required fields
                for i, agent_config in enumerate(configs):
                    if not agent_config.components:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        success = False
                        issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_used,
                    },
                }

                if success:
                    print(f"✅ {strategy_config['name']}: PASSED")
                    print(
                        f"   Generated {actual_count} configurations in {duration:.2f}s"
                    )
                    print(
                        f"   Metrics: {metrics.total_configurations_tried} evaluations"
                    )
                else:
                    print(f"❌ {strategy_config['name']}: FAILED")
                    for issue in issues:
                        print(f"   • {issue}")
                    all_passed = False

            except Exception as e:
                strategy_config = config  # Save reference in exception handler too
                print(f"❌ {strategy_config['name']}: FAILED with exception")
                print(f"   Error: {str(e)}")
                dry_run_results[strategy_id] = {"success": False, "error": str(e)}
                all_passed = False

        # Save dry run results
        dry_run_file = self.session_dir / "dry_run_results.json"
        with open(dry_run_file, "w") as f:
            safe_json_dump(
                {
                    "timestamp": self.timestamp,
                    "brand": self.brand,
                    "overall_success": all_passed,
                    "strategy_results": dry_run_results,
                },
                f,
                indent=2,
            )

        print(f"\n📁 Dry run results saved to: {dry_run_file}")

        if all_passed:
            print("\n🎉 ALL DRY RUN TESTS PASSED - Ready for full execution!")
        else:
            print(
                "\n⚠️  SOME DRY RUN TESTS FAILED - Review issues before full execution"
            )

        return all_passed

    def run_full_suite(self, dry_run_only: bool = False) -> Dict[str, Any]:
        """Run complete search suite across all strategies"""
        mode_title = (
            "🧪 TEST MODE SEARCH SUITE"
            if self.test_mode
            else "🚀 FULL SEARCH SUITE EXECUTION"
        )
        print("\n" + "=" * 80)
        print(f"{mode_title} - Brand: {self.brand.upper()}")
        if self.test_mode:
            print("⚡ Running reduced configurations for quick verification")
        print(f"📁 Results will be saved to: {self.session_dir}")
        print("=" * 80)

        # Run dry run test first
        if not self.run_dry_run_test():
            if not dry_run_only:
                response = input(
                    "\nDry run tests failed. Continue with full execution? (y/N): "
                )
                if response.lower() != "y":
                    print("Aborting full execution due to dry run failures.")
                    return {"status": "aborted", "reason": "dry_run_failures"}

        if dry_run_only:
            print("\n✅ Dry run only mode - stopping here")
            return {"status": "dry_run_complete"}

        suite_start_time = time.time()

        # Execute each strategy sequentially
        for strategy_id, config in self.STRATEGY_CONFIGS.items():
            self._execute_single_strategy(strategy_id, config)

        suite_duration = time.time() - suite_start_time

        # Generate comprehensive summary
        summary = self._generate_suite_summary(suite_duration)

        # Save final results
        self._save_final_results(summary)

        return summary

    def _execute_single_strategy(self, strategy_id: str, config: Dict[str, Any]):
        """Execute a single search strategy"""
        # Select budget based on test mode
        if self.test_mode:
            budget = config["test_budget"]
            expected_evals = config["test_expected_evaluations"]
            mode_indicator = "🧪 TEST MODE"
        else:
            budget = config["budget"]
            expected_evals = config["expected_evaluations"]
            mode_indicator = "🔥 FULL MODE"

        print(f"\n{'='*60}")
        print(f"🎯 EXECUTING: {config['name']} ({strategy_id}) - {mode_indicator}")
        print(f"📋 {config['description']}")
        print(f"🎪 Focus: {config['focus']}")
        if budget:
            print(f"💰 Budget: {budget} evaluations (expected: ~{expected_evals})")
        else:
            print(f"💰 Budget: Unlimited (expected: ~{expected_evals} evaluations)")
        print("=" * 60)

        strategy_start_time = time.time()

        try:
            # Create strategy-specific progress tracker
            progress_tracker = BrandConciergeProgressTracker()

            configs, metrics = search_agent_config(
                task_prompt=self.task_prompt,
                test_set=self.test_set,
                registry=self.registry,
                component_mapping=self.component_mapping,
                search_strategy=strategy_id,
                budget=budget,
                constraints={
                    "max_latency_ms": 10000,
                    "max_cost_per_run_usd": 1.0,
                    "min_f1_score": 0.01,
                },
                ground_truth_data=self.ground_truth_data,  # 🎯 GROUND TRUTH FOR EVALUATION
                dry_run=False,  # 🔥 FULL EXECUTION
                target_brand=self.brand,
                # Brand-specific interfaces
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                component_selector=self.component_selector,
                progress_tracker=progress_tracker,
                configuration_templates=self.brand_mappings,
                heuristic_rules=self.brand_mappings.HEURISTIC_RULES,
            )

            strategy_duration = time.time() - strategy_start_time

            # Store results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "focus": config["focus"],
                "budget": config["budget"],
                "success": True,
                "duration_seconds": strategy_duration,
                "configurations": configs,
                "metrics": metrics,
                "timestamp": datetime.now().isoformat(),
            }

            # Log execution details
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "configs_found": len(configs),
                "total_evaluations": metrics.total_configurations_tried,
                "best_f1_score": (
                    max((c.f1_score or 0) for c in configs) if configs else 0
                ),
                "success": True,
            }
            self.execution_log.append(log_entry)

            # Print results
            print(f"\n✅ {config['name']} COMPLETED")
            print(f"⏱️  Duration: {strategy_duration:.2f} seconds")
            print(f"📊 Configurations found: {len(configs)}")
            print(f"🔍 Total evaluations: {metrics.total_configurations_tried}")
            print(f"🎯 Strategy used: {metrics.strategy_used}")

            if configs:
                best_config = configs[0]  # Already sorted by performance
                print(f"🏆 Best F1-score: {best_config.f1_score:.3f}")
                print(f"⚡ Best latency: {best_config.latency_s:.2f}s")
                print(f"💰 Best cost: ${best_config.avg_cost_usd_per_workflow:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score
                ):
                    print(f"📈 Similarity score: {best_config.similarity_score:.3f}")

            # Save individual strategy results
            strategy_file = self.session_dir / f"{strategy_id}_results.json"
            self._save_strategy_results(strategy_id, strategy_file)
            print(f"📁 Results saved to: {strategy_file}")

        except Exception as e:
            strategy_duration = time.time() - strategy_start_time

            print(f"\n❌ {config['name']} FAILED")
            print(f"⚠️  Error: {str(e)}")
            print(f"⏱️  Duration before failure: {strategy_duration:.2f} seconds")

            # Store failure results
            self.results[strategy_id] = {
                "strategy_name": config["name"],
                "description": config["description"],
                "success": False,
                "duration_seconds": strategy_duration,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

            # Log failure
            log_entry = {
                "strategy_id": strategy_id,
                "strategy_name": config["name"],
                "start_time": strategy_start_time,
                "duration": strategy_duration,
                "success": False,
                "error": str(e),
            }
            self.execution_log.append(log_entry)

    def _save_strategy_results(self, strategy_id: str, file_path: Path):
        """Save individual strategy results to JSON"""
        result = self.results[strategy_id]

        # Prepare serializable data
        serializable_result = {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "description": result["description"],
            "focus": result.get("focus"),
            "budget": result.get("budget"),
            "success": result["success"],
            "duration_seconds": result["duration_seconds"],
            "timestamp": result["timestamp"],
            "brand": self.brand,
            "task_prompt": self.task_prompt,
            "test_set": self.test_set,
        }

        if result["success"]:
            configs = result["configurations"]
            metrics = result["metrics"]

            serializable_result.update(
                {
                    "summary": {
                        "total_configurations": len(configs),
                        "total_evaluations": metrics.total_configurations_tried,
                        "best_f1_score": (
                            max((c.f1_score or 0) for c in configs) if configs else 0
                        ),
                        "search_duration": metrics.search_duration_seconds,
                        "strategy_used": metrics.strategy_used,
                    },
                    "configurations": [self._serialize_config(c) for c in configs],
                    "metrics": self._serialize_metrics(metrics),
                }
            )
        else:
            serializable_result["error"] = result["error"]

        with open(file_path, "w") as f:
            safe_json_dump(serializable_result, f, indent=2)

    def _serialize_config(self, config) -> Dict[str, Any]:
        """Convert AgentConfig to serializable dictionary"""
        return {
            "pipeline_type": config.pipeline_type,
            "brand": config.brand,
            "components": config.components,
            "performance": {
                "f1_score": config.f1_score,
                "precision": config.precision,
                "recall": config.recall,
                "exact_match_ratio": config.exact_match_ratio,
                "jaccard_similarity": config.jaccard_similarity,
                "intent_accuracy": config.intent_accuracy,
                "latency_s": config.latency_s,
                "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                "total_test_cases": config.total_test_cases,
            },
            "similarity_score": getattr(config, "similarity_score", None),
            "workflow_vertex_mapping": getattr(config, "workflow_vertex_mapping", None),
            "component_metrics": getattr(config, "component_metrics", None),
        }

    def _serialize_metrics(self, metrics) -> Dict[str, Any]:
        """Convert SearchMetrics to serializable dictionary"""
        return {
            "strategy_used": metrics.strategy_used,
            "total_configurations_tried": metrics.total_configurations_tried,
            "total_possible_combinations": metrics.total_possible_combinations,
            "best_accuracy": metrics.best_accuracy,
            "best_config_index": metrics.best_config_index,
            "search_duration_seconds": metrics.search_duration_seconds,
            "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
            "component_usage_stats": metrics.component_usage_stats,
        }

    def _generate_suite_summary(self, suite_duration: float) -> Dict[str, Any]:
        """Generate comprehensive suite summary"""
        successful_strategies = [k for k, v in self.results.items() if v["success"]]
        failed_strategies = [k for k, v in self.results.items() if not v["success"]]

        # Collect best configurations from each strategy
        best_configs = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result["configurations"]:
                best_config = result["configurations"][0]
                best_configs[strategy_id] = {
                    "strategy_name": result["strategy_name"],
                    "f1_score": best_config.f1_score,
                    "latency_s": best_config.latency_s,
                    "avg_cost_usd": best_config.avg_cost_usd_per_workflow,
                    "components": best_config.components,
                    "similarity_score": getattr(best_config, "similarity_score", None),
                }

        # Find overall best configuration
        overall_best = None
        if best_configs:
            best_strategy_id = max(
                best_configs.keys(), key=lambda x: best_configs[x]["f1_score"] or 0
            )
            overall_best = {
                "strategy_id": best_strategy_id,
                "strategy_name": best_configs[best_strategy_id]["strategy_name"],
                **best_configs[best_strategy_id],
            }

        return {
            "session_info": {
                "timestamp": self.timestamp,
                "brand": self.brand,
                "total_duration_seconds": suite_duration,
                "session_directory": str(self.session_dir),
            },
            "execution_summary": {
                "total_strategies": len(self.STRATEGY_CONFIGS),
                "successful_strategies": len(successful_strategies),
                "failed_strategies": len(failed_strategies),
                "success_rate": len(successful_strategies) / len(self.STRATEGY_CONFIGS),
            },
            "strategy_results": {
                "successful": successful_strategies,
                "failed": failed_strategies,
                "best_configurations": best_configs,
                "overall_best": overall_best,
            },
            "execution_log": self.execution_log,
            "detailed_results": self.results,
        }

    def _save_final_results(self, summary: Dict[str, Any]):
        """Save final comprehensive results"""
        # Save summary
        summary_file = self.session_dir / "suite_summary.json"
        with open(summary_file, "w") as f:
            safe_json_dump(summary, f, indent=2, default=str)

        # Save execution log
        log_file = self.session_dir / "execution_log.json"
        with open(log_file, "w") as f:
            safe_json_dump(self.execution_log, f, indent=2)

        print(f"\n📊 FINAL RESULTS SUMMARY")
        print(f"📁 All results saved to: {self.session_dir}")
        print(f"📄 Summary: {summary_file}")
        print(f"📋 Log: {log_file}")

        # Print summary
        exec_summary = summary["execution_summary"]
        print(
            f"\n✅ Strategies completed: {exec_summary['successful_strategies']}/{exec_summary['total_strategies']}"
        )
        print(
            f"⏱️  Total execution time: {summary['session_info']['total_duration_seconds']:.2f} seconds"
        )

        if summary["strategy_results"]["overall_best"]:
            best = summary["strategy_results"]["overall_best"]
            print(f"\n🏆 OVERALL BEST CONFIGURATION:")
            print(f"   Strategy: {best['strategy_name']} ({best['strategy_id']})")
            print(f"   F1-Score: {best['f1_score']:.3f}")
            print(f"   Latency: {best['latency_s']:.2f}s")
            print(f"   Cost: ${best['avg_cost_usd']:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="search_results",
        help="Output directory for results (default: search_results)",
    )
    parser.add_argument(
        "--dry-run-only",
        action="store_true",
        help="Run only dry run tests to verify workflows",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Run in test mode with reduced configurations for quick verification",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand, output_dir=args.output_dir, test_mode=args.test_mode
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in ["input_similarity", "enhanced_similarity", "hybrid_similarity", "exhaustive_search"]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score']:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "strategy_0",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="strategy_0",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "strategy_0",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_0",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_1a")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1a",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_1")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_2")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_0",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1a",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_1")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_2")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_0",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1a",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="strategy_2")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_0",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1a",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1a",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "input_similarity",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_2",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )
```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "input_similarity",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "hybrid_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "input_similarity",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "strategy_1",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "hybrid_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
"""
Search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    SearchStrategy,
    ConfigurationSignature,
)
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker

logger = logging.getLogger(__name__)


class ExhaustiveSearchStrategy(SearchStrategy):
    """Strategy 0: Exhaustive search of component combinations"""

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute exhaustive search strategy"""

        metrics = SearchMetrics(strategy_used="exhaustive_search")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = generator.calculate_total_combinations(
            exclude_target_brand_components, target_brand
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")
        metrics.total_possible_combinations = total_combinations

        # Generate all configurations
        configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Adjust budget if it exceeds available combinations
        effective_budget = self._calculate_effective_budget(budget, configurations)

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    self._log_config_start(
                        i, config, configurations, effective_budget, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "exhaustive_search",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        evaluated_configs = self._apply_constraints_and_sort(
            evaluated_configs, constraints, dry_run
        )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _calculate_effective_budget(
        self, budget: Optional[int], configurations: List[AgentConfig]
    ) -> int:
        """Calculate effective budget considering available configurations"""
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )
        return effective_budget

    def _log_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        effective_budget: Optional[int],
        evaluated_configs: List[AgentConfig],
    ):
        """Log configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Components: {config.components}")
        logger.info(
            f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
        )
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _apply_constraints_and_sort(
        self,
        evaluated_configs: List[AgentConfig],
        constraints: Optional[Dict[str, Any]],
        dry_run: bool,
    ) -> List[AgentConfig]:
        """Apply constraints and sort configurations"""
        from .core import ConfigurationValidator

        # Apply constraints
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(
                key=lambda x: ConfigurationSignature.get_signature(x)
            )
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs


class InputSemanticSimilarityStrategy(SearchStrategy):
    """Strategy 1a: Input Semantic Similarity - Pure input distribution comparison
    
    This strategy focuses ONLY on comparing input conversations/test sets between
    the new brand and existing brands. It finds the most similar existing brand
    based purely on input distribution and uses that brand's optimal configuration.
    
    Perfect for cases where input patterns are the primary differentiator.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute input semantic similarity search strategy"""

        metrics = SearchMetrics(strategy_used="input_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate input-only similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for input semantic similarity search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        
        # Calculate similarity based ONLY on input distributions (test sets)
        most_similar_brand = self._find_most_similar_input_brand(test_set, existing_configs)
        
        logger.info(f"🎯 Most similar brand by input distribution: {most_similar_brand[0]} (similarity: {most_similar_brand[1]:.3f})")

        # Generate single configuration from most similar brand
        generator = ConfigurationGenerator(registry, component_mapping)
        configurations = generator.generate_similarity_based_configurations(
            [most_similar_brand], self.component_selector, target_brand
        )

        # Execute search (single configuration)
        evaluated_configs = []
        search_start_time = time.time()

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            
            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "similarity_type": "input_only",
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round((time.time() - search_start_time), 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log input similarity evaluation start
                    logger.info(f"=" * 80)
                    logger.info(f"🎯 EVALUATING INPUT SIMILARITY CONFIG (SINGLE BEST MATCH)")
                    logger.info(f"   Most Similar Brand: {most_similar_brand[0]}")
                    logger.info(f"   Input Similarity Score: {config.similarity_score:.3f}")
                    logger.info(f"   Pipeline: {config.pipeline_type} | Target Brand: {config.brand}")
                    logger.info(f"   Components: {config.components}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)
                    
                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    
                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "similarity_type": "input_only",
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "input_similarity",
                            dry_run,
                        )

                    if evaluated_config.f1_score:
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = 0

            except Exception as e:
                logger.warning(f"Config evaluation failed for input similarity search: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "similarity_type": "input_only",
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints (single config, so simple)
        from .core import ConfigurationValidator
        
        if not dry_run and constraints and evaluated_configs:
            if not ConfigurationValidator.satisfies_constraints(evaluated_configs[0], constraints):
                logger.warning("Single configuration does not meet constraints")
                evaluated_configs = []

        return evaluated_configs, metrics

    def _find_most_similar_input_brand(
        self, test_set: List[str], existing_configs: Dict[str, Dict[str, Any]]
    ) -> Tuple[str, float]:
        """Find the brand with most similar input distribution (test set only)"""
        
        # Encode new test set (full test set, not just first 3)
        if self.encoder:
            new_embedding = self.encoder.encode([" ".join(test_set)])
        else:
            new_embedding = self._simple_text_features(" ".join(test_set))

        best_similarity = -1.0
        best_brand = None
        
        logger.info("🔍 Comparing input distributions:")
        
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                # Compare full test sets
                brand_test_text = " ".join(brand_config["test_set"])
                brand_embedding = self.encoder.encode([brand_test_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(" ".join(brand_config["test_set"]))
                similarity = self._cosine_similarity(new_embedding, brand_embedding)
            
            logger.info(f"  {brand}: {similarity:.3f} similarity")
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_brand = brand
        
        logger.info(f"🏆 Winner: {best_brand} with {best_similarity:.3f} similarity")
        return (best_brand, best_similarity)

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class SimilarityBasedSearchStrategy(SearchStrategy):
    """Strategy 1: Enhanced similarity-based search using multiple factors
    
    This strategy uses multiple factors beyond just input similarity:
    - Task prompt (brand positioning, business context)
    - Test set patterns (input distribution) 
    - Domain characteristics (implicit in prompt)
    - Component compatibility (via component selector)
    
    Returns top 2 most similar brands for evaluation.
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute similarity-based search strategy"""

        metrics = SearchMetrics(strategy_used="enhanced_similarity")

        # Initialize evaluator and tracker
        evaluator = ConfigurationEvaluator(
            registry, component_mapping, self.intent_mapper, self.product_extractor
        )
        tracker = SearchTracker(component_mapping)

        # Get existing configurations and calculate similarity
        if not self.configuration_templates:
            raise ValueError(
                "Configuration templates required for similarity-based search"
            )

        existing_configs = self.configuration_templates.get_all_brand_configs()
        similarity_scores = self._calculate_similarity_scores(
            task_prompt, test_set, existing_configs
        )

        # Generate configurations based on similarity (top 2 brands)
        generator = ConfigurationGenerator(registry, component_mapping)
        similar_brands = [(brand, score) for brand, score, _ in similarity_scores[:2]]  # Changed to top 2
        configurations = generator.generate_similarity_based_configurations(
            similar_brands, self.component_selector, target_brand
        )

        # Execute search
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()
            try:
                # Check for duplicates
                config_signature = ConfigurationSignature.get_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )
                else:
                    # Enhanced config transition logging
                    self._log_similarity_config_start(
                        i, config, configurations, evaluated_configs
                    )

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-based improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = self._create_similarity_evaluation_record(
                        i,
                        evaluated_config,
                        evaluation_start,
                        cumulative_time,
                        is_improvement,
                        improvement_reason,
                        best_accuracy_so_far,
                    )
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "enhanced_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(
                    f"Config evaluation failed for similarity-based search: {e}"
                )
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Sort configurations
        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )

        return evaluated_configs, metrics

    def _calculate_similarity_scores(
        self,
        task_prompt: str,
        test_set: List[str],
        existing_configs: Dict[str, Dict[str, Any]],
    ) -> List[Tuple[str, float, Dict]]:
        """Calculate similarity scores between task prompt and existing configurations"""
        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)
        return similarity_scores

    def _log_similarity_config_start(
        self,
        i: int,
        config: AgentConfig,
        configurations: List[AgentConfig],
        evaluated_configs: List[AgentConfig],
    ):
        """Log similarity-based configuration start information"""
        logger.info(f"=" * 80)
        logger.info(
            f"🚀 STARTING CONFIG {i+1}/{len(configurations)} EVALUATION (SIMILARITY-BASED)"
        )
        logger.info(f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}")
        logger.info(f"   Similarity Score: {config.similarity_score:.2f}")
        logger.info(f"   Components: {config.components}")
        if evaluated_configs:
            best_f1_so_far = max((c.f1_score or 0.0) for c in evaluated_configs)
            logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
        logger.info(f"=" * 80)

    def _create_similarity_evaluation_record(
        self,
        i: int,
        evaluated_config: AgentConfig,
        evaluation_start: float,
        cumulative_time: float,
        is_improvement: bool,
        improvement_reason: Optional[str],
        best_accuracy_so_far: float,
    ) -> Dict[str, Any]:
        """Create evaluation record for similarity-based trajectory tracking"""
        return {
            "config_index": i,
            "pipeline_type": evaluated_config.pipeline_type,
            "brand": evaluated_config.brand,
            "similarity_score": evaluated_config.similarity_score,
            "components": evaluated_config.components,
            # Two-level performance metrics
            "performance": {
                "workflow": {
                    "precision": evaluated_config.precision,
                    "recall": evaluated_config.recall,
                    "f1_score": evaluated_config.f1_score,
                    "exact_match_ratio": evaluated_config.exact_match_ratio,
                    "jaccard_similarity": evaluated_config.jaccard_similarity,
                    "total_test_cases": evaluated_config.total_test_cases,
                    "avg_latency_s": evaluated_config.latency_s,
                    "total_latency_s": evaluated_config.total_latency_s,
                    "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                    "total_cost_usd": evaluated_config.total_cost_usd,
                },
                "components": evaluated_config.component_metrics or {},
            },
            # Backward compatibility - keep flat metrics
            "precision": evaluated_config.precision,
            "recall": evaluated_config.recall,
            "f1_score": evaluated_config.f1_score,
            "exact_match_ratio": evaluated_config.exact_match_ratio,
            "jaccard_similarity": evaluated_config.jaccard_similarity,
            "intent_accuracy": evaluated_config.intent_accuracy,
            "total_test_cases": evaluated_config.total_test_cases,
            "avg_latency_s": evaluated_config.latency_s,
            "total_latency_s": evaluated_config.total_latency_s,
            "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
            "total_cost_usd": evaluated_config.total_cost_usd,
            "workflow_mapping": evaluated_config.workflow_vertex_mapping,
            "evaluation_time_s": round((time.time() - evaluation_start), 2),
            "cumulative_time_s": round(cumulative_time, 2),
            "is_f1_improvement": is_improvement,
            "improvement_reason": improvement_reason,
            "best_f1_so_far": best_accuracy_so_far,
            "success": True,
        }

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)


class HybridSimilaritySearchStrategy(SearchStrategy):
    """Strategy 2: Generate all configurations, rank by similarity, evaluate top N

    This strategy combines the comprehensiveness of exhaustive search with the
    efficiency of similarity-based search:
    1. Generates ALL possible configurations (like Strategy 0)
    2. Ranks them by similarity to existing successful configurations
    3. Evaluates only the top N most promising ones

    Perfect for cases like "get top 20 out of 64 configurations by similarity"
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute hybrid similarity-guided search strategy"""

        metrics = SearchMetrics(strategy_used="hybrid_similarity")

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations (like Strategy 0)
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        total_combinations = len(all_configurations)
        logger.info(f"Generated {total_combinations} total configurations")
        metrics.total_possible_combinations = total_combinations

        # Rank ALL configurations by similarity to existing successful configs
        if self.configuration_templates:
            ranked_configs = self._rank_configurations_by_similarity(
                all_configurations, task_prompt, test_set
            )
            logger.info(
                "✅ Configurations ranked by similarity to existing successful configs"
            )
        else:
            # Fallback to original order if no templates
            ranked_configs = all_configurations
            logger.warning(
                "⚠️  No configuration templates provided, using original order"
            )

        # Apply budget to get top N most promising configurations
        effective_budget = budget or min(20, len(ranked_configs))  # Default to top 20
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"🎯 Selected top {len(top_configs)} configurations by similarity")
        logger.info(
            f"📊 Evaluating {len(top_configs)}/{total_combinations} configs ({len(top_configs)/total_combinations*100:.1f}%)"
        )

        # Evaluate the top configurations (similar to Strategy 0)
        evaluated_configs = []
        seen_signatures = set()
        search_start_time = time.time()
        best_accuracy_so_far = 0.0

        for i, config in enumerate(top_configs):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = ConfigurationSignature.get_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    config.workflow_vertex_mapping = (
                        evaluator._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": config.similarity_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Log similarity-guided evaluation start
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🎯 EVALUATING TOP SIMILARITY CONFIG {i+1}/{len(top_configs)}"
                    )
                    logger.info(f"   Similarity Score: {config.similarity_score:.3f}")
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = evaluator.evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage
                    tracker.track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far

                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = f"Similarity-guided improvement: {evaluated_config.f1_score:.3f}"
                        best_accuracy_so_far = evaluated_config.f1_score
                    else:
                        improvement_reason = None

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": evaluated_config.similarity_score,
                        "components": evaluated_config.components,
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Progress tracking
                    if self.progress_tracker:
                        self.progress_tracker.save_incremental_progress(
                            evaluated_configs,
                            metrics,
                            target_brand or "unknown",
                            "hybrid_similarity",
                            dry_run,
                        )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "similarity_score": config.similarity_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort by performance
        from .core import ConfigurationValidator

        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if ConfigurationValidator.satisfies_constraints(c, constraints)
            ]

        # Sort by F1-score (performance) while preserving similarity ranking as secondary
        if dry_run:
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    -(
                        x.similarity_score or 0
                    ),  # Secondary: similarity (higher is better)
                    x.latency_s or float("inf"),  # Tertiary: latency (lower is better)
                )
            )

        # Log component usage summary at the end
        tracker.log_component_usage_summary(metrics, generator)

        return evaluated_configs, metrics

    def _rank_configurations_by_similarity(
        self, configurations: List[AgentConfig], task_prompt: str, test_set: List[str]
    ) -> List[AgentConfig]:
        """Rank all configurations by similarity to existing successful configurations"""

        if not self.configuration_templates:
            return configurations

        # Get reference embedding for new task
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        # Get existing successful brand configurations
        existing_configs = self.configuration_templates.get_all_brand_configs()

        # Calculate similarity score for each configuration
        for config in configurations:
            max_similarity = 0.0

            # Find the brand this configuration is most similar to
            for brand, brand_config in existing_configs.items():
                if self.encoder:
                    brand_text = (
                        brand_config["task_prompt"]
                        + " "
                        + " ".join(brand_config["test_set"][:3])
                    )
                    brand_embedding = self.encoder.encode([brand_text])
                    similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
                else:
                    brand_embedding = self._simple_text_features(
                        brand_config["task_prompt"]
                    )
                    similarity = self._cosine_similarity(new_embedding, brand_embedding)

                # Boost similarity if configuration uses components similar to this brand
                component_bonus = self._calculate_component_similarity_bonus(
                    config, brand, brand_config
                )
                adjusted_similarity = similarity * (1 + component_bonus)

                max_similarity = max(max_similarity, adjusted_similarity)

            config.similarity_score = round(max_similarity, 3)

        # Sort by similarity score (highest first)
        configurations.sort(key=lambda x: -(x.similarity_score or 0))

        logger.info(f"🔍 Ranked {len(configurations)} configurations by similarity:")
        for i, config in enumerate(configurations[:5]):  # Show top 5
            logger.info(
                f"  {i+1}. Similarity: {config.similarity_score:.3f} | Components: {list(config.components.values())}"
            )

        return configurations

    def _calculate_component_similarity_bonus(
        self, config: AgentConfig, reference_brand: str, brand_config: Dict[str, Any]
    ) -> float:
        """Calculate bonus similarity based on component selection alignment"""
        bonus = 0.0

        # If configuration components match what would be selected for this brand
        if self.component_selector:
            try:
                expected_components = (
                    self.component_selector.select_components_for_brand(
                        reference_brand,
                        None,
                        list(config.components.keys()),  # We only need roles
                    )
                )

                matches = 0
                total = len(config.components)

                for role, component_id in config.components.items():
                    if expected_components.get(role) == component_id:
                        matches += 1

                bonus = (matches / total) * 0.2 if total > 0 else 0.0  # Up to 20% bonus
            except:
                # If component selection fails, no bonus
                bonus = 0.0

        return bonus

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

```

```python
#!/usr/bin/env python3
"""
Script to onboard a new brand using the agent configuration search.
"""

import sys
import os
import argparse
import time
import json
from pathlib import Path

# Add the src directory to the path to import amosaic modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.registry import Registry
from amosaic.search import (
    search_agent_config,
    AgentConfig,
    ComponentMapping,
)
from amosaic.visualization import create_search_visualization
from amosaic.logging import setup_logging, logger
import logging

# Import brand-specific utilities
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


# Set up logging with file output for debugging
def setup_debug_logging(brand: str, strategy: str, dry_run: bool = False):
    """Set up comprehensive logging for debugging evaluation issues"""
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    log_filename = (
        f"debug_{brand}_{strategy}{'_dry_run' if dry_run else ''}_{timestamp}.log"
    )
    csv_filename = (
        f"debug_{brand}_{strategy}{'_dry_run' if dry_run else ''}_{timestamp}.csv"
    )

    setup_logging(
        level=logging.INFO,  # More verbose logging
        format_type="detailed",
        log_file=log_filename,
        csv_file=csv_filename,
        console_output=True,
        use_colors=True,
    )

    logger = logging.getLogger(__name__)
    logger.info(f"=== Starting debug session for {brand} with {strategy} ===")
    logger.info(f"Log files: {log_filename}, {csv_filename}")
    return log_filename, csv_filename


logger = logging.getLogger(__name__)


def load_brand_test_data(brand: str, test_size: int = 10):
    """Load test data from brand's test set JSON file"""
    test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
    test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

    if not test_files:
        return None, None

    try:
        with open(test_files[0], "r") as f:
            data = json.load(f)

        test_cases = data.get("test_cases", [])[: min(test_size, 400)]

        test_set = []
        ground_truth_data = []

        for case in test_cases:
            conversation_text = " ".join(
                [
                    msg["message"]
                    for msg in case["conversation_snippet"]
                    if msg["speaker"] == "user"
                ]
            )
            test_set.append(conversation_text)
            ground_truth_data.append(
                {
                    "intent": case["ground_truth_intent"],
                    "items": case["ground_truth_items"],
                }
            )

        print(f"Loaded {len(test_set)} test cases for {brand}")
        return test_set, ground_truth_data

    except Exception as e:
        logger.error(f"Failed to load test data for {brand}: {e}")
        return None, None


def get_fallback_data(brand: str):
    """Get fallback test data and task prompt for brand"""
    task_prompts = {
        "gap": "Casual everyday clothing and family apparel assistant for Gap brand",
        "gucci": "Luxury fashion and premium goods assistant for Gucci brand",
        "zara": "Trendy fast fashion and contemporary style assistant for Zara brand",
        "patagonia": "Sustainable outdoor gear and environmental fashion assistant for Patagonia brand",
    }

    test_sets = {
        "gap": [
            "I'm looking for basic jeans in size 32",
            "What casual shirts do you have for work?",
            "Do you have kids clothing on sale?",
            "I need affordable everyday basics",
            "What's your size range for women's clothing?",
        ],
        "default": [
            "I'm looking for new clothes",
            "What products do you recommend?",
            "Can you help me find something stylish?",
            "What's on sale right now?",
            "I need help with sizing",
        ],
    }

    task_prompt = task_prompts.get(
        brand.lower(), f"Fashion and retail assistant for {brand} brand"
    )
    test_set = test_sets.get(brand.lower(), test_sets["default"])

    return task_prompt, test_set


def save_configuration(
    brand: str,
    strategy: str,
    best_config: AgentConfig,
    configs: list,
    metrics,
    dry_run: bool = False,
    visualize: bool = False,
):
    """Save configuration to JSON file with trajectory data"""
    config_output_path = (
        f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}.json"
    )

    try:
        from dataclasses import asdict

        # Create clean configuration list (avoiding duplication)
        config_list = [
            {
                "index": i,
                "pipeline_type": config.pipeline_type,
                "target_brand": config.brand,  # Renamed from "brand" for clarity
                "components": config.components,
                "performance": {
                    "workflow": {
                        # Final pipeline output metrics
                        "precision": getattr(config, "precision", None),
                        "recall": getattr(config, "recall", None),
                        "f1_score": getattr(config, "f1_score", None),
                        "exact_match_ratio": getattr(config, "exact_match_ratio", None),
                        "jaccard_similarity": getattr(
                            config, "jaccard_similarity", None
                        ),
                        "total_test_cases": getattr(config, "total_test_cases", None),
                        # Timing and cost metrics
                        "avg_latency_s": config.latency_s,
                        "total_latency_s": config.total_latency_s,
                        "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                        "total_cost_usd": config.total_cost_usd,
                    },
                    "components": getattr(config, "component_metrics", {}),
                },
                "similarity_score": config.similarity_score,
                "workflow_mapping": config.workflow_vertex_mapping,
            }
            for i, config in enumerate(configs[:10])  # Top 10 configs
        ]

        output = {
            "metadata": {
                "target_brand": brand,  # Renamed for clarity
                "search_strategy": strategy,
                "timestamp": time.time(),
                "search_duration_seconds": metrics.search_duration_seconds,
                "total_configurations_tried": metrics.total_configurations_tried,
                "total_possible_combinations": metrics.total_possible_combinations,
                "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
                "search_completion_percentage": (
                    (
                        metrics.total_configurations_tried
                        / metrics.total_possible_combinations
                        * 100
                    )
                    if metrics.total_possible_combinations
                    and metrics.total_possible_combinations > 0
                    else None
                ),
            },
            "configurations": config_list,
            "best_configuration_index": 0 if configs else None,
            "search_trajectory": metrics.config_evaluations,
            "summary": {
                "recommended_pipeline": (
                    best_config.pipeline_type if best_config else None
                ),
                "recommended_brand": best_config.brand if best_config else brand,
                "expected_f1_score": (
                    f"{best_config.f1_score:.3f}"
                    if best_config
                    and hasattr(best_config, "f1_score")
                    and best_config.f1_score
                    else None
                ),
                "expected_precision": (
                    f"{best_config.precision:.3f}"
                    if best_config
                    and hasattr(best_config, "precision")
                    and best_config.precision
                    else None
                ),
                "expected_recall": (
                    f"{best_config.recall:.3f}"
                    if best_config
                    and hasattr(best_config, "recall")
                    and best_config.recall
                    else None
                ),
                "expected_cost_per_run": (
                    f"${best_config.avg_cost_usd_per_workflow:.4f}"
                    if best_config and best_config.avg_cost_usd_per_workflow
                    else None
                ),
                "expected_latency_s": (
                    f"{best_config.latency_s:.2f}s"
                    if best_config and best_config.latency_s
                    else None
                ),
                "configurations_evaluated": metrics.total_configurations_tried,
                "constraints_met": len(configs) if configs else 0,
            },
        }

        with open(config_output_path, "w") as f:
            json.dump(output, f, indent=2, default=str)

        # Cleanup progress file and create completion marker
        progress_filename = (
            f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}_progress.json"
        )
        try:
            if os.path.exists(progress_filename):
                # Update progress file to show completion
                progress_data = {
                    "metadata": {
                        "target_brand": brand,
                        "search_strategy": strategy,
                        "timestamp": time.time(),
                        "search_duration_seconds": metrics.search_duration_seconds,
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "last_update": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "COMPLETED",
                    },
                    "final_results": {
                        "best_f1_score": (
                            best_config.f1_score
                            if best_config and hasattr(best_config, "f1_score")
                            else None
                        ),
                        "configurations_evaluated": len(configs),
                        "final_config_path": config_output_path,
                    },
                }
                with open(progress_filename, "w") as pf:
                    json.dump(progress_data, pf, indent=2, default=str)
                print(f"📊 Progress file updated: {progress_filename}")
        except Exception as e:
            logger.warning(f"Could not update progress file: {e}")

        print(f"Configuration saved to: {config_output_path}")
        print(
            f"📊 Includes trajectory data for {len(metrics.config_evaluations)} evaluations"
        )

        # Create visualization if requested
        if visualize:
            try:
                result = create_search_visualization(output, brand, strategy, dry_run)
                if result:
                    json_path, plot_path = result
                    print(f"📈 Enhanced JSON saved to: {json_path}")
                    if plot_path:
                        print(f"📊 Trajectory plot saved to: {plot_path}")
                    else:
                        print("📊 Plot creation skipped (dry run mode)")
                else:
                    print("⚠️  Visualization creation failed")
            except Exception as e:
                print(f"⚠️  Visualization error: {e}")

        return config_output_path

    except Exception as e:
        logger.error(f"Could not save configuration: {e}")
        return None


def check_constraints(config: AgentConfig, constraints: dict) -> dict:
    """Check which constraints are satisfied by the configuration"""
    results = {}

    # Use new latency and cost metrics
    if config.latency_s:
        # Convert seconds to milliseconds for constraint checking
        latency_ms = config.latency_s * 1000
        results["latency"] = latency_ms <= constraints.get(
            "max_latency_ms", float("inf")
        )

    if config.avg_cost_usd_per_workflow:
        results["cost"] = config.avg_cost_usd_per_workflow <= constraints.get(
            "max_cost_per_run_usd", float("inf")
        )

    # Use F1-score as primary metric for constraint checking
    if hasattr(config, "f1_score") and config.f1_score is not None:
        results["f1_score"] = config.f1_score >= constraints.get("min_f1_score", 0)

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Onboard a new brand using agent config search"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--strategy",
        choices=["exhaustive_search", "input_similarity", "enhanced_similarity", "hybrid_similarity"],
        default="enhanced_similarity",
        help="Search strategy: strategy_0 (exhaustive), strategy_1a (input similarity), strategy_1 (multi-factor similarity), strategy_2 (hybrid similarity) (default: strategy_1)",
    )
    parser.add_argument(
        "--budget", type=int, default=10, help="Max configurations to try (default: 10)"
    )
    parser.add_argument(
        "--test-size", type=int, default=10, help="Number of test cases (default: 10)"
    )
    parser.add_argument(
        "--config",
        default="workload/brand_concierge/configs/registry_config.yaml",
        help="Path to registry config",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Enable dry-run mode - generate configurations without running evaluation",
    )
    parser.add_argument(
        "--include-target-brand-components",
        action="store_true",
        help="Allow using existing brand-specific components in search (default: exclude them)",
    )
    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Generate search trajectory visualization plots and enhanced JSON output",
    )

    args = parser.parse_args()

    print(f"🚀 Starting brand onboarding for: {args.brand.upper()}")
    print(f"Strategy: {args.strategy}, Budget: {args.budget}")
    print(f"🔧 Using modern ProductRetriever with S1-S4 strategies")
    print(f"🔧 Using 4-bucket modular NER system")

    # Load registry
    registry = Registry.from_config(args.config)
    print(f"✅ Registry loaded with {len(registry.components)} components")

    # Create component mapping for brand_concierge workload with modern interfaces
    component_mapping = ComponentMapping(
        required_capabilities=[
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ],
        capability_to_role_mapping={
            "intent_classifier": "intent_classifier",
            "named_entity_recognition": "ner",  # Uses 4-bucket modular NER system
            "retrieval": "retriever",  # Uses ProductRetriever with S1-S4 strategies
        },
    )

    # Load test data
    test_set, ground_truth_data = load_brand_test_data(args.brand, args.test_size)

    if test_set is None:
        task_prompt, test_set = get_fallback_data(args.brand)
        ground_truth_data = None
        print(f"⚠️  Using fallback data for {args.brand}")
    else:
        task_prompts = {
            "gap": "Casual everyday clothing and family apparel assistant for Gap brand",
            "gucci": "Luxury fashion and premium goods assistant for Gucci brand",
            "zara": "Trendy fast fashion and contemporary style assistant for Zara brand",
            "patagonia": "Sustainable outdoor gear and environmental fashion assistant for Patagonia brand",
        }
        task_prompt = task_prompts.get(
            args.brand.lower(), f"Fashion assistant for {args.brand}"
        )

    # Define constraints (relaxed for better trajectory capture)
    constraints = {
        "max_latency_ms": 10000,  # 10 seconds - very permissive for development
        "max_cost_per_run_usd": 1.0,  # $1 per run - very permissive
        "min_f1_score": 0.01,  # 1% F1-score minimum - very permissive to capture all configs
    }

    # Set up debug logging for evaluation
    log_filename, csv_filename = setup_debug_logging(
        args.brand, args.strategy, args.dry_run
    )

    # Run search
    try:
        if args.dry_run:
            print(f"\n🔍 DRY RUN: Generating configurations without evaluation...")
        else:
            print(f"\n🔍 Searching for optimal configurations...")

        logger.info(f"Starting search for {args.brand} with strategy {args.strategy}")
        logger.info(f"Budget: {args.budget}, Test size: {args.test_size}")
        logger.info(
            f"Exclude target brand components: {not args.include_target_brand_components}"
        )
        logger.info(f"Constraints: {constraints}")

        # Initialize brand-specific utilities
        brand_mappings = BrandConciergeMappings()

        configs, search_metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy=args.strategy,
            budget=args.budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=args.dry_run,
            exclude_target_brand_components=not args.include_target_brand_components,
            target_brand=args.brand,
            # Brand-specific interfaces
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=brand_mappings,
            heuristic_rules=brand_mappings.HEURISTIC_RULES,
        )

        # Display results
        print(f"\n{'='*60}")
        print(f"RESULTS FOR {args.brand.upper()}")
        print(f"{'='*60}")

        if not configs:
            print("❌ No configurations met the constraints!")
            print(
                f"⚠️  But {search_metrics.total_configurations_tried} configurations were evaluated"
            )
        else:
            print(f"✅ Found {len(configs)} valid configurations")

        print(f"Search time: {search_metrics.search_duration_seconds:.2f}s")

        # Show exhaustive search completion information
        if search_metrics.total_possible_combinations is not None:
            completion_pct = (
                search_metrics.total_configurations_tried
                / search_metrics.total_possible_combinations
            ) * 100
            print(
                f"📊 Search completion: {search_metrics.total_configurations_tried}/{search_metrics.total_possible_combinations} ({completion_pct:.1f}%)"
            )

            if (
                search_metrics.total_configurations_tried
                >= search_metrics.total_possible_combinations
            ):
                print(
                    "🎯 Exhaustive search completed - all unique combinations evaluated!"
                )
            elif (
                args.budget and search_metrics.total_configurations_tried >= args.budget
            ):
                print(f"🛑 Budget limit reached ({args.budget} configurations)")
            else:
                print("⚠️  Search terminated early (error or constraint)")

        if search_metrics.duplicate_configs_skipped > 0:
            print(
                f"⚠️  Skipped {search_metrics.duplicate_configs_skipped} duplicate configurations"
            )

        # Show top configurations (if any)
        if configs:
            print(f"\n📊 TOP CONFIGURATIONS:")
            for i, config in enumerate(configs[:3], 1):
                print(
                    f"\n{i}. {config.pipeline_type.upper()} Pipeline ({config.brand})"
                )
                components_str = ", ".join(
                    f"{role}:{comp_id}" for role, comp_id in config.components.items()
                )
                print(f"   Components: {components_str}")

                # Show modern component strategy info
                retriever_id = config.components.get("retriever", "") or ""
                ner_id = config.components.get("ner", "") or ""
                if retriever_id and "retriever" in retriever_id:
                    print(
                        f"   🔄 Retriever Strategy: S4 (Hybrid) - Best performing in notebook tests"
                    )
                if ner_id and "ner" in ner_id:
                    ner_variant = (
                        "gucci"
                        if "gucci" in ner_id
                        else (
                            "zara"
                            if "zara" in ner_id
                            else "patagonia" if "patagonia" in ner_id else "generic"
                        )
                    )
                    print(
                        f"   🏷️  NER Variant: {ner_variant.title()} - 4-bucket modular system"
                    )

                if args.dry_run:
                    print("   🔍 DRY RUN - No performance metrics available")
                    if hasattr(config, "similarity_score") and config.similarity_score:
                        print(f"   🎯 Similarity Score: {config.similarity_score:.2f}")
                else:
                    # Workflow-level metrics (final pipeline output)
                    print("   🔄 WORKFLOW METRICS:")
                    if hasattr(config, "f1_score") and config.f1_score is not None:
                        print(
                            f"      🎯 F1-Score: {config.f1_score:.3f} (P: {config.precision:.3f}, R: {config.recall:.3f})"
                        )
                    if (
                        hasattr(config, "exact_match_ratio")
                        and config.exact_match_ratio is not None
                    ):
                        print(
                            f"      ✅ Exact Match: {config.exact_match_ratio:.3f}, Jaccard: {config.jaccard_similarity:.3f}"
                        )

                    # Timing and cost metrics
                    if config.latency_s:
                        print(
                            f"      ⏱️  Avg Latency: {config.latency_s:.2f}s (Total: {config.total_latency_s:.2f}s)"
                        )
                    if config.avg_cost_usd_per_workflow:
                        print(
                            f"      💰 Avg Cost: ${config.avg_cost_usd_per_workflow:.4f} (Total: ${config.total_cost_usd:.4f})"
                        )

                    # Component-level metrics
                    if (
                        hasattr(config, "component_metrics")
                        and config.component_metrics
                    ):
                        print("   🔧 COMPONENT METRICS:")
                        comp_metrics = config.component_metrics

                        # Intent classifier
                        if "intent_classifier" in comp_metrics:
                            ic_metrics = comp_metrics["intent_classifier"]
                            print(
                                f"      🧠 Intent Classifier: {ic_metrics.get('accuracy', 0):.3f} accuracy"
                            )

                        # NER
                        if "ner" in comp_metrics:
                            ner_metrics = comp_metrics["ner"]
                            print(
                                f"      🏷️  NER: {ner_metrics.get('avg_entities_extracted', 0):.1f} avg entities/input"
                            )

                        # Retriever
                        if "retriever" in comp_metrics:
                            ret_metrics = comp_metrics["retriever"]
                            print(
                                f"      🔍 Retriever: {ret_metrics.get('avg_products_retrieved', 0):.1f} avg products, F1: {ret_metrics.get('f1_score', 0):.3f}"
                            )
                    else:
                        print("   🔧 COMPONENT METRICS: Not available")

                    # Check constraints
                    constraint_results = check_constraints(config, constraints)
                    status_symbols = [
                        "✅" if passed else "❌"
                        for passed in constraint_results.values()
                    ]
                    print(
                        f"   Constraints: {' '.join(status_symbols)} (latency/cost/f1-score)"
                    )

        # Configuration recommendation and saving
        best_config = configs[0] if configs else None

        if best_config:
            print(f"\n🏆 RECOMMENDED CONFIGURATION:")
            print(f"Pipeline: {best_config.pipeline_type}")
            print(f"Brand: {best_config.brand}")
            if args.dry_run:
                print(
                    "DRY RUN - Performance metrics would be calculated during actual execution"
                )
            elif hasattr(best_config, "f1_score") and best_config.f1_score:
                print(f"Expected Performance: F1-Score {best_config.f1_score:.3f}")
        else:
            print(
                f"\n⚠️  No configurations met constraints, but saving trajectory data..."
            )

        # Always save configuration trajectory (even if no valid configs)
        saved_path = save_configuration(
            args.brand,
            args.strategy,
            best_config,
            configs,
            search_metrics,
            args.dry_run,
            args.visualize,
        )
        if saved_path:
            print(f"💾 Configuration saved to: {saved_path}")
            print(
                f"📊 Includes trajectory data for {search_metrics.total_configurations_tried} evaluations"
            )

        # Inform about debug logs
        print(f"\n🔍 DEBUG LOGS SAVED:")
        print(f"   Detailed log: {log_filename}")
        print(f"   CSV log: {csv_filename}")
        print(
            f"   📝 Use these logs to analyze evaluation details and component behavior"
        )

        if best_config:
            print(
                f"\n💡 Ready to deploy {best_config.pipeline_type} pipeline for {args.brand}"
            )
        else:
            print(
                f"\n💡 Consider relaxing constraints or reviewing {search_metrics.total_configurations_tried} evaluated configurations in saved file"
            )

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        logger.error(f"Search execution failed: {e}")


if __name__ == "__main__":
    main()

```

```python
"""
Configuration generation logic for agent search.
"""

import itertools
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import AgentConfig, ComponentMapping

logger = logging.getLogger(__name__)


class ConfigurationGenerator:
    """Generates agent configurations based on available components"""

    def __init__(self, registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping

    def generate_all_configurations(
        self,
        target_brand: Optional[str] = None,
        exclude_target_brand_components: bool = True,
        pipeline_types: Optional[List[str]] = None,
    ) -> List[AgentConfig]:
        """Generate all possible component combinations"""
        if pipeline_types is None:
            # When components are pre-decided, only manual pipeline makes sense
            # Random and heuristics pipelines ignore the specific component IDs
            pipeline_types = ["manual"]

        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        configurations = []

        # Create ordered list of capabilities and their components
        capabilities = self.component_mapping.required_capabilities
        capability_components = [components_by_capability[cap] for cap in capabilities]

        for combo in itertools.product(*capability_components):
            # Build components dictionary mapping roles to component IDs
            components_dict = {}
            for i, capability in enumerate(capabilities):
                role = self.component_mapping.get_role_for_capability(capability)
                component_id = combo[i]
                components_dict[role] = component_id

            for pipeline_type in pipeline_types:
                config = AgentConfig(
                    pipeline_type=pipeline_type,
                    brand=target_brand or "unknown",
                    components=components_dict,
                    search_strategy="strategy_0",
                )
                configurations.append(config)

        return configurations

    def generate_similarity_based_configurations(
        self,
        similar_brands: List[Tuple[str, float]],
        component_selector,
        target_brand: Optional[str] = None,
    ) -> List[AgentConfig]:
        """Generate configurations based on similarity to existing brands"""
        configurations = []

        for brand, similarity_score in similar_brands:
            # Use component selector to choose optimal components for this brand
            components_dict = component_selector.select_components_for_brand(
                brand, self.registry, self.component_mapping.required_capabilities
            )

            config = AgentConfig(
                pipeline_type="manual",
                brand=target_brand or brand,
                components=components_dict,
                search_strategy="enhanced_similarity",
                similarity_score=round(similarity_score, 2),
            )
            configurations.append(config)

        return configurations

    def _group_components_by_capability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Dict[str, List[str]]:
        """Group components by capability with optional brand filtering"""
        components_by_capability = {}
        for capability in self.component_mapping.required_capabilities:
            available_components = []
            for comp in self.registry.components:
                if capability not in comp.capabilities:
                    continue

                # Filter out target brand components if requested
                if (
                    exclude_target_brand_components
                    and target_brand
                    and hasattr(comp, "brand")
                    and comp.brand == target_brand
                ):
                    continue

                available_components.append(comp.id)

            components_by_capability[capability] = available_components
        return components_by_capability

    def calculate_total_combinations(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> int:
        """Calculate total possible combinations from components by capability"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        if not components_by_capability:
            return 0

        total = 1
        for capability, components in components_by_capability.items():
            total *= len(components)

        return total

    def validate_capabilities_availability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Validate that all required capabilities have available components"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        missing_capabilities = []
        for capability in self.component_mapping.required_capabilities:
            available_components = components_by_capability.get(capability, [])
            if not available_components:
                missing_capabilities.append(capability)

        if missing_capabilities:
            filter_desc = (
                f" (excluding target brand '{target_brand}' components)"
                if exclude_target_brand_components and target_brand
                else ""
            )
            raise ValueError(
                f"No components available for required capabilities: {missing_capabilities}{filter_desc}. "
                f"Please ensure components with these capabilities are available in the registry."
            )

```

```python
#!/usr/bin/env python3
"""
Script to onboard a new brand using the agent configuration search.
"""

import sys
import os
import argparse
import time
import json
from pathlib import Path

# Add the src directory to the path to import amosaic modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.registry import Registry
from amosaic.search import (
    search_agent_config,
    AgentConfig,
    ComponentMapping,
)
from amosaic.visualization import create_search_visualization
from amosaic.logging import setup_logging, logger
import logging

# Import brand-specific utilities
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor,
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)


# Set up logging with file output for debugging
def setup_debug_logging(brand: str, strategy: str, dry_run: bool = False):
    """Set up comprehensive logging for debugging evaluation issues"""
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    log_filename = (
        f"debug_{brand}_{strategy}{'_dry_run' if dry_run else ''}_{timestamp}.log"
    )
    csv_filename = (
        f"debug_{brand}_{strategy}{'_dry_run' if dry_run else ''}_{timestamp}.csv"
    )

    setup_logging(
        level=logging.INFO,  # More verbose logging
        format_type="detailed",
        log_file=log_filename,
        csv_file=csv_filename,
        console_output=True,
        use_colors=True,
    )

    logger = logging.getLogger(__name__)
    logger.info(f"=== Starting debug session for {brand} with {strategy} ===")
    logger.info(f"Log files: {log_filename}, {csv_filename}")
    return log_filename, csv_filename


logger = logging.getLogger(__name__)


def load_brand_test_data(brand: str, test_size: int = 10):
    """Load test data from brand's test set JSON file"""
    test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
    test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

    if not test_files:
        return None, None

    try:
        with open(test_files[0], "r") as f:
            data = json.load(f)

        test_cases = data.get("test_cases", [])[: min(test_size, 400)]

        test_set = []
        ground_truth_data = []

        for case in test_cases:
            conversation_text = " ".join(
                [
                    msg["message"]
                    for msg in case["conversation_snippet"]
                    if msg["speaker"] == "user"
                ]
            )
            test_set.append(conversation_text)
            ground_truth_data.append(
                {
                    "intent": case["ground_truth_intent"],
                    "items": case["ground_truth_items"],
                }
            )

        print(f"Loaded {len(test_set)} test cases for {brand}")
        return test_set, ground_truth_data

    except Exception as e:
        logger.error(f"Failed to load test data for {brand}: {e}")
        return None, None


def get_fallback_data(brand: str):
    """Get fallback test data and task prompt for brand"""
    task_prompts = {
        "gap": "Casual everyday clothing and family apparel assistant for Gap brand",
        "gucci": "Luxury fashion and premium goods assistant for Gucci brand",
        "zara": "Trendy fast fashion and contemporary style assistant for Zara brand",
        "patagonia": "Sustainable outdoor gear and environmental fashion assistant for Patagonia brand",
    }

    test_sets = {
        "gap": [
            "I'm looking for basic jeans in size 32",
            "What casual shirts do you have for work?",
            "Do you have kids clothing on sale?",
            "I need affordable everyday basics",
            "What's your size range for women's clothing?",
        ],
        "default": [
            "I'm looking for new clothes",
            "What products do you recommend?",
            "Can you help me find something stylish?",
            "What's on sale right now?",
            "I need help with sizing",
        ],
    }

    task_prompt = task_prompts.get(
        brand.lower(), f"Fashion and retail assistant for {brand} brand"
    )
    test_set = test_sets.get(brand.lower(), test_sets["default"])

    return task_prompt, test_set


def save_configuration(
    brand: str,
    strategy: str,
    best_config: AgentConfig,
    configs: list,
    metrics,
    dry_run: bool = False,
    visualize: bool = False,
):
    """Save configuration to JSON file with trajectory data"""
    config_output_path = (
        f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}.json"
    )

    try:
        from dataclasses import asdict

        # Create clean configuration list (avoiding duplication)
        config_list = [
            {
                "index": i,
                "pipeline_type": config.pipeline_type,
                "target_brand": config.brand,  # Renamed from "brand" for clarity
                "components": config.components,
                "performance": {
                    "workflow": {
                        # Final pipeline output metrics
                        "precision": getattr(config, "precision", None),
                        "recall": getattr(config, "recall", None),
                        "f1_score": getattr(config, "f1_score", None),
                        "exact_match_ratio": getattr(config, "exact_match_ratio", None),
                        "jaccard_similarity": getattr(
                            config, "jaccard_similarity", None
                        ),
                        "total_test_cases": getattr(config, "total_test_cases", None),
                        # Timing and cost metrics
                        "avg_latency_s": config.latency_s,
                        "total_latency_s": config.total_latency_s,
                        "avg_cost_usd_per_workflow": config.avg_cost_usd_per_workflow,
                        "total_cost_usd": config.total_cost_usd,
                    },
                    "components": getattr(config, "component_metrics", {}),
                },
                "similarity_score": config.similarity_score,
                "workflow_mapping": config.workflow_vertex_mapping,
            }
            for i, config in enumerate(configs[:10])  # Top 10 configs
        ]

        output = {
            "metadata": {
                "target_brand": brand,  # Renamed for clarity
                "search_strategy": strategy,
                "timestamp": time.time(),
                "search_duration_seconds": metrics.search_duration_seconds,
                "total_configurations_tried": metrics.total_configurations_tried,
                "total_possible_combinations": metrics.total_possible_combinations,
                "duplicate_configs_skipped": metrics.duplicate_configs_skipped,
                "search_completion_percentage": (
                    (
                        metrics.total_configurations_tried
                        / metrics.total_possible_combinations
                        * 100
                    )
                    if metrics.total_possible_combinations
                    and metrics.total_possible_combinations > 0
                    else None
                ),
            },
            "configurations": config_list,
            "best_configuration_index": 0 if configs else None,
            "search_trajectory": metrics.config_evaluations,
            "summary": {
                "recommended_pipeline": (
                    best_config.pipeline_type if best_config else None
                ),
                "recommended_brand": best_config.brand if best_config else brand,
                "expected_f1_score": (
                    f"{best_config.f1_score:.3f}"
                    if best_config
                    and hasattr(best_config, "f1_score")
                    and best_config.f1_score
                    else None
                ),
                "expected_precision": (
                    f"{best_config.precision:.3f}"
                    if best_config
                    and hasattr(best_config, "precision")
                    and best_config.precision
                    else None
                ),
                "expected_recall": (
                    f"{best_config.recall:.3f}"
                    if best_config
                    and hasattr(best_config, "recall")
                    and best_config.recall
                    else None
                ),
                "expected_cost_per_run": (
                    f"${best_config.avg_cost_usd_per_workflow:.4f}"
                    if best_config and best_config.avg_cost_usd_per_workflow
                    else None
                ),
                "expected_latency_s": (
                    f"{best_config.latency_s:.2f}s"
                    if best_config and best_config.latency_s
                    else None
                ),
                "configurations_evaluated": metrics.total_configurations_tried,
                "constraints_met": len(configs) if configs else 0,
            },
        }

        with open(config_output_path, "w") as f:
            json.dump(output, f, indent=2, default=str)

        # Cleanup progress file and create completion marker
        progress_filename = (
            f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}_progress.json"
        )
        try:
            if os.path.exists(progress_filename):
                # Update progress file to show completion
                progress_data = {
                    "metadata": {
                        "target_brand": brand,
                        "search_strategy": strategy,
                        "timestamp": time.time(),
                        "search_duration_seconds": metrics.search_duration_seconds,
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "last_update": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "status": "COMPLETED",
                    },
                    "final_results": {
                        "best_f1_score": (
                            best_config.f1_score
                            if best_config and hasattr(best_config, "f1_score")
                            else None
                        ),
                        "configurations_evaluated": len(configs),
                        "final_config_path": config_output_path,
                    },
                }
                with open(progress_filename, "w") as pf:
                    json.dump(progress_data, pf, indent=2, default=str)
                print(f"📊 Progress file updated: {progress_filename}")
        except Exception as e:
            logger.warning(f"Could not update progress file: {e}")

        print(f"Configuration saved to: {config_output_path}")
        print(
            f"📊 Includes trajectory data for {len(metrics.config_evaluations)} evaluations"
        )

        # Create visualization if requested
        if visualize:
            try:
                result = create_search_visualization(output, brand, strategy, dry_run)
                if result:
                    json_path, plot_path = result
                    print(f"📈 Enhanced JSON saved to: {json_path}")
                    if plot_path:
                        print(f"📊 Trajectory plot saved to: {plot_path}")
                    else:
                        print("📊 Plot creation skipped (dry run mode)")
                else:
                    print("⚠️  Visualization creation failed")
            except Exception as e:
                print(f"⚠️  Visualization error: {e}")

        return config_output_path

    except Exception as e:
        logger.error(f"Could not save configuration: {e}")
        return None


def check_constraints(config: AgentConfig, constraints: dict) -> dict:
    """Check which constraints are satisfied by the configuration"""
    results = {}

    # Use new latency and cost metrics
    if config.latency_s:
        # Convert seconds to milliseconds for constraint checking
        latency_ms = config.latency_s * 1000
        results["latency"] = latency_ms <= constraints.get(
            "max_latency_ms", float("inf")
        )

    if config.avg_cost_usd_per_workflow:
        results["cost"] = config.avg_cost_usd_per_workflow <= constraints.get(
            "max_cost_per_run_usd", float("inf")
        )

    # Use F1-score as primary metric for constraint checking
    if hasattr(config, "f1_score") and config.f1_score is not None:
        results["f1_score"] = config.f1_score >= constraints.get("min_f1_score", 0)

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Onboard a new brand using agent config search"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--strategy",
        choices=["exhaustive_search", "input_similarity", "enhanced_similarity", "hybrid_similarity"],
        default="enhanced_similarity",
        help="Search strategy: exhaustive_search (exhaustive), input_similarity (input semantic), enhanced_similarity (multi-factor similarity), hybrid_similarity (similarity-guided search) (default: enhanced_similarity)",
    )
    parser.add_argument(
        "--budget", type=int, default=10, help="Max configurations to try (default: 10)"
    )
    parser.add_argument(
        "--test-size", type=int, default=10, help="Number of test cases (default: 10)"
    )
    parser.add_argument(
        "--config",
        default="workload/brand_concierge/configs/registry_config.yaml",
        help="Path to registry config",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Enable dry-run mode - generate configurations without running evaluation",
    )
    parser.add_argument(
        "--include-target-brand-components",
        action="store_true",
        help="Allow using existing brand-specific components in search (default: exclude them)",
    )
    parser.add_argument(
        "--visualize",
        action="store_true",
        help="Generate search trajectory visualization plots and enhanced JSON output",
    )

    args = parser.parse_args()

    print(f"🚀 Starting brand onboarding for: {args.brand.upper()}")
    print(f"Strategy: {args.strategy}, Budget: {args.budget}")
    print(f"🔧 Using modern ProductRetriever with S1-S4 strategies")
    print(f"🔧 Using 4-bucket modular NER system")

    # Load registry
    registry = Registry.from_config(args.config)
    print(f"✅ Registry loaded with {len(registry.components)} components")

    # Create component mapping for brand_concierge workload with modern interfaces
    component_mapping = ComponentMapping(
        required_capabilities=[
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ],
        capability_to_role_mapping={
            "intent_classifier": "intent_classifier",
            "named_entity_recognition": "ner",  # Uses 4-bucket modular NER system
            "retrieval": "retriever",  # Uses ProductRetriever with S1-S4 strategies
        },
    )

    # Load test data
    test_set, ground_truth_data = load_brand_test_data(args.brand, args.test_size)

    if test_set is None:
        task_prompt, test_set = get_fallback_data(args.brand)
        ground_truth_data = None
        print(f"⚠️  Using fallback data for {args.brand}")
    else:
        task_prompts = {
            "gap": "Casual everyday clothing and family apparel assistant for Gap brand",
            "gucci": "Luxury fashion and premium goods assistant for Gucci brand",
            "zara": "Trendy fast fashion and contemporary style assistant for Zara brand",
            "patagonia": "Sustainable outdoor gear and environmental fashion assistant for Patagonia brand",
        }
        task_prompt = task_prompts.get(
            args.brand.lower(), f"Fashion assistant for {args.brand}"
        )

    # Define constraints (relaxed for better trajectory capture)
    constraints = {
        "max_latency_ms": 10000,  # 10 seconds - very permissive for development
        "max_cost_per_run_usd": 1.0,  # $1 per run - very permissive
        "min_f1_score": 0.01,  # 1% F1-score minimum - very permissive to capture all configs
    }

    # Set up debug logging for evaluation
    log_filename, csv_filename = setup_debug_logging(
        args.brand, args.strategy, args.dry_run
    )

    # Run search
    try:
        if args.dry_run:
            print(f"\n🔍 DRY RUN: Generating configurations without evaluation...")
        else:
            print(f"\n🔍 Searching for optimal configurations...")

        logger.info(f"Starting search for {args.brand} with strategy {args.strategy}")
        logger.info(f"Budget: {args.budget}, Test size: {args.test_size}")
        logger.info(
            f"Exclude target brand components: {not args.include_target_brand_components}"
        )
        logger.info(f"Constraints: {constraints}")

        # Initialize brand-specific utilities
        brand_mappings = BrandConciergeMappings()

        configs, search_metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy=args.strategy,
            budget=args.budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=args.dry_run,
            exclude_target_brand_components=not args.include_target_brand_components,
            target_brand=args.brand,
            # Brand-specific interfaces
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=brand_mappings,
            heuristic_rules=brand_mappings.HEURISTIC_RULES,
        )

        # Display results
        print(f"\n{'='*60}")
        print(f"RESULTS FOR {args.brand.upper()}")
        print(f"{'='*60}")

        if not configs:
            print("❌ No configurations met the constraints!")
            print(
                f"⚠️  But {search_metrics.total_configurations_tried} configurations were evaluated"
            )
        else:
            print(f"✅ Found {len(configs)} valid configurations")

        print(f"Search time: {search_metrics.search_duration_seconds:.2f}s")

        # Show exhaustive search completion information
        if search_metrics.total_possible_combinations is not None:
            completion_pct = (
                search_metrics.total_configurations_tried
                / search_metrics.total_possible_combinations
            ) * 100
            print(
                f"📊 Search completion: {search_metrics.total_configurations_tried}/{search_metrics.total_possible_combinations} ({completion_pct:.1f}%)"
            )

            if (
                search_metrics.total_configurations_tried
                >= search_metrics.total_possible_combinations
            ):
                print(
                    "🎯 Exhaustive search completed - all unique combinations evaluated!"
                )
            elif (
                args.budget and search_metrics.total_configurations_tried >= args.budget
            ):
                print(f"🛑 Budget limit reached ({args.budget} configurations)")
            else:
                print("⚠️  Search terminated early (error or constraint)")

        if search_metrics.duplicate_configs_skipped > 0:
            print(
                f"⚠️  Skipped {search_metrics.duplicate_configs_skipped} duplicate configurations"
            )

        # Show top configurations (if any)
        if configs:
            print(f"\n📊 TOP CONFIGURATIONS:")
            for i, config in enumerate(configs[:3], 1):
                print(
                    f"\n{i}. {config.pipeline_type.upper()} Pipeline ({config.brand})"
                )
                components_str = ", ".join(
                    f"{role}:{comp_id}" for role, comp_id in config.components.items()
                )
                print(f"   Components: {components_str}")

                # Show modern component strategy info
                retriever_id = config.components.get("retriever", "") or ""
                ner_id = config.components.get("ner", "") or ""
                if retriever_id and "retriever" in retriever_id:
                    print(
                        f"   🔄 Retriever Strategy: S4 (Hybrid) - Best performing in notebook tests"
                    )
                if ner_id and "ner" in ner_id:
                    ner_variant = (
                        "gucci"
                        if "gucci" in ner_id
                        else (
                            "zara"
                            if "zara" in ner_id
                            else "patagonia" if "patagonia" in ner_id else "generic"
                        )
                    )
                    print(
                        f"   🏷️  NER Variant: {ner_variant.title()} - 4-bucket modular system"
                    )

                if args.dry_run:
                    print("   🔍 DRY RUN - No performance metrics available")
                    if hasattr(config, "similarity_score") and config.similarity_score:
                        print(f"   🎯 Similarity Score: {config.similarity_score:.2f}")
                else:
                    # Workflow-level metrics (final pipeline output)
                    print("   🔄 WORKFLOW METRICS:")
                    if hasattr(config, "f1_score") and config.f1_score is not None:
                        print(
                            f"      🎯 F1-Score: {config.f1_score:.3f} (P: {config.precision:.3f}, R: {config.recall:.3f})"
                        )
                    if (
                        hasattr(config, "exact_match_ratio")
                        and config.exact_match_ratio is not None
                    ):
                        print(
                            f"      ✅ Exact Match: {config.exact_match_ratio:.3f}, Jaccard: {config.jaccard_similarity:.3f}"
                        )

                    # Timing and cost metrics
                    if config.latency_s:
                        print(
                            f"      ⏱️  Avg Latency: {config.latency_s:.2f}s (Total: {config.total_latency_s:.2f}s)"
                        )
                    if config.avg_cost_usd_per_workflow:
                        print(
                            f"      💰 Avg Cost: ${config.avg_cost_usd_per_workflow:.4f} (Total: ${config.total_cost_usd:.4f})"
                        )

                    # Component-level metrics
                    if (
                        hasattr(config, "component_metrics")
                        and config.component_metrics
                    ):
                        print("   🔧 COMPONENT METRICS:")
                        comp_metrics = config.component_metrics

                        # Intent classifier
                        if "intent_classifier" in comp_metrics:
                            ic_metrics = comp_metrics["intent_classifier"]
                            print(
                                f"      🧠 Intent Classifier: {ic_metrics.get('accuracy', 0):.3f} accuracy"
                            )

                        # NER
                        if "ner" in comp_metrics:
                            ner_metrics = comp_metrics["ner"]
                            print(
                                f"      🏷️  NER: {ner_metrics.get('avg_entities_extracted', 0):.1f} avg entities/input"
                            )

                        # Retriever
                        if "retriever" in comp_metrics:
                            ret_metrics = comp_metrics["retriever"]
                            print(
                                f"      🔍 Retriever: {ret_metrics.get('avg_products_retrieved', 0):.1f} avg products, F1: {ret_metrics.get('f1_score', 0):.3f}"
                            )
                    else:
                        print("   🔧 COMPONENT METRICS: Not available")

                    # Check constraints
                    constraint_results = check_constraints(config, constraints)
                    status_symbols = [
                        "✅" if passed else "❌"
                        for passed in constraint_results.values()
                    ]
                    print(
                        f"   Constraints: {' '.join(status_symbols)} (latency/cost/f1-score)"
                    )

        # Configuration recommendation and saving
        best_config = configs[0] if configs else None

        if best_config:
            print(f"\n🏆 RECOMMENDED CONFIGURATION:")
            print(f"Pipeline: {best_config.pipeline_type}")
            print(f"Brand: {best_config.brand}")
            if args.dry_run:
                print(
                    "DRY RUN - Performance metrics would be calculated during actual execution"
                )
            elif hasattr(best_config, "f1_score") and best_config.f1_score:
                print(f"Expected Performance: F1-Score {best_config.f1_score:.3f}")
        else:
            print(
                f"\n⚠️  No configurations met constraints, but saving trajectory data..."
            )

        # Always save configuration trajectory (even if no valid configs)
        saved_path = save_configuration(
            args.brand,
            args.strategy,
            best_config,
            configs,
            search_metrics,
            args.dry_run,
            args.visualize,
        )
        if saved_path:
            print(f"💾 Configuration saved to: {saved_path}")
            print(
                f"📊 Includes trajectory data for {search_metrics.total_configurations_tried} evaluations"
            )

        # Inform about debug logs
        print(f"\n🔍 DEBUG LOGS SAVED:")
        print(f"   Detailed log: {log_filename}")
        print(f"   CSV log: {csv_filename}")
        print(
            f"   📝 Use these logs to analyze evaluation details and component behavior"
        )

        if best_config:
            print(
                f"\n💡 Ready to deploy {best_config.pipeline_type} pipeline for {args.brand}"
            )
        else:
            print(
                f"\n💡 Consider relaxing constraints or reviewing {search_metrics.total_configurations_tried} evaluated configurations in saved file"
            )

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        logger.error(f"Search execution failed: {e}")


if __name__ == "__main__":
    main()

```

```python
"""
Configuration generation logic for agent search.
"""

import itertools
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import AgentConfig, ComponentMapping

logger = logging.getLogger(__name__)


class ConfigurationGenerator:
    """Generates agent configurations based on available components"""

    def __init__(self, registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping

    def generate_all_configurations(
        self,
        target_brand: Optional[str] = None,
        exclude_target_brand_components: bool = True,
        pipeline_types: Optional[List[str]] = None,
    ) -> List[AgentConfig]:
        """Generate all possible component combinations"""
        if pipeline_types is None:
            # When components are pre-decided, only manual pipeline makes sense
            # Random and heuristics pipelines ignore the specific component IDs
            pipeline_types = ["manual"]

        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        configurations = []

        # Create ordered list of capabilities and their components
        capabilities = self.component_mapping.required_capabilities
        capability_components = [components_by_capability[cap] for cap in capabilities]

        for combo in itertools.product(*capability_components):
            # Build components dictionary mapping roles to component IDs
            components_dict = {}
            for i, capability in enumerate(capabilities):
                role = self.component_mapping.get_role_for_capability(capability)
                component_id = combo[i]
                components_dict[role] = component_id

            for pipeline_type in pipeline_types:
                config = AgentConfig(
                    pipeline_type=pipeline_type,
                    brand=target_brand or "unknown",
                    components=components_dict,
                    search_strategy="exhaustive_search",
                )
                configurations.append(config)

        return configurations

    def generate_similarity_based_configurations(
        self,
        similar_brands: List[Tuple[str, float]],
        component_selector,
        target_brand: Optional[str] = None,
    ) -> List[AgentConfig]:
        """Generate configurations based on similarity to existing brands"""
        configurations = []

        for brand, similarity_score in similar_brands:
            # Use component selector to choose optimal components for this brand
            components_dict = component_selector.select_components_for_brand(
                brand, self.registry, self.component_mapping.required_capabilities
            )

            config = AgentConfig(
                pipeline_type="manual",
                brand=target_brand or brand,
                components=components_dict,
                search_strategy="enhanced_similarity",
                similarity_score=round(similarity_score, 2),
            )
            configurations.append(config)

        return configurations

    def _group_components_by_capability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Dict[str, List[str]]:
        """Group components by capability with optional brand filtering"""
        components_by_capability = {}
        for capability in self.component_mapping.required_capabilities:
            available_components = []
            for comp in self.registry.components:
                if capability not in comp.capabilities:
                    continue

                # Filter out target brand components if requested
                if (
                    exclude_target_brand_components
                    and target_brand
                    and hasattr(comp, "brand")
                    and comp.brand == target_brand
                ):
                    continue

                available_components.append(comp.id)

            components_by_capability[capability] = available_components
        return components_by_capability

    def calculate_total_combinations(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> int:
        """Calculate total possible combinations from components by capability"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        if not components_by_capability:
            return 0

        total = 1
        for capability, components in components_by_capability.items():
            total *= len(components)

        return total

    def validate_capabilities_availability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Validate that all required capabilities have available components"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        missing_capabilities = []
        for capability in self.component_mapping.required_capabilities:
            available_components = components_by_capability.get(capability, [])
            if not available_components:
                missing_capabilities.append(capability)

        if missing_capabilities:
            filter_desc = (
                f" (excluding target brand '{target_brand}' components)"
                if exclude_target_brand_components and target_brand
                else ""
            )
            raise ValueError(
                f"No components available for required capabilities: {missing_capabilities}{filter_desc}. "
                f"Please ensure components with these capabilities are available in the registry."
            )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        # Handle legacy strategy names for backwards compatibility
        strategy_mapping = {
            "strategy_0": "exhaustive_search",
            "strategy_1a": "input_similarity", 
            "strategy_1": "enhanced_similarity",
            "strategy_2": "hybrid_similarity"
        }
        
        if search_strategy in strategy_mapping:
            logger.warning(f"Using legacy strategy name '{search_strategy}', please update to '{strategy_mapping[search_strategy]}'")
            search_strategy = strategy_mapping[search_strategy]
        
        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

---

**User**

I still see this occurance of old nomenclature. please fix and ensure all strategy name uses adopt the new nomenclature. Deprecate and remove the old nomenclature. search_strategy: str = "strategy_0" in searcher.py

---

**Cursor**

You're right! I can see the old strategy names are still present in the searcher.py file. Let me fix that and ensure all occurrences use the new meaningful strategy names.

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "strategy_0":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "strategy_1a":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "strategy_1":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "strategy_2":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="strategy_0",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        # Handle legacy strategy names for backwards compatibility
        strategy_mapping = {
            "strategy_0": "exhaustive_search",
            "strategy_1a": "input_similarity",
            "strategy_1": "enhanced_similarity",
            "strategy_2": "hybrid_similarity",
        }

        if search_strategy in strategy_mapping:
            logger.warning(
                f"Using legacy strategy name '{search_strategy}', please update to '{strategy_mapping[search_strategy]}'"
            )
            search_strategy = strategy_mapping[search_strategy]

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "strategy_0":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "strategy_1a":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "strategy_1":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "strategy_2":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="strategy_0",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        # Handle legacy strategy names for backwards compatibility
        strategy_mapping = {
            "strategy_0": "exhaustive_search",
            "strategy_1a": "input_similarity",
            "strategy_1": "enhanced_similarity",
            "strategy_2": "hybrid_similarity",
        }

        if search_strategy in strategy_mapping:
            logger.warning(
                f"Using legacy strategy name '{search_strategy}', please update to '{strategy_mapping[search_strategy]}'"
            )
            search_strategy = strategy_mapping[search_strategy]

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="strategy_0",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        # Handle legacy strategy names for backwards compatibility
        strategy_mapping = {
            "strategy_0": "exhaustive_search",
            "strategy_1a": "input_similarity",
            "strategy_1": "enhanced_similarity",
            "strategy_2": "hybrid_similarity",
        }

        if search_strategy in strategy_mapping:
            logger.warning(
                f"Using legacy strategy name '{search_strategy}', please update to '{strategy_mapping[search_strategy]}'"
            )
            search_strategy = strategy_mapping[search_strategy]

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="strategy_0",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        # Handle legacy strategy names for backwards compatibility
        strategy_mapping = {
            "strategy_0": "exhaustive_search",
            "strategy_1a": "input_similarity",
            "strategy_1": "enhanced_similarity",
            "strategy_2": "hybrid_similarity",
        }

        if search_strategy in strategy_mapping:
            logger.warning(
                f"Using legacy strategy name '{search_strategy}', please update to '{strategy_mapping[search_strategy]}'"
            )
            search_strategy = strategy_mapping[search_strategy]

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

Perfect! I've successfully updated all the strategy names throughout the codebase to use meaningful, descriptive names instead of the cryptic numbered system. Here's a comprehensive summary of the changes:

## Strategy Name Updates

**Old → New Strategy Names:**
- `strategy_0` → `exhaustive_search` - Systematic evaluation of all possible combinations
- `strategy_1a` → `input_similarity` - Pure input distribution comparison
- `strategy_1` → `enhanced_similarity` - Multi-factor similarity (top 2 brands)
- `strategy_2` → `hybrid_similarity` - Similarity-guided comprehensive search

## Files Updated

1. **`run_full_search_suite.py`:**
   - ✅ Updated `STRATEGY_CONFIGS` dictionary keys
   - ✅ Updated validation logic for strategy-specific checks
   - ✅ Updated strategy iteration order in recommendations

2. **`src/amosaic/search/searcher.py`:**
   - ✅ Updated default parameter values to use `exhaustive_search`
   - ✅ Added backwards compatibility mapping with deprecation warnings
   - ✅ Updated all strategy checks to use new names
   - ✅ Updated example code in docstrings

3. **`src/amosaic/search/strategies.py`:**
   - ✅ Updated `SearchMetrics` strategy names in all classes
   - ✅ Updated progress tracker save calls to use new names

4. **`onboard_new_brand.py`:**
   - ✅ Updated argument parser choices to use new names
   - ✅ Updated default strategy to `enhanced_similarity`
   - ✅ Updated help text descriptions

5. **`src/amosaic/search/generator.py`:**
   - ✅ Updated hardcoded strategy references

## Backwards Compatibility

I've implemented a **deprecation system** that:
- ✅ **Maintains backwards compatibility** - old strategy names still work
- ✅ **Issues deprecation warnings** when old names are used
- ✅ **Automatically maps** old names to new ones
- ✅ **Encourages migration** to the new naming system

Example warning message:
```
WARNING: Using legacy strategy name 'strategy_0', please update to 'exhaustive_search'
```

## Benefits

1. **🔍 Better Interpretability**: Strategy names now clearly describe their purpose
2. **📚 Self-Documenting**: No need to memorize what `strategy_1a` does
3. **🛡️ Backwards Compatibility**: Existing code continues to work with warnings
4. **📈 Improved UX**: Logs and output are much more readable
5. **🔧 Easier Debugging**: Strategy behavior is clear from the name

## Next Steps

The system now uses meaningful strategy names throughout while maintaining full backwards compatibility. Users can gradually migrate their code to use the new names, and the old numbered system will eventually be fully deprecated.

All strategy name references have been successfully updated to the new meaningful nomenclature! 🎉

```plaintext
WARNING: Using legacy strategy name 'strategy_0', please update to 'exhaustive_search'
```

---

**User**

I want to drop this backward compatibility. if search strategy is not found, list out the options and thow an error.



---

**Cursor**

Perfect! Let's remove the backwards compatibility and provide a clear error message with the available strategy options instead.

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Available strategies
        available_strategies = [
            "exhaustive_search",
            "input_similarity", 
            "enhanced_similarity",
            "hybrid_similarity"
        ]

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

```python
"""
Main agent configuration searcher that coordinates all search components.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

from .core import (
    AgentConfig,
    ComponentMapping,
    SearchMetrics,
    IntentMapper,
    ProductExtractor,
    ComponentSelector,
    ProgressTracker,
    ConfigurationTemplates,
)
from .strategies import (
    ExhaustiveSearchStrategy,
    InputSemanticSimilarityStrategy,
    SimilarityBasedSearchStrategy,
    HybridSimilaritySearchStrategy,
)

logger = logging.getLogger(__name__)


class AgentConfigSearcher:
    """
    Main class for searching optimal agent configurations.

    This class is completely generic and accepts interfaces for use-case specific behavior.
    All brand-specific or domain-specific logic should be provided via the constructor
    parameters or passed in through the search method.
    """

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        intent_mapper: Optional[IntentMapper] = None,
        product_extractor: Optional[ProductExtractor] = None,
        component_selector: Optional[ComponentSelector] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        configuration_templates: Optional[ConfigurationTemplates] = None,
        heuristic_rules: Optional[Dict[str, List[str]]] = None,
    ):
        """
        Initialize the searcher with generic interfaces.

        Args:
            registry: Component registry
            component_mapping: Capability to role mapping
            intent_mapper: Interface for mapping intent IDs to labels (use-case specific)
            product_extractor: Interface for extracting product names (use-case specific)
            component_selector: Interface for selecting optimal components (use-case specific)
            progress_tracker: Interface for tracking and saving progress (use-case specific)
            configuration_templates: Interface for configuration templates (use-case specific)
            heuristic_rules: Optional heuristic rules for certain pipeline types
        """
        self.registry = registry
        self.component_mapping = component_mapping
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.component_selector = component_selector
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.heuristic_rules = heuristic_rules or {}

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        search_strategy: str = "exhaustive_search",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """
        Main search function for optimal agent configurations.

        This method is completely generic and delegates to strategy implementations.
        All use-case specific behavior is handled through the interfaces provided
        in the constructor.
        """

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Available strategies
        available_strategies = [
            "exhaustive_search",
            "input_similarity", 
            "enhanced_similarity",
            "hybrid_similarity"
        ]

        # Select and execute search strategy
        if search_strategy == "exhaustive_search":
            strategy = ExhaustiveSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                heuristic_rules=self.heuristic_rules,
            )
        elif search_strategy == "input_similarity":
            strategy = InputSemanticSimilarityStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "enhanced_similarity":
            strategy = SimilarityBasedSearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
            )
        elif search_strategy == "hybrid_similarity":
            strategy = HybridSimilaritySearchStrategy(
                intent_mapper=self.intent_mapper,
                product_extractor=self.product_extractor,
                progress_tracker=self.progress_tracker,
                configuration_templates=self.configuration_templates,
                component_selector=self.component_selector,
                heuristic_rules=self.heuristic_rules,
            )
        else:
            raise ValueError(
                f"Unknown search strategy: '{search_strategy}'. "
                f"Available strategies: {', '.join(available_strategies)}. "
                f"Strategy descriptions:\n"
                f"  - exhaustive_search: Systematic evaluation of all possible combinations\n"
                f"  - input_similarity: Pure input distribution comparison\n" 
                f"  - enhanced_similarity: Multi-factor similarity (top 2 brands)\n"
                f"  - hybrid_similarity: Similarity-guided comprehensive search"
            )

        # Execute search
        configs, metrics = strategy.search(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=self.registry,
            component_mapping=self.component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
            **kwargs,
        )

        # Record total search time
        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        return configs, metrics


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "exhaustive_search",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    intent_mapper: Optional[IntentMapper] = None,
    product_extractor: Optional[ProductExtractor] = None,
    component_selector: Optional[ComponentSelector] = None,
    progress_tracker: Optional[ProgressTracker] = None,
    configuration_templates: Optional[ConfigurationTemplates] = None,
    heuristic_rules: Optional[Dict[str, List[str]]] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """
    Convenience function for searching agent configurations.

    This is the main entry point for the generic search functionality.
    All use-case specific behavior should be provided through the interface parameters.

    Example usage for brand_concierge:

        from workload.brand_concierge.search_utils import (
            BrandConciergeIntentMapper,
            BrandConciergeProductExtractor,
            BrandConciergeComponentSelector,
            BrandConciergeProgressTracker,
            BrandConciergeMappings
        )

        configs, metrics = search_agent_config(
            task_prompt=task_prompt,
            test_set=test_set,
            registry=registry,
            component_mapping=component_mapping,
            search_strategy="exhaustive_search",
            intent_mapper=BrandConciergeIntentMapper(),
            product_extractor=BrandConciergeProductExtractor(),
            component_selector=BrandConciergeComponentSelector(),
            progress_tracker=BrandConciergeProgressTracker(),
            configuration_templates=BrandConciergeMappings(),
            heuristic_rules=BrandConciergeMappings.HEURISTIC_RULES,
            target_brand="gap"
        )
    """
    searcher = AgentConfigSearcher(
        registry=registry,
        component_mapping=component_mapping,
        intent_mapper=intent_mapper,
        product_extractor=product_extractor,
        component_selector=component_selector,
        progress_tracker=progress_tracker,
        configuration_templates=configuration_templates,
        heuristic_rules=heuristic_rules,
    )

    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )

```

Let me create a simple test to demonstrate the new error handling:

```python
#!/usr/bin/env python3
"""
Test script to demonstrate the new strategy error handling
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

def test_strategy_error():
    """Test what happens when an invalid strategy is provided"""
    
    try:
        from src.amosaic.search.searcher import AgentConfigSearcher
        
        # Create a minimal searcher
        searcher = AgentConfigSearcher(
            registry=None,  # Simplified for demo
            component_mapping=None,
        )
        
        # Try to use an old strategy name
        searcher.search_agent_config(
            task_prompt="test",
            test_set=["test"],
            search_strategy="strategy_0",  # This should now fail
            dry_run=True
        )
        
    except ValueError as e:
        print("✅ NEW ERROR MESSAGE:")
        print("=" * 60)
        print(str(e))
        print("=" * 60)
        return True
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False
    
    print("❌ No error was raised - this shouldn't happen")
    return False

if __name__ == "__main__":
    print("🧪 Testing new strategy error handling...")
    test_strategy_error()
```

Perfect! Here's a summary of the changes I made to remove backwards compatibility and provide better error handling:

## 🚀 Changes Made

### ✅ **Removed Backwards Compatibility**
- **Deleted** the legacy strategy mapping that automatically converted old names
- **Removed** deprecation warnings
- **Eliminated** automatic fallback behavior

### ✅ **Enhanced Error Handling**
- **Added** comprehensive error message that lists all available strategies
- **Included** strategy descriptions in the error message
- **Made** it clear what options are valid

### ✅ **New Error Message Format**
When an invalid strategy is provided, users now get:

```
ValueError: Unknown search strategy: 'strategy_0'. 
Available strategies: exhaustive_search, input_similarity, enhanced_similarity, hybrid_similarity. 
Strategy descriptions:
  - exhaustive_search: Systematic evaluation of all possible combinations
  - input_similarity: Pure input distribution comparison
  - enhanced_similarity: Multi-factor similarity (top 2 brands)
  - hybrid_similarity: Similarity-guided comprehensive search
```

## 🎯 Benefits

1. **🔥 Forces Migration**: No more silent acceptance of old names
2. **📚 Educational**: Users learn about all available strategies when they make a mistake
3. **🧹 Cleaner Code**: Removed the backwards compatibility mapping code
4. **🎯 Clear Guidance**: Error message provides both options and descriptions
5. **⚡ Fail Fast**: Immediate feedback on invalid strategy names

## 📋 What This Means

- **Old strategy names** (`strategy_0`, `strategy_1a`, `strategy_1`, `strategy_2`) **will now fail immediately**
- **Users get helpful guidance** on what strategies are available
- **No more confusion** about deprecated vs. current naming
- **Code is cleaner** without backwards compatibility logic

```plaintext
ValueError: Unknown search strategy: 'strategy_0'. 
Available strategies: exhaustive_search, input_similarity, enhanced_similarity, hybrid_similarity. 
Strategy descriptions:
  - exhaustive_search: Systematic evaluation of all possible combinations
  - input_similarity: Pure input distribution comparison
  - enhanced_similarity: Multi-factor similarity (top 2 brands)
  - hybrid_similarity: Similarity-guided comprehensive search
```

## ✅ **Migration Complete!**

The backwards compatibility has been successfully removed. Now when users provide invalid strategy names, they'll get a comprehensive error message with:

- **List of valid strategies** 
- **Clear descriptions** of what each strategy does
- **No automatic fallback** - forces users to update their code

This approach provides a much better developer experience by being both strict about correct usage and educational about available options! 🎉

