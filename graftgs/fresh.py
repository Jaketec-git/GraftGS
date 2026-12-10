"""Staged reconstruction from images, masks and one supplied reference (Linux)."""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import re

REPO = Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def disk_check(root):
    for p in (Path('/'), Path(root)):
        if shutil.disk_usage(p).free < 5 * 1024**3:
            raise RuntimeError(f'5 GiB disk floor: {p}')


def local_path(value, config):
    p = Path(value).expanduser()
    return (p if p.is_absolute() else config.parent / p).resolve()


def link_new(source, dest):
    source, dest = Path(source).resolve(), Path(dest)
    if not source.exists():
        raise FileNotFoundError(source)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(source, target_is_directory=source.is_dir())


def prepare(args):
    import numpy as np
    from PIL import Image
    config = args.config.resolve()
    spec = read(config)
    allowed = {'schema', 'dataset', 'scene', 'images_dir', 'masks_dir', 'train_views',
               'reference', 'resolution', 'mask_resolution', 'mask_convention',
               'dependencies', 'camera', 'seed', 'display_cameras', 'fresh_profile'}
    if set(spec) - allowed:
        raise ValueError(f'Unknown fresh-input keys: {sorted(set(spec) - allowed)}')
    if spec.get('schema') != 'graftgs_fresh_v1' or spec.get('seed') != 0:
        raise ValueError('Use graftgs_fresh_v1 with explicit seed 0')
    if spec.get('fresh_profile') != 'E1_DGH_Visual-v1':
        raise ValueError('Select the documented E1_DGH_Visual-v1 profile')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',spec['scene']):
        raise ValueError('Scene must be one safe directory name')
    if spec['mask_convention'] not in ('white_remove', 'white_keep'):
        raise ValueError('Declare mask polarity')
    scale = spec['resolution']
    mask_scale = spec['mask_resolution']
    if scale not in (1, 2, 4, 8) or mask_scale not in (1,scale):
        raise ValueError('Declare masks at raw resolution (1) or the training resolution')
    root = args.output.resolve()
    if root.exists():
        raise FileExistsError(f'Use a new run directory; existing results are retained: {root}')
    disk_check(root.parent)
    images = local_path(spec['images_dir'], config)
    masks = local_path(spec['masks_dir'], config)
    reference = local_path(spec['reference']['path'], config)
    ref_id = spec['reference']['camera_id']
    names = spec['train_views']
    if not names or len(set(names)) != len(names) or names != sorted(names):
        raise ValueError('Provide a nonempty, sorted, duplicate-free training view list')
    stems = [Path(n).stem for n in names]
    if len({Path(n).suffix for n in names})!=1:
        raise ValueError('This retained projection pipeline requires a common training image extension')
    if len(set(stems)) != len(stems) or ref_id not in stems:
        raise ValueError('Reference camera must uniquely match a training input')
    for n in names:
        if Path(n).name != n:
            raise ValueError('Training view entries must be filenames, not paths')
    input_records = []
    size = None
    for name in names:
        image = images / name
        mask = masks / (Path(name).stem + '.png')
        with Image.open(image) as im:
            if im.mode != 'RGB' or im.getexif().get(274, 1) != 1:
                raise ValueError(f'RGB/orientation preprocessing required: {image}')
            if size is None:
                size = im.size
            if im.size != size:
                raise ValueError('The fixed-resolution profile requires equal image sizes')
        target_size = [round(size[0] / scale), round(size[1] / scale)]
        with Image.open(mask) as m:
            mask_size=list(size) if mask_scale==1 else target_size
            if m.mode not in ('L', '1') or list(m.size) != mask_size:
                raise ValueError(f'Mask must match declared resolution {mask_scale}: {mask}')
            a = np.asarray(m)
            if not np.isin(a, [0, 1] if m.mode == '1' else [0, 255]).all():
                raise ValueError(f'Nonbinary mask; no implicit threshold: {mask}')
        input_records.append({'name': name, 'camera_id': Path(name).stem,
                              'image': str(image), 'image_SHA256': sha(image),
                              'mask': str(mask), 'mask_SHA256': sha(mask)})
    with Image.open(reference) as im:
        if im.mode != 'RGB' or im.size != size or im.getexif().get(274, 1) != 1:
            raise ValueError('Reference must be aligned to the registered camera at raw RGB size')
    reference_hash = sha(reference)
    dependency_lock = read(REPO / 'configs' / 'fresh_dependencies.json')
    dependencies = {}
    if set(spec['dependencies']) != set(dependency_lock['weights']):
        raise ValueError('Supply exactly the declared generic pretrained weights')
    for name, value in spec['dependencies'].items():
        path = local_path(value, config)
        digest = sha(path)
        if digest != dependency_lock['weights'][name]['sha256']:
            raise ValueError(f'Generic pretrained weight SHA mismatch: {name}')
        dependencies[name] = {'path': str(path), 'sha256': digest}
    camera = spec['camera']
    if camera != {'mode': 'estimate_from_images', 'model': 'PINHOLE',
                   'single_camera': True, 'max_image_size': 1600, 'max_features': 8192,
                   'threads': 2}:
        raise ValueError('Use the registered COLMAP profile for rectified input images')
    for name in spec['display_cameras']:
        if name not in stems:
            raise ValueError(f'Display camera is not an input training view: {name}')
    root.mkdir()
    data = root / 'scratch' / 'data' / 'graftgs_raw' / spec['scene']
    model = root / 'scratch' / 'output' / 'graftgs_raw' / spec['scene']
    for folder in ['images', 'mask', 'reference/mask', 'reference/mask_dilate']:
        (data / folder).mkdir(parents=True, exist_ok=True)
    model.mkdir(parents=True)
    for row in input_records:
        link_new(row['image'], data / 'images' / row['name'])
        dest = data / 'mask' / (row['camera_id'] + '.png')
        if spec['mask_convention'] == 'white_remove' and mask_scale==scale:
            shutil.copyfile(row['mask'], dest)
        else:
            with Image.open(row['mask']) as m:
                m=m.convert('L')
                if mask_scale!=scale:m=m.resize(tuple(target_size),Image.Resampling.NEAREST)
                a=np.asarray(m)
            Image.fromarray(255-a if spec['mask_convention']=='white_keep' else a).save(dest)
    shutil.copyfile(data / 'mask' / (ref_id + '.png'), data / 'reference/mask' / (ref_id + '.png'))
    # This is the registered reference support dilation, not a change to target masks.
    import cv2
    rm = cv2.imread(str(data / 'reference/mask' / (ref_id + '.png')), cv2.IMREAD_GRAYSCALE)
    if rm is None or not rm.any():
        raise ValueError('Reference hole mask is empty')
    cv2.imwrite(str(data / 'reference/mask_dilate' / (ref_id + '.png')),
                cv2.dilate(rm, np.ones((5, 5), np.uint8), iterations=5))
    link_new(reference, data / 'reference' / (ref_id + reference.suffix))
    np.save(root / 'validity.npy', np.ones(target_size[::-1], dtype=bool))
    for variant in ['base', 'e1']:
        target = root / 'runtime' / variant
        shutil.copytree(REPO / 'vendor' / 'scene_pipeline', target)
        if variant == 'e1':
            shutil.copytree(REPO / 'vendor' / 'e1_overlay', target, dirs_exist_ok=True)
        link_new(root / 'scratch/data', target / 'data')
        link_new(root / 'scratch/output', target / 'output')
    torch_cache = root / 'cache/torch/hub/checkpoints'
    torch_cache.mkdir(parents=True)
    for name, d in dependencies.items():
        if name != 'pointmae':
            link_new(d['path'], torch_cache / Path(d['path']).name)
    link_new(dependencies['pointmae']['path'], root / 'runtime/base/Point-MAE/pretrain.pth')
    manifest = {'schema': 'graftgs_fresh_run_v1', 'created_at': now(), 'scene': spec['scene'],
                'dataset': spec['dataset'], 'root': str(root), 'data': str(data), 'model': str(model),
                'source_config_SHA256': sha(config), 'configuration': spec,
                'inputs': input_records, 'input_size': list(size), 'image_size': target_size,
                'reference_path': str(reference), 'reference_SHA256': reference_hash,
                'reference_name': ref_id, 'ref_idx': stems.index(ref_id),
                'train_names': names, 'test_names': [], 'gt_idx': len(names), 'train_gt': 1,
                'resolution': scale, 'adapter_dataset': 'graftgs_raw',
                'generic_weights': dependencies, 'existing_scene_model_required': False,
                'calibration_recomputed': True, 'test_RGB_read': False,
                'budgets': read(REPO / 'configs/fresh_protocol.json'),
                'source_SHA256': {str(p.relative_to(REPO)): sha(p) for p in (REPO / 'vendor').rglob('*') if p.is_file()}}
    write_new(root / 'run.json', manifest)
    write_new(data / 'scene_manifest.json', {**manifest, 'ref_name': ref_id, 'reference_ready': True})
    write_new(root / 'receipts/prepare.json', {'complete': True, 'at': now(), 'inputs': input_records,
               'reference_SHA256': reference_hash, 'raw_image_count': len(names), 'existing_scene_model_used': False})
    print(json.dumps({'prepared': str(root), 'views': len(names), 'train_size': target_size,
                      'existing_scene_model_used': False}))


def environment(m):
    env = os.environ.copy()
    env['PATH'] = str(Path(sys.executable).resolve().parent) + os.pathsep + env.get('PATH','')
    env.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               NUMEXPR_NUM_THREADS='1', PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1',
               PYTHONUNBUFFERED='1', QT_QPA_PLATFORM='offscreen',
               BOOK_VALID_PATH=str(Path(m['root']) / 'validity.npy'),
               S18_ALLOWED_TRAIN_NAMES_JSON=json.dumps([Path(n).stem for n in m['train_names']]),
               S18_IMAGE_SIZE_JSON=json.dumps(m['input_size']), S21_TEST_NAMES_JSON='[]',
               S18_BLOCK_TEST_RGB='1', TORCH_HOME=str(Path(m['root']) / 'cache/torch'),
               TORCH_EXTENSIONS_DIR=str(Path(m['root']) / 'cache/torch_extensions'),
               MAX_JOBS='1', CUDA_HOME=env.get('CUDA_HOME','/usr/local/cuda-11.8'),
               TORCH_CUDA_ARCH_LIST=env.get('TORCH_CUDA_ARCH_LIST','8.9'),
               GRAFTGS_FRESH_RUN=str(Path(m['root']) / 'run.json'))
    env['PYTHONPATH'] = os.pathsep.join([str(REPO/'fresh_guard'), str(REPO), str(Path(m['root'])/'runtime/base')])
    return env


def require_receipt(root, name):
    p = root / 'receipts' / (name + '.json')
    r = read(p)
    if not r.get('complete'):
        raise RuntimeError(f'Incomplete predecessor: {name}')
    for path, digest in r.get('outputs_SHA256', {}).items():
        if sha(path) != digest:
            raise RuntimeError(f'Predecessor output changed: {path}')
    return r


def source_files(folder):
    """Fingerprint sources, not setuptools/JIT products created beside them."""
    folder=Path(folder)
    for p in folder.rglob('*'):
        parts=p.relative_to(folder).parts
        if not p.is_file() or any(v in {'__pycache__','build','dist','_ext'} or v.endswith('.egg-info') for v in parts):continue
        if p.suffix in {'.pyc','.so','.o','.a','.pyd'}:continue
        yield p


def science_files():
    return {str(p.relative_to(REPO)):sha(p) for folder in ['graftgs','tools','fresh_guard','configs','vendor']
            for p in source_files(REPO/folder)}


def science_lock(root):
    path=root/'science_lock.json';current=science_files()
    # The stages execute the isolated runtime copies, not just this checkout.
    for variant in ['base','e1']:
        expected={p.relative_to(REPO/'vendor/scene_pipeline'):p for p in source_files(REPO/'vendor/scene_pipeline')}
        if variant=='e1':
            expected.update({p.relative_to(REPO/'vendor/e1_overlay'):p for p in source_files(REPO/'vendor/e1_overlay')})
        for relative,source in expected.items():
            destination=root/'runtime'/variant/relative
            if not destination.is_file() or sha(destination)!=sha(source):
                raise RuntimeError('Isolated runtime source changed: '+str(destination))
    if path.exists():
        if read(path)['files']!=current:raise RuntimeError('Scientific source changed after training was frozen')
    else:
        write_new(path,{'at':now(),'files':current,'training_updates_so_far':0})


def run_commands(root, stage, commands, env, outputs):
    disk_check(root)
    directory = root / 'stages' / stage
    directory.mkdir(parents=True, exist_ok=False)
    write_new(directory / 'started.json', {'at': now(), 'commands': commands,
               'PID': os.getpid(), 'CPU_affinity': sorted(os.sched_getaffinity(0))})
    started = time.monotonic()
    try:
        for i, c in enumerate(commands):
            with (directory / f'{i:02d}.log').open('xb') as log:
                argv=c['argv']
                if c.get('seeded'):
                    argv=[sys.executable,str(REPO/'tools/fresh_stage_entry.py'),str(directory/f'{i:02d}.memory.json'),*argv[1:]]
                if env.get('GRAFTGS_FRESH_RUN') and argv[0]==sys.executable:
                    trace=shutil.which('strace')
                    if not trace: raise RuntimeError('strace is required for the fresh dependency audit')
                    argv=[trace,'-f','-qq','-s','4096','-yy','-e','trace=open,openat,chdir,fchdir',
                          '-o',str(directory/f'{i:02d}.openat.log'),*argv]
                p = subprocess.run(argv, cwd=c['cwd'], env=env, stdout=log, stderr=subprocess.STDOUT)
            if p.returncode:
                raise RuntimeError(f'{stage} command {i} exited {p.returncode}; see {directory}')
            disk_check(root)
        digests = {str(p): sha(p) for p in outputs}
        receipt = {'complete': True, 'stage': stage, 'started_at': read(directory / 'started.json')['at'],
                   'ended_at': now(), 'wall_seconds': time.monotonic() - started,
                   'commands': commands, 'outputs_SHA256': digests}
        write_new(root / 'receipts' / (stage + '.json'), receipt)
        print(json.dumps({'stage': stage, 'complete': True, 'seconds': receipt['wall_seconds']}), flush=True)
    except BaseException as e:
        write_new(directory / 'failure.json', {'at': now(), 'error': repr(e), 'outputs_retained': True})
        raise


def calibrate(args):
    root = args.run.resolve(); m = read(root / 'run.json'); require_receipt(root, 'prepare')
    data = Path(m['data']); work = root / 'calibration'; work.mkdir(exist_ok=False)
    (work / 'models').mkdir()
    binary = shutil.which('colmap')
    if not binary:
        raise FileNotFoundError('COLMAP is required')
    env = environment(m); env['CUDA_VISIBLE_DEVICES'] = ''
    database = work / 'database.db'
    def command(*a): return {'argv': [binary, *map(str, a)], 'cwd': str(root)}
    commands = [
        command('feature_extractor', '--database_path', database, '--image_path', data / 'images',
                '--ImageReader.camera_model', 'PINHOLE', '--ImageReader.single_camera', 1,
                '--SiftExtraction.use_gpu', 0, '--SiftExtraction.num_threads', 2,
                '--SiftExtraction.max_image_size', 1600, '--SiftExtraction.max_num_features', 8192),
        command('exhaustive_matcher', '--database_path', database, '--SiftMatching.use_gpu', 0,
                '--SiftMatching.num_threads', 2),
        command('mapper', '--database_path', database, '--image_path', data / 'images',
                '--output_path', work / 'models', '--Mapper.num_threads', 2,
                '--Mapper.multiple_models', 0, '--Mapper.ba_global_max_num_iterations', 50),
        {'argv': [sys.executable, str(REPO / 'tools/fresh_camera_check.py'), str(root)], 'cwd': str(root)}]
    run_commands(root, 'calibration', commands, env,
                 [data / 'sparse/0' / n for n in ['cameras.bin', 'images.bin', 'points3D.bin']])


def initial(args):
    root=args.run.resolve();m=read(root/'run.json');require_receipt(root,'calibration')
    science_lock(root)
    if (root/'receipts/initial.json').exists():
        require_receipt(root,'initial');print('REUSE_VERIFIED initial');return
    source=root/'runtime/base';model=Path(m['model'])
    argv=[sys.executable,str(source/'train.py'),'-s',m['data'],'-m',m['model'],
          '--dataset',m['adapter_dataset'],'--gt_idx',str(m['gt_idx']),'--train_gt','1',
          '--resolution',str(m['resolution']),'--iterations','30000',
          '--test_iterations','-1','--save_iterations','30000','--checkpoint_iterations','-1']
    run_commands(root,'initial',[{'argv':argv,'cwd':str(source),'seeded':True}],environment(m),
                 [model/'point_cloud/iteration_30000/point_cloud.ply'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    q = sub.add_parser('prepare'); q.add_argument('--config', type=Path, required=True); q.add_argument('--output', type=Path, required=True)
    q = sub.add_parser('calibrate'); q.add_argument('--run', type=Path, required=True)
    q = sub.add_parser('initial'); q.add_argument('--run', type=Path, required=True)
    q = sub.add_parser('continue'); q.add_argument('--run', type=Path, required=True)
    q = sub.add_parser('run'); q.add_argument('--run', type=Path, required=True)
    q = sub.add_parser('stage'); q.add_argument('name'); q.add_argument('--run', type=Path, required=True)
    a = p.parse_args()
    if a.command == 'prepare': prepare(a)
    elif a.command == 'calibrate': calibrate(a)
    elif a.command == 'initial': initial(a)
    elif a.command in ('stage','continue','run'):
        from .fresh_stages import execute,run_remaining
        if a.command=='run':initial(a)
        if a.command=='stage':execute(a.run,a.name)
        else:run_remaining(a.run)


if __name__ == '__main__':
    main()
