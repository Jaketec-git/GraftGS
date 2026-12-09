"""Render a released complete native PLY with the pinned original adapter."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from download_models import file_sha, safe_path, select_models


def resolve_inputs(scene, variant, assets, camera_selection):
    manifest = json.loads((ROOT/'models/inpaint360_release.json').read_text('utf-8'))
    rows = select_models(manifest, scene, variant)
    if len(rows) != 1:
        raise ValueError('Choose exactly one scene and model')
    model = rows[0]
    ply = safe_path(assets, model['destination'])
    if not ply.is_file() or ply.stat().st_size != model['bytes'] or file_sha(ply) != model['SHA256']:
        raise ValueError('Missing or changed PLY; run tools/download_models.py first')
    cameras = json.loads((ROOT/'models/inpaint360_native/scenes'/scene/'cameras.json').read_text('utf-8'))
    if camera_selection == 'default':
        ids = [cameras['default_camera_id']]
    elif camera_selection == 'reference':
        ids = list(dict.fromkeys(r['camera_id'] for r in manifest['references'] if r['scene'] == scene and r['model'] == variant))
    elif camera_selection == 'all':
        ids = cameras['ordered_camera_ids']
    else:
        ids = [camera_selection]
    if not ids or any(name not in cameras['cameras'] for name in ids):
        raise ValueError('Camera is not in this release')
    return manifest, model, ply, {name:cameras['cameras'][name]['native_camera_record'] for name in ids}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene', required=True)
    parser.add_argument('--model', choices=['removed', 'graftgs'], default='graftgs')
    parser.add_argument('--assets', type=Path, default=Path('data/inpaint360_native'))
    parser.add_argument('--camera', default='default', help='default, reference (3), all (9), or one released camera ID')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--check-inputs', action='store_true', help='CPU-only PLY identity and camera check; does not render')
    parser.add_argument('--compare-reference', action='store_true', help='record RGB8 equality to available frozen native reference images')
    args = parser.parse_args()
    manifest, model, ply, cameras = resolve_inputs(args.scene, args.model, args.assets, args.camera)
    if args.check_inputs:
        print(json.dumps(dict(ok=True, scene=args.scene, model=args.model, cameras=list(cameras), PLY_SHA256=model['SHA256'])))
        return
    visible = os.environ.get('CUDA_VISIBLE_DEVICES', '')
    if not visible or ',' in visible:
        raise RuntimeError('Select one allocated GPU; see tools/run_guarded.py')
    if args.output.exists():
        raise FileExistsError('Choose a new render output directory')
    import numpy as np
    import torch
    from PIL import Image
    from graftgs.runtime import configure_cpu, configure_torch, check_storage
    configure_cpu()
    configure_torch()
    check_storage(args.output)
    from graftgs.native_ply import read_ply, field_hashes
    from graftgs.native import camera, from_arrays, render, rgb8, check_backend
    check_backend()
    arrays = read_ply(ply)
    if field_hashes(arrays) != model['fields_SHA256']:
        raise ValueError('Decoded seven-field identity mismatch')
    pc = from_arrays(arrays)
    del arrays
    args.output.mkdir(parents=True, exist_ok=False)
    images = {}
    with torch.no_grad():
        for name, record in cameras.items():
            check_storage(args.output)
            result = render(camera(record), pc, SimpleNamespace(debug=False), torch.zeros(3, device='cuda'),
                            kernel_size=0, require_coord=False, require_depth=False)
            pixels = rgb8(result['render'])
            path = args.output/(name+'.png')
            Image.fromarray(pixels).save(path)
            row = dict(PNG_SHA256=file_sha(path), RGB8_SHA256=hashlib.sha256(pixels.tobytes()).hexdigest(), camera=record)
            if args.compare_reference:
                reference = next((r for r in manifest['references'] if r['scene']==args.scene and r['model']==args.model and r['camera_id']==name), None)
                if reference is not None:
                    target = safe_path(args.assets, reference['path'])
                    if not target.is_file() or file_sha(target) != reference['SHA256']:
                        raise ValueError('Download the registered reference PNGs first')
                    expected = np.asarray(Image.open(target).convert('RGB'))
                    if expected.shape != pixels.shape:
                        raise ValueError('Reference image dimensions differ')
                    row['reference_RGB8_equal'] = bool(np.array_equal(expected, pixels))
                    row['max_abs_RGB8_difference'] = int(np.abs(expected.astype(np.int16)-pixels.astype(np.int16)).max())
            images[name] = row
    receipt = dict(complete=True, tag=manifest['tag'], scene=args.scene, model=args.model,
                   PLY_SHA256=model['SHA256'], images=images, new_training_updates=0, image_postprocessing=False)
    (args.output/'render_receipt.json').write_text(json.dumps(receipt, indent=2)+'\n', encoding='utf-8')
    print('Rendered ' + str(len(images)) + ' camera(s); receipt: ' + str(args.output/'render_receipt.json'))


if __name__ == '__main__':
    main()
