"""Verify the bundled CUDA sources before building; no installation side effects."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SUBDIRECTORY = "submodules/diff-gaussian-rasterization/"


def verify_source(source, lock):
    source = Path(source)
    nested = source / SUBDIRECTORY.rstrip("/")
    base = nested if nested.is_dir() else source
    expected = {
        name: info for name, info in lock["actual_build_source_files"].items()
        if name.startswith(SUBDIRECTORY) and ".egg-info/" not in name
    }
    if not expected:
        raise ValueError("The backend lock contains no source files")
    checked = []
    failures = []
    for name, info in expected.items():
        relative = PurePosixPath(name[len(SUBDIRECTORY):])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Invalid backend source path")
        file = base.joinpath(*relative.parts)
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != info["SHA256"]:
            failures.append(relative.as_posix())
        else:
            checked.append(relative.as_posix())
    return {"checked": len(checked), "mismatches": failures, "revision": lock["revision"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=ROOT / "vendor/rasterizer",
                        help="Rasterizer directory (default: the bundled source), or an upstream checkout root")
    args = parser.parse_args()
    lock = json.loads((ROOT / "provenance/backend.lock.json").read_text("utf8"))
    result = verify_source(args.source, lock)
    print(json.dumps(result, indent=2))
    if result["mismatches"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
