# visualization.py
"""
Search trajectory visualization module for AMosaic search results.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import logging

logger = logging.getLogger(__name__)

# Optional dependencies for visualization
try:
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    import seaborn as sns
    import numpy as np

    HAS_VISUALIZATION = True
except ImportError:
    HAS_VISUALIZATION = False
    plt = None
    sns = None
    np = None
    mdates = None


class SearchTrajectoryVisualizer:
    """Visualizes search trajectory with performance metrics and annotations"""

    def __init__(self, output_dir: str = "workload/brand_concierge/search_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if not HAS_VISUALIZATION:
            logger.warning(
                "Visualization dependencies not available. Install matplotlib and seaborn."
            )

        # Define colors for different strategies
        self.strategy_colors = {
            "exhaustive_search": "#1f77b4",  # Blue
            "input_similarity": "#ff7f0e",  # Orange
            "enhanced_similarity": "#2ca02c",  # Green
            "hybrid_similarity": "#d62728",  # Red
        }

    def create_trajectory_plot(
        self,
        search_data: Dict[str, Any],
        brand: str,
        strategy: str,
        dry_run: bool = False,
    ) -> Optional[Tuple[str, str]]:
        """
        Create trajectory plot from search data.

        Returns:
            Tuple of (json_path, plot_path) if successful, None if failed
        """
        if not HAS_VISUALIZATION:
            logger.error("Cannot create plot: visualization dependencies not installed")
            return None

        try:
            # Generate file names with timestamp
            timestamp = datetime.now()
            file_prefix = self._generate_filename_prefix(
                timestamp, brand, strategy, dry_run
            )

            json_path = self.output_dir / f"{file_prefix}.json"
            plot_path = self.output_dir / f"{file_prefix}.png"

            # Save enhanced JSON data
            with open(json_path, "w") as f:
                json.dump(search_data, f, indent=2, default=str)

            # Create the plot
            if not dry_run:  # Only create plots for real runs with performance metrics
                self._create_performance_plot(search_data, plot_path, brand, strategy)
            else:
                logger.info(
                    "Dry run mode: skipping plot creation (no performance metrics)"
                )
                return str(json_path), None

            return str(json_path), str(plot_path)

        except Exception as e:
            logger.error(f"Failed to create trajectory visualization: {e}")
            return None

    def _generate_filename_prefix(
        self, timestamp: datetime, brand: str, strategy: str, dry_run: bool
    ) -> str:
        """Generate filename prefix with timestamp and description"""
        time_str = timestamp.strftime("%H%M_%d%b").lower()
        dry_suffix = "_dry" if dry_run else ""
        return f"{time_str}_{brand}_{strategy}_search{dry_suffix}"

    def _create_performance_plot(
        self, search_data: Dict[str, Any], plot_path: Path, brand: str, strategy: str
    ):
        """Create the actual performance trajectory plot"""
        trajectory = search_data.get("search_trajectory", [])
        if not trajectory:
            logger.warning("No trajectory data found for plotting")
            return

        # Separate different types of points for plotting
        successful_points = [
            point
            for point in trajectory
            if point.get("success", False) and point.get("f1_score") is not None
        ]
        failed_points = [
            point for point in trajectory if not point.get("success", False)
        ]

        if not successful_points and not failed_points:
            logger.warning("No data points found for plotting")
            return

        # Set up the plot style
        plt.style.use("default")
        fig, ax = plt.subplots(figsize=(14, 10))

        all_times = []
        all_f1_scores = []
        all_colors = []
        all_sizes = []
        all_alphas = []
        plot_points = []  # For annotations

        # Plot successful configurations
        if successful_points:
            for point in successful_points:
                cumulative_time = point["cumulative_time_s"]
                f1_score = point["f1_score"] * 100  # Convert to percentage
                is_improvement = point.get("is_f1_improvement", False)

                all_times.append(cumulative_time)
                all_f1_scores.append(f1_score)
                plot_points.append(point)

                if is_improvement:
                    all_colors.append("#ff6b35")  # Orange for improvements
                    all_sizes.append(120)
                    all_alphas.append(0.8)
                else:
                    all_colors.append("#4a90e2")  # Blue for regular successful
                    all_sizes.append(60)
                    all_alphas.append(0.6)

        # Plot failed configurations
        if failed_points:
            for point in failed_points:
                cumulative_time = point["cumulative_time_s"]
                # Use 0 F1-score for failed points
                f1_score = 0

                all_times.append(cumulative_time)
                all_f1_scores.append(f1_score)
                plot_points.append(point)
                all_colors.append("#d32f2f")  # Red for failures
                all_sizes.append(40)
                all_alphas.append(0.4)

        # Create scatter plot with all points
        scatter = ax.scatter(
            all_times,
            all_f1_scores,
            c=all_colors,
            s=all_sizes,
            alpha=all_alphas,
            edgecolors="white",
            linewidth=1,
        )

        # Add improvement annotations with component details
        self._add_improvement_annotations(
            ax, successful_points, all_times, all_f1_scores
        )

        # Customize the plot
        self._customize_plot(ax, brand, strategy, search_data)

        # Add performance summary
        self._add_performance_summary(ax, successful_points, search_data)

        # Save the plot
        plt.tight_layout()
        plt.savefig(plot_path, dpi=300, bbox_inches="tight", facecolor="white")
        plt.close()

        logger.info(f"Search trajectory plot saved to: {plot_path}")

    def _add_improvement_annotations(
        self,
        ax,
        valid_points: List[Dict],
        all_times: List[float],
        all_f1_scores: List[float],
    ):
        """Add annotations for significant improvements with component details"""
        annotation_count = 0
        max_annotations = 8  # Increase limit for better visibility

        for i, point in enumerate(valid_points):
            if (
                point.get("is_f1_improvement", False)
                and annotation_count < max_annotations
            ):
                # Find the corresponding time and score for this improvement point
                point_time = point["cumulative_time_s"]
                point_f1 = point["f1_score"] * 100

                # Only annotate significant improvements (>0.5% improvement)
                if i > 0:
                    prev_f1 = valid_points[i - 1].get("f1_score", 0) * 100
                    if point_f1 - prev_f1 < 0.5:  # Less than 0.5% improvement
                        continue

                # Create annotation text with component details
                components = point.get("components", {})
                improvement_reason = point.get("improvement_reason", "Improvement")

                # Create concise component summary
                component_summary = []
                for role, component_id in components.items():
                    # Shorten component names for display
                    short_name = (
                        component_id.replace("_classifier", "")
                        .replace("_retriever", "")
                        .replace("generic_cross_brand_", "")
                    )
                    component_summary.append(f"{role}: {short_name}")

                # Build annotation text
                annotation_text = f"F1: {point_f1:.1f}%\n{improvement_reason}"
                if component_summary:
                    annotation_text += f"\n{', '.join(component_summary[:2])}"  # Show first 2 components
                    if len(component_summary) > 2:
                        annotation_text += "..."

                # Position annotations to avoid overlap
                offset_x = 15 + (annotation_count % 3) * 20
                offset_y = 15 + (annotation_count // 3) * 20

                ax.annotate(
                    annotation_text,
                    xy=(point_time, point_f1),
                    xytext=(offset_x, offset_y),
                    textcoords="offset points",
                    bbox=dict(
                        boxstyle="round,pad=0.4",
                        facecolor="yellow",
                        alpha=0.8,
                        edgecolor="orange",
                    ),
                    arrowprops=dict(
                        arrowstyle="->", connectionstyle="arc3,rad=0.2", color="orange"
                    ),
                    fontsize=8,
                    ha="left",
                    va="bottom",
                )
                annotation_count += 1

    def _customize_plot(
        self, ax, brand: str, strategy: str, search_data: Dict[str, Any]
    ):
        """Customize plot appearance and labels"""
        ax.set_xlabel(
            "Cumulative Search Time (seconds)", fontsize=12, fontweight="bold"
        )
        ax.set_ylabel("F1-Score (%)", fontsize=12, fontweight="bold")

        # Title with key information
        metadata = search_data.get("metadata", {})
        total_configs = metadata.get("total_configurations_tried", 0)
        total_possible = metadata.get("total_possible_combinations", "?")

        title = f"Search Trajectory: {brand.upper()} | {strategy.upper()}\n"
        title += f"Evaluated {total_configs}/{total_possible} configurations"
        ax.set_title(title, fontsize=14, fontweight="bold", pad=20)

        # Grid and styling
        ax.grid(True, alpha=0.3)
        ax.set_facecolor("#fafafa")

        # Legend with all point types
        from matplotlib.patches import Patch

        legend_elements = [
            Patch(facecolor="#ff6b35", label="F1-Score Improvement", alpha=0.8),
            Patch(facecolor="#4a90e2", label="Successful (No Improvement)", alpha=0.6),
            Patch(facecolor="#d32f2f", label="Failed Configuration", alpha=0.4),
        ]
        ax.legend(handles=legend_elements, loc="lower right", framealpha=0.9)

    def _add_performance_summary(
        self, ax, valid_points: List[Dict], search_data: Dict[str, Any]
    ):
        """Add performance summary text box"""
        if not valid_points:
            return

        best_config = search_data.get("configurations", [{}])[0]
        best_f1 = best_config.get("performance", {}).get("f1_score", 0)

        # Calculate improvement metrics
        first_f1 = valid_points[0].get("f1_score", 0)
        total_improvement = (best_f1 - first_f1) * 100 if best_f1 else 0

        # Count improvements
        improvements = sum(1 for p in valid_points if p.get("is_f1_improvement", False))

        summary_text = f"Best F1-Score: {best_f1*100:.1f}%\n"
        summary_text += f"Total Improvement: +{total_improvement:.1f}%\n"
        summary_text += f"Improvements Found: {improvements}"

        # Add text box
        ax.text(
            0.02,
            0.98,
            summary_text,
            transform=ax.transAxes,
            fontsize=10,
            verticalalignment="top",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="lightblue", alpha=0.8),
        )

    def create_multi_strategy_comparison(
        self,
        strategies_data: Dict[str, Dict[str, Any]],
        brand: str,
        dry_run: bool = False,
    ) -> Optional[Tuple[str, str]]:
        """
        Create comparison plot for multiple search strategies.

        Args:
            strategies_data: Dict mapping strategy_id -> search_data
            brand: Brand name
            dry_run: Whether this was a dry run

        Returns:
            Tuple of (json_path, plot_path) if successful, None if failed
        """
        if not HAS_VISUALIZATION:
            logger.error("Cannot create plot: visualization dependencies not installed")
            return None

        try:
            # Generate file names with timestamp
            timestamp = datetime.now()
            time_str = timestamp.strftime("%H%M_%d%b").lower()
            dry_suffix = "_dry" if dry_run else ""
            file_prefix = f"{time_str}_{brand}_multi_strategy_comparison{dry_suffix}"

            json_path = self.output_dir / f"{file_prefix}.json"
            plot_path = self.output_dir / f"{file_prefix}.png"

            # Save combined JSON data
            combined_data = {
                "timestamp": timestamp.isoformat(),
                "brand": brand,
                "dry_run": dry_run,
                "strategies": strategies_data,
            }

            with open(json_path, "w") as f:
                json.dump(combined_data, f, indent=2, default=str)

            # Create the comparison plot
            if not dry_run:  # Only create plots for real runs with performance metrics
                self._create_multi_strategy_plot(strategies_data, plot_path, brand)
            else:
                logger.info(
                    "Dry run mode: skipping plot creation (no performance metrics)"
                )
                return str(json_path), None

            return str(json_path), str(plot_path)

        except Exception as e:
            logger.error(f"Failed to create multi-strategy comparison: {e}")
            return None

    def _create_multi_strategy_plot(
        self, strategies_data: Dict[str, Dict[str, Any]], plot_path: Path, brand: str
    ):
        """Create the multi-strategy comparison plot with Pareto fronts"""
        # Set up the plot style
        plt.style.use("default")
        fig, ax = plt.subplots(figsize=(16, 12))

        strategy_points = {}  # Store points for each strategy
        all_legend_elements = []

        # Process each strategy
        for strategy_id, search_data in strategies_data.items():
            trajectory = search_data.get("search_trajectory", [])
            if not trajectory:
                continue

            # Get successful points for this strategy
            successful_points = [
                point
                for point in trajectory
                if point.get("success", False) and point.get("f1_score") is not None
            ]

            if not successful_points:
                continue

            # Extract times and F1 scores
            times = [point["cumulative_time_s"] for point in successful_points]
            f1_scores = [
                point["f1_score"] * 100 for point in successful_points
            ]  # Convert to percentage

            # Get strategy color
            color = self.strategy_colors.get(strategy_id, "#333333")

            # Plot points for this strategy
            ax.scatter(
                times,
                f1_scores,
                c=color,
                s=60,
                alpha=0.7,
                edgecolors="white",
                linewidth=1,
                label=f"{self._get_strategy_display_name(strategy_id)} ({len(successful_points)} points)",
            )

            # Store points for Pareto front calculation
            strategy_points[strategy_id] = list(zip(times, f1_scores))

            # Plot Pareto front for this strategy
            pareto_points = self._calculate_pareto_front(times, f1_scores)
            if len(pareto_points) >= 1:  # Draw even single-point "fronts"
                pareto_times, pareto_f1s = zip(*pareto_points)
                if len(pareto_points) > 1:
                    # Draw line for multi-point Pareto front
                    ax.plot(
                        pareto_times,
                        pareto_f1s,
                        color=color,
                        linewidth=3,
                        alpha=0.9,
                        linestyle="--",
                    )
                    # Highlight Pareto points with different markers
                    ax.scatter(
                        pareto_times,
                        pareto_f1s,
                        color=color,
                        s=100,
                        alpha=1.0,
                        marker="D",  # Diamond for Pareto points
                        edgecolors="white",
                        linewidth=2,
                        zorder=10,
                    )

        # Customize the plot
        self._customize_multi_strategy_plot(ax, brand, strategies_data)

        # Add overall performance summary
        self._add_multi_strategy_summary(ax, strategies_data)

        # Save the plot
        plt.tight_layout()
        plt.savefig(plot_path, dpi=300, bbox_inches="tight", facecolor="white")
        plt.close()

        logger.info(f"Multi-strategy comparison plot saved to: {plot_path}")

    def _calculate_pareto_front(
        self, times: List[float], f1_scores: List[float]
    ) -> List[Tuple[float, float]]:
        """Calculate Pareto front for time vs F1-score (minimize time, maximize F1)"""
        if not times or not f1_scores:
            return []

        points = list(zip(times, f1_scores))
        points.sort()  # Sort by time

        pareto_front = []
        max_f1_so_far = -1

        for time, f1 in points:
            # Include point if it improves F1-score or if it's the first point
            if f1 > max_f1_so_far or (not pareto_front and f1 >= max_f1_so_far):
                pareto_front.append((time, f1))
                max_f1_so_far = f1

        # If we only have one point, still return it for the Pareto front
        if len(pareto_front) == 0 and points:
            pareto_front = [points[0]]

        return pareto_front

    def _get_strategy_display_name(self, strategy_id: str) -> str:
        """Get display name for strategy"""
        display_names = {
            "exhaustive_search": "Exhaustive Search",
            "input_similarity": "Input Similarity",
            "enhanced_similarity": "Enhanced Similarity",
            "hybrid_similarity": "Hybrid Similarity",
        }
        return display_names.get(strategy_id, strategy_id.title())

    def _customize_multi_strategy_plot(
        self, ax, brand: str, strategies_data: Dict[str, Dict[str, Any]]
    ):
        """Customize multi-strategy plot appearance and labels"""
        ax.set_xlabel(
            "Cumulative Search Time (seconds)", fontsize=12, fontweight="bold"
        )
        ax.set_ylabel("F1-Score (%)", fontsize=12, fontweight="bold")

        # Title with key information
        total_configs = sum(
            data.get("metadata", {}).get("total_configurations_tried", 0)
            for data in strategies_data.values()
        )

        title = f"Multi-Strategy Search Comparison: {brand.upper()}\n"
        title += f"Total Configurations Evaluated: {total_configs} across {len(strategies_data)} strategies"
        ax.set_title(title, fontsize=14, fontweight="bold", pad=20)

        # Grid and styling
        ax.grid(True, alpha=0.3)
        ax.set_facecolor("#fafafa")

        # Legend
        ax.legend(loc="lower right", framealpha=0.9, fontsize=10)

        # Add note about Pareto fronts
        ax.text(
            0.02,
            0.02,
            "Dashed lines show Pareto fronts (time vs F1-score trade-offs)\n◇ Diamonds mark Pareto-optimal points",
            transform=ax.transAxes,
            fontsize=9,
            style="italic",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8),
        )

    def _add_multi_strategy_summary(
        self, ax, strategies_data: Dict[str, Dict[str, Any]]
    ):
        """Add performance summary for multi-strategy comparison"""
        summary_lines = []

        for strategy_id, data in strategies_data.items():
            configs = data.get("configurations", [])
            if configs:
                best_config = configs[0]
                best_f1 = best_config.get("performance", {}).get("f1_score", 0)
                strategy_name = self._get_strategy_display_name(strategy_id)
                summary_lines.append(f"{strategy_name}: {best_f1*100:.1f}%")

        if summary_lines:
            summary_text = "Best F1-Scores:\n" + "\n".join(summary_lines)

            ax.text(
                0.98,
                0.98,
                summary_text,
                transform=ax.transAxes,
                fontsize=10,
                verticalalignment="top",
                horizontalalignment="right",
                bbox=dict(boxstyle="round,pad=0.5", facecolor="lightgreen", alpha=0.8),
            )


def create_search_visualization(
    search_data: Dict[str, Any],
    brand: str,
    strategy: str,
    dry_run: bool = False,
    output_dir: str = "workload/brand_concierge/search_results",
) -> Optional[Tuple[str, str]]:
    """
    Convenience function to create search trajectory visualization.

    Args:
        search_data: Complete search results data
        brand: Brand name
        strategy: Search strategy used
        dry_run: Whether this was a dry run
        output_dir: Output directory path

    Returns:
        Tuple of (json_path, plot_path) if successful, None if failed
    """
    visualizer = SearchTrajectoryVisualizer(output_dir)
    return visualizer.create_trajectory_plot(search_data, brand, strategy, dry_run)


def create_multi_strategy_comparison(
    strategies_data: Dict[str, Dict[str, Any]],
    brand: str,
    dry_run: bool = False,
    output_dir: str = "workload/brand_concierge/search_results",
) -> Optional[Tuple[str, str]]:
    """
    Convenience function to create multi-strategy comparison visualization.

    Args:
        strategies_data: Dict mapping strategy_id -> search_data for each strategy
        brand: Brand name
        dry_run: Whether this was a dry run
        output_dir: Output directory path

    Returns:
        Tuple of (json_path, plot_path) if successful, None if failed
    """
    visualizer = SearchTrajectoryVisualizer(output_dir)
    return visualizer.create_multi_strategy_comparison(strategies_data, brand, dry_run)
