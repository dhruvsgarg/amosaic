"""
AMosaic Core Orchestration Module

This module provides the consolidated orchestration logic, combining the best
features from the original orchestrator.py and the new execution_engine.py.

Key Components:
- Orchestrator: Main workflow orchestration with LangGraph integration
"""

from .orchestrator import Orchestrator

__all__ = [
    "Orchestrator",
]
