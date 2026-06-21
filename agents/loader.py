"""
Scenario pack loader for the WorkplaceSim agent runtime.

Design Intent: This is the single seam that makes the whole engine domain-agnostic. Agent
logic NEVER reads a YAML file or names a company directly -- it asks the loader for "the
active pack" and receives a validated dict. Swapping `data_engineer.yaml` for any other
schema-conforming pack changes the entire simulation with zero code changes, which is the
core configurability claim of the project.

The loader mirrors the Company Systems MCP server's loading strategy (Cloud Storage in
production, local file in dev/test) so both halves of the system read identical content.
"""

import os
import yaml

from agents import config


def load_active_pack() -> dict:
    """
    Design Intent: Resolve and return the active scenario pack as a dict, preferring Cloud
    Storage (SCENARIO_BUCKET + ACTIVE_SCENARIO_ID) and falling back to a local YAML file so
    local development and the offline test-suite need no GCP credentials.
    """
    if config.SCENARIO_BUCKET and config.ACTIVE_SCENARIO_ID:
        # Imported lazily: google-cloud-storage is only needed in the cloud path, so the
        # offline test-suite and `adk web` dev loop don't require it to be installed.
        from google.cloud import storage

        client = storage.Client()
        blob = client.bucket(config.SCENARIO_BUCKET).blob(f"{config.ACTIVE_SCENARIO_ID}.yaml")
        return yaml.safe_load(blob.download_as_text())

    return load_pack_from_file(config.LOCAL_SCENARIO_PATH)


def load_pack_from_file(path: str) -> dict:
    """
    Design Intent: Load a single scenario pack from a local path. Exposed separately so tests
    and the configurability checks can load any pack by name without touching env vars.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Scenario pack not found: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def cast_directory(pack: dict) -> dict[str, dict]:
    """
    Design Intent: Provide a fast id -> cast-member lookup. Used to render deferral targets
    ("ask Elena, the Data Governance Lead") by NAME and TITLE only -- never exposing the
    target's private knowledge, which is what keeps context isolation intact.
    """
    return {member["id"]: member for member in pack.get("cast", [])}
