"""
AMosaic Configuration Module

This module provides configuration management for the AMosaic system,
including schemas, loaders, validators, and configuration-driven
component discovery and registration.

Key Components:
- ConfigSchema: JSON schema definitions for various configuration types
- ConfigLoader: YAML/JSON configuration file loaders
- RegistryConfig: Registry configuration and component discovery
- SystemConfig: Overall system configuration management
"""

from .schemas import (
    ComponentConfigSchema,
    RegistryConfigSchema,
    PipelineConfigSchema,
    SystemConfigSchema,
)
from .loaders import YAMLConfigLoader, JSONConfigLoader, ConfigLoaderFactory
from .registry_config import RegistryConfigManager, ComponentDiscoveryConfig
from .system_config import SystemConfigManager, AMosaicConfig

__all__ = [
    "ComponentConfigSchema",
    "RegistryConfigSchema",
    "PipelineConfigSchema",
    "SystemConfigSchema",
    "YAMLConfigLoader",
    "JSONConfigLoader",
    "ConfigLoaderFactory",
    "RegistryConfigManager",
    "ComponentDiscoveryConfig",
    "SystemConfigManager",
    "AMosaicConfig",
]
