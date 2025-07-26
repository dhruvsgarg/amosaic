# Brand Concierge Agent Workflow

This repository implements a modular and extensible brand concierge agent workflow using LangGraph. The system is designed to handle intent classification for different fashion brands with both random and manual pipeline approaches.

## Architecture

The system follows a modular architecture with clear separation between:

- **Core Logic** (`src/amosaic/`): Generic implementation of components, pipelines, and orchestration
- **Brand-Specific Workloads** (`workload/brand_concierge/`): Specific instantiations with models, datasets, and configurations for different brands

### Key Components

- **Registry**: Manages component metadata and instantiation
- **Pipelines**: Different execution strategies (Random, Manual)
- **Orchestrator**: LangGraph-based workflow execution
- **Planner**: Component selection logic
- **Components**: Individual processing units (e.g., Intent Classifiers)

## Directory Structure

```
├── src/amosaic/               # Core implementation
│   ├── registry.py           # Component registry and metadata
│   ├── orchestrator.py       # LangGraph workflow orchestration
│   ├── planner.py            # Component planning logic
│   ├── logging.py            # Execution logging and tracing
│   └── pipelines/            # Pipeline implementations
│       ├── base.py           # Abstract pipeline base class
│       ├── random.py         # Random component selection
│       └── manual.py         # Manual brand-specific selection
│
├── workload/brand_concierge/  # Brand concierge workload
│   ├── run.py               # Main execution script
│   ├── configs/             # Configuration files
│   │   └── registry_config.yaml
│   ├── cards/               # Component metadata cards
│   │   ├── gucci_intent_classifier.yaml
│   │   ├── zara_intent_classifier.yaml
│   │   ├── gap_intent_classifier.yaml
│   │   └── patagonia_intent_classifier.yaml
│   ├── components/          # Component implementations
│   │   └── intent_classifier.py
│   ├── data/                # Test data
│   │   └── test.txt
│   └── models/              # Fine-tuned models
│       ├── roberta_intent_gucci/
│       ├── roberta_intent_zara/
│       ├── roberta_intent_gap/
│       └── roberta_intent_patagonia/
│
├── requirements.txt          # Python dependencies
├── test_brand_concierge.py  # Test script
└── README.md                # This file
```

## Features

### 1. Random Pipeline
- Randomly selects available intent classifiers
- Useful for baseline performance testing
- Supports any configured brand

### 2. Manual Pipeline
- Explicitly selects brand-specific intent classifiers
- Currently supports Gucci, Zara, Gap, and Patagonia
- Ensures consistent brand-specific behavior

### 3. LangGraph Integration
- State management across pipeline execution
- Logging and tracing of all steps
- Modular node-based architecture
- Support for interrupts and human-in-the-loop

### 4. Extensible Design
- Easy to add new brands by creating new YAML cards
- Component-based architecture for adding new functionality
- Configurable via YAML files

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Ensure you have the required models in the `workload/brand_concierge/models/` directory

## Usage

### Running the Test Script

The easiest way to test both pipelines:

```bash
python test_brand_concierge.py
```

This will run both the random and manual Gucci pipelines with sample inputs.

### Using the CLI

Run the random pipeline:
```bash
python workload/brand_concierge/run.py --pipeline random
```

Run the manual Gucci pipeline:
```bash
python workload/brand_concierge/run.py --pipeline manual --brand gucci
```

### Custom Configuration

You can specify custom config and input files:
```bash
python workload/brand_concierge/run.py \
  --pipeline manual \
  --brand gucci \
  --config custom_config.yaml \
  --input-file custom_inputs.txt
```

## Configuration

### Registry Configuration (`workload/brand_concierge/configs/registry_config.yaml`)

```yaml
card_directory: "workload/brand_concierge/cards"
component_directory: "workload/brand_concierge/components"
model_directory: "workload/brand_concierge/models"

brands:
  - "zara"
  - "patagonia"
  - "gucci"
  - "gap"

default_model_type: "roberta"
intent_classes: 23
```

### Component Cards

Each brand has a YAML card defining its intent classifier:

```yaml
id: "gucci_intent_classifier"
version: "1.0.0"
description: "BERT-based 23-way intent classifier fine-tuned for Gucci brand"
brand: "gucci"
input_schema:
  type: object
  properties:
    user_input: {type: string}
output_schema:
  type: object
  properties:
    intent: {type: integer}
component_path: "workload/brand_concierge/components/intent_classifier.py"
model_path: "workload/brand_concierge/models/roberta_intent_gucci"
mu_plus: [0.12, 0.03, 0.45, 0.67, 0.23, 0.89, 0.12, 0.34, 0.56, 0.78]  
cluster_weights: {planning: 0.3, reasoning: 0.2, classification: 0.5}
```

## Adding New Brands

1. Create a new YAML card in `workload/brand_concierge/cards/`
2. Add the trained model to `workload/brand_concierge/models/`
3. Update the registry configuration if needed
4. The system will automatically detect and use the new brand

## Implementation Details

### LangGraph Workflow

The system uses LangGraph to orchestrate the execution of components:

1. **Planning**: Select which components to execute
2. **Orchestration**: Build a LangGraph with selected components
3. **Execution**: Run the graph with proper state management
4. **Logging**: Track all steps and their results

### State Management

The system maintains state throughout execution:

```python
{
    "user_input": "I'm looking for a winter coat",
    "intent": 15,  # Classified intent ID
    "trace": [...]  # Execution trace
}
```

### Error Handling

- Graceful degradation when components fail
- Comprehensive logging for debugging
- Fallback mechanisms in planners

## Testing

The `test_brand_concierge.py` script provides comprehensive testing:

- Tests both random and manual pipelines
- Uses sample customer service inputs
- Validates state management and tracing
- Provides clear pass/fail results

## Future Enhancements

1. **Additional Pipeline Types**: Implement Naive1 and AMosaic planners
2. **Multi-Step Workflows**: Add support for complex multi-component workflows
3. **Human-in-the-Loop**: Implement interrupt mechanisms for manual oversight
4. **Performance Optimization**: Add caching and batch processing
5. **Monitoring**: Enhanced metrics and observability

## Troubleshooting

### Common Issues

1. **Import Errors**: Ensure you're running from the project root directory
2. **Missing Models**: Check that model directories exist in `workload/brand_concierge/models/`
3. **Configuration Errors**: Verify YAML syntax in configuration files
4. **Path Issues**: Use absolute paths if relative paths cause problems

### Debugging

1. Check the execution trace in the state output
2. Enable verbose logging in the orchestrator
3. Use the test script for isolated testing
4. Verify component instantiation manually

## Contributing

When adding new features:

1. Follow the modular architecture principles
2. Add comprehensive tests
3. Update documentation
4. Ensure backward compatibility
5. Use type hints and docstrings

## License

[Add your license information here]