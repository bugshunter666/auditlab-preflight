"""duplicates: has this finding been reported before?

Most rejected bounty reports are duplicates. The reviewer's real question
before submitting is "does someone already know this", and the honest answer
is a search over what is available locally: prior audit reports, known-issue
lists, disclosures, write-ups.

The search is term frequency over the documents you give it. It ranks by
similarity and shows the passage that matched, so a person can judge. It does
not know about reports you did not give it, and it cannot read a private
program's issue tracker. It reduces the chance of submitting a duplicate; it
does not remove it, and the report says so in the same words.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence

READABLE = (".md", ".txt", ".json", ".rst")
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "not",
    "but", "can", "has", "have", "its", "into", "when", "which", "there", "then",
    "than", "them", "they", "will", "would", "could", "should", "any", "all", "out",
    "you", "your", "our", "their", "his", "her", "it", "is", "of", "to", "in", "on",
    "a", "an", "as", "at", "by", "be", "or", "if", "we", "do", "does", "so",
}


@dataclass(frozen=True)
class Document:
    name: str
    text: str


@dataclass(frozen=True)
class Match:
    source: str
    score: float
    excerpt: str

    def as_dict(self) -> Dict[str, object]:
        return {"source": self.source, "score": round(self.score, 3), "excerpt": self.excerpt}


def tokenise(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9_]+", text.lower())
    return [word for word in words if len(word) > 2 and word not in STOPWORDS]


def load_corpus(directory: str) -> List[Document]:
    root = Path(directory)
    if not root.is_dir():
        raise FileNotFoundError(f"no such corpus directory: {directory}")
    documents: List[Document] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in READABLE:
            documents.append(Document(name=str(path.relative_to(root)), text=path.read_text(errors="replace")))
    return documents


def _vectors(documents: Sequence[Document], query: str) -> tuple:
    corpus_tokens = [Counter(tokenise(document.text)) for document in documents]
    query_tokens = Counter(tokenise(query))
    total = len(documents)
    document_frequency: Counter = Counter()
    for counts in corpus_tokens:
        document_frequency.update(set(counts))
    vocabulary = set(query_tokens) | {token for counts in corpus_tokens for token in counts}

    def weight(token: str) -> float:
        return math.log((total + 1) / (document_frequency.get(token, 0) + 1)) + 1.0

    def vector(counts: Counter) -> Dict[str, float]:
        return {token: counts[token] * weight(token) for token in counts if token in vocabulary}

    return [vector(counts) for counts in corpus_tokens], vector(query_tokens)


def _cosine(left: Dict[str, float], right: Dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    shared = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in shared)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def _best_excerpt(text: str, query: str) -> str:
    paragraphs = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
    if not paragraphs:
        return ""
    query_tokens = set(tokenise(query))
    best = max(paragraphs, key=lambda block: len(query_tokens & set(tokenise(block))))
    return " ".join(best.split())[:400]


def find(finding: str, documents: Sequence[Document], threshold: float = 0.2,
         limit: int = 5) -> List[Match]:
    if not documents:
        return []
    document_vectors, query_vector = _vectors(documents, finding)
    scored = []
    for document, vector in zip(documents, document_vectors):
        score = _cosine(vector, query_vector)
        if score >= threshold:
            scored.append(Match(source=document.name, score=score,
                                excerpt=_best_excerpt(document.text, finding)))
    scored.sort(key=lambda match: match.score, reverse=True)
    return scored[:limit]
