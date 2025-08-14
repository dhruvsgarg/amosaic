"""
Brand Concierge Search Plugins

Workload-specific plugins for the brand concierge use case.
These plugins implement the evaluation interfaces needed by search strategies
without coupling the core search system to brand concierge specifics.
"""

from typing import Dict, Any
from src.amosaic.core.search.plugins import EvaluationPlugin


class BrandConciergeEvaluationPlugin:
    """
    Brand concierge specific evaluation plugin.

    This plugin implements workload-specific evaluation logic
    while keeping the core search strategies generic.
    """

    def __init__(self):
        # Import workload-specific utilities
        try:
            from .data_utils import BrandConciergePipelineDataExtractor
            from .search_utils import BrandConciergeProductExtractor

            self.data_extractor = BrandConciergePipelineDataExtractor()
            self.product_extractor = BrandConciergeProductExtractor()
        except ImportError as e:
            raise ImportError(f"Failed to import brand concierge utilities: {e}")

    def extract_products(self, result: Dict[str, Any]) -> Any:
        """Extract products using brand concierge specific logic"""
        return self.product_extractor.extract_products(result)

    def map_intent(self, user_input: str) -> Any:
        """Map user input to intent (brand concierge specific)"""
        # For now, return None - can be extended with specific intent mapping
        return None

    def get_heuristic_rules(self) -> Dict[str, Any]:
        """Get brand concierge specific heuristic rules"""
        return {
            # Add brand concierge specific heuristics here
            "prefer_exact_matches": True,
            "enable_fuzzy_matching": True,
            "max_products_per_category": 10,
        }
