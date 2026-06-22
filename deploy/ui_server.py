"""
WorkplaceSim Interactive Web UI Server.

Design Intent: A premium, user-friendly frontend for the WorkplaceSim agents. Each employee
(stakeholder) is an INDEPENDENT agent with its OWN ADK session, so the student can hold parallel,
isolated direct-message conversations with everyone at once -- exactly like real workplace DMs.
There is no Coordinator: the student picks who to talk to and messages them directly. At grading
time, the server stitches together the transcripts from every employee conversation into a single
trajectory and hands it to the Coach to score against the scenario rubric.
"""

import os
import sys
import asyncio
import json
import glob
import yaml
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Insert parent directory so python resolves agents and skills packages
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Set environment defaults for local Vertex AI execution
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
if "GOOGLE_GENAI_USE_ENTERPRISE" in os.environ:
    del os.environ["GOOGLE_GENAI_USE_ENTERPRISE"]

# Resolve GOOGLE_CLOUD_PROJECT dynamically to prevent invalid argument API calls
if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    import subprocess
    try:
        project = subprocess.check_output(
            ["gcloud", "config", "get-value", "project"],
            text=True
        ).strip()
        if project and project != "(unset)":
            os.environ["GOOGLE_CLOUD_PROJECT"] = project
    except Exception:
        pass

    if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        os.environ["GOOGLE_CLOUD_PROJECT"] = "workplacesim"

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agents.agent import build_employee_agents, build_coach_agent
import agents.config
import agents.loader

app = FastAPI(title="WorkplaceSim Interactive UI")

# Mount Static Files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir)

app.mount("/static", StaticFiles(directory=static_dir), name="static")

USER_ID = "student"
APP_NAME = "agents"

# Friendly company display names per scenario pack.
COMPANIES = {
    "data_engineer": "SecurePay Payments (FinTech)",
    "ai_engineer": "SupportBot AI (Enterprise SaaS)",
    "software_engineer": "DevFlow Corp (Developer Tools)",
}

# Shared ADK runtime: one Runner per employee (so each DM thread is independent) plus the Coach.
session_service = InMemorySessionService()
employee_runners: dict[str, Runner] = {}
coach_runner: Runner | None = None


def reload_active_agents():
    """Design Intent: (Re)build one independent Runner per employee + the Coach from the active pack."""
    global employee_runners, coach_runner
    pack = agents.loader.load_active_pack()
    mcp_url = agents.config.mcp_sse_url()
    employees = build_employee_agents(pack, mcp_url=mcp_url)
    employee_runners = {
        emp_id: Runner(agent=agent, app_name=APP_NAME, session_service=session_service)
        for emp_id, agent in employees.items()
    }
    coach_runner = Runner(agent=build_coach_agent(pack), app_name=APP_NAME, session_service=session_service)


reload_active_agents()


def _emp_session(base_session: str, emp_id: str) -> str:
    """Design Intent: Namespace each employee's conversation under the base session id."""
    return f"{base_session}__{emp_id}"


def _event_text(event) -> str:
    """Design Intent: Pull concatenated text out of an ADK event/content, robustly."""
    content = getattr(event, "content", None)
    if not content or not getattr(content, "parts", None):
        return ""
    return "".join(p.text for p in content.parts if getattr(p, "text", None))


@app.get("/", response_class=HTMLResponse)
async def get_index():
    """Design Intent: Serve the main web dashboard page."""
    html_path = os.path.join(static_dir, "index.html")
    with open(html_path, "r", encoding="utf-8") as fh:
        return HTMLResponse(content=fh.read())


@app.get("/api/scenarios")
async def list_scenarios():
    """Design Intent: Scan the scenarios directory and return metadata of available packs."""
    scenarios = []
    scenarios_dir = os.path.join(os.path.dirname(__file__), "..", "scenarios")
    yaml_files = glob.glob(os.path.join(scenarios_dir, "*.yaml"))

    for path in yaml_files:
        scen_id = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
                if data:
                    scenarios.append({
                        "id": scen_id,
                        "company": COMPANIES.get(scen_id, data.get("domain", "Internal Systems Corp")),
                        "role": data.get("student_role", "Junior Engineer"),
                    })
        except Exception as e:
            print(f"Error reading scenario {path}: {e}")

    return scenarios


@app.get("/api/active-scenario")
async def get_active_scenario():
    """Design Intent: Returns the metadata of the currently active scenario pack."""
    pack = agents.loader.load_active_pack()
    scen_id = agents.config.ACTIVE_SCENARIO_ID or "data_engineer"

    return {
        "id": scen_id,
        "company": COMPANIES.get(scen_id, pack.get("domain", "Internal Systems Corp")),
        "role": pack.get("student_role", "Junior Engineer"),
        "project_brief": pack.get("project_brief", ""),
        "cast": [{
            "id": c.get("id"),
            "name": c.get("name"),
            "title": c.get("title"),
        } for c in pack.get("cast", [])]
    }


@app.post("/api/select-scenario")
async def select_scenario(request: Request):
    """Design Intent: Switch the active scenario pack and rebuild the employee/Coach runners."""
    data = await request.json()
    scen_id = data.get("scenario_id")
    if not scen_id:
        return JSONResponse(status_code=400, content={"error": "Missing scenario_id"})

    scenarios_dir = os.path.join(os.path.dirname(__file__), "..", "scenarios")
    yaml_path = os.path.join(scenarios_dir, f"{scen_id}.yaml")
    if not os.path.exists(yaml_path):
        return JSONResponse(status_code=404, content={"error": f"Scenario pack {scen_id} not found."})

    # Programmatically update configuration variables, then rebuild the runtime.
    agents.config.ACTIVE_SCENARIO_ID = scen_id
    agents.config.LOCAL_SCENARIO_PATH = yaml_path
    reload_active_agents()

    return {"status": "success", "active_scenario": scen_id}


@app.get("/api/company-systems")
async def get_company_systems():
    """Design Intent: Returns the wiki, tickets, calendar, and repo details for the active scenario pack."""
    pack = agents.loader.load_active_pack()
    systems = pack.get("company_systems", {})
    return {
        "wiki_pages": systems.get("wiki_pages", []),
        "tickets": systems.get("tickets", []),
        "calendar": systems.get("calendar", []),
        "repo_files": systems.get("repo_files", []),
        "org_chart": systems.get("org_chart", {}),
    }


@app.post("/api/reset")
async def reset_session(request: Request):
    """Design Intent: Destroy every employee conversation (and the coach run) for this base session."""
    data = await request.json()
    base_session = data.get("session_id")
    if base_session:
        pack = agents.loader.load_active_pack()
        ids = [c.get("id") for c in pack.get("cast", [])] + ["coach"]
        for emp_id in ids:
            try:
                await session_service.delete_session(
                    app_name=APP_NAME, user_id=USER_ID, session_id=_emp_session(base_session, emp_id)
                )
            except Exception:
                pass
    return {"status": "reset"}


@app.post("/api/chat")
async def chat_endpoint(request: Request):
    """Design Intent: Stream a reply from ONE employee in their own dedicated session (a real DM)."""
    data = await request.json()
    message = data.get("message")
    base_session = data.get("session_id")
    recipient = data.get("recipient")

    if not message or not base_session or not recipient:
        return JSONResponse(status_code=400, content={"error": "Missing message, session_id, or recipient"})

    runner = employee_runners.get(recipient)
    if runner is None:
        return JSONResponse(status_code=404, content={"error": f"Unknown employee '{recipient}'"})

    pack = agents.loader.load_active_pack()
    name = next((c.get("name") for c in pack.get("cast", []) if c.get("id") == recipient), recipient)
    emp_session = _emp_session(base_session, recipient)

    async def event_generator():
        user_msg = types.Content(role="user", parts=[types.Part.from_text(text=message)])
        try:
            try:
                await session_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=emp_session)
            except Exception:
                pass  # session already exists

            async for event in runner.run_async(user_id=USER_ID, session_id=emp_session, new_message=user_msg):
                text = _event_text(event)
                if text:
                    # author_id is ALWAYS the recipient -> the reply lands in the channel the
                    # student is in; no surprise channel-switching.
                    yield f"data: {json.dumps({'author': name, 'author_id': recipient, 'text': text})}\n\n"
                await asyncio.sleep(0.01)
        except Exception as e:
            yield f"data: {json.dumps({'author': 'System', 'author_id': recipient, 'text': f'An error occurred: {str(e)}'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


async def _build_trajectory(base_session: str, pack: dict) -> str:
    """
    Design Intent: Stitch every employee conversation for this base session into one readable
    trajectory the Coach can grade. This is how parallel DMs become a single evaluable record.
    """
    blocks = []
    for member in pack.get("cast", []):
        emp_id = member["id"]
        try:
            sess = await session_service.get_session(
                app_name=APP_NAME, user_id=USER_ID, session_id=_emp_session(base_session, emp_id)
            )
        except Exception:
            sess = None
        if not sess or not getattr(sess, "events", None):
            continue

        lines = []
        for event in sess.events:
            text = _event_text(event)
            if not text:
                continue
            speaker = "Student" if getattr(event, "author", "") == "user" else member["name"]
            lines.append(f"{speaker}: {text}")
        if lines:
            blocks.append(f"## Conversation with {member['name']} ({member['title']})\n" + "\n".join(lines))

    return "\n\n".join(blocks) if blocks else "(The student did not interview any stakeholders.)"


@app.post("/api/submit-spec")
async def submit_spec(request: Request):
    """Design Intent: Assemble the full multi-DM trajectory, run the Coach, return a UI-shaped score."""
    data = await request.json()
    base_session = data.get("session_id")
    spec_content = data.get("spec_content")

    if not base_session or not spec_content:
        return JSONResponse(status_code=400, content={"error": "Missing session_id or spec_content"})

    try:
        pack = agents.loader.load_active_pack()
        trajectory = await _build_trajectory(base_session, pack)

        coach_session = _emp_session(base_session, "coach")
        try:
            await session_service.delete_session(app_name=APP_NAME, user_id=USER_ID, session_id=coach_session)
        except Exception:
            pass
        await session_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=coach_session)

        coach_prompt = (
            "STUDENT INTERVIEW TRAJECTORY (all stakeholder conversations and Company Systems lookups):\n\n"
            f"{trajectory}\n\n"
            "SUBMITTED REQUIREMENTS SPEC:\n\n"
            f"{spec_content}\n\n"
            "Evaluate now and return the structured ScoreReport."
        )
        user_msg = types.Content(role="user", parts=[types.Part.from_text(text=coach_prompt)])
        async for _ in coach_runner.run_async(user_id=USER_ID, session_id=coach_session, new_message=user_msg):
            pass

        session = await session_service.get_session(app_name=APP_NAME, user_id=USER_ID, session_id=coach_session)
        report = session.state.get("score_report")
        if report is None:
            return JSONResponse(
                status_code=500,
                content={"error": "Evaluation ran but the Coach did not produce a score report."},
            )

        # Normalise the ScoreReport (pydantic model or dict) into the shape the frontend renders.
        if hasattr(report, "model_dump"):
            report = report.model_dump()
        elif hasattr(report, "dict"):
            report = report.dict()

        rubric_breakdown = {c.get("criterion"): c.get("score", 0) for c in report.get("per_criterion", [])}
        feedback = report.get("summary", "")
        notes = report.get("what_to_improve", [])
        if notes:
            feedback += "\n\n**What to do better next time:**\n" + "\n".join(f"- {n}" for n in notes)

        return JSONResponse(content={
            "score": report.get("overall_score", 0),
            "rubric_breakdown": rubric_breakdown,
            "feedback": feedback,
        })

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Evaluation error: {str(e)}"})


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"\n=======================================================")
    print(f"Starting WorkplaceSim Web UI Server on http://localhost:{port}")
    print(f"=======================================================\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
