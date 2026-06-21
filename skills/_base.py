"""
Minimal Agent Skill primitive with progressive disclosure.

Design Intent: An Agent Skill is a portable, procedural module -- lightweight metadata that
is always cheap to inspect, plus a heavier body that is only read when the skill is actually
triggered. This mirrors the Anthropic Agent Skills format (a `SKILL.md` with YAML
frontmatter) so the same skill folder is human-readable, judge-readable, and loadable by
code. Keeping the body out of memory until needed is the "progressive disclosure" the course
asks for: an agent advertises *that* it can interview or score without paying for the full
procedure text on every turn.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

_FRONTMATTER_DELIM = "---"


@dataclass(frozen=True)
class Skill:
    """
    Design Intent: A loaded skill's *metadata only*. The body stays on disk and is read on
    demand via `body()`, so holding a `Skill` is cheap regardless of how long its procedure is.
    """

    name: str
    description: str
    trigger: str
    path: Path

    @classmethod
    def from_dir(cls, directory: str | Path) -> "Skill":
        """
        Design Intent: Parse ONLY the YAML frontmatter of a skill's SKILL.md to build its
        metadata. The (potentially long) body is intentionally not loaded here.
        """
        skill_md = Path(directory) / "SKILL.md"
        front = _read_frontmatter(skill_md)
        return cls(
            name=front["name"],
            description=front["description"],
            trigger=front.get("trigger", ""),
            path=skill_md,
        )

    def body(self) -> str:
        """
        Design Intent: Lazily read and return the procedural body (everything after the
        frontmatter). This is the "load on trigger" half of progressive disclosure.
        """
        text = self.path.read_text(encoding="utf-8")
        return _strip_frontmatter(text).strip()


def _split_frontmatter(text: str) -> tuple[str, str]:
    """Design Intent: Split a SKILL.md into (frontmatter_yaml, body); tolerant of no frontmatter."""
    if text.lstrip().startswith(_FRONTMATTER_DELIM):
        # Drop the leading delimiter, then split on the closing one.
        after_open = text.split(_FRONTMATTER_DELIM, 2)
        if len(after_open) == 3:
            return after_open[1], after_open[2]
    return "", text


def _read_frontmatter(skill_md: Path) -> dict:
    fm, _ = _split_frontmatter(skill_md.read_text(encoding="utf-8"))
    data = yaml.safe_load(fm) or {}
    if "name" not in data or "description" not in data:
        raise ValueError(f"{skill_md} frontmatter must define 'name' and 'description'")
    return data


def _strip_frontmatter(text: str) -> str:
    _, body = _split_frontmatter(text)
    return body
