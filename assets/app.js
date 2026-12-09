(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let video = $('scene-video'), spare = document.createElement('video');
  spare.id = 'scene-preload'; spare.hidden = true; spare.setAttribute('aria-hidden', 'true');
  $('image-frame').append(spare);
  for (const player of [video, spare]) { player.muted = true; player.defaultMuted = true; player.playsInline = true; player.preload = 'auto'; player.autoplay = false; }
  let viewerModule = null, clipBuffer = null, prefetchEpoch = 0;
  let selectedAt = 0, firstFrameShown = false;
  const playbackPromise = fetch('./assets/playback.json?v=20261209-buffer1').then(r=>r.ok?r.json():null).catch(()=>null);
  const bufferPromise = import('./video-buffer.js?v=20261209-buffer1').then(({createVideoBuffer})=>clipBuffer=createVideoBuffer());
  bufferPromise.catch(()=>{});
  let scenes = [], selected = 0, selectionToken = 0;
  let playing = true, failed = false, blocked = false, frameCallback = null;
  let tourStarted = false, tourNear = false, tourVisible = false;
  let cubeViewer = null, cubeLoading = false, cubeEpoch = 0, cubeInView = false;
  let interactiveScenes = [], interactiveScene = null, cubeManifestAbort = null;
  const prepareViewer = () => viewerModule ||= import('./cube-viewer.js?v=20261209-speed1').catch(error=>{viewerModule=null;throw error;});
  function releaseClip(player) {
    const old = player.getAttribute('src');
    player.pause(); player.removeAttribute('src');
    for (const key of ['scene','complete','cacheHit','source','failed']) delete player.dataset[key];
    player.load();
    if (old?.startsWith('blob:')) URL.revokeObjectURL(old);
  }
  function attachClip(player, scene, clip) {
    releaseClip(player);
    player.dataset.scene = scene.id; player.dataset.complete = 'true';
    player.dataset.cacheHit = String(clip.fromCache); player.dataset.source = scene.video;
    player.src = URL.createObjectURL(clip.blob); player.load();
  }
  function clearSpare() {
    ++prefetchEpoch;
    clipBuffer?.cancelExcept([scenes[selected]?.id]);
    if (spare.hasAttribute('src') || spare.dataset.scene) releaseClip(spare);
  }
  async function prefetchNext() {
    if (!scenes.length || !playing || !tourVisible || document.hidden || cubeLoading || failed || video.readyState < 2 || video.dataset.complete !== 'true') return;
    const next = scenes[(selected+1)%scenes.length];
    if (spare.dataset.scene === next.id) return;
    clearSpare(); spare.dataset.scene = next.id;
    const epoch = prefetchEpoch, target = spare;
    try {
      const buffer = await bufferPromise;
      if (epoch !== prefetchEpoch) return;
      const clip = await buffer.get(next.clip);
      if (epoch !== prefetchEpoch || target !== spare) return;
      attachClip(target, next, clip);
    } catch {
      if (epoch === prefetchEpoch) { releaseClip(target); target.dataset.scene = next.id; target.dataset.failed = 'true'; }
    }
  }
  async function loadSelectedClip(scene, token) {
    try {
      const buffer = await bufferPromise;
      if (token !== selectionToken) return;
      const clip = await buffer.get(scene.clip, {onProgress(received,total) {
        if (token !== selectionToken) return;
        $('player').dataset.clipBytesLoaded = String(received);
        updateTourStatus(`Preparing video · ${Math.floor(100*received/total)}%`);
      }});
      if (token !== selectionToken) return;
      attachClip(video, scene, clip);
      $('player').dataset.cacheHit = String(clip.fromCache);
      $('player').dataset.clipBytesLoaded = String(clip.blob.size);
      updateTourStatus(); syncTour();
    } catch (error) {
      if (token !== selectionToken || error.name === 'AbortError') return;
      failed = true; updateTourStatus('Video download failed · Retry');
    }
  }

  function updateTourStatus(message) {
    const stopped = !playing || blocked || failed;
    $('play-pause').textContent = failed ? 'Retry' : stopped ? 'Play' : 'Pause';
    $('play-pause').setAttribute('aria-label', failed ? 'Retry video' : stopped ? 'Play video tour' : 'Pause video tour');
    $('video-retry').hidden = !blocked && !failed;
    $('video-retry').textContent = failed ? 'Retry video' : 'Play video';
    $('player-state').textContent = message || (failed ? 'Video unavailable' : blocked ? 'Tap to play' : !playing ? 'Paused' : document.hidden ? 'Paused while away' : video.readyState < 2 ? 'Loading video…' : 'Auto tour · muted');
  }
  function updateTimeline(mediaTime) {
    const scene = scenes[selected]; if (!scene) return;
    const time = typeof mediaTime === 'number' ? mediaTime : video.currentTime || 0;
    const frame = Math.max(0, Math.min(scene.frames - 1, Math.floor((time + .000001) * scene.fps)));
    let view = 1;
    while (view < scene.uniqueViewCount && scene.cutFrames[view - 1] <= frame) ++view;
    $('scene-progress').value = Math.min(1, time / scene.duration);
    $('video-view').textContent = `View ${view} / ${scene.uniqueViewCount}`;
    $('video-view').dataset.view = view;
    $('video-view').dataset.frame = frame;
    $('video-view').title = scene.cameraIds[view - 1];
  }
  function stopFrames() {
    if (frameCallback !== null && video.cancelVideoFrameCallback) video.cancelVideoFrameCallback(frameCallback);
    frameCallback = null;
  }
  function showFrame(mediaTime) {
    if (video.readyState >= 2 && video.videoWidth && !failed) $('image-frame').classList.add('has-frame');
    if (!firstFrameShown && video.readyState >= 2 && video.videoWidth) {
      firstFrameShown = true; $('player').dataset.firstFrameMs = String(Math.round(performance.now()-selectedAt));
    }
    updateTimeline(mediaTime);
  }
  function startFrames() {
    stopFrames();
    const next = (_now, metadata) => {
      // Use the presented frame timestamp, so even two-frame camera holds match the label.
      showFrame(metadata.mediaTime);
      if (!video.paused && !video.ended && video.requestVideoFrameCallback) frameCallback = video.requestVideoFrameCallback(next);
      else frameCallback = null;
    };
    if (video.requestVideoFrameCallback) frameCallback = video.requestVideoFrameCallback(next);
    else showFrame();
  }
  function fitImage() {
    const scene = scenes[selected]; if (!scene) return;
    const stage = $('image-stage'), ratio = scene.width / scene.height;
    const width = Math.min(stage.clientWidth, stage.clientHeight * ratio);
    $('image-frame').style.width = `${width}px`;
    $('image-frame').style.height = `${width / ratio}px`;
  }
  async function syncTour() {
    if (!scenes.length || !tourStarted || !playing || failed || document.hidden || !tourVisible) { video.pause(); updateTourStatus(); return; }
    if (video.dataset.complete !== 'true') { video.pause(); updateTourStatus('Preparing video…'); return; }
    if (video.ended) { selectScene(selected + 1); return; }
    const token = selectionToken;
    try {
      await video.play();
      if (token !== selectionToken) return;
      if (!playing || document.hidden || !tourVisible) { video.pause(); return; }
      blocked = false; updateTourStatus();
    } catch (error) {
      if (token !== selectionToken || error.name === 'AbortError') return;
      if (error.name === 'NotAllowedError') blocked = true;
      else failed = true;
      updateTourStatus();
    }
  }
  function selectScene(index, load = true) {
    if (!scenes.length) return;
    ++selectionToken; stopFrames(); video.pause();
    selected = (index + scenes.length) % scenes.length;
    const scene = scenes[selected];
    selectedAt = performance.now(); firstFrameShown = false;
    for (const key of ['firstFrameMs','cacheHit','clipBytesLoaded']) delete $('player').dataset[key];
    failed = blocked = false; $('image-frame').classList.remove('has-frame');
    $('mobile-poster').srcset = scene.mobilePoster;
    $('scene-image').src = scene.poster;
    $('scene-image').alt = `${scene.label}: original render, ground truth photo, removed scene, and GraftGS`;
    $('scene-image').width = scene.width; $('scene-image').height = scene.height;
    $('scene-title').textContent = scene.label;
    $('scene-counter').textContent = `${String(selected + 1).padStart(2, '0')} / ${scenes.length}`;
    $('player').dataset.scene = scene.id;
    video.setAttribute('aria-label', `${scene.label}: synchronized original, ground truth, removed and GraftGS video`);
    $('result-version').textContent = `${scene.label} · ${scene.version}`;
    $('lineage-note').textContent = scene.directAncestor
      ? 'Before is the corrected object-removal model directly upstream of the After base model.'
      : 'Before is a genuine matching deletion model from an independent historical run, not the direct ancestor of After. This is not a common-initialization controlled comparison.';
    $('teacher-note').textContent = scene.historicalTeacherFitting
      ? 'The After model includes historical post-processed teacher fitting. The native renders have no new retouching; residual artifacts remain visible.'
      : 'The native renders have no new retouching; residual artifacts remain visible.';
    $('source-original').href = scene.sourceVideos.original;
    $('source-gt').href = scene.sourceVideos.gt;
    $('source-comparison').href = scene.sourceVideos.comparison;
    $('source-metadata').href = scene.metadata;
    $('source-sequence').href = scene.trajectory;
    for (const button of $('scene-gallery').children) button.setAttribute('aria-pressed', String(button.dataset.scene === scene.id));
    $('page-error').hidden = true;
    // Reuse the next scene's actual media buffer; all four panes still share every frame.
    fitImage(); updateTimeline(0);
    if (load) {
      tourStarted = true; $('player').dataset.started = 'true';
      const warm = spare.dataset.scene === scene.id && spare.dataset.complete === 'true' && spare.readyState >= 2 &&
        spare.videoWidth === scene.width && spare.videoHeight === scene.height && Math.abs(spare.duration-scene.duration)<.1;
      if (warm) {
        const previous = video; video = spare; spare = previous;
        video.id = 'scene-video'; video.hidden = false; video.removeAttribute('aria-hidden');
        spare.id = 'scene-preload'; spare.hidden = true; spare.setAttribute('aria-hidden','true'); spare.autoplay = false;
        clearSpare(); showFrame(0);
        $('player').dataset.cacheHit = video.dataset.cacheHit;
        $('player').dataset.clipBytesLoaded = String(scene.bytes);
      } else {
        clearSpare(); releaseClip(video);
        loadSelectedClip(scene, selectionToken);
      }
      video.setAttribute('aria-label', `${scene.label}: synchronized original, ground truth, removed and GraftGS video`);
      $('player').dataset.prebuffered = String(warm);
      $('player').dataset.format = 'h264';
      updateTourStatus(); syncTour();
    } else {
      $('player').dataset.started = 'false';
      updateTourStatus('Auto tour starts here');
    }
  }
  function makeGallery() {
    const fragment = document.createDocumentFragment();
    scenes.forEach((scene, index) => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'scene-card'; button.dataset.scene = scene.id;
      button.setAttribute('aria-label', `Show ${scene.label}`); button.setAttribute('aria-pressed', 'false');
      const wrap = document.createElement('div'); wrap.className = 'scene-image';
      const image = document.createElement('img');
      image.src = scene.thumbnail; image.alt = ''; image.width = 384;
      image.height = Math.round(384 * scene.height / scene.width); image.loading = 'lazy'; image.decoding = 'async';
      const label = document.createElement('span'); label.className = 'scene-name'; label.textContent = scene.label;
      wrap.append(image); button.append(wrap, label);
      button.addEventListener('click', () => selectScene(index)); fragment.append(button);
    });
    $('scene-gallery').replaceChildren(fragment);
  }
  function toggleTour() {
    if (!tourStarted) { playing = true; selectScene(selected); return; }
    if (failed) { playing = true; selectScene(selected); return; }
    if (blocked) { blocked = false; playing = true; }
    else playing = !playing;
    syncTour();
  }
  // Video playback and scene selection never change the lower 3D camera or models.
  $('previous').addEventListener('click', () => selectScene(selected - 1));
  $('next').addEventListener('click', () => selectScene(selected + 1));
  $('play-pause').addEventListener('click', toggleTour);
  $('video-retry').addEventListener('click', toggleTour);
  function bindVideo(player) {
  const listen = (type, callback) => player.addEventListener(type, event => { if (player === video) callback(event); });
  listen('loadedmetadata', () => {
    const scene = scenes[selected];
    if (!scene) return;
    if (video.videoWidth !== scene.width || video.videoHeight !== scene.height || Math.abs(video.duration - scene.duration) > .1) {
      failed = true; video.pause(); updateTourStatus('Video dimensions do not match'); return;
    }
    fitImage(); updateTimeline();
  });
  listen('loadeddata', () => showFrame());
  listen('playing', () => { blocked = false; startFrames(); updateTourStatus(); prefetchNext(); });
  listen('pause', () => { stopFrames(); updateTourStatus(); });
  listen('timeupdate', () => {
    if (!video.requestVideoFrameCallback || video.paused || video.ended) showFrame();
    else $('scene-progress').value = Math.min(1, video.currentTime / scenes[selected].duration);
    prefetchNext();
  });
  listen('progress', prefetchNext);
  listen('waiting', () => { if (playing) updateTourStatus('Buffering…'); });
  listen('ended', () => { if (playing && !document.hidden && tourVisible) selectScene(selected + 1); });
  listen('error', () => {
    failed = true; updateTourStatus();
  });
  }
  bindVideo(video); bindVideo(spare);
  new ResizeObserver(fitImage).observe($('image-stage'));
  // Prepare the current clip before it enters view; play and prefetch only while visible.
  const tourObserver = new IntersectionObserver(entries => {
    tourNear = entries[0].isIntersecting;
    if (tourNear && scenes.length && !tourStarted) {
      selectScene(selected);
    } else if (tourStarted) { syncTour(); if (tourNear) prefetchNext(); else clearSpare(); }
  }, {rootMargin: '450px 0px', threshold: 0});
  tourObserver.observe($('image-stage'));
  new IntersectionObserver(entries => {
    tourVisible = entries[0].isIntersecting;
    if (tourStarted) syncTour();
    if (tourVisible) prefetchNext(); else clearSpare();
  }, {threshold: 0}).observe($('image-stage'));

  async function fullscreen(target, status) {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await target.requestFullscreen();
    } catch { status.textContent = 'Full screen is unavailable'; }
  }
  $('fullscreen').addEventListener('click', () => fullscreen($('player'), $('player-state')));
  $('cube-fullscreen').addEventListener('click', () => fullscreen($('cube-player'), $('cube-state')));

  function enableCubeControls(enabled) {
    $('three-frame').dataset.ready = String(enabled);
    for (const button of $('cube-controls').querySelectorAll('[data-camera],#cube-reset')) button.disabled = !enabled;
  }
  function cubeError(message) {
    cubeLoading = false; enableCubeControls(false);
    $('cube-loading').hidden = false; $('cube-load-text').textContent = message;
    $('cube-state').textContent = '3D unavailable';
    $('cube-load-progress').hidden = true; $('cube-start').hidden = true;
    $('cube-retry').hidden = false; $('cube-cancel').hidden = true;
    $('cube-size-note').hidden = true;
  }
  function cancelCube() {
    cubeManifestAbort?.abort(); cubeManifestAbort = null;
    ++cubeEpoch; cubeViewer?.destroy(); cubeViewer = null; cubeLoading = false;
    enableCubeControls(false);
    $('cube-canvas').removeAttribute('data-diagnostics');
    $('cube-canvas').dataset.active = 'false';
    for (const id of ['removed', 'graftgs']) $(`cube-${id}-poster`).hidden = false;
    $('cube-loading').hidden = false; $('cube-load-progress').hidden = true;
    $('cube-start').hidden = false; $('cube-retry').hidden = true; $('cube-cancel').hidden = true;
    $('cube-size-note').hidden = false; $('cube-load-text').textContent = 'Two linked 3D scenes · drag, zoom and explore';
    $('cube-state').textContent = 'Ready to explore';
  }
  function selectInteractiveScene(scene) {
    const resume = cubeLoading || cubeViewer?.ready;
    cancelCube(); interactiveScene = scene;
    $('cube-scene').value = scene.id;
    $('cube-scene-name').textContent = scene.label;
    $('three-frame').style.setProperty('--scene-aspect', scene.nativeWidth / scene.nativeHeight);
    $('cube-size-note').textContent = `About ${Math.ceil(scene.bytes / 1000000)} MB · loads only this scene. Desktop recommended for 3D.`;
    $('cube-model-details').href = scene.manifest;
    $('cube-lineage').textContent = `After: ${scene.version}. ` + (scene.directAncestor
      ? 'Removed is a direct upstream deletion model for this scene. '
      : 'Removed is a historical deletion model and is not After’s direct ancestor; this is a visual comparison, not a common-initialization controlled experiment. ')
      + (scene.historicalTeacherFitting ? 'Historical teacher fitting and residual artifacts are retained.' : 'Residual artifacts are retained.');
    for (const id of ['removed', 'graftgs']) {
      const poster = $(`cube-${id}-poster`);
      poster.src = scene.posters[id]; poster.alt = `${scene.label}: ${id === 'removed' ? 'before inpainting' : 'GraftGS'} preview; load 3D to interact`;
    }
    for (const button of $('cube-controls').querySelectorAll('[data-camera]')) {
      const index = Number(button.dataset.camera);
      button.title = scene.cameraIds[index];
      button.setAttribute('aria-pressed', String(index === 0));
    }
    if (resume) startCube();
  }
  async function startCube() {
    if (!interactiveScene || cubeLoading || cubeViewer?.ready) return;
    cubeViewer?.destroy(); cubeViewer = null;
    const epoch = ++cubeEpoch; cubeLoading = true; enableCubeControls(false);
    clearSpare();
    $('cube-loading').hidden = false; $('cube-start').hidden = true; $('cube-retry').hidden = true;
    $('cube-cancel').hidden = false; $('cube-load-progress').hidden = false; $('cube-load-progress').value = 0;
    $('cube-size-note').hidden = true; $('cube-load-text').textContent = 'Loading the before and after models…';
    $('cube-state').textContent = 'Preparing 3D…';
    for (const id of ['removed', 'graftgs']) $(`cube-${id}-poster`).hidden = false;
    try {
      cubeManifestAbort = new AbortController();
      const [{createCubeViewer}, response] = await Promise.all([
        prepareViewer(),
        fetch(interactiveScene.manifest, {signal: cubeManifestAbort.signal})
      ]);
      if (!response.ok) throw new Error('The 3D scene details could not be loaded.');
      const manifest = await response.json();
      if (epoch !== cubeEpoch) return;
      if (manifest.scene !== interactiveScene.id) throw new Error('The 3D scene details do not match.');
      const viewer = await createCubeViewer({canvas: $('cube-canvas'), frame: $('three-frame'), manifest,
        onStatus(text, error = false, progress) {
          if (epoch !== cubeEpoch) return;
          if (error) { cubeError(text); return; }
          $('cube-state').textContent = text; $('cube-load-text').textContent = text;
          if (progress !== undefined) $('cube-load-progress').value = progress;
        },
        onPose({preset}) {
          if (epoch !== cubeEpoch) return;
          for (const button of $('cube-controls').querySelectorAll('[data-camera]')) button.setAttribute('aria-pressed', String(Number(button.dataset.camera) === preset));
          if (!cubeLoading) $('cube-state').textContent = preset < 0 ? 'Free view · cameras linked' : `View ${preset + 1} · cameras linked`;
        },
        onReady() {
          if (epoch !== cubeEpoch) return;
          cubeLoading = false; $('cube-loading').hidden = true; enableCubeControls(true);
          prefetchNext();
        }
      });
      if (epoch !== cubeEpoch) { viewer.destroy(); return; }
      cubeViewer = viewer; cubeViewer.setActive(cubeInView && !document.hidden);
    } catch (error) { if (epoch === cubeEpoch) cubeError(error.message); }
  }
  $('cube-start').addEventListener('click', startCube);
  $('cube-start').addEventListener('pointerenter', () => { prepareViewer().catch(()=>{}); }, {once:true});
  $('cube-retry').addEventListener('click', startCube);
  $('cube-cancel').addEventListener('click', cancelCube);
  $('cube-reset').addEventListener('click', () => cubeViewer?.reset());
  $('cube-scene').addEventListener('change', event => {
    const scene = interactiveScenes.find(scene => scene.id === event.target.value);
    if (scene) selectInteractiveScene(scene);
  });
  for (const button of $('cube-controls').querySelectorAll('[data-camera]')) button.addEventListener('click', () => cubeViewer?.preset(Number(button.dataset.camera)));
  new IntersectionObserver(entries => {
    cubeInView = entries[0].isIntersecting;
    cubeViewer?.setActive(cubeInView && !document.hidden);
  }, {threshold: 0}).observe($('cube-stage'));
  document.addEventListener('visibilitychange', () => {
    syncTour(); cubeViewer?.setActive(cubeInView && !document.hidden);
    if(document.hidden)clearSpare();else prefetchNext();
  });
  const engineObserver = new IntersectionObserver(entries => {
    if(entries[0].isIntersecting){prepareViewer().catch(()=>{});engineObserver.disconnect();}
  }, {rootMargin:'300px 0px'});
  engineObserver.observe($('cube-stage'));

  fetch('./assets/interactive/scenes.json?v=20261209-all11').then(response => {
    if (!response.ok) throw new Error('The interactive scene list could not be loaded.');
    return response.json();
  }).then(catalog => {
    if (catalog.scenes.length !== 11 || catalog.scenes.some(scene => scene.cameraIds.length !== 9)) throw new Error('The interactive scene list is incomplete.');
    interactiveScenes = catalog.scenes;
    const requested = new URLSearchParams(location.search).get('scene3d');
    selectInteractiveScene(interactiveScenes.find(scene => scene.id === requested) || interactiveScenes[0]);
    $('cube-scene').disabled = false; $('cube-start').disabled = false;
  }).catch(error => {
    $('cube-load-text').textContent = `${error.message} Refresh the page to try again.`;
    $('cube-state').textContent = '3D list unavailable';
  });

  fetch('./assets/results.json?v=20261209-nine1').then(response => {
    if (!response.ok) throw new Error('Scene manifest unavailable');
    return response.json();
  }).then(async manifest => {
    if (manifest.schemaVersion !== 5 || manifest.scenes.length !== 11 || manifest.packing.join('|') !== 'Original|Ground truth|Removed|GraftGS') throw new Error('Unexpected scene manifest');
    for (const scene of manifest.scenes) {
      if (scene.uniqueViewCount !== 9 || scene.frames !== 216 || scene.fps !== 24 || scene.duration !== 9 ||
          scene.cameraIds.length !== scene.uniqueViewCount || new Set(scene.cameraIds).size !== scene.uniqueViewCount ||
          scene.cutFrames.length !== scene.uniqueViewCount - 1 || scene.frames / scene.fps !== scene.duration ||
          scene.cutFrames.some((frame, i) => frame !== Math.floor((i + 1) * scene.frames / scene.uniqueViewCount))) throw new Error('Unexpected camera sequence');
    }
    if (manifest.scenes.reduce((sum, scene) => sum + scene.uniqueViewCount, 0) !== manifest.uniqueViewCount) throw new Error('Unexpected view count');
    const playback = await playbackPromise;
    if (playback?.schemaVersion !== 1 || playback.policy !== 'complete-clip-before-play') throw new Error('Video playback settings unavailable');
    scenes = manifest.scenes.map(scene => {
      const clip = playback.clips[scene.id];
      if (!clip || clip.id !== scene.id || clip.url !== scene.video || clip.bytes !== scene.bytes || !/^[0-9a-f]{64}$/.test(clip.SHA256)) throw new Error('Unexpected video source');
      return {...scene, clip};
    }); makeGallery();
    const id = new URLSearchParams(location.search).get('scene') || manifest.defaultScene;
    const index = scenes.findIndex(scene => scene.id === id);
    selectScene(index < 0 ? 0 : index, tourNear);
  }).catch(() => {
    playing = false; failed = true;
    $('page-error').hidden = false; $('page-error').textContent = 'The scene list could not be loaded. Refresh to try again.';
    $('player-state').textContent = 'Videos unavailable';
    for (const id of ['play-pause', 'previous', 'next']) $(id).disabled = true;
  });
})();
