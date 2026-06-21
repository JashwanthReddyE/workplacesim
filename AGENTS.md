# Workspace Rules for WorkplaceSim

You are an AI agent developer or coding assistant collaborating on the **WorkplaceSim** project. You must strictly adhere to the guidelines and rules outlined in this document.

---

## Project Overview
**WorkplaceSim** is an Agent Development Kit (ADK) multi-agent application deployed to Vertex AI Agent Engine. 
It simulates a company's stakeholders (Product Manager, Client, Senior Engineer, Data-Governance Lead) to allow a student playing a junior employee to practice:
- Requirements gathering
- Stakeholder management
- Drafting specifications

Once complete, the student submits a spec that an evaluator agent scores.

---

## Rules of Engagement

### 1. Technology Stack & Model Selection
- **Runtime Environment:** Python 3.11
- **Libraries:** Vertex AI Agent Development Kit (`ADK`) and `google-cloud-aiplatform[agent_engines,adk]`
- **Models:**
  - **Stakeholder Agents:** Gemini 3 Flash
  - **Evaluator/Coach Agent:** Gemini 3 Pro
  *(Note: If a Gemini 3 preview model is unavailable or misbehaves, the GA fallback is Gemini 2.5 Flash / 2.5 Pro. Do NOT fall back to 1.5.)*

### 2. Spec-Driven Development
- **Strict Ordering:** Never write project source code until:
  1. A matching specification file is created under the `/specs` directory.
  2. The user has explicitly reviewed and approved its **Implementation Plan**.
- Do not build or scaffold code preemptively.

### 3. Secret Management
- **No Secrets in Code:** Never hardcode API keys, credentials, tokens, or other secrets in any codebase files (including tests, configuration files, or documentation).
- **Resolution:** Use **Google Cloud Secret Manager** combined with environment variables for all sensitive configuration retrieval.

### 4. Scenario Data Separation
- **Generic Agent Logic:** Agent implementations must remain completely generic. Do not hardcode specific companies, personas, or requirements.
- **YAML Configuration:** All scenario-specific content, company definitions, personas, and requirements must live as YAML files under the `/scenarios` directory and be loaded dynamically at runtime.

### 5. Code Quality & Documentation
- **Docstrings:** Every module, class, method, and tool function must have a clear docstring stating its design intent (since human judges will read the code).
- **Design Intent:** Focus docstrings on *why* the code exists and its architectural purpose, not just *what* it does.

### 6. Testing Strategy
- **Pytest:** Create a matching pytest file next to every tool function.
- **Modularity:** Keep functions small, isolated, single-purpose, and fully testable.
