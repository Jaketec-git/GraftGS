"""Local surface experiments, with per-Gaussian identity propagated by model topology edits."""
from pathlib import Path
import json
import numpy as np
import torch
import torch.nn.functional as F
from scipy.spatial import cKDTree
from utils.general_utils import build_rotation
from utils.sh_utils import RGB2SH

FIELDS={'groups':'_exp_groups','anchor_xyz':'_exp_anchor_xyz','plane_xyz':'_exp_plane_xyz',
        'normal':'_exp_normal','confidence':'_exp_confidence','anchor_dc':'_exp_anchor_dc'}

def metadata_children(g,selected,repeats=1):
    if not hasattr(g,'_exp_groups'): return None
    return {k:getattr(g,v)[selected].repeat((repeats,)+(1,)*(getattr(g,v).ndim-1)) for k,v in FIELDS.items()}

def append_metadata(g,children):
    if children is None: return
    for k,v in FIELDS.items(): setattr(g,v,torch.cat([getattr(g,v),children[k]],0))

def prune_metadata(g,valid):
    if not hasattr(g,'_exp_groups'): return
    for v in FIELDS.values(): setattr(g,v,getattr(g,v)[valid])

def initialize_surface(g,old_count,xyz_grid,depth,mask,reference_cam,output,config):
    device=g._xyz.device; n=len(g._xyz); new_xyz=g._xyz[old_count:].detach()
    grid=xyz_grid.reshape(*depth.shape,3)
    dx=grid[1:-1,2:]-grid[1:-1,:-2]; dy=grid[2:,1:-1]-grid[:-2,1:-1]
    normal_grid=torch.zeros_like(grid); normal_grid[1:-1,1:-1]=F.normalize(torch.cross(dx,dy,dim=-1),dim=-1,eps=1e-6)
    normals=normal_grid.reshape(-1,3)[mask.reshape(-1)]
    # Reject unreliable local depth layers before a plane assumption is used.
    d=depth[None,None]; local_max=F.max_pool2d(d,3,1,1)[0,0]; local_min=-F.max_pool2d(-d,3,1,1)[0,0]
    normal_reliable=((local_max-local_min)<0.05*depth)&(local_min>0)
    normal_reliable=normal_reliable.reshape(-1)[mask.reshape(-1)]&(normals.norm(dim=-1)>0.9)
    old_xyz=g._xyz[:old_count].detach(); rots=build_rotation(g._rotation[:old_count].detach())
    minaxis=g._scaling[:old_count].argmin(-1)
    old_normals=rots[torch.arange(old_count,device=device),:,minaxis]
    tree=cKDTree(old_xyz.cpu().numpy())
    distance,neighbors=tree.query(new_xyz.cpu().numpy(),k=8,workers=2)
    neighbor=torch.as_tensor(neighbors,device=device,dtype=torch.long)
    delta=new_xyz[:,None]-old_xyz[neighbor]
    ns=old_normals[neighbor]; agreement=torch.abs((ns*normals[:,None]).sum(-1))
    maxscale=g.get_scaling[:old_count].max(-1).values
    plane_distance=torch.abs((delta*ns).sum(-1))
    tolerance=(maxscale[neighbor]*3).clamp(min=1e-3)
    dist=torch.as_tensor(distance,device=device,dtype=torch.float32)
    same=(agreement>0.8)&(plane_distance<tolerance)&(dist<maxscale[neighbor]*12)&normal_reliable[:,None]
    score=dist.masked_fill(~same,float('inf')); best=score.argmin(1)
    valid=torch.isfinite(score.min(1).values); chosen=neighbor[torch.arange(len(neighbor),device=device),best]
    with torch.no_grad():
        target_ids=torch.arange(old_count,n,device=device)[valid]; old_ids=chosen[valid]
        # Inherit anisotropic shape and tangent orientation; keep reference DC texture.
        g._scaling[target_ids]=g._scaling[old_ids]
        g._rotation[target_ids]=g._rotation[old_ids]
        g._features_rest[target_ids]=g._features_rest[old_ids]*0.25
        groups=torch.zeros(n,device=device,dtype=torch.long); groups[old_count:]=2
        if len(old_ids): groups[torch.unique(old_ids)]=1
        # Widen B only around compatible neighbors, never into a different depth layer.
        compatible=neighbor[same]
        if compatible.numel(): groups[torch.unique(compatible)]=1
        plane_xyz=g._xyz.detach().clone(); plane_xyz[old_count:][valid]=old_xyz[chosen[valid]]
        anchor_normal=torch.zeros(n,3,device=device); anchor_normal[:old_count]=old_normals
        anchor_normal[old_count:]=normals; anchor_normal[old_count:][valid]=old_normals[chosen[valid]]
        confidence=torch.zeros(n,device=device); confidence[groups==1]=1; confidence[old_count:]=valid.float()
        g._exp_groups=groups; g._exp_anchor_xyz=g._xyz.detach().clone(); g._exp_plane_xyz=plane_xyz
        g._exp_normal=anchor_normal; g._exp_confidence=confidence; g._exp_anchor_dc=g._features_dc.detach().clone()
    info={'O':int((groups==0).sum()),'B':int((groups==1).sum()),'N':int((groups==2).sum()),
          'new_surface_matched':int(valid.sum()),'new_surface_unmatched':int((~valid).sum()),
          'normal_cosine_threshold':0.8,'plane_tolerance':'3 x neighbor largest scale',
          'relative_local_depth_discontinuity_max':0.05,'appearance':'reference DC preserved; inherited higher SH attenuated by 0.25',
          'thin_surface_scope':'only locally depth-continuous, normal-compatible neighbors'}
    (Path(output)/'surface_initialization.json').write_text(json.dumps(info,indent=2))
    torch.save({k:getattr(g,v).cpu() for k,v in FIELDS.items()},Path(output)/'surface_groups_initial.pt')

def protect_gradients(g):
    if not hasattr(g,'_exp_groups'): return
    multiplier=(g._exp_groups!=0).float()
    for group in g.optimizer.param_groups:
        if group['name'] in ['appearance_embeddings','appearance_network']: continue
        p=group['params'][0]
        if p.grad is not None: p.grad.mul_(multiplier.reshape((-1,)+(1,)*(p.ndim-1)))
        state=g.optimizer.state.get(p,{})
        for name in ['exp_avg','exp_avg_sq']:
            if name in state: state[name][g._exp_groups==0]=0

def begin_boundary_step(g):
    if not hasattr(g,'_exp_groups'): return
    mask=g._exp_groups==1
    g._exp_boundary_before={group['name']:group['params'][0][mask].detach().clone()
        for group in g.optimizer.param_groups if group['name'] not in ['appearance_embeddings','appearance_network']}

def surface_loss(g):
    if not hasattr(g,'_exp_groups'): return g._xyz.sum()*0
    reliable=(g._exp_groups>0)&(g._exp_confidence>0)
    if not reliable.any(): return g._xyz.sum()*0
    plane=((g._xyz[reliable]-g._exp_plane_xyz[reliable])*g._exp_normal[reliable]).sum(-1)
    rots=build_rotation(g._rotation[reliable]); minaxis=g._scaling[reliable].argmin(-1)
    normals=rots[torch.arange(len(rots),device=rots.device),:,minaxis]
    cosine=torch.abs((normals*g._exp_normal[reliable]).sum(-1))
    return plane.abs().mean()*0.1+(1-cosine).mean()*0.005

def enforce_original(g):
    # Adam row gradients and momentum are both cleared; restore O to eliminate numeric drift.
    if not hasattr(g,'_exp_groups'): return
    mask=g._exp_groups==0
    with torch.no_grad():
        g._xyz[mask]=g._exp_anchor_xyz[mask]
        g._features_dc[mask]=g._exp_anchor_dc[mask]
        boundary=g._exp_groups==1
        for group in g.optimizer.param_groups:
            if group['name'] in ['appearance_embeddings','appearance_network']: continue
            before=g._exp_boundary_before[group['name']]
            group['params'][0][boundary]=before+0.1*(group['params'][0][boundary]-before)

def save_groups(g,path):
    if hasattr(g,'_exp_groups'): torch.save({k:getattr(g,v).cpu() for k,v in FIELDS.items()},path)
