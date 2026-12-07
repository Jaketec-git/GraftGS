"""Require all declared training images in the newly estimated COLMAP reconstruction."""
from pathlib import Path
import json,shutil,sys
root=Path(sys.argv[1]).resolve()
work=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else root/'calibration'
if root not in work.parents:raise RuntimeError('Calibration is outside the new run')
m=json.loads((root/'run.json').read_text())
sys.path.insert(0,str(root/'runtime/base'))
from utils.colmap_read_model import read_model
models=list((work/'models').iterdir())
models=[p for p in models if (p/'images.bin').is_file()]
if len(models)!=1:raise RuntimeError(f'Expected exactly one reconstruction, found {len(models)}')
cameras,images,points=read_model(str(models[0]),ext='.bin')
actual=sorted(v.name for v in images.values())
if actual!=m['train_names']:raise RuntimeError({'missing':sorted(set(m['train_names'])-set(actual)),'extra':sorted(set(actual)-set(m['train_names']))})
if not points:raise RuntimeError('Empty initial sparse point cloud')
for c in cameras.values():
 if c.model!='PINHOLE' or [c.width,c.height]!=m['input_size']:raise RuntimeError('Unexpected calibration model or image size')
dest=Path(m['data'])/'sparse/0';dest.mkdir(parents=True,exist_ok=False)
for name in ['cameras.bin','images.bin','points3D.bin']:shutil.copyfile(models[0]/name,dest/name)
(work/'camera_check.json').write_text(json.dumps({'complete':True,'cameras':len(images),'points':len(points),'all_training_views_registered':True,'existing_calibration_or_scene_model_loaded':False},indent=2))
