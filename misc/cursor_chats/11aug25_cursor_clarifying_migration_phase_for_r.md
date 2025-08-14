# Clarifying migration phase for re-architecture
_Exported on 14/08/2025 at 10:13:38 GMT+5:30 from Cursor (1.4.3)_

---

**User**

Im looking at the D plan and phase of the re-architecture. is this the phase that will migrate the /src/workload/brand_concierge/ use-case to use the new code and architecture? or is there another phase that needs to be added?

---

**Cursor**

Looking at the Phase D plan and the overall refactoring documentation, **Phase D does NOT handle the workload migration**. Phase D is focused specifically on modernizing the core component system itself (ComponentLoader, ComponentManager, etc.).

Let me search for information about workload integration in the current architecture plans:

Based on my analysis of the documentation, **Phase D does NOT handle workload migration**. Here's what I found:

## Current Phase D Focus
Phase D is specifically focused on **modernizing the core component system**:
- ComponentLoader enhancement (38% → 80%+ coverage)
- ComponentManager modernization (42% → 80%+ coverage) 
- ComponentRegistry enhancement (56% → 80%+ coverage)
- ComponentWrapper completion (77% → 90%+ coverage)

## Workload Integration Is Missing From Current Plan

Looking at the planned phases:

### **Current 6-Phase Plan:**
- ✅ **Phase A**: Core Orchestration Consolidation 
- ✅ **Phase B**: Component Management Consolidation  
- ✅ **Phase C**: Search Strategy Consolidation 
- 🔄 **Phase D**: Component System Modernization *(current)*
- **Phase E**: Monitoring & Utilities Enhancement
- **Phase F**: Final Integration & Validation

### **The Gap:**
**None of these phases explicitly address migrating the `/workload/brand_concierge/` use-case to the new architecture.**

## Recommendation: Add Phase G

Based on the refactoring philosophy that states **"Focus on core framework first, workload integration second"**, you need to add:

### **Phase G: Workload Integration & Migration**
**Goal**: Migrate existing workloads to use the new modular architecture

**Key Tasks**:
1. **Remove hardcoded brand_concierge references** from core modules
2. **Migrate brand_concierge components** to new component system
3. **Create configuration-driven workload definitions**
4. **Update workload-specific scripts** to use new APIs
5. **Comprehensive workload integration testing**

**Files to Address**:
- `src/amosaic/visualization.py` (line 34): Hardcoded output directory
- `src/amosaic/search/new_strategies.py` (line 136): Hardcoded pipeline type
- `src/amosaic/pipelines/naive_heuristics.py` (line 103): Brand-specific logic
- All files in `/workload/brand_concierge/` that use old APIs

This phase should come **after** Phase F to ensure the core framework is completely stable before migrating workloads to use it.

---

**User**

Current Phase D Focus
Phase D is specifically focused on modernizing the core component system:
ComponentLoader enhancement (38% → 80%+ coverage)
ComponentManager modernization (42% → 80%+ coverage)
ComponentRegistry enhancement (56% → 80%+ coverage)
ComponentWrapper completion (77% → 90%+ coverage)

in this, is the main focus to increase coverage wrt the test cases? what do the percentages mean?

---

**Cursor**

You've identified a key point! Let me clarify what those percentages mean and whether Phase D is primarily about test coverage.

Perfect! Now I can clearly explain what those percentages mean and what Phase D is really about.

## What the Coverage Percentages Mean

The percentages refer to **test code coverage** - specifically **line coverage** from running the test suite. Looking at the `coverage.xml` file:

- **ComponentLoader**: 38% coverage = 38% of the code lines are executed during tests
- **ComponentManager**: 42% coverage = 42% of the code lines are tested  
- **ComponentRegistry**: 56% coverage = 56% of the code lines are covered by tests
- **ComponentWrapper**: 77% coverage = 77% of the code lines are tested

This is confirmed by the coverage.xml showing `line-rate="0.3768"` (37.68%) for `loader.py`, which matches the ~38% mentioned in the plan.

## Phase D Is NOT Just About Test Coverage

**The main focus is NOT just increasing test coverage.** The coverage percentages are **indicators of areas needing enhancement**, but Phase D has much broader goals:

### **Primary Focus Areas:**

1. **🔧 Functional Enhancements** (The Real Work):
   - **Enhanced Module Loading**: Better dynamic import handling with error recovery
   - **Dependency Resolution**: Robust dependency injection and circular dependency detection
   - **Caching System**: Intelligent component caching for performance
   - **Version Management**: Component versioning and compatibility checking
   - **Lifecycle Management**: Component states (loaded, active, inactive, failed)
   - **Health Monitoring**: Component health checking and auto-recovery

2. **📊 Performance Improvements**:
   - 50-75% faster component instantiation
   - 20-30% reduction in memory footprint  
   - 3-5x faster component discovery and search
   - 90%+ reduction in system downtime from failures

3. **🔗 Integration Enhancements**:
   - Better monitoring system integration
   - Enhanced error handling and recovery
   - Improved configuration management

### **Test Coverage is a Quality Indicator**

The coverage targets (38% → 80%+) are **success metrics** to ensure the new functionality is properly tested, not the primary deliverable. Low coverage indicates:

- **Untested edge cases** (like error handling)
- **Fragile code paths** (like dynamic loading)
- **Missing validation** (like dependency resolution)

## The Real Value of Phase D

Phase D transforms the component system from "functional but fragile" to "production-ready and robust" by:

1. **Adding missing functionality** (caching, health monitoring, version management)
2. **Hardening existing code** (better error handling, dependency resolution)  
3. **Improving performance** (faster loading, better resource management)
4. **Ensuring reliability** through comprehensive testing

The coverage increase is a **byproduct** of implementing these enhancements properly with full test coverage, not the primary goal itself.

---

**User**

I would like to go in incremental steps. We can improve the test coverage and performance later once we have the current functionality working end to end in the new architecture. the functionality here refers to both static and dynamic registry, workflow execution, processing event log from the execution, running the search for a new workload, compare the results based on different strategies. can we realign the phases based on this? for example I want to get to a point where i can run run_full_search_suite.py to be able to onboard a new brand for brand_concierge

---

**Cursor**

You're absolutely right! Let's take a **functionality-first, incremental approach** rather than focusing on test coverage percentages. The goal should be to get the end-to-end system working with the new architecture first.

Let me analyze what needs to work for `run_full_search_suite.py` and the brand onboarding process:

Perfect! Now I understand what needs to work end-to-end. Let me create a **functionality-first, incremental phase plan** that gets you to a working system quickly.

## 🎯 **REALIGNED PHASE PLAN: Functionality-First Approach**

You're absolutely right! Let's focus on **getting the end-to-end functionality working** first, then optimize coverage and performance later. Here's the revised approach:

## **CORE FUNCTIONALITY REQUIREMENTS** (Based on Analysis)

To make `run_full_search_suite.py` work for brand onboarding, we need these **essential components working**:

### **1. Component System (Registry + Loading)**
- ✅ **Registry**: Load component cards from `workload/brand_concierge/cards/`
- ✅ **Component Loading**: Instantiate components dynamically
- ✅ **Component Execution**: Execute components in workflow chains

### **2. Workflow Execution System**
- ✅ **Pipeline Execution**: RandomPipeline, ManualPipeline, NaiveHeuristicsPipeline
- ✅ **State Management**: Pass state between components
- ✅ **Orchestration**: Execute component chains (intent → NER → retrieval)

### **3. Search Strategy System** 
- ✅ **4 Core Strategies**: Exhaustive, Input Similarity, Greedy Static, Greedy Dynamic
- ✅ **Strategy Execution**: Run strategies with different configurations
- ✅ **Result Comparison**: Compare strategy performance

### **4. Monitoring & Event Processing**
- ✅ **Event Logging**: Capture workflow execution events
- ✅ **Performance Tracking**: Track component execution metrics
- ✅ **Result Visualization**: Generate comparison charts

## **REVISED PHASE D: Minimal Viable Functionality**

### **Phase D.1: Core Component System Integration (Day 1)**
**Goal**: Get basic component loading and execution working

**Tasks**:
1. **Fix Component Registry Issues**
   - Ensure `Registry.from_config()` works with brand_concierge configs
   - Fix any import/path issues in component loading
   - Test basic component instantiation

2. **Validate Core Components Work**
   - Test `intent_classifier` components load and execute
   - Test `named_entity_recognition` components work  
   - Test `retrieval` components work
   - Fix any immediate blocking issues

3. **Basic Pipeline Execution**
   - Get `RandomPipeline` working end-to-end
   - Test simple workflow: input → intent → NER → retrieval
   - Ensure state passing works between components

**Success Criteria**: `workload/brand_concierge/run.py --pipeline random` works

### **Phase D.2: Search Strategy Integration (Day 2)**
**Goal**: Get the 4 search strategies working with new architecture

**Tasks**:
1. **Strategy System Integration**
   - Ensure search strategies can access the new component system
   - Fix any import/compatibility issues
   - Test strategy execution with real components

2. **Basic Search Execution**
   - Get one strategy (e.g., exhaustive) working end-to-end
   - Test workflow selection and execution
   - Ensure result collection works

3. **Multi-Strategy Support**
   - Get all 4 strategies working
   - Test strategy switching and comparison
   - Fix any blocking integration issues

**Success Criteria**: Basic search execution works for all 4 strategies

### **Phase D.3: Full Suite Integration (Day 3)**
**Goal**: Get `run_full_search_suite.py` working end-to-end

**Tasks**:
1. **Suite Runner Integration**
   - Fix any import/path issues in `run_full_search_suite.py`
   - Ensure monitoring system integration works
   - Test dry-run functionality

2. **End-to-End Validation**
   - Test full suite execution with a simple brand (e.g., gap)
   - Ensure results are generated and saved
   - Test visualization generation

3. **Brand Onboarding Workflow**
   - Test onboarding a new brand through the full pipeline
   - Ensure all output files are generated correctly
   - Validate result comparison works

**Success Criteria**: `python run_full_search_suite.py --brand gap --dry-run-only` works

### **Phase D.4: Robustness & Polish (Day 4)**
**Goal**: Handle edge cases and improve reliability

**Tasks**:
1. **Error Handling**
   - Add proper error handling for component failures
   - Improve error messages and debugging info
   - Handle missing components gracefully

2. **Configuration Validation**
   - Ensure configs are properly validated
   - Add helpful error messages for misconfigurations
   - Test with different brand configurations

3. **Performance Baseline**
   - Measure current performance as baseline
   - Identify obvious bottlenecks
   - Document performance characteristics

**Success Criteria**: System works reliably for brand onboarding with good error messages

## **DEFERRED TO LATER PHASES**

### **Phase E: Performance Optimization** 
- Component caching and optimization
- Memory usage improvements
- Loading time optimization

### **Phase F: Test Coverage Enhancement**
- Comprehensive test suite (80%+ coverage)
- Integration tests
- Performance benchmarks

### **Phase G: Workload Migration**
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation of concerns

## **IMMEDIATE NEXT STEPS**

### **START HERE:**

1. **Test Current State** (Next 30 minutes):
   ```bash
   # Test basic workflow
   cd /sensei-fs-3/users/dhgarg/AMosaic
   python workload/brand_concierge/run.py --pipeline random
   
   # Test full suite
   python run_full_search_suite.py --brand gap --dry-run-only --test-mode
   ```

2. **Identify Immediate Blockers**: Document what breaks and why

3. **Start Phase D.1**: Fix the most critical issues preventing basic functionality

This approach will get you to a **working brand onboarding system much faster** than focusing on test coverage percentages. Once the core functionality works, we can incrementally improve performance and coverage.

**Does this revised approach align with your goals?** Should we start with the testing phase to identify the current blockers?

```shellscript
   # Test basic workflow
   cd /sensei-fs-3/users/dhgarg/AMosaic
   python workload/brand_concierge/run.py --pipeline random
   
   # Test full suite
   python run_full_search_suite.py --brand gap --dry-run-only --test-mode
```

---

**User**

Yes, but i want to first document this in the readme files by updating the content that is there in these files. let us detail out the plan in these readme files and delete the ones that are no longer needed. if the phase is deferred and the readme might be needed later, it can be renamed. let us come up with a comprehensive plan based on the guide and architecture. then we should commit these first before proceeding

---

**Cursor**

Excellent approach! Let's first document the revised plan properly in the README files, clean up outdated documentation, and commit before proceeding. This ensures we have a clear roadmap and clean documentation.

Let me first audit the current documentation files to understand what we have:

Now let me understand the current documentation structure and create a comprehensive plan:

## 📋 **DOCUMENTATION AUDIT RESULTS**

**Current Documentation Files:**
1. **`REFACTORED_ARCHITECTURE_README.md`** ✅ **KEEP & UPDATE** - Main architecture documentation
2. **`REFACTORING_GUIDE.md`** ✅ **KEEP & UPDATE** - Authoritative refactoring guide  
3. **`PHASE_D_PLAN.md`** 🔄 **REPLACE** - Current test-coverage focused plan
4. **`REFACTORING_PLAN.md`** ❌ **DELETE** - Deprecated detailed technical plan (850+ lines, superseded by guide)

## 🎯 **DOCUMENTATION UPDATE PLAN**

### **Step 1: Update REFACTORED_ARCHITECTURE_README.md**

```markdown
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

## 🎉 **REFACTORING PROGRESS: PHASE C COMPLETE**

### **✅ COMPLETED PHASES (3/6)**
- **Phase A**: Core Orchestration Consolidation ✅
- **Phase B**: Component Management Consolidation ✅  
- **Phase C**: Search Strategy Consolidation ✅ **JUST COMPLETED**

### **📊 CURRENT METRICS**
- **Overall Test Coverage**: 54% (9,537 lines, 5,149 covered)
- **Core Functionality Coverage**: 50% (2,743 lines, 1,398 covered)
- **Test Success Rate**: 97.9% (238 tests passing)
- **Search System**: 100% consolidated and operational

### **🏆 PHASE C ACHIEVEMENTS**
- ✅ **15+ fragmented files** consolidated into 8 focused modules
- ✅ **4 core search strategies** fully operational
- ✅ **Zero deprecated code** remaining in search system
- ✅ **Comprehensive regression testing** framework operational
- ✅ **97.9% test success rate** with robust validation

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

## Future Roadmap

### Phase 1: Core Refactoring (Current)
- Interface definition and core extraction
- Configuration-driven architecture
- Generic pipeline implementation

### Phase 2: Advanced Features
- Distributed execution support
- Advanced monitoring and observability
- Performance optimization
- Security enhancements

### Phase 3: Ecosystem
- Plugin marketplace
- Visual workflow designer
- Advanced testing tools
- Documentation and tutorials

### Phase 4: AI/ML Integration
- Automated workflow optimization
- Intelligent component selection
- Predictive performance modeling
- Automated testing generation
```

```markdown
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

## 🎉 **REFACTORING PROGRESS: PHASE C COMPLETE**

### **✅ COMPLETED PHASES (3/6)**
- **Phase A**: Core Orchestration Consolidation ✅
- **Phase B**: Component Management Consolidation ✅  
- **Phase C**: Search Strategy Consolidation ✅ **JUST COMPLETED**

### **📊 CURRENT METRICS**
- **Overall Test Coverage**: 54% (9,537 lines, 5,149 covered)
- **Core Functionality Coverage**: 50% (2,743 lines, 1,398 covered)
- **Test Success Rate**: 97.9% (238 tests passing)
- **Search System**: 100% consolidated and operational

### **🏆 PHASE C ACHIEVEMENTS**
- ✅ **15+ fragmented files** consolidated into 8 focused modules
- ✅ **4 core search strategies** fully operational
- ✅ **Zero deprecated code** remaining in search system
- ✅ **Comprehensive regression testing** framework operational
- ✅ **97.9% test success rate** with robust validation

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
```

### **Step 2: Update REFACTORING_GUIDE.md**

```markdown
# AMosaic Refactoring Guide - AUTHORITATIVE REFERENCE

> **This is the SINGLE source of truth for the AMosaic refactoring effort.**
> All other planning documents are deprecated and will be deleted.

## 🎯 **CURRENT STATUS**

### ✅ **COMPLETED PHASES**

#### **Phase A: Core Orchestration Consolidation** ✅ **DONE**
- ✅ **Unified orchestrator** - Combined `orchestrator.py` + `core/execution_engine.py` 
- ✅ **LangGraph integration** - Fully preserved and enhanced
- ✅ **Configurable state schemas** - No more hardcoded types
- ✅ **Monitoring foundation** - Migrated logging system
- ✅ **Performance tracking** - Built-in execution metrics

**Location**: `src/amosaic/core/orchestration/`
**Files Ready for Deletion**: `orchestrator.py`, `logging.py` (after import updates)

### ✅ **COMPLETED PHASES**

#### **Phase B: Component Management Consolidation** ✅ **COMPLETED**

**Goal**: Consolidate all component-related functionality into `core/components/` ✅

**Completed Migrations**:
- ✅ `registry.py` → `core/components/registry.py` (Enhanced with better config)
- ✅ `component_wrapper.py` → `core/components/wrapper.py` (Enhanced monitoring)
- ✅ `core/component_manager.py` → `core/components/manager.py` (Consolidated)
- ✅ Created `core/components/loader.py` (New dynamic loading system)

**Key Improvements**:
- ✅ **Unified component system** - Single location for all component functionality
- ✅ **Enhanced configuration** - Better config-driven behavior
- ✅ **Improved monitoring** - Better integration with core monitoring system
- ✅ **Dynamic loading** - Advanced component loading and dependency resolution

### ✅ **COMPLETED PHASES**

#### **Phase C: Search Strategy Consolidation** ✅ **COMPLETE**

**Goal**: Eliminate fragmented search system and create clean, modular architecture ✅

**Strategic Approach**: Focus on long-term vision over backward compatibility
- ✅ Bold consolidation of fragmented files
- ✅ Clean interface-based design  
- ✅ Extensible plugin architecture
- ✅ All redundant legacy code deleted

**Status**: **FULLY COMPLETED** with comprehensive validation

**Final Achievements**:
- ✅ **4 Core Strategies Consolidated**: Exhaustive, Input Similarity, Iterative Greedy (Static & Dynamic)
- ✅ **Self-Contained Interfaces**: 12 clean interfaces in `core/search/interfaces.py`
- ✅ **Unified Strategy Factory**: Extensible plugin architecture
- ✅ **Complete Test Suite**: 92/94 tests passing (97.9% success rate)
- ✅ **Complete Migration**: All fragmented files successfully consolidated
- ✅ **Clean Architecture**: 15+ fragmented files → 8 focused modules
- ✅ **Comprehensive Cleanup**: All deprecated search files removed
- ✅ **Regression Testing**: Full validation framework operational

### 🔄 **CURRENT PHASE**

#### **Phase D: Minimal Viable Functionality** 🚀 **IN PROGRESS**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**STRATEGY CHANGE**: Focus on working end-to-end functionality before optimizing test coverage percentages.

**Key Focus Areas**:
- 🔄 **End-to-End Integration**: Get `run_full_search_suite.py` working for brand onboarding
- 🔄 **Component System Functionality**: Ensure registry, loading, and execution work reliably  
- 🔄 **Search Strategy Integration**: All 4 strategies working with new architecture
- 🔄 **Workflow Execution**: Complete pipeline execution from input to results
- 🔄 **Error Handling**: Robust error handling and debugging capabilities
- 🔄 **Monitoring Integration**: Basic monitoring and event processing

**Estimated Effort**: 4 days (broken into 4 sub-phases)

**Success Criteria**:
- ✅ `workload/brand_concierge/run.py --pipeline random` works
- ✅ All 4 search strategies execute successfully  
- ✅ `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ Reliable brand onboarding with good error messages
- ✅ Performance baseline established for future optimization

## 🏗️ **TARGET ARCHITECTURE**

```
src/amosaic/
├── core/                           # ✅ CONSOLIDATED CORE LOGIC
│   ├── orchestration/              # ✅ COMPLETED
│   │   ├── orchestrator.py         # ✅ Unified orchestration
│   │   └── __init__.py             
│   ├── components/                 # ✅ COMPLETED
│   │   ├── registry.py             # ✅ CONSOLIDATED from registry.py
│   │   ├── wrapper.py              # ✅ ENHANCED from component_wrapper.py
│   │   ├── manager.py              # ✅ CONSOLIDATED from component_manager.py
│   │   └── loader.py               # ✅ NEW dynamic loading system
│   ├── search/                     # 🔄 NEXT PHASE
│   │   ├── engine.py               # FROM search/searcher.py
│   │   ├── evaluator.py            # FROM search/evaluator.py
│   │   └── strategies/             # CONSOLIDATE all strategies
│   ├── llm/                        # 🔄 NEXT PHASE
│   │   └── integration.py          # FROM llm_integration.py
│   ├── monitoring/                 # ✅ FOUNDATION COMPLETE
│   │   ├── system.py               # FROM monitoring.py
│   │   ├── logger.py               # ✅ DONE
│   │   └── config.py               # FROM monitoring_config.py
│   └── evaluation/
│       └── metrics.py              # FROM search/metrics.py
├── interfaces/                     # ✅ COMPLETE
├── pipelines/                      # ✅ COMPLETE  
├── config/                         # CREATE configuration system
├── utils/                          # CREATE utilities
│   └── visualization.py            # FROM visualization.py
└── tests/                          # COMPREHENSIVE test suite
```

## 📋 **PHASE EXECUTION PLAN**

### **Phase B: Component Management** (CURRENT)

#### **Step 1: Analyze Current Component Files** (Day 1)
- [ ] **Analyze `registry.py`** - Understand all functionality
- [ ] **Analyze `component_wrapper.py`** - Identify unique features  
- [ ] **Analyze `core/component_manager.py`** - Current implementation
- [ ] **Map functionality** - Create migration matrix

#### **Step 2: Create Consolidated Component System** (Day 1-2)
- [ ] **Create `core/components/` structure**
- [ ] **Migrate `registry.py`** → `core/components/registry.py`
- [ ] **Migrate `component_wrapper.py`** → `core/components/wrapper.py`
- [ ] **Enhance `component_manager.py`** → `core/components/manager.py`
- [ ] **Create `loader.py`** for dynamic component loading

#### **Step 3: Integration & Testing** (Day 2)
- [ ] **Update orchestrator** to use new component system
- [ ] **Update pipelines** to use new component system
- [ ] **Create comprehensive tests** for component functionality
- [ ] **Validate functionality** - ensure nothing breaks

#### **Step 4: Cleanup** (Day 3)
- [ ] **Update all imports** throughout codebase
- [ ] **Delete old files** - `registry.py`, `component_wrapper.py`
- [ ] **Update documentation** 
- [ ] **Final validation** - run all tests

### **Phase C: Search Consolidation** (NEXT - 3-4 days)

#### **Files to Consolidate**:
```
CURRENT FRAGMENTED STATE:
├── search/strategies.py            → core/search/strategies/exhaustive.py
├── search/new_strategies.py        → MERGE into llm.py + similarity.py  
├── search/greedy_strategies.py     → core/search/strategies/greedy.py
├── search/iterative_greedy.py      → core/search/strategies/iterative.py
├── search/strategies/              → CONSOLIDATE into core/search/strategies/
├── search/core.py                  → ANALYZE & DISTRIBUTE appropriately
├── search/evaluator.py             → core/search/evaluator.py
├── search/generator.py             → core/search/generator.py
├── search/metrics.py               → core/evaluation/metrics.py
├── search/searcher.py              → core/search/engine.py
├── search/tracker.py               → core/search/tracker.py
└── search/workflow_executor.py     → core/orchestration/executor.py
```

### **Phase D: Supporting Systems** (NEXT - 2-3 days)

#### **Files to Migrate**:
- `llm_integration.py` (47KB) → `core/llm/integration.py`
- `monitoring.py` (18KB) → `core/monitoring/system.py`
- `monitoring_config.py` → `core/monitoring/config.py`
- `visualization.py` (22KB) → `utils/visualization.py`
- `planner.py` (25KB) → `core/orchestration/planner.py`

### **Phase E: Final Cleanup** (2-3 days)

#### **Cleanup Tasks**:
- [ ] **Delete `search_old.py`** (82KB) - deprecated file
- [ ] **Delete `utils.py`** (empty file)
- [ ] **Update all imports** throughout codebase
- [ ] **Create configuration system** in `config/`
- [ ] **Comprehensive testing** - 90%+ coverage
- [ ] **Performance validation** - no regressions
- [ ] **Documentation updates**

## 🚀 **IMMEDIATE NEXT STEPS**

### **TODAY - Start Phase B**

1. **Analyze component files** to understand functionality
2. **Create `core/components/` directory structure**  
3. **Begin migrating `registry.py`**

### **THIS WEEK - Complete Phase B**

1. **Complete component consolidation**
2. **Update all component integrations**
3. **Comprehensive testing**
4. **Delete old component files**

## 📊 **SUCCESS CRITERIA**

### **Phase B Completion Criteria**:
- ✅ **Single component system** - No duplicate functionality
- ✅ **All functionality preserved** - Nothing lost in migration
- ✅ **Clean interfaces** - Well-defined component contracts
- ✅ **Comprehensive tests** - 90%+ coverage
- ✅ **Performance maintained** - No regressions

### **Overall Success Criteria**:
- ✅ **Zero duplicate files** - Single source of truth for everything
- ✅ **Clean architecture** - Clear separation of concerns  
- ✅ **Comprehensive tests** - Full test coverage
- ✅ **All old files deleted** - No legacy code remaining
- ✅ **Documentation complete** - Clear usage examples

## 🎯 **DECISION FRAMEWORK**

When making migration decisions:

1. **Preserve all functionality** - Don't lose any features
2. **Choose clean architecture** - Prioritize long-term design
3. **Test thoroughly** - Validate before deleting old files
4. **Document breaking changes** - Clear migration paths
5. **Focus on core framework first** - Workload integration later

## 📞 **COMMUNICATION**

### **Progress Updates**
- Daily progress updates in this document
- Mark completed tasks with ✅
- Document any blockers or issues

### **Questions & Decisions**
- Document major architectural decisions
- Note any functionality questions
- Track performance implications

---

## 🔥 **IMMEDIATE ACTION REQUIRED**

**NEXT TASK**: Execute Phase B - Component Management Consolidation

**COMMAND**: Start by analyzing `registry.py` and `component_wrapper.py` to understand their functionality and plan the consolidation.

**EXPECTED COMPLETION**: End of this week

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**

```

```markdown
# AMosaic Refactoring Guide - AUTHORITATIVE REFERENCE

> **This is the SINGLE source of truth for the AMosaic refactoring effort.**
> All other planning documents are deprecated and will be deleted.

## 🎯 **CURRENT STATUS**

### ✅ **COMPLETED PHASES**

#### **Phase A: Core Orchestration Consolidation** ✅ **DONE**
- ✅ **Unified orchestrator** - Combined `orchestrator.py` + `core/execution_engine.py` 
- ✅ **LangGraph integration** - Fully preserved and enhanced
- ✅ **Configurable state schemas** - No more hardcoded types
- ✅ **Monitoring foundation** - Migrated logging system
- ✅ **Performance tracking** - Built-in execution metrics

**Location**: `src/amosaic/core/orchestration/`
**Files Ready for Deletion**: `orchestrator.py`, `logging.py` (after import updates)

### ✅ **COMPLETED PHASES**

#### **Phase B: Component Management Consolidation** ✅ **COMPLETED**

**Goal**: Consolidate all component-related functionality into `core/components/` ✅

**Completed Migrations**:
- ✅ `registry.py` → `core/components/registry.py` (Enhanced with better config)
- ✅ `component_wrapper.py` → `core/components/wrapper.py` (Enhanced monitoring)
- ✅ `core/component_manager.py` → `core/components/manager.py` (Consolidated)
- ✅ Created `core/components/loader.py` (New dynamic loading system)

**Key Improvements**:
- ✅ **Unified component system** - Single location for all component functionality
- ✅ **Enhanced configuration** - Better config-driven behavior
- ✅ **Improved monitoring** - Better integration with core monitoring system
- ✅ **Dynamic loading** - Advanced component loading and dependency resolution

### ✅ **COMPLETED PHASES**

#### **Phase C: Search Strategy Consolidation** ✅ **COMPLETE**

**Goal**: Eliminate fragmented search system and create clean, modular architecture ✅

**Strategic Approach**: Focus on long-term vision over backward compatibility
- ✅ Bold consolidation of fragmented files
- ✅ Clean interface-based design  
- ✅ Extensible plugin architecture
- ✅ All redundant legacy code deleted

**Status**: **FULLY COMPLETED** with comprehensive validation

**Final Achievements**:
- ✅ **4 Core Strategies Consolidated**: Exhaustive, Input Similarity, Iterative Greedy (Static & Dynamic)
- ✅ **Self-Contained Interfaces**: 12 clean interfaces in `core/search/interfaces.py`
- ✅ **Unified Strategy Factory**: Extensible plugin architecture
- ✅ **Complete Test Suite**: 92/94 tests passing (97.9% success rate)
- ✅ **Complete Migration**: All fragmented files successfully consolidated
- ✅ **Clean Architecture**: 15+ fragmented files → 8 focused modules
- ✅ **Comprehensive Cleanup**: All deprecated search files removed
- ✅ **Regression Testing**: Full validation framework operational

### 🔄 **CURRENT PHASE**

#### **Phase D: Minimal Viable Functionality** 🚀 **IN PROGRESS**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**STRATEGY CHANGE**: Focus on working end-to-end functionality before optimizing test coverage percentages.

**Key Focus Areas**:
- 🔄 **End-to-End Integration**: Get `run_full_search_suite.py` working for brand onboarding
- 🔄 **Component System Functionality**: Ensure registry, loading, and execution work reliably  
- 🔄 **Search Strategy Integration**: All 4 strategies working with new architecture
- 🔄 **Workflow Execution**: Complete pipeline execution from input to results
- 🔄 **Error Handling**: Robust error handling and debugging capabilities
- 🔄 **Monitoring Integration**: Basic monitoring and event processing

**Estimated Effort**: 4 days (broken into 4 sub-phases)

**Success Criteria**:
- ✅ `workload/brand_concierge/run.py --pipeline random` works
- ✅ All 4 search strategies execute successfully  
- ✅ `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ Reliable brand onboarding with good error messages
- ✅ Performance baseline established for future optimization

## 🏗️ **TARGET ARCHITECTURE**

```
src/amosaic/
├── core/                           # ✅ CONSOLIDATED CORE LOGIC
│   ├── orchestration/              # ✅ COMPLETED
│   │   ├── orchestrator.py         # ✅ Unified orchestration
│   │   └── __init__.py             
│   ├── components/                 # ✅ COMPLETED
│   │   ├── registry.py             # ✅ CONSOLIDATED from registry.py
│   │   ├── wrapper.py              # ✅ ENHANCED from component_wrapper.py
│   │   ├── manager.py              # ✅ CONSOLIDATED from component_manager.py
│   │   └── loader.py               # ✅ NEW dynamic loading system
│   ├── search/                     # 🔄 NEXT PHASE
│   │   ├── engine.py               # FROM search/searcher.py
│   │   ├── evaluator.py            # FROM search/evaluator.py
│   │   └── strategies/             # CONSOLIDATE all strategies
│   ├── llm/                        # 🔄 NEXT PHASE
│   │   └── integration.py          # FROM llm_integration.py
│   ├── monitoring/                 # ✅ FOUNDATION COMPLETE
│   │   ├── system.py               # FROM monitoring.py
│   │   ├── logger.py               # ✅ DONE
│   │   └── config.py               # FROM monitoring_config.py
│   └── evaluation/
│       └── metrics.py              # FROM search/metrics.py
├── interfaces/                     # ✅ COMPLETE
├── pipelines/                      # ✅ COMPLETE  
├── config/                         # CREATE configuration system
├── utils/                          # CREATE utilities
│   └── visualization.py            # FROM visualization.py
└── tests/                          # COMPREHENSIVE test suite
```

## 📋 **REVISED PHASE D EXECUTION PLAN**

### **Phase D.1: Core Component Integration** (Day 1)

#### **Step 1: System Assessment** 
- [ ] **Test current state** - Run `workload/brand_concierge/run.py --pipeline random`
- [ ] **Identify immediate blockers** - Document what breaks and why
- [ ] **Map critical dependencies** - Component loading, registry, pipelines

#### **Step 2: Component System Fixes**
- [ ] **Fix registry loading** - Ensure `Registry.from_config()` works
- [ ] **Fix component instantiation** - Test core components load properly
- [ ] **Fix import issues** - Resolve any path/import problems

#### **Step 3: Basic Pipeline Validation**
- [ ] **Test RandomPipeline** - Get basic workflow working
- [ ] **Validate state passing** - Ensure data flows between components
- [ ] **Test core capabilities** - intent → NER → retrieval chain

### **Phase D.2: Search Strategy Integration** (Day 2)

#### **Step 1: Strategy System Integration**
- [ ] **Test strategy loading** - Ensure strategies can access components
- [ ] **Fix compatibility issues** - Resolve any integration problems
- [ ] **Test basic execution** - Get one strategy working end-to-end

#### **Step 2: Multi-Strategy Support**
- [ ] **Test all 4 strategies** - Exhaustive, Similarity, Greedy Static/Dynamic
- [ ] **Validate result collection** - Ensure results are captured correctly
- [ ] **Test strategy comparison** - Verify comparison functionality

### **Phase D.3: Full Suite Integration** (Day 3)

#### **Step 1: Suite Runner Integration**
- [ ] **Test `run_full_search_suite.py`** - Run with --dry-run-only
- [ ] **Fix suite-level issues** - Resolve any blocking problems
- [ ] **Test monitoring integration** - Ensure event processing works

#### **Step 2: End-to-End Validation**
- [ ] **Test brand onboarding** - Complete workflow for gap brand
- [ ] **Validate outputs** - Ensure all results/visualizations generated
- [ ] **Test error scenarios** - Handle common failure cases

### **Phase D.4: Robustness & Polish** (Day 4)

#### **Step 1: Error Handling & Validation**
- [ ] **Add robust error handling** - Graceful failure modes
- [ ] **Improve error messages** - Clear, actionable feedback
- [ ] **Add configuration validation** - Prevent common misconfigurations

#### **Step 2: Performance Baseline**
- [ ] **Measure current performance** - Establish baseline metrics
- [ ] **Document bottlenecks** - Identify areas for future optimization
- [ ] **Test with multiple brands** - Ensure scalability

### **Phase C: Search Consolidation** (NEXT - 3-4 days)

#### **Files to Consolidate**:
```
CURRENT FRAGMENTED STATE:
├── search/strategies.py            → core/search/strategies/exhaustive.py
├── search/new_strategies.py        → MERGE into llm.py + similarity.py  
├── search/greedy_strategies.py     → core/search/strategies/greedy.py
├── search/iterative_greedy.py      → core/search/strategies/iterative.py
├── search/strategies/              → CONSOLIDATE into core/search/strategies/
├── search/core.py                  → ANALYZE & DISTRIBUTE appropriately
├── search/evaluator.py             → core/search/evaluator.py
├── search/generator.py             → core/search/generator.py
├── search/metrics.py               → core/evaluation/metrics.py
├── search/searcher.py              → core/search/engine.py
├── search/tracker.py               → core/search/tracker.py
└── search/workflow_executor.py     → core/orchestration/executor.py
```

### **Phase D: Supporting Systems** (NEXT - 2-3 days)

#### **Files to Migrate**:
- `llm_integration.py` (47KB) → `core/llm/integration.py`
- `monitoring.py` (18KB) → `core/monitoring/system.py`
- `monitoring_config.py` → `core/monitoring/config.py`
- `visualization.py` (22KB) → `utils/visualization.py`
- `planner.py` (25KB) → `core/orchestration/planner.py`

### **Phase E: Final Cleanup** (2-3 days)

#### **Cleanup Tasks**:
- [ ] **Delete `search_old.py`** (82KB) - deprecated file
- [ ] **Delete `utils.py`** (empty file)
- [ ] **Update all imports** throughout codebase
- [ ] **Create configuration system** in `config/`
- [ ] **Comprehensive testing** - 90%+ coverage
- [ ] **Performance validation** - no regressions
- [ ] **Documentation updates**

## 🚀 **IMMEDIATE NEXT STEPS**

### **TODAY - Start Phase B**

1. **Analyze component files** to understand functionality
2. **Create `core/components/` directory structure**  
3. **Begin migrating `registry.py`**

### **THIS WEEK - Complete Phase B**

1. **Complete component consolidation**
2. **Update all component integrations**
3. **Comprehensive testing**
4. **Delete old component files**

## 📊 **SUCCESS CRITERIA**

### **Phase B Completion Criteria**:
- ✅ **Single component system** - No duplicate functionality
- ✅ **All functionality preserved** - Nothing lost in migration
- ✅ **Clean interfaces** - Well-defined component contracts
- ✅ **Comprehensive tests** - 90%+ coverage
- ✅ **Performance maintained** - No regressions

### **Overall Success Criteria**:
- ✅ **Zero duplicate files** - Single source of truth for everything
- ✅ **Clean architecture** - Clear separation of concerns  
- ✅ **Comprehensive tests** - Full test coverage
- ✅ **All old files deleted** - No legacy code remaining
- ✅ **Documentation complete** - Clear usage examples

## 🎯 **DECISION FRAMEWORK**

When making migration decisions:

1. **Preserve all functionality** - Don't lose any features
2. **Choose clean architecture** - Prioritize long-term design
3. **Test thoroughly** - Validate before deleting old files
4. **Document breaking changes** - Clear migration paths
5. **Focus on core framework first** - Workload integration later

## 📞 **COMMUNICATION**

### **Progress Updates**
- Daily progress updates in this document
- Mark completed tasks with ✅
- Document any blockers or issues

### **Questions & Decisions**
- Document major architectural decisions
- Note any functionality questions
- Track performance implications

---

## 🔥 **IMMEDIATE ACTION REQUIRED**

**NEXT TASK**: Execute Phase B - Component Management Consolidation

**COMMAND**: Start by analyzing `registry.py` and `component_wrapper.py` to understand their functionality and plan the consolidation.

**EXPECTED COMPLETION**: End of this week

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**

```

```markdown
# AMosaic Refactoring Guide - AUTHORITATIVE REFERENCE

> **This is the SINGLE source of truth for the AMosaic refactoring effort.**
> All other planning documents are deprecated and will be deleted.

## 🎯 **CURRENT STATUS**

### ✅ **COMPLETED PHASES**

#### **Phase A: Core Orchestration Consolidation** ✅ **DONE**
- ✅ **Unified orchestrator** - Combined `orchestrator.py` + `core/execution_engine.py` 
- ✅ **LangGraph integration** - Fully preserved and enhanced
- ✅ **Configurable state schemas** - No more hardcoded types
- ✅ **Monitoring foundation** - Migrated logging system
- ✅ **Performance tracking** - Built-in execution metrics

**Location**: `src/amosaic/core/orchestration/`
**Files Ready for Deletion**: `orchestrator.py`, `logging.py` (after import updates)

### ✅ **COMPLETED PHASES**

#### **Phase B: Component Management Consolidation** ✅ **COMPLETED**

**Goal**: Consolidate all component-related functionality into `core/components/` ✅

**Completed Migrations**:
- ✅ `registry.py` → `core/components/registry.py` (Enhanced with better config)
- ✅ `component_wrapper.py` → `core/components/wrapper.py` (Enhanced monitoring)
- ✅ `core/component_manager.py` → `core/components/manager.py` (Consolidated)
- ✅ Created `core/components/loader.py` (New dynamic loading system)

**Key Improvements**:
- ✅ **Unified component system** - Single location for all component functionality
- ✅ **Enhanced configuration** - Better config-driven behavior
- ✅ **Improved monitoring** - Better integration with core monitoring system
- ✅ **Dynamic loading** - Advanced component loading and dependency resolution

### ✅ **COMPLETED PHASES**

#### **Phase C: Search Strategy Consolidation** ✅ **COMPLETE**

**Goal**: Eliminate fragmented search system and create clean, modular architecture ✅

**Strategic Approach**: Focus on long-term vision over backward compatibility
- ✅ Bold consolidation of fragmented files
- ✅ Clean interface-based design  
- ✅ Extensible plugin architecture
- ✅ All redundant legacy code deleted

**Status**: **FULLY COMPLETED** with comprehensive validation

**Final Achievements**:
- ✅ **4 Core Strategies Consolidated**: Exhaustive, Input Similarity, Iterative Greedy (Static & Dynamic)
- ✅ **Self-Contained Interfaces**: 12 clean interfaces in `core/search/interfaces.py`
- ✅ **Unified Strategy Factory**: Extensible plugin architecture
- ✅ **Complete Test Suite**: 92/94 tests passing (97.9% success rate)
- ✅ **Complete Migration**: All fragmented files successfully consolidated
- ✅ **Clean Architecture**: 15+ fragmented files → 8 focused modules
- ✅ **Comprehensive Cleanup**: All deprecated search files removed
- ✅ **Regression Testing**: Full validation framework operational

### 🔄 **CURRENT PHASE**

#### **Phase D: Minimal Viable Functionality** 🚀 **IN PROGRESS**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**STRATEGY CHANGE**: Focus on working end-to-end functionality before optimizing test coverage percentages.

**Key Focus Areas**:
- 🔄 **End-to-End Integration**: Get `run_full_search_suite.py` working for brand onboarding
- 🔄 **Component System Functionality**: Ensure registry, loading, and execution work reliably  
- 🔄 **Search Strategy Integration**: All 4 strategies working with new architecture
- 🔄 **Workflow Execution**: Complete pipeline execution from input to results
- 🔄 **Error Handling**: Robust error handling and debugging capabilities
- 🔄 **Monitoring Integration**: Basic monitoring and event processing

**Estimated Effort**: 4 days (broken into 4 sub-phases)

**Success Criteria**:
- ✅ `workload/brand_concierge/run.py --pipeline random` works
- ✅ All 4 search strategies execute successfully  
- ✅ `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ Reliable brand onboarding with good error messages
- ✅ Performance baseline established for future optimization

## 🏗️ **TARGET ARCHITECTURE**

```
src/amosaic/
├── core/                           # ✅ CONSOLIDATED CORE LOGIC
│   ├── orchestration/              # ✅ COMPLETED
│   │   ├── orchestrator.py         # ✅ Unified orchestration
│   │   └── __init__.py             
│   ├── components/                 # ✅ COMPLETED
│   │   ├── registry.py             # ✅ CONSOLIDATED from registry.py
│   │   ├── wrapper.py              # ✅ ENHANCED from component_wrapper.py
│   │   ├── manager.py              # ✅ CONSOLIDATED from component_manager.py
│   │   └── loader.py               # ✅ NEW dynamic loading system
│   ├── search/                     # 🔄 NEXT PHASE
│   │   ├── engine.py               # FROM search/searcher.py
│   │   ├── evaluator.py            # FROM search/evaluator.py
│   │   └── strategies/             # CONSOLIDATE all strategies
│   ├── llm/                        # 🔄 NEXT PHASE
│   │   └── integration.py          # FROM llm_integration.py
│   ├── monitoring/                 # ✅ FOUNDATION COMPLETE
│   │   ├── system.py               # FROM monitoring.py
│   │   ├── logger.py               # ✅ DONE
│   │   └── config.py               # FROM monitoring_config.py
│   └── evaluation/
│       └── metrics.py              # FROM search/metrics.py
├── interfaces/                     # ✅ COMPLETE
├── pipelines/                      # ✅ COMPLETE  
├── config/                         # CREATE configuration system
├── utils/                          # CREATE utilities
│   └── visualization.py            # FROM visualization.py
└── tests/                          # COMPREHENSIVE test suite
```

## 📋 **REVISED PHASE D EXECUTION PLAN**

### **Phase D.1: Core Component Integration** (Day 1)

#### **Step 1: System Assessment** 
- [ ] **Test current state** - Run `workload/brand_concierge/run.py --pipeline random`
- [ ] **Identify immediate blockers** - Document what breaks and why
- [ ] **Map critical dependencies** - Component loading, registry, pipelines

#### **Step 2: Component System Fixes**
- [ ] **Fix registry loading** - Ensure `Registry.from_config()` works
- [ ] **Fix component instantiation** - Test core components load properly
- [ ] **Fix import issues** - Resolve any path/import problems

#### **Step 3: Basic Pipeline Validation**
- [ ] **Test RandomPipeline** - Get basic workflow working
- [ ] **Validate state passing** - Ensure data flows between components
- [ ] **Test core capabilities** - intent → NER → retrieval chain

### **Phase D.2: Search Strategy Integration** (Day 2)

#### **Step 1: Strategy System Integration**
- [ ] **Test strategy loading** - Ensure strategies can access components
- [ ] **Fix compatibility issues** - Resolve any integration problems
- [ ] **Test basic execution** - Get one strategy working end-to-end

#### **Step 2: Multi-Strategy Support**
- [ ] **Test all 4 strategies** - Exhaustive, Similarity, Greedy Static/Dynamic
- [ ] **Validate result collection** - Ensure results are captured correctly
- [ ] **Test strategy comparison** - Verify comparison functionality

### **Phase D.3: Full Suite Integration** (Day 3)

#### **Step 1: Suite Runner Integration**
- [ ] **Test `run_full_search_suite.py`** - Run with --dry-run-only
- [ ] **Fix suite-level issues** - Resolve any blocking problems
- [ ] **Test monitoring integration** - Ensure event processing works

#### **Step 2: End-to-End Validation**
- [ ] **Test brand onboarding** - Complete workflow for gap brand
- [ ] **Validate outputs** - Ensure all results/visualizations generated
- [ ] **Test error scenarios** - Handle common failure cases

### **Phase D.4: Robustness & Polish** (Day 4)

#### **Step 1: Error Handling & Validation**
- [ ] **Add robust error handling** - Graceful failure modes
- [ ] **Improve error messages** - Clear, actionable feedback
- [ ] **Add configuration validation** - Prevent common misconfigurations

#### **Step 2: Performance Baseline**
- [ ] **Measure current performance** - Establish baseline metrics
- [ ] **Document bottlenecks** - Identify areas for future optimization
- [ ] **Test with multiple brands** - Ensure scalability

### **DEFERRED PHASES** (After Phase D Complete)

### **Phase E: Performance Optimization** (DEFERRED - 2-3 days)
- Component caching and loading optimization
- Memory usage improvements
- Performance benchmarking and tuning
- Loading time optimization

### **Phase F: Test Coverage Enhancement** (DEFERRED - 2-3 days)
- Comprehensive test suite (80%+ coverage)
- Integration and end-to-end testing
- Performance regression testing
- Automated validation frameworks

### **Phase G: Workload Migration** (DEFERRED - 3-4 days)
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation between core framework and workloads
- Migration of external scripts to new APIs

### **Phase H: Final Cleanup & Polish** (DEFERRED - 2-3 days)
- Delete deprecated files (`search_old.py`, `utils.py`)
- Update all imports throughout codebase
- Create comprehensive configuration system
- Documentation completion and polish

## 🚀 **IMMEDIATE NEXT STEPS**

### **TODAY - Start Phase B**

1. **Analyze component files** to understand functionality
2. **Create `core/components/` directory structure**  
3. **Begin migrating `registry.py`**

### **THIS WEEK - Complete Phase B**

1. **Complete component consolidation**
2. **Update all component integrations**
3. **Comprehensive testing**
4. **Delete old component files**

## 📊 **SUCCESS CRITERIA**

### **Phase B Completion Criteria**:
- ✅ **Single component system** - No duplicate functionality
- ✅ **All functionality preserved** - Nothing lost in migration
- ✅ **Clean interfaces** - Well-defined component contracts
- ✅ **Comprehensive tests** - 90%+ coverage
- ✅ **Performance maintained** - No regressions

### **Overall Success Criteria**:
- ✅ **Zero duplicate files** - Single source of truth for everything
- ✅ **Clean architecture** - Clear separation of concerns  
- ✅ **Comprehensive tests** - Full test coverage
- ✅ **All old files deleted** - No legacy code remaining
- ✅ **Documentation complete** - Clear usage examples

## 🎯 **DECISION FRAMEWORK**

When making migration decisions:

1. **Preserve all functionality** - Don't lose any features
2. **Choose clean architecture** - Prioritize long-term design
3. **Test thoroughly** - Validate before deleting old files
4. **Document breaking changes** - Clear migration paths
5. **Focus on core framework first** - Workload integration later

## 📞 **COMMUNICATION**

### **Progress Updates**
- Daily progress updates in this document
- Mark completed tasks with ✅
- Document any blockers or issues

### **Questions & Decisions**
- Document major architectural decisions
- Note any functionality questions
- Track performance implications

---

## 🔥 **IMMEDIATE ACTION REQUIRED**

**NEXT TASK**: Execute Phase B - Component Management Consolidation

**COMMAND**: Start by analyzing `registry.py` and `component_wrapper.py` to understand their functionality and plan the consolidation.

**EXPECTED COMPLETION**: End of this week

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**

```

```markdown
# AMosaic Refactoring Guide - AUTHORITATIVE REFERENCE

> **This is the SINGLE source of truth for the AMosaic refactoring effort.**
> All other planning documents are deprecated and will be deleted.

## 🎯 **CURRENT STATUS**

### ✅ **COMPLETED PHASES**

#### **Phase A: Core Orchestration Consolidation** ✅ **DONE**
- ✅ **Unified orchestrator** - Combined `orchestrator.py` + `core/execution_engine.py` 
- ✅ **LangGraph integration** - Fully preserved and enhanced
- ✅ **Configurable state schemas** - No more hardcoded types
- ✅ **Monitoring foundation** - Migrated logging system
- ✅ **Performance tracking** - Built-in execution metrics

**Location**: `src/amosaic/core/orchestration/`
**Files Ready for Deletion**: `orchestrator.py`, `logging.py` (after import updates)

### ✅ **COMPLETED PHASES**

#### **Phase B: Component Management Consolidation** ✅ **COMPLETED**

**Goal**: Consolidate all component-related functionality into `core/components/` ✅

**Completed Migrations**:
- ✅ `registry.py` → `core/components/registry.py` (Enhanced with better config)
- ✅ `component_wrapper.py` → `core/components/wrapper.py` (Enhanced monitoring)
- ✅ `core/component_manager.py` → `core/components/manager.py` (Consolidated)
- ✅ Created `core/components/loader.py` (New dynamic loading system)

**Key Improvements**:
- ✅ **Unified component system** - Single location for all component functionality
- ✅ **Enhanced configuration** - Better config-driven behavior
- ✅ **Improved monitoring** - Better integration with core monitoring system
- ✅ **Dynamic loading** - Advanced component loading and dependency resolution

### ✅ **COMPLETED PHASES**

#### **Phase C: Search Strategy Consolidation** ✅ **COMPLETE**

**Goal**: Eliminate fragmented search system and create clean, modular architecture ✅

**Strategic Approach**: Focus on long-term vision over backward compatibility
- ✅ Bold consolidation of fragmented files
- ✅ Clean interface-based design  
- ✅ Extensible plugin architecture
- ✅ All redundant legacy code deleted

**Status**: **FULLY COMPLETED** with comprehensive validation

**Final Achievements**:
- ✅ **4 Core Strategies Consolidated**: Exhaustive, Input Similarity, Iterative Greedy (Static & Dynamic)
- ✅ **Self-Contained Interfaces**: 12 clean interfaces in `core/search/interfaces.py`
- ✅ **Unified Strategy Factory**: Extensible plugin architecture
- ✅ **Complete Test Suite**: 92/94 tests passing (97.9% success rate)
- ✅ **Complete Migration**: All fragmented files successfully consolidated
- ✅ **Clean Architecture**: 15+ fragmented files → 8 focused modules
- ✅ **Comprehensive Cleanup**: All deprecated search files removed
- ✅ **Regression Testing**: Full validation framework operational

### 🔄 **CURRENT PHASE**

#### **Phase D: Minimal Viable Functionality** 🚀 **IN PROGRESS**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**STRATEGY CHANGE**: Focus on working end-to-end functionality before optimizing test coverage percentages.

**Key Focus Areas**:
- 🔄 **End-to-End Integration**: Get `run_full_search_suite.py` working for brand onboarding
- 🔄 **Component System Functionality**: Ensure registry, loading, and execution work reliably  
- 🔄 **Search Strategy Integration**: All 4 strategies working with new architecture
- 🔄 **Workflow Execution**: Complete pipeline execution from input to results
- 🔄 **Error Handling**: Robust error handling and debugging capabilities
- 🔄 **Monitoring Integration**: Basic monitoring and event processing

**Estimated Effort**: 4 days (broken into 4 sub-phases)

**Success Criteria**:
- ✅ `workload/brand_concierge/run.py --pipeline random` works
- ✅ All 4 search strategies execute successfully  
- ✅ `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ Reliable brand onboarding with good error messages
- ✅ Performance baseline established for future optimization

## 🏗️ **TARGET ARCHITECTURE**

```
src/amosaic/
├── core/                           # ✅ CONSOLIDATED CORE LOGIC
│   ├── orchestration/              # ✅ COMPLETED
│   │   ├── orchestrator.py         # ✅ Unified orchestration
│   │   └── __init__.py             
│   ├── components/                 # ✅ COMPLETED
│   │   ├── registry.py             # ✅ CONSOLIDATED from registry.py
│   │   ├── wrapper.py              # ✅ ENHANCED from component_wrapper.py
│   │   ├── manager.py              # ✅ CONSOLIDATED from component_manager.py
│   │   └── loader.py               # ✅ NEW dynamic loading system
│   ├── search/                     # 🔄 NEXT PHASE
│   │   ├── engine.py               # FROM search/searcher.py
│   │   ├── evaluator.py            # FROM search/evaluator.py
│   │   └── strategies/             # CONSOLIDATE all strategies
│   ├── llm/                        # 🔄 NEXT PHASE
│   │   └── integration.py          # FROM llm_integration.py
│   ├── monitoring/                 # ✅ FOUNDATION COMPLETE
│   │   ├── system.py               # FROM monitoring.py
│   │   ├── logger.py               # ✅ DONE
│   │   └── config.py               # FROM monitoring_config.py
│   └── evaluation/
│       └── metrics.py              # FROM search/metrics.py
├── interfaces/                     # ✅ COMPLETE
├── pipelines/                      # ✅ COMPLETE  
├── config/                         # CREATE configuration system
├── utils/                          # CREATE utilities
│   └── visualization.py            # FROM visualization.py
└── tests/                          # COMPREHENSIVE test suite
```

## 📋 **REVISED PHASE D EXECUTION PLAN**

### **Phase D.1: Core Component Integration** (Day 1)

#### **Step 1: System Assessment** 
- [ ] **Test current state** - Run `workload/brand_concierge/run.py --pipeline random`
- [ ] **Identify immediate blockers** - Document what breaks and why
- [ ] **Map critical dependencies** - Component loading, registry, pipelines

#### **Step 2: Component System Fixes**
- [ ] **Fix registry loading** - Ensure `Registry.from_config()` works
- [ ] **Fix component instantiation** - Test core components load properly
- [ ] **Fix import issues** - Resolve any path/import problems

#### **Step 3: Basic Pipeline Validation**
- [ ] **Test RandomPipeline** - Get basic workflow working
- [ ] **Validate state passing** - Ensure data flows between components
- [ ] **Test core capabilities** - intent → NER → retrieval chain

### **Phase D.2: Search Strategy Integration** (Day 2)

#### **Step 1: Strategy System Integration**
- [ ] **Test strategy loading** - Ensure strategies can access components
- [ ] **Fix compatibility issues** - Resolve any integration problems
- [ ] **Test basic execution** - Get one strategy working end-to-end

#### **Step 2: Multi-Strategy Support**
- [ ] **Test all 4 strategies** - Exhaustive, Similarity, Greedy Static/Dynamic
- [ ] **Validate result collection** - Ensure results are captured correctly
- [ ] **Test strategy comparison** - Verify comparison functionality

### **Phase D.3: Full Suite Integration** (Day 3)

#### **Step 1: Suite Runner Integration**
- [ ] **Test `run_full_search_suite.py`** - Run with --dry-run-only
- [ ] **Fix suite-level issues** - Resolve any blocking problems
- [ ] **Test monitoring integration** - Ensure event processing works

#### **Step 2: End-to-End Validation**
- [ ] **Test brand onboarding** - Complete workflow for gap brand
- [ ] **Validate outputs** - Ensure all results/visualizations generated
- [ ] **Test error scenarios** - Handle common failure cases

### **Phase D.4: Robustness & Polish** (Day 4)

#### **Step 1: Error Handling & Validation**
- [ ] **Add robust error handling** - Graceful failure modes
- [ ] **Improve error messages** - Clear, actionable feedback
- [ ] **Add configuration validation** - Prevent common misconfigurations

#### **Step 2: Performance Baseline**
- [ ] **Measure current performance** - Establish baseline metrics
- [ ] **Document bottlenecks** - Identify areas for future optimization
- [ ] **Test with multiple brands** - Ensure scalability

### **DEFERRED PHASES** (After Phase D Complete)

### **Phase E: Performance Optimization** (DEFERRED - 2-3 days)
- Component caching and loading optimization
- Memory usage improvements
- Performance benchmarking and tuning
- Loading time optimization

### **Phase F: Test Coverage Enhancement** (DEFERRED - 2-3 days)
- Comprehensive test suite (80%+ coverage)
- Integration and end-to-end testing
- Performance regression testing
- Automated validation frameworks

### **Phase G: Workload Migration** (DEFERRED - 3-4 days)
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation between core framework and workloads
- Migration of external scripts to new APIs

### **Phase H: Final Cleanup & Polish** (DEFERRED - 2-3 days)
- Delete deprecated files (`search_old.py`, `utils.py`)
- Update all imports throughout codebase
- Create comprehensive configuration system
- Documentation completion and polish

## 🚀 **IMMEDIATE NEXT STEPS**

### **TODAY - Start Phase D.1**

1. **Test current system state** - Run basic workflows to identify blockers
2. **Document immediate issues** - Create focused fix list
3. **Begin component system fixes** - Address critical integration problems

### **THIS WEEK - Complete Phase D**

1. **Phase D.1** - Get basic component system working (Day 1)
2. **Phase D.2** - Integrate search strategies (Day 2)  
3. **Phase D.3** - Get full suite working (Day 3)
4. **Phase D.4** - Add robustness and polish (Day 4)

## 📊 **SUCCESS CRITERIA**

### **Phase B Completion Criteria**:
- ✅ **Single component system** - No duplicate functionality
- ✅ **All functionality preserved** - Nothing lost in migration
- ✅ **Clean interfaces** - Well-defined component contracts
- ✅ **Comprehensive tests** - 90%+ coverage
- ✅ **Performance maintained** - No regressions

### **Overall Success Criteria**:
- ✅ **Zero duplicate files** - Single source of truth for everything
- ✅ **Clean architecture** - Clear separation of concerns  
- ✅ **Comprehensive tests** - Full test coverage
- ✅ **All old files deleted** - No legacy code remaining
- ✅ **Documentation complete** - Clear usage examples

## 🎯 **DECISION FRAMEWORK**

When making migration decisions:

1. **Preserve all functionality** - Don't lose any features
2. **Choose clean architecture** - Prioritize long-term design
3. **Test thoroughly** - Validate before deleting old files
4. **Document breaking changes** - Clear migration paths
5. **Focus on core framework first** - Workload integration later

## 📞 **COMMUNICATION**

### **Progress Updates**
- Daily progress updates in this document
- Mark completed tasks with ✅
- Document any blockers or issues

### **Questions & Decisions**
- Document major architectural decisions
- Note any functionality questions
- Track performance implications

---

## 🔥 **IMMEDIATE ACTION REQUIRED**

**NEXT TASK**: Execute Phase B - Component Management Consolidation

**COMMAND**: Start by analyzing `registry.py` and `component_wrapper.py` to understand their functionality and plan the consolidation.

**EXPECTED COMPLETION**: End of this week

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**

```

```markdown
# AMosaic Refactoring Guide - AUTHORITATIVE REFERENCE

> **This is the SINGLE source of truth for the AMosaic refactoring effort.**
> All other planning documents are deprecated and will be deleted.

## 🎯 **CURRENT STATUS**

### ✅ **COMPLETED PHASES**

#### **Phase A: Core Orchestration Consolidation** ✅ **DONE**
- ✅ **Unified orchestrator** - Combined `orchestrator.py` + `core/execution_engine.py` 
- ✅ **LangGraph integration** - Fully preserved and enhanced
- ✅ **Configurable state schemas** - No more hardcoded types
- ✅ **Monitoring foundation** - Migrated logging system
- ✅ **Performance tracking** - Built-in execution metrics

**Location**: `src/amosaic/core/orchestration/`
**Files Ready for Deletion**: `orchestrator.py`, `logging.py` (after import updates)

### ✅ **COMPLETED PHASES**

#### **Phase B: Component Management Consolidation** ✅ **COMPLETED**

**Goal**: Consolidate all component-related functionality into `core/components/` ✅

**Completed Migrations**:
- ✅ `registry.py` → `core/components/registry.py` (Enhanced with better config)
- ✅ `component_wrapper.py` → `core/components/wrapper.py` (Enhanced monitoring)
- ✅ `core/component_manager.py` → `core/components/manager.py` (Consolidated)
- ✅ Created `core/components/loader.py` (New dynamic loading system)

**Key Improvements**:
- ✅ **Unified component system** - Single location for all component functionality
- ✅ **Enhanced configuration** - Better config-driven behavior
- ✅ **Improved monitoring** - Better integration with core monitoring system
- ✅ **Dynamic loading** - Advanced component loading and dependency resolution

### ✅ **COMPLETED PHASES**

#### **Phase C: Search Strategy Consolidation** ✅ **COMPLETE**

**Goal**: Eliminate fragmented search system and create clean, modular architecture ✅

**Strategic Approach**: Focus on long-term vision over backward compatibility
- ✅ Bold consolidation of fragmented files
- ✅ Clean interface-based design  
- ✅ Extensible plugin architecture
- ✅ All redundant legacy code deleted

**Status**: **FULLY COMPLETED** with comprehensive validation

**Final Achievements**:
- ✅ **4 Core Strategies Consolidated**: Exhaustive, Input Similarity, Iterative Greedy (Static & Dynamic)
- ✅ **Self-Contained Interfaces**: 12 clean interfaces in `core/search/interfaces.py`
- ✅ **Unified Strategy Factory**: Extensible plugin architecture
- ✅ **Complete Test Suite**: 92/94 tests passing (97.9% success rate)
- ✅ **Complete Migration**: All fragmented files successfully consolidated
- ✅ **Clean Architecture**: 15+ fragmented files → 8 focused modules
- ✅ **Comprehensive Cleanup**: All deprecated search files removed
- ✅ **Regression Testing**: Full validation framework operational

### 🔄 **CURRENT PHASE**

#### **Phase D: Minimal Viable Functionality** 🚀 **IN PROGRESS**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**STRATEGY CHANGE**: Focus on working end-to-end functionality before optimizing test coverage percentages.

**Key Focus Areas**:
- 🔄 **End-to-End Integration**: Get `run_full_search_suite.py` working for brand onboarding
- 🔄 **Component System Functionality**: Ensure registry, loading, and execution work reliably  
- 🔄 **Search Strategy Integration**: All 4 strategies working with new architecture
- 🔄 **Workflow Execution**: Complete pipeline execution from input to results
- 🔄 **Error Handling**: Robust error handling and debugging capabilities
- 🔄 **Monitoring Integration**: Basic monitoring and event processing

**Estimated Effort**: 4 days (broken into 4 sub-phases)

**Success Criteria**:
- ✅ `workload/brand_concierge/run.py --pipeline random` works
- ✅ All 4 search strategies execute successfully  
- ✅ `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ Reliable brand onboarding with good error messages
- ✅ Performance baseline established for future optimization

## 🏗️ **TARGET ARCHITECTURE**

```
src/amosaic/
├── core/                           # ✅ CONSOLIDATED CORE LOGIC
│   ├── orchestration/              # ✅ COMPLETED
│   │   ├── orchestrator.py         # ✅ Unified orchestration
│   │   └── __init__.py             
│   ├── components/                 # ✅ COMPLETED
│   │   ├── registry.py             # ✅ CONSOLIDATED from registry.py
│   │   ├── wrapper.py              # ✅ ENHANCED from component_wrapper.py
│   │   ├── manager.py              # ✅ CONSOLIDATED from component_manager.py
│   │   └── loader.py               # ✅ NEW dynamic loading system
│   ├── search/                     # 🔄 NEXT PHASE
│   │   ├── engine.py               # FROM search/searcher.py
│   │   ├── evaluator.py            # FROM search/evaluator.py
│   │   └── strategies/             # CONSOLIDATE all strategies
│   ├── llm/                        # 🔄 NEXT PHASE
│   │   └── integration.py          # FROM llm_integration.py
│   ├── monitoring/                 # ✅ FOUNDATION COMPLETE
│   │   ├── system.py               # FROM monitoring.py
│   │   ├── logger.py               # ✅ DONE
│   │   └── config.py               # FROM monitoring_config.py
│   └── evaluation/
│       └── metrics.py              # FROM search/metrics.py
├── interfaces/                     # ✅ COMPLETE
├── pipelines/                      # ✅ COMPLETE  
├── config/                         # CREATE configuration system
├── utils/                          # CREATE utilities
│   └── visualization.py            # FROM visualization.py
└── tests/                          # COMPREHENSIVE test suite
```

## 📋 **REVISED PHASE D EXECUTION PLAN**

### **Phase D.1: Core Component Integration** (Day 1)

#### **Step 1: System Assessment** 
- [ ] **Test current state** - Run `workload/brand_concierge/run.py --pipeline random`
- [ ] **Identify immediate blockers** - Document what breaks and why
- [ ] **Map critical dependencies** - Component loading, registry, pipelines

#### **Step 2: Component System Fixes**
- [ ] **Fix registry loading** - Ensure `Registry.from_config()` works
- [ ] **Fix component instantiation** - Test core components load properly
- [ ] **Fix import issues** - Resolve any path/import problems

#### **Step 3: Basic Pipeline Validation**
- [ ] **Test RandomPipeline** - Get basic workflow working
- [ ] **Validate state passing** - Ensure data flows between components
- [ ] **Test core capabilities** - intent → NER → retrieval chain

### **Phase D.2: Search Strategy Integration** (Day 2)

#### **Step 1: Strategy System Integration**
- [ ] **Test strategy loading** - Ensure strategies can access components
- [ ] **Fix compatibility issues** - Resolve any integration problems
- [ ] **Test basic execution** - Get one strategy working end-to-end

#### **Step 2: Multi-Strategy Support**
- [ ] **Test all 4 strategies** - Exhaustive, Similarity, Greedy Static/Dynamic
- [ ] **Validate result collection** - Ensure results are captured correctly
- [ ] **Test strategy comparison** - Verify comparison functionality

### **Phase D.3: Full Suite Integration** (Day 3)

#### **Step 1: Suite Runner Integration**
- [ ] **Test `run_full_search_suite.py`** - Run with --dry-run-only
- [ ] **Fix suite-level issues** - Resolve any blocking problems
- [ ] **Test monitoring integration** - Ensure event processing works

#### **Step 2: End-to-End Validation**
- [ ] **Test brand onboarding** - Complete workflow for gap brand
- [ ] **Validate outputs** - Ensure all results/visualizations generated
- [ ] **Test error scenarios** - Handle common failure cases

### **Phase D.4: Robustness & Polish** (Day 4)

#### **Step 1: Error Handling & Validation**
- [ ] **Add robust error handling** - Graceful failure modes
- [ ] **Improve error messages** - Clear, actionable feedback
- [ ] **Add configuration validation** - Prevent common misconfigurations

#### **Step 2: Performance Baseline**
- [ ] **Measure current performance** - Establish baseline metrics
- [ ] **Document bottlenecks** - Identify areas for future optimization
- [ ] **Test with multiple brands** - Ensure scalability

### **DEFERRED PHASES** (After Phase D Complete)

### **Phase E: Performance Optimization** (DEFERRED - 2-3 days)
- Component caching and loading optimization
- Memory usage improvements
- Performance benchmarking and tuning
- Loading time optimization

### **Phase F: Test Coverage Enhancement** (DEFERRED - 2-3 days)
- Comprehensive test suite (80%+ coverage)
- Integration and end-to-end testing
- Performance regression testing
- Automated validation frameworks

### **Phase G: Workload Migration** (DEFERRED - 3-4 days)
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation between core framework and workloads
- Migration of external scripts to new APIs

### **Phase H: Final Cleanup & Polish** (DEFERRED - 2-3 days)
- Delete deprecated files (`search_old.py`, `utils.py`)
- Update all imports throughout codebase
- Create comprehensive configuration system
- Documentation completion and polish

## 🚀 **IMMEDIATE NEXT STEPS**

### **TODAY - Start Phase D.1**

1. **Test current system state** - Run basic workflows to identify blockers
2. **Document immediate issues** - Create focused fix list
3. **Begin component system fixes** - Address critical integration problems

### **THIS WEEK - Complete Phase D**

1. **Phase D.1** - Get basic component system working (Day 1)
2. **Phase D.2** - Integrate search strategies (Day 2)  
3. **Phase D.3** - Get full suite working (Day 3)
4. **Phase D.4** - Add robustness and polish (Day 4)

## 📊 **SUCCESS CRITERIA**

### **Phase D Completion Criteria**:
- ✅ **End-to-End Functionality** - Brand onboarding workflow works completely
- ✅ **Component System Operational** - Registry, loading, execution all working
- ✅ **Search Strategy Integration** - All 4 strategies execute successfully
- ✅ **Monitoring & Visualization** - Event processing and result visualization work
- ✅ **Error Handling** - Robust error handling with clear messages
- ✅ **Performance Baseline** - Current performance documented for future optimization

### **Overall Success Criteria (Long-term)**:
- ✅ **Functional First** - Working end-to-end before optimization
- ✅ **Clean architecture** - Clear separation of concerns  
- ✅ **Comprehensive tests** - High coverage (deferred to Phase F)
- ✅ **Performance optimized** - Efficient execution (deferred to Phase E)
- ✅ **Workload separation** - Clean core/workload boundaries (deferred to Phase G)

## 🎯 **DECISION FRAMEWORK**

When making migration decisions:

1. **Preserve all functionality** - Don't lose any features
2. **Choose clean architecture** - Prioritize long-term design
3. **Test thoroughly** - Validate before deleting old files
4. **Document breaking changes** - Clear migration paths
5. **Focus on core framework first** - Workload integration later

## 📞 **COMMUNICATION**

### **Progress Updates**
- Daily progress updates in this document
- Mark completed tasks with ✅
- Document any blockers or issues

### **Questions & Decisions**
- Document major architectural decisions
- Note any functionality questions
- Track performance implications

---

## 🔥 **IMMEDIATE ACTION REQUIRED**

**NEXT TASK**: Execute Phase B - Component Management Consolidation

**COMMAND**: Start by analyzing `registry.py` and `component_wrapper.py` to understand their functionality and plan the consolidation.

**EXPECTED COMPLETION**: End of this week

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**

```

### **Step 3: Replace PHASE_D_PLAN.md with Functionality-Focused Plan**

```markdown
# Phase D: Minimal Viable Functionality - Implementation Plan

## 🎯 **PHASE OVERVIEW**

**Goal**: Get end-to-end brand onboarding workflow operational with functionality-first approach

**Strategy Change**: Focus on working end-to-end functionality before optimizing test coverage percentages or performance metrics.

**Target**: Enable successful execution of `run_full_search_suite.py` for complete brand onboarding workflow.

## 🚀 **CORE FUNCTIONALITY REQUIREMENTS**

To make `run_full_search_suite.py` work for brand onboarding, these **essential components** must work:

### **1. Component System (Registry + Loading)**
- ✅ **Registry**: Load component cards from `workload/brand_concierge/cards/`
- ✅ **Component Loading**: Instantiate components dynamically  
- ✅ **Component Execution**: Execute components in workflow chains

### **2. Workflow Execution System**
- ✅ **Pipeline Execution**: RandomPipeline, ManualPipeline, NaiveHeuristicsPipeline
- ✅ **State Management**: Pass state between components
- ✅ **Orchestration**: Execute component chains (intent → NER → retrieval)

### **3. Search Strategy System**
- ✅ **4 Core Strategies**: Exhaustive, Input Similarity, Greedy Static, Greedy Dynamic
- ✅ **Strategy Execution**: Run strategies with different configurations  
- ✅ **Result Comparison**: Compare strategy performance

### **4. Monitoring & Event Processing**
- ✅ **Event Logging**: Capture workflow execution events
- ✅ **Performance Tracking**: Track component execution metrics
- ✅ **Result Visualization**: Generate comparison charts

## 📋 **PHASE D IMPLEMENTATION PLAN**

### **Phase D.1: Core Component Integration (Day 1)**
**Goal**: Get basic component loading and execution working

#### **Step 1: System Assessment (Morning)**
- **Test Current State**: Run `workload/brand_concierge/run.py --pipeline random`
- **Identify Blockers**: Document what breaks and why
- **Map Dependencies**: Component loading, registry, pipelines

#### **Step 2: Component System Fixes (Afternoon)**
- **Fix Registry Loading**: Ensure `Registry.from_config()` works with brand_concierge configs
- **Fix Component Instantiation**: Test core components load properly
- **Fix Import Issues**: Resolve any path/import problems

#### **Step 3: Basic Pipeline Validation (Evening)**
- **Test RandomPipeline**: Get basic workflow working
- **Validate State Passing**: Ensure data flows between components  
- **Test Core Chain**: intent → NER → retrieval execution

**Success Criteria**: `workload/brand_concierge/run.py --pipeline random` works

### **Phase D.2: Search Strategy Integration (Day 2)**
**Goal**: Get the 4 search strategies working with new architecture

#### **Step 1: Strategy System Integration (Morning)**
- **Test Strategy Loading**: Ensure strategies can access new component system
- **Fix Compatibility Issues**: Resolve any import/integration problems
- **Test Basic Execution**: Get one strategy (exhaustive) working end-to-end

#### **Step 2: Multi-Strategy Support (Afternoon)**
- **Test All 4 Strategies**: Exhaustive, Input Similarity, Greedy Static, Greedy Dynamic
- **Validate Result Collection**: Ensure results are captured correctly
- **Test Strategy Switching**: Verify strategy comparison functionality

**Success Criteria**: All 4 search strategies execute successfully

### **Phase D.3: Full Suite Integration (Day 3)**
**Goal**: Get `run_full_search_suite.py` working end-to-end

#### **Step 1: Suite Runner Integration (Morning)**
- **Test Suite Runner**: Run `run_full_search_suite.py --dry-run-only --test-mode`
- **Fix Suite Issues**: Resolve any blocking import/path problems
- **Test Monitoring**: Ensure monitoring system integration works

#### **Step 2: End-to-End Validation (Afternoon)**
- **Test Brand Onboarding**: Complete workflow for gap brand
- **Validate Outputs**: Ensure all result files and visualizations generated
- **Test Error Scenarios**: Handle common failure cases gracefully

**Success Criteria**: `python run_full_search_suite.py --brand gap --dry-run-only` works

### **Phase D.4: Robustness & Polish (Day 4)**
**Goal**: Handle edge cases and improve reliability

#### **Step 1: Error Handling & Validation (Morning)**
- **Add Robust Error Handling**: Graceful failure modes for component failures
- **Improve Error Messages**: Clear, actionable feedback for debugging
- **Add Configuration Validation**: Prevent common misconfigurations

#### **Step 2: Performance Baseline (Afternoon)**
- **Measure Current Performance**: Establish baseline metrics for future optimization
- **Document Bottlenecks**: Identify obvious areas for future improvement
- **Test Multiple Brands**: Ensure system works reliably across brands

**Success Criteria**: System works reliably for brand onboarding with good error messages

## 📊 **SUCCESS CRITERIA**

### **Primary Goals**
- ✅ **Basic Workflow**: `workload/brand_concierge/run.py --pipeline random` works
- ✅ **Search Integration**: All 4 search strategies execute successfully  
- ✅ **Full Suite**: `run_full_search_suite.py --brand gap --dry-run-only` works
- ✅ **Reliability**: Robust error handling with clear messages
- ✅ **Performance Baseline**: Current performance documented

### **Quality Goals**
- ✅ **End-to-End Functionality**: Complete brand onboarding workflow operational
- ✅ **Component System**: Registry, loading, execution all working reliably
- ✅ **Error Handling**: Graceful failure modes with helpful debugging info
- ✅ **Monitoring Integration**: Event processing and visualization working
- ✅ **Documentation**: Clear usage examples and troubleshooting guide

## 🔄 **INTEGRATION WITH EXISTING SYSTEM**

### **Backward Compatibility**
- ✅ **Existing APIs Preserved**: Current component system APIs remain functional
- ✅ **Gradual Enhancement**: Fixes are additive, not replacement
- ✅ **Configuration Compatibility**: Existing configurations continue working
- ✅ **Import Compatibility**: Existing import paths maintained

### **Phase Integration**
- ✅ **Phase A Integration**: Uses enhanced orchestration system
- ✅ **Phase B Integration**: Builds on component consolidation
- ✅ **Phase C Integration**: Integrates with consolidated search system
- ✅ **Future Phases**: Prepares foundation for performance optimization

## 🎯 **DEFERRED TO LATER PHASES**

### **Phase E: Performance Optimization (DEFERRED)**
- Component caching and optimization
- Memory usage improvements  
- Loading time optimization
- Performance benchmarking

### **Phase F: Test Coverage Enhancement (DEFERRED)**
- Comprehensive test suite (80%+ coverage)
- Integration and end-to-end testing
- Performance regression testing
- Automated validation frameworks

### **Phase G: Workload Migration (DEFERRED)**
- Remove hardcoded brand_concierge references from core
- Configuration-driven workload definitions
- Clean separation between core framework and workloads

## 📈 **EXPECTED OUTCOMES**

### **Functional Improvements**
- **End-to-End Workflow**: Complete brand onboarding process working
- **Component Reliability**: Stable component loading and execution
- **Search Integration**: All strategies working with new architecture
- **Error Resilience**: Graceful handling of common failure scenarios

### **Developer Experience**
- **Clear Error Messages**: Actionable feedback for troubleshooting
- **Reliable Execution**: Predictable workflow behavior
- **Good Documentation**: Clear usage examples and debugging guides
- **Performance Visibility**: Baseline metrics for future optimization

### **System Foundation**
- **Solid Base**: Reliable foundation for future performance work
- **Clean Integration**: Proper integration between all system components
- **Monitoring Ready**: Event processing and visualization working
- **Extensibility**: Easy to add new brands and configurations

## 🚀 **IMMEDIATE NEXT STEPS**

### **START TODAY - Phase D.1**

1. **Test Current System**:
   ```bash
   cd /sensei-fs-3/users/dhgarg/AMosaic
   python workload/brand_concierge/run.py --pipeline random
   python run_full_search_suite.py --brand gap --dry-run-only --test-mode
   ```

2. **Document Immediate Issues**: Create focused list of blocking problems

3. **Begin Component Fixes**: Address critical integration issues

### **THIS WEEK - Complete Phase D**

- **Day 1**: Core component integration working
- **Day 2**: Search strategy integration complete  
- **Day 3**: Full suite execution working
- **Day 4**: Robust error handling and performance baseline

---

**Phase D transforms the system from "architecturally sound but potentially fragile" to "reliably functional end-to-end", providing a solid foundation for future performance and testing enhancements.**
```

### **Step 4: Clean up obsolete documentation**

### **Step 5: Commit all documentation updates**

I see we also have some old documentation files that were deleted. Let me add those deletions to the commit as well:

Perfect! 🎉 

## ✅ **DOCUMENTATION UPDATE COMPLETE**

### **What We Accomplished:**

1. **✅ Updated REFACTORED_ARCHITECTURE_README.md**: 
   - Added functionality-first approach section
   - Updated phase roadmap with new priorities
   - Deferred optimization phases to later

2. **✅ Updated REFACTORING_GUIDE.md**:
   - Revised Phase D to focus on end-to-end functionality
   - Added detailed 4-day implementation plan
   - Updated success criteria and next steps

3. **✅ Replaced PHASE_D_PLAN.md**:
   - Complete rewrite focused on brand onboarding workflow
   - Clear daily breakdown with specific goals
   - Functionality-first approach with deferred optimizations

4. **✅ Cleaned Up Obsolete Documentation**:
   - Deleted deprecated REFACTORING_PLAN.md (850+ lines)
   - Removed other obsolete planning files
   - Clean documentation structure

5. **✅ Committed All Changes**:
   - Comprehensive commit with clear message
   - 9 files changed, removed 3454+ lines of obsolete content
   - Clean git history ready for implementation

### **Current Documentation Structure:**
- **`REFACTORED_ARCHITECTURE_README.md`** - Main architecture overview
- **`REFACTORING_GUIDE.md`** - Authoritative refactoring guide  
- **`PHASE_D_PLAN.md`** - Detailed functionality-first implementation plan

## 🚀 **READY TO START PHASE D.1**

Now we can begin the implementation with clear documentation and a focused plan. The next steps are:

1. **Test Current System State** - Run the workflows to identify blockers
2. **Document Issues** - Create focused fix list  
3. **Begin Implementation** - Start Phase D.1 component integration

Would you like to proceed with testing the current system state to identify the immediate blockers, or would you like to review the updated documentation first?

---

**User**

i want to start phase d.1 in a new chat context. give me a prompt to describe the current code base and task to a future agent invocation

---

**Cursor**

Here's a comprehensive prompt for the future agent to understand the codebase and start Phase D.1:

---

## AMosaic Phase D.1 Implementation Context

### **Project Overview**
You are working on AMosaic, a modular agentic workflow composition framework for brand onboarding and search optimization. The project has completed Phases A (orchestration), B (components), and C (search consolidation) of a major refactoring effort.

### **Current Architecture State**
- **Core Framework**: Consolidated into `src/amosaic/core/` with orchestration, components, and search systems
- **Component System**: Registry, wrapper, manager, and loader in `src/amosaic/core/components/`
- **Search System**: 4 strategies (Exhaustive, Input Similarity, Greedy Static/Dynamic) in `src/amosaic/core/search/`
- **Workload**: Brand concierge use case in `workload/brand_concierge/` with components, configs, and data

### **Phase D.1 Goal: Core Component Integration (Day 1)**
**Objective**: Get basic component loading and execution working for end-to-end brand onboarding workflow

**Target Success**: `python workload/brand_concierge/run.py --pipeline random` executes successfully

### **Key Files to Focus On**
- `workload/brand_concierge/run.py` - Main workflow entry point
- `workload/brand_concierge/configs/registry_config.yaml` - Component registry configuration  
- `src/amosaic/registry.py` or `src/amosaic/core/components/registry.py` - Component registry system
- `src/amosaic/pipelines/` - Pipeline implementations (RandomPipeline, ManualPipeline, etc.)
- `workload/brand_concierge/cards/*.yaml` - Component definition cards

### **Current Issues to Investigate**
1. **Component Loading**: Registry may not properly load components from brand_concierge cards
2. **Import Paths**: Potential import/path issues between core and workload systems
3. **Pipeline Integration**: Pipelines may not properly integrate with new component system
4. **State Management**: Data flow between components (intent → NER → retrieval) may be broken

### **Phase D.1 Implementation Plan**
1. **System Assessment**: Test current state and document blocking issues
2. **Component System Fixes**: Fix registry loading, component instantiation, import issues  
3. **Basic Pipeline Validation**: Get RandomPipeline working with proper state passing

### **Testing Commands to Start With**
```bash
cd /sensei-fs-3/users/dhgarg/AMosaic

# Test basic workflow (this should be your first test)
python workload/brand_concierge/run.py --pipeline random

# If that fails, test component loading
python -c "from amosaic.registry import Registry; reg = Registry.from_config('workload/brand_concierge/configs/registry_config.yaml'); print(f'Loaded {len(reg.components)} components')"

# Test imports
python -c "from amosaic.pipelines.random import RandomPipeline; print('RandomPipeline import successful')"
```

### **Documentation References**
- `PHASE_D_PLAN.md` - Detailed implementation plan
- `REFACTORING_GUIDE.md` - Overall refactoring strategy and phase context
- `REFACTORED_ARCHITECTURE_README.md` - Architecture overview and design principles

### **Success Criteria for Phase D.1**
- [ ] Component registry loads brand_concierge components successfully
- [ ] Core components (intent classifier, NER, retrieval) instantiate properly
- [ ] RandomPipeline executes complete workflow: input → intent → NER → retrieval → output
- [ ] State properly passes between components with expected data structure
- [ ] No critical import or path resolution errors

### **Approach**
1. **Start with testing** - Run the commands above to identify immediate blockers
2. **Document issues systematically** - Create a focused list of what's broken
3. **Fix incrementally** - Address one blocking issue at a time
4. **Validate continuously** - Test after each fix to ensure progress

The codebase is in a solid architectural state post-Phase C, but needs integration work to ensure end-to-end functionality. Focus on getting the basic workflow operational before optimizing performance or test coverage.

---

This prompt gives the future agent everything they need to understand the context and start Phase D.1 effectively!

```shellscript
cd /sensei-fs-3/users/dhgarg/AMosaic

# Test basic workflow (this should be your first test)
python workload/brand_concierge/run.py --pipeline random

# If that fails, test component loading
python -c "from amosaic.registry import Registry; reg = Registry.from_config('workload/brand_concierge/configs/registry_config.yaml'); print(f'Loaded {len(reg.components)} components')"

# Test imports
python -c "from amosaic.pipelines.random import RandomPipeline; print('RandomPipeline import successful')"
```

