"""Fresh-run model loader: one new E1 PLY plus compact, verified color/material deltas."""
from pathlib import Path
import hashlib
import numpy as np
from plyfile import PlyData
from .legacy import ply_field,FIELDS
from .fresh import read,sha

def ah(x):return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
def hashes(raw):return {k:ah(v) for k,v in raw.items()}

def finite_fields(raw):
    counts={len(v) for v in raw.values()}
    if set(raw)!=set(FIELDS) or len(counts)!=1 or not next(iter(counts),0):
        raise ValueError('Inconsistent or empty reconstructed fields')
    if not all(np.isfinite(v).all() for v in raw.values()):raise ValueError('Nonfinite reconstructed model')
    return raw

def load(root,variant='DGH'):
    root=Path(root);p=root/'e1/point_cloud/iteration_3000/point_cloud.ply'
    v=PlyData.read(p,mmap='r')['vertex'].data
    raw={k:np.ascontiguousarray(ply_field(v,k),dtype=np.float32) for k in FIELDS};del v
    if variant=='E1':return finite_fields(raw)
    proof=read(root/'dgh/complete.json');zpath=root/'dgh/color_delta.npz'
    if sha(p)!=proof['base_SHA256'] or sha(zpath)!=proof['compact_SHA256']:raise ValueError('DGH dependency SHA mismatch')
    with np.load(zpath,allow_pickle=False) as z:
        if str(z['base_SHA256'])!=sha(p):raise ValueError('Compact base identity mismatch')
        ids=z['indices']
        if ids.ndim!=1 or ids.dtype.kind not in 'iu' or len(np.unique(ids))!=len(ids) or not len(ids) or ids.min()<0 or ids.max()>=len(raw['_xyz']):
            raise ValueError('Invalid compact point identities')
        if z['color_uint32_xor'].shape!=raw['_features_dc'][ids].shape or z['color_uint32_xor'].dtype!=np.uint32:
            raise ValueError('Invalid lossless DC payload')
        raw['_features_dc'][ids]=np.bitwise_xor(raw['_features_dc'][ids].view(np.uint32),z['color_uint32_xor']).view(np.float32)
    if hashes(raw)!=proof['final_fields']:raise ValueError('DGH seven-field reconstruction mismatch')
    if variant=='DGH':return finite_fields(raw)
    if variant not in ['ColorFit','MaterialFit','SurfaceCapacity']:raise ValueError('Unknown terminal variant')
    proof=read(root/'visual'/f'{variant}_complete.json');p=root/'visual'/f'{variant}_terminal.npz'
    if sha(p)!=proof['compact_SHA256']:raise ValueError('Visual compact SHA mismatch')
    with np.load(p,allow_pickle=False) as z:
        for field,key in [('_features_dc','DC_values'),('_scaling','scale_values'),('_opacity','opacity_values')]:
            if key in z:raw[field][z['indices']]=z[key]
        for field in FIELDS:
            if 'extra'+field in z:raw[field]=np.concatenate([raw[field],z['extra'+field]],axis=0)
    if hashes(raw)!=proof['final_fields']:raise ValueError('Visual seven-field reconstruction mismatch')
    return finite_fields(raw)
