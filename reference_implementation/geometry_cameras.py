"""COLMAP-only camera construction: never decodes held-out photographs."""
from pathlib import Path
import numpy as np
import torch
def make(a,names,w,h):
 from scene.colmap_loader import read_intrinsics_binary,read_extrinsics_binary,qvec2rotmat
 from utils.graphics_utils import getWorld2View2,getProjectionMatrix,focal2fov
 sparse=Path(a['job']['sparse_source']);intr=read_intrinsics_binary(str(sparse/'cameras.bin'));ext=read_extrinsics_binary(str(sparse/'images.bin'));byname={Path(v.name).stem:v for v in ext.values()}
 result=[]
 for name in names:
  v=byname[Path(name).stem];i=intr[v.camera_id]
  if i.model=='PINHOLE':fx,fy,cx,cy=i.params
  elif i.model in ['SIMPLE_PINHOLE','SIMPLE_RADIAL','RADIAL']:fx,cx,cy=i.params[:3];fy=fx
  else:raise ValueError(i.model)
  class Camera:pass
  c=Camera();c.image_name=Path(name).stem;c.image_width=w;c.image_height=h;c.FoVx=focal2fov(fx,i.width);c.FoVy=focal2fov(fy,i.height);c.znear=.01;c.zfar=100.
  R=np.transpose(qvec2rotmat(v.qvec));T=v.tvec
  c.world_view_transform=torch.tensor(getWorld2View2(R,T,np.array([0.,0.,0.]),1.)).transpose(0,1).cuda()
  c.projection_matrix=getProjectionMatrix(znear=c.znear,zfar=c.zfar,fovX=c.FoVx,fovY=c.FoVy).transpose(0,1).cuda()
  c.full_proj_transform=c.world_view_transform.unsqueeze(0).bmm(c.projection_matrix.unsqueeze(0)).squeeze(0);c.camera_center=c.world_view_transform.inverse()[3,:3]
  result.append(c)
 return result
