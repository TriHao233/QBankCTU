"""Hexagonal Architecture adapter protocols for QBankCTU V3 (Section 7).

All AI inference, parsing, OCR, retrieval, storage, and identity providers sit behind
explicit Protocol interfaces so business rules remain completely decoupled from model
runtimes and infrastructure vendors.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, Protocol, Sequence, runtime_checkable


@dataclass(frozen=True)
class ModelCallResult:
    content: str
    model_name: str
    runtime: str
    ttft_ms: int | None = None
    total_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tokens_per_second: float | None = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class DocumentParser(Protocol):
    supported_extensions: tuple[str, ...]

    def parse(self, path: Path, *, document_version_id: str, **kwargs: Any) -> dict[str, Any]:
        """Parse a raw file into Canonical Document Representation."""
        ...


@runtime_checkable
class OCREngine(Protocol):
    engine_name: str
    device: str

    def extract_pages(self, path: Path, page_numbers: Sequence[int]) -> dict[int, dict[str, Any]]:
        """Run selective OCR on specified 1-based PDF page numbers."""
        ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    model_name: str
    dimensions: int
    device: str

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return L2-normalized dense embeddings for input texts."""
        ...

    def embed_query(self, query: str) -> list[float]:
        """Return an L2-normalized dense embedding for a single query."""
        ...


@runtime_checkable
class RerankingProvider(Protocol):
    model_name: str
    mode: str  # "cross_encoder" | "lexical_fallback"

    def rerank(self, query: str, candidates: Sequence[dict[str, Any]], *, top_k: int) -> list[dict[str, Any]]:
        """Score and re-order candidate passages for relevance to query."""
        ...


@runtime_checkable
class RetrievalProvider(Protocol):
    def retrieve(
        self,
        *,
        document_version_id: str,
        subject_id: str | None,
        query: str,
        top_k: int = 8,
        section_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve scoped, permission-filtered evidence chunks."""
        ...


@runtime_checkable
class GeneratorProvider(Protocol):
    model_name: str
    model_family: str
    runtime: str

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        output_schema: dict[str, Any],
        temperature: float = 0.3,
        num_ctx: int = 4096,
        max_tokens: int = 1536,
    ) -> ModelCallResult:
        """Generate structured JSON constrained to output_schema."""
        ...

    async def unload(self) -> None:
        """Explicitly release model weights from GPU VRAM when switching stages."""
        ...


@runtime_checkable
class EvaluatorProvider(Protocol):
    model_name: str
    model_family: str
    runtime: str

    async def evaluate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        output_schema: dict[str, Any],
        temperature: float = 0.0,
        num_ctx: int = 4096,
        max_tokens: int = 1536,
    ) -> ModelCallResult:
        """Run independent structured evaluation (Model B != Model A)."""
        ...

    async def unload(self) -> None:
        """Explicitly release evaluator weights from GPU VRAM."""
        ...


@runtime_checkable
class ObjectStorageProvider(Protocol):
    provider_name: str

    def save_stream(self, name: str, stream: BinaryIO, *, content_type: str) -> dict[str, Any]:
        """Persist binary content and return {provider, uri, sha256, size_bytes}."""
        ...

    def exists(self, uri: str) -> bool:
        ...

    def delete(self, uri: str) -> None:
        ...


@runtime_checkable
class IdentityProvider(Protocol):
    provider_name: str

    def verify_token(self, token: str, *, check_revoked: bool = True) -> dict[str, Any]:
        """Verify an OIDC/Firebase bearer token and return normalized identity claims."""
        ...

    def revoke_user_sessions(self, subject_uid: str) -> None:
        ...
