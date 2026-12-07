"""Public commands have no machine-specific model or data paths."""
from pathlib import Path
import argparse
import json
import os
import time
from .assets import read_json, write_new, file_sha
from .runtime import configure_cpu, configure_torch, check_storage

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog-root",type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument("--asset-dir",type=Path)
    p.add_argument("--path-map",type=Path)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("list")
    doctor=sub.add_parser("doctor");doctor.add_argument("--check-assets",action="store_true")
    rec=sub.add_parser("reconstruct");rec.add_argument("--scene",default="all");rec.add_argument("--variant",required=True);rec.add_argument("--receipt",type=Path,required=True)
    render=sub.add_parser("render");render.add_argument("--scene",required=True);render.add_argument("--variant",required=True);render.add_argument("--camera",default="display",help="display, all-test, or an explicit frozen camera ID");render.add_argument("--output",type=Path,required=True)
    refine=sub.add_parser("refine");refine.add_argument("--scene",required=True);refine.add_argument("--variant",required=True);refine.add_argument("--output",type=Path,required=True);refine.add_argument("--smoke-steps",type=int)
    ev=sub.add_parser("evaluate");ev.add_argument("--manifest",type=Path,required=True);ev.add_argument("--output",type=Path,required=True);ev.add_argument("--alexnet",type=Path,required=True);ev.add_argument("--lpips-weights",type=Path,required=True);ev.add_argument("--device",choices=["cpu","cuda"],default="cuda")
    return p

def main(argv=None):
    args=parser().parse_args(argv)
    configure_cpu()
    if args.command=="evaluate":
        check_storage(args.output);configure_torch()
        from .evaluation import evaluate
        print(json.dumps(evaluate(args.manifest,args.output,args.alexnet,args.lpips_weights,args.device)))
        return
    from .snapshot import Snapshot,FIELDS
    snap=Snapshot(args.catalog_root,args.asset_dir,args.path_map)
    if args.command=="list":
        print(json.dumps({"version":snap.index["version"],"variants":snap.index["variants"],"scenes":{s:a["dataset"] for s,a in snap.index["scenes"].items()}},indent=2));return
    if args.command=="doctor":
        files={}
        for name in ["models/index.json","configs/cameras.json","configs/refinement_inputs.json","requirements-runtime.txt"]:
            files[name]=file_sha(snap.root/name)
        result={"version":snap.index["version"],"files":files,"assets_checked":0}
        if args.check_assets:
            failures=[]
            for h in snap.store.lock:
                try:snap.store[h];result["assets_checked"]+=1
                except (ValueError,FileNotFoundError) as e:failures.append(str(e))
            result["asset_failures"]=failures
        print(json.dumps(result,indent=2))
        if result.get("asset_failures"):raise SystemExit(2)
        return
    if args.command=="reconstruct":
        if args.receipt.exists():raise FileExistsError(args.receipt)
        check_storage(args.receipt);start=time.monotonic();rows={}
        scenes=list(snap.index["scenes"]) if args.scene=="all" else [args.scene]
        for scene in scenes:
            row={v:{} for v in snap.variants(scene,args.variant)}
            for variant,field,array in snap.iter_fields(scene,args.variant):
                row[variant][field]={"shape":list(array.shape),"SHA256":snap.array_sha(array)}
            for v,fields in row.items():
                if set(fields)!=set(FIELDS) or len({x["shape"][0] for x in fields.values()})!=1:raise ValueError("Incomplete model")
            rows[scene]=row
            print("VERIFIED "+scene,flush=True)
        write_new(args.receipt,{"complete":True,"models":rows,"model_count":sum(len(v) for v in rows.values()),"seconds":time.monotonic()-start,"new_training_updates":0,"GPU_used":False})
        return
    check_storage(args.output)
    visible=os.environ.get("CUDA_VISIBLE_DEVICES","")
    if not visible or "," in visible:
        raise RuntimeError("Set CUDA_VISIBLE_DEVICES to one explicitly allocated GPU; see guarded execution")
    configure_torch()
    if args.command=="refine":
        from .refinement import run
        run(snap,args.scene,args.variant,args.output,args.smoke_steps)
        return
    from .native import camera,from_arrays,render,rgb8,check_backend
    from PIL import Image
    from types import SimpleNamespace
    import torch
    check_backend()
    fields=snap.load_model(args.scene,args.variant)
    records=read_json(snap.root/"configs/cameras.json")["scenes"][args.scene]["rows"]
    names=snap.index["scenes"][args.scene]["display_cameras"] if args.camera=="display" else read_json(snap.root/"configs/cameras.json")["scenes"][args.scene]["test_cameras"] if args.camera=="all-test" else [args.camera]
    if any(n not in records for n in names):raise ValueError("Camera not in frozen export catalog")
    model=from_arrays(fields);del fields
    args.output.mkdir(parents=True,exist_ok=False)
    images={}
    with torch.no_grad():
        for name in names:
            check_storage(args.output)
            q=render(camera(records[name]),model,SimpleNamespace(debug=False),torch.zeros(3,device="cuda"),kernel_size=0,require_coord=False,require_depth=False)
            x=rgb8(q["render"]);target=args.output/(name+".png");Image.fromarray(x).save(target)
            images[name]={"file_SHA256":file_sha(target),"RGB_SHA256":snap.array_sha(x),"raw_RGB_SHA256":snap.array_sha(q["render"].cpu().numpy()),"camera":records[name],"PP":False}
    write_new(args.output/"render_receipt.json",{"complete":True,"scene":args.scene,"variant":args.variant,"version":snap.index["version"],"images":images,"new_training_updates":0})

if __name__=="__main__":
    main()
