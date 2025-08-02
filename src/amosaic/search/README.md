# AMosaic Search Framework

A generic, extensible framework for searching optimal agent configurations across different use cases and domains.

## 🎯 **Overview**

The search framework provides a **100% generic** core that can be adapted to any use case through pluggable interfaces. All domain-specific logic is abstracted into separate utility modules, making the core search engine reusable and maintainable.

### **Architecture**

```
src/amosaic/search/
├── core.py              # Data structures, interfaces, protocols
├── generator.py         # Configuration generation logic
├── evaluator.py         # Configuration evaluation engine  
├── metrics.py           # Metrics calculation (component + workflow level)
├── tracker.py           # Component usage tracking & statistics
├── strategies.py        # Search strategies (exhaustive, similarity-based)
├── searcher.py          # Main coordinator class
└── __init__.py          # Package exports

workload/{use_case}/
└── search_utils.py      # Use-case specific implementations
```

## 🔧 **Core Interfaces**

The framework defines Protocol interfaces for pluggable behavior:

| Interface | Purpose | Current Implementation |
|-----------|---------|----------------------|
| `IntentMapper` | Map intent IDs to labels | `BrandConciergeIntentMapper` |
| `ProductExtractor` | Extract product names from results | `BrandConciergeProductExtractor` |
| `ComponentSelector` | Select optimal components for brands | `BrandConciergeComponentSelector` |
| `ProgressTracker` | Track and save search progress | `BrandConciergeProgressTracker` |
| `ConfigurationTemplates` | Provide brand/domain templates | `BrandConciergeMappings` |

## 🛍️ **Current: Brand Concierge**

### **Implementation**
- **Location**: `workload/brand_concierge/search_utils.py`
- **Domain**: Fashion retail assistant with brand-specific components
- **Features**: 4-bucket NER system, S1-S4 retrieval strategies, brand-specific heuristics

### **Components**
- **Intent Classification**: Brand-specific RoBERTa models (Gap, Gucci, Zara, Patagonia)
- **NER**: 4-bucket modular system with brand variants
- **Retrieval**: ProductRetriever with S1-S4 strategies (S4 hybrid performs best)
- **Evaluation**: Precision/Recall/F1 on product recommendations

### **Usage**
```python
from amosaic.search import search_agent_config, ComponentMapping
from workload.brand_concierge.search_utils import (
    BrandConciergeIntentMapper,
    BrandConciergeProductExtractor, 
    BrandConciergeComponentSelector,
    BrandConciergeProgressTracker,
    BrandConciergeMappings,
)

# Initialize brand-specific utilities
brand_mappings = BrandConciergeMappings()

# Execute search with pluggable interfaces
configs, metrics = search_agent_config(
    task_prompt="Casual everyday clothing assistant for Gap brand",
    test_set=test_cases,
    registry=registry,
    component_mapping=ComponentMapping(
        required_capabilities=["intent_classifier", "named_entity_recognition", "retrieval"],
        capability_to_role_mapping={
            "intent_classifier": "intent_classifier",
            "named_entity_recognition": "ner", 
            "retrieval": "retriever"
        }
    ),
    search_strategy="strategy_0",  # or "strategy_1" for similarity-based
    # Brand-specific interfaces
    intent_mapper=BrandConciergeIntentMapper(),
    product_extractor=BrandConciergeProductExtractor(),
    component_selector=BrandConciergeComponentSelector(),
    progress_tracker=BrandConciergeProgressTracker(),
    configuration_templates=brand_mappings,
    heuristic_rules=brand_mappings.HEURISTIC_RULES,
    target_brand="gap"
)
```

## 🚀 **Adding New Workflows**

### **Step 1: Create Use-Case Utilities**

Create `workload/{your_use_case}/search_utils.py` and implement the interfaces:

```python
class YourIntentMapper:
    """Implements IntentMapper interface"""
    def get_intent_label(self, component_id: str, intent_id: Any) -> str:
        # Your domain-specific intent mapping logic
        pass

class YourProductExtractor:
    """Implements ProductExtractor interface"""  
    def extract_product_name(self, product) -> str:
        # Your domain-specific product extraction logic
        pass

class YourComponentSelector:
    """Implements ComponentSelector interface"""
    def select_components_for_brand(self, brand: str, registry, capabilities: List[str]) -> Dict[str, str]:
        # Your domain-specific component selection logic
        pass

class YourProgressTracker:
    """Implements ProgressTracker interface"""
    def save_incremental_progress(self, evaluated_configs, metrics, brand: str, strategy: str, dry_run: bool = False):
        # Your domain-specific progress tracking logic
        pass

class YourConfigurationTemplates:
    """Implements ConfigurationTemplates interface"""
    def get_brand_config(self, brand: str) -> Optional[Dict[str, Any]]:
        # Your domain-specific configuration templates
        pass
    
    def get_all_brand_configs(self) -> Dict[str, Dict[str, Any]]:
        # Return all available templates
        pass
```

### **Step 2: Define Component Mapping**

```python
component_mapping = ComponentMapping(
    required_capabilities=["your_capability_1", "your_capability_2"],
    capability_to_role_mapping={
        "your_capability_1": "role_1", 
        "your_capability_2": "role_2"
    }
)
```

### **Step 3: Use the Framework**

```python
from amosaic.search import search_agent_config
from workload.your_use_case.search_utils import (
    YourIntentMapper, YourProductExtractor, YourComponentSelector,
    YourProgressTracker, YourConfigurationTemplates
)

configs, metrics = search_agent_config(
    task_prompt="Your domain-specific task description",
    test_set=your_test_cases,
    registry=registry,
    component_mapping=component_mapping,
    # Your domain-specific interfaces
    intent_mapper=YourIntentMapper(),
    product_extractor=YourProductExtractor(),
    component_selector=YourComponentSelector(),
    progress_tracker=YourProgressTracker(),
    configuration_templates=YourConfigurationTemplates(),
    heuristic_rules=your_heuristics,
    target_brand="your_target"
)
```

## 📊 **Search Strategies**

### **Strategy 0: Exhaustive Search**
- **Approach**: Systematically evaluates all possible component combinations
- **Best for**: Thorough exploration, finding global optimum
- **Output**: Complete trajectory with all evaluated configurations

### **Strategy 1a: Input Semantic Similarity** 🆕
- **Approach**: Pure input distribution comparison - compares ONLY test sets/conversations
- **Best for**: Cases where input patterns are the primary differentiator
- **Features**: 
  - Focuses solely on input conversation similarity
  - Finds single most similar existing brand
  - Uses that brand's optimal configuration directly
  - Fast execution (single configuration evaluation)
- **Perfect for**: "Which existing brand has the most similar customer input patterns?"

### **Strategy 1: Enhanced Similarity Search**
- **Approach**: Multi-factor similarity using task prompt + test sets + domain context
- **Best for**: Balanced similarity assessment with multiple factors
- **Features**: 
  - Task prompt (brand positioning, business context)
  - Test set patterns (input distribution)
  - Domain characteristics (implicit in prompt)
  - Component compatibility bonuses
- **Returns**: Top 2 most similar brands (changed from 3)
- **Other factors provide**: Brand positioning context, business domain nuances, component compatibility

### **Strategy 2: Hybrid Similarity Search**
- **Approach**: Generates ALL configurations, ranks by similarity, evaluates top N
- **Best for**: Getting top candidates by similarity (e.g., "top 20 out of 64")
- **Features**: 
  - Comprehensive configuration generation (like Strategy 0)
  - Smart similarity ranking (like Strategy 1)
  - Component-level similarity bonuses
  - Efficient evaluation of most promising candidates
- **Perfect for**: "I want top 20 out of 64 configs by similarity instead of exhaustive search"

## 🔍 **Strategy Comparison Table**

| Strategy | Configs Generated | Evaluation Focus | Speed | Best For |
|----------|------------------|------------------|-------|----------|
| **Strategy 0** | All possible (64) | Systematic exploration | Slow | Finding global optimum |
| **Strategy 1a** | 1 (single best) | Pure input similarity | Fastest | Input pattern matching |
| **Strategy 1** | 2 (top 2 brands) | Multi-factor similarity | Fast | Balanced brand similarity |
| **Strategy 2** | N (top N of all) | Similarity-guided ranking | Medium | Smart comprehensive search |

### **When to Use Each Strategy:**

**🎯 Strategy 1a (Input Semantic Similarity):**
```python
# When: Input conversation patterns are the key differentiator
# Example: "Find the brand with most similar customer questions"
search_strategy="strategy_1a"  # → 1 config, fastest execution
```

**🎯 Strategy 1 (Enhanced Similarity):**
```python
# When: Need balanced similarity across multiple factors
# Example: "Find brands similar in positioning AND input patterns"  
search_strategy="strategy_1"  # → 2 configs, considers task context
```

**🎯 Strategy 2 (Hybrid Similarity):**
```python
# When: Want comprehensive search guided by similarity
# Example: "Get top 20 most promising configs by similarity"
search_strategy="strategy_2", budget=20  # → 20 configs, smart ranking
```

**🎯 Strategy 0 (Exhaustive):**
```python
# When: Need complete exploration regardless of similarity
# Example: "Try everything systematically"
search_strategy="strategy_0", budget=64  # → All configs, thorough
```

## 🎛️ **Key Features**

### **Comprehensive Metrics**
- **Component-level**: Intent accuracy, NER entities extracted, retriever precision/recall
- **Workflow-level**: End-to-end F1-score, precision, recall on final outputs
- **Performance**: Latency, cost per workflow, total evaluation time

### **Real-time Monitoring**
- **Progress tracking**: Incremental JSON saves during search
- **Trajectory visualization**: Search path with improvements highlighted  
- **Component usage**: Statistics on which components were tried/succeeded

### **Constraint Satisfaction**
- **Latency constraints**: Maximum execution time per workflow
- **Cost constraints**: Maximum cost per workflow execution
- **Quality constraints**: Minimum F1-score requirements

### **Duplicate Detection**
- **Configuration signatures**: Avoid re-evaluating identical configurations
- **Efficiency**: Skip redundant combinations automatically

## 📈 **Benefits**

### **For Developers**
- **🔧 Maintainable**: Clear separation of concerns, focused modules
- **🧪 Testable**: Each component can be tested independently  
- **📚 Readable**: Self-documenting interfaces and protocols
- **⚡ Efficient**: Avoid redundant evaluations, smart caching

### **For Use Cases**
- **🎯 Generic**: Core search engine works for any domain
- **🔌 Pluggable**: Customize behavior through interfaces
- **📊 Comprehensive**: Detailed metrics at all levels
- **💾 Persistent**: Full search trajectory saved for analysis

### **For Research**
- **🔍 Transparent**: Complete evaluation trail for reproducibility
- **📈 Analyzable**: Rich metrics for understanding component interactions
- **🔄 Extensible**: Easy to add new search strategies or metrics
- **🎛️ Configurable**: Fine-tune constraints and parameters

## ⚙️ **Configuration**

### **Registry Setup**
```python
registry = Registry.from_config("path/to/registry_config.yaml")
```

### **Component Capabilities**
Ensure your registry components have the required capabilities:
```yaml
components:
  - id: "your_component_id"
    capabilities: ["intent_classifier", "named_entity_recognition"]
    # ... other component config
```

### **Constraints**
```python
constraints = {
    "max_latency_ms": 5000,      # 5 seconds max
    "max_cost_per_run_usd": 0.10, # 10 cents max
    "min_f1_score": 0.5          # 50% F1-score minimum
}
```

---

## 🔄 **Migration from Old search.py**

The original 1987-line `search.py` has been refactored into this modular architecture:

- **✅ All functionality preserved** - Same search algorithms, metrics, and output
- **✅ 100% backward compatible** - Existing scripts work unchanged  
- **✅ Brand-specific logic extracted** - Now in `workload/brand_concierge/search_utils.py`
- **✅ Generic core** - Ready for new use cases without modification

The old file is preserved as `search_old.py` for reference.