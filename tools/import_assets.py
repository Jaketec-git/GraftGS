"""Import existing licensed assets into a content-addressed store (explicit action)."""
from pathlib import Path
import argparse,json,hashlib,shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from graftgs.assets import read_json,AssetStore,file_sha
from graftgs.runtime import check_storage

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--path-map",type=Path,required=True);p.add_argument("--output",type=Path,required=True);p.add_argument("--copy",action="store_true",help="Copy assets; otherwise report only")
    a=p.parse_args();root=Path(__file__).resolve().parents[1]
    lock={**read_json(root/"models/assets.lock.json")["assets"],**read_json(root/"models/inputs.lock.json")["assets"]}
    store=AssetStore(lock,path_map=a.path_map)
    paths={h:store[h] for h in lock}
    size=sum(x.stat().st_size for x in paths.values())
    if not a.copy:
        print(json.dumps({"verified":len(paths),"bytes_to_copy":size,"writes":0}));return
    a.output.mkdir(parents=True,exist_ok=True);check_storage(a.output)
    if shutil.disk_usage(a.output).free-size<5*1024**3:raise RuntimeError("Insufficient space above 5 GiB floor")
    for h,src in paths.items():
        dst=a.output/h
        if dst.exists():
            if file_sha(dst)!=h:raise ValueError("Existing destination SHA mismatch")
            continue
        with src.open("rb") as inp,dst.open("xb") as out:shutil.copyfileobj(inp,out,8*1024**2)
        if file_sha(dst)!=h:raise ValueError("Copied asset SHA mismatch")
    print(json.dumps({"verified":len(paths),"copied_bytes_upper_bound":size}))

if __name__=="__main__":main()
