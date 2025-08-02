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
        choices=[
            "exhaustive_search",
            "input_similarity",
            "enhanced_similarity",
            "hybrid_similarity",
        ],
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
