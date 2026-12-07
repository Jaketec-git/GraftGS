"""GPU exhaustive matching in a separate, version-pinned calibration environment."""
from pathlib import Path
import sys,json,time,sqlite3,os,importlib.metadata
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from graftgs.calibration_gpu import feature_signature
from graftgs.fresh import read,write_new,sha,disk_check,REPO
import pycolmap

root=Path(sys.argv[1]).resolve();work=Path(sys.argv[2]).resolve();database=work/'database.db'
if root not in work.parents:raise RuntimeError('Calibration must be inside the new run')
if pycolmap.__version__!='4.2.1' or not pycolmap.has_cuda:raise RuntimeError('Expected CUDA PyCOLMAP 4.2.1')
expected={'pycolmap-cuda12':'4.2.1','numpy':'1.26.4','cuda-toolkit':'12.9.2.0',
    'nvidia-cuda-runtime-cu12':'12.9.79','nvidia-curand-cu12':'10.3.10.19'}
for k,v in expected.items():
    if importlib.metadata.version(k)!=v:raise RuntimeError('Calibration package version changed: '+k)
disk_check(root);before=feature_signature(database);m=read(root/'run.json')
if any(before['counts'][k]!=len(m['train_names']) for k in ['images','keypoints','descriptors']):raise RuntimeError('Incomplete features')
con=sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True)
if sorted(v[0] for v in con.execute('SELECT name FROM images'))!=m['train_names']:raise RuntimeError('Image identities changed')
if con.execute('SELECT count(*) FROM matches').fetchone()[0]:raise RuntimeError('Matching must start with a clean new match table')
con.close()
match=pycolmap.FeatureMatchingOptions();match.num_threads=1;match.use_gpu=True;match.gpu_index='0';match.max_num_matches=32768
match.sift.max_ratio=.8;match.sift.max_distance=.7;match.sift.cross_check=True
verify=pycolmap.TwoViewGeometryOptions();verify.ransac.random_seed=0;verify.ransac.num_threads=1
pairing=pycolmap.ExhaustivePairingOptions();pairing.block_size=50
write_new(work/'matching_options.json',{'packages':expected,'matching':match.todict(),'verification':verify.todict(),
    'pairing':pairing.todict(),'CUDA_VISIBLE_DEVICES':os.environ.get('CUDA_VISIBLE_DEVICES'),
    'features_before':before,'source_SHA256':sha(__file__),'scene_parameter_updates':0})
start=time.monotonic()
pycolmap.match_exhaustive(str(database),matching_options=match,pairing_options=pairing,
    verification_options=verify,device=pycolmap.Device.cuda)
if before!=feature_signature(database):raise RuntimeError('Feature content changed during matching')
con=sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True)
matches=con.execute('SELECT count(*) FROM matches').fetchone()[0]
geoms=con.execute('SELECT count(*) FROM two_view_geometries WHERE rows>=15').fetchone()[0];con.close()
n=len(m['train_names'])
if matches!=n*(n-1)//2 or geoms==0:raise RuntimeError({'matches':matches,'valid_pairs':geoms,'views':n})
write_new(work/'matching_complete.json',{'complete':True,'seconds':time.monotonic()-start,
    'matching_pairs':matches,'geometrically_valid_pairs':geoms,'features_unchanged':before,
    'database_SHA256':sha(database),'scene_parameter_updates':0})
