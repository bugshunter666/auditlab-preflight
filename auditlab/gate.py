"""gate: the five questions a finding has to survive before it becomes a report.

Every one of these has killed a finding of ours: it was the intended behaviour,
the harness was wrong, there was no path an attacker could take, it was out of
scope, or someone had already reported it. Answering them is cheap. Skipping
them costs a submission, and a submission is the thing a bounty hunter cannot
get back.

The report generator refuses to run while any question is unanswered, and a
``blocked`` answer is not a reason to write more carefully: it means the
finding does not go out.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import documents

CLEAR = "clear"
BLOCKED = "blocked"

QUESTIONS: tuple = (
    ("intended", "Is this the documented, intended behaviour of the contract?",
     "A documented design decision is not a vulnerability, however surprising it looks."),
    ("harness", "Could the harness, the fork or the test be wrong rather than the contract?",
     "Most first drafts fail here: the scenario sets up state the real chain never has."),
    ("exploitable", "Is there a path an attacker can take, with the preconditions stated?",
     "A finding needs a caller, a cost and a sequence, not a suspicion."),
    ("in_scope", "Is the affected asset inside the program's published scope?",
     "Out-of-scope submissions are rejected and repeated ones get accounts banned."),
    ("known", "Is it already known: a prior audit, a disclosure, an open issue?",
     "Duplicates are the most common rejection, and the cheapest to avoid."),
)

QUESTION_KEYS = tuple(key for key, _, _ in QUESTIONS)


class GateError(documents.DocumentError):
    """The gate answers are not usable."""


@dataclass(frozen=True)
class Answer:
    key: str
    question: str
    verdict: str
    evidence: Optional[str]
    rationale: str

    @property
    def passes(self) -> bool:
        return self.verdict == CLEAR and bool(self.evidence)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "question": self.question,
            "verdict": self.verdict,
            "evidence": self.evidence,
            "passes": self.passes,
        }


@dataclass
class GateReport:
    answers: List[Answer] = field(default_factory=list)

    @property
    def blocking(self) -> List[Answer]:
        return [answer for answer in self.answers if not answer.passes]

    @property
    def passed(self) -> bool:
        return not self.blocking

    def as_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "blocking": [answer.key for answer in self.blocking],
            "answers": [answer.as_dict() for answer in self.answers],
        }


def evaluate(answers: Optional[Dict[str, Any]], where: str) -> GateReport:
    if not isinstance(answers, dict):
        raise GateError(f"{where}: the finding needs a \"gate\" object with one answer per question")
    report = GateReport()
    for key, question, rationale in QUESTIONS:
        entry = answers.get(key)
        if entry is None:
            report.answers.append(
                Answer(key=key, question=question, verdict="unanswered", evidence=None,
                       rationale=rationale)
            )
            continue
        if not isinstance(entry, dict):
            raise GateError(f"{where}: gate answer \"{key}\" must be an object")
        verdict = str(entry.get("verdict", "")).strip().lower()
        if verdict not in (CLEAR, BLOCKED):
            raise GateError(f"{where}: gate answer \"{key}\" needs verdict \"{CLEAR}\" or \"{BLOCKED}\"")
        evidence = documents.optional_text(entry, "evidence")
        report.answers.append(
            Answer(key=key, question=question, verdict=verdict, evidence=evidence,
                   rationale=rationale)
        )
    unknown = set(answers) - set(QUESTION_KEYS)
    if unknown:
        raise GateError(
            f"{where}: unknown gate question(s) {', '.join(sorted(unknown))}; "
            f"the questions are {', '.join(QUESTION_KEYS)}"
        )
    return report
