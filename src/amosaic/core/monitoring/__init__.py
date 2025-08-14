"""
AMosaic Core Monitoring Module

This module provides consolidated monitoring, logging, and observability
functionality, migrated from the original monitoring.py and logging.py files.

Key Components:
- MonitoringSystem: Main monitoring system
- StructuredLogger: Structured logging with context
- PerformanceTracker: Performance metrics tracking
- MonitoringConfig: Configuration for monitoring behavior
"""

from .system import MonitoringSystem, MonitoringConfig
from .logger import (
    StructuredLogger,
    get_logger,
    log_node,
    log_edge,
    log_execution_context,
    log_performance,
    log_data_flow,
    _safe_format_value,
)
from .tracker import PerformanceTracker, MetricsCollector

__all__ = [
    "MonitoringSystem",
    "MonitoringConfig",
    "StructuredLogger",
    "get_logger",
    "log_node",
    "log_edge",
    "log_execution_context",
    "log_performance",
    "log_data_flow",
    "_safe_format_value",
    "PerformanceTracker",
    "MetricsCollector",
]
