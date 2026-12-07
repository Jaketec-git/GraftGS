"""Verify a pinned CUDA source tree before building it; no install side effects."""
from pathlib import Path
import argparse, hashlib, json
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("gpgs_source",type=Path);args=p.parse_args()
    lock=json.loads((ROOT/"provenance/backend.lock.json").read_text("utf8"))
    checked=[];failures=[]
    for name,info in lock["actual_build_source_files"].items():
        if not name.startswith("submodules/diff-gaussian-rasterization/") or ".egg-info/" in name:
            continue
        file=args.gpgs_source/name
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=info["SHA256"]:
            failures.append(name)
        else:checked.append(name)
    print(json.dumps({"checked":len(checked),"mismatches":failures,"revision":lock["revision"]},indent=2))
    if failures:raise SystemExit(1)

if __name__=="__main__":main()
