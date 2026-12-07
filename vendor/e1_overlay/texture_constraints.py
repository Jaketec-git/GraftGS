from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

def texture_loss(pred,target,weight):
    pred,target,weight=pred[None],target[None],weight[None]
    total=pred.sum()*0
    for scale in [1,2,4]:
        p=F.avg_pool2d(pred,scale,scale); t=F.avg_pool2d(target,scale,scale)
        w=F.avg_pool2d(weight,scale,scale)
        valid=w>1-1e-6
        dx=(p[:,:,:,1:]-p[:,:,:,:-1])-(t[:,:,:,1:]-t[:,:,:,:-1])
        dy=(p[:,:,1:,:]-p[:,:,:-1,:])-(t[:,:,1:,:]-t[:,:,:-1,:])
        wx=(valid[:,:,:,1:]&valid[:,:,:,:-1]).float(); wy=(valid[:,:,1:,:]&valid[:,:,:-1,:]).float()
        total+=0.05/3*((dx.abs()*wx).sum()/(3*wx.sum().clamp_min(1))+(dy.abs()*wy).sum()/(3*wy.sum().clamp_min(1)))
    p=F.avg_pool2d(pred,16,16); t=F.avg_pool2d(target,16,16); w=F.avg_pool2d(weight,16,16)
    valid=w>1-1e-6
    total+=0.05*(torch.abs(p-t)*valid).sum()/(3*valid.sum().clamp_min(1))
    return total

def confidence_shared_loss(g,cam,source,reference,reference_image,reference_depth,reference_mask):
    """Shared local DC appearance at visible, depth-consistent reference surface locations.

    Low-capacity DC regularization leaves higher-order SH available for view-dependent effects.
    """
    if not hasattr(g,'_exp_groups'): return g._xyz.sum()*0
    select=(g._exp_groups==2)&(g._exp_confidence>0)
    ids=torch.where(select)[0]
    if len(ids)==0: return g._xyz.sum()*0
    # A fixed budget of at most 8192 points per step avoids increasing image-view count.
    if len(ids)>8192: ids=ids[torch.linspace(0,len(ids)-1,8192,device=ids.device).long()]
    xyz=g._xyz[ids]; points=torch.cat([xyz,torch.ones_like(xyz[:,:1])],-1)
    ref_cam=points @ reference.world_view_transform
    tgt_cam=points @ cam.world_view_transform
    def coordinates(c,pt):
        fx=c.image_width/(2*np.tan(c.FoVx/2)); fy=c.image_height/(2*np.tan(c.FoVy/2))
        u=pt[:,0]/pt[:,2].clamp_min(1e-6)*fx+c.image_width/2
        v=pt[:,1]/pt[:,2].clamp_min(1e-6)*fy+c.image_height/2
        grid=torch.stack([u/(c.image_width-1)*2-1,v/(c.image_height-1)*2-1],-1)[None,None]
        return grid
    rgrid=coordinates(reference,ref_cam); tgrid=coordinates(cam,tgt_cam)
    color=F.grid_sample(reference_image[None],rgrid,align_corners=True)[0,:,0].T
    rz=F.grid_sample(reference_depth[None,None],rgrid,align_corners=True)[0,0,0]
    rm=F.grid_sample(reference_mask.float()[None,None],rgrid,mode='nearest',align_corners=True)[0,0,0]
    name=cam.image_name.split('.')[0]
    projected=torch.from_numpy(np.load(Path(source)/'projected_depth'/f'{name}.npy')).to(xyz)
    weights=torch.from_numpy(np.load(Path(source)/'supervision_weights'/f'{name}.npy')).to(xyz)
    tz=F.grid_sample(projected[None,None],tgrid,align_corners=True)[0,0,0]
    tw=F.grid_sample(weights[None,None],tgrid,mode='nearest',align_corners=True)[0,0,0]
    refdepth_ok=(ref_cam[:,2]-rz).abs()<0.03*rz.clamp_min(1e-6)
    tgtdepth_ok=(tgt_cam[:,2]-tz).abs()<0.03*tz.clamp_min(1e-6)
    rn=F.normalize(reference.camera_center-xyz,dim=-1); tn=F.normalize(cam.camera_center-xyz,dim=-1)
    normal=g._exp_normal[ids]
    angle=torch.minimum((rn*normal).sum(-1).abs(),(tn*normal).sum(-1).abs())
    good=refdepth_ok&tgtdepth_ok&(rm>0.5)&(tw>0)&(ref_cam[:,2]>0)&(tgt_cam[:,2]>0)&(angle>0.25)
    if not good.any(): return xyz.sum()*0
    from utils.sh_utils import SH2RGB
    dc=SH2RGB(g._features_dc[ids,0])
    return 0.01*(torch.abs(dc[good]-color[good])*angle[good,None]).mean()
