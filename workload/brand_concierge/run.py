# benchmarks/intent_classification/run.py

import argparse
import sys
import json
import random
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from amosaic import Registry
from amosaic.pipelines.random import RandomPipeline
from amosaic.pipelines.manual import ManualPipeline
from amosaic.pipelines.naive_heuristics import NaiveHeuristicsPipeline

from amosaic.pipelines.greedy import GreedyPipeline

# Add workload to path for component_loader import
sys.path.insert(0, str(Path(__file__).parent))
from component_loader import create_registry_with_brand_components


def load_real_conversation_data(brand: str, max_samples: int = 10):
    """Load real conversation snippets from brand test data"""
    test_set_dir = Path("workload/brand_concierge/datasets/test_sets")
    test_files = list(test_set_dir.glob(f"{brand}_retrieval_testset_*.json"))

    if not test_files:
        print(f"⚠️  No test data found for {brand}, using fallback inputs")
        return [
            "I'm looking for a new winter coat",
            "Can you help me find running shoes?",
            "What's your return policy?",
        ]

    try:
        with open(test_files[0], "r") as f:
            data = json.load(f)

        test_cases = data.get("test_cases", [])
        real_inputs = []

        # Extract conversation snippets (same logic as run_full_search_suite.py)
        for case in test_cases:
            if "conversation_snippet" in case and case["conversation_snippet"]:
                # Extract user messages from conversation
                user_messages = []
                for msg in case["conversation_snippet"]:
                    if (
                        isinstance(msg, dict)
                        and msg.get("speaker") == "user"
                        and msg.get("message")
                    ):
                        user_messages.append(msg["message"])

                if user_messages:
                    conversation_text = " ".join(user_messages)
                    intent = case.get("ground_truth_intent", "unknown")
                    items_count = len(case.get("ground_truth_items", []))
                    if (
                        len(conversation_text.strip()) > 10
                    ):  # Only meaningful conversations
                        real_inputs.append(
                            {
                                "text": conversation_text,
                                "intent": intent,
                                "items_count": items_count,
                            }
                        )

        # Sample a subset for testing
        if len(real_inputs) > max_samples:
            random.seed(42)  # For reproducible results
            real_inputs = random.sample(real_inputs, max_samples)

        print(
            f"📋 Loaded {len(real_inputs)} real conversation snippets from {brand} test data"
        )
        for i, inp in enumerate(real_inputs[:3], 1):
            print(
                f"  {i}. \"{inp['text'][:80]}...\" (Intent: {inp['intent']}, Items: {inp['items_count']})"
            )

        return [inp["text"] for inp in real_inputs]

    except Exception as e:
        print(f"⚠️  Failed to load real conversation data: {e}")
        print("Using fallback inputs")
        return [
            "I'm looking for a new winter coat",
            "Can you help me find running shoes?",
            "What's your return policy?",
        ]


def main():
    parser = argparse.ArgumentParser(description="Run intent-classification pipelines")
    parser.add_argument(
        "--pipeline",
        choices=[
            "random",
            "manual",
            "heuristics",
            "greedy",
        ],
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

    # 1. Load the registry with brand_concierge components
    reg = create_registry_with_brand_components(args.config)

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
    elif args.pipeline == "greedy":
        # For brand_concierge workload, we need all three capabilities with greedy selection
        component_capabilities_needed = [
            "intent_classifier",
            "named_entity_recognition",
            "retrieval",
        ]
        pipeline = GreedyPipeline(
            registry=reg,
            component_capabilities_needed=component_capabilities_needed,
            task_prompt="Find and recommend products based on user preferences",
            exclude_target_brand_components=True,
            target_brand=args.brand,
        )

    # 3. Load real conversation data or fallback to input file
    if args.brand and Path("workload/brand_concierge/datasets/test_sets").exists():
        print(f"\n🔍 Loading real conversation data for {args.brand}...")
        inputs = load_real_conversation_data(args.brand, max_samples=5)
    else:
        print(f"\n📄 Loading inputs from file: {args.input_file}")
        inputs = Path(args.input_file).read_text().splitlines()

    print(f"\n🚀 Testing {args.pipeline.upper()} pipeline with {len(inputs)} inputs:\n")

    for i, user_input in enumerate(inputs, 1):
        state = pipeline.run(user_input)
        intent = state.get("intent", None)
        entities = state.get("named_entities", [])
        retrieved_products = state.get("retrieved_products", [])

        print(
            f"[{args.pipeline.upper()}]{'('+args.brand+')' if args.brand else ''} Input #{i}: {user_input!r}"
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
