"""
LLM integration for analyzing component metrics and generating insights.
"""

import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class DummyLLMProcessor:
    """Dummy LLM processor for testing purposes."""

    def __init__(self):
        self.call_count = 0

    def __call__(
        self, component_events: Dict[str, List[Dict]]
    ) -> Dict[str, Dict[str, Any]]:
        """Process component events and return mock insights with incremental updates."""
        self.call_count += 1

        logger.info(
            f"Dummy LLM processing {len(component_events)} components (call #{self.call_count})"
        )

        summaries = {}

        # Separate events from existing fields
        events_data = {}
        existing_fields_data = {}

        for key, value in component_events.items():
            if key.endswith("_existing_fields"):
                # Extract component_id from key (remove "_existing_fields" suffix)
                component_id = key[:-16]  # len("_existing_fields") = 16
                existing_fields_data[component_id] = value
            else:
                events_data[key] = value

        for component_id, events in events_data.items():
            # Get existing dynamic fields for incremental update
            existing_fields = existing_fields_data.get(component_id, {})

            # Analyze events to generate mock insights
            start_events = [e for e in events if e["event_type"] == "start"]
            end_events = [e for e in events if e["event_type"] == "end"]
            error_events = [e for e in events if e["event_type"] == "error"]

            # Calculate basic metrics
            durations = [
                e.get("duration_ms", 0) for e in end_events if e.get("duration_ms")
            ]
            avg_latency = sum(durations) / len(durations) if durations else 0

            # Generate mock summary with incremental updates
            summary = self._generate_component_summary_incremental(
                component_id,
                start_events,
                end_events,
                error_events,
                avg_latency,
                existing_fields,
            )

            summaries[component_id] = summary

        logger.info(f"Generated summaries for {len(summaries)} components")
        return summaries

    def _generate_component_summary(
        self,
        component_id: str,
        start_events: List[Dict],
        end_events: List[Dict],
        error_events: List[Dict],
        avg_latency: float,
    ) -> Dict[str, Any]:
        """Generate a mock summary for a specific component that matches the new LLM format."""

        # Calculate basic metrics for mock data
        error_rate = len(error_events) / max(len(start_events), 1)
        success_rate = 1.0 - error_rate

        # Extract input/output data for mock semantic features
        input_methods = self._extract_method_patterns(start_events)

        # Generate mock data that matches the new LLM expected format
        summary = {
            "semantic_features": {
                "domain_vocabulary": [f"{component_id}_term", "processing", "data"],
                "repeated_terms": (
                    input_methods[:3] if input_methods else ["__call__", "process"]
                ),
                "entity_types": ["input_data", "output_data", "metadata"],
                "concept_patterns": ["data_processing", "component_execution"],
                "linguistic_markers": ["function_call", "method_invocation"],
                "semantic_clusters": ["core_functionality", "data_transformation"],
                "distinctive_phrases": [
                    f"{component_id}_processing",
                    "component_execution",
                ],
                "content_signatures": [f"{component_id}_signature", "mock_component"],
            },
            "quantitative_metrics": {
                "input_size_stats": {
                    "avg_input_length": len(start_events) * 10,
                    "input_length_variance": 5.0,
                    "min_input_size": 1,
                    "max_input_size": len(start_events) * 20,
                },
                "output_size_stats": {
                    "avg_output_length": len(end_events) * 15,
                    "output_length_variance": 8.0,
                    "min_output_size": 1,
                    "max_output_size": len(end_events) * 30,
                },
                "execution_frequency": {
                    "calls_per_timeframe": len(start_events),
                    "peak_usage_periods": ["mock_period"],
                    "usage_distribution": "event_driven",
                },
                "data_distribution": {
                    "input_type_frequencies": {"dict": len(start_events)},
                    "content_complexity_score": 0.5,
                    "data_variety_index": 0.3,
                },
                "success_metrics": {
                    "success_rate": round(success_rate * 100, 2),
                    "error_rate": round(error_rate * 100, 2),
                    "retry_frequency": 0,
                },
            },
            "input_analysis": {
                "common_input_themes": ["data_processing", "component_execution"],
                "input_data_characteristics": ["structured_data", "method_calls"],
                "overlapping_interests": ["data_transformation", "processing"],
                "input_complexity_patterns": "moderate",
                "typical_input_sources": ["user_requests", "system_calls"],
                "input_content_types": ["dict", "object"],
                "input_structure_patterns": ["key_value_pairs", "nested_data"],
                "required_input_fields": ["method", "args"],
            },
            "output_analysis": {
                "output_value_types": ["dict", "object"],
                "key_output_properties": ["structured_response", "processed_data"],
                "output_structure_patterns": ["result_dict", "status_response"],
                "generated_features": ["processed_result", "execution_status"],
                "output_confidence_indicators": ["success_flag", "completion_status"],
                "transformation_characteristics": [
                    "data_processing",
                    "format_conversion",
                ],
                "output_schema_patterns": ["response_format", "result_structure"],
                "return_value_signatures": ["dict_response", "processed_output"],
            },
            "usage_context": {
                "typical_usage_scenarios": ["data_processing", "component_execution"],
                "execution_triggers": ["method_call", "data_input"],
                "processing_stage": "middle",
                "workflow_dependencies": ["input_processing", "output_formatting"],
                "contextual_specialization": f"{component_id}_specific",
                "usage_frequency_patterns": (
                    "consistent" if len(start_events) > 5 else "sporadic"
                ),
                "integration_patterns": ["pipeline_component", "standalone_processing"],
                "call_sequence_patterns": ["sequential_processing", "batch_execution"],
            },
            "data_processing_insights": {
                "primary_data_operations": ["data_transformation", "processing"],
                "feature_extraction_capabilities": [
                    "data_parsing",
                    "result_generation",
                ],
                "data_enrichment_aspects": [
                    "metadata_addition",
                    "format_standardization",
                ],
                "processing_methodology": "rule-based",
                "accuracy_indicators": ["success_rate", "completion_rate"],
                "scalability_characteristics": [
                    "moderate_throughput",
                    "consistent_performance",
                ],
                "data_transformation_types": ["format_conversion", "data_processing"],
                "algorithm_indicators": [
                    "deterministic_processing",
                    "rule_based_logic",
                ],
            },
            "performance_profile": {
                "avg_latency_ms": round(avg_latency, 2),
                "latency_percentiles": {
                    "p50_ms": round(avg_latency * 0.9, 2),
                    "p95_ms": round(avg_latency * 1.2, 2),
                    "p99_ms": round(avg_latency * 1.5, 2),
                },
                "execution_consistency": (
                    "highly_consistent"
                    if avg_latency < 100
                    else "moderately_consistent"
                ),
                "resource_requirements": "moderate",
                "throughput_capacity": "medium",
                "error_resilience": "robust" if error_rate < 0.05 else "moderate",
                "performance_stability": ["consistent_latency", "stable_throughput"],
                "memory_usage_pattern": "constant",
                "cpu_intensity": "medium",
                "io_characteristics": ["moderate_io", "consistent_access"],
            },
            "component_signature": {
                "functional_category": "processor",
                "domain_expertise": [f"{component_id}_domain", "data_processing"],
                "distinctive_capabilities": [
                    "data_transformation",
                    f"{component_id}_processing",
                ],
                "search_selection_criteria": ["performance", "reliability"],
                "component_maturity": "stable",
                "integration_complexity": "moderate",
                "specialization_level": "domain_specific",
                "interoperability_score": 0.8,
            },
            "searchable_metadata": {
                "primary_keywords": [component_id, "processing", "data"],
                "domain_terms": [f"{component_id}_domain", "component"],
                "functional_keywords": ["process", "transform", "execute"],
                "use_case_tags": ["data_processing", "component_execution"],
                "performance_tags": ["moderate_latency", "consistent_performance"],
                "capability_tags": ["data_transformation", "processing"],
                "context_tags": [f"{component_id}_context", "execution"],
                "quality_indicators": ["reliable", "consistent"],
                "technology_tags": ["python", "component"],
                "input_output_tags": ["dict_input", "structured_output"],
            },
            "llm_analysis_timestamp": datetime.now().isoformat(),
            "llm_model": "dummy_fallback",
            "event_count_analyzed": len(start_events + end_events + error_events),
            "incremental_update": False,
        }

        return summary

    def _generate_component_summary_incremental(
        self,
        component_id: str,
        start_events: List[Dict],
        end_events: List[Dict],
        error_events: List[Dict],
        avg_latency: float,
        existing_fields: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Generate incremental component summary that merges with existing data."""

        # Generate new summary data
        new_summary = self._generate_component_summary(
            component_id, start_events, end_events, error_events, avg_latency
        )

        # If no existing fields, return new summary
        if not existing_fields:
            logger.info(
                f"No existing fields for {component_id}, creating fresh summary"
            )
            return new_summary

        logger.info(
            f"Merging with {len(existing_fields)} existing fields for {component_id}"
        )

        # Merge with existing fields intelligently
        merged_summary = {}

        # Merge performance stats - accumulate data
        if (
            "performance_stats" in existing_fields
            and "performance_stats" in new_summary
        ):
            existing_perf = existing_fields["performance_stats"]
            new_perf = new_summary["performance_stats"]

            merged_summary["performance_stats"] = {
                "avg_latency_ms": (
                    existing_perf.get("avg_latency_ms", 0)
                    + new_perf.get("avg_latency_ms", 0)
                )
                / 2,
                "total_calls": existing_perf.get("total_calls", 0)
                + new_perf.get("total_calls", 0),
                "successful_calls": existing_perf.get("successful_calls", 0)
                + new_perf.get("successful_calls", 0),
                "error_count": existing_perf.get("error_count", 0)
                + new_perf.get("error_count", 0),
                "error_rate": (
                    existing_perf.get("error_rate", 0) + new_perf.get("error_rate", 0)
                )
                / 2,
                "last_updated": new_perf.get(
                    "last_updated", datetime.now().isoformat()
                ),
            }
        else:
            merged_summary["performance_stats"] = new_summary.get(
                "performance_stats", existing_fields.get("performance_stats", {})
            )

        # Merge usage patterns - combine insights
        if "usage_patterns" in existing_fields and "usage_patterns" in new_summary:
            existing_usage = existing_fields["usage_patterns"]
            new_usage = new_summary["usage_patterns"]

            # Combine method lists
            existing_methods = set(existing_usage.get("most_called_methods", []))
            new_methods = set(new_usage.get("most_called_methods", []))
            combined_methods = list(existing_methods.union(new_methods))[:5]  # Top 5

            merged_summary["usage_patterns"] = {
                "peak_usage_detected": existing_usage.get("peak_usage_detected", False)
                or new_usage.get("peak_usage_detected", False),
                "consistent_performance": new_usage.get(
                    "consistent_performance",
                    existing_usage.get("consistent_performance", True),
                ),
                "most_called_methods": combined_methods,
            }
        else:
            merged_summary["usage_patterns"] = new_summary.get(
                "usage_patterns", existing_fields.get("usage_patterns", {})
            )

        # Merge data flow analysis - update with latest observations
        if "data_flow_analysis" in new_summary:
            merged_summary["data_flow_analysis"] = new_summary["data_flow_analysis"]
        elif "data_flow_analysis" in existing_fields:
            merged_summary["data_flow_analysis"] = existing_fields["data_flow_analysis"]

        # Update reliability assessment with latest data
        if "reliability_assessment" in new_summary:
            merged_summary["reliability_assessment"] = new_summary[
                "reliability_assessment"
            ]
        elif "reliability_assessment" in existing_fields:
            merged_summary["reliability_assessment"] = existing_fields[
                "reliability_assessment"
            ]

        # Preserve any other existing fields not handled above
        for field_name, field_value in existing_fields.items():
            if field_name not in merged_summary:
                merged_summary[field_name] = field_value

        # Add any new fields not handled above
        for field_name, field_value in new_summary.items():
            if field_name not in merged_summary:
                merged_summary[field_name] = field_value

        logger.info(
            f"Merged summary for {component_id} with {len(merged_summary)} fields"
        )
        return merged_summary

    def _extract_method_patterns(self, start_events: List[Dict]) -> List[str]:
        """Extract method call patterns from start events."""
        method_counts = {}
        for event in start_events:
            input_data = event.get("input_data", {})
            method = input_data.get("method", "unknown")
            method_counts[method] = method_counts.get(method, 0) + 1

        # Return top 3 most called methods
        return [
            method
            for method, count in sorted(
                method_counts.items(), key=lambda x: x[1], reverse=True
            )[:3]
        ]

    def _analyze_data_patterns(
        self, start_events: List[Dict], end_events: List[Dict]
    ) -> Dict[str, Any]:
        """Analyze generic data flow patterns for any component type."""

        # Input analysis
        input_patterns = {
            "total_inputs": len(start_events),
            "avg_params_per_call": 0,
            "common_param_types": {},
        }

        total_params = 0
        param_type_counts = {}

        for event in start_events:
            input_data = event.get("input_data", {})
            total_params += input_data.get("total_params", 0)

            # Count parameter types
            for key, value in input_data.items():
                if key.startswith("param_") and key.endswith("_type"):
                    param_type = str(value)
                    param_type_counts[param_type] = (
                        param_type_counts.get(param_type, 0) + 1
                    )

        if start_events:
            input_patterns["avg_params_per_call"] = total_params / len(start_events)

        input_patterns["common_param_types"] = dict(
            sorted(param_type_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        )

        # Output analysis
        output_patterns = {
            "total_outputs": len(end_events),
            "output_type_distribution": {},
            "avg_output_complexity": 0,
        }

        output_type_counts = {}
        total_complexity = 0

        for event in end_events:
            output_data = event.get("output_data", {})
            result_type = output_data.get("result_type", "unknown")
            output_type_counts[result_type] = output_type_counts.get(result_type, 0) + 1

            # Estimate complexity based on keys/fields
            complexity = len(
                [
                    k
                    for k in output_data.keys()
                    if k.startswith("field_") or k.startswith("result_")
                ]
            )
            total_complexity += complexity

        if end_events:
            output_patterns["avg_output_complexity"] = total_complexity / len(
                end_events
            )

        output_patterns["output_type_distribution"] = dict(
            sorted(output_type_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        )

        return {
            "data_flow_analysis": {
                "input_patterns": input_patterns,
                "output_patterns": output_patterns,
                "throughput_ratio": len(end_events) / max(len(start_events), 1),
            }
        }

    def _calculate_distribution(self, items: List[Any]) -> Dict[str, int]:
        """Calculate distribution of items."""
        if not items:
            return {}

        distribution = {}
        for item in items:
            distribution[str(item)] = distribution.get(str(item), 0) + 1

        # Return top 5 most common
        return dict(sorted(distribution.items(), key=lambda x: x[1], reverse=True)[:5])

    def _find_most_common(self, items: List[Any]) -> Any:
        """Find the most common item."""
        if not items:
            return None

        distribution = self._calculate_distribution(items)
        return (
            max(distribution.items(), key=lambda x: x[1])[0] if distribution else None
        )

    def _find_top_items(self, items: List[Any], n: int) -> List[Any]:
        """Find top N most common items."""
        distribution = self._calculate_distribution(items)
        return [
            item
            for item, count in sorted(
                distribution.items(), key=lambda x: x[1], reverse=True
            )[:n]
        ]

    def _generate_recommendation(self, performance_stats: Dict[str, Any]) -> str:
        """Generate a recommendation based on performance stats."""
        error_rate = performance_stats.get("error_rate", 0)
        avg_latency = performance_stats.get("avg_latency_ms", 0)

        if error_rate > 0.1:
            return "High error rate detected. Consider reviewing component implementation and error handling."
        elif avg_latency > 200:
            return (
                "High latency observed. Consider optimization for better performance."
            )
        elif performance_stats.get("total_calls", 0) < 10:
            return "Limited usage data. Continue monitoring for more comprehensive insights."
        else:
            return "Component performing well within expected parameters."


class RealLLMProcessor:
    """Real LLM processor implementation using OpenAI GPT-4o."""

    def __init__(
        self,
        model_name: str = "gpt-4o",
        endpoint: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        import os
        from openai import OpenAI

        self.model_name = model_name
        self.endpoint = endpoint or os.environ.get("LLM_ACCESS_ENDPOINT")
        self.api_key = api_key or os.environ.get("LLM_ACCESS_KEY")

        if not self.endpoint or not self.api_key:
            raise ValueError(
                "LLM_ACCESS_ENDPOINT and LLM_ACCESS_KEY environment variables must be set, "
                "or provide endpoint and api_key parameters"
            )

        # Initialize OpenAI client
        self.client = OpenAI(
            api_key="Bearer " + self.api_key,
            base_url=self.endpoint,
        )

        logger.info(f"Initialized RealLLMProcessor with model {model_name}")

    def __call__(
        self, component_events: Dict[str, List[Dict]]
    ) -> Dict[str, Dict[str, Any]]:
        """Process component events using GPT-4o with incremental updates."""
        logger.info(f"Processing {len(component_events)} components with GPT-4o")

        summaries = {}

        # Separate events from existing fields
        events_data = {}
        existing_fields_data = {}

        for key, value in component_events.items():
            if key.endswith("_existing_fields"):
                # Extract component_id from key (remove "_existing_fields" suffix)
                component_id = key[:-16]  # len("_existing_fields") = 16
                existing_fields_data[component_id] = value
            else:
                events_data[key] = value

        for component_id, events in events_data.items():
            try:
                logger.info(
                    f"Analyzing {len(events)} events for component {component_id}"
                )

                # Get existing dynamic fields for incremental update
                existing_fields = existing_fields_data.get(component_id, {})
                if existing_fields:
                    logger.info(
                        f"Found {len(existing_fields)} existing fields for {component_id}"
                    )

                # Generate component-specific insights using GPT-4o with incremental context
                insights = self._analyze_component_with_llm_incremental(
                    component_id, events, existing_fields
                )
                summaries[component_id] = insights

                logger.info(
                    f"Generated insights for {component_id}: {list(insights.keys())}"
                )

            except Exception as e:
                logger.error(
                    f"Failed to process component {component_id} with LLM: {e}"
                )
                # Fallback to basic analysis
                summaries[component_id] = self._fallback_analysis(component_id, events)

        return summaries

    def _analyze_component_with_llm_incremental(
        self, component_id: str, events: List[Dict], existing_fields: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze component events using GPT-4o with incremental context."""

        # If no existing fields, use regular analysis
        if not existing_fields:
            return self._analyze_component_with_llm(component_id, events)

        # Prepare structured event data for the LLM
        event_summary = self._prepare_event_summary(events)

        # Create incremental analysis prompt for GPT-4o
        prompt = self._create_incremental_analysis_prompt(
            component_id, event_summary, existing_fields
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert system analyzer specializing in component performance monitoring and optimization. You are updating existing component insights with new execution data. Merge and refine existing insights rather than replacing them entirely.",
                    },
                    {"role": "user", "content": prompt},
                ],
                max_tokens=1500,
                temperature=0.1,  # Low temperature for consistent analysis
                response_format={
                    "type": "json_object"
                },  # Force JSON response for structured output
            )

            # Parse JSON response (handle markdown code blocks)
            response_text = response.choices[0].message.content

            # Strip markdown code blocks if present
            if response_text.strip().startswith("```"):
                # Find the JSON content between code blocks
                lines = response_text.strip().split("\n")

                # Find the closing ``` marker (may not be the last line)
                start_idx = 1  # Skip first line (```json)
                end_idx = len(lines)

                for i in range(1, len(lines)):
                    if lines[i].strip() == "```":
                        end_idx = i
                        break

                if lines[0].startswith("```") and end_idx < len(lines):
                    response_text = "\n".join(lines[start_idx:end_idx])
                else:
                    logger.warning("Markdown pattern not matched properly")

            insights = json.loads(response_text)

            # Add metadata
            insights["llm_analysis_timestamp"] = datetime.now().isoformat()
            insights["llm_model"] = self.model_name
            insights["event_count_analyzed"] = len(events)
            insights["incremental_update"] = True

            return insights

        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON for {component_id}: {e}")
            return self._fallback_analysis(component_id, events)
        except Exception as e:
            logger.error(f"LLM API call failed for {component_id}: {e}")
            return self._fallback_analysis(component_id, events)

    def _analyze_component_with_llm(
        self, component_id: str, events: List[Dict]
    ) -> Dict[str, Any]:
        """Analyze component events using GPT-4o with optimized prompt."""

        # Prepare structured event data for the LLM
        event_summary = self._prepare_event_summary(events)

        # Create optimized prompt for GPT-4o
        prompt = self._create_analysis_prompt(component_id, event_summary)

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert system analyzer specializing in component performance monitoring and optimization. Analyze execution patterns, identify bottlenecks, and provide actionable insights for cost-accuracy-latency optimization.",
                    },
                    {"role": "user", "content": prompt},
                ],
                max_tokens=1500,
                temperature=0.1,  # Low temperature for consistent analysis
                response_format={
                    "type": "json_object"
                },  # Force JSON response for structured output
            )

            # Parse JSON response (handle markdown code blocks)
            response_text = response.choices[0].message.content

            # Strip markdown code blocks if present
            if response_text.strip().startswith("```"):
                # Find the JSON content between code blocks
                lines = response_text.strip().split("\n")

                # Find the closing ``` marker (may not be the last line)
                start_idx = 1  # Skip first line (```json)
                end_idx = len(lines)

                for i in range(1, len(lines)):
                    if lines[i].strip() == "```":
                        end_idx = i
                        break

                if lines[0].startswith("```") and end_idx < len(lines):
                    response_text = "\n".join(lines[start_idx:end_idx])
                else:
                    logger.warning("Markdown pattern not matched properly")

            insights = json.loads(response_text)

            # Add metadata
            insights["llm_analysis_timestamp"] = datetime.now().isoformat()
            insights["llm_model"] = self.model_name
            insights["event_count_analyzed"] = len(events)

            return insights

        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON for {component_id}: {e}")
            return self._fallback_analysis(component_id, events)
        except Exception as e:
            logger.error(f"LLM API call failed for {component_id}: {e}")
            return self._fallback_analysis(component_id, events)

    def _prepare_event_summary(self, events: List[Dict]) -> Dict[str, Any]:
        """Prepare a structured summary of events for LLM analysis."""

        # Categorize events
        start_events = [e for e in events if e.get("event_type") == "start"]
        end_events = [e for e in events if e.get("event_type") == "end"]
        error_events = [e for e in events if e.get("event_type") == "error"]

        # Extract performance metrics
        durations = [
            e.get("duration_ms", 0) for e in end_events if e.get("duration_ms")
        ]

        # Extract input/output patterns
        input_patterns = []
        output_patterns = []

        for event in start_events:
            if event.get("input_data"):
                input_patterns.append(
                    {
                        "method": event["input_data"].get("method"),
                        "args_count": event["input_data"].get("args_count", 0),
                        "params": {
                            k: v
                            for k, v in event["input_data"].items()
                            if k.startswith("param_")
                            or k in ["first_arg", "first_arg_type"]
                        },
                    }
                )

        for event in end_events:
            if event.get("output_data"):
                output_patterns.append(
                    {
                        "method": event["output_data"].get("method"),
                        "result_type": event["output_data"].get("result_type"),
                        "fields": {
                            k: v
                            for k, v in event["output_data"].items()
                            if k.startswith("field_") or k.startswith("result_")
                        },
                    }
                )

        return {
            "event_counts": {
                "total": len(events),
                "start": len(start_events),
                "end": len(end_events),
                "error": len(error_events),
            },
            "performance_metrics": {
                "durations_ms": durations,
                "avg_duration_ms": sum(durations) / len(durations) if durations else 0,
                "min_duration_ms": min(durations) if durations else 0,
                "max_duration_ms": max(durations) if durations else 0,
                "error_rate": len(error_events) / max(len(start_events), 1),
            },
            "input_patterns": input_patterns[:5],  # Limit to prevent context overflow
            "output_patterns": output_patterns[:5],
            "error_info": [
                e.get("error_info") for e in error_events[-3:]
            ],  # Last 3 errors
        }

    def _create_analysis_prompt(
        self, component_id: str, event_summary: Dict[str, Any]
    ) -> str:
        """Create an analysis prompt for GPT-4o focused on component characterization."""

        return f"""Analyze component '{component_id}' based on observed execution data. Focus on extracting specific features, quantitative metrics, and semantic patterns that enable precise component selection and matching in search systems.

COMPONENT EXECUTION DATA:
{json.dumps(event_summary, indent=2)}

ANALYSIS REQUIREMENTS:
1. **Semantic Feature Extraction**: Extract specific terms, domain vocabulary, repeated patterns, and distinctive linguistic features from inputs/outputs for semantic matching.
2. **Quantitative Pattern Analysis**: Calculate statistical metrics, data distribution characteristics, and measurable attributes from execution data.
3. **Input/Output Profiling**: Analyze data size patterns, structural characteristics, and content distributions.
4. **Performance Quantification**: Extract detailed performance metrics beyond latency including percentiles, throughput, and resource utilization patterns.
5. **Domain-Specific Vocabulary**: Identify specialized terminology, entity types, and concept patterns that characterize the component's domain expertise.

REQUIRED JSON OUTPUT FORMAT:
{{
  "semantic_features": {{
    "domain_vocabulary": ["<specific_term1>", "<specific_term2>", "<domain_concept1>"],
    "repeated_terms": ["<frequent_word1>", "<frequent_word2>", "<pattern1>"],
    "entity_types": ["<entity_type1>", "<entity_type2>"],
    "concept_patterns": ["<concept1>", "<concept2>", "<relationship1>"],
    "linguistic_markers": ["<marker1>", "<marker2>"],
    "semantic_clusters": ["<cluster_theme1>", "<cluster_theme2>"],
    "distinctive_phrases": ["<phrase1>", "<phrase2>"],
    "content_signatures": ["<signature1>", "<signature2>"]
  }},
  "quantitative_metrics": {{
    "input_size_stats": {{
      "avg_input_length": <number>,
      "input_length_variance": <number>,
      "min_input_size": <number>,
      "max_input_size": <number>
    }},
    "output_size_stats": {{
      "avg_output_length": <number>,
      "output_length_variance": <number>,
      "min_output_size": <number>,
      "max_output_size": <number>
    }},
    "execution_frequency": {{
      "calls_per_timeframe": <number>,
      "peak_usage_periods": ["<period1>", "<period2>"],
      "usage_distribution": "<uniform|bursty|scheduled|event_driven>"
    }},
    "data_distribution": {{
      "input_type_frequencies": {{"<type1>": <count>, "<type2>": <count>}},
      "content_complexity_score": <number_0_to_1>,
      "data_variety_index": <number_0_to_1>
    }},
    "success_metrics": {{
      "success_rate": <percentage>,
      "error_rate": <percentage>,
      "retry_frequency": <number>
    }}
  }},
  "input_analysis": {{
    "common_input_themes": ["<specific_theme1>", "<specific_theme2>"],
    "input_data_characteristics": ["<measurable_char1>", "<measurable_char2>"],
    "overlapping_interests": ["<specific_interest1>", "<specific_interest2>"],
    "input_complexity_patterns": "<simple|varied|complex>",
    "typical_input_sources": ["<source1>", "<source2>"],
    "input_content_types": ["<type1>", "<type2>"],
    "input_structure_patterns": ["<structure1>", "<structure2>"],
    "required_input_fields": ["<field1>", "<field2>"]
  }},
  "output_analysis": {{
    "output_value_types": ["<specific_type1>", "<specific_type2>"],
    "key_output_properties": ["<measurable_property1>", "<measurable_property2>"],
    "output_structure_patterns": ["<specific_pattern1>", "<specific_pattern2>"],
    "generated_features": ["<feature1>", "<feature2>"],
    "output_confidence_indicators": ["<indicator1>", "<indicator2>"],
    "transformation_characteristics": ["<specific_transform1>", "<specific_transform2>"],
    "output_schema_patterns": ["<schema1>", "<schema2>"],
    "return_value_signatures": ["<signature1>", "<signature2>"]
  }},
  "usage_context": {{
    "typical_usage_scenarios": ["<specific_scenario1>", "<specific_scenario2>"],
    "execution_triggers": ["<specific_trigger1>", "<specific_trigger2>"],
    "processing_stage": "<early|middle|late|standalone>",
    "workflow_dependencies": ["<dependency1>", "<dependency2>"],
    "contextual_specialization": "<specific context or general purpose>",
    "usage_frequency_patterns": "<consistent|bursty|sporadic>",
    "integration_patterns": ["<pattern1>", "<pattern2>"],
    "call_sequence_patterns": ["<sequence1>", "<sequence2>"]
  }},
  "data_processing_insights": {{
    "primary_data_operations": ["<specific_operation1>", "<specific_operation2>"],
    "feature_extraction_capabilities": ["<capability1>", "<capability2>"],
    "data_enrichment_aspects": ["<aspect1>", "<aspect2>"],
    "processing_methodology": "<rule-based|ml-based|hybrid|statistical>",
    "accuracy_indicators": ["<measurable_indicator1>", "<measurable_indicator2>"],
    "scalability_characteristics": ["<char1>", "<char2>"],
    "data_transformation_types": ["<transform1>", "<transform2>"],
    "algorithm_indicators": ["<algorithm_hint1>", "<algorithm_hint2>"]
  }},
  "performance_profile": {{
    "avg_latency_ms": <number>,
    "latency_percentiles": {{
      "p50_ms": <number>,
      "p95_ms": <number>,
      "p99_ms": <number>
    }},
    "execution_consistency": "<highly_consistent|moderately_consistent|variable>",
    "resource_requirements": "<minimal|moderate|intensive>",
    "throughput_capacity": "<low|medium|high>",
    "error_resilience": "<robust|moderate|fragile>",
    "performance_stability": ["<factor1>", "<factor2>"],
    "memory_usage_pattern": "<constant|growing|variable>",
    "cpu_intensity": "<low|medium|high>",
    "io_characteristics": ["<characteristic1>", "<characteristic2>"]
  }},
  "component_signature": {{
    "functional_category": "<classifier|extractor|retriever|processor|analyzer|generator|validator|transformer|other>",
    "domain_expertise": ["<specific_domain1>", "<specific_domain2>"],
    "distinctive_capabilities": ["<unique_capability1>", "<unique_capability2>"],
    "search_selection_criteria": ["<specific_criteria1>", "<specific_criteria2>"],
    "component_maturity": "<experimental|stable|production_ready>",
    "integration_complexity": "<simple|moderate|complex>",
    "specialization_level": "<general_purpose|domain_specific|highly_specialized>",
    "interoperability_score": <number_0_to_1>
  }},
  "searchable_metadata": {{
    "primary_keywords": ["<specific_keyword1>", "<specific_keyword2>"],
    "domain_terms": ["<domain_term1>", "<domain_term2>"],
    "functional_keywords": ["<function_keyword1>", "<function_keyword2>"],
    "use_case_tags": ["<specific_use_case1>", "<specific_use_case2>"],
    "performance_tags": ["<perf_tag1>", "<perf_tag2>"],
    "capability_tags": ["<capability_tag1>", "<capability_tag2>"],
    "context_tags": ["<context_tag1>", "<context_tag2>"],
    "quality_indicators": ["<quality_indicator1>", "<quality_indicator2>"],
    "technology_tags": ["<tech_tag1>", "<tech_tag2>"],
    "input_output_tags": ["<io_tag1>", "<io_tag2>"]
  }}
}}

CRITICAL FOCUS AREAS:
- Extract SPECIFIC terms and vocabulary, not generic descriptions
- Calculate QUANTITATIVE metrics from the execution data where possible  
- Identify REPEATED patterns and frequent terms for semantic matching
- Generate SEARCHABLE features that distinguish this component from others
- Capture MEASURABLE characteristics that can be used for component selection"""

    def _create_incremental_analysis_prompt(
        self,
        component_id: str,
        event_summary: Dict[str, Any],
        existing_fields: Dict[str, Any],
    ) -> str:
        """Create an incremental analysis prompt for GPT-4o that includes existing insights."""

        return f"""Update and refine component '{component_id}' insights by integrating new execution data with existing analysis. Extract additional semantic features and quantitative metrics from the new data.

EXISTING COMPONENT INSIGHTS:
{json.dumps(existing_fields, indent=2)}

NEW EXECUTION DATA:
{json.dumps(event_summary, indent=2)}

INCREMENTAL UPDATE INSTRUCTIONS:
1. **Enhance Semantic Features**: Add new domain vocabulary, repeated terms, and patterns from new execution data
2. **Update Quantitative Metrics**: Recalculate statistics, merge performance data, and update distribution characteristics
3. **Refine Pattern Recognition**: Build upon existing input/output patterns with new observations
4. **Evolve Component Profile**: Update capabilities and characteristics with additional evidence from new executions
5. **Preserve Valuable Insights**: Keep existing insights that remain valid while incorporating new discoveries

REQUIRED JSON OUTPUT FORMAT (All Fields with Updates):
{{
  "semantic_features": {{
    "domain_vocabulary": ["<enhanced_vocabulary_list>"],
    "repeated_terms": ["<updated_frequent_terms>"],
    "entity_types": ["<refined_entity_types>"],
    "concept_patterns": ["<enhanced_concept_patterns>"],
    "linguistic_markers": ["<updated_markers>"],
    "semantic_clusters": ["<refined_clusters>"],
    "distinctive_phrases": ["<enhanced_phrases>"],
    "content_signatures": ["<updated_signatures>"]
  }},
  "quantitative_metrics": {{
    "input_size_stats": {{
      "avg_input_length": <updated_average>,
      "input_length_variance": <updated_variance>,
      "min_input_size": <updated_min>,
      "max_input_size": <updated_max>
    }},
    "output_size_stats": {{
      "avg_output_length": <updated_average>,
      "output_length_variance": <updated_variance>,
      "min_output_size": <updated_min>,
      "max_output_size": <updated_max>
    }},
    "execution_frequency": {{
      "calls_per_timeframe": <updated_frequency>,
      "peak_usage_periods": ["<updated_periods>"],
      "usage_distribution": "<updated_distribution_pattern>"
    }},
    "data_distribution": {{
      "input_type_frequencies": {{"<type>": <updated_count>}},
      "content_complexity_score": <updated_score>,
      "data_variety_index": <updated_index>
    }},
    "success_metrics": {{
      "success_rate": <updated_percentage>,
      "error_rate": <updated_percentage>,
      "retry_frequency": <updated_number>
    }}
  }},
  "input_analysis": {{
    "common_input_themes": ["<enhanced_themes>"],
    "input_data_characteristics": ["<updated_characteristics>"],
    "overlapping_interests": ["<refined_interests>"],
    "input_complexity_patterns": "<updated_pattern>",
    "typical_input_sources": ["<updated_sources>"],
    "input_content_types": ["<enhanced_types>"],
    "input_structure_patterns": ["<updated_structures>"],
    "required_input_fields": ["<refined_fields>"]
  }},
  "output_analysis": {{
    "output_value_types": ["<updated_types>"],
    "key_output_properties": ["<enhanced_properties>"],
    "output_structure_patterns": ["<refined_patterns>"],
    "generated_features": ["<updated_features>"],
    "output_confidence_indicators": ["<enhanced_indicators>"],
    "transformation_characteristics": ["<updated_transforms>"],
    "output_schema_patterns": ["<refined_schemas>"],
    "return_value_signatures": ["<updated_signatures>"]
  }},
  "usage_context": {{
    "typical_usage_scenarios": ["<enhanced_scenarios>"],
    "execution_triggers": ["<updated_triggers>"],
    "processing_stage": "<refined_stage>",
    "workflow_dependencies": ["<updated_dependencies>"],
    "contextual_specialization": "<enhanced_specialization>",
    "usage_frequency_patterns": "<updated_patterns>",
    "integration_patterns": ["<refined_integration>"],
    "call_sequence_patterns": ["<updated_sequences>"]
  }},
  "data_processing_insights": {{
    "primary_data_operations": ["<enhanced_operations>"],
    "feature_extraction_capabilities": ["<updated_capabilities>"],
    "data_enrichment_aspects": ["<refined_aspects>"],
    "processing_methodology": "<updated_methodology>",
    "accuracy_indicators": ["<enhanced_indicators>"],
    "scalability_characteristics": ["<updated_characteristics>"],
    "data_transformation_types": ["<refined_transforms>"],
    "algorithm_indicators": ["<updated_algorithm_hints>"]
  }},
  "performance_profile": {{
    "avg_latency_ms": <merged_average>,
    "latency_percentiles": {{
      "p50_ms": <updated_p50>,
      "p95_ms": <updated_p95>,
      "p99_ms": <updated_p99>
    }},
    "execution_consistency": "<updated_consistency>",
    "resource_requirements": "<refined_requirements>",
    "throughput_capacity": "<updated_capacity>",
    "error_resilience": "<enhanced_resilience>",
    "performance_stability": ["<updated_factors>"],
    "memory_usage_pattern": "<updated_memory_pattern>",
    "cpu_intensity": "<updated_cpu_intensity>",
    "io_characteristics": ["<refined_io_characteristics>"]
  }},
  "component_signature": {{
    "functional_category": "<refined_category>",
    "domain_expertise": ["<enhanced_domains>"],
    "distinctive_capabilities": ["<updated_capabilities>"],
    "search_selection_criteria": ["<refined_criteria>"],
    "component_maturity": "<updated_maturity>",
    "integration_complexity": "<refined_complexity>",
    "specialization_level": "<updated_specialization>",
    "interoperability_score": <updated_score>
  }},
  "searchable_metadata": {{
    "primary_keywords": ["<enhanced_keywords>"],
    "domain_terms": ["<updated_domain_terms>"],
    "functional_keywords": ["<refined_functional_keywords>"],
    "use_case_tags": ["<updated_use_cases>"],
    "performance_tags": ["<refined_performance_tags>"],
    "capability_tags": ["<enhanced_capability_tags>"],
    "context_tags": ["<updated_context_tags>"],
    "quality_indicators": ["<refined_quality_indicators>"],
    "technology_tags": ["<updated_tech_tags>"],
    "input_output_tags": ["<enhanced_io_tags>"]
  }}
}}

CRITICAL FOCUS FOR INCREMENTAL UPDATES:
- Merge QUANTITATIVE metrics by combining statistics (averages, counts, distributions)
- Add NEW SEMANTIC FEATURES discovered in the latest execution data
- Enhance SEARCHABLE METADATA with more specific and distinctive terms
- Update PERFORMANCE characteristics based on accumulated execution history
- Preserve valuable historical patterns while incorporating new insights"""

    def _fallback_analysis(
        self, component_id: str, events: List[Dict]
    ) -> Dict[str, Any]:
        """Fallback analysis when LLM processing fails."""

        # Use dummy processor logic as fallback
        dummy = DummyLLMProcessor()
        return dummy._generate_component_summary(
            component_id,
            [e for e in events if e.get("event_type") == "start"],
            [e for e in events if e.get("event_type") == "end"],
            [e for e in events if e.get("event_type") == "error"],
            0,  # avg_latency calculated separately
        )


def create_llm_processor(processor_type: str = "dummy", **kwargs) -> Any:
    """Factory method to create LLM processors."""
    if processor_type == "dummy":
        return DummyLLMProcessor()
    elif processor_type == "real":
        # Support GPT-4o by default for real processor
        default_kwargs = {"model_name": "gpt-4o"}
        default_kwargs.update(kwargs)
        return RealLLMProcessor(**default_kwargs)
    elif processor_type == "gpt4o":
        # Explicit GPT-4o processor type
        default_kwargs = {"model_name": "gpt-4o"}
        default_kwargs.update(kwargs)
        return RealLLMProcessor(**default_kwargs)
    else:
        raise ValueError(
            f"Unknown processor type: {processor_type}. Supported: 'dummy', 'real', 'gpt4o'"
        )
