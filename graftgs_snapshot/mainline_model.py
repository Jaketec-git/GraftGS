"""Load the fixed visual mainline terminal for each scene, without training.

Every future candidate must record this manifest and its complete parent state.
Large historical dependencies are referenced by SHA256; no implicit fallback.
"""
from pathlib import Path
import argparse, hashlib, json, os, time
import numpy as np
from plyfile import PlyData
import legacy_usid_loader as usid

FIELDS=usid.FIELDS

def sha(p):
    return usid.sha(p)

def ah(x):
    return usid.array_sha(x)

def resolve(rec, root, mapping):
    p=Path(mapping.get(rec['SHA256'],rec['path']))
    if not p.is_absolute():p=root/p
    if not p.is_file():raise FileNotFoundError((str(p),rec['SHA256']))
    if sha(p)!=rec['SHA256']:raise ValueError(('Dependency SHA mismatch',str(p)))
    return p

def read_manifest(path):
    p=Path(path)
    r=json.loads(p.read_text('utf8'))
    if r['schema']!='dual_dataset_visual_mainline_v1':raise ValueError('Unknown mainline schema')
    return p,r

def iter_fields(scene,manifest_path=None,path_map=None):
    p,r=read_manifest(manifest_path or Path(__file__).with_name('mainline.json'))
    a=r['scenes'][scene];mapping=path_map or {};opened=[]
    try:
        if a['loader']=='usid_rc1':
            old=resolve(a['legacy_manifest'],p.parent,mapping)
            assert sha(Path(usid.__file__))==r['legacy_usid_loader_SHA256']
            for k,x in usid.iter_fields(a['scene'],old,mapping):
                assert ah(x)==a['final_fields'][k],(scene,k)
                yield k,x
            return
        b=resolve(a['base_ply'],p.parent,mapping)
        v=PlyData.read(b,mmap='r')['vertex'].data
        stages=[]
        for op in a['operations']:
            f=np.load(resolve(op['artifact'],p.parent,mapping),allow_pickle=False)
            opened.append(f);stages.append((op,f))
            if 'base_model_SHA256' in f:assert str(f['base_model_SHA256'])==a['base_ply']['SHA256']
            if 'base_SHA256' in f:assert str(f['base_SHA256'])==a['base_ply']['SHA256']
        for k in FIELDS:
            x=np.ascontiguousarray(usid.ply_field(v,k),dtype=np.float32)
            for op,z in stages:
                if op['operation']=='DC_overlay':
                    if k=='_features_dc':x[z['indices']]=z['DC_values']
                elif op['operation']=='DC_xor':
                    if k=='_features_dc':
                        ids=z['indices'];x[ids]=np.bitwise_xor(x[ids].view(np.uint32),z['color_uint32_xor']).view(np.float32)
                elif op['operation']=='append_patch':
                    if k=='_opacity':x[z['hidden_original_indices']]=-12.
                    x=np.concatenate([x,z[k]],axis=0)
                else:raise ValueError(op['operation'])
            assert x.dtype==np.float32 and np.isfinite(x).all(),(scene,k,'finite FP32')
            assert ah(x)==a['final_fields'][k],(scene,k,'terminal identity')
            yield k,x
    finally:
        for f in opened:f.close()

def load_model(scene,manifest_path=None,path_map=None):
    return dict(iter_fields(scene,manifest_path,path_map))

def assert_parent_matches(scene,fields,manifest_path=None,expected_manifest_SHA256=None):
    """Call before any update; reject old-base starts or missing accumulated edits."""
    p,r=read_manifest(manifest_path or Path(__file__).with_name('mainline.json'))
    if expected_manifest_SHA256 and sha(p)!=expected_manifest_SHA256:
        raise ValueError('Mainline version changed; explicitly rebase the iteration')
    a=r['scenes'][scene]
    actual={k:ah(fields[k]) for k in FIELDS}
    if actual!=a['final_fields']:raise ValueError('Starting state is not the registered current terminal')
    return {'parent_version':r['version_id'],'parent_manifest_SHA256':sha(p),'scene':scene,'parent_fields':actual,'parent_state_fingerprint':a['state_fingerprint']}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--manifest',default=str(Path(__file__).with_name('mainline.json')))
    ap.add_argument('--scene',default='all');ap.add_argument('--path-map')
    ap.add_argument('--list',action='store_true');ap.add_argument('--verify',action='store_true');ap.add_argument('--receipt')
    args=ap.parse_args();p,r=read_manifest(args.manifest)
    if args.list:
        print(json.dumps({s:a['label'] for s,a in r['scenes'].items()},ensure_ascii=False,indent=2));return
    if not args.verify:ap.error('Use --list or --verify; training is never implicit')
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{0})
    mapping=json.loads(Path(args.path_map).read_text('utf8')) if args.path_map else {}
    t=time.monotonic();results={}
    for s in r['scenes'] if args.scene=='all' else [args.scene]:
        row={};count=set()
        for k,x in iter_fields(s,p,mapping):
            row[k]={'SHA256':ah(x),'shape':list(x.shape)};count.add(len(x));del x
        assert len(count)==1
        results[s]={'seven_fields':row,'point_count':count.pop(),'exact_registered_terminal':True}
        print('VERIFIED '+s,flush=True)
    out={'complete':True,'version_id':r['version_id'],'manifest_SHA256':sha(p),'loader_SHA256':sha(__file__),'models':results,'model_count':len(results),'seconds':time.monotonic()-t,'new_updates':0,'new_renderings':0,'GPU_used':False,'CPU_affinity':list(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None}
    if args.receipt:
        with Path(args.receipt).open('x',encoding='utf8') as f:json.dump(out,f,ensure_ascii=False,indent=2)
    print(json.dumps({'complete':True,'models':len(results),'seconds':out['seconds']}))

if __name__=='__main__':main()
