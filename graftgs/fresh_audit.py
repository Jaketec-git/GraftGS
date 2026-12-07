"""Audit actual file opens, inputs and all stages of a completed fresh run."""
from pathlib import Path
import argparse,re,json
from .fresh import read,sha,write_new,require_receipt,science_lock,now

MODEL_SUFFIXES={'.ply','.pth','.pt','.ckpt','.npz','.npy'}

def opened_model_reads(lines):
    """Use strace -yy resolved result paths, including native C++/Open3D opens."""
    paths=set();unresolved=[];pending={};complete=[]
    for line in lines:
        key=line.split(None,1)[0]
        if '<unfinished ...>' in line:
            pending[key]=line.replace('<unfinished ...>','');continue
        if '<... ' in line and ' resumed>' in line:
            prefix=pending.pop(key,None)
            if prefix is not None:line=prefix+line.split(' resumed>',1)[1]
        complete.append(line)
    complete.extend(pending.values())
    for line in complete:
        if 'open(' not in line and 'openat(' not in line:continue
        if 'O_RDONLY' not in line and 'O_RDWR' not in line:continue
        if re.search(r'= -1\b',line):continue
        match=re.search(r'= \d+<([^>]+)>\s*$',line.strip())
        if match:
            path=match.group(1)
            if Path(path).suffix.lower() in MODEL_SUFFIXES:paths.add(path)
        elif any(s in line for s in MODEL_SUFFIXES):
            # A resumed syscall is not ignored: absence of a resolved path is incomplete evidence.
            unresolved.append(line.rstrip())
    return sorted(paths),unresolved

def audit(root):
    from .fresh_stages import STAGES
    root=Path(root).resolve();m=read(root/'run.json');science_lock(root)
    existing=root/'audit/complete.json'
    if existing.exists():
        prior=read(existing)
        if not prior.get('complete'):raise RuntimeError('Existing audit is incomplete')
        for p,h in prior['evidence_SHA256'].items():
            if sha(p)!=h:raise RuntimeError('Audit evidence changed: '+p)
        return prior
    evidence={};records=[];weights={Path(v['path']).resolve():v['sha256'] for v in m['generic_weights'].values()}
    for p,h in weights.items():
        if sha(p)!=h:raise RuntimeError('Generic weight changed: '+str(p))
    for item in m['inputs']:
        for kind in ['image','mask']:
            if sha(item[kind])!=item[kind+'_SHA256']:raise RuntimeError('Original input changed')
    if sha(m['reference_path'])!=m['reference_SHA256']:raise RuntimeError('Reference changed')
    for stage in ['prepare','calibration','initial',*STAGES]:
        receipt=require_receipt(root,stage);p=root/'receipts'/f'{stage}.json';evidence[str(p)]=sha(p)
        if stage in ['prepare','calibration']:continue
        traces=sorted((root/'stages'/stage).glob('*.openat.log'))
        if len(traces)!=len(receipt['commands']):raise RuntimeError('Missing file-open evidence: '+stage)
        stage_paths=set()
        for trace in traces:
            paths,unresolved=opened_model_reads(trace.read_text(errors='strict').splitlines())
            if unresolved:raise RuntimeError({'unresolved_model_opens':unresolved[:10],'trace':str(trace)})
            stage_paths.update(paths);evidence[str(trace)]=sha(trace)
        if not stage_paths:raise RuntimeError('No model/array reads recorded for '+stage)
        for value in sorted(stage_paths):
            path=Path(value).resolve()
            if root in path.parents:category='new_run_generated'
            elif path in weights:category='declared_generic_pretraining'
            elif path.suffix=='.pth' and 'site-packages' in path.parts:category='python_site_initialization'
            else:raise RuntimeError('Unregistered external model/array read: '+str(path))
            records.append({'stage':stage,'path':str(path),'category':category})
    (root/'audit').mkdir(exist_ok=False)
    write_new(root/'audit/model_reads.json',records)
    evidence[str(root/'audit/model_reads.json')]=sha(root/'audit/model_reads.json')
    result={'complete':True,'at':now(),'model_array_read_records':len(records),
            'historical_scene_model_reads':0,'inputs_and_generic_weight_SHA256_unchanged':True,
            'independent_reconstruction_receipt_SHA256':sha(root/'verify/complete.json'),
            'evidence_SHA256':evidence,
            'scope':'Successful fresh stages; Python audit hook plus resolved native open/openat traces. Generic pretrained weights are explicitly allowed.'}
    write_new(existing,result);print(json.dumps(result,indent=2));return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
    audit(p.parse_args().run)
