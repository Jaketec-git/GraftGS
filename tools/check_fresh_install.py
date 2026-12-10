"""Installation/import check of the actual raw-input stage entrypoints; no updates."""
from pathlib import Path
import argparse,subprocess,os,sys,json,time,hashlib
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
p.add_argument('--gpu-imports',action='store_true',help='Also check Point-MAE, whose KNN extension requires CUDA at import; run under run_guarded.py')
p.add_argument('--reuse-checks',type=Path,help='Reuse successful unchanged entrypoint checks from a failed preflight; original logs are retained')
a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
repo=Path(__file__).resolve().parents[1];base=repo/'vendor/scene_pipeline';env=os.environ.copy()
env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
           OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',MAX_JOBS='1',
           TORCH_CUDA_ARCH_LIST=env.get('TORCH_CUDA_ARCH_LIST','8.9'),
           CUDA_HOME=env.get('CUDA_HOME','/usr/local/cuda-11.8'),
           TORCH_EXTENSIONS_DIR=str(out/'torch_extensions'))
env.pop('GRAFTGS_FRESH_RUN',None)
env['PATH']=str(Path(sys.executable).resolve().parent)+os.pathsep+env.get('PATH','')
if not a.gpu_imports:env['CUDA_VISIBLE_DEVICES']=''
elif not env.get('CUDA_VISIBLE_DEVICES'):raise RuntimeError('Select an allocated GPU via run_guarded.py')
scripts=[(base/'train.py',base),(base/'train_decompose.py',base),
         (base/'render_depth.py',base),(base/'make_ply_from_depth.py',base),
         (base/'proj_transfer.py',base),(base/'Point-MAE/main.py',base/'Point-MAE'),
         (base/'Point-MAE/main_vis.py',base/'Point-MAE'),
         (base/'refine_model/train_refine.py',base/'refine_model'),
         (base/'refine_model/test_refine.py',base/'refine_model'),
         (repo/'vendor/e1_overlay/train_compose.py',repo/'vendor/e1_overlay')]
rows=[]
previous={}
if a.reuse_checks:
    previous={r['script']:r for r in json.loads((a.reuse_checks/'progress.json').read_text()) if r['returncode']==0}
for i,(script,cwd) in enumerate(scripts):
    if 'Point-MAE' in script.parts and not a.gpu_imports:continue
    rel=str(script.relative_to(repo));digest=hashlib.sha256(script.read_bytes()).hexdigest()
    if rel in previous and previous[rel]['source_SHA256']==digest:
        logfile=a.reuse_checks/f'{i:02d}_{script.stem}.log'
        rows.append({**previous[rel],'reused_log':str(logfile.resolve()),'reused_log_SHA256':hashlib.sha256(logfile.read_bytes()).hexdigest()})
        (out/'progress.json').write_text(json.dumps(rows,indent=2));continue
    env['PYTHONPATH']=os.pathsep.join([str(repo),str(base)])
    begin=time.monotonic()
    with (out/f'{i:02d}_{script.stem}.log').open('xb') as f:
        r=subprocess.run([sys.executable,str(script),'--help'],cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT)
    row={'script':str(script.relative_to(repo)),'source_SHA256':hashlib.sha256(script.read_bytes()).hexdigest(),
         'returncode':r.returncode,'seconds':time.monotonic()-begin};rows.append(row)
    (out/'progress.json').write_text(json.dumps(rows,indent=2));print(json.dumps(row),flush=True)
    if r.returncode:raise RuntimeError('Installation preflight failed; inspect '+str(out))
env['PYTHONPATH']=str(repo)
with (out/'tests.log').open('xb') as f:
    r=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p','test_*.py'],cwd=repo,env=env,stdout=f,stderr=subprocess.STDOUT)
if r.returncode:raise RuntimeError('CPU tests failed; inspect '+str(out/'tests.log'))
import torch,numpy
if sys.prefix==sys.base_prefix:raise RuntimeError('Expected an isolated environment')
receipt={'complete':True,'scope':'all_entrypoints' if a.gpu_imports else 'CPU_entrypoints_only',
         'python':sys.version,'executable':sys.executable,'prefix':sys.prefix,
         'base_prefix':sys.base_prefix,'torch':torch.__version__,'CUDA_toolkit_for_torch':torch.version.cuda,
         'numpy':numpy.__version__,'stage_help_checks':rows,'CPU_tests_passed':True,
         'model_updates':0,'CUDA_VISIBLE_DEVICES_for_checks':env['CUDA_VISIBLE_DEVICES'],
         'CPU_affinity':sorted(os.sched_getaffinity(0))}
(out/'complete.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
