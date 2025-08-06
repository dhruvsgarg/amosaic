"""
Workflow monitoring system for capturing component execution metrics.
"""

import threading
import time
import json
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from collections import defaultdict, deque
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)


@dataclass
class ComponentEvent:
    """Single component execution event."""

    event_id: str
    component_id: str
    component_type: str
    timestamp: datetime
    event_type: str  # 'start', 'end', 'error'
    duration_ms: Optional[float] = None
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    error_info: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["timestamp"] = self.timestamp.isoformat()
        return result


class WorkflowTracker:
    """Tracks active workflows to determine when it's safe to process events."""

    def __init__(self):
        self._active_workflows = set()
        self._lock = threading.Lock()

    def start_workflow(self, workflow_id: str):
        """Mark a workflow as active."""
        with self._lock:
            self._active_workflows.add(workflow_id)
            logger.info(f"Started workflow tracking: {workflow_id}")

    def end_workflow(self, workflow_id: str):
        """Mark a workflow as completed."""
        with self._lock:
            self._active_workflows.discard(workflow_id)
            logger.info(f"Ended workflow tracking: {workflow_id}")

    def has_active_workflows(self) -> bool:
        """Check if any workflows are currently active."""
        with self._lock:
            return len(self._active_workflows) > 0

    def get_active_count(self) -> int:
        """Get count of active workflows."""
        with self._lock:
            return len(self._active_workflows)


class EventBuffer:
    """Thread-safe in-memory buffer for component events."""

    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self._events = deque(maxlen=max_size)
        self._lock = threading.Lock()
        self._size_check_callbacks = []

    def add_event(self, event: ComponentEvent):
        """Add an event to the buffer."""
        with self._lock:
            self._events.append(event)
            current_size = len(self._events)

        logger.debug(
            f"Added event for {event.component_id}, buffer size: {current_size}"
        )

        # Check if we've reached capacity and trigger callbacks
        if current_size >= self.max_size:
            self._trigger_size_callbacks()

    def get_events(self, component_id: Optional[str] = None) -> List[ComponentEvent]:
        """Get events, optionally filtered by component ID."""
        with self._lock:
            if component_id:
                return [e for e in self._events if e.component_id == component_id]
            return list(self._events)

    def clear_events(self, component_ids: Optional[List[str]] = None):
        """Clear events, optionally only for specific components."""
        with self._lock:
            if component_ids:
                # Keep events not in the specified component IDs
                self._events = deque(
                    (e for e in self._events if e.component_id not in component_ids),
                    maxlen=self.max_size,
                )
            else:
                self._events.clear()

    def size(self) -> int:
        """Get current buffer size."""
        with self._lock:
            return len(self._events)

    def add_size_callback(self, callback: Callable[[], None]):
        """Add callback to be triggered when buffer reaches max size."""
        self._size_check_callbacks.append(callback)

    def _trigger_size_callbacks(self):
        """Trigger all registered size callbacks."""
        for callback in self._size_check_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in size callback: {e}")


class ComponentMetricsAnalyzer:
    """Analyzes component events to extract performance metrics."""

    @staticmethod
    def analyze_component_events(events: List[ComponentEvent]) -> Dict[str, Any]:
        """Analyze events for a specific component and extract metrics."""
        if not events:
            return {}

        # Separate start/end events
        start_events = [e for e in events if e.event_type == "start"]
        end_events = [e for e in events if e.event_type == "end"]
        error_events = [e for e in events if e.event_type == "error"]

        # Calculate latency metrics
        durations = [e.duration_ms for e in end_events if e.duration_ms is not None]
        latency_stats = {}
        if durations:
            latency_stats = {
                "avg_latency_ms": sum(durations) / len(durations),
                "min_latency_ms": min(durations),
                "max_latency_ms": max(durations),
                "total_requests": len(durations),
            }

        # Input/Output analysis
        inputs = [e.input_data for e in start_events if e.input_data]
        outputs = [e.output_data for e in end_events if e.output_data]

        input_stats = ComponentMetricsAnalyzer._analyze_data_distribution(
            inputs, "input"
        )
        output_stats = ComponentMetricsAnalyzer._analyze_data_distribution(
            outputs, "output"
        )

        # Error analysis
        error_stats = {
            "error_count": len(error_events),
            "error_rate": len(error_events) / max(len(start_events), 1),
            "recent_errors": [e.error_info for e in error_events[-3:]],  # Last 3 errors
        }

        # Combine all metrics
        metrics = {
            "analysis_timestamp": datetime.now().isoformat(),
            "sample_size": len(events),
            "latency_metrics": latency_stats,
            "input_distribution": input_stats,
            "output_distribution": output_stats,
            "error_metrics": error_stats,
        }

        return metrics

    @staticmethod
    def _analyze_data_distribution(
        data_list: List[Dict], data_type: str
    ) -> Dict[str, Any]:
        """Analyze distribution of input/output data."""
        if not data_list:
            return {}

        # Basic statistics
        stats = {
            "sample_count": len(data_list),
            "common_fields": {},
            "data_types": defaultdict(int),
        }

        # Analyze field frequency and types
        field_counts = defaultdict(int)
        for data in data_list:
            if isinstance(data, dict):
                for field, value in data.items():
                    field_counts[field] += 1
                    stats["data_types"][type(value).__name__] += 1

        # Most common fields
        if field_counts:
            total_samples = len(data_list)
            stats["common_fields"] = {
                field: {"count": count, "frequency": count / total_samples}
                for field, count in sorted(
                    field_counts.items(), key=lambda x: x[1], reverse=True
                )[:10]
            }

        return stats


class MonitoringSystem:
    """Main monitoring system that coordinates event capture and processing."""

    def __init__(
        self,
        buffer_size: int = 200,  # Reduced from 1000 for more frequent processing
        max_events_per_component: int = None,  # Removed limit to preserve all data
        llm_processor: Optional[
            Callable[[Dict[str, List[Dict]]], Dict[str, Dict]]
        ] = None,
        registry=None,
    ):
        self.event_buffer = EventBuffer(buffer_size)
        self.workflow_tracker = WorkflowTracker()
        self.llm_processor = llm_processor
        self.registry = registry
        self.analyzer = ComponentMetricsAnalyzer()
        self.max_events_per_component = max_events_per_component

        # Set up buffer size callback
        self.event_buffer.add_size_callback(self._on_buffer_full)

        if max_events_per_component:
            logger.info(
                f"Monitoring system initialized with buffer size {buffer_size}, max events per component: {max_events_per_component}"
            )
        else:
            logger.info(
                f"Monitoring system initialized with buffer size {buffer_size}, no per-component limits (preserves all data)"
            )

    def log_component_start(
        self,
        component_id: str,
        component_type: str,
        input_data: Dict[str, Any],
        metadata: Optional[Dict] = None,
    ) -> str:
        """Log component execution start."""
        event_id = str(uuid.uuid4())
        event = ComponentEvent(
            event_id=event_id,
            component_id=component_id,
            component_type=component_type,
            timestamp=datetime.now(),
            event_type="start",
            input_data=input_data,
            metadata=metadata or {},
        )
        self.event_buffer.add_event(event)
        return event_id

    def log_component_end(
        self,
        component_id: str,
        component_type: str,
        event_id: str,
        duration_ms: float,
        output_data: Dict[str, Any],
        metadata: Optional[Dict] = None,
    ):
        """Log component execution end."""
        event = ComponentEvent(
            event_id=event_id,
            component_id=component_id,
            component_type=component_type,
            timestamp=datetime.now(),
            event_type="end",
            duration_ms=duration_ms,
            output_data=output_data,
            metadata=metadata or {},
        )
        self.event_buffer.add_event(event)

    def log_component_error(
        self,
        component_id: str,
        component_type: str,
        event_id: str,
        error_info: str,
        metadata: Optional[Dict] = None,
    ):
        """Log component execution error."""
        event = ComponentEvent(
            event_id=event_id,
            component_id=component_id,
            component_type=component_type,
            timestamp=datetime.now(),
            event_type="error",
            error_info=error_info,
            metadata=metadata or {},
        )
        self.event_buffer.add_event(event)

    def _on_buffer_full(self):
        """Handle buffer reaching capacity."""
        logger.info(
            "Event buffer reached capacity, checking for processing opportunity"
        )

        # Check if any workflows are active
        if not self.workflow_tracker.has_active_workflows():
            logger.info("No active workflows, triggering event processing")
            self._process_events()
        else:
            logger.info(
                f"Delaying processing - {self.workflow_tracker.get_active_count()} workflows active"
            )

    def _process_events(self):
        """Process accumulated events and update component cards."""
        try:
            logger.info("Starting event processing...")

            # Get all events grouped by component
            all_events = self.event_buffer.get_events()
            events_by_component = defaultdict(list)

            for event in all_events:
                events_by_component[event.component_id].append(event)

            logger.info(f"Processing events for {len(events_by_component)} components")

            # Analyze metrics for each component
            component_metrics = {}
            for component_id, events in events_by_component.items():
                metrics = self.analyzer.analyze_component_events(events)
                if metrics:
                    component_metrics[component_id] = metrics

            # Use LLM to generate summaries if processor is available
            # Process each component individually to avoid overwhelming the LLM
            if self.llm_processor and component_metrics:
                logger.info("Invoking LLM processor for metric summarization")

                llm_summaries = {}

                # Process each component separately to avoid token limits and hallucinations
                for component_id, events in events_by_component.items():
                    # Only limit events per component if max_events_per_component is set
                    if (
                        self.max_events_per_component
                        and len(events) > self.max_events_per_component
                    ):
                        logger.warning(
                            f"Component {component_id} has {len(events)} events, limiting to {self.max_events_per_component} most recent"
                        )
                        # Keep most recent events (assuming they're more recent)
                        events = events[-self.max_events_per_component :]

                    logger.info(
                        f"Processing {len(events)} events for component {component_id}"
                    )

                    # Get existing dynamic fields for incremental updates
                    existing_dynamic_fields = {}
                    if self.registry:
                        try:
                            component = self.registry.get(component_id)
                            existing_dynamic_fields = {
                                field: component.get_dynamic_field(field)
                                for field in component.list_dynamic_fields()
                            }
                            if existing_dynamic_fields:
                                logger.info(
                                    f"Found {len(existing_dynamic_fields)} existing dynamic fields for {component_id}"
                                )
                        except Exception as e:
                            logger.debug(
                                f"Could not retrieve existing dynamic fields for {component_id}: {e}"
                            )

                    # Convert events to serializable format for LLM (single component)
                    events_for_llm = {
                        component_id: [event.to_dict() for event in events]
                    }

                    # Add existing dynamic fields for incremental update
                    if existing_dynamic_fields:
                        events_for_llm[f"{component_id}_existing_fields"] = (
                            existing_dynamic_fields
                        )

                    try:
                        # Process single component with LLM (incremental update)
                        component_summary = self.llm_processor(events_for_llm)
                        llm_summaries.update(component_summary)

                        logger.info(
                            f"Generated insights for {component_id}: {list(component_summary.get(component_id, {}).keys())}"
                        )

                    except Exception as e:
                        logger.error(
                            f"Failed to process events for component {component_id}: {e}"
                        )
                        # Continue processing other components even if one fails

                # Update component cards with LLM insights
                if llm_summaries:
                    self._update_component_cards(llm_summaries)

            # Clear processed events
            processed_components = list(events_by_component.keys())
            self.event_buffer.clear_events(processed_components)

            logger.info(
                f"Event processing completed for {len(processed_components)} components"
            )

        except Exception as e:
            logger.error(f"Error processing events: {e}")

    def _update_component_cards(self, llm_summaries: Dict[str, Dict[str, Any]]):
        """Update component cards with LLM-generated insights."""
        if not self.registry:
            logger.warning("No registry available for updating component cards")
            return

        updated_count = 0
        for component_id, summary in llm_summaries.items():
            try:
                component = self.registry.get(component_id)

                # Update dynamic fields with LLM insights
                for field_name, field_value in summary.items():
                    component.set_dynamic_field(field_name, field_value)
                    logger.info(f"Updated {component_id}.{field_name}")

                updated_count += 1

            except Exception as e:
                logger.error(f"Failed to update component {component_id}: {e}")

        logger.info(f"Successfully updated {updated_count} component cards")

    def force_process_events(self):
        """Force processing of events regardless of workflow state."""
        logger.info("Force processing events...")
        self._process_events()

    def get_status(self) -> Dict[str, Any]:
        """Get current monitoring system status."""
        return {
            "buffer_size": self.event_buffer.size(),
            "buffer_max_size": self.event_buffer.max_size,
            "active_workflows": self.workflow_tracker.get_active_count(),
            "has_llm_processor": self.llm_processor is not None,
            "has_registry": self.registry is not None,
        }


# Global monitoring system instance
_global_monitor: Optional[MonitoringSystem] = None
_monitor_lock = threading.Lock()


def initialize_monitoring(
    buffer_size: int = 200,  # Reduced from 1000 for more frequent processing
    max_events_per_component: int = None,  # No limits by default to preserve all data
    llm_processor=None,
    registry=None,
) -> MonitoringSystem:
    """Initialize the global monitoring system."""
    global _global_monitor
    with _monitor_lock:
        _global_monitor = MonitoringSystem(
            buffer_size=buffer_size,
            max_events_per_component=max_events_per_component,
            llm_processor=llm_processor,
            registry=registry,
        )
        logger.info("Global monitoring system initialized")
    return _global_monitor


def get_monitor() -> Optional[MonitoringSystem]:
    """Get the global monitoring system instance."""
    return _global_monitor


def start_workflow(workflow_id: str):
    """Mark a workflow as started."""
    if _global_monitor:
        _global_monitor.workflow_tracker.start_workflow(workflow_id)


def end_workflow(workflow_id: str):
    """Mark a workflow as completed."""
    if _global_monitor:
        _global_monitor.workflow_tracker.end_workflow(workflow_id)
