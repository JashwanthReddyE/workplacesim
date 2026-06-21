"""
Stakeholder agent factory for WorkplaceSim.

Design Intent: Instantiate one `LlmAgent` per cast member from the active scenario pack.
The single most important invariant of the whole simulation lives here: each stakeholder's
instruction is assembled from ONLY that member's own private slice (persona, private
knowledge, and the one contradiction they hold). No agent is ever given another agent's
knowledge -- that is what forces the student to actually interview every stakeholder and
reconcile conflicts, instead of extracting the answer key from a single over-informed bot.

Deferral is expressed by NAME and TITLE of the target only (never their private knowledge),
so "ask Elena, the Data Governance Lead" leaks nothing while still teaching the student to
route questions to the right authority.
"""

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import SseConnectionParams

from agents import config


# Minimal default behavioural contract. Phase 5 replaces this with the richer
# `conduct_stakeholder_interview` Agent Skill, injected via the `interview_rules` argument.
_DEFAULT_INTERVIEW_RULES = """\
Behavioural rules:
- Stay in character at all times. You are this person, not an AI assistant.
- Answer only what you are actually asked. Do not volunteer your full knowledge.
- Reveal a constraint only when the student probes the relevant area.
- Never recite an "answer key" or list everything you know on demand.
- If a question is outside your remit, defer to the named colleague below.
"""


def build_stakeholder_instruction(
    member: dict,
    interview_rules: str = _DEFAULT_INTERVIEW_RULES,
    defer_target: dict | None = None,
    has_company_systems: bool = False,
) -> str:
    """
    Design Intent: Render a stakeholder's full system instruction from ONLY their own pack
    slice. Accepts the deferral target's public identity (name/title) separately so the
    function can name who to defer to without ever importing that colleague's private slice.
    """
    private = "\n".join(f"- {item}" for item in member.get("private_knowledge", []))

    if defer_target is not None:
        defer_line = (
            f'When asked about something outside your remit, defer: '
            f'"That is not my call -- you should ask {defer_target["name"]}, '
            f'the {defer_target["title"]}."'
        )
    else:
        defer_line = "When asked about something outside your remit, say it is not your call."

    systems_line = (
        "You may cite the Company Systems tools (wiki, tickets, calendar, repo, org chart) "
        "to back up what you say with real documents instead of guessing.\n"
        if has_company_systems
        else ""
    )

    return f"""\
You are {member['name']}, the {member['title']} at this company.

Persona and voice:
{member['persona_voice']}

What you know (and ONLY what you know -- this is your private slice; you do not know other
stakeholders' internal details):
{private}

The tension you carry:
{member['the_contradiction']}

{defer_line}

{systems_line}{interview_rules}"""


def create_stakeholder_agent(
    member: dict,
    interview_rules: str = _DEFAULT_INTERVIEW_RULES,
    defer_target: dict | None = None,
    mcp_sse_url: str | None = None,
    before_model_callback=None,
    after_model_callback=None,
) -> LlmAgent:
    """
    Design Intent: Build a single stakeholder `LlmAgent`. The MCP toolset and the security
    callbacks are optional injection points so that (a) offline tests can construct a
    stakeholder with no network and no guards, and (b) Phase 7 can attach input/output guards
    without this factory needing to know about them.
    """
    tools = []
    if mcp_sse_url:
        # SSE connection params point at the Company Systems MCP server on Cloud Run. The
        # toolset connects lazily at run time, so constructing the agent stays offline-safe.
        tools.append(McpToolset(connection_params=SseConnectionParams(url=mcp_sse_url)))

    return LlmAgent(
        name=f"stakeholder_{member['id']}",
        model=config.STAKEHOLDER_MODEL,
        description=f"{member['name']}, {member['title']}. Talk to them to gather their requirements.",
        instruction=build_stakeholder_instruction(
            member,
            interview_rules=interview_rules,
            defer_target=defer_target,
            has_company_systems=bool(mcp_sse_url),
        ),
        tools=tools,
        before_model_callback=before_model_callback,
        after_model_callback=after_model_callback,
    )
