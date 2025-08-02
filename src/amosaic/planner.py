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
        components_config: Dict[str, str] = None,
    ) -> List[str]:
        """
        Select specific components based on required capabilities and keyword matching.
        If components_config is provided, use the specified components directly.
        Otherwise, find components that match both the capability and keyword.

        Args:
            user_input: User input string
            state: Current state dictionary
            component_capabilities_needed: List of capability strings (e.g., ["intent_classifier"])
            keyword: Keyword to match in component ID or metadata (e.g., brand name like "gucci")
            components_config: Optional dict mapping capability to component_id (e.g., {"ner": "gucci_optimized_ner"})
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

        # If components_config is provided, use the specified components directly
        if components_config:
            logger.info(f"Using provided component configuration: {components_config}")

            # Map component mapping roles to actual capability names
            capability_role_mapping = {
                "intent_classifier": "intent_classifier",
                "ner": "named_entity_recognition",
                "retriever": "retrieval",
            }

            for capability in component_capabilities_needed:
                # Find the role name that maps to this capability
                role_name = None
                for role, cap in capability_role_mapping.items():
                    if cap == capability:
                        role_name = role
                        break

                if role_name and role_name in components_config:
                    component_id = components_config[role_name]

                    # Verify the component exists and has the required capability
                    component = None
                    for comp in self.registry.components:
                        if comp.id == component_id and capability in comp.capabilities:
                            component = comp
                            break

                    if component:
                        logger.info(
                            f"Using configured component for {capability}: {component_id}"
                        )
                        plan.append(component_id)
                    else:
                        logger.error(
                            f"Configured component '{component_id}' not found or doesn't have capability '{capability}'"
                        )
                        raise ValueError(
                            f"Configured component '{component_id}' not found or doesn't have capability '{capability}'"
                        )
                else:
                    logger.warning(
                        f"No component configured for capability '{capability}', falling back to keyword-based selection"
                    )
                    # Will use the original logic below for this capability
                    components_config = (
                        None  # Disable config mode for remaining capabilities
                    )
                    break

            # If we successfully configured all components, return the plan
            if len(plan) == len(component_capabilities_needed):
                log_data_flow(
                    "Plan created from configuration", f"execution_plan: {plan}"
                )
                return plan

        # Original keyword-based selection logic (fallback or when no config provided)
        logger.info("Using keyword-based component selection")
        for capability in component_capabilities_needed:
            selected_comp = None

            # Special handling for retrieval capability - prioritize strategy cards
            if capability == "retrieval":
                # Look for strategy-based retrievers (S1-S4) first
                strategy_components = [
                    comp
                    for comp in self.registry.components
                    if capability in comp.capabilities
                    and comp.id.startswith("s")
                    and "retriever" in comp.id
                ]

                if strategy_components:
                    # Default to S4 (hybrid) as it performed best in notebook tests
                    preferred_strategy = "s4_retriever"
                    selected_comp = next(
                        (
                            comp
                            for comp in strategy_components
                            if comp.id == preferred_strategy
                        ),
                        strategy_components[0],  # Fallback to first strategy component
                    )

                    # Store brand information for component instantiation
                    # Ensure brand is properly set and not None
                    brand_value = keyword if keyword and keyword != "" else "gap"
                    selected_comp.brand = brand_value
                    logger.info(
                        f"Set brand '{brand_value}' on strategy retriever {selected_comp.id}"
                    )

                    logger.info(
                        f"Selected strategy-based retriever for brand '{keyword}': {selected_comp.id}"
                    )
                else:
                    logger.warning(
                        "No strategy-based retrievers found, falling back to legacy brand-specific selection"
                    )

            # General component selection (for non-retrieval or retrieval fallback)
            if selected_comp is None:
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

            selected_comp = None
            selected_keyword = None

            # Special handling for retrieval capability - prioritize strategy cards
            if capability == "retrieval":
                # Look for strategy-based retrievers (S1-S4) first
                strategy_components = [
                    comp
                    for comp in components_with_capability
                    if comp.id.startswith("s") and "retriever" in comp.id
                ]

                if strategy_components:
                    # Default to S4 (hybrid) as it performed best in notebook tests
                    preferred_strategy = "s4_retriever"
                    selected_comp = next(
                        (
                            comp
                            for comp in strategy_components
                            if comp.id == preferred_strategy
                        ),
                        strategy_components[0],  # Fallback to first strategy component
                    )

                    # Determine brand from heuristic scoring for component instantiation
                    keyword_scores = {}
                    for keyword, trigger_words in heuristic_rules.items():
                        score = sum(
                            1
                            for trigger_word in trigger_words
                            if trigger_word in input_lower
                        )
                        if score > 0:
                            keyword_scores[keyword] = score

                    if keyword_scores:
                        selected_keyword = max(
                            keyword_scores.items(), key=lambda x: x[1]
                        )[0]
                        logger.info(
                            f"Detected brand '{selected_keyword}' from heuristics for strategy retriever"
                        )
                    else:
                        selected_keyword = fallback_keyword or "gap"
                        logger.info(
                            f"Using fallback brand '{selected_keyword}' for strategy retriever"
                        )

                    # Store brand information for component instantiation
                    # Ensure brand is properly set and not None
                    brand_value = (
                        selected_keyword
                        if selected_keyword and selected_keyword != ""
                        else "gap"
                    )
                    selected_comp.brand = brand_value
                    logger.info(
                        f"Set brand '{brand_value}' on strategy retriever {selected_comp.id}"
                    )

                    logger.info(
                        f"Selected strategy-based retriever for brand '{selected_keyword}': {selected_comp.id}"
                    )
                else:
                    logger.warning(
                        "No strategy-based retrievers found, falling back to legacy brand-specific selection"
                    )
                    # Fallback to legacy logic only if no strategy cards found
                    pass  # Will be handled by the general logic below

            # General component selection (for non-retrieval or retrieval fallback)
            if selected_comp is None:
                # Score components based on heuristic rules
                keyword_scores = {}

                for keyword, trigger_words in heuristic_rules.items():
                    # Check if any components match this keyword
                    matching_components = [
                        comp
                        for comp in components_with_capability
                        if keyword in comp.id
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
                if keyword_scores and max(keyword_scores.values()) > 0:
                    selected_keyword = max(keyword_scores.items(), key=lambda x: x[1])[
                        0
                    ]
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
                selected_keywords.append(selected_keyword or "unknown")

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
