"""Explicit dependencies and fixed budgets for the raw-input reconstruction chain."""
from pathlib import Path
import sys
from .fresh import REPO,read,write_new,sha,environment,require_receipt,run_commands,science_lock

STAGES=('deletion','deleted_depth','depth_clouds','pointmae_train','pointmae_infer',
        'projection','refinement_train','refinement_test','supervision','visibility','e1','dgh','visual','verify')

def execute(root,stage):
    root=Path(root).resolve();m=read(root/'run.json');data=Path(m['data']);model=Path(m['model'])
    science_lock(root)
    base=root/'runtime/base';pmae=base/'Point-MAE';e1=root/'e1';env=environment(m)
    previous='initial' if stage=='deletion' else STAGES[STAGES.index(stage)-1]
    require_receipt(root,previous)
    if (root/'receipts'/f'{stage}.json').exists():
        require_receipt(root,stage);print('REUSE_VERIFIED',stage,flush=True);return
    flags=['-s',str(data),'-m',str(model),'--dataset',m['adapter_dataset'],
           '--train_gt','1','--gt_idx',str(m['gt_idx']),'--resolution',str(m['resolution'])]
    def cmd(script,args=(),cwd=base,seed=True):
        return {'argv':[sys.executable,str(script),*map(str,args)],'cwd':str(cwd),'seeded':seed}
    if stage=='deletion':
        commands=[cmd(base/'train_decompose.py',flags+['--load_iteration',30000,'--iterations',301,'--test_iterations',-1,'--checkpoint_iterations',-1])]
        outputs=[model/'point_cloud/iteration_300/point_cloud.ply',model/'center_coord.npy',model/'obj_idx.npy']
    elif stage=='deleted_depth':
        commands=[cmd(base/'render_depth.py',flags+['--iteration',300,'--skip_test'])]
        outputs=[model/'train/ours_300/depth_npy'/f'{m["reference_name"]}.npy']
    elif stage=='depth_clouds':
        commands=[cmd(base/'make_ply_from_depth.py',flags+['--ref_idx',m['ref_idx']])]
        outputs=[data/'ply_infer'/f'{m["reference_name"]}_{i}.ply' for i in range(1,6)]
        outputs += [data/'ply_mask_300'/f'{m["reference_name"]}.ply']
    elif stage=='pointmae_train':
        commands=[cmd(pmae/'main.py',['--config','cfgs/custom.yaml','--start_ckpts','pretrain.pth',
                    '--exp_name','fresh','--scene',m['scene'],'--dataset',m['adapter_dataset'],
                    '--epoch',50,'--num_workers',0,'--seed',0],pmae)]
        outputs=[pmae/'experiments/custom/cfgs/fresh/ckpt-epoch-050.pth']
    elif stage=='pointmae_infer':
        commands=[cmd(pmae/'main_vis.py',['--config','cfgs/custom.yaml','--ckpts','experiments/custom/cfgs/fresh/ckpt-epoch-050.pth',
                    '--exp_name','fresh_inference','--scene',m['scene'],'--dataset',m['adapter_dataset'],
                    '--mask_ratio',.4,'--infer',1,'--vis',f'inference_results/{m["scene"]}_finetune',
                    '--infer_iter',200,'--ref_name',m['reference_name'],'--num_workers',0],pmae)]
        outputs=[pmae/f'inference_results/{m["scene"]}_finetune/merge.ply']
    elif stage=='projection':
        commands=[cmd(base/'proj_transfer.py',flags+['--ref_idx',m['ref_idx'],'--threshold',.5])]
        outputs=[data/f'completed_depth_{m["reference_name"]}.npy']
    elif stage=='refinement_train':
        commands=[cmd(base/'refine_model/train_refine.py',['--source',data,'--output',model,'--epoch',201],base/'refine_model')]
        outputs=[base/f'refine_model/checkpoints/{m["scene"]}/checkpoint_epoch_200.pth']
    elif stage=='refinement_test':
        commands=[cmd(base/'refine_model/test_refine.py',['--source',data,'--output',model,'--epoch',200,'--prepare_data',0],base/'refine_model')]
        outputs=[base/f'refine_model/output/{m["scene"]}/{n}' for n in m['train_names']]
    elif stage=='supervision':
        commands=[cmd(REPO/'tools/fresh_supervision.py',[root],seed=False)]
        outputs=[data/'surface_projection.json']
    elif stage=='visibility':
        commands=[cmd(REPO/'tools/fresh_visibility.py',[root])]
        outputs=[data/'visibility_complete.json',data/'experiment_config.json',root/'cameras.json']
    elif stage=='e1':
        (e1/'point_cloud').mkdir(parents=True,exist_ok=False)
        (e1/'point_cloud/iteration_300').symlink_to(model/'point_cloud/iteration_300',target_is_directory=True)
        a=['-s',data,'-m',e1,'--dataset',m['adapter_dataset'],'--train_gt',1,'--gt_idx',m['gt_idx'],
           '--ref_idx',m['ref_idx'],'--load_iteration',300,'--iterations',3000,'--images','refined_images',
           '--resolution',m['resolution'],'--regularization_from_iter',500,
           '--test_iterations',-1,'--save_iterations',3000,'--checkpoint_iterations',-1]
        commands=[cmd(root/'runtime/e1/train_compose.py',a,root/'runtime/e1')]
        outputs=[e1/'point_cloud/iteration_3000/point_cloud.ply',e1/'surface_groups_3000.pt']
    elif stage in ('dgh','visual','verify'):
        commands=[cmd(REPO/'tools/fresh_terminal.py',[root,stage])]
        outputs=[root/stage/'complete.json']
    else:raise ValueError(stage)
    run_commands(root,stage,commands,env,outputs)

def run_remaining(root):
    for stage in STAGES:execute(root,stage)
    from .fresh_audit import audit
    audit(root)
