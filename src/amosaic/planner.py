# planner.py
from abc import ABC, abstractmethod
from typing import List, Dict
import random
import logging
from .logging import log_execution_context, log_data_flow, _safe_format_value

# Set up logging
logger = logging.getLogger(__name__)


class Planner(ABC):
    """Abstract planner: map user_input + state → ordered list of component IDs."""

    @abstractmethod
    def plan(self, user_input: str, state: Dict) -> List[str]:
        pass


class RandomPlanner(Planner):
    """Baseline 0: pick components at random based on required capabilities."""

    def __init__(self, registry):
        """
        Initialize RandomPlanner with component registry.

        Args:
            registry: Component registry containing available components
        """
        log_execution_context(
            "RandomPlanner initialization",
            total_components=len(registry.components),
            available_components=[c.id for c in registry.components],
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value([c.id for c in registry.components])}",
        )

    def plan(
        self, user_input: str, state: Dict, component_capabilities_needed: List[str]
    ) -> List[str]:
        """
        Choose a random selection of components based on required capabilities.
        For each capability needed, picks one random component that has that capability.

        Args:
            user_input: User input string
            state: Current state dictionary
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
        """
        logger.info("RandomPlanner creating plan")
        log_execution_context(
            "Planning request",
            user_input_length=len(user_input),
            user_input_preview=(
                user_input[:50] + "..." if len(user_input) > 50 else user_input
            ),
            current_state_keys=list(state.keys()),
            required_capabilities=component_capabilities_needed,
        )

        if not self.registry.components:
            logger.warning("No components available in registry, returning empty plan")
            return []

        plan = []

        # For each required capability, select one random component
        for capability in component_capabilities_needed:
            # Filter components that have this capability
            components_with_capability = [
                comp
                for comp in self.registry.components
                if capability in comp.capabilities
            ]

            log_data_flow(
                f"Component filtering for {capability}",
                f"found {len(components_with_capability)} components: {_safe_format_value([c.id for c in components_with_capability])}",
            )

            if components_with_capability:
                # Pick one random component for this capability
                selected_comp = random.choice(components_with_capability)
                logger.info(
                    f"Randomly selected component for {capability}: {selected_comp.id}"
                )
                plan.append(selected_comp.id)
            else:
                # No components found for this capability
                logger.warning(
                    f"No components found for capability '{capability}', skipping"
                )

        # If no components were selected, fallback to any available component
        if not plan and self.registry.components:
            logger.info(
                "No components selected for any capability, selecting from all available components"
            )
            selected_comp = random.choice(self.registry.components)
            logger.info(f"Fallback: randomly selected component: {selected_comp.id}")
            plan = [selected_comp.id]

        log_data_flow("Plan created", f"execution_plan: {plan}")
        return plan


class ManualPlanner(Planner):
    """Manual planner: select specific components based on capabilities and keyword matching."""

    def __init__(self, registry):
        """
        Initialize ManualPlanner with component registry.

        Args:
            registry: Component registry containing available components
        """
        log_execution_context(
            "ManualPlanner initialization",
            total_components=len(registry.components),
            available_components=[c.id for c in registry.components],
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value([c.id for c in registry.components])}",
        )

    def plan(
        self,
        user_input: str,
        state: Dict,
        component_capabilities_needed: List[str],
        keyword: str,
    ) -> List[str]:
        """
        Select specific components based on required capabilities and keyword matching.
        For each capability needed, finds components that match both the capability and keyword.

        Args:
            user_input: User input string
            state: Current state dictionary
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
            keyword: Keyword to match in component ID or metadata (e.g., brand name like "gucci")
        """
        logger.info("ManualPlanner creating plan")
        log_execution_context(
            "Planning request",
            user_input_length=len(user_input),
            user_input_preview=(
                user_input[:50] + "..." if len(user_input) > 50 else user_input
            ),
            current_state_keys=list(state.keys()),
            required_capabilities=component_capabilities_needed,
            keyword=keyword,
        )

        if not self.registry.components:
            logger.warning("No components available in registry, returning empty plan")
            return []

        plan = []

        # For each required capability, select component that matches both capability and keyword
        for capability in component_capabilities_needed:
            # First try: Filter components that have both the capability and keyword (brand-specific)
            brand_specific_components = [
                comp
                for comp in self.registry.components
                if capability in comp.capabilities and keyword in comp.id
            ]

            log_data_flow(
                f"Component filtering for {capability} with keyword '{keyword}'",
                f"found {len(brand_specific_components)} brand-specific components: {_safe_format_value([c.id for c in brand_specific_components])}",
            )

            selected_comp = None

            if brand_specific_components:
                # Brand-specific component found - prefer this
                if len(brand_specific_components) == 1:
                    selected_comp = brand_specific_components[0]
                    logger.info(
                        f"Selected brand-specific component for {capability} with keyword '{keyword}': {selected_comp.id}"
                    )
                else:
                    # Multiple matches - take the first one but log a warning
                    selected_comp = brand_specific_components[0]
                    logger.warning(
                        f"Multiple brand-specific components found for {capability} with keyword '{keyword}', selecting first: {selected_comp.id}"
                    )
            else:
                # Fallback: Look for generic components (typically brand="common")
                generic_components = [
                    comp
                    for comp in self.registry.components
                    if capability in comp.capabilities
                    and (
                        hasattr(comp, "brand")
                        and comp.brand == "common"
                        or "generic" in comp.id
                    )
                ]

                log_data_flow(
                    f"Fallback: Component filtering for {capability} (generic)",
                    f"found {len(generic_components)} generic components: {_safe_format_value([c.id for c in generic_components])}",
                )

                if generic_components:
                    selected_comp = generic_components[0]
                    logger.info(
                        f"Selected generic component for {capability} (fallback): {selected_comp.id}"
                    )
                else:
                    # No components found - error
                    logger.error(
                        f"No components found for capability '{capability}' with keyword '{keyword}' (tried brand-specific and generic)"
                    )
                    raise ValueError(
                        f"No components found for capability '{capability}' - tried brand-specific (with keyword '{keyword}') and generic components"
                    )

            if selected_comp:
                plan.append(selected_comp.id)

        log_data_flow("Plan created", f"execution_plan: {plan}")
        return plan


class HeuristicPlanner(Planner):
    """Heuristic planner: select components based on keyword matching rules and scoring."""

    def __init__(self, registry):
        """
        Initialize HeuristicPlanner with component registry.

        Args:
            registry: Component registry containing available components
        """
        log_execution_context(
            "HeuristicPlanner initialization",
            total_components=len(registry.components),
            available_components=[c.id for c in registry.components],
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value([c.id for c in registry.components])}",
        )

    def plan(
        self,
        user_input: str,
        state: Dict,
        component_capabilities_needed: List[str],
        heuristic_rules: Dict[str, List[str]],
        fallback_keyword: str = None,
    ) -> List[str]:
        """
        Select components based on heuristic keyword matching rules.
        For each capability needed, scores potential matches using keyword rules and selects the highest scoring component.

        Args:
            user_input: User input string
            state: Current state dictionary
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
            heuristic_rules: Dict mapping keywords to lists of trigger words (e.g., {"gucci": ["luxury", "expensive"], "gap": ["casual", "basic"]})
            fallback_keyword: Fallback keyword if no rules match (optional)
        """
        logger.info("HeuristicPlanner creating plan")
        log_execution_context(
            "Planning request",
            user_input_length=len(user_input),
            user_input_preview=(
                user_input[:50] + "..." if len(user_input) > 50 else user_input
            ),
            current_state_keys=list(state.keys()),
            required_capabilities=component_capabilities_needed,
            heuristic_rules_count=len(heuristic_rules),
            fallback_keyword=fallback_keyword,
        )

        if not self.registry.components:
            logger.warning("No components available in registry, returning empty plan")
            return []

        plan = []
        selected_keywords = []  # Track which keywords were selected for metadata
        input_lower = user_input.lower()

        # For each required capability, select component using heuristic scoring
        for capability in component_capabilities_needed:
            # Filter components that have this capability
            components_with_capability = [
                comp
                for comp in self.registry.components
                if capability in comp.capabilities
            ]

            log_data_flow(
                f"Component filtering for {capability}",
                f"found {len(components_with_capability)} components: {_safe_format_value([c.id for c in components_with_capability])}",
            )

            if not components_with_capability:
                logger.warning(
                    f"No components found for capability '{capability}', skipping"
                )
                continue

            # Score components based on heuristic rules
            keyword_scores = {}

            for keyword, trigger_words in heuristic_rules.items():
                # Check if any components match this keyword
                matching_components = [
                    comp for comp in components_with_capability if keyword in comp.id
                ]

                if matching_components:
                    # Calculate score based on trigger word matches
                    score = 0
                    for trigger_word in trigger_words:
                        if trigger_word in input_lower:
                            score += 1

                    keyword_scores[keyword] = score
                    logger.debug(
                        f"Keyword '{keyword}' scored {score} for input '{user_input}'"
                    )

            log_data_flow(
                "Heuristic scoring results",
                f"input: '{user_input}', scores: {keyword_scores}",
            )

            # Select the keyword with highest score
            selected_keyword = None
            if keyword_scores and max(keyword_scores.values()) > 0:
                selected_keyword = max(keyword_scores.items(), key=lambda x: x[1])[0]
                logger.info(
                    f"Selected keyword '{selected_keyword}' with score {keyword_scores[selected_keyword]}"
                )
            elif fallback_keyword:
                selected_keyword = fallback_keyword
                logger.warning(
                    f"No keyword matches found, using fallback: '{selected_keyword}'"
                )
            else:
                logger.error(
                    f"No keyword matches found and no fallback provided for capability '{capability}'"
                )
                continue

            # Find component matching the selected keyword
            brand_specific_components = [
                comp
                for comp in components_with_capability
                if selected_keyword in comp.id
            ]

            selected_comp = None

            if brand_specific_components:
                # Brand-specific component found - prefer this
                selected_comp = brand_specific_components[0]  # Take first match
                logger.info(
                    f"Selected brand-specific component for {capability} using keyword '{selected_keyword}': {selected_comp.id}"
                )
            else:
                # Fallback: Look for generic components within this capability
                generic_components = [
                    comp
                    for comp in components_with_capability
                    if (hasattr(comp, "brand") and comp.brand == "common")
                    or "generic" in comp.id
                ]

                if generic_components:
                    selected_comp = generic_components[0]
                    logger.info(
                        f"Selected generic component for {capability} (fallback from keyword '{selected_keyword}'): {selected_comp.id}"
                    )
                else:
                    logger.error(
                        f"No components found for capability '{capability}' with selected keyword '{selected_keyword}' (tried brand-specific and generic)"
                    )

            if selected_comp:
                plan.append(selected_comp.id)
                selected_keywords.append(selected_keyword)

        # If no components were selected, fallback to any available component
        if not plan and self.registry.components:
            logger.info(
                "No components selected via heuristics, selecting from all available components"
            )
            selected_comp = random.choice(self.registry.components)
            logger.info(f"Fallback: randomly selected component: {selected_comp.id}")
            plan = [selected_comp.id]
            selected_keywords = ["fallback"]

        # Store selected keywords in state for pipeline metadata
        state["heuristic_selected_keywords"] = selected_keywords

        log_data_flow(
            "Plan created",
            f"execution_plan: {plan}, selected_keywords: {selected_keywords}",
        )
        return plan
