# planner.py
from abc import ABC, abstractmethod
from typing import List, Dict
import random
import logging
from .core.monitoring import log_execution_context, log_data_flow, _safe_format_value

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
            available_components=list(registry.components.keys()),
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value(list(registry.components.keys()))}",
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
                for comp in self.registry.components.values()
                if capability in comp.get_metadata().capabilities
            ]

            log_data_flow(
                f"Component filtering for {capability}",
                f"found {len(components_with_capability)} components: {_safe_format_value([c.get_metadata().id for c in components_with_capability])}",
            )

            if components_with_capability:
                # Pick one at random
                selected_comp = random.choice(components_with_capability)
                plan.append(selected_comp.get_metadata().id)
                logger.info(
                    f"Randomly selected {selected_comp.get_metadata().id} for {capability}"
                )
            else:
                logger.warning(
                    f"No components found for capability '{capability}', skipping"
                )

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
            available_components=list(registry.components.keys()),
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value(list(registry.components.keys()))}",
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
            logger.info(f"Using provided components configuration: {components_config}")
            for capability in component_capabilities_needed:
                if capability in components_config:
                    component_id = components_config[capability]
                    # Verify the component exists and has the required capability
                    if component_id in self.registry.components:
                        component = self.registry.components[component_id]
                        if capability in component.get_metadata().capabilities:
                            plan.append(component_id)
                            logger.info(
                                f"Added configured component {component_id} for {capability}"
                            )
                        else:
                            logger.warning(
                                f"Configured component {component_id} does not have capability {capability}"
                            )
                    else:
                        logger.warning(
                            f"Configured component {component_id} not found in registry"
                        )
                else:
                    logger.warning(
                        f"No configuration provided for capability {capability}"
                    )
        else:
            # Dynamic selection based on keyword matching
            for capability in component_capabilities_needed:
                # Filter components that have this capability
                components_with_capability = [
                    comp
                    for comp in self.registry.components.values()
                    if capability in comp.get_metadata().capabilities
                ]

                log_data_flow(
                    f"Component filtering for {capability}",
                    f"found {len(components_with_capability)} components: {_safe_format_value([c.get_metadata().id for c in components_with_capability])}",
                )

                if not components_with_capability:
                    logger.warning(
                        f"No components found for capability '{capability}', skipping"
                    )
                    continue

                # Look for components matching the keyword
                matching_components = [
                    comp
                    for comp in components_with_capability
                    if keyword.lower() in comp.get_metadata().id.lower()
                ]

                log_data_flow(
                    f"Keyword filtering for {capability}",
                    f"found {len(matching_components)} components matching '{keyword}': {_safe_format_value([c.get_metadata().id for c in matching_components])}",
                )

                if matching_components:
                    # Pick the first matching component
                    selected_comp = matching_components[0]
                    plan.append(selected_comp.get_metadata().id)
                    logger.info(
                        f"Selected {selected_comp.get_metadata().id} for {capability} (keyword: '{keyword}')"
                    )
                else:
                    # Fallback to generic components
                    generic_components = [
                        comp
                        for comp in components_with_capability
                        if "generic" in comp.get_metadata().id.lower()
                        or "cross_brand" in comp.get_metadata().id.lower()
                    ]

                    if generic_components:
                        selected_comp = generic_components[0]
                        plan.append(selected_comp.get_metadata().id)
                        logger.info(
                            f"Selected generic fallback {selected_comp.get_metadata().id} for {capability}"
                        )
                    else:
                        logger.warning(
                            f"No matching or generic components found for capability '{capability}'"
                        )

        log_data_flow("Plan created", f"execution_plan: {plan}")
        return plan


class HeuristicPlanner(Planner):
    """
    Heuristic planner: select components based on keyword-trigger word matching rules.
    """

    def __init__(self, registry):
        """
        Initialize HeuristicPlanner with component registry.

        Args:
            registry: Component registry containing available components
        """
        log_execution_context(
            "HeuristicPlanner initialization",
            total_components=len(registry.components),
            available_components=list(registry.components.keys()),
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value(list(registry.components.keys()))}",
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
            # Get all components with this capability
            components_with_capability = [
                comp
                for comp in self.registry.components.values()
                if capability in comp.get_metadata().capabilities
            ]

            log_data_flow(
                f"Component filtering for {capability}",
                f"found {len(components_with_capability)} components: {_safe_format_value([c.get_metadata().id for c in components_with_capability])}",
            )

            if not components_with_capability:
                logger.warning(f"No components found for capability: {capability}")
                continue

            # Score components based on heuristic rules
            component_scores = {}
            selected_keyword = None
            best_score = 0

            for keyword, trigger_words in heuristic_rules.items():
                # Count matches for this keyword
                matches = sum(
                    1 for word in trigger_words if word.lower() in input_lower
                )
                if matches > best_score:
                    best_score = matches
                    selected_keyword = keyword

            log_data_flow(
                f"Heuristic scoring results",
                f"input: '{user_input[:100]}...' | best_keyword: {selected_keyword} | score: {best_score}",
            )

            # If no keyword matches, use fallback
            if not selected_keyword and fallback_keyword:
                selected_keyword = fallback_keyword
                logger.warning(
                    f"No keyword matches found, using fallback: '{fallback_keyword}'"
                )

            selected_keywords.append(selected_keyword)

            # Select component based on keyword
            selected_comp = None

            if selected_keyword:
                # First try: Find brand-specific component matching the keyword
                brand_specific_components = [
                    comp
                    for comp in components_with_capability
                    if selected_keyword in comp.get_metadata().id
                ]

                if brand_specific_components:
                    if len(brand_specific_components) == 1:
                        selected_comp = brand_specific_components[0]
                        logger.info(
                            f"Selected brand-specific component for {capability} using keyword '{selected_keyword}': {selected_comp.get_metadata().id}"
                        )
                    else:
                        # Multiple matches, pick the first one
                        selected_comp = brand_specific_components[0]
                        logger.info(
                            f"Multiple brand-specific components found for {capability} using keyword '{selected_keyword}', selecting first: {selected_comp.get_metadata().id}"
                        )

            # Fallback to generic component if no brand-specific match
            if not selected_comp:
                generic_components = [
                    comp
                    for comp in components_with_capability
                    if "generic" in comp.get_metadata().id
                    or "cross_brand" in comp.get_metadata().id
                ]

                if generic_components:
                    selected_comp = generic_components[0]
                    logger.info(
                        f"Selected generic component for {capability} (fallback from keyword '{selected_keyword}'): {selected_comp.get_metadata().id}"
                    )

            # Final fallback: pick any available component
            if not selected_comp and components_with_capability:
                selected_comp = components_with_capability[0]
                logger.info(
                    f"Selected fallback component for {capability}: {selected_comp.get_metadata().id}"
                )

            if selected_comp:
                plan.append(selected_comp.get_metadata().id)

        # Store selected keywords in state for metadata
        if selected_keywords:
            state["heuristic_selected_keywords"] = selected_keywords

        log_data_flow(
            "Plan created",
            f"execution_plan: {plan}, selected_keywords: {selected_keywords}",
        )
        return plan


class GreedyPlanner(Planner):
    """
    Greedy planner: dynamically select components based on task prompt and current state.
    Uses similarity scoring and iterative selection to find optimal components.
    """

    def __init__(self, registry):
        """
        Initialize GreedyPlanner with component registry.

        Args:
            registry: Component registry containing available components
        """
        log_execution_context(
            "GreedyPlanner initialization",
            total_components=len(registry.components),
            available_components=list(registry.components.keys()),
        )
        self.registry = registry

        # Analyze all available components
        log_data_flow(
            "Component analysis",
            f"total components loaded: {len(registry.components)} | ids: {_safe_format_value(list(registry.components.keys()))}",
        )

    def plan(
        self,
        user_input: str,
        state: Dict,
        component_capabilities_needed: List[str],
        task_prompt: str = "",
        exclude_target_brand: str = None,
    ) -> List[str]:
        """
        Select components greedily based on task prompt similarity and component scoring.

        Args:
            user_input: User input string
            state: Current state dictionary
            component_capabilities_needed: List of capability strings
            task_prompt: Task description for similarity-based selection
            exclude_target_brand: Brand to exclude from selection
        """
        logger.info("GreedyPlanner creating plan")
        log_execution_context(
            "Greedy planning request",
            user_input_length=len(user_input),
            user_input_preview=(
                user_input[:50] + "..." if len(user_input) > 50 else user_input
            ),
            current_state_keys=list(state.keys()),
            required_capabilities=component_capabilities_needed,
            task_prompt=task_prompt,
            exclude_target_brand=exclude_target_brand,
        )

        if not self.registry.components:
            logger.warning("No components available in registry, returning empty plan")
            return []

        plan = []

        # For each required capability, select the best component greedily
        for capability in component_capabilities_needed:
            # Get all components with this capability
            components_with_capability = [
                comp
                for comp in self.registry.components.values()
                if capability in comp.get_metadata().capabilities
            ]

            log_data_flow(
                f"Component filtering for {capability}",
                f"found {len(components_with_capability)} components: {_safe_format_value([c.get_metadata().id for c in components_with_capability])}",
            )

            if not components_with_capability:
                logger.warning(f"No components found for capability: {capability}")
                continue

            # Apply target brand exclusion if specified
            if exclude_target_brand:
                components_with_capability = [
                    comp
                    for comp in components_with_capability
                    if exclude_target_brand.lower()
                    not in comp.get_metadata().id.lower()
                ]
                logger.info(
                    f"Excluded {exclude_target_brand} components, {len(components_with_capability)} remaining"
                )

            if not components_with_capability:
                logger.warning(
                    f"No components remaining after brand exclusion for {capability}"
                )
                continue

            # Score components based on multiple factors
            best_component = self._score_and_select_component(
                components_with_capability, capability, task_prompt, user_input, state
            )

            if best_component:
                plan.append(best_component.get_metadata().id)
                logger.info(
                    f"Greedily selected {best_component.get_metadata().id} for {capability}"
                )

        log_data_flow("Greedy plan created", f"execution_plan: {plan}")
        return plan

    def _score_and_select_component(
        self, candidates, capability, task_prompt, user_input, state
    ):
        """
        Score candidate components and select the best one using greedy criteria.

        Args:
            candidates: List of candidate components
            capability: Required capability
            task_prompt: Task description
            user_input: User input
            state: Current state

        Returns:
            Best component or None
        """
        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0]

        logger.info(f"Scoring {len(candidates)} candidates for {capability}")

        component_scores = {}

        for component in candidates:
            metadata = component.get_metadata()
            score = 0.0

            # Score based on task prompt similarity
            if task_prompt:
                # Simple keyword matching with task prompt
                task_words = task_prompt.lower().split()
                comp_words = (
                    (metadata.name + " " + metadata.description).lower().split()
                )
                common_words = set(task_words) & set(comp_words)
                score += len(common_words) * 0.2

            # Score based on user input relevance
            if user_input:
                input_words = user_input.lower().split()
                comp_words = (
                    (metadata.name + " " + metadata.description).lower().split()
                )
                common_words = set(input_words) & set(comp_words)
                score += len(common_words) * 0.1

            # Score based on component specialization
            if len(metadata.capabilities) == 1:
                score += 0.3  # Prefer specialized components
            elif len(metadata.capabilities) <= 3:
                score += 0.2  # Focused components

            # Score based on component name patterns
            comp_id = metadata.id.lower()
            if "optimized" in comp_id:
                score += 0.2
            if "enhanced" in comp_id:
                score += 0.1
            if "generic" in comp_id:
                score += 0.1  # Generic components are reliable

            # Score based on current state context
            if "brand" in state and state["brand"]:
                brand = state["brand"].lower()
                if brand in comp_id:
                    score += 0.3  # Brand-specific components

            component_scores[component] = score
            logger.debug(f"Component {metadata.id} scored {score:.3f}")

        # Select the highest scoring component
        best_component = max(component_scores, key=component_scores.get)
        best_score = component_scores[best_component]

        logger.info(
            f"Selected {best_component.get_metadata().id} with score {best_score:.3f}"
        )
        return best_component
