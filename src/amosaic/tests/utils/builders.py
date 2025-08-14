"""
Test object builders for AMosaic tests.

Provides builder pattern implementations for creating test objects
with sensible defaults and easy customization.
"""

from typing import Dict, Any, List, Optional
from unittest.mock import Mock


class ComponentMetaBuilder:
    """Builder for creating test component metadata"""

    def __init__(self):
        self.id = "test_component"
        self.name = "Test Component"
        self.version = "1.0.0"
        self.capabilities = ["test_capability"]
        self.input_schema = {"user_input": "string"}
        self.output_schema = {"result": "string"}
        self.static_params = {}
        self.tags = ["test"]
        self.author = "test_author"

    def with_id(self, component_id: str):
        """Set component ID"""
        self.id = component_id
        return self

    def with_name(self, name: str):
        """Set component name"""
        self.name = name
        return self

    def with_version(self, version: str):
        """Set component version"""
        self.version = version
        return self

    def with_capabilities(self, capabilities: List[str]):
        """Set component capabilities"""
        self.capabilities = capabilities
        return self

    def with_capability(self, capability: str):
        """Add a single capability"""
        self.capabilities.append(capability)
        return self

    def with_input_schema(self, schema: Dict[str, str]):
        """Set input schema"""
        self.input_schema = schema
        return self

    def with_output_schema(self, schema: Dict[str, str]):
        """Set output schema"""
        self.output_schema = schema
        return self

    def with_static_param(self, key: str, value: Any):
        """Add a static parameter"""
        self.static_params[key] = value
        return self

    def with_static_params(self, params: Dict[str, Any]):
        """Set static parameters"""
        self.static_params = params
        return self

    def build_dict(self) -> Dict[str, Any]:
        """Build as dictionary (for YAML serialization)"""
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "capabilities": self.capabilities,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "static_params": self.static_params,
            "tags": self.tags,
            "author": self.author,
        }

    def build_mock(self):
        """Build as mock object"""
        mock_meta = Mock()
        mock_meta.id = self.id
        mock_meta.name = self.name
        mock_meta.version = self.version
        mock_meta.capabilities = self.capabilities
        mock_meta.input_schema = self.input_schema
        mock_meta.output_schema = self.output_schema
        mock_meta.static_params = self.static_params
        mock_meta.tags = self.tags
        mock_meta.author = self.author
        return mock_meta


class WorkflowStateBuilder:
    """Builder for creating test workflow states"""

    def __init__(self):
        self.user_input = "test query"
        self.intent = 0
        self.trace = []
        self.additional_fields = {}
        self.timestamp = "2024-01-01T00:00:00Z"

    def with_input(self, user_input: str):
        """Set user input"""
        self.user_input = user_input
        return self

    def with_intent(self, intent: int):
        """Set intent"""
        self.intent = intent
        return self

    def with_trace_entry(self, entry: Dict[str, Any]):
        """Add trace entry"""
        self.trace.append(entry)
        return self

    def with_trace(self, trace: List[Dict[str, Any]]):
        """Set complete trace"""
        self.trace = trace
        return self

    def with_field(self, key: str, value: Any):
        """Add additional field"""
        self.additional_fields[key] = value
        return self

    def with_entities(self, entities: List[str]):
        """Add named entities"""
        self.additional_fields["named_entities"] = entities
        return self

    def with_products(self, products: List[Dict[str, Any]]):
        """Add retrieved products"""
        self.additional_fields["retrieved_products"] = products
        return self

    def with_brand(self, brand: str):
        """Add selected brand"""
        self.additional_fields["selected_brand"] = brand
        return self

    def with_timestamp(self, timestamp: str):
        """Set timestamp"""
        self.timestamp = timestamp
        return self

    def build(self) -> Dict[str, Any]:
        """Build the workflow state"""
        state = {
            "user_input": self.user_input,
            "intent": self.intent,
            "trace": self.trace,
            "timestamp": self.timestamp,
        }
        state.update(self.additional_fields)
        return state


class ComponentBuilder:
    """Builder for creating test components"""

    def __init__(self):
        self.component_id = "test_component"
        self.capabilities = ["test_capability"]
        self.execute_return_value = {"processed": True}
        self.execute_side_effect = None
        self.metadata = None

    def with_id(self, component_id: str):
        """Set component ID"""
        self.component_id = component_id
        return self

    def with_capabilities(self, capabilities: List[str]):
        """Set component capabilities"""
        self.capabilities = capabilities
        return self

    def with_execute_return(self, return_value: Dict[str, Any]):
        """Set execute method return value"""
        self.execute_return_value = return_value
        return self

    def with_execute_side_effect(self, side_effect):
        """Set execute method side effect"""
        self.execute_side_effect = side_effect
        return self

    def with_metadata(self, metadata):
        """Set component metadata"""
        self.metadata = metadata
        return self

    def build_mock(self):
        """Build mock component"""
        component = Mock()
        component.id = self.component_id
        component.capabilities = self.capabilities

        if self.execute_side_effect:
            component.execute.side_effect = self.execute_side_effect
        else:
            component.execute.return_value = self.execute_return_value

        if self.metadata:
            component.metadata = self.metadata

        return component


class RegistryBuilder:
    """Builder for creating test registries"""

    def __init__(self):
        self.components = []
        self.component_dict = {}

    def with_component(self, component_id: str, component=None):
        """Add a component to the registry"""
        if component is None:
            component = ComponentBuilder().with_id(component_id).build_mock()

        self.components.append(component)
        self.component_dict[component_id] = component
        return self

    def with_components(self, component_ids: List[str]):
        """Add multiple components by ID"""
        for comp_id in component_ids:
            self.with_component(comp_id)
        return self

    def with_capability_components(self, capability: str, component_ids: List[str]):
        """Add components with specific capability"""
        for comp_id in component_ids:
            component = (
                ComponentBuilder()
                .with_id(comp_id)
                .with_capabilities([capability])
                .build_mock()
            )
            self.with_component(comp_id, component)
        return self

    def build_mock(self):
        """Build mock registry"""
        registry = Mock()
        registry.components = self.components

        def get_component(component_id):
            return self.component_dict.get(component_id)

        def get_components_by_capability(capability):
            return [comp for comp in self.components if capability in comp.capabilities]

        registry.get.side_effect = get_component
        registry.get_components_by_capability.side_effect = get_components_by_capability
        registry.list_components.return_value = list(self.component_dict.keys())

        return registry


class ConfigurationBuilder:
    """Builder for creating test configurations"""

    def __init__(self):
        self.registry_config = {"component_paths": [], "metadata": {"validation": True}}
        self.pipeline_config = {
            "type": "generic",
            "planner": {"type": "random"},
            "orchestrator": {"monitoring_enabled": False},
            "evaluation": {},
        }
        self.monitoring_config = {"enabled": False, "level": "INFO"}

    def with_registry_config(self, config: Dict[str, Any]):
        """Set registry configuration"""
        self.registry_config = config
        return self

    def with_component_paths(self, paths: List[str]):
        """Set component paths"""
        self.registry_config["component_paths"] = paths
        return self

    def with_pipeline_type(self, pipeline_type: str):
        """Set pipeline type"""
        self.pipeline_config["type"] = pipeline_type
        return self

    def with_planner_type(self, planner_type: str):
        """Set planner type"""
        self.pipeline_config["planner"]["type"] = planner_type
        return self

    def with_monitoring_enabled(self, enabled: bool = True):
        """Enable/disable monitoring"""
        self.monitoring_config["enabled"] = enabled
        self.pipeline_config["orchestrator"]["monitoring_enabled"] = enabled
        return self

    def build(self) -> Dict[str, Any]:
        """Build complete configuration"""
        return {
            "registry": self.registry_config,
            "pipeline": self.pipeline_config,
            "monitoring": self.monitoring_config,
        }


class TestDataBuilder:
    """Builder for creating test datasets"""

    def __init__(self):
        self.queries = []
        self.expected_intents = []
        self.expected_entities = []
        self.expected_products = []

    def with_query(
        self,
        query: str,
        intent: int = 0,
        entities: List[str] = None,
        products: List[Dict] = None,
    ):
        """Add a test query with expected results"""
        self.queries.append(query)
        self.expected_intents.append(intent)
        self.expected_entities.append(entities or [])
        self.expected_products.append(products or [])
        return self

    def with_queries(self, queries: List[str]):
        """Add multiple queries with default expectations"""
        for i, query in enumerate(queries):
            self.with_query(query, intent=i % 3)  # Rotate through intents
        return self

    def build(self) -> Dict[str, List]:
        """Build test dataset"""
        return {
            "queries": self.queries,
            "expected_intents": self.expected_intents,
            "expected_entities": self.expected_entities,
            "expected_products": self.expected_products,
        }


# Convenience functions for common builders
def build_test_component(
    component_id: str = "test_component", capabilities: List[str] = None
):
    """Quick builder for test component"""
    if capabilities is None:
        capabilities = ["test_capability"]
    return (
        ComponentBuilder()
        .with_id(component_id)
        .with_capabilities(capabilities)
        .build_mock()
    )


def build_test_registry(component_ids: List[str] = None):
    """Quick builder for test registry"""
    if component_ids is None:
        component_ids = ["test_component"]
    return RegistryBuilder().with_components(component_ids).build_mock()


def build_test_state(user_input: str = "test query", **kwargs):
    """Quick builder for test workflow state"""
    builder = WorkflowStateBuilder().with_input(user_input)
    for key, value in kwargs.items():
        builder.with_field(key, value)
    return builder.build()
