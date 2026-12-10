"""Input/lineage failure checks; they do not simulate successful scientific training."""
from pathlib import Path
import unittest,tempfile,json,sys,subprocess,os,uuid
from types import SimpleNamespace
from unittest import mock
import numpy as np
from PIL import Image
from graftgs import fresh

class FreshTests(unittest.TestCase):
 def setUp(self):
    if os.name=='nt':
        self.tmp=None;self.root=fresh.REPO/'.test_tmp'/uuid.uuid4().hex;self.root.mkdir(parents=True)
    else:
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    for n in ['images','masks']:(self.root/n).mkdir()
    Image.new('RGB',(48,32),(80,90,100)).save(self.root/'images/a.png')
    Image.fromarray(np.full((16,24),255,np.uint8)).save(self.root/'masks/a.png')
    self.spec={'schema':'graftgs_fresh_v1','fresh_profile':'E1_DGH_Visual-v1','dataset':'custom','scene':'test',
      'seed':0,'images_dir':'images','masks_dir':'masks','train_views':['a.png'],
      'reference':{'path':'images/a.png','camera_id':'a'},'resolution':2,'mask_resolution':2,
      'mask_convention':'white_remove','dependencies':{},'camera':{},'display_cameras':['a']}
 def tearDown(self):
    if self.tmp is not None:self.tmp.cleanup()
 def run_bad(self,error):
    p=self.root/'scene.json';p.write_text(json.dumps(self.spec))
    with self.assertRaises(error):fresh.prepare(SimpleNamespace(config=p,output=self.root/'out'))
    self.assertFalse((self.root/'out').exists())
 def test_terminal_input_is_not_a_fresh_key(self):
    self.spec['base_ply']='old.ply';self.run_bad(ValueError)
 def test_reference_camera_must_match(self):
    self.spec['reference']['camera_id']='other';self.run_bad(ValueError)
 def test_mask_dimension_is_declared_not_silently_resized(self):
    Image.new('L',(48,32),255).save(self.root/'masks/a.png');self.run_bad(ValueError)
 def test_nonbinary_mask_is_rejected(self):
    Image.new('L',(24,16),127).save(self.root/'masks/a.png');self.run_bad(ValueError)
 def test_reference_size_is_checked(self):
    Image.new('RGB',(47,32)).save(self.root/'reference.png');self.spec['reference']['path']='reference.png';self.run_bad(ValueError)
 def test_missing_mask(self):
    (self.root/'masks/a.png').unlink();self.run_bad(FileNotFoundError)
 def test_predecessor_change_is_detected(self):
    p=self.root/'new.ply';p.write_bytes(b'new');r=self.root/'receipts';r.mkdir()
    (r/'x.json').write_text(json.dumps({'complete':True,'outputs_SHA256':{str(p):fresh.sha(p)}}))
    fresh.require_receipt(self.root,'x');p.write_bytes(b'changed')
    with self.assertRaises(RuntimeError):fresh.require_receipt(self.root,'x')
 def test_compiler_products_do_not_change_source_lock_but_runtime_edits_do(self):
    checkout=self.root/'checkout';run=self.root/'newrun'
    for name in ['graftgs','tools','fresh_guard','configs','vendor/scene_pipeline','vendor/e1_overlay']:
        (checkout/name).mkdir(parents=True,exist_ok=True)
    source=checkout/'vendor/scene_pipeline/stage.py';source.write_text('value=1\n')
    for variant in ['base','e1']:
        p=run/'runtime'/variant;p.mkdir(parents=True);(p/'stage.py').write_bytes(source.read_bytes())
    with mock.patch.object(fresh,'REPO',checkout):
        fresh.science_lock(run)
        b=checkout/'vendor/scene_pipeline/build';b.mkdir();(b/'extension.so').write_bytes(b'compiled')
        fresh.science_lock(run)
        (run/'runtime/base/stage.py').write_text('value=2\n')
        with self.assertRaisesRegex(RuntimeError,'Isolated runtime source changed'):fresh.science_lock(run)
 def test_model_read_guard_blocks_external_terminal_even_under_optimized_python(self):
    run=self.root/'run';run.mkdir();(run/'run.json').write_text(json.dumps({'root':str(run),'generic_weights':{}}))
    outside=self.root/'historical.ply';outside.write_bytes(b'old')
    env=os.environ.copy();env['PYTHONUTF8']='1';env['GRAFTGS_FRESH_RUN']=str(run/'run.json');env['PYTHONPATH']=str(fresh.REPO/'fresh_guard')
    q=subprocess.run([sys.executable,'-O','-c',f'open({str(outside)!r},"rb").read()'],env=env,capture_output=True,text=True)
    self.assertNotEqual(q.returncode,0);self.assertIn('unregistered model/array',q.stderr)
    allowed=run/'new.ply';allowed.write_bytes(b'new')
    q=subprocess.run([sys.executable,'-c',f'open({str(allowed)!r},"rb").read()'],env=env,capture_output=True,text=True)
    self.assertEqual(q.returncode,0,q.stderr)

if __name__=='__main__':unittest.main()
