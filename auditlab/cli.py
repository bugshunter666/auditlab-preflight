"""Command line entry point for the pre-flight build.

Exit codes, shared with the rest of the lab: 0 when the answer agrees with what
was asked, 1 when it differs, 2 when the tool could not run, 3 when the answer
is not a yes or a no and a person has to decide.

The four commands here read files and print answers; none of them talks to a
chain, a compiler or a network. The full lab adds custody, claims, callsim,
testgaps and the report generator.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__, duplicates, gate, scope, severity
from .documents import DocumentError
from .finding import load_finding
from .render import (
    render_duplicates,
    render_gate,
    render_scope_document,
    render_scope_verdict,
    render_severity,
)

EXIT_OK = 0
EXIT_DIFFERENCE = 1
EXIT_USAGE = 2
EXIT_INCOMPLETE = 3


def _scope(args: argparse.Namespace) -> int:
    document = scope.load(args.file)
    if args.check is None:
        if args.json:
            print(json.dumps(scope.summary(document), indent=2))
        else:
            render_scope_document(document)
        return EXIT_OK
    verdict = scope.check(document, args.check, args.chain)
    if args.json:
        print(json.dumps(verdict.as_dict(), indent=2))
    else:
        render_scope_verdict(verdict)
    if verdict.testable:
        return EXIT_OK
    return EXIT_DIFFERENCE if verdict.status == scope.OUT_OF_SCOPE else EXIT_INCOMPLETE


def _duplicates(args: argparse.Namespace) -> int:
    if args.finding:
        with open(args.finding, "r", encoding="utf-8") as handle:
            finding_text = handle.read()
    else:
        finding_text = args.text or ""
    if not finding_text.strip():
        raise DocumentError("give the finding as --finding FILE or --text")
    corpus = duplicates.load_corpus(args.corpus)
    matches = duplicates.find(finding_text, corpus, threshold=args.threshold, limit=args.limit)
    if args.json:
        print(json.dumps(
            {"documents": len(corpus), "threshold": args.threshold,
             "matches": [match.as_dict() for match in matches]},
            indent=2,
        ))
    else:
        render_duplicates(matches, len(corpus), args.threshold)
    return EXIT_OK


def _gate(args: argparse.Namespace) -> int:
    finding = load_finding(args.finding)
    report = gate.evaluate(finding.gate_answers, args.finding)
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        render_gate(report)
    return EXIT_OK if report.passed else EXIT_DIFFERENCE


def _severity(args: argparse.Namespace) -> int:
    table = severity.load(args.table)
    result = severity.compute(table, args.impact)
    if args.json:
        print(json.dumps(result.as_dict(), indent=2))
    else:
        render_severity(result, table)
    return EXIT_OK if result.decided else EXIT_INCOMPLETE


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="auditlab-preflight",
        description=(
            "The pre-flight half of auditlab, the contract review lab: is the target inside the "
            "program's published scope, has this been reported before, does the finding survive "
            "the five gate questions, and what does the program's own payout table pay for it."
        ),
        epilog=(
            "Exit codes: 0 agree, 1 difference, 2 could not run, 3 a person has to decide.\n"
            "Examples:\n"
            "  auditlab-preflight scope --file scope.json --check 0xabc --chain 1\n"
            "  auditlab-preflight duplicates --finding draft.md --corpus reports/\n"
            "  auditlab-preflight gate --finding finding.json\n"
            "  auditlab-preflight severity --table tiers.json --impact \"permanent freezing of user funds\"\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"auditlab {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scope_parser = subparsers.add_parser("scope", help="what a program says is testable")
    scope_parser.add_argument("--file", required=True, help="scope JSON file")
    scope_parser.add_argument("--check", help="address or domain to check against the scope")
    scope_parser.add_argument("--chain", type=int, help="chain id of the address being checked")
    scope_parser.add_argument("--json", action="store_true", help="machine readable output")
    scope_parser.set_defaults(handler=_scope)

    duplicates_parser = subparsers.add_parser("duplicates", help="search a local corpus for the same finding")
    duplicates_parser.add_argument("--finding", help="file holding the draft finding")
    duplicates_parser.add_argument("--text", help="the finding text, inline")
    duplicates_parser.add_argument("--corpus", required=True, help="directory of reports, notes or disclosures")
    duplicates_parser.add_argument("--threshold", type=float, default=0.2, help="minimum similarity (0 to 1)")
    duplicates_parser.add_argument("--limit", type=int, default=5, help="maximum matches")
    duplicates_parser.add_argument("--json", action="store_true", help="machine readable output")
    duplicates_parser.set_defaults(handler=_duplicates)

    gate_parser = subparsers.add_parser("gate", help="the five questions a finding must survive")
    gate_parser.add_argument("--finding", required=True, help="finding JSON file")
    gate_parser.add_argument("--json", action="store_true", help="machine readable output")
    gate_parser.set_defaults(handler=_gate)

    severity_parser = subparsers.add_parser("severity", help="the program's own payout table decides")
    severity_parser.add_argument("--table", required=True, help="impact table JSON file")
    severity_parser.add_argument("--impact", required=True, help="the finding's impact, in its own words")
    severity_parser.add_argument("--json", action="store_true", help="machine readable output")
    severity_parser.set_defaults(handler=_severity)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(arguments)
    try:
        return args.handler(args)
    except DocumentError as exc:
        print(f"auditlab: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except FileNotFoundError as exc:
        print(f"auditlab: {exc.filename or ''} {exc.strerror or 'not found'}".strip(), file=sys.stderr)
        return EXIT_USAGE
    except OSError as exc:
        print(f"auditlab: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except KeyboardInterrupt:
        print("auditlab: interrupted", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
