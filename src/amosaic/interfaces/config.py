"""
Configuration Interface Definitions

Defines the contracts for configuration loading, validation, and management.
All configuration systems must conform to these interfaces.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union, Tuple
from dataclasses import dataclass, field
from pathlib import Path
import os


@dataclass
class ConfigValidationResult:
    """Result of configuration validation"""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def add_error(self, error: str):
        """Add validation error"""
        self.errors.append(error)
        self.is_valid = False

    def add_warning(self, warning: str):
        """Add validation warning"""
        self.warnings.append(warning)

    def has_errors(self) -> bool:
        """Check if there are validation errors"""
        return len(self.errors) > 0

    def has_warnings(self) -> bool:
        """Check if there are validation warnings"""
        return len(self.warnings) > 0


class ConfigLoader(ABC):
    """
    Abstract configuration loader interface.

    Configuration loaders are responsible for loading configuration
    from various sources (files, environment, databases, etc.)
    """

    @abstractmethod
    def load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """
        Load configuration from source.

        Args:
            source: Configuration source (file path, dict, etc.)

        Returns:
            Configuration dictionary

        Raises:
            ConfigurationError: If loading fails
        """
        pass

    @abstractmethod
    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """
        Check if loader supports the given source.

        Args:
            source: Configuration source to check

        Returns:
            True if source is supported, False otherwise
        """
        pass

    def get_supported_formats(self) -> List[str]:
        """
        Get list of supported configuration formats.

        Returns:
            List of format strings (e.g., ['yaml', 'json', 'toml'])
        """
        return []


class ConfigValidator(ABC):
    """
    Abstract configuration validator interface.

    Configuration validators ensure that loaded configuration
    meets required schemas and constraints.
    """

    @abstractmethod
    def validate_config(self, config: Dict[str, Any]) -> ConfigValidationResult:
        """
        Validate configuration against schema.

        Args:
            config: Configuration to validate

        Returns:
            Validation result with errors and warnings
        """
        pass

    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """
        Get configuration schema.

        Returns:
            Schema dictionary defining valid configuration structure
        """
        pass

    def validate_section(
        self, config: Dict[str, Any], section: str
    ) -> ConfigValidationResult:
        """
        Validate specific configuration section.

        Args:
            config: Full configuration
            section: Section name to validate

        Returns:
            Validation result for the section
        """
        result = ConfigValidationResult(is_valid=True)

        if section not in config:
            result.add_error(f"Missing required section: {section}")
        else:
            # Validate the specific section
            section_config = {section: config[section]}
            return self.validate_config(section_config)

        return result


class ConfigManager:
    """
    Configuration manager that coordinates loading and validation.

    Provides a unified interface for configuration management
    with support for multiple loaders and validators.
    """

    def __init__(self):
        self._loaders: List[ConfigLoader] = []
        self._validators: Dict[str, ConfigValidator] = {}
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._environment_overrides = True

    def register_loader(self, loader: ConfigLoader):
        """Register a configuration loader"""
        self._loaders.append(loader)

    def register_validator(self, config_type: str, validator: ConfigValidator):
        """Register a configuration validator for a specific type"""
        self._validators[config_type] = validator

    def load_and_validate(
        self,
        source: Union[str, Path, Dict[str, Any]],
        config_type: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], ConfigValidationResult]:
        """
        Load and validate configuration.

        Args:
            source: Configuration source
            config_type: Optional configuration type for validation

        Returns:
            Tuple of (loaded_config, validation_result)

        Raises:
            ConfigurationError: If no suitable loader found
        """
        # Load configuration
        config = self._load_config(source)

        # Apply environment overrides
        if self._environment_overrides:
            config = self._apply_environment_overrides(config)

        # Validate if validator is available
        validation_result = ConfigValidationResult(is_valid=True)
        if config_type and config_type in self._validators:
            validator = self._validators[config_type]
            validation_result = validator.validate_config(config)

        return config, validation_result

    def _load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Load configuration using registered loaders"""
        # If source is already a dict, return it
        if isinstance(source, dict):
            return source

        # Try each loader until one succeeds
        for loader in self._loaders:
            if loader.supports_source(source):
                return loader.load_config(source)

        raise ConfigurationError(f"No suitable loader found for source: {source}")

    def _apply_environment_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Apply environment variable overrides to configuration"""
        # Look for environment variables with AMOSAIC_ prefix
        env_overrides = {}

        for key, value in os.environ.items():
            if key.startswith("AMOSAIC_"):
                # Convert AMOSAIC_SECTION_KEY to nested dict structure
                config_key = key[8:].lower()  # Remove AMOSAIC_ prefix

                # Handle nested keys (e.g., AMOSAIC_REGISTRY_VALIDATION -> registry.validation)
                if "_" in config_key:
                    parts = config_key.split("_")
                    current = env_overrides
                    for part in parts[:-1]:
                        if part not in current:
                            current[part] = {}
                        current = current[part]
                    current[parts[-1]] = self._parse_env_value(value)
                else:
                    env_overrides[config_key] = self._parse_env_value(value)

        # Merge overrides into config
        return self._merge_configs(config, env_overrides)

    def _parse_env_value(self, value: str) -> Union[str, int, float, bool]:
        """Parse environment variable value to appropriate type"""
        # Try to parse as boolean
        if value.lower() in ("true", "false"):
            return value.lower() == "true"

        # Try to parse as integer
        try:
            return int(value)
        except ValueError:
            pass

        # Try to parse as float
        try:
            return float(value)
        except ValueError:
            pass

        # Return as string
        return value

    def _merge_configs(
        self, base: Dict[str, Any], override: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge override configuration into base configuration"""
        result = base.copy()

        for key, value in override.items():
            if (
                key in result
                and isinstance(result[key], dict)
                and isinstance(value, dict)
            ):
                result[key] = self._merge_configs(result[key], value)
            else:
                result[key] = value

        return result

    def enable_caching(self, cache_key: str, config: Dict[str, Any]):
        """Enable configuration caching"""
        self._cache[cache_key] = config

    def get_cached_config(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached configuration"""
        return self._cache.get(cache_key)

    def clear_cache(self):
        """Clear configuration cache"""
        self._cache.clear()


# Configuration schema definitions
@dataclass
class ConfigSchema:
    """Configuration schema definition"""

    required_sections: List[str] = field(default_factory=list)
    optional_sections: List[str] = field(default_factory=list)
    section_schemas: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def add_required_section(self, section: str, schema: Dict[str, Any]):
        """Add required section with schema"""
        self.required_sections.append(section)
        self.section_schemas[section] = schema

    def add_optional_section(self, section: str, schema: Dict[str, Any]):
        """Add optional section with schema"""
        self.optional_sections.append(section)
        self.section_schemas[section] = schema

    def get_section_schema(self, section: str) -> Optional[Dict[str, Any]]:
        """Get schema for specific section"""
        return self.section_schemas.get(section)


# Configuration exceptions
class ConfigurationError(Exception):
    """Base exception for configuration errors"""

    pass


class ConfigurationValidationError(ConfigurationError):
    """Exception for configuration validation failures"""

    def __init__(self, message: str, validation_result: ConfigValidationResult):
        super().__init__(message)
        self.validation_result = validation_result


class ConfigurationLoadError(ConfigurationError):
    """Exception for configuration loading failures"""

    pass


# Default configuration paths
class ConfigPaths:
    """Standard configuration paths for AMosaic"""

    @staticmethod
    def get_default_config_paths() -> List[Path]:
        """Get list of default configuration paths in priority order"""
        paths = []

        # 1. Current directory
        paths.append(Path.cwd() / "amosaic.yaml")
        paths.append(Path.cwd() / "amosaic.yml")
        paths.append(Path.cwd() / "config" / "amosaic.yaml")

        # 2. User config directory
        home = Path.home()
        paths.append(home / ".amosaic" / "config.yaml")
        paths.append(home / ".config" / "amosaic" / "config.yaml")

        # 3. System config directory
        if os.name != "nt":  # Unix-like systems
            paths.append(Path("/etc/amosaic/config.yaml"))

        return paths

    @staticmethod
    def find_config_file() -> Optional[Path]:
        """Find first existing configuration file in default paths"""
        for path in ConfigPaths.get_default_config_paths():
            if path.exists() and path.is_file():
                return path
        return None


# Configuration utilities
class ConfigUtils:
    """Utility functions for configuration management"""

    @staticmethod
    def expand_paths(config: Dict[str, Any]) -> Dict[str, Any]:
        """Expand relative paths in configuration to absolute paths"""

        def expand_value(value):
            if isinstance(value, str) and ("/" in value or "\\" in value):
                # Looks like a path, expand it
                path = Path(value).expanduser()
                if not path.is_absolute():
                    path = Path.cwd() / path
                return str(path.resolve())
            elif isinstance(value, dict):
                return {k: expand_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [expand_value(item) for item in value]
            return value

        return expand_value(config)

    @staticmethod
    def substitute_variables(
        config: Dict[str, Any], variables: Dict[str, str]
    ) -> Dict[str, Any]:
        """Substitute variables in configuration values"""

        def substitute_value(value):
            if isinstance(value, str):
                for var_name, var_value in variables.items():
                    value = value.replace(f"${{{var_name}}}", var_value)
                return value
            elif isinstance(value, dict):
                return {k: substitute_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [substitute_value(item) for item in value]
            return value

        return substitute_value(config)
