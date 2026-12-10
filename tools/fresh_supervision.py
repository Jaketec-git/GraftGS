"""Port the fixed A5P surface projection and visibility rules to declared scenes."""
from pathlib import Path
import hashlib
from graftgs.fresh import read,sha,write_new as write
ARM='valid'
ROOT=None
def locations(job):
    root=Path(job['root'])
    return root,Path(job['data']),Path(job['model']),root/'e1'

import sys
import cv2
import numpy as np
from PIL import Image


def image(path, size, mask=False):
    im = Image.open(path).convert('L' if mask else 'RGB')
    if im.size != size:
        im = im.resize(size, Image.Resampling.NEAREST if mask else Image.Resampling.BILINEAR)
    return np.asarray(im)


def project(xyz, colors, K, c2w, w, h):
    camera = (xyz - c2w[:3,3]) @ c2w[:3,:3]
    z = camera[:,2]
    uv = camera @ K.T
    finite = np.isfinite(uv).all(1) & (z > 0)
    ij = np.zeros((len(z),2),dtype=np.int64)
    ij[finite] = np.floor(uv[finite,:2] / z[finite,None]).astype(np.int64)
    keep = finite & (ij[:,0] >= 0) & (ij[:,0] < w) & (ij[:,1] >= 0) & (ij[:,1] < h)
    ids = np.flatnonzero(keep)
    dst = ij[ids,1] * w + ij[ids,0]
    depth = np.full(h*w,np.inf,dtype=np.float32)
    np.minimum.at(depth,dst,z[ids].astype(np.float32))
    front = z[ids] <= depth[dst] + 1e-5*np.maximum(depth[dst],1)
    ids, dst = ids[front], dst[front]
    count = np.bincount(dst,minlength=w*h)
    rgb = np.zeros((h*w,3),dtype=np.float32)
    for c in range(3):
        rgb[:,c] = np.bincount(dst,weights=colors[ids,c],minlength=w*h)/np.maximum(count,1)
    hit = np.isfinite(depth)
    depth[~hit] = 0
    return rgb.reshape(h,w,3), depth.reshape(h,w), hit.reshape(h,w)


def assemble_refined(job):
    base, data, model, a5p = locations(job)
    dest = data / 'refined_images'
    dest.mkdir(exist_ok=True)
    predicted = ROOT / 'runtime/base/refine_model/output' / job['scene']
    for name in job['train_names'] + job['test_names']:
        dst = dest / name
        if dst.exists() or dst.is_symlink():
            continue
        if name in job['train_names']:
            p = predicted / name
            if not p.exists():raise FileNotFoundError(p)
            original = Image.open(data/'images'/name)
            im = Image.open(p).convert('RGB')
            if im.size != original.size:
                im = im.resize(original.size,Image.Resampling.BICUBIC)
            im.save(dst,quality=95,subsampling=0)
        else:
            dst.symlink_to((data/'images'/name).resolve())


def prepare(job):
    base, data, model, a5p = locations(job)
    for folder in ['supervision_rgb','supervision_weights','projected_depth']:
        (data/folder).mkdir(exist_ok=True)
    depth = np.load(data/('completed_depth_'+job['reference_name']+'.npy'))
    h,w = depth.shape
    if [w,h] != job['image_size']:raise ValueError('Completed depth grid differs from the frozen camera')
    mask = image(data/'reference/mask_dilate'/(job['reference_name']+'.png'),(w,h),True) > 0
    if not (np.isfinite(depth).all() and np.all(depth[mask] > 0)):raise ValueError('Invalid completed reference depth')
    refpath = Path(read(data/'scene_manifest.json')['reference_path'])
    legal = image(refpath,(w,h)).astype(np.float32)/255
    scale = 4
    d4 = cv2.resize(depth,(w*scale,h*scale),interpolation=cv2.INTER_LINEAR)
    m4 = cv2.resize(mask.astype(np.uint8),(w*scale,h*scale),interpolation=cv2.INTER_NEAREST)>0
    legal4 = cv2.resize(legal,(w*scale,h*scale),interpolation=cv2.INTER_LINEAR)
    yy,xx = np.where(m4 & np.isfinite(d4) & (d4>0))
    colors = legal4[yy,xx]
    matrices = model/'train/ours_300'
    K = np.load(matrices/'intri'/(job['reference_name']+'.npy'))
    c2w = np.load(matrices/'c2w'/(job['reference_name']+'.npy'))
    K4 = K.copy();K4[:2] *= scale
    xyz = (np.c_[xx,yy,np.ones(len(xx))] @ np.linalg.inv(K4).T)*d4[yy,xx,None]
    xyz = xyz @ c2w[:3,:3].T + c2w[:3,3]
    for name in job['train_names']:
        stem = Path(name).stem
        kt = np.load(matrices/'intri'/(stem+'.npy'))
        ct = np.load(matrices/'c2w'/(stem+'.npy'))
        warped, projected, hit = project(xyz,colors,kt,ct,w,h)
        if ARM=='valid':
            from valid_region import array
            hit &= array(); projected[~array()]=0
        np.save(data/'projected_depth'/(stem+'.npy'),projected)
        # GPU visibility determines final valid weights. Only legal-ref RGB is used.
        original = image(data/'images'/name,(w,h)).copy()
        target = image(data/'mask'/(stem+'.png'),(w,h),True)>0
        guard = cv2.dilate(target.astype(np.uint8),np.ones((5,5),np.uint8))>0
        small = image(data/'projection_mask_small'/(stem+'.png'),(w,h),True)>127
        valid = small & hit
        weights = (~guard).astype(np.float32);weights[guard&valid]=1
        if stem == job['reference_name']:
            original = image(refpath,(w,h));weights[:]=1
        else:
            original[guard&valid] = np.clip(warped[guard&valid]*255+.5,0,255).astype(np.uint8)
        if ARM=='valid':weights *= array()
        Image.fromarray(original).save(data/'supervision_rgb'/(stem+'.png'))
        np.save(data/'supervision_weights'/(stem+'.npy'),weights)
    write(data/'surface_projection.json',dict(completed_depth_SHA256=sha(data/('completed_depth_'+job['reference_name']+'.npy')),
        legal_reference_SHA256=sha(refpath),surface_grid_scale=4,test_RGB_decoded=False))



if __name__=='__main__':
    ROOT=Path(sys.argv[1]).resolve();job=read(ROOT/'run.json')
    assemble_refined(job);prepare(job)
