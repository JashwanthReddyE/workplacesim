"""
Skill registry.

Design Intent: One place to enumerate the available Agent Skills by their cheap metadata
(name/description/trigger) without loading any bodies. This is the index an orchestrator or a
judge can read to see "what procedures does this system carry?" while the heavy procedure text
stays on disk until a skill is actually triggered.
"""

from skills import conduct_stakeholder_interview, score_spec

# Metadata-only view of every registered skill. Bodies load lazily via each skill's body().
ALL = {
    conduct_stakeholder_interview.skill.name: conduct_stakeholder_interview.skill,
    score_spec.skill.name: score_spec.skill,
}


def list_skills() -> list[dict]:
    """Design Intent: Return lightweight metadata for every skill (no bodies loaded)."""
    return [{"name": s.name, "description": s.description, "trigger": s.trigger} for s in ALL.values()]


def get_skill(name: str):
    """Design Intent: Fetch a skill's metadata handle by name; call `.body()` to load its text."""
    return ALL[name]
