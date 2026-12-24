"""Content-addressed persistent object storage with SHA-256 verification and atomic writes (T14)."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

from v3_platform.config import get_v3_settings


class ContentAddressedStorage:
    """Stores raw uploaded documents & generated exports keyed by SHA-256 digest."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or get_v3_settings().artifact_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path_for_key(self, object_key: str) -> Path:
        clean = object_key.strip().lstrip("/\\")
        if ".." in Path(clean).parts:
            raise ValueError("Path traversal prohibited in object_key")
        resolved = (self.base_dir / clean).resolve()
        if self.base_dir not in resolved.parents and resolved != self.base_dir:
            raise ValueError("Resolved storage path escapes base_dir")
        return resolved

    def put_bytes(self, content: bytes, *, namespace: str = "documents") -> tuple[str, str, int]:
        """Atomically persist content; returns `(object_key, sha256_hex, byte_size)`."""
        digest = hashlib.sha256(content).hexdigest()
        object_key = f"{namespace}/{digest[:2]}/{digest[2:4]}/{digest}"
        target = self._path_for_key(object_key)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_path = tempfile.mkstemp(dir=str(target.parent), prefix=".tmp_")
            try:
                with os.fdopen(fd, "wb") as fh:
                    fh.write(content)
                    fh.flush()
                    os.fsync(fh.fileno())
                os.replace(tmp_path, target)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                raise
        return object_key, digest, len(content)

    def get_bytes(self, object_key: str, *, expected_sha256: str | None = None) -> bytes:
        target = self._path_for_key(object_key)
        if not target.exists():
            raise FileNotFoundError(f"Artifact object not found: {object_key}")
        data = target.read_bytes()
        if expected_sha256:
            actual = hashlib.sha256(data).hexdigest()
            if actual != expected_sha256:
                raise ValueError(f"Artifact integrity check failed for {object_key}: {actual} != {expected_sha256}")
        return data

    def exists(self, object_key: str) -> bool:
        return self._path_for_key(object_key).exists()
