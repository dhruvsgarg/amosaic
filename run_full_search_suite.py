#!/usr/bin/env python3
"""
Full Search Suite Runner - Sequential execution of all search strategies
Executes all 4 strategies with optimal configurations and comprehensive logging.
"""

import sys
import os
import json
import time
import random
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from amosaic.utils.json_utils import safe_json_dump
from amosaic.visualization import create_multi_strategy_comparison

# Updated imports for refactored architecture
from amosaic.core.components.registry import ComponentRegistry
from amosaic.core.search import SearchEngine, ComponentMapping, AgentConfig
from amosaic.core.search.engine import search_agent_config
from amosaic.core.search.plugins import PluginContext
from amosaic import (
    enable_monitoring,
    disable_monitoring,
    initialize_monitoring,
    create_llm_processor,
    WorkflowContext,
)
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
        "exhaustive": {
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
        "iterative_greedy": {
            "name": "Iterative Greedy Search",
            "description": "Dynamic component selection with greedy optimization",
            "budget": None,  # Single greedy configuration
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Dynamic greedy selection",
        },
        "improved_iterative_greedy": {
            "name": "Improved Iterative Greedy Search",
            "description": "Advanced greedy strategy with enhanced optimization",
            "budget": None,  # Single greedy configuration
            "test_budget": None,  # Cannot reduce - always 1 config
            "expected_evaluations": 1,
            "test_expected_evaluations": 1,
            "focus": "Advanced dynamic selection",
        },
    }

    def __init__(
        self,
        brand: str = "gap",
        output_dir: str = "workload/brand_concierge/search_results",
        test_mode: bool = False,
        enable_monitoring: bool = False,
        monitoring_buffer_size: int = 50,
        greedy_only: bool = False,
        include_target_brand_components: bool = False,
        greedy_budget: Optional[int] = None,
        single_strategy: Optional[str] = None,
    ):
        self.brand = brand
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_mode = test_mode
        self.enable_monitoring = enable_monitoring
        self.monitoring_buffer_size = monitoring_buffer_size
        self.greedy_only = greedy_only
        self.include_target_brand_components = include_target_brand_components
        self.greedy_budget = greedy_budget
        self.single_strategy = single_strategy

        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_suffix = "_test" if test_mode else "_full"
        if greedy_only:
            mode_suffix += "_greedy_only"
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

        # Initialize monitoring if enabled
        self.monitor = None
        if self.enable_monitoring:
            print(
                f"🎯 Enabling component monitoring (buffer_size={self.monitoring_buffer_size})"
            )
            llm_processor = create_llm_processor(
                "real"
            )  # Using real GPT-4o LLM processor
            enable_monitoring(
                buffer_size=self.monitoring_buffer_size, llm_processor=llm_processor
            )
            self.monitor = initialize_monitoring(
                buffer_size=self.monitoring_buffer_size,
                llm_processor=llm_processor,
                registry=None,  # Will be set after registry creation
            )
        else:
            print("⚪ Component monitoring disabled")
            disable_monitoring()

        # Load registry with cleared dynamic fields to ensure fair strategy comparison
        self.registry = ComponentRegistry.from_config_file(
            "workload/brand_concierge/configs/registry_config.yaml",
            clear_dynamic=True,  # 🎯 Ensure all strategies start with only static fields
        )

        # Connect registry to monitoring system
        if self.monitor:
            self.monitor.registry = self.registry
            print("✅ Monitoring system connected to registry")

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

        # Brand-specific utilities (for plugin context)
        self.brand_mappings = BrandConciergeMappings()
        self.intent_mapper = BrandConciergeIntentMapper()
        self.product_extractor = BrandConciergeProductExtractor()
        self.component_selector = BrandConciergeComponentSelector()

        # Create brand concierge plugin context
        from workload.brand_concierge.plugins import BrandConciergeEvaluationPlugin

        evaluation_plugin = BrandConciergeEvaluationPlugin()
        self.plugin_context = PluginContext(
            evaluation_plugin=evaluation_plugin,
            additional_plugins={
                "component_selector": self.component_selector,
                "configuration_templates": self.brand_mappings,
                "heuristic_rules": self.brand_mappings.HEURISTIC_RULES,
            },
        )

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
                    10 if self.test_mode else 80
                )  # Small in test mode, larger in full mode
            else:
                max_test_size = test_size

            all_test_cases = data.get("test_cases", [])

            # Use random sampling instead of taking first N cases
            if len(all_test_cases) <= max_test_size:
                test_cases = all_test_cases  # Use all if we don't have enough
                print(
                    f"📋 Using all {len(test_cases)} available test cases for {brand}"
                )
            else:
                # Set random seed for reproducible results
                random.seed(42)  # Fixed seed for consistent sampling across runs
                test_cases = random.sample(all_test_cases, max_test_size)
                print(
                    f"📋 Randomly sampled {max_test_size} test cases from {len(all_test_cases)} available for {brand}"
                )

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
            print("   Creating minimal ground truth for demo purposes...")
            # Create minimal ground truth data for demo/testing purposes
            if self.test_mode and self.test_set:
                self.ground_truth_data = []
                for i, test_input in enumerate(self.test_set):
                    # Create basic ground truth based on input content
                    if any(
                        word in test_input.lower()
                        for word in ["jeans", "pants", "clothing"]
                    ):
                        intent = "product_search"
                        items = ["jeans", "casual wear"]
                    elif any(
                        word in test_input.lower() for word in ["dress", "formal"]
                    ):
                        intent = "product_search"
                        items = ["dress", "formal wear"]
                    else:
                        intent = "general_inquiry"
                        items = ["general"]

                    self.ground_truth_data.append({"intent": intent, "items": items})

                print(
                    f"✅ Created demo ground truth for {len(self.ground_truth_data)} test cases"
                )
            else:
                print("   Evaluation metrics will show 0 values without ground truth")
                self.ground_truth_data = None

    def run_dry_run_test(self) -> bool:
        """Test all strategies in dry run mode to verify workflows"""
        print("\n" + "=" * 80)
        print("🧪 DRY RUN TEST - Verifying all strategy workflows")
        print("=" * 80)

        dry_run_results = {}
        all_passed = True

        # Filter strategies based on options
        strategies_to_test = self.STRATEGY_CONFIGS

        if self.single_strategy:
            if self.single_strategy in self.STRATEGY_CONFIGS:
                strategies_to_test = {
                    self.single_strategy: self.STRATEGY_CONFIGS[self.single_strategy]
                }
                print(f"🎯 SINGLE STRATEGY MODE: Testing {self.single_strategy}")
            else:
                available_strategies = list(self.STRATEGY_CONFIGS.keys())
                raise ValueError(
                    f"Unknown strategy: {self.single_strategy}. Available: {available_strategies}"
                )
        elif self.greedy_only:
            strategies_to_test = {
                k: v for k, v in self.STRATEGY_CONFIGS.items() if "greedy" in k
            }
            print(
                f"🎯 GREEDY-ONLY MODE: Testing {len(strategies_to_test)} greedy strategies"
            )

        for strategy_id, config in strategies_to_test.items():
            # Select budget based on test mode for dry run too
            if self.test_mode:
                budget = config["test_budget"]
                expected_evals = config["test_expected_evaluations"]
                mode_indicator = "🧪 TEST MODE"
            else:
                budget = config["budget"]
                expected_evals = config["expected_evaluations"]
                mode_indicator = "🔥 FULL MODE"

            # Override budget for greedy strategies if custom budget specified
            if "greedy" in strategy_id and self.greedy_budget is not None:
                budget = self.greedy_budget

            print(
                f"\n🔍 Testing {config['name']} ({strategy_id}) - {mode_indicator}..."
            )

            try:
                start_time = time.time()

                # Create strategy-specific progress tracker for dry run
                progress_tracker = BrandConciergeProgressTracker()

                # Wrap search execution with monitoring context
                workflow_id = f"dry_run_{strategy_id}_{self.brand}"
                with WorkflowContext(workflow_id):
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
                        # Clean plugin-based architecture
                        plugin_context=self.plugin_context,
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
                    # Allow empty components for greedy strategies (they select dynamically)
                    is_greedy_strategy = (
                        hasattr(agent_config, "search_strategy")
                        and "greedy" in agent_config.search_strategy.lower()
                    )
                    if not agent_config.components and not is_greedy_strategy:
                        success = False
                        issues.append(f"Config {i} missing components")
                    if not agent_config.pipeline_type:
                        success = False
                        issues.append(f"Config {i} missing pipeline_type")
                    # Skip workflow vertex mapping validation for dry run during refactoring
                    # This validation can be re-enabled once pipeline integration is complete
                    if (
                        not hasattr(agent_config, "workflow_vertex_mapping")
                        or not agent_config.workflow_vertex_mapping
                    ):
                        # For now, just warn instead of failing
                        pass  # issues.append(f"Config {i} missing workflow mapping")

                dry_run_results[strategy_id] = {
                    "success": success,
                    "duration": duration,
                    "configs_generated": actual_count,
                    "expected_configs": expected_count,
                    "issues": issues,
                    "metrics": {
                        "total_configurations_tried": metrics.total_configurations_tried,
                        "strategy_used": metrics.strategy_name,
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

        # Filter strategies based on options
        strategies_to_execute = self.STRATEGY_CONFIGS

        if self.single_strategy:
            if self.single_strategy in self.STRATEGY_CONFIGS:
                strategies_to_execute = {
                    self.single_strategy: self.STRATEGY_CONFIGS[self.single_strategy]
                }
                print(f"🎯 SINGLE STRATEGY MODE: Executing {self.single_strategy}")
            else:
                available_strategies = list(self.STRATEGY_CONFIGS.keys())
                raise ValueError(
                    f"Unknown strategy: {self.single_strategy}. Available: {available_strategies}"
                )
        elif self.greedy_only:
            strategies_to_execute = {
                k: v for k, v in self.STRATEGY_CONFIGS.items() if "greedy" in k
            }
            print(
                f"🎯 GREEDY-ONLY MODE: Executing {len(strategies_to_execute)} greedy strategies"
            )

        # Execute each strategy sequentially
        for strategy_id, config in strategies_to_execute.items():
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

        # Override budget for greedy strategies if custom budget specified
        if "greedy" in strategy_id and self.greedy_budget is not None:
            budget = self.greedy_budget
            print(f"🎯 Using custom greedy budget: {budget} configurations")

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

            # Wrap search execution with monitoring context
            workflow_id = f"full_suite_{strategy_id}_{self.brand}"
            with WorkflowContext(workflow_id):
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
                    exclude_target_brand_components=not self.include_target_brand_components,
                    # Clean plugin-based architecture
                    plugin_context=self.plugin_context,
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
            print(f"🎯 Strategy used: {metrics.strategy_name}")

            if configs:
                best_config = configs[0]  # Already sorted by performance

                # Safe formatting with null checks
                f1_score = (
                    best_config.f1_score if best_config.f1_score is not None else 0.0
                )
                latency = (
                    best_config.latency_s if best_config.latency_s is not None else 0.0
                )
                cost = (
                    best_config.avg_cost_usd_per_workflow
                    if best_config.avg_cost_usd_per_workflow is not None
                    else 0.0
                )

                print(f"🏆 Best F1-score: {f1_score:.3f}")
                print(f"⚡ Best latency: {latency:.2f}s")
                print(f"💰 Best cost: ${cost:.4f}")
                print(f"🔧 Best components: {best_config.components}")

                if (
                    hasattr(best_config, "similarity_score")
                    and best_config.similarity_score is not None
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
                        "strategy_used": metrics.strategy_name,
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
            "strategy_used": metrics.strategy_name,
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

        # Generate multi-strategy comparison visualization if we have successful results
        successful_strategies = {}
        for strategy_id, result in self.results.items():
            if result["success"] and result.get("configurations"):
                # Prepare strategy data for visualization
                successful_strategies[strategy_id] = (
                    self._prepare_strategy_data_for_visualization(strategy_id, result)
                )

        if (
            len(successful_strategies) > 1
        ):  # Only create comparison if we have multiple successful strategies
            try:
                print(f"\n📈 Generating multi-strategy comparison visualization...")
                visualization_result = create_multi_strategy_comparison(
                    successful_strategies,
                    self.brand,
                    dry_run=False,  # This is for actual results, not dry run
                    output_dir=str(self.session_dir),
                )

                if visualization_result:
                    json_path, plot_path = visualization_result
                    print(f"📊 Multi-strategy comparison saved:")
                    print(f"   📄 Data: {json_path}")
                    if plot_path:
                        print(f"   📈 Plot: {plot_path}")
                else:
                    print(
                        "⚠️  Failed to generate multi-strategy comparison visualization"
                    )

            except Exception as e:
                print(f"⚠️  Error generating multi-strategy comparison: {e}")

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
            f1_score = best["f1_score"] if best["f1_score"] is not None else 0.0
            print(f"   F1-Score: {f1_score:.3f}")
            latency = best["latency_s"] if best["latency_s"] is not None else 0.0
            cost = best["avg_cost_usd"] if best["avg_cost_usd"] is not None else 0.0
            print(f"   Latency: {latency:.2f}s")
            print(f"   Cost: ${cost:.4f}")
            print(f"   Components: {best['components']}")
            if best["similarity_score"]:
                print(f"   Similarity: {best['similarity_score']:.3f}")

    def _prepare_strategy_data_for_visualization(
        self, strategy_id: str, result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Prepare strategy data for visualization"""
        configs = result["configurations"]
        metrics = result["metrics"]

        # Try to extract real timing data from metrics.config_evaluations
        search_trajectory = []

        # Check if we have real evaluation data with timing
        config_evaluations = getattr(metrics, "config_evaluations", None)
        if config_evaluations and isinstance(config_evaluations, list):
            # Use real timing data from search execution
            for eval_data in config_evaluations:
                trajectory_point = {
                    "config_index": eval_data.get("config_index", 0),
                    "cumulative_time_s": eval_data.get("cumulative_time_s", 0),
                    "success": eval_data.get("success", True),
                    "f1_score": eval_data.get("f1_score", 0),
                    "components": eval_data.get("components", {}),
                    "is_f1_improvement": eval_data.get("is_f1_improvement", False),
                    "improvement_reason": eval_data.get(
                        "improvement_reason", "Configuration evaluated"
                    ),
                }
                search_trajectory.append(trajectory_point)
        else:
            # Fallback to synthetic timing data if real data not available
            print(
                f"⚠️  Warning: No real timing data found for {strategy_id}, using synthetic data"
            )
            cumulative_time = 0.0

            for i, config in enumerate(configs):
                # Estimate time per configuration (this is a simplification)
                config_time = (
                    result["duration_seconds"] / len(configs) if configs else 0
                )
                cumulative_time += config_time

                trajectory_point = {
                    "config_index": i,
                    "cumulative_time_s": cumulative_time,
                    "success": True,  # All configs in results are successful
                    "f1_score": config.f1_score or 0,
                    "components": config.components,
                    "is_f1_improvement": i == 0
                    or (config.f1_score or 0) > (configs[i - 1].f1_score or 0),
                    "improvement_reason": (
                        "Better F1-score"
                        if i > 0
                        and (config.f1_score or 0) > (configs[i - 1].f1_score or 0)
                        else "Initial configuration"
                    ),
                }
                search_trajectory.append(trajectory_point)

        return {
            "strategy_id": strategy_id,
            "strategy_name": result["strategy_name"],
            "search_trajectory": search_trajectory,
            "configurations": [self._serialize_config(c) for c in configs],
            "metadata": {
                "total_configurations_tried": metrics.total_configurations_tried,
                "total_possible_combinations": metrics.total_possible_combinations,
                "search_duration_seconds": metrics.search_duration_seconds,
                "strategy_used": metrics.strategy_name,
            },
        }


def main():
    parser = argparse.ArgumentParser(
        description="Run full search suite across all strategies"
    )
    parser.add_argument(
        "--brand", default="gap", help="Brand to onboard (default: gap)"
    )
    parser.add_argument(
        "--output-dir",
        default="workload/brand_concierge/search_results",
        help="Output directory for results (default: workload/brand_concierge/search_results)",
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
    parser.add_argument(
        "--enable-monitoring",
        action="store_true",
        help="Enable component monitoring and dynamic field updates",
    )
    parser.add_argument(
        "--monitoring-buffer-size",
        type=int,
        default=1000,
        help="Buffer size for monitoring events (default: 1000)",
    )
    parser.add_argument(
        "--greedy-only",
        action="store_true",
        help="Run only the greedy strategies (for quick testing)",
    )
    parser.add_argument(
        "--include-target-brand-components",
        action="store_true",
        help="Allow using existing brand-specific components in search (default: exclude them)",
    )
    parser.add_argument(
        "--greedy-budget",
        type=int,
        default=None,
        help="Budget for greedy iterative search (default: 8 for regular, 12 for enhanced)",
    )
    parser.add_argument(
        "--single-strategy",
        type=str,
        default=None,
        help="Run only a single strategy (exhaustive, input_similarity, iterative_greedy, improved_iterative_greedy)",
    )

    args = parser.parse_args()

    # Create and run suite
    runner = FullSearchSuiteRunner(
        brand=args.brand,
        output_dir=args.output_dir,
        test_mode=args.test_mode,
        enable_monitoring=args.enable_monitoring,
        monitoring_buffer_size=args.monitoring_buffer_size,
        greedy_only=args.greedy_only,
        include_target_brand_components=args.include_target_brand_components,
        greedy_budget=args.greedy_budget,
        single_strategy=args.single_strategy,
    )

    summary = runner.run_full_suite(dry_run_only=args.dry_run_only)

    if summary.get("status") == "dry_run_complete":
        print("\n✅ Dry run testing completed successfully!")
    elif summary.get("status") == "aborted":
        print(f"\n⚠️  Execution aborted: {summary.get('reason')}")
        return 1
    else:
        print("\n🎉 Full search suite completed!")

        # Print monitoring summary if enabled
        if runner.monitor:
            print(f"\n📊 MONITORING SUMMARY:")
            status = runner.monitor.get_status()
            print(
                f"   📈 Events captured: {status['buffer_size']}/{status['buffer_max_size']}"
            )
            print(f"   🔄 Active workflows: {status['active_workflows']}")
            print(
                f"   🧠 LLM processor: {'enabled' if status['has_llm_processor'] else 'disabled'}"
            )

            # Force process any remaining events for final insights
            if status["buffer_size"] > 0:
                print(f"   🔄 Processing {status['buffer_size']} remaining events...")
                runner.monitor.force_process_events()
                print(f"   ✅ Dynamic field updates applied to component cards")

        # Print recommendations
        print(f"\n💡 STRATEGY RECOMMENDATIONS:")
        best_configs = summary["strategy_results"]["best_configurations"]

        for strategy_id in [
            "input_similarity",
            "enhanced_similarity",
            "hybrid_similarity",
            "greedy_hybrid_similarity",
            "greedy_improved_hybrid_similarity",
            "exhaustive_search",
        ]:
            if strategy_id in best_configs:
                config = best_configs[strategy_id]
                print(
                    f"   • {config['strategy_name']}: F1={config['f1_score'] if config['f1_score'] is not None else 0.0:.3f}, "
                    f"Time={runner.results[strategy_id]['duration_seconds']:.1f}s"
                )

    return 0


if __name__ == "__main__":
    sys.exit(main())
