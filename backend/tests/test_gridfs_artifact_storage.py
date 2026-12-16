"""GridFS storage keeps OCR/upload binaries in MongoDB instead of backend/data."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from pathlib import Path

from bson import ObjectId

from modules.documents.storage import GRIDFS, GridFsArtifactStorage, _normalize_provider


class NormalizeProviderTests(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(_normalize_provider("mongo"), GRIDFS)
        self.assertEqual(_normalize_provider("gridfs"), GRIDFS)
        self.assertEqual(_normalize_provider("db"), GRIDFS)
        self.assertEqual(_normalize_provider("local"), "LOCAL")
        self.assertEqual(_normalize_provider("s3"), "S3")


class ContentAddressedNameTests(unittest.TestCase):
    def test_blob_name_is_sanitized_for_gridfs_filename(self):
        from modules.documents.storage import _blob_name, _check_name

        blob = _blob_name(Path("out.md.gz"), "abcdef0123456789" * 4)
        self.assertIn("/", blob)
        with self.assertRaises(ValueError):
            _check_name(blob)
        safe = blob.replace("/", "_")
        _check_name(safe)
        self.assertEqual(safe.count("/"), 0)


@unittest.skipUnless(os.getenv("RUN_MONGO_INTEGRATION") == "1", "requires Mongo replica set")
class GridFsArtifactStorageTests(unittest.TestCase):
    def setUp(self):
        from core.database import get_database

        self.db = get_database()
        self.category = f"uploads_test_{ObjectId()}"
        # Patch CATEGORY_DIRS lookup by using a real category name.
        self.storage = GridFsArtifactStorage(category="uploads", database=self.db)
        self.created = []

    def tearDown(self):
        for uri in self.created:
            try:
                self.storage.delete(uri)
            except Exception:
                pass

    def test_roundtrip_stream_and_content_addressed(self):
        payload = b"ocr-index-gridfs-payload"
        saved = self.storage.save_stream(
            f"{ObjectId()}.bin",
            io.BytesIO(payload),
            content_type="application/octet-stream",
        )
        self.created.append(saved["uri"])
        self.assertEqual(saved["provider"], GRIDFS)
        self.assertTrue(saved["uri"].startswith("gridfs:uploads/"))
        self.assertTrue(saved["gridfs_file_id"])
        self.assertTrue(self.storage.exists(saved["uri"]))

        with self.storage.local_copy(saved["uri"]) as path:
            self.assertEqual(path.read_bytes(), payload)

        with tempfile.NamedTemporaryFile(delete=False, suffix=".md") as handle:
            handle.write(b"# markdown artifact\n")
            temp_path = Path(handle.name)
        addressed = self.storage.save_content_addressed(temp_path, content_type="text/markdown")
        self.created.append(addressed["uri"])
        self.assertFalse(temp_path.exists())
        self.assertEqual(addressed["provider"], GRIDFS)
        self.assertTrue(self.storage.exists(addressed["uri"]))


if __name__ == "__main__":
    unittest.main()
