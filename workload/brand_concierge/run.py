# benchmarks/intent_classification/run.py

import argparse
from pathlib import Path

from amosaic.registry import Registry
from amosaic.pipelines.random import RandomPipeline
from amosaic.pipelines.manual import ManualPipeline
from amosaic.pipelines.naive_heuristics import NaiveHeuristicsPipeline


def main():
    parser = argparse.ArgumentParser(description="Run intent-classification pipelines")
    parser.add_argument(
        "--pipeline",
        choices=["random", "manual", "heuristics"],
        required=True,
        help="Which pipeline to run",
    )
    parser.add_argument(
        "--brand",
        choices=["zara", "patagonia", "gucci", "gap"],
        help="(For manual) which brand's classifier to use",
    )
    parser.add_argument(
        "--config",
        default="workload/brand_concierge/configs/registry_config.yaml",
        help="Path to registry_config.yaml",
    )
    parser.add_argument(
        "--input-file",
        default="workload/brand_concierge/data/test.txt",
        help="Line‑separated user inputs",
    )
    args = parser.parse_args()

    # 1. Load the registry (reads cards/*.yaml)
    reg = Registry.from_config(args.config)

    # 2. Instantiate the chosen pipeline
    if args.pipeline == "random":
        # For brand_concierge workload, we need all three capabilities
        component_capabilities_needed = [
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ]
        pipeline = RandomPipeline(
            registry=reg, component_capabilities_needed=component_capabilities_needed
        )
    elif args.pipeline == "manual":
        if not args.brand:
            parser.error("--brand is required for manual pipeline")
        # For brand_concierge workload, we need all three capabilities and brand as keyword
        component_capabilities_needed = [
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ]
        pipeline = ManualPipeline(
            registry=reg,
            component_capabilities_needed=component_capabilities_needed,
            keyword=args.brand,
        )
    elif args.pipeline == "heuristics":
        # For brand_concierge workload, we need all three capabilities with heuristic rules
        component_capabilities_needed = [
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ]

        # Define heuristic rules for brand selection (specific to brand_concierge workload)
        heuristic_rules = {
            "patagonia": [
                "eco",
                "sustainable",
                "environment",
                "green",
                "organic",
                "recycled",
            ],
            "gucci": [
                "luxury",
                "expensive",
                "premium",
                "exclusive",
                "designer",
                "fashion",
            ],
            "gap": ["casual", "basic", "everyday", "simple", "affordable", "classic"],
            "zara": ["trendy", "style", "fashion", "modern", "contemporary", "chic"],
        }

        # Use "gap" as fallback for cases where no keywords match
        fallback_keyword = "gap"

        pipeline = NaiveHeuristicsPipeline(
            registry=reg,
            component_capabilities_needed=component_capabilities_needed,
            heuristic_rules=heuristic_rules,
            fallback_keyword=fallback_keyword,
        )

    # 3. Run over inputs
    inputs = Path(args.input_file).read_text().splitlines()
    for user_input in inputs:
        state = pipeline.run(user_input)
        intent = state.get("intent", None)
        entities = state.get("named_entities", [])
        retrieved_products = state.get("retrieved_products", [])

        print(
            f"[{args.pipeline.upper()}]{'('+args.brand+')' if args.brand else ''} Input: {user_input!r}"
        )
        print(f"  → Intent: {intent}")
        print(f"  → Entities: {entities}")
        print(f"  → Products ({len(retrieved_products) if retrieved_products else 0}):")

        if retrieved_products:
            for i, (product, score) in enumerate(
                retrieved_products[:3], 1
            ):  # Show top 3
                product_name = product.get("Name", "Unknown Product")
                product_id = product.get("Product ID", "N/A")
                print(
                    f"     {i}. {product_name} (ID: {product_id}, Score: {score:.3f})"
                )
            if len(retrieved_products) > 3:
                print(f"     ... and {len(retrieved_products) - 3} more products")
        print()  # Empty line for readability


if __name__ == "__main__":
    main()
