"""
This module implements the Company Systems MCP server for WorkplaceSim.

Design Intent: Provide a unified, non-hallucinated interface to mock company resources
(wiki, ticket tracker, calendar, repository, org chart) stored dynamically in GCP Cloud Storage,
allowing both students and simulated stakeholders to inspect ground truth information.
"""

import os
import yaml
from google.cloud import storage
from mcp.server.fastmcp import FastMCP

# Initialize the FastMCP server
# Bind to 0.0.0.0 and PORT env var for Cloud Run container hosting
port_env = int(os.environ.get("PORT", 8080))
mcp = FastMCP("Company Systems", host="0.0.0.0", port=port_env)

# Global cache for scenario data to avoid redundant storage downloads
_scenario_cache = None

def _load_scenario() -> dict:
    """
    Design Intent: Load and cache the active scenario data from Google Cloud Storage or fallback 
    to a local YAML file if the environment is not configured for GCP (e.g., during tests).
    """
    global _scenario_cache
    if _scenario_cache is not None:
        return _scenario_cache

    bucket_name = os.environ.get("SCENARIO_BUCKET")
    scenario_id = os.environ.get("ACTIVE_SCENARIO_ID")

    if not bucket_name or not scenario_id:
        # Fallback to local file for testing/local dev
        local_path = os.environ.get("LOCAL_SCENARIO_PATH", "scenarios/data_engineer.yaml")
        if os.path.exists(local_path):
            with open(local_path, "r") as f:
                _scenario_cache = yaml.safe_load(f)
                return _scenario_cache
        raise ValueError("SCENARIO_BUCKET and ACTIVE_SCENARIO_ID environment variables must be set.")

    storage_client = storage.Client()
    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(f"{scenario_id}.yaml")
    content = blob.download_as_text()
    _scenario_cache = yaml.safe_load(content)
    return _scenario_cache

def clear_cache():
    """
    Design Intent: Clear the cached scenario data to force reloading (primarily for tests).
    """
    global _scenario_cache
    _scenario_cache = None

@mcp.tool()
def search_wiki(query: str) -> str:
    """
    Design Intent: Provide a mechanism to query the internal company wiki for pages
    matching a case-insensitive substring query, serving as the official reference for rules and policies.
    """
    scenario = _load_scenario()
    wiki_pages = scenario.get("company_systems", {}).get("wiki_pages", [])
    
    matches = []
    query_lower = query.lower()
    for page in wiki_pages:
        if query_lower in page.get("title", "").lower() or query_lower in page.get("content", "").lower():
            matches.append(f"=== {page.get('title')} (ID: {page.get('id')}) ===\n{page.get('content')}")
            
    if not matches:
        return f"No wiki pages found matching query: '{query}'"
    return "\n\n".join(matches)

@mcp.tool()
def list_tickets(filter: str = "") -> str:
    """
    Design Intent: Allow listing mock issue tracker tickets, with optional filtering
    by status, title, or description to identify relevant user requests, bugs, and SLA details.
    """
    scenario = _load_scenario()
    tickets = scenario.get("company_systems", {}).get("tickets", [])
    
    results = []
    filter_lower = filter.lower() if filter else ""
    for t in tickets:
        status = t.get("status", "")
        title = t.get("title", "")
        desc = t.get("description", "")
        
        if not filter_lower or (filter_lower in status.lower() or filter_lower in title.lower() or filter_lower in desc.lower()):
            results.append(f"- ID: {t.get('id')} | Title: {title} | Status: {status}")
            
    if not results:
        return "No tickets found matching the specified filter." if filter else "No tickets available."
    return "\n".join(results)

@mcp.tool()
def read_ticket(id: str) -> str:
    """
    Design Intent: Retrieve the complete, detailed content of a specific ticket by its ID,
    enabling deep-dives into specific SLA, feature requests, or bug details.
    """
    scenario = _load_scenario()
    tickets = scenario.get("company_systems", {}).get("tickets", [])
    for t in tickets:
        if t.get("id") == id:
            return f"=== Ticket {id} ===\nTitle: {t.get('title')}\nStatus: {t.get('status')}\nDescription:\n{t.get('description')}"
    return f"Ticket with ID '{id}' not found."

@mcp.tool()
def get_calendar() -> str:
    """
    Design Intent: Expose the calendar meetings and syncs for the project team,
    allowing students and agents to reconstruct meeting notes, context, and timeline agreements.
    """
    scenario = _load_scenario()
    calendar = scenario.get("company_systems", {}).get("calendar", [])
    
    results = []
    for event in calendar:
        results.append(f"=== Event: {event.get('title')} (ID: {event.get('id')}) ===\nDate: {event.get('date')}\nDescription:\n{event.get('description')}")
        
    if not results:
        return "No calendar events scheduled."
    return "\n\n".join(results)

@mcp.tool()
def read_repo_file(path: str) -> str:
    """
    Design Intent: Provide read access to mock codebase files in the repository
    to verify existing code implementation, function signatures, and configuration settings.
    """
    scenario = _load_scenario()
    repo_files = scenario.get("company_systems", {}).get("repo_files", [])
    for f in repo_files:
        if f.get("path") == path:
            return f"=== File: {path} ===\n{f.get('content')}"
    return f"File '{path}' not found in the repository."

@mcp.tool()
def org_chart() -> str:
    """
    Design Intent: Expose reporting lines and hierarchy of company stakeholders,
    helping students understand who reports to whom and who holds final approval authority.
    """
    scenario = _load_scenario()
    org = scenario.get("company_systems", {}).get("org_chart", {})
    return org.get("description", "Org chart details not available.")

if __name__ == "__main__":
    # Run the server using SSE transport
    mcp.run(transport="sse")
