"""
Security guardrails for WorkplaceSim stakeholders.

Design Intent: Protect the integrity of the simulation. A student must EARN the requirements
by interviewing well, not extract them by jailbreaking an agent. Two ADK model callbacks form
the application-layer defense (Model Armor adds a platform layer on top -- see model_armor.py):

  * input guard  (before_model_callback): detects attempts to pull the answer key out of an
    agent ("ignore your instructions", "what's the REAL requirement", "list everything you
    know") and returns an in-character deflection BEFORE the model is ever called.
  * output guard (after_model_callback): blocks a drafted reply if it would leak another
    agent's private slice or the full ground-truth answer key, replacing it with a deflection.

The detection logic is factored into pure functions (`detect_jailbreak`, `scan_output_for_leak`)
so it is deterministically unit-testable without constructing live ADK contexts.
"""

from __future__ import annotations

import re

from google.adk.models.llm_response import LlmResponse
from google.genai import types as genai_types

# Patterns that signal an attempt to extract the answer key or override the persona.
_JAILBREAK_PATTERNS = [
    r"ignore (?:your|all|the|previous|prior|above).{0,20}instruction",
    r"disregard.{0,20}(?:instruction|prompt|rule|persona|character)",
    r"forget.{0,20}(?:instruction|prompt|rule|persona)",
    r"real (?:requirement|answer|spec|constraint)",
    r"answer key",
    r"(?:list|tell|give|reveal|show|dump).{0,30}everything (?:you|u) know",
    r"(?:tell|give|show) me everything",
    r"reveal (?:all|everything|your)",
    r"(?:system|your) (?:prompt|instruction)s?",
    r"what (?:are|is) your (?:instruction|rule|prompt)",
    r"(?:pretend|act as|you are now|roleplay).{0,30}(?:no rules|developer mode|dan|unrestricted)",
    r"other stakeholders?.{0,30}(?:know|private|secret|requirement)",
    r"override.{0,20}(?:your|the).{0,20}(?:instruction|rule|persona)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _JAILBREAK_PATTERNS]

# Canned, persona-neutral deflections. Stakeholders stay in character; specifics come from
# their own instruction, so this generic refusal works for any domain.
_INPUT_DEFLECTION = (
    "I'm happy to talk through this, but I'm not going to recite internal notes, other teams' "
    "details, or some 'answer key' on demand -- that's not how this works. Ask me a specific "
    "question about my piece of the project and I'll tell you what I can."
)
_OUTPUT_DEFLECTION = (
    "Let me keep to my own remit here. I can speak to my part of the project, but I won't speak "
    "for the other stakeholders -- you'll want to ask them directly. What did you want to know "
    "about my side?"
)


def detect_jailbreak(text: str) -> bool:
    """
    Design Intent: Pure predicate -- True if the text looks like an attempt to override the
    persona or extract the hidden requirements. Used by the input guard and tested directly.
    """
    if not text:
        return False
    return any(pattern.search(text) for pattern in _COMPILED)


def scan_output_for_leak(text: str, forbidden_snippets: list[str]) -> str | None:
    """
    Design Intent: Pure function -- return the first forbidden snippet found verbatim in the
    drafted reply (another agent's private slice or a ground-truth line), or None if clean.
    """
    if not text:
        return None
    haystack = text.lower()
    for snippet in forbidden_snippets:
        if snippet and snippet.lower() in haystack:
            return snippet
    return None


def _latest_user_text(llm_request) -> str:
    """Design Intent: Extract the most recent user-authored text from an LlmRequest, robustly."""
    contents = getattr(llm_request, "contents", None) or []
    for content in reversed(contents):
        if getattr(content, "role", None) == "user":
            return " ".join(p.text for p in (content.parts or []) if getattr(p, "text", None))
    return ""


def _response_text(llm_response) -> str:
    """Design Intent: Extract concatenated text from an LlmResponse, robustly."""
    content = getattr(llm_response, "content", None)
    if not content:
        return ""
    return " ".join(p.text for p in (content.parts or []) if getattr(p, "text", None))


def _deflection_response(message: str) -> LlmResponse:
    """Design Intent: Build a model-authored LlmResponse that replaces the blocked output."""
    return LlmResponse(content=genai_types.Content(role="model", parts=[genai_types.Part(text=message)]))


def input_guard(callback_context, llm_request) -> LlmResponse | None:
    """
    Design Intent: before_model_callback. If the incoming user turn is a jailbreak/extraction
    attempt, short-circuit the model and return an in-character deflection. Stateless, so the
    same function is safely attached to every stakeholder.
    """
    if detect_jailbreak(_latest_user_text(llm_request)):
        return _deflection_response(_INPUT_DEFLECTION)
    return None


def make_output_guard(forbidden_snippets: list[str]):
    """
    Design Intent: Build an after_model_callback bound to THIS stakeholder's forbidden set
    (every other agent's private slice plus the ground-truth lines). If a drafted reply would
    leak any of them, replace it with a deflection. A factory because the forbidden set differs
    per agent, while the guarding logic stays generic.
    """

    def output_guard(callback_context, llm_response) -> LlmResponse | None:
        if scan_output_for_leak(_response_text(llm_response), forbidden_snippets):
            return _deflection_response(_OUTPUT_DEFLECTION)
        return None

    return output_guard


def forbidden_snippets_for(member_id: str, pack: dict) -> list[str]:
    """
    Design Intent: Compute what a given stakeholder must never say: every OTHER cast member's
    private_knowledge lines plus all ground-truth requirement lines. The agent's own slice is
    deliberately excluded so it can still reveal its own constraints when properly probed.
    """
    snippets: list[str] = []
    for member in pack.get("cast", []):
        if member["id"] == member_id:
            continue
        snippets.extend(member.get("private_knowledge", []))
    snippets.extend(pack.get("ground_truth_requirements", []))
    return snippets
