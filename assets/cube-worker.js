// Fetch at most two parts at once. Rendering data is byte-for-byte unchanged.
// Verified immutable chunks are reused from a bounded, best-effort browser cache.
let controller, resumeModel;
const CACHE_NAME=`graftgs-model-parts-v1:${new URL('.',self.location.href).pathname}`, CACHE_LIMIT=512*1024*1024;
const cacheKey=hash=>new URL(`model-cache/${hash}`,self.location.href).href;
const indexKey=cacheKey('index');

self.onmessage=({data})=>{
  if(data.cancel){controller?.abort();resumeModel?.();return;}
  if(data.consume){const resume=resumeModel;resumeModel=null;resume?.();return;}
  controller=new AbortController();
  run(data.models).catch(error=>{
    controller.abort();self.postMessage({error:error.message,aborted:error.name==='AbortError'});
  });
};

async function run(models){
  const started=performance.now(),total=models.reduce((sum,m)=>sum+m.bytes,0);
  const stats={networkBytes:0,cachedBytes:0,cacheHits:0,maxConcurrentDownloads:0};
  const progress=new Map(),tasks=new Map(),queue=[];
  let active=0,cache=null,index={},cacheWrites=Promise.resolve(),lastReport=0;
  try{
    cache=await caches.open(CACHE_NAME);
    const saved=await cache.match(indexKey);if(saved)index=await saved.json();
    // A cancellation can interrupt the tiny index update after a chunk is saved.
    // Account for such entries so repeated cancellations cannot grow an unbounded cache.
    for(const key of await cache.keys()){
      if(key.url===indexKey)continue;
      const hash=key.url.split('/').pop();
      if(!index[hash]){
        const entry=await cache.match(key),bytes=Number(entry?.headers.get('Content-Length'));
        if(bytes>0)index[hash]={bytes,used:0};else await cache.delete(key);
      }
    }
  }catch{cache=null;}
  function report(force=false){
    const now=performance.now();if(!force&&now-lastReport<80)return;lastReport=now;
    self.postMessage({progress:[...progress.values()].reduce((a,b)=>a+b,0),total,stats:{...stats,elapsedMs:Math.round(now-started)}});
  }
  async function remember(part,bytes,hit){
    if(!cache)return;
    cacheWrites=cacheWrites.then(async()=>{
      if(!cache)return;
      try{
        if(!hit){
          let used=Object.values(index).reduce((sum,item)=>sum+item.bytes,0);
          for(const [hash,item] of Object.entries(index).sort((a,b)=>a[1].used-b[1].used)){
            if(used+part.bytes<=CACHE_LIMIT)break;
            await cache.delete(cacheKey(hash));used-=item.bytes;delete index[hash];
          }
          await cache.put(cacheKey(part.SHA256),new Response(bytes,{headers:{'Content-Type':'application/octet-stream','Content-Length':String(part.bytes)}}));
        }
        index[part.SHA256]={bytes:part.bytes,used:Date.now()};
        await cache.put(indexKey,new Response(JSON.stringify(index),{headers:{'Content-Type':'application/json'}}));
      }catch{cache=null;} // Private mode/quota restrictions never prevent viewing.
    });
    await cacheWrites;
  }
  async function digest(bytes){
    const value=await crypto.subtle.digest('SHA-256',bytes);
    return [...new Uint8Array(value)].map(x=>x.toString(16).padStart(2,'0')).join('');
  }
  async function readPart(part){
    controller.signal.throwIfAborted();
    if(cache){
      try{
        const saved=await cache.match(cacheKey(part.SHA256));
        if(saved){
          const bytes=new Uint8Array(await saved.arrayBuffer());
          if(bytes.byteLength===part.bytes&&await digest(bytes)===part.SHA256){
            stats.cachedBytes+=bytes.byteLength;stats.cacheHits++;
            progress.set(part.SHA256,bytes.byteLength);report(true);
            await remember(part,bytes,true);return bytes;
          }
          await cache.delete(cacheKey(part.SHA256));delete index[part.SHA256];
        }
      }catch{cache=null;}
    }
    const response=await fetch(part.url,{signal:controller.signal,cache:'force-cache'});
    if(!response.ok)throw new Error(`Model download failed (${response.status})`);
    const reader=response.body.getReader(),bytes=new Uint8Array(part.bytes);
    let received=0;
    while(true){
      const {done,value}=await reader.read();if(done)break;
      if(received+value.byteLength>part.bytes)throw new Error('Unexpected model download size');
      bytes.set(value,received);received+=value.byteLength;stats.networkBytes+=value.byteLength;
      progress.set(part.SHA256,received);report();
    }
    if(received!==part.bytes)throw new Error('Incomplete model download');
    if(await digest(bytes)!==part.SHA256)throw new Error('The model download failed its integrity check');
    await remember(part,bytes,false);report(true);return bytes;
  }
  function pump(){
    while(active<2&&queue.length&&!controller.signal.aborted){
      const job=queue.shift();active++;stats.maxConcurrentDownloads=Math.max(stats.maxConcurrentDownloads,active);
      readPart(job.part).then(job.resolve,job.reject).finally(()=>{active--;pump();});
    }
  }
  function ensure(part){
    if(!tasks.has(part.SHA256)){
      const promise=new Promise((resolve,reject)=>queue.push({part,resolve,reject}));
      promise.catch(()=>{});tasks.set(part.SHA256,promise);pump();
    }
    return tasks.get(part.SHA256);
  }
  for(let mi=0;mi<models.length;mi++){
    const model=models[mi];let pi=0;
    ensure(model.parts[0]);if(model.parts[1])ensure(model.parts[1]);
    // Overlap the two one-file Cube models as well; other scenes retain bounded read-ahead.
    if(models[mi+1])ensure(models[mi+1].parts[0]);
    const input=new ReadableStream({
      async pull(out){
        controller.signal.throwIfAborted();
        if(pi===model.parts.length){out.close();return;}
        const part=model.parts[pi++];
        if(model.parts[pi])ensure(model.parts[pi]);
        const bytes=await ensure(part);tasks.delete(part.SHA256);out.enqueue(bytes);
      },cancel(){controller.abort();}
    },{highWaterMark:0});
    const buffer=await new Response(input.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    const header=new DataView(buffer);
    if(new TextDecoder().decode(new Uint8Array(buffer,0,8))!=='GRAFTGS1')throw new Error('Invalid 3D model format');
    const points=header.getUint32(8,true),chunks=header.getUint32(12,true);
    if(points!==model.points||chunks!==Math.ceil(points/256)||buffer.byteLength!==196+chunks*72+points*64)throw new Error('Incomplete 3D model');
    // Wait for the first GPU upload before expanding the next model into RAM.
    const consumed=new Promise(resolve=>{resumeModel=resolve;});
    self.postMessage({ready:true,modelIndex:mi,buffer,stats:{...stats,elapsedMs:Math.round(performance.now()-started)}},[buffer]);
    await consumed;controller.signal.throwIfAborted();
  }
  await cacheWrites;report(true);
  self.postMessage({complete:true,stats:{...stats,elapsedMs:Math.round(performance.now()-started)}});
}
