// Network/decompression stays off the UI thread. Source PLYs are never downloaded.
let controller;
self.onmessage = async ({data}) => {
  if (data.cancel) { controller?.abort(); return; }
  controller = new AbortController();
  try {
    const response = await fetch(data.url, {signal: controller.signal});
    if (!response.ok) throw new Error(`Model download failed (${response.status})`);
    let received = 0, reported = 0;
    const stream = response.body.pipeThrough(new TransformStream({
      transform(chunk, out) {
        received += chunk.length;
        if (received - reported > 256 * 1024) {
          reported = received; self.postMessage({progress: received});
        }
        out.enqueue(chunk);
      }
    })).pipeThrough(new DecompressionStream('gzip'));
    const buffer = await new Response(stream).arrayBuffer();
    const header = new DataView(buffer);
    if (new TextDecoder().decode(new Uint8Array(buffer, 0, 8)) !== 'GRAFTGS1') throw new Error('Invalid 3D model format');
    const points = header.getUint32(8, true), chunks = header.getUint32(12, true);
    if (points !== data.points || chunks !== Math.ceil(points / 256) || buffer.byteLength !== 196 + chunks * 72 + points * 64) throw new Error('Incomplete 3D model');
    self.postMessage({ready: true, buffer, received}, [buffer]);
  } catch (error) { self.postMessage({error: error.message, aborted: error.name === 'AbortError'}); }
};
