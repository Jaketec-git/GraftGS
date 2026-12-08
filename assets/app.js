/* Buildless, dependency-free page. Scientific media is opt-in via results.json. */
(() => {
  'use strict';
  const ns = 'http://www.w3.org/2000/svg';
  const svgNode = (tag, attrs) => {
    const node = document.createElementNS(ns, tag);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  };
  // A schematic, never an experimental render. No WebGL or model download.
  document.querySelectorAll('.splat-scene').forEach(svg => {
    const stage = svg.dataset.stage;
    svg.append(svgNode('path', { d: 'M30 126 169 57 310 126 171 195Z', fill: '#e9eef5', opacity: '.7' }));
    const grid = svgNode('g', { transform: 'translate(170 126) matrix(.92,.36,-.92,.36,0,0)' });
    for (let row = -5; row <= 5; row++) {
      for (let col = -5; col <= 5; col++) {
        const hole = Math.abs(row) < 2 && Math.abs(col) < 2;
        if (hole && stage !== 'graft') continue;
        const newPoint = hole && stage === 'graft';
        grid.append(svgNode('ellipse', { cx: col * 12, cy: row * 12, rx: 8, ry: 6.5,
          fill: newPoint ? '#da7956' : '#7798b9', opacity: String(.48 + ((row + col + 12) % 3) * .13),
          stroke: newPoint ? '#bd593b' : '#6889aa', 'stroke-width': '.5' }));
      }
    }
    svg.append(grid);
    if (stage === 'input') {
      svg.append(svgNode('path', { d: 'M144 118V73L171 60 198 73V118L171 132Z', fill: '#e0a68f', opacity: '.45', stroke: '#be6c50', 'stroke-width': '1.3', 'stroke-dasharray': '3 3' }));
      for (let level = 0; level < 5; level++) {
        svg.append(svgNode('ellipse', { cx: 171, cy: 78 + level * 10, rx: 24, ry: 11, fill: '#dd8b6c', opacity: String(.48 + level * .03), stroke: '#b9674c', 'stroke-width': '.6' }));
      }
    } else if (stage === 'hole') {
      svg.append(svgNode('path', { d: 'M137 126 170 112 203 126 170 140Z', fill: 'none', stroke: '#c68468', 'stroke-width': '1.4', 'stroke-dasharray': '4 4' }));
    }
  });

  const buttons = [...document.querySelectorAll('[data-dataset]')];
  const select = document.querySelector('#scene-select');
  const stage = document.querySelector('#comparison-stage');
  const caption = document.querySelector('#result-caption');
  const status = document.querySelector('#result-status');
  const frame = document.querySelector('#results-frame');
  const actions = document.querySelector('#media-actions');
  const optional = document.querySelector('#optional-media');
  const controls = document.querySelector('#comparison-tools');
  const range = document.querySelector('#compare-range');
  const playback = document.querySelector('#playback-controls');
  const playButton = document.querySelector('#video-play');
  const timeline = document.querySelector('#video-progress');
  const timeLabel = document.querySelector('#video-time');
  const stillButton = document.querySelector('#show-still');
  const provenance = document.querySelector('#result-provenance');
  const template = stage.innerHTML;
  let datasets = [], activeDataset, activeScene, manifestRequest, renderVersion = 0, player = null;
  const selected = new Map();

  // Relative paths work at both / and /GraftGS/. Remote media requires HTTPS.
  function safeURL(value) {
    if (typeof value !== 'string' || !value.trim()) return null;
    try {
      const url = new URL(value, document.baseURI);
      return url.protocol === 'https:' || (url.origin === location.origin && url.protocol === 'http:') ? url.href : null;
    } catch { return null; }
  }
  function resetMedia() {
    if (player) {
      const old = player; player = null;
      old.controller.abort();
      stopDrawing(old); old.video.pause(); old.video.removeAttribute('src'); old.video.load();
      if (old.blobURL) URL.revokeObjectURL(old.blobURL);
    }
    optional.querySelectorAll('video').forEach(video => { video.pause(); video.removeAttribute('src'); video.load(); });
    optional.replaceChildren(); optional.hidden = true;
    actions.replaceChildren(); actions.hidden = true;
    provenance.replaceChildren(); provenance.hidden = true;
    playback.hidden = true; stillButton.hidden = true; timeline.disabled = true; timeline.value = '0';
    playButton.disabled = false;
    controls.hidden = true;
    stage.className = 'comparison-stage';
    stage.style.removeProperty('--media-ratio');
    stage.style.setProperty('--split', '50%');
    range.value = '50';
    range.setAttribute('aria-valuetext', '50% Before, 50% After');
    document.querySelector('#slider-control').hidden = true;
    document.querySelectorAll('[data-layout]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.layout === 'slider')));
  }
  function pending(scene, message) {
    stage.innerHTML = template;
    status.textContent = 'Results coming soon';
    caption.textContent = message || `The updated ${scene.label} comparison will appear here. Experimental results are not yet displayed.`;
    frame.setAttribute('aria-busy', 'false');
  }
  function setLayout(layout) {
    stage.classList.toggle('slider', layout === 'slider');
    document.querySelector('#slider-control').hidden = layout !== 'slider';
    document.querySelectorAll('[data-layout]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.layout === layout)));
    if (player?.started) drawFrame(player);
  }
  document.querySelectorAll('[data-layout]').forEach(b => b.addEventListener('click', () => setLayout(b.dataset.layout)));
  function updateSplit(value) {
    const split = Math.max(0, Math.min(100, Number(value)));
    range.value = String(split);
    range.setAttribute('aria-valuetext', `${Math.round(split)}% Before, ${Math.round(100 - split)}% After`);
    stage.style.setProperty('--split', `${split}%`);
    if (player?.started) drawFrame(player);
  }
  range.addEventListener('input', () => updateSplit(range.value));
  function pointerSplit(event) {
    const rect = stage.getBoundingClientRect();
    updateSplit((event.clientX - rect.left) / rect.width * 100);
  }
  stage.addEventListener('pointerdown', event => {
    if (!stage.classList.contains('has-media') || !stage.classList.contains('slider') || !event.isPrimary || event.button !== 0) return;
    stage.setPointerCapture(event.pointerId); pointerSplit(event);
  });
  stage.addEventListener('pointermove', event => {
    if (stage.hasPointerCapture(event.pointerId)) pointerSplit(event);
  });
  stage.addEventListener('pointerup', event => {
    if (stage.hasPointerCapture(event.pointerId)) { pointerSplit(event); stage.releasePointerCapture(event.pointerId); }
  });
  function stopDrawing(p) {
    if (p.frameCallback !== null) p.video.cancelVideoFrameCallback?.(p.frameCallback);
    if (p.raf !== null) cancelAnimationFrame(p.raf);
    p.frameCallback = p.raf = null;
  }
  function drawFrame(p) {
    if (p !== player || !p.started || p.video.readyState < 2) return;
    const { pairWidth: w, pairHeight: h } = p.spec;
    const slider = stage.classList.contains('slider');
    const width = slider ? w : w * 2;
    if (p.canvas.width !== width || p.canvas.height !== h) { p.canvas.width = width; p.canvas.height = h; }
    stage.style.setProperty('--media-ratio', `${width}/${h}`);
    // One decoded frame supplies both sides, so there is no two-video drift.
    if (!slider) p.ctx.drawImage(p.video, 0, 0, w * 2, h, 0, 0, w * 2, h);
    else {
      const cut = Math.round(w * Number(range.value) / 100);
      if (cut > 0) p.ctx.drawImage(p.video, 0, 0, cut, h, 0, 0, cut, h);
      if (cut < w) p.ctx.drawImage(p.video, w + cut, 0, w - cut, h, cut, 0, w - cut, h);
    }
  }
  function queueFrame(p) {
    stopDrawing(p);
    if (p !== player || p.video.paused || p.video.ended || !p.started) return;
    const tick = () => { drawFrame(p); queueFrame(p); };
    if ('requestVideoFrameCallback' in p.video) p.frameCallback = p.video.requestVideoFrameCallback(tick);
    else p.raf = requestAnimationFrame(tick);
  }
  const clockTime = seconds => `0:${String(Math.floor(seconds)).padStart(2, '0')}`;
  function updateTime(p) {
    if (p !== player || !p.started) return;
    timeline.value = String(p.video.currentTime);
    timeLabel.textContent = `${clockTime(p.video.currentTime)} / ${clockTime(p.spec.duration)}`;
    timeline.setAttribute('aria-valuetext', `${p.video.currentTime.toFixed(1)} of ${p.spec.duration} seconds`);
  }
  function stillView() {
    if (!player) return;
    player.video.pause(); player.started = false; stopDrawing(player);
    stage.classList.remove('video-mode');
    stage.style.setProperty('--media-ratio', `${activeScene.width}/${activeScene.height}`);
    stillButton.hidden = true; timeline.disabled = true;
    timeline.value = '0'; timeLabel.textContent = `0:00 / ${clockTime(player.spec.duration)}`;
    timeline.setAttribute('aria-valuetext', `0 of ${player.spec.duration} seconds`);
    playButton.textContent = `Play comparison · ${player.spec.duration} s`;
    status.textContent = 'Paired-view preview';
  }
  async function toggleVideo() {
    const p = player; if (!p) return;
    if (!p.video.paused && p.started) { p.video.pause(); return; }
    playButton.textContent = 'Loading video…'; playButton.disabled = true;
    try {
      if (!p.video.hasAttribute('src')) {
        // Some static hosts ignore Range requests. A click-loaded Blob keeps the
        // whole short clip seekable on those hosts without any eager download.
        const response = await fetch(p.url, { signal: p.controller.signal });
        if (!response.ok) throw new Error('Video download failed');
        const blob = await response.blob();
        if (p !== player) return;
        if (blob.size !== p.spec.bytes) throw new Error('Incomplete video download');
        p.blobURL = URL.createObjectURL(blob);
        p.video.src = p.blobURL; p.video.load();
      }
      if (p !== player) return;
      const rect = stage.getBoundingClientRect();
      if (document.hidden || rect.bottom <= 0 || rect.top >= innerHeight) {
        playButton.textContent = `Play comparison · ${p.spec.duration} s`; return;
      }
      if (!p.started || p.video.ended) p.video.currentTime = 0;
      p.started = true;
      await p.video.play();
    }
    catch {
      if (p !== player) return;
      stillView(); status.textContent = 'Video could not play'; playButton.textContent = 'Retry video';
    } finally { if (p === player) playButton.disabled = false; }
  }
  playButton.addEventListener('click', toggleVideo);
  stillButton.addEventListener('click', stillView);
  timeline.addEventListener('input', () => {
    if (!player || timeline.disabled) return;
    player.video.currentTime = Math.min(Number(timeline.value), Math.max(0, player.spec.duration - 1 / player.spec.fps));
    updateTime(player);
  });
  function setupPackedVideo(scene) {
    const spec = scene.comparisonVideo, url = safeURL(spec?.src);
    if (!url || spec.packing !== 'before-left-after-right') return;
    const video = document.createElement('video');
    video.preload = 'none'; video.playsInline = true; video.muted = true; video.loop = false; video.hidden = true;
    const canvas = document.createElement('canvas'); canvas.className = 'comparison-canvas';
    canvas.setAttribute('role', 'img'); canvas.setAttribute('aria-label', `${scene.label}: synchronized Before and After views`);
    const ctx = canvas.getContext('2d', { alpha: false }); if (!ctx) return;
    const p = { spec, url, video, canvas, ctx, started: false, frameCallback: null, raf: null, controller: new AbortController(), blobURL: null };
    player = p; stage.append(canvas, video);
    timeline.max = String(spec.duration); timeline.step = String(1 / spec.fps);
    timeLabel.textContent = `0:00 / ${clockTime(spec.duration)}`;
    playButton.textContent = `Play comparison · ${spec.duration} s`; playback.hidden = false;
    video.addEventListener('loadedmetadata', () => {
      if (p !== player) return;
      if (video.videoWidth !== spec.pairWidth * 2 || video.videoHeight !== spec.pairHeight) {
        stillView(); video.removeAttribute('src'); video.load(); status.textContent = 'Video dimensions do not match';
        return;
      }
      timeline.disabled = false;
    });
    video.addEventListener('playing', () => {
      if (p !== player) return;
      p.started = true; stage.classList.add('video-mode'); stillButton.hidden = false;
      timeline.disabled = false; playButton.disabled = false; playButton.textContent = 'Pause';
      status.textContent = 'Synchronized camera path'; drawFrame(p); queueFrame(p);
    });
    video.addEventListener('pause', () => {
      stopDrawing(p); if (p !== player || !p.started) return;
      drawFrame(p); playButton.textContent = video.ended ? `Replay · ${spec.duration} s` : 'Resume';
    });
    video.addEventListener('ended', () => {
      if (p !== player) return;
      stopDrawing(p); drawFrame(p); updateTime(p); playButton.textContent = `Replay · ${spec.duration} s`;
      status.textContent = 'End of camera path';
    });
    video.addEventListener('seeked', () => {
      drawFrame(p); updateTime(p);
      if (p === player && p.started && video.paused && !video.ended) {
        playButton.textContent = 'Resume'; status.textContent = 'Paused camera path';
      }
    });
    video.addEventListener('timeupdate', () => updateTime(p));
    video.addEventListener('error', () => {
      if (p !== player || !video.hasAttribute('src')) return;
      stillView(); video.removeAttribute('src'); video.load(); playButton.disabled = false;
      if (p.blobURL) { URL.revokeObjectURL(p.blobURL); p.blobURL = null; }
      playButton.textContent = 'Retry video'; status.textContent = 'Video unavailable · images remain available';
    });
  }
  function addAction(label, url) {
    const href = safeURL(url); if (!href) return;
    const a = document.createElement('a'); a.textContent = label; a.href = href;
    a.target = '_blank'; a.rel = 'noopener noreferrer'; actions.append(a); actions.hidden = false;
  }
  function optionalMedia(scene) {
    addAction('Before · original PNG', scene.inputOriginal);
    addAction('After · original PNG', scene.outputOriginal);
    setupPackedVideo(scene);
    if (scene.provenance) {
      const note = document.createElement('p'); note.textContent = scene.provenance.summary;
      const details = document.createElement('details');
      const summary = document.createElement('summary'); summary.textContent = 'About this comparison';
      const text = document.createElement('p'); text.textContent = scene.provenance.details;
      details.append(summary, text);
      const href = safeURL(scene.provenanceURL);
      if (href) { const link = document.createElement('a'); link.href = href; link.textContent = 'Source and camera metadata'; link.target = '_blank'; link.rel = 'noopener'; details.append(link); }
      provenance.append(note, details); provenance.hidden = false;
    }
    const videoURL = safeURL(scene.video);
    if (videoURL) {
      const play = document.createElement('button'); play.type = 'button'; play.textContent = 'Load comparison video';
      play.addEventListener('click', () => {
        const v = document.createElement('video'); v.controls = true; v.playsInline = true; v.preload = 'none';
        const poster = safeURL(scene.poster); if (poster) v.poster = poster;
        v.src = videoURL; optional.replaceChildren(v); optional.hidden = false;
        play.disabled = true; play.textContent = 'Video ready below';
      }, { once: true });
      actions.append(play); actions.hidden = false;
    }
    // Opening the separate viewer is deliberate: no hidden iframe/model prefetch.
    addAction('Open interactive 3D view', scene.viewer);
  }
  async function showScene(scene) {
    if (!scene) return;
    const version = ++renderVersion;
    activeScene = scene; selected.set(activeDataset.id, scene.id);
    resetMedia();
    document.querySelector('#result-scene').textContent = scene.label;
    document.querySelector('#result-dataset').textContent = activeDataset.label.toUpperCase();
    const inputURL = safeURL(scene.input), outputURL = safeURL(scene.output);
    const validShape = Number.isInteger(scene.width) && scene.width > 0 && Number.isInteger(scene.height) && scene.height > 0;
    if (scene.status !== 'ready' || !inputURL || !outputURL || !validShape || !scene.camera || !scene.caption) {
      pending(scene); return;
    }
    pending(scene, `Loading the ${scene.label} comparison…`);
    status.textContent = 'Loading images'; frame.setAttribute('aria-busy', 'true');
    const loadImage = (src, alt) => new Promise((resolve, reject) => {
      const img = new Image(scene.width, scene.height); img.alt = alt; img.decoding = 'async';
      img.draggable = false;
      img.onload = () => {
        if (img.naturalWidth !== scene.width || img.naturalHeight !== scene.height) reject(new Error('Comparison image dimensions do not match the manifest.'));
        else resolve(img);
      };
      img.onerror = reject; img.src = src;
    });
    try {
      const imgs = await Promise.all([loadImage(inputURL, `${scene.label}: object removed, before completion, camera ${scene.camera}`), loadImage(outputURL, `${scene.label}: after completion, camera ${scene.camera}`)]);
      if (version !== renderVersion) return;
      stage.replaceChildren(); stage.classList.add('has-media'); stage.style.setProperty('--media-ratio', `${scene.width}/${scene.height}`);
      imgs.forEach((img, index) => {
        const panel = document.createElement('div'); panel.className = `media-panel${index ? ' after' : ''}`;
        panel.append(img); stage.append(panel);
      });
      for (const [index, text] of [scene.inputLabel || 'Before completion', scene.outputLabel || 'After completion'].entries()) {
        const label = document.createElement('span'); label.className = `comparison-label${index ? ' after-label' : ''}`;
        label.textContent = text; stage.append(label);
      }
      const grip = document.createElement('span'); grip.className = 'comparison-grip'; grip.setAttribute('aria-hidden', 'true'); stage.append(grip);
      status.textContent = 'Paired-view preview'; caption.textContent = scene.caption;
      controls.hidden = false; setLayout('slider'); optionalMedia(scene);
    } catch {
      if (version !== renderVersion) return;
      pending(scene, 'This comparison could not be loaded. Choose another scene or try again later.');
      status.textContent = 'Media unavailable';
    } finally { if (version === renderVersion) frame.setAttribute('aria-busy', 'false'); }
  }
  function chooseDataset(id) {
    activeDataset = datasets.find(d => d.id === id); if (!activeDataset) return;
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.dataset === id)));
    select.replaceChildren(...activeDataset.scenes.map(scene => new Option(scene.label, scene.id)));
    select.value = selected.get(id) || activeDataset.scenes[0].id;
    showScene(activeDataset.scenes.find(s => s.id === select.value));
  }
  async function loadManifest() {
    if (!manifestRequest) manifestRequest = fetch('./assets/results.json').then(response => {
      if (!response.ok) throw new Error('Manifest unavailable'); return response.json();
    }).then(data => {
      if (data.schemaVersion !== 1 || !Array.isArray(data.datasets) || data.datasets.length !== 2) throw new Error('Invalid manifest');
      datasets = data.datasets; return datasets;
    }).catch(error => { manifestRequest = null; throw error; });
    return manifestRequest;
  }
  async function selectDataset(id) {
    try { await loadManifest(); chooseDataset(id); }
    catch { caption.textContent = 'Scene selection is temporarily unavailable. Please reload the page to try again.'; status.textContent = 'Results coming soon'; }
  }
  buttons.forEach(b => b.addEventListener('click', () => selectDataset(b.dataset.dataset)));
  select.addEventListener('change', () => { if (activeDataset) showScene(activeDataset.scenes.find(s => s.id === select.value)); });
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) { observer.disconnect(); selectDataset('inpaint360'); }
    }, { rootMargin: '200px' });
    observer.observe(document.querySelector('#results'));
  } else { selectDataset('inpaint360'); }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { player?.video.pause(); optional.querySelectorAll('video').forEach(v => v.pause()); }
  });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(entries => {
      if (!entries[0].isIntersecting) { player?.video.pause(); optional.querySelectorAll('video').forEach(v => v.pause()); }
    }).observe(stage);
  }
})();
