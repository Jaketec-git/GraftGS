"""Verify bundled and upstream source layouts without compiling or using CUDA."""
from pathlib import Path
import hashlib
import os
import tempfile
import unittest
import uuid
from tools.verify_backend import verify_source


class BundledBackendTests(unittest.TestCase):
    def setUp(self):
        if os.name == "nt":
            self.temp = None
            self.root = Path(__file__).resolve().parents[1] / ".test_tmp" / ("backend_" + uuid.uuid4().hex)
            self.root.mkdir(parents=True)
        else:
            self.temp = tempfile.TemporaryDirectory()
            self.root = Path(self.temp.name)
        self.payload = b"verified source\n"
        self.lock = {
            "revision": "fixed-revision",
            "actual_build_source_files": {
                "submodules/diff-gaussian-rasterization/kernel.cu": {
                    "SHA256": hashlib.sha256(self.payload).hexdigest()
                }
            },
        }

    def tearDown(self):
        if self.temp is not None:
            self.temp.cleanup()

    def test_bundled_source_layout(self):
        (self.root / "kernel.cu").write_bytes(self.payload)
        self.assertEqual(verify_source(self.root, self.lock)["checked"], 1)
        self.assertEqual(verify_source(self.root, self.lock)["mismatches"], [])

    def test_upstream_checkout_layout_is_also_supported(self):
        nested = self.root / "submodules/diff-gaussian-rasterization"
        nested.mkdir(parents=True)
        (nested / "kernel.cu").write_bytes(self.payload)
        self.assertEqual(verify_source(self.root, self.lock)["checked"], 1)

    def test_missing_or_modified_source_fails_identity_check(self):
        self.assertEqual(verify_source(self.root, self.lock)["mismatches"], ["kernel.cu"])
        (self.root / "kernel.cu").write_bytes(b"changed source\n")
        self.assertEqual(verify_source(self.root, self.lock)["mismatches"], ["kernel.cu"])

    def test_empty_source_lock_is_rejected(self):
        self.lock["actual_build_source_files"] = {}
        with self.assertRaises(ValueError):
            verify_source(self.root, self.lock)

    def test_source_paths_cannot_escape_the_selected_tree(self):
        self.lock["actual_build_source_files"] = {
            "submodules/diff-gaussian-rasterization/../outside": {"SHA256": "0" * 64}
        }
        with self.assertRaises(ValueError):
            verify_source(self.root, self.lock)


if __name__ == "__main__":
    unittest.main()
