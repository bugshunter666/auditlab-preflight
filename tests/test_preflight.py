"""The four pre-flight commands: scope, duplicates, gate, severity.

These are the tests that ship with the pre-flight build. The full lab carries
the same ones plus the chain, bytecode, callsim and report tests.
"""

import json
import tempfile
import unittest
from pathlib import Path

from auditlab import documents, duplicates, gate, scope, severity
from auditlab.finding import load_finding


def write(directory: Path, name: str, payload) -> str:
    path = directory / name
    path.write_text(json.dumps(payload) if not isinstance(payload, str) else payload)
    return str(path)


class FindingTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())

    def test_a_finding_loads_its_gate_answers(self):
        path = write(self.directory, "finding.json", {
            "id": "F-1",
            "title": "The registrar can withdraw other accounts' ether",
            "summary": "withdraw sends ether to the caller without checking what it registered.",
            "impact": "direct loss of user funds",
            "asset": "0xAAA0000000000000000000000000000000000000",
            "chain_id": 1,
            "reproduction": "echo reproduced",
            "gate": {"intended": {"verdict": "clear", "evidence": "not documented"}},
        })
        finding = load_finding(path)
        self.assertEqual(finding.id, "F-1")
        self.assertEqual(finding.chain_id, 1)
        self.assertIn("intended", finding.gate_answers)

    def test_a_finding_missing_a_required_field_names_it(self):
        path = write(self.directory, "finding.json", {
            "id": "F-1", "title": "x", "summary": "y", "impact": "z",
        })
        with self.assertRaises(documents.DocumentError):
            load_finding(path)

    def test_a_chain_id_that_is_not_an_integer_is_refused(self):
        path = write(self.directory, "finding.json", {
            "id": "F-1", "title": "x", "summary": "y", "impact": "z",
            "asset": "0xabc", "chain_id": "1",
        })
        with self.assertRaises(documents.DocumentError):
            load_finding(path)


class ScopeTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.document = scope.load(write(self.directory, "scope.json", {
            "program": "Example",
            "assets": [
                {"kind": "contract", "chain_id": 1, "address": "0xAAA0000000000000000000000000000000000000",
                 "in_scope": True},
                {"kind": "contract", "chain_id": 1, "address": "0xBBB0000000000000000000000000000000000000",
                 "in_scope": False, "notes": "known issue, do not submit"},
                {"kind": "domain", "domain": "*.example.org", "in_scope": True},
            ],
            "rules": ["no automated scanning"],
        }))

    def test_an_in_scope_contract_is_testable(self):
        verdict = scope.check(self.document, "0xaaa0000000000000000000000000000000000000", 1)
        self.assertEqual(verdict.status, scope.IN_SCOPE)
        self.assertTrue(verdict.testable)

    def test_an_out_of_scope_contract_is_not(self):
        verdict = scope.check(self.document, "0xBBB0000000000000000000000000000000000000", 1)
        self.assertEqual(verdict.status, scope.OUT_OF_SCOPE)
        self.assertFalse(verdict.testable)
        self.assertIn("do not submit", verdict.reason)

    def test_an_address_on_another_chain_is_not_the_same_asset(self):
        verdict = scope.check(self.document, "0xAAA0000000000000000000000000000000000000", 10)
        self.assertEqual(verdict.status, scope.NOT_LISTED)

    def test_a_subdomain_is_covered_by_a_wildcard(self):
        verdict = scope.check(self.document, "app.example.org")
        self.assertEqual(verdict.status, scope.IN_SCOPE)

    def test_an_unrelated_domain_is_not_listed(self):
        verdict = scope.check(self.document, "example.net")
        self.assertEqual(verdict.status, scope.NOT_LISTED)

    def test_an_asset_without_its_key_field_is_refused(self):
        with self.assertRaises(documents.DocumentError):
            scope.load(write(self.directory, "bad.json", {
                "assets": [{"kind": "contract", "in_scope": True}]}))


class GateTest(unittest.TestCase):
    def answers(self, verdict="clear", evidence="checked the docs"):
        return {key: {"verdict": verdict, "evidence": evidence} for key in gate.QUESTION_KEYS}

    def test_every_question_answered_clear_passes(self):
        self.assertTrue(gate.evaluate(self.answers(), "finding.json").passed)

    def test_one_blocked_answer_blocks_the_finding(self):
        answers = self.answers()
        answers["intended"] = {"verdict": "blocked", "evidence": "the docs describe it"}
        report = gate.evaluate(answers, "finding.json")
        self.assertFalse(report.passed)
        self.assertEqual([answer.key for answer in report.blocking], ["intended"])

    def test_clear_without_evidence_does_not_pass(self):
        answers = self.answers()
        answers["exploitable"] = {"verdict": "clear", "evidence": ""}
        self.assertFalse(gate.evaluate(answers, "finding.json").passed)

    def test_a_missing_answer_is_reported_as_unanswered(self):
        answers = self.answers()
        del answers["known"]
        report = gate.evaluate(answers, "finding.json")
        self.assertFalse(report.passed)
        self.assertEqual(report.answers[-1].verdict, "unanswered")

    def test_an_unknown_question_is_refused(self):
        answers = self.answers()
        answers["vibes"] = {"verdict": "clear", "evidence": "x"}
        with self.assertRaises(documents.DocumentError):
            gate.evaluate(answers, "finding.json")

    def test_a_verdict_that_is_neither_word_is_refused(self):
        answers = self.answers()
        answers["known"] = {"verdict": "maybe", "evidence": "x"}
        with self.assertRaises(documents.DocumentError):
            gate.evaluate(answers, "finding.json")


class SeverityTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.table = severity.load(write(self.directory, "tiers.json", {
            "program": "Example",
            "source_url": "https://example.org/impacts",
            "tiers": [
                {"name": "Critical", "amount_usd": 50000,
                 "impacts": ["direct loss of funds", "permanent freezing of user funds"]},
                {"name": "High", "amount_usd": 10000,
                 "impacts": ["temporary freezing of funds"]},
            ],
        }))

    def test_a_matching_impact_gives_the_published_tier(self):
        result = severity.compute(self.table, "permanent freezing of user funds")
        self.assertTrue(result.decided)
        self.assertEqual(result.tier.name, "Critical")
        self.assertEqual(result.tier.amount, 50000)

    def test_an_unmatched_impact_is_not_guessed(self):
        result = severity.compute(self.table, "a gas optimisation nobody asked about")
        self.assertFalse(result.decided)

    def test_a_partial_wording_match_still_maps(self):
        result = severity.compute(self.table, "loss of funds held by the contract")
        self.assertTrue(result.decided)
        self.assertEqual(result.tier.name, "Critical")


class DuplicatesTest(unittest.TestCase):
    def setUp(self):
        self.documents = [
            duplicates.Document(
                "audit-2023.md",
                "The withdraw function updates the balance after the external call, which allows "
                "a reentrant call to drain the contract.",
            ),
            duplicates.Document(
                "notes.md",
                "The fee setter has no upper bound, so the owner can set a fee of one hundred percent.",
            ),
        ]

    def test_the_same_finding_matches_the_report_that_describes_it(self):
        matches = duplicates.find(
            "withdraw updates the balance after the external call, so a reentrant call drains it",
            self.documents,
        )
        self.assertTrue(matches)
        self.assertEqual(matches[0].source, "audit-2023.md")

    def test_an_unrelated_finding_does_not_match(self):
        matches = duplicates.find("the price oracle uses a stale timestamp", self.documents)
        self.assertEqual(matches, [])

    def test_an_empty_corpus_returns_nothing(self):
        self.assertEqual(duplicates.find("anything at all", []), [])

    def test_a_missing_corpus_directory_says_so(self):
        with self.assertRaises(FileNotFoundError):
            duplicates.load_corpus("/nonexistent/corpus")


if __name__ == "__main__":
    unittest.main()
