#!/usr/bin/env python3
"""
Real-time progress monitor for brand onboarding experiments.
Usage: python monitor_progress.py [--brand BRAND] [--strategy STRATEGY] [--refresh-rate SECONDS]
"""

import os
import json
import time
import argparse
import glob
from datetime import datetime


def find_progress_files(brand=None, strategy=None):
    """Find progress files matching the pattern"""
    if brand and strategy:
        pattern = f"config_{brand}_{strategy}*_progress.json"
    elif brand:
        pattern = f"config_{brand}_*_progress.json"
    else:
        pattern = "config_*_progress.json"

    return glob.glob(pattern)


def load_progress_file(filepath):
    """Load and parse a progress file"""
    try:
        with open(filepath, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        return None


def format_time_delta(seconds):
    """Format time duration for display"""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds/60:.1f}m"
    else:
        return f"{seconds/3600:.1f}h"


def display_progress(progress_data, filepath):
    """Display progress information"""
    metadata = progress_data.get("metadata", {})
    current_best = progress_data.get("current_best", {})

    print(f"\n{'='*60}")
    print(f"📊 PROGRESS: {filepath}")
    print(f"{'='*60}")

    # Basic info
    print(f"🎯 Brand: {metadata.get('target_brand', 'Unknown')}")
    print(f"🔍 Strategy: {metadata.get('search_strategy', 'Unknown')}")
    print(f"⏰ Last Update: {metadata.get('last_update', 'Unknown')}")
    print(f"📈 Status: {metadata.get('status', 'Unknown')}")

    # Progress metrics
    configs_tried = metadata.get("total_configurations_tried", 0)
    total_possible = metadata.get("total_possible_combinations", None)

    print(f"\n📊 PROGRESS METRICS:")
    print(f"   Configurations Evaluated: {configs_tried}")
    if total_possible:
        progress_pct = (configs_tried / total_possible) * 100
        print(f"   Total Possible: {total_possible}")
        print(f"   Progress: {progress_pct:.1f}%")
        # Simple progress bar
        bar_length = 30
        filled = int(bar_length * progress_pct / 100)
        bar = "█" * filled + "░" * (bar_length - filled)
        print(f"   [{bar}] {progress_pct:.1f}%")

    # Duration
    duration = metadata.get("search_duration_seconds", 0)
    print(f"   Duration: {format_time_delta(duration)}")

    # Current best results
    if current_best.get("f1_score") is not None:
        print(f"\n🏆 CURRENT BEST CONFIGURATION:")
        print(f"   F1-Score: {current_best.get('f1_score', 'N/A'):.3f}")
        print(f"   Precision: {current_best.get('precision', 'N/A'):.3f}")
        print(f"   Recall: {current_best.get('recall', 'N/A'):.3f}")
        print(f"   Brand: {current_best.get('brand', 'N/A')}")
        print(f"   Pipeline: {current_best.get('pipeline_type', 'N/A')}")

        if current_best.get("latency_s"):
            print(f"   Latency: {current_best.get('latency_s'):.2f}s")
        if current_best.get("cost_usd"):
            print(f"   Cost: ${current_best.get('cost_usd'):.4f}")

    # Recent improvements
    recent_improvements = progress_data.get("recent_improvements", [])
    if recent_improvements:
        print(f"\n📈 RECENT IMPROVEMENTS ({len(recent_improvements)}):")
        for improvement in recent_improvements[-3:]:  # Show last 3
            f1 = improvement.get("f1_score", 0)
            brand = improvement.get("brand", "Unknown")
            reason = improvement.get("improvement_reason", "Unknown")
            print(f"   • F1: {f1:.3f} ({brand}) - {reason}")

    # Final results (if completed)
    if metadata.get("status") == "COMPLETED":
        final_results = progress_data.get("final_results", {})
        print(f"\n✅ EXPERIMENT COMPLETED!")
        print(f"   Final F1-Score: {final_results.get('best_f1_score', 'N/A')}")
        print(
            f"   Total Evaluated: {final_results.get('configurations_evaluated', 'N/A')}"
        )
        print(f"   Results File: {final_results.get('final_config_path', 'N/A')}")


def monitor_experiments(brand=None, strategy=None, refresh_rate=5):
    """Monitor experiments in real-time"""
    print(f"🔍 Monitoring progress files (refresh every {refresh_rate}s)")
    print("Press Ctrl+C to stop monitoring")

    try:
        while True:
            # Clear screen (cross-platform)
            os.system("cls" if os.name == "nt" else "clear")

            # Find progress files
            progress_files = find_progress_files(brand, strategy)

            if not progress_files:
                print("No progress files found.")
                print(
                    f"Looking for pattern: config_{brand or '*'}_{strategy or '*'}*_progress.json"
                )
            else:
                # Display each progress file
                for filepath in sorted(progress_files):
                    progress_data = load_progress_file(filepath)
                    if progress_data:
                        display_progress(progress_data, filepath)

                        # If completed, note it
                        if (
                            progress_data.get("metadata", {}).get("status")
                            == "COMPLETED"
                        ):
                            print(f"✅ {filepath} - COMPLETED")

            print(f"\n⏰ Last checked: {datetime.now().strftime('%H:%M:%S')}")
            print(f"🔄 Next refresh in {refresh_rate}s (Ctrl+C to stop)")

            time.sleep(refresh_rate)

    except KeyboardInterrupt:
        print("\n👋 Monitoring stopped.")


def main():
    parser = argparse.ArgumentParser(description="Monitor brand onboarding progress")
    parser.add_argument("--brand", help="Filter by brand name")
    parser.add_argument(
        "--strategy", help="Filter by strategy (strategy_0, strategy_1)"
    )
    parser.add_argument(
        "--refresh-rate",
        type=int,
        default=5,
        help="Refresh rate in seconds (default: 5)",
    )
    parser.add_argument(
        "--once", action="store_true", help="Show progress once and exit"
    )

    args = parser.parse_args()

    if args.once:
        # Show progress once and exit
        progress_files = find_progress_files(args.brand, args.strategy)
        if not progress_files:
            print("No progress files found.")
        else:
            for filepath in sorted(progress_files):
                progress_data = load_progress_file(filepath)
                if progress_data:
                    display_progress(progress_data, filepath)
    else:
        # Monitor continuously
        monitor_experiments(args.brand, args.strategy, args.refresh_rate)


if __name__ == "__main__":
    main()
