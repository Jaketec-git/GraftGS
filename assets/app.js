(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const duration = 6000;
  let scenes = [], selected = 0, requested = 0, selectionToken = 0;
  let playing = true, loading = true, imageFailed = false, elapsed = 0, lastTick = performance.now();
  let cubeViewer = null, cubeLoading = false, cubeEpoch = 0, cubeInView = false;

  function updateTourStatus() {
    $('play-pause').textContent = imageFailed ? 'Retry' : playing ? 'Pause' : 'Play';
    $('play-pause').setAttribute('aria-label', imageFailed ? 'Retry image' : playing ? 'Pause image tour' : 'Play image tour');
    $('player-state').textContent = imageFailed ? 'Image unavailable' : loading ? 'Loading image…' : playing ? 'Auto tour · 6 s per scene' : 'Paused';
  }

  function fitImage() {
    const scene = scenes[selected];
    if (!scene) return;
    const stage = $('image-stage'), ratio = scene.width / scene.height;
    const width = Math.min(stage.clientWidth, stage.clientHeight * ratio);
    $('image-frame').style.width = `${width}px`;
    $('image-frame').style.height = `${width / ratio}px`;
  }

  const imageURL = scene => matchMedia('(max-width: 640px)').matches ? scene.mobilePoster : scene.poster;
  function preloadNext() {
    if (scenes.length < 2) return;
    const image = new Image();
    image.decoding = 'async'; image.fetchPriority = 'low';
    image.src = imageURL(scenes[(selected + 1) % scenes.length]);
  }

  async function selectScene(index) {
    if (!scenes.length) return;
    const token = ++selectionToken;
    requested = (index + scenes.length) % scenes.length;
    const next = requested, scene = scenes[next];
    loading = true; imageFailed = false; updateTourStatus();
    try {
      const image = new Image(); image.decoding = 'async'; image.src = imageURL(scene);
      await image.decode();
      if (token !== selectionToken) return;
      selected = next;
      $('mobile-poster').srcset = scene.mobilePoster;
      $('scene-image').src = scene.poster;
      $('scene-image').alt = `${scene.label}: original render, ground truth photo, removed scene, and GraftGS`;
      $('scene-image').width = scene.width; $('scene-image').height = scene.height;
      $('image-stage').style.setProperty('--image-ratio', `${scene.width} / ${scene.height}`);
      $('scene-title').textContent = scene.label;
      $('scene-counter').textContent = `${String(selected + 1).padStart(2, '0')} / ${scenes.length}`;
      $('player').dataset.scene = scene.id;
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
      for (const button of $('scene-gallery').children) button.setAttribute('aria-pressed', String(button.dataset.scene === scene.id));
      elapsed = 0; lastTick = performance.now(); loading = false;
      $('scene-progress').value = 0; $('page-error').hidden = true;
      fitImage(); updateTourStatus(); preloadNext();
    } catch {
      if (token !== selectionToken) return;
      loading = false; imageFailed = true;
      $('page-error').hidden = false;
      $('page-error').textContent = 'This scene image could not be loaded. Retry or choose another scene.';
      updateTourStatus();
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

  // The image tour never changes, unloads, or resets the independent 3D comparison.
  setInterval(() => {
    const now = performance.now(), delta = now - lastTick; lastTick = now;
    if (document.hidden || !playing || loading || imageFailed || !scenes.length) return;
    elapsed += delta;
    $('scene-progress').value = Math.min(1, elapsed / duration);
    if (elapsed >= duration) selectScene(selected + 1);
  }, 100);
  $('previous').addEventListener('click', () => selectScene(requested - 1));
  $('next').addEventListener('click', () => selectScene(requested + 1));
  $('play-pause').addEventListener('click', () => {
    if (imageFailed) { selectScene(requested); return; }
    playing = !playing; lastTick = performance.now(); updateTourStatus();
  });
  new ResizeObserver(fitImage).observe($('image-stage'));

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
  async function startCube() {
    if (cubeLoading || cubeViewer?.ready) return;
    cubeViewer?.destroy(); cubeViewer = null;
    const epoch = ++cubeEpoch; cubeLoading = true; enableCubeControls(false);
    $('cube-loading').hidden = false; $('cube-start').hidden = true; $('cube-retry').hidden = true;
    $('cube-cancel').hidden = false; $('cube-load-progress').hidden = false; $('cube-load-progress').value = 0;
    $('cube-size-note').hidden = true; $('cube-load-text').textContent = 'Loading the before and after models…';
    $('cube-state').textContent = 'Preparing 3D…';
    for (const id of ['removed', 'graftgs']) $(`cube-${id}-poster`).hidden = false;
    try {
      const {createCubeViewer} = await import('./cube-viewer.js?v=20261208-sections1');
      if (epoch !== cubeEpoch) return;
      const viewer = await createCubeViewer({canvas: $('cube-canvas'), frame: $('three-frame'),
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
        }
      });
      if (epoch !== cubeEpoch) { viewer.destroy(); return; }
      cubeViewer = viewer; cubeViewer.setActive(cubeInView && !document.hidden);
    } catch (error) { if (epoch === cubeEpoch) cubeError(error.message); }
  }
  $('cube-start').addEventListener('click', startCube);
  $('cube-retry').addEventListener('click', startCube);
  $('cube-cancel').addEventListener('click', cancelCube);
  $('cube-reset').addEventListener('click', () => cubeViewer?.reset());
  for (const button of $('cube-controls').querySelectorAll('[data-camera]')) button.addEventListener('click', () => cubeViewer?.preset(Number(button.dataset.camera)));
  new IntersectionObserver(entries => {
    cubeInView = entries[0].isIntersecting;
    cubeViewer?.setActive(cubeInView && !document.hidden);
  }, {threshold: 0}).observe($('cube-stage'));
  document.addEventListener('visibilitychange', () => {
    lastTick = performance.now(); cubeViewer?.setActive(cubeInView && !document.hidden);
  });

  fetch('./assets/results.json?v=20261208-fourgrid1').then(response => {
    if (!response.ok) throw new Error('Scene manifest unavailable');
    return response.json();
  }).then(manifest => {
    if (manifest.schemaVersion !== 3 || manifest.scenes.length !== 11 || manifest.packing.join('|') !== 'Original|Ground truth|Removed|GraftGS') throw new Error('Unexpected scene manifest');
    scenes = manifest.scenes; makeGallery();
    const id = new URLSearchParams(location.search).get('scene') || manifest.defaultScene;
    const index = scenes.findIndex(scene => scene.id === id);
    selectScene(index < 0 ? 0 : index);
  }).catch(() => {
    playing = false; loading = false;
    $('page-error').hidden = false; $('page-error').textContent = 'The scene list could not be loaded. Refresh to try again.';
    $('player-state').textContent = 'Images unavailable';
    for (const id of ['play-pause', 'previous', 'next']) $(id).disabled = true;
  });
})();
