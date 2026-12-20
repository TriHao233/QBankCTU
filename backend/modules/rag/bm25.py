"""Exact Robertson-Zaragoza Okapi BM25 lexical retriever for Vietnamese & English (Section 11.2).

Implements standard Okapi BM25 (Robertson & Zaragoza, 2009):
    score(D, Q) = sum_{q in Q} IDF(q) * (f(q, D) * (k1 + 1)) / (f(q, D) + k1 * (1 - b + b * |D| / avgdl))
    IDF(q) = ln((N - n(q) + 0.5) / (n(q) + 0.5) + 1)

Dual Vietnamese tokenization indexes BOTH Unicode NFC diacritic-preserving tokens and
accent-folded tokens (`đ -> d`), ensuring exact Vietnamese diacritic precision while still
matching unaccented or OCR-degraded queries. Never uses PostgreSQL `ts_rank`.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Any

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def fold_vietnamese(text: str) -> str:
    nfc = unicodedata.normalize("NFC", text or "").lower()
    nfc = nfc.replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", nfc)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def tokenize_multilingual(text: str, *, include_folded: bool = True) -> list[str]:
    """Tokenize Vietnamese/English/math text into NFC tokens + optional accent-folded aliases."""
    nfc = unicodedata.normalize("NFC", text or "").lower()
    exact_tokens = _TOKEN_RE.findall(nfc)
    if not include_folded:
        return exact_tokens
    tokens: list[str] = []
    for tok in exact_tokens:
        tokens.append(tok)
        folded = fold_vietnamese(tok)
        if folded:
            tokens.append(f"~{folded}")
    return tokens


@dataclass
class BM25Document:
    doc_id: str
    text: str
    metadata: dict[str, Any]
    term_freqs: Counter[str]
    length: int


class OkapiBM25Index:
    """In-memory exact Okapi BM25 index with scope/metadata filtering."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = float(k1)
        self.b = float(b)
        self._docs: dict[str, BM25Document] = {}
        self._df: Counter[str] = Counter()
        self._total_len: int = 0

    @property
    def doc_count(self) -> int:
        return len(self._docs)

    @property
    def avgdl(self) -> float:
        return (self._total_len / len(self._docs)) if self._docs else 0.0

    def add_documents(self, items: list[tuple[str, str, dict[str, Any]]]) -> None:
        for doc_id, text, metadata in items:
            if doc_id in self._docs:
                self._remove(doc_id)
            tokens = tokenize_multilingual(text)
            tf = Counter(tokens)
            doc = BM25Document(
                doc_id=doc_id,
                text=text,
                metadata=dict(metadata or {}),
                term_freqs=tf,
                length=len(tokens),
            )
            self._docs[doc_id] = doc
            self._total_len += doc.length
            for term in tf:
                self._df[term] += 1

    def _remove(self, doc_id: str) -> None:
        old = self._docs.pop(doc_id, None)
        if old is None:
            return
        self._total_len -= old.length
        for term in old.term_freqs:
            self._df[term] -= 1
            if self._df[term] <= 0:
                del self._df[term]

    def idf(self, term: str) -> float:
        n = len(self._docs)
        if n == 0:
            return 0.0
        df = self._df.get(term, 0)
        return math.log(((n - df + 0.5) / (df + 0.5)) + 1.0)

    def search(
        self,
        query: str,
        *,
        top_k: int = 20,
        allowed_doc_ids: set[str] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if not self._docs or not query.strip():
            return []
        q_tokens = tokenize_multilingual(query)
        if not q_tokens:
            return []

        avgdl = self.avgdl or 1.0
        scored: list[tuple[float, BM25Document]] = []
        for doc_id, doc in self._docs.items():
            if allowed_doc_ids is not None and doc_id not in allowed_doc_ids:
                continue
            if filters and not _matches_filters(doc.metadata, filters):
                continue

            score = 0.0
            dl = doc.length
            norm = self.k1 * (1.0 - self.b + self.b * (dl / avgdl))
            for term in q_tokens:
                tf = doc.term_freqs.get(term, 0)
                if tf <= 0:
                    continue
                # Folded alias terms (~token) contribute 0.5x weight so exact diacritics rank higher
                weight = 0.5 if term.startswith("~") else 1.0
                score += weight * self.idf(term) * ((tf * (self.k1 + 1.0)) / (tf + norm))
            if score > 0.0:
                scored.append((score, doc))

        scored.sort(key=lambda pair: (-pair[0], pair[1].doc_id))
        return [
            {
                "id": doc.doc_id,
                "content": doc.text,
                "score": round(score, 6),
                "metadata": dict(doc.metadata),
            }
            for score, doc in scored[:top_k]
        ]


def _matches_filters(metadata: dict[str, Any], filters: dict[str, Any]) -> bool:
    for key, expected in filters.items():
        if expected is None:
            continue
        actual = metadata.get(key)
        if isinstance(expected, (set, list, tuple)):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True
