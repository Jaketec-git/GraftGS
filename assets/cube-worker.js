// Network/decompression stays off the UI thread. Native PLYs are never downloaded.
// Bounded transport parts form one gzip stream; only the selected scene is fetched.
let controller;
self.onmessage = async ({data}) => {
  if (data.cancel) { controller?.abort(); return; }
  controller = new AbortController();
  let received = 0, partIndex = 0;
  try {
    const input = new ReadableStream({
      async pull(out) {
        if (partIndex === data.parts.length) { out.close(); return; }
        const part = data.parts[partIndex++];
        const response = await fetch(part.url, {signal: controller.signal});
        if (!response.ok) throw new Error(`Model download failed (${response.status})`);
        const reader = response.body.getReader(), buffers = [];
        let size = 0, reported = received;
        while (true) {
          const {done, value} = await reader.read();
          if (done) break;
          buffers.push(value); size += value.byteLength; received += value.byteLength;
          if (size > part.bytes) { controller.abort(); throw new Error('Unexpected model download size'); }
          if (received - reported > 256 * 1024) {
            reported = received; self.postMessage({progress: received});
          }
        }
        if (size !== part.bytes) throw new Error('Incomplete model download');
        const bytes = new Uint8Array(size);
        let offset = 0;
        for (const buffer of buffers) { bytes.set(buffer,offset); offset += buffer.byteLength; }
        const digest = await crypto.subtle.digest('SHA-256',bytes);
        const hash = [...new Uint8Array(digest)].map(x=>x.toString(16).padStart(2,'0')).join('');
        if (hash !== part.SHA256) throw new Error('The model download failed its integrity check');
        out.enqueue(bytes);
      },
      cancel() { controller.abort(); }
    }, {highWaterMark: 0});
    const buffer = await new Response(input.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    const header = new DataView(buffer);
    if (new TextDecoder().decode(new Uint8Array(buffer, 0, 8)) !== 'GRAFTGS1') throw new Error('Invalid 3D model format');
    const points = header.getUint32(8, true), chunks = header.getUint32(12, true);
    if (points !== data.points || chunks !== Math.ceil(points / 256) || buffer.byteLength !== 196 + chunks * 72 + points * 64) throw new Error('Incomplete 3D model');
    self.postMessage({ready: true, buffer, received}, [buffer]);
  } catch (error) { controller.abort(); self.postMessage({error: error.message, aborted: error.name === 'AbortError'}); }
};
