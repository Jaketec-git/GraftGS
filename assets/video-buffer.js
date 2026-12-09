// A clip is exposed to the player only after every byte has arrived and its SHA matches.
// The small memory cache and bounded persistent cache avoid re-downloading completed tours.
export function createVideoBuffer({fetcher=fetch,storage=globalThis.caches,memoryLimit=32*1024*1024,cacheLimit=128*1024*1024}={}) {
  const memory=new Map(),jobs=new Map();
  const key=spec=>new URL(`clip-cache/${spec.SHA256}`,import.meta.url).href;
  const cacheName=`graftgs-video-clips-v1:${new URL('.',import.meta.url).pathname}`;
  let stored=null,writes=Promise.resolve();
  const open=()=>stored ||= Promise.resolve().then(()=>storage?.open(cacheName)).catch(()=>null);
  const digest=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');
  function retain(spec,blob){
    memory.delete(spec.SHA256);memory.set(spec.SHA256,blob);
    let size=[...memory.values()].reduce((n,b)=>n+b.size,0);
    for(const [hash,item] of memory){if(size<=memoryLimit)break;memory.delete(hash);size-=item.size;}
  }
  async function save(cache,spec,blob){
    if(!cache)return;
    writes=writes.then(async()=>{
      try{
        const entries=[];let bytes=0;
        for(const request of await cache.keys()){
          const saved=await cache.match(request),size=Number(saved?.headers.get('Content-Length'))||0;
          entries.push({request,size});bytes+=size;
        }
        for(const item of entries){if(bytes+blob.size<=cacheLimit)break;await cache.delete(item.request);bytes-=item.size;}
        await cache.put(key(spec),new Response(blob,{headers:{'Content-Type':'video/mp4','Content-Length':String(blob.size)}}));
      }catch{} // Denied storage or quota does not prevent playback.
    });
    await writes;
  }
  async function read(spec,job){
    const {signal}=job.controller;signal.throwIfAborted();
    const cache=await open();signal.throwIfAborted();
    if(cache){
      try{
        const response=await cache.match(key(spec));
        if(response){
          const bytes=await response.arrayBuffer();
          if(bytes.byteLength===spec.bytes && await digest(bytes)===spec.SHA256){
            signal.throwIfAborted();const blob=new Blob([bytes],{type:'video/mp4'});retain(spec,blob);
            return {blob,fromCache:true};
          }
          await cache.delete(key(spec));
        }
      }catch(error){if(signal.aborted)throw error;}
    }
    const response=await fetcher(spec.url,{signal,cache:'force-cache'});
    if(!response.ok)throw new Error(`Video download failed (${response.status})`);
    const bytes=new Uint8Array(spec.bytes),reader=response.body.getReader();let received=0;
    while(true){
      const {done,value}=await reader.read();if(done)break;
      signal.throwIfAborted();
      if(received+value.length>bytes.length)throw new Error('Unexpected video size');
      bytes.set(value,received);received+=value.length;job.received=received;
      for(const notify of job.listeners)notify(received,spec.bytes);
    }
    signal.throwIfAborted();
    if(received!==spec.bytes || await digest(bytes)!==spec.SHA256)throw new Error('The video download is incomplete or damaged.');
    const blob=new Blob([bytes],{type:'video/mp4'});retain(spec,blob);
    await save(cache,spec,blob);signal.throwIfAborted();
    return {blob,fromCache:false};
  }
  return {
    get(spec,{onProgress}={}){
      if(memory.has(spec.SHA256)){
        const blob=memory.get(spec.SHA256);retain(spec,blob);onProgress?.(spec.bytes,spec.bytes);
        return Promise.resolve({blob,fromCache:true});
      }
      let job=jobs.get(spec.SHA256);
      if(!job){
        job={id:spec.id,controller:new AbortController(),listeners:new Set(),received:0};
        jobs.set(spec.SHA256,job);
        job.promise=read(spec,job).finally(()=>{if(jobs.get(spec.SHA256)===job)jobs.delete(spec.SHA256);});
        job.promise.catch(()=>{});
      }
      if(onProgress){job.listeners.add(onProgress);onProgress(job.received,spec.bytes);}
      return job.promise;
    },
    cancelExcept(ids){
      for(const [hash,job] of jobs)if(!ids.includes(job.id)){job.controller.abort();jobs.delete(hash);}
    }
  };
}
