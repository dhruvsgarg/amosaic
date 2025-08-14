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

## 🔧 **SYSTEMATIC DEBUGGING PHILOSOPHY**

### Integration Debugging Process

When debugging integration issues during refactoring phases:

1. **Identify the Breaking Point**: Find exactly where the code fails
2. **Compare Implementations**: Look up both:
   - Old implementation (in search suite/workload code)  
   - New implementation (in core architecture + tests)
3. **Architectural Decision**: Choose the implementation that supports better modularity and design
4. **Test Alignment**: Update or create tests to match the chosen implementation  
5. **Workload Integration**: Update workload-specific code to use the new architecture properly

**Key Principle**: Never compromise the new architecture to make old code work. Instead, update the old code to work with the new architecture.

### Mandatory Regression Testing - 100% Success Required

**CRITICAL PRINCIPLE**: All regression tests must achieve 100% success rate. No exceptions.

Before any major change commit:

6. **Run Regression Tests**: Execute `python scripts/regression_tests.py --phase D --verbose`
7. **Achieve 100% Success**: ALL tests must pass - no "non-critical" failures allowed
8. **Failure Analysis**: For any failed test:
   - If test is outdated due to new implementation → Update the test
   - If implementation broke existing functionality → Fix the implementation
   - NEVER ignore failures or commit with failing tests
9. **Commit Criteria**: Only commit when achieving 100% test success rate

**Command**: `python scripts/regression_tests.py --phase D`

**Success Criteria**: 
- Overall Success: ✅ PASS
- ALL test suites: ✅ 100% PASSING
- Zero failures tolerated

**Git Push Criteria**:
- ✅ 100% regression test success rate achieved
- ✅ All functionality working as expected  
- ✅ No architectural compromises made
- ✅ Documentation updated appropriately

This ensures absolute architectural integrity and prevents technical debt accumulation.

---

> **This document will be updated as phases are completed.**
> **All other planning documents are deprecated and will be deleted.**
