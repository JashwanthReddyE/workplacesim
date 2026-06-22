"""
WorkplaceSim root-agent assembly -- the ADK entrypoint.

Design Intent: This module wires the whole runtime graph together from the active scenario
pack and exposes `root_agent`, the symbol `adk web`, the Agent Engine deployment, and the
test-suite all import. Everything here is generic: it reads the pack, builds one stakeholder
per cast member (each context-isolated), and puts them under the Coordinator. Swapping the
active pack rebuilds the entire cast with no code change.
"""

from google.adk.agents import LlmAgent

from agents import config
from agents.coach import create_coach
from agents.coordinator import create_coordinator
from agents.loader import cast_directory, load_active_pack
from agents.security import forbidden_snippets_for, input_guard, make_output_guard
from agents.stakeholders import create_stakeholder_agent
from agents.tools import submit_spec
from skills import conduct_stakeholder_interview


def build_stakeholders(pack: dict, mcp_url: str | None = None) -> list[LlmAgent]:
    """
    Design Intent: Build the full cast from the pack, resolving each member's deferral target
    to a public identity (name/title) so deferrals can be named without leaking knowledge. The
    generic `conduct_stakeholder_interview` skill plus the input/output security guards are
    attached to every stakeholder, so the behavioural contract and the anti-jailbreak defense
    are uniform regardless of domain.
    """
    interview_rules = conduct_stakeholder_interview.instructions()
    directory = cast_directory(pack)
    agents: list[LlmAgent] = []
    for member in pack.get("cast", []):
        defer_target = directory.get(member.get("defer_to"))
        agents.append(
            create_stakeholder_agent(
                member,
                interview_rules=interview_rules,
                defer_target=defer_target,
                mcp_sse_url=mcp_url,
                before_model_callback=input_guard,
                after_model_callback=make_output_guard(forbidden_snippets_for(member["id"], pack)),
            )
        )
    return agents


def build_root_agent() -> LlmAgent:
    """
    Design Intent: Construct the complete agent graph for the active scenario. Kept as a
    function (not just module-level code) so tests can build fresh graphs for different packs.
    """
    pack = load_active_pack()
    stakeholders = build_stakeholders(pack, mcp_url=config.mcp_sse_url())
    coach = create_coach(pack)
    return create_coordinator(
        pack,
        stakeholders,
        extra_sub_agents=(coach,),
        tools=(submit_spec,),
    )


def build_employee_agents(pack: dict, mcp_url: str | None = None) -> dict[str, LlmAgent]:
    """
    Design Intent: Return the cast as independently-addressable agents keyed by id -- the
    "employees" the student can DM directly, with NO Coordinator in the loop. The web UI gives
    each its own session so the student can hold parallel, isolated conversations with everyone
    at once (just like real workplace DMs), instead of one routed thread.
    """
    stakeholders = build_stakeholders(pack, mcp_url=mcp_url)
    return {member["id"]: agent for member, agent in zip(pack.get("cast", []), stakeholders)}


def build_coach_agent(pack: dict) -> LlmAgent:
    """
    Design Intent: Build the standalone Coach used by the direct-DM web UI, where the full
    trajectory is assembled from every employee conversation and handed to the Coach in one
    message (rather than read from a single shared session).
    """
    return create_coach(pack)


# ADK convention: deployment and `adk web` import `root_agent` from this module. The Coordinator
# is retained as the single-root entrypoint required by Vertex AI Agent Engine; the web UI does
# NOT use it -- it talks to `build_employee_agents()` directly for parallel per-employee chats.
root_agent = build_root_agent()
