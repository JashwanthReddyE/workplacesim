"""
Central runtime configuration for the WorkplaceSim agent application.

Design Intent: Keep every environment-dependent value (model ids, the Company Systems
MCP URL, the active scenario location, the GCP project/region) in ONE place so the agent
logic stays generic and nothing about a specific company, model, or deployment leaks into
the agent modules. Per AGENTS.md, no secrets live here -- only the *names* of env vars and
Secret Manager keys are referenced; their values are resolved at runtime.

Model selection follows AGENTS.md: stakeholder agents run on Gemini 3 Flash and the
evaluator/coach runs on Gemini 3 Pro. We default to Google's "-latest" aliases
(``gemini-flash-latest`` / ``gemini-pro-latest``) which resolve to the newest available
Flash/Pro generation (Gemini 3 today, gracefully falling back to the latest GA model if a
preview id is pulled). Both are overridable via env var so a build can pin an exact id.
"""

import os

# --- Model configuration -----------------------------------------------------------------

# Stakeholder personas: fast, cheap, conversational -> Gemini 3 Flash (latest Flash alias).
STAKEHOLDER_MODEL = os.environ.get("STAKEHOLDER_MODEL", "gemini-flash-latest")

# Coordinator routing is lightweight -> reuse the Flash tier.
COORDINATOR_MODEL = os.environ.get("COORDINATOR_MODEL", "gemini-flash-latest")

# Evaluator/Coach: reasoning-heavy scoring -> Gemini 3 Pro (latest Pro alias).
EVALUATOR_MODEL = os.environ.get("EVALUATOR_MODEL", "gemini-pro-latest")


# --- Scenario pack location ----------------------------------------------------------------

# In production the active pack is read from Cloud Storage; locally we fall back to a file so
# `adk web` and the test-suite run with zero cloud dependencies.
SCENARIO_BUCKET = os.environ.get("SCENARIO_BUCKET")
ACTIVE_SCENARIO_ID = os.environ.get("ACTIVE_SCENARIO_ID")
LOCAL_SCENARIO_PATH = os.environ.get("LOCAL_SCENARIO_PATH", "scenarios/data_engineer.yaml")


# --- Company Systems MCP server -----------------------------------------------------------

# Base URL of the Company Systems MCP server (Cloud Run). The server speaks SSE, so the
# toolset connects to the "/sse" path. When unset (e.g. local agent-only tests) stakeholders
# are built without the MCP toolset so nothing tries to open a network connection.
MCP_SERVER_URL = os.environ.get("MCP_SERVER_URL")


def mcp_sse_url() -> str | None:
    """
    Design Intent: Normalise the configured MCP base URL to the SSE endpoint the FastMCP
    server actually serves on, so callers never have to remember to append '/sse'.
    """
    if not MCP_SERVER_URL:
        return None
    base = MCP_SERVER_URL.rstrip("/")
    return base if base.endswith("/sse") else f"{base}/sse"


# --- GCP context (used by deployment, not by agent logic) ---------------------------------

GOOGLE_CLOUD_PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT")
GOOGLE_CLOUD_LOCATION = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1")

# Model Armor template id for platform-level prompt-injection / jailbreak screening (optional).
MODEL_ARMOR_TEMPLATE = os.environ.get("MODEL_ARMOR_TEMPLATE")


def get_secret(secret_id: str, env_var: str | None = None, project: str | None = None) -> str | None:
    """
    Design Intent: Resolve a sensitive value WITHOUT ever hardcoding it (AGENTS.md rule #3).
    Resolution order: an explicit env var (handy for local dev / CI), then Google Cloud Secret
    Manager's latest version. The Secret Manager client is imported lazily so the offline
    test-suite and `adk web` loop don't require the dependency or any cloud credentials.

    Args:
        secret_id: The Secret Manager secret name.
        env_var:   Optional env var checked first; if set, its value wins.
        project:   GCP project id; defaults to GOOGLE_CLOUD_PROJECT.

    Returns:
        The secret string, or None if it cannot be resolved.
    """
    if env_var and os.environ.get(env_var):
        return os.environ[env_var]

    project = project or GOOGLE_CLOUD_PROJECT
    if not project:
        return None

    from google.cloud import secretmanager  # lazy: cloud-only dependency

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project}/secrets/{secret_id}/versions/latest"
    return client.access_secret_version(name=name).payload.data.decode("utf-8")
