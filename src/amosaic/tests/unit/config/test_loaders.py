"""
Unit tests for configuration loaders.

Tests the various configuration loaders including YAML, JSON,
environment, and multi-source loaders.
"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, mock_open
from src.amosaic.config.loaders import (
    YAMLConfigLoader,
    JSONConfigLoader,
    EnvironmentConfigLoader,
    MultiSourceConfigLoader,
    ConfigLoaderFactory,
    ConfigTemplateLoader,
)
from src.amosaic.interfaces.config import ConfigurationError


class TestYAMLConfigLoader:
    """Test YAML configuration loader"""

    def test_load_from_dict(self):
        loader = YAMLConfigLoader()
        config_dict = {"key": "value", "nested": {"item": 123}}

        result = loader.load_config(config_dict)

        assert result == config_dict

    def test_load_from_file(self):
        yaml_content = """
        name: test_config
        version: 1.0.0
        settings:
          debug: true
          timeout: 30
        """

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            temp_path = f.name

        try:
            loader = YAMLConfigLoader()
            result = loader.load_config(temp_path)

            assert result["name"] == "test_config"
            assert result["version"] == "1.0.0"
            assert result["settings"]["debug"] is True
            assert result["settings"]["timeout"] == 30
        finally:
            os.unlink(temp_path)

    def test_load_nonexistent_file(self):
        loader = YAMLConfigLoader()

        with pytest.raises(
            ConfigurationError, match="YAML configuration file not found"
        ):
            loader.load_config("nonexistent.yaml")

    def test_load_invalid_yaml(self):
        invalid_yaml = "key: value\n  invalid: indentation"

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(invalid_yaml)
            temp_path = f.name

        try:
            loader = YAMLConfigLoader()
            with pytest.raises(ConfigurationError, match="Invalid YAML"):
                loader.load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_supports_source(self):
        loader = YAMLConfigLoader()

        assert loader.supports_source({"key": "value"}) is True
        assert loader.supports_source("config.yaml") is True
        assert loader.supports_source("config.yml") is True
        assert loader.supports_source("config.json") is False
        assert loader.supports_source("config.txt") is False

    def test_get_supported_formats(self):
        loader = YAMLConfigLoader()
        formats = loader.get_supported_formats()

        assert "yaml" in formats
        assert "yml" in formats


class TestJSONConfigLoader:
    """Test JSON configuration loader"""

    def test_load_from_dict(self):
        loader = JSONConfigLoader()
        config_dict = {"key": "value", "nested": {"item": 123}}

        result = loader.load_config(config_dict)

        assert result == config_dict

    def test_load_from_file(self):
        json_content = {
            "name": "test_config",
            "version": "1.0.0",
            "settings": {"debug": True, "timeout": 30},
        }

        import json

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(json_content, f)
            temp_path = f.name

        try:
            loader = JSONConfigLoader()
            result = loader.load_config(temp_path)

            assert result == json_content
        finally:
            os.unlink(temp_path)

    def test_load_nonexistent_file(self):
        loader = JSONConfigLoader()

        with pytest.raises(
            ConfigurationError, match="JSON configuration file not found"
        ):
            loader.load_config("nonexistent.json")

    def test_load_invalid_json(self):
        invalid_json = '{"key": "value", "invalid": }'

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write(invalid_json)
            temp_path = f.name

        try:
            loader = JSONConfigLoader()
            with pytest.raises(ConfigurationError, match="Invalid JSON"):
                loader.load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_load_non_dict_json(self):
        json_content = '["array", "instead", "of", "object"]'

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write(json_content)
            temp_path = f.name

        try:
            loader = JSONConfigLoader()
            with pytest.raises(
                ConfigurationError, match="JSON configuration must be an object"
            ):
                loader.load_config(temp_path)
        finally:
            os.unlink(temp_path)

    def test_supports_source(self):
        loader = JSONConfigLoader()

        assert loader.supports_source({"key": "value"}) is True
        assert loader.supports_source("config.json") is True
        assert loader.supports_source("config.yaml") is False


class TestEnvironmentConfigLoader:
    """Test environment configuration loader"""

    def test_load_simple_config(self):
        env_vars = {
            "AMOSAIC_DEBUG": "true",
            "AMOSAIC_TIMEOUT": "30",
            "AMOSAIC_HOST": "localhost",
        }

        with patch.dict(os.environ, env_vars, clear=False):
            loader = EnvironmentConfigLoader()
            result = loader.load_config("dummy")

            assert result["debug"] is True
            assert result["timeout"] == 30
            assert result["host"] == "localhost"

    def test_load_nested_config(self):
        env_vars = {
            "AMOSAIC_DATABASE_HOST": "db.example.com",
            "AMOSAIC_DATABASE_PORT": "5432",
            "AMOSAIC_CACHE_ENABLED": "false",
        }

        with patch.dict(os.environ, env_vars, clear=False):
            loader = EnvironmentConfigLoader()
            result = loader.load_config("dummy")

            assert result["database"]["host"] == "db.example.com"
            assert result["database"]["port"] == 5432
            assert result["cache"]["enabled"] is False

    def test_load_list_values(self):
        env_vars = {
            "AMOSAIC_TAGS": "tag1,tag2,tag3",
            "AMOSAIC_PATHS": "/path1, /path2, /path3",
        }

        with patch.dict(os.environ, env_vars, clear=False):
            loader = EnvironmentConfigLoader()
            result = loader.load_config("dummy")

            assert result["tags"] == ["tag1", "tag2", "tag3"]
            assert result["paths"] == ["/path1", "/path2", "/path3"]

    def test_custom_prefix(self):
        env_vars = {"MYAPP_DEBUG": "true", "MYAPP_PORT": "8080"}

        with patch.dict(os.environ, env_vars, clear=False):
            loader = EnvironmentConfigLoader(prefix="MYAPP_")
            result = loader.load_config("dummy")

            assert result["debug"] is True
            assert result["port"] == 8080

    def test_supports_source(self):
        loader = EnvironmentConfigLoader()

        assert loader.supports_source("anything") is True
        assert loader.supports_source({"key": "value"}) is True


class TestMultiSourceConfigLoader:
    """Test multi-source configuration loader"""

    def test_load_from_multiple_sources(self):
        # Create temporary files
        yaml_content = """
        name: test_app
        version: 1.0.0
        database:
          host: localhost
        """

        json_content = {
            "database": {"port": 5432, "name": "testdb"},
            "cache": {"enabled": True},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as yaml_f:
            yaml_f.write(yaml_content)
            yaml_path = yaml_f.name

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as json_f:
            import json

            json.dump(json_content, json_f)
            json_path = json_f.name

        try:
            loader = MultiSourceConfigLoader()
            result = loader.load_config([yaml_path, json_path])

            # Check merged configuration
            assert result["name"] == "test_app"
            assert result["version"] == "1.0.0"
            assert result["database"]["host"] == "localhost"
            assert result["database"]["port"] == 5432
            assert result["database"]["name"] == "testdb"
            assert result["cache"]["enabled"] is True
        finally:
            os.unlink(yaml_path)
            os.unlink(json_path)

    def test_load_with_environment_override(self):
        yaml_content = """
        debug: false
        timeout: 10
        """

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write(yaml_content)
            yaml_path = f.name

        env_vars = {"AMOSAIC_DEBUG": "true", "AMOSAIC_TIMEOUT": "30"}

        try:
            with patch.dict(os.environ, env_vars, clear=False):
                loader = MultiSourceConfigLoader()
                result = loader.load_config([yaml_path, "env"])

                # Environment should override YAML
                assert result["debug"] is True
                assert result["timeout"] == 30
        finally:
            os.unlink(yaml_path)

    def test_supports_source(self):
        loader = MultiSourceConfigLoader()

        assert loader.supports_source(["config.yaml", "config.json"]) is True
        assert loader.supports_source({"key": "value"}) is True
        assert loader.supports_source("config.yaml") is True


class TestConfigLoaderFactory:
    """Test configuration loader factory"""

    def test_create_yaml_loader(self):
        loader = ConfigLoaderFactory.create_loader("yaml")

        assert isinstance(loader, YAMLConfigLoader)

    def test_create_json_loader(self):
        loader = ConfigLoaderFactory.create_loader("json")

        assert isinstance(loader, JSONConfigLoader)

    def test_create_env_loader(self):
        loader = ConfigLoaderFactory.create_loader("env")

        assert isinstance(loader, EnvironmentConfigLoader)

    def test_create_multi_loader(self):
        loader = ConfigLoaderFactory.create_loader("multi")

        assert isinstance(loader, MultiSourceConfigLoader)

    def test_create_unknown_loader(self):
        with pytest.raises(ConfigurationError, match="Unknown loader type"):
            ConfigLoaderFactory.create_loader("unknown")

    def test_get_supported_types(self):
        types = ConfigLoaderFactory.get_supported_types()

        assert "yaml" in types
        assert "json" in types
        assert "env" in types
        assert "multi" in types

    def test_create_default_loader(self):
        loader = ConfigLoaderFactory.create_default_loader()

        assert isinstance(loader, MultiSourceConfigLoader)

    def test_register_custom_loader(self):
        class CustomLoader(YAMLConfigLoader):
            pass

        ConfigLoaderFactory.register_loader("custom", CustomLoader)

        loader = ConfigLoaderFactory.create_loader("custom")
        assert isinstance(loader, CustomLoader)


class TestConfigTemplateLoader:
    """Test configuration template loader"""

    def test_template_substitution(self):
        base_loader = YAMLConfigLoader()
        template_vars = {"APP_NAME": "test_app", "VERSION": "1.0.0"}

        loader = ConfigTemplateLoader(base_loader, template_vars)

        config = {
            "name": "${APP_NAME}",
            "version": "${VERSION}",
            "description": "This is ${APP_NAME} version ${VERSION}",
        }

        result = loader.load_config(config)

        assert result["name"] == "test_app"
        assert result["version"] == "1.0.0"
        assert result["description"] == "This is test_app version 1.0.0"

    def test_environment_variable_substitution(self):
        base_loader = YAMLConfigLoader()
        loader = ConfigTemplateLoader(base_loader)

        env_vars = {"TEST_HOST": "localhost", "TEST_PORT": "8080"}

        with patch.dict(os.environ, env_vars, clear=False):
            config = {
                "host": "${TEST_HOST}",
                "port": "${TEST_PORT}",
                "url": "http://${TEST_HOST}:${TEST_PORT}",
            }

            result = loader.load_config(config)

            assert result["host"] == "localhost"
            assert result["port"] == "8080"
            assert result["url"] == "http://localhost:8080"

    def test_nested_template_substitution(self):
        base_loader = YAMLConfigLoader()
        template_vars = {"DB_HOST": "database.example.com"}

        loader = ConfigTemplateLoader(base_loader, template_vars)

        config = {
            "database": {
                "host": "${DB_HOST}",
                "connection_string": "postgresql://user:pass@${DB_HOST}:5432/db",
            },
            "services": ["service1", "service2"],
        }

        result = loader.load_config(config)

        assert result["database"]["host"] == "database.example.com"
        assert (
            result["database"]["connection_string"]
            == "postgresql://user:pass@database.example.com:5432/db"
        )
        assert result["services"] == ["service1", "service2"]  # Lists unchanged

    def test_add_template_var(self):
        base_loader = YAMLConfigLoader()
        loader = ConfigTemplateLoader(base_loader)

        loader.add_template_var("CUSTOM_VAR", "custom_value")

        config = {"value": "${CUSTOM_VAR}"}
        result = loader.load_config(config)

        assert result["value"] == "custom_value"
