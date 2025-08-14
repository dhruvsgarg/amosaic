"""
System Configuration Manager

Provides overall system configuration management for AMosaic,
coordinating registries, pipelines, logging, monitoring, and security.
"""

from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from dataclasses import dataclass, field
import logging
import os
from ..interfaces.config import ConfigManager
from .registry_config import RegistryConfigManager
from .schemas import SchemaValidator
from .loaders import ConfigLoaderFactory

logger = logging.getLogger(__name__)


@dataclass
class AMosaicConfig:
    """Main AMosaic system configuration"""

    version: str
    registries: List[str] = field(default_factory=list)
    pipelines: Dict[str, Union[str, Dict[str, Any]]] = field(default_factory=dict)
    logging: Dict[str, Any] = field(default_factory=dict)
    monitoring: Dict[str, Any] = field(default_factory=dict)
    security: Dict[str, Any] = field(default_factory=dict)

    def add_registry(self, registry_path: str):
        """Add a registry configuration path"""
        if registry_path not in self.registries:
            self.registries.append(registry_path)

    def add_pipeline(self, name: str, config: Union[str, Dict[str, Any]]):
        """Add a pipeline configuration"""
        self.pipelines[name] = config

    def get_pipeline_config(self, name: str) -> Optional[Union[str, Dict[str, Any]]]:
        """Get pipeline configuration by name"""
        return self.pipelines.get(name)


class SystemConfigManager:
    """
    System-wide configuration manager for AMosaic.

    Coordinates all configuration aspects including registries,
    pipelines, logging, monitoring, and security.
    """

    def __init__(self):
        """Initialize system configuration manager"""
        self.config_manager = ConfigManager()
        self.registry_manager = RegistryConfigManager(self.config_manager)
        self.system_config: Optional[AMosaicConfig] = None
        self.config_file_path: Optional[Path] = None

        # Register configuration loaders
        self._register_default_loaders()

    def _register_default_loaders(self):
        """Register default configuration loaders"""
        yaml_loader = ConfigLoaderFactory.create_loader("yaml")
        json_loader = ConfigLoaderFactory.create_loader("json")
        env_loader = ConfigLoaderFactory.create_loader("environment")

        self.config_manager.register_loader(yaml_loader)
        self.config_manager.register_loader(json_loader)
        self.config_manager.register_loader(env_loader)

    def load_system_config(
        self, config_source: Union[str, Path, Dict[str, Any]]
    ) -> AMosaicConfig:
        """
        Load system configuration from source.

        Args:
            config_source: Path to config file or config dictionary

        Returns:
            Loaded system configuration

        Raises:
            ConfigurationError: If loading or validation fails
        """

        # Store config file path for reloading
        if isinstance(config_source, (str, Path)):
            self.config_file_path = Path(config_source)

        # Load and validate configuration
        config, validation_result = self.config_manager.load_and_validate(
            config_source, "system"
        )

        if not validation_result.is_valid:
            error_msg = (
                f"System configuration validation failed: {validation_result.errors}"
            )
            logger.error(error_msg)
            raise ValueError(error_msg)

        # Additional schema validation
        schema_errors = SchemaValidator.validate_system_config(config)
        if schema_errors:
            error_msg = f"System schema validation failed: {schema_errors}"
            logger.error(error_msg)
            raise ValueError(error_msg)

        # Create system config object
        self.system_config = AMosaicConfig(
            version=config["version"],
            registries=config["registries"],
            pipelines=config.get("pipelines", {}),
            logging=config.get("logging", {}),
            monitoring=config.get("monitoring", {}),
            security=config.get("security", {}),
        )

        # Configure logging
        self._configure_logging(self.system_config.logging)

        # Load registries
        self._load_registries(self.system_config.registries)

        # Configure monitoring
        self._configure_monitoring(self.system_config.monitoring)

        # Configure security
        self._configure_security(self.system_config.security)

        logger.info(f"Loaded system configuration version {self.system_config.version}")
        return self.system_config

    def _configure_logging(self, logging_config: Dict[str, Any]):
        """Configure system logging based on configuration"""

        if not logging_config:
            return

        # Set logging level
        level = logging_config.get("level", "INFO")
        numeric_level = getattr(logging, level.upper(), logging.INFO)
        logging.getLogger().setLevel(numeric_level)

        # Configure log format
        log_format = logging_config.get(
            "format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        formatter = logging.Formatter(log_format)

        # Configure file logging if specified
        log_file = logging_config.get("file")
        if log_file:
            log_path = Path(log_file).expanduser()
            log_path.parent.mkdir(parents=True, exist_ok=True)

            # Check for log rotation configuration
            rotation_config = logging_config.get("rotation", {})
            if rotation_config.get("enabled", False):
                from logging.handlers import RotatingFileHandler

                max_size_str = rotation_config.get("max_size", "10MB")
                max_size = self._parse_size(max_size_str)
                backup_count = rotation_config.get("backup_count", 5)

                handler = RotatingFileHandler(
                    log_path, maxBytes=max_size, backupCount=backup_count
                )
            else:
                handler = logging.FileHandler(log_path)

            handler.setFormatter(formatter)
            logging.getLogger().addHandler(handler)

        # Ensure console logging is configured
        if not any(
            isinstance(h, logging.StreamHandler) for h in logging.getLogger().handlers
        ):
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            logging.getLogger().addHandler(console_handler)

        logger.info("Configured logging based on system configuration")

    def _parse_size(self, size_str: str) -> int:
        """Parse size string (e.g., '10MB') to bytes"""
        size_str = size_str.upper()

        if size_str.endswith("KB"):
            return int(size_str[:-2]) * 1024
        elif size_str.endswith("MB"):
            return int(size_str[:-2]) * 1024 * 1024
        elif size_str.endswith("GB"):
            return int(size_str[:-2]) * 1024 * 1024 * 1024
        else:
            return int(size_str)

    def _load_registries(self, registry_configs: List[Union[str, Dict[str, Any]]]):
        """Load all registry configurations"""

        loaded_count = 0

        for registry_config in registry_configs:
            try:
                registry_name = self.registry_manager.load_registry_config(
                    registry_config
                )
                loaded_count += 1
                logger.info(f"Loaded registry: {registry_name}")
            except Exception as e:
                logger.error(
                    f"Failed to load registry configuration {registry_config}: {e}"
                )
                raise

        logger.info(f"Loaded {loaded_count} registries")

    def _configure_monitoring(self, monitoring_config: Dict[str, Any]):
        """Configure system monitoring"""

        if not monitoring_config.get("enabled", True):
            logger.info("System monitoring disabled")
            return

        # Configure metrics endpoint
        metrics_port = monitoring_config.get("metrics_port")
        if metrics_port:
            logger.info(f"Metrics endpoint would be configured on port {metrics_port}")
            # TODO: Implement metrics endpoint

        # Configure health check
        health_config = monitoring_config.get("health_check", {})
        if health_config.get("enabled", True):
            health_port = health_config.get("port", 8080)
            health_path = health_config.get("path", "/health")
            logger.info(
                f"Health check would be configured at port {health_port}, path {health_path}"
            )
            # TODO: Implement health check endpoint

        logger.info("Configured system monitoring")

    def _configure_security(self, security_config: Dict[str, Any]):
        """Configure system security"""

        # Configure authentication
        auth_config = security_config.get("authentication", {})
        if auth_config.get("enabled", False):
            auth_type = auth_config.get("type", "api_key")
            logger.info(f"Authentication would be configured with type: {auth_type}")
            # TODO: Implement authentication

        # Configure authorization
        authz_config = security_config.get("authorization", {})
        if authz_config.get("enabled", False):
            authz_type = authz_config.get("type", "rbac")
            logger.info(f"Authorization would be configured with type: {authz_type}")
            # TODO: Implement authorization

        if auth_config.get("enabled") or authz_config.get("enabled"):
            logger.info("Configured system security")

    def get_registry_manager(self) -> RegistryConfigManager:
        """Get the registry configuration manager"""
        return self.registry_manager

    def get_system_config(self) -> Optional[AMosaicConfig]:
        """Get the current system configuration"""
        return self.system_config

    def reload_system_config(self):
        """Reload system configuration from file"""

        if not self.config_file_path:
            raise ValueError("No configuration file path available for reloading")

        logger.info("Reloading system configuration...")
        self.load_system_config(self.config_file_path)

    def validate_system_config(self) -> Dict[str, Any]:
        """
        Validate the entire system configuration.

        Returns:
            Validation results for all components
        """

        if not self.system_config:
            raise ValueError("No system configuration loaded")

        validation_results = {
            "system_config": {"is_valid": True, "errors": []},
            "registries": {},
        }

        # Validate each registry
        for registry_name in self.registry_manager.list_registries():
            try:
                registry_validation = self.registry_manager.validate_registry(
                    registry_name
                )
                validation_results["registries"][registry_name] = registry_validation
            except Exception as e:
                validation_results["registries"][registry_name] = {
                    "is_valid": False,
                    "error": str(e),
                }

        # Calculate overall validity
        all_valid = all(
            result.get("summary", {}).get("success_rate", 0) == 1.0
            for result in validation_results["registries"].values()
            if isinstance(result, dict) and "summary" in result
        )

        validation_results["overall_valid"] = all_valid

        logger.info(f"System validation completed. Overall valid: {all_valid}")
        return validation_results

    def get_system_statistics(self) -> Dict[str, Any]:
        """Get comprehensive system statistics"""

        if not self.system_config:
            raise ValueError("No system configuration loaded")

        stats = {
            "system_version": self.system_config.version,
            "registries_count": len(self.registry_manager.list_registries()),
            "pipelines_count": len(self.system_config.pipelines),
            "registries": {},
            "total_components": 0,
            "total_capabilities": set(),
        }

        # Collect registry statistics
        for registry_name in self.registry_manager.list_registries():
            try:
                registry_stats = self.registry_manager.get_registry_statistics(
                    registry_name
                )
                stats["registries"][registry_name] = registry_stats
                stats["total_components"] += registry_stats.get("total_components", 0)

                # Collect unique capabilities
                capability_dist = registry_stats.get("capability_distribution", {})
                stats["total_capabilities"].update(capability_dist.keys())

            except Exception as e:
                logger.error(
                    f"Failed to get statistics for registry {registry_name}: {e}"
                )

        stats["total_capabilities"] = len(stats["total_capabilities"])

        return stats

    def search_components(
        self,
        query: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        registries: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for components across the system.

        Args:
            query: Text query to match
            capabilities: Required capabilities
            tags: Required tags
            registries: Specific registries to search

        Returns:
            List of matching components
        """

        return self.registry_manager.search_components(
            query=query, capabilities=capabilities, tags=tags, registries=registries
        )

    @classmethod
    def create_default_config(cls, config_dir: Path) -> Path:
        """
        Create a default system configuration file.

        Args:
            config_dir: Directory to create config in

        Returns:
            Path to created config file
        """

        config_dir = Path(config_dir)
        config_dir.mkdir(parents=True, exist_ok=True)

        default_config = {
            "version": "1.0.0",
            "registries": [
                {
                    "name": "default",
                    "discovery": {
                        "enabled": True,
                        "paths": ["./components"],
                        "patterns": ["*.yaml", "*.yml"],
                        "recursive": True,
                    },
                    "validation": {
                        "strict": False,
                        "on_load": True,
                        "schema_validation": True,
                    },
                    "caching": {"enabled": True},
                }
            ],
            "pipelines": {
                "default": {
                    "type": "sequential",
                    "planner": {"type": "static"},
                    "orchestrator": {"type": "sequential"},
                }
            },
            "logging": {
                "level": "INFO",
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            },
            "monitoring": {
                "enabled": True,
                "health_check": {"enabled": True, "port": 8080, "path": "/health"},
            },
        }

        config_file = config_dir / "amosaic.yaml"

        import yaml

        with open(config_file, "w") as f:
            yaml.dump(default_config, f, default_flow_style=False, sort_keys=False)

        logger.info(f"Created default configuration file: {config_file}")
        return config_file

    @classmethod
    def find_config_file(
        cls, search_paths: Optional[List[Path]] = None
    ) -> Optional[Path]:
        """
        Find system configuration file in standard locations.

        Args:
            search_paths: Additional paths to search

        Returns:
            Path to config file if found, None otherwise
        """

        if search_paths is None:
            search_paths = []

        # Standard search paths
        standard_paths = [
            Path.cwd() / "amosaic.yaml",
            Path.cwd() / "amosaic.yml",
            Path.cwd() / "config" / "amosaic.yaml",
            Path.home() / ".amosaic" / "config.yaml",
            Path.home() / ".config" / "amosaic" / "config.yaml",
        ]

        # Add system paths for Unix-like systems
        if os.name != "nt":
            standard_paths.append(Path("/etc/amosaic/config.yaml"))

        # Combine all paths
        all_paths = search_paths + standard_paths

        for path in all_paths:
            if path.exists() and path.is_file():
                logger.info(f"Found configuration file: {path}")
                return path

        return None
