"""Package only the manifested source/evidence tree, then verify ZIP CRC and SHA."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,subprocess,sys,zipfile
from release_files import files

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args();root=Path(__file__).resolve().parents[1];dest=a.output.resolve()
    if root==dest.parent or root in dest.parents:raise ValueError('Write the archive outside the source tree')
    if dest.exists():raise FileExistsError(dest)
    result=subprocess.run([sys.executable,str(root/'tools/check_release.py')],cwd=root,capture_output=True,text=True)
    if result.returncode:raise RuntimeError('Source checks failed: '+result.stdout+result.stderr)
    manifest=json.loads((root/'SHA256SUMS.json').read_text())
    dest.parent.mkdir(parents=True,exist_ok=True)
    entries=files(root)
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in entries:z.write(p,'GraftGS/'+p.relative_to(root).as_posix())
    with zipfile.ZipFile(dest) as z:
        if z.testzip() is not None:raise RuntimeError('Archive CRC failure')
        names=z.namelist()
        if len(names)!=len(set(names)):raise RuntimeError('Duplicate archive entries')
        for name in names:
            p=PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name or p.parts[0]!='GraftGS':raise RuntimeError('Unsafe archive path')
            relative=p.relative_to('GraftGS').as_posix()
            expected=hashlib.sha256((root/relative).read_bytes()).hexdigest() if relative=='SHA256SUMS.json' else manifest[relative]
            if hashlib.sha256(z.read(name)).hexdigest()!=expected:raise RuntimeError('Archive SHA mismatch: '+name)
    receipt={'complete':True,'archive':str(dest),'bytes':dest.stat().st_size,
             'SHA256':hashlib.sha256(dest.read_bytes()).hexdigest(),'files':len(entries),
             'CRC_safe_paths_and_all_entry_SHA256_verified':True,
             'scope':'Source package validation; scientific execution status is separately documented in VALIDATION.md.'}
    with dest.with_suffix(dest.suffix+'.receipt.json').open('x') as f:json.dump(receipt,f,indent=2)
    print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
