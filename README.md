# AMosaic: Modular Agentic Workflow Composition Framework

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://python.org/downloads/)
[![Test Coverage](https://img.shields.io/badge/coverage-54%25-yellow.svg)](https://github.com/yourusername/amosaic)
[![Test Status](https://img.shields.io/badge/tests-97.9%25_passing-green.svg)](https://github.com/yourusername/amosaic)
[![Phase](https://img.shields.io/badge/phase-D_in_progress-orange.svg)](PHASE_D_PLAN.md)

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Directory Structure](#directory-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Testing](#testing)
- [Contributing](#contributing)
- [FAQ](#faq)
- [License](#license)
- [Quick Start](#quick-start)

## Overview

AMosaic is a highly modular, generic, and extensible framework for composing and testing agentic workflows. The framework provides a clean separation between core orchestration logic and use-case specific implementations, enabling easy testing, debugging, and extension for new workflows and use cases.

The framework is designed around **configuration-driven architecture** with **pluggable components**, allowing developers to build complex agentic workflows by composing reusable components through YAML configurations rather than hardcoded implementations.

## Features

### 🏗️ **Core Framework**
- **Modular Component System**: Dynamic component loading and registration
- **Configuration-Driven**: All behavior externalized to YAML configurations
- **Interface-Based Design**: Well-defined contracts for all major components
- **Pluggable Architecture**: Components, strategies, and pipelines are pluggable

### 🔍 **Search & Strategy Engine**
- **Multiple Search Strategies**: Exhaustive, Input Similarity, Iterative Greedy, Improved Iterative Greedy
- **Strategy Comparison**: Comprehensive performance comparison across strategies
- **Configuration Generation**: Automatic generation of optimal configurations
- **Performance Monitoring**: Real-time strategy performance tracking

### 🔧 **Workflow Orchestration**
- **Pipeline Types**: Random, Manual, Greedy, Naive Heuristics pipelines
- **State Management**: Dynamic state schemas with validation
- **Component Chaining**: Seamless data flow between components
- **Error Handling**: Graceful failure modes with detailed logging

### 📊 **Monitoring & Observability**
- **Structured Logging**: JSON-formatted logs with trace IDs
- **Performance Metrics**: Execution time, component usage, error rates
- **Visualization**: Multi-strategy comparison charts and reports
- **Event Processing**: Comprehensive workflow execution tracking

### 🧪 **Testing Framework**
- **Multi-Layer Testing**: Unit, integration, and end-to-end tests
- **Regression Testing**: Comprehensive regression test suite
- **Performance Testing**: Benchmarking and performance validation
- **Mock Framework**: Extensive mocking capabilities for isolated testing

## Architecture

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

## Directory Structure

```
AMosaic/
├── src/amosaic/                    # Core framework source code
│   ├── core/                       # Core orchestration and components
│   │   ├── components/             # Component system (registry, loading, management)
│   │   ├── search/                 # Search engine and strategies
│   │   │   ├── strategies/         # Search strategy implementations
│   │   │   ├── engine.py           # Main search engine
│   │   │   └── plugins.py          # Plugin system
│   │   ├── monitoring/             # Core monitoring infrastructure
│   │   └── execution/              # Execution engines and orchestration
│   ├── interfaces/                 # Framework interfaces and contracts
│   ├── pipelines/                  # Pipeline implementations
│   ├── tests/                      # Comprehensive test suite
│   │   ├── unit/                   # Fast, isolated unit tests
│   │   ├── integration/            # Component interaction tests
│   │   ├── e2e/                    # End-to-end scenario tests
│   │   └── workload_integration/   # Framework-workload integration tests
│   ├── config/                     # Configuration management
│   ├── utils/                      # Utility functions and helpers
│   ├── monitoring.py               # Monitoring system
│   └── llm_integration.py          # LLM integration utilities
├── workload/                       # Use-case specific implementations
│   ├── brand_concierge/            # Brand concierge workload example
│   │   ├── components/             # Workload-specific components
│   │   ├── cards/                  # Component metadata cards
│   │   ├── configs/                # Workload configurations
│   │   ├── datasets/               # Test datasets
│   │   └── run.py                  # Workload entry point
│   └── doc_qa/                     # Document Q&A workload example
├── scripts/                        # Utility scripts
├── run_full_search_suite.py        # Main search suite runner
├── onboard_new_brand.py           # Brand onboarding script
├── monitor_progress.py            # Progress monitoring utility
├── requirements.txt               # Python dependencies
├── pytest.ini                    # Test configuration
└── README.md                      # This file
```

## Prerequisites

### System Requirements
- **Python**: 3.10 or higher
- **Operating System**: Linux, macOS, or Windows
- **Memory**: 4GB RAM minimum, 8GB recommended
- **Storage**: 2GB free space for models and datasets

### Environment Setup
- **Conda Environment**: `agmo` (recommended)
- **Environment Variables**:
  - `LLM_ACCESS_ENDPOINT`: LLM service endpoint
  - `LLM_ACCESS_KEY`: LLM service API key
  - `LLM_NAME`: LLM model name

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/amosaic.git
cd amosaic
```

### 2. Create Conda Environment

```bash
# Create and activate conda environment
conda create -n agmo python=3.10
conda activate agmo
```

### 3. Install Dependencies

```bash
# Install required packages
pip install -r requirements.txt
```

### 4. Set Environment Variables

```bash
# Set required environment variables
export LLM_ACCESS_ENDPOINT="your_llm_endpoint"
export LLM_ACCESS_KEY="your_api_key"
export LLM_NAME="gpt-4o"  # or your preferred model
```

### 5. Verify Installation

```bash
# Run basic tests to verify installation
python -m pytest src/amosaic/tests/unit/ -v
```

## Usage

### Basic Workflow Execution

```python
from amosaic import ComponentRegistry, WorkflowContext
from amosaic.core.search import SearchEngine

# Initialize component registry
registry = ComponentRegistry.from_config("workload/brand_concierge/configs/registry_config.yaml")

# Execute workflow with monitoring
with WorkflowContext("brand_onboarding"):
    # Load and execute pipeline
    result = registry.execute_pipeline(
        pipeline_type="manual",
        user_input="I'm looking for winter coats",
        brand="gap"
    )
    print(f"Result: {result}")
```

### Search Strategy Comparison

```bash
# Run comprehensive search strategy comparison
python run_full_search_suite.py --brand gap --strategies all

# Run specific strategy
python run_full_search_suite.py --brand gap --strategies exhaustive --dry-run-only

# Test multiple brands
python run_full_search_suite.py --brand gap,zara,gucci --output-dir results/
```

### Brand Onboarding

```bash
# Onboard a new brand with search optimization
python onboard_new_brand.py --brand new_brand --strategy greedy_dynamic --max-iterations 50

# Test existing brand configuration
python workload/brand_concierge/run.py --pipeline random --brand gap --test-mode
```

### Custom Component Development

```python
from amosaic.interfaces import ComponentInterface

class MyCustomComponent(ComponentInterface):
    def execute(self, state: dict) -> dict:
        # Your custom logic here
        processed_data = self.process_input(state["user_input"])
        return {"processed_output": processed_data, **state}
    
    def validate_input(self, state: dict) -> bool:
        return "user_input" in state
    
    def get_metadata(self) -> dict:
        return {
            "capabilities": ["custom_processing"],
            "input_schema": {"user_input": "string"},
            "output_schema": {"processed_output": "string"}
        }

# Register component
registry = ComponentRegistry()
registry.register_component("my_custom", MyCustomComponent)
```

## Configuration

### Component Configuration (YAML)

```yaml
# workload/brand_concierge/cards/my_component.yaml
id: my_custom_component
name: My Custom Component
capabilities:
  - custom_processing
  - text_analysis
input_schema:
  type: object
  properties:
    user_input:
      type: string
output_schema:
  type: object
  properties:
    processed_output:
      type: string
version: 1.0.0
component_path: workload/brand_concierge/components/my_component.py
static_params:
  model_path: models/my_model/
  threshold: 0.8
```

### Registry Configuration

```yaml
# workload/brand_concierge/configs/registry_config.yaml
registry:
  component_paths:
    - "workload/brand_concierge/cards"
  auto_discovery: true
  recursive_discovery: true
  validate_on_load: true
  strict_validation: false

brands:
  - "gap"
  - "zara"
  - "gucci"
  - "patagonia"

default_model_type: "roberta"
intent_classes: 23
```

### Search Strategy Configuration

```yaml
# Search strategy configuration
strategy:
  type: "iterative_greedy"
  config:
    max_iterations: 100
    improvement_threshold: 0.01
    selection_criteria:
      capability_match: 1.0
      performance_history: 0.8
      resource_cost: 0.3
```

## Testing

### Running Tests

```bash
# Activate conda environment
conda activate agmo

# Run all tests
python -m pytest src/amosaic/tests/ -v

# Run specific test categories
python -m pytest src/amosaic/tests/unit/ -v              # Unit tests
python -m pytest src/amosaic/tests/integration/ -v       # Integration tests
python -m pytest src/amosaic/tests/e2e/ -v              # End-to-end tests

# Run with coverage
python -m pytest --cov=src/amosaic --cov-report=html

# Run regression tests
python src/amosaic/tests/regression_tests.py --verbose
```

### Test Structure

- **Unit Tests** (`src/amosaic/tests/unit/`): Fast, isolated tests (<1s each)
- **Integration Tests** (`src/amosaic/tests/integration/`): Component interaction tests (<10s each)
- **End-to-End Tests** (`src/amosaic/tests/e2e/`): Complete workflow tests (<30s each)
- **Workload Integration** (`src/amosaic/tests/workload_integration/`): Framework-workload tests

### Writing Tests

```python
import pytest
from amosaic.tests.utils import create_mock_registry, MockComponentInterface

class TestMyFeature:
    def setup_method(self):
        self.registry = create_mock_registry()
    
    def test_component_execution(self):
        component = MockComponentInterface("test_component")
        result = component.execute({"user_input": "test"})
        assert result["status"] == "success"
    
    @pytest.mark.integration
    def test_workflow_integration(self):
        # Integration test logic
        pass
```

## Contributing

### Development Setup

1. **Fork and Clone**
   ```bash
   git clone https://github.com/yourusername/amosaic.git
   cd amosaic
   ```

2. **Environment Setup**
   ```bash
   conda create -n agmo python=3.10
   conda activate agmo
   pip install -r requirements.txt
   ```

3. **Pre-commit Setup**
   ```bash
   # Install pre-commit hooks
   pre-commit install
   ```

### Coding Standards

- **Python Style**: Follow PEP 8 with 88-character line limit
- **Type Hints**: Use type hints for all public functions
- **Docstrings**: Google-style docstrings for all classes and functions
- **Testing**: Minimum 80% test coverage for new code

### Git Workflow

1. **Branch Naming**: `feature/description`, `bugfix/description`, `refactor/description`
2. **Commit Messages**: Simple, precise, no emojis (e.g., "Add component validation", "Fix registry loading bug")
3. **Pull Requests**: Include description, tests, and documentation updates

### Pull Request Process

1. **Create Feature Branch**
   ```bash
   git checkout -b feature/my-new-feature
   ```

2. **Make Changes and Test**
   ```bash
   # Run regression tests before committing
   python src/amosaic/tests/regression_tests.py
   
   # Run specific tests
   python -m pytest src/amosaic/tests/unit/ -v
   ```

3. **Commit and Push**
   ```bash
   git add .
   git commit -m "Add new component validation feature"
   git push origin feature/my-new-feature
   ```

4. **Submit Pull Request**
   - Include clear description of changes
   - Reference any related issues
   - Ensure all tests pass
   - Update documentation if needed

### Code Review Guidelines

- **Functionality**: Does the code work as intended?
- **Testing**: Are there adequate tests with good coverage?
- **Documentation**: Is the code well-documented?
- **Performance**: Are there any performance implications?
- **Architecture**: Does it fit the overall framework design?

## FAQ

### General Usage

**Q: How do I add a new component to the framework?**
A: Create a Python class implementing `ComponentInterface`, create a YAML component card, and place both in your workload directory. The registry will auto-discover them.

**Q: Why am I getting "ComponentRegistry not found" errors?**
A: Ensure you're in the correct conda environment (`agmo`) and have set the required environment variables (`LLM_ACCESS_ENDPOINT`, `LLM_ACCESS_KEY`, `LLM_NAME`).

**Q: How do I run the framework with a new brand?**
A: Create component cards for your brand in `workload/brand_concierge/cards/`, update the registry config, and run `python onboard_new_brand.py --brand your_brand`.

### Development

**Q: How do I run tests for a specific component?**
A: Use pytest with specific paths: `python -m pytest src/amosaic/tests/unit/core/test_components.py -v`

**Q: What's the difference between unit and integration tests?**
A: Unit tests test individual components in isolation with mocks (<1s each). Integration tests test component interactions with real dependencies (<10s each).

**Q: How do I add a new search strategy?**
A: Implement the `BaseStrategy` interface in `src/amosaic/core/search/strategies/`, register it in the strategy factory, and add configuration schema.

### Troubleshooting

**Q: Search suite fails with "Pipeline import errors"**
A: This is a known issue in Phase D. Ensure all pipeline dependencies are installed and try running with `--dry-run-only` flag first.

**Q: Components not loading from workload directory**
A: Check that your component cards have the correct YAML format and `component_path` points to a valid Python file with the component class.

**Q: Performance is slow during development**
A: Use `--test-mode` flag for faster execution with smaller datasets, or `--dry-run-only` to test configuration generation without execution.

### Architecture

**Q: What's the current development phase?**
A: The framework is in Phase D (Minimal Viable Functionality), focusing on end-to-end workflow functionality. See [PHASE_D_PLAN.md](PHASE_D_PLAN.md) for details.

**Q: Can I use AMosaic for non-retail use cases?**
A: Yes! The core framework is generic. Create your own workload directory with use-case specific components and configurations.

**Q: How does the monitoring system work?**
A: AMosaic uses structured logging with JSON format, trace IDs, and configurable backends. Use `WorkflowContext` to automatically track workflow execution.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contact

- **Issues**: [GitHub Issues](https://github.com/yourusername/amosaic/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/amosaic/discussions)
- **Email**: amosaic-dev@yourorganization.com

## Quick Start

Get AMosaic running in ≤10 steps:

```bash
# 1. Clone and setup
git clone https://github.com/yourusername/amosaic.git && cd amosaic

# 2. Create conda environment
conda create -n agmo python=3.10 && conda activate agmo

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set environment variables
export LLM_ACCESS_ENDPOINT="your_endpoint" LLM_ACCESS_KEY="your_key" LLM_NAME="gpt-4o"

# 5. Test installation
python -m pytest src/amosaic/tests/unit/ -v

# 6. Run basic workflow
python workload/brand_concierge/run.py --pipeline random --brand gap

# 7. Test search strategies (dry run)
python run_full_search_suite.py --brand gap --dry-run-only

# 8. Run comprehensive search comparison
python run_full_search_suite.py --brand gap --strategies all

# 9. Monitor results
ls workload/brand_concierge/results/

# 10. Onboard new brand
python onboard_new_brand.py --brand your_brand --strategy greedy_dynamic
```

---

**AMosaic Framework** - Building the future of modular agentic workflows 🚀
