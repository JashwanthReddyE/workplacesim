"""
Tests for the submission flow and Coach evaluator.

Design Intent: Verify the deterministic seams around the (LLM-driven) scoring step: the
submit_spec tool records the deliverable into state, the Coach is built for the active pack
with the right model and a strict output schema, and the assembled graph exposes both the
submission tool and the Coach. The actual LLM scoring is exercised in the eval suite where a
cloud-authenticated run is available; here we keep everything offline.
"""

from agents.agent import build_root_agent
from agents.coach import ScoreReport, create_coach
from agents.tools import SUBMITTED_SPEC_KEY, submit_spec
from agents.loader import load_pack_from_file
from agents import config

PACK = load_pack_from_file("scenarios/data_engineer.yaml")


class _DummyToolContext:
    """Design Intent: Minimal stand-in exposing the `.state` dict submit_spec writes to."""

    def __init__(self):
        self.state: dict = {}


def test_submit_spec_records_into_state():
    """Design Intent: submit_spec stores the spec under the agreed state key and confirms receipt."""
    ctx = _DummyToolContext()
    result = submit_spec(spec_text="My spec: sub-300ms SLA, 24h PII purge.", tool_context=ctx)
    assert ctx.state[SUBMITTED_SPEC_KEY].startswith("My spec")
    assert result["status"] == "submitted"
    assert result["characters_received"] > 0


def test_coach_built_for_pack():
    """Design Intent: The Coach uses the evaluator model, the strict schema, and the pack rubric."""
    coach = create_coach(PACK)
    assert coach.model == config.EVALUATOR_MODEL
    assert coach.output_schema is ScoreReport
    # The pack's rubric criteria must be present in the injected scoring instruction.
    for criterion in PACK["evaluation_rubric"]:
        assert criterion in coach.instruction


def test_score_report_schema_validates():
    """Design Intent: A well-formed report validates against the ScoreReport contract."""
    report = ScoreReport(
        overall_score=82,
        summary="Strong reconciliation of the latency/deadline conflict.",
        per_criterion=[
            {"criterion": "caught_contradictions", "weight": 0.35, "score": 0.9, "justification": "ok"},
        ],
        what_to_improve=["Ask Elena earlier", "Verify the SLA in TICKET-702", "Avoid over-scoping"],
    )
    assert report.overall_score == 82
    assert report.per_criterion[0].criterion == "caught_contradictions"


def test_root_agent_has_coach_and_submit_tool():
    """Design Intent: The assembled graph wires the Coach as a sub-agent and exposes submit_spec."""
    root = build_root_agent()
    sub_agent_names = {a.name for a in root.sub_agents}
    assert "coach" in sub_agent_names
    tool_names = {getattr(t, "__name__", getattr(t, "name", "")) for t in root.tools}
    assert "submit_spec" in tool_names
