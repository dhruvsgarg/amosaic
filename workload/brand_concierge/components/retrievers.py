from typing import List, Dict, Tuple, Any, Optional, Union
import re
import json
from pathlib import Path
import numpy as np
from functools import lru_cache
import math
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict, Counter

# Set up logging
logger = logging.getLogger(__name__)


def _safe_format_products(products_scores):
    """Safely format product results for logging"""
    try:
        if isinstance(products_scores, list) and products_scores:
            # Show top 3 products with scores
            top_3 = products_scores[:3]
            formatted = []
            for product, score in top_3:
                product_name = product.get("Name", "Unknown Product")[:50]
                product_id = product.get("Product ID", "N/A")
                formatted.append(
                    f"{product_name} (ID: {product_id}, Score: {score:.3f})"
                )
            return formatted
        else:
            return "No results"
    except Exception as e:
        return f"<formatting error: {e}>"


# Optional sentence transformer for S3 strategy
try:
    from sentence_transformers import SentenceTransformer
    import torch

    SBERT_AVAILABLE = True
except ImportError:
    SBERT_AVAILABLE = False
    SentenceTransformer = None

# Type definitions
Product = Dict[str, Any]
Catalog = List[Product]


class MatchType(Enum):
    """Types of entity matching with their score weights"""

    EXACT_MATCH = 1.0
    FUZZY_MATCH = 0.7
    PARTIAL_MATCH = 0.3


@dataclass
class BrandConfig:
    """Brand-specific configuration for retrieval strategies"""

    name: str
    intent_field_weights: Dict[str, Dict[str, float]]
    entity_synonyms: Dict[str, List[str]]
    reranking_factors: Dict[str, float]
    specialized_keywords: List[str]
    priority_intents: List[str]
    semantic_emphasis_fields: List[str] = field(
        default_factory=lambda: ["Name", "Marketing Tags"]
    )


class BrandConfigManager:
    """Manages brand-specific configurations and mappings"""

    def __init__(self):
        self._configs = self._initialize_brand_configs()
        self._intent_id_map = self._initialize_complete_intent_map()

    def _initialize_complete_intent_map(self) -> Dict[int, str]:
        """Complete 23-intent mapping without duplications"""
        return {
            # Core product intents (0-9)
            0: "default",
            1: "PRODUCT_SPEC",
            2: "CRAFTSMANSHIP",
            3: "SUSTAINABILITY",
            4: "EXCLUSIVITY",
            5: "PERFORMANCE",
            6: "STYLE_ADVICE",
            7: "PRICE_INQUIRY",
            8: "AVAILABILITY_CHECK",
            9: "COMPARISON",
            # Extended service intents (10-19)
            10: "PERSONALIZE",
            11: "PRICE_PROMO",
            12: "BUNDLES",
            13: "RESTOCK",
            14: "FIT_ADVICE",
            15: "CROSS_SELL",
            16: "DAILY_BASICS",
            17: "TRENDSPOT",
            18: "CARE_INSTR",
            19: "WORNWEAR",
            # Support intents (20-22)
            20: "ENV_IMPACT",
            21: "SHIPPING_INFO",
            22: "RETURNS_POLICY",
            # Fallback for any unmapped
            **{i: "default" for i in range(23, 100)},
        }

    def _initialize_brand_configs(self) -> Dict[str, BrandConfig]:
        """Initialize brand-specific configurations based on business intelligence"""
        return {
            "gucci": BrandConfig(
                name="gucci",
                intent_field_weights={
                    "EXCLUSIVITY": {
                        "Collection/Season": 3.8,  # Limited editions critical
                        "Availability": 3.5,  # Exclusive availability
                        "Brand Values": 3.2,  # Luxury positioning
                        "Price & Currency": 2.8,  # Premium pricing signals
                        "Marketing Tags": 2.5,  # Exclusivity indicators
                        "Name": 2.0,  # Exclusive product names
                    },
                    "CRAFTSMANSHIP": {
                        "Brand Values": 3.8,  # Heritage emphasis
                        "Core Features": 3.5,  # Artisanal details
                        "Description": 3.0,  # Craftsmanship stories
                        "Marketing Tags": 2.3,  # Quality indicators
                        "Collection/Season": 2.0,  # Heritage collections
                        "Name": 1.5,  # Product identification
                    },
                    "PERSONALIZE": {
                        "Brand Values": 3.5,  # Bespoke services
                        "Core Features": 3.2,  # Customization options
                        "Marketing Tags": 2.8,  # Personalization features
                        "Description": 2.5,  # Service descriptions
                        "Name": 2.0,  # Customizable products
                        "Target Segment": 1.8,  # VIP customers
                    },
                    "PRODUCT_SPEC": {
                        "Core Features": 3.2,  # Luxury specifications
                        "Description": 2.8,  # Detailed descriptions
                        "Marketing Tags": 2.3,  # Premium attributes
                        "Brand Values": 2.0,  # Quality emphasis
                        "Name": 1.8,  # Product identification
                        "Collection/Season": 1.5,  # Seasonal specs
                    },
                    "STYLE_ADVICE": {
                        "Marketing Tags": 3.2,  # Style descriptors
                        "Brand Values": 2.8,  # Style philosophy
                        "Target Segment": 2.5,  # Style demographics
                        "Description": 2.2,  # Style guidance
                        "Collection/Season": 2.0,  # Seasonal styling
                        "Name": 1.5,  # Style-indicative names
                    },
                    "default": {
                        "Name": 2.5,  # Premium product names
                        "Brand Values": 2.3,  # Luxury emphasis
                        "Marketing Tags": 2.0,  # Premium attributes
                        "Description": 1.8,  # Detailed content
                        "Core Features": 1.5,  # Technical details
                        "Collection/Season": 1.2,  # Seasonal relevance
                    },
                },
                entity_synonyms={
                    # Luxury materials
                    "leather": [
                        "genuine leather",
                        "real leather",
                        "calfskin",
                        "python leather",
                        "crocodile leather",
                        "ostrich leather",
                    ],
                    "canvas": [
                        "gg canvas",
                        "gg supreme",
                        "supreme canvas",
                        "monogram canvas",
                    ],
                    "metal": [
                        "gold hardware",
                        "silver hardware",
                        "brass hardware",
                        "palladium hardware",
                    ],
                    # Gucci-specific terms
                    "gg": ["gucci logo", "double g", "interlocking g", "gg embossing"],
                    "marmont": ["gg marmont", "matelassé", "chevron quilting"],
                    "horsebit": [
                        "horsebit detail",
                        "horsebit hardware",
                        "horsebit loafer",
                    ],
                    "web": ["web stripe", "green red stripe", "signature stripe"],
                    # Luxury descriptors
                    "exclusive": [
                        "limited edition",
                        "capsule collection",
                        "special edition",
                        "rare",
                        "collectible",
                    ],
                    "artisanal": [
                        "handcrafted",
                        "hand-finished",
                        "made in italy",
                        "florentine craftsmanship",
                    ],
                    "luxury": ["premium", "high-end", "designer", "couture", "bespoke"],
                },
                reranking_factors={
                    "luxury_keywords_bonus": 1.25,
                    "craftsmanship_bonus": 1.20,
                    "exclusivity_bonus": 1.30,
                    "italian_heritage_bonus": 1.15,
                    "personalization_bonus": 1.18,
                },
                specialized_keywords=[
                    "gg",
                    "marmont",
                    "horsebit",
                    "web stripe",
                    "flora",
                    "dionysus",
                    "ace",
                    "princetown",
                ],
                priority_intents=[
                    "EXCLUSIVITY",
                    "CRAFTSMANSHIP",
                    "PERSONALIZE",
                    "PRODUCT_SPEC",
                ],
                semantic_emphasis_fields=[
                    "Brand Values",
                    "Marketing Tags",
                    "Name",
                    "Collection/Season",
                ],
            ),
            "patagonia": BrandConfig(
                name="patagonia",
                intent_field_weights={
                    "SUSTAINABILITY": {
                        "Brand Values": 4.0,  # Core mission
                        "Core Features": 3.5,  # Recycled materials
                        "Marketing Tags": 3.2,  # Eco certifications
                        "Description": 2.8,  # Environmental stories
                        "Collection/Season": 2.0,  # Eco collections
                        "Target Segment": 1.8,  # Eco-conscious consumers
                    },
                    "PERFORMANCE": {
                        "Core Features": 3.8,  # Technical specs critical
                        "Marketing Tags": 3.2,  # Activity-specific tags
                        "Description": 2.8,  # Performance descriptions
                        "Target Segment": 2.5,  # Athlete segments
                        "Brand Values": 2.0,  # Performance values
                        "Name": 1.8,  # Performance product names
                    },
                    "WORNWEAR": {
                        "Brand Values": 3.8,  # Repair philosophy
                        "Core Features": 3.0,  # Durability features
                        "Marketing Tags": 2.5,  # Repair indicators
                        "Description": 2.3,  # Repair programs
                        "Target Segment": 2.0,  # Conscious consumers
                        "Name": 1.5,  # Product identification
                    },
                    "ENV_IMPACT": {
                        "Brand Values": 4.0,  # Environmental mission
                        "Core Features": 3.2,  # Impact measurements
                        "Marketing Tags": 2.8,  # Impact indicators
                        "Description": 2.5,  # Impact stories
                        "Collection/Season": 2.0,  # Impact collections
                        "Target Segment": 1.8,  # Environmental consumers
                    },
                    "PRODUCT_SPEC": {
                        "Core Features": 3.5,  # Technical specifications
                        "Marketing Tags": 2.8,  # Technical attributes
                        "Description": 2.5,  # Technical details
                        "Name": 2.0,  # Product identification
                        "Target Segment": 1.8,  # Activity segments
                        "Brand Values": 1.5,  # Technical values
                    },
                    "default": {
                        "Core Features": 2.8,  # Technical emphasis
                        "Brand Values": 2.5,  # Mission emphasis
                        "Marketing Tags": 2.2,  # Activity tags
                        "Description": 2.0,  # General relevance
                        "Name": 1.8,  # Product identification
                        "Target Segment": 1.5,  # Activity segments
                    },
                },
                entity_synonyms={
                    # Technical materials
                    "fleece": [
                        "synthetic fleece",
                        "recycled fleece",
                        "polartec fleece",
                        "sherpa fleece",
                    ],
                    "down": [
                        "recycled down",
                        "traceable down",
                        "goose down",
                        "fill power",
                    ],
                    "shell": [
                        "waterproof shell",
                        "breathable shell",
                        "3-layer shell",
                        "2.5-layer shell",
                    ],
                    "recycled": [
                        "recycled polyester",
                        "recycled nylon",
                        "recycled materials",
                        "post-consumer recycled",
                    ],
                    # Activity-specific
                    "hiking": ["trekking", "backpacking", "trail", "mountaineering"],
                    "climbing": [
                        "alpinism",
                        "rock climbing",
                        "ice climbing",
                        "bouldering",
                    ],
                    "skiing": [
                        "snowboarding",
                        "winter sports",
                        "alpine",
                        "backcountry",
                    ],
                    # Sustainability terms
                    "sustainable": [
                        "eco-friendly",
                        "environmentally responsible",
                        "fair trade",
                        "organic",
                    ],
                    "durable": [
                        "long-lasting",
                        "built to last",
                        "lifetime",
                        "repairable",
                    ],
                    "responsible": [
                        "ethical",
                        "fair trade",
                        "b-corp",
                        "1% for the planet",
                    ],
                },
                reranking_factors={
                    "sustainability_bonus": 1.35,
                    "performance_bonus": 1.25,
                    "durability_bonus": 1.20,
                    "technical_specs_bonus": 1.18,
                    "environmental_bonus": 1.30,
                },
                specialized_keywords=[
                    "h2no",
                    "r1",
                    "r2",
                    "synchilla",
                    "houdini",
                    "torrentshell",
                    "nano puff",
                ],
                priority_intents=[
                    "SUSTAINABILITY",
                    "PERFORMANCE",
                    "WORNWEAR",
                    "ENV_IMPACT",
                ],
                semantic_emphasis_fields=[
                    "Brand Values",
                    "Core Features",
                    "Marketing Tags",
                    "Target Segment",
                ],
            ),
            "gap": BrandConfig(
                name="gap",
                intent_field_weights={
                    "DAILY_BASICS": {
                        "Marketing Tags": 3.5,  # Versatility indicators
                        "Target Segment": 3.2,  # Everyday consumers
                        "Description": 2.8,  # Versatility descriptions
                        "Core Features": 2.5,  # Comfort features
                        "Name": 2.2,  # Basic product names
                        "Price & Currency": 2.0,  # Value positioning
                    },
                    "PRICE_PROMO": {
                        "Price & Currency": 4.0,  # Direct pricing
                        "Marketing Tags": 2.8,  # Value indicators
                        "Availability": 2.5,  # Sale availability
                        "Name": 2.2,  # Product identification
                        "Description": 1.8,  # Value descriptions
                        "Target Segment": 1.5,  # Price-conscious segments
                    },
                    "FIT_ADVICE": {
                        "Core Features": 3.2,  # Fit specifications
                        "Marketing Tags": 2.8,  # Fit descriptors
                        "Description": 2.5,  # Fit guidance
                        "Target Segment": 2.3,  # Fit demographics
                        "Name": 2.0,  # Product identification
                        "Brand Values": 1.5,  # Fit philosophy
                    },
                    "STYLE_ADVICE": {
                        "Marketing Tags": 3.2,  # Style descriptors
                        "Target Segment": 2.8,  # Style demographics
                        "Description": 2.5,  # Style guidance
                        "Collection/Season": 2.2,  # Seasonal styling
                        "Name": 2.0,  # Style-relevant names
                        "Core Features": 1.8,  # Style features
                    },
                    "AVAILABILITY_CHECK": {
                        "Availability": 3.8,  # Direct availability
                        "Name": 2.5,  # Product identification
                        "Collection/Season": 2.2,  # Seasonal availability
                        "Marketing Tags": 2.0,  # Availability indicators
                        "Price & Currency": 1.8,  # Price affects availability
                        "Target Segment": 1.5,  # Demographic availability
                    },
                    "default": {
                        "Name": 2.5,  # Product identification
                        "Marketing Tags": 2.2,  # General attributes
                        "Description": 2.0,  # General relevance
                        "Core Features": 1.8,  # Basic features
                        "Target Segment": 1.6,  # General demographics
                        "Price & Currency": 1.4,  # Value consideration
                    },
                },
                entity_synonyms={
                    # Basic clothing
                    "jeans": [
                        "denim",
                        "straight jeans",
                        "skinny jeans",
                        "slim jeans",
                        "relaxed jeans",
                    ],
                    "khakis": ["chinos", "dress pants", "work pants", "casual pants"],
                    "tshirt": ["t-shirt", "tee", "basic tee", "crew neck", "v-neck"],
                    "hoodie": ["sweatshirt", "pullover", "zip hoodie", "fleece hoodie"],
                    # Comfort descriptors
                    "comfortable": ["cozy", "soft", "relaxed", "easy", "breathable"],
                    "versatile": [
                        "multi-purpose",
                        "all-occasion",
                        "day-to-night",
                        "mix-and-match",
                    ],
                    "basic": [
                        "essential",
                        "staple",
                        "classic",
                        "timeless",
                        "fundamental",
                    ],
                    "casual": [
                        "everyday",
                        "relaxed",
                        "informal",
                        "weekend",
                        "laid-back",
                    ],
                    # Value terms
                    "affordable": [
                        "budget-friendly",
                        "reasonably priced",
                        "good value",
                        "cost-effective",
                    ],
                    "quality": ["well-made", "durable", "long-lasting", "reliable"],
                },
                reranking_factors={
                    "versatility_bonus": 1.20,
                    "comfort_bonus": 1.18,
                    "value_bonus": 1.22,
                    "family_friendly_bonus": 1.15,
                    "basics_bonus": 1.25,
                },
                specialized_keywords=["gap", "banana republic", "old navy", "athleta"],
                priority_intents=[
                    "DAILY_BASICS",
                    "PRICE_PROMO",
                    "FIT_ADVICE",
                    "STYLE_ADVICE",
                ],
                semantic_emphasis_fields=[
                    "Marketing Tags",
                    "Target Segment",
                    "Description",
                    "Name",
                ],
            ),
            "zara": BrandConfig(
                name="zara",
                intent_field_weights={
                    "TRENDSPOT": {
                        "Collection/Season": 3.8,  # Trend collections
                        "Marketing Tags": 3.5,  # Trend indicators
                        "Description": 2.8,  # Trend descriptions
                        "Name": 2.5,  # Trendy product names
                        "Target Segment": 2.2,  # Trend demographics
                        "Core Features": 2.0,  # Trend features
                    },
                    "STYLE_ADVICE": {
                        "Marketing Tags": 3.5,  # Style descriptors
                        "Collection/Season": 3.2,  # Seasonal styling
                        "Target Segment": 2.8,  # Style demographics
                        "Description": 2.5,  # Style guidance
                        "Name": 2.2,  # Style-relevant names
                        "Core Features": 2.0,  # Style features
                    },
                    "AVAILABILITY_CHECK": {
                        "Availability": 3.8,  # Stock status critical
                        "Collection/Season": 2.8,  # Seasonal availability
                        "Name": 2.5,  # Product identification
                        "Marketing Tags": 2.2,  # Availability indicators
                        "Price & Currency": 2.0,  # Price affects availability
                        "Target Segment": 1.8,  # Demographic availability
                    },
                    "RESTOCK": {
                        "Availability": 4.0,  # Restock information
                        "Collection/Season": 3.0,  # Seasonal restocks
                        "Name": 2.5,  # Product identification
                        "Marketing Tags": 2.2,  # Popular items
                        "Target Segment": 2.0,  # Demand demographics
                        "Price & Currency": 1.8,  # Restock pricing
                    },
                    "PRICE_PROMO": {
                        "Price & Currency": 3.8,  # Promotional pricing
                        "Marketing Tags": 2.8,  # Sale indicators
                        "Availability": 2.5,  # Sale availability
                        "Collection/Season": 2.2,  # Seasonal sales
                        "Name": 2.0,  # Product identification
                        "Target Segment": 1.8,  # Price-conscious segments
                    },
                    "default": {
                        "Collection/Season": 2.8,  # Trend emphasis
                        "Marketing Tags": 2.5,  # Fashion attributes
                        "Name": 2.2,  # Product identification
                        "Description": 2.0,  # General relevance
                        "Availability": 1.8,  # Stock relevance
                        "Target Segment": 1.6,  # Fashion demographics
                    },
                },
                entity_synonyms={
                    # Fashion trends
                    "trendy": [
                        "fashionable",
                        "on-trend",
                        "current",
                        "stylish",
                        "contemporary",
                    ],
                    "seasonal": [
                        "spring collection",
                        "summer collection",
                        "fall collection",
                        "winter collection",
                    ],
                    "runway": [
                        "catwalk",
                        "fashion week",
                        "designer inspired",
                        "high fashion",
                    ],
                    "contemporary": ["modern", "current", "up-to-date", "fresh", "new"],
                    # Fast fashion terms
                    "new arrival": ["latest", "just in", "fresh arrival", "newest"],
                    "limited": [
                        "limited edition",
                        "limited time",
                        "while supplies last",
                        "exclusive",
                    ],
                    "bestseller": ["popular", "trending", "hot item", "must-have"],
                    # Style categories
                    "workwear": [
                        "office wear",
                        "professional",
                        "business",
                        "corporate",
                    ],
                    "evening": ["night out", "party wear", "dressy", "formal"],
                    "weekend": ["casual", "relaxed", "leisure", "off-duty"],
                },
                reranking_factors={
                    "trend_relevance_bonus": 1.30,
                    "newness_bonus": 1.25,
                    "style_currency_bonus": 1.22,
                    "availability_urgency_bonus": 1.18,
                    "seasonal_relevance_bonus": 1.20,
                },
                specialized_keywords=[
                    "zara",
                    "new arrival",
                    "limited edition",
                    "trf",
                    "basic",
                    "premium",
                ],
                priority_intents=[
                    "TRENDSPOT",
                    "STYLE_ADVICE",
                    "AVAILABILITY_CHECK",
                    "RESTOCK",
                ],
                semantic_emphasis_fields=[
                    "Collection/Season",
                    "Marketing Tags",
                    "Name",
                    "Target Segment",
                ],
            ),
        }

    def get_config(self, brand: str) -> BrandConfig:
        """Get brand-specific configuration"""
        return self._configs.get(brand.lower(), self._configs["gap"])  # Gap as default

    def get_intent_label(self, intent_id: Union[int, str]) -> str:
        """Convert intent ID to string label"""
        if isinstance(intent_id, str):
            return intent_id
        return self._intent_id_map.get(int(intent_id), "default")

    def get_field_weights(self, brand: str, intent_label: str) -> Dict[str, float]:
        """Get field weights for brand and intent combination"""
        config = self.get_config(brand)
        return config.intent_field_weights.get(
            intent_label, config.intent_field_weights["default"]
        )

    def get_intent_description(self, intent_id: Union[int, str]) -> str:
        """Get descriptive text for an intent to help with semantic matching"""
        intent_descriptions = {
            "PRODUCT_SPEC": "detailed product specifications, technical features, materials, dimensions, and construction details",
            "CRAFTSMANSHIP": "artisanal construction methods, heritage techniques, quality markers, handmade details, traditional craftsmanship",
            "SUSTAINABILITY": "environmental responsibility, eco-friendly materials, sustainable production, recycled content, ethical manufacturing",
            "EXCLUSIVITY": "limited editions, special collections, VIP access, rare items, collector pieces, exclusive availability",
            "PERFORMANCE": "technical performance, durability testing, weather resistance, activity-specific features, functional design",
            "STYLE_ADVICE": "fashion guidance, styling tips, outfit coordination, trend advice, personal style recommendations",
            "PRICE_INQUIRY": "pricing information, cost details, value propositions, budget options, promotional offers",
            "AVAILABILITY_CHECK": "stock status, inventory levels, store availability, online availability, restock information",
            "COMPARISON": "product comparisons, feature differences, competitive analysis, alternative options, pros and cons",
            "PERSONALIZE": "customization options, monogramming, bespoke services, made-to-measure, personal shopping",
            "PRICE_PROMO": "sales, discounts, promotional pricing, special offers, limited-time deals",
            "BUNDLES": "product bundles, complete outfits, coordinated sets, package deals, related items",
            "RESTOCK": "restock notifications, back-in-stock alerts, availability updates, inventory replenishment",
            "FIT_ADVICE": "sizing guidance, fit recommendations, measurements, comfort considerations, size charts",
            "CROSS_SELL": "related products, complementary items, complete the look, additional recommendations",
            "DAILY_BASICS": "wardrobe essentials, everyday items, versatile pieces, basic staples, foundational garments",
            "TRENDSPOT": "latest trends, fashion-forward items, runway influences, seasonal highlights, current styles",
            "CARE_INSTR": "care instructions, maintenance guidance, cleaning recommendations, storage tips, longevity advice",
            "WORNWEAR": "repair services, alteration options, wear-and-tear solutions, product longevity, maintenance",
            "ENV_IMPACT": "environmental impact, carbon footprint, sustainability metrics, ecological effects, green initiatives",
            "SHIPPING_INFO": "shipping options, delivery information, shipping costs, delivery times, logistics",
            "RETURNS_POLICY": "return policy, exchange options, refund process, warranty information, customer protection",
            "default": "general product information, basic features, standard details, common attributes",
        }

        intent_label = self.get_intent_label(intent_id)
        return intent_descriptions.get(intent_label, intent_descriptions["default"])


# Global brand config manager
brand_config_manager = BrandConfigManager()


class EntityProcessor:
    """Handles entity expansion and preprocessing with brand-specific synonyms"""

    def __init__(self, brand_config: BrandConfig):
        self.brand_config = brand_config

    def expand_entities(self, entities: List[str]) -> List[str]:
        """Expand entities with brand-specific synonyms"""
        if not entities:
            return []

        expanded_entities = list(entities)  # Start with original entities

        # Apply brand-specific synonyms
        for entity in entities:
            entity_lower = entity.lower()
            for base_term, synonyms in self.brand_config.entity_synonyms.items():
                if base_term in entity_lower:
                    expanded_entities.extend(synonyms)

        return list(set(expanded_entities))  # Remove duplicates


class ProductTextExtractor:
    """Unified product text extraction with configurable field weighting"""

    def __init__(self, brand_config: BrandConfig):
        self.brand_config = brand_config

    def extract_field_content(self, product: Product, field_name: str) -> str:
        """Extract and normalize content from a specific product field"""
        field_value = product.get(field_name, "")

        # Handle different field types
        if isinstance(field_value, list):
            # List fields like Marketing Tags, Brand Values
            field_text = " ".join(str(item) for item in field_value).lower()
        elif isinstance(field_value, dict):
            # Nested fields like Price & Currency
            if field_name == "Price & Currency":
                # Extract price information
                price_parts = []
                if "MSRP" in field_value and field_value["MSRP"]:
                    price_parts.append(
                        f"{field_value['MSRP']} {field_value.get('Currency', '')}"
                    )
                if "SalePrice" in field_value and field_value["SalePrice"]:
                    price_parts.append(
                        f"sale {field_value['SalePrice']} {field_value.get('Currency', '')}"
                    )
                field_text = " ".join(price_parts).lower()
            else:
                # Generic dict handling - join all values
                field_text = " ".join(str(v) for v in field_value.values() if v).lower()
        else:
            # Simple string fields
            field_text = str(field_value).lower()

        return field_text

    def create_enhanced_product_text(
        self, product: Product, intent_description: str = ""
    ) -> str:
        """Create enhanced product text for semantic matching with brand-specific emphasis and intent context"""
        text_parts = []

        # Add intent description first for context (if provided)
        if intent_description.strip():
            text_parts.append(intent_description)

        # Use brand-specific semantic emphasis fields
        for field_name in self.brand_config.semantic_emphasis_fields:
            field_content = self.extract_field_content(product, field_name)
            if field_content.strip():
                # Add emphasis by duplicating important fields
                if field_name in ["Name", "Marketing Tags"]:
                    text_parts.extend([field_content, field_content])  # Double weight
                else:
                    text_parts.append(field_content)

        # Add other important fields
        other_fields = [
            "Description",
            "Core Features",
            "Target Segment",
            "Collection/Season",
        ]
        for field_name in other_fields:
            if field_name not in self.brand_config.semantic_emphasis_fields:
                field_content = self.extract_field_content(product, field_name)
                if field_content.strip():
                    text_parts.append(field_content)

        return " ".join(text_parts)

    def get_searchable_text(self, product: Product) -> str:
        """Get all searchable text from a product for exact matching"""
        searchable_fields = [
            product.get("Name", ""),
            product.get("Description", ""),
            " ".join(product.get("Marketing Tags", [])),
            " ".join(product.get("Brand Values", [])),
            product.get("Target Segment", ""),
            product.get("Collection/Season", ""),
            product.get("Core Features", ""),
        ]

        return " ".join(str(field) for field in searchable_fields).lower()


class MatchingEngine:
    """Unified matching engine with configurable scoring thresholds"""

    def __init__(self, brand_config: BrandConfig):
        self.brand_config = brand_config

    @staticmethod
    def compute_fuzzy_similarity(
        text1: str, text2: str, threshold: float = 0.8
    ) -> float:
        """Compute fuzzy similarity between two text strings using multiple methods"""
        from difflib import SequenceMatcher

        # Normalize texts
        text1 = text1.lower().strip()
        text2 = text2.lower().strip()

        if not text1 or not text2:
            return 0.0

        # Method 1: Exact match
        if text1 == text2:
            return 1.0

        # Method 2: One contains the other
        if text1 in text2 or text2 in text1:
            return 0.9

        # Method 3: SequenceMatcher similarity
        similarity = SequenceMatcher(None, text1, text2).ratio()

        # Method 4: Token-based similarity for multi-word terms
        tokens1 = set(text1.split())
        tokens2 = set(text2.split())

        if tokens1 and tokens2:
            token_similarity = len(tokens1 & tokens2) / len(tokens1 | tokens2)
            similarity = max(similarity, token_similarity)

        return similarity if similarity >= threshold else 0.0

    def calculate_entity_match_score(self, entity: str, text: str) -> float:
        """Calculate match score for entity against text using multi-tier approach"""
        entity_lower = entity.lower()

        # Method 1: Exact word boundary match (highest score)
        if re.search(rf"\b{re.escape(entity_lower)}\b", text):
            return MatchType.EXACT_MATCH.value

        # Method 2: Fuzzy substring match (medium score)
        fuzzy_score = self.compute_fuzzy_similarity(entity_lower, text, threshold=0.6)
        if fuzzy_score > 0:
            return fuzzy_score * MatchType.FUZZY_MATCH.value

        # Method 3: Partial word match for compound terms (low score)
        if len(entity_lower) > 4 and entity_lower in text:
            return MatchType.PARTIAL_MATCH.value

        return 0.0

    def apply_brand_specific_reranking(
        self, product: Product, base_score: float, query: str
    ) -> float:
        """Apply brand-specific reranking factors"""
        enhanced_score = base_score
        query_lower = query.lower()

        # Apply brand-specific bonuses
        for keyword in self.brand_config.specialized_keywords:
            if keyword.lower() in query_lower:
                product_text = " ".join(
                    [
                        product.get("Name", ""),
                        " ".join(product.get("Marketing Tags", [])),
                        product.get("Description", ""),
                    ]
                ).lower()

                if keyword.lower() in product_text:
                    enhanced_score *= self.brand_config.reranking_factors.get(
                        f"{keyword}_bonus", 1.1
                    )

        # Apply general reranking factors based on query content
        product_name = product.get("Name", "").lower()
        marketing_tags = " ".join(product.get("Marketing Tags", [])).lower()
        brand_values = " ".join(product.get("Brand Values", [])).lower()

        # Name match bonus
        if any(word in product_name for word in query_lower.split() if len(word) > 3):
            enhanced_score *= 1.2

        # Marketing tags alignment
        tag_matches = sum(
            1
            for word in query_lower.split()
            if len(word) > 3 and word in marketing_tags
        )
        if tag_matches > 0:
            enhanced_score *= 1 + tag_matches * 0.1

        # Brand-specific keyword bonuses
        for factor_name, multiplier in self.brand_config.reranking_factors.items():
            if self._check_reranking_condition(factor_name, query_lower, product):
                enhanced_score *= multiplier

        return enhanced_score

    def _check_reranking_condition(
        self, factor_name: str, query_lower: str, product: Product
    ) -> bool:
        """Check if reranking condition is met for specific factor"""
        product_text = " ".join(
            [
                product.get("Name", ""),
                " ".join(product.get("Marketing Tags", [])),
                " ".join(product.get("Brand Values", [])),
                product.get("Description", ""),
            ]
        ).lower()

        condition_mappings = {
            "luxury_keywords_bonus": ["luxury", "exclusive", "premium", "designer"],
            "craftsmanship_bonus": [
                "handcrafted",
                "artisanal",
                "made in italy",
                "heritage",
            ],
            "exclusivity_bonus": ["limited", "exclusive", "rare", "special"],
            "sustainability_bonus": [
                "sustainable",
                "eco",
                "recycled",
                "organic",
                "environmental",
            ],
            "performance_bonus": [
                "performance",
                "technical",
                "waterproof",
                "breathable",
            ],
            "durability_bonus": ["durable", "lasting", "quality", "repair"],
            "trend_relevance_bonus": ["trend", "fashionable", "current", "new"],
            "versatility_bonus": ["versatile", "basic", "essential", "everyday"],
        }

        keywords = condition_mappings.get(factor_name, [])
        return any(
            (keyword in query_lower and keyword in product_text) for keyword in keywords
        )


class BaseRetriever(ABC):
    """Abstract base class for all retrieval strategies with comprehensive improvements"""

    def __init__(self, brand: str, catalog: Catalog, top_k: int = 5):
        self.brand = brand.lower()
        self.catalog = catalog
        self.top_k = top_k
        self.brand_config = brand_config_manager.get_config(self.brand)

        # Initialize improvement components
        self.entity_processor = EntityProcessor(self.brand_config)
        self.text_extractor = ProductTextExtractor(self.brand_config)
        self.matching_engine = MatchingEngine(self.brand_config)

        # PHASE 1 IMPROVEMENTS
        self.conceptual_mapper = ConceptualAttributeMapper(self.brand)
        self.hierarchical_matcher = HierarchicalEntityMatcher(self.brand)
        self.query_intent_fusion = QueryIntentFusionEngine(self.brand)

        # PHASE 2 IMPROVEMENTS
        self.multistage_pipeline = MultiStageMatchingPipeline(
            self.brand, self.matching_engine
        )
        self.contextual_expander = ContextualQueryExpander(self.brand)

        # PHASE 3 IMPROVEMENTS - Get adaptive weights from global tracker
        self.performance_tracker = global_performance_tracker

        logger.info(
            f"Enhanced BaseRetriever initialized | brand: {self.brand} | catalog_size: {len(self.catalog)}"
        )

    @abstractmethod
    def retrieve(self, **kwargs) -> List[Tuple[Product, float]]:
        """Abstract method for retrieval implementation"""
        pass

    def _ensure_distinct_product_names(
        self, scored_products: List[Tuple[Product, float]]
    ) -> List[Tuple[Product, float]]:
        """
        Deduplicate by product name and ensure we return top_k distinct product names.
        For each unique product name, keep the highest scoring variant.
        """
        # Log original product names for visibility
        original_names = [
            f"{product.get('Name', 'Unknown')} (ID: {product.get('Product ID', 'N/A')}, Score: {score:.3f})"
            for product, score in scored_products[:10]  # Show top 10 for brevity
        ]

        # Sort by score descending first
        scored_products.sort(key=lambda x: x[1], reverse=True)

        seen_names = set()
        deduplicated_results = []
        removed_duplicates = []

        # First pass: collect highest scoring product for each unique name
        for product, score in scored_products:
            product_name = product.get("Name", "").strip().lower()
            if product_name and product_name not in seen_names:
                seen_names.add(product_name)
                deduplicated_results.append((product, score))

                # Stop if we have enough distinct names
                if len(deduplicated_results) >= self.top_k:
                    break
            elif product_name in seen_names:
                # Track removed duplicates for logging
                removed_duplicates.append(
                    f"{product.get('Name', 'Unknown')} (ID: {product.get('Product ID', 'N/A')}, Score: {score:.3f})"
                )

        # If we still don't have enough distinct names, fill with remaining products
        # that have different names (even if similar)
        if len(deduplicated_results) < self.top_k and len(deduplicated_results) < len(
            self.catalog
        ):
            existing_product_ids = {
                product.get("Product ID", id(product))
                for product, _ in deduplicated_results
            }

            for product in self.catalog:
                if len(deduplicated_results) >= self.top_k:
                    break

                product_id = product.get("Product ID", id(product))
                product_name = product.get("Name", "").strip().lower()

                if (
                    product_id not in existing_product_ids
                    and product_name not in seen_names
                ):
                    # Assign a low score to ensure these are ranked last
                    deduplicated_results.append((product, 0.001))
                    seen_names.add(product_name)

        # Log final deduplicated names for visibility
        final_names = [
            f"{product.get('Name', 'Unknown')} (ID: {product.get('Product ID', 'N/A')}, Score: {score:.3f})"
            for product, score in deduplicated_results
        ]

        # Detailed logging with actual product names
        if removed_duplicates:
            logger.info(
                f"🔄 NAME DEDUPLICATION APPLIED | "
                f"Original: {len(scored_products)} products -> Final: {len(deduplicated_results)} distinct names | "
                f"Removed {len(removed_duplicates)} duplicates"
            )
            logger.info(f"   📦 BEFORE: {original_names}")
            logger.info(f"   ✅ AFTER:  {final_names}")
            if len(removed_duplicates) <= 5:  # Show removed duplicates if not too many
                logger.info(f"   ❌ REMOVED: {removed_duplicates}")
            else:
                logger.info(
                    f"   ❌ REMOVED: {removed_duplicates[:3]} ... and {len(removed_duplicates)-3} more"
                )
        else:
            logger.info(
                f"✨ NO DEDUPLICATION NEEDED | "
                f"All {len(scored_products)} products already have distinct names | "
                f"Returning top {len(deduplicated_results)}"
            )
            logger.info(f"   📦 PRODUCTS: {final_names}")

        return deduplicated_results

    def _ensure_minimum_results(
        self, scored_products: List[Tuple[Product, float]]
    ) -> List[Tuple[Product, float]]:
        """Ensure we always return top_k results, even if scores are low or zero"""
        if len(scored_products) < self.top_k and len(scored_products) < len(
            self.catalog
        ):
            # Add remaining products with very low scores to ensure we return top_k
            existing_product_ids = {
                product.get("Product ID", id(product)) for product, _ in scored_products
            }

            for product in self.catalog:
                if len(scored_products) >= self.top_k:
                    break

                product_id = product.get("Product ID", id(product))
                if product_id not in existing_product_ids:
                    # Assign a very small score (0.001) to ensure they are ranked lowest
                    scored_products.append((product, 0.001))

        return scored_products

    def _apply_comprehensive_enhancements(
        self,
        query: str,
        intent_label: str,
        intent_description: str,
        entities: List[str],
    ) -> Dict[str, Any]:
        """Apply all comprehensive enhancements and return enhanced context"""
        enhancements = {}

        # PHASE 1: Enhanced query-intent fusion
        enhancements["enhanced_query_context"] = (
            self.query_intent_fusion.create_enhanced_query_context(
                query, intent_label, intent_description
            )
        )

        # PHASE 1: Hierarchical entity expansion
        if entities:
            expanded_entities = []
            for entity in entities:
                hierarchical_expansion = (
                    self.hierarchical_matcher.expand_entity_hierarchically(entity)
                )
                expanded_entities.extend(hierarchical_expansion)
            enhancements["expanded_entities"] = list(set(expanded_entities))
        else:
            enhancements["expanded_entities"] = entities

        # PHASE 2: Contextual query expansion
        enhancements["contextually_expanded_query"] = (
            self.contextual_expander.expand_query_contextually(
                query, intent_label, entities
            )
        )

        # PHASE 1: Extract conceptual attributes from all products (for semantic matching)
        enhancements["product_concepts"] = {}
        for i, product in enumerate(self.catalog):
            concepts = self.conceptual_mapper.extract_conceptual_attributes(product)
            enhancements["product_concepts"][i] = concepts

        # PHASE 3: Get adaptive weights based on performance history
        strategy_name = (
            self.__class__.__name__.lower()
            .replace("retriever", "")
            .replace("enhanced", "")
        )
        enhancements["adaptive_weights"] = (
            self.performance_tracker.get_adaptive_weights(
                self.brand, strategy_name, intent_label
            )
        )

        return enhancements

    def _record_performance(
        self,
        strategy: str,
        intent: str,
        query: str,
        results: List[Tuple[Product, float]],
    ):
        """Record performance for learning-based optimization"""
        self.performance_tracker.record_retrieval_performance(
            strategy=strategy,
            brand=self.brand,
            intent=intent,
            query=query,
            retrieved_items=results,
        )


class S1ExactMatchRetriever(BaseRetriever):
    """S1: Enhanced Exact Match with comprehensive improvements and multi-stage pipeline"""

    def retrieve(
        self,
        named_entities: List[str],
        intent_description: str = "",
        query: str = "",
        intent_label: str = "default",
        **kwargs,
    ) -> List[Tuple[Product, float]]:
        logger.info(
            f"S1 enhanced retrieval | brand: {self.brand} | entities: {len(named_entities)} | catalog: {len(self.catalog)}"
        )
        start_time = time.time()

        # Apply comprehensive enhancements
        enhancements = self._apply_comprehensive_enhancements(
            query or " ".join(named_entities),
            intent_label,
            intent_description,
            named_entities,
        )

        # Use enhanced entities and query context
        enhanced_entities = enhancements["expanded_entities"]
        enhanced_query_context = enhancements["enhanced_query_context"]
        adaptive_weights = enhancements["adaptive_weights"]

        # CRITICAL FIX: Don't return empty if no entities - use fallback strategy
        if not enhanced_entities:
            logger.info("S1 no entities provided - using intent description fallback")
            # Fallback: If no entities, try to extract basic keywords from intent description
            if intent_description.strip():
                # Extract potential entities from intent description
                fallback_entities = re.findall(
                    r"\b\w{4,}\b", intent_description.lower()
                )
                enhanced_entities = fallback_entities[:5]  # Limit to top 5 words
                logger.info(f"S1 fallback entities from intent: {enhanced_entities}")

            if not enhanced_entities:
                # Last resort: return all products with very low scores
                logger.info(
                    "S1 ultimate fallback - returning all products with minimal scores"
                )
                scored_products = [(product, 0.001) for product in self.catalog]
                scored_products.sort(key=lambda x: x[1], reverse=True)
                final_results = scored_products[: self.top_k]
                self._record_performance("s1", intent_label, query or "", final_results)
                return final_results

        # PHASE 2 IMPROVEMENT: Use multi-stage matching pipeline
        pipeline_results = self.multistage_pipeline.execute_pipeline(
            enhanced_entities, enhanced_query_context, self.catalog
        )

        # Convert pipeline results to product-score pairs and apply adaptive weighting
        scored_products = []
        stage_weight_map = {
            "exact": adaptive_weights.get("exact_matching", 0.4),
            "semantic_strong": adaptive_weights.get("semantic_matching", 0.3),
            "fuzzy_moderate": adaptive_weights.get("fuzzy_matching", 0.2),
            "weak_fallback": adaptive_weights.get("fallback_matching", 0.1),
        }

        for product, base_score, stage_type in pipeline_results:
            # Apply stage-specific weighting
            stage_weight = stage_weight_map.get(stage_type, 0.1)
            weighted_score = base_score * stage_weight

            # PHASE 1 IMPROVEMENT: Apply conceptual attribute matching bonus
            product_concepts = self.conceptual_mapper.extract_conceptual_attributes(
                product
            )

            # Bonus for conceptual alignment
            concept_bonus = 0.0
            for concept in product_concepts:
                if any(
                    concept_word in enhanced_query_context.lower()
                    for concept_word in concept.split("_")
                ):
                    concept_bonus += 0.1

            final_score = weighted_score + min(concept_bonus, 0.3)  # Cap concept bonus

            # Apply brand-specific reranking
            enhanced_score = self.matching_engine.apply_brand_specific_reranking(
                product, max(final_score, 0.01), enhanced_query_context
            )
            scored_products.append((product, enhanced_score))

        # CRITICAL FIX: Always ensure we have top_k results with distinct names
        scored_products = self._ensure_minimum_results(scored_products)

        # Ensure distinct product names and sort by score
        results = self._ensure_distinct_product_names(scored_products)

        # Record performance for learning
        self._record_performance(
            "s1", intent_label, query or " ".join(named_entities), results
        )

        total_time = time.time() - start_time
        logger.info(
            f"S1 enhanced retrieval completed | total_scored: {len(scored_products)} | "
            f"returned: {len(results)} | time: {total_time:.4f}s | "
            f"pipeline_stages_used: {len(set(stage for _, _, stage in pipeline_results))}"
        )

        return results


class S2IntentWeightedRetriever(BaseRetriever):
    """S2: Enhanced Intent-Weighted Field Match with comprehensive improvements and dynamic field weighting"""

    def retrieve(
        self,
        intent_label: str,
        named_entities: List[str],
        query: str = "",
        intent_description: str = "",
        **kwargs,
    ) -> List[Tuple[Product, float]]:
        logger.info(
            f"S2 enhanced retrieval | brand: {self.brand} | intent: {intent_label} | entities: {len(named_entities)}"
        )
        start_time = time.time()

        # Apply comprehensive enhancements
        enhancements = self._apply_comprehensive_enhancements(
            query, intent_label, intent_description, named_entities
        )

        # Use enhanced entities and query context
        enhanced_entities = enhancements["expanded_entities"]
        enhanced_query_context = enhancements["enhanced_query_context"]
        contextually_expanded_query = enhancements["contextually_expanded_query"]
        adaptive_weights = enhancements["adaptive_weights"]

        # CRITICAL FIX: Don't return empty if no entities - use fallback strategy
        if not enhanced_entities:
            logger.info(
                "S2 no entities provided - using contextually expanded query fallback"
            )
            # Fallback: Extract entities from contextually expanded query
            fallback_text = contextually_expanded_query
            if fallback_text:
                # Extract potential entities from expanded text
                fallback_entities = re.findall(r"\b\w{3,}\b", fallback_text.lower())
                # Filter out common stop words
                stop_words = {
                    "the",
                    "and",
                    "for",
                    "with",
                    "that",
                    "this",
                    "are",
                    "can",
                    "you",
                    "have",
                }
                enhanced_entities = [
                    e for e in fallback_entities if e not in stop_words
                ][:8]
                logger.info(
                    f"S2 fallback entities from expanded query: {enhanced_entities}"
                )

            if not enhanced_entities:
                # Last resort: return all products with very low scores
                logger.info(
                    "S2 ultimate fallback - returning all products with minimal scores"
                )
                scored_products = [(product, 0.001) for product in self.catalog]
                scored_products.sort(key=lambda x: x[1], reverse=True)
                final_results = scored_products[: self.top_k]
                self._record_performance("s2", intent_label, query, final_results)
                return final_results

        # PHASE 1 IMPROVEMENT: Get enhanced dynamic field weights
        field_weights = self.get_enhanced_dynamic_field_weights(
            intent_label,
            enhanced_entities,
            contextually_expanded_query,
            adaptive_weights,
        )
        logger.debug(
            f"Enhanced field weights | top_3: {sorted(field_weights.items(), key=lambda x: x[1], reverse=True)[:3]}"
        )

        scored_products = []

        for i, product in enumerate(self.catalog):
            score = 0.0

            # PHASE 1 IMPROVEMENT: Get product conceptual attributes
            product_concepts = enhancements["product_concepts"][i]

            # Score based on weighted field matches with conceptual enhancement
            for field_name, weight in field_weights.items():
                field_text = self.text_extractor.extract_field_content(
                    product, field_name
                )

                # Add enhanced context to field text
                if field_text.strip() and enhanced_query_context.strip():
                    field_text += " " + enhanced_query_context.lower()

                if not field_text.strip():
                    continue

                # Calculate field score using enhanced entity matches
                field_score = 0.0
                for entity in enhanced_entities:
                    match_score = self.matching_engine.calculate_entity_match_score(
                        entity, field_text
                    )
                    field_score += match_score

                # PHASE 1 IMPROVEMENT: Add conceptual attribute matching
                concept_score = 0.0
                for concept in product_concepts:
                    if any(
                        concept_word in enhanced_query_context.lower()
                        for concept_word in concept.split("_")
                    ):
                        concept_score += 0.15

                combined_field_score = field_score + min(
                    concept_score, 0.3
                )  # Cap concept bonus
                score += combined_field_score * weight

            # Apply brand-specific reranking with enhanced context
            enhanced_score = self.matching_engine.apply_brand_specific_reranking(
                product, max(score, 0.01), contextually_expanded_query
            )
            scored_products.append((product, enhanced_score))

        # CRITICAL FIX: Always ensure we have top_k results with distinct names
        scored_products = self._ensure_minimum_results(scored_products)

        # Ensure distinct product names and sort by score
        results = self._ensure_distinct_product_names(scored_products)

        # Record performance for learning
        self._record_performance("s2", intent_label, query, results)

        total_time = time.time() - start_time
        logger.info(
            f"S2 enhanced retrieval completed | total_scored: {len(scored_products)} | "
            f"returned: {len(results)} | time: {total_time:.4f}s | "
            f"enhanced_entities: {len(enhanced_entities)} | contextual_expansion: enabled"
        )

        return results

    def get_enhanced_dynamic_field_weights(
        self,
        intent_label: str,
        enhanced_entities: List[str],
        contextual_query: str,
        adaptive_weights: Dict[str, float],
    ) -> Dict[str, float]:
        """Calculate enhanced brand-specific dynamic field weights with adaptive adjustments"""
        # Start with base dynamic weights
        base_weights = self.get_dynamic_field_weights(
            intent_label, enhanced_entities, contextual_query
        )

        # Apply adaptive weight adjustments based on performance history
        enhanced_weights = base_weights.copy()

        # Boost weights for high-performing matching types
        exact_boost = adaptive_weights.get("exact_matching", 0.3)
        semantic_boost = adaptive_weights.get("semantic_matching", 0.4)

        # Apply boosts to relevant field weights
        for field_name in enhanced_weights:
            if field_name in [
                "Name",
                "Core Features",
            ]:  # Fields that benefit from exact matching
                enhanced_weights[field_name] *= 1 + exact_boost * 0.5
            elif field_name in [
                "Description",
                "Marketing Tags",
            ]:  # Fields that benefit from semantic matching
                enhanced_weights[field_name] *= 1 + semantic_boost * 0.5

        # Normalize weights to maintain relative balance
        total_weight = sum(enhanced_weights.values())
        if total_weight > 0:
            enhanced_weights = {
                k: v / total_weight * len(enhanced_weights)
                for k, v in enhanced_weights.items()
            }

        return enhanced_weights

    def get_dynamic_field_weights(
        self, intent_label: str, named_entities: List[str], query: str
    ) -> Dict[str, float]:
        """Calculate brand-specific dynamic field weights"""
        # Convert intent to string if it's numeric
        intent_key = brand_config_manager.get_intent_label(intent_label)

        # Start with brand-specific base weights for this intent
        base_weights = brand_config_manager.get_field_weights(
            self.brand, intent_key
        ).copy()

        # Apply dynamic adjustments based on query content
        query_lower = query.lower()
        entity_set = set(ent.lower() for ent in named_entities)

        # Brand-specific dynamic adjustments
        if self.brand == "gucci":
            self._apply_gucci_dynamic_weights(base_weights, query_lower, entity_set)
        elif self.brand == "patagonia":
            self._apply_patagonia_dynamic_weights(base_weights, query_lower, entity_set)
        elif self.brand == "gap":
            self._apply_gap_dynamic_weights(base_weights, query_lower, entity_set)
        elif self.brand == "zara":
            self._apply_zara_dynamic_weights(base_weights, query_lower, entity_set)

        return base_weights

    def _apply_gucci_dynamic_weights(
        self, weights: Dict[str, float], query_lower: str, entity_set: set
    ):
        """Apply Gucci-specific dynamic weight adjustments"""
        if any(
            word in query_lower
            for word in ["exclusive", "limited", "rare", "collector"]
        ):
            weights["Collection/Season"] = weights.get("Collection/Season", 1.0) * 1.3
            weights["Availability"] = weights.get("Availability", 1.0) * 1.2

        if any(
            word in query_lower
            for word in ["handcrafted", "artisanal", "heritage", "italian"]
        ):
            weights["Brand Values"] = weights.get("Brand Values", 1.0) * 1.3
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.2

        if any(
            word in query_lower
            for word in ["personalize", "customize", "monogram", "bespoke"]
        ):
            weights["Brand Values"] = weights.get("Brand Values", 1.0) * 1.4
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.2

    def _apply_patagonia_dynamic_weights(
        self, weights: Dict[str, float], query_lower: str, entity_set: set
    ):
        """Apply Patagonia-specific dynamic weight adjustments"""
        if any(
            word in query_lower
            for word in ["sustainable", "recycled", "eco", "environmental"]
        ):
            weights["Brand Values"] = weights.get("Brand Values", 1.0) * 1.4
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.3

        if any(
            word in query_lower
            for word in ["performance", "technical", "waterproof", "breathable"]
        ):
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.3
            weights["Marketing Tags"] = weights.get("Marketing Tags", 1.0) * 1.2

        if any(
            word in query_lower
            for word in ["repair", "durable", "lifetime", "warranty"]
        ):
            weights["Brand Values"] = weights.get("Brand Values", 1.0) * 1.3
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.2

    def _apply_gap_dynamic_weights(
        self, weights: Dict[str, float], query_lower: str, entity_set: set
    ):
        """Apply Gap-specific dynamic weight adjustments"""
        if any(
            word in query_lower
            for word in ["basic", "essential", "versatile", "everyday"]
        ):
            weights["Marketing Tags"] = weights.get("Marketing Tags", 1.0) * 1.3
            weights["Target Segment"] = weights.get("Target Segment", 1.0) * 1.2

        if any(
            word in query_lower for word in ["comfortable", "fit", "size", "sizing"]
        ):
            weights["Core Features"] = weights.get("Core Features", 1.0) * 1.3
            weights["Marketing Tags"] = weights.get("Marketing Tags", 1.0) * 1.2

        if any(
            word in query_lower for word in ["sale", "deal", "discount", "affordable"]
        ):
            weights["Price & Currency"] = weights.get("Price & Currency", 1.0) * 1.4

    def _apply_zara_dynamic_weights(
        self, weights: Dict[str, float], query_lower: str, entity_set: set
    ):
        """Apply Zara-specific dynamic weight adjustments"""
        if any(word in query_lower for word in ["trend", "new", "latest", "current"]):
            weights["Collection/Season"] = weights.get("Collection/Season", 1.0) * 1.4
            weights["Marketing Tags"] = weights.get("Marketing Tags", 1.0) * 1.3

        if any(
            word in query_lower
            for word in ["available", "stock", "restock", "sold out"]
        ):
            weights["Availability"] = weights.get("Availability", 1.0) * 1.4
            weights["Collection/Season"] = weights.get("Collection/Season", 1.0) * 1.2

        if any(word in query_lower for word in ["style", "outfit", "look", "fashion"]):
            weights["Marketing Tags"] = weights.get("Marketing Tags", 1.0) * 1.3
            weights["Target Segment"] = weights.get("Target Segment", 1.0) * 1.2


class S3SemanticRetriever(BaseRetriever):
    """S3: Enhanced Fuzzy Text Similarity with brand-specific preprocessing and reranking"""

    def __init__(self, brand: str, catalog: Catalog, top_k: int = 5):
        super().__init__(brand, catalog, top_k)
        self._sbert_model = None
        self._cached_embeddings = {}

    def get_sbert_model(self):
        """Get cached SBERT model instance"""
        if self._sbert_model is None and SBERT_AVAILABLE:
            self._sbert_model = SentenceTransformer("all-mpnet-base-v2")
        return self._sbert_model

    def retrieve(
        self,
        query: str,
        intent_description: str = "",
        intent_label: str = "default",
        **kwargs,
    ) -> List[Tuple[Product, float]]:
        logger.info(
            f"S3 enhanced retrieval | brand: {self.brand} | query_length: {len(query)} | "
            f"catalog: {len(self.catalog)} | sbert_available: {SBERT_AVAILABLE}"
        )
        start_time = time.time()

        # Apply comprehensive enhancements
        enhancements = self._apply_comprehensive_enhancements(
            query, intent_label, intent_description, []  # S3 doesn't rely on entities
        )

        # Use enhanced query context
        enhanced_query_context = enhancements["enhanced_query_context"]
        contextually_expanded_query = enhancements["contextually_expanded_query"]
        adaptive_weights = enhancements["adaptive_weights"]

        if not SBERT_AVAILABLE:
            logger.info(
                "S3 using enhanced fallback text similarity (SBERT not available)"
            )
            return self._enhanced_fallback_text_similarity(
                contextually_expanded_query, intent_description, enhancements
            )

        model = self.get_sbert_model()
        if model is None:
            return self._enhanced_fallback_text_similarity(
                contextually_expanded_query, intent_description, enhancements
            )

        # PHASE 2 IMPROVEMENT: Preprocess query with contextual expansion
        processed_query = self.preprocess_query_for_embedding(
            contextually_expanded_query
        )
        logger.debug(
            f"Query preprocessing | original: {query[:50]}... | "
            f"contextually_expanded: {contextually_expanded_query[:50]}... | "
            f"processed: {processed_query[:50]}..."
        )

        # Enhanced cache key including contextual expansion
        catalog_key = hash(
            f"{self.brand}_{intent_label}_{contextually_expanded_query[:50]}_{str([p.get('Product ID', '') + p.get('Name', '') for p in self.catalog])}"
        )

        # Get or compute enhanced product embeddings with conceptual attributes
        if catalog_key not in self._cached_embeddings:
            logger.info(
                "S3 computing brand-specific enhanced product embeddings (not cached)"
            )
            embed_start = time.time()

            # PHASE 1 IMPROVEMENT: Create enhanced product texts with conceptual attributes
            product_texts = []
            for i, product in enumerate(self.catalog):
                # Base enhanced text
                enhanced_text = self.text_extractor.create_enhanced_product_text(
                    product, enhanced_query_context
                )

                # Add conceptual attributes for better semantic matching
                product_concepts = enhancements["product_concepts"][i]
                if product_concepts:
                    concept_text = " ".join(product_concepts)
                    enhanced_text += " " + concept_text

                product_texts.append(enhanced_text)

            try:
                embeddings = model.encode(product_texts, convert_to_tensor=True)
                self._cached_embeddings[catalog_key] = embeddings
                embed_time = time.time() - embed_start
                logger.info(
                    f"S3 enhanced embeddings computed and cached | products: {len(product_texts)} | time: {embed_time:.3f}s"
                )
            except Exception as e:
                logger.warning(
                    f"S3 enhanced embedding computation failed, using fallback: {e}"
                )
                return self._enhanced_fallback_text_similarity(
                    contextually_expanded_query, intent_description, enhancements
                )
        else:
            logger.info("S3 using cached enhanced product embeddings")

        product_embeddings = self._cached_embeddings[catalog_key]

        try:
            # Encode processed query
            query_embedding = model.encode([processed_query], convert_to_tensor=True)

            # PHASE 3 IMPROVEMENT: Compute similarities with adaptive weighting
            scored_products = self.compute_enhanced_semantic_similarity(
                query_embedding,
                product_embeddings,
                contextually_expanded_query,
                adaptive_weights,
                enhancements,
            )

            # CRITICAL FIX: Always ensure we have results
            if not scored_products:
                logger.warning("S3 no scored products - creating fallback scores")
                scored_products = [(product, 0.001) for product in self.catalog]

            # Ensure distinct product names and sort by score
            results = self._ensure_distinct_product_names(scored_products)

            # Record performance for learning
            self._record_performance("s3", intent_label, query, results)

            total_time = time.time() - start_time
            logger.info(
                f"S3 enhanced retrieval completed | products_scored: {len(scored_products)} | "
                f"returned: {len(results)} | time: {total_time:.4f}s | "
                f"contextual_expansion: enabled | conceptual_matching: enabled"
            )

            return results

        except Exception as e:
            logger.warning(
                f"S3 enhanced similarity computation failed, using fallback: {e}"
            )
            return self._enhanced_fallback_text_similarity(
                contextually_expanded_query, intent_description, enhancements
            )

    def preprocess_query_for_embedding(self, query: str) -> str:
        """Preprocess query to optimize it for semantic embedding"""
        # Remove unnecessary words that don't add semantic value
        stop_words = {
            "a",
            "an",
            "the",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
        }

        # Clean and normalize
        query = re.sub(r"\s+", " ", query.strip())

        # Keep only words that add semantic value
        words = query.split()
        filtered_words = []

        for word in words:
            word_lower = word.lower()
            # Keep the word if it's not a stop word OR if it's part of a compound term
            if word_lower not in stop_words or len(word) > 4:
                filtered_words.append(word)

        return " ".join(filtered_words)

    def compute_semantic_similarity_with_reranking(
        self, query_embedding, product_embeddings, query: str
    ) -> List[Tuple[Product, float]]:
        """Compute semantic similarity with brand-specific reranking factors"""
        import torch

        # Compute base cosine similarities
        if hasattr(torch, "cosine_similarity"):
            similarities = torch.cosine_similarity(query_embedding, product_embeddings)
            similarities = similarities.cpu().numpy()
        else:
            # Manual cosine similarity calculation
            query_norm = query_embedding / query_embedding.norm(dim=1, keepdim=True)
            product_norm = product_embeddings / product_embeddings.norm(
                dim=1, keepdim=True
            )
            similarities = (
                torch.mm(query_norm, product_norm.t()).squeeze(0).cpu().numpy()
            )

        # Create scored products with brand-specific reranking
        scored_products = []

        for i, (product, base_score) in enumerate(zip(self.catalog, similarities)):
            # Ensure minimum score to avoid zero scores
            enhanced_score = self.matching_engine.apply_brand_specific_reranking(
                product, max(float(base_score), 0.01), query
            )
            scored_products.append((product, enhanced_score))

        return scored_products

    def compute_enhanced_semantic_similarity(
        self,
        query_embedding,
        product_embeddings,
        query: str,
        adaptive_weights: Dict[str, float],
        enhancements: Dict[str, Any],
    ) -> List[Tuple[Product, float]]:
        """Compute enhanced semantic similarity with adaptive weighting and conceptual matching"""
        import torch

        # Compute base cosine similarities
        if hasattr(torch, "cosine_similarity"):
            similarities = torch.cosine_similarity(query_embedding, product_embeddings)
            similarities = similarities.cpu().numpy()
        else:
            # Manual cosine similarity calculation
            query_norm = query_embedding / query_embedding.norm(dim=1, keepdim=True)
            product_norm = product_embeddings / product_embeddings.norm(
                dim=1, keepdim=True
            )
            similarities = (
                torch.mm(query_norm, product_norm.t()).squeeze(0).cpu().numpy()
            )

        # Create scored products with enhanced reranking
        scored_products = []
        semantic_weight = adaptive_weights.get("semantic_matching", 0.7)

        for i, (product, base_score) in enumerate(zip(self.catalog, similarities)):
            # Apply adaptive semantic weighting
            weighted_score = float(base_score) * semantic_weight

            # PHASE 1 IMPROVEMENT: Add conceptual attribute matching bonus
            product_concepts = enhancements["product_concepts"][i]
            concept_bonus = 0.0

            for concept in product_concepts:
                if any(
                    concept_word in query.lower() for concept_word in concept.split("_")
                ):
                    concept_bonus += 0.12

            # Apply concept bonus with cap
            enhanced_score = weighted_score + min(concept_bonus, 0.4)

            # Apply brand-specific reranking
            final_score = self.matching_engine.apply_brand_specific_reranking(
                product, max(enhanced_score, 0.01), query
            )
            scored_products.append((product, final_score))

        return scored_products

    def _enhanced_fallback_text_similarity(
        self,
        query: str,
        intent_description: str = "",
        enhancements: Dict[str, Any] = None,
    ) -> List[Tuple[Product, float]]:
        """Enhanced fallback text similarity with brand-specific preprocessing and matching"""
        processed_query = self.preprocess_query_for_embedding(query)
        query_tokens = set(processed_query.lower().split())
        scored_products = []

        for i, product in enumerate(self.catalog):
            # Use brand-specific enhanced product text with intent context
            product_text = self.text_extractor.create_enhanced_product_text(
                product, intent_description
            )

            # PHASE 1 IMPROVEMENT: Add conceptual attributes if enhancements available
            if enhancements and "product_concepts" in enhancements:
                product_concepts = enhancements["product_concepts"][i]
                if product_concepts:
                    concept_text = " ".join(product_concepts)
                    product_text += " " + concept_text

            product_tokens = set(product_text.lower().split())

            # Calculate enhanced Jaccard similarity
            intersection = len(query_tokens & product_tokens)
            union = len(query_tokens | product_tokens)

            if union > 0:
                similarity = intersection / union
            else:
                similarity = 0.01  # Minimum similarity to avoid zero scores

            # PHASE 1 IMPROVEMENT: Add conceptual bonus if enhancements available
            concept_bonus = 0.0
            if enhancements and "product_concepts" in enhancements:
                product_concepts = enhancements["product_concepts"][i]
                for concept in product_concepts:
                    if any(
                        concept_word in query.lower()
                        for concept_word in concept.split("_")
                    ):
                        concept_bonus += 0.1

            base_score = similarity + min(concept_bonus, 0.3)

            # Apply brand-specific reranking factors
            enhanced_score = self.matching_engine.apply_brand_specific_reranking(
                product, base_score, query
            )
            scored_products.append((product, enhanced_score))

        # Ensure distinct product names and sort by score
        return self._ensure_distinct_product_names(scored_products)


class S4HybridRetriever(BaseRetriever):
    """S4: Enhanced Hybrid with comprehensive improvements, adaptive weighting and intelligent fusion"""

    def __init__(self, brand: str, catalog: Catalog, top_k: int = 5):
        super().__init__(brand, catalog, top_k)
        self.s2_retriever = S2IntentWeightedRetriever(brand, catalog, top_k)
        self.s3_retriever = S3SemanticRetriever(brand, catalog, top_k)

        # PHASE 3 IMPROVEMENT: Initialize dynamic strategy selector
        self.strategy_selector = DynamicStrategySelector(self.performance_tracker)

    def retrieve(
        self,
        query: str,
        intent_label: str,
        named_entities: List[str],
        intent_description: str = "",
        **kwargs,
    ) -> List[Tuple[Product, float]]:
        logger.info(
            f"S4 enhanced hybrid retrieval | brand: {self.brand} | query_length: {len(query)} | "
            f"entities: {len(named_entities)} | intent: {intent_label}"
        )
        start_time = time.time()

        # Apply comprehensive enhancements
        enhancements = self._apply_comprehensive_enhancements(
            query, intent_label, intent_description, named_entities
        )

        # Use enhanced context
        enhanced_query_context = enhancements["enhanced_query_context"]
        contextually_expanded_query = enhancements["contextually_expanded_query"]
        expanded_entities = enhancements["expanded_entities"]
        adaptive_weights = enhancements["adaptive_weights"]

        # PHASE 3 IMPROVEMENT: Use dynamic strategy selection for sub-strategies
        available_strategies = ["s2", "s3"]  # S4 uses S2 and S3 internally

        # Analyze query characteristics with enhanced context
        analysis = self.analyze_enhanced_query_characteristics(
            contextually_expanded_query,
            expanded_entities,
            intent_label,
            adaptive_weights,
        )

        # Use enhanced adaptive weights
        adaptive_s2_weight = analysis["recommended_s2_weight"]
        adaptive_s3_weight = analysis["recommended_s3_weight"]

        logger.debug(
            f"Enhanced query analysis | entity_richness: {analysis['entity_richness']:.2f} | "
            f"semantic_complexity: {analysis['semantic_complexity']:.2f} | "
            f"contextual_boost: {analysis.get('contextual_boost', 0):.2f} | "
            f"adaptive_weights: S2={adaptive_s2_weight:.2f}, S3={adaptive_s3_weight:.2f}"
        )

        # Get results from both strategies with extended top_k for better fusion
        extended_k = min(len(self.catalog), self.top_k * 3)

        # Update retrievers' top_k temporarily
        original_s2_top_k = self.s2_retriever.top_k
        original_s3_top_k = self.s3_retriever.top_k
        self.s2_retriever.top_k = extended_k
        self.s3_retriever.top_k = extended_k

        try:
            # Call enhanced S2 with expanded context
            s2_results = self.s2_retriever.retrieve(
                intent_label=intent_label,
                named_entities=expanded_entities,
                query=contextually_expanded_query,
                intent_description=enhanced_query_context,
            )

            # Call enhanced S3 with expanded context
            s3_results = self.s3_retriever.retrieve(
                query=contextually_expanded_query,
                intent_description=enhanced_query_context,
                intent_label=intent_label,
            )

        finally:
            # Restore original top_k values
            self.s2_retriever.top_k = original_s2_top_k
            self.s3_retriever.top_k = original_s3_top_k

        # CRITICAL FIX: Ensure we always have results
        if not s2_results and not s3_results:
            logger.warning(
                "S4 hybrid - both strategies returned empty, creating fallback results"
            )
            fallback_results = [(product, 0.001) for product in self.catalog]
            final_results = self._ensure_distinct_product_names(fallback_results)
            self._record_performance("s4", intent_label, query, final_results)
            return final_results

        # PHASE 3 IMPROVEMENT: Apply enhanced confidence-based fusion
        fused_results = self.apply_enhanced_confidence_fusion(
            s2_results,
            s3_results,
            adaptive_s2_weight,
            adaptive_s3_weight,
            enhancements,
            contextually_expanded_query,
        )

        # Ensure distinct product names and sort by score
        final_results = self._ensure_distinct_product_names(fused_results)

        # Record performance for learning
        self._record_performance("s4", intent_label, query, final_results)

        total_time = time.time() - start_time
        logger.info(
            f"S4 enhanced hybrid completed | s2_results: {len(s2_results)} | s3_results: {len(s3_results)} | "
            f"fused_results: {len(fused_results)} | returned: {len(final_results)} | "
            f"adaptive_weights: S2={adaptive_s2_weight:.2f}, S3={adaptive_s3_weight:.2f} | "
            f"contextual_expansion: enabled | conceptual_matching: enabled | "
            f"time: {total_time:.4f}s"
        )

        return final_results

    def analyze_enhanced_query_characteristics(
        self,
        contextual_query: str,
        expanded_entities: List[str],
        intent_label: str,
        adaptive_weights: Dict[str, float],
    ) -> Dict[str, float]:
        """Analyze enhanced query characteristics with comprehensive context"""
        analysis = {
            "entity_richness": (
                min(len(expanded_entities) / 5.0, 1.0) if expanded_entities else 0.0
            ),
            "query_specificity": min(
                len([w for w in contextual_query.split() if len(w) > 4]) / 3.0, 1.0
            ),
            "semantic_complexity": 0.0,
            "intent_clarity": 0.8 if intent_label != "default" else 0.3,
            "contextual_boost": 0.0,
        }

        # Measure enhanced semantic complexity
        complex_indicators = [
            "sophisticated",
            "embodies",
            "represents",
            "aesthetic",
            "philosophy",
            "heritage",
            "artisanal",
            "premium",
            "luxury",
            "performance",
            "sustainable",
        ]
        semantic_matches = sum(
            1
            for indicator in complex_indicators
            if indicator in contextual_query.lower()
        )
        analysis["semantic_complexity"] = min(semantic_matches / 3.0, 1.0)

        # Calculate contextual boost from expanded query
        original_words = set(
            contextual_query.split()[:20]
        )  # Approximate original query length
        total_words = set(contextual_query.split())
        if len(total_words) > len(original_words):
            analysis["contextual_boost"] = min(
                (len(total_words) - len(original_words)) / 10.0, 0.3
            )

        # Enhanced adaptive weighting with performance feedback
        entity_intent_factor = (
            analysis["entity_richness"] + analysis["intent_clarity"]
        ) / 2
        semantic_factor = analysis["semantic_complexity"] + analysis["contextual_boost"]

        # Brand-specific weight adjustments with performance influence
        performance_boost_s2 = adaptive_weights.get(
            "exact_matching", 0.3
        ) + adaptive_weights.get("fuzzy_matching", 0.2)
        performance_boost_s3 = adaptive_weights.get("semantic_matching", 0.4)

        if self.brand == "gucci":
            semantic_factor *= 1.2 * (1 + performance_boost_s3 * 0.3)
        elif self.brand == "patagonia":
            entity_intent_factor *= 1.2 * (1 + performance_boost_s2 * 0.3)
        elif self.brand == "zara":
            semantic_factor *= 1.15 * (1 + performance_boost_s3 * 0.2)

        # Adaptive weighting with bounds and performance feedback
        s2_weight = 0.3 + (entity_intent_factor * 0.4) + (performance_boost_s2 * 0.1)
        s3_weight = 0.3 + (semantic_factor * 0.4) + (performance_boost_s3 * 0.1)

        # Normalize to sum to 1.0
        total_weight = s2_weight + s3_weight
        analysis["recommended_s2_weight"] = s2_weight / total_weight
        analysis["recommended_s3_weight"] = s3_weight / total_weight

        return analysis

    def analyze_query_characteristics(
        self, query: str, named_entities: List[str], intent_label: str
    ) -> Dict[str, float]:
        """Analyze query characteristics with brand-specific considerations"""
        analysis = {
            "entity_richness": 0.0,
            "semantic_complexity": 0.0,
            "intent_specificity": 0.0,
            "recommended_s2_weight": 0.5,
            "recommended_s3_weight": 0.5,
        }

        query_lower = query.lower()

        # Factor 1: Entity richness (more entities = higher S2 weight)
        if named_entities:
            quality_entities = [
                e
                for e in named_entities
                if len(e) > 2 and e not in ["the", "and", "or"]
            ]
            analysis["entity_richness"] = min(len(quality_entities) / 5.0, 1.0)

        # Factor 2: Semantic complexity (complex language = higher S3 weight)
        # Brand-specific complexity indicators
        complexity_indicators = {
            "gucci": [
                "embodies",
                "sophisticated",
                "heritage",
                "artisanal",
                "couture",
                "savoir-faire",
            ],
            "patagonia": [
                "performance",
                "technical",
                "environmental",
                "sustainable",
                "responsibility",
            ],
            "gap": ["versatile", "comfortable", "everyday", "essential", "practical"],
            "zara": ["trendy", "fashionable", "contemporary", "seasonal", "collection"],
        }

        brand_indicators = complexity_indicators.get(self.brand, [])
        generic_indicators = [
            "aesthetic",
            "philosophy",
            "represents",
            "reflects",
            "captures",
            "essence",
        ]
        all_indicators = brand_indicators + generic_indicators

        semantic_matches = sum(
            1 for indicator in all_indicators if indicator in query_lower
        )
        analysis["semantic_complexity"] = min(semantic_matches / 3.0, 1.0)

        # Factor 3: Brand-specific intent specificity
        intent_key = brand_config_manager.get_intent_label(intent_label)

        # Check if this intent is a priority for this brand
        if intent_key in self.brand_config.priority_intents:
            analysis["intent_specificity"] = 1.0
        elif intent_key in ["PRODUCT_SPEC", "PRICE_INQUIRY", "AVAILABILITY_CHECK"]:
            analysis["intent_specificity"] = 0.8
        else:
            analysis["intent_specificity"] = 0.4

        # Calculate adaptive weights with brand-specific adjustments
        entity_intent_factor = (
            analysis["entity_richness"] + analysis["intent_specificity"]
        ) / 2
        semantic_factor = analysis["semantic_complexity"]

        # Brand-specific weight adjustments
        if self.brand == "gucci":
            # Gucci benefits more from semantic understanding due to luxury language
            semantic_factor *= 1.2
        elif self.brand == "patagonia":
            # Patagonia benefits from structured field matching due to technical specs
            entity_intent_factor *= 1.2
        elif self.brand == "zara":
            # Zara benefits from semantic understanding for trend language
            semantic_factor *= 1.15

        # Adaptive weighting with bounds
        s2_weight = 0.3 + (entity_intent_factor * 0.4)  # Range: 0.3 to 0.7
        s3_weight = 0.3 + (semantic_factor * 0.4)  # Range: 0.3 to 0.7

        # Normalize to sum to 1.0
        total_weight = s2_weight + s3_weight
        analysis["recommended_s2_weight"] = s2_weight / total_weight
        analysis["recommended_s3_weight"] = s3_weight / total_weight

        return analysis

    @staticmethod
    def normalize_scores(scores: List[float]) -> List[float]:
        """Normalize scores to [0, 1] range"""
        if not scores or all(s == 0 for s in scores):
            return [0.0] * len(scores)

        min_score = min(scores)
        max_score = max(scores)

        if min_score == max_score:
            return [1.0] * len(scores)

        return [(s - min_score) / (max_score - min_score) for s in scores]

    def apply_confidence_based_fusion(
        self,
        s2_results: List[Tuple[Product, float]],
        s3_results: List[Tuple[Product, float]],
        s2_weight: float,
        s3_weight: float,
    ) -> List[Tuple[Product, float]]:
        """Apply confidence-based fusion with brand-specific considerations"""
        # Analyze score distributions to determine confidence
        s2_scores = [score for _, score in s2_results] if s2_results else [0]
        s3_scores = [score for _, score in s3_results] if s3_results else [0]

        # Calculate confidence metrics
        s2_max = max(s2_scores) if s2_scores else 0
        s3_max = max(s3_scores) if s3_scores else 0

        s2_std = np.std(s2_scores) if len(s2_scores) > 1 else 0
        s3_std = np.std(s3_scores) if len(s3_scores) > 1 else 0

        # High max score = high confidence, Low standard deviation = consistent results
        s2_confidence = s2_max * (1 + (0.5 if s2_std < 0.2 else 0))
        s3_confidence = s3_max * (1 + (0.5 if s3_std < 0.2 else 0))

        # Adjust weights based on confidence
        confidence_factor = 0.2
        if s2_confidence > s3_confidence:
            confidence_boost = min(confidence_factor, s3_weight * 0.5)
            s2_weight += confidence_boost
            s3_weight -= confidence_boost
        elif s3_confidence > s2_confidence:
            confidence_boost = min(confidence_factor, s2_weight * 0.5)
            s3_weight += confidence_boost
            s2_weight -= confidence_boost

        # Normalize scores before fusion
        s2_normalized_scores = self.normalize_scores([score for _, score in s2_results])
        s3_normalized_scores = self.normalize_scores([score for _, score in s3_results])

        # Create product lookup dictionaries
        s2_dict = {}
        s3_dict = {}

        for i, (product, _) in enumerate(s2_results):
            product_id = product.get("Product ID", id(product))
            s2_dict[product_id] = (
                product,
                s2_normalized_scores[i] if i < len(s2_normalized_scores) else 0,
            )

        for i, (product, _) in enumerate(s3_results):
            product_id = product.get("Product ID", id(product))
            s3_dict[product_id] = (
                product,
                s3_normalized_scores[i] if i < len(s3_normalized_scores) else 0,
            )

        # Fuse results with adaptive weights
        all_product_ids = set(s2_dict.keys()) | set(s3_dict.keys())
        fused_results = []

        for product_id in all_product_ids:
            s2_product, s2_score = s2_dict.get(product_id, (None, 0.0))
            s3_product, s3_score = s3_dict.get(product_id, (None, 0.0))

            # Use whichever product reference is available
            product = s2_product or s3_product

            # Calculate fused score with adaptive weights
            fused_score = s2_weight * s2_score + s3_weight * s3_score

            # Bonus for appearing in both strategies (consensus bonus)
            if s2_product is not None and s3_product is not None:
                fused_score *= 1.1

            fused_results.append((product, fused_score))

        return fused_results

    def apply_enhanced_confidence_fusion(
        self,
        s2_results: List[Tuple[Product, float]],
        s3_results: List[Tuple[Product, float]],
        s2_weight: float,
        s3_weight: float,
        enhancements: Dict[str, Any],
        contextual_query: str,
    ) -> List[Tuple[Product, float]]:
        """Apply enhanced confidence-based fusion with conceptual matching"""
        # Analyze score distributions to determine confidence
        s2_scores = [score for _, score in s2_results] if s2_results else [0]
        s3_scores = [score for _, score in s3_results] if s3_results else [0]

        # Calculate enhanced confidence metrics
        s2_max = max(s2_scores) if s2_scores else 0
        s3_max = max(s3_scores) if s3_scores else 0

        s2_std = np.std(s2_scores) if len(s2_scores) > 1 else 0
        s3_std = np.std(s3_scores) if len(s3_scores) > 1 else 0

        # Enhanced confidence calculation with score distribution analysis
        s2_confidence = (
            s2_max
            * (1 + (0.5 if s2_std < 0.2 else 0))
            * (1 + (0.3 if s2_max > 0.7 else 0))
        )
        s3_confidence = (
            s3_max
            * (1 + (0.5 if s3_std < 0.2 else 0))
            * (1 + (0.3 if s3_max > 0.7 else 0))
        )

        # Adjust weights based on enhanced confidence
        confidence_factor = 0.25  # Increased confidence factor
        if s2_confidence > s3_confidence * 1.2:  # S2 significantly better
            confidence_boost = min(confidence_factor, s3_weight * 0.5)
            s2_weight += confidence_boost
            s3_weight -= confidence_boost
        elif s3_confidence > s2_confidence * 1.2:  # S3 significantly better
            confidence_boost = min(confidence_factor, s2_weight * 0.5)
            s3_weight += confidence_boost
            s2_weight -= confidence_boost

        # Normalize scores before fusion
        s2_normalized_scores = self.normalize_scores([score for _, score in s2_results])
        s3_normalized_scores = self.normalize_scores([score for _, score in s3_results])

        # Create product lookup dictionaries
        s2_dict = {}
        s3_dict = {}

        for i, (product, _) in enumerate(s2_results):
            product_id = product.get("Product ID", id(product))
            s2_dict[product_id] = (
                product,
                s2_normalized_scores[i] if i < len(s2_normalized_scores) else 0,
                i,  # Add index for conceptual matching
            )

        for i, (product, _) in enumerate(s3_results):
            product_id = product.get("Product ID", id(product))
            s3_dict[product_id] = (
                product,
                s3_normalized_scores[i] if i < len(s3_normalized_scores) else 0,
                i,  # Add index for conceptual matching
            )

        # Enhanced fusion with conceptual attribute matching
        all_product_ids = set(s2_dict.keys()) | set(s3_dict.keys())
        fused_results = []

        for product_id in all_product_ids:
            s2_data = s2_dict.get(product_id, (None, 0.0, -1))
            s3_data = s3_dict.get(product_id, (None, 0.0, -1))

            s2_product, s2_score, s2_index = s2_data
            s3_product, s3_score, s3_index = s3_data

            # Use whichever product reference is available
            product = s2_product or s3_product

            # Calculate base fused score with adaptive weights
            fused_score = s2_weight * s2_score + s3_weight * s3_score

            # PHASE 1 IMPROVEMENT: Add conceptual attribute bonus
            if product:
                # Get product index for conceptual attributes
                product_index = None
                for i, catalog_product in enumerate(self.catalog):
                    if (
                        catalog_product.get("Product ID", id(catalog_product))
                        == product_id
                    ):
                        product_index = i
                        break

                if product_index is not None and "product_concepts" in enhancements:
                    product_concepts = enhancements["product_concepts"][product_index]
                    concept_bonus = 0.0

                    for concept in product_concepts:
                        if any(
                            concept_word in contextual_query.lower()
                            for concept_word in concept.split("_")
                        ):
                            concept_bonus += 0.08

                    fused_score += min(concept_bonus, 0.25)  # Cap concept bonus

            # Enhanced consensus bonus for appearing in both strategies
            if s2_product is not None and s3_product is not None:
                # Higher bonus for products that rank well in both strategies
                avg_rank_bonus = 0.15
                if s2_index < 5 and s3_index < 5:  # Both in top 5
                    avg_rank_bonus = 0.25
                elif s2_index < 10 and s3_index < 10:  # Both in top 10
                    avg_rank_bonus = 0.20

                fused_score *= 1 + avg_rank_bonus

            fused_results.append((product, fused_score))

        return fused_results


def load_catalog(brand: str) -> Catalog:
    """Load catalog for a specific brand"""
    logger.info(f"Loading catalog for brand: {brand}")
    start_time = time.time()

    catalog_path = Path(
        f"workload/brand_concierge/datasets/catalogues/{brand}_catalogue_20250714_*.json"
    )
    catalog_files = list(
        Path("workload/brand_concierge/datasets/catalogues").glob(
            f"{brand}_catalogue_*.json"
        )
    )

    if not catalog_files:
        logger.error(f"No catalog files found for brand: {brand}")
        raise FileNotFoundError(f"No catalog found for brand: {brand}")

    # Use the most recent catalog file
    catalog_file = sorted(catalog_files)[-1]
    logger.info(f"Using catalog file: {catalog_file}")

    with open(catalog_file, "r") as f:
        data = json.load(f)

    products = data.get("products", [])
    load_time = time.time() - start_time
    logger.info(
        f"Catalog loaded successfully | brand: {brand} | products_count: {len(products)} | load_time: {load_time:.3f}s"
    )

    return products


class BrandSpecificRetrieverFactory:
    """Factory for creating brand-specific retrievers with optimal configurations"""

    @staticmethod
    def create_retriever(
        brand: str, strategy: str, catalog: Optional[Catalog] = None, top_k: int = 5
    ) -> BaseRetriever:
        """Create a brand-specific retriever with the given strategy"""

        # Load catalog if not provided
        if catalog is None:
            catalog = load_catalog(brand)

        # Create strategy-specific retriever
        if strategy.lower() == "s1":
            return S1ExactMatchRetriever(brand, catalog, top_k)
        elif strategy.lower() == "s2":
            return S2IntentWeightedRetriever(brand, catalog, top_k)
        elif strategy.lower() == "s3":
            return S3SemanticRetriever(brand, catalog, top_k)
        elif strategy.lower() == "s4":
            return S4HybridRetriever(brand, catalog, top_k)
        else:
            raise ValueError(f"Unknown strategy: {strategy}. Supported: s1, s2, s3, s4")


class ProductRetriever:
    """
    Enhanced ProductRetriever with comprehensive improvements, brand-specific configurations and dynamic strategy switching
    """

    def __init__(
        self,
        brand: str,
        strategy: str = "s1",
        top_k: int = 5,
        condensed_catalog: Optional[List[Product]] = None,
        enable_dynamic_strategy: bool = False,
    ):
        """
        Initialize brand-specific retriever with comprehensive enhancements
        """
        logger.info(
            f"Initializing Enhanced ProductRetriever | brand: {brand} | strategy: {strategy} | "
            f"top_k: {top_k} | condensed_catalog: {'provided' if condensed_catalog else 'none'} | "
            f"dynamic_strategy: {enable_dynamic_strategy}"
        )
        start_time = time.time()

        self.brand = brand.lower()
        self.strategy = strategy.lower()
        self.top_k = top_k
        self.enable_dynamic_strategy = enable_dynamic_strategy

        # Use condensed catalog if provided, otherwise load full catalog
        if condensed_catalog is not None:
            self.catalog = condensed_catalog
            logger.info(
                f"Using provided condensed catalog with {len(condensed_catalog)} products"
            )
        else:
            self.catalog = load_catalog(brand)
            logger.info(f"Loaded full catalog with {len(self.catalog)} products")

        # PHASE 3 IMPROVEMENT: Initialize dynamic strategy selector
        if self.enable_dynamic_strategy:
            self.strategy_selector = DynamicStrategySelector(global_performance_tracker)
            logger.info("Dynamic strategy selection enabled")

        # Create brand-specific retriever using factory
        self.retriever = BrandSpecificRetrieverFactory.create_retriever(
            brand=self.brand,
            strategy=self.strategy,
            catalog=self.catalog,
            top_k=self.top_k,
        )

        # Initialize all retrievers for dynamic switching if enabled
        if self.enable_dynamic_strategy:
            self.all_retrievers = {
                "s1": BrandSpecificRetrieverFactory.create_retriever(
                    self.brand, "s1", self.catalog, self.top_k
                ),
                "s2": BrandSpecificRetrieverFactory.create_retriever(
                    self.brand, "s2", self.catalog, self.top_k
                ),
                "s3": BrandSpecificRetrieverFactory.create_retriever(
                    self.brand, "s3", self.catalog, self.top_k
                ),
                "s4": BrandSpecificRetrieverFactory.create_retriever(
                    self.brand, "s4", self.catalog, self.top_k
                ),
            }
            logger.info("All retrieval strategies initialized for dynamic selection")

        init_time = time.time() - start_time
        logger.info(
            f"Enhanced ProductRetriever initialization completed | brand: {brand} | strategy: {strategy} | "
            f"catalog_size: {len(self.catalog)} | dynamic_strategy: {enable_dynamic_strategy} | "
            f"init_time: {init_time:.3f}s"
        )

    def switch_strategy(self, new_strategy: str):
        """Dynamically switch retrieval strategy while maintaining brand and catalog"""
        logger.info(
            f"Switching strategy from {self.strategy} to {new_strategy} for brand {self.brand}"
        )

        self.strategy = new_strategy.lower()
        self.retriever = BrandSpecificRetrieverFactory.create_retriever(
            brand=self.brand,
            strategy=self.strategy,
            catalog=self.catalog,
            top_k=self.top_k,
        )

    def switch_brand(self, new_brand: str, new_catalog: Optional[Catalog] = None):
        """Dynamically switch brand while maintaining strategy"""
        logger.info(f"Switching brand from {self.brand} to {new_brand}")

        self.brand = new_brand.lower()

        # Load new catalog if not provided
        if new_catalog is not None:
            self.catalog = new_catalog
        else:
            self.catalog = load_catalog(self.brand)

        # Recreate retriever with new brand configuration
        self.retriever = BrandSpecificRetrieverFactory.create_retriever(
            brand=self.brand,
            strategy=self.strategy,
            catalog=self.catalog,
            top_k=self.top_k,
        )

    def __call__(self, state: dict) -> dict:
        """
        Enhanced AMosaic component interface with comprehensive improvements, brand-specific processing and dynamic strategy selection
        """
        logger.info(
            f"Enhanced ProductRetriever processing | brand: {self.brand} | strategy: {self.strategy} | "
            f"dynamic_strategy: {self.enable_dynamic_strategy}"
        )
        start_time = time.time()

        query = state.get("user_input", "")
        named_entities = state.get("named_entities", [])
        intent = state.get("intent", "default")

        logger.info(
            f"Input parameters | query_length: {len(query)} | entities_count: {len(named_entities)} | intent: {intent}"
        )

        # Convert numeric intent to string and get description
        intent_label = brand_config_manager.get_intent_label(intent)
        intent_description = brand_config_manager.get_intent_description(intent_label)

        # PHASE 3 IMPROVEMENT: Dynamic strategy selection
        selected_strategy = self.strategy
        if self.enable_dynamic_strategy:
            selected_strategy = self.strategy_selector.select_optimal_strategy(
                query=query,
                intent=intent_label,
                entities=named_entities,
                brand=self.brand,
                available_strategies=["s1", "s2", "s3", "s4"],
            )

            # Use the dynamically selected retriever
            if selected_strategy != self.strategy:
                logger.info(
                    f"Dynamic strategy selection: {self.strategy} → {selected_strategy}"
                )
                active_retriever = self.all_retrievers[selected_strategy]
            else:
                active_retriever = self.retriever
        else:
            active_retriever = self.retriever

        # Call appropriate retrieval method with comprehensive improvements
        if selected_strategy == "s1":
            results = active_retriever.retrieve(
                named_entities=named_entities,
                intent_description=intent_description,
                query=query,
                intent_label=intent_label,
            )
        elif selected_strategy == "s2":
            results = active_retriever.retrieve(
                intent_label=intent_label,
                named_entities=named_entities,
                query=query,
                intent_description=intent_description,
            )
        elif selected_strategy == "s3":
            results = active_retriever.retrieve(
                query=query,
                intent_description=intent_description,
                intent_label=intent_label,
            )
        elif selected_strategy == "s4":
            results = active_retriever.retrieve(
                query=query,
                intent_label=intent_label,
                named_entities=named_entities,
                intent_description=intent_description,
            )
        else:
            raise ValueError(f"Unknown strategy: {selected_strategy}")

        # Add enhanced results to state
        state["retrieved_products"] = results
        state["retrieval_strategy"] = selected_strategy
        state["original_strategy"] = self.strategy
        state["brand_config"] = self.brand
        state["dynamic_selection_used"] = self.enable_dynamic_strategy and (
            selected_strategy != self.strategy
        )
        state["enhanced_retrieval"] = True

        total_time = time.time() - start_time
        logger.info(
            f"Enhanced ProductRetriever processing completed | brand: {self.brand} | "
            f"original_strategy: {self.strategy} | selected_strategy: {selected_strategy} | "
            f"products_retrieved: {len(results)} | dynamic_selection: {state['dynamic_selection_used']} | "
            f"total_time: {total_time:.4f}s | top_results: {_safe_format_products(results)}"
        )

        return state


# Backward compatibility functions (now using enhanced implementations)
def retrieve_s1_exact_match(
    named_entities: List[str], catalog: Catalog, top_k: int = 5
) -> List[Tuple[Product, float]]:
    """Backward compatibility wrapper for S1 retrieval"""
    retriever = S1ExactMatchRetriever(
        "gap", catalog, top_k
    )  # Default to gap for generic usage
    return retriever.retrieve(named_entities=named_entities)


def retrieve_s2_intent_weighted(
    intent_label: str,
    named_entities: List[str],
    catalog: Catalog,
    top_k: int = 5,
    query: str = "",
) -> List[Tuple[Product, float]]:
    """Backward compatibility wrapper for S2 retrieval"""
    retriever = S2IntentWeightedRetriever(
        "gap", catalog, top_k
    )  # Default to gap for generic usage
    return retriever.retrieve(
        intent_label=intent_label, named_entities=named_entities, query=query
    )


def retrieve_s3_fuzzy_similarity(
    query: str, catalog: Catalog, top_k: int = 5
) -> List[Tuple[Product, float]]:
    """Backward compatibility wrapper for S3 retrieval"""
    retriever = S3SemanticRetriever(
        "gap", catalog, top_k
    )  # Default to gap for generic usage
    return retriever.retrieve(query=query)


def retrieve_s4_hybrid(
    query: str,
    intent_label: str,
    named_entities: List[str],
    catalog: Catalog,
    top_k: int = 5,
    s2_weight: float = 0.5,
    s3_weight: float = 0.5,
) -> List[Tuple[Product, float]]:
    """Backward compatibility wrapper for S4 retrieval"""
    retriever = S4HybridRetriever(
        "gap", catalog, top_k
    )  # Default to gap for generic usage
    return retriever.retrieve(
        query=query, intent_label=intent_label, named_entities=named_entities
    )


# Utility functions for consistent testing with condensed catalogs
def create_test_retrievers_from_dataset(
    test_dataset: Dict[str, Any], top_k: int = 5
) -> Dict[str, ProductRetriever]:
    """Create all 4 retrieval strategies using the same condensed catalog from a test dataset"""
    brand = test_dataset.get("brand", "")
    condensed_catalogue = test_dataset.get("condensed_catalogue", {})
    catalog_products = condensed_catalogue.get("products", [])

    if not catalog_products:
        raise ValueError("Test dataset does not contain a valid condensed catalogue")

    logger.info(
        f"Creating enhanced test retrievers from dataset | brand: {brand} | catalog_size: {len(catalog_products)} | top_k: {top_k}"
    )

    # Create retrievers for all strategies using the same condensed catalog
    retrievers = {}
    strategies = [
        ("S1_Exact", "s1"),
        ("S2_Intent", "s2"),
        ("S3_Semantic", "s3"),
        ("S4_Hybrid", "s4"),
    ]

    for strategy_name, strategy_code in strategies:
        try:
            retriever = ProductRetriever(
                brand=brand,
                strategy=strategy_code,
                top_k=top_k,
                condensed_catalog=catalog_products,
            )
            retrievers[strategy_name] = retriever
            logger.info(f"Created enhanced {strategy_name} retriever successfully")
        except Exception as e:
            logger.error(f"Failed to create enhanced {strategy_name} retriever: {e}")

    logger.info(f"Successfully created {len(retrievers)}/4 enhanced retrievers")
    return retrievers


def filter_catalog_by_product_ids(
    full_catalog: Catalog, product_ids: List[str]
) -> Catalog:
    """Filter a full catalog to only include products with specified IDs"""
    filtered_products = []
    product_id_set = set(product_ids)

    for product in full_catalog:
        if product.get("Product ID", "") in product_id_set:
            filtered_products.append(product)

    logger.info(
        f"Filtered catalog | original: {len(full_catalog)} | target_ids: {len(product_ids)} | filtered: {len(filtered_products)}"
    )
    return filtered_products


def create_consistent_retrievers(
    brand: str, sampled_product_ids: List[str], top_k: int = 5
) -> Dict[str, ProductRetriever]:
    """Create retrievers that use the same product subset as specified by product IDs"""
    # Load full catalog and filter to specified products
    full_catalog = load_catalog(brand)
    filtered_catalog = filter_catalog_by_product_ids(full_catalog, sampled_product_ids)

    if len(filtered_catalog) != len(sampled_product_ids):
        logger.warning(
            f"Catalog filtering mismatch | requested: {len(sampled_product_ids)} | found: {len(filtered_catalog)} | some products may not exist in full catalog"
        )

    # Create retrievers using filtered catalog
    retrievers = {}
    strategies = [
        ("S1_Exact", "s1"),
        ("S2_Intent", "s2"),
        ("S3_Semantic", "s3"),
        ("S4_Hybrid", "s4"),
    ]

    for strategy_name, strategy_code in strategies:
        try:
            retriever = ProductRetriever(
                brand=brand,
                strategy=strategy_code,
                top_k=top_k,
                condensed_catalog=filtered_catalog,
            )
            retrievers[strategy_name] = retriever
            logger.info(
                f"Created enhanced {strategy_name} retriever with {len(filtered_catalog)} products"
            )
        except Exception as e:
            logger.error(f"Failed to create enhanced {strategy_name} retriever: {e}")

    return retrievers


# Enhanced convenience functions for direct usage with brand awareness
def create_gucci_retriever(
    strategy: str = "s1", top_k: int = 5, condensed_catalog: Optional[Catalog] = None
) -> ProductRetriever:
    """Create retriever for Gucci with luxury-optimized default strategy"""
    return ProductRetriever("gucci", strategy, top_k, condensed_catalog)


def create_patagonia_retriever(
    strategy: str = "s2", top_k: int = 5, condensed_catalog: Optional[Catalog] = None
) -> ProductRetriever:
    """Create retriever for Patagonia with performance-optimized default strategy"""
    return ProductRetriever("patagonia", strategy, top_k, condensed_catalog)


def create_gap_retriever(
    strategy: str = "s4", top_k: int = 5, condensed_catalog: Optional[Catalog] = None
) -> ProductRetriever:
    """Create retriever for Gap with balanced hybrid default strategy"""
    return ProductRetriever("gap", strategy, top_k, condensed_catalog)


def create_zara_retriever(
    strategy: str = "s3", top_k: int = 5, condensed_catalog: Optional[Catalog] = None
) -> ProductRetriever:
    """Create retriever for Zara with trend-optimized default strategy"""
    return ProductRetriever("zara", strategy, top_k, condensed_catalog)


# PHASE 1 IMPROVEMENT: Enhanced Product Attribute Expansion
class ConceptualAttributeMapper:
    """Maps product features to high-level conceptual attributes for better matching"""

    def __init__(self, brand: str):
        self.brand = brand.lower()
        self.concept_mappings = self._initialize_concept_mappings()

    def _initialize_concept_mappings(self) -> Dict[str, Dict[str, List[str]]]:
        """Initialize brand-specific conceptual attribute mappings"""
        return {
            "gucci": {
                "luxury_indicators": [
                    "italian leather",
                    "handcrafted",
                    "artisanal",
                    "made in italy",
                    "premium materials",
                    "exclusive",
                    "limited edition",
                    "heritage",
                    "gold hardware",
                    "signature",
                    "iconic",
                    "couture",
                    "bespoke",
                ],
                "craftsmanship_signals": [
                    "hand-stitched",
                    "traditional techniques",
                    "expert construction",
                    "meticulous detail",
                    "quality leather",
                    "precision",
                    "artisan-made",
                    "florentine craftsmanship",
                    "fine workmanship",
                ],
                "exclusivity_markers": [
                    "limited collection",
                    "special edition",
                    "rare",
                    "collector's item",
                    "exclusive access",
                    "vip",
                    "personalized",
                    "custom",
                    "one-of-a-kind",
                ],
                "style_concepts": [
                    "sophisticated",
                    "elegant",
                    "timeless",
                    "contemporary luxury",
                    "statement piece",
                    "versatile elegance",
                    "refined aesthetics",
                ],
            },
            "patagonia": {
                "sustainability_attributes": [
                    "recycled materials",
                    "organic cotton",
                    "fair trade",
                    "eco-friendly",
                    "carbon neutral",
                    "responsible sourcing",
                    "renewable",
                    "biodegradable",
                    "minimal environmental impact",
                    "1% for the planet",
                ],
                "performance_features": [
                    "weatherproof",
                    "breathable",
                    "moisture-wicking",
                    "thermal regulation",
                    "durability tested",
                    "activity-specific",
                    "technical performance",
                    "multi-layer protection",
                    "versatile performance",
                ],
                "durability_concepts": [
                    "built to last",
                    "lifetime warranty",
                    "repairable",
                    "long-lasting",
                    "wear-resistant",
                    "tested durability",
                    "quality construction",
                ],
                "outdoor_activities": [
                    "hiking",
                    "climbing",
                    "mountaineering",
                    "skiing",
                    "surfing",
                    "trail running",
                    "backpacking",
                    "camping",
                    "adventure sports",
                ],
            },
            "gap": {
                "versatility_concepts": [
                    "mix and match",
                    "day to night",
                    "multi-occasion",
                    "wardrobe staple",
                    "classic style",
                    "timeless basic",
                    "easy coordination",
                    "effortless style",
                ],
                "comfort_attributes": [
                    "soft fabric",
                    "comfortable fit",
                    "easy wear",
                    "relaxed style",
                    "breathable material",
                    "flexible",
                    "casual comfort",
                    "all-day wear",
                ],
                "value_indicators": [
                    "affordable quality",
                    "great value",
                    "budget-friendly",
                    "accessible style",
                    "everyday pricing",
                    "cost-effective",
                    "reasonable price",
                ],
                "family_friendly": [
                    "kids sizes",
                    "family matching",
                    "easy care",
                    "durable for play",
                    "washable",
                    "practical design",
                    "child-safe",
                ],
            },
            "zara": {
                "trend_concepts": [
                    "on-trend",
                    "fashion-forward",
                    "runway inspired",
                    "current style",
                    "seasonal must-have",
                    "trendsetting",
                    "contemporary fashion",
                    "style update",
                ],
                "fast_fashion_indicators": [
                    "new arrival",
                    "just in",
                    "limited stock",
                    "while supplies last",
                    "trending now",
                    "hot item",
                    "bestseller",
                    "popular choice",
                ],
                "style_categories": [
                    "workwear",
                    "weekend casual",
                    "evening out",
                    "street style",
                    "minimalist chic",
                    "boho style",
                    "urban fashion",
                    "classic modern",
                ],
                "seasonal_relevance": [
                    "spring collection",
                    "summer essentials",
                    "fall trends",
                    "winter style",
                    "holiday fashion",
                    "seasonal colors",
                    "weather appropriate",
                ],
            },
        }

    def extract_conceptual_attributes(self, product: Dict[str, Any]) -> List[str]:
        """Extract high-level conceptual attributes from product data"""
        attributes = []

        # Get product text for analysis
        product_text = " ".join(
            [
                str(product.get("Name", "")),
                str(product.get("Description", "")),
                " ".join(product.get("Marketing Tags", [])),
                " ".join(product.get("Brand Values", [])),
                str(product.get("Core Features", "")),
            ]
        ).lower()

        # Map to conceptual attributes based on brand
        brand_concepts = self.concept_mappings.get(self.brand, {})

        for concept_category, indicators in brand_concepts.items():
            for indicator in indicators:
                if indicator.lower() in product_text:
                    attributes.append(concept_category)
                    break  # One match per category is enough

        # Add generic conceptual mappings
        self._add_generic_concepts(product_text, attributes)

        return list(set(attributes))  # Remove duplicates

    def _add_generic_concepts(self, product_text: str, attributes: List[str]):
        """Add generic conceptual mappings that apply across brands"""
        generic_concepts = {
            "premium_quality": ["premium", "high-quality", "superior", "finest"],
            "comfort_focused": ["comfortable", "soft", "cozy", "relaxed"],
            "style_statement": ["stylish", "fashionable", "elegant", "chic"],
            "practical_design": ["practical", "functional", "versatile", "multi-use"],
            "durability": ["durable", "long-lasting", "sturdy", "robust"],
            "innovative_features": ["innovative", "advanced", "cutting-edge", "tech"],
        }

        for concept, indicators in generic_concepts.items():
            for indicator in indicators:
                if indicator in product_text:
                    attributes.append(concept)
                    break


# PHASE 1 IMPROVEMENT: Hierarchical Entity Mapping
class HierarchicalEntityMatcher:
    """Provides hierarchical matching from specific entities to broader product concepts"""

    def __init__(self, brand: str):
        self.brand = brand.lower()
        self.entity_hierarchy = self._build_entity_hierarchy()

    def _build_entity_hierarchy(self) -> Dict[str, Dict[str, List[str]]]:
        """Build hierarchical entity mappings for better concept matching"""
        return {
            "gucci": {
                "materials": {
                    "leather": [
                        "calfskin",
                        "python",
                        "crocodile",
                        "ostrich",
                        "suede",
                        "nappa",
                    ],
                    "canvas": [
                        "gg canvas",
                        "gg supreme",
                        "monogram canvas",
                        "coated canvas",
                    ],
                    "metal": ["gold hardware", "silver hardware", "brass", "palladium"],
                    "fabric": ["silk", "wool", "cashmere", "cotton", "linen"],
                },
                "product_lines": {
                    "marmont": ["gg marmont", "matelassé", "chevron quilting"],
                    "dionysus": ["dionysus bag", "tiger head", "crystal closure"],
                    "ace": ["ace sneaker", "bee embroidery", "web stripe"],
                    "horsebit": ["horsebit loafer", "horsebit detail", "equestrian"],
                },
                "style_concepts": {
                    "luxury": [
                        "exclusive",
                        "premium",
                        "high-end",
                        "designer",
                        "couture",
                    ],
                    "heritage": [
                        "traditional",
                        "classic",
                        "timeless",
                        "iconic",
                        "signature",
                    ],
                    "contemporary": ["modern", "current", "updated", "fresh", "new"],
                },
            },
            "patagonia": {
                "activities": {
                    "climbing": [
                        "mountaineering",
                        "rock climbing",
                        "ice climbing",
                        "alpinism",
                    ],
                    "hiking": ["trekking", "backpacking", "trail", "outdoor walking"],
                    "water_sports": [
                        "surfing",
                        "kayaking",
                        "fishing",
                        "water activities",
                    ],
                    "winter_sports": ["skiing", "snowboarding", "winter activities"],
                },
                "materials": {
                    "insulation": ["down", "synthetic fill", "primaloft", "thermolite"],
                    "shell": ["gore-tex", "h2no", "waterproof", "windproof"],
                    "base_layer": ["merino wool", "capilene", "moisture-wicking"],
                    "sustainable": [
                        "recycled polyester",
                        "organic cotton",
                        "recycled down",
                    ],
                },
                "performance_features": {
                    "weather_protection": [
                        "waterproof",
                        "windproof",
                        "breathable",
                        "storm",
                    ],
                    "thermal": ["insulated", "warm", "heat retention", "thermal"],
                    "durability": [
                        "reinforced",
                        "abrasion resistant",
                        "tear resistant",
                    ],
                },
            },
            "gap": {
                "clothing_categories": {
                    "denim": ["jeans", "denim jacket", "denim shirt", "chambray"],
                    "basics": ["t-shirt", "tank top", "polo", "basic tee"],
                    "knitwear": ["sweater", "cardigan", "hoodie", "pullover"],
                    "bottoms": ["khakis", "chinos", "shorts", "joggers"],
                },
                "style_attributes": {
                    "casual": ["relaxed", "easy", "comfortable", "laid-back"],
                    "classic": ["timeless", "traditional", "staple", "essential"],
                    "versatile": ["mix-and-match", "coordinating", "multi-use"],
                },
                "fit_types": {
                    "relaxed": ["loose fit", "comfortable fit", "easy fit"],
                    "fitted": ["slim fit", "tailored", "close fit"],
                    "standard": ["regular fit", "classic fit", "normal fit"],
                },
            },
            "zara": {
                "style_trends": {
                    "minimalist": ["clean lines", "simple", "understated", "minimal"],
                    "bohemian": ["boho", "free-spirited", "eclectic", "artistic"],
                    "urban": ["street style", "city", "metropolitan", "contemporary"],
                    "romantic": ["feminine", "soft", "delicate", "flowing"],
                },
                "occasions": {
                    "work": ["office", "professional", "business", "corporate"],
                    "casual": ["weekend", "everyday", "relaxed", "informal"],
                    "evening": ["party", "night out", "dressy", "formal"],
                    "special": ["occasion wear", "event", "celebration"],
                },
                "seasonal": {
                    "spring_summer": ["light", "breathable", "bright colors", "floral"],
                    "fall_winter": ["warm", "cozy", "layering", "rich colors"],
                },
            },
        }

    def expand_entity_hierarchically(self, entity: str) -> List[str]:
        """Expand an entity using hierarchical mappings"""
        expanded_terms = [entity]  # Start with original
        entity_lower = entity.lower()

        brand_hierarchy = self.entity_hierarchy.get(self.brand, {})

        # Search through hierarchy for matches
        for category, subcategories in brand_hierarchy.items():
            for subcategory, related_terms in subcategories.items():
                # If entity matches subcategory, add related terms
                if entity_lower == subcategory or entity_lower in related_terms:
                    expanded_terms.extend(related_terms)
                    expanded_terms.append(subcategory)  # Add the subcategory itself
                    expanded_terms.append(category)  # Add the broader category

                # If entity matches any related term, add the subcategory
                elif any(entity_lower in term.lower() for term in related_terms):
                    expanded_terms.append(subcategory)

        return list(set(expanded_terms))  # Remove duplicates


# PHASE 1 IMPROVEMENT: Enhanced Query-Intent Fusion
class QueryIntentFusionEngine:
    """Advanced fusion of query text and intent information for better retrieval context"""

    def __init__(self, brand: str):
        self.brand = brand.lower()
        self.intent_amplifiers = self._initialize_intent_amplifiers()

    def _initialize_intent_amplifiers(self) -> Dict[str, Dict[str, List[str]]]:
        """Initialize intent-specific query amplification terms"""
        return {
            "CRAFTSMANSHIP": {
                "gucci": [
                    "artisanal details",
                    "italian craftsmanship",
                    "hand-finished",
                    "heritage techniques",
                ],
                "patagonia": [
                    "durable construction",
                    "quality materials",
                    "tested performance",
                ],
                "gap": ["quality basics", "well-made", "reliable construction"],
                "zara": [
                    "attention to detail",
                    "quality finish",
                    "construction quality",
                ],
            },
            "SUSTAINABILITY": {
                "gucci": [
                    "responsible luxury",
                    "sustainable materials",
                    "ethical production",
                ],
                "patagonia": [
                    "environmental responsibility",
                    "recycled materials",
                    "fair trade",
                    "organic",
                ],
                "gap": ["conscious choice", "sustainable cotton", "eco-friendly"],
                "zara": ["conscious collection", "sustainable fashion", "eco-aware"],
            },
            "EXCLUSIVITY": {
                "gucci": [
                    "limited edition",
                    "exclusive access",
                    "rare pieces",
                    "collector items",
                ],
                "patagonia": [
                    "special release",
                    "limited collection",
                    "exclusive design",
                ],
                "gap": ["limited time", "special edition", "exclusive style"],
                "zara": ["limited availability", "exclusive piece", "unique design"],
            },
            "PERFORMANCE": {
                "gucci": [
                    "luxury performance",
                    "sophisticated functionality",
                    "premium features",
                ],
                "patagonia": [
                    "technical performance",
                    "outdoor tested",
                    "activity-specific",
                    "weather protection",
                ],
                "gap": [
                    "everyday performance",
                    "comfort features",
                    "practical benefits",
                ],
                "zara": [
                    "style performance",
                    "versatile functionality",
                    "modern features",
                ],
            },
        }

    def create_enhanced_query_context(
        self, query: str, intent_label: str, intent_description: str
    ) -> str:
        """Create enhanced query context by fusing query, intent, and brand-specific amplifiers"""
        context_parts = [query]

        # Add intent description
        if intent_description.strip():
            context_parts.append(intent_description)

        # Add brand-specific intent amplifiers
        if intent_label in self.intent_amplifiers:
            brand_amplifiers = self.intent_amplifiers[intent_label].get(self.brand, [])
            if brand_amplifiers:
                context_parts.extend(brand_amplifiers[:3])  # Limit to top 3 amplifiers

        # Add query expansion based on detected concepts
        expanded_concepts = self._extract_and_expand_concepts(query, intent_label)
        context_parts.extend(expanded_concepts)

        return " ".join(context_parts)

    def _extract_and_expand_concepts(self, query: str, intent_label: str) -> List[str]:
        """Extract and expand concepts from the query based on intent"""
        concepts = []
        query_lower = query.lower()

        # Brand-specific concept expansion
        if self.brand == "gucci" and intent_label == "STYLE_ADVICE":
            if any(
                word in query_lower for word in ["elegant", "sophisticated", "classy"]
            ):
                concepts.extend(
                    ["timeless elegance", "refined style", "luxury aesthetics"]
                )

        elif self.brand == "patagonia" and intent_label == "PERFORMANCE":
            if any(word in query_lower for word in ["outdoor", "hiking", "climbing"]):
                concepts.extend(
                    ["technical features", "weather resistance", "durability"]
                )

        elif self.brand == "gap" and intent_label == "DAILY_BASICS":
            if any(
                word in query_lower for word in ["everyday", "basic", "comfortable"]
            ):
                concepts.extend(
                    ["wardrobe essentials", "versatile pieces", "easy coordination"]
                )

        elif self.brand == "zara" and intent_label == "TRENDSPOT":
            if any(
                word in query_lower for word in ["trendy", "fashionable", "current"]
            ):
                concepts.extend(
                    ["latest trends", "fashion-forward", "seasonal highlights"]
                )

        return concepts[:2]  # Limit to 2 additional concepts


# PHASE 2 IMPROVEMENT: Multi-stage Matching Pipeline
class MultiStageMatchingPipeline:
    """Implements cascading matching stages for improved precision and recall"""

    def __init__(self, brand: str, matching_engine):
        self.brand = brand.lower()
        self.matching_engine = matching_engine
        self.stage_thresholds = {
            "exact_match": 0.95,
            "strong_semantic": 0.75,
            "moderate_match": 0.50,
            "weak_match": 0.25,
        }

    def execute_pipeline(
        self, entities: List[str], query: str, products: List[Dict]
    ) -> List[Tuple[Dict, float, str]]:
        """Execute multi-stage matching pipeline"""
        results = []
        remaining_products = list(products)

        # Stage 1: Exact matches (highest priority)
        exact_matches = self._stage_exact_matching(entities, remaining_products)
        results.extend([(p, s, "exact") for p, s in exact_matches])
        matched_ids = {id(p) for p, _ in exact_matches}
        remaining_products = [p for p in remaining_products if id(p) not in matched_ids]

        # Stage 2: Strong semantic matches
        if remaining_products:
            semantic_matches = self._stage_semantic_matching(
                query, remaining_products, min_threshold=0.75
            )
            results.extend([(p, s, "semantic_strong") for p, s in semantic_matches])
            matched_ids.update({id(p) for p, _ in semantic_matches})
            remaining_products = [
                p for p in remaining_products if id(p) not in matched_ids
            ]

        # Stage 3: Moderate fuzzy matches
        if remaining_products:
            fuzzy_matches = self._stage_fuzzy_matching(
                entities, remaining_products, min_threshold=0.50
            )
            results.extend([(p, s, "fuzzy_moderate") for p, s in fuzzy_matches])
            matched_ids.update({id(p) for p, _ in fuzzy_matches})
            remaining_products = [
                p for p in remaining_products if id(p) not in matched_ids
            ]

        # Stage 4: Weak matches (fallback)
        if remaining_products:
            weak_matches = self._stage_weak_matching(
                entities, query, remaining_products
            )
            results.extend([(p, s, "weak_fallback") for p, s in weak_matches])

        return results

    def _stage_exact_matching(
        self, entities: List[str], products: List[Dict]
    ) -> List[Tuple[Dict, float]]:
        """Stage 1: Find exact entity matches"""
        matches = []
        for product in products:
            product_text = self._get_product_searchable_text(product)
            score = 0.0

            for entity in entities:
                if re.search(rf"\b{re.escape(entity.lower())}\b", product_text):
                    score += 1.0

            if score >= self.stage_thresholds["exact_match"]:
                matches.append((product, score))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _stage_semantic_matching(
        self, query: str, products: List[Dict], min_threshold: float
    ) -> List[Tuple[Dict, float]]:
        """Stage 2: Semantic similarity matching"""
        matches = []
        query_tokens = set(query.lower().split())

        for product in products:
            product_text = self._get_product_searchable_text(product)
            product_tokens = set(product_text.split())

            # Calculate semantic overlap
            intersection = len(query_tokens & product_tokens)
            union = len(query_tokens | product_tokens)

            if union > 0:
                similarity = intersection / union
                if similarity >= min_threshold:
                    matches.append((product, similarity))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _stage_fuzzy_matching(
        self, entities: List[str], products: List[Dict], min_threshold: float
    ) -> List[Tuple[Dict, float]]:
        """Stage 3: Fuzzy matching for moderate similarities"""
        matches = []

        for product in products:
            product_text = self._get_product_searchable_text(product)
            total_score = 0.0

            for entity in entities:
                fuzzy_score = self.matching_engine.compute_fuzzy_similarity(
                    entity.lower(), product_text, threshold=min_threshold
                )
                total_score += fuzzy_score

            if total_score >= min_threshold:
                matches.append((product, total_score))

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _stage_weak_matching(
        self, entities: List[str], query: str, products: List[Dict]
    ) -> List[Tuple[Dict, float]]:
        """Stage 4: Weak matching as fallback"""
        matches = []
        combined_terms = entities + query.split()

        for product in products:
            product_text = self._get_product_searchable_text(product)
            score = 0.0

            for term in combined_terms:
                if len(term) > 3 and term.lower() in product_text:
                    score += 0.1

            matches.append((product, max(score, 0.001)))  # Minimum score for ranking

        return sorted(matches, key=lambda x: x[1], reverse=True)

    def _get_product_searchable_text(self, product: Dict) -> str:
        """Get searchable text from product"""
        fields = [
            str(product.get("Name", "")),
            str(product.get("Description", "")),
            " ".join(product.get("Marketing Tags", [])),
            " ".join(product.get("Brand Values", [])),
            str(product.get("Core Features", "")),
        ]
        return " ".join(fields).lower()


# PHASE 2 IMPROVEMENT: Contextual Query Expansion
class ContextualQueryExpander:
    """Expands queries with contextual information for better retrieval"""

    def __init__(self, brand: str):
        self.brand = brand.lower()
        self.expansion_strategies = {
            "synonym_expansion": True,
            "contextual_inference": True,
            "brand_specific_terms": True,
            "intent_driven_expansion": True,
        }

    def expand_query_contextually(
        self,
        query: str,
        intent_label: str,
        entities: List[str],
        context: Dict[str, Any] = None,
    ) -> str:
        """Expand query with multiple contextual strategies"""
        expanded_terms = [query]

        # Strategy 1: Synonym expansion
        if self.expansion_strategies["synonym_expansion"]:
            synonyms = self._get_contextual_synonyms(query, intent_label)
            expanded_terms.extend(synonyms)

        # Strategy 2: Contextual inference from entities
        if self.expansion_strategies["contextual_inference"] and entities:
            inferred_terms = self._infer_contextual_terms(entities, intent_label)
            expanded_terms.extend(inferred_terms)

        # Strategy 3: Brand-specific term injection
        if self.expansion_strategies["brand_specific_terms"]:
            brand_terms = self._get_brand_specific_expansions(query, intent_label)
            expanded_terms.extend(brand_terms)

        # Strategy 4: Intent-driven expansion
        if self.expansion_strategies["intent_driven_expansion"]:
            intent_terms = self._get_intent_driven_expansions(query, intent_label)
            expanded_terms.extend(intent_terms)

        return " ".join(expanded_terms)

    def _get_contextual_synonyms(self, query: str, intent_label: str) -> List[str]:
        """Get contextual synonyms based on query and intent"""
        synonyms = []
        query_lower = query.lower()

        # Intent-specific synonym mappings
        intent_synonyms = {
            "CRAFTSMANSHIP": {
                "quality": ["excellence", "superior construction", "fine workmanship"],
                "handmade": ["artisanal", "hand-crafted", "traditional methods"],
                "materials": [
                    "premium materials",
                    "finest ingredients",
                    "quality components",
                ],
            },
            "SUSTAINABILITY": {
                "eco": ["environmental", "green", "sustainable", "earth-friendly"],
                "recycled": ["upcycled", "repurposed", "renewed", "circular"],
                "organic": ["natural", "chemical-free", "pure", "clean"],
            },
            "PERFORMANCE": {
                "durable": ["long-lasting", "robust", "sturdy", "resilient"],
                "waterproof": ["water-resistant", "weatherproof", "moisture-proof"],
                "breathable": ["ventilated", "air-permeable", "moisture-wicking"],
            },
        }

        if intent_label in intent_synonyms:
            for key_term, synonym_list in intent_synonyms[intent_label].items():
                if key_term in query_lower:
                    synonyms.extend(synonym_list[:2])  # Limit to 2 synonyms per term

        return synonyms

    def _infer_contextual_terms(
        self, entities: List[str], intent_label: str
    ) -> List[str]:
        """Infer additional contextual terms from entities"""
        inferred = []

        # Analyze entity patterns to infer context
        if len(entities) >= 2:
            # If multiple entities suggest a category, add category terms
            material_entities = [
                e
                for e in entities
                if any(
                    mat in e.lower()
                    for mat in ["leather", "cotton", "wool", "silk", "canvas"]
                )
            ]
            if len(material_entities) >= 2:
                inferred.extend(["premium materials", "quality construction"])

            # If entities suggest activities, add performance terms
            activity_entities = [
                e
                for e in entities
                if any(
                    act in e.lower()
                    for act in ["hiking", "running", "climbing", "sports"]
                )
            ]
            if activity_entities:
                inferred.extend(["performance features", "activity-specific"])

        return inferred[:3]  # Limit inferred terms

    def _get_brand_specific_expansions(
        self, query: str, intent_label: str
    ) -> List[str]:
        """Get brand-specific query expansions"""
        expansions = []
        query_lower = query.lower()

        brand_expansions = {
            "gucci": {
                "luxury": [
                    "Italian craftsmanship",
                    "heritage design",
                    "exclusive style",
                ],
                "bag": ["signature styles", "iconic designs", "luxury accessories"],
                "quality": [
                    "artisanal construction",
                    "premium materials",
                    "fine details",
                ],
            },
            "patagonia": {
                "outdoor": [
                    "technical performance",
                    "weather protection",
                    "activity gear",
                ],
                "jacket": [
                    "layering system",
                    "weather resistant",
                    "outdoor protection",
                ],
                "sustainable": [
                    "environmental responsibility",
                    "recycled materials",
                    "eco-conscious",
                ],
            },
            "gap": {
                "casual": ["everyday comfort", "versatile style", "relaxed fit"],
                "basic": [
                    "wardrobe essentials",
                    "timeless pieces",
                    "easy coordination",
                ],
                "comfortable": ["soft fabrics", "relaxed styling", "all-day comfort"],
            },
            "zara": {
                "trendy": ["fashion-forward", "current styles", "seasonal trends"],
                "stylish": [
                    "contemporary design",
                    "modern aesthetics",
                    "urban fashion",
                ],
                "new": ["latest collection", "current season", "fresh arrivals"],
            },
        }

        if self.brand in brand_expansions:
            for trigger, expansion_list in brand_expansions[self.brand].items():
                if trigger in query_lower:
                    expansions.extend(expansion_list[:2])

        return expansions

    def _get_intent_driven_expansions(self, query: str, intent_label: str) -> List[str]:
        """Get intent-driven query expansions"""
        intent_expansions = {
            "PRODUCT_SPEC": [
                "detailed features",
                "technical specifications",
                "product details",
            ],
            "STYLE_ADVICE": ["styling tips", "fashion guidance", "coordinating pieces"],
            "SUSTAINABILITY": [
                "environmental impact",
                "eco-friendly features",
                "sustainable practices",
            ],
            "EXCLUSIVITY": [
                "limited availability",
                "special collections",
                "unique pieces",
            ],
            "PERFORMANCE": [
                "functional benefits",
                "practical features",
                "performance metrics",
            ],
        }

        return intent_expansions.get(intent_label, [])[:2]


# PHASE 3 IMPROVEMENT: Advanced Performance Tracker
class AdvancedPerformanceTracker:
    """Tracks retrieval performance and enables learning-based optimization"""

    def __init__(self):
        self.performance_history = defaultdict(list)
        self.strategy_performance = defaultdict(lambda: defaultdict(float))
        self.weight_adaptation_data = defaultdict(list)

    def record_retrieval_performance(
        self,
        strategy: str,
        brand: str,
        intent: str,
        query: str,
        retrieved_items: List,
        ground_truth: List = None,
        user_feedback: float = None,
    ):
        """Record performance metrics for learning-based adaptation"""
        performance_data = {
            "timestamp": time.time(),
            "strategy": strategy,
            "brand": brand,
            "intent": intent,
            "query_length": len(query.split()),
            "retrieved_count": len(retrieved_items),
            "avg_score": (
                np.mean([score for _, score in retrieved_items])
                if retrieved_items
                else 0.0
            ),
            "score_variance": (
                np.var([score for _, score in retrieved_items])
                if len(retrieved_items) > 1
                else 0.0
            ),
        }

        # Add ground truth metrics if available
        if ground_truth:
            performance_data["recall"] = self._calculate_recall(
                retrieved_items, ground_truth
            )
            performance_data["precision"] = self._calculate_precision(
                retrieved_items, ground_truth
            )

        # Add user feedback if available
        if user_feedback is not None:
            performance_data["user_satisfaction"] = user_feedback

        # Store performance data
        key = f"{brand}_{strategy}_{intent}"
        self.performance_history[key].append(performance_data)

        # Update rolling averages
        self._update_rolling_performance(key, performance_data)

    def get_adaptive_weights(
        self, brand: str, strategy: str, intent: str
    ) -> Dict[str, float]:
        """Get performance-based adaptive weights"""
        key = f"{brand}_{strategy}_{intent}"

        if (
            key not in self.performance_history
            or len(self.performance_history[key]) < 5
        ):
            # Return default weights if insufficient data
            return self._get_default_weights(brand, strategy, intent)

        # Calculate adaptive weights based on performance history
        recent_performance = self.performance_history[key][-10:]  # Last 10 retrievals

        # Analyze performance patterns
        avg_precision = np.mean([p.get("precision", 0.5) for p in recent_performance])
        avg_recall = np.mean([p.get("recall", 0.5) for p in recent_performance])
        avg_satisfaction = np.mean(
            [p.get("user_satisfaction", 0.5) for p in recent_performance]
        )

        # Adapt weights based on performance
        weights = self._get_default_weights(brand, strategy, intent)

        # If precision is low, increase exact matching weight
        if avg_precision < 0.3:
            weights["exact_matching"] = min(
                weights.get("exact_matching", 0.3) * 1.2, 0.8
            )

        # If recall is low, increase semantic matching weight
        if avg_recall < 0.3:
            weights["semantic_matching"] = min(
                weights.get("semantic_matching", 0.3) * 1.2, 0.8
            )

        # If user satisfaction is low, balance the approach
        if avg_satisfaction < 0.4:
            weights = {
                k: v * 0.9 for k, v in weights.items()
            }  # Reduce all weights slightly
            weights["fallback_matching"] = 0.2  # Increase fallback

        return weights

    def _calculate_recall(self, retrieved_items: List, ground_truth: List) -> float:
        """Calculate recall metric"""
        if not ground_truth:
            return 0.0

        retrieved_ids = {item[0].get("Product ID", "") for item in retrieved_items}
        ground_truth_ids = set(ground_truth)

        true_positives = len(retrieved_ids & ground_truth_ids)
        return true_positives / len(ground_truth_ids) if ground_truth_ids else 0.0

    def _calculate_precision(self, retrieved_items: List, ground_truth: List) -> float:
        """Calculate precision metric"""
        if not retrieved_items:
            return 0.0

        retrieved_ids = {item[0].get("Product ID", "") for item in retrieved_items}
        ground_truth_ids = set(ground_truth)

        true_positives = len(retrieved_ids & ground_truth_ids)
        return true_positives / len(retrieved_ids) if retrieved_ids else 0.0

    def _update_rolling_performance(self, key: str, performance_data: Dict):
        """Update rolling performance averages"""
        metrics = ["precision", "recall", "user_satisfaction", "avg_score"]

        for metric in metrics:
            if metric in performance_data:
                self.strategy_performance[key][metric] = (
                    self.strategy_performance[key][metric] * 0.8
                    + performance_data[metric] * 0.2
                )

    def _get_default_weights(
        self, brand: str, strategy: str, intent: str
    ) -> Dict[str, float]:
        """Get default weights for brand/strategy/intent combination"""
        defaults = {
            "exact_matching": 0.3,
            "semantic_matching": 0.4,
            "fuzzy_matching": 0.2,
            "fallback_matching": 0.1,
        }

        # Brand-specific adjustments
        if brand == "gucci":
            defaults["exact_matching"] += 0.1  # Gucci benefits from exact matches
        elif brand == "patagonia":
            defaults["semantic_matching"] += 0.1  # Patagonia benefits from semantic

        # Strategy-specific adjustments
        if strategy == "s1":
            defaults["exact_matching"] += 0.2
        elif strategy == "s3":
            defaults["semantic_matching"] += 0.2

        return defaults


# PHASE 3 IMPROVEMENT: Dynamic Strategy Selector
class DynamicStrategySelector:
    """Selects optimal retrieval strategy based on query characteristics and performance"""

    def __init__(self, performance_tracker: AdvancedPerformanceTracker):
        self.performance_tracker = performance_tracker
        self.strategy_characteristics = {
            "s1": {"strength": "exact_matching", "weakness": "semantic_understanding"},
            "s2": {"strength": "intent_alignment", "weakness": "entity_sparsity"},
            "s3": {"strength": "semantic_similarity", "weakness": "exact_precision"},
            "s4": {"strength": "balanced_approach", "weakness": "complexity_overhead"},
        }

    def select_optimal_strategy(
        self,
        query: str,
        intent: str,
        entities: List[str],
        brand: str,
        available_strategies: List[str] = None,
    ) -> str:
        """Select the optimal strategy based on query analysis and performance history"""

        if available_strategies is None:
            available_strategies = ["s1", "s2", "s3", "s4"]

        # Analyze query characteristics
        query_analysis = self._analyze_query_complexity(query, intent, entities)

        # Get performance-based recommendations
        performance_scores = self._get_performance_based_scores(
            brand, intent, available_strategies
        )

        # Calculate combined scores
        strategy_scores = {}
        for strategy in available_strategies:
            # Combine query fitness and performance history
            query_fitness = self._calculate_query_fitness(strategy, query_analysis)
            performance_score = performance_scores.get(strategy, 0.5)

            # Weighted combination (60% performance history, 40% query fitness)
            combined_score = 0.6 * performance_score + 0.4 * query_fitness
            strategy_scores[strategy] = combined_score

        # Select strategy with highest combined score
        optimal_strategy = max(strategy_scores.items(), key=lambda x: x[1])[0]

        logger.info(
            f"Dynamic strategy selection | brand: {brand} | intent: {intent} | "
            f"selected: {optimal_strategy} | scores: {strategy_scores}"
        )

        return optimal_strategy

    def _analyze_query_complexity(
        self, query: str, intent: str, entities: List[str]
    ) -> Dict[str, float]:
        """Analyze query characteristics for strategy selection"""
        analysis = {
            "entity_richness": min(len(entities) / 5.0, 1.0) if entities else 0.0,
            "query_specificity": min(
                len([w for w in query.split() if len(w) > 4]) / 3.0, 1.0
            ),
            "semantic_complexity": 0.0,
            "intent_clarity": 0.8 if intent != "default" else 0.3,
        }

        # Measure semantic complexity
        complex_indicators = [
            "sophisticated",
            "embodies",
            "represents",
            "aesthetic",
            "philosophy",
        ]
        semantic_matches = sum(
            1 for indicator in complex_indicators if indicator in query.lower()
        )
        analysis["semantic_complexity"] = min(semantic_matches / 2.0, 1.0)

        return analysis

    def _get_performance_based_scores(
        self, brand: str, intent: str, strategies: List[str]
    ) -> Dict[str, float]:
        """Get performance-based scores for strategies"""
        scores = {}

        for strategy in strategies:
            key = f"{brand}_{strategy}_{intent}"

            if key in self.performance_tracker.strategy_performance:
                perf_data = self.performance_tracker.strategy_performance[key]
                # Combine precision, recall, and user satisfaction
                precision = perf_data.get("precision", 0.5)
                recall = perf_data.get("recall", 0.5)
                satisfaction = perf_data.get("user_satisfaction", 0.5)

                # F1-weighted score with user satisfaction boost
                f1_score = (
                    2 * (precision * recall) / (precision + recall)
                    if (precision + recall) > 0
                    else 0.0
                )
                combined_score = 0.7 * f1_score + 0.3 * satisfaction
                scores[strategy] = combined_score
            else:
                # Default scores based on strategy characteristics
                default_scores = {"s1": 0.4, "s2": 0.6, "s3": 0.5, "s4": 0.7}
                scores[strategy] = default_scores.get(strategy, 0.5)

        return scores

    def _calculate_query_fitness(
        self, strategy: str, query_analysis: Dict[str, float]
    ) -> float:
        """Calculate how well a strategy fits the query characteristics"""
        fitness_weights = {
            "s1": {
                "entity_richness": 0.8,  # S1 works best with clear entities
                "query_specificity": 0.6,  # Benefits from specific terms
                "semantic_complexity": 0.2,  # Limited semantic understanding
                "intent_clarity": 0.4,  # Moderate intent dependency
            },
            "s2": {
                "entity_richness": 0.7,  # Needs entities for field matching
                "query_specificity": 0.5,  # Moderate specificity needs
                "semantic_complexity": 0.4,  # Some semantic capability
                "intent_clarity": 0.9,  # Highly intent-dependent
            },
            "s3": {
                "entity_richness": 0.3,  # Can work with sparse entities
                "query_specificity": 0.4,  # Handles vague queries well
                "semantic_complexity": 0.9,  # Excellent semantic understanding
                "intent_clarity": 0.5,  # Moderate intent dependency
            },
            "s4": {
                "entity_richness": 0.6,  # Balanced entity handling
                "query_specificity": 0.6,  # Handles various specificity levels
                "semantic_complexity": 0.7,  # Good semantic capability
                "intent_clarity": 0.7,  # Good intent utilization
            },
        }

        strategy_weights = fitness_weights.get(strategy, {})
        fitness_score = 0.0

        for characteristic, value in query_analysis.items():
            weight = strategy_weights.get(characteristic, 0.5)
            fitness_score += weight * value

        return fitness_score / len(query_analysis) if query_analysis else 0.5


# Initialize global performance tracker
global_performance_tracker = AdvancedPerformanceTracker()
