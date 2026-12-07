"""Load the fixed visual mainline terminal for each scene, without training.

Every future candidate must record this manifest and its complete parent state.
Large historical dependencies are referenced by SHA256; no implicit fallback.
"""
from . import legacy as usid
from pathlib import Path
import json
import numpy as np
from plyfile import PlyData
FIELDS = usid.FIELDS

def sha(p):
    return usid.sha(p)

def ah(x):
    return usid.array_sha(x)

def resolve(rec, root, mapping):
    return Path(mapping[rec['SHA256']])

def read_manifest(path):
    p = Path(path)
    r = json.loads(p.read_text('utf8'))
    if r['schema'] != 'dual_dataset_visual_mainline_v1':
        raise ValueError('Unknown mainline schema')
    return (p, r)

def iter_fields(scene, manifest_path=None, path_map=None):
    p, r = read_manifest(manifest_path or Path(__file__).with_name('mainline.json'))
    a = r['scenes'][scene]
    mapping = path_map or {}
    opened = []
    try:
        if a['loader'] == 'usid_rc1':
            old = resolve(a['legacy_manifest'], p.parent, mapping)
            for k, x in usid.iter_fields(a['scene'], old, mapping):
                if not ah(x) == a['final_fields'][k]:
                    raise ValueError((scene, k))
                yield (k, x)
            return
        b = resolve(a['base_ply'], p.parent, mapping)
        v = PlyData.read(b, mmap='r')['vertex'].data
        stages = []
        for op in a['operations']:
            f = np.load(resolve(op['artifact'], p.parent, mapping), allow_pickle=False)
            opened.append(f)
            stages.append((op, f))
            if 'base_model_SHA256' in f:
                if not str(f['base_model_SHA256']) == a['base_ply']['SHA256']:
                    raise ValueError('Invariant check failed')
            if 'base_SHA256' in f:
                if not str(f['base_SHA256']) == a['base_ply']['SHA256']:
                    raise ValueError('Invariant check failed')
        for k in FIELDS:
            x = np.ascontiguousarray(usid.ply_field(v, k), dtype=np.float32)
            for op, z in stages:
                if op['operation'] == 'DC_overlay':
                    if k == '_features_dc':
                        x[z['indices']] = z['DC_values']
                elif op['operation'] == 'DC_xor':
                    if k == '_features_dc':
                        ids = z['indices']
                        x[ids] = np.bitwise_xor(x[ids].view(np.uint32), z['color_uint32_xor']).view(np.float32)
                elif op['operation'] == 'append_patch':
                    if k == '_opacity':
                        x[z['hidden_original_indices']] = -12.0
                    x = np.concatenate([x, z[k]], axis=0)
                else:
                    raise ValueError(op['operation'])
            if not (x.dtype == np.float32 and np.isfinite(x).all()):
                raise ValueError((scene, k, 'finite FP32'))
            if not ah(x) == a['final_fields'][k]:
                raise ValueError((scene, k, 'terminal identity'))
            yield (k, x)
    finally:
        for f in opened:
            f.close()

def load_model(scene, manifest_path=None, path_map=None):
    return dict(iter_fields(scene, manifest_path, path_map))

def assert_parent_matches(scene, fields, manifest_path=None, expected_manifest_SHA256=None):
    """Call before any update; reject old-base starts or missing accumulated edits."""
    p, r = read_manifest(manifest_path or Path(__file__).with_name('mainline.json'))
    if expected_manifest_SHA256 and sha(p) != expected_manifest_SHA256:
        raise ValueError('Mainline version changed; explicitly rebase the iteration')
    a = r['scenes'][scene]
    actual = {k: ah(fields[k]) for k in FIELDS}
    if actual != a['final_fields']:
        raise ValueError('Starting state is not the registered current terminal')
    return {'parent_version': r['version_id'], 'parent_manifest_SHA256': sha(p), 'scene': scene, 'parent_fields': actual, 'parent_state_fingerprint': a['state_fingerprint']}
