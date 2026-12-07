"""Full-resolution FP32 Gaussian high-pass support; no historical pooling losses."""
import math
import torch
import torch.nn.functional as F

def blur(x, sigma):
    x = x.float()
    r = math.ceil(3 * sigma)
    q = torch.arange(-r, r + 1, device=x.device, dtype=torch.float32)
    k = torch.exp(-q.square() / (2 * sigma * sigma))
    k = k / k.sum()
    c = x.shape[-3]
    y = F.conv2d(x[None], k[None, None, None, :].expand(c, 1, 1, -1), padding=(0, r), groups=c)
    return F.conv2d(y, k[None, None, :, None].expand(c, 1, -1, 1), padding=(r, 0), groups=c)[0]
