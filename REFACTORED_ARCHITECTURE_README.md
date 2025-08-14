# AMosaic: Modular Agentic Workflow Composition Framework

## Overview

AMosaic is a highly modular, generic, and extensible framework for composing and testing agentic workflows. The framework provides a clean separation between core orchestration logic and use-case specific implementations, enabling easy testing, debugging, and extension for new workflows and use cases.

## **REFACTORING PHILOSOPHY & GUIDANCE**

**Mission**: Complete redesign and reimplementation of both core logic and use-case workload components to achieve a modular, extensible, and stable codebase architecture.

### **Breaking Change Strategy**
This refactoring **prioritizes long-term architectural excellence over backward compatibility**:

- **Drop backward incompatible code** when it compromises clean design
- **Reimplement external integrations later** rather than compromise core architecture  
- **Leave TODOs for large breaking changes** that cannot be immediately addressed
- **Focus on core framework first**, workload integration second

### **Decision-Making Framework**
When implementing changes, always:

1. **Reassess against long-term vision** of modularity and extensibility
2. **Choose clean solutions over compatibility workarounds**
3. **Prioritize core framework stability** before external script updates
4. **Document breaking changes** with clear migration paths for future work

### **Implementation Phases Priority**
1. **Core Framework**: Interfaces, registry, pipelines, strategies
2. **Infrastructure**: Monitoring, utilities, configuration management
3. **Workload Integration**: External scripts, use-case specific components
4. **Compatibility Layers**: Only where absolutely essential

This approach ensures we build a robust, future-proof foundation rather than perpetuating technical debt through compatibility compromises.

## 🎉 **REFACTORING PROGRESS: PHASE D IN PROGRESS**

### **✅ COMPLETED PHASES (3/6)**
- **Phase A**: Core Orchestration Consolidation ✅
- **Phase B**: Component Management Consolidation ✅  
- **Phase C**: Search Strategy Consolidation ✅ **COMPLETED**

### **🔄 CURRENT PHASE**
- **Phase D**: Minimal Viable Functionality ⚡ **IN PROGRESS**

### **📊 CURRENT METRICS**
- **Overall Test Coverage**: 54% (9,537 lines, 5,149 covered)
- **Core Functionality Coverage**: 50% (2,743 lines, 1,398 covered)
- **Test Success Rate**: 97.9% (238 tests passing)
- **Search System**: 100% consolidated and operational
- **Component System**: Legacy adapter bridge in place, migration planned

### **🏆 PHASE C ACHIEVEMENTS**
- ✅ **15+ fragmented files** consolidated into 8 focused modules
- ✅ **4 core search strategies** fully operational
- ✅ **Zero deprecated code** remaining in search system
- ✅ **Comprehensive regression testing** framework operational
- ✅ **97.9% test success rate** with robust validation

### **🚀 PHASE D CURRENT STATUS**
- ✅ **Component Architecture**: Clean ComponentInterface defined
- ✅ **Legacy Bridge**: LegacyComponentAdapter providing compatibility
- ✅ **Migration Plan**: Detailed plan for native component migration created
- 🔄 **End-to-End Testing**: Working on full workflow validation

## 🚀 **REVISED APPROACH: FUNCTIONALITY-FIRST INCREMENTAL DEVELOPMENT**

### **NEW STRATEGY: End-to-End Functionality Before Optimization**

**Priority Shift**: Focus on getting the complete brand onboarding workflow operational before optimizing test coverage and performance metrics.

**Target Goal**: Enable successful execution of `run_full_search_suite.py` for brand onboarding workflow.

**Key Principle**: Build working end-to-end functionality incrementally, then enhance with performance optimizations and comprehensive testing.

## Core Design Principles

### 1. Separation of Concerns ✅ **IMPLEMENTED**
- **Core Logic**: Generic workflow orchestration, planning, and execution
- **Domain Logic**: Reusable components and strategies  
- **Use-Case Logic**: Specific configurations and customizations

### 2. Configuration-Driven Architecture ✅ **IMPLEMENTED**
- All behavior is externalized to configuration files
- No hardcoded paths, types, or use-case specific logic in core modules
- Environment-specific overrides and defaults supported

### 3. Interface-Based Design ✅ **IMPLEMENTED**
- All major components implement well-defined interfaces
- Easy to mock for testing and extend for new use cases
- Stable APIs with backward compatibility guarantees

### 4. Extensible Plugin Architecture ✅ **IMPLEMENTED**
- Components, strategies, and pipelines are pluggable
- Dynamic loading and registration of new implementations
- Composition over inheritance for flexibility

## Architecture Overview

```
AMosaic Framework
├── Core Engine (Generic)
│   ├── Orchestrator: Workflow execution engine
│   ├── Planner: Abstract planning interfaces
│   ├── Executor: Multi-strategy workflow execution
│   └── State: Dynamic state management
├── Component System
│   ├── Registry: Component discovery and management
│   ├── Metadata: Component schema and validation
│   └── Loader: Dynamic component instantiation
├── Pipeline Framework
│   ├── Generic Pipeline: Configurable pipeline implementation
│   ├── Pipeline Factory: Configuration-driven instantiation
│   └── Evaluation: Pluggable metrics and evaluation
├── Search & Strategy Engine
│   ├── Strategy Framework: Generic search strategies
│   ├── Evaluator: Strategy performance evaluation
│   └── Composition: Strategy combination and optimization
└── Infrastructure
    ├── Configuration: Schema-driven configuration management
    ├── Monitoring: Structured observability and metrics
    └── Utilities: Common operations and helpers
```

## Module Structure and Responsibilities

### Core Module (`src/amosaic/core/`)

The core module contains the fundamental orchestration logic that is completely generic and use-case agnostic.

#### `Orchestrator`
**Purpose**: Execute workflows by building and running LangGraph state machines

**Key Features**:
- Dynamic state schema based on configuration
- Component instantiation and execution
- Error handling and recovery mechanisms
- Execution hooks for monitoring and debugging

**Interface**:
```python
class Orchestrator:
    def __init__(self, registry: Registry, config: OrchestratorConfig)
    def execute(self, plan: List[str], initial_state: Dict[str, Any]) -> Dict[str, Any]
    def add_execution_hook(self, hook: ExecutionHook)
```

#### `Planner` (Abstract Base)
**Purpose**: Define planning contracts for component selection and ordering

**Key Features**:
- Capability-based component filtering
- Multi-strategy planning support
- Planning context management
- Extensible planning algorithms

**Interface**:
```python
class Planner(ABC):
    @abstractmethod
    def plan(self, user_input: str, state: Dict, capabilities: List[str]) -> List[str]
    
    def validate_plan(self, plan: List[str]) -> bool
    def get_planning_context(self) -> PlanningContext
```

#### `Executor`
**Purpose**: Manage different execution strategies (static, greedy, adaptive)

**Key Features**:
- Multiple execution strategies
- Execution context management
- Performance monitoring
- Result formatting and validation

#### `State`
**Purpose**: Generic state management with dynamic schemas

**Key Features**:
- Dynamic state schema definition
- State validation and transformation
- State history and versioning
- Serialization and persistence

### Interfaces Module (`src/amosaic/interfaces/`)

Defines all the contracts and protocols that components must implement.

#### Key Interfaces:
- `Pipeline`: Pipeline lifecycle and execution contracts
- `Component`: Component interface and metadata contracts
- `Strategy`: Search strategy and evaluation contracts
- `Config`: Configuration loading and validation contracts

### Component System Status & Migration Plan

#### **Legacy Adapter Status** ⚠️

**Current State**: The system currently uses a `LegacyComponentAdapter` to bridge between:
- **Legacy Components**: Components with `__call__` interface (IntentClassifier, NERProcessor, ProductRetriever)
- **New Architecture**: Components implementing `ComponentInterface` (execute, validate_input, get_metadata)

**Migration Status**: 
- ✅ **Migration Plan Complete**: Detailed plan created for native component migration
- 🎯 **Timeline**: 2-3 days to complete migration and remove legacy adapter
- ⚡ **Feasibility**: High - minimal blockers identified, straightforward implementation

**Future State**: The legacy adapter will be **deprecated and removed** once all components are migrated to native `ComponentInterface` implementations.

#### **Component Migration Plan** 📋

**Phase D.5: Component Migration (Optional - 2-3 days)**
1. **Create Native Component Implementations** (1 day)
   - `IntentClassifierComponent` - Direct PyTorch/Transformers wrapper
   - `NERProcessorComponent` - Direct NER processing wrapper  
   - `ProductRetrieverComponent` - Direct retrieval strategy wrapper

2. **Update Component Cards** (0.5 days)
   - Modify YAML cards to specify `component_type: "native_*"`
   - Remove legacy `component_path` references

3. **Update Registry Factory** (0.5 days)
   - Add `NativeComponentFactory` for creating native components
   - Maintain backward compatibility during transition

4. **Test & Remove Legacy Adapter** (1 day)
   - Run full regression tests
   - Remove `LegacyComponentAdapter` class
   - Clean up imports and references

**Benefits of Migration**:
- 🧹 **Cleaner Architecture**: Remove adapter layer complexity
- 🚀 **Better Performance**: No adapter overhead
- 🔧 **Easier Maintenance**: Direct implementation easier to debug
- 📈 **Better Extensibility**: Native components leverage full interface features

### Registry Module (`src/amosaic/registry/`)

Manages component discovery, registration, and instantiation.

#### `Registry`
**Purpose**: Central component registry with dynamic loading

**Key Features**:
- Component discovery from multiple sources
- Metadata validation and management
- Dynamic component instantiation
- Capability-based component queries

**Configuration-Driven**:
```yaml
registry:
  component_paths:
    - "workload/*/components/"
    - "custom/components/"
  metadata_schema: "schemas/component_schema.yaml"
  validation_rules: "strict"
```

#### `Metadata`
**Purpose**: Component metadata management and validation

**Key Features**:
- Schema-based validation
- Version management
- Capability tracking
- Dependency resolution

#### `Loader`
**Purpose**: Dynamic loading and instantiation of components

**Key Features**:
- Safe dynamic imports
- Dependency injection
- Error handling and validation
- Component lifecycle management

### Pipeline Module (`src/amosaic/pipelines/`)

Generic pipeline implementations that work with any use case through configuration.

#### `GenericPipeline`
**Purpose**: Configurable pipeline that adapts to different use cases

**Key Features**:
- Configuration-driven behavior
- Pluggable planners and strategies
- Configurable evaluation metrics
- Error handling and recovery

**Configuration Example**:
```yaml
pipeline:
  type: "generic"
  planner:
    type: "greedy"
    config:
      max_iterations: 10
      selection_strategy: "capability_based"
  orchestrator:
    state_schema: "schemas/workflow_state.yaml"
    execution_hooks: ["monitoring", "logging"]
  evaluator:
    metrics: ["accuracy", "latency", "cost"]
    output_format: "json"
```

#### `PipelineFactory`
**Purpose**: Create and configure pipelines based on configuration

**Key Features**:
- Configuration parsing and validation
- Pipeline type discovery
- Dependency injection
- Error handling and defaults

### Search Module (`src/amosaic/search/`)

Generic search and strategy framework for workflow optimization.

#### `BaseStrategy`
**Purpose**: Base class for all search strategies

**Key Features**:
- Common strategy interface
- Configuration management
- Metrics collection
- Strategy composition support

#### Strategy Implementations:
- `GreedyStrategy`: Greedy search with configurable heuristics
- `RandomStrategy`: Random search with constraints
- `LLMStrategy`: LLM-guided search with configurable prompts
- `HybridStrategy`: Combination of multiple strategies

**Configuration Example**:
```yaml
strategy:
  type: "greedy"
  config:
    max_iterations: 100
    improvement_threshold: 0.01
    selection_criteria:
      - capability_match: 1.0
      - performance_history: 0.8
      - resource_cost: 0.3
```

### Monitoring Module (`src/amosaic/monitoring/`)

Structured monitoring and observability system.

#### `MonitoringSystem`
**Purpose**: Configurable monitoring and metrics collection

**Key Features**:
- Structured event logging
- Configurable metrics collection
- Multiple output backends
- Performance monitoring

**Configuration Example**:
```yaml
monitoring:
  enabled: true
  level: "INFO"
  backends:
    - type: "file"
      path: "logs/amosaic.log"
    - type: "prometheus"
      endpoint: "localhost:9090"
  metrics:
    - execution_time
    - component_usage
    - error_rates
    - resource_utilization
```

### Configuration Module (`src/amosaic/config/`)

Comprehensive configuration management system.

#### `ConfigLoader`
**Purpose**: Load and validate configurations from multiple sources

**Key Features**:
- Multiple format support (YAML, JSON, environment variables)
- Schema validation
- Configuration merging and inheritance
- Environment-specific overrides

**Configuration Hierarchy**:
1. Default configurations (built-in)
2. System configurations (`/etc/amosaic/`)
3. User configurations (`~/.amosaic/`)
4. Project configurations (`./config/`)
5. Environment variables (`AMOSAIC_*`)
6. Command-line arguments

## Usage Examples

### Basic Workflow Execution

```python
from amosaic import AMosaicFramework

# Load configuration
config = AMosaicFramework.load_config("config/my_workflow.yaml")

# Initialize framework
framework = AMosaicFramework(config)

# Execute workflow
result = framework.execute_workflow(
    user_input="Find products for outdoor activities",
    pipeline_type="search_and_retrieve"
)

print(f"Result: {result}")
```

### Custom Component Registration

```python
from amosaic.interfaces import Component
from amosaic import Registry

class MyCustomComponent(Component):
    def __init__(self, config):
        self.config = config
    
    def execute(self, state):
        # Custom logic here
        return updated_state

# Register component
registry = Registry.from_config("config/registry.yaml")
registry.register_component("my_custom", MyCustomComponent)
```

### Custom Pipeline Configuration

```yaml
# config/my_pipeline.yaml
pipeline:
  type: "generic"
  name: "My Custom Workflow"
  
  # State schema definition
  state_schema:
    required_fields:
      - user_input: str
      - intent: int
    optional_fields:
      - entities: list
      - products: list
  
  # Planner configuration
  planner:
    type: "llm_guided"
    config:
      model: "gpt-4"
      temperature: 0.1
      max_tokens: 1000
      prompt_template: "templates/planning_prompt.txt"
  
  # Required capabilities for this pipeline
  required_capabilities:
    - "intent_classification"
    - "entity_extraction"
    - "product_retrieval"
  
  # Evaluation configuration
  evaluation:
    metrics:
      - name: "accuracy"
        weight: 0.7
      - name: "latency"
        weight: 0.2
      - name: "cost"
        weight: 0.1
    
    test_sets:
      - "test_data/integration_tests.json"
      - "test_data/performance_tests.json"

# Registry configuration
registry:
  component_paths:
    - "components/"
    - "custom_components/"
  
  metadata_validation: "strict"
  
  component_filters:
    - type: "capability"
      required: ["intent_classification", "entity_extraction"]
    - type: "version"
      min_version: "1.0.0"

# Monitoring configuration
monitoring:
  enabled: true
  level: "INFO"
  
  structured_logging:
    format: "json"
    timestamp: true
    trace_id: true
  
  metrics:
    execution_time: true
    component_usage: true
    error_tracking: true
```

### Testing Framework Integration

```python
import pytest
from amosaic.testing import WorkflowTestFramework

class TestMyWorkflow:
    def setup_method(self):
        self.framework = WorkflowTestFramework.from_config("test_config.yaml")
    
    def test_workflow_execution(self):
        result = self.framework.execute_test_case("test_cases/basic_search.json")
        assert result["status"] == "success"
        assert "products" in result["final_state"]
    
    def test_component_isolation(self):
        # Test individual components in isolation
        component = self.framework.get_component("intent_classifier")
        result = component.execute({"user_input": "test input"})
        assert result["intent"] is not None
```

## Extension Points

### Adding New Pipeline Types

1. Create pipeline configuration schema
2. Implement pipeline class inheriting from `BasePipeline`
3. Register pipeline type in factory
4. Add configuration validation rules

### Adding New Search Strategies

1. Implement `BaseStrategy` interface
2. Define strategy configuration schema
3. Register strategy in strategy factory
4. Add strategy evaluation metrics

### Adding New Component Types

1. Implement `Component` interface
2. Define component metadata schema
3. Create component configuration
4. Register in component registry

### Adding New Monitoring Backends

1. Implement `MonitoringBackend` interface
2. Define backend configuration schema
3. Register backend in monitoring system
4. Add backend-specific metrics

## Comprehensive Testing Framework

### Testing Architecture

AMosaic implements a comprehensive multi-layered testing strategy that ensures reliability, maintainability, and extensibility of both core framework and workload-specific functionality.

#### Testing Structure

```
src/amosaic/tests/                  # Core framework tests
├── conftest.py                     # Global test configuration and fixtures
├── unit/                          # Fast, isolated unit tests (90%+ coverage)
├── integration/                   # Component interaction tests
├── e2e/                          # End-to-end scenario tests
├── workload_integration/          # Framework-workload integration tests
├── fixtures/                     # Shared test fixtures and mock data
└── utils/                       # Test utilities and helpers

workload/*/tests/                  # Workload-specific tests
├── unit/                         # Workload component unit tests
├── integration/                  # Workload workflow integration tests
└── e2e/                         # Workload end-to-end scenario tests
```

### Testing Principles

1. **Test Pyramid Structure**: Heavy unit tests, moderate integration tests, minimal E2E tests
2. **Test Independence**: Each test runs in isolation with proper setup/teardown
3. **Mirror Source Structure**: Test directory structure mirrors source code organization
4. **Performance Requirements**: Unit tests <1s, integration <10s, E2E <30s
5. **Deterministic Results**: All tests produce consistent results across environments

## Testing Strategy

### Unit Testing
- Core logic tested in isolation with mocked dependencies
- Interface compliance testing for all implementations
- Configuration validation testing
- Error handling and edge case testing

### Integration Testing
- End-to-end workflow execution testing
- Component interaction testing
- Configuration loading and validation testing
- Monitoring and logging testing

### Performance Testing
- Workflow execution performance benchmarks
- Component loading and instantiation benchmarks
- Memory usage and resource utilization testing
- Scalability testing with large component registries

### Compatibility Testing
- Backward compatibility with existing configurations
- Cross-platform compatibility testing
- Version migration testing
- API stability testing

## Migration Guide

### From Current Implementation

1. **Update Imports**: Change from specific modules to generic interfaces
2. **Externalize Configuration**: Move hardcoded values to configuration files
3. **Update Component Registration**: Use new registry configuration format
4. **Update Pipeline Definitions**: Convert to generic pipeline configurations
5. **Update Monitoring**: Migrate to structured logging and metrics

### Backward Compatibility

The refactored framework maintains backward compatibility through:
- Configuration migration tools
- Legacy API adapters
- Gradual migration support
- Comprehensive documentation

## Performance Considerations

### Optimizations
- Lazy loading of components and configurations
- Caching of frequently used components
- Optimized state management and serialization
- Reduced logging overhead in hot paths

### Scalability
- Support for distributed component registries
- Horizontal scaling of workflow execution
- Resource pooling and management
- Efficient memory usage patterns

## Security Considerations

### Component Security
- Sandboxed component execution
- Input validation and sanitization
- Resource usage limits
- Secure dynamic loading

### Configuration Security
- Configuration encryption support
- Secure credential management
- Access control for sensitive configurations
- Audit logging for configuration changes

## 🎯 **REVISED PHASE ROADMAP: FUNCTIONALITY-FIRST APPROACH**

### **Phase D: Minimal Viable Functionality (CURRENT - 4 days)**
**Goal**: Get end-to-end brand onboarding workflow operational

#### **Phase D.1: Core Component Integration (Day 1)**
- ✅ Fix component registry and loading issues
- ✅ Validate core components (intent, NER, retrieval) work
- ✅ Get basic pipeline execution working
- **Success**: `workload/brand_concierge/run.py --pipeline random` works

#### **Phase D.2: Search Strategy Integration (Day 2)**  
- ✅ Integrate 4 search strategies with new component system
- ✅ Test strategy execution and result collection
- ✅ Enable multi-strategy comparison
- **Success**: All 4 search strategies execute successfully

#### **Phase D.3: Full Suite Integration (Day 3)**
- ✅ Get `run_full_search_suite.py` working end-to-end
- ✅ Test monitoring and visualization integration
- ✅ Validate brand onboarding workflow
- **Success**: `python run_full_search_suite.py --brand gap --dry-run-only` works

#### **Phase D.4: Robustness & Polish (Day 4)**
- ✅ Add proper error handling and validation
- ✅ Improve configuration and debugging
- ✅ Establish performance baseline
- **Success**: Reliable brand onboarding with good error messages

### **Phase E: Performance Optimization (DEFERRED)**
- Component caching and loading optimization
- Memory usage improvements  
- Performance benchmarking and tuning

### **Phase F: Test Coverage Enhancement (DEFERRED)**
- Comprehensive test suite (80%+ coverage)
- Integration and end-to-end testing
- Performance regression testing

### **Phase G: Workload Migration (DEFERRED)**
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation between core framework and workloads

### **Future Phases: Advanced Features**
- Distributed execution support
- Advanced monitoring and observability
- Plugin marketplace and visual designer
- AI/ML integration for workflow optimization