"""
AMosaic Core Constants

Standardized key names and constants used throughout the system to ensure
consistency and reduce confusion in data flow between components.
"""

# =============================================================================
# PIPELINE STATE KEYS
# =============================================================================

class PipelineStateKeys:
    """Standardized keys for pipeline execution state"""
    
    # Core execution state
    USER_INPUT = "user_input"
    INTENT = "intent" 
    ENTITIES = "entities"  # Standardized - all components use this
    PRODUCTS = "products"  # Standardized - all components use this
    
    # Execution metadata
    STATUS = "status"
    ERROR = "error"
    EXECUTION_TIME = "execution_time"
    COMPONENT_ID = "component_id"


# =============================================================================  
# PIPELINE RESULT KEYS
# =============================================================================

class PipelineResultKeys:
    """Standardized keys for pipeline execution results"""
    
    # Top-level result structure
    STATUS = "status"
    FINAL_STATE = "final_state" 
    PLAN = "plan"
    EXECUTION_METADATA = "execution_metadata"
    
    # Status values
    SUCCESS = "success"
    FAILED = "failed"
    ERROR = "error"


# =============================================================================
# GROUND TRUTH KEYS  
# =============================================================================

class GroundTruthKeys:
    """Standardized keys for ground truth data"""
    
    INTENT = "intent"
    PRODUCTS = "items"  # Keep as 'items' for backward compatibility with existing data
    

# =============================================================================
# METRICS KEYS
# =============================================================================

class MetricsKeys:
    """Standardized keys for metrics calculation"""
    
    PRECISION = "precision"
    RECALL = "recall" 
    F1_SCORE = "f1_score"
    VALID_CASES = "valid_cases"
    TOTAL_TESTS = "total_tests"
    SUCCESSFUL_TESTS = "successful_tests"
    ERROR_RATE = "error_rate"


# =============================================================================
# DEPRECATED KEYS (for migration)
# =============================================================================

class DeprecatedKeys:
    """Keys that are being phased out - used for backward compatibility"""
    
    # Old product keys - will be mapped to PipelineStateKeys.PRODUCTS
    RETRIEVED_PRODUCTS = "retrieved_products"
    RECOMMENDATIONS = "recommendations" 
    PRODUCT_RESULTS = "product_results"
    
    # Old entity keys - will be mapped to PipelineStateKeys.ENTITIES
    NAMED_ENTITIES = "named_entities"
