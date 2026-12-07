"""Experiment-only supervision and numerical auditing; held-out test images are never read."""
from pathlib import Path
import json, math
import numpy as np
from PIL import Image
import torch
import torch.nn.functional as F
from utils.loss_utils import ssim_map

def config_for(dataset):
    path=Path(dataset.source_path)/'experiment_config.json'
    return json.loads(path.read_text()) if path.exists() else {}

def load_supervision(cam,source):
    name=cam.image_name.split('.')[0]
    rgb=np.asarray(Image.open(Path(source)/'supervision_rgb'/f'{name}.png').convert('RGB')).copy()
    weights=np.load(Path(source)/'supervision_weights'/f'{name}.npy',allow_pickle=False)
    assert rgb.shape[:2]==weights.shape==(cam.image_height,cam.image_width)
    return torch.from_numpy(rgb).permute(2,0,1).float()/255, torch.from_numpy(weights)[None].float()

def weighted_rgb_loss(pred,target,weight,lambda_ssim=0.2):
    if pred.ndim==3: pred=pred[None]
    if target.ndim==3: target=target[None]
    if weight.ndim==3: weight=weight[None]
    l1=(torch.abs(pred-target)*weight).sum()/(3*weight.sum().clamp_min(1))
    # Fully valid 11x11 windows: invalid pixels contribute neither values nor gradients.
    full=F.avg_pool2d((weight>0).to(pred),11,1,5)>1-1e-6
    sw=F.avg_pool2d(weight,11,1,5)*full
    sim=ssim_map(pred,target)
    dssim=((1-sim)*sw).sum()/(3*sw.sum().clamp_min(1))
    return (1-lambda_ssim)*l1+lambda_ssim*dssim,l1

def numeric_audit(g,config,output,iteration,check_grad=False):
    row={'iteration':iteration,'points':len(g._xyz),'parameters':{},'gradients':{}}
    for attr in ['_xyz','_features_dc','_features_rest','_opacity','_scaling','_rotation']:
        p=getattr(g,attr); n=int((~torch.isfinite(p)).sum().item())
        row['parameters'][attr]=n
        allowed=attr=='_opacity' and not config.get('finite_alpha',False)
        if n and not allowed: raise FloatingPointError(f'{attr}: {n} nonfinite parameters at {iteration}')
        if check_grad and p.grad is not None:
            gn=int((~torch.isfinite(p.grad)).sum().item()); row['gradients'][attr]=gn
            if gn: raise FloatingPointError(f'{attr}: {gn} nonfinite gradients at {iteration}')
    with (Path(output)/'numeric_audit.jsonl').open('a') as f: f.write(json.dumps(row)+'\n')

def repair_legacy_opacity(g,output):
    with torch.no_grad():
        count=int((~torch.isfinite(g._opacity)).sum().item())
        bound=math.log((1-1e-6)/1e-6)
        g._opacity.nan_to_num_(nan=0.0,posinf=bound,neginf=-bound)
    (Path(output)/'legacy_opacity_repair.json').write_text(json.dumps({'count':count,'logit_bound':bound,'effective_alpha_bound':1e-6},indent=2))

def validation_report(cams,gaussians,config,dataset,pipe,background,renderer,iteration):
    if not config or iteration%500: return
    names=set(config.get('validation_names',[])); rows=[]
    with torch.no_grad():
        for cam in cams:
            if cam.image_name.split('.')[0] not in names: continue
            target,weight=load_supervision(cam,config.get('validation_source_directory',dataset.source_path))
            pred=renderer(cam,gaussians,pipe,background,kernel_size=dataset.kernel_size)['render']
            loss,l1=weighted_rgb_loss(pred,target.to(pred),weight.to(pred))
            rows.append({'name':cam.image_name,'valid_l1':l1.item(),'valid_rgb_loss':loss.item()})
    with (Path(dataset.model_path)/'validation.jsonl').open('a') as f:
        f.write(json.dumps({'iteration':iteration,'views':rows,'mean_valid_l1':float(np.mean([r['valid_l1'] for r in rows]))})+'\n')
