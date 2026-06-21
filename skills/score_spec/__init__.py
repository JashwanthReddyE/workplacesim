"""
`score_spec` Agent Skill package.

Design Intent: Provide the Coach's scoring procedure as a portable skill plus a pack-agnostic
helper that fuses the generic procedure with a *specific* scenario's rubric, ground truth, and
cast contradictions at runtime. The skill body never names a domain; everything concrete is
pulled from the pack, so the identical scoring logic grades a data-engineering spec and a
software-engineering spec without modification. A small normaliser keeps the LLM's structured
output well-formed and unit-testable.
"""

from pathlib import Path

from skills._base import Skill

skill = Skill.from_dir(Path(__file__).parent)


def instructions() -> str:
    """Design Intent: Return the generic scoring procedure body, loaded lazily on first call."""
    return skill.body()


def rubric_criteria(pack: dict) -> list[str]:
    """Design Intent: List the rubric criterion names defined by the active pack (pack-agnostic)."""
    return list(pack.get("evaluation_rubric", {}).keys())


def build_scoring_instruction(pack: dict) -> str:
    """
    Design Intent: Compose the Coach's full instruction by injecting THIS pack's rubric weights,
    ground-truth requirements, and the cast's planted contradictions into the generic procedure.
    No domain knowledge is hardcoded -- swap the pack and the evaluator re-targets itself.
    """
    rubric = pack.get("evaluation_rubric", {})
    rubric_block = "\n".join(f"- {name} (weight {weight})" for name, weight in rubric.items())

    truths = pack.get("ground_truth_requirements", [])
    truth_block = "\n".join(f"- {t}" for t in truths)

    contradictions = "\n".join(
        f"- {m['name']} ({m['title']}): {m['the_contradiction']}"
        for m in pack.get("cast", [])
        if m.get("the_contradiction")
    )

    return f"""\
{instructions()}

## This scenario's rubric (criteria and weights)
{rubric_block}

## This scenario's ground-truth requirements (the discovery targets)
{truth_block}

## The planted contradictions to check for
{contradictions}

Score against exactly the criteria above and report one `per_criterion` entry for each.
"""


def normalize_breakdown(per_criterion: list[dict], pack: dict) -> dict:
    """
    Design Intent: Validate and normalise the Coach's per-criterion output against the pack's
    rubric so a malformed or partial LLM response still yields a defensible weighted score.
    Returns the recomputed weighted total (0-100) plus the cleaned breakdown. Pure + testable.
    """
    rubric = pack.get("evaluation_rubric", {})
    by_name = {c.get("criterion"): c for c in per_criterion if c.get("criterion") in rubric}

    cleaned = []
    weighted = 0.0
    for name, weight in rubric.items():
        raw = by_name.get(name, {})
        score = max(0.0, min(1.0, float(raw.get("score", 0.0))))
        weighted += score * float(weight)
        cleaned.append(
            {
                "criterion": name,
                "weight": float(weight),
                "score": score,
                "justification": raw.get("justification", "(no justification provided)"),
            }
        )

    return {"overall_score": round(weighted * 100), "per_criterion": cleaned}
