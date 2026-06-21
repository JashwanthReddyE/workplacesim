"""
Coordinator-level tools for WorkplaceSim.

Design Intent: Keep the student-facing actions (currently: submitting the requirements spec)
as small, single-purpose function tools with no domain knowledge. `submit_spec` is the bridge
between the open-ended interview phase and the deterministic scoring phase: it records the
student's deliverable into session state so the Coach can evaluate it against the full
trajectory, then signals the Coordinator to hand off.
"""

from google.adk.tools import ToolContext

# State key under which the student's submitted spec is recorded for the Coach to read.
SUBMITTED_SPEC_KEY = "submitted_spec"


def submit_spec(spec_text: str, tool_context: ToolContext) -> dict:
    """Submit the student's finalized requirements specification for evaluation.

    Args:
        spec_text: The full text of the requirements specification the student has written.

    Returns:
        A dict confirming receipt and instructing handoff to the Coach for scoring.
    """
    tool_context.state[SUBMITTED_SPEC_KEY] = spec_text
    return {
        "status": "submitted",
        "characters_received": len(spec_text),
        "next_step": "Transfer to the `coach` agent to score this submission against the rubric.",
    }
