"""Frozen RGB8 / uniform7 sample-covariance / LPIPS-Alex evaluation profile."""
import math
import numpy as np
import torch
import torch.nn.functional as F

PROFILE = "rgb8-uniform7-samplecov-lpips-alex-v1"
ALEXNET_SHA = "7be5be791159472b1fbf3c69796f7cb30dca7ad8466c2df70058c37116cdee02"
LINEAR_SHA = "df73285e35b22355a2df87cdb6b70b343713b667eddbda73e1977e0c860835c0"

def tensor_rgb8(array, device="cpu"):
    array = np.asarray(array)
    if array.dtype != np.uint8 or array.ndim != 3 or array.shape[2] != 3:
        raise ValueError("Metrics require decoded uint8 RGB; no automatic clipping or resizing")
    return torch.from_numpy(array.copy()).permute(2,0,1).to(device).float()/255.

def error_metrics(pred, target, mask=None):
    if pred.shape != target.shape or pred.ndim != 3 or pred.shape[0] != 3:
        raise ValueError("Unpaired RGB dimensions")
    d = (pred.double()-target.double()).permute(1,2,0)
    if not torch.isfinite(d).all():
        raise ValueError("Non-finite image")
    if mask is not None:
        if mask.shape != d.shape[:2] or mask.dtype != torch.bool:
            raise ValueError("Region mask must be boolean HxW")
        d = d[mask]
    pixels = d.numel()//3
    if pixels == 0:
        return {"pixels":0, "MAE":None, "MSE":None, "PSNR":None}
    mse = float(d.square().mean())
    return {"pixels":pixels,"MAE":float(d.abs().mean()),"MSE":mse,"PSNR":-10*math.log10(mse) if mse>0 else math.inf}

def ssim_uniform7(pred, target):
    if pred.shape != target.shape:
        raise ValueError("Unpaired SSIM dimensions")
    if min(pred.shape[-2:]) < 7:
        return None
    x,y = pred.double()[None],target.double()[None]
    ux,uy = F.avg_pool2d(x,7,1), F.avg_pool2d(y,7,1)
    vx = (F.avg_pool2d(x*x,7,1)-ux*ux)*(49/48)
    vy = (F.avg_pool2d(y*y,7,1)-uy*uy)*(49/48)
    cov = (F.avg_pool2d(x*y,7,1)-ux*uy)*(49/48)
    return float((((2*ux*uy+.01**2)*(2*cov+.03**2))/((ux*ux+uy*uy+.01**2)*(vx+vy+.03**2))).mean())

class LPIPSAlex(torch.nn.Module):
    """Same feature normalization and linear heads as the recorded lpipsPyTorch.

    Weights are explicit, SHA checked and loaded locally. Network constructors
    cannot silently download another version or choose another backbone.
    """
    def __init__(self, alexnet_path, linear_path):
        super().__init__()
        from .assets import file_sha
        from torchvision.models import alexnet
        for path,digest in [(alexnet_path,ALEXNET_SHA),(linear_path,LINEAR_SHA)]:
            if file_sha(path)!=digest:
                raise ValueError("LPIPS weight SHA256 mismatch")
        net=alexnet(weights=None)
        net.load_state_dict(torch.load(alexnet_path,map_location="cpu",weights_only=True))
        self.layers=net.features
        self.target_layers=(2,5,8,10,12)
        self.linear=torch.nn.ModuleList([torch.nn.Sequential(torch.nn.Identity(),torch.nn.Conv2d(c,1,1,bias=False)) for c in [64,192,384,256,256]])
        old=torch.load(linear_path,map_location="cpu",weights_only=True)
        renamed={k.replace("lin","").replace("model.",""):v for k,v in old.items()}
        self.linear.load_state_dict(renamed)
        self.register_buffer("mean",torch.tensor([-.030,-.088,-.188])[None,:,None,None])
        self.register_buffer("std",torch.tensor([.458,.448,.450])[None,:,None,None])
        self.requires_grad_(False)
        self.eval()
    def features(self,x):
        x=(x-self.mean)/self.std
        out=[]
        for i,layer in enumerate(self.layers,1):
            x=layer(x)
            if i in self.target_layers:
                out.append(x/(torch.sqrt(torch.sum(x**2,dim=1,keepdim=True))+1e-10))
            if len(out)==5:
                break
        return out
    def forward(self,pred,target):
        a,b=self.features(pred),self.features(target)
        parts=[layer((x-y)**2).mean((2,3),True) for x,y,layer in zip(a,b,self.linear)]
        return torch.sum(torch.cat(parts,0),0,True)

def full_metrics(pred,target,net):
    row=error_metrics(pred,target)
    row["SSIM"]=ssim_uniform7(pred,target)
    row["LPIPS_Alex"]=float(net(pred[None]*2-1,target[None]*2-1)) if min(pred.shape[-2:])>=64 else None
    return row

def aggregate(rows,metrics):
    """Mean per-view metrics; scene-equal and view-weighted stay dataset-specific."""
    result={}
    for dataset in sorted({r["dataset"] for r in rows}):
        result[dataset]={}
        for variant in sorted({r["variant"] for r in rows if r["dataset"]==dataset}):
            selected=[r for r in rows if r["dataset"]==dataset and r["variant"]==variant]
            scenes={}
            for scene in sorted({r["scene"] for r in selected}):
                group=[r for r in selected if r["scene"]==scene]
                scenes[scene]={"views":len(group),"metrics":{}}
                for key in metrics:
                    values=[r[key] for r in group if r.get(key) is not None]
                    scenes[scene]["metrics"][key]={"mean":float(np.mean(values)) if values else None,"n":len(values)}
            eq,weighted={},{}
            for key in metrics:
                values=[s["metrics"][key]["mean"] for s in scenes.values() if s["metrics"][key]["mean"] is not None]
                eq[key]={"mean":float(np.mean(values)) if values else None,"n_scenes":len(values)}
                values=[r[key] for r in selected if r.get(key) is not None]
                weighted[key]={"mean":float(np.mean(values)) if values else None,"n_views":len(values)}
            result[dataset][variant]={"scenes":scenes,"scene_equal":eq,"view_weighted":weighted}
    return result

def json_safe(value):
    if isinstance(value,float) and math.isinf(value):
        return "Infinity" if value>0 else "-Infinity"
    if isinstance(value,dict):return {k:json_safe(v) for k,v in value.items()}
    if isinstance(value,list):return [json_safe(v) for v in value]
    return value
