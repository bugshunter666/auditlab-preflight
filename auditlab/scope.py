"""scope: what a program says is testable, before any work starts.

Bounty programs publish a scope: these contracts are in, these are out, these
rules apply. Getting it wrong is not a wasted afternoon, it is a rejected
submission or a ban. This keeps the program's own words in a local file and
answers one question about one target: in scope, out of scope, or not listed.

It reads a file and nothing else. It does not fetch a program's page, because
the pages that matter need a login, and a stale scope that looks authoritative
is worse than no tool at all. The file records where it came from and when it
was checked, and the tool prints that with every answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import documents

IN_SCOPE = "in scope"
OUT_OF_SCOPE = "out of scope"
NOT_LISTED = "not listed"


class ScopeError(documents.DocumentError):
    """The scope file is not usable."""


@dataclass(frozen=True)
class Asset:
    kind: str
    in_scope: bool
    chain_id: Optional[int] = None
    address: Optional[str] = None
    domain: Optional[str] = None
    notes: Optional[str] = None

    def describes(self, target: str, chain_id: Optional[int]) -> bool:
        if self.kind == "contract":
            if self.address is None or target.lower() != self.address.lower():
                return False
            if self.chain_id is None or chain_id is None:
                return True
            return self.chain_id == chain_id
        if self.kind == "domain":
            if self.domain is None:
                return False
            wanted = target.lower().lstrip(".")
            listed = self.domain.lower().lstrip("*.")
            return wanted == listed or wanted.endswith("." + listed)
        return False

    def as_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "in_scope": self.in_scope,
            "chain_id": self.chain_id,
            "address": self.address,
            "domain": self.domain,
            "notes": self.notes,
        }


@dataclass
class ScopeDocument:
    program: str
    platform: Optional[str]
    source_url: Optional[str]
    checked_at: Optional[str]
    assets: List[Asset] = field(default_factory=list)
    rules: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "program": self.program,
            "platform": self.platform,
            "source_url": self.source_url,
            "checked_at": self.checked_at,
            "assets": [asset.as_dict() for asset in self.assets],
            "rules": self.rules,
        }


@dataclass(frozen=True)
class Verdict:
    target: str
    status: str
    asset: Optional[Asset]
    reason: str

    @property
    def testable(self) -> bool:
        return self.status == IN_SCOPE

    def as_dict(self) -> Dict[str, Any]:
        return {
            "target": self.target,
            "status": self.status,
            "testable": self.testable,
            "reason": self.reason,
            "asset": self.asset.as_dict() if self.asset else None,
        }


def load(path: str) -> ScopeDocument:
    data = documents.load(path, "scope file")
    where = path
    assets: List[Asset] = []
    for index, item in enumerate(documents.list_field(data, "assets", where), start=1):
        if not isinstance(item, dict):
            raise ScopeError(f"{where}: asset {index} is not an object")
        asset_where = f"{where}: asset {index}"
        kind = documents.text_field(item, "kind", asset_where)
        if kind not in ("contract", "domain"):
            raise ScopeError(f"{asset_where}: \"kind\" must be contract or domain")
        in_scope = documents.boolean_field(item, "in_scope", asset_where)
        chain_id = item.get("chain_id")
        if chain_id is not None and not isinstance(chain_id, int):
            raise ScopeError(f"{asset_where}: \"chain_id\" must be an integer")
        address = documents.optional_text(item, "address")
        domain = documents.optional_text(item, "domain")
        if kind == "contract" and not address:
            raise ScopeError(f"{asset_where}: a contract asset needs \"address\"")
        if kind == "domain" and not domain:
            raise ScopeError(f"{asset_where}: a domain asset needs \"domain\"")
        assets.append(
            Asset(
                kind=kind,
                in_scope=in_scope,
                chain_id=chain_id,
                address=address,
                domain=domain,
                notes=documents.optional_text(item, "notes"),
            )
        )
    if not assets:
        raise ScopeError(f"{where}: the scope has no assets")
    return ScopeDocument(
        program=documents.optional_text(data, "program") or where,
        platform=documents.optional_text(data, "platform"),
        source_url=documents.optional_text(data, "source_url"),
        checked_at=documents.optional_text(data, "checked_at"),
        assets=assets,
        rules=[str(rule) for rule in documents.list_field(data, "rules", where)],
    )


def check(document: ScopeDocument, target: str, chain_id: Optional[int] = None) -> Verdict:
    matches = [asset for asset in document.assets if asset.describes(target, chain_id)]
    listed = [asset for asset in matches if asset.in_scope]
    if listed:
        asset = listed[0]
        reason = f"listed in scope for {document.program}"
        if asset.notes:
            reason += f" ({asset.notes})"
        return Verdict(target=target, status=IN_SCOPE, asset=asset, reason=reason)
    if matches:
        asset = matches[0]
        reason = f"listed as out of scope for {document.program}"
        if asset.notes:
            reason += f" ({asset.notes})"
        return Verdict(target=target, status=OUT_OF_SCOPE, asset=asset, reason=reason)
    return Verdict(
        target=target,
        status=NOT_LISTED,
        asset=None,
        reason=(
            "not in this scope file. Treat it as out of scope until the program says otherwise, "
            "and check the program's page for a list this file does not have"
        ),
    )


def summary(document: ScopeDocument) -> Dict[str, Any]:
    return {
        "program": document.program,
        "platform": document.platform,
        "source_url": document.source_url,
        "checked_at": document.checked_at,
        "in_scope": sum(1 for asset in document.assets if asset.in_scope),
        "out_of_scope": sum(1 for asset in document.assets if not asset.in_scope),
        "rules": document.rules,
    }
