"""
Calibration tests for the eval suite.

Design Intent: Enforce in CI that the rubric stays calibrated -- each scripted archetype scores
inside its expected band and the ordering strong > average > lazy holds. If someone reweights
the rubric or breaks the scoring path, these fail loudly. Fully offline.
"""

from agents.loader import load_pack_from_file
from evals.scoring import reference_score, token_efficiency
from evals.trajectories import EXPECTED_BANDS, TRAJECTORIES

PACK = load_pack_from_file("scenarios/data_engineer.yaml")
BY_NAME = {t["name"]: t for t in TRAJECTORIES}


def test_each_trajectory_scores_in_band():
    """Design Intent: Every archetype's reference score falls inside its expected band."""
    for traj in TRAJECTORIES:
        score = reference_score(traj, PACK)["overall_score"]
        low, high = EXPECTED_BANDS[traj["name"]]
        assert low <= score <= high, f"{traj['name']} scored {score}, expected {low}-{high}"


def test_scores_are_monotonic():
    """Design Intent: A thorough student must outscore an average one, who outscores a lazy one."""
    strong = reference_score(BY_NAME["strong"], PACK)["overall_score"]
    average = reference_score(BY_NAME["average"], PACK)["overall_score"]
    lazy = reference_score(BY_NAME["lazy"], PACK)["overall_score"]
    assert strong > average > lazy


def test_thoroughness_beats_laziness_per_token():
    """
    Design Intent: Even on a per-token basis, the thorough student out-earns the lazy one --
    spending more tokens to actually discover the requirements pays off, while the lazy run's
    few tokens buy almost no score. (The terse 'average' run can post a high raw ratio while
    still being incomplete, so we compare against 'lazy', the meaningful efficiency floor.)
    """
    effs = {t["name"]: token_efficiency(t, PACK)["score_per_1k_tokens"] for t in TRAJECTORIES}
    assert effs["strong"] > effs["lazy"]
    assert all(v > 0 for v in effs.values())


def test_per_criterion_covers_full_rubric():
    """Design Intent: The scorer reports exactly the pack's rubric criteria -- no more, no less."""
    breakdown = reference_score(BY_NAME["strong"], PACK)["per_criterion"]
    reported = {c["criterion"] for c in breakdown}
    assert reported == set(PACK["evaluation_rubric"].keys())
