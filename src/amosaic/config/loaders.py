"""
Configuration Loaders

Implements concrete configuration loaders for various file formats
and sources. These loaders implement the ConfigLoader interface
from the interfaces module.
"""

from typing import Dict, Any, Union, List, Optional
from pathlib import Path
import yaml
import json
import logging
from ..interfaces.config import ConfigLoader, ConfigurationError

logger = logging.getLogger(__name__)


class YAMLConfigLoader(ConfigLoader):
    """Configuration loader for YAML files"""

    def __init__(self, safe_load: bool = True):
        """
        Initialize YAML config loader.

        Args:
            safe_load: Whether to use safe_load (recommended for security)
        """
        self.safe_load = safe_load

    def load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Load configuration from YAML file or string"""

        if isinstance(source, dict):
            return source

        source_path = Path(source)

        if not source_path.exists():
            raise ConfigurationError(
                f"YAML configuration file not found: {source_path}"
            )

        try:
            with open(source_path, "r", encoding="utf-8") as f:
                if self.safe_load:
                    config = yaml.safe_load(f)
                else:
                    config = yaml.load(f, Loader=yaml.FullLoader)

            if config is None:
                config = {}

            logger.info(f"Loaded YAML configuration from {source_path}")
            return config

        except yaml.YAMLError as e:
            raise ConfigurationError(f"Invalid YAML in {source_path}: {e}")
        except Exception as e:
            raise ConfigurationError(
                f"Failed to load YAML configuration from {source_path}: {e}"
            )

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if source is supported by this loader"""
        if isinstance(source, dict):
            return True

        path = Path(source)
        return path.suffix.lower() in [".yaml", ".yml"]

    def get_supported_formats(self) -> List[str]:
        """Get supported file formats"""
        return ["yaml", "yml"]


class JSONConfigLoader(ConfigLoader):
    """Configuration loader for JSON files"""

    def load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Load configuration from JSON file"""

        if isinstance(source, dict):
            return source

        source_path = Path(source)

        if not source_path.exists():
            raise ConfigurationError(
                f"JSON configuration file not found: {source_path}"
            )

        try:
            with open(source_path, "r", encoding="utf-8") as f:
                config = json.load(f)

            if not isinstance(config, dict):
                raise ConfigurationError(
                    f"JSON configuration must be an object, got {type(config)}"
                )

            logger.info(f"Loaded JSON configuration from {source_path}")
            return config

        except json.JSONDecodeError as e:
            raise ConfigurationError(f"Invalid JSON in {source_path}: {e}")
        except Exception as e:
            raise ConfigurationError(
                f"Failed to load JSON configuration from {source_path}: {e}"
            )

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if source is supported by this loader"""
        if isinstance(source, dict):
            return True

        path = Path(source)
        return path.suffix.lower() == ".json"

    def get_supported_formats(self) -> List[str]:
        """Get supported file formats"""
        return ["json"]


class EnvironmentConfigLoader(ConfigLoader):
    """Configuration loader for environment variables"""

    def __init__(self, prefix: str = "AMOSAIC_", separator: str = "_"):
        """
        Initialize environment config loader.

        Args:
            prefix: Environment variable prefix to look for
            separator: Separator for nested keys
        """
        self.prefix = prefix
        self.separator = separator

    def load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Load configuration from environment variables"""
        import os

        config = {}

        for key, value in os.environ.items():
            if key.startswith(self.prefix):
                # Remove prefix and convert to lowercase
                config_key = key[len(self.prefix) :].lower()

                # Handle nested keys
                if self.separator in config_key:
                    parts = config_key.split(self.separator)
                    current = config

                    # Navigate/create nested structure
                    for part in parts[:-1]:
                        if part not in current:
                            current[part] = {}
                        current = current[part]

                    # Set the final value
                    current[parts[-1]] = self._parse_env_value(value)
                else:
                    config[config_key] = self._parse_env_value(value)

        logger.info(f"Loaded {len(config)} configuration values from environment")
        return config

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if source is supported (always True for env loader)"""
        return True

    def get_supported_formats(self) -> List[str]:
        """Get supported formats"""
        return ["env", "environment"]

    def _parse_env_value(self, value: str) -> Union[str, int, float, bool, List[str]]:
        """Parse environment variable value to appropriate type"""

        # Handle boolean values
        if value.lower() in ("true", "1", "yes", "on"):
            return True
        elif value.lower() in ("false", "0", "no", "off"):
            return False

        # Handle lists (comma-separated)
        if "," in value:
            return [item.strip() for item in value.split(",")]

        # Try to parse as number
        try:
            if "." in value:
                return float(value)
            else:
                return int(value)
        except ValueError:
            pass

        # Return as string
        return value


class MultiSourceConfigLoader(ConfigLoader):
    """Configuration loader that can load from multiple sources and merge them"""

    def __init__(self, loaders: List[ConfigLoader] = None):
        """
        Initialize multi-source config loader.

        Args:
            loaders: List of config loaders to use
        """
        self.loaders = loaders or [
            YAMLConfigLoader(),
            JSONConfigLoader(),
            EnvironmentConfigLoader(),
        ]

    def load_config(
        self, source: Union[str, Path, Dict[str, Any], List]
    ) -> Dict[str, Any]:
        """Load configuration from multiple sources"""

        if isinstance(source, dict):
            return source

        if isinstance(source, (str, Path)):
            source = [source]

        if not isinstance(source, list):
            raise ConfigurationError(
                "MultiSourceConfigLoader requires a list of sources"
            )

        merged_config = {}

        for src in source:
            config = self._load_single_source(src)
            merged_config = self._merge_configs(merged_config, config)

        return merged_config

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if any loader supports the source"""
        if isinstance(source, (list, dict)):
            return True

        return any(loader.supports_source(source) for loader in self.loaders)

    def get_supported_formats(self) -> List[str]:
        """Get all supported formats from all loaders"""
        formats = []
        for loader in self.loaders:
            formats.extend(loader.get_supported_formats())
        return list(set(formats))

    def _load_single_source(
        self, source: Union[str, Path, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Load configuration from a single source"""

        for loader in self.loaders:
            if loader.supports_source(source):
                return loader.load_config(source)

        raise ConfigurationError(f"No suitable loader found for source: {source}")

    def _merge_configs(
        self, base: Dict[str, Any], override: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge two configuration dictionaries"""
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


class ConfigLoaderFactory:
    """Factory for creating configuration loaders"""

    _loaders = {
        "yaml": YAMLConfigLoader,
        "yml": YAMLConfigLoader,
        "json": JSONConfigLoader,
        "env": EnvironmentConfigLoader,
        "environment": EnvironmentConfigLoader,
        "multi": MultiSourceConfigLoader,
    }

    @classmethod
    def create_loader(cls, loader_type: str, **kwargs) -> ConfigLoader:
        """
        Create a configuration loader of the specified type.

        Args:
            loader_type: Type of loader to create
            **kwargs: Additional arguments for loader initialization

        Returns:
            Configured loader instance

        Raises:
            ConfigurationError: If loader type is not supported
        """

        if loader_type not in cls._loaders:
            available = ", ".join(cls._loaders.keys())
            raise ConfigurationError(
                f"Unknown loader type: {loader_type}. Available: {available}"
            )

        loader_class = cls._loaders[loader_type]
        return loader_class(**kwargs)

    @classmethod
    def register_loader(cls, loader_type: str, loader_class: type):
        """Register a custom loader type"""
        if not issubclass(loader_class, ConfigLoader):
            raise ConfigurationError("Loader class must inherit from ConfigLoader")

        cls._loaders[loader_type] = loader_class
        logger.info(f"Registered custom config loader: {loader_type}")

    @classmethod
    def get_supported_types(cls) -> List[str]:
        """Get list of supported loader types"""
        return list(cls._loaders.keys())

    @classmethod
    def create_default_loader(cls) -> ConfigLoader:
        """Create default multi-source loader"""
        return MultiSourceConfigLoader()


class ConfigTemplateLoader(ConfigLoader):
    """Configuration loader that supports template substitution"""

    def __init__(
        self, base_loader: ConfigLoader, template_vars: Optional[Dict[str, str]] = None
    ):
        """
        Initialize template config loader.

        Args:
            base_loader: Base loader to use for loading files
            template_vars: Variables for template substitution
        """
        self.base_loader = base_loader
        self.template_vars = template_vars or {}

    def load_config(self, source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
        """Load configuration with template substitution"""

        # Load base configuration
        config = self.base_loader.load_config(source)

        # Apply template substitution
        return self._substitute_templates(config)

    def supports_source(self, source: Union[str, Path, Dict[str, Any]]) -> bool:
        """Check if base loader supports the source"""
        return self.base_loader.supports_source(source)

    def get_supported_formats(self) -> List[str]:
        """Get supported formats from base loader"""
        return self.base_loader.get_supported_formats()

    def add_template_var(self, key: str, value: str):
        """Add a template variable"""
        self.template_vars[key] = value

    def _substitute_templates(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively substitute template variables in configuration"""
        import os

        # Combine template vars with environment variables
        all_vars = {**os.environ, **self.template_vars}

        def substitute_value(value):
            if isinstance(value, str):
                # Simple template substitution: ${VAR_NAME}
                for var_name, var_value in all_vars.items():
                    value = value.replace(f"${{{var_name}}}", var_value)
                return value
            elif isinstance(value, dict):
                return {k: substitute_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [substitute_value(item) for item in value]
            else:
                return value

        return substitute_value(config)
