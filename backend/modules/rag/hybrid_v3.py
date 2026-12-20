"""Advanced Hybrid RAG Retriever for QBankCTU V3 (Sections 11.2 & 11.4).

Pipeline order:
1. Permission & Scope Filtering (fail-closed on document_version_id / subject_id / section_id).
2. Dense Vector Retrieval (pgvector / InMemoryVectorStore with BAAI/bge-m3 on CPU).
3. Exact Okapi BM25 Lexical Retrieval (Vietnamese NFC + accent-folded dual matching).
4. Reciprocal Rank Fusion: RRF(d) = sum_i 1 / (k + rank_i(d)), default k = 60 (Cormack et al., 2009).
   NEVER blends raw cosine similarity with uncalibrated BM25 weights.
5. Cross-Encoder Reranking (BAAI/bge-reranker-v2-m3 on CPU or explicitly logged lexical fallback).
6. Parent Context Expansion (hydrates surrounding parent section window without splitting formulas/tables).
7. Evidence Selection & Context Budget Validation.
8. Short prompt handles (E1, E2, E3) mapped strictly server-side to
   (document_version_id, block_id, chunk_id, source_span, exact_source_text, content_hash).
"""
from __future__ import annotations

import hashlib
import math
from time import perf_counter
from typing import Any, Literal

from pydantic import BaseModel, Field

from modules.rag.bm25 import OkapiBM25Index, tokenize_multilingual
from modules.rag.parent_child import (
    ChildChunk,
    ParentChildChunkSet,
    ParentChunk,
    estimate_token_count,
)
from modules.rag.pgvector_store import IndexedChunkRecord, InMemoryVectorStore
from modules.rag.reranker import BgeRerankerV2M3Provider, LexicalOverlapReranker

RetrievalMode = Literal[
    "dense_only",
    "bm25_only",
    "hybrid_rrf",
    "hybrid_rerank",
    "hierarchical_hybrid",
]


class RetrievalScope(BaseModel):
    """Server-enforced authorization & document version scope."""

    allowed_document_version_ids: list[str] = Field(min_length=1)
    subject_id: str | None = None
    allowed_section_ids: list[str] | None = None


class EvidenceReference(BaseModel):
    """Short handle (E1, E2, ...) mapped strictly server-side to verifiable source spans."""

    handle: str  # E1, E2, ...
    document_version_id: str
    block_id: str
    chunk_id: str
    parent_chunk_id: str | None = None
    source_span_ids: list[str] = Field(min_length=1)
    heading_path: list[str] = Field(default_factory=list)
    page_numbers: list[int] = Field(default_factory=list)
    exact_source_text: str
    parent_context_text: str | None = None
    content_hash: str
    retrieval_score: float = 0.0
    token_count: int = 0


class RetrievalResult(BaseModel):
    query: str
    mode: str
    evidences: list[EvidenceReference] = Field(default_factory=list)
    ranked_chunk_ids: list[str] = Field(default_factory=list)
    total_context_tokens: int = 0
    context_budget_tokens: int = 2400
    latency_ms: float = 0.0
    reranker_provider: str = "none"
    embedding_provider: str = "none"


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    *,
    k: int = 60,
) -> list[tuple[str, float]]:
    """Exact Reciprocal Rank Fusion (Cormack, Clarke & Buettcher, 2009):
        RRF(d) = sum_{i} 1 / (k + rank_i(d)), where rank_i(d) is 1-indexed.
    """
    if k <= 0:
        raise ValueError("RRF parameter k must be positive")
    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    order = 0
    for ranked in ranked_lists:
        for rank_idx, doc_id in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 / (k + rank_idx))
            if doc_id not in first_seen:
                first_seen[doc_id] = order
                order += 1
    return sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))


class HashDenseEmbeddingProvider:
    """Deterministic unit-norm dense vector projection (zero external weights) for fast CI/unit tests."""

    provider_name = "deterministic_hash_projection"

    def __init__(self, dim: int = 128) -> None:
        self.dim = dim

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dim
            tokens = tokenize_multilingual(text, include_folded=True)
            for tok in tokens:
                digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[bucket] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class BgeM3CPUProvider:
    """Real `BAAI/bge-m3` embedding provider forced onto CPU (reserving 6GB RTX 3060 VRAM for LLMs)."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        *,
        device: str = "cpu",
        local_files_only: bool = True,
    ) -> None:
        self.model_name = model_name
        self.device = device
        self.local_files_only = local_files_only
        self._model: Any = None
        self.provider_name = f"sentence_transformers:{model_name}:{device}"

    def _load(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._model = SentenceTransformer(
                self.model_name,
                revision="5617a9f61b028005a4858fdac845db406aefb181" if self.model_name == "BAAI/bge-m3" else None,
                device=self.device,
                local_files_only=self.local_files_only,
            )
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load()
        embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [row.tolist() for row in embeddings]


class HybridRAGRetriever:
    """V3 Hybrid RAG engine supporting dense-only, BM25-only, RRF, Rerank, and Parent Expansion."""

    def __init__(
        self,
        *,
        embedding_provider: Any | None = None,
        vector_store: Any | None = None,
        reranker: Any | None = None,
        rrf_k: int = 60,
    ) -> None:
        self.embedding_provider = embedding_provider or HashDenseEmbeddingProvider()
        self.vector_store = vector_store or InMemoryVectorStore()
        self.reranker = reranker or LexicalOverlapReranker()
        self.bm25 = OkapiBM25Index(k1=1.5, b=0.75)
        self.rrf_k = rrf_k
        self._children: dict[str, ChildChunk] = {}
        self._parents: dict[str, ParentChunk] = {}
        self._chunk_subject: dict[str, str | None] = {}

    def index_chunk_set(self, chunk_set: ParentChildChunkSet, *, subject_id: str | None = None) -> int:
        for parent in chunk_set.parents:
            self._parents[parent.parent_chunk_id] = parent
        if not chunk_set.children:
            return 0

        texts = [c.content for c in chunk_set.children]
        vectors = self.embedding_provider.embed_texts(texts)

        vec_payload: list[IndexedChunkRecord] = []
        bm25_payload: list[tuple[str, str, dict[str, Any]]] = []
        for child, vec in zip(chunk_set.children, vectors, strict=True):
            self._children[child.chunk_id] = child
            self._chunk_subject[child.chunk_id] = subject_id
            meta = {
                "document_id": child.document_id,
                "document_version_id": child.document_version_id,
                "section_id": child.section_id,
                "parent_chunk_id": child.parent_chunk_id,
                "subject_id": subject_id,
            }
            vec_payload.append(
                IndexedChunkRecord(
                    chunk_id=child.chunk_id,
                    document_id=child.document_id,
                    document_version_id=child.document_version_id,
                    index_version_id="v3-default",
                    subject_id=subject_id,
                    chunk_tier="CHILD",
                    parent_chunk_id=child.parent_chunk_id,
                    section_id=child.section_id,
                    heading_path=list(child.heading_path),
                    block_ids=list(child.block_ids),
                    source_span_ids=list(child.source_span_ids),
                    page_start=min(child.page_numbers) if child.page_numbers else None,
                    page_end=max(child.page_numbers) if child.page_numbers else None,
                    content=child.content,
                    content_hash=child.content_hash,
                    token_count=child.token_count,
                    embedding=vec,
                )
            )
            bm25_payload.append((child.chunk_id, child.content, meta))

        self.vector_store.upsert_chunks(vec_payload)
        self.bm25.add_documents(bm25_payload)
        return len(chunk_set.children)

    def _allowed_chunk_ids(self, scope: RetrievalScope) -> set[str]:
        allowed_vers = set(scope.allowed_document_version_ids)
        allowed_secs = set(scope.allowed_section_ids) if scope.allowed_section_ids else None
        result: set[str] = set()
        for cid, child in self._children.items():
            if child.document_version_id not in allowed_vers:
                continue
            if scope.subject_id is not None and self._chunk_subject.get(cid) != scope.subject_id:
                continue
            if allowed_secs is not None and child.section_id not in allowed_secs:
                continue
            result.add(cid)
        return result

    def retrieve(
        self,
        query: str,
        *,
        scope: RetrievalScope,
        mode: RetrievalMode = "hierarchical_hybrid",
        top_k: int = 6,
        candidate_k: int = 20,
        context_budget_tokens: int = 2400,
    ) -> RetrievalResult:
        started = perf_counter()
        allowed_ids = self._allowed_chunk_ids(scope)
        emb_name = getattr(self.embedding_provider, "provider_name", type(self.embedding_provider).__name__)
        if not allowed_ids or not query.strip():
            return RetrievalResult(
                query=query,
                mode=mode,
                evidences=[],
                ranked_chunk_ids=[],
                total_context_tokens=0,
                context_budget_tokens=context_budget_tokens,
                latency_ms=round((perf_counter() - started) * 1000.0, 3),
                reranker_provider="none",
                embedding_provider=emb_name,
            )

        # 1. Dense candidates (filtered strictly by scope)
        dense_ranked: list[str] = []
        dense_scores: dict[str, float] = {}
        if mode != "bm25_only":
            q_vec = self.embedding_provider.embed_texts([query])[0]
            all_dense_pairs: list[tuple[str, float]] = []
            for ver_id in scope.allowed_document_version_ids:
                hits = self.vector_store.dense_search(
                    query_vector=q_vec,
                    document_version_id=ver_id,
                    subject_id=scope.subject_id,
                    top_k=candidate_k,
                )
                for rec, sc in hits:
                    if rec.chunk_id in allowed_ids:
                        all_dense_pairs.append((rec.chunk_id, float(sc)))
            all_dense_pairs.sort(key=lambda item: (-item[1], item[0]))
            for hid, sc in all_dense_pairs[:candidate_k]:
                dense_ranked.append(hid)
                dense_scores[hid] = sc

        # 2. Exact Okapi BM25 candidates (filtered strictly by scope)
        bm25_ranked: list[str] = []
        bm25_scores: dict[str, float] = {}
        if mode != "dense_only":
            bm25_hits = self.bm25.search(query, top_k=candidate_k, allowed_doc_ids=allowed_ids)
            for hit in bm25_hits:
                hid = hit["id"]
                bm25_ranked.append(hid)
                bm25_scores[hid] = float(hit.get("score", 0.0))

        # 3. Fusion or single-channel ranking
        if mode == "dense_only":
            fused = [(cid, dense_scores.get(cid, 0.0)) for cid in dense_ranked]
        elif mode == "bm25_only":
            fused = [(cid, bm25_scores.get(cid, 0.0)) for cid in bm25_ranked]
        else:
            fused = reciprocal_rank_fusion([dense_ranked, bm25_ranked], k=self.rrf_k)

        candidate_ids = [cid for cid, _ in fused[:candidate_k]]
        score_lookup = dict(fused)

        # 4. Reranking (modes: hybrid_rerank, hierarchical_hybrid)
        reranker_used = "none"
        if mode in {"hybrid_rerank", "hierarchical_hybrid"} and candidate_ids:
            passages = [self._children[cid].content for cid in candidate_ids]
            reranked_pairs = self.reranker.rerank(query, passages, top_k=top_k)
            reranker_used = getattr(
                self.reranker,
                "active_provider",
                getattr(self.reranker, "provider_name", type(self.reranker).__name__),
            )
            selected_pairs = [(candidate_ids[idx], score) for idx, score in reranked_pairs]
        else:
            selected_pairs = [(cid, score_lookup.get(cid, 0.0)) for cid in candidate_ids[:top_k]]

        # 5. Parent Context Expansion & Context Budget Validation & Handle Mapping (E1..En)
        evidences: list[EvidenceReference] = []
        used_tokens = 0
        seen_parents: set[str] = set()
        expand_parent = mode == "hierarchical_hybrid"

        for cid, score in selected_pairs:
            child = self._children[cid]
            parent = self._parents.get(child.parent_chunk_id) if expand_parent else None
            parent_text: str | None = None
            if parent is not None and parent.parent_chunk_id not in seen_parents:
                parent_text = parent.content
                seen_parents.add(parent.parent_chunk_id)

            effective_text = parent_text or child.content
            item_tokens = estimate_token_count(effective_text)
            if evidences and used_tokens + item_tokens > context_budget_tokens:
                # Fallback to child text only if parent overflows context budget
                child_tokens = estimate_token_count(child.content)
                if used_tokens + child_tokens <= context_budget_tokens:
                    parent_text = None
                    item_tokens = child_tokens
                else:
                    break

            used_tokens += item_tokens
            evidences.append(
                EvidenceReference(
                    handle=f"E{len(evidences) + 1}",
                    document_version_id=child.document_version_id,
                    block_id=child.block_ids[0] if child.block_ids else child.chunk_id,
                    chunk_id=child.chunk_id,
                    parent_chunk_id=child.parent_chunk_id,
                    source_span_ids=list(child.source_span_ids),
                    heading_path=list(child.heading_path),
                    page_numbers=list(child.page_numbers),
                    exact_source_text=child.content,
                    parent_context_text=parent_text,
                    content_hash=child.content_hash,
                    retrieval_score=round(float(score), 6),
                    token_count=item_tokens,
                )
            )

        return RetrievalResult(
            query=query,
            mode=mode,
            evidences=evidences,
            ranked_chunk_ids=[cid for cid, _ in selected_pairs],
            total_context_tokens=used_tokens,
            context_budget_tokens=context_budget_tokens,
            latency_ms=round((perf_counter() - started) * 1000.0, 3),
            reranker_provider=reranker_used,
            embedding_provider=emb_name,
        )


def build_default_cpu_hybrid_retriever(*, local_files_only: bool = True) -> HybridRAGRetriever:
    """Factory wiring CPU BAAI/bge-m3 + BAAI/bge-reranker-v2-m3 (with honest local fallback)."""
    return HybridRAGRetriever(
        embedding_provider=BgeM3CPUProvider(device="cpu", local_files_only=local_files_only),
        vector_store=InMemoryVectorStore(),
        reranker=BgeRerankerV2M3Provider(device="cpu", local_files_only=local_files_only),
        rrf_k=60,
    )
