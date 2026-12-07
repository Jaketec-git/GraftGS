"""One explicit source-package inventory, shared by checks and manifest creation."""
from pathlib import Path

FOLDERS=('graftgs','tools','tests','models','configs','provenance',
         'reference_implementation','graftgs_snapshot','third_party','.github',
         'vendor','fresh_guard','validation')
EXCLUDED_PARTS={'__pycache__','.test_tmp','.git','build','dist','.pytest_cache','_ext'}
EXCLUDED_SUFFIXES={'.pyc','.so','.o','.a','.pyd'}

def files(root):
    root=Path(root)
    candidates=[p for p in root.iterdir() if p.is_file()]
    for folder in FOLDERS:
        candidates.extend(p for p in (root/folder).rglob('*') if p.is_file())
    result=[]
    for p in candidates:
        parts=p.relative_to(root).parts
        if any(v in EXCLUDED_PARTS or v.endswith('.egg-info') for v in parts):continue
        if p.suffix in EXCLUDED_SUFFIXES or p.name.endswith('.private.json'):continue
        result.append(p)
    return sorted(set(result),key=lambda p:p.relative_to(root).as_posix())
