"""
Deploy the WorkplaceSim root agent to Vertex AI Agent Engine.

Design Intent: One reproducible command that wraps the assembled `root_agent` in an
`AdkApp(enable_tracing=True)` and ships it to Agent Engine as a managed, traced endpoint.
Configuration that varies per environment (the Company Systems MCP URL, the scenario bucket,
the active scenario id, model overrides, the Model Armor template) is passed as `env_vars`;
actual secret *values* are never passed here -- the deployed agent fetches them at runtime
from Secret Manager via `agents.config.get_secret`, authenticating as its own service account.

Run on a machine with `gcloud` auth + `GOOGLE_CLOUD_PROJECT` set. See deploy/REPRODUCE.md.

Usage:
    python deploy/deploy_agent.py \
        --project YOUR_PROJECT --location us-central1 \
        --staging-bucket gs://YOUR_BUCKET \
        --mcp-url https://company-mcp-XXXX.us-central1.run.app \
        --scenario-bucket YOUR_SCENARIO_BUCKET --scenario-id data_engineer
"""

import argparse
import os


# Runtime dependencies installed into the Agent Engine container.
REQUIREMENTS = [
    "google-cloud-aiplatform[agent_engines,adk]",
    "google-adk>=1.0.0",
    "pyyaml>=6.0",
    "mcp>=1.0.0",
    "google-cloud-storage>=2.10.0",
    "google-cloud-secret-manager>=2.16.0",
]

# Local packages bundled with the deployment so the cloud runtime can import them.
EXTRA_PACKAGES = ["agents", "skills"]


def parse_args() -> argparse.Namespace:
    """Design Intent: Take every environment-specific value as an explicit, env-defaulted flag."""
    p = argparse.ArgumentParser(description="Deploy WorkplaceSim to Vertex AI Agent Engine.")
    p.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT"), required=False)
    p.add_argument("--location", default=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"))
    p.add_argument("--staging-bucket", default=os.environ.get("STAGING_BUCKET"), required=False)
    p.add_argument("--mcp-url", default=os.environ.get("MCP_SERVER_URL"), required=False)
    p.add_argument("--scenario-bucket", default=os.environ.get("SCENARIO_BUCKET"), required=False)
    p.add_argument("--scenario-id", default=os.environ.get("ACTIVE_SCENARIO_ID", "data_engineer"))
    p.add_argument("--model-armor-template", default=os.environ.get("MODEL_ARMOR_TEMPLATE"))
    p.add_argument("--display-name", default="WorkplaceSim")
    return p.parse_args()


def build_env_vars(args: argparse.Namespace) -> dict:
    """
    Design Intent: Assemble the NON-SECRET runtime configuration handed to the deployed agent.
    Only config lives here; secrets are resolved at runtime from Secret Manager.
    """
    env = {
        "MCP_SERVER_URL": args.mcp_url or "",
        "SCENARIO_BUCKET": args.scenario_bucket or "",
        "ACTIVE_SCENARIO_ID": args.scenario_id,
        "GOOGLE_CLOUD_LOCATION": args.location,
        "GOOGLE_GENAI_USE_VERTEXAI": "True",
    }
    if args.model_armor_template:
        env["MODEL_ARMOR_TEMPLATE"] = args.model_armor_template
    return {k: v for k, v in env.items() if v != ""}


def main() -> None:
    """Design Intent: Initialise Vertex, wrap root_agent in a traced AdkApp, and deploy it."""
    args = parse_args()
    if not args.project:
        raise SystemExit("Set --project or GOOGLE_CLOUD_PROJECT.")

    # Imported here so the module stays importable in a cloud-free dev/test environment.
    import vertexai
    from vertexai import agent_engines

    # Make the active-scenario config visible to the import below, so the root agent that gets
    # serialized is built against the intended pack.
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", args.project)
    for key, value in build_env_vars(args).items():
        os.environ.setdefault(key, value)

    from agents.agent import root_agent

    vertexai.init(project=args.project, location=args.location, staging_bucket=args.staging_bucket)

    app = agent_engines.AdkApp(agent=root_agent, enable_tracing=True)

    remote = agent_engines.create(
        app,
        display_name=args.display_name,
        requirements=REQUIREMENTS,
        extra_packages=EXTRA_PACKAGES,
        env_vars=build_env_vars(args),
    )

    print("Deployed WorkplaceSim to Agent Engine.")
    print(f"Resource name: {remote.resource_name}")
    print("Use this resource name in the smoke test (deploy/REPRODUCE.md, step 6).")


if __name__ == "__main__":
    main()
