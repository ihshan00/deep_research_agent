# Deep Research PoC

A proof-of-concept implementation of a deep research pipeline using LangGraph and multiple AI models.

## Features

- Multi-model research pipeline using Google's Gemini Pro and Anthropic's Claude
- Consecutive search with dynamic refinement
- Fact extraction and verification
- Risk assessment
- Evaluation framework with test personas
- Caching and rate limiting
- SSE event streaming
- Audit logging

## Architecture

The pipeline consists of several LangGraph nodes:

1. Scope Node: Initial research brief generation
2. Planning Node: Search query generation
3. Supervisor Node: Research orchestration
4. Subagent Nodes: Parallel research execution
5. Analysis Nodes: Fact verification and risk assessment
6. Write Node: Report generation

## Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/deep_research_agent.git
cd deep_research_agent

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install poetry
poetry install
```

## Configuration

Create a `.env` file with your API keys:

```
OPENAI_API_KEY=your_key_here
GOOGLE_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here
```

## Usage

Basic usage example:

```python
from deep_research.pipeline import ResearchPipeline

pipeline = ResearchPipeline()

query = """Research target: 'Dr. Elena Vasquez' | type: person | depth: 2 | 
          output: markdown + facts.json + logs | realtime: sse"""

results = pipeline.run(query)
```

Run with example script:

```bash
python example.py
```

## Evaluation

The project includes an evaluation framework with three test personas designed to validate:

- Discovery rate
- Precision
- Query efficiency
- Risk detection
- Confidence accuracy
- Time per target

Run evaluation:

```python
from deep_research.evaluation import Evaluator

evaluator = Evaluator("output/evaluation")
results = evaluator.run_evaluation(pipeline)
```

## Development Timeline (4 days)

1. Day 1: Core pipeline and node implementation
2. Day 2: Model integration and fact extraction
3. Day 3: Evaluation framework and test personas
4. Day 4: Testing, documentation, and demo preparation

## Demo Instructions

1. Set up environment and install dependencies
2. Run `example.py` to see the pipeline in action
3. Check `output/` directory for generated artifacts
4. Review evaluation results in `output/evaluation/`

## Limitations (PoC)

- Limited to 3 iterations per target
- Maximum runtime of 3 minutes
- Basic web search implementation
- Mock data for some components
- Limited risk assessment heuristics

## Next Steps

- Implement full web search integration
- Add more sophisticated risk assessment
- Expand evaluation test cases
- Improve parallelization
- Add more advanced caching

<img width="729" height="543" alt="image" src="https://github.com/user-attachments/assets/18f0ac71-cba2-492d-a303-7b1db757fdb4" />
<img width="731" height="548" alt="image" src="https://github.com/user-attachments/assets/9c552c66-4187-4820-b29e-62c98005890f" />


