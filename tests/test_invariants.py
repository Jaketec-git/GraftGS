"""CPU invariants for asset identity, evaluator semantics and explicit pairing."""
import hashlib,json,math,os,subprocess,sys,tempfile,unittest
from pathlib import Path
import numpy as np
import torch
from graftgs.assets import AssetStore
from graftgs.metrics import tensor_rgb8,error_metrics,ssim_uniform7,aggregate
from graftgs.evaluation import validate
from graftgs.snapshot import Snapshot

class AssetTests(unittest.TestCase):
    def test_integrity_and_change_after_first_read(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"data";p.write_bytes(b"abc");h=hashlib.sha256(b"abc").hexdigest()
            store=AssetStore({h:{"bytes":3}},path_map={h:str(p)})
            self.assertEqual(store[h],p)
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):store[h]
    def test_relative_map_is_relative_to_its_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data";p.write_bytes(b"x");h=hashlib.sha256(b"x").hexdigest()
            m=Path(d)/"map.json";m.write_text(json.dumps({h:"data"}))
            self.assertEqual(AssetStore({h:{"bytes":1}},path_map=m)[h],p)
    def test_missing_and_unregistered_are_hard_errors(self):
        with tempfile.TemporaryDirectory() as d:
            s=AssetStore({"a"*64:{"bytes":2}},d)
            with self.assertRaises(FileNotFoundError):s["a"*64]
            with self.assertRaises(ValueError):s["b"*64]
    def test_checks_survive_optimized_python(self):
        command="from graftgs.assets import AssetStore; AssetStore({})['unregistered']"
        r=subprocess.run([sys.executable,"-O","-c",command],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0);self.assertIn("Unregistered dependency",r.stderr)
    def test_snapshot_asset_uses_strict_store(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"models").mkdir();(root/"assets").mkdir()
            h=hashlib.sha256(b"asset").hexdigest()
            (root/"assets"/h).write_bytes(b"asset")
            (root/"models/index.json").write_text(json.dumps({"schema":"graftgs_visual_snapshot_v1"}))
            (root/"models/assets.lock.json").write_text(json.dumps({"assets":{h:{"bytes":5}}}))
            snap=Snapshot(root)
            self.assertEqual(snap.asset(h),root/"assets"/h)
            (root/"assets"/h).write_bytes(b"wrong")
            with self.assertRaises(ValueError):snap.asset(h)
    def test_explicit_variant_no_default(self):
        snap=Snapshot()
        with self.assertRaises(ValueError):snap.variants("i360_bag","best")
        with self.assertRaises(KeyError):snap.variants("not_a_scene","Current")
        self.assertIsNone(snap.parent_loader)

class MetricTests(unittest.TestCase):
    def test_native_quantization_half_up(self):
        from graftgs.refine_core import rgb8
        x=torch.tensor([-.1,0.,.5/255,1.5/255,254.5/255,1.1],dtype=torch.float32)[None,None].repeat(3,1,1)
        self.assertEqual(rgb8(x)[0,:,0].tolist(),[0,0,1,2,255,255])
    def test_psnr_known_constant_and_perfect(self):
        p=tensor_rgb8(np.full((10,12,3),100,np.uint8));t=tensor_rgb8(np.full((10,12,3),90,np.uint8))
        v=error_metrics(p,t);actual=float(p[0,0,0]-t[0,0,0])
        self.assertAlmostEqual(v["PSNR"],-20*math.log10(actual),places=12)
        self.assertEqual(error_metrics(t,t)["PSNR"],math.inf)
    def test_ssim_independent_numpy_windows(self):
        rng=np.random.RandomState(3)
        a=rng.randint(0,256,(11,13,3),dtype=np.uint8);b=rng.randint(0,256,(11,13,3),dtype=np.uint8)
        x=tensor_rgb8(a);y=tensor_rgb8(b);ax=x.numpy().astype(np.float64);by=y.numpy().astype(np.float64);values=[]
        for c in range(3):
            for iy in range(11-6):
                for ix in range(13-6):
                    u=ax[c,iy:iy+7,ix:ix+7].ravel();v=by[c,iy:iy+7,ix:ix+7].ravel()
                    covariance=np.sum((u-u.mean())*(v-v.mean()))/48
                    values.append(((2*u.mean()*v.mean()+.01**2)*(2*covariance+.03**2))/((u.mean()**2+v.mean()**2+.01**2)*(u.var(ddof=1)+v.var(ddof=1)+.03**2)))
        self.assertAlmostEqual(ssim_uniform7(x,y),float(np.mean(values)),places=12)
    def test_empty_region_is_not_zero_error(self):
        p=torch.zeros(3,8,8)
        self.assertEqual(error_metrics(p,p,torch.zeros(8,8,dtype=torch.bool)),{"pixels":0,"MAE":None,"MSE":None,"PSNR":None})
        self.assertIsNone(ssim_uniform7(p[:,:6],p[:,:6]))
    def test_reject_float_or_wrong_image_shape(self):
        with self.assertRaises(ValueError):tensor_rgb8(np.zeros((10,10,3),np.float32))
        with self.assertRaises(ValueError):error_metrics(torch.zeros(3,9,9),torch.zeros(3,8,9))
    def test_no_dataset_pooling_and_both_weights(self):
        rows=[{"dataset":"A","scene":"s1","variant":"v","PSNR":10.},{"dataset":"A","scene":"s1","variant":"v","PSNR":20.},{"dataset":"A","scene":"s2","variant":"v","PSNR":30.},{"dataset":"B","scene":"b","variant":"v","PSNR":1.}]
        a=aggregate(rows,["PSNR"])
        self.assertEqual(a["A"]["v"]["scene_equal"]["PSNR"]["mean"],22.5)
        self.assertEqual(a["A"]["v"]["view_weighted"]["PSNR"]["mean"],20.)
        self.assertEqual(a["B"]["v"]["scene_equal"]["PSNR"]["mean"],1.)

class PairingTests(unittest.TestCase):
    def manifest(self):
        r={"dataset":"A","scene":"s","variant":"v","camera":"test1","gt_camera":"test1","historical_teacher_view":False,"camera_mapping_evidence":"frozen mapping hash","model_identity":"checkpoint SHA","prediction_stage":"native","size":[10,10],"gt":{"SHA256":"a"*64,"transform":"identity"}}
        return {"schema":"graftgs_evaluation_pairs_v1","profile":"rgb8-uniform7-samplecov-lpips-alex-v1","all_terminals_frozen_before_evaluation":True,"pairs":[r]}
    def test_valid(self):self.assertEqual(len(validate(self.manifest())),1)
    def test_wrong_camera_rejected(self):
        m=self.manifest();m["pairs"][0]["gt_camera"]="other"
        with self.assertRaises(ValueError):validate(m)
    def test_different_gt_transform_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r["variant"]="other";r["gt"]={"SHA256":"a"*64,"transform":"PIL-BICUBIC-RGB8"};m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_incomplete_comparison_views_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r.update(variant="other",camera="test2",gt_camera="test2");m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_different_region_masks_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r["variant"]="other";r["regions"]={"SHA256":"b"*64};m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_per_view_checkpoint_selection_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r.update(camera="test2",gt_camera="test2",model_identity="another checkpoint");m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_native_pp_mixing_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r.update(camera="test2",gt_camera="test2",prediction_stage="PP");m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_native_pp_mixing_across_scenes_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r.update(scene="other_scene",prediction_stage="PP");m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_incomplete_comparison_scenes_rejected(self):
        m=self.manifest();r=dict(m["pairs"][0]);r.update(scene="other_scene",variant="other");m["pairs"].append(r)
        with self.assertRaises(ValueError):validate(m)
    def test_teacher_status_must_be_explicit(self):
        m=self.manifest();del m["pairs"][0]["historical_teacher_view"]
        with self.assertRaises(ValueError):validate(m)

if __name__=="__main__":
    torch.set_num_threads(1)
    unittest.main(verbosity=2)
