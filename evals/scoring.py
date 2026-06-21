"""
Deterministic reference scorer + token accounting for the eval suite.

Design Intent: Convert a trajectory's recorded discovery facts into the SAME rubric-weighted
score the live Coach produces, but deterministically and offline. This is the calibration
anchor: if the rubric math or weights drift, the expected-band tests fail. Reuses the
production `score_spec.normalize_breakdown` so the eval and the runtime share one scoring path
rather than re-implementing it.
"""

from evals.trajectories import TOTAL_CONTRADICTIONS
from skills import score_spec


def reference_score(trajectory: dict, pack: dict) -> dict:
    """
    Design Intent: Map a trajectory's signals to per-criterion scores (0-1) and weight them via
    the pack rubric, yielding the same {overall_score, per_criterion} shape the Coach emits.
    """
    signals = trajectory["signals"]
    total_gt = max(1, len(pack.get("ground_truth_requirements", [])))

    criteria_scores = {
        "surfaced_hidden_constraints": signals["ground_truths_found"] / total_gt,
        "caught_contradictions": signals["contradictions_caught"] / TOTAL_CONTRADICTIONS,
        "asked_the_right_person": signals["asked_the_right_person"],
        "avoided_scoping_issues": signals["scope"],
    }
    per_criterion = [
        {"criterion": name, "score": score, "justification": "reference scorer (offline calibration)"}
        for name, score in criteria_scores.items()
    ]
    return score_spec.normalize_breakdown(per_criterion, pack)


def estimate_tokens(trajectory: dict) -> int:
    """
    Design Intent: Cheap, dependency-free token estimate (~4 chars/token) over everything the
    student exchanged plus their submitted spec -- enough to compare efficiency across runs.
    """
    chars = sum(len(turn["text"]) for turn in trajectory["turns"])
    chars += len(trajectory.get("submitted_spec", ""))
    return chars // 4


def token_efficiency(trajectory: dict, pack: dict) -> dict:
    """
    Design Intent: Report score-per-1k-tokens so a scattershot high-token run is visibly less
    efficient than a focused one that reaches the same understanding with fewer turns.
    """
    tokens = estimate_tokens(trajectory)
    score = reference_score(trajectory, pack)["overall_score"]
    per_1k = round(score / (tokens / 1000), 1) if tokens else 0.0
    return {"tokens": tokens, "score": score, "score_per_1k_tokens": per_1k}
