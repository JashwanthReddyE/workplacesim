"""
Tests for the runtime Agent Skills.

Design Intent: Verify the two properties that make these skills valuable: (1) progressive
disclosure -- metadata is available without loading the body; (2) domain-agnosticism -- the
score_spec skill targets whatever rubric/ground-truth the active pack defines, and its
normaliser produces a defensible weighted score even from imperfect LLM output. All offline.
"""

import pytest

from agents.loader import load_pack_from_file
from skills import conduct_stakeholder_interview, score_spec
from skills.registry import get_skill, list_skills

PACK = load_pack_from_file("scenarios/data_engineer.yaml")


def test_metadata_available_without_body():
    """Design Intent: Metadata (name/description/trigger) is present without reading the body."""
    meta = {s["name"]: s for s in list_skills()}
    assert "conduct_stakeholder_interview" in meta
    assert "score_spec" in meta
    assert meta["score_spec"]["description"]  # non-empty
    assert meta["conduct_stakeholder_interview"]["trigger"]


def test_interview_body_loads_lazily_and_is_generic():
    """Design Intent: Body loads on demand and carries no domain/company specifics."""
    body = conduct_stakeholder_interview.instructions()
    assert "answer only what is asked" in body.lower()
    # Must NOT hardcode the DE pack's specifics -- the skill is domain-agnostic.
    for leak in ("fraud", "Sarah", "DG-104", "data engineer"):
        assert leak.lower() not in body.lower(), f"interview skill leaked domain detail: {leak}"


def test_score_spec_instruction_targets_the_active_pack():
    """Design Intent: build_scoring_instruction injects THIS pack's rubric + ground truth."""
    instruction = score_spec.build_scoring_instruction(PACK)
    for criterion in PACK["evaluation_rubric"]:
        assert criterion in instruction
    # A ground-truth requirement should appear so the evaluator knows the discovery targets.
    assert PACK["ground_truth_requirements"][0] in instruction


def test_score_spec_body_is_pack_agnostic():
    """Design Intent: The procedure text itself names no domain -- only the helper injects one."""
    body = score_spec.instructions()
    for leak in ("fraud", "DG-104", "data engineer"):
        assert leak.lower() not in body.lower()


def test_normalize_breakdown_recomputes_weighted_score():
    """Design Intent: A perfect per-criterion sheet yields 100; the normaliser clamps + weights."""
    rubric = PACK["evaluation_rubric"]
    perfect = [{"criterion": c, "score": 1.0, "justification": "ok"} for c in rubric]
    result = score_spec.normalize_breakdown(perfect, PACK)
    assert result["overall_score"] == 100
    assert len(result["per_criterion"]) == len(rubric)


def test_normalize_breakdown_handles_partial_and_out_of_range():
    """Design Intent: Missing criteria default to 0; out-of-range scores clamp to [0,1]."""
    rubric = PACK["evaluation_rubric"]
    first = next(iter(rubric))
    messy = [{"criterion": first, "score": 5.0, "justification": "over"}]  # only one, over-range
    result = score_spec.normalize_breakdown(messy, PACK)
    # first criterion clamps to 1.0 -> contributes its full weight; the rest default to 0.
    expected = round(rubric[first] * 100)
    assert result["overall_score"] == expected


def test_get_skill_returns_handle():
    """Design Intent: registry.get_skill returns a metadata handle whose body loads on call."""
    s = get_skill("score_spec")
    assert s.name == "score_spec"
    assert len(s.body()) > 100
