"""
Coach / Evaluator agent for WorkplaceSim.

Design Intent: Turn an open-ended conversation into a measurable learning signal. The Coach is
a Gemini Pro `LlmAgent` that runs the pack-agnostic `score_spec` skill. Because every prior
stakeholder turn and Company Systems query lives in the shared session history, the Coach sees
the student's FULL trajectory automatically when control transfers to it -- it scores not just
the final document but *how* the student arrived at it (who they asked, what they verified).

Output is a strict `ScoreReport` schema so the result is machine-checkable and eval-friendly.
Using `output_schema` makes the Coach terminal (no further transfer), which is exactly right:
scoring is the end of the session.
"""

from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent

from agents import config
from skills import score_spec


class CriterionScore(BaseModel):
    """A single rubric criterion's score, grounded in what the student actually did."""

    criterion: str = Field(description="The rubric criterion name, exactly as defined in the pack.")
    weight: float = Field(description="The criterion's weight from the pack rubric.")
    score: float = Field(description="Score for this criterion from 0.0 to 1.0.")
    justification: str = Field(description="One-line reason grounded in the student's trajectory.")


class ScoreReport(BaseModel):
    """The Coach's full evaluation of a submitted spec."""

    overall_score: int = Field(description="Weighted overall score from 0 to 100.")
    summary: str = Field(description="2-3 sentence overall assessment of the submission.")
    per_criterion: list[CriterionScore] = Field(description="One entry per rubric criterion.")
    what_to_improve: list[str] = Field(
        description="Exactly three concrete next-time notes, each referencing what the student did."
    )


def create_coach(pack: dict) -> LlmAgent:
    """
    Design Intent: Build the Coach for the active pack. Its instruction is the generic scoring
    procedure fused with THIS pack's rubric and ground truth (via the score_spec skill), so the
    evaluator re-targets itself whenever the pack changes -- no per-domain code.
    """
    instruction = (
        score_spec.build_scoring_instruction(pack)
        + "\n\nThe student's full interview trajectory (every stakeholder they spoke with and every "
        "Company Systems lookup) and their submitted spec are provided to you in the message. Base "
        "your evaluation strictly on what that trajectory shows the student actually did -- not on "
        "what they could have asked -- then return the structured ScoreReport."
    )
    return LlmAgent(
        name="coach",
        model=config.EVALUATOR_MODEL,
        description="Scores the student's submitted requirements spec against the scenario rubric.",
        instruction=instruction,
        output_schema=ScoreReport,
        output_key="score_report",
    )
