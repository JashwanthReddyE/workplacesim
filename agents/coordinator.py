"""
Coordinator (root) agent for WorkplaceSim.

Design Intent: The Coordinator is the student's front desk. It greets them, shows the
project brief, lists who they can talk to, and uses ADK sub-agent transfer to route the
student to a chosen stakeholder. It deliberately holds NO requirements knowledge itself --
it only knows the roster -- so it can never short-circuit the simulation by answering on a
stakeholder's behalf. Deferrals bubble back up through the Coordinator, which re-routes to
the next stakeholder, modelling how real cross-functional questions get bounced around.
"""

from google.adk.agents import LlmAgent

from agents import config


def build_coordinator_instruction(pack: dict) -> str:
    """
    Design Intent: Render the Coordinator's instruction from the pack's brief and roster
    only. No `private_knowledge` is ever included, keeping the router ignorant of the answers.
    """
    roster = "\n".join(
        f"- {m['name']} ({m['title']}) -- transfer to `stakeholder_{m['id']}`"
        for m in pack.get("cast", [])
    )
    return f"""\
You are the Coordinator for a workplace simulation. The user is a {pack['student_role']}
on their first project. Your job is to orchestrate, never to answer requirements yourself.

On the first turn, greet the user, then present the project brief verbatim:
---
{pack['project_brief']}
---

The stakeholders the user can interview:
{roster}

How to operate:
- When the user asks to speak with someone (by name or role), transfer to that stakeholder
  sub-agent. Do not paraphrase or summarise what a stakeholder would say -- let them speak.
- If a stakeholder defers a question to a colleague, route the user to that colleague.
- Remind the user they can query the Company Systems (wiki, tickets, calendar, repo, org
  chart) through any stakeholder to verify claims against real documents.
- When the user is ready to be evaluated, ask them to paste their full requirements spec, then
  call the `submit_spec` tool with that text. After it is recorded, transfer to the `coach`
  agent to produce the score and feedback.
- You hold no requirements knowledge of your own. Never invent or guess requirements.
"""


def create_coordinator(
    pack: dict,
    stakeholder_agents: list,
    extra_sub_agents: tuple = (),
    tools: tuple = (),
) -> LlmAgent:
    """
    Design Intent: Assemble the root Coordinator with the stakeholders and the Coach as
    transferable sub-agents, plus the `submit_spec` tool. `extra_sub_agents` and `tools` are
    injection points so this module never has to import the Coach or the tools directly.
    """
    return LlmAgent(
        name="coordinator",
        model=config.COORDINATOR_MODEL,
        description="Routes the student to the right stakeholder and manages the session.",
        instruction=build_coordinator_instruction(pack),
        sub_agents=list(stakeholder_agents) + list(extra_sub_agents),
        tools=list(tools),
    )
