"""Create the source manifest before packaging; does not run scientific stages."""
from pathlib import Path
import json,hashlib
from release_files import files
root=Path(__file__).resolve().parents[1]
result={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
        for p in files(root) if p.name!='SHA256SUMS.json'}
(root/'SHA256SUMS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(f'Manifest: {len(result)} files')
