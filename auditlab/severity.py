"""severity: what the program's own payout table says this finding is worth.

Severity by taste is how a report gets downgraded. Programs publish impact
tiers and amounts; this reads that table and matches the finding's stated
impact to the tier whose wording it actually meets, then shows the row it used.
When nothing matches, it says so instead of picking the nearest tier, because
the program decides, not the tool.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import documents
from .duplicates import tokenise

MATCH_THRESHOLD = 0.6


class SeverityError(documents.DocumentError):
    """The impact table is not usable."""


@dataclass(frozen=True)
class Tier:
    name: str
    amount: Optional[float]
    impacts: tuple

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "amount_usd": self.amount, "impacts": list(self.impacts)}


@dataclass
class TierTable:
    program: str
    source_url: Optional[str]
    tiers: List[Tier] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "program": self.program,
            "source_url": self.source_url,
            "tiers": [tier.as_dict() for tier in self.tiers],
        }


@dataclass(frozen=True)
class Severity:
    impact: str
    tier: Optional[Tier]
    matched_impact: Optional[str]
    overlap: float
    alternatives: tuple = ()

    @property
    def decided(self) -> bool:
        return self.tier is not None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "impact": self.impact,
            "tier": self.tier.name if self.tier else None,
            "amount_usd": self.tier.amount if self.tier else None,
            "matched_impact": self.matched_impact,
            "overlap": round(self.overlap, 3),
            "alternatives": list(self.alternatives),
        }


def load(path: str) -> TierTable:
    data = documents.load(path, "impact table")
    where = path
    tiers: List[Tier] = []
    for index, item in enumerate(documents.list_field(data, "tiers", where), start=1):
        if not isinstance(item, dict):
            raise SeverityError(f"{where}: tier {index} is not an object")
        tier_where = f"{where}: tier {index}"
        name = documents.text_field(item, "name", tier_where)
        amount = item.get("amount_usd")
        if amount is not None and not isinstance(amount, (int, float)):
            raise SeverityError(f"{tier_where}: \"amount_usd\" must be a number")
        impacts = item.get("impacts")
        if not isinstance(impacts, list) or not all(isinstance(impact, str) for impact in impacts):
            raise SeverityError(f"{tier_where}: \"impacts\" must be a list of strings")
        tiers.append(Tier(name=name, amount=float(amount) if amount is not None else None,
                          impacts=tuple(impacts)))
    if not tiers:
        raise SeverityError(f"{where}: the table has no tiers")
    return TierTable(
        program=documents.optional_text(data, "program") or where,
        source_url=documents.optional_text(data, "source_url"),
        tiers=tiers,
    )


def _overlap(impact: str, wording: str) -> float:
    """How much of the published wording the finding's own words cover.

    Measured against the tier's wording rather than against both texts, because
    the finding is usually the longer sentence: "loss of funds held by the
    contract" should still meet a tier that says "direct loss of funds".
    """

    impact_tokens, wording_tokens = set(tokenise(impact)), set(tokenise(wording))
    if not impact_tokens or not wording_tokens:
        return 0.0
    return len(impact_tokens & wording_tokens) / len(wording_tokens)


def compute(table: TierTable, impact: str) -> Severity:
    best: Optional[tuple] = None
    for tier in table.tiers:
        for wording in tier.impacts:
            score = _overlap(impact, wording)
            if best is None or score > best[0]:
                best = (score, tier, wording)
    if best is None or best[0] < MATCH_THRESHOLD:
        return Severity(impact=impact, tier=None, matched_impact=None, overlap=best[0] if best else 0.0)
    score, tier, wording = best
    alternatives = tuple(
        other.name for other in table.tiers
        if other is not tier and any(_overlap(impact, w) >= MATCH_THRESHOLD for w in other.impacts)
    )
    return Severity(impact=impact, tier=tier, matched_impact=wording, overlap=score,
                    alternatives=alternatives)
