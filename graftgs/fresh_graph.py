"""Sparse fixed graph. Original initialize_surface compatibility predicate, symmetrized."""
import time
import numpy as np
import torch
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from pathlib import Path
from graftgs.fresh import now,sha,write_new
ROOT=None
def ah(a):return __import__('hashlib').sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
def build_graph(g,groups,origin,uid,a,Kref):
 from utils.general_utils import build_rotation
 start=time.monotonic();device=g._xyz.device
 meta=torch.load(a['surface_metadata'],map_location='cpu')
 conf=meta['confidence'].numpy();normals=meta['normal'].numpy();mg=meta['groups'].numpy()
 if origin is None:origin=np.arange(len(groups),dtype=np.int64)
 if not (len(origin)==len(groups) and origin.min()>=0 and origin.max()<len(conf)):raise ValueError('Invalid ancestral identities')
 if not np.array_equal(groups==2,mg[origin]==2):raise ValueError('Ancestral N identity mismatch')
 nids=np.flatnonzero(groups==2)
 confidence=conf[origin];reliable=(confidence>0)&np.isfinite(confidence)
 nnorm=np.linalg.norm(normals[origin[nids]],axis=1)
 nreliable=nids[reliable[nids]&(nnorm>.9)&np.isfinite(nnorm)]
 anchors=np.flatnonzero((groups!=2)&reliable)
 # Reliable old anchors must lie in the frozen visible reference background K_ref.
 xyzold=g._xyz[torch.from_numpy(anchors).to(device)].detach().cpu().numpy()
 mat=Path(a['matrices']);ref=a['job']['reference_name'];c2w=np.load(mat/'c2w'/(ref+'.npy'));K=np.load(mat/'intri'/(ref+'.npy'))
 cam=(xyzold-c2w[:3,3])@c2w[:3,:3];uvh=cam@K.T;uv=np.rint(uvh[:,:2]/np.maximum(uvh[:,2:],1e-8)).astype(np.int64)
 k=Kref.squeeze().detach().cpu().numpy().astype(bool);hh,ww=k.shape
 inside=(cam[:,2]>0)&(uv[:,0]>=0)&(uv[:,0]<ww)&(uv[:,1]>=0)&(uv[:,1]<hh)
 good=np.zeros(len(anchors),bool);good[inside]=k[uv[inside,1],uv[inside,0]]
 anchors=anchors[good]
 if len(anchors) and len(nreliable):
  xn=g._xyz[torch.from_numpy(nreliable).to(device)].detach().cpu().numpy();xa=g._xyz[torch.from_numpy(anchors).to(device)].detach().cpu().numpy()
  distance,_=cKDTree(xn).query(xa,k=1,workers=1)
  radius=12*g._scaling[torch.from_numpy(anchors).to(device)].detach().exp().max(1).values.cpu().numpy()
  anchors=anchors[distance<radius]
 else:anchors=anchors[:0]
 nodeids=np.unique(np.r_[nreliable,anchors]).astype(np.int64);isn=groups[nodeids]==2;node_nslot=np.full(len(nodeids),-1,np.int64);node_nslot[isn]=np.searchsorted(nids,nodeids[isn])
 pids=torch.from_numpy(nodeids).to(device);xyz=g._xyz[pids].detach();scales=g._scaling[pids].detach().exp()
 current_rot=build_rotation(g._rotation[pids].detach());axis=scales.argmin(1);current_normal=current_rot[torch.arange(len(pids),device=device),:,axis]
 support_normal=torch.from_numpy(np.ascontiguousarray(normals[origin[nodeids]])).to(device)
 maxscale=scales.max(1).values;np_xyz=xyz.cpu().numpy();h=np.full(len(nodeids),1e-6,np.float32);candidate=[]
 if len(nodeids)>1:
  ds,ns=cKDTree(np_xyz).query(np_xyz,k=min(17,len(nodeids)),workers=1)
  for i in range(len(nodeids)):
   other=ns[i]!=i;nei=ns[i][other][:16];dd=ds[i][other][:16]
   if len(nei):
    h[i]=max(float(dd[-1]),1e-6);candidate.extend((i,int(j)) for j in nei)
 pairs=np.asarray(candidate,dtype=np.int64).reshape(-1,2);candidate_count=len(pairs)
 if len(pairs):
  pi=torch.from_numpy(pairs[:,0]).to(device);pj=torch.from_numpy(pairs[:,1]).to(device);delta=xyz[pi]-xyz[pj];dist=delta.norm(dim=1)
  def original_compatible(i,j):
   agreement=(support_normal[i]*current_normal[j]).sum(1).abs()
   gap=(delta*current_normal[j]).sum(1).abs()
   # Exact legacy thresholds. Reversing delta does not change its absolute plane gap.
   tolerance=(3*maxscale[j]).clamp_min(1e-3)
   return (agreement>.8)&(gap<tolerance)&(dist<12*maxscale[j])
  compatible=original_compatible(pi,pj)&original_compatible(pj,pi)
  ht=torch.from_numpy(h).to(device);length=dist<=3*torch.minimum(ht[pi],ht[pj])
  has_N=torch.from_numpy(isn).to(device);keep=compatible&length&(has_N[pi]|has_N[pj]);counts={'surface_compatible_directed':int(compatible.sum()),'length_compatible_directed':int(length.sum()),'all_filters_directed':int(keep.sum())}
  pairs=pairs[keep.cpu().numpy()];pairs=np.unique(np.sort(pairs,axis=1),axis=0)
 else:counts={'surface_compatible_directed':0,'length_compatible_directed':0,'all_filters_directed':0}
 if len(pairs):
  u,v=pairs.T;d2=np.square(np_xyz[u]-np_xyz[v]).sum(1);weight=np.exp(-d2/(2*h[u]*h[v])).astype(np.float32)
  if not ((u!=v).all() and np.isfinite(weight).all() and (weight>0).all() and (isn[u]|isn[v]).all()):raise ValueError('Invalid graph edge or weight')
  adjacency=coo_matrix((np.ones(2*len(u)),(np.r_[u,v],np.r_[v,u])),shape=(len(nodeids),len(nodeids))).tocsr();_,component=connected_components(adjacency,directed=False)
  comps=np.unique(component[~isn]);anchor_connected=isn&np.isin(component,comps);degree=np.asarray(adjacency.getnnz(1));with_edges=isn&(degree>0)
 else:weight=np.zeros(0,np.float32);anchor_connected=np.zeros(len(nodeids),bool);with_edges=np.zeros(len(nodeids),bool)
 c0=(g._features_dc[pids,0].detach()*.28209479177387814+.5).cpu().numpy()
 graphdir=ROOT/'graphs';graphdir.mkdir(exist_ok=True);gp=graphdir/(a['scene']+'.npz')
 if gp.exists():raise FileExistsError(gp)
 np.savez_compressed(gp,node_ids=nodeids,node_N_slots=node_nslot,edges=pairs,weights=weight,h=h,c_i0_RGB=c0,support_normals=support_normal.cpu().numpy(),N_indices=nids,N_UID=uid[nids] if uid is not None else nids)
 report={'at':now(),'scene':a['scene'],'complete':True,'graph_SHA256':sha(gp),'N_total':len(nids),'N_reliable':len(nreliable),'N_reliable_fraction':len(nreliable)/len(nids),'old_anchors':len(anchors),'nodes':len(nodeids),'edges':len(pairs),'N_with_edges':int(with_edges.sum()),'N_with_edges_fraction':int(with_edges.sum())/len(nids),'N_connected_to_old_anchors':int(anchor_connected.sum()),'N_connected_to_old_anchors_fraction':int(anchor_connected.sum())/len(nids),'candidate_directed':candidate_count,**counts,'empty_graph':len(pairs)==0,'h_floor_world_units':1e-6,'compatibility_source':a['surface_rule_source'],'compatibility_source_SHA256':a['surface_rule_source_SHA256'],'compatibility_rule':'legacy initialize_surface: abs(supported normal_i dot current Gaussian normal_j)>.8, abs(displacement dot normal_j)<max(3*maxscale_j,.001), distance<12*maxscale_j; both directions required; plus user 3*min(h_i,h_j)','support_source':a['surface_metadata'],'support_source_SHA256':a['surface_metadata_SHA256'],'support_limitation':'Legacy reliable depth/normal support and matching confidence inherited through original point identity; not new surface GT or a guarantee of terminal geometry correctness. Unreliable N remain directly data-supervised, never forced into the graph.','old_anchor_gate':'legacy confidence>0, projects into frozen reference K_ref, within legacy 12*anchor maxscale of reliable N','N_index_SHA256':ah(nids),'N_UID_SHA256':ah(uid[nids] if uid is not None else nids),'used_by':'DGH500','graph_fixed_during_DGH':True,'build_seconds':time.monotonic()-start,'no_dense_pairwise_matrix':True,'KDTree_CPU_workers':1}
 write_new(graphdir/(a['scene']+'.json'),report)
 del meta,conf,normals,confidence,mg
 return gp,report

class GraphLoss:
 def __init__(self,path,device):
  with np.load(path,allow_pickle=False) as z:
   self.edges=torch.from_numpy(z['edges'].copy()).long().to(device);self.w=torch.from_numpy(z['weights'].copy()).to(device);self.c0=torch.from_numpy(z['c_i0_RGB'].copy()).to(device);slots=z['node_N_slots'];self.positions=torch.from_numpy(np.flatnonzero(slots>=0)).long().to(device);self.slots=torch.from_numpy(slots[slots>=0].copy()).long().to(device)
  self.nodes=len(slots)
 def __call__(self,rgb_delta,absolute=False):
  if not len(self.edges):return rgb_delta.sum()*0
  d=torch.zeros((self.nodes,3),device=rgb_delta.device,dtype=rgb_delta.dtype).index_copy(0,self.positions,rgb_delta[self.slots])
  if absolute:d=d+self.c0
  dif=d[self.edges[:,0]]-d[self.edges[:,1]]
  return (dif.square().sum(1)*self.w).sum()/(3*self.w.sum()+1e-8)
