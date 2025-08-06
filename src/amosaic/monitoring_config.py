"""
Global configuration for component monitoring system.
"""

import os
from typing import Optional

# Global monitoring configuration
_MONITORING_ENABLED = False
_MONITORING_BUFFER_SIZE = 1000
_MONITORING_LLM_PROCESSOR = None


def enable_monitoring(buffer_size: int = 1000, llm_processor=None):
    """Enable component monitoring globally."""
    global _MONITORING_ENABLED, _MONITORING_BUFFER_SIZE, _MONITORING_LLM_PROCESSOR
    _MONITORING_ENABLED = True
    _MONITORING_BUFFER_SIZE = buffer_size
    _MONITORING_LLM_PROCESSOR = llm_processor
    print(f"✓ Component monitoring enabled (buffer_size={buffer_size})")


def disable_monitoring():
    """Disable component monitoring globally."""
    global _MONITORING_ENABLED
    _MONITORING_ENABLED = False
    print("✓ Component monitoring disabled")


def is_monitoring_enabled() -> bool:
    """Check if monitoring is currently enabled."""
    return _MONITORING_ENABLED


def get_monitoring_config() -> dict:
    """Get current monitoring configuration."""
    return {
        "enabled": _MONITORING_ENABLED,
        "buffer_size": _MONITORING_BUFFER_SIZE,
        "has_llm_processor": _MONITORING_LLM_PROCESSOR is not None,
    }


def get_monitoring_buffer_size() -> int:
    """Get configured buffer size."""
    return _MONITORING_BUFFER_SIZE


def get_monitoring_llm_processor():
    """Get configured LLM processor."""
    return _MONITORING_LLM_PROCESSOR


# Environment variable support
if os.environ.get("AMOSAIC_MONITORING_ENABLED", "").lower() in ("true", "1", "yes"):
    buffer_size = int(os.environ.get("AMOSAIC_MONITORING_BUFFER_SIZE", "1000"))
    enable_monitoring(buffer_size=buffer_size)
