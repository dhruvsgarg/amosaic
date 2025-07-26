"""
Catalog Utilities for Brand Concierge

This module contains utility functions for creating and managing product catalogs,
extracted from the retrieval_testset_generator.ipynb notebook for easier importing.
"""

import json
import random
from datetime import datetime
from typing import Dict, Any, List
from pathlib import Path


def create_condensed_catalogue(
    brand_name: str, catalogue_path: str, max_products: int = 50, seed: int = 42
) -> Dict[str, Any]:
    """
    Create a condensed catalogue containing only essential fields to fit within context limits.

    Args:
        brand_name: Name of the brand
        catalogue_path: Path to the full catalogue JSON file
        max_products: Maximum number of products to include
        seed: Random seed for reproducible sampling

    Returns:
        Condensed catalogue dictionary with sampled_product_ids for retriever matching
    """

    # Set random seed for reproducible sampling
    random.seed(seed)

    # Load full catalogue
    with open(catalogue_path, "r", encoding="utf-8") as f:
        full_catalogue = json.load(f)

    products = full_catalogue.get("products", [])

    # Sample products to fit within limit
    if len(products) > max_products:
        sampled_products = random.sample(products, max_products)
    else:
        sampled_products = products

    # Extract only essential fields and keep track of sampled product IDs
    condensed_products = []
    sampled_product_ids = []

    for product in sampled_products:
        condensed_product = {
            "Product ID": product.get("Product ID", "N/A"),
            "Name": product.get("Name", "N/A"),
            "Description": product.get("Description", "N/A"),
            "Core Features": product.get("Core Features", "N/A"),
            "Marketing Tags": product.get("Marketing Tags", []),
        }
        condensed_products.append(condensed_product)
        sampled_product_ids.append(product.get("Product ID", "N/A"))

    condensed_catalogue = {
        "brand": brand_name,
        "total_products": len(products),
        "sampled_products": len(condensed_products),
        "sampled_product_ids": sampled_product_ids,  # Track which products were sampled
        "sampling_seed": seed,  # Record the seed used for reproducibility
        "condensed_at": datetime.now().isoformat(),
        "products": condensed_products,
    }

    print(f"📦 Created condensed catalogue for {brand_name}:")
    print(f"   • Original: {len(products)} products")
    print(f"   • Condensed: {len(condensed_products)} products")
    print(f"   • Compression ratio: {len(condensed_products)/len(products):.1%}")

    return condensed_catalogue


def find_catalog_file(
    brand_name: str, catalog_dir: str = "workload/brand_concierge/datasets/catalogues"
) -> str:
    """
    Find the most recent catalog file for a given brand.

    Args:
        brand_name: Name of the brand
        catalog_dir: Directory containing catalog files

    Returns:
        Path to the most recent catalog file

    Raises:
        FileNotFoundError: If no catalog files are found for the brand
    """
    catalog_path = Path(catalog_dir)
    catalog_files = list(catalog_path.glob(f"{brand_name}_catalogue_*.json"))

    if not catalog_files:
        raise FileNotFoundError(
            f"No catalog files found for brand: {brand_name} in {catalog_dir}"
        )

    # Return the most recent catalog file
    return str(sorted(catalog_files)[-1])


def load_catalog(
    brand_name: str, catalog_dir: str = "workload/brand_concierge/datasets/catalogues"
) -> List[Dict[str, Any]]:
    """
    Load the full catalog for a brand.

    Args:
        brand_name: Name of the brand
        catalog_dir: Directory containing catalog files

    Returns:
        List of product dictionaries
    """
    catalog_file = find_catalog_file(brand_name, catalog_dir)

    with open(catalog_file, "r", encoding="utf-8") as f:
        full_catalog = json.load(f)

    return full_catalog.get("products", [])


def create_test_catalog_for_brand(
    brand_name: str,
    max_products: int = 50,
    seed: int = 42,
    catalog_dir: str = "workload/brand_concierge/datasets/catalogues",
) -> Dict[str, Any]:
    """
    Convenience function to create a condensed catalog for testing.

    Args:
        brand_name: Name of the brand
        max_products: Maximum number of products to include
        seed: Random seed for reproducible sampling
        catalog_dir: Directory containing catalog files

    Returns:
        Condensed catalogue dictionary
    """
    try:
        catalog_file = find_catalog_file(brand_name, catalog_dir)
        return create_condensed_catalogue(brand_name, catalog_file, max_products, seed)
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
        raise


if __name__ == "__main__":
    # Test the functions
    print("🧪 Testing catalog utilities...")

    try:
        # Test with Gucci catalog
        condensed = create_test_catalog_for_brand("gucci", max_products=10, seed=42)
        print(
            f"✅ Successfully created condensed catalog with {len(condensed['products'])} products"
        )
        print(f"📋 Sample product IDs: {condensed['sampled_product_ids'][:3]}...")

    except Exception as e:
        print(f"❌ Test failed: {e}")
