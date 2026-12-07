# Copyright (C) 2023, Inria, GRAPHDECO research group.
# Original render/filter adapter: research/non-commercial Gaussian-Splatting license.
# See third_party/gaussian-splatting/LICENSE.md and THIRD_PARTY.md.
"""Native rendering with the recorded RaDe-GS rasterizer (no image PP).

The filter compensation below follows the actual GaussianModel used in the
registered run. No appearance network, topology optimizer, or KNN extension is
needed for rendering these frozen fields.
"""
import hashlib
import math
from pathlib import Path
from types import SimpleNamespace
import torch

BACKEND_INTERFACE_SHA256 = "c1d57f2c1f3c64a31d8d9f289c7e6e965cb4639dfec370474a7fb18d1996c8ec"
FIELDS = ("_xyz", "_features_dc", "_features_rest", "_opacity", "_scaling", "_rotation", "filter_3D")

class GaussianFields:
    def __init__(self, degree=3):
        self.active_sh_degree = degree

    @property
    def get_xyz(self):
        return self._xyz

    @property
    def get_rotation(self):
        return torch.nn.functional.normalize(self._rotation)

    @property
    def get_features(self):
        return torch.cat((self._features_dc, self._features_rest), dim=1)

    @property
    def get_scaling_n_opacity_with_3D_filter(self):
        opacity = torch.sigmoid(self._opacity)
        scales = torch.exp(self._scaling)
        scales_square = torch.square(scales)
        det1 = scales_square.prod(dim=1)
        scales_after_square = scales_square + torch.square(self.filter_3D)
        det2 = scales_after_square.prod(dim=1)
        coef = torch.sqrt(det1 / det2)
        return torch.sqrt(scales_after_square), opacity * coef[..., None]

def check_backend():
    import diff_gaussian_rasterization as backend
    actual = hashlib.sha256(Path(backend.__file__).read_bytes()).hexdigest()
    if actual != BACKEND_INTERFACE_SHA256:
        raise RuntimeError("Rasterizer interface differs from the registered version; run tools/verify_backend.py")
    return backend

def camera(record, device="cuda"):
    w, h = int(record["width"]), int(record["height"])
    if min(w, h) <= 1:
        raise ValueError("Invalid image dimensions")
    c = SimpleNamespace(image_name=record["image_name"], image_width=w, image_height=h,
                        FoVx=record["FoVx"], FoVy=record["FoVy"],
                        znear=record["znear"], zfar=record["zfar"])
    c.world_view_transform = torch.tensor(record["world_to_camera"], dtype=torch.float32).transpose(0, 1).to(device)
    # Preserve the original centered-principal-point convention, including z range.
    tan_y, tan_x = math.tan(c.FoVy / 2), math.tan(c.FoVx / 2)
    top, bottom = tan_y*c.znear, -tan_y*c.znear
    right, left = tan_x*c.znear, -tan_x*c.znear
    P = torch.zeros(4, 4)
    P[0, 0], P[1, 1] = 2*c.znear/(right-left), 2*c.znear/(top-bottom)
    P[0, 2], P[1, 2] = (right+left)/(right-left), (top+bottom)/(top-bottom)
    P[3, 2] = 1.0
    P[2, 2] = c.zfar/(c.zfar-c.znear)
    P[2, 3] = -(c.zfar*c.znear)/(c.zfar-c.znear)
    c.projection_matrix = P.transpose(0, 1).to(device)
    c.full_proj_transform = c.world_view_transform.unsqueeze(0).bmm(c.projection_matrix.unsqueeze(0)).squeeze(0)
    c.camera_center = c.world_view_transform.inverse()[3, :3]
    return c

def rgb8(image):
    return (image.detach().clamp(0, 1)*255+.5).floor().byte().permute(1, 2, 0).cpu().numpy()

def from_arrays(fields):
    model = GaussianFields(3)
    for key in FIELDS:
        setattr(model, key, torch.from_numpy(fields[key]).cuda().contiguous())
    return model

# Render adapter derived from the recorded Inria/GPGS code; see THIRD_PARTY.md.
from diff_gaussian_rasterization import GaussianRasterizationSettings, GaussianRasterizer
def render(viewpoint_camera, pc, pipe, bg_color: torch.Tensor, kernel_size, scaling_modifier=1.0, require_coord: bool=True, require_depth: bool=True, override_color=None):
    """
    Render the scene. 
    
    Background tensor (bg_color) must be on GPU!
    """
    tanfovx = math.tan(viewpoint_camera.FoVx * 0.5)
    tanfovy = math.tan(viewpoint_camera.FoVy * 0.5)
    screenspace_points = torch.zeros_like(pc.get_xyz, dtype=pc.get_xyz.dtype, requires_grad=True, device='cuda') + 0
    try:
        screenspace_points.retain_grad()
    except:
        pass
    raster_settings = GaussianRasterizationSettings(image_height=int(viewpoint_camera.image_height), image_width=int(viewpoint_camera.image_width), tanfovx=tanfovx, tanfovy=tanfovy, kernel_size=kernel_size, bg=bg_color, scale_modifier=scaling_modifier, viewmatrix=viewpoint_camera.world_view_transform, projmatrix=viewpoint_camera.full_proj_transform, sh_degree=pc.active_sh_degree, campos=viewpoint_camera.camera_center, prefiltered=False, require_coord=require_coord, require_depth=require_depth, debug=pipe.debug)
    rasterizer = GaussianRasterizer(raster_settings=raster_settings)
    means3D = pc.get_xyz
    means2D = screenspace_points
    scales = None
    rotations = None
    cov3D_precomp = None
    scales, opacity = pc.get_scaling_n_opacity_with_3D_filter
    rotations = pc.get_rotation
    shs = pc.get_features if override_color is None else None
    colors_precomp = override_color
    rendered_image, radii, rendered_expected_coord, rendered_median_coord, rendered_expected_depth, rendered_median_depth, rendered_alpha, rendered_normal = rasterizer(means3D=means3D, means2D=means2D, shs=shs, colors_precomp=colors_precomp, opacities=opacity, scales=scales, rotations=rotations, cov3D_precomp=cov3D_precomp)
    return {'render': rendered_image, 'mask': rendered_alpha, 'expected_coord': rendered_expected_coord, 'median_coord': rendered_median_coord, 'expected_depth': rendered_expected_depth, 'median_depth': rendered_median_depth, 'viewspace_points': means2D, 'visibility_filter': radii > 0, 'radii': radii, 'normal': rendered_normal}

def render_inpaint(viewpoint_camera, pc, pipe, bg_color, kernel_size, scaling_modifier=1.0, require_coord=True, require_depth=True):
    # Historical Inpaint contribution previews use a temporary DC-only model;
    # the absence of override_color in this signature deliberately preserves it.
    return render(viewpoint_camera, pc, pipe, bg_color, kernel_size, scaling_modifier, require_coord, require_depth)
