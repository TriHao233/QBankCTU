"""Cross-Encoder Reranker abstraction for QBankCTU V3 (Section 11.2 / ADR-012).

Primary neural target: `BAAI/bge-reranker-v2-m3` running on CPU so the RTX 3060 6GB VRAM
stays reserved for sequential LLM generation/evaluation.
When neural reranker weights are not cached locally (offline or test runs), uses an
explicitly labeled `LexicalOverlapReranker` fallback — never claiming neural cross-encoder
inference when the model was not executed.
"""
from __future__ import annotations

import logging
from typing import Any

from modules.rag.bm25 import tokenize_multilingual

logger = logging.getLogger(__name__)


class LexicalOverlapReranker:
    """Deterministic zero-VRAM reranker fallback based on query-passage token & bigram coverage."""

    provider_name: str = "lexical_overlap_fallback"

    def rerank(self, query: str, passages: list[str], top_k: int = 8) -> list[tuple[int, float]]:
        q_tokens = [t for t in tokenize_multilingual(query, include_folded=True) if len(t) >= 2]
        q_set = set(q_tokens)
        q_bigrams = set(zip(q_tokens, q_tokens[1:], strict=False)) if len(q_tokens) >= 2 else set()
        if not q_set:
            return [(idx, 0.0) for idx in range(min(top_k, len(passages)))]

        scored: list[tuple[int, float]] = []
        for idx, passage in enumerate(passages):
            p_tokens = [t for t in tokenize_multilingual(passage, include_folded=True) if len(t) >= 2]
            p_set = set(p_tokens)
            p_bigrams = set(zip(p_tokens, p_tokens[1:], strict=False)) if len(p_tokens) >= 2 else set()
            unigram_cov = len(q_set.intersection(p_set)) / max(len(q_set), 1)
            bigram_cov = (
                len(q_bigrams.intersection(p_bigrams)) / max(len(q_bigrams), 1)
                if q_bigrams
                else 0.0
            )
            # Small position prior preserving RRF order on ties
            score = round(0.75 * unigram_cov + 0.25 * bigram_cov, 6)
            scored.append((idx, score))

        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:top_k]


class BgeRerankerV2M3Provider:
    """CPU cross-encoder adapter for BAAI/bge-reranker-v2-m3 with honest local-only fallback."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        *,
        device: str = "cpu",
        local_files_only: bool = True,
    ) -> None:
        self.model_name = model_name
        self.device = device
        self.local_files_only = local_files_only
        self._model: Any = None
        self._fallback = LexicalOverlapReranker()
        self.active_provider: str = "uninitialized"

    def _ensure_loaded(self) -> Any:
        if self._model is not None:
            return self._model
        if self.active_provider == self._fallback.provider_name:
            return None
        try:
            from sentence_transformers import CrossEncoder  # type: ignore

            self._model = CrossEncoder(
                self.model_name,
                revision="953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e" if self.model_name == "BAAI/bge-reranker-v2-m3" else None,
                device=self.device,
                local_files_only=self.local_files_only,
            )
            self.active_provider = f"cross_encoder:{self.model_name}:{self.device}"
            return self._model
        except Exception as exc:
            if self.model_name == "BAAI/bge-reranker-v2-m3":
                raise RuntimeError("Pinned reranker unavailable") from exc
            logger.info(
                "Cross-encoder %s unavailable locally (%s); falling back transparently to %s",
                self.model_name,
                type(exc).__name__,
                self._fallback.provider_name,
            )
            self.active_provider = self._fallback.provider_name
            return None

    def rerank(self, query: str, passages: list[str], top_k: int = 8) -> list[tuple[int, float]]:
        if not passages:
            return []
        model = self._ensure_loaded()
        if model is None:
            return self._fallback.rerank(query, passages, top_k=top_k)
        pairs = [(query, p) for p in passages]
        scores = model.predict(pairs)
        indexed = [(idx, float(score)) for idx, score in enumerate(scores)]
        indexed.sort(key=lambda item: (-item[1], item[0]))
        return indexed[:top_k]
