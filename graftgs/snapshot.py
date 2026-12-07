"""Exact checkpoint reconstruction with explicit artifact and terminal validation."""
from pathlib import Path
import hashlib
from .assets import read_json, AssetStore
FIELDS = ('_xyz', '_features_dc', '_features_rest', '_opacity', '_scaling', '_rotation', 'filter_3D')

class Snapshot:
    def __init__(self, root=None, asset_dir=None, path_map=None):
        self.root = Path(root or Path(__file__).resolve().parents[1]).resolve()
        self.index = read_json(self.root/'models/index.json')
        if self.index['schema'] != 'graftgs_visual_snapshot_v1':
            raise ValueError('Unsupported model index')
        lock = read_json(self.root/'models/assets.lock.json')['assets']
        extra = self.root/'models/inputs.lock.json'
        if extra.exists():
            lock = {**lock, **read_json(extra)['assets']}
        self.store = AssetStore(lock, asset_dir or self.root/'assets', path_map)
        self.mapping = self.store
        self.np = None
        self.parent_loader = None
    def asset(self, digest):
        return self.store[digest]
    def initialize_loader(self):
        if self.parent_loader is None:
            import numpy as np
            from . import parent
            self.np = np
            self.parent_loader = parent
    def array_sha(self, array):
        return hashlib.sha256(self.np.ascontiguousarray(array).tobytes()).hexdigest()
    def variants(self, scene, requested):
        if scene not in self.index['scenes']:
            raise KeyError('Unknown scene: ' + scene)
        names = self.index['variants'] if requested == 'all' else [requested]
        if any((name not in self.index['variants'] for name in names)):
            raise ValueError('Unknown variant; choose an explicitly registered variant')
        return names
    def iter_fields(self, scene, requested):
        """Yield (variant, field, array) after checking exact terminal bytes."""
        self.initialize_loader()
        np = self.np
        variants = self.variants(scene, requested)
        entry = self.index['scenes'][scene]
        manifest = self.asset(self.index['parent_manifest_SHA256'])
        opened = {}
        try:
            for name in variants:
                if name == 'Current':
                    continue
                info = entry['variants'][name]
                z = np.load(self.asset(info['artifact_SHA256']), allow_pickle=False)
                opened[name] = z
                if str(z['scene']) != scene or str(z['arm']) != name or str(z['mainline_SHA256']) != self.index['parent_manifest_SHA256']:
                    raise ValueError('Compact-model identity/parent mismatch: ' + scene + '/' + name)
                ids = z['indices']
                if ids.ndim != 1 or not np.issubdtype(ids.dtype, np.integer) or len(np.unique(ids)) != len(ids) or (len(ids) and ids.min() < 0):
                    raise ValueError('Invalid selected point identities')
            for field, parent in self.parent_loader.iter_fields(scene, manifest, self.mapping):
                if parent.dtype != np.float32 or not np.isfinite(parent).all() or self.array_sha(parent) != entry['variants']['Current']['fields_SHA256'][field]:
                    raise ValueError('Registered complete parent does not match: ' + scene + '/' + field)
                for name in variants:
                    if name == 'Current':
                        out = parent
                    else:
                        z = opened[name]
                        ids = z['indices']
                        if len(ids) and ids.max() >= len(parent):
                            raise ValueError('Point index exceeds registered parent')
                        out = parent.copy()
                        replacements = {'_features_dc': 'DC_values', '_scaling': 'scale_values', '_opacity': 'opacity_values'}
                        item = replacements.get(field)
                        if item and item in z:
                            value = z[item]
                            if value.dtype != np.float32 or value.shape != out[ids].shape:
                                raise ValueError('Replacement field shape/dtype mismatch')
                            out[ids] = value
                        if 'extra' + field in z:
                            extra = z['extra' + field]
                            if extra.dtype != np.float32 or extra.shape[1:] != out.shape[1:]:
                                raise ValueError('Appended field shape/dtype mismatch')
                            out = np.concatenate([out, extra], axis=0)
                    if not np.isfinite(out).all() or self.array_sha(out) != entry['variants'][name]['fields_SHA256'][field]:
                        raise ValueError('Terminal field SHA256 mismatch: ' + scene + '/' + name + '/' + field)
                    yield (name, field, out)
        finally:
            for z in opened.values():
                z.close()
    def load_model(self, scene, variant):
        if variant == 'all':
            raise ValueError('load_model requires one explicit variant')
        return {field: arr for _, field, arr in self.iter_fields(scene, variant)}
