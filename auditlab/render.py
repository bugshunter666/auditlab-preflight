"""Text rendering for the pre-flight commands.

Every number here comes from a field on a dataclass. The full lab renders the
chain reports in this same module; this build carries the four pre-flight ones.
"""

from __future__ import annotations

from typing import Sequence

from . import __version__
from .duplicates import Match
from .gate import GateReport
from .scope import ScopeDocument, Verdict, summary as scope_summary
from .severity import Severity, TierTable


def _table(rows: Sequence[Sequence[str]], indent: str = "  ") -> str:
    widths = [max(len(str(row[column])) for row in rows) for column in range(len(rows[0]))]
    lines = []
    for row in rows:
        cells = [
            str(cell).ljust(widths[index]) if index < len(row) - 1 else str(cell)
            for index, cell in enumerate(row)
        ]
        lines.append(indent + "  ".join(cells).rstrip())
    return "\n".join(lines)

def render_scope_document(document: ScopeDocument) -> None:
    summary = scope_summary(document)
    print(f"auditlab {__version__}  scope")
    print(f"  program        {summary['program']}")
    if summary["platform"]:
        print(f"  platform       {summary['platform']}")
    if summary["source_url"]:
        print(f"  source         {summary['source_url']}")
    print(f"  checked        {summary['checked_at'] or 'not recorded'}")
    print(f"  assets         {summary['in_scope']} in scope, {summary['out_of_scope']} out")
    if summary["rules"]:
        print("")
        print("RULES")
        for rule in summary["rules"]:
            print(f"  - {rule}")
    print("")
    print("ASSETS")
    for asset in document.assets:
        label = asset.address or asset.domain or "?"
        chain = f" chain {asset.chain_id}" if asset.chain_id else ""
        print(f"  {'in ' if asset.in_scope else 'out'}  {asset.kind:<9}{label}{chain}")
        if asset.notes:
            print(f"        {asset.notes}")

def render_scope_verdict(verdict: Verdict) -> None:
    print(f"auditlab {__version__}  scope")
    print(f"  target         {verdict.target}")
    print(f"  status         {verdict.status}")
    print(f"  testable       {'yes' if verdict.testable else 'no'}")
    print(f"  reason         {verdict.reason}")

def render_duplicates(matches: Sequence[Match], documents_searched: int, threshold: float) -> None:
    print(f"auditlab {__version__}  duplicates")
    print(f"  corpus         {documents_searched} document(s)")
    print(f"  threshold      {threshold:.0%}")
    print(f"  matches        {len(matches)}")
    print("")
    if documents_searched < 5:
        print(f"  the corpus is thin ({documents_searched} document(s)): a miss here says very little")
        print("")
    if not matches:
        print("nothing in this corpus scored as similar; that is not a finding of novelty")
    for match in matches:
        print(f"  {match.score:.0%}  {match.source}")
        print(f"        {match.excerpt}")
    print("")
    print("  A corpus only holds what was put in it: this reduces the risk of a duplicate,")
    print("  it does not remove it.")

def render_gate(report: GateReport) -> None:
    print(f"auditlab {__version__}  gate")
    print("")
    for answer in report.answers:
        mark = "clear" if answer.passes else answer.verdict
        print(f"  {mark:<10} {answer.question}")
        if answer.evidence:
            print(f"             {answer.evidence}")
    print("")
    if report.passed:
        print("the finding may be written up")
    else:
        print(f"blocked: {', '.join(answer.key for answer in report.blocking)}")

def render_severity(severity: Severity, table: TierTable) -> None:
    print(f"auditlab {__version__}  severity")
    print(f"  program        {table.program}")
    if table.source_url:
        print(f"  table          {table.source_url}")
    print(f"  impact         {severity.impact}")
    print("")
    if not severity.decided or severity.tier is None:
        print("  the matcher found no match in the published wording.")
        print("  This is not a severity judgment: the program's table decides, and a wording it")
        print("  uses differently from the finding is the likeliest reason for the miss.")
        return
    amount = f"${severity.tier.amount:,.0f}" if severity.tier.amount is not None else "not stated"
    print(f"  tier           {severity.tier.name}")
    print(f"  amount         {amount}")
    print(f"  matched        \"{severity.matched_impact}\" ({severity.overlap:.0%} overlap)")
    if severity.alternatives:
        print(f"  also matches   {', '.join(severity.alternatives)}")
