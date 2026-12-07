"""Versioned CPU loader for the seven scene-specific research candidates.

No training, rendering, parameter updates, automatic downloads, or implicit fallback.
Dependencies may be relocated using a JSON map from SHA256 to local file path.
"""
from pathlib import Path
import argparse, hashlib, json, os, time, zipfile
import numpy as np
from plyfile import PlyData

FIELDS = ('_xyz', '_features_dc', '_features_rest', '_opacity', '_scaling', '_rotation', 'filter_3D')

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(b)
    return h.hexdigest()

def array_sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def resolve(record, root, path_map):
    p = Path(path_map.get(record['SHA256'], record['path']))
    if not p.is_absolute():
        p = root / p
    if not p.is_file():
        raise FileNotFoundError(f"Missing dependency: {p}; expected SHA256 {record['SHA256']}")
    if sha(p) != record['SHA256']:
        raise ValueError(f'SHA256 mismatch: {p}')
    return p

def ply_field(v, name):
    if name == '_xyz': return np.column_stack([v[k] for k in ('x', 'y', 'z')])
    if name == '_features_dc': return np.column_stack([v['f_dc_'+str(i)] for i in range(3)])[:, None, :]
    if name == '_features_rest':
        c = sorted((n for n in v.dtype.names if n.startswith('f_rest_')), key=lambda n: int(n[7:]))
        return np.column_stack([v[n] for n in c]).reshape(len(v), 3, -1).transpose(0, 2, 1)
    if name == '_opacity': return v['opacity'][:, None]
    if name == 'filter_3D': return v['filter_3D'][:, None]
    if name == '_scaling': return np.column_stack([v['scale_'+str(i)] for i in range(3)])
    if name == '_rotation': return np.column_stack([v['rot_'+str(i)] for i in range(4)])
    raise ValueError(name)

def iter_fields(scene, manifest_path, path_map=None):
    """Yield validated FP32 native fields; compare each stage before composing next."""
    manifest_path = Path(manifest_path); reg = json.loads(manifest_path.read_text(encoding='utf8'))
    a = reg['scenes'][scene]; artifacts = reg['artifacts']; path_map = path_map or {}
    paths = {k: resolve(artifacts[v], manifest_path.parent, path_map) for k, v in a['chain'].items()}
    vertices = PlyData.read(paths['base_ply'], mmap='r')['vertex'].data
    with zipfile.ZipFile(paths['base_xor']) as z:
        mf = json.loads(z.read('model_manifest.json'))
    opened = []
    try:
        for key in ('base_xor', 'parent', 'polish', 'hard_plane'):
            if key in paths:
                f = np.load(paths[key], allow_pickle=False); opened.append(f); paths[key] = f
        base, prev, polish = (paths[k] for k in ('base_xor', 'parent', 'polish'))
        origin = base['origin']; nn = np.flatnonzero(base['groups'] == 2)
        for key in FIELDS:
            b = np.ascontiguousarray(ply_field(vertices, key)[origin], dtype=np.float32)
            bits = np.ascontiguousarray(base[key].transpose()).view(np.uint32).reshape(b.shape)
            x = np.bitwise_xor(bits, b.view(np.uint32)).view(np.float32)
            assert array_sha(x) == mf['fields'][key]['SHA256'], ('base', scene, key)
            del b, bits
            if a['parent_kind'] == 'DGH':
                if key == '_features_dc':
                    x[nn] = np.bitwise_xor(x[nn].view(np.uint32), prev['color_uint32_xor']).view(np.float32)
            elif a['parent_kind'] == 'S13':
                if key == '_opacity': x[prev['hidden_original_indices']] = -12.
                x = np.concatenate([x, prev[key]], 0)
            else: raise ValueError(a['parent_kind'])
            assert array_sha(x) == a['parent_fields'][key], ('parent', scene, key)
            if key == '_features_dc': x[polish['indices']] = polish['DC_values']
            assert array_sha(x) == a['polish_fields'][key], ('polish', scene, key)
            if 'hard_plane' in paths:
                new = paths['hard_plane']
                if key == '_opacity': x[new['hidden_indices']] = -12.
                x = np.concatenate([x, new[key]], 0)
            assert np.isfinite(x).all(), ('non-finite', scene, key)
            assert array_sha(x) == a['final_fields'][key], ('terminal', scene, key)
            yield key, x
    finally:
        for f in opened: f.close()

def load_model(scene, manifest_path, path_map=None):
    """Return seven FP32 arrays in the original GaussianModel field convention."""
    return dict(iter_fields(scene, manifest_path, path_map))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default=str(Path(__file__).parent/'release.json'))
    parser.add_argument('--scene', default='all')
    parser.add_argument('--path-map', help='JSON SHA256 -> absolute file path, for moved dependencies')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--receipt', help='Write a new receipt; existing files are never overwritten')
    args = parser.parse_args(); reg = json.loads(Path(args.manifest).read_text(encoding='utf8'))
    if args.list:
        print(json.dumps({s: a['status'] for s, a in reg['scenes'].items()}, ensure_ascii=False, indent=2)); return
    if not args.verify: parser.error('Use --list or --verify. There is no implicit training or rendering.')
    if hasattr(os, 'sched_setaffinity'): os.sched_setaffinity(0, {0})
    path_map = json.loads(Path(args.path_map).read_text()) if args.path_map else {}
    scenes = list(reg['scenes']) if args.scene == 'all' else [args.scene]
    start = time.monotonic(); results = {}
    for scene in scenes:
        row = {}; counts = set()
        for key, arr in iter_fields(scene, args.manifest, path_map):
            row[key] = {'shape':list(arr.shape), 'SHA256':array_sha(arr)}; counts.add(len(arr)); del arr
        assert len(counts) == 1
        results[scene] = {'point_count':counts.pop(), 'seven_fields':row, 'finite':True}
        print('VERIFIED '+scene, flush=True)
    out = {'complete':True, 'version_id':reg['version_id'], 'manifest_SHA256':sha(args.manifest), 'loader_SHA256':sha(__file__), 'models':results, 'model_count':len(results), 'new_updates':0, 'new_renderings':0, 'GPU_used':False, 'CPU_affinity':list(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None, 'seconds':time.monotonic()-start}
    if args.receipt:
        with Path(args.receipt).open('x', encoding='utf8') as f: json.dump(out,f,ensure_ascii=False,indent=2)
    print(json.dumps({'complete':True, 'model_count':len(results), 'seconds':out['seconds']}))

if __name__ == '__main__': main()
