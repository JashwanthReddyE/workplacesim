"""
WorkplaceSim Interactive Web UI Server.

Design Intent: Provides a premium, user-friendly frontend to interact with the WorkplaceSim
agents locally. It mounts static files, manages conversation runner states dynamically,
parses scenario YAML configurations directly to feed wiki/ticket databases in the UI,
and proxies chat generation events as Server-Sent Events (SSE) for real-time streaming.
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
from agents.agent import build_root_agent
import agents.config

app = FastAPI(title="WorkplaceSim Interactive UI")

# Mount Static Files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir)

app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Shared ADK Session and Runner State
session_service = InMemorySessionService()
current_root_agent = build_root_agent()
agent_runner = Runner(agent=current_root_agent, app_name="agents", session_service=session_service)
session_active_agents = {}  # session_id -> active_agent_id


def reload_active_agent():
    """Design Intent: Re-assemble the agent graph from the updated config environment."""
    global current_root_agent, agent_runner
    current_root_agent = build_root_agent()
    agent_runner = Runner(agent=current_root_agent, app_name="agents", session_service=session_service)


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
    
    # Pre-defined descriptive names for companies
    companies = {
        "data_engineer": "SecurePay Payments (FinTech)",
        "ai_engineer": "SupportBot AI (Enterprise SaaS)",
        "software_engineer": "DevFlow Corp (Developer Tools)"
    }
    
    for path in yaml_files:
        scen_id = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh)
                if data:
                    scenarios.append({
                        "id": scen_id,
                        "company": companies.get(scen_id, data.get("domain", "Internal Systems Corp")),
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
    
    companies = {
        "data_engineer": "SecurePay Payments (FinTech)",
        "ai_engineer": "SupportBot AI (Enterprise SaaS)",
        "software_engineer": "DevFlow Corp (Developer Tools)"
    }
    
    return {
        "id": scen_id,
        "company": companies.get(scen_id, pack.get("domain", "Internal Systems Corp")),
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
    """Design Intent: Switch the active scenario pack and reload the agent graph."""
    data = await request.json()
    scen_id = data.get("scenario_id")
    if not scen_id:
        return JSONResponse(status_code=400, content={"error": "Missing scenario_id"})
        
    scenarios_dir = os.path.join(os.path.dirname(__file__), "..", "scenarios")
    yaml_path = os.path.join(scenarios_dir, f"{scen_id}.yaml")
    if not os.path.exists(yaml_path):
        return JSONResponse(status_code=404, content={"error": f"Scenario pack {scen_id} not found."})
        
    # Programmatically update configuration variables
    agents.config.ACTIVE_SCENARIO_ID = scen_id
    agents.config.LOCAL_SCENARIO_PATH = yaml_path
    
    # Reload active agent graph and clear session tracking
    reload_active_agent()
    session_active_agents.clear()
    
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
    """Design Intent: Destroys the current conversation session state to start fresh."""
    data = await request.json()
    session_id = data.get("session_id")
    if session_id:
        try:
            await session_service.delete_session(app_name="agents", user_id="student", session_id=session_id)
            session_active_agents.pop(session_id, None)
        except Exception as e:
            print(f"Error resetting session {session_id}: {e}")
    return {"status": "reset"}


@app.post("/api/chat")
async def chat_endpoint(request: Request):
    """Design Intent: Handle incoming chat turn and stream back response chunks using Server-Sent Events (SSE)."""
    data = await request.json()
    message = data.get("message")
    session_id = data.get("session_id")
    recipient = data.get("recipient", "coordinator")
    
    if not message or not session_id:
        return JSONResponse(status_code=400, content={"error": "Missing message or session_id"})

    active_agent = session_active_agents.get(session_id, "coordinator")
    
    # Handle implicit routing if selected channel doesn't match current active sub-agent
    if recipient != active_agent:
        if recipient == "coordinator":
            message = f"Let's go back to the Coordinator. Here is my message: {message}"
        else:
            pack = agents.loader.load_active_pack()
            stakeholder = next((c for c in pack.get("cast", []) if c.get("id") == recipient), None)
            if stakeholder:
                name = stakeholder.get("name")
                message = f"Transfer to {name}. Here is my message: {message}"

    async def event_generator():
        user_msg = types.Content(role="user", parts=[types.Part.from_text(text=message)])
        try:
            # Ensure session is created
            try:
                await session_service.create_session(app_name="agents", user_id="student", session_id=session_id)
            except Exception:
                # Already exists
                pass

            # Pre-load author mapping from active pack
            pack = agents.loader.load_active_pack()
            name_to_id = {c.get("name"): c.get("id") for c in pack.get("cast", [])}
            name_to_id["Coordinator"] = "coordinator"
            name_to_id["coordinator"] = "coordinator"
            name_to_id["coach"] = "coach"
            for c in pack.get("cast", []):
                name_to_id[f"stakeholder_{c.get('id')}"] = c.get("id")

            async for event in agent_runner.run_async(user_id="student", session_id=session_id, new_message=user_msg):
                author = getattr(event, "author", "Agent")
                mapped_id = name_to_id.get(author, "coordinator")
                
                # Update session active agent
                session_active_agents[session_id] = mapped_id
                
                # Check for textual responses to stream
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            yield f"data: {json.dumps({'author': author, 'author_id': mapped_id, 'text': part.text})}\n\n"
                            
                await asyncio.sleep(0.01)
                
        except Exception as e:
            yield f"data: {json.dumps({'author': 'System', 'author_id': 'coordinator', 'text': f'An error occurred: {str(e)}'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.post("/api/submit-spec")
async def submit_spec(request: Request):
    """Design Intent: Submit the student spec, run the coach evaluation, and return the rubric score report."""
    data = await request.json()
    session_id = data.get("session_id")
    spec_content = data.get("spec_content")
    
    if not session_id or not spec_content:
        return JSONResponse(status_code=400, content={"error": "Missing session_id or spec_content"})
        
    try:
        # Submit the spec by invoking a chat turn that triggers the submit_spec tool
        submit_prompt = f"I want to submit my specification. Here is my requirements specification document:\n\n{spec_content}"
        user_msg = types.Content(role="user", parts=[types.Part.from_text(text=submit_prompt)])
        
        # Run to completion so the Coach agent executes
        async for event in agent_runner.run_async(user_id="student", session_id=session_id, new_message=user_msg):
            pass
            
        # Fetch the updated session state to retrieve the grade
        session = await session_service.get_session(app_name="agents", user_id="student", session_id=session_id)
        score_report = session.state.get("score_report")
        
        if score_report:
            # Handle Pydantic model serialization defensively
            if hasattr(score_report, "dict"):
                report_dict = score_report.dict()
            elif hasattr(score_report, "model_dump"):
                report_dict = score_report.model_dump()
            else:
                report_dict = score_report
            return JSONResponse(content=report_dict)
        else:
            return JSONResponse(
                status_code=500,
                content={"error": "Evaluation complete, but the coach failed to save a score report in session state."}
            )
            
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Evaluation error: {str(e)}"})


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"\n=======================================================")
    print(f"Starting WorkplaceSim Web UI Server on http://localhost:{port}")
    print(f"=======================================================\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
