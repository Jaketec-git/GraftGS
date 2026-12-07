"""Gaussian low-pass / reference high-pass residual, full resolution FP32, frozen sigma 2/4/8."""
import math
import torch
import torch.nn.functional as F
SCALES=(2,4,8)
def blur(x,sigma):
 x=x.float();r=math.ceil(3*sigma);q=torch.arange(-r,r+1,device=x.device,dtype=torch.float32);k=torch.exp(-q.square()/(2*sigma*sigma));k=k/k.sum();c=x.shape[-3]
 y=F.conv2d(x[None],k[None,None,None,:].expand(c,1,1,-1),padding=(0,r),groups=c)
 return F.conv2d(y,k[None,None,:,None].expand(c,1,-1,1),padding=(r,0),groups=c)[0]
def erode(u,r):
 u=(u>0).float();return 1-F.max_pool2d(F.pad(1-u[None],(r,r,r,r),value=1),2*r+1,1)[0]
def prepare(tb,tr,ub,ur,mb,mr):
 levels=[]
 for s in SCALES:
  wb=mb.float()*erode(ub,3*s);wr=mr.float()*erode(ur,3*s)
  levels.append({'sigma':s,'b_mask':wb,'r_mask':wr,'b_target':blur(tb*ub,s).detach(),'r_target':blur(tr*ur,s).detach(),'weight_sum':float((wb+wr).sum()),'b_pixels':int((wb>0).sum()),'r_pixels':int((wr>0).sum())})
 return levels
def low(pred,levels):
 vals=[];per=[]
 for a in levels:
  if a['weight_sum']<=0:per.append({'sigma':a['sigma'],'skipped':True,'b_pixels':a['b_pixels'],'r_pixels':a['r_pixels'],'weight_sum':0,'loss':None});continue
  p=blur(pred,a['sigma']);v=((p-a['b_target']).abs()*a['b_mask']).sum()+((p-a['r_target']).abs()*a['r_mask']).sum();v=v/(3*a['weight_sum']+1e-8);vals.append(v)
  per.append({'sigma':a['sigma'],'skipped':False,'b_pixels':a['b_pixels'],'r_pixels':a['r_pixels'],'weight_sum':a['weight_sum'],'loss':float(v.detach())})
 return (torch.stack(vals).mean() if vals else pred.sum()*0),per
def detail(pred,target_hp,mask):
 den=mask.sum();hp=pred.float()-blur(pred,2)
 return ((hp-target_hp).abs()*mask).sum()/(3*den+1e-8)
def checks(device):
 t=torch.full((3,80,96),.4,device=device);u=torch.ones((1,80,96),device=device);z=torch.zeros_like(u)
 a=prepare(t,t,u,u,u,z);v,_=low(t,a);assert abs(float(v))<1e-6
 p=(t+.05).requires_grad_(True);v,_=low(p,a);g=torch.autograd.grad(v,p)[0];assert .049<float(v)<.051 and torch.isfinite(g).all() and float(g.abs().sum())>0
 assert int(erode(u,6).sum())==(80-12)*(96-12)
 u2=u.clone();u2[:,:,45:]=0;a1=prepare(t,t,u2,z,u2,z);poison=t.clone();poison[:,:,45:]=1;v1,_=low(poison,a1);v2,_=low(t,a1);assert abs(float(v1-v2))<1e-6
 pp=t.clone().requires_grad_(True);m=erode(u,6);hp=t-blur(t,2);d=detail(pp,hp,m);assert abs(float(d))<1e-6
 p=(t+((torch.arange(80,device=device)[:,None]+torch.arange(96,device=device)[None,:])%2)[None]*.05).requires_grad_(True);d=detail(p,hp,m);g=torch.autograd.grad(d,p)[0];assert d>0 and torch.isfinite(g).all() and float(g.abs().sum())>0
 v,rows=low(t,prepare(t,t,z,z,z,z));assert float(v)==0 and all(x['skipped'] for x in rows)
 return {'passed':True,'checks':['zero_loss_identity','finite_nonzero_low_gradient','border_exclusion','invalid_source_fill_exclusion','highpass_identity','finite_nonzero_detail_gradient','empty_support_skip'],'full_resolution':True,'no_pooling_or_finite_difference':True}
