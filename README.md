# WorkplaceSim

**Practice the conversation you never get to rehearse: gathering requirements from real,
conflicting stakeholders — before your first day on the job.**

WorkplaceSim is a multi-agent application built with the Google Agent Development Kit (ADK)
and deployed to Vertex AI Agent Engine. It simulates a company's stakeholders — a Product
Manager, a Client, a Senior Engineer, and a Data-Governance Lead — each holding only their
own slice of the truth, with at least two slices that **contradict** each other. A student
playing a junior employee interviews the cast, verifies claims against the company's real
systems (wiki, tickets, calendar, repo, org chart), submits a requirements spec, and a Coach
agent scores it against a rubric using the student's full session trajectory.

> *Kaggle AI Agents Intensive Capstone — Track: Agents for Good. Built entirely on Google Cloud.*

---

## The problem

Requirements gathering and stakeholder management are the skills that most separate a junior
engineer from a senior one — and they are almost never taught. Students practice coding against
clean problem statements, then arrive at their first job to find that *the requirements don't
exist yet*: they're scattered across people who disagree, half-documented in a stale wiki, and
contradicted by the one ticket nobody read. You cannot fake that with a single chatbot, because
a single prompt cannot genuinely **not know** what another part of it knows.

## The solution

A company **is** a multi-agent system. WorkplaceSim models it as one:

- Each stakeholder is a separate ADK `LlmAgent` whose prompt contains **only** its own private
  knowledge and the one contradiction it carries. Context isolation is enforced by a test — an
  agent literally cannot leak what it was never given.
- A purpose-built **Company Systems MCP server** on Cloud Run is the non-hallucinated source of
  truth. The authoritative SLA lives in a ticket; a stale wiki page disagrees with the PM. The
  student has to dig.
- A **Coordinator** routes the student between stakeholders via ADK sub-agent transfer, and
  deferrals ("not my call — ask Governance") bounce questions to the right authority.
- A **Coach** (Gemini Pro) reads the entire trajectory and scores intent satisfaction, surfaced
  constraints, caught contradictions, correct routing, scope discipline, and token efficiency.

Everything content-specific lives in a YAML **scenario pack**. The agent logic is generic, so a
new domain is a new YAML file — no code changes. Three packs ship today (data engineering as the
hero; AI engineering and software engineering as thin proofs).

---

## Architecture

```mermaid
flowchart TD
    Student([Student: junior employee])

    subgraph AE["Vertex AI Agent Engine (ADK runtime, tracing on)"]
        Coord["Coordinator (root LlmAgent)<br/>greets, shows brief, routes via sub-agent transfer"]
        PM["Stakeholder: PM<br/>(private slice only)"]
        Client["Stakeholder: Client<br/>(private slice only)"]
        SE["Stakeholder: Senior Engineer<br/>(private slice only)"]
        Gov["Stakeholder: Governance<br/>(private slice only)"]
        Coach["Coach / Evaluator (Gemini Pro)<br/>scores trajectory -> ScoreReport"]
        Guards{{"Security callbacks<br/>input + output guards"}}
        Skills{{"Agent Skills<br/>interview · score_spec"}}
    end

    subgraph CR["Cloud Run"]
        MCP["Company Systems MCP (FastMCP / SSE)<br/>search_wiki · list_tickets · read_ticket ·<br/>get_calendar · read_repo_file · org_chart"]
    end

    GCS[("Cloud Storage<br/>scenario packs (YAML)")]
    SM[("Secret Manager<br/>config secrets")]
    MA{{"Model Armor<br/>prompt-injection / jailbreak"}}

    Student -->|chat| Coord
    Coord -->|transfer| PM & Client & SE & Gov
    PM & Client & SE & Gov -.->|defer| Coord
    Coord -->|submit_spec, then transfer| Coach

    PM & Client & SE & Gov -->|MCPToolset SSE| MCP
    Guards -.->|attached to| PM & Client & SE & Gov
    Skills -.->|attached to| PM & Client & SE & Gov & Coach
    MA -.->|platform screen| AE

    MCP -->|reads active pack| GCS
    Coord -->|reads active pack| GCS
    AE -->|runtime secrets| SM
```

A PNG export for the Kaggle media gallery can be generated from the source in
[docs/architecture.mmd](docs/architecture.mmd) — see that file's header for the one-line command.

### GCP service map

| Component | Role | Google Cloud service |
| :--- | :--- | :--- |
| Multi-agent orchestration | ADK agent graph, lifecycle, tracing | **Vertex AI Agent Engine** |
| Company Systems MCP server | Wiki / tickets / calendar / repo / org-chart tools | **Cloud Run** |
| Scenario packs | YAML company/persona/requirement definitions | **Cloud Storage** |
| Session & trajectory | Conversation history the Coach scores | **Agent Engine sessions** |
| Guardrails | Prompt-injection / jailbreak screening | **Model Armor** |
| Secrets | Runtime config, no keys in code | **Secret Manager** |

---

## Which course concept each module demonstrates

| Course concept | Where it lives |
| :--- | :--- |
| **Multi-agent / ADK** | [agents/coordinator.py](agents/coordinator.py), [agents/stakeholders.py](agents/stakeholders.py) — root + sub-agent transfer, deferrals |
| **MCP server** | [company_mcp/server.py](company_mcp/server.py) — purpose-built FastMCP server on Cloud Run |
| **Agent Skills** | [skills/](skills) — `conduct_stakeholder_interview`, `score_spec` with progressive disclosure |
| **Evaluation** | [agents/coach.py](agents/coach.py), [evals/](evals) — trajectory scoring + calibrated bands |
| **Security** | [agents/security.py](agents/security.py), [agents/model_armor.py](agents/model_armor.py), [specs/security.md](specs/security.md) |
| **Deployability** | [deploy/deploy_agent.py](deploy/deploy_agent.py), [deploy/REPRODUCE.md](deploy/REPRODUCE.md) |
| **Spec-driven build** | [specs/SPEC.md](specs/SPEC.md), [specs/scenario_pack.schema.yaml](specs/scenario_pack.schema.yaml) |
| **Config over code** | [scenarios/](scenarios) — 3 packs, generic engine, [test_packs.py](test_packs.py) proves zero-code swap |

---

## Quickstart

### Local (no cloud needed for tests)
```bash
pip install -e .
pytest -q                 # 51 offline tests: MCP tools, context isolation, skills, coach, security, packs
python -m evals.run_eval  # writes evals/RESULTS.md (calibration + security regression)
```

Interactive local chat against the DE pack (needs a Gemini API key for AI Studio, or Vertex auth):
```bash
adk web agents
```

### Deploy to Google Cloud
Full, ordered standup (enable APIs → buckets + packs → MCP on Cloud Run → agent on Agent Engine
→ smoke test) is in **[deploy/REPRODUCE.md](deploy/REPRODUCE.md)**.

### Switch domains (configurability)
```bash
# point the runtime at a different pack — no code changes
export ACTIVE_SCENARIO_ID=ai_engineer   # or software_engineer, data_engineer
```

---

## Repository layout

| Path | Contents |
| :--- | :--- |
| `specs/` | Master spec, scenario-pack schema, security/JIT note |
| `scenarios/` | Scenario packs (YAML) — the only thing that changes per domain |
| `company_mcp/` | Company Systems MCP server + Dockerfile + tests |
| `agents/` | Coordinator, stakeholders, coach, tools, security, config, loader |
| `skills/` | Reusable Agent Skills (interview, scoring) |
| `evals/` | Trajectories, calibration bands, security tests, results |
| `deploy/` | Agent Engine + Cloud Run deploy scripts, REPRODUCE.md |
| `AGENTS.md` | Workspace rules of engagement |

See **[specs/kaggle_writeup.md](specs/kaggle_writeup.md)** for the full project write-up and
**[video_script.md](video_script.md)** for the demo script + shot list.
