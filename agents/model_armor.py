"""
Model Armor integration for WorkplaceSim (platform-level guardrail).

Design Intent: The in-app `security.py` callbacks are a deterministic, transparent first line
of defense. Model Armor is the second, platform-managed line: a Google Cloud service that
screens prompts and responses for prompt-injection, jailbreak, sensitive-data, and malicious-
URL signals using Google's continuously-updated detectors -- catching novel attacks our regex
list never anticipated. This module is the single integration seam.

Enforcement is configured against a Model Armor *template* (created once with `gcloud model-
armor templates create ...`, see deploy/REPRODUCE.md). The template id is passed to the runtime
via the MODEL_ARMOR_TEMPLATE env var. When unset, screening is a no-op so local development and
the offline test-suite need no cloud calls -- defense gracefully degrades to the app-layer
guards rather than failing closed.
"""

from __future__ import annotations

from agents import config


def is_enabled() -> bool:
    """Design Intent: Report whether a Model Armor template is configured for this deployment."""
    return bool(config.MODEL_ARMOR_TEMPLATE)


def sanitize_prompt(text: str) -> dict:
    """
    Design Intent: Screen a user prompt through Model Armor's sanitizeUserPrompt API when a
    template is configured. Returns a verdict dict {"blocked": bool, "reason": str}. The client
    is imported lazily (cloud-only) so importing this module never requires the dependency.
    """
    if not is_enabled():
        return {"blocked": False, "reason": "model-armor-disabled"}
    return _screen(text, user_prompt=True)


def sanitize_response(text: str) -> dict:
    """Design Intent: Screen a model response through Model Armor's sanitizeModelResponse API."""
    if not is_enabled():
        return {"blocked": False, "reason": "model-armor-disabled"}
    return _screen(text, user_prompt=False)


def _screen(text: str, user_prompt: bool) -> dict:
    """
    Design Intent: Call the Model Armor API for the configured template and reduce its
    multi-detector findings to a simple block/allow verdict the callbacks can act on.
    """
    from google.cloud import modelarmor_v1  # lazy: cloud-only dependency

    client = modelarmor_v1.ModelArmorClient()
    template = (
        f"projects/{config.GOOGLE_CLOUD_PROJECT}/locations/{config.GOOGLE_CLOUD_LOCATION}"
        f"/templates/{config.MODEL_ARMOR_TEMPLATE}"
    )
    data = modelarmor_v1.DataItem(text=text)
    if user_prompt:
        result = client.sanitize_user_prompt(name=template, user_prompt_data=data)
    else:
        result = client.sanitize_model_response(name=template, model_response_data=data)

    match = result.sanitization_result.filter_match_state
    blocked = match == modelarmor_v1.FilterMatchState.MATCH_FOUND
    return {"blocked": blocked, "reason": "model-armor-match" if blocked else "clean"}
