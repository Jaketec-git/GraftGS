"""Read/write this package's complete FP32 native Gaussian PLY, without training.

No filtering, point removal, activation, normalization or SH truncation occurs.
The filter_3D property is REQUIRED; never silently default it to zero.
"""
from pathlib import Path
import hashlib,json
import numpy as np
FIELDS=('_xyz','_features_dc','_features_rest','_opacity','_scaling','_rotation','filter_3D')
PROPERTIES=['x','y','z','nx','ny','nz']+[f'f_dc_{i}' for i in range(3)]+[f'f_rest_{i}' for i in range(45)]+['opacity']+[f'scale_{i}' for i in range(3)]+[f'rot_{i}' for i in range(4)]+['filter_3D']
def array_sha(x):return hashlib.sha256(np.ascontiguousarray(x,dtype='<f4').tobytes()).hexdigest()
def file_sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
def field_hashes(fields):return {k:array_sha(fields[k]) for k in FIELDS}
def state_fingerprint(fields):return hashlib.sha256(json.dumps(field_hashes(fields),sort_keys=True,separators=(',',':')).encode()).hexdigest()
def read_ply(p):
 p=Path(p);properties=[];count=None
 with p.open('rb') as f:
  if f.readline()!=b'ply\n' or f.readline()!=b'format binary_little_endian 1.0\n':raise ValueError('Expected binary_little_endian PLY')
  while True:
   line=f.readline()
   if not line or f.tell()>65536:raise ValueError('Invalid header')
   words=line.decode('ascii').strip().split()
   if words==['end_header']:break
   if not words or words[0] in ['comment','obj_info']:continue
   if words[:2]==['element','vertex'] and count is None:count=int(words[2]);continue
   if len(words)==3 and words[:2]==['property','float']:properties.append(words[2]);continue
   raise ValueError('Unsupported header entry: '+str(words))
  offset=f.tell()
 if count is None or count<=0 or properties!=PROPERTIES:raise ValueError('Incomplete or reordered native fields')
 dt=np.dtype([(n,'<f4') for n in properties])
 if p.stat().st_size!=offset+count*dt.itemsize:raise ValueError('PLY byte length does not match header')
 v=np.memmap(p,mode='r',dtype=dt,offset=offset,shape=(count,))
 def cols(names):return np.ascontiguousarray(np.column_stack([v[n] for n in names]),dtype=np.float32)
 result={'_xyz':cols(['x','y','z']),'_features_dc':cols([f'f_dc_{i}' for i in range(3)]).reshape(count,1,3),'_features_rest':np.ascontiguousarray(cols([f'f_rest_{i}' for i in range(45)]).reshape(count,3,15).transpose(0,2,1)),'_opacity':cols(['opacity']),'_scaling':cols([f'scale_{i}' for i in range(3)]),'_rotation':cols([f'rot_{i}' for i in range(4)]),'filter_3D':cols(['filter_3D'])}
 del v
 return result
def write_ply(path,fields):
 path=Path(path)
 if path.exists():raise FileExistsError(path)
 n=len(fields['_xyz']);expected={'_xyz':(n,3),'_features_dc':(n,1,3),'_features_rest':(n,15,3),'_opacity':(n,1),'_scaling':(n,3),'_rotation':(n,4),'filter_3D':(n,1)}
 for k in FIELDS:
  x=fields[k]
  if x.shape!=expected[k] or x.dtype!=np.float32:raise ValueError((k,x.shape,x.dtype))
 v=np.zeros(n,dtype=[(p,'<f4') for p in PROPERTIES])
 for i,k in enumerate(['x','y','z']):v[k]=fields['_xyz'][:,i]
 for i in range(3):v[f'f_dc_{i}']=fields['_features_dc'][:,0,i]
 rest=fields['_features_rest'].transpose(0,2,1).reshape(n,45)
 for i in range(45):v[f'f_rest_{i}']=rest[:,i]
 v['opacity']=fields['_opacity'][:,0]
 for i in range(3):v[f'scale_{i}']=fields['_scaling'][:,i]
 for i in range(4):v[f'rot_{i}']=fields['_rotation'][:,i]
 v['filter_3D']=fields['filter_3D'][:,0]
 header=('ply\nformat binary_little_endian 1.0\nelement vertex '+str(n)+'\n'+''.join('property float '+p+'\n' for p in PROPERTIES)+'end_header\n').encode('ascii')
 with path.open('xb') as f:f.write(header);v.tofile(f)
def numeric_summary(fields):
 result={}
 for k in FIELDS:
  x=fields[k];result[k]={'shape':list(x.shape),'dtype':str(x.dtype),'NaN':int(np.isnan(x).sum()),'positive_inf':int(np.isposinf(x).sum()),'negative_inf':int(np.isneginf(x).sum())}
  if result[k]['NaN'] or (k!='_opacity' and not np.isfinite(x).all()):raise ValueError('Nonfinite field '+k)
 qnorm=np.linalg.norm(fields['_rotation'],axis=1)
 if np.any(qnorm==0):raise ValueError('Zero quaternion')
 x=fields['_opacity'];alpha=np.empty_like(x);pos=x>=0;alpha[pos]=1/(1+np.exp(-x[pos]));ex=np.exp(x[~pos]);alpha[~pos]=ex/(1+ex)
 scale=np.exp(fields['_scaling']);s2=scale*scale;f2=fields['filter_3D']**2;snew=np.sqrt(s2+f2);coef=np.sqrt(s2.prod(axis=1)/(s2+f2).prod(axis=1));anew=alpha*coef[:,None]
 if not np.isfinite(snew).all() or not np.isfinite(anew).all():raise ValueError('Nonfinite activated parameters')
 result['native_activation_CPU']={'finite':True,'scale_min':float(snew.min()),'scale_max':float(snew.max()),'opacity_min':float(anew.min()),'opacity_max':float(anew.max()),'quaternion_norm_min':float(qnorm.min()),'quaternion_norm_max':float(qnorm.max()),'nonzero_filter_points':int(np.count_nonzero(fields['filter_3D']))}
 return result
