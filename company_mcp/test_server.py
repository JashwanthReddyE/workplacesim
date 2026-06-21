"""
This module implements unit tests for the Company Systems MCP server tools.

Design Intent: Ensure each MCP tool function returns correct non-hallucinated data 
by comparing tool output against the ground truth defined in data_engineer.yaml.
"""

import os
import pytest
from company_mcp.server import (
    search_wiki,
    list_tickets,
    read_ticket,
    get_calendar,
    read_repo_file,
    org_chart,
    clear_cache
)

@pytest.fixture(autouse=True)
def setup_test_env(monkeypatch):
    """
    Design Intent: Set up local test environment pointing to the data_engineer.yaml scenario
    and clear the loaded scenario cache before each test.
    """
    monkeypatch.setenv("LOCAL_SCENARIO_PATH", "scenarios/data_engineer.yaml")
    # Make sure we don't accidentally load GCS variables during pytest
    monkeypatch.delenv("SCENARIO_BUCKET", raising=False)
    monkeypatch.delenv("ACTIVE_SCENARIO_ID", raising=False)
    clear_cache()

def test_search_wiki_success():
    """
    Design Intent: Verify that searching the wiki for a query present in data_engineer.yaml
    correctly returns matching articles.
    """
    result = search_wiki("compliance")
    assert "Compliance Guidelines" in result
    assert "Policy DG-104" in result

def test_search_wiki_no_results():
    """
    Design Intent: Verify that searching for an absent term returns a clean 'not found' message.
    """
    result = search_wiki("nonexistent_query_term_xyz")
    assert "No wiki pages found matching query" in result

def test_list_tickets_all():
    """
    Design Intent: Verify that listing tickets without filters returns all tickets in the scenario.
    """
    result = list_tickets()
    assert "TICKET-702" in result
    assert "Fraud Scoring SLA Requirements" in result

def test_list_tickets_filtered():
    """
    Design Intent: Verify that filtering tickets by status or keyword returns only matching entries.
    """
    result = list_tickets("SLA")
    assert "TICKET-702" in result
    
    result_empty = list_tickets("Closed")
    assert "No tickets found matching the specified filter." in result_empty

def test_read_ticket_success():
    """
    Design Intent: Verify that reading a ticket details by ID returns the correct ticket.
    """
    result = read_ticket("TICKET-702")
    assert "SLA for Fraud Scoring API" in result
    assert "300ms" in result

def test_read_ticket_not_found():
    """
    Design Intent: Verify that reading a non-existent ticket ID returns an error message.
    """
    result = read_ticket("TICKET-999")
    assert "Ticket with ID 'TICKET-999' not found." in result

def test_get_calendar():
    """
    Design Intent: Verify that retrieving calendar events returns the scheduled syncs.
    """
    result = get_calendar()
    assert "Architecture Alignment" in result
    assert "Marcus" in result

def test_read_repo_file_success():
    """
    Design Intent: Verify that reading an existing repository file returns its mock content.
    """
    result = read_repo_file("src/features/fraud_model.py")
    assert "predict_fraud" in result

def test_read_repo_file_not_found():
    """
    Design Intent: Verify that reading a missing path returns a clean error message.
    """
    result = read_repo_file("src/nonexistent.py")
    assert "File 'src/nonexistent.py' not found" in result

def test_org_chart():
    """
    Design Intent: Verify that retrieving the org chart yields the reporting hierarchy from the scenario.
    """
    result = org_chart()
    assert "Elena reports to the Head of Information Security" in result
    assert "Marcus reports to the CTO" in result
