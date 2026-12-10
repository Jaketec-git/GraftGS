"""Prepare a CPU-only fixture using the bundled stages and declared manifest name."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
from PIL import Image
from graftgs import fresh


@unittest.skipIf(os.name == "nt", "The supported fresh runtime uses Linux symlinks")
@unittest.skipIf(importlib.util.find_spec("cv2") is None, "Requires the documented OpenCV dependency")
class PackagedRuntimeTests(unittest.TestCase):
    def test_prepare_binds_packaged_sources_and_writes_the_shared_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            images = root / "images"
            masks = root / "masks"
            images.mkdir()
            masks.mkdir()
            Image.new("RGB", (48, 32), (80, 90, 100)).save(images / "a.png")
            Image.fromarray(np.full((16, 24), 255, dtype=np.uint8)).save(masks / "a.png")
            weights = {}
            dependency_lock = {"weights": {}}
            for name in ("pointmae", "vgg19"):
                path = root / (name + ".pth")
                path.write_bytes(("CPU fixture " + name).encode())
                weights[name] = str(path)
                dependency_lock["weights"][name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            spec = {
                "schema": "graftgs_fresh_v1", "fresh_profile": "E1_DGH_Visual-v1",
                "dataset": "fixture", "scene": "test", "seed": 0,
                "images_dir": str(images), "masks_dir": str(masks), "train_views": ["a.png"],
                "reference": {"path": str(images / "a.png"), "camera_id": "a"},
                "resolution": 2, "mask_resolution": 2, "mask_convention": "white_remove",
                "dependencies": weights, "display_cameras": ["a"],
                "camera": {"mode": "estimate_from_images", "model": "PINHOLE", "single_camera": True,
                           "max_image_size": 1600, "max_features": 8192, "threads": 2},
            }
            config = root / "scene.json"
            config.write_text(json.dumps(spec), encoding="utf8")
            output = root / "run"
            original_read = fresh.read

            def read_config(path):
                if Path(path) == fresh.REPO / "configs/fresh_dependencies.json":
                    return dependency_lock
                return original_read(path)

            # Tiny fixtures replace only generic-weight identities; no weights are loaded.
            with mock.patch.object(fresh, "read", side_effect=read_config), mock.patch.object(fresh, "disk_check"):
                fresh.prepare(SimpleNamespace(config=config, output=output))
            run = original_read(output / "run.json")
            manifest = original_read(Path(run["data"]) / "scene_manifest.json")
            self.assertEqual(manifest["reference_path"], str(images / "a.png"))
            self.assertEqual(manifest["train_names"], ["a.png"])
            self.assertFalse(manifest["existing_scene_model_required"])
            self.assertFalse((output / "calibration").exists())
            self.assertEqual((output / "runtime/base/train.py").read_bytes(),
                             (fresh.REPO / "vendor/scene_pipeline/train.py").read_bytes())
            self.assertEqual((output / "runtime/e1/train_compose.py").read_bytes(),
                             (fresh.REPO / "vendor/e1_overlay/train_compose.py").read_bytes())
            fresh.science_lock(output)
            changed = output / "runtime/base/train.py"
            changed.write_bytes(changed.read_bytes() + b"\n# changed fixture\n")
            with self.assertRaisesRegex(RuntimeError, "Isolated runtime source changed"):
                fresh.science_lock(output)


if __name__ == "__main__":
    unittest.main()
