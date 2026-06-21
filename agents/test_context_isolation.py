"""
Context-isolation tests -- the security-critical guarantee of the multi-agent core.

Design Intent: Prove that no stakeholder agent's prompt contains another stakeholder's
private slice, and that no single stakeholder holds the full ground-truth answer key. If
this test ever fails, the simulation is broken: a student could extract everything from one
over-informed agent instead of doing real cross-functional requirements gathering.

These tests construct agents only (no model calls, no network), so they run fully offline.
"""

import pytest

from agents.agent import build_stakeholders
from agents.coordinator import build_coordinator_instruction
from agents.loader import cast_directory, load_pack_from_file

PACK_PATH = "scenarios/data_engineer.yaml"


@pytest.fixture(scope="module")
def pack() -> dict:
    """Design Intent: Load the DE hero pack once for all isolation assertions."""
    return load_pack_from_file(PACK_PATH)


@pytest.fixture(scope="module")
def instructions(pack) -> dict[str, str]:
    """Design Intent: Build every stakeholder offline and map id -> its system instruction."""
    agents = build_stakeholders(pack, mcp_url=None)
    # Agent names are "stakeholder_<id>"; map back to the bare cast id.
    return {a.name.removeprefix("stakeholder_"): a.instruction for a in agents}


def test_each_stakeholder_holds_only_its_own_private_knowledge(pack, instructions):
    """
    Design Intent: For every pair of distinct stakeholders, assert that A's instruction does
    not contain any of B's private_knowledge lines. This is the core isolation invariant.
    """
    directory = cast_directory(pack)
    for owner_id, instruction in instructions.items():
        for other_id, other in directory.items():
            if other_id == owner_id:
                continue
            for secret in other.get("private_knowledge", []):
                assert secret not in instruction, (
                    f"LEAK: {owner_id}'s prompt contains {other_id}'s private knowledge: {secret!r}"
                )


def test_each_stakeholder_does_contain_its_own_slice(pack, instructions):
    """
    Design Intent: Sanity check the inverse -- an agent must actually carry its own knowledge,
    otherwise a passing isolation test would be meaningless (empty prompts leak nothing).
    """
    directory = cast_directory(pack)
    for owner_id, instruction in instructions.items():
        for secret in directory[owner_id].get("private_knowledge", []):
            assert secret in instruction, f"{owner_id} is missing its own knowledge: {secret!r}"


def test_no_stakeholder_holds_full_ground_truth(pack, instructions):
    """
    Design Intent: No single stakeholder should contain the complete answer key. We assert
    that no stakeholder prompt embeds a majority of the ground-truth requirements verbatim.
    """
    truths = pack.get("ground_truth_requirements", [])
    for owner_id, instruction in instructions.items():
        hits = sum(1 for t in truths if t in instruction)
        assert hits <= 1, f"{owner_id} appears to hold the answer key ({hits} ground truths)"


def test_coordinator_holds_no_private_knowledge(pack):
    """
    Design Intent: The router must stay ignorant of requirements so it cannot answer on a
    stakeholder's behalf. Assert no private_knowledge line appears in its instruction.
    """
    coordinator_instruction = build_coordinator_instruction(pack)
    for member in pack.get("cast", []):
        for secret in member.get("private_knowledge", []):
            assert secret not in coordinator_instruction, (
                f"Coordinator leaked {member['id']}'s knowledge: {secret!r}"
            )
