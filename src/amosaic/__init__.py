# Import from new consolidated component system
from .core.components import (
    ComponentRegistry,
    ComponentWrapper,
    ComponentManager,
    ComponentLoader,
)

# Backward compatibility alias
Registry = ComponentRegistry

# Import from new monitoring system
from .core.monitoring import (
    log_execution_context,
    log_data_flow,
    StructuredLogger,
)
from .monitoring import (
    MonitoringSystem,
    initialize_monitoring,
    get_monitor,
    start_workflow,
    end_workflow,
)


# Legacy wrapper functions for backward compatibility
def wrap_component(component_instance, component_id, component_type="unknown"):
    """Legacy wrapper function for backward compatibility"""
    from .core.components import wrap_component as new_wrap_component

    return new_wrap_component(component_instance, component_id, component_type)


def auto_wrap_from_registry(registry, component_id):
    """Legacy auto-wrap function for backward compatibility"""
    component_interface = registry.get(component_id)
    component_instance = component_interface.instantiate()
    return wrap_component(component_instance, component_id, "auto_wrapped")


# WorkflowContext for monitoring integration
class WorkflowContext:
    """Context manager for tracking workflow execution in monitoring system"""

    def __init__(self, workflow_id: str):
        self.workflow_id = workflow_id

    def __enter__(self):
        start_workflow(self.workflow_id)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        end_workflow(self.workflow_id)


from .llm_integration import DummyLLMProcessor, RealLLMProcessor, create_llm_processor
from .monitoring_config import (
    enable_monitoring,
    disable_monitoring,
    is_monitoring_enabled,
    get_monitoring_config,
)

__all__ = [
    # New consolidated component system
    "ComponentRegistry",
    "ComponentWrapper",
    "ComponentManager",
    "ComponentLoader",
    # Backward compatibility
    "Registry",
    # Monitoring and logging
    "log_execution_context",
    "log_data_flow",
    "StructuredLogger",
    "MonitoringSystem",
    "initialize_monitoring",
    "get_monitor",
    "start_workflow",
    "end_workflow",
    # Legacy compatibility functions
    "wrap_component",
    "auto_wrap_from_registry",
    "WorkflowContext",
    # LLM integration
    "DummyLLMProcessor",
    "RealLLMProcessor",
    "create_llm_processor",
    # Monitoring config
    "enable_monitoring",
    "disable_monitoring",
    "is_monitoring_enabled",
    "get_monitoring_config",
]
