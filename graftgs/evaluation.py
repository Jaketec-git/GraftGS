"""Evaluate explicit camera/GT pairs. No inferred basename pairing or PP."""
from pathlib import Path
import csv
import hashlib
import numpy as np
from PIL import Image
import torch
from .assets import read_json, file_sha, write_new
from .metrics import PROFILE, tensor_rgb8, full_metrics, error_metrics, aggregate, json_safe, LPIPSAlex

def checked_path(base,record):
    path=(base/record["path"]).resolve()
    if file_sha(path)!=record["SHA256"]:
        raise ValueError("Evaluation file SHA256 mismatch: "+str(path))
    return path

def decode(path,transform,size):
    with Image.open(path) as im:
        if im.mode!="RGB":
            raise ValueError("Expected an explicitly prepared RGB image: "+str(path))
        if transform=="identity":
            if im.size!=tuple(size):raise ValueError("Image size mismatch; implicit resizing prohibited")
        elif transform=="PIL-BICUBIC-RGB8":
            im=im.resize(tuple(size),Image.Resampling.BICUBIC)
        else:raise ValueError("Unsupported explicit GT transform")
        return np.asarray(im).copy()

def validate(manifest):
    if manifest.get("schema")!="graftgs_evaluation_pairs_v1":
        raise ValueError("Unsupported evaluation manifest")
    if manifest.get("profile")!=PROFILE:
        raise ValueError("Evaluation profile mismatch")
    if not manifest.get("all_terminals_frozen_before_evaluation"):
        raise ValueError("Freeze all endpoints before test evaluation")
    rows=manifest["pairs"]
    if not rows:raise ValueError("Empty evaluation")
    ids=set();groups={};gt_by_view={};model_by_group={};stage_by_variant={};scenes_by_variant={}
    for r in rows:
        key=tuple(r[k] for k in ["dataset","scene","variant","camera"])
        if key in ids:raise ValueError("Duplicate scene/variant/camera pair")
        ids.add(key)
        if r["gt_camera"]!=r["camera"]:
            raise ValueError("GT camera identity mismatch")
        if not isinstance(r.get("historical_teacher_view"),bool):
            raise ValueError("Declare historical_teacher_view for every test row")
        if not r.get("camera_mapping_evidence"):
            raise ValueError("Explicit camera mapping evidence required")
        if not r.get("model_identity"):
            raise ValueError("Terminal model identity required")
        if r.get("prediction_stage") not in ("native","PP"):
            raise ValueError("Declare prediction_stage explicitly")
        model_stage=(r["model_identity"],r["prediction_stage"])
        if key[:3] in model_by_group and model_by_group[key[:3]]!=model_stage:
            raise ValueError("Per-view model or native/PP selection is prohibited")
        model_by_group[key[:3]]=model_stage
        dataset_variant=(r["dataset"],r["variant"])
        previous=stage_by_variant.setdefault(dataset_variant,r["prediction_stage"])
        if previous!=r["prediction_stage"]:raise ValueError("Native/PP mixing across scenes is prohibited")
        scenes_by_variant.setdefault(dataset_variant,set()).add(r["scene"])
        groups.setdefault(key[:3],set()).add(r["camera"])
        view=key[:2]+key[3:]
        gtkey=(r["gt"]["SHA256"],r["gt"]["transform"],tuple(r["size"]),r.get("regions",{}).get("SHA256"),r.get("start",{}).get("SHA256"))
        if view in gt_by_view and gt_by_view[view]!=gtkey:
            raise ValueError("Comparison groups use different GT, region, or start processing")
        gt_by_view[view]=gtkey
    per_scene={}
    for (dataset,scene,variant),cameras in groups.items():
        old=per_scene.setdefault((dataset,scene),cameras)
        if old!=cameras:raise ValueError("Comparison groups use different camera sets")
    dataset_scenes={}
    for (dataset,variant),scenes in scenes_by_variant.items():
        if dataset_scenes.setdefault(dataset,scenes)!=scenes:raise ValueError("Comparison variants cover different scenes")
    return rows

def evaluate(manifest_path,output,alexnet_path,linear_path,device):
    manifest_path=Path(manifest_path).resolve();m=read_json(manifest_path);pairs=validate(m)
    out=Path(output);out.mkdir(parents=True,exist_ok=False)
    base=manifest_path.parent
    net=LPIPSAlex(alexnet_path,linear_path).to(device)
    records=[]
    with torch.no_grad():
        for r in pairs:
            pp=checked_path(base,r["prediction"]);gp=checked_path(base,r["gt"])
            pa=decode(pp,"identity",r["size"]);ga=decode(gp,r["gt"]["transform"],r["size"])
            p,t=tensor_rgb8(pa,device),tensor_rgb8(ga,device)
            row={k:r[k] for k in ["dataset","scene","variant","camera","historical_teacher_view","model_identity","prediction_stage"]}
            row.update({"prediction_file_SHA256":file_sha(pp),"GT_file_SHA256":file_sha(gp),
                        "prediction_decoded_SHA256":hashlib.sha256(pa.tobytes()).hexdigest(),
                        "GT_decoded_SHA256":hashlib.sha256(ga.tobytes()).hexdigest(),
                        "GT_transform":r["gt"]["transform"]})
            row.update(full_metrics(p,t,net))
            if "regions" in r:
                with np.load(checked_path(base,r["regions"]),allow_pickle=False) as z:
                    for key in ["R","P"]:
                        mask=torch.as_tensor(z[key],device=device)
                        if mask.dtype!=torch.bool or tuple(mask.shape)!=tuple(p.shape[1:]):raise ValueError("Region shape/dtype mismatch")
                        for metric,value in error_metrics(p,t,mask).items():row[key+"_"+metric]=value
                    if "bbox" in z:
                        x0,y0,x1,y1=map(int,z["bbox"])
                        if not (0<=x0<x1<=p.shape[2] and 0<=y0<y1<=p.shape[1]):raise ValueError("Invalid frozen bbox")
                        for metric,value in full_metrics(p[:,y0:y1,x0:x1],t[:,y0:y1,x0:x1],net).items():row["bbox_"+metric]=value
                        row["bbox_equals_full_image"]=[x0,y0,x1,y1]==[0,0,p.shape[2],p.shape[1]]
                    if "start" in r:
                        start=tensor_rgb8(decode(checked_path(base,r["start"]),"identity",r["size"]),device)
                        for metric,value in error_metrics(p,start,torch.as_tensor(z["P"],device=device)).items():row["P_edit_"+metric]=value
            records.append(row)
    metrics=sorted({k for r in records for k,v in r.items() if k in ["MAE","MSE","PSNR","SSIM","LPIPS_Alex"] or k.startswith(("R_","P_","bbox_")) and k!="bbox_equals_full_image" and not k.endswith("pixels")})
    summary=aggregate(records,metrics)
    write_new(out/"per_view.json",json_safe(records))
    write_new(out/"summary.json",json_safe({"profile":PROFILE,"by_dataset":summary,"manifest_SHA256":file_sha(manifest_path),"source_SHA256":file_sha(Path(__file__).with_name("metrics.py")),"no_prediction_modifications":True,"historical_teacher_rows":sum(r["historical_teacher_view"] for r in records)}))
    keys=list(dict.fromkeys(k for r in records for k in r))
    with (out/"per_view.csv").open("x",newline="",encoding="utf8") as f:
        writer=csv.DictWriter(f,fieldnames=keys);writer.writeheader();writer.writerows(records)
    return {"views":len(records),"profile":PROFILE}
