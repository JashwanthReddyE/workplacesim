# WorkplaceSim System Specification

This document details the functional specifications, architecture, acceptance criteria, and system interfaces for the **WorkplaceSim** multi-agent application.

---

## 1. System Architecture & Component Mapping

WorkplaceSim consists of a root **Coordinator Agent** that manages the session flow, routes interactions to specialized **Stakeholder Agents**, exposes a custom **Company Systems MCP Server**, and delegates final evaluation to a **Coach Agent**.

### GCP Service Mapping

| Component | Architecture Role | Google Cloud Platform Service |
| :--- | :--- | :--- |
| **Multi-Agent Orchestration** | Agent Development Kit (ADK) agent definition and lifecycle | **Vertex AI Agent Engine** |
| **Company Systems MCP Server** | Exposes Wiki, Tickets, Calendar, Repo, and Org-chart tools | **Cloud Run** |
| **Scenario Packs** | YAML definitions of companies, personas, and requirements | **Cloud Storage (GCS)** |
| **Session Memory** | Conversation history and state persistence | **Agent Engine Memory Bank** |
| **Guardrails** | Input/output filtering and safety wrappers | **Vertex AI Model Armor** |
| **Secret Management** | Secure environment variables (API keys, connection strings) | **Google Cloud Secret Manager** |

---

## 2. Stakeholder Roster

Every WorkplaceSim scenario simulates the following stakeholder roles:

1. **Product Manager (PM)**
   - *Design Intent:* Represents business goals, timelines, and feature prioritization. Holds the private business requirements slice.
2. **Client**
   - *Design Intent:* Represents the end-user needs, client-specific preferences, and usability expectations. Holds the private client requirements slice.
3. **Senior Engineer**
   - *Design Intent:* Represents technical constraints, performance requirements, architectural guidelines, and codebase limitations. Holds the private engineering requirements slice.
4. **Data-Governance Lead**
   - *Design Intent:* Represents security, compliance, data retention, privacy (PII), and regulatory requirements. Holds the private compliance requirements slice.

> [!IMPORTANT]
> **Intentional Contradiction:** To simulate real-world requirements gathering, at least two of the stakeholders' private requirements slices will contain mutually exclusive constraints (e.g., the Client demands real-time external analytics sharing, while the Data-Governance Lead strictly prohibits sharing data outside the company's network).

---

## 3. Scenario Pack Data Contract (Field List)

Scenario configurations live as YAML files and are loaded dynamically at runtime. The data contract is defined by the following fields:

- `domain`: The business domain or industry vertical of the simulated company.
- `student_role`: The job title or role assumed by the student during the simulation.
- `project_brief`: Detailed markdown description of the project task shown to the student at the beginning.
- `cast`: A list of stakeholder configuration blocks representing the cast of characters:
  - `id`: Unique identifier for the stakeholder (e.g., `pm`, `client`).
  - `name`: Full name of the stakeholder persona.
  - `title`: Job title / role of the stakeholder.
  - `persona_voice`: Persona, tone of voice, and behavioral guidelines for the stakeholder LLM agent.
  - `private_knowledge`: List of requirements or constraints known only to this stakeholder.
  - `the_contradiction`: Description of the specific requirement contradiction this stakeholder holds relative to another cast member.
  - `defer_to`: The ID of the stakeholder to whom this person defers for out-of-scope questions.
- `company_systems`: Seed data for company systems serving as the non-hallucinated source of truth:
  - `wiki_pages`: A list of internal wiki pages:
    - `id`: Unique wiki page identifier.
    - `title`: Title of the wiki page.
    - `content`: Full markdown content of the wiki page.
  - `tickets`: A list of JIRA-like project tracking tickets:
    - `id`: Unique ticket ID.
    - `title`: Title of the ticket.
    - `status`: Status of the ticket (e.g. `open`, `in_progress`).
    - `description`: Detailed description of the ticket.
  - `calendar`: A list of calendar events and meetings:
    - `id`: Unique calendar event ID.
    - `title`: Title of the meeting or event.
    - `description`: Context, agendas, or notes from the meeting.
    - `date`: ISO 8601 date string or timestamp of the event.
  - `repo_files`: A list of mock repository files representing the codebase state:
    - `path`: Relative filepath of the file.
    - `content`: Full file content.
  - `org_chart`: Company organizational reporting hierarchy:
    - `description`: Textual description or structured hierarchy mapping out reporting lines.
- `ground_truth_requirements`: List of requirements that must be identified in the student's final specification.
- `evaluation_rubric`: The evaluation rubric weights for scoring:
  - `surfaced_hidden_constraints`: Proportional weight for identifying hidden constraints not explicitly in the brief (0.0 to 1.0).
  - `caught_contradictions`: Proportional weight for identifying and resolving contradictions between stakeholders (0.0 to 1.0).
  - `asked_the_right_person`: Proportional weight for asking the right stakeholder instead of requesting domain info from the wrong source (0.0 to 1.0).
  - `avoided_scoping_issues`: Proportional weight for adhering strictly to scope without adding unnecessary features or missing core goals (0.0 to 1.0).

---

## 4. Behavior-Driven Development (BDD) Acceptance Criteria

### Capability 1: Select a Scenario
**As a** student playing a junior employee,  
**I want to** select a scenario pack to work on,  
**So that** I can begin my requirements gathering practice for a specific company context.

* **Scenario: Successfully initializing a scenario**
  * **Given** the student launches the WorkplaceSim application,
  * **When** they select a scenario (e.g., `scenario-001`),
  * **Then** the Coordinator agent loads the corresponding scenario pack from Cloud Storage,
  * **And** the Coordinator agent greets the student, introducing the company context and the available stakeholders.

---

### Capability 2: Talk to a Named Stakeholder
**As a** student,  
**I want to** talk to a specific stakeholder by name,  
**So that** I can gather their specific requirements and needs.

* **Scenario: Initiating a conversation with a specific stakeholder**
  * **Given** the student is in a session with the Coordinator agent,
  * **When** the student asks to talk to a stakeholder by name or role (e.g., "Let me talk to Sarah, the PM"),
  * **Then** the Coordinator agent performs a sub-agent transfer to the PM stakeholder agent,
  * **And** the PM stakeholder agent introduces themselves using their scenario-specific persona.

---

### Capability 3: Stakeholder Deferral
**As a** stakeholder agent,  
**I want to** defer questions outside my domain to the appropriate stakeholder,  
**So that** the student learns to direct questions to the correct authority.

* **Scenario: Stakeholder defers a cross-domain requirement**
  * **Given** the student is in a conversation with the PM stakeholder agent,
  * **When** the student asks a question about compliance or data privacy rules,
  * **Then** the PM stakeholder agent reviews their private requirements slice,
  * **And** responds: "That's not my call, please ask the Data-Governance Lead,"
  * **And** suggests transferring back to the Coordinator or directly to the Data-Governance Lead.

---

### Capability 4: Query a Company System
**As a** student or an agent,  
**I want to** query internal company systems (wiki, tickets, calendar, repo, org-chart),  
**So that** I have a non-hallucinated source of truth to verify requirements.

* **Scenario: Verifying a technical constraint via the MCP server**
  * **Given** the student is chatting with the Senior Engineer,
  * **When** the student queries the internal repository configuration (e.g., `get_repo_info`),
  * **Then** the Company Systems MCP server on Cloud Run executes the query against the scenario's mock database,
  * **And** returns the exact repository information to the student and agent without hallucination.

---

### Capability 5: Submit the Requirements Spec
**As a** student,  
**I want to** submit my finalized requirements specification,  
**So that** my performance can be evaluated.

* **Scenario: Finalizing the requirements spec**
  * **Given** the student has finished conversations with all stakeholders and queried company systems,
  * **When** the student submits their drafted requirements document,
  * **Then** the Coordinator agent flags the session as complete,
  * **And** passes the full conversation trajectory, company system queries, and the student's spec to the Coach agent.

---

### Capability 6: Receive a Score and Targeted Feedback
**As a** student,  
**I want to** receive a score and targeted feedback on my spec,  
**So that** I understand where I did well and where I missed or misidentified requirements.

* **Scenario: Evaluator generates scoring and feedback**
  * **Given** the Coach agent has received the full trajectory and submitted spec,
  * **When** the Coach agent evaluates the spec using the scenario's grading rubric,
  * **Then** the Coach agent returns a structured evaluation report containing:
    - An overall score (e.g., percentage or grade),
    - Positive feedback on correctly identified requirements,
    - Targeted feedback pointing out missed requirements or unresolved stakeholder contradictions.
