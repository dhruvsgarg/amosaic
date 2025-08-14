"""
Unit tests for the Component Manager module.

Tests the ComponentManager, ComponentLoader, YAMLComponentLoader, and related
functionality in the core.component_manager module.
"""

import pytest
import tempfile
import yaml
from pathlib import Path
from unittest.mock import Mock, patch, mock_open
from typing import Dict, Any

from src.amosaic.core.component_manager import (
    ComponentLoadConfig,
    ComponentLoader,
    YAMLComponentLoader,
    BasicComponentImplementation,
    ComponentManager,
    ComponentDiscovery,
)
from src.amosaic.interfaces.component import (
    Component,
    ComponentMetadata,
    ComponentInterface,
    ComponentValidationResult,
)


class TestComponentLoadConfig:
    """Test ComponentLoadConfig dataclass"""

    def test_default_config(self):
        """Test default configuration values"""
        config = ComponentLoadConfig()

        assert config.validate_on_load is True
        assert config.cache_components is True
        assert config.auto_reload is False
        assert "id" in config.required_fields
        assert "name" in config.required_fields
        assert "capabilities" in config.required_fields
        assert "workflow_components" in config.optional_fields

    def test_custom_config(self):
        """Test custom configuration"""
        required_fields = {"id", "name", "custom_field"}
        optional_fields = {"description", "extra_field"}

        config = ComponentLoadConfig(
            validate_on_load=False,
            cache_components=False,
            auto_reload=True,
            required_fields=required_fields,
            optional_fields=optional_fields,
        )

        assert config.validate_on_load is False
        assert config.cache_components is False
        assert config.auto_reload is True
        assert config.required_fields == required_fields
        assert config.optional_fields == optional_fields


class TestYAMLComponentLoader:
    """Test YAMLComponentLoader"""

    @pytest.fixture
    def sample_component_data(self):
        """Sample component data for testing"""
        return {
            "id": "test_component",
            "name": "Test Component",
            "version": "1.0.0",
            "capabilities": ["test_capability"],
            "input_schema": {
                "type": "object",
                "properties": {"input": {"type": "string"}},
            },
            "output_schema": {
                "type": "object",
                "properties": {"output": {"type": "string"}},
            },
            "tags": ["test"],
            "author": "test_author",
            "description": "A test component",
            "static_params": {"param1": "value1"},
        }

    @pytest.fixture
    def config(self):
        """Test configuration"""
        return ComponentLoadConfig(
            validate_on_load=False
        )  # Disable validation for simpler tests

    def test_loader_initialization(self, config):
        """Test YAMLComponentLoader initialization"""
        loader = YAMLComponentLoader(config)

        assert loader.config == config
        assert len(loader._cache) == 0

    def test_supports_yaml_sources(self, config):
        """Test source support detection"""
        loader = YAMLComponentLoader(config)

        # Should support YAML files
        assert loader.supports_source("component.yaml") is True
        assert loader.supports_source("component.yml") is True
        assert loader.supports_source(Path("component.yaml")) is True

        # Should support dictionaries
        assert loader.supports_source({"id": "test"}) is True

        # Should not support other files
        assert loader.supports_source("component.json") is False
        assert loader.supports_source("component.py") is False

    def test_load_component_from_dict(self, config, sample_component_data):
        """Test loading component from dictionary"""
        loader = YAMLComponentLoader(config)

        component = loader.load_component(sample_component_data)

        assert isinstance(component, Component)
        assert component.metadata.id == "test_component"
        assert component.metadata.name == "Test Component"
        assert "test_capability" in component.metadata.capabilities
        assert component.metadata.static_params["param1"] == "value1"

    def test_load_component_from_yaml_file(self, config, sample_component_data):
        """Test loading component from YAML file"""
        loader = YAMLComponentLoader(config)

        # Create temporary YAML file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(sample_component_data, f)
            temp_path = f.name

        try:
            component = loader.load_component(temp_path)

            assert isinstance(component, Component)
            assert component.metadata.id == "test_component"
            assert component.metadata.name == "Test Component"

            # Check caching
            if config.cache_components:
                assert temp_path in loader._cache
        finally:
            Path(temp_path).unlink()

    def test_load_component_file_not_found(self, config):
        """Test loading component from non-existent file"""
        loader = YAMLComponentLoader(config)

        with pytest.raises(FileNotFoundError):
            loader.load_component("non_existent_file.yaml")

    def test_load_component_with_validation(self, sample_component_data):
        """Test loading component with validation enabled"""
        config = ComponentLoadConfig(validate_on_load=True)
        loader = YAMLComponentLoader(config)

        with patch(
            "src.amosaic.interfaces.component.ComponentValidator.validate_metadata"
        ) as mock_validate:
            mock_result = ComponentValidationResult(is_valid=True)
            mock_validate.return_value = mock_result

            component = loader.load_component(sample_component_data)
            assert isinstance(component, Component)
            mock_validate.assert_called_once()

    def test_load_component_validation_failure(self, sample_component_data):
        """Test loading component with validation failure"""
        config = ComponentLoadConfig(validate_on_load=True)
        loader = YAMLComponentLoader(config)

        with patch(
            "src.amosaic.interfaces.component.ComponentValidator.validate_metadata"
        ) as mock_validate:
            mock_result = ComponentValidationResult(is_valid=False)
            mock_result.errors = ["Validation error"]
            mock_validate.return_value = mock_result

            with pytest.raises(ValueError, match="Component validation failed"):
                loader.load_component(sample_component_data)

    def test_create_metadata_from_data(self, config, sample_component_data):
        """Test creating metadata from component data"""
        loader = YAMLComponentLoader(config)

        metadata = loader._create_metadata(sample_component_data, None)

        assert isinstance(metadata, ComponentMetadata)
        assert metadata.id == "test_component"
        assert metadata.name == "Test Component"
        assert metadata.version == "1.0.0"
        assert metadata.capabilities == ["test_capability"]
        assert metadata.description == "A test component"
        assert metadata.static_params["param1"] == "value1"

    def test_create_metadata_with_defaults(self, config):
        """Test creating metadata with default values"""
        loader = YAMLComponentLoader(config)
        minimal_data = {
            "id": "minimal_component",
            "name": "Minimal Component",
            "version": "1.0.0",
            "capabilities": ["minimal"],
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
        }

        metadata = loader._create_metadata(minimal_data, None)

        assert metadata.tags == []
        assert metadata.author == "unknown"
        assert metadata.description == ""
        assert metadata.dependencies == []

    def test_create_implementation(self, config, sample_component_data):
        """Test creating component implementation"""
        loader = YAMLComponentLoader(config)
        metadata = loader._create_metadata(sample_component_data, None)

        implementation = loader._create_implementation(metadata, sample_component_data)

        assert isinstance(implementation, BasicComponentImplementation)
        assert implementation.metadata == metadata
        assert implementation.data == sample_component_data

    def test_clear_cache(self, config):
        """Test clearing component cache"""
        loader = YAMLComponentLoader(config)
        loader._cache["test_key"] = Mock()

        assert len(loader._cache) == 1

        loader.clear_cache()
        assert len(loader._cache) == 0


class TestBasicComponentImplementation:
    """Test BasicComponentImplementation"""

    @pytest.fixture
    def sample_metadata(self):
        """Sample component metadata"""
        return ComponentMetadata(
            id="test_component",
            name="Test Component",
            version="1.0.0",
            capabilities=["test"],
            input_schema={"type": "object", "required": ["input"]},
            output_schema={"type": "object"},
            tags=["test"],
            author="test_author",
        )

    @pytest.fixture
    def sample_data(self):
        """Sample component data"""
        return {
            "id": "test_component",
            "name": "Test Component",
            "version": "1.0.0",
        }

    def test_implementation_initialization(self, sample_metadata, sample_data):
        """Test BasicComponentImplementation initialization"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        assert impl.metadata == sample_metadata
        assert impl.data == sample_data
        assert impl._component_function is None
        assert impl._initialized is False

    def test_get_metadata(self, sample_metadata, sample_data):
        """Test getting component metadata"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        metadata = impl.get_metadata()
        assert metadata == sample_metadata

    def test_validate_input_valid(self, sample_metadata, sample_data):
        """Test input validation with valid input"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        state = {"input": "test_value", "other_field": "value"}
        result = impl.validate_input(state)

        assert result is True

    def test_validate_input_missing_required(self, sample_metadata, sample_data):
        """Test input validation with missing required field"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        state = {"other_field": "value"}  # Missing 'input'
        result = impl.validate_input(state)

        assert result is False

    def test_execute_before_initialization(self, sample_metadata, sample_data):
        """Test execute method before initialization"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        state = {"input": "test", "trace": []}
        result = impl.execute(state)

        # Should initialize automatically and execute
        assert impl._initialized is True
        assert impl._component_function is not None
        assert "trace" in result
        assert len(result["trace"]) > 0

    def test_execute_after_initialization(self, sample_metadata, sample_data):
        """Test execute method after manual initialization"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)
        impl.initialize()

        assert impl._initialized is True

        state = {"input": "test", "trace": []}
        result = impl.execute(state)

        assert "trace" in result

    def test_initialize_idempotent(self, sample_metadata, sample_data):
        """Test that initialize is idempotent"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)

        impl.initialize()
        first_function = impl._component_function

        impl.initialize()  # Should not change anything
        second_function = impl._component_function

        assert first_function is second_function
        assert impl._initialized is True

    def test_execute_no_function_error(self, sample_metadata, sample_data):
        """Test execute when no function is available"""
        impl = BasicComponentImplementation(sample_metadata, sample_data)
        impl._initialized = True
        impl._component_function = None

        with pytest.raises(RuntimeError, match="has no executable function"):
            impl.execute({"input": "test"})


class TestComponentManager:
    """Test ComponentManager"""

    @pytest.fixture
    def config(self):
        """Test configuration"""
        return ComponentLoadConfig(validate_on_load=False)

    @pytest.fixture
    def sample_component_data(self):
        """Sample component data"""
        return {
            "id": "manager_test_component",
            "name": "Manager Test Component",
            "version": "1.0.0",
            "capabilities": ["manager_test"],
            "input_schema": {"type": "object"},
            "output_schema": {"type": "object"},
            "tags": ["test"],
            "author": "test_author",
        }

    def test_manager_initialization(self, config):
        """Test ComponentManager initialization"""
        manager = ComponentManager(config)

        assert manager.config == config
        assert len(manager.loaders) == 1  # Default YAML loader
        assert isinstance(manager.loaders[0], YAMLComponentLoader)
        assert len(manager._component_paths) == 0
        assert len(manager._metadata_cache) == 0

    def test_register_loader(self, config):
        """Test registering custom loader"""
        manager = ComponentManager(config)
        custom_loader = Mock(spec=ComponentLoader)

        initial_count = len(manager.loaders)
        manager.register_loader(custom_loader)

        assert len(manager.loaders) == initial_count + 1
        assert custom_loader in manager.loaders

    def test_load_component_success(self, config, sample_component_data):
        """Test loading component successfully"""
        manager = ComponentManager(config)

        component = manager.load_component(sample_component_data)

        assert isinstance(component, Component)
        assert component.metadata.id == "manager_test_component"

        # Should be registered
        retrieved = manager.get_component("manager_test_component")
        assert retrieved is not None
        assert retrieved.metadata.id == "manager_test_component"

    def test_load_component_no_suitable_loader(self, config):
        """Test loading component with no suitable loader"""
        manager = ComponentManager(config)

        # Clear all loaders
        manager.loaders = []

        with pytest.raises(ValueError, match="No suitable loader found"):
            manager.load_component({"id": "test"})

    def test_load_component_from_file_path(self, config, sample_component_data):
        """Test loading component from file path"""
        manager = ComponentManager(config)

        # Create temporary file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(sample_component_data, f)
            temp_path = f.name

        try:
            component = manager.load_component(temp_path)

            assert isinstance(component, Component)
            assert component.metadata.id == "manager_test_component"

            # Should track source path
            assert component.metadata.id in manager._component_paths
            assert str(manager._component_paths[component.metadata.id]) == temp_path
        finally:
            Path(temp_path).unlink()

    def test_load_components_from_directory(self, config):
        """Test loading components from directory"""
        manager = ComponentManager(config)

        # Create temporary directory with component files
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create multiple component files
            for i in range(3):
                component_data = {
                    "id": f"component_{i}",
                    "name": f"Component {i}",
                    "version": "1.0.0",
                    "capabilities": [f"capability_{i}"],
                    "input_schema": {"type": "object"},
                    "output_schema": {"type": "object"},
                    "tags": ["test"],
                    "author": "test_author",
                }

                with open(temp_path / f"component_{i}.yaml", "w") as f:
                    yaml.dump(component_data, f)

            components = manager.load_components_from_directory(temp_path)

            assert len(components) == 3
            assert all(isinstance(comp, Component) for comp in components)

            # All should be registered
            for i in range(3):
                retrieved = manager.get_component(f"component_{i}")
                assert retrieved is not None

    def test_load_components_from_nonexistent_directory(self, config):
        """Test loading components from non-existent directory"""
        manager = ComponentManager(config)

        with pytest.raises(FileNotFoundError):
            manager.load_components_from_directory("/nonexistent/path")

    def test_load_components_from_directory_with_errors(self, config):
        """Test loading components from directory with some invalid files"""
        manager = ComponentManager(config)

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create valid component
            valid_data = {
                "id": "valid_component",
                "name": "Valid Component",
                "version": "1.0.0",
                "capabilities": ["test"],
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            }
            with open(temp_path / "valid.yaml", "w") as f:
                yaml.dump(valid_data, f)

            # Create invalid YAML file
            with open(temp_path / "invalid.yaml", "w") as f:
                f.write("invalid: yaml: content: [")

            # Should load valid components and skip invalid ones
            components = manager.load_components_from_directory(temp_path)
            assert len(components) == 1
            assert components[0].metadata.id == "valid_component"

    def test_get_component(self, config, sample_component_data):
        """Test getting component by ID"""
        manager = ComponentManager(config)
        manager.load_component(sample_component_data)

        component = manager.get_component("manager_test_component")
        assert component is not None
        assert component.metadata.id == "manager_test_component"

        # Non-existent component
        non_existent = manager.get_component("non_existent")
        assert non_existent is None

    def test_get_components_by_capability(self, config):
        """Test getting components by capability"""
        manager = ComponentManager(config)

        # Load components with different capabilities
        for i in range(3):
            component_data = {
                "id": f"component_{i}",
                "name": f"Component {i}",
                "version": "1.0.0",
                "capabilities": ["common_capability"]
                + ([f"unique_{i}"] if i < 2 else []),
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            }
            manager.load_component(component_data)

        common_components = manager.get_components_by_capability("common_capability")
        unique_components = manager.get_components_by_capability("unique_0")
        nonexistent_components = manager.get_components_by_capability("nonexistent")

        assert len(common_components) == 3
        assert len(unique_components) == 1
        assert len(nonexistent_components) == 0
        assert unique_components[0].metadata.id == "component_0"

    def test_list_components(self, config, sample_component_data):
        """Test listing all component IDs"""
        manager = ComponentManager(config)

        # Initially empty
        assert len(manager.list_components()) == 0

        # Load component
        manager.load_component(sample_component_data)
        component_ids = manager.list_components()

        assert len(component_ids) == 1
        assert "manager_test_component" in component_ids

    def test_get_all_capabilities(self, config):
        """Test getting all available capabilities"""
        manager = ComponentManager(config)

        # Load components with different capabilities
        capabilities_sets = [
            ["capability_a", "capability_b"],
            ["capability_b", "capability_c"],
            ["capability_c", "capability_d"],
        ]

        for i, capabilities in enumerate(capabilities_sets):
            component_data = {
                "id": f"component_{i}",
                "name": f"Component {i}",
                "version": "1.0.0",
                "capabilities": capabilities,
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            }
            manager.load_component(component_data)

        all_capabilities = manager.get_all_capabilities()
        expected_capabilities = {
            "capability_a",
            "capability_b",
            "capability_c",
            "capability_d",
        }

        assert set(all_capabilities) == expected_capabilities

    def test_validate_component(self, config, sample_component_data):
        """Test validating specific component"""
        manager = ComponentManager(config)
        manager.load_component(sample_component_data)

        with patch(
            "src.amosaic.interfaces.component.ComponentValidator.validate_metadata"
        ) as mock_validate_meta:
            with patch(
                "src.amosaic.interfaces.component.ComponentValidator.validate_implementation"
            ) as mock_validate_impl:
                mock_meta_result = ComponentValidationResult(is_valid=True)
                mock_impl_result = ComponentValidationResult(is_valid=True)
                mock_validate_meta.return_value = mock_meta_result
                mock_validate_impl.return_value = mock_impl_result

                result = manager.validate_component("manager_test_component")

                assert isinstance(result, ComponentValidationResult)
                assert result.is_valid is True

    def test_validate_nonexistent_component(self, config):
        """Test validating non-existent component"""
        manager = ComponentManager(config)

        result = manager.validate_component("nonexistent")

        assert isinstance(result, ComponentValidationResult)
        assert result.is_valid is False
        assert any("Component not found" in error for error in result.errors)

    def test_validate_all_components(self, config):
        """Test validating all components"""
        manager = ComponentManager(config)

        # Load multiple components
        for i in range(2):
            component_data = {
                "id": f"component_{i}",
                "name": f"Component {i}",
                "version": "1.0.0",
                "capabilities": [f"capability_{i}"],
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            }
            manager.load_component(component_data)

        with patch.object(manager, "validate_component") as mock_validate:
            mock_validate.return_value = ComponentValidationResult(is_valid=True)

            results = manager.validate_all_components()

            assert len(results) == 2
            assert "component_0" in results
            assert "component_1" in results
            assert mock_validate.call_count == 2

    def test_get_component_statistics(self, config):
        """Test getting component statistics"""
        manager = ComponentManager(config)

        # Load components with different capabilities and versions
        components_data = [
            {
                "id": "component_0",
                "name": "Component 0",
                "version": "1.0.0",
                "capabilities": ["capability_a", "capability_b"],
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            },
            {
                "id": "component_1",
                "name": "Component 1",
                "version": "1.0.0",
                "capabilities": ["capability_b", "capability_c"],
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            },
            {
                "id": "component_2",
                "name": "Component 2",
                "version": "2.0.0",
                "capabilities": ["capability_c"],
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "tags": ["test"],
                "author": "test_author",
            },
        ]

        for data in components_data:
            manager.load_component(data)

        stats = manager.get_component_statistics()

        assert stats["total_components"] == 3
        assert stats["total_capabilities"] == 3  # a, b, c
        assert stats["capability_distribution"]["capability_b"] == 2
        assert stats["capability_distribution"]["capability_c"] == 2
        assert stats["version_distribution"]["1.0.0"] == 2
        assert stats["version_distribution"]["2.0.0"] == 1
        assert len(stats["component_ids"]) == 3

    def test_clear_cache(self, config):
        """Test clearing all caches"""
        manager = ComponentManager(config)

        # Add some data to caches
        manager._metadata_cache["test"] = Mock()

        # Mock loader with cache
        mock_loader = Mock()
        mock_loader.clear_cache = Mock()
        manager.loaders = [mock_loader]

        manager.clear_cache()

        assert len(manager._metadata_cache) == 0
        mock_loader.clear_cache.assert_called_once()


class TestComponentDiscovery:
    """Test ComponentDiscovery utilities"""

    def test_find_component_files(self):
        """Test finding component files in directory"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create test files
            (temp_path / "component1.yaml").touch()
            (temp_path / "component2.yml").touch()
            (temp_path / "not_component.txt").touch()

            # Create subdirectory
            sub_dir = temp_path / "subdir"
            sub_dir.mkdir()
            (sub_dir / "component3.yaml").touch()

            # Test recursive search
            files = ComponentDiscovery.find_component_files(temp_path, recursive=True)
            yaml_files = [f for f in files if f.suffix in [".yaml", ".yml"]]

            assert len(yaml_files) == 3
            assert any(f.name == "component1.yaml" for f in yaml_files)
            assert any(f.name == "component2.yml" for f in yaml_files)
            assert any(f.name == "component3.yaml" for f in yaml_files)

            # Test non-recursive search
            files_non_recursive = ComponentDiscovery.find_component_files(
                temp_path, recursive=False
            )
            yaml_files_non_recursive = [
                f for f in files_non_recursive if f.suffix in [".yaml", ".yml"]
            ]

            assert len(yaml_files_non_recursive) == 2  # Only top-level files

    def test_find_component_files_custom_patterns(self):
        """Test finding component files with custom patterns"""
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Create test files
            (temp_path / "component.json").touch()
            (temp_path / "component.yaml").touch()
            (temp_path / "other.txt").touch()

            # Search for JSON files
            json_files = ComponentDiscovery.find_component_files(
                temp_path, patterns=["*.json"], recursive=False
            )

            assert len(json_files) == 1
            assert json_files[0].name == "component.json"

    def test_scan_for_components(self):
        """Test scanning directories for components"""
        config = ComponentLoadConfig(validate_on_load=False)
        manager = ComponentManager(config)

        with tempfile.TemporaryDirectory() as temp_dir1:
            with tempfile.TemporaryDirectory() as temp_dir2:
                temp_path1 = Path(temp_dir1)
                temp_path2 = Path(temp_dir2)

                # Create components in first directory
                component1_data = {
                    "id": "scan_component_1",
                    "name": "Scan Component 1",
                    "version": "1.0.0",
                    "capabilities": ["scan_test"],
                    "input_schema": {"type": "object"},
                    "output_schema": {"type": "object"},
                    "tags": ["test"],
                    "author": "test_author",
                }
                with open(temp_path1 / "component1.yaml", "w") as f:
                    yaml.dump(component1_data, f)

                # Create components in second directory
                component2_data = {
                    "id": "scan_component_2",
                    "name": "Scan Component 2",
                    "version": "1.0.0",
                    "capabilities": ["scan_test"],
                    "input_schema": {"type": "object"},
                    "output_schema": {"type": "object"},
                    "tags": ["test"],
                    "author": "test_author",
                }
                with open(temp_path2 / "component2.yaml", "w") as f:
                    yaml.dump(component2_data, f)

                # Scan both directories
                results = ComponentDiscovery.scan_for_components(
                    [temp_path1, temp_path2], manager
                )

                assert len(results) == 2
                assert str(temp_path1) in results
                assert str(temp_path2) in results
                assert len(results[str(temp_path1)]) == 1
                assert len(results[str(temp_path2)]) == 1

                # Components should be registered in manager
                comp1 = manager.get_component("scan_component_1")
                comp2 = manager.get_component("scan_component_2")
                assert comp1 is not None
                assert comp2 is not None

    def test_scan_for_components_error_handling(self):
        """Test scanning with error handling"""
        config = ComponentLoadConfig(validate_on_load=False)
        manager = ComponentManager(config)

        # Test with non-existent directory
        results = ComponentDiscovery.scan_for_components(
            [Path("/nonexistent/path")], manager
        )

        assert len(results) == 1
        assert "/nonexistent/path" in results
        assert len(results["/nonexistent/path"]) == 0
