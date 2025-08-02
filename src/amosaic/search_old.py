# search.py
import time
import logging
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import numpy as np
import json
import itertools

# Optional dependencies for advanced similarity
try:
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity

    HAS_TRANSFORMERS = True
except ImportError:
    HAS_TRANSFORMERS = False
    SentenceTransformer = None
    cosine_similarity = None

from .registry import Registry
from .pipelines.manual import ManualPipeline
from .pipelines.random import RandomPipeline
from .pipelines.naive_heuristics import NaiveHeuristicsPipeline

logger = logging.getLogger(__name__)


class IntentMapper:
    """Handles dynamic intent ID to label mapping for different components"""

    def __init__(self):
        self._component_mappings = {}  # Cache for loaded mappings

    def get_intent_label(self, component_id: str, intent_id: Any) -> str:
        """Get intent label for a given component and intent ID"""
        if isinstance(intent_id, str):
            return intent_id

        if intent_id is None:
            return "default"

        # Load mapping for this component if not cached
        if component_id not in self._component_mappings:
            self._load_component_mapping(component_id)

        mapping = self._component_mappings.get(component_id, {})
        return mapping.get(str(int(intent_id)), "unknown")

    def _load_component_mapping(self, component_id: str) -> None:
        """Load intent mapping for a specific component"""
        try:
            # Extract brand from component_id (e.g., "gap_intent_classifier" -> "gap")
            brand = component_id.replace("_intent_classifier", "")

            # Look for brand-specific model mappings, fallback to common
            possible_paths = [
                f"workload/brand_concierge/models/roberta_intent_{brand}/best_model/label_mappings.json",
                "workload/brand_concierge/models/roberta_intent_common/best_model/label_mappings.json",
            ]

            mapping = {}
            for path in possible_paths:
                try:
                    with open(path, "r") as f:
                        data = json.load(f)
                        mapping = data.get("id2label", {})
                        logger.info(
                            f"Loaded intent mapping for {component_id} from {path}"
                        )
                        break
                except (FileNotFoundError, json.JSONDecodeError) as e:
                    logger.debug(f"Could not load mapping from {path}: {e}")
                    continue

            if not mapping:
                logger.warning(
                    f"No intent mapping found for {component_id}, using empty mapping"
                )

            self._component_mappings[component_id] = mapping

        except Exception as e:
            logger.error(f"Error loading intent mapping for {component_id}: {e}")
            # Fallback to empty mapping
            self._component_mappings[component_id] = {}


@dataclass
class ComponentMapping:
    """Configuration for workload-specific component requirements and mapping"""

    required_capabilities: List[str]
    capability_to_role_mapping: Dict[
        str, str
    ]  # Maps capability names to role names in components dict
    intent_mapper: Optional[IntentMapper] = None

    def __post_init__(self):
        if self.intent_mapper is None:
            self.intent_mapper = IntentMapper()

    def get_role_for_capability(self, capability: str) -> str:
        """Get the role name for a given capability"""
        return self.capability_to_role_mapping.get(capability, capability)


@dataclass
class AgentConfig:
    """Generic configuration for an agent"""

    pipeline_type: str
    brand: Optional[str] = None
    components: Optional[Dict[str, str]] = None  # Maps role names to component IDs

    # Product recommendation metrics (primary focus)
    precision: Optional[float] = None  # How many recommended products are correct
    recall: Optional[float] = None  # How many correct products were recommended
    f1_score: Optional[float] = None  # Harmonic mean of precision and recall
    exact_match_ratio: Optional[float] = None  # Ratio of exact product name matches
    jaccard_similarity: Optional[float] = (
        None  # Intersection over union of product sets
    )

    # Supporting metrics
    intent_accuracy: Optional[float] = (
        None  # Intent classification accuracy (secondary)
    )
    total_test_cases: Optional[int] = None  # Total number of test cases evaluated

    # Component-level metrics
    component_metrics: Optional[Dict[str, Dict[str, float]]] = (
        None  # Per-component performance metrics
    )

    # Timing metrics (in seconds)
    latency_s: Optional[float] = None  # Average latency per workflow in seconds
    total_latency_s: Optional[float] = None  # Total latency for all test runs

    # Cost metrics
    avg_cost_usd_per_workflow: Optional[float] = (
        None  # Average cost per single workflow
    )
    total_cost_usd: Optional[float] = None  # Total cost for all test runs

    # Search metadata
    search_strategy: Optional[str] = None
    similarity_score: Optional[float] = None
    workflow_vertex_mapping: Optional[Dict[str, str]] = None

    def __post_init__(self):
        if self.components is None:
            self.components = {}


@dataclass
class SearchMetrics:
    """Essential search metrics with trajectory tracking"""

    total_configurations_tried: int = 0
    search_duration_seconds: float = 0.0
    best_accuracy: float = 0.0
    best_config_index: int = -1
    strategy_used: str = ""
    duplicate_configs_skipped: int = 0
    total_possible_combinations: Optional[int] = None

    # Trajectory tracking
    config_evaluations: Optional[List[Dict[str, Any]]] = None

    # Component usage statistics
    component_usage_stats: Optional[Dict[str, Dict[str, int]]] = (
        None  # {capability: {component_id: count}}
    )
    unique_component_candidates: Optional[Dict[str, List[str]]] = (
        None  # {capability: [component_ids]}
    )

    def __post_init__(self):
        if self.config_evaluations is None:
            self.config_evaluations = []
        if self.component_usage_stats is None:
            self.component_usage_stats = {}
        if self.unique_component_candidates is None:
            self.unique_component_candidates = {}


class AgentConfigSearcher:
    """Main class for searching optimal agent configurations"""

    def __init__(self, registry: Registry, component_mapping: ComponentMapping):
        self.registry = registry
        self.component_mapping = component_mapping
        self.encoder = self._init_encoder()
        self.default_heuristic_rules = {
            "patagonia": [
                "eco",
                "sustainable",
                "environment",
                "green",
                "organic",
                "recycled",
            ],
            "gucci": [
                "luxury",
                "expensive",
                "premium",
                "exclusive",
                "designer",
                "fashion",
            ],
            "gap": ["casual", "basic", "everyday", "simple", "affordable", "classic"],
            "zara": ["trendy", "fashion", "style", "modern", "chic", "contemporary"],
        }
        # NER variant selection mapping for 4-bucket system
        self.ner_variant_mapping = {
            "gucci": "gucci",
            "zara": "zara",
            "patagonia": "patagonia",
            "gap": "zara",  # Gap uses zara variant based on notebook findings
        }

    def _init_encoder(self):
        """Initialize encoder if available"""
        if HAS_TRANSFORMERS:
            return SentenceTransformer("all-MiniLM-L6-v2")
        return None

    def search_agent_config(
        self,
        task_prompt: str,
        test_set: List[str],
        registry: Registry,
        search_strategy: str = "strategy_0",
        budget: Optional[int] = None,
        constraints: Optional[Dict[str, Any]] = None,
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
        **kwargs,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Main search function for optimal agent configurations"""

        logger.info(f"Starting search with strategy: {search_strategy}")
        start_time = time.time()

        # Validate that all required capabilities have available components
        self._validate_capabilities_availability(
            exclude_target_brand_components, target_brand
        )

        # Initialize component tracking before search starts
        self._initialize_component_tracking(
            exclude_target_brand_components, target_brand
        )

        if search_strategy == "strategy_0":
            configs, metrics = self._exhaustive_search(
                task_prompt,
                test_set,
                budget,
                constraints,
                ground_truth_data,
                dry_run,
                exclude_target_brand_components,
                target_brand,
            )
        elif search_strategy == "strategy_1":
            configs, metrics = self._similarity_based_search(
                task_prompt,
                test_set,
                budget,
                constraints,
                ground_truth_data,
                dry_run,
                exclude_target_brand_components,
                target_brand,
            )
        else:
            raise ValueError(f"Unknown search strategy: {search_strategy}")

        metrics.search_duration_seconds = time.time() - start_time
        logger.info(
            f"Search completed: {len(configs)} configs found in {metrics.search_duration_seconds:.2f}s"
        )

        # Add component usage summary at the end
        self._log_component_usage_summary(metrics)

        return configs, metrics

    def _initialize_component_tracking(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Initialize component tracking by identifying all available components per capability"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        # Store available component candidates for each capability
        self.available_components = components_by_capability
        logger.info("🔍 COMPONENT CANDIDATES IDENTIFIED:")
        for capability, components in components_by_capability.items():
            logger.info(f"   {capability}: {len(components)} components → {components}")

    def _track_component_usage(
        self, config: AgentConfig, metrics: SearchMetrics
    ) -> None:
        """Track component usage for a given configuration"""
        if not config.components:
            return

        for role, component_id in config.components.items():
            # Find the capability for this role
            capability = None
            for (
                cap,
                mapped_role,
            ) in self.component_mapping.capability_to_role_mapping.items():
                if mapped_role == role:
                    capability = cap
                    break

            if capability:
                # Initialize capability tracking if not exists
                if capability not in metrics.component_usage_stats:
                    metrics.component_usage_stats[capability] = {}
                if capability not in metrics.unique_component_candidates:
                    metrics.unique_component_candidates[capability] = []

                # Track usage count
                if component_id not in metrics.component_usage_stats[capability]:
                    metrics.component_usage_stats[capability][component_id] = 0
                metrics.component_usage_stats[capability][component_id] += 1

                # Track unique candidates
                if component_id not in metrics.unique_component_candidates[capability]:
                    metrics.unique_component_candidates[capability].append(component_id)

    def _log_component_usage_summary(self, metrics: SearchMetrics) -> None:
        """Log comprehensive component usage statistics at the end of search"""
        logger.info("=" * 80)
        logger.info("📊 COMPONENT USAGE STATISTICS SUMMARY")
        logger.info("=" * 80)

        if not metrics.component_usage_stats:
            logger.info("   No component usage data collected")
            return

        for capability in sorted(metrics.component_usage_stats.keys()):
            usage_stats = metrics.component_usage_stats[capability]
            candidates = metrics.unique_component_candidates.get(capability, [])

            logger.info(f"🔧 {capability.upper()}:")
            logger.info(f"   Total unique components tried: {len(candidates)}")
            logger.info(
                f"   Available candidates: {self.available_components.get(capability, [])}"
            )

            # Sort by usage count (descending)
            sorted_usage = sorted(usage_stats.items(), key=lambda x: x[1], reverse=True)

            logger.info(f"   Usage frequency:")
            for component_id, count in sorted_usage:
                percentage = (
                    (count / metrics.total_configurations_tried) * 100
                    if metrics.total_configurations_tried > 0
                    else 0
                )
                logger.info(f"     • {component_id}: {count} times ({percentage:.1f}%)")

            # Identify unused components
            available = set(self.available_components.get(capability, []))
            used = set(candidates)
            unused = available - used
            if unused:
                logger.info(f"   Unused components: {list(unused)}")
            else:
                logger.info(f"   ✅ All available components were tried")
            logger.info("")

    def _validate_capabilities_availability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> None:
        """Validate that all required capabilities have available components"""
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        missing_capabilities = []
        for capability in self.component_mapping.required_capabilities:
            available_components = components_by_capability.get(capability, [])
            if not available_components:
                missing_capabilities.append(capability)

        if missing_capabilities:
            filter_desc = (
                f" (excluding target brand '{target_brand}' components)"
                if exclude_target_brand_components and target_brand
                else ""
            )
            raise ValueError(
                f"No components available for required capabilities: {missing_capabilities}{filter_desc}. "
                f"Please ensure components with these capabilities are available in the registry."
            )

    def _exhaustive_search(
        self,
        task_prompt: str,
        test_set: List[str],
        budget: Optional[int],
        constraints: Optional[Dict[str, Any]],
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Strategy 0: Exhaustive search of component combinations"""

        # Store target brand for configuration generation
        self._target_brand = target_brand
        metrics = SearchMetrics(strategy_used="strategy_0")
        components_by_capability = self._group_components_by_capability(
            exclude_target_brand_components, target_brand
        )

        # Calculate total possible combinations
        total_combinations = self._calculate_total_combinations(
            components_by_capability
        )
        logger.info(f"Total possible unique combinations: {total_combinations}")

        # Log available components per capability
        for capability, components in components_by_capability.items():
            logger.info(f"  {capability}: {len(components)} components ({components})")

        configurations = self._generate_all_configurations(components_by_capability)

        # Update metrics with total possible combinations
        metrics.total_possible_combinations = total_combinations

        # Adjust budget if it exceeds available combinations
        effective_budget = budget
        if budget and budget > len(configurations):
            effective_budget = len(configurations)
            logger.info(
                f"Budget ({budget}) exceeds available combinations ({len(configurations)}). Using effective budget: {effective_budget}"
            )
        elif budget and budget < len(configurations):
            effective_budget = budget
            logger.info(
                f"Using budget limit: {effective_budget} out of {len(configurations)} possible combinations"
            )
        else:
            effective_budget = len(configurations)
            logger.info(
                f"No budget specified, will evaluate all {len(configurations)} combinations"
            )

        if effective_budget < len(configurations):
            configurations = configurations[:effective_budget]

        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, config in enumerate(configurations):
            evaluation_start = time.time()

            # Check for duplicates
            config_signature = self._get_config_signature(config)
            if config_signature in seen_signatures:
                metrics.duplicate_configs_skipped += 1
                logger.info(f"Skipping duplicate configuration: {config_signature}")
                continue
            seen_signatures.add(config_signature)

            try:
                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        self._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)
                else:
                    # Enhanced config transition logging
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION"
                    )
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    logger.info(
                        f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
                    )
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = self._evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    self._track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far  # Using F1-score as primary metric

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "components": evaluated_config.components,
                        # Two-level performance metrics
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        # Backward compatibility - keep flat metrics
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each evaluation
                    self._save_incremental_progress(
                        evaluated_configs,
                        metrics,
                        target_brand or "unknown",
                        "strategy_0",
                        dry_run,
                    )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

            except Exception as e:
                logger.warning(f"Config evaluation failed: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": config.brand,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        # Apply constraints and sort
        if not dry_run and constraints:
            evaluated_configs = [
                c
                for c in evaluated_configs
                if self._satisfies_constraints(c, constraints)
            ]

        if dry_run:
            # For dry run, sort by configuration signature for consistency
            evaluated_configs.sort(key=lambda x: self._get_config_signature(x))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )
        return evaluated_configs, metrics

    def _similarity_based_search(
        self,
        task_prompt: str,
        test_set: List[str],
        budget: Optional[int],
        constraints: Optional[Dict[str, Any]],
        ground_truth_data: Optional[List[Dict]] = None,
        dry_run: bool = False,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Tuple[List[AgentConfig], SearchMetrics]:
        """Strategy 1: Similarity-based search using existing brand configurations"""

        # Store target brand for configuration generation
        self._target_brand = target_brand
        metrics = SearchMetrics(strategy_used="strategy_1")
        existing_configs = self._get_existing_brand_configurations()

        # Calculate similarity scores
        if self.encoder:
            new_embedding = self.encoder.encode(
                [task_prompt + " " + " ".join(test_set[:3])]
            )
        else:
            new_embedding = self._simple_text_features(
                task_prompt + " " + " ".join(test_set[:3])
            )

        similarity_scores = []
        for brand, brand_config in existing_configs.items():
            if self.encoder:
                brand_text = (
                    brand_config["task_prompt"]
                    + " "
                    + " ".join(brand_config["test_set"][:3])
                )
                brand_embedding = self.encoder.encode([brand_text])
                similarity = cosine_similarity(new_embedding, brand_embedding)[0][0]
            else:
                brand_embedding = self._simple_text_features(
                    brand_config["task_prompt"]
                )
                similarity = self._cosine_similarity(new_embedding, brand_embedding)

            similarity_scores.append((brand, similarity, brand_config))

        similarity_scores.sort(key=lambda x: x[1], reverse=True)

        # Evaluate top similar brands
        evaluated_configs = []
        seen_signatures = set()  # Track duplicates
        search_start_time = time.time()  # Track cumulative time for visualization
        best_accuracy_so_far = 0.0

        for i, (brand, sim_score, _) in enumerate(
            similarity_scores[: min(3, len(similarity_scores))]
        ):
            evaluation_start = time.time()
            try:
                config = self._create_config_from_brand(brand, sim_score)

                # Check for duplicates
                config_signature = self._get_config_signature(config)
                if config_signature in seen_signatures:
                    metrics.duplicate_configs_skipped += 1
                    logger.info(f"Skipping duplicate configuration: {config_signature}")
                    continue
                seen_signatures.add(config_signature)

                if dry_run:
                    # For dry run, don't execute but record the configuration
                    config.workflow_vertex_mapping = (
                        self._create_workflow_vertex_mapping(config)
                    )
                    evaluated_configs.append(config)
                    metrics.total_configurations_tried += 1

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": config.pipeline_type,
                        "brand": config.brand,
                        "similarity_score": sim_score,
                        "components": config.components,
                        "workflow_mapping": config.workflow_vertex_mapping,
                        "dry_run": True,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(
                            (time.time() - search_start_time), 2
                        ),
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each dry run evaluation
                    self._save_incremental_progress(
                        evaluated_configs,
                        metrics,
                        target_brand or "unknown",
                        "strategy_1",
                        dry_run,
                    )
                else:
                    # Enhanced config transition logging
                    logger.info(f"=" * 80)
                    logger.info(
                        f"🚀 STARTING CONFIG {i+1}/{min(len(configurations), effective_budget or len(configurations))} EVALUATION (SIMILARITY-BASED)"
                    )
                    logger.info(
                        f"   Pipeline: {config.pipeline_type} | Brand: {config.brand}"
                    )
                    logger.info(f"   Components: {config.components}")
                    logger.info(
                        f"   Search progress: {(i+1)/min(len(configurations), effective_budget or len(configurations))*100:.1f}% complete"
                    )
                    if evaluated_configs:
                        best_f1_so_far = max(
                            (c.f1_score or 0.0) for c in evaluated_configs
                        )
                        logger.info(f"   Best F1-score so far: {best_f1_so_far:.3f}")
                    logger.info(f"=" * 80)

                    # Normal evaluation
                    evaluated_config = self._evaluate_configuration(
                        config, test_set, ground_truth_data
                    )
                    evaluated_configs.append(evaluated_config)
                    metrics.total_configurations_tried += 1

                    # Track component usage for this configuration
                    self._track_component_usage(evaluated_config, metrics)

                    # Record evaluation in trajectory
                    cumulative_time = time.time() - search_start_time
                    is_improvement = (
                        evaluated_config.f1_score or 0
                    ) > best_accuracy_so_far  # Using F1-score as primary metric

                    # Detect what changed for improvements
                    improvement_reason = None
                    if is_improvement and evaluated_config.f1_score:
                        improvement_reason = self._analyze_improvement(
                            evaluated_config, evaluated_configs, best_accuracy_so_far
                        )
                        best_accuracy_so_far = evaluated_config.f1_score

                    evaluation_record = {
                        "config_index": i,
                        "pipeline_type": evaluated_config.pipeline_type,
                        "brand": evaluated_config.brand,
                        "similarity_score": sim_score,
                        "components": evaluated_config.components,
                        # Two-level performance metrics
                        "performance": {
                            "workflow": {
                                "precision": evaluated_config.precision,
                                "recall": evaluated_config.recall,
                                "f1_score": evaluated_config.f1_score,
                                "exact_match_ratio": evaluated_config.exact_match_ratio,
                                "jaccard_similarity": evaluated_config.jaccard_similarity,
                                "total_test_cases": evaluated_config.total_test_cases,
                                "avg_latency_s": evaluated_config.latency_s,
                                "total_latency_s": evaluated_config.total_latency_s,
                                "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                                "total_cost_usd": evaluated_config.total_cost_usd,
                            },
                            "components": evaluated_config.component_metrics or {},
                        },
                        # Backward compatibility - keep flat metrics
                        "precision": evaluated_config.precision,
                        "recall": evaluated_config.recall,
                        "f1_score": evaluated_config.f1_score,
                        "exact_match_ratio": evaluated_config.exact_match_ratio,
                        "jaccard_similarity": evaluated_config.jaccard_similarity,
                        "intent_accuracy": evaluated_config.intent_accuracy,
                        "total_test_cases": evaluated_config.total_test_cases,
                        "avg_latency_s": evaluated_config.latency_s,
                        "total_latency_s": evaluated_config.total_latency_s,
                        "avg_cost_usd_per_workflow": evaluated_config.avg_cost_usd_per_workflow,
                        "total_cost_usd": evaluated_config.total_cost_usd,
                        "workflow_mapping": evaluated_config.workflow_vertex_mapping,
                        "evaluation_time_s": round((time.time() - evaluation_start), 2),
                        "cumulative_time_s": round(cumulative_time, 2),
                        "is_f1_improvement": is_improvement,
                        "improvement_reason": improvement_reason,
                        "best_f1_so_far": best_accuracy_so_far,
                        "success": True,
                    }
                    metrics.config_evaluations.append(evaluation_record)

                    # Incremental JSON save after each normal evaluation
                    self._save_incremental_progress(
                        evaluated_configs,
                        metrics,
                        target_brand or "unknown",
                        "strategy_1",
                        dry_run,
                    )

                    if (
                        evaluated_config.f1_score
                        and evaluated_config.f1_score > metrics.best_accuracy
                    ):
                        metrics.best_accuracy = evaluated_config.f1_score
                        metrics.best_config_index = i

                if budget and metrics.total_configurations_tried >= budget:
                    break

            except Exception as e:
                logger.warning(f"Config evaluation failed for {brand}: {e}")
                # Record failed evaluation
                evaluation_record = {
                    "config_index": i,
                    "pipeline_type": config.pipeline_type,
                    "brand": brand,
                    "similarity_score": sim_score,
                    "components": config.components,
                    "accuracy": None,
                    "latency_ms": None,
                    "cost_usd": None,
                    "evaluation_time_ms": (time.time() - evaluation_start) * 1000,
                    "success": False,
                    "error": str(e),
                    "dry_run": dry_run,
                }
                metrics.config_evaluations.append(evaluation_record)
                continue

        if dry_run:
            # For dry run, sort by similarity score (highest first)
            evaluated_configs.sort(key=lambda x: -(x.similarity_score or 0))
        else:
            evaluated_configs.sort(
                key=lambda x: (
                    -(x.f1_score or 0),  # Primary: F1-score (higher is better)
                    x.latency_s or float("inf"),  # Secondary: latency (lower is better)
                    x.avg_cost_usd_per_workflow
                    or float("inf"),  # Tertiary: cost (lower is better)
                )
            )
        return evaluated_configs, metrics

    def _evaluate_configuration(
        self,
        config: AgentConfig,
        test_set: List[str],
        ground_truth_data: Optional[List[Dict]] = None,
    ) -> AgentConfig:
        """Evaluate a single configuration - updated to use modern component interfaces"""

        start_time = time.time()

        logger.info(
            f"🔬 EVALUATING CONFIG: {config.pipeline_type} pipeline for {config.brand}"
        )
        logger.info(f"   Components: {config.components}")

        # Ensure modern component interfaces are used
        config = self._ensure_modern_component_interfaces(config)

        # Create pipeline
        pipeline = self._create_pipeline(config)
        config.workflow_vertex_mapping = self._create_workflow_vertex_mapping(config)

        logger.info(f"   Workflow mapping: {config.workflow_vertex_mapping}")

        # Run tests with individual comparisons and cumulative metrics tracking
        results = []
        individual_latencies = []
        individual_costs = []

        # Initialize cumulative metrics counters (for final calculation)
        cumulative_intent_correct = 0
        cumulative_all_predicted_products = (
            []
        )  # All retrieved products across all tests
        cumulative_all_gt_products = []  # All ground truth products across all tests

        logger.info(f"   Running {len(test_set)} test cases...")

        for i, test_input in enumerate(test_set):
            try:
                # Clear test case start logging
                logger.info(
                    f"   🧪 TEST CASE {i+1}/{len(test_set)}: Starting evaluation"
                )
                logger.info(
                    f"       Input: '{test_input[:100]}{'...' if len(test_input) > 100 else ''}'"
                )

                test_start = time.time()
                result = pipeline.run(test_input)
                test_end = time.time()

                # Record actual execution time
                execution_time_s = test_end - test_start
                individual_latencies.append(execution_time_s)

                # Extract result details
                intent = result.get("intent", "None")
                entities = result.get("named_entities", [])
                retrieved_products = result.get("retrieved_products", [])

                logger.info(f"       ⚡ Execution time: {execution_time_s:.3f}s")
                logger.info(f"       🎯 Intent: {intent}")
                logger.info(
                    f"       🏷️  Entities: {len(entities)} extracted: {entities[:3]}{'...' if len(entities) > 3 else ''}"
                )
                logger.info(f"       📦 Products: {len(retrieved_products)} retrieved")
                if retrieved_products:
                    product_names = [
                        self._extract_product_name(p) for p in retrieved_products[:3]
                    ]
                    logger.info(f"       🔝 Top products: {product_names}")

                results.append(result)

                # Individual test case comparison with ground truth
                if ground_truth_data and i < len(ground_truth_data):
                    gt = ground_truth_data[i]
                    test_metrics = self._compare_individual_test_result(
                        result, gt, config, i + 1
                    )

                    # Update cumulative counters for final metrics calculation
                    if test_metrics["intent_correct"]:
                        cumulative_intent_correct += 1

                    # Accumulate all products for cumulative precision/recall calculation
                    cumulative_all_predicted_products.extend(
                        test_metrics["predicted_products"]
                    )
                    cumulative_all_gt_products.extend(test_metrics["gt_products"])

                    # Show progressive metrics every 3 tests or at the end
                    if (i + 1) % 3 == 0 or i == len(test_set) - 1:
                        intent_acc = (
                            cumulative_intent_correct / (i + 1) if (i + 1) > 0 else 0.0
                        )

                        # Calculate cumulative precision/recall so far
                        if (
                            cumulative_all_predicted_products
                            and cumulative_all_gt_products
                        ):
                            predicted_set = set(cumulative_all_predicted_products)
                            gt_set = set(cumulative_all_gt_products)

                            true_positives = len(predicted_set & gt_set)
                            cumulative_precision = (
                                true_positives / len(predicted_set)
                                if predicted_set
                                else 0.0
                            )
                            cumulative_recall = (
                                true_positives / len(gt_set) if gt_set else 0.0
                            )
                            cumulative_f1 = (
                                2
                                * cumulative_precision
                                * cumulative_recall
                                / (cumulative_precision + cumulative_recall)
                                if (cumulative_precision + cumulative_recall) > 0
                                else 0.0
                            )
                        else:
                            cumulative_precision = cumulative_recall = cumulative_f1 = (
                                0.0
                            )

                        logger.info(f"       📊 CUMULATIVE METRICS after {i+1} tests:")
                        logger.info(
                            f"           Intent Accuracy: {intent_acc:.3f} ({cumulative_intent_correct}/{i+1})"
                        )
                        logger.info(
                            f"           Total Products: Retrieved={len(cumulative_all_predicted_products)}, GroundTruth={len(cumulative_all_gt_products)}"
                        )
                        logger.info(
                            f"           Cumulative P={cumulative_precision:.3f}, R={cumulative_recall:.3f}, F1={cumulative_f1:.3f}"
                        )

                # Calculate cost per workflow run (simplified model)
                base_cost = 0.001  # Base cost per workflow
                complexity_cost = len(result.get("retrieved_products", [])) * 0.0001
                individual_costs.append(base_cost + complexity_cost)

                logger.info(f"   ✅ TEST CASE {i+1} completed successfully")

            except Exception as e:
                logger.warning(f"   ❌ TEST CASE {i+1} failed: {e}")
                continue

        # Calculate comprehensive final metrics
        logger.info(
            f"   🧮 CALCULATING FINAL METRICS for all {len(results)} test results..."
        )
        self._calculate_metrics(results, ground_truth_data, config)

        # Latency metrics (all in seconds, 2 decimal places)
        if individual_latencies:
            config.latency_s = round(
                sum(individual_latencies) / len(individual_latencies), 2
            )
            config.total_latency_s = round(sum(individual_latencies), 2)
        else:
            config.latency_s = 0.0
            config.total_latency_s = 0.0

        # Cost metrics
        if individual_costs:
            config.avg_cost_usd_per_workflow = round(
                sum(individual_costs) / len(individual_costs), 4
            )
            config.total_cost_usd = round(sum(individual_costs), 4)
        else:
            config.avg_cost_usd_per_workflow = 0.0
            config.total_cost_usd = 0.0

        # Log final calculated metrics
        logger.info(f"   📊 FINAL METRICS:")
        logger.info(
            f"      Precision: {config.precision:.3f}, Recall: {config.recall:.3f}, F1: {config.f1_score:.3f}"
        )
        logger.info(f"      Intent Accuracy: {config.intent_accuracy:.3f}")
        logger.info(
            f"      Latency: {config.latency_s:.2f}s, Cost: ${config.avg_cost_usd_per_workflow:.4f}"
        )
        if hasattr(config, "component_metrics") and config.component_metrics:
            for comp_type, metrics in config.component_metrics.items():
                logger.info(f"      {comp_type}: {metrics}")

        return config

    def _calculate_metrics(
        self,
        results: List[Dict],
        ground_truth_data: Optional[List[Dict]],
        config: AgentConfig,
    ) -> None:
        """
        Calculate comprehensive metrics at both component and workflow levels.

        Component-level metrics:
        - Intent classifier: accuracy (predicted vs ground truth intent)
        - NER: average entities extracted per input
        - Retriever: avg products retrieved + precision/recall vs ground truth

        Workflow-level metrics:
        - Final pipeline output precision, recall, F1-score vs ground truth
        - Exact match ratio, Jaccard similarity
        """
        logger.info(
            f"   🧮 CALCULATING FINAL METRICS: {len(results)} results vs {len(ground_truth_data or [])} ground truth"
        )
        logger.info(
            f"   📊 Using CUMULATIVE approach: all predictions vs all ground truth combined"
        )

        if not results or not ground_truth_data:
            # Set fallback values for workflow metrics
            success_rate = len(results) / max(len(ground_truth_data or []), 1)
            config.precision = success_rate
            config.recall = success_rate
            config.f1_score = success_rate
            config.exact_match_ratio = success_rate
            config.jaccard_similarity = success_rate
            config.intent_accuracy = 0.0
            config.total_test_cases = len(ground_truth_data or [])

            # Set fallback component metrics
            config.component_metrics = {
                "intent_classifier": {"accuracy": 0.0},
                "ner": {"avg_entities_extracted": 0.0},
                "retriever": {
                    "avg_products_retrieved": 0.0,
                    "precision": 0.0,
                    "recall": 0.0,
                    "f1_score": 0.0,
                    "exact_match_ratio": 0.0,
                    "jaccard_similarity": 0.0,
                },
            }
            return

        total = min(len(results), len(ground_truth_data))
        config.total_test_cases = total

        # Initialize counters for workflow metrics
        intent_correct = 0
        all_predicted_products = []
        all_gt_products = []
        exact_matches = 0
        precision_scores = []
        recall_scores = []
        jaccard_scores = []

        # Initialize counters for component metrics
        total_entities_extracted = 0
        total_products_retrieved = 0
        retriever_precision_scores = []
        retriever_recall_scores = []
        retriever_jaccard_scores = []
        retriever_exact_matches = 0

        # Get the intent classifier component ID for correct mapping
        intent_classifier_role = self.component_mapping.get_role_for_capability(
            "intent_classifier"
        )
        intent_classifier_id = config.components.get(intent_classifier_role)

        for i in range(total):
            result = results[i]
            gt = ground_truth_data[i]

            # Component-level: Intent classifier accuracy
            if intent_classifier_id:
                predicted_intent = self._map_intent_id_to_label(
                    result.get("intent"), intent_classifier_id
                )
                gt_intent = gt.get("intent")

                # Debug logging for intent comparison
                if i == 0:  # Only log for first test case to avoid spam
                    logger.info(
                        f"Intent comparison: predicted='{predicted_intent}' vs ground_truth='{gt_intent}'"
                    )

                # Exact intent matching only
                if predicted_intent and gt_intent:
                    if predicted_intent == gt_intent:
                        intent_correct += 1

            # Component-level: NER entities count
            extracted_entities = result.get("named_entities", [])
            total_entities_extracted += len(extracted_entities)

            # Component-level: Retriever metrics
            retrieved_products = result.get("retrieved_products", [])
            total_products_retrieved += len(retrieved_products)

            # Retriever output vs ground truth (component-level)
            retriever_predicted_products = [
                self._extract_product_name(p).strip().lower()
                for p in retrieved_products
            ]
            gt_products = [item.strip().lower() for item in gt.get("items", [])]

            # Debug logging to identify the mismatch
            if i == 0:  # Only log for first test case to avoid spam
                logger.info(f"Retrieved products: {retriever_predicted_products}")
                logger.info(f"Ground truth products: {gt_products}")

            if retriever_predicted_products and gt_products:
                # Exact matching only for retriever products
                retriever_predicted_set = set(retriever_predicted_products)
                gt_set = set(gt_products)
                retriever_intersection = retriever_predicted_set.intersection(gt_set)
                retriever_exact_matches += len(retriever_intersection)

                # Per-query retriever metrics
                retriever_precision = (
                    len(retriever_intersection) / len(retriever_predicted_set)
                    if retriever_predicted_set
                    else 0.0
                )
                retriever_recall = (
                    len(retriever_intersection) / len(gt_set) if gt_set else 0.0
                )

                retriever_precision_scores.append(retriever_precision)
                retriever_recall_scores.append(retriever_recall)

                # Retriever Jaccard similarity
                retriever_union = retriever_predicted_set.union(gt_set)
                retriever_jaccard = (
                    len(retriever_intersection) / len(retriever_union)
                    if retriever_union
                    else 0.0
                )
                retriever_jaccard_scores.append(retriever_jaccard)

            # Workflow-level: Final pipeline output metrics (top 5 products)
            workflow_predicted_products = [
                self._extract_product_name(p).strip().lower()
                for p in retrieved_products[:5]  # Top 5 for workflow evaluation
            ]

            # Store for overall workflow metrics
            all_predicted_products.extend(workflow_predicted_products)
            all_gt_products.extend(gt_products)

            if workflow_predicted_products and gt_products:
                # Exact matching only for workflow products
                workflow_predicted_set = set(workflow_predicted_products)
                gt_set = set(gt_products)
                workflow_intersection = workflow_predicted_set.intersection(gt_set)
                exact_matches += len(workflow_intersection)

                # Per-query workflow metrics
                workflow_precision = (
                    len(workflow_intersection) / len(workflow_predicted_set)
                    if workflow_predicted_set
                    else 0.0
                )
                workflow_recall = (
                    len(workflow_intersection) / len(gt_set) if gt_set else 0.0
                )

                precision_scores.append(workflow_precision)
                recall_scores.append(workflow_recall)

                # Workflow Jaccard similarity
                workflow_union = workflow_predicted_set.union(gt_set)
                workflow_jaccard = (
                    len(workflow_intersection) / len(workflow_union)
                    if workflow_union
                    else 0.0
                )
                jaccard_scores.append(workflow_jaccard)

        # Calculate component-level metrics
        intent_classifier_accuracy = (
            round(intent_correct / total, 3) if total > 0 else 0.0
        )
        avg_entities_extracted = (
            round(total_entities_extracted / total, 2) if total > 0 else 0.0
        )
        avg_products_retrieved = (
            round(total_products_retrieved / total, 2) if total > 0 else 0.0
        )

        # Retriever component metrics
        retriever_precision = (
            round(sum(retriever_precision_scores) / len(retriever_precision_scores), 3)
            if retriever_precision_scores
            else 0.0
        )
        retriever_recall = (
            round(sum(retriever_recall_scores) / len(retriever_recall_scores), 3)
            if retriever_recall_scores
            else 0.0
        )

        # Retriever F1-score
        if retriever_precision + retriever_recall > 0:
            retriever_f1_score = round(
                2
                * (retriever_precision * retriever_recall)
                / (retriever_precision + retriever_recall),
                3,
            )
        else:
            retriever_f1_score = 0.0

        retriever_jaccard_similarity = (
            round(sum(retriever_jaccard_scores) / len(retriever_jaccard_scores), 3)
            if retriever_jaccard_scores
            else 0.0
        )

        # Retriever exact match ratio
        total_retriever_gt_products = len(all_gt_products)
        retriever_exact_match_ratio = (
            round(retriever_exact_matches / total_retriever_gt_products, 3)
            if total_retriever_gt_products > 0
            else 0.0
        )

        # Store component-level metrics
        config.component_metrics = {
            "intent_classifier": {"accuracy": intent_classifier_accuracy},
            "ner": {"avg_entities_extracted": avg_entities_extracted},
            "retriever": {
                "avg_products_retrieved": avg_products_retrieved,
                "precision": retriever_precision,
                "recall": retriever_recall,
                "f1_score": retriever_f1_score,
                "exact_match_ratio": retriever_exact_match_ratio,
                "jaccard_similarity": retriever_jaccard_similarity,
            },
        }

        # Calculate workflow-level metrics (keep existing logic)
        config.intent_accuracy = (
            intent_classifier_accuracy  # Keep for backward compatibility
        )

        # Workflow product recommendation metrics (CUMULATIVE approach)
        if all_predicted_products and all_gt_products:
            # Convert to sets for proper IR evaluation (removes duplicates)
            all_predicted_set = set(all_predicted_products)
            all_gt_set = set(all_gt_products)

            # Calculate cumulative precision/recall
            true_positives = len(all_predicted_set & all_gt_set)
            config.precision = (
                round(true_positives / len(all_predicted_set), 3)
                if all_predicted_set
                else 0.0
            )
            config.recall = (
                round(true_positives / len(all_gt_set), 3) if all_gt_set else 0.0
            )

            # Log the cumulative calculation for transparency
            logger.info(f"   📊 CUMULATIVE CALCULATION:")
            logger.info(
                f"      All Retrieved Products: {len(all_predicted_products)} items → {len(all_predicted_set)} unique"
            )
            logger.info(
                f"      All Ground Truth Products: {len(all_gt_products)} items → {len(all_gt_set)} unique"
            )
            logger.info(
                f"      True Positives (intersection): {true_positives} products"
            )
            logger.info(
                f"      Precision = {true_positives}/{len(all_predicted_set)} = {config.precision:.3f}"
            )
            logger.info(
                f"      Recall = {true_positives}/{len(all_gt_set)} = {config.recall:.3f}"
            )
        else:
            config.precision = 0.0
            config.recall = 0.0
            logger.info(f"   📊 CUMULATIVE CALCULATION: No products to evaluate")

        # Workflow F1-score from cumulative precision/recall
        if config.precision + config.recall > 0:
            config.f1_score = round(
                2
                * (config.precision * config.recall)
                / (config.precision + config.recall),
                3,
            )
            logger.info(f"      F1-Score = 2*P*R/(P+R) = {config.f1_score:.3f}")
        else:
            config.f1_score = 0.0

        config.jaccard_similarity = (
            round(sum(jaccard_scores) / len(jaccard_scores), 3)
            if jaccard_scores
            else 0.0
        )

        # Workflow exact match ratio (cumulative across all products)
        total_gt_products = len(all_gt_products)
        config.exact_match_ratio = (
            round(exact_matches / total_gt_products, 3)
            if total_gt_products > 0
            else 0.0
        )
        logger.info(
            f"      Exact Match Ratio = {exact_matches}/{total_gt_products} = {config.exact_match_ratio:.3f}"
        )

    def _compare_individual_test_result(
        self, result: Dict, ground_truth: Dict, config: AgentConfig, test_num: int
    ) -> Dict:
        """Compare individual test result with ground truth and return metrics"""

        # Get the intent classifier component ID for correct mapping
        intent_classifier_role = self.component_mapping.get_role_for_capability(
            "intent_classifier"
        )
        intent_classifier_id = config.components.get(intent_classifier_role)

        # Intent comparison
        predicted_intent = self._map_intent_id_to_label(
            result.get("intent"), intent_classifier_id
        )
        gt_intent = ground_truth.get("intent")
        intent_correct = (
            predicted_intent == gt_intent if predicted_intent and gt_intent else False
        )

        # Product comparison
        retrieved_products = result.get("retrieved_products", [])
        predicted_product_names = [
            self._extract_product_name(p).strip().lower() for p in retrieved_products
        ]
        gt_product_names = [
            item.strip().lower() for item in ground_truth.get("items", [])
        ]

        # Calculate precision, recall, F1 for this test
        precision = None
        recall = None
        f1 = None

        if predicted_product_names and gt_product_names:
            predicted_set = set(predicted_product_names)
            gt_set = set(gt_product_names)

            true_positives = len(predicted_set & gt_set)
            precision = true_positives / len(predicted_set) if predicted_set else 0.0
            recall = true_positives / len(gt_set) if gt_set else 0.0
            f1 = (
                (2 * precision * recall) / (precision + recall)
                if (precision + recall) > 0
                else 0.0
            )

        # Log individual comparison results
        logger.info(f"       🔍 GROUND TRUTH COMPARISON:")
        logger.info(
            f"           Intent: predicted='{predicted_intent}' vs gt='{gt_intent}' ({'✅' if intent_correct else '❌'})"
        )
        logger.info(
            f"           Products: predicted={predicted_product_names[:3]}{'...' if len(predicted_product_names) > 3 else ''}"
        )
        logger.info(
            f"           Products: ground_truth={gt_product_names[:3]}{'...' if len(gt_product_names) > 3 else ''}"
        )
        if precision is not None:
            logger.info(
                f"           Metrics: P={precision:.3f}, R={recall:.3f}, F1={f1:.3f}"
            )

        return {
            "intent_correct": intent_correct,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "predicted_intent": predicted_intent,
            "gt_intent": gt_intent,
            "predicted_products": predicted_product_names,
            "gt_products": gt_product_names,
        }

    def _create_pipeline(self, config: AgentConfig):
        """Create pipeline based on configuration"""
        if config.pipeline_type == "manual":
            return ManualPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
                keyword=config.brand or "gap",
                components_config=config.components,  # Pass the actual component configuration
            )
        elif config.pipeline_type == "random":
            return RandomPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
            )
        elif config.pipeline_type == "heuristics":
            return NaiveHeuristicsPipeline(
                registry=self.registry,
                component_capabilities_needed=self.component_mapping.required_capabilities,
                heuristic_rules=self.default_heuristic_rules,
                fallback_keyword="gap",
            )
        else:
            raise ValueError(f"Unknown pipeline type: {config.pipeline_type}")

    def _group_components_by_capability(
        self,
        exclude_target_brand_components: bool = True,
        target_brand: Optional[str] = None,
    ) -> Dict[str, List[str]]:
        """Group components by capability with optional brand filtering"""
        components_by_capability = {}
        for capability in self.component_mapping.required_capabilities:
            available_components = []
            for comp in self.registry.components:
                if capability not in comp.capabilities:
                    continue

                # Filter out target brand components if requested
                if (
                    exclude_target_brand_components
                    and target_brand
                    and hasattr(comp, "brand")
                    and comp.brand == target_brand
                ):
                    continue

                available_components.append(comp.id)

            components_by_capability[capability] = available_components
        return components_by_capability

    def _generate_all_configurations(
        self, components_by_capability: Dict[str, List[str]]
    ) -> List[AgentConfig]:
        """Generate all possible component combinations"""
        configurations = []
        # When components are pre-decided, only manual pipeline makes sense
        # Random and heuristics pipelines ignore the specific component IDs
        pipeline_types = ["manual"]

        # Create ordered list of capabilities and their components
        capabilities = self.component_mapping.required_capabilities
        capability_components = [components_by_capability[cap] for cap in capabilities]

        for combo in itertools.product(*capability_components):
            # Build components dictionary mapping roles to component IDs
            components_dict = {}
            component_ids = []
            for i, capability in enumerate(capabilities):
                role = self.component_mapping.get_role_for_capability(capability)
                component_id = combo[i]
                components_dict[role] = component_id
                component_ids.append(component_id)

            # Use target brand instead of extracting from components
            target_brand = getattr(self, "_target_brand", "gap")  # Default fallback

            for pipeline_type in pipeline_types:
                config = AgentConfig(
                    pipeline_type=pipeline_type,
                    brand=target_brand,
                    components=components_dict,
                    search_strategy="strategy_0",
                )
                configurations.append(config)

        return configurations

    def _get_existing_brand_configurations(self) -> Dict[str, Dict[str, Any]]:
        """Get existing brand configurations for similarity comparison"""
        return {
            "gucci": {
                "task_prompt": "Luxury fashion assistant for high-end designer goods",
                "test_set": ["luxury handbag", "designer collection", "VIP shopping"],
                "brand": "gucci",
            },
            "patagonia": {
                "task_prompt": "Sustainable outdoor gear and environmental fashion assistant",
                "test_set": [
                    "eco-friendly gear",
                    "sustainable clothing",
                    "recycled materials",
                ],
                "brand": "patagonia",
            },
            "gap": {
                "task_prompt": "Casual everyday clothing and basics assistant",
                "test_set": [
                    "basic wardrobe",
                    "casual clothes",
                    "affordable family clothing",
                ],
                "brand": "gap",
            },
            "zara": {
                "task_prompt": "Trendy fast fashion and contemporary style assistant",
                "test_set": ["fashion trends", "stylish contemporary", "latest trends"],
                "brand": "zara",
            },
        }

    def _create_config_from_brand(
        self, brand: str, similarity_score: float
    ) -> AgentConfig:
        """Create configuration based on existing brand with modern strategy-based retriever support"""
        components_dict = {}
        for capability in self.component_mapping.required_capabilities:
            role = self.component_mapping.get_role_for_capability(capability)

            # Special handling for retrieval capability - use strategy cards
            if capability == "retrieval":
                # Look for strategy-based retrievers (S1-S4) first
                strategy_components = [
                    c.id
                    for c in self.registry.components
                    if capability in c.capabilities
                    and c.id.startswith("s")
                    and "retriever" in c.id
                ]

                if strategy_components:
                    # Default to S4 (hybrid) as it performed best in notebook tests
                    preferred_strategy = "s4_retriever"
                    selected_component = next(
                        (
                            comp_id
                            for comp_id in strategy_components
                            if comp_id == preferred_strategy
                        ),
                        strategy_components[0],  # Fallback to first strategy component
                    )
                    components_dict[role] = selected_component
                else:
                    # Fallback to legacy brand-specific logic
                    matching = [
                        c.id
                        for c in self.registry.components
                        if capability in c.capabilities and brand in c.id
                    ]
                    components_dict[role] = matching[0] if matching else None
            else:
                # For non-retrieval capabilities, use original brand-specific logic
                matching = [
                    c.id
                    for c in self.registry.components
                    if capability in c.capabilities and brand in c.id
                ]
                components_dict[role] = matching[0] if matching else None

        return AgentConfig(
            pipeline_type="manual",
            brand=brand,
            components=components_dict,
            search_strategy="strategy_1",
            similarity_score=round(similarity_score, 2),
        )

    def _satisfies_constraints(
        self, config: AgentConfig, constraints: Optional[Dict[str, Any]]
    ) -> bool:
        """Check if configuration satisfies constraints"""
        if not constraints:
            return True

        # Check latency constraint (convert seconds to milliseconds)
        if (
            constraints.get("max_latency_ms")
            and config.latency_s
            and (config.latency_s * 1000) > constraints["max_latency_ms"]
        ):
            return False

        # Check cost constraint
        if (
            constraints.get("max_cost_per_run_usd")
            and config.avg_cost_usd_per_workflow
            and config.avg_cost_usd_per_workflow > constraints["max_cost_per_run_usd"]
        ):
            return False

        # Check F1-score constraint
        if (
            constraints.get("min_f1_score")
            and config.f1_score
            and config.f1_score < constraints["min_f1_score"]
        ):
            return False

        return True

    def _create_workflow_vertex_mapping(self, config: AgentConfig) -> Dict[str, str]:
        """Create workflow vertex mapping"""
        vertex_mapping = {}

        for i, (role, comp_id) in enumerate(config.components.items()):
            if comp_id:
                vertex_id = f"component_{i}_{comp_id}"
                vertex_mapping[vertex_id] = comp_id

        return vertex_mapping

    def _calculate_total_combinations(
        self, components_by_capability: Dict[str, List[str]]
    ) -> int:
        """Calculate total possible combinations from components by capability"""
        if not components_by_capability:
            return 0

        total = 1
        for capability, components in components_by_capability.items():
            total *= len(components)

        return total

    # Helper methods (simplified)
    def _map_intent_id_to_label(self, intent_id, component_id: str):
        """Convert intent ID to label using the correct component mapping"""
        return self.component_mapping.intent_mapper.get_intent_label(
            component_id, intent_id
        )

    def _extract_brand_from_components(self, component_ids: List[str]) -> Optional[str]:
        """Extract brand from component IDs"""
        brands = ["gucci", "patagonia", "zara", "gap"]
        for comp_id in component_ids:
            if comp_id:
                for brand in brands:
                    if brand in comp_id:
                        return brand
        return "gap"

    def _extract_product_name(self, product) -> str:
        """Extract product name from various formats (compatible with notebook ProductRetriever output)"""
        if isinstance(product, tuple) and len(product) >= 2:
            # ProductRetriever returns List[Tuple[Product, float]] format
            product_dict = product[0]
            if isinstance(product_dict, dict):
                return product_dict.get(
                    "Name", product_dict.get("name", str(product_dict))
                )
        elif isinstance(product, dict):
            return product.get("Name", product.get("name", str(product)))
        return str(product).strip()

    def _product_similarity(self, pred: str, gt: str) -> float:
        """Simple product similarity calculation"""
        pred_lower = pred.lower().strip()
        gt_lower = gt.lower().strip()

        if pred_lower == gt_lower:
            return 1.0
        if gt_lower in pred_lower or pred_lower in gt_lower:
            return 0.8

        pred_words = set(pred_lower.split())
        gt_words = set(gt_lower.split())

        if not pred_words or not gt_words:
            return 0.0

        intersection = pred_words.intersection(gt_words)
        union = pred_words.union(gt_words)

        return len(intersection) / len(union) if union else 0.0

    def _simple_text_features(self, text: str) -> np.ndarray:
        """Simple text features when transformers not available"""
        text_lower = text.lower()
        return np.array(
            [
                len(text),
                len(text.split()),
                text_lower.count("luxury"),
                text_lower.count("casual"),
                text_lower.count("fashion"),
                text_lower.count("sustainable"),
                text_lower.count("trendy"),
                text_lower.count("basic"),
            ],
            dtype=float,
        )

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Simple cosine similarity"""
        norm1, norm2 = np.linalg.norm(vec1), np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(vec1, vec2) / (norm1 * norm2)

    def _get_config_signature(self, config: AgentConfig) -> str:
        """Generate unique signature for configuration to detect duplicates"""
        # Sort components by role name for consistent signatures
        components_str = "|".join(
            f"{role}:{comp_id}" for role, comp_id in sorted(config.components.items())
        )
        return f"{config.pipeline_type}|{config.brand}|{components_str}"

    def _analyze_improvement(
        self,
        current_config: AgentConfig,
        previous_configs: List[AgentConfig],
        previous_best_accuracy: float,
    ) -> str:
        """Analyze what changed to cause an F1-score improvement"""
        if not previous_configs:
            return f"First config: {current_config.f1_score:.3f} F1-score"

        # Find the most recent config for comparison
        last_config = previous_configs[-1] if previous_configs else None
        if not last_config:
            return f"Initial improvement: F1 {current_config.f1_score:.3f}"

        # Find what components changed
        changes = []
        for role, current_comp in current_config.components.items():
            last_comp = last_config.components.get(role)
            if current_comp != last_comp:
                # Extract component type for cleaner display
                current_type = self._extract_component_type(current_comp)
                changes.append(f"{role}→{current_type}")

        if changes:
            improvement = (current_config.f1_score or 0) - previous_best_accuracy
            return f"+{improvement:.3f}: {', '.join(changes[:2])}"  # Limit to 2 changes for readability
        else:
            return f"+{(current_config.f1_score or 0) - previous_best_accuracy:.3f}: same config"

    def _extract_component_type(self, component_id: str) -> str:
        """Extract component type/brand from component ID for display"""
        if not component_id:
            return "none"

        # Extract brand and model type
        parts = component_id.replace("_", " ").split()
        if len(parts) >= 2:
            return f"{parts[0]}"  # Just return brand
        return component_id[:8]  # Truncate long names

    def _get_optimal_ner_variant(self, brand: str) -> str:
        """Get optimal NER variant for brand using notebook findings"""
        return self.ner_variant_mapping.get(brand.lower(), "generic")

    def _get_default_retriever_strategy(self, brand: str) -> str:
        """Get default retriever strategy for brand based on notebook patterns"""
        # All brands default to S4 (hybrid) as it performed best in notebook tests
        return "s4"

    def _ensure_modern_component_interfaces(self, config: AgentConfig) -> AgentConfig:
        """Ensure components use modern interfaces matching notebook patterns"""
        # Update retriever strategy if not specified
        if hasattr(config, "components") and "retriever" in config.components:
            retriever_id = config.components["retriever"]
            if retriever_id and not hasattr(config, "retriever_strategy"):
                # Set default strategy to S4 (hybrid) as notebook shows best performance
                config.retriever_strategy = self._get_default_retriever_strategy(
                    config.brand or "gap"
                )

        # Update NER variant if not specified
        if hasattr(config, "components") and "ner" in config.components:
            ner_id = config.components["ner"]
            if ner_id and not hasattr(config, "ner_variant"):
                config.ner_variant = self._get_optimal_ner_variant(
                    config.brand or "gap"
                )

        return config

    def _save_incremental_progress(
        self,
        evaluated_configs: List[AgentConfig],
        metrics,
        brand: str,
        strategy: str,
        dry_run: bool = False,
    ):
        """Save incremental progress to JSON file for real-time monitoring"""
        try:
            import json
            import time

            # Generate filename similar to final output
            filename = f"config_{brand}_{strategy}{'_dry_run' if dry_run else ''}_progress.json"

            # Get best config so far (latest evaluated)
            best_config = evaluated_configs[-1] if evaluated_configs else None

            # Create progress data structure similar to final output
            progress_data = {
                "metadata": {
                    "target_brand": brand,
                    "search_strategy": strategy,
                    "timestamp": time.time(),
                    "search_duration_seconds": getattr(
                        metrics, "search_duration_seconds", 0
                    ),
                    "total_configurations_tried": metrics.total_configurations_tried,
                    "total_possible_combinations": getattr(
                        metrics, "total_possible_combinations", None
                    ),
                    "duplicate_configs_skipped": getattr(
                        metrics, "duplicate_configs_skipped", 0
                    ),
                    "progress_percent": None,  # Will be calculated by monitoring script
                    "last_update": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "IN_PROGRESS",
                },
                "current_best": {
                    "f1_score": (
                        best_config.f1_score
                        if best_config and hasattr(best_config, "f1_score")
                        else None
                    ),
                    "precision": (
                        best_config.precision
                        if best_config and hasattr(best_config, "precision")
                        else None
                    ),
                    "recall": (
                        best_config.recall
                        if best_config and hasattr(best_config, "recall")
                        else None
                    ),
                    "brand": best_config.brand if best_config else None,
                    "pipeline_type": best_config.pipeline_type if best_config else None,
                    "components": best_config.components if best_config else None,
                    "latency_s": (
                        best_config.latency_s
                        if best_config and hasattr(best_config, "latency_s")
                        else None
                    ),
                    "cost_usd": (
                        best_config.avg_cost_usd_per_workflow
                        if best_config
                        and hasattr(best_config, "avg_cost_usd_per_workflow")
                        else None
                    ),
                },
                "configurations_evaluated": len(evaluated_configs),
                "trajectory": metrics.config_evaluations[
                    -10:
                ],  # Last 10 evaluations for monitoring
                "recent_improvements": [
                    eval_record
                    for eval_record in metrics.config_evaluations[-5:]
                    if eval_record.get("is_f1_improvement", False)
                ],
            }

            # Write to file
            with open(filename, "w") as f:
                json.dump(progress_data, f, indent=2, default=str)

        except Exception as e:
            # Don't let incremental saving break the main process
            logger.warning(f"Incremental progress save failed: {e}")


def search_agent_config(
    task_prompt: str,
    test_set: List[str],
    registry: Registry,
    component_mapping: ComponentMapping,
    search_strategy: str = "strategy_0",
    budget: Optional[int] = None,
    constraints: Optional[Dict[str, Any]] = None,
    ground_truth_data: Optional[List[Dict]] = None,
    dry_run: bool = False,
    exclude_target_brand_components: bool = True,
    target_brand: Optional[str] = None,
    **kwargs,
) -> Tuple[List[AgentConfig], SearchMetrics]:
    """Main search function for finding optimal agent configurations"""
    searcher = AgentConfigSearcher(registry, component_mapping)
    return searcher.search_agent_config(
        task_prompt=task_prompt,
        test_set=test_set,
        registry=registry,
        search_strategy=search_strategy,
        budget=budget,
        constraints=constraints,
        ground_truth_data=ground_truth_data,
        dry_run=dry_run,
        exclude_target_brand_components=exclude_target_brand_components,
        target_brand=target_brand,
        **kwargs,
    )
