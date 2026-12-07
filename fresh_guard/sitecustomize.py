"""Fail closed on historical scene-model reads in fresh Python subprocesses."""
import json,os,sys
from pathlib import Path
manifest=os.environ.get('GRAFTGS_FRESH_RUN')
if manifest:
    m=json.loads(Path(manifest).read_text())
    root=Path(m['root']).resolve()
    weights={Path(v['path']).resolve() for v in m['generic_weights'].values()}
    extensions={'.ply','.pth','.pt','.ckpt','.npz','.npy'}
    def audit(event,args):
        if event!='open' or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
        p=Path(os.fsdecode(args[0]))
        if p.suffix.lower() not in extensions:return
        p=p.resolve()
        if p==root or root in p.parents or p in weights:return
        # Python site initialization .pth files are not model tensors.
        if p.suffix=='.pth' and 'site-packages' in p.parts:return
        raise PermissionError('Fresh run attempted unregistered model/array access: '+str(p))
    sys.addaudithook(audit)
    os.environ['GRAFTGS_FRESH_GUARD_ACTIVE']=str(root)
