"""
Component Loader

This module provides dynamic component loading capabilities,
including module loading, class instantiation, and dependency resolution.

Key Features:
- Dynamic Python module loading
- Component class discovery and instantiation
- Dependency resolution and injection
- Configuration-driven loading
- Error handling and validation
"""

from typing import Dict, List, Any, Optional, Type, Union
from dataclasses import dataclass
from pathlib import Path
import importlib.util
import importlib
import inspect
import logging
import sys

from ...interfaces.component import Component, ComponentMetadata

logger = logging.getLogger(__name__)


@dataclass
class LoaderConfig:
    """Configuration for component loader behavior"""

    # Loading settings
    enable_hot_reload: bool = False
    cache_modules: bool = True
    validate_interfaces: bool = True

    # Dependency settings
    auto_resolve_dependencies: bool = True
    allow_circular_dependencies: bool = False

    # Security settings
    allow_arbitrary_code: bool = False
    restricted_imports: List[str] = None

    # Path settings
    component_search_paths: List[str] = None


class ComponentLoader:
    """
    Dynamic component loader for AMosaic components.

    Provides capabilities for loading Python modules, discovering component
    classes, and instantiating components with proper dependency injection.
    """

    def __init__(self, config: Optional[LoaderConfig] = None):
        """
        Initialize component loader.

        Args:
            config: Loader configuration
        """
        self.config = config or LoaderConfig()

        # Module cache
        self._module_cache: Dict[str, Any] = {}
        self._class_cache: Dict[str, Type[Component]] = {}

        # Dependency tracking
        self._dependency_graph: Dict[str, List[str]] = {}
        self._loading_stack: List[str] = []

        # Performance tracking
        self._load_times: Dict[str, float] = {}

        logger.info("Initialized ComponentLoader")

    def load_component_module(
        self, module_path: str, force_reload: bool = False
    ) -> Any:
        """
        Load a Python module containing component implementation.

        Args:
            module_path: Path to the Python module file
            force_reload: Force reload even if cached

        Returns:
            Loaded module object

        Raises:
            ComponentLoadError: If module loading fails
        """
        module_path = str(Path(module_path).resolve())

        # Check cache
        if not force_reload and module_path in self._module_cache:
            if self.config.cache_modules:
                logger.debug(f"Returning cached module: {module_path}")
                return self._module_cache[module_path]

        logger.debug(f"Loading module: {module_path}")
        start_time = __import__("time").time()

        try:
            # Validate file exists
            if not Path(module_path).exists():
                raise ComponentLoadError(f"Module file not found: {module_path}")

            # Create module spec
            module_name = self._generate_module_name(module_path)
            spec = importlib.util.spec_from_file_location(module_name, module_path)

            if spec is None or spec.loader is None:
                raise ComponentLoadError(
                    f"Failed to create module spec for: {module_path}"
                )

            # Load module
            module = importlib.util.module_from_spec(spec)

            # Add to sys.modules for proper imports
            sys.modules[module_name] = module

            # Execute module
            spec.loader.exec_module(module)

            # Cache module
            if self.config.cache_modules:
                self._module_cache[module_path] = module

            # Track performance
            load_time = __import__("time").time() - start_time
            self._load_times[module_path] = load_time

            logger.debug(
                f"Successfully loaded module: {module_path} ({load_time:.3f}s)"
            )
            return module

        except Exception as e:
            load_time = __import__("time").time() - start_time
            logger.error(
                f"Failed to load module: {module_path} ({load_time:.3f}s) - {e}"
            )
            raise ComponentLoadError(f"Module loading failed: {module_path}", str(e))

    def discover_component_classes(self, module: Any) -> List[Type[Component]]:
        """
        Discover component classes in a loaded module.

        Args:
            module: Loaded Python module

        Returns:
            List of component classes found in the module
        """
        component_classes = []

        for name, obj in inspect.getmembers(module, inspect.isclass):
            # Skip imported classes (only get classes defined in this module)
            if obj.__module__ != module.__name__:
                continue

            # Check if it's a Component subclass
            if issubclass(obj, Component) and obj != Component:
                component_classes.append(obj)
                logger.debug(f"Discovered component class: {obj.__name__}")

        return component_classes

    def get_component_class(
        self, module: Any, class_name: Optional[str] = None
    ) -> Type[Component]:
        """
        Get a specific component class from a module.

        Args:
            module: Loaded Python module
            class_name: Specific class name to get (optional)

        Returns:
            Component class

        Raises:
            ComponentLoadError: If class not found or invalid
        """
        if class_name:
            # Get specific class
            if not hasattr(module, class_name):
                raise ComponentLoadError(f"Class {class_name} not found in module")

            component_class = getattr(module, class_name)

            # Validate it's a Component subclass
            if not issubclass(component_class, Component):
                raise ComponentLoadError(
                    f"Class {class_name} is not a Component subclass"
                )

            return component_class

        else:
            # Auto-discover component class
            component_classes = self.discover_component_classes(module)

            if len(component_classes) == 0:
                raise ComponentLoadError("No component classes found in module")
            elif len(component_classes) > 1:
                class_names = [cls.__name__ for cls in component_classes]
                raise ComponentLoadError(
                    f"Multiple component classes found: {class_names}. "
                    "Specify class_name parameter."
                )

            return component_classes[0]

    def instantiate_component(
        self,
        component_class: Type[Component],
        metadata: ComponentMetadata,
        config: Optional[Dict[str, Any]] = None,
    ) -> Component:
        """
        Instantiate a component with proper configuration and dependency injection.

        Args:
            component_class: Component class to instantiate
            metadata: Component metadata
            config: Additional configuration

        Returns:
            Instantiated component

        Raises:
            ComponentLoadError: If instantiation fails
        """
        logger.debug(f"Instantiating component: {component_class.__name__}")

        try:
            # Prepare configuration
            component_config = {}

            # Add metadata configuration
            if metadata.configuration:
                component_config.update(metadata.configuration)

            # Add additional configuration
            if config:
                component_config.update(config)

            # Get constructor signature
            sig = inspect.signature(component_class.__init__)
            constructor_params = {}

            # Match configuration to constructor parameters
            for param_name, param in sig.parameters.items():
                if param_name == "self":
                    continue

                if param_name in component_config:
                    constructor_params[param_name] = component_config[param_name]
                elif param.default == inspect.Parameter.empty:
                    # Required parameter not provided
                    if not self.config.auto_resolve_dependencies:
                        raise ComponentLoadError(
                            f"Required parameter '{param_name}' not provided for {component_class.__name__}"
                        )

                    # Try to resolve dependency
                    resolved_value = self._resolve_dependency(
                        param_name, param.annotation
                    )
                    if resolved_value is not None:
                        constructor_params[param_name] = resolved_value

            # Instantiate component
            component_instance = component_class(**constructor_params)

            # Set metadata if component supports it
            if hasattr(component_instance, "set_metadata"):
                component_instance.set_metadata(metadata)
            elif hasattr(component_instance, "metadata"):
                component_instance.metadata = metadata

            logger.debug(f"Successfully instantiated: {component_class.__name__}")
            return component_instance

        except Exception as e:
            logger.error(f"Failed to instantiate {component_class.__name__}: {e}")
            raise ComponentLoadError(
                f"Component instantiation failed: {component_class.__name__}", str(e)
            )

    def load_component_from_path(
        self,
        module_path: str,
        metadata: ComponentMetadata,
        class_name: Optional[str] = None,
        config: Optional[Dict[str, Any]] = None,
    ) -> Component:
        """
        Load and instantiate a component from a file path.

        Args:
            module_path: Path to the component module
            metadata: Component metadata
            class_name: Specific class name (optional)
            config: Additional configuration

        Returns:
            Loaded and instantiated component
        """
        # Load module
        module = self.load_component_module(module_path)

        # Get component class
        component_class = self.get_component_class(module, class_name)

        # Instantiate component
        return self.instantiate_component(component_class, metadata, config)

    def _generate_module_name(self, module_path: str) -> str:
        """Generate a unique module name for loading"""
        path_obj = Path(module_path)
        # Create unique name from path
        return f"amosaic_component_{path_obj.stem}_{abs(hash(module_path)) % 10000}"

    def _resolve_dependency(self, param_name: str, param_type: Type) -> Optional[Any]:
        """
        Attempt to resolve a dependency for component instantiation.

        Args:
            param_name: Parameter name
            param_type: Parameter type annotation

        Returns:
            Resolved dependency value or None
        """
        # This is a placeholder for dependency injection
        # In a full implementation, this would:
        # 1. Check for registered dependencies
        # 2. Look up services by type
        # 3. Create instances of required dependencies

        logger.debug(f"Attempting to resolve dependency: {param_name} ({param_type})")

        # For now, return None to indicate dependency couldn't be resolved
        return None

    def clear_cache(self):
        """Clear all cached modules and classes"""
        self._module_cache.clear()
        self._class_cache.clear()

        # Remove modules from sys.modules
        modules_to_remove = []
        for module_name in sys.modules:
            if module_name.startswith("amosaic_component_"):
                modules_to_remove.append(module_name)

        for module_name in modules_to_remove:
            del sys.modules[module_name]

        logger.info("Cleared component loader cache")

    def get_statistics(self) -> Dict[str, Any]:
        """Get loader statistics"""
        return {
            "cached_modules": len(self._module_cache),
            "cached_classes": len(self._class_cache),
            "load_times": self._load_times.copy(),
            "config": self.config.__dict__,
        }


class ComponentLoadError(Exception):
    """Exception raised when component loading fails"""

    def __init__(self, message: str, details: Optional[str] = None):
        super().__init__(message)
        self.details = details
