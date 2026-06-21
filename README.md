# WorkplaceSim

WorkplaceSim is a multi-agent application built using the Vertex AI Agent Development Kit (ADK) and deployed to Vertex AI Agent Engine.

It simulates a company's stakeholders (Product Manager, Client, Senior Engineer, Data-Governance Lead) to allow students playing the role of a junior employee to practice:
- Requirements gathering
- Stakeholder management
- Drafting specifications

Once the spec is drafted and submitted, a Gemini Pro evaluator agent scores the spec.

## Directory Structure

- `/specs`: Feature specifications before implementation.
- `/scenarios`: YAML files defining the scenario metadata, company context, personas, and requirements.
- `/company_mcp`: Source code for the MCP server that provides tools for stakeholder interaction.
- `/agents`: Multi-agent code (Coordinator, Stakeholders, Coach).
- `/skills`: Custom skill files and instruction sets.
- `/evals`: Evaluator agent prompts, test cases, and evaluation scripts.
- `/deploy`: Deployment scripts and configs for Vertex AI Agent Engine.
- `AGENTS.md`: Workspace rules of engagement for AI agents.

## Getting Started

### Prerequisites
- Python >= 3.11
- Google Cloud SDK (for Vertex AI and Secret Manager access)

### Setup
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -e .
   ```
