"""
`conduct_stakeholder_interview` Agent Skill package.

Design Intent: Expose the skill's metadata and a single `instructions()` accessor. This skill
is domain-agnostic by construction -- its body describes *how* to behave as any interviewee
(answer only what is asked, reveal on probe, never leak the answer key) and contains no
company, persona, or requirement specifics. Those come from the scenario pack at build time,
so the exact same skill governs a data-engineering PM and a healthcare compliance lead alike.
"""

from pathlib import Path

from skills._base import Skill

skill = Skill.from_dir(Path(__file__).parent)


def instructions() -> str:
    """
    Design Intent: Return the interview procedure body, loaded lazily on first call
    (progressive disclosure). The stakeholder factory injects this into each agent's
    instruction so every stakeholder shares one consistent, generic behavioural contract.
    """
    return skill.body()
