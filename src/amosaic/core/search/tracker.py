"""
AMosaic Core Search Tracker

This module provides enhanced search tracking functionality, consolidating and
improving the original tracker.py with better analytics and monitoring.

Key Improvements:
- Comprehensive search analytics
- Real-time progress tracking
- Component usage statistics
- Performance monitoring
- Integration with core monitoring system
"""

import logging
import time
from typing import List, Dict, Any, Optional, Set
from collections import defaultdict, Counter

# Import core interfaces
from .interfaces import AgentConfig, ComponentMapping, SearchMetrics
from ..monitoring import get_logger
from ..components import ComponentRegistry

logger = get_logger(__name__)


class SearchTracker:
    """
    Enhanced search tracker for monitoring search progress and component usage.

    This class provides comprehensive tracking and analytics for search operations,
    including component usage statistics, performance monitoring, and progress tracking.

    Key Features:
    - Real-time search progress tracking
    - Comprehensive component usage analytics
    - Performance monitoring and profiling
    - Search pattern analysis
    - Integration with core monitoring system
    """

    def __init__(
        self,
        component_mapping: ComponentMapping,
        registry: Optional[ComponentRegistry] = None,
    ):
        """
        Initialize the search tracker.

        Args:
            component_mapping: Capability to role mapping configuration
            registry: Optional component registry for enhanced analytics
        """
        self.component_mapping = component_mapping
        self.registry = registry

        # Component tracking
        self.available_components = {}
        self.component_usage_stats = defaultdict(int)
        self.component_performance_stats = defaultdict(list)

        # Search tracking
        self.search_sessions = []
        self.current_session = None

        # Performance tracking
        self.evaluation_times = []
        self.generation_times = []
        self.total_search_time = 0

        # Pattern analysis
        self.successful_patterns = []
        self.failed_patterns = []

        logger.info("Search tracker initialized")

    def start_search_session(
        self,
        search_strategy: str,
        task_prompt: str,
        test_set_size: int,
        **kwargs,
    ) -> str:
        """
        Start a new search session.

        Args:
            search_strategy: Name of the search strategy
            task_prompt: Task description
            test_set_size: Size of the test set
            **kwargs: Additional session parameters

        Returns:
            Session ID
        """
        import uuid

        session_id = str(uuid.uuid4())
        session_data = {
            "session_id": session_id,
            "search_strategy": search_strategy,
            "strategy_name": search_strategy,  # Compatibility alias
            "task_prompt": task_prompt,
            "test_set_size": test_set_size,
            "budget": test_set_size,  # Use test_set_size as budget for compatibility
            "start_time": time.time(),
            "end_time": None,
            "configurations_evaluated": 0,
            "configurations_generated": 0,
            "best_performance": 0.0,
            "total_time": 0.0,
            "component_usage": defaultdict(int),
            "performance_metrics": {},
            "status": "active",
            "parameters": kwargs,
        }

        self.current_session = session_data
        self.search_sessions.append(session_data)

        logger.info(f"Started search session: {session_id}")
        return session_id

    def end_search_session(
        self, session_id: str, final_metrics: Optional[SearchMetrics] = None
    ):
        """
        End a search session.

        Args:
            session_id: Session ID to end
            final_metrics: Final search metrics
        """
        if self.current_session and self.current_session["session_id"] == session_id:
            self.current_session["end_time"] = time.time()
            self.current_session["total_time"] = (
                self.current_session["end_time"] - self.current_session["start_time"]
            )
            self.current_session["status"] = "completed"

            if final_metrics:
                self.current_session["performance_metrics"] = final_metrics.__dict__

            self.total_search_time += self.current_session["total_time"]

            logger.info(
                f"Ended search session: {session_id} "
                f"(duration: {self.current_session['total_time']:.2f}s)"
            )

            self.current_session = None

    def initialize_component_tracking(
        self,
        generator,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """
        Initialize component tracking by identifying all available components per capability.

        Args:
            generator: Configuration generator instance
            exclude_target_brand_components: Whether to exclude target brand components
            target_brand: Target brand for filtering
        """
        try:
            # Use the generator's method to get component groupings
            components_by_capability = generator._group_components_by_capability(
                exclude_target_brand_components, target_brand
            )

            # Store available component candidates for each capability
            self.available_components = components_by_capability

            logger.info("Component candidates identified:")
            total_components = 0
            for capability, components in components_by_capability.items():
                logger.info(f"  {capability}: {len(components)} components")
                total_components += len(components)

            logger.info(f"Total available components: {total_components}")

        except Exception as e:
            logger.error(f"Failed to initialize component tracking: {e}")
            # Fallback to basic tracking
            self.available_components = {}

    def track_component_usage(
        self,
        config: AgentConfig,
        metrics: Optional[SearchMetrics] = None,
    ) -> None:
        """
        Track component usage for a given configuration.

        Args:
            config: Configuration being tracked
            metrics: Optional metrics for the configuration
        """
        if not config.components:
            return

        # Update global component usage stats
        for role, component_id in config.components.items():
            self.component_usage_stats[component_id] += 1

            # Track performance if metrics available
            if metrics and hasattr(metrics, "f1_score"):
                self.component_performance_stats[component_id].append(metrics.f1_score)

        # Update current session stats
        if self.current_session:
            for component_id in config.components.values():
                self.current_session["component_usage"][component_id] += 1

        # Analyze patterns
        self._analyze_configuration_pattern(config, metrics)

    def track_generation_time(self, generation_time: float):
        """Track configuration generation time"""
        self.generation_times.append(generation_time)

        if self.current_session:
            if "generation_times" not in self.current_session:
                self.current_session["generation_times"] = []
            self.current_session["generation_times"].append(generation_time)

    def track_evaluation_time(self, evaluation_time: float):
        """Track configuration evaluation time"""
        self.evaluation_times.append(evaluation_time)

        if self.current_session:
            if "evaluation_times" not in self.current_session:
                self.current_session["evaluation_times"] = []
            self.current_session["evaluation_times"].append(evaluation_time)

    def track_configuration_evaluated(
        self, config: AgentConfig, metrics: SearchMetrics
    ):
        """Track that a configuration has been evaluated"""
        if self.current_session:
            self.current_session["configurations_evaluated"] += 1

            # Update best performance
            if (
                hasattr(metrics, "f1_score")
                and metrics.f1_score > self.current_session["best_performance"]
            ):
                self.current_session["best_performance"] = metrics.f1_score

    def track_configuration_generated(self, configs: List[AgentConfig]):
        """Track that configurations have been generated"""
        if self.current_session:
            self.current_session["configurations_generated"] += len(configs)

    def _analyze_configuration_pattern(
        self,
        config: AgentConfig,
        metrics: Optional[SearchMetrics] = None,
    ):
        """Analyze configuration patterns for insights"""

        if not metrics or not hasattr(metrics, "f1_score"):
            return

        pattern = {
            "pipeline_type": config.pipeline_type,
            "components": config.components.copy() if config.components else {},
            "brand": config.brand,
            "performance": metrics.f1_score,
        }

        # Classify as successful or failed based on performance threshold
        performance_threshold = 0.7  # Configurable threshold

        if metrics.f1_score >= performance_threshold:
            self.successful_patterns.append(pattern)
        else:
            self.failed_patterns.append(pattern)

    def get_component_usage_summary(self) -> Dict[str, Any]:
        """Get comprehensive component usage summary"""

        total_usage = sum(self.component_usage_stats.values())

        # Calculate usage percentages
        usage_percentages = {}
        for component_id, usage_count in self.component_usage_stats.items():
            usage_percentages[component_id] = (
                (usage_count / total_usage * 100) if total_usage > 0 else 0
            )

        # Find most/least used components
        most_used = (
            max(self.component_usage_stats.items(), key=lambda x: x[1])
            if self.component_usage_stats
            else ("none", 0)
        )
        least_used = (
            min(self.component_usage_stats.items(), key=lambda x: x[1])
            if self.component_usage_stats
            else ("none", 0)
        )

        # Calculate performance statistics
        performance_stats = {}
        for component_id, performances in self.component_performance_stats.items():
            if performances:
                performance_stats[component_id] = {
                    "avg_performance": sum(performances) / len(performances),
                    "max_performance": max(performances),
                    "min_performance": min(performances),
                    "evaluation_count": len(performances),
                }

        return {
            "total_usage_count": total_usage,
            "unique_components_used": len(self.component_usage_stats),
            "usage_counts": dict(self.component_usage_stats),
            "usage_percentages": usage_percentages,
            "most_used_component": {"id": most_used[0], "count": most_used[1]},
            "least_used_component": {"id": least_used[0], "count": least_used[1]},
            "performance_stats": performance_stats,
            "available_components": {
                capability: len(components)
                for capability, components in self.available_components.items()
            },
        }

    def get_search_performance_summary(self) -> Dict[str, Any]:
        """Get comprehensive search performance summary"""

        # Calculate timing statistics
        avg_generation_time = (
            sum(self.generation_times) / len(self.generation_times)
            if self.generation_times
            else 0
        )
        avg_evaluation_time = (
            sum(self.evaluation_times) / len(self.evaluation_times)
            if self.evaluation_times
            else 0
        )

        # Session statistics
        completed_sessions = [
            s for s in self.search_sessions if s["status"] == "completed"
        ]
        active_sessions = [s for s in self.search_sessions if s["status"] == "active"]

        session_stats = {
            "total_sessions": len(self.search_sessions),
            "completed_sessions": len(completed_sessions),
            "active_sessions": len(active_sessions),
            "total_search_time": self.total_search_time,
        }

        if completed_sessions:
            session_stats.update(
                {
                    "avg_session_duration": sum(
                        s["total_time"] for s in completed_sessions
                    )
                    / len(completed_sessions),
                    "avg_configs_per_session": sum(
                        s["configurations_evaluated"] for s in completed_sessions
                    )
                    / len(completed_sessions),
                    "best_session_performance": max(
                        s["best_performance"] for s in completed_sessions
                    ),
                }
            )

        return {
            "timing_stats": {
                "avg_generation_time": avg_generation_time,
                "avg_evaluation_time": avg_evaluation_time,
                "total_generation_calls": len(self.generation_times),
                "total_evaluation_calls": len(self.evaluation_times),
            },
            "session_stats": session_stats,
            "pattern_analysis": {
                "successful_patterns": len(self.successful_patterns),
                "failed_patterns": len(self.failed_patterns),
                "success_rate": (
                    len(self.successful_patterns)
                    / (len(self.successful_patterns) + len(self.failed_patterns))
                    if (self.successful_patterns or self.failed_patterns)
                    else 0
                ),
            },
        }

    def get_pattern_insights(self) -> Dict[str, Any]:
        """Get insights from successful and failed configuration patterns"""

        insights = {
            "successful_patterns_count": len(self.successful_patterns),
            "failed_patterns_count": len(self.failed_patterns),
            "insights": [],
        }

        if not self.successful_patterns:
            return insights

        # Analyze successful component combinations
        successful_components = defaultdict(int)
        successful_pipelines = Counter()
        successful_brands = Counter()

        for pattern in self.successful_patterns:
            successful_pipelines[pattern["pipeline_type"]] += 1
            if pattern["brand"]:
                successful_brands[pattern["brand"]] += 1

            for role, component_id in pattern["components"].items():
                successful_components[f"{role}:{component_id}"] += 1

        # Find most successful patterns
        if successful_components:
            most_successful_component = max(
                successful_components.items(), key=lambda x: x[1]
            )
            insights["insights"].append(
                f"Most successful component combination: {most_successful_component[0]} (used in {most_successful_component[1]} successful configs)"
            )

        if successful_pipelines:
            most_successful_pipeline = successful_pipelines.most_common(1)[0]
            insights["insights"].append(
                f"Most successful pipeline type: {most_successful_pipeline[0]} ({most_successful_pipeline[1]} successful configs)"
            )

        if successful_brands:
            most_successful_brand = successful_brands.most_common(1)[0]
            insights["insights"].append(
                f"Most successful brand: {most_successful_brand[0]} ({most_successful_brand[1]} successful configs)"
            )

        return insights

    def get_current_session_stats(self) -> Optional[Dict[str, Any]]:
        """Get statistics for the current active session"""
        if not self.current_session:
            return None

        current_time = time.time()
        elapsed_time = current_time - self.current_session["start_time"]

        stats = self.current_session.copy()
        stats["elapsed_time"] = elapsed_time

        # Calculate rates
        if elapsed_time > 0:
            stats["evaluation_rate"] = stats["configurations_evaluated"] / elapsed_time
            stats["generation_rate"] = stats["configurations_generated"] / elapsed_time

        return stats

    def reset_tracking(self):
        """Reset all tracking data"""
        self.available_components = {}
        self.component_usage_stats = defaultdict(int)
        self.component_performance_stats = defaultdict(list)
        self.search_sessions = []
        self.current_session = None
        self.evaluation_times = []
        self.generation_times = []
        self.total_search_time = 0
        self.successful_patterns = []
        self.failed_patterns = []

        logger.info("Search tracking data reset")

    def export_tracking_data(self) -> Dict[str, Any]:
        """Export all tracking data for analysis or persistence"""
        return {
            "component_usage_summary": self.get_component_usage_summary(),
            "search_performance_summary": self.get_search_performance_summary(),
            "pattern_insights": self.get_pattern_insights(),
            "raw_data": {
                "available_components": self.available_components,
                "component_usage_stats": dict(self.component_usage_stats),
                "search_sessions": self.search_sessions,
                "successful_patterns": self.successful_patterns,
                "failed_patterns": self.failed_patterns,
            },
        }

    # TODO: Temporary methods for test compatibility during refactoring
    # These should be replaced with proper integration of tracker functionality

    def update_progress(
        self,
        iteration: int,
        current_config: Any,
        current_score: float,
        best_score: float,
    ):
        """Temporary method for test compatibility"""
        if self.current_session:
            self.current_session["current_iteration"] = iteration
            self.current_session["best_score"] = best_score
            if "iteration_history" not in self.current_session:
                self.current_session["iteration_history"] = []
            self.current_session["iteration_history"].append(
                {
                    "iteration": iteration,
                    "score": current_score,
                    "best_score": best_score,
                }
            )

            # Track iterations without improvement
            if "iterations_without_improvement" not in self.current_session:
                self.current_session["iterations_without_improvement"] = 0

            if len(self.current_session["iteration_history"]) > 1:
                last_best = self.current_session["iteration_history"][-2]["best_score"]
                if best_score <= last_best:
                    self.current_session["iterations_without_improvement"] += 1
                else:
                    self.current_session["iterations_without_improvement"] = 0

    def get_search_status(self) -> Dict[str, Any]:
        """Temporary method for test compatibility"""
        if not self.current_session:
            return {}

        status = self.current_session.copy()
        if "iteration_history" not in status:
            status["iteration_history"] = []
        if "current_iteration" not in status:
            status["current_iteration"] = 0
        if "best_score" not in status:
            status["best_score"] = 0.0
        if "iterations_without_improvement" not in status:
            status["iterations_without_improvement"] = 0
        if "strategy_name" not in status:
            status["strategy_name"] = "unknown"
        if "budget" not in status:
            status["budget"] = 0

        return status

    def finalize_search(self, final_configs: List[Any]) -> Any:
        """Temporary method for test compatibility"""
        from .interfaces import SearchMetrics

        if not final_configs:
            return SearchMetrics(
                best_accuracy=0.0,
                total_configurations_tried=0,
                search_duration_seconds=0.0,
            )

        # Find best config
        best_config = max(final_configs, key=lambda x: getattr(x, "f1_score", 0))
        best_accuracy = getattr(best_config, "f1_score", 0.0)

        # Get stats from current session
        total_tried = (
            len(self.current_session.get("iteration_history", []))
            if self.current_session
            else 0
        )
        start_time = (
            self.current_session.get("start_time", time.time())
            if self.current_session
            else time.time()
        )
        duration = time.time() - start_time

        return SearchMetrics(
            best_accuracy=best_accuracy,
            total_configurations_tried=total_tried,
            search_duration_seconds=duration,
        )
