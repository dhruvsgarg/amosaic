"""
CORE AMOSAIC COMPONENTS - WORKLOAD AGNOSTIC

This module contains core component management functionality that is 
workload-agnostic. It should contain NO references to specific 
workloads (brand_concierge, etc.) or use-case specific logic.

For workload-specific component implementations, see: workload/<workload_name>/

This module provides consolidated component management functionality,
migrated and enhanced from:
- registry.py (component registry and discovery)
- component_wrapper.py (component wrapping and monitoring)
- core/component_manager.py (component lifecycle management)

Key Components:
- ComponentRegistry: Component discovery and management
- ComponentWrapper: Component execution monitoring and wrapping
- ComponentManager: Component lifecycle and metadata management
- ComponentLoader: Dynamic component loading and instantiation
"""

from .registry import ComponentRegistry, RegistryConfig
from .wrapper import ComponentWrapper, WrapperConfig
from .manager import ComponentManager, ComponentLoadConfig
from .loader import ComponentLoader, LoaderConfig
from .simple_component import SimpleComponent

__all__ = [
    "ComponentRegistry",
    "RegistryConfig",
    "ComponentWrapper",
    "WrapperConfig",
    "ComponentManager",
    "ComponentLoadConfig",
    "ComponentLoader",
    "LoaderConfig",
    "SimpleComponent",
]
