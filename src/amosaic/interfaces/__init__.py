"""
AMosaic Interface Definitions

This module defines the core interfaces and contracts that all
components, pipelines, and strategies must implement.

Key Interfaces:
- Pipeline: Workflow execution interface
- Component: Component execution and metadata interface  
- Strategy: Search strategy interface
- Config: Configuration management interface
"""

from .pipeline import Pipeline, PipelineConfig
from .component import Component, ComponentInterface, ComponentMetadata
from .strategy import Strategy, StrategyConfig
from .config import ConfigLoader, ConfigValidator

__all__ = [
    "Pipeline",
    "PipelineConfig",
    "Component",
    "ComponentInterface",
    "ComponentMetadata",
    "Strategy",
    "StrategyConfig",
    "ConfigLoader",
    "ConfigValidator",
]
