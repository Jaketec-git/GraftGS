"""Create an explicit raw-input config without reading a scene model."""
from pathlib import Path
import argparse,json
p=argparse.ArgumentParser(description=__doc__)
for key in ['images','masks','reference','train-list','pointmae','vgg19','output']:p.add_argument('--'+key,type=Path,required=True)
p.add_argument('--scene',required=True);p.add_argument('--dataset',choices=['Inpaint360','360-USID','custom'],required=True)
p.add_argument('--reference-camera',required=True,help='Image stem, no file extension; must be in the training list')
p.add_argument('--resolution',type=int,choices=[1,2,4,8],default=2)
p.add_argument('--mask-resolution',type=int,choices=[1,2,4,8],required=True)
p.add_argument('--mask-convention',choices=['white_remove','white_keep'],required=True)
a=p.parse_args();names=sorted(n.strip() for n in a.train_list.read_text().splitlines() if n.strip())
if len(names)<3 or len(set(names))!=len(names):p.error('At least three unique training images are required')
display=[Path(names[i]).stem for i in [0,(len(names)-1)//2,len(names)-1]]
spec={'schema':'graftgs_fresh_v1','fresh_profile':'E1_DGH_Visual-v1','dataset':a.dataset,'scene':a.scene,'seed':0,
      'images_dir':str(a.images.resolve()),'masks_dir':str(a.masks.resolve()),'train_views':names,
      'reference':{'path':str(a.reference.resolve()),'camera_id':a.reference_camera},
      'resolution':a.resolution,'mask_resolution':a.mask_resolution,'mask_convention':a.mask_convention,
      'dependencies':{'pointmae':str(a.pointmae.resolve()),'vgg19':str(a.vgg19.resolve())},
      'camera':{'mode':'estimate_from_images','model':'PINHOLE','single_camera':True,'max_image_size':1600,'max_features':8192,'threads':2},
      'display_cameras':display}
with a.output.open('x') as f:json.dump(spec,f,indent=2)
print(a.output.resolve())
