"""
JSON serialization utilities to handle numpy types and other problematic objects.
"""

import json
import numpy as np
from typing import Any


def convert_numpy_types(obj: Any) -> Any:
    """
    Recursively convert numpy types to native Python types for JSON serialization.
    
    Args:
        obj: Object that may contain numpy types
        
    Returns:
        Object with numpy types converted to native Python types
    """
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_numpy_types(v) for v in obj]
    elif isinstance(obj, tuple):
        return tuple(convert_numpy_types(v) for v in obj)
    return obj


def safe_json_dumps(obj: Any, **kwargs) -> str:
    """
    Safely serialize object to JSON string, converting numpy types automatically.
    
    Args:
        obj: Object to serialize
        **kwargs: Additional arguments passed to json.dumps
        
    Returns:
        JSON string
    """
    try:
        # First try direct serialization
        return json.dumps(obj, **kwargs)
    except TypeError as e:
        if "not JSON serializable" in str(e):
            # Convert numpy types and try again
            converted_obj = convert_numpy_types(obj)
            return json.dumps(converted_obj, **kwargs)
        else:
            raise


def safe_json_dump(obj: Any, fp, **kwargs) -> None:
    """
    Safely serialize object to JSON file, converting numpy types automatically.
    
    Args:
        obj: Object to serialize
        fp: File-like object to write to
        **kwargs: Additional arguments passed to json.dump
    """
    try:
        # First try direct serialization
        json.dump(obj, fp, **kwargs)
    except TypeError as e:
        if "not JSON serializable" in str(e):
            # Convert numpy types and try again
            converted_obj = convert_numpy_types(obj)
            json.dump(converted_obj, fp, **kwargs)
        else:
            raise
