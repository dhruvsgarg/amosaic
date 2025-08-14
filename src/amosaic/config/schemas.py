"""
Configuration Schemas

Defines JSON schemas for validating various configuration types
in the AMosaic system. These schemas ensure that configuration
files are well-formed and contain all required fields.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field


@dataclass
class ComponentConfigSchema:
    """Schema definition for component configuration"""

    @staticmethod
    def get_schema() -> Dict[str, Any]:
        """Get JSON schema for component configuration"""
        return {
            "type": "object",
            "properties": {
                "id": {
                    "type": "string",
                    "pattern": "^[a-zA-Z][a-zA-Z0-9_-]*$",
                    "description": "Unique component identifier",
                },
                "name": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Human-readable component name",
                },
                "version": {
                    "type": "string",
                    "pattern": "^\\d+\\.\\d+\\.\\d+(?:-[a-zA-Z0-9]+)?$",
                    "description": "Semantic version (e.g., 1.0.0)",
                },
                "capabilities": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "uniqueItems": True,
                    "description": "List of capabilities this component provides",
                },
                "input_schema": {
                    "type": "object",
                    "description": "JSON schema for component input validation",
                },
                "output_schema": {
                    "type": "object",
                    "description": "JSON schema for component output validation",
                },
                "author": {"type": "string", "description": "Component author"},
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Tags for categorization and discovery",
                },
                "description": {
                    "type": "string",
                    "description": "Component description",
                },
                "dependencies": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of required dependencies",
                },
                "static_params": {
                    "type": "object",
                    "description": "Static parameters for component configuration",
                },
                "implementation": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": [
                                "python_module",
                                "python_function",
                                "external_command",
                                "http_service",
                            ],
                            "description": "Type of component implementation",
                        },
                        "module_path": {
                            "type": "string",
                            "description": "Python module path (for python_module type)",
                        },
                        "function_name": {
                            "type": "string",
                            "description": "Function name (for python_function type)",
                        },
                        "command": {
                            "type": "string",
                            "description": "Command to execute (for external_command type)",
                        },
                        "endpoint": {
                            "type": "string",
                            "format": "uri",
                            "description": "HTTP endpoint (for http_service type)",
                        },
                        "config": {
                            "type": "object",
                            "description": "Implementation-specific configuration",
                        },
                    },
                    "required": ["type"],
                    "description": "Component implementation details",
                },
            },
            "required": [
                "id",
                "name",
                "version",
                "capabilities",
                "input_schema",
                "output_schema",
                "author",
                "tags",
            ],
            "additionalProperties": False,
        }

    @staticmethod
    def get_minimal_schema() -> Dict[str, Any]:
        """Get minimal schema for basic component validation"""
        return {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "version": {"type": "string"},
                "capabilities": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                },
            },
            "required": ["id", "name", "version", "capabilities"],
            "additionalProperties": True,
        }


@dataclass
class RegistryConfigSchema:
    """Schema definition for registry configuration"""

    @staticmethod
    def get_schema() -> Dict[str, Any]:
        """Get JSON schema for registry configuration"""
        return {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Registry name"},
                "version": {"type": "string", "description": "Registry version"},
                "discovery": {
                    "type": "object",
                    "properties": {
                        "enabled": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable automatic component discovery",
                        },
                        "paths": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Paths to search for components",
                        },
                        "patterns": {
                            "type": "array",
                            "items": {"type": "string"},
                            "default": ["*.yaml", "*.yml"],
                            "description": "File patterns to match",
                        },
                        "recursive": {
                            "type": "boolean",
                            "default": True,
                            "description": "Search recursively in subdirectories",
                        },
                        "auto_reload": {
                            "type": "boolean",
                            "default": False,
                            "description": "Automatically reload components on file changes",
                        },
                    },
                    "required": ["paths"],
                    "description": "Component discovery configuration",
                },
                "validation": {
                    "type": "object",
                    "properties": {
                        "strict": {
                            "type": "boolean",
                            "default": False,
                            "description": "Use strict validation mode",
                        },
                        "on_load": {
                            "type": "boolean",
                            "default": True,
                            "description": "Validate components on load",
                        },
                        "schema_validation": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable JSON schema validation",
                        },
                    },
                    "description": "Validation configuration",
                },
                "caching": {
                    "type": "object",
                    "properties": {
                        "enabled": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable component caching",
                        },
                        "ttl": {
                            "type": "number",
                            "minimum": 0,
                            "description": "Cache time-to-live in seconds (0 = no expiration)",
                        },
                        "max_size": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Maximum number of cached components",
                        },
                    },
                    "description": "Caching configuration",
                },
                "components": {
                    "type": "object",
                    "patternProperties": {
                        "^[a-zA-Z][a-zA-Z0-9_-]*$": {
                            "oneOf": [
                                {
                                    "type": "string",
                                    "description": "Path to component file",
                                },
                                {
                                    "$ref": "#/definitions/component",
                                    "description": "Inline component definition",
                                },
                            ]
                        }
                    },
                    "description": "Explicit component definitions",
                },
            },
            "required": ["name", "discovery"],
            "definitions": {"component": ComponentConfigSchema.get_schema()},
            "additionalProperties": False,
        }


@dataclass
class PipelineConfigSchema:
    """Schema definition for pipeline configuration"""

    @staticmethod
    def get_schema() -> Dict[str, Any]:
        """Get JSON schema for pipeline configuration"""
        return {
            "type": "object",
            "properties": {
                "type": {
                    "type": "string",
                    "enum": ["sequential", "parallel", "dag", "custom"],
                    "description": "Pipeline execution type",
                },
                "name": {"type": "string", "description": "Pipeline name"},
                "description": {
                    "type": "string",
                    "description": "Pipeline description",
                },
                "planner": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": ["static", "dynamic", "llm", "custom"],
                            "description": "Planner type",
                        },
                        "config": {
                            "type": "object",
                            "description": "Planner-specific configuration",
                        },
                    },
                    "required": ["type"],
                    "description": "Planning configuration",
                },
                "orchestrator": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "enum": ["sequential", "parallel", "langgraph", "custom"],
                            "description": "Orchestrator type",
                        },
                        "config": {
                            "type": "object",
                            "description": "Orchestrator-specific configuration",
                        },
                    },
                    "required": ["type"],
                    "description": "Orchestration configuration",
                },
                "evaluation": {
                    "type": "object",
                    "properties": {
                        "enabled": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable evaluation",
                        },
                        "metrics": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Evaluation metrics to compute",
                        },
                        "config": {
                            "type": "object",
                            "description": "Evaluation-specific configuration",
                        },
                    },
                    "description": "Evaluation configuration",
                },
                "monitoring": {
                    "type": "object",
                    "properties": {
                        "enabled": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable monitoring",
                        },
                        "trace": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable execution tracing",
                        },
                        "metrics": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable performance metrics",
                        },
                    },
                    "description": "Monitoring configuration",
                },
            },
            "required": ["type", "planner", "orchestrator"],
            "additionalProperties": False,
        }


@dataclass
class SystemConfigSchema:
    """Schema definition for overall system configuration"""

    @staticmethod
    def get_schema() -> Dict[str, Any]:
        """Get JSON schema for system configuration"""
        return {
            "type": "object",
            "properties": {
                "version": {"type": "string", "description": "Configuration version"},
                "registries": {
                    "type": "array",
                    "items": {
                        "oneOf": [
                            {
                                "type": "string",
                                "description": "Path to registry config file",
                            },
                            {
                                "$ref": "#/definitions/registry",
                                "description": "Inline registry definition",
                            },
                        ]
                    },
                    "minItems": 1,
                    "description": "Registry configurations",
                },
                "pipelines": {
                    "type": "object",
                    "patternProperties": {
                        "^[a-zA-Z][a-zA-Z0-9_-]*$": {
                            "oneOf": [
                                {
                                    "type": "string",
                                    "description": "Path to pipeline config file",
                                },
                                {
                                    "$ref": "#/definitions/pipeline",
                                    "description": "Inline pipeline definition",
                                },
                            ]
                        }
                    },
                    "description": "Pipeline configurations",
                },
                "logging": {
                    "type": "object",
                    "properties": {
                        "level": {
                            "type": "string",
                            "enum": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
                            "default": "INFO",
                            "description": "Logging level",
                        },
                        "format": {
                            "type": "string",
                            "description": "Log message format",
                        },
                        "file": {"type": "string", "description": "Log file path"},
                        "rotation": {
                            "type": "object",
                            "properties": {
                                "enabled": {"type": "boolean", "default": False},
                                "max_size": {"type": "string", "default": "10MB"},
                                "backup_count": {"type": "integer", "default": 5},
                            },
                            "description": "Log rotation configuration",
                        },
                    },
                    "description": "Logging configuration",
                },
                "monitoring": {
                    "type": "object",
                    "properties": {
                        "enabled": {
                            "type": "boolean",
                            "default": True,
                            "description": "Enable system monitoring",
                        },
                        "metrics_port": {
                            "type": "integer",
                            "minimum": 1024,
                            "maximum": 65535,
                            "description": "Port for metrics endpoint",
                        },
                        "health_check": {
                            "type": "object",
                            "properties": {
                                "enabled": {"type": "boolean", "default": True},
                                "port": {
                                    "type": "integer",
                                    "minimum": 1024,
                                    "maximum": 65535,
                                },
                                "path": {"type": "string", "default": "/health"},
                            },
                            "description": "Health check configuration",
                        },
                    },
                    "description": "System monitoring configuration",
                },
                "security": {
                    "type": "object",
                    "properties": {
                        "authentication": {
                            "type": "object",
                            "properties": {
                                "enabled": {"type": "boolean", "default": False},
                                "type": {
                                    "type": "string",
                                    "enum": ["api_key", "jwt", "oauth"],
                                },
                                "config": {"type": "object"},
                            },
                            "description": "Authentication configuration",
                        },
                        "authorization": {
                            "type": "object",
                            "properties": {
                                "enabled": {"type": "boolean", "default": False},
                                "type": {"type": "string", "enum": ["rbac", "abac"]},
                                "config": {"type": "object"},
                            },
                            "description": "Authorization configuration",
                        },
                    },
                    "description": "Security configuration",
                },
            },
            "required": ["version", "registries"],
            "definitions": {
                "registry": RegistryConfigSchema.get_schema(),
                "pipeline": PipelineConfigSchema.get_schema(),
            },
            "additionalProperties": False,
        }


class SchemaValidator:
    """Utility class for schema validation"""

    @staticmethod
    def validate_component_config(
        config: Dict[str, Any], strict: bool = False
    ) -> List[str]:
        """Validate component configuration against schema"""
        try:
            import jsonschema
        except ImportError:
            return ["jsonschema library not available for validation"]
        
        try:
            schema = (
                ComponentConfigSchema.get_schema()
                if strict
                else ComponentConfigSchema.get_minimal_schema()
            )
            jsonschema.validate(config, schema)
            return []
        except jsonschema.ValidationError as e:
            return [f"Validation error: {e.message}"]
        except Exception as e:
            return [f"Validation failed: {str(e)}"]

    @staticmethod
    def validate_registry_config(config: Dict[str, Any]) -> List[str]:
        """Validate registry configuration against schema"""
        try:
            import jsonschema
        except ImportError:
            return ["jsonschema library not available for validation"]
        
        try:
            schema = RegistryConfigSchema.get_schema()
            jsonschema.validate(config, schema)
            return []
        except jsonschema.ValidationError as e:
            return [f"Validation error: {e.message}"]
        except Exception as e:
            return [f"Validation failed: {str(e)}"]

    @staticmethod
    def validate_pipeline_config(config: Dict[str, Any]) -> List[str]:
        """Validate pipeline configuration against schema"""
        try:
            import jsonschema
        except ImportError:
            return ["jsonschema library not available for validation"]
        
        try:
            schema = PipelineConfigSchema.get_schema()
            jsonschema.validate(config, schema)
            return []
        except jsonschema.ValidationError as e:
            return [f"Validation error: {e.message}"]
        except Exception as e:
            return [f"Validation failed: {str(e)}"]

    @staticmethod
    def validate_system_config(config: Dict[str, Any]) -> List[str]:
        """Validate system configuration against schema"""
        try:
            import jsonschema
        except ImportError:
            return ["jsonschema library not available for validation"]
        
        try:
            schema = SystemConfigSchema.get_schema()
            jsonschema.validate(config, schema)
            return []
        except jsonschema.ValidationError as e:
            return [f"Validation error: {e.message}"]
        except Exception as e:
            return [f"Validation failed: {str(e)}"]
