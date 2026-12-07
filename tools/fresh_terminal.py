"""DGH500, final visual refinement and independent fresh-process reconstruction."""
from pathlib import Path
import sys,os,json,random,time,collections,gc
from types import SimpleNamespace
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from graftgs.fresh import REPO,read,write_new,sha,disk_check,now
from graftgs.fresh_models import load,hashes,ah,FIELDS
from graftgs.native import from_arrays,camera,render_inpaint,rgb8,check_backend
from graftgs.frequency import blur
C0=.28209479177387814

def save_png(p,x):
    a=rgb8(x);Image.fromarray(a).save(p)
    return {'path':str(p),'SHA256':sha(p),'RGB_SHA256':ah(a),'raw_RGB_SHA256':ah(x.detach().cpu().numpy())}

def dgh(root,m):
    out=root/'dgh';out.mkdir(exist_ok=False)
    sys.path.insert(0,str(root/'runtime/e1'))
    from graftgs import fresh_graph
    fresh_graph.ROOT=root
    data=Path(m['data']);base=root/'e1/point_cloud/iteration_3000/point_cloud.ply'
    meta_path=root/'e1/surface_groups_3000.pt';meta=torch.load(meta_path,map_location='cpu')
    raw=load(root,'E1');initial_fields=hashes(raw);groups=meta['groups'].numpy()
    if len(groups)!=len(raw['_xyz']):raise RuntimeError('Fresh point identities do not match model')
    nids=np.flatnonzero(groups==2);np.save(out/'N_indices.npy',nids)
    if not len(nids):raise RuntimeError('No completion Gaussians; cannot run DGH')
    g=from_arrays(raw);dc=g._features_dc;del raw,meta;gc.collect()
    ids=torch.tensor(nids,device='cuda');cams={n:camera(v) for n,v in read(root/'cameras.json').items()}
    pipe=SimpleNamespace(debug=False);bg=torch.zeros(3,device='cuda');ref=m['reference_name'];w,h=m['image_size']
    valid=torch.tensor(np.load(root/'validity.npy'),device='cuda').bool()[None]
    def image(p,mask=False):
        with Image.open(p) as im:
            im=im.convert('L' if mask else 'RGB')
            if im.size!=(w,h):im=im.resize((w,h),Image.Resampling.NEAREST if mask else Image.Resampling.BILINEAR)
            a=np.array(im,copy=True)
        x=torch.from_numpy(a).cuda().float()
        return x[None] if mask else x.permute(2,0,1)/255
    def fwd(n):return render_inpaint(cams[n],g,pipe,bg,0,require_coord=False,require_depth=False)['render']
    def L1(x,y,z):return ((x-y).abs()*z).sum()/(3*z.sum()+1e-8)
    def H(x):return x.float()-blur(x.float(),2)
    config=read(REPO/'configs/fresh_dgh.json');e1cfg=read(data/'experiment_config.json')
    J=image(m['reference_path']);Mr=(image(data/'reference/mask'/f'{ref}.png',True)>0).float()*valid
    # Outside-image padding is invalid, while lawful pixels outside the hole may support filtering.
    Vr=valid.float();Dr=Mr*(F.avg_pool2d(Vr[None],13,1,6)[0]>1-1e-6);Jhp=H(J).detach()
    cache=collections.OrderedDict();cache_bytes=0;cache_peak=0
    paths={Path(n).stem:n for n in m['train_names']}
    def get_obs(name):
        nonlocal cache_bytes,cache_peak
        if name in cache:cache.move_to_end(name);return cache[name]
        target=image(data/'images'/paths[name]);hole=(image(data/'mask'/f'{name}.png',True)>0).float()
        K=(1-F.max_pool2d(hole[None],5,1,2)[0])*Vr;size=(target.numel()+K.numel())*4
        while cache and cache_bytes+size>config['GPU_target_cache_bytes']:
            _,v=cache.popitem(last=False);cache_bytes-=(v[0].numel()+v[1].numel())*4
        cache[name]=(target,K);cache_bytes+=size;cache_peak=max(cache_peak,cache_bytes);return target,K
    _,Kref=get_obs(ref)
    a={'scene':m['scene'],'surface_metadata':str(meta_path),'surface_metadata_SHA256':sha(meta_path),
       'matrices':str(Path(m['model'])/'train/ours_300'),'job':m,
       'surface_rule_source':str(root/'runtime/e1/surface_constraints.py'),
       'surface_rule_source_SHA256':sha(root/'runtime/e1/surface_constraints.py')}
    gp,graph_report=fresh_graph.build_graph(g,groups,None,None,a,Kref);graph=fresh_graph.GraphLoss(gp,'cuda')
    eligible=[Path(n).stem for n in m['train_names'] if Path(n).stem not in e1cfg['validation_names']]
    rng=random.Random(0);stack=[];schedule=[]
    for _ in range(500):
        if not stack:stack=eligible.copy()
        schedule.append(stack.pop(rng.randint(0,len(stack)-1)))
    write_new(out/'registration.json',{'created_at':now(),'protocol':config,'reference_SHA256':m['reference_SHA256'],
            'base_SHA256':sha(base),'N_indices_SHA256':ah(nids),'camera_schedule':schedule,
            'graph_SHA256':sha(gp),'no_test_RGB':True,'historical_terminal_used':False})
    eta=torch.nn.Parameter(torch.zeros_like(dc[ids]));opt=torch.optim.Adam([eta],**config['Adam'])
    native={};zero={};selected=m['configuration']['display_cameras']
    with torch.no_grad():
        for n in selected+[ref]:
            g._features_dc=dc;x=fwd(n);g._features_dc=dc.index_add(0,ids,eta);y=fwd(n)
            if not torch.equal(x,y):raise RuntimeError('Zero-increment native render mismatch')
            zero[n]=save_png(out/f'E1__{n}.png',y)
    gradients={};torch.cuda.reset_peak_memory_stats();started=time.monotonic()
    def grad(loss):
        v=torch.autograd.grad(loss,eta,retain_graph=True)[0]
        if not torch.isfinite(v).all():raise FloatingPointError('Nonfinite gradient')
        q=float(v.square().mean().sqrt());return {'eta_RMS':q,'RGB_delta_RMS':q/C0}
    with (out/'curve.jsonl').open('x') as log:
        for step,n in enumerate(schedule,1):
            if step%25==1:disk_check(root)
            target,K=get_obs(n);opt.zero_grad(set_to_none=True);g._features_dc=dc.index_add(0,ids,eta)
            pred=fwd(n);pr=fwd(ref);obs=L1(pred,target,K);lr=L1(pr,J,Mr)
            amp=(C0*eta).square().mean();lg=graph(C0*eta[:,0],False);lh=L1(H(pr),Jhp,Dr)
            loss=obs+lr+.01*amp+lg+lh
            if not all(torch.isfinite(v) for v in [obs,lr,amp,lg,lh,loss]):raise FloatingPointError('Nonfinite DGH loss')
            if step in [50,250,500]:gradients[str(step)]={k:grad(v) for k,v in [('data',obs+lr),('graph',lg),('detail',lh),('amplitude',amp)]}
            loss.backward()
            if eta.grad is None or not torch.isfinite(eta.grad).all():raise FloatingPointError('Nonfinite DGH update')
            opt.step()
            row={'step':step,'camera':n,'L_obs':float(obs),'L_ref':float(lr),'L_amp':float(amp),
                 'L_G_delta':float(lg),'L_H':float(lh),'total':float(loss),
                 'RGB_delta_RMS_after_update':float((C0*eta.detach()).square().mean().sqrt())}
            log.write(json.dumps(row)+'\n')
            if step%25==0:log.flush();print('DGH',step,flush=True)
            del pred,pr,loss,obs,lr,amp,lg,lh
    torch.cuda.synchronize();seconds=time.monotonic()-started
    g._features_dc=dc.index_add(0,ids,eta.detach());final={k:ah(getattr(g,k).detach().cpu().numpy()) for k in FIELDS}
    for k in FIELDS:
        if k!='_features_dc' and final[k]!=initial_fields[k]:raise RuntimeError('Frozen field changed')
    keep=torch.ones(len(dc),device='cuda',dtype=torch.bool);keep[ids]=False
    if not torch.equal(g._features_dc[keep],dc[keep]):raise RuntimeError('Old DC changed')
    changed=g._features_dc[ids].detach().cpu().numpy();initial=dc[ids].cpu().numpy()
    cp=out/'color_delta.npz'
    np.savez_compressed(cp,indices=nids,eta=eta.detach().cpu().numpy(),
        color_uint32_xor=np.bitwise_xor(changed.view(np.uint32),initial.view(np.uint32)),base_SHA256=np.array(sha(base)))
    with torch.no_grad():
        for n in selected+[ref]:native[n]=save_png(out/f'DGH__{n}.png',fwd(n))
    write_new(out/'complete.json',{'complete':True,'updates':500,'base_SHA256':sha(base),'compact_SHA256':sha(cp),
        'initial_fields':initial_fields,'final_fields':final,'N_count':len(nids),'graph':graph_report,
        'gradients_before_update':gradients,'reference_calls':500,'detail_support_pixels':int(Dr.sum()),
        'empty_detail':bool(Dr.sum()==0),'native':native,'zero_native':zero,'frozen_fields_and_old_DC_exact':True,
        'training_seconds':seconds,'cache_peak_bytes':cache_peak,'peak_allocated_bytes':torch.cuda.max_memory_allocated()})


def visual(root,m):
    from graftgs.refine_core import Session
    raw=load(root,'DGH');parent_fields=hashes(raw);del raw
    out=root/'visual';out.mkdir(exist_ok=False);data=Path(m['data'])
    ref=m['reference_name'];names=[Path(n).stem for n in m['train_names'] if Path(n).stem!=ref]
    keep=[names[int(i)] for i in np.linspace(0,len(names)-1,8,dtype=int)]
    a={'dataset':m['dataset'],'job':m,'identity':{'kind':'inpaint','base_ply':{'path':str(root/'e1/point_cloud/iteration_3000/point_cloud.ply')},
       'N_ids':str(root/'dgh/N_indices.npy'),'operations':[]},'reference_path':m['reference_path'],
       'reference_mask':str(data/'reference/mask'/f'{ref}.png'),'validity':str(root/'validity.npy'),
       'keep_cameras':keep,'display_cameras':m['configuration']['display_cameras'],'parent_fields':parent_fields,
       'training_inputs':{n:{'RGB':str(data/'images'/next(v for v in m['train_names'] if Path(v).stem==n)),
                              'mask':str(data/'mask'/f'{n}.png')} for n in keep}}
    protocol=read(REPO/'configs/final_visual_trials.json')['protocol']
    reg={'mainline_SHA256':sha(root/'dgh/complete.json'),'jobs':{m['scene']:a},'protocol':protocol}
    write_new(out/'registration.json',{'at':now(),'parent_kind':'fresh E1+DGH500','parent_fields':parent_fields,
        'reference_SHA256':m['reference_SHA256'],'keep_cameras':keep,'display_cameras':a['display_cameras'],
        'protocol':protocol,'historical_scene_terminal_used':False,'source_SHA256':sha(REPO/'graftgs/refine_core.py')})
    class Context:
        def __init__(self):
            self.reg=reg;self.folder=out;self.spec={'scene':m['scene'],'mode':'train'}
            self.camera_records=read(root/'cameras.json')
            self.snapshot=SimpleNamespace(load_model=lambda scene,variant:load(root,'DGH'))
        def check(self):disk_check(root)
        def parent_receipt(self,arrays):
            if hashes(arrays)!=parent_fields:raise RuntimeError('Fresh DGH parent changed')
            return {'parent_version':'fresh E1+DGH500','parent_manifest_SHA256':reg['mainline_SHA256'],
                    'parent_fields':parent_fields,'scene':m['scene']}
    session=Session(Context());results={}
    with torch.no_grad():
        for n in a['display_cameras']:save_png(out/f'Current__{n}.png',session.fwd(n)['render'])
    for arm in protocol['arms']:results[arm]=session.run_arm(arm,1000,False)
    write_new(out/'complete.json',{'complete':True,'arms':list(results),'updates':3000,
                                  'same_fresh_parent_each_arm':True,'historical_scene_terminal_used':False})


def verify(root,m):
    out=root/'verify';out.mkdir(exist_ok=False);rows=[]
    cam=read(root/'cameras.json');pipe=SimpleNamespace(debug=False);bg=torch.zeros(3,device='cuda')
    for variant in ['DGH','ColorFit','MaterialFit','SurfaceCapacity']:
        raw=load(root,variant);state=hashes(raw);g=from_arrays(raw);del raw;gc.collect()
        proof=read(root/'dgh/complete.json') if variant=='DGH' else read(root/'visual'/f'{variant}_complete.json')
        natives=proof['native'] if variant=='DGH' else proof['images'];checks=[]
        with torch.no_grad():
            for name in m['configuration']['display_cameras']:
                x=render_inpaint(camera(cam[name]),g,pipe,bg,0,require_coord=False,require_depth=False)['render']
                a=rgb8(x);saved=np.array(Image.open(natives[name]['path']))
                if not np.array_equal(a,saved) or ah(x.cpu().numpy())!=natives[name]['raw_RGB_SHA256']:
                    raise RuntimeError(f'Independent native reconstruction failed: {variant}/{name}')
                checks.append({'camera':name,'RGB8_equal':True,'float32_SHA256_equal':True})
        rows.append({'variant':variant,'seven_field_SHA256':state,'native_checks':checks})
        del g;gc.collect();torch.cuda.empty_cache()
    write_new(out/'complete.json',{'complete':True,'fresh_process':True,'models':rows,'historical_scene_model_used':False})


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve();m=read(root/'run.json');check_backend()
    {'dgh':dgh,'visual':visual,'verify':verify}[sys.argv[2]](root,m)
