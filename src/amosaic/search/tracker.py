"""
Search tracking and component usage statistics.
"""

import logging
from typing import List, Dict, Any, Optional

from .core import AgentConfig, ComponentMapping, SearchMetrics

logger = logging.getLogger(__name__)


class SearchTracker:
    """Tracks component usage and search progress statistics"""

    def __init__(self, component_mapping: ComponentMapping):
        self.component_mapping = component_mapping
        self.available_components = {}

    def initialize_component_tracking(
        self,
        generator,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Initialize component tracking by identifying all available components per capability"""
        components_by_capability = generator._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        # Store available component candidates for each capability
        self.available_components = components_by_capability
        logger.info("🔍 COMPONENT CANDIDATES IDENTIFIED:")
        for capability, components in components_by_capability.items():
            logger.info(f"   {capability}: {len(components)} components → {components}")

    def track_component_usage(
        self, config: AgentConfig, metrics: SearchMetrics
    ) -> None:
        """Track component usage for a given configuration"""
        if not config.components:
            return

        for role, component_id in config.components.items():
            # Find the capability for this role
            capability = None
            for (
                cap,
                mapped_role,
            ) in self.component_mapping.capability_to_role_mapping.items():
                if mapped_role == role:
                    capability = cap
                    break

            if capability:
                # Initialize capability tracking if not exists
                if capability not in metrics.component_usage_stats:
                    metrics.component_usage_stats[capability] = {}
                if capability not in metrics.unique_component_candidates:
                    metrics.unique_component_candidates[capability] = []

                # Track usage count
                if component_id not in metrics.component_usage_stats[capability]:
                    metrics.component_usage_stats[capability][component_id] = 0
                metrics.component_usage_stats[capability][component_id] += 1

                # Track unique candidates
                if component_id not in metrics.unique_component_candidates[capability]:
                    metrics.unique_component_candidates[capability].append(component_id)

    def log_component_usage_summary(self, metrics: SearchMetrics, generator) -> None:
        """Log comprehensive component usage statistics at the end of search"""
        logger.info("=" * 80)
        logger.info("📊 COMPONENT USAGE STATISTICS SUMMARY")
        logger.info("=" * 80)

        if not metrics.component_usage_stats:
            logger.info("   No component usage data collected")
            return

        for capability in sorted(metrics.component_usage_stats.keys()):
            usage_stats = metrics.component_usage_stats[capability]
            candidates = metrics.unique_component_candidates.get(capability, [])

            logger.info(f"🔧 {capability.upper()}:")
            logger.info(f"   Total unique components tried: {len(candidates)}")
            logger.info(
                f"   Available candidates: {self.available_components.get(capability, [])}"
            )

            # Sort by usage count (descending)
            sorted_usage = sorted(usage_stats.items(), key=lambda x: x[1], reverse=True)

            logger.info(f"   Usage frequency:")
            for component_id, count in sorted_usage:
                percentage = (
                    (count / metrics.total_configurations_tried) * 100
                    if metrics.total_configurations_tried > 0
                    else 0
                )
                logger.info(f"     • {component_id}: {count} times ({percentage:.1f}%)")

            # Identify unused components
            available = set(self.available_components.get(capability, []))
            used = set(candidates)
            unused = available - used
            if unused:
                logger.info(f"   Unused components: {list(unused)}")
            else:
                logger.info(f"   ✅ All available components were tried")
            logger.info("")
