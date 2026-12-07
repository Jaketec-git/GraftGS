"""Frozen projection visibility, fresh E1 config and exact native camera records."""
from pathlib import Path
import sys,json
from graftgs.fresh import read,write_new,sha,REPO
root=Path(sys.argv[1]).resolve();m=read(root/'run.json');data=Path(m['data'])
sys.path.insert(0,str(root/'runtime/e1'))
import torch,numpy as np,cv2
from PIL import Image
from argparse import ArgumentParser
from arguments import ModelParams,PipelineParams
from scene import Scene,GaussianModel
from gaussian_renderer import render
p=ArgumentParser();lp=ModelParams(p);pp=PipelineParams(p)
a=p.parse_args(['-s',m['data'],'-m',m['model'],'--images','images','--train_gt','1',
                '--gt_idx',str(m['gt_idx']),'--resolution',str(m['resolution'])])
ds=lp.extract(a);pipe=pp.extract(a);g=GaussianModel(ds.sh_degree)
sc=Scene(ds,g,load_iteration=300,shuffle=False);cams=sc.getTrainCameras()
if [c.image_name for c in cams]!=[Path(n).stem for n in m['train_names']]:raise RuntimeError('Camera identity mismatch')
bg=torch.zeros(3,device='cuda');valid=np.load(root/'validity.npy').astype(bool);rows=[];records={}
with torch.inference_mode():
 for cam in cams:
    name=cam.image_name;projected=np.load(data/'projected_depth'/f'{name}.npy')
    pkg=render(cam,g,pipe,bg,kernel_size=ds.kernel_size)
    alpha=pkg['mask'].squeeze().cpu().numpy();depth=pkg['expected_depth'].squeeze().cpu().numpy()
    target=cam.mask.cpu().numpy()>0
    guard=cv2.dilate(target.astype(np.uint8),np.ones((5,5),np.uint8))>0
    small=np.asarray(Image.open(data/'projection_mask_small'/f'{name}.png').convert('L'))>127
    hit=np.isfinite(projected)&(projected>0)
    occupied=np.isfinite(depth)&(depth>0)&(alpha>=.5)
    visible=(~occupied)|(depth>=projected-np.maximum(.03*projected,.01))
    good=hit&visible&small
    weight=(~guard).astype(np.float32);weight[guard&good]=1
    if name==m['reference_name']:weight[:]=1
    weight*=valid
    np.save(data/'supervision_weights'/f'{name}.npy',weight)
    rows.append({'camera':name,'valid_target':int((target&good).sum()),'invalid_target':int((target&~good).sum()),
                 'weights_SHA256':sha(data/'supervision_weights'/f'{name}.npy')})
    records[name]={'image_name':name,'width':cam.image_width,'height':cam.image_height,
                  'FoVx':cam.FoVx,'FoVy':cam.FoVy,'znear':cam.znear,'zfar':cam.zfar,
                  'world_to_camera':cam.world_view_transform.T.cpu().tolist()}
write_new(data/'visibility_complete.json',{'complete':True,'rows':rows,'alpha_occupied':.5,
           'depth_relative_tolerance':.03,'depth_absolute_tolerance':.01,'source_model_SHA256':sha(Path(m['model'])/'point_cloud/iteration_300/point_cloud.ply')})
write_new(root/'cameras.json',records)
cfg=read(REPO/'configs/fresh_e1.json');train=[Path(n).stem for n in m['train_names']]
validation=[n for i,n in enumerate(train) if i%10==5 and n!=m['reference_name']]
cfg.update(scene=m['scene'],dataset=m['dataset'],reference=m['reference_name'],gt_idx=m['gt_idx'],
           ref_idx=m['ref_idx'],resolution=m['resolution'],validation_names=validation,
           training_names=[n for n in train if n not in validation],validation_source_directory=str(data))
write_new(data/'experiment_config.json',cfg)
