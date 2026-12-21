"""The finding document: one candidate finding, with its gate answers.

A finding is a file the reviewer writes and keeps. This module only loads it;
the questions it has to answer are in ``gate``, and the document it becomes is
written by the full lab's report generator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from . import documents


class FindingError(documents.DocumentError):
    """The finding document is not usable."""


@dataclass
class Finding:
    id: str
    title: str
    summary: str
    impact: str
    asset: str
    chain_id: Optional[int] = None
    reproduction_command: Optional[str] = None
    notes: Optional[str] = None
    gate_answers: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "impact": self.impact,
            "asset": self.asset,
            "chain_id": self.chain_id,
            "reproduction_command": self.reproduction_command,
            "notes": self.notes,
        }


def load_finding(path: str) -> Finding:
    data = documents.load(path, "finding")
    where = path
    chain_id = data.get("chain_id")
    if chain_id is not None and not isinstance(chain_id, int):
        raise FindingError(f"{where}: \"chain_id\" must be an integer")
    return Finding(
        id=documents.text_field(data, "id", where),
        title=documents.text_field(data, "title", where),
        summary=documents.text_field(data, "summary", where),
        impact=documents.text_field(data, "impact", where),
        asset=documents.text_field(data, "asset", where),
        chain_id=chain_id,
        reproduction_command=documents.optional_text(data, "reproduction"),
        notes=documents.optional_text(data, "notes"),
        gate_answers=documents.object_field(data, "gate", where),
    )
