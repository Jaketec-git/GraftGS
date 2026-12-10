"""Read-only identity check. No calibration, training or data rewriting."""
import argparse,hashlib,json,pathlib
from PIL import Image
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def check(p,rec,mask=False):
 if not p.is_file():raise RuntimeError("missing: "+str(p))
 if p.stat().st_size!=rec['bytes'] or sha(p)!=rec['SHA256']:raise RuntimeError("bytes/SHA mismatch: "+str(p))
 with Image.open(p) as im:
  if list(im.size)!=rec['size']:raise RuntimeError("dimensions mismatch: "+str(p))
  if mask and (im.mode!='L' or not set(im.tobytes()) <= {0,255}):raise RuntimeError("nonbinary mask: "+str(p))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--dataset-root',type=pathlib.Path);ap.add_argument('--all-scenes',action='store_true');ap.add_argument('--include-tests',action='store_true');ap.add_argument('--masks-only',action='store_true')
 a=ap.parse_args();root=pathlib.Path(__file__).resolve().parents[1]
 m=json.loads((root/'garden_toys_fresh/input_manifest.json').read_text('utf-8'))
 for x in m['inputs']:check(root/x['mask']['path'],x['mask'],True)
 n=0
 if not a.masks_only:
  if a.dataset_root is None:ap.error('--dataset-root is required unless --masks-only')
  if a.all_scenes:
   for p in sorted((root/'dataset_manifests').glob('*/inputs.json')):
    s=json.loads(p.read_text('utf-8'))
    for x in s['RGB']:
     if x['role']=='test' and not a.include_tests:continue
     check(a.dataset_root/s['scene']/'images'/x['name'],x);n+=1
  else:
   for x in m['inputs']:check(a.dataset_root/'garden_toys/images'/x['name'],x['RGB']);n+=1
 print(json.dumps({'complete':True,'masks_checked':len(m['inputs']),'RGB_checked':n,'updated_files':0}))
if __name__=='__main__':main()
