"""
AMosaic Core Search Plugins

Generic plugin interface for search strategies to remain workload-agnostic
while supporting extensible evaluation behavior.
"""

from typing import Dict, Any, Optional, Protocol, runtime_checkable
from abc import ABC, abstractmethod


@runtime_checkable
class EvaluationPlugin(Protocol):
    """
    Protocol for evaluation plugins that can be used by search strategies.

    This allows workload-specific evaluation logic to be injected into
    core search strategies without coupling them to specific workloads.
    """

    def extract_products(self, result: Dict[str, Any]) -> Any:
        """Extract products from pipeline execution result"""
        ...

    def map_intent(self, user_input: str) -> Any:
        """Map user input to intent representation"""
        ...

    def get_heuristic_rules(self) -> Dict[str, Any]:
        """Get workload-specific heuristic rules"""
        ...


class PluginContext:
    """
    Generic context for passing plugins to search strategies.

    This keeps the core search strategies agnostic to specific workload
    implementations while allowing flexible plugin injection.
    """

    def __init__(
        self,
        evaluation_plugin: Optional[EvaluationPlugin] = None,
        additional_plugins: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize plugin context.

        Args:
            evaluation_plugin: Plugin for evaluation-specific operations
            additional_plugins: Dictionary of additional plugins by name
        """
        self.evaluation_plugin = evaluation_plugin
        self.additional_plugins = additional_plugins or {}

    def get_plugin(self, name: str) -> Optional[Any]:
        """Get a plugin by name"""
        return self.additional_plugins.get(name)

    def has_plugin(self, name: str) -> bool:
        """Check if a plugin exists"""
        return name in self.additional_plugins

    def to_evaluator_kwargs(self) -> Dict[str, Any]:
        """
        Convert plugin context to ConfigurationEvaluator kwargs.

        This method provides backward compatibility while keeping
        the interface generic. Only includes parameters that the
        ConfigurationEvaluator actually accepts.
        """
        kwargs = {}

        if self.evaluation_plugin:
            # Map plugin methods to evaluator parameters
            kwargs["product_extractor"] = self.evaluation_plugin
            kwargs["intent_mapper"] = self.evaluation_plugin
            kwargs["heuristic_rules"] = self.evaluation_plugin.get_heuristic_rules()

        # Only add plugins that ConfigurationEvaluator knows about
        # Don't add component_selector, progress_tracker, etc. as they're not evaluator params

        return kwargs


class DefaultEvaluationPlugin:
    """
    Default evaluation plugin that provides basic functionality.

    This serves as a fallback when no workload-specific plugin is provided.
    """

    def extract_products(self, result: Dict[str, Any]) -> Any:
        """Basic product extraction - returns empty list"""
        return []

    def map_intent(self, user_input: str) -> Any:
        """Basic intent mapping - returns None"""
        return None

    def get_heuristic_rules(self) -> Dict[str, Any]:
        """Basic heuristic rules - returns empty dict"""
        return {}
