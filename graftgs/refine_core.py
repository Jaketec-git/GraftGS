"""Portable final-stage worker, factored from the frozen v4 scientific worker.

The loss, update schedule, selection, children and bounds are unchanged.
Server scheduling and unrelated scene/topology/appearance-network code are excluded.
"""
from pathlib import Path
import os, json, time, math, gc, datetime
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from types import SimpleNamespace
from .assets import file_sha as sha, write_new
from .frequency import blur
from .snapshot import FIELDS
C0=.28209479177387814
def ah(x):return __import__('hashlib').sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def token(pid):
 p=Path('/proc',str(pid),'stat')
 return p.read_text().split(') ')[1].split()[19] if p.exists() else None

def finite(x):
    return bool(torch.isfinite(x).all())
def stats(x):
    x = np.asarray(x)
    return {'n': int(x.size), 'rms': float(np.sqrt(np.mean(x * x))) if x.size else None, 'quantiles': np.quantile(x, [0, 0.5, 0.9, 0.99, 1]).tolist() if x.size else []}
def masked(e, m):
    den = m.sum()
    return (e.abs() * m[None]).sum() / (3 * den + 1e-08)
def rgb8(x):
    return (x.detach().clamp(0, 1) * 255 + 0.5).floor().byte().permute(1, 2, 0).cpu().numpy()
def sample(im, uv, w, h):
    grid = torch.stack([uv[:, 0] * 2 / (w - 1) - 1, uv[:, 1] * 2 / (h - 1) - 1], 1)[None, None]
    return F.grid_sample(im[None], grid, align_corners=True, mode='bilinear', padding_mode='zeros')[0, :, 0, :]

class Session:

    def __init__(self, context):
        self.context = context
        self.spec = context.spec
        self.folder = context.folder
        from .native import GaussianFields as GaussianModel
        from .native import render, render_inpaint
        from .native import camera
        self.begin = time.monotonic()
        self.s = self.spec['scene']
        self.reg = context.reg
        self.a = self.reg['jobs'][self.s]
        a = self.a
        self.context.check()
        write_new(self.folder / 'worker_started.json', {'at': now(), 'PID': os.getpid(), 'token': token(os.getpid()), 'PGID': os.getpgid(0), 'job': self.spec})
        self.times = {}
        t = time.monotonic()
        raw = context.snapshot.load_model(self.s, 'Current')
        self.parent_receipt = context.parent_receipt(raw)
        self.n = len(raw['_xyz'])
        self.candidate, self.protected = self.identities(raw)
        self.g = GaussianModel(3)
        self.g.active_sh_degree = 3
        self.parent = {k: torch.from_numpy(v).cuda().contiguous() for k, v in raw.items()}
        del raw
        gc.collect()
        self.reset()
        self.times['model_load_and_parent_identity_seconds'] = time.monotonic() - t
        self.render = render if a["dataset"] == "360-USID" else render_inpaint
        self.w, self.h = a['job']['image_size']
        self.ref = a['job']['reference_name']
        self.names = list(dict.fromkeys([self.ref] + a['keep_cameras'] + a['display_cameras']))
        self.cams = {n: camera(context.camera_records[n]) for n in self.names}
        self.pipe = SimpleNamespace(debug=False, compute_cov3D_python=False, convert_SHs_python=False)
        self.bg = torch.zeros(3, device='cuda')
        mask = np.asarray(Image.open(a['reference_mask']).convert('L').resize((self.w, self.h), Image.Resampling.NEAREST)) > 0
        self.valid = np.load(a['validity']).astype(bool)
        if not self.valid.shape == mask.shape == (self.h, self.w):
            raise ValueError('Invariant check failed')
        self.mask = mask
        self.M = torch.tensor(binary_dilation(mask, iterations=4) & self.valid, device='cuda')
        self.hole = torch.tensor(mask & self.valid, device='cuda')
        self.D = torch.tensor(mask & binary_erosion(self.valid, structure=np.ones((13, 13), bool), border_value=0), device='cuda')
        J = np.asarray(Image.open(a['reference_path']).convert('RGB').resize((self.w, self.h), Image.Resampling.BICUBIC)).copy().astype(np.float32) / 255
        self.J = torch.from_numpy(J).permute(2, 0, 1).cuda()
        self.HJ = (self.J - blur(self.J, 2)).detach()
        self.initial = {}
        self.depth = {}
        self.K = {}
        self.train = {}
        self.tmask = {}
        t = time.monotonic()
        with torch.no_grad():
            for name in self.names:
                q = self.fwd(name, True)
                self.initial[name] = q['render'].detach()
                self.depth[name] = q['median_depth'][0].detach()
                del q
        for name in a['keep_cameras']:
            inp = a['training_inputs'][name]
            mk = np.asarray(Image.open(inp['mask']).convert('L').resize((self.w, self.h), Image.Resampling.NEAREST)) > 0
            self.tmask[name] = torch.tensor(mk, device='cuda')
            self.K[name] = torch.tensor(self.valid & ~binary_dilation(mk, iterations=8), device='cuda')
            self.train[name] = torch.from_numpy(np.asarray(Image.open(inp['RGB']).convert('RGB').resize((self.w, self.h), Image.Resampling.BICUBIC)).copy()).permute(2, 0, 1).cuda().float() / 255
        self.times['target_and_parent_native_cache_seconds'] = time.monotonic() - t
        if self.spec['mode'] != 'audit':
            self.prepare_support()

    def identities(self, raw):
        from plyfile import PlyData
        a = self.a['identity']
        protected = []
        if a['kind'] == 'inpaint':
            nbase = len(PlyData.read(a['base_ply']['path'], mmap='r')['vertex'].data)
            ids = []
            if a.get('N_ids'):
                ids.extend(np.load(a['N_ids'], allow_pickle=False).astype(np.int64).tolist())
            offset = nbase
            for op in a['operations']:
                with np.load(op['artifact']['path'], allow_pickle=False) as z:
                    if op['operation'] == 'DC_xor':
                        ids.extend(z['indices'].astype(np.int64).tolist())
                    if op['operation'] == 'append_patch':
                        ids.extend(range(offset, offset + len(z['_xyz'])))
                        if a.get('protected_patch_key') and a['protected_patch_key'] in z:
                            protected.extend((z[a['protected_patch_key']].astype(np.int64) + offset).tolist())
                        offset += len(z['_xyz'])
            if not offset == len(raw['_xyz']):
                raise ValueError('Invariant check failed')
        else:
            c = a['chain']
            with np.load(c['base_xor'], allow_pickle=False) as z:
                groups = z['groups']
                ids = np.flatnonzero(groups == 2).tolist()
                offset = len(groups)
            if a['parent_kind'] == 'S13':
                with np.load(c['parent'], allow_pickle=False) as z:
                    ids.extend(range(offset, offset + len(z['_xyz'])))
                    offset += len(z['_xyz'])
            if 'hard_plane' in c:
                with np.load(c['hard_plane'], allow_pickle=False) as z:
                    ids.extend(range(offset, offset + len(z['_xyz'])))
                    offset += len(z['_xyz'])
            if not offset == len(raw['_xyz']):
                raise ValueError('Invariant check failed')
        ids = np.setdiff1d(np.unique(ids), np.unique(protected))
        if not (len(ids) and ids.min() >= 0 and (ids.max() < len(raw['_xyz']))):
            raise ValueError('Invariant check failed')
        return (ids.astype(np.int64), np.array(protected, dtype=np.int64))

    def reset(self):
        for k in FIELDS:
            setattr(self.g, k, self.parent[k])

    def fwd(self, name, depth=False, colors=None):
        args = (self.cams[name], self.g, self.pipe, self.bg)
        kw = dict(kernel_size=0, require_coord=False, require_depth=depth)
        if colors is None:
            return self.render(*args, **kw)
        import inspect
        if 'override_color' in inspect.signature(self.render).parameters:
            return self.render(*args, override_color=colors, **kw)
        dc, rest = (self.g._features_dc, self.g._features_rest)
        try:
            self.g._features_dc = ((colors - 0.5) / C0)[:, None, :]
            self.g._features_rest = torch.zeros_like(rest)
            return self.render(*args, **kw)
        finally:
            self.g._features_dc = dc
            self.g._features_rest = rest

    def project(self, xyz, name):
        c = self.cams[name]
        X = torch.cat([xyz, torch.ones((len(xyz), 1), device='cuda')], 1) @ c.world_view_transform
        uv = torch.stack([self.w / (2 * math.tan(c.FoVx / 2)) * X[:, 0] / X[:, 2] + (self.w - 1) / 2, self.h / (2 * math.tan(c.FoVy / 2)) * X[:, 1] / X[:, 2] + (self.h - 1) / 2], 1)
        q = uv.round().long()
        valid = (X[:, 2] > 0.05) & (q[:, 0] >= 1) & (q[:, 0] < self.w - 1) & (q[:, 1] >= 1) & (q[:, 1] < self.h - 1)
        return (uv, q, valid, X[:, 2])

    def visible(self, xyz, name):
        uv, q, ok, z = self.project(xyz, name)
        ix = ok.nonzero().flatten()
        v = torch.zeros_like(ok)
        d = self.depth[name][q[ix, 1], q[ix, 0]]
        v[ix] = (d > 0) & ((d - z[ix]).abs() / z[ix] < 0.02)
        return (uv, q, v, z)

    def contribution(self, ids, name):
        col = torch.zeros((len(self.g._xyz), 3), device='cuda')
        col[ids] = 1
        with torch.no_grad():
            v = self.fwd(name, colors=col)['render'].mean(0).detach()
        return v

    def hashes(self):
        return {k: ah(getattr(self.g, k).detach().cpu().numpy()) for k in FIELDS}

    def errors(self, x):
        return {'reference_RGB_L1': float(masked(x - self.J, self.hole)), 'reference_highpass_L1': float(masked(x - blur(x, 2) - self.HJ, self.D)), 'reference_detail_pixels': int(self.D.sum())}

    def save_png(self, path, x):
        if not not path.exists():
            raise ValueError('Invariant check failed')
        v = rgb8(x)
        Image.fromarray(v).save(path)
        return {'path': str(path), 'SHA256': sha(path), 'RGB_SHA256': ah(v), 'raw_RGB_SHA256': ah(x.detach().cpu().numpy())}

    def prepare_support(self):
        t = time.monotonic()
        ids = torch.tensor(self.candidate, device='cuda')
        xyz = self.parent['_xyz'][ids]
        uv, q, vis, z = self.visible(xyz, self.ref)
        ix = vis.nonzero().flatten()
        good = torch.zeros_like(vis)
        good[ix] = self.M[q[ix, 1], q[ix, 0]]
        good &= self.parent['_opacity'][ids, 0] > -8
        ids = ids[good]
        if not len(ids):
            raise ValueError('No completion colors have valid visible support')
        uv, q, vis, z = self.visible(self.parent['_xyz'][ids], self.ref)
        err = (self.initial[self.ref] - self.J).abs().mean(0)
        score = err[q[:, 1], q[:, 0]] * torch.sigmoid(self.parent['_opacity'][ids, 0])
        if len(ids) > 200000:
            ids = ids[torch.argsort(score, descending=True, stable=True)[:200000]]
        self.ids = torch.sort(ids).values
        xyz = self.parent['_xyz'][self.ids]
        self.refuv, self.refq, rv, self.refz = self.visible(xyz, self.ref)
        self.votes = torch.zeros(len(self.ids), device='cuda', dtype=torch.int32)
        for name in self.a['keep_cameras']:
            self.votes += self.visible(xyz, name)[2].int()
        self.tangent = torch.ones((len(self.ids), 3), device='cuda')
        self.normal_axis = torch.argmin(self.parent['_scaling'][self.ids], dim=1)
        self.tangent.scatter_(1, self.normal_axis[:, None], 0.0)
        self.extra, self.extra_info = self.make_children()
        self.apply_extra()
        envelope_ids = torch.cat([self.ids, torch.arange(self.n, len(self.g._xyz), device='cuda')])
        if len(self.extra['_xyz']):
            self.g._opacity = torch.cat([self.parent['_opacity'], torch.full_like(self.extra['_opacity'], math.log(0.25 / 0.75))])
        self.envelopes = {}
        self.contr = {}
        self.pairs = {}
        for name in [self.ref] + self.a['keep_cameras']:
            c = self.contribution(envelope_ids, name)
            self.envelopes[name] = F.max_pool2d((c > 1 / 255).float()[None, None], 17, 1, 8)[0, 0].bool()
        self.reset()
        for name in [self.ref] + self.a['keep_cameras']:
            self.contr[name] = self.contribution(self.ids, name)
        refgood = self.contr[self.ref][self.refq[:, 1], self.refq[:, 0]] > 0.25
        for name in self.a['keep_cameras']:
            uv, q, vis, z = self.visible(xyz, name)
            ix = vis.nonzero().flatten()
            ok = torch.zeros_like(vis)
            ok[ix] = (self.contr[name][q[ix, 1], q[ix, 0]] > 0.25) & self.tmask[name][q[ix, 1], q[ix, 0]]
            ok &= refgood
            ind = ok.nonzero().flatten()
            if len(ind) > 2048:
                ind = ind[torch.linspace(0, len(ind) - 1, 2048, device='cuda').long()]
            self.pairs[name] = (self.refuv[ind], uv[ind])
        self.times['support_and_fixed_correspondence_seconds'] = time.monotonic() - t
        self.support_info = {'completion_identity_count': len(self.candidate), 'protected_patch_count': len(self.protected), 'selected_colors': len(self.ids), 'visible_in_two_training_views': int((self.votes >= 2).sum()), 'reference_support_pixels': int(self.hole.sum()), 'detail_support_pixels': int(self.D.sum()), 'correspondence_counts': {n: len(p[0]) for n, p in self.pairs.items()}, 'extra': self.extra_info, 'selection_uses_test_RGB': False, 'estimated_surface_not_GT': True}
        write_new(self.folder / 'support.json', self.support_info)
        np.savez_compressed(self.folder / 'selection.npz', indices=self.ids.cpu().numpy(), normal_axis=self.normal_axis.cpu().numpy(), **{'extra' + k: v.cpu().numpy() for k, v in self.extra.items()}, **{n + '_ref': p[0].cpu().numpy() for n, p in self.pairs.items()}, **{n + '_view': p[1].cpu().numpy() for n, p in self.pairs.items()})

    def make_children(self):
        ids = self.ids.cpu().numpy()
        xyz = self.parent['_xyz'][self.ids].cpu().numpy()
        sc = self.parent['_scaling'][self.ids].exp().cpu().numpy()
        rot = self.parent['_rotation'][self.ids].cpu().numpy()
        order = np.argsort(sc, axis=1)
        normaxis = order[:, 0]
        mats = Rotation.from_quat(rot[:, [1, 2, 3, 0]]).as_matrix()
        normal = mats[np.arange(len(ids)), :, normaxis]
        depth = self.refz.cpu().numpy()
        thin = (sc[np.arange(len(ids)), order[:, 0]] / sc[np.arange(len(ids)), order[:, 1]] < 0.25) & (self.votes.cpu().numpy() >= 2)
        eligible = np.flatnonzero(thin)
        coherent = np.zeros(len(ids), bool)
        if len(eligible) >= 5:
            tree = cKDTree(xyz[eligible])
            dist, nei = tree.query(xyz[eligible], k=min(9, len(eligible)), workers=1)
            nei = eligible[nei[:, 1:]]
            dist = dist[:, 1:]
            disp = xyz[nei] - xyz[eligible, None]
            dot = np.abs((normal[nei] * normal[eligible, None]).sum(2))
            offset = np.abs((disp * normal[eligible, None]).sum(2))
            compatible = (dot > 0.9) & (offset < 0.005 * depth[eligible, None]) & (dist < np.maximum(sc[eligible].max(1) * 3, 0.02 * depth[eligible])[:, None])
            coherent[eligible] = compatible.sum(1) >= 4
        src = np.flatnonzero(thin & coherent)
        q = self.refq.cpu().numpy()
        err = (self.initial[self.ref] - self.J).abs().mean(0).cpu().numpy()
        score = err[q[:, 1], q[:, 0]]
        if len(src) > 12000:
            src = src[np.argsort(-score[src], kind='stable')[:12000]]
        src = np.sort(src)
        count = 4 * len(src)
        extra = {k: self.parent[k][:0].clone() for k in FIELDS}
        if count:
            off = np.array([[-0.25, -0.25], [-0.25, 0.25], [0.25, -0.25], [0.25, 0.25]])
            t1 = mats[src, :, order[src, 1]]
            t2 = mats[src, :, order[src, 2]]
            delta = off[None, :, 0, None] * t1[:, None] * sc[src, order[src, 1], None, None] + off[None, :, 1, None] * t2[:, None] * sc[src, order[src, 2], None, None]
            positions = (xyz[src, None] + delta).reshape(-1, 3).astype(np.float32)
            sid = torch.tensor(np.repeat(ids[src], 4), device='cuda')
            extra = {k: self.parent[k][sid].clone() for k in FIELDS}
            extra['_xyz'] = torch.from_numpy(positions).cuda()
            es = np.repeat(sc[src], 4, axis=0)
            axes = np.repeat(normaxis[src], 4)
            es *= 0.45
            es[np.arange(count), axes] = np.minimum(np.repeat(sc[src, normaxis[src]], 4), np.repeat(depth[src], 4) * 1e-05)
            extra['_scaling'] = torch.from_numpy(np.log(es).astype(np.float32)).cuda()
            extra['_opacity'] = torch.full((count, 1), math.log(0.02 / 0.98), device='cuda')
            extra['_features_rest'] = torch.zeros_like(extra['_features_rest'])
            extra['filter_3D'] = torch.zeros_like(extra['filter_3D'])
            residual = np.abs(((positions.reshape(-1, 4, 3) - xyz[src, None]) * normal[src, None]).sum(2)) / depth[src, None]
            maxdist = float(residual.max())
        else:
            maxdist = 0.0
        return (extra, {'source_points': len(src), 'new_points': count, 'thin_multiview_candidates': int(thin.sum()), 'locally_coherent_sources': int(coherent.sum()), 'source_indices': ids[src].tolist(), 'max_child_center_relative_source_plane_distance': maxdist, 'support': 'current thin source covariance tangent planes, >=2 training visibility votes and >=4 compatible completion neighbours; model estimate, not measured GT', 'old_points_hidden': 0})

    def apply_extra(self):
        self.reset()
        for k in FIELDS:
            setattr(self.g, k, torch.cat([self.parent[k], self.extra[k]], 0))

    def apply_params(self, arm, p):
        dc = self.parent['_features_dc'].index_copy(0, self.ids, self.parent['_features_dc'][self.ids] + p['color'][:, None, :] / C0)
        self.g._features_dc = dc
        if arm == 'MaterialFit':
            self.g._scaling = self.parent['_scaling'].index_copy(0, self.ids, self.parent['_scaling'][self.ids] + p['tangent'] * self.tangent)
            self.g._opacity = self.parent['_opacity'].index_copy(0, self.ids, self.parent['_opacity'][self.ids] + p['opacity'])
        if arm == 'SurfaceCapacity':
            self.g._features_dc = torch.cat([dc, self.extra['_features_dc'] + p['extra_color'][:, None, :] / C0])
            self.g._scaling = torch.cat([self.parent['_scaling'], self.extra['_scaling'] + p['extra_tangent'] * self.extra_tangent])
            self.g._opacity = torch.cat([self.parent['_opacity'], p['extra_opacity']])

    def diagnostics(self, arm, p):
        with torch.no_grad():
            self.apply_params(arm, p)
            ref = self.fwd(self.ref)['render']
            e = self.errors(ref)
            changes = []
            pairs = []
            for name in self.a['keep_cameras']:
                out = self.fwd(name)['render']
                d = out - self.initial[name]
                outside = ~self.envelopes[name]
                changes.append({'camera': name, 'background_MAE': float(masked(d, self.K[name])), 'background_max': float(d[:, self.K[name]].abs().max()) if self.K[name].any() else 0.0, 'outside_contribution_MAE': float(masked(d, outside)), 'outside_contribution_max': float(d[:, outside].abs().max()) if outside.any() else 0.0})
                ru, vu = self.pairs[name]
                if len(ru):
                    pairs.append(float((sample(ref - self.initial[self.ref], ru, self.w, self.h) - sample(d, vu, self.w, self.h)).abs().mean()))
            return {**e, 'background': changes, 'fixed_pair_increment_MAE': float(np.mean(pairs)) if pairs else None, 'color_increment_RGB': stats(p['color'].cpu().numpy()), 'extra_color_increment_RGB': stats(p['extra_color'].cpu().numpy()) if 'extra_color' in p else None}

    def run_arm(self, arm, steps, preflight):
        self.reset()
        torch.manual_seed(0)
        torch.cuda.manual_seed_all(0)
        np.random.seed(0)
        if not self.hashes() == self.a['parent_fields']:
            raise ValueError('Each independent arm must start at whole current terminal')
        cfg = self.reg['protocol']['arms'][arm]
        p = {'color': torch.zeros((len(self.ids), 3), device='cuda', requires_grad=True)}
        param_groups = [{'params': [p['color']], 'lr': cfg['lr_color']}]
        if arm == 'MaterialFit':
            p.update(tangent=torch.zeros((len(self.ids), 3), device='cuda', requires_grad=True), opacity=torch.zeros((len(self.ids), 1), device='cuda', requires_grad=True))
            param_groups.extend([{'params': [p['tangent']], 'lr': cfg['lr_tangent']}, {'params': [p['opacity']], 'lr': cfg['lr_opacity']}])
        if arm == 'SurfaceCapacity':
            self.apply_extra()
            n = len(self.extra['_xyz'])
            p.update(extra_color=torch.zeros((n, 3), device='cuda', requires_grad=True), extra_tangent=torch.zeros((n, 3), device='cuda', requires_grad=True), extra_opacity=self.extra['_opacity'].clone().requires_grad_())
            self.extra_tangent = torch.ones((n, 3), device='cuda')
            self.extra_tangent.scatter_(1, self.extra['_scaling'].argmin(1)[:, None], 0.0)
            param_groups.extend([{'params': [p['extra_color']], 'lr': cfg['lr_extra_color']}, {'params': [p['extra_tangent']], 'lr': cfg['lr_extra_tangent']}, {'params': [p['extra_opacity']], 'lr': cfg['lr_extra_opacity']}])
        opt = torch.optim.Adam(param_groups, betas=(0.9, 0.999), eps=1e-08, weight_decay=0)
        self.apply_params(arm, p)
        with torch.no_grad():
            zero = self.fwd(self.ref)['render']
            zero_change = float((zero - self.initial[self.ref]).abs().max())
            if arm != 'SurfaceCapacity':
                if not torch.equal(zero, self.initial[self.ref]):
                    raise ValueError('Zero change must render identically')
        fn = self.folder / (arm + '_curve.jsonl')
        if not not fn.exists():
            raise ValueError('Invariant check failed')
        grad = []
        times = {'reference_forward_seconds': 0.0, 'training_forward_seconds': 0.0, 'loss_backward_update_seconds': 0.0}
        start = time.monotonic()
        with fn.open('x') as log:
            for step in range(1, steps + 1):
                if step % 50 == 1:
                    self.context.check()
                name = self.a['keep_cameras'][(step - 1) % len(self.a['keep_cameras'])]
                opt.zero_grad(set_to_none=True)
                self.apply_params(arm, p)
                torch.cuda.synchronize()
                t = time.monotonic()
                rr = self.fwd(self.ref)['render']
                torch.cuda.synchronize()
                times['reference_forward_seconds'] += time.monotonic() - t
                t = time.monotonic()
                rv = self.fwd(name)['render']
                torch.cuda.synchronize()
                times['training_forward_seconds'] += time.monotonic() - t
                t = time.monotonic()
                lr = masked(rr - self.J, self.hole)
                lh = masked(rr - blur(rr, 2) - self.HJ, self.D)
                lb = masked(rv - self.train[name], self.K[name])
                lp = 0.5 * (masked(rr - self.initial[self.ref], ~self.envelopes[self.ref]) + masked(rv - self.initial[name], ~self.envelopes[name]))
                ru, vu = self.pairs[name]
                lm = (sample(rr - self.initial[self.ref], ru, self.w, self.h) - sample(rv - self.initial[name], vu, self.w, self.h)).abs().mean() if len(ru) else p['color'].sum() * 0
                amp = p['color'].square().mean()
                shape = amp * 0
                if arm == 'MaterialFit':
                    shape = (p['tangent'] * self.tangent).square().mean() + p['opacity'].square().mean()
                if arm == 'SurfaceCapacity' and len(p['extra_color']):
                    amp = amp + p['extra_color'].square().mean()
                    shape = (p['extra_tangent'] * self.extra_tangent).square().mean() + (torch.sigmoid(p['extra_opacity']) - 0.02).square().mean()
                loss = lr + 0.5 * lh + 3 * lb + 20 * lp + 2 * lm + 0.005 * amp + 0.01 * shape
                if not finite(loss):
                    raise ValueError((self.s, arm, step, 'nonfinite loss'))
                loss.backward()
                for key, x in p.items():
                    if not (x.grad is not None and finite(x.grad)):
                        raise ValueError((self.s, arm, step, key, 'nonfinite/missing gradient'))
                if step in [1, 50, 250, 1000]:
                    grad.append({'step': step, 'gradient_RMS': {k: float(x.grad.square().mean().sqrt()) if x.numel() else None for k, x in p.items()}})
                opt.step()
                with torch.no_grad():
                    p['color'].clamp_(-0.25, 0.25)
                    if arm == 'MaterialFit':
                        p['tangent'].clamp_(-math.log(1.15), math.log(1.15))
                        p['opacity'].clamp_(-0.35, 0.35)
                    if arm == 'SurfaceCapacity':
                        p['extra_color'].clamp_(-0.35, 0.35)
                        p['extra_tangent'].clamp_(-math.log(1.25), math.log(1.25))
                        p['extra_opacity'].clamp_(math.log(0.0001 / 0.9999), math.log(0.25 / 0.75))
                torch.cuda.synchronize()
                times['loss_backward_update_seconds'] += time.monotonic() - t
                row = {'step': step, 'camera': name, 'ref_RGB': float(lr), 'ref_HP': float(lh), 'background': float(lb), 'preserve': float(lp), 'multiview_increment': float(lm), 'amplitude': float(amp), 'shape_amplitude': float(shape), 'total': float(loss), 'pair_samples': len(ru)}
                log.write(json.dumps(row) + '\n')
                if step % 25 == 0:
                    log.flush()
                    print(self.s, arm, step, 'ref', round(float(lr), 6), flush=True)
                del loss, rr, rv, lr, lh, lb, lp, lm, amp, shape
        training = time.monotonic() - start
        if arm == 'SurfaceCapacity' and len(p['extra_color']):
            if not any((x['gradient_RMS'].get('extra_color', 0) > 0 for x in grad)):
                raise ValueError('Added points must have nonzero color gradients')
        t = time.monotonic()
        diag = self.diagnostics(arm, p)
        diagtime = time.monotonic() - t
        self.apply_params(arm, p)
        final = {k: getattr(self.g, k).detach() for k in FIELDS}
        for k, x in final.items():
            if not finite(x):
                raise ValueError((arm, k))
        permitted = {'_features_dc'} | ({'_scaling', '_opacity'} if arm == 'MaterialFit' else set())
        unselected = torch.ones(self.n, dtype=torch.bool, device='cuda')
        unselected[self.ids] = False
        for k in FIELDS:
            if k not in permitted:
                if not torch.equal(final[k][:self.n], self.parent[k]):
                    raise ValueError(('frozen field changed', arm, k))
            elif not torch.equal(final[k][:self.n][unselected], self.parent[k][unselected]):
                raise ValueError(('nonselected field changed', arm, k))
        if arm == 'MaterialFit':
            if not torch.equal(final['_scaling'][self.ids].gather(1, self.normal_axis[:, None]), self.parent['_scaling'][self.ids].gather(1, self.normal_axis[:, None])):
                raise ValueError('Invariant check failed')
        record = {'complete': True, 'scene': self.s, 'arm': arm, 'updates': steps, 'preflight_only': preflight, 'parent': self.parent_receipt, 'parent_zero_max_change': zero_change, 'selected_points': len(self.ids), 'new_points': len(self.extra['_xyz']) if arm == 'SurfaceCapacity' else 0, 'support': self.support_info, 'training_seconds': training, 'seconds_per_step': training / steps, 'timing_breakdown': times, 'diagnostics_seconds': diagtime, 'diagnostics': diag, 'gradients': grad, 'frozen_checks': True, 'geometry_centers_and_rotations_fixed_during_training': True, 'no_test_GT_RGB': True, 'no_new_image_PP': True, 'peak_allocated_MiB': torch.cuda.max_memory_allocated() / 1024 ** 2, 'images': {}}
        if not preflight:
            t = time.monotonic()
            data = {'indices': self.ids.cpu().numpy(), 'DC_values': final['_features_dc'][self.ids].cpu().numpy(), 'mainline_SHA256': np.array(self.reg['mainline_SHA256']), 'scene': np.array(self.s), 'arm': np.array(arm), 'normal_axis': self.normal_axis.cpu().numpy()}
            if arm == 'MaterialFit':
                data.update(scale_values=final['_scaling'][self.ids].cpu().numpy(), opacity_values=final['_opacity'][self.ids].cpu().numpy())
            if arm == 'SurfaceCapacity':
                data.update({'extra' + k: x[self.n:].cpu().numpy() for k, x in final.items()})
            cp = self.folder / (arm + '_terminal.npz')
            if not not cp.exists():
                raise ValueError('Invariant check failed')
            np.savez_compressed(cp, **data)
            record.update(compact_model=str(cp), compact_SHA256=sha(cp), compact_bytes=cp.stat().st_size, final_fields=self.hashes())
            with torch.no_grad():
                for name in self.a['display_cameras']:
                    record['images'][name] = self.save_png(self.folder / (arm + '__' + name + '.png'), self.fwd(name)['render'])
            record['saving_and_identity_seconds'] = time.monotonic() - t
        write_new(self.folder / (arm + '_complete.json'), record)
        del opt, p, final
        self.reset()
        gc.collect()
        torch.cuda.empty_cache()
        return record
