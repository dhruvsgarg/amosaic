"""
Iterative Greedy Search Implementation

This module implements an iterative greedy search algorithm that:
1. Tests multiple component configurations within a budget
2. Learns from accuracy results on test inputs  
3. Accumulates context from component cards and execution results
4. Uses this context to make better choices for subsequent configurations
5. Returns the best configuration found within budget
"""

import time
import logging
import random
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

from .core import AgentConfig, ComponentMapping
from .evaluator import ConfigurationEvaluator

logger = logging.getLogger(__name__)


@dataclass
class ComponentPerformance:
    """Tracks performance metrics for a specific component"""

    component_id: str
    capability: str
    total_tests: int = 0
    total_f1_score: float = 0.0
    total_latency: float = 0.0
    total_cost: float = 0.0
    success_count: int = 0

    # Context from component cards
    card_properties: Dict[str, Any] = field(default_factory=dict)

    @property
    def avg_f1_score(self) -> float:
        return self.total_f1_score / max(self.total_tests, 1)

    @property
    def avg_latency(self) -> float:
        return self.total_latency / max(self.total_tests, 1)

    @property
    def avg_cost(self) -> float:
        return self.total_cost / max(self.total_tests, 1)

    @property
    def success_rate(self) -> float:
        return self.success_count / max(self.total_tests, 1)


@dataclass
class ConfigurationResult:
    """Results from testing a specific configuration"""

    config: AgentConfig
    f1_score: float
    latency: float
    cost: float
    success: bool
    component_performances: Dict[str, ComponentPerformance]
    test_iteration: int


class ComponentContextTracker:
    """Tracks component performance and context across iterations"""

    def __init__(self, registry):
        self.registry = registry
        self.component_performances: Dict[str, ComponentPerformance] = {}
        self.configuration_results: List[ConfigurationResult] = []
        self.capability_insights: Dict[str, Dict[str, Any]] = defaultdict(dict)

    def initialize_component_context(self, component_id: str, capability: str):
        """Initialize context tracking for a component from its card"""
        if component_id not in self.component_performances:
            comp_meta = self.registry.get(component_id)
            card_props = {}
            if comp_meta and hasattr(comp_meta, "card_data"):
                card_props = comp_meta.card_data or {}

            self.component_performances[component_id] = ComponentPerformance(
                component_id=component_id,
                capability=capability,
                card_properties=card_props,
            )

            logger.debug(f"Initialized context for {component_id}: {card_props}")

    def record_configuration_result(self, result: ConfigurationResult):
        """Record results from testing a configuration"""
        self.configuration_results.append(result)

        # Update individual component performances
        for comp_id, perf in result.component_performances.items():
            if comp_id in self.component_performances:
                existing = self.component_performances[comp_id]
                existing.total_tests += 1
                existing.total_f1_score += result.f1_score
                existing.total_latency += result.latency
                existing.total_cost += result.cost
                if result.success:
                    existing.success_count += 1

        # Update capability-level insights
        for comp_id in result.config.components.values():
            if comp_id and comp_id in self.component_performances:
                comp_perf = self.component_performances[comp_id]
                capability = comp_perf.capability

                # Track which components work well together
                if capability not in self.capability_insights:
                    self.capability_insights[capability] = {
                        "best_performers": [],
                        "avg_scores": {},
                        "synergies": defaultdict(list),
                    }

                insights = self.capability_insights[capability]
                insights["avg_scores"][comp_id] = comp_perf.avg_f1_score

                # Track component synergies
                for other_cap, other_comp in result.config.components.items():
                    if other_cap != capability and other_comp:
                        insights["synergies"][comp_id].append(
                            {
                                "partner": other_comp,
                                "f1_score": result.f1_score,
                                "iteration": result.test_iteration,
                            }
                        )

        logger.info(
            f"Recorded result for iteration {result.test_iteration}: F1={result.f1_score:.3f}"
        )

    def get_component_score(self, comp_id: str, capability: str) -> float:
        """Get composite score for a component based on performance and context"""
        if comp_id not in self.component_performances:
            self.initialize_component_context(comp_id, capability)
            return 0.5  # Neutral score for untested components

        perf = self.component_performances[comp_id]

        # Base score from F1 performance
        base_score = perf.avg_f1_score

        # Boost from success rate
        success_bonus = perf.success_rate * 0.2

        # Penalty for high latency (relative to others)
        latency_penalty = 0.0
        if perf.total_tests > 0:
            avg_latencies = [
                p.avg_latency
                for p in self.component_performances.values()
                if p.total_tests > 0
            ]
            if avg_latencies:
                max_latency = max(avg_latencies)
                if max_latency > 0:
                    latency_penalty = (perf.avg_latency / max_latency) * 0.1

        return max(0.0, min(1.0, base_score + success_bonus - latency_penalty))

    def get_best_components_for_capability(
        self, capability: str, available_components: List[str]
    ) -> List[str]:
        """Get components for a capability ranked by performance"""
        scored_components = []

        for comp_id in available_components:
            comp_meta = self.registry.get(comp_id)
            if comp_meta and capability in comp_meta.capabilities:
                score = self.get_component_score(comp_id, capability)
                scored_components.append((comp_id, score))

        # Sort by score descending
        scored_components.sort(key=lambda x: x[1], reverse=True)
        return [comp_id for comp_id, _ in scored_components]


class IterativeGreedySearcher:
    """Implements iterative greedy search with learning and context accumulation"""

    def __init__(
        self,
        registry,
        component_mapping: ComponentMapping,
        evaluator: ConfigurationEvaluator,
        budget: int = 10,
        exploration_rate: float = 0.3,
        use_dynamic_properties: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: str = None,
    ):
        self.registry = registry
        self.component_mapping = component_mapping
        self.evaluator = evaluator
        self.budget = budget
        self.exploration_rate = exploration_rate
        self.use_dynamic_properties = use_dynamic_properties
        self.exclude_target_brand_components = exclude_target_brand_components
        self.target_brand = target_brand

        self.context_tracker = ComponentContextTracker(registry)
        self.configurations_tested = []
        self.best_config = None
        self.best_score = 0.0

    def search(
        self,
        task_prompt: str,
        test_subset: List[str],
        ground_truth_subset: Optional[List[Dict]] = None,
        target_brand: str = None,
    ) -> Tuple[AgentConfig, Dict[str, Any]]:
        """
        Execute iterative greedy search within budget

        Args:
            task_prompt: Task description for component selection
            test_subset: Small subset of test cases for evaluation (2-3 cases)
            ground_truth_subset: Ground truth for the test subset
            target_brand: Target brand for search

        Returns:
            Tuple of (best_config, search_metadata)
        """
        logger.info(f"🔍 Starting iterative greedy search with budget={self.budget}")
        logger.info(f"   Test subset size: {len(test_subset)}")
        logger.info(f"   Exploration rate: {self.exploration_rate}")
        logger.info(f"   Dynamic properties: {self.use_dynamic_properties}")

        search_start = time.time()

        # Get available components for each capability
        available_components = self._get_available_components()

        for iteration in range(self.budget):
            logger.info(f"\n{'='*80}")
            logger.info(
                f"📊 ITERATION {iteration + 1}/{self.budget} - Iterative Greedy Search"
            )
            logger.info(f"{'='*80}")

            # Select components for this iteration
            logger.info(f"🎯 Selecting components for iteration {iteration + 1}...")
            selected_components = self._select_components_for_iteration(
                iteration, available_components, task_prompt, target_brand
            )

            logger.info(f"🔧 Selected configuration:")
            for capability, component in selected_components.items():
                logger.info(f"   {capability}: {component}")

            # Create configuration
            config = AgentConfig(
                pipeline_type="manual",
                brand=target_brand or "unknown",
                components=selected_components,
                search_strategy=f"iterative_greedy_iteration_{iteration + 1}",
            )

            # Evaluate configuration
            logger.info(f"⚡ Evaluating configuration {iteration + 1}...")
            result = self._evaluate_configuration(
                config, test_subset, ground_truth_subset, task_prompt, iteration
            )

            # Record results
            self.context_tracker.record_configuration_result(result)
            self.configurations_tested.append(result)

            # Show detailed results
            logger.info(f"📈 ITERATION {iteration + 1} RESULTS:")
            logger.info(f"   🎯 F1 Score: {result.f1_score:.3f}")
            logger.info(f"   ⏱️  Latency: {result.latency:.2f}s")
            logger.info(f"   💰 Cost: ${result.cost:.4f}")
            logger.info(f"   ✅ Success: {result.success}")

            # Calculate and show composite score
            composite_score = self._calculate_composite_score(result)
            logger.info(f"   🔢 Composite Score: {composite_score:.3f}")

            # Update best configuration based on composite score
            is_new_best = composite_score > getattr(self, "best_composite_score", 0.0)
            if is_new_best:
                self.best_config = result.config
                self.best_score = result.f1_score
                self.best_composite_score = composite_score
                logger.info(f"🏆 NEW BEST CONFIGURATION!")
                logger.info(f"   🎯 Best F1: {self.best_score:.3f}")
                logger.info(f"   🔢 Best Composite: {composite_score:.3f}")
                for capability, component in result.config.components.items():
                    logger.info(f"   {capability}: {component}")
            else:
                logger.info(
                    f"   📊 Current best F1: {getattr(self, 'best_score', 0.0):.3f}"
                )

            # Show progress summary
            completed = iteration + 1
            remaining = self.budget - completed
            logger.info(
                f"📊 Progress: {completed}/{self.budget} iterations complete ({remaining} remaining)"
            )

            # Early stopping if we found an excellent configuration
            if result.f1_score > 0.9:
                logger.info(
                    f"🎯 EARLY STOP: Excellent configuration found (F1={result.f1_score:.3f})"
                )
                break

            logger.info(f"{'='*80}\n")

        search_duration = time.time() - search_start

        # Prepare search metadata
        metadata = {
            "iterations_completed": len(self.configurations_tested),
            "best_f1_score": self.best_score,
            "search_duration": search_duration,
            "configurations_tested": len(self.configurations_tested),
            "component_performances": {
                comp_id: {
                    "avg_f1": perf.avg_f1_score,
                    "tests": perf.total_tests,
                    "success_rate": perf.success_rate,
                }
                for comp_id, perf in self.context_tracker.component_performances.items()
            },
            "trajectory": [
                {
                    "iteration": r.test_iteration,
                    "f1_score": r.f1_score,
                    "components": r.config.components,
                    "latency": r.latency,
                }
                for r in self.configurations_tested
            ],
        }

        logger.info(f"\n{'='*80}")
        logger.info(f"🎉 ITERATIVE SEARCH COMPLETED")
        logger.info(f"{'='*80}")
        logger.info(f"⏱️  Total Duration: {search_duration:.2f}s")
        logger.info(f"🔢 Configurations Tested: {len(self.configurations_tested)}")
        logger.info(f"🏆 Final Best F1 Score: {self.best_score:.3f}")
        logger.info(
            f"🔢 Final Best Composite Score: {getattr(self, 'best_composite_score', 0.0):.3f}"
        )

        if self.best_config:
            logger.info(f"🏆 WINNING CONFIGURATION:")
            for capability, component in self.best_config.components.items():
                logger.info(f"   {capability}: {component}")

        # Show complete search trajectory
        logger.info(f"\n📈 COMPLETE SEARCH TRAJECTORY:")
        logger.info(f"{'='*80}")
        for i, result in enumerate(self.configurations_tested):
            marker = (
                "🏆"
                if result
                == self.configurations_tested[
                    self.configurations_tested.index(
                        max(
                            self.configurations_tested,
                            key=lambda x: self._calculate_composite_score(x),
                        )
                    )
                ]
                else "  "
            )
            logger.info(
                f"{marker} Step {i+1}: F1={result.f1_score:.3f}, Latency={result.latency:.2f}s, Composite={self._calculate_composite_score(result):.3f}"
            )
            logger.info(f"     Components: {result.config.components}")

        # Show component performance summary
        logger.info(f"\n🧮 COMPONENT PERFORMANCE SUMMARY:")
        logger.info(f"{'='*80}")
        for comp_id, perf in self.context_tracker.component_performances.items():
            if perf.total_tests > 0:
                logger.info(f"🔧 {comp_id}:")
                logger.info(
                    f"   Tests: {perf.total_tests}, Avg F1: {perf.avg_f1_score:.3f}, Success Rate: {perf.success_rate:.1%}"
                )

        logger.info(f"{'='*80}")

        return self.best_config, metadata

    def _get_available_components(self) -> Dict[str, List[str]]:
        """Get available components organized by capability"""
        available = defaultdict(list)

        for comp_meta in self.registry.components:
            for capability in comp_meta.capabilities:
                if capability in self.component_mapping.required_capabilities:
                    available[capability].append(comp_meta.id)

        return dict(available)

    def _select_components_for_iteration(
        self,
        iteration: int,
        available_components: Dict[str, List[str]],
        task_prompt: str,
        target_brand: str,
    ) -> Dict[str, str]:
        """Select components for a specific iteration"""
        selected = {}

        for capability in self.component_mapping.required_capabilities:
            if capability not in available_components:
                logger.warning(f"No components available for capability: {capability}")
                continue

            candidates = available_components[capability]

            if iteration == 0:
                # First iteration: random selection for baseline
                selected_comp = random.choice(candidates)
                logger.info(f"   🎲 {capability}: {selected_comp} (random baseline)")
            else:
                # Subsequent iterations: use learned context
                selected_comp = self._select_component_with_context(
                    capability, candidates, task_prompt, target_brand, iteration
                )

            selected[capability] = selected_comp

        return selected

    def _select_component_with_context(
        self,
        capability: str,
        candidates: List[str],
        task_prompt: str,
        target_brand: str,
        iteration: int,
    ) -> str:
        """Select component using accumulated context and learning"""

        # Get components ranked by performance
        ranked_components = self.context_tracker.get_best_components_for_capability(
            capability, candidates
        )

        # Adaptive exploration rate based on iteration and budget
        adaptive_exploration_rate = self._calculate_adaptive_exploration_rate(iteration)

        # Simple greedy strategy: focus on static card properties
        if not self.use_dynamic_properties:
            # Use adaptive exploitation vs exploration strategy
            decision_type = (
                "explore" if random.random() < adaptive_exploration_rate else "exploit"
            )

            if decision_type == "explore":
                # Explore: select from unexplored or lower performers
                unexplored = [
                    c
                    for c in candidates
                    if c
                    not in [
                        p.component_id
                        for p in self.context_tracker.component_performances.values()
                    ]
                ]
                if unexplored:
                    selected = random.choice(unexplored)
                    logger.info(
                        f"   🔀 {capability}: {selected} (exploring unexplored, rate={adaptive_exploration_rate:.1%})"
                    )
                    return selected
                else:
                    # Explore from lower performers if all have been tried
                    explore_candidates = ranked_components[
                        len(ranked_components) // 2 :
                    ]
                    if explore_candidates:
                        selected = random.choice(explore_candidates)
                        logger.info(
                            f"   🔀 {capability}: {selected} (exploring lower performers, rate={adaptive_exploration_rate:.1%})"
                        )
                        return selected

            # Exploit: select from top performers with some randomness
            top_candidates = ranked_components[: max(1, len(ranked_components) // 3)]
            if top_candidates:
                selected = random.choice(
                    top_candidates
                )  # Some randomness among top performers
                scores = [
                    self.context_tracker.get_component_score(c, capability)
                    for c in top_candidates
                ]
                avg_score = sum(scores) / len(scores) if scores else 0.0
                logger.info(
                    f"   ✅ {capability}: {selected} (exploiting top {len(top_candidates)}, avg_score={avg_score:.2f})"
                )
                return selected

        # Advanced strategy with dynamic properties (for improved version)
        else:
            # Enhanced selection using semantic similarity, intermediate outputs, and dynamic properties
            return self._select_component_with_advanced_context(
                capability,
                candidates,
                ranked_components,
                adaptive_exploration_rate,
                task_prompt,
                target_brand,
                iteration,
            )

        # Fallback to random selection
        selected = random.choice(candidates)
        logger.info(f"   📋 {capability}: {selected} (fallback random)")
        return selected

    def _evaluate_configuration(
        self,
        config: AgentConfig,
        test_subset: List[str],
        ground_truth_subset: Optional[List[Dict]],
        task_prompt: str,
        iteration: int,
    ) -> ConfigurationResult:
        """Evaluate a configuration and return results"""

        logger.info(f"🧪 Evaluating config {iteration + 1}: {config.components}")

        eval_start = time.time()

        try:
            # Ensure monitoring system captures performance data
            self._ensure_monitoring_active()

            # Evaluate the configuration
            evaluated_config = self.evaluator.evaluate_configuration(
                config,
                test_subset,
                ground_truth_subset,
                task_prompt=task_prompt,
                execution_mode="greedy",
            )

            eval_duration = time.time() - eval_start

            # Process monitoring data to capture dynamic component performance
            self._process_monitoring_data_for_components(config.components)

            # Extract performance metrics
            f1_score = getattr(evaluated_config, "f1_score", None) or 0.0
            latency = getattr(evaluated_config, "latency_s", None) or eval_duration
            cost = getattr(evaluated_config, "cost_usd", None) or 0.0
            success = f1_score > 0.0

            # Create component performance records
            component_perfs = {}
            for capability, comp_id in config.components.items():
                if comp_id:
                    self.context_tracker.initialize_component_context(
                        comp_id, capability
                    )
                    component_perfs[comp_id] = (
                        self.context_tracker.component_performances[comp_id]
                    )

            result = ConfigurationResult(
                config=evaluated_config,
                f1_score=f1_score,
                latency=latency,
                cost=cost,
                success=success,
                component_performances=component_perfs,
                test_iteration=iteration,
            )

            logger.info(
                f"✅ Config {iteration + 1} evaluated: F1={f1_score:.3f}, Latency={latency:.2f}s"
            )
            return result

        except Exception as e:
            logger.error(f"❌ Failed to evaluate config {iteration + 1}: {e}")

            # Return failed result
            return ConfigurationResult(
                config=config,
                f1_score=0.0,
                latency=10.0,  # Penalty for failed configs
                cost=0.0,
                success=False,
                component_performances={},
                test_iteration=iteration,
            )

    def _calculate_composite_score(self, result: ConfigurationResult) -> float:
        """
        Calculate composite score prioritizing F1, with latency/cost as tie-breakers.

        Uses lexicographic ordering: F1 (primary) >> Latency (secondary) >> Cost (tertiary)
        """
        # Primary: F1 score (scale to 1000x for lexicographic priority)
        f1_component = result.f1_score * 1000

        # Secondary: Latency tie-breaker (inverted, lower is better)
        max_reasonable_latency = 10.0  # seconds
        latency_component = max(0.0, 1.0 - (result.latency / max_reasonable_latency))

        # Tertiary: Cost tie-breaker (inverted, lower is better)
        max_reasonable_cost = 0.01  # dollars
        cost_component = max(0.0, 1.0 - (result.cost / max_reasonable_cost)) * 0.01

        # Lexicographic: F1 dominates, latency breaks F1 ties, cost breaks latency ties
        composite = f1_component + latency_component + cost_component

        return composite

    def _calculate_adaptive_exploration_rate(self, iteration: int) -> float:
        """Calculate adaptive exploration rate based on iteration and budget"""
        # Start with high exploration, decrease over time
        # But maintain minimum exploration to avoid getting stuck

        progress = iteration / self.budget

        # High exploration early (0.5), low exploration late (0.1)
        base_rate = 0.5 * (1.0 - progress) + 0.1

        # If we haven't found a good solution yet, increase exploration
        if hasattr(self, "best_score") and self.best_score < 0.3:
            base_rate *= 1.5  # Boost exploration if performance is poor

        return min(0.6, max(0.05, base_rate))  # Clamp between 5% and 60%

    def _select_component_with_advanced_context(
        self,
        capability: str,
        candidates: List[str],
        ranked_components: List[str],
        adaptive_exploration_rate: float,
        task_prompt: str,
        target_brand: str,
        iteration: int,
    ) -> str:
        """Enhanced component selection using semantic similarity and dynamic properties"""
        import random

        # Get semantic similarity scores for each candidate
        semantic_scores = self._calculate_semantic_similarity_scores(
            candidates, capability, task_prompt
        )

        # Get dynamic performance data from monitoring system
        dynamic_scores = self._get_dynamic_performance_scores(candidates, capability)

        # Combine all scoring factors
        combined_scores = []
        for comp_id in candidates:
            # Historical performance (from context tracker)
            historical_score = self.context_tracker.get_component_score(
                comp_id, capability
            )

            # Semantic similarity to task
            semantic_score = semantic_scores.get(comp_id, 0.5)

            # Dynamic performance from monitoring
            dynamic_score = dynamic_scores.get(comp_id, 0.5)

            # Loss penalty from previous failed configurations
            loss_penalty = self._get_component_loss_penalty(comp_id, capability)

            # Combine scores with weights
            # Note: Exploration/exploitation balance still applies
            combined_score = (
                0.4 * historical_score  # Historical performance
                + 0.3 * semantic_score  # Task similarity
                + 0.2 * dynamic_score  # Real-time performance
                + 0.1 * (1.0 - loss_penalty)  # Avoid components from failed configs
            )

            combined_scores.append((comp_id, combined_score))

        # Sort by combined score
        combined_scores.sort(key=lambda x: x[1], reverse=True)

        # Apply exploration vs exploitation with enhanced scoring
        decision_type = (
            "explore" if random.random() < adaptive_exploration_rate else "exploit"
        )

        if decision_type == "explore":
            # Exploration: Focus on unexplored or semantically interesting components
            unexplored = [
                c
                for c, _ in combined_scores
                if c
                not in [
                    p.component_id
                    for p in self.context_tracker.component_performances.values()
                ]
            ]
            if unexplored:
                # Among unexplored, prefer those with higher semantic similarity
                unexplored_with_scores = [
                    (c, s) for c, s in combined_scores if c in unexplored
                ]
                # Weight towards higher semantic scores even during exploration
                weights = [max(0.1, score) for _, score in unexplored_with_scores]
                selected = random.choices(
                    [c for c, _ in unexplored_with_scores], weights=weights
                )[0]
                logger.info(
                    f"   🔀 {capability}: {selected} (exploring with semantic guidance, rate={adaptive_exploration_rate:.1%})"
                )
                return selected
            else:
                # Explore lower performers but with semantic consideration
                explore_candidates = combined_scores[len(combined_scores) // 2 :]
                if explore_candidates:
                    weights = [max(0.1, score) for _, score in explore_candidates]
                    selected = random.choices(
                        [c for c, _ in explore_candidates], weights=weights
                    )[0]
                    logger.info(
                        f"   🔀 {capability}: {selected} (exploring with combined scoring, rate={adaptive_exploration_rate:.1%})"
                    )
                    return selected

        # Exploitation: Use combined scoring with some randomness among top performers
        top_candidates = combined_scores[: max(1, len(combined_scores) // 3)]
        if top_candidates:
            # Weight selection by combined scores
            weights = [score for _, score in top_candidates]
            selected = random.choices([c for c, _ in top_candidates], weights=weights)[
                0
            ]
            best_score = top_candidates[0][1]
            selected_idx = next(
                i for i, (c, _) in enumerate(top_candidates) if c == selected
            )
            semantic_score = semantic_scores.get(selected, 0.5)
            dynamic_score = dynamic_scores.get(selected, 0.5)
            logger.info(
                f"   ✅ {capability}: {selected} (advanced exploit: score={best_score:.2f}, semantic={semantic_score:.2f}, dynamic={dynamic_score:.2f})"
            )
            return selected

        # Final fallback
        selected = random.choice(candidates)
        logger.info(f"   📋 {capability}: {selected} (advanced fallback)")
        return selected

    def _calculate_semantic_similarity_scores(
        self, candidates: List[str], capability: str, task_prompt: str
    ) -> Dict[str, float]:
        """Calculate semantic similarity between task prompt and component descriptions"""
        scores = {}

        for comp_id in candidates:
            try:
                comp_meta = self.registry.get(comp_id)

                # Gather component description from card
                description_parts = []
                if hasattr(comp_meta, "name"):
                    description_parts.append(comp_meta.name)
                if hasattr(comp_meta, "tags"):
                    description_parts.extend(comp_meta.tags)

                # Get dynamic fields that might contain performance insights
                dynamic_insights = comp_meta.get_dynamic_field(
                    "performance_insights", ""
                )
                if dynamic_insights:
                    description_parts.append(str(dynamic_insights))

                component_description = " ".join(description_parts).lower()
                task_lower = task_prompt.lower()

                # Simple similarity based on keyword overlap and component name relevance
                similarity = self._calculate_text_similarity(
                    task_lower, component_description, comp_id
                )
                scores[comp_id] = similarity

            except Exception as e:
                logger.debug(f"Failed to calculate similarity for {comp_id}: {e}")
                scores[comp_id] = 0.5  # Neutral score

        return scores

    def _calculate_text_similarity(
        self, task_text: str, component_text: str, comp_id: str
    ) -> float:
        """Calculate simple text similarity score"""
        # Brand matching bonus
        brand_bonus = 0.0
        if self.target_brand and self.target_brand in comp_id:
            brand_bonus = 0.2 if not self.exclude_target_brand_components else -0.3

        # Keyword overlap
        task_words = set(task_text.split())
        comp_words = set(component_text.split())

        if not task_words or not comp_words:
            return 0.5 + brand_bonus

        overlap = len(task_words.intersection(comp_words))
        total_unique = len(task_words.union(comp_words))

        jaccard_similarity = overlap / total_unique if total_unique > 0 else 0.0

        # Domain relevance boost
        domain_keywords = {
            "intent": ["intent", "classification", "classifier"],
            "ner": ["entity", "recognition", "extraction", "ner"],
            "retrieval": ["retrieval", "search", "product", "recommend"],
        }

        domain_bonus = 0.0
        for domain, keywords in domain_keywords.items():
            if domain in comp_id.lower() or any(kw in comp_words for kw in keywords):
                if any(kw in task_words for kw in keywords):
                    domain_bonus = 0.1
                break

        return min(1.0, max(0.0, jaccard_similarity + brand_bonus + domain_bonus))

    def _get_dynamic_performance_scores(
        self, candidates: List[str], capability: str
    ) -> Dict[str, float]:
        """Get dynamic performance scores from monitoring system"""
        scores = {}

        for comp_id in candidates:
            try:
                comp_meta = self.registry.get(comp_id)

                # Get dynamic performance metrics from monitoring
                avg_latency = comp_meta.get_dynamic_field("avg_execution_time_ms", None)
                success_rate = comp_meta.get_dynamic_field("success_rate", None)
                error_rate = comp_meta.get_dynamic_field("error_rate", None)

                # Calculate dynamic score based on real performance
                score = 0.5  # Default neutral

                if avg_latency is not None:
                    # Lower latency is better (normalize to 0-1)
                    max_reasonable_latency_ms = 5000  # 5 seconds
                    latency_score = max(
                        0.0, 1.0 - (avg_latency / max_reasonable_latency_ms)
                    )
                    score += 0.3 * latency_score

                if success_rate is not None:
                    score += 0.4 * success_rate

                if error_rate is not None:
                    score += 0.3 * (1.0 - error_rate)  # Lower error rate is better

                scores[comp_id] = min(1.0, max(0.0, score))

            except Exception as e:
                logger.debug(f"Failed to get dynamic performance for {comp_id}: {e}")
                scores[comp_id] = 0.5

        return scores

    def _get_component_loss_penalty(self, comp_id: str, capability: str) -> float:
        """Calculate penalty based on component's performance in previous failed configurations"""
        penalty = 0.0
        failure_count = 0
        total_appearances = 0

        # Look through previous configuration results
        for result in self.configurations_tested:
            if comp_id in result.config.components.values():
                total_appearances += 1
                # High penalty if component was in low-performing configurations
                if result.f1_score < 0.3:  # Poor performance threshold
                    failure_count += 1
                    penalty += (
                        0.3 - result.f1_score
                    )  # Penalty proportional to how bad it was

        if total_appearances > 0:
            # Normalize penalty by appearances (components used more get fair treatment)
            penalty = penalty / total_appearances
            # Add failure rate component
            failure_rate = failure_count / total_appearances
            penalty += 0.5 * failure_rate

        return min(1.0, max(0.0, penalty))  # Clamp between 0-1

    def _ensure_monitoring_active(self):
        """Ensure monitoring system is active to capture component performance"""
        try:
            from ..monitoring import get_global_monitor

            monitor = get_global_monitor()
            if monitor:
                # Force processing of any pending events to capture latest performance data
                monitor.force_process_events()
                logger.debug("Monitoring system active and processing events")
            else:
                logger.debug(
                    "No global monitor available - dynamic performance data may be limited"
                )
        except Exception as e:
            logger.debug(f"Could not activate monitoring system: {e}")

    def _process_monitoring_data_for_components(self, components: Dict[str, str]):
        """Process monitoring data to update component cards with latest performance metrics"""
        try:
            from ..monitoring import get_global_monitor

            monitor = get_global_monitor()
            if not monitor:
                return

            # Force event processing to ensure latest data is captured
            monitor.force_process_events()

            # Update component performance data from monitoring
            for capability, comp_id in components.items():
                if comp_id:
                    self._update_component_dynamic_fields(comp_id)

        except Exception as e:
            logger.debug(f"Error processing monitoring data: {e}")

    def _update_component_dynamic_fields(self, comp_id: str):
        """Update component card with latest monitoring insights"""
        try:
            from ..monitoring import get_global_monitor

            monitor = get_global_monitor()
            if not monitor:
                return

            # Get component metadata
            comp_meta = self.registry.get(comp_id)

            # Get recent events for this component
            events = monitor.event_buffer.get_events(comp_id)
            if not events:
                return

            # Calculate performance metrics from recent events
            execution_times = []
            success_count = 0
            error_count = 0

            for event in events[-10:]:  # Use last 10 events
                if event.event_type == "end" and event.duration_ms:
                    execution_times.append(event.duration_ms)
                    success_count += 1
                elif event.event_type == "error":
                    error_count += 1

            total_events = len(events[-10:])
            if total_events > 0:
                # Update dynamic fields with calculated metrics
                if execution_times:
                    avg_execution_time = sum(execution_times) / len(execution_times)
                    comp_meta.set_dynamic_field(
                        "avg_execution_time_ms", avg_execution_time
                    )

                success_rate = success_count / total_events
                comp_meta.set_dynamic_field("success_rate", success_rate)

                error_rate = error_count / total_events
                comp_meta.set_dynamic_field("error_rate", error_rate)

                # Add timestamp for freshness
                from datetime import datetime

                comp_meta.set_dynamic_field(
                    "last_performance_update", datetime.now().isoformat()
                )

                logger.debug(
                    f"Updated dynamic performance for {comp_id}: avg_time={avg_execution_time:.1f}ms, success_rate={success_rate:.1%}"
                )

        except Exception as e:
            logger.debug(f"Error updating dynamic fields for {comp_id}: {e}")
