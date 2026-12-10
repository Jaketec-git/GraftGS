"""Sensor support only; never infer validity from RGB or from test images."""
import os
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
import torch
import torch.nn.functional as F

@lru_cache(maxsize=1)
def array():
    value=np.load(os.environ['BOOK_VALID_PATH'],allow_pickle=False)
    assert value.dtype==np.bool_ and value.ndim==2 and min(value.shape)>=11
    return value

@lru_cache(maxsize=16)
def _tensor(device,dtype,height,width):
    a=array()
    assert a.shape==(height,width)
    return torch.from_numpy(a.copy()).to(device=device,dtype=dtype)[None]

def weight(like):
    return _tensor(str(like.device),like.dtype,*like.shape[-2:])

def eroded(like,k=3):
    return (F.avg_pool2d(weight(like)[None],k,1,k//2)[0]>1-1e-6).to(like)

def photo_loss(pred,target,lam):
    from utils.loss_utils import ssim_map
    w=weight(pred)[None]; p=pred[None];t=target[None]
    l1=(torch.abs(p-t)*w).sum()/(3*w.sum().clamp_min(1))
    full=F.avg_pool2d(w,11,1,5)>1-1e-6
    sw=F.avg_pool2d(w,11,1,5)*full
    sim=ssim_map(p,t)
    loss=((1-sim)*sw).sum()/(3*sw.sum().clamp_min(1))
    return (1-lam)*l1+lam*loss,l1

def l1(pred,target):
    w=weight(pred)
    return (torch.abs(pred-target)*w).sum()/(3*w.sum().clamp_min(1))

def normal_loss(errors,ratio):
    w=eroded(errors,3).squeeze(0)*torch.isfinite(errors).all(0)
    e=torch.nan_to_num(errors)
    return (((1-ratio)*e[0]+ratio*e[1])*w).sum()/w.sum().clamp_min(1)

def patch_valid(top,left,size):
    a=array()[top:top+size,left:left+size]
    return a.shape==(size,size) and bool(a.all())

def projection_valid(shape,margin=0):
    a=array()
    if tuple(shape)!=a.shape:
        a=cv2.resize(a.astype(np.uint8),(shape[1],shape[0]),interpolation=cv2.INTER_NEAREST)>0
    if margin:
        a=cv2.erode(a.astype(np.uint8),np.ones((2*margin+1,2*margin+1),np.uint8),
                    borderType=cv2.BORDER_CONSTANT,borderValue=0)>0
    return a

def filter_cloud(points,colors,mask=None):
    a=array().ravel();assert len(points)==len(a)
    if mask is None:return points[a],colors[a]
    return np.asarray(mask,dtype=bool)&array()
