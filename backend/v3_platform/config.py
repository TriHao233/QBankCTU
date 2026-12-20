"""Centralized V3 Final Platform Settings (no legacy Mongo/Chroma/Firebase dependencies)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class V3PlatformSettings:
    api_prefix: str = "/api/v3"
    app_version: str = "3.1.0"
    postgres_dsn: str = os.environ.get(
        "POSTGRES_DSN",
        "postgresql+psycopg://qbankctu:qbankctu_dev_pass@postgres:5432/qbankctu",
    )
    oidc_internal_url: str = os.environ.get("OIDC_INTERNAL_URL", "http://auth:8080").rstrip("/")
    oidc_public_issuer: str = os.environ.get("OIDC_PUBLIC_ISSUER", "http://localhost:8085").rstrip("/")
    oidc_client_id: str = os.environ.get("OIDC_CLIENT_ID", "qbankctu-web")
    ollama_base_url: str = os.environ.get("OLLAMA_BASE_URL", "http://ollama:11434").rstrip("/")
    docling_url: str = os.environ.get("DOCLING_URL", "http://docling:5001").rstrip("/")
    artifact_dir: Path = Path(os.environ.get("ARTIFACT_DIR", "/app/artifacts"))
    generator_model: str = os.environ.get("V3_GENERATOR_MODEL", "qwen3.5:4b")
    generator_family: str = os.environ.get("V3_GENERATOR_FAMILY", "qwen3.5")
    evaluator_model: str = os.environ.get("V3_EVALUATOR_MODEL", "gemma3:4b")
    evaluator_family: str = os.environ.get("V3_EVALUATOR_FAMILY", "gemma3")
    embedding_model: str = os.environ.get("V3_EMBEDDING_MODEL", "BAAI/bge-m3")
    reranker_model: str = os.environ.get("V3_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
    embedding_dim: int = int(os.environ.get("V3_EMBEDDING_DIM", "1024"))
    ollama_num_ctx: int = int(os.environ.get("V3_OLLAMA_NUM_CTX", "4096"))
    worker_poll_seconds: float = float(os.environ.get("V3_WORKER_POLL_SECONDS", "1.0"))
    worker_lease_seconds: int = int(os.environ.get("V3_WORKER_LEASE_SECONDS", "180"))
    worker_heartbeat_path: Path = Path(os.environ.get("V3_WORKER_HEARTBEAT_PATH", "/tmp/qbankctu-worker.heartbeat"))
    max_refinement_rounds: int = int(os.environ.get("V3_MAX_REFINEMENT_ROUNDS", "2"))
    release_cpu_models_after_stage: bool = os.environ.get("V3_RELEASE_CPU_MODELS_AFTER_STAGE", "true").lower() == "true"
    use_real_bge_m3: bool = os.environ.get("V3_USE_REAL_BGE_M3", "true").lower() == "true"
    use_real_reranker: bool = os.environ.get("V3_USE_REAL_RERANKER", "true").lower() == "true"

    @property
    def sqlalchemy_dsn(self) -> str:
        dsn = self.postgres_dsn
        if dsn.startswith("postgresql://"):
            return "postgresql+psycopg://" + dsn[len("postgresql://") :]
        return dsn

    @property
    def psycopg_dsn(self) -> str:
        dsn = self.postgres_dsn
        if dsn.startswith("postgresql+psycopg://"):
            return "postgresql://" + dsn[len("postgresql+psycopg://") :]
        return dsn


def get_v3_settings() -> V3PlatformSettings:
    return V3PlatformSettings()
