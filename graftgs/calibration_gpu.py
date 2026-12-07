"""New-image calibration: COLMAP 3.6 CPU features/mapper, PyCOLMAP 4.2.1 GPU matching."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,sqlite3,subprocess,sys
from .fresh import REPO,read,sha,write_new,now,require_receipt,environment,run_commands,disk_check


def feature_signature(path):
    con=sqlite3.connect('file:'+str(Path(path).resolve())+'?mode=ro',uri=True)
    digest=hashlib.sha256();counts={}
    try:
        for table,columns,key in [('cameras','camera_id,model,width,height,params','camera_id'),
            ('images','image_id,name,camera_id','image_id'),('keypoints','image_id,rows,cols,data','image_id'),
            ('descriptors','image_id,rows,cols,data','image_id')]:
            rows=con.execute('SELECT '+columns+' FROM '+table+' ORDER BY '+key).fetchall();counts[table]=len(rows)
            for row in rows:
                values=[hashlib.sha256(v).hexdigest() if isinstance(v,bytes) else v for v in row]
                digest.update(json.dumps([table,values],sort_keys=True).encode()+b'\n')
    finally:con.close()
    return {'SHA256':digest.hexdigest(),'counts':counts}


def run(args):
    root=args.run.resolve();m=read(root/'run.json');require_receipt(root,'prepare');disk_check(root)
    if (root/'science_lock.json').exists() or (root/'receipts/calibration.json').exists():
        raise RuntimeError('Calibration/training already finalized; do not overwrite')
    binary=shutil.which('colmap')
    if not binary:raise FileNotFoundError('COLMAP 3.6 executable required')
    version=subprocess.check_output([binary,'-h'],text=True,stderr=subprocess.STDOUT)
    if 'COLMAP 3.6 ' not in version:raise RuntimeError('This tested calibration profile requires COLMAP 3.6')
    calibration_python=args.calibration_python.absolute()
    if not calibration_python.is_file():raise FileNotFoundError(calibration_python)
    if not os.environ.get('CUDA_VISIBLE_DEVICES'):raise RuntimeError('Run through the GPU guard')
    work=root/'calibration_gpu';work.mkdir(exist_ok=False);(work/'models').mkdir()
    database=work/'database.db';data=Path(m['data']);env=environment(m);commands=[];reused=None
    def command(*a):return {'argv':[binary,*map(str,a)],'cwd':str(root)}
    if args.features_from:
        source=args.features_from.resolve()
        if root not in source.parents or not args.feature_sha256:
            raise ValueError('Recovery only accepts this new run\'s features and their explicit signature')
        reused=feature_signature(source)
        if reused['SHA256']!=args.feature_sha256:raise RuntimeError('Feature signature mismatch')
        src=sqlite3.connect('file:'+str(source)+'?mode=ro',uri=True);dst=sqlite3.connect(str(database))
        try:
            src.backup(dst)
            # Only the new copy is changed. Old matches from another backend are not mixed in.
            dst.execute('DELETE FROM matches');dst.execute('DELETE FROM two_view_geometries');dst.commit()
        finally:dst.close();src.close()
        if feature_signature(database)!=reused:raise RuntimeError('Copied feature content changed')
    else:
        commands.append(command('feature_extractor','--database_path',database,'--image_path',data/'images',
            '--ImageReader.camera_model','PINHOLE','--ImageReader.single_camera',1,
            '--SiftExtraction.use_gpu',0,'--SiftExtraction.num_threads',2,
            '--SiftExtraction.max_image_size',1600,'--SiftExtraction.max_num_features',8192))
    write_new(work/'registration.json',{'at':now(),'COLMAP_version':version.splitlines()[0],
        'feature_reuse':reused,'features_from':str(args.features_from) if args.features_from else None,
        'configuration_SHA256':sha(REPO/'configs/calibration_gpu.json'),
        'scene_parameter_updates':0,'old_scene_cameras_or_models_used':False})
    commands.extend([
        {'argv':[str(calibration_python),str(REPO/'tools/fresh_match_gpu.py'),str(root),str(work)],'cwd':str(root)},
        command('mapper','--database_path',database,'--image_path',data/'images','--output_path',work/'models',
            '--Mapper.num_threads',2,'--Mapper.multiple_models',0,'--Mapper.ba_global_max_num_iterations',50),
        {'argv':[sys.executable,str(REPO/'tools/fresh_camera_check_gpu.py'),str(root),str(work)],'cwd':str(root)}])
    run_commands(root,'calibration_gpu',commands,env,
        [data/'sparse/0'/n for n in ['cameras.bin','images.bin','points3D.bin']]+[work/'matching_complete.json',work/'camera_check.json'])
    receipt=read(root/'receipts/calibration_gpu.json')
    receipt['backend']='COLMAP3.6_features_mapper+PyCOLMAP4.2.1_CUDA_matching'
    receipt['engineering_reuse']=reused
    write_new(root/'receipts/calibration.json',receipt)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,required=True);p.add_argument('--calibration-python',type=Path,required=True)
    p.add_argument('--features-from',type=Path,help='Explicit engineering recovery; only this new run\'s feature database')
    p.add_argument('--feature-sha256')
    run(p.parse_args())

if __name__=='__main__':main()
