"""Versioned CPU loader for the seven scene-specific research candidates.

No training, rendering, parameter updates, automatic downloads, or implicit fallback.
Dependencies may be relocated using a JSON map from SHA256 to local file path.
"""
from pathlib import Path
import hashlib, json, zipfile
import numpy as np
from plyfile import PlyData
FIELDS = ('_xyz', '_features_dc', '_features_rest', '_opacity', '_scaling', '_rotation', 'filter_3D')

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 ** 2), b''):
            h.update(b)
    return h.hexdigest()

def array_sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def resolve(record, root, path_map):
    return Path(path_map[record['SHA256']])

def ply_field(v, name):
    if name == '_xyz':
        return np.column_stack([v[k] for k in ('x', 'y', 'z')])
    if name == '_features_dc':
        return np.column_stack([v['f_dc_' + str(i)] for i in range(3)])[:, None, :]
    if name == '_features_rest':
        c = sorted((n for n in v.dtype.names if n.startswith('f_rest_')), key=lambda n: int(n[7:]))
        return np.column_stack([v[n] for n in c]).reshape(len(v), 3, -1).transpose(0, 2, 1)
    if name == '_opacity':
        return v['opacity'][:, None]
    if name == 'filter_3D':
        return v['filter_3D'][:, None]
    if name == '_scaling':
        return np.column_stack([v['scale_' + str(i)] for i in range(3)])
    if name == '_rotation':
        return np.column_stack([v['rot_' + str(i)] for i in range(4)])
    raise ValueError(name)

def iter_fields(scene, manifest_path, path_map=None):
    """Yield validated FP32 native fields; compare each stage before composing next."""
    manifest_path = Path(manifest_path)
    reg = json.loads(manifest_path.read_text(encoding='utf8'))
    a = reg['scenes'][scene]
    artifacts = reg['artifacts']
    path_map = path_map or {}
    paths = {k: resolve(artifacts[v], manifest_path.parent, path_map) for k, v in a['chain'].items()}
    vertices = PlyData.read(paths['base_ply'], mmap='r')['vertex'].data
    with zipfile.ZipFile(paths['base_xor']) as z:
        mf = json.loads(z.read('model_manifest.json'))
    opened = []
    try:
        for key in ('base_xor', 'parent', 'polish', 'hard_plane'):
            if key in paths:
                f = np.load(paths[key], allow_pickle=False)
                opened.append(f)
                paths[key] = f
        base, prev, polish = (paths[k] for k in ('base_xor', 'parent', 'polish'))
        origin = base['origin']
        nn = np.flatnonzero(base['groups'] == 2)
        for key in FIELDS:
            b = np.ascontiguousarray(ply_field(vertices, key)[origin], dtype=np.float32)
            bits = np.ascontiguousarray(base[key].transpose()).view(np.uint32).reshape(b.shape)
            x = np.bitwise_xor(bits, b.view(np.uint32)).view(np.float32)
            if not array_sha(x) == mf['fields'][key]['SHA256']:
                raise ValueError(('base', scene, key))
            del b, bits
            if a['parent_kind'] == 'DGH':
                if key == '_features_dc':
                    x[nn] = np.bitwise_xor(x[nn].view(np.uint32), prev['color_uint32_xor']).view(np.float32)
            elif a['parent_kind'] == 'S13':
                if key == '_opacity':
                    x[prev['hidden_original_indices']] = -12.0
                x = np.concatenate([x, prev[key]], 0)
            else:
                raise ValueError(a['parent_kind'])
            if not array_sha(x) == a['parent_fields'][key]:
                raise ValueError(('parent', scene, key))
            if key == '_features_dc':
                x[polish['indices']] = polish['DC_values']
            if not array_sha(x) == a['polish_fields'][key]:
                raise ValueError(('polish', scene, key))
            if 'hard_plane' in paths:
                new = paths['hard_plane']
                if key == '_opacity':
                    x[new['hidden_indices']] = -12.0
                x = np.concatenate([x, new[key]], 0)
            if not np.isfinite(x).all():
                raise ValueError(('non-finite', scene, key))
            if not array_sha(x) == a['final_fields'][key]:
                raise ValueError(('terminal', scene, key))
            yield (key, x)
    finally:
        for f in opened:
            f.close()

def load_model(scene, manifest_path, path_map=None):
    """Return seven FP32 arrays in the original GaussianModel field convention."""
    return dict(iter_fields(scene, manifest_path, path_map))
