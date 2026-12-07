"""Seeded execution of one retained scientific stage, with allocator evidence."""
from pathlib import Path
import sys,runpy,random,time,json,hashlib,os
import numpy as np
import torch
receipt=Path(sys.argv[1]);script=Path(sys.argv[2]);argv=sys.argv[3:]
if os.environ.get('GRAFTGS_FRESH_RUN'):
    expected=str(Path(os.environ['GRAFTGS_FRESH_RUN']).resolve().parent)
    if os.environ.get('GRAFTGS_FRESH_GUARD_ACTIVE')!=expected:
        raise RuntimeError('The fresh model-read audit hook was not loaded')
random.seed(0);np.random.seed(0);torch.manual_seed(0)
torch.set_num_threads(1);torch.set_num_interop_threads(1)
sys.path.insert(0,str(script.parent));sys.argv=[str(script),*argv]
started=time.monotonic();success=False
try:
    runpy.run_path(str(script),run_name='__main__');success=True
finally:
    row={'success':success,'script':str(script),'source_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),
         'wall_seconds':time.monotonic()-started,'entry_seed':0,'CPU_affinity':sorted(os.sched_getaffinity(0)),
         'CUDA_VISIBLE_DEVICES':os.environ.get('CUDA_VISIBLE_DEVICES'),'math_threads':torch.get_num_threads()}
    if torch.cuda.is_initialized():
        row.update(peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved())
    with receipt.open('x') as f:json.dump(row,f,indent=2)
