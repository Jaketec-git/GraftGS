import * as pc from './vendor/playcanvas-2.24.3.js';
import {corner, vertex, fragment, shChunk} from './cube-shaders.js';

// The texture layout follows PlayCanvas's MIT-licensed compressed splat format.
// The GRAFTGS1 envelope adds symmetric per-coefficient SH ranges and gzip transport.
class WebSplatData {
  constructor(buffer) {
    const header = new DataView(buffer);
    this.numSplats = header.getUint32(8, true);
    this.numChunks = header.getUint32(12, true);
    this.chunkSize = 18; this.shBands = 3;
    this.ranges = new Float32Array(buffer, 16, 45);
    this.chunkData = new Float32Array(buffer, 196, this.numChunks * 18);
    const offset = 196 + this.numChunks * 72;
    this.vertexData = new Uint32Array(buffer, offset, this.numSplats * 4);
    // PlayCanvas creates uint32 views from .buffer, so each SH stream must own its buffer.
    for (let i=0;i<3;i++) this[`shData${i}`] = new Uint8Array(buffer, offset + this.numSplats * 16 * (i+1), this.numSplats * 16).slice();
  }
  getCenters() {
    const out = new Float32Array(this.numSplats * 3);
    for (let i=0;i<this.numSplats;i++) {
      const chunk = Math.floor(i/256)*18, bits = this.vertexData[i*4];
      const t = [bits>>>21,(bits>>>11)&1023,bits&2047];
      for (let j=0;j<3;j++) {
        const f=t[j]/(j===1?1023:2047);
        out[i*3+j] = this.chunkData[chunk+j]*(1-f)+this.chunkData[chunk+j+3]*f;
      }
    }
    return out;
  }
  getChunks(out) { for(let i=0;i<this.numChunks;i++) out.set(this.chunkData.subarray(i*18,i*18+6),i*6); }
  calcAabb(result) {
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity];
    for(let i=0;i<this.numChunks;i++) {
      const p=i*18, radius=3*Math.exp(Math.max(...this.chunkData.subarray(p+9,p+12)));
      for(let a=0;a<3;a++) {lo[a]=Math.min(lo[a],this.chunkData[p+a]-radius);hi[a]=Math.max(hi[a],this.chunkData[p+3+a]+radius);}
    }
    result.center.set(...lo.map((v,i)=>(v+hi[i])/2));
    result.halfExtents.set(...lo.map((v,i)=>(hi[i]-v)/2));
    return true;
  }
}

export async function createCubeViewer({canvas, frame, manifest, onStatus, onPose, onReady}) {
  if (!('DecompressionStream' in window) || !window.WebGL2RenderingContext) throw new Error('This browser cannot open the 3D viewer. The image comparisons are still available above.');
  const models=['removed','graftgs'].map(id=>manifest.models.find(model=>model.id===id));
  if(models.some(model=>!model)) throw new Error('The before and after models are missing.');
  if(manifest.cameras.length!==9 || !manifest.orbitTarget?.every(Number.isFinite)) throw new Error('The scene cameras are incomplete.');
  const app=new pc.Application(canvas, {graphicsDeviceOptions:{alpha:false,antialias:false,powerPreference:'high-performance',preserveDrawingBuffer:true}});
  app.autoRender=false;
  app.scene.gammaCorrection=pc.GAMMA_NONE;
  app.scene.toneMapping=pc.TONEMAP_NONE;
  const cameras=[], instances=[], resources=[], layers=[];
  const state={scene:manifest.scene,ready:false,active:true,failed:false,loaded:0,pose:0,preset:0,renderedFrames:0,sorts:0,models:models.map(m=>m.id),points:models.map(m=>m.points),layout:'side-by-side',download:{}};
  const loadStarted=performance.now();
  let worker=null, pendingReject=null, disposed=false, renderUntil=0;
  let position=new pc.Vec3(), rotation=new pc.Quat();
  let target=new pc.Vec3(...manifest.orbitTarget), worldUp=new pc.Vec3();
  const total=models.reduce((sum,m)=>sum+m.bytes,0), pointers=new Map();
  const abort=new AbortController();
  const requestRender=()=>{if(!disposed && state.active && !document.hidden) {renderUntil=performance.now()+180;app.renderNextFrame=true;}};
  app.on('update',()=>{if(state.active&&!document.hidden&&performance.now()<renderUntil)app.renderNextFrame=true;});
  app.on('postrender',()=>{
    state.renderedFrames++;
    canvas.dataset.diagnostics=JSON.stringify({...state,canvas:[canvas.width,canvas.height],
      cameraMatrices:cameras.map(c=>Array.from(c.getWorldTransform().data)),reference:manifest.cameras[currentReference].id,
      renderer:app.graphicsDevice.deviceType});
  });
  for(let i=0;i<models.length;i++) {
    const layer=new pc.Layer({name:`${manifest.scene} ${models[i].id}`});
    app.scene.layers.push(layer);layers.push(layer);
    const cam=new pc.Entity(`Camera ${models[i].id}`);
    cam.addComponent('camera',{clearColor:new pc.Color(0,0,0,1),layers:[layer.id],nearClip:manifest.clipNear,farClip:manifest.clipFar,
      rect:new pc.Vec4(i*.5,0,.5,1),scissorRect:new pc.Vec4(i*.5,0,.5,1),priority:i,
      fov:manifest.cameras[0].fov,aspectRatioMode:pc.ASPECT_MANUAL,aspectRatio:manifest.nativeWidth/manifest.nativeHeight,
      gammaCorrection:pc.GAMMA_NONE,toneMapping:pc.TONEMAP_NONE});
    app.root.addChild(cam);cameras.push(cam);
  }
  function applyPose(manual=false) {
    for(const cam of cameras) {cam.setPosition(position);cam.setRotation(rotation);}
    state.pose++;
    if(manual) state.preset=-1;
    onPose({preset:state.preset,reference:currentReference,pose:state.pose});
    requestRender();
  }
  let currentReference=0;
  function setPreset(index) {
    if(!Number.isInteger(index) || index<0 || index>=manifest.cameras.length)return;
    currentReference=index;state.preset=index;
    const c=manifest.cameras[index], m=c.cameraToWorld;
    const mat=new pc.Mat4().set(m[0].map((_,i)=>m.map(row=>row[i])).flat());
    mat.getTranslation(position);rotation.setFromMat4(mat).normalize();
    worldUp.set(m[0][1],m[1][1],m[2][1]).normalize();
    target.set(...manifest.orbitTarget);
    for(const camera of cameras) camera.camera.fov=c.fov;
    applyPose();
  }
  function resize() {
    if(disposed || !frame.clientWidth) return;
    // Cap the display resolution; retain the same complete models on every device.
    const resolutionCap=models.reduce((n,m)=>n+m.points,0)>5000000?1440:1920;
    const width=Math.max(2,Math.round(Math.min(resolutionCap,frame.clientWidth*Math.min(devicePixelRatio,1.5))/2)*2);
    const stacked=matchMedia('(max-width:640px)').matches;
    state.layout=stacked?'stacked':'side-by-side';
    const positions=stacked?[[0,.5,1,.5],[0,0,1,.5]]:[[0,0,.5,1],[.5,0,.5,1]];
    cameras.forEach((camera,i)=>{
      camera.camera.rect=new pc.Vec4(...positions[i]);
      camera.camera.scissorRect=new pc.Vec4(...positions[i]);
    });
    const height=Math.max(2,Math.round(width*frame.clientHeight/frame.clientWidth/2)*2);
    app.graphicsDevice.resizeCanvas(width,height);requestRender();
  }
  const observer=new ResizeObserver(resize);observer.observe(frame);
  function rotate(dx,dy) {
    const yaw=new pc.Quat().setFromAxisAngle(worldUp,-dx*.20);
    const right=rotation.transformVector(pc.Vec3.RIGHT,new pc.Vec3());
    const pitch=new pc.Quat().setFromAxisAngle(right,-dy*.20);
    const delta=new pc.Quat().mul2(yaw,pitch);
    const offset=position.clone().sub(target);delta.transformVector(offset,offset);
    position.copy(target).add(offset);rotation.mul2(delta,rotation).normalize();applyPose(true);
  }
  function pan(dx,dy) {
    const h=frame.clientHeight/(state.layout==='stacked'?2:1), distance=position.distance(target);
    const scale=2*distance*Math.tan(cameras[0].camera.fov*Math.PI/360)/Math.max(h,1);
    const right=rotation.transformVector(pc.Vec3.RIGHT,new pc.Vec3()).mulScalar(-dx*scale);
    const up=rotation.transformVector(pc.Vec3.UP,new pc.Vec3()).mulScalar(dy*scale);
    const delta=right.add(up);position.add(delta);target.add(delta);applyPose(true);
  }
  function zoom(factor) {
    const delta=position.clone().sub(target), distance=delta.length();
    const next=Math.min(manifest.maxDistance,Math.max(manifest.minDistance,distance*factor));
    position.copy(target).add(delta.mulScalar(next/Math.max(distance,1e-6)));applyPose(true);
  }
  function gesture() {
    const p=[...pointers.values()];
    if(p.length<2)return null;
    return {x:(p[0].x+p[1].x)/2,y:(p[0].y+p[1].y)/2,d:Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y)};
  }
  const surfaces=[...frame.querySelectorAll('.orbit-surface')];
  for(const surface of surfaces) {
    surface.addEventListener('pointerdown',event=>{
      if(!state.ready)return;
      event.preventDefault();surface.focus({preventScroll:true});surface.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});surface.classList.add('dragging');
    },{signal:abort.signal});
    surface.addEventListener('pointermove',event=>{
      if(!pointers.has(event.pointerId))return;
      const previous=pointers.get(event.pointerId), before=gesture();
      pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
      const after=gesture();
      if(before&&after) {zoom(before.d/Math.max(after.d,1));pan(after.x-before.x,after.y-before.y);}
      else if(event.buttons===2||event.shiftKey) pan(event.clientX-previous.x,event.clientY-previous.y);
      else rotate(event.clientX-previous.x,event.clientY-previous.y);
    },{signal:abort.signal});
    for(const name of ['pointerup','pointercancel','lostpointercapture'])surface.addEventListener(name,event=>{
      pointers.delete(event.pointerId);surface.classList.remove('dragging');
    },{signal:abort.signal});
    surface.addEventListener('contextmenu',event=>event.preventDefault(),{signal:abort.signal});
    surface.addEventListener('wheel',event=>{
      if(!state.ready)return;
      event.preventDefault();zoom(Math.exp(Math.max(-200,Math.min(200,event.deltaY))*.002));
    },{passive:false,signal:abort.signal});
    surface.addEventListener('keydown',event=>{
      if(!state.ready)return;
      const actions={ArrowLeft:()=>rotate(-20,0),ArrowRight:()=>rotate(20,0),ArrowUp:()=>rotate(0,-20),ArrowDown:()=>rotate(0,20),'+':()=>zoom(.88),'=':()=>zoom(.88),'-':()=>zoom(1.12),'r':()=>setPreset(currentReference),'R':()=>setPreset(currentReference)};
      if(event.shiftKey) Object.assign(actions,{ArrowLeft:()=>pan(-20,0),ArrowRight:()=>pan(20,0),ArrowUp:()=>pan(0,-20),ArrowDown:()=>pan(0,20)});
      if(actions[event.key]){event.preventDefault();actions[event.key]();}
    },{signal:abort.signal});
  }
  canvas.addEventListener('webglcontextlost',event=>{
    event.preventDefault();state.failed=true;state.ready=false;state.active=false;
    onStatus('The graphics context was lost. Retry 3D; the image gallery is still available.',true);
  },{signal:abort.signal});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)requestRender();},{signal:abort.signal});
  setPreset(0);resize();app.start();

  function loadModels() {
    const slots=models.map(()=>({}));
    const promises=slots.map(slot=>{
      const promise=new Promise((resolve,reject)=>Object.assign(slot,{resolve,reject}));
      promise.catch(()=>{});return promise;
    });
    pendingReject=error=>slots.forEach(slot=>slot.reject(error));
    worker=new Worker(new URL('./cube-worker.js?v=20261209-speed1',import.meta.url));
    worker.onmessage=({data})=>{
      if(data.stats)state.download=data.stats;
      if(data.error){pendingReject?.(new Error(data.error));worker?.terminate();worker=null;}
      else if(data.ready){slots[data.modelIndex].resolve(data.buffer);}
      else if(data.complete){worker?.terminate();worker=null;pendingReject=null;requestRender();}
      else if(data.progress!==undefined&&!state.ready){
        const fraction=Math.min(1,data.progress/total);
        const label=fraction>=1?'Preparing 3D…':data.stats?.networkBytes===0&&data.stats?.cachedBytes>0?'Opening cached 3D':'Loading 3D';
        onStatus(fraction>=1?label:`${label} · ${Math.floor(100*fraction)}%`,false,fraction);
      }
    };
    worker.onerror=()=>{pendingReject?.(new Error('The 3D download could not be decoded.'));worker?.terminate();worker=null;};
    onStatus('Loading 3D · 0%',false,0);
    worker.postMessage({models:models.map(spec=>({id:spec.id,points:spec.points,bytes:spec.bytes,
      parts:(spec.parts||[{url:spec.url,bytes:spec.bytes,SHA256:spec.SHA256}]).map(part=>({...part,url:new URL(part.url,document.baseURI).href}))}))});
    return promises;
  }
  async function load() {
    try {
      const downloads=loadModels();
      for(let i=0;i<models.length;i++) {
        const spec=models[i], buffer=await downloads[i];
        if(disposed) return;
        const data=new WebSplatData(buffer);
        const resource=new pc.GSplatCompressedResource(app.graphicsDevice,data);
        const instance=new pc.GSplatInstance(resource,{scene:app.scene});
        const material=instance.material;
        material.shaderChunks.glsl.set('gsplatCornerVS',corner);
        material.shaderChunks.glsl.set('gsplatVS',vertex);
        material.shaderChunks.glsl.set('gsplatPS',fragment);
        material.shaderChunks.glsl.set('gsplatCompressedSHVS',shChunk(data.ranges));
        material.setParameter('minPixelSize',0);material.update();
        const entity=new pc.Entity(spec.id);
        entity.addComponent('gsplat',{unified:false,layers:[layers[i].id],castShadows:false});
        entity.gsplat.instance=instance;app.root.addChild(entity);
        instance.sorter.on('updated',()=>{state.sorts++;requestRender();});
        instances.push(instance);resources.push(resource);
        resource.gsplatData={numSplats:spec.points}; // GPU textures + CPU centers own the needed data now.
        state.loaded=i+1;
        document.getElementById(`cube-${spec.id}-poster`).hidden=true;
        requestRender();
        worker?.postMessage({consume:true});
      }
      state.ready=true;state.loadMs=Math.round(performance.now()-loadStarted);onReady(manifest);onStatus('3D ready · linked views');requestRender();
    } catch(error) {
      worker?.terminate();worker=null;pendingReject?.(error);
      if(!disposed) {state.failed=true;onStatus(`${error.message} Retry 3D; the image gallery is still available.`,true);}
    }
  }
  load();
  return {
    manifest,
    get ready(){return state.ready;},
    get failed(){return state.failed;},
    preset:setPreset,
    reset(){setPreset(currentReference);},
    resize,
    setActive(active){state.active=active;canvas.dataset.active=String(active);pointers.clear();if(active)requestRender();},
    snapshot(){return {...state,canvas:[canvas.width,canvas.height],points:models.map(m=>m.points),
      cameraMatrices:cameras.map(c=>Array.from(c.getWorldTransform().data)),reference:manifest.cameras[currentReference].id,
      renderer:app.graphicsDevice.deviceType};},
    destroy(){
      if(disposed)return;
      disposed=true;state.active=false;abort.abort();observer.disconnect();worker?.terminate();pendingReject?.(new Error('Cancelled'));
      // Release manually owned splat textures while the graphics device still exists.
      // App teardown then destroys the entities/sorters and the device itself.
      for(const resource of resources)resource.destroy();
      app.destroy();
    }
  };
}
