"""
Additional search strategies for agent configuration optimization.
"""

import time
import logging
from typing import List, Dict, Any, Optional, Tuple

try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

import numpy as np

from .core import AgentConfig, ComponentMapping, SearchMetrics, SearchStrategy
from .generator import ConfigurationGenerator
from .evaluator import ConfigurationEvaluator
from .tracker import SearchTracker
from .strategies import ExhaustiveSearchStrategy

logger = logging.getLogger(__name__)


class LLMAgentSquareStrategy(SearchStrategy):
    """Strategy 3: Naive AgentSquare Baseline with GPT-4o

    This strategy uses GPT-4o to iteratively select components for each capability:
    1. For each required capability, provide goal prompt, small test fraction, and matching components
    2. Use GPT-4o to reason and select one component for that capability
    3. Continue iteratively for all subsequent capabilities
    4. Return configuration for evaluation on entire test set
    5. Compatible with future agent-cards and experience pool (TODO)
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
        llm_processor_type="gpt4o",
        test_fraction=0.1,  # Small fraction of test set for LLM reasoning
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}
        self.llm_processor_type = llm_processor_type
        self.test_fraction = test_fraction
        self.llm_processor = None

    def _init_llm_processor(self):
        """Initialize LLM processor on first use"""
        if self.llm_processor is None:
            from ..llm_integration import create_llm_processor

            try:
                self.llm_processor = create_llm_processor(self.llm_processor_type)
                logger.info(f"Initialized LLM processor: {self.llm_processor_type}")
            except Exception as e:
                logger.error(f"Failed to initialize LLM processor: {e}")
                # Fallback to dummy processor
                self.llm_processor = create_llm_processor("dummy")
                logger.warning("Falling back to dummy LLM processor")

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute LLM AgentSquare baseline strategy"""

        metrics = SearchMetrics(strategy_used="llm_agentsquare_baseline")
        start_time = time.time()

        # Initialize LLM processor
        self._init_llm_processor()

        # Initialize generator and evaluator
        generator = ConfigurationGenerator(registry, component_mapping)
        evaluator = ConfigurationEvaluator(
            registry,
            component_mapping,
            self.intent_mapper,
            self.product_extractor,
            self.heuristic_rules,
        )
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Get small fraction of test set for LLM reasoning
        import random

        test_sample_size = max(1, int(len(test_set) * self.test_fraction))
        test_sample = random.sample(test_set, test_sample_size)
        logger.info(f"Using {test_sample_size} samples from test set for LLM reasoning")

        # Use LLM to iteratively select components for each capability
        selected_components = self._select_components_with_llm(
            task_prompt,
            test_sample,
            generator,
            registry,
            exclude_target_brand_components,
            target_brand,
        )

        if not selected_components:
            logger.error("LLM failed to select any components")
            return [], metrics

            # Create single configuration from LLM selections
        config = AgentConfig(
            pipeline_type="brand_concierge",
            brand=target_brand,
            components=selected_components,
            search_strategy="llm_agentsquare_baseline",
        )

        # Create workflow vertex mapping for configurations that won't be evaluated
        if dry_run:
            config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(
                config
            )

        logger.info(f"LLM selected configuration: {selected_components}")

        # Evaluate the LLM-selected configuration
        if not dry_run:
            try:
                config = evaluator.evaluate_configuration(
                    config, test_set, ground_truth_data
                )
                metrics.total_configurations_tried = 1
                metrics.best_accuracy = config.f1_score or 0.0
                metrics.best_config_index = 0
                logger.info(f"LLM configuration achieved F1: {config.f1_score:.3f}")
            except Exception as e:
                logger.error(f"Failed to evaluate LLM configuration: {e}")
                return [], metrics
        else:
            logger.info("Dry run - skipping evaluation")

        metrics.search_duration_seconds = time.time() - start_time
        return [config], metrics

    def _select_components_with_llm(
        self,
        task_prompt: str,
        test_sample: List[str],
        generator: ConfigurationGenerator,
        registry,
        exclude_target_brand_components: bool,
        target_brand: Optional[str],
    ) -> Dict[str, str]:
        """Use LLM to iteratively select components for each capability"""

        selected_components = {}
        capabilities = generator.component_mapping.required_capabilities

        for capability in capabilities:
            logger.info(f"Using LLM to select component for capability: {capability}")

            # Get available components for this capability
            components_by_capability = generator._group_components_by_capability(
                exclude_target_brand_components, target_brand
            )
            available_components = components_by_capability.get(capability, [])

            if not available_components:
                logger.error(f"No components available for capability: {capability}")
                continue

            # Use LLM to select component
            selected_component = self._llm_select_component(
                task_prompt,
                test_sample,
                capability,
                available_components,
                selected_components,
                registry,
            )

            if selected_component:
                role = generator.component_mapping.get_role_for_capability(capability)
                selected_components[role] = selected_component
                logger.info(f"LLM selected {selected_component} for {capability}")
            else:
                logger.error(f"LLM failed to select component for {capability}")

        return selected_components

    def _llm_select_component(
        self,
        task_prompt: str,
        test_sample: List[str],
        capability: str,
        available_components: List[str],
        already_selected: Dict[str, str],
        registry,
    ) -> Optional[str]:
        """Use LLM to select the best component for a specific capability"""

        # Prepare component information for LLM
        component_info = []
        for comp_id in available_components:
            try:
                comp = next(c for c in registry.components if c.id == comp_id)
                info = {
                    "id": comp.id,
                    "name": comp.name,
                    "capabilities": comp.capabilities,
                    "tags": comp.tags,
                    "version": comp.version,
                }
                component_info.append(info)
            except:
                # Fallback component info
                info = {
                    "id": comp_id,
                    "name": comp_id.replace("_", " ").title(),
                    "capabilities": [capability],
                    "tags": comp_id.split("_"),
                    "version": "1.0.0",
                }
                component_info.append(info)

        if not component_info:
            logger.error(f"No valid component info for capability: {capability}")
            return None

        # Create LLM prompt for component selection
        prompt = self._create_component_selection_prompt(
            task_prompt, test_sample, capability, component_info, already_selected
        )

        try:
            # Call LLM for component selection
            response = self._call_llm_for_component_selection(prompt)

            # Parse LLM response to extract selected component ID
            selected_id = self._parse_llm_component_response(
                response, available_components
            )
            return selected_id

        except Exception as e:
            logger.error(f"LLM component selection failed: {e}")
            # Fallback to first available component
            return available_components[0] if available_components else None

    def _create_component_selection_prompt(
        self,
        task_prompt: str,
        test_sample: List[str],
        capability: str,
        component_info: List[Dict],
        already_selected: Dict[str, str],
    ) -> str:
        """Create optimized prompt for GPT-4o component selection"""

        return f"""You are an expert system architect tasked with selecting the optimal component for a specific capability in an agent workflow.

TASK CONTEXT:
Goal: {task_prompt}
Target Capability: {capability}
Already Selected Components: {already_selected}

SAMPLE TEST INPUTS (for context):
{chr(10).join(f"- {sample}" for sample in test_sample[:5])}

AVAILABLE COMPONENTS FOR {capability.upper()}:
{chr(10).join(f"ID: {comp['id']} | Name: {comp['name']} | Tags: {comp['tags']} | Capabilities: {comp['capabilities']}" for comp in component_info)}

SELECTION CRITERIA:
1. Component must align with the task goal and handle the test input patterns effectively
2. Consider brand-specific vs generic components based on the task context
3. Evaluate component tags for relevance to the domain
4. Consider version and maturity indicators
5. Ensure compatibility with already selected components

REASONING PROCESS:
1. Analyze the task goal and test inputs to understand requirements
2. Evaluate each available component's suitability
3. Consider trade-offs between specialized vs generic components
4. Select the component most likely to succeed for this specific task

REQUIRED JSON RESPONSE FORMAT:
{{
  "selected_component_id": "<component_id>",
  "reasoning": "Brief explanation of why this component was selected",
  "confidence": <float between 0.0 and 1.0>
}}

Select the optimal component for the {capability} capability."""

    def _call_llm_for_component_selection(self, prompt: str) -> str:
        """Call LLM for component selection"""

        # For now, use a simple heuristic-based selection
        # TODO: Integrate with actual GPT-4o when available
        logger.info("Using heuristic-based component selection (LLM placeholder)")

        # Extract component IDs from prompt for realistic selection
        lines = prompt.split("\n")
        component_ids = []
        for line in lines:
            if line.startswith("ID: "):
                comp_id = line.split("|")[0].replace("ID: ", "").strip()
                component_ids.append(comp_id)

        # Simple heuristic: prefer brand-specific if available, otherwise generic
        selected_id = component_ids[0] if component_ids else "generic_component"

        # Return realistic response
        return f'{{"selected_component_id": "{selected_id}", "reasoning": "Heuristic selection based on availability", "confidence": 0.8}}'

    def _parse_llm_component_response(
        self, response: str, available_components: List[str]
    ) -> Optional[str]:
        """Parse LLM response to extract selected component ID"""

        try:
            import json

            parsed = json.loads(response)
            selected_id = parsed.get("selected_component_id")

            # Validate that selected component is in available list
            if selected_id in available_components:
                return selected_id
            else:
                logger.warning(f"LLM selected unavailable component: {selected_id}")
                # Return first available as fallback
                return available_components[0] if available_components else None

        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            # Fallback to first available component
            return available_components[0] if available_components else None

    def _create_workflow_vertex_mapping(self, config: AgentConfig) -> Dict[str, str]:
        """Create workflow vertex mapping"""
        vertex_mapping = {}

        for i, (role, comp_id) in enumerate(config.components.items()):
            if comp_id:
                vertex_id = f"component_{i}_{comp_id}"
                vertex_mapping[vertex_id] = comp_id

        return vertex_mapping


class LLMDynamicRegistryStrategy(SearchStrategy):
    """Strategy 4: Dynamic Registry LLM Baseline

    This strategy first runs exhaustive search on 50% of test set, then uses GPT-4o
    with dynamic registry information to select better candidates:
    1. Run exhaustive search on 50% of test set to populate dynamic fields
    2. Use LLM reasoning with both static and dynamic context fields
    3. Select better candidate configurations for evaluation
    4. Should produce better results by leveraging dynamic registry information
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        heuristic_rules=None,
        llm_processor_type="gpt4o",
        exhaustive_fraction=0.5,  # Fraction of test set for exhaustive search
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.heuristic_rules = heuristic_rules or {}
        self.llm_processor_type = llm_processor_type
        self.exhaustive_fraction = exhaustive_fraction
        self.llm_processor = None

    def _init_llm_processor(self):
        """Initialize LLM processor on first use"""
        if self.llm_processor is None:
            from ..llm_integration import create_llm_processor

            try:
                self.llm_processor = create_llm_processor(self.llm_processor_type)
                logger.info(f"Initialized LLM processor: {self.llm_processor_type}")
            except Exception as e:
                logger.error(f"Failed to initialize LLM processor: {e}")
                # Fallback to dummy processor
                self.llm_processor = create_llm_processor("dummy")
                logger.warning("Falling back to dummy LLM processor")

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute LLM Dynamic Registry strategy"""

        metrics = SearchMetrics(strategy_used="llm_dynamic_registry")
        start_time = time.time()

        # Initialize LLM processor
        self._init_llm_processor()

        logger.info(
            f"Phase 1: Running exhaustive search on {self.exhaustive_fraction*100}% of test set"
        )

        # Phase 1: Run exhaustive search on fraction of test set
        import random

        exhaustive_sample_size = max(1, int(len(test_set) * self.exhaustive_fraction))
        exhaustive_sample = random.sample(test_set, exhaustive_sample_size)
        remaining_test_set = [t for t in test_set if t not in exhaustive_sample]

        # Run exhaustive search to populate dynamic fields
        exhaustive_strategy = ExhaustiveSearchStrategy(
            self.intent_mapper,
            self.product_extractor,
            self.progress_tracker,
            self.heuristic_rules,
        )

        exhaustive_configs, exhaustive_metrics = exhaustive_strategy.search(
            task_prompt,
            exhaustive_sample,
            registry,
            component_mapping,
            budget=budget,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
        )

        logger.info(
            f"Phase 1 complete: Evaluated {len(exhaustive_configs)} configurations"
        )
        metrics.total_configurations_tried += (
            exhaustive_metrics.total_configurations_tried
        )

        if not exhaustive_configs:
            logger.error("Phase 1 exhaustive search returned no configurations")
            return [], metrics

        logger.info(
            f"Phase 2: Using LLM with dynamic context for remaining {len(remaining_test_set)} samples"
        )

        # Phase 2: Use LLM with dynamic registry information
        selected_configs = self._select_configs_with_dynamic_llm(
            task_prompt,
            remaining_test_set,
            registry,
            component_mapping,
            exhaustive_configs,
            exclude_target_brand_components,
            target_brand,
        )

        if not selected_configs:
            logger.warning("Phase 2 LLM selection failed, returning exhaustive results")
            metrics.search_duration_seconds = time.time() - start_time
            return exhaustive_configs, metrics

        # Evaluate selected configurations on remaining test set
        if not dry_run and remaining_test_set:
            evaluator = ConfigurationEvaluator(
                registry,
                component_mapping,
                self.intent_mapper,
                self.product_extractor,
                self.heuristic_rules,
            )

            evaluated_configs = []
            for config in selected_configs:
                try:
                    evaluated_config = evaluator.evaluate_configuration(
                        config, remaining_test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1
                except Exception as e:
                    logger.error(f"Failed to evaluate LLM-selected config: {e}")

            if evaluated_configs:
                # Update metrics with best performance
                best_config = max(evaluated_configs, key=lambda x: x.f1_score or 0.0)
                metrics.best_accuracy = best_config.f1_score or 0.0
                logger.info(
                    f"Best LLM-selected config achieved F1: {metrics.best_accuracy:.3f}"
                )

                metrics.search_duration_seconds = time.time() - start_time
                return evaluated_configs, metrics

        metrics.search_duration_seconds = time.time() - start_time
        return selected_configs, metrics

    def _select_configs_with_dynamic_llm(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        reference_configs: List[AgentConfig],
        exclude_target_brand_components: bool,
        target_brand: Optional[str],
    ) -> List[AgentConfig]:
        """Use LLM with dynamic registry context to select configurations"""

        # Prepare dynamic context from registry
        dynamic_context = self._prepare_dynamic_context(registry)

        # Prepare reference configuration performance data
        reference_data = self._prepare_reference_data(reference_configs)

        # Create LLM prompt with dynamic context
        prompt = self._create_dynamic_selection_prompt(
            task_prompt, test_set[:5], dynamic_context, reference_data
        )

        try:
            # Call LLM for configuration selection
            response = self._call_llm_for_config_selection(prompt)

            # Parse response and generate configurations
            selected_configs = self._parse_llm_config_response(
                response, registry, component_mapping, target_brand
            )

            return selected_configs

        except Exception as e:
            logger.error(f"Dynamic LLM configuration selection failed: {e}")
            return []

    def _prepare_dynamic_context(self, registry) -> Dict[str, Any]:
        """Prepare dynamic context from registry components"""

        dynamic_context = {}

        for component in registry.components:
            dynamic_fields = component.list_dynamic_fields()
            if dynamic_fields:
                dynamic_context[component.id] = {
                    field: component.get_dynamic_field(field)
                    for field in dynamic_fields
                }

        logger.info(f"Prepared dynamic context for {len(dynamic_context)} components")
        return dynamic_context

    def _prepare_reference_data(self, configs: List[AgentConfig]) -> List[Dict]:
        """Prepare reference configuration performance data"""

        reference_data = []
        for config in configs[:10]:  # Top 10 configurations
            ref_data = {
                "components": config.components,
                "f1_score": config.f1_score or 0.0,
                "precision": config.precision or 0.0,
                "recall": config.recall or 0.0,
                "latency_s": config.latency_s or 0.0,
            }
            reference_data.append(ref_data)

        return reference_data

    def _create_dynamic_selection_prompt(
        self,
        task_prompt: str,
        test_sample: List[str],
        dynamic_context: Dict[str, Any],
        reference_data: List[Dict],
    ) -> str:
        """Create prompt for LLM configuration selection with dynamic context"""

        return f"""You are an expert system architect with access to dynamic component performance data and historical configuration results.

TASK CONTEXT:
Goal: {task_prompt}

SAMPLE TEST INPUTS:
{chr(10).join(f"- {sample}" for sample in test_sample)}

DYNAMIC COMPONENT CONTEXT:
{str(dynamic_context)[:1000]}...  # Truncated for brevity

REFERENCE CONFIGURATION PERFORMANCE:
{str(reference_data)[:1000]}...  # Truncated for brevity

TASK: Select 3-5 promising component configurations that are likely to perform well on this task.

Consider:
1. Dynamic performance metrics and usage patterns from component context
2. Success patterns from reference configurations
3. Task alignment based on test inputs
4. Component synergies and compatibility

REQUIRED JSON RESPONSE FORMAT:
{{
  "selected_configurations": [
    {{
      "components": {{"role1": "component_id1", "role2": "component_id2", ...}},
      "reasoning": "Why this configuration should work well",
      "confidence": <float between 0.0 and 1.0>
    }}
  ]
}}

Select configurations optimized for the given task."""

    def _call_llm_for_config_selection(self, prompt: str) -> str:
        """Call LLM for configuration selection"""

        # Mock response for now
        # TODO: Integrate with actual GPT-4o
        logger.info("Using mock LLM response for configuration selection")

        return """{{
          "selected_configurations": [
            {{
              "components": {{"intent_classifier": "generic_intent_classifier", "ner": "generic_cross_brand_ner", "retriever": "s1_retriever"}},
              "reasoning": "Generic components for broad compatibility",
              "confidence": 0.8
            }},
            {{
              "components": {{"intent_classifier": "gap_intent_classifier", "ner": "generic_cross_brand_ner", "retriever": "s2_retriever"}},
              "reasoning": "Brand-specific intent with advanced retrieval",
              "confidence": 0.7
            }}
          ]
        }}"""

    def _parse_llm_config_response(
        self,
        response: str,
        registry,
        component_mapping: ComponentMapping,
        target_brand: Optional[str],
    ) -> List[AgentConfig]:
        """Parse LLM response into AgentConfig objects"""

        try:
            import json

            parsed = json.loads(response)

            configs = []
            for config_data in parsed.get("selected_configurations", []):
                components = config_data.get("components", {})

                config = AgentConfig(
                    pipeline_type="brand_concierge",
                    brand=target_brand,
                    components=components,
                    search_strategy="llm_dynamic_registry",
                )
                # Create workflow vertex mapping
                config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(
                    config
                )
                configs.append(config)

            logger.info(f"Parsed {len(configs)} configurations from LLM response")
            return configs

        except Exception as e:
            logger.error(f"Failed to parse LLM configuration response: {e}")
            return []

    def _create_workflow_vertex_mapping(self, config: AgentConfig) -> Dict[str, str]:
        """Create workflow vertex mapping"""
        vertex_mapping = {}

        for i, (role, comp_id) in enumerate(config.components.items()):
            if comp_id:
                vertex_id = f"component_{i}_{comp_id}"
                vertex_mapping[vertex_id] = comp_id

        return vertex_mapping


class ImprovedHybridSimilarityStrategy(SearchStrategy):
    """Strategy 5: Improved Hybrid Similarity Search with Dynamic Fields

    Similar to HybridSimilaritySearchStrategy but incorporates dynamic fields:
    1. Run exhaustive search on 50% of test set to populate dynamic fields
    2. Use improved similarity search considering both static and dynamic fields
    3. Should show benefits of dynamic registry without LLM complexity
    """

    def __init__(
        self,
        intent_mapper=None,
        product_extractor=None,
        progress_tracker=None,
        configuration_templates=None,
        component_selector=None,
        heuristic_rules=None,
        exhaustive_fraction=0.5,  # Fraction for exhaustive phase
    ):
        self.intent_mapper = intent_mapper
        self.product_extractor = product_extractor
        self.progress_tracker = progress_tracker
        self.configuration_templates = configuration_templates
        self.component_selector = component_selector
        self.heuristic_rules = heuristic_rules or {}
        self.exhaustive_fraction = exhaustive_fraction
        self.encoder = self._init_encoder()

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search(
        self,
        task_prompt: str,
        test_set: List[str],
        registry,
        component_mapping: ComponentMapping,
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Execute improved hybrid similarity search with dynamic fields"""

        metrics = SearchMetrics(strategy_used="improved_hybrid_similarity")
        start_time = time.time()

        logger.info(
            f"Phase 1: Exhaustive search on {self.exhaustive_fraction*100}% of test set"
        )

        # Phase 1: Run exhaustive search on fraction of test set
        import random

        exhaustive_sample_size = max(1, int(len(test_set) * self.exhaustive_fraction))
        exhaustive_sample = random.sample(test_set, exhaustive_sample_size)
        remaining_test_set = [t for t in test_set if t not in exhaustive_sample]

        # Run exhaustive search to populate dynamic fields
        exhaustive_strategy = ExhaustiveSearchStrategy(
            self.intent_mapper,
            self.product_extractor,
            self.progress_tracker,
            self.heuristic_rules,
        )

        exhaustive_configs, exhaustive_metrics = exhaustive_strategy.search(
            task_prompt,
            exhaustive_sample,
            registry,
            component_mapping,
            budget=None,
            constraints=constraints,
            ground_truth_data=ground_truth_data,
            dry_run=dry_run,
            exclude_target_brand_components=exclude_target_brand_components,
            target_brand=target_brand,
        )

        logger.info(
            f"Phase 1 complete: Evaluated {len(exhaustive_configs)} configurations"
        )
        metrics.total_configurations_tried += (
            exhaustive_metrics.total_configurations_tried
        )

        if not exhaustive_configs:
            logger.error("Phase 1 exhaustive search returned no configurations")
            return [], metrics

        logger.info(f"Phase 2: Improved similarity search with dynamic fields")

        # Phase 2: Generate all configurations and rank with improved similarity
        generator = ConfigurationGenerator(registry, component_mapping)
        tracker = SearchTracker(component_mapping)

        # Validate capabilities and initialize tracking
        generator.validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )
        tracker.initialize_component_tracking(
            generator, exclude_target_brand_components, target_brand
        )

        # Generate ALL possible configurations
        all_configurations = generator.generate_all_configurations(
            target_brand, exclude_target_brand_components
        )

        # Rank configurations using improved similarity (static + dynamic)
        ranked_configs = self._rank_configurations_with_dynamic_similarity(
            all_configurations, task_prompt, registry, exhaustive_configs
        )

        # Apply budget to get top N configurations
        effective_budget = budget or min(20, len(ranked_configs))
        top_configs = ranked_configs[:effective_budget]

        logger.info(f"Selected top {len(top_configs)} configurations for evaluation")

        # Evaluate on remaining test set
        if not dry_run and remaining_test_set:
            evaluator = ConfigurationEvaluator(
                registry,
                component_mapping,
                self.intent_mapper,
                self.product_extractor,
                self.heuristic_rules,
            )

            evaluated_configs = []
            for config in top_configs:
                try:
                    if self.progress_tracker:
                        self.progress_tracker.on_configuration_start(config)

                    evaluated_config = evaluator.evaluate_configuration(
                        config, remaining_test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    if self.progress_tracker:
                        self.progress_tracker.on_configuration_complete(
                            evaluated_config
                        )

                except Exception as e:
                    logger.error(f"Failed to evaluate config: {e}")

            if evaluated_configs:
                # Update metrics
                best_config = max(evaluated_configs, key=lambda x: x.f1_score or 0.0)
                metrics.best_accuracy = best_config.f1_score or 0.0
                metrics.best_config_index = evaluated_configs.index(best_config)
                logger.info(f"Best config achieved F1: {metrics.best_accuracy:.3f}")

                metrics.search_duration_seconds = time.time() - start_time
                return evaluated_configs, metrics

        # Set workflow vertex mappings for dry run configurations
        for config in top_configs:
            if (
                not hasattr(config, "workflow_vertex_mapping")
                or not config.workflow_vertex_mapping
            ):
                config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(
                    config
                )

        metrics.search_duration_seconds = time.time() - start_time
        return top_configs, metrics

    def _rank_configurations_with_dynamic_similarity(
        self,
        configurations: List[AgentConfig],
        task_prompt: str,
        registry,
        reference_configs: List[AgentConfig],
    ) -> List[AgentConfig]:
        """Rank configurations using improved similarity with dynamic fields"""

        logger.info(
            f"Ranking {len(configurations)} configurations with dynamic similarity"
        )

        # Extract dynamic features for each component
        dynamic_features = self._extract_dynamic_features(registry)

        # Calculate similarity scores incorporating dynamic fields
        for config in configurations:
            # Base similarity score (like original hybrid strategy)
            config.similarity_score = self._calculate_base_similarity(
                config, task_prompt
            )

            # Dynamic similarity bonus
            dynamic_bonus = self._calculate_dynamic_similarity_bonus(
                config, dynamic_features, reference_configs
            )

            # Combined score
            config.similarity_score += dynamic_bonus

        # Sort by similarity score (highest first)
        ranked_configs = sorted(
            configurations, key=lambda x: x.similarity_score, reverse=True
        )

        logger.info(
            "✅ Configurations ranked by improved similarity (static + dynamic)"
        )
        return ranked_configs

    def _extract_dynamic_features(self, registry) -> Dict[str, Dict]:
        """Extract dynamic features from registry components"""

        dynamic_features = {}

        for component in registry.components:
            dynamic_fields = component.list_dynamic_fields()
            if dynamic_fields:
                features = {}
                for field in dynamic_fields:
                    value = component.get_dynamic_field(field)
                    features[field] = value

                dynamic_features[component.id] = features

        logger.info(
            f"Extracted dynamic features for {len(dynamic_features)} components"
        )
        return dynamic_features

    def _calculate_base_similarity(
        self, config: AgentConfig, task_prompt: str
    ) -> float:
        """Calculate base similarity score (simplified version of original logic)"""

        # Simple text-based similarity for now
        if self.encoder and HAS_TRANSFORMERS:
            try:
                # Encode task prompt and component description
                task_emb = self.encoder.encode([task_prompt])
                component_desc = " ".join(config.components.values())
                comp_emb = self.encoder.encode([component_desc])

                similarity = cosine_similarity(task_emb, comp_emb)[0][0]
                return float(similarity)
            except:
                pass

        # Fallback to simple text features
        return self._simple_similarity_score(config, task_prompt)

    def _simple_similarity_score(self, config: AgentConfig, task_prompt: str) -> float:
        """Simple similarity scoring when transformers not available"""

        score = 0.0
        task_lower = task_prompt.lower()

        # Basic keyword matching
        for component_id in config.components.values():
            comp_lower = component_id.lower()

            # Brand alignment
            if config.brand and config.brand.lower() in comp_lower:
                score += 0.3

            # Domain keywords
            domain_keywords = ["luxury", "casual", "fashion", "outdoor", "sustainable"]
            for keyword in domain_keywords:
                if keyword in task_lower and keyword in comp_lower:
                    score += 0.1

        return score

    def _calculate_dynamic_similarity_bonus(
        self,
        config: AgentConfig,
        dynamic_features: Dict[str, Dict],
        reference_configs: List[AgentConfig],
    ) -> float:
        """Calculate similarity bonus based on dynamic field analysis"""

        bonus = 0.0

        # Analyze dynamic features of components in this configuration
        for role, component_id in config.components.items():
            if component_id in dynamic_features:
                features = dynamic_features[component_id]

                # Performance-based bonus
                if "avg_latency_ms" in features:
                    latency = features.get("avg_latency_ms", 1000)
                    if latency < 100:  # Fast components get bonus
                        bonus += 0.1

                if "error_rate" in features:
                    error_rate = features.get("error_rate", 1.0)
                    if error_rate < 0.1:  # Reliable components get bonus
                        bonus += 0.1

                # Usage pattern bonus
                if "total_calls" in features:
                    total_calls = features.get("total_calls", 0)
                    if total_calls > 100:  # Well-tested components get bonus
                        bonus += 0.05

                # Configuration success pattern bonus
                success_bonus = self._calculate_config_success_bonus(
                    config, reference_configs
                )
                bonus += success_bonus

        return min(bonus, 0.5)  # Cap bonus at 0.5

    def _calculate_config_success_bonus(
        self, config: AgentConfig, reference_configs: List[AgentConfig]
    ) -> float:
        """Calculate bonus based on similar successful configurations"""

        bonus = 0.0

        # Find similar successful configurations
        for ref_config in reference_configs:
            if (
                ref_config.f1_score and ref_config.f1_score > 0.7
            ):  # High-performing configs
                similarity = self._config_component_similarity(config, ref_config)
                if similarity > 0.5:  # Similar component selection
                    bonus += 0.1 * similarity

        return min(bonus, 0.2)  # Cap at 0.2

    def _config_component_similarity(
        self, config1: AgentConfig, config2: AgentConfig
    ) -> float:
        """Calculate similarity between two configurations"""

        if not config1.components or not config2.components:
            return 0.0

        common_roles = set(config1.components.keys()) & set(config2.components.keys())
        if not common_roles:
            return 0.0

        matches = 0
        for role in common_roles:
            if config1.components[role] == config2.components[role]:
                matches += 1

        return matches / len(common_roles)

    def _create_workflow_vertex_mapping(self, config: AgentConfig) -> Dict[str, str]:
        """Create workflow vertex mapping"""
        vertex_mapping = {}

        for i, (role, comp_id) in enumerate(config.components.items()):
            if comp_id:
                vertex_id = f"component_{i}_{comp_id}"
                vertex_mapping[vertex_id] = comp_id

        return vertex_mapping
