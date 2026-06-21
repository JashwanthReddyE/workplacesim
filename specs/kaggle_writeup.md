# WorkplaceSim — Practice the requirements conversation before your first job

**Track: Agents for Good.** Built entirely on Google Cloud with the Agent Development Kit (ADK),
a custom MCP server on Cloud Run, and Vertex AI Agent Engine.

> Screenshot needed: the Agent Engine session responding in the Antigravity browser — student
> greeted by the Coordinator with the project brief and the stakeholder roster.

## The problem

The skill that most separates a junior engineer from a senior one is almost never taught:
**gathering requirements from real people who disagree.** Students spend years solving problems
that arrive pre-specified — clean prompts, known inputs, a single correct answer. Then they start
their first job and discover the requirements don't exist yet. They're spread across a Product
Manager who only cares about the deadline, a client who cares about one number, a senior engineer
who knows why the obvious design will break, and a governance lead whose policy quietly forbids
the simplest approach. Half of it is undocumented; the other half is contradicted by a ticket
nobody read. Nobody hands you the spec. You have to *build* it by talking to people and
reconciling what they say.

There is no safe place to practice this. You can't rehearse stakeholder management against a
textbook, and you can't fake it with a single chatbot — because one prompt cannot genuinely *not
know* what another part of it knows. The conflict has to be real.

## Why agents — and why a multi-agent system specifically

A company **is** a multi-agent system: independent actors, each with partial information,
local incentives, and genuine disagreements. That structure is the whole point of the exercise,
and it maps one-to-one onto a multi-agent architecture.

WorkplaceSim makes each stakeholder a separate ADK `LlmAgent` whose instruction contains **only**
that person's private slice of the requirements and the one contradiction they carry. The PM's
agent does not know the client's SLA. The client's agent does not know the governance policy.
This isn't a stylistic choice — it's enforced by a test that asserts no stakeholder's prompt
contains another stakeholder's private knowledge, and that no single agent holds the full answer
key. A student therefore *cannot* shortcut the exercise by extracting everything from one
over-informed bot. They have to interview the cast, notice the conflict, and resolve it — exactly
the real skill.

A single-agent design literally cannot do this. The value is in the seams between agents.

## Architecture

See `docs/architecture.mmd` (rendered in the README). Five moving parts, each mapped to a Google
Cloud service:

- **Coordinator (root agent)** greets the student, shows the project brief, lists who they can
  talk to, and uses ADK sub-agent transfer to route them to a stakeholder. It holds *no*
  requirements knowledge, so it can never answer on a stakeholder's behalf. When a stakeholder
  defers ("that's a governance call — ask Elena"), control bounces back through the Coordinator to
  the right person.
- **Stakeholder agents** — one per cast member, each context-isolated. They run the
  `conduct_stakeholder_interview` Agent Skill: answer only what's asked, reveal a constraint only
  when the student probes the right area, never volunteer the answer key, stay in persona.
- **Company Systems MCP server** — a purpose-built FastMCP server on **Cloud Run** exposing
  `search_wiki`, `list_tickets`, `read_ticket`, `get_calendar`, `read_repo_file`, and
  `org_chart`. It is the non-hallucinated source of truth: the authoritative sub-300ms SLA lives
  in a ticket, while a *stale wiki page* contradicts the PM. Stakeholders cite it via ADK's
  `MCPToolset` (SSE) instead of hallucinating, and the student can query it directly to verify
  claims.
- **Coach / Evaluator (Gemini Pro)** reads the **full session trajectory** — every stakeholder
  turn and every Company Systems query — and scores the submitted spec against the scenario's
  weighted rubric, emitting a structured report with a 0–100 score, a per-criterion breakdown,
  and three concrete "what to do better next time" notes tied to what the student actually did.
- **Security layer** — an input guard (`before_model_callback`) deflects answer-key extraction
  attempts in character; an output guard (`after_model_callback`) blocks any reply that would leak
  another agent's slice; Model Armor adds platform-level prompt-injection screening; Secret
  Manager holds all config secrets (zero keys in the repo).

The decisive design decision: **content is configuration, logic is generic.** Every company,
persona, requirement, contradiction, document, and rubric lives in a YAML **scenario pack**
validated against a formal schema. The agent code never names a domain. Swapping the active pack
rebuilds the entire simulation — cast, conflicts, documents, and grading — with zero code changes.

## The build (spec-driven, in Antigravity)

The project was built spec-first. A workspace constitution (`AGENTS.md`) forbade writing code
before a matching `/specs` file existed and its Implementation Plan was approved — so every phase
started by reviewing a *plan artifact*, not a diff, catching wrong approaches before code was
written. The master spec (`specs/SPEC.md`) used Behavior-Driven Development with Given/When/Then
acceptance criteria for each capability; the scenario-pack schema (`specs/scenario_pack.schema.yaml`)
turned the data contract into something machine-checkable.

From there each phase produced a runnable, tested artifact: the MCP server (with pytest against
the hero pack), the multi-agent core (with the context-isolation test), the Agent Skills, the
Coach, the security harness (with five jailbreak attempts that must all be blocked), the Agent
Engine deployment, and the evaluation suite. Git was committed between phases so a misfiring agent
could always be rolled back. The whole thing stays runnable offline — 51 tests, no cloud required
— which made iteration fast and the configurability claim verifiable.

> Screenshot needed: an Antigravity Implementation Plan / Walkthrough artifact, as proof of the
> spec-driven flow.

## Evaluation results

Calibration is anchored by three scripted student trajectories for the data-engineering pack — a
thorough student, an average one, and a lazy one — scored by a deterministic reference scorer that
shares the exact weighting path used by the live Coach. The rubric cleanly separates them:

| Trajectory | Score | Expected band | Tokens | Score / 1k tokens |
| :--- | ---: | :---: | ---: | ---: |
| strong (interviews everyone, verifies the SLA ticket, finds DG-104, reconciles the conflict) | 100 | 85–100 | 332 | 301 |
| average (talks to PM + client, half-checks systems, misses governance) | 62 | 45–75 | 145 | 428 |
| lazy (only the PM, takes "latency is flexible" at face value) | 13 | 0–30 | 72 | 181 |

The thorough run earns more total score *and* more score-per-token than the lazy run; the terse
average run posts a high raw ratio while still being incomplete — which is exactly the nuance a
single number would hide. Alongside calibration, the eval run gates on the two security-critical
suites (context isolation + the five jailbreak blocks); both stay green. Results are written to
`evals/RESULTS.md`. The same trajectories feed the live Gemini Pro Coach when a cloud run is
available, so the offline anchor and the production scorer are comparable.

> Screenshot needed: `python -m evals.run_eval` output showing the calibration table and the
> regression PASS line.

## What I'd do next

- **Memory Bank across sessions.** Persist a learner profile so the Coach can track whether the
  student's routing and contradiction-catching improve over multiple scenarios.
- **A `/newpack` generator.** A guided workflow that authors a schema-conforming pack for any
  domain from a one-line brief, turning the configurability story into a live demo.
- **Branching stakeholders.** Let a stakeholder's stance shift based on what the student already
  agreed to elsewhere, modeling political dynamics, not just static knowledge.
- **Richer trajectory metrics.** Add interruption/over-asking penalties and a "did they verify
  before trusting" signal, so efficiency rewards judgment, not just brevity.

WorkplaceSim is, at heart, a flight simulator for the conversation every engineer has to have and
nobody gets to rehearse. The multi-agent structure isn't decoration — it's the only way to make
the disagreement real.
