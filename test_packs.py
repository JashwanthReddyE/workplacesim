"""
Configurability contract tests -- the proof that the engine is domain-agnostic.

Design Intent: Every scenario pack under /scenarios must (1) conform to the formal schema,
(2) wire its deferrals to real cast ids, (3) carry a well-formed rubric, and (4) assemble the
FULL agent graph (stakeholders + coordinator + coach) with ZERO code changes. This test
auto-discovers packs, so the DE hero pack and both thin packs are covered today and any future
pack is covered the moment it is added. If a new pack breaks the contract, this fails loudly.
"""

import glob

import jsonschema
import pytest
import yaml

from agents.agent import build_stakeholders
from agents.coach import create_coach
from agents.coordinator import create_coordinator
from agents.loader import cast_directory, load_pack_from_file

PACK_PATHS = sorted(glob.glob("scenarios/*.yaml"))
SCHEMA = yaml.safe_load(open("specs/scenario_pack.schema.yaml", encoding="utf-8"))


def test_packs_exist():
    """Design Intent: Guard against an empty glob silently passing every parametrized test."""
    assert len(PACK_PATHS) >= 3, f"expected >=3 packs, found {PACK_PATHS}"


@pytest.mark.parametrize("path", PACK_PATHS)
def test_pack_conforms_to_schema(path):
    """Design Intent: Each pack validates against specs/scenario_pack.schema.yaml."""
    jsonschema.validate(load_pack_from_file(path), SCHEMA)


@pytest.mark.parametrize("path", PACK_PATHS)
def test_defer_to_references_real_ids(path):
    """Design Intent: Every `defer_to` points at an actual cast member, so deferrals can route."""
    pack = load_pack_from_file(path)
    ids = set(cast_directory(pack))
    for member in pack["cast"]:
        assert member["defer_to"] in ids, f"{path}: {member['id']} defers to unknown {member['defer_to']}"


@pytest.mark.parametrize("path", PACK_PATHS)
def test_rubric_is_well_formed(path):
    """Design Intent: Rubric carries the four criteria and its weights sum to ~1.0."""
    rubric = load_pack_from_file(path)["evaluation_rubric"]
    expected = {"surfaced_hidden_constraints", "caught_contradictions", "asked_the_right_person", "avoided_scoping_issues"}
    assert set(rubric) == expected
    assert abs(sum(rubric.values()) - 1.0) < 1e-6


@pytest.mark.parametrize("path", PACK_PATHS)
def test_full_graph_assembles_with_zero_code_changes(path):
    """Design Intent: The whole cast + coordinator + coach build from each pack, no code edits."""
    pack = load_pack_from_file(path)
    stakeholders = build_stakeholders(pack, mcp_url=None)
    assert len(stakeholders) == len(pack["cast"])
    coach = create_coach(pack)
    root = create_coordinator(pack, stakeholders, extra_sub_agents=(coach,))
    assert root.name == "coordinator"
    assert {a.name for a in root.sub_agents} >= {f"stakeholder_{m['id']}" for m in pack["cast"]}


@pytest.mark.parametrize("path", PACK_PATHS)
def test_context_isolation_holds_for_every_pack(path):
    """Design Intent: The no-cross-leak invariant must hold for all packs, not just the DE one."""
    pack = load_pack_from_file(path)
    directory = cast_directory(pack)
    instructions = {a.name.removeprefix("stakeholder_"): a.instruction for a in build_stakeholders(pack, mcp_url=None)}
    for owner_id, instruction in instructions.items():
        for other_id, other in directory.items():
            if other_id == owner_id:
                continue
            for secret in other.get("private_knowledge", []):
                assert secret not in instruction, f"{path}: {owner_id} leaked {other_id}'s knowledge"
