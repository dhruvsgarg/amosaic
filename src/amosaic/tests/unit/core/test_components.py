"""
Unit tests for the consolidated component management system.

Tests the ComponentRegistry, ComponentWrapper, ComponentManager, and ComponentLoader
functionality in the core.components module.
"""

import pytest
import tempfile
import json
import yaml
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

from src.amosaic.core.components import (
    ComponentRegistry,
    RegistryConfig,
    ComponentWrapper,
    WrapperConfig,
    ComponentManager,
    ComponentLoadConfig,
    ComponentLoader,
    LoaderConfig,
)
from src.amosaic.interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
    ComponentValidationResult,
)


class MockComponentInterface(ComponentInterface):
    """Mock component interface implementation for testing"""

    def __init__(self, name: str = "test_component", **kwargs):
        self.name = name
        self.kwargs = kwargs
        self.execution_count = 0

    def execute(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Mock execute method"""
        self.execution_count += 1
        return {
            "result": f"processed {data.get('input', 'no_input')}",
            "count": self.execution_count,
        }

    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Mock input validation - always returns True"""
        return True

    def get_metadata(self) -> ComponentMetadata:
        """Mock metadata - return basic metadata"""
        return ComponentMetadata(
            id=self.name,
            name=f"Mock {self.name}",
            version="1.0.0",
            capabilities=["test"],
            input_schema={"type": "object"},
            output_schema={"type": "object"},
        )


class MockComponent(Component):
    """Mock component wrapper for testing"""

    def __init__(self, name: str = "test_component", **kwargs):
        interface = MockComponentInterface(name, **kwargs)
        metadata = interface.get_metadata()
        super().__init__(metadata, interface)
        self.name = name  # Expose name attribute for testing


@pytest.fixture
def sample_component_metadata():
    """Sample component metadata for testing"""
    return ComponentMetadata(
        id="test_component_1",
        name="Test Component",
        version="1.0.0",
        capabilities=["data_processing", "text_analysis"],
        input_schema={"type": "object", "properties": {"input": {"type": "string"}}},
        output_schema={"type": "object", "properties": {"result": {"type": "string"}}},
        tags=["test", "processor"],
        author="test_author",
        description="Test component for unit testing",
    )


@pytest.fixture
def registry_config():
    """Sample registry configuration for testing"""
    return RegistryConfig(
        component_paths=[],
        auto_discovery=False,  # Disable for testing
        validate_on_load=True,
        cache_components=True,
        strict_validation=False,
    )


@pytest.fixture
def wrapper_config():
    """Sample wrapper configuration for testing"""
    return WrapperConfig(
        enable_monitoring=False,  # Disable for testing
        enable_performance_tracking=False,
        log_method_calls=False,
        wrap_private_methods=False,
    )


@pytest.fixture
def load_config():
    """Sample component load configuration for testing"""
    return ComponentLoadConfig(
        validate_on_load=True,
        cache_components=True,
        auto_wrap_components=False,  # Disable for testing
        strict_validation=False,
    )


class TestComponentRegistry:
    """Test cases for ComponentRegistry"""

    def test_registry_initialization(self, registry_config):
        """Test registry initialization with configuration"""
        registry = ComponentRegistry(
            config=registry_config, registry_name="test_registry"
        )

        assert registry.registry_name == "test_registry"
        assert registry.config == registry_config
        assert len(registry.components) == 0
        assert len(registry.list_components()) == 0

    def test_registry_default_initialization(self):
        """Test registry initialization with defaults"""
        registry = ComponentRegistry()

        assert registry.registry_name == "default"
        assert isinstance(registry.config, RegistryConfig)
        assert len(registry.components) == 0

    def test_register_component_metadata(
        self, registry_config, sample_component_metadata
    ):
        """Test registering component metadata"""
        registry = ComponentRegistry(config=registry_config)

        registry.register_component_metadata(sample_component_metadata)

        assert len(registry.components) == 1
        assert "test_component_1" in registry.components
        assert registry.components["test_component_1"] == sample_component_metadata
        assert registry._access_count["test_component_1"] == 0

    def test_get_component(self, registry_config, sample_component_metadata):
        """Test getting component by ID"""
        registry = ComponentRegistry(config=registry_config)
        registry.register_component_metadata(sample_component_metadata)

        component_metadata = registry.get("test_component_1")

        assert component_metadata.id == "test_component_1"
        assert component_metadata == sample_component_metadata
        assert registry._access_count["test_component_1"] == 1

    def test_get_nonexistent_component(self, registry_config):
        """Test getting non-existent component raises KeyError"""
        registry = ComponentRegistry(config=registry_config)

        with pytest.raises(KeyError, match="Component not found: nonexistent"):
            registry.get("nonexistent")

    def test_list_components(self, registry_config, sample_component_metadata):
        """Test listing all component IDs"""
        registry = ComponentRegistry(config=registry_config)

        assert registry.list_components() == []

        registry.register_component_metadata(sample_component_metadata)
        components = registry.list_components()

        assert len(components) == 1
        assert "test_component_1" in components

    def test_search_components_by_capability(
        self, registry_config, sample_component_metadata
    ):
        """Test searching components by capability"""
        registry = ComponentRegistry(config=registry_config)
        registry.register_component_metadata(sample_component_metadata)

        # Search for existing capability
        results = registry.search_components(capabilities=["data_processing"])
        assert len(results) == 1
        assert results[0].id == "test_component_1"

        # Search for non-existent capability
        results = registry.search_components(capabilities=["nonexistent"])
        assert len(results) == 0

        # Search for multiple capabilities
        results = registry.search_components(
            capabilities=["data_processing", "text_analysis"]
        )
        assert len(results) == 1

        # Search for partial match (should fail)
        results = registry.search_components(
            capabilities=["data_processing", "nonexistent"]
        )
        assert len(results) == 0

    def test_search_components_by_tags(
        self, registry_config, sample_component_metadata
    ):
        """Test searching components by tags"""
        registry = ComponentRegistry(config=registry_config)
        registry.register_component_metadata(sample_component_metadata)

        results = registry.search_components(tags=["test"])
        assert len(results) == 1

        results = registry.search_components(tags=["nonexistent"])
        assert len(results) == 0

    def test_search_components_by_type(
        self, registry_config, sample_component_metadata
    ):
        """Test searching components by type"""
        registry = ComponentRegistry(config=registry_config)
        registry.register_component_metadata(sample_component_metadata)

        results = registry.search_components(component_type="processor")
        assert len(results) == 1

        results = registry.search_components(component_type="analyzer")
        assert len(results) == 0

    def test_get_components_by_capability(
        self, registry_config, sample_component_metadata
    ):
        """Test getting components by specific capability"""
        registry = ComponentRegistry(config=registry_config)
        registry.register_component_metadata(sample_component_metadata)

        results = registry.get_components_by_capability("data_processing")
        assert len(results) == 1
        assert results[0].id == "test_component_1"

        results = registry.get_components_by_capability("nonexistent")
        assert len(results) == 0

    def test_registry_statistics(self, registry_config, sample_component_metadata):
        """Test getting registry statistics"""
        registry = ComponentRegistry(config=registry_config)

        # Empty registry stats
        stats = registry.get_statistics()
        assert stats["total_components"] == 0
        assert stats["registry_name"] == "default"

        # Registry with component stats
        registry.register_component_metadata(sample_component_metadata)
        registry.get("test_component_1")  # Access component to track usage

        stats = registry.get_statistics()
        assert stats["total_components"] == 1
        assert (
            "Test Component" in stats["component_names"]
        )  # Changed from component_types to component_names
        assert "data_processing" in stats["total_capabilities"]
        assert stats["access_counts"]["test_component_1"] == 1

    @patch("yaml.safe_load")
    @patch("builtins.open")
    @patch("pathlib.Path.exists")
    def test_from_config_file_yaml(self, mock_exists, mock_open, mock_yaml_load):
        """Test creating registry from YAML config file"""
        mock_exists.return_value = True
        mock_yaml_load.return_value = {
            "registry": {
                "component_paths": ["/test/path"],
                "auto_discovery": True,
                "validate_on_load": False,
            }
        }

        registry = ComponentRegistry.from_config_file("test_config.yaml")

        assert registry.registry_name == "default"
        assert registry.config.component_paths == ["/test/path"]
        assert registry.config.auto_discovery == True
        assert registry.config.validate_on_load == False
        mock_open.assert_called_once()


class TestComponentWrapper:
    """Test cases for ComponentWrapper"""

    def test_wrapper_initialization(self, wrapper_config):
        """Test wrapper initialization"""
        component = MockComponent()
        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        assert wrapper.component_instance == component
        assert wrapper.component_id == "test_component"
        assert wrapper.component_type == "processor"
        assert wrapper.config == wrapper_config
        assert wrapper.execution_count == 0
        assert wrapper.error_count == 0

    def test_wrapper_method_execution(self, wrapper_config):
        """Test wrapper method execution"""
        component = MockComponent()
        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Test method execution
        result = wrapper.execute({"input": "test_data"})

        assert result["result"] == "processed test_data"
        assert wrapper.execution_count == 1
        assert wrapper.error_count == 0
        assert wrapper.total_execution_time > 0

    def test_wrapper_callable_execution(self, wrapper_config):
        """Test wrapper as callable (if component is callable)"""
        component = MockComponent()

        # Make component callable
        component.__call__ = component.execute

        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Test callable execution
        result = wrapper({"input": "test_data"})

        assert result["result"] == "processed test_data"
        assert wrapper.execution_count == 1

    def test_wrapper_error_handling(self, wrapper_config):
        """Test wrapper error handling"""
        component = MockComponent()

        # Make component raise an error
        def failing_execute(data):
            raise ValueError("Test error")

        component.execute = failing_execute

        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Test error handling
        with pytest.raises(ValueError, match="Test error"):
            wrapper.execute({"input": "test_data"})

        assert wrapper.execution_count == 1
        assert wrapper.error_count == 1
        assert wrapper.total_execution_time > 0

    def test_wrapper_execution_stats(self, wrapper_config):
        """Test wrapper execution statistics"""
        component = MockComponent()
        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Execute multiple times
        wrapper.execute({"input": "test1"})
        wrapper.execute({"input": "test2"})

        stats = wrapper.get_execution_stats()

        assert stats["component_id"] == "test_component"
        assert stats["component_type"] == "processor"
        assert stats["execution_count"] == 2
        assert stats["error_count"] == 0
        assert stats["success_rate"] == 1.0
        assert stats["average_execution_time"] > 0

    def test_wrapper_attribute_delegation(self, wrapper_config):
        """Test wrapper delegates attributes to wrapped component"""
        component = MockComponent()
        component.custom_attribute = "custom_value"

        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Test attribute delegation
        assert wrapper.custom_attribute == "custom_value"
        assert wrapper.name == "test_component"

    def test_wrapper_reset_stats(self, wrapper_config):
        """Test resetting wrapper statistics"""
        component = MockComponent()
        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Execute and verify stats
        wrapper.execute({"input": "test"})
        assert wrapper.execution_count == 1
        assert wrapper.total_execution_time > 0

        # Reset stats
        wrapper.reset_stats()

        assert wrapper.execution_count == 0
        assert wrapper.total_execution_time == 0.0
        assert wrapper.error_count == 0


class TestComponentManager:
    """Test cases for ComponentManager"""

    def test_manager_initialization(self, load_config):
        """Test manager initialization"""
        manager = ComponentManager(config=load_config)

        assert manager.config == load_config
        assert len(manager._loaded_components) == 0
        assert len(manager._component_metadata) == 0
        assert len(manager._component_wrappers) == 0

    def test_manager_default_initialization(self):
        """Test manager initialization with defaults"""
        manager = ComponentManager()

        assert isinstance(manager.config, ComponentLoadConfig)
        assert len(manager._loaded_components) == 0

    def test_validate_component_metadata(self, load_config, sample_component_metadata):
        """Test component metadata validation"""
        manager = ComponentManager(config=load_config)

        result = manager.validate_component_metadata(sample_component_metadata)

        assert result.is_valid == True
        assert len(result.errors) == 0
        # May have warnings about schemas

    def test_validate_invalid_metadata(self, load_config):
        """Test validation of invalid metadata"""
        manager = ComponentManager(config=load_config)

        # Create invalid metadata (missing required fields)
        invalid_metadata = ComponentMetadata(
            id="",  # Empty ID
            name="",  # Empty name
            version="1.0.0",
            capabilities=[],
            input_schema={},
            output_schema={},
            tags=[],
            author="",
        )

        result = manager.validate_component_metadata(invalid_metadata)

        assert result.is_valid == False
        assert len(result.errors) > 0
        assert any("Missing required field: id" in error for error in result.errors)

    def test_get_loaded_components(self, load_config):
        """Test getting loaded components"""
        manager = ComponentManager(config=load_config)

        components = manager.get_loaded_components()
        assert len(components) == 0
        assert isinstance(components, dict)

    def test_manager_statistics(self, load_config):
        """Test getting manager statistics"""
        manager = ComponentManager(config=load_config)

        stats = manager.get_statistics()

        assert "loaded_components" in stats
        assert "cached_modules" in stats
        assert "wrapped_components" in stats
        assert "config" in stats
        assert stats["loaded_components"] == 0

    def test_clear_caches(self, load_config):
        """Test clearing manager caches"""
        manager = ComponentManager(config=load_config)

        # Add some dummy data to caches
        manager._module_cache["test"] = Mock()
        manager._validation_cache["test"] = Mock()

        manager.clear_caches()

        assert len(manager._module_cache) == 0
        assert len(manager._validation_cache) == 0


class TestComponentLoader:
    """Test cases for ComponentLoader"""

    def test_loader_initialization(self):
        """Test loader initialization"""
        config = LoaderConfig()
        loader = ComponentLoader(config=config)

        assert loader.config == config
        assert len(loader._module_cache) == 0
        assert len(loader._class_cache) == 0

    def test_loader_default_initialization(self):
        """Test loader initialization with defaults"""
        loader = ComponentLoader()

        assert isinstance(loader.config, LoaderConfig)
        assert len(loader._module_cache) == 0

    def test_generate_module_name(self):
        """Test module name generation"""
        loader = ComponentLoader()

        module_name = loader._generate_module_name("/path/to/component.py")

        assert module_name.startswith("amosaic_component_component_")
        assert module_name.endswith(str(abs(hash("/path/to/component.py")) % 10000))

    def test_resolve_dependency_returns_none(self):
        """Test dependency resolution returns None (placeholder)"""
        loader = ComponentLoader()

        result = loader._resolve_dependency("param_name", str)

        assert result is None

    def test_loader_statistics(self):
        """Test getting loader statistics"""
        loader = ComponentLoader()

        stats = loader.get_statistics()

        assert "cached_modules" in stats
        assert "cached_classes" in stats
        assert "load_times" in stats
        assert "config" in stats
        assert stats["cached_modules"] == 0

    def test_clear_cache(self):
        """Test clearing loader cache"""
        loader = ComponentLoader()

        # Add some dummy data to caches
        loader._module_cache["test"] = Mock()
        loader._class_cache["test"] = Mock()

        loader.clear_cache()

        assert len(loader._module_cache) == 0
        assert len(loader._class_cache) == 0


class TestComponentIntegration:
    """Integration tests for component system"""

    def test_registry_manager_integration(
        self, registry_config, load_config, sample_component_metadata
    ):
        """Test integration between registry and manager"""
        registry = ComponentRegistry(config=registry_config)
        manager = ComponentManager(config=load_config)

        # Register component in registry
        registry.register_component_metadata(sample_component_metadata)

        # Validate that registry has the component
        component_metadata = registry.get("test_component_1")
        assert component_metadata == sample_component_metadata

        # Validate metadata with manager
        validation_result = manager.validate_component_metadata(
            sample_component_metadata
        )
        assert validation_result.is_valid == True

    def test_wrapper_manager_integration(self, load_config, wrapper_config):
        """Test integration between wrapper and manager"""
        manager = ComponentManager(config=load_config)

        # Create a component and wrapper
        component = MockComponent()
        wrapper = ComponentWrapper(
            component_instance=component,
            component_id="test_component",
            component_type="processor",
            config=wrapper_config,
        )

        # Test wrapper execution
        result = wrapper.execute({"input": "test"})
        assert result["result"] == "processed test"

        # Test wrapper stats
        stats = wrapper.get_execution_stats()
        assert stats["execution_count"] == 1
        assert stats["success_rate"] == 1.0
