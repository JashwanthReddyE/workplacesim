"""
Smoke test for a deployed WorkplaceSim Agent Engine endpoint.

Design Intent: Prove the deployed agent is live and reasoning -- create a session, send one
message, and print the streamed response. Run AFTER deploy_agent.py, on a cloud-authenticated
machine. This is the script whose output becomes the "Agent Engine session responding" evidence
in the write-up/video.

Usage:
    python deploy/smoke_test.py --resource-name projects/.../reasoningEngines/123 \
        --message "Hi, I'm the new data engineer. Who can I talk to?"
"""

import argparse
import os


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test a deployed WorkplaceSim agent.")
    parser.add_argument("--resource-name", required=True, help="Agent Engine reasoningEngines/... id")
    parser.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT"))
    parser.add_argument("--location", default=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"))
    parser.add_argument("--user-id", default="smoke-test-user")
    parser.add_argument(
        "--message",
        default="Hi, I'm the new data engineer. Show me the brief and who I can talk to.",
    )
    args = parser.parse_args()

    import vertexai
    from vertexai import agent_engines

    vertexai.init(project=args.project, location=args.location)
    remote = agent_engines.get(args.resource_name)

    session = remote.create_session(user_id=args.user_id)
    print(f"Created session: {session['id']}\nUser: {args.message}\n--- Agent ---")

    for event in remote.stream_query(
        user_id=args.user_id, session_id=session["id"], message=args.message
    ):
        for part in event.get("content", {}).get("parts", []):
            if "text" in part:
                print(part["text"], end="", flush=True)
    print("\n--- end ---")


if __name__ == "__main__":
    main()
