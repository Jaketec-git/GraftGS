(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const video = $('scene-video'), stage = $('stage'), player = $('player');
  const frame = $('video-frame');
  const progress = $('timeline');
  let scenes = [], selected = 0, selectionToken = 0;
  let wantsPlay = true, autoTour = true, inView = true, blocked = false, failed = false;
  let frameCallback = null, fallbackFrame = null;
  let mode3d = false, cubeViewer = null, cubePromise = null, cubeToken = 0, cubeEpoch = 0;
  video.muted = true;
  video.defaultMuted = true;
  video.playsInline = true;

  function formatTime(value) {
    const seconds = Math.floor(Number.isFinite(value) ? value : 0);
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  }

  function updateControls(message) {
    if (mode3d) return;
    const paused = !wantsPlay || blocked || failed;
    $('play-text').textContent = paused ? 'Play' : 'Pause';
    $('play-symbol').textContent = paused ? '▶' : 'Ⅱ';
    $('play-pause').setAttribute('aria-label', paused ? 'Play video' : 'Pause video');
    $('play-overlay').hidden = !blocked && !failed;
    $('play-overlay').textContent = failed ? 'Retry video' : 'Play video';
    if (message) $('player-state').textContent = message;
    else if (failed) $('player-state').textContent = 'Video unavailable';
    else if (blocked) $('player-state').textContent = 'Tap to play';
    else if (!wantsPlay) $('player-state').textContent = 'Paused';
    else if (!inView || document.hidden) $('player-state').textContent = 'Paused while away';
    else if (video.readyState < 2) $('player-state').textContent = 'Loading video…';
    else $('player-state').textContent = 'Playing · muted';
  }

  function updateTime() {
    if (mode3d) return;
    const duration = scenes[selected]?.duration || 8;
    const time = Math.min(video.currentTime || 0, duration);
    progress.value = time;
    progress.style.setProperty('--progress', `${100 * time / duration}%`);
    progress.setAttribute('aria-valuetext', `${formatTime(time)} of ${formatTime(duration)}`);
    $('time-label').textContent = `${formatTime(time)} / ${formatTime(duration)}`;
    const view = Math.min(2, Math.floor((time + .0001) * 24 / 64));
    $('view-state').textContent = `View ${view + 1} / 3`;
    $('view-state').title = scenes[selected]?.cameraIds[view] || '';
  }

  function fitFrame() {
    const scene = scenes[selected];
    if (!scene) return;
    const ratio = mode3d ? 1475 / 954 : scene.width / scene.height;
    const width = Math.min(stage.clientWidth, stage.clientHeight * ratio);
    frame.style.width = `${width}px`;
    frame.style.height = `${width / ratio}px`;
    $('three-frame').style.width = `${width}px`;
    $('three-frame').style.height = `${width / ratio}px`;
    cubeViewer?.resize();
  }

  function drawFrame() {
    if (video.readyState < 2 || !video.videoWidth) return;
    stage.classList.add('has-frame');
  }

  function stopFrameLoop() {
    if (frameCallback !== null) video.cancelVideoFrameCallback(frameCallback);
    if (fallbackFrame !== null) cancelAnimationFrame(fallbackFrame);
    frameCallback = fallbackFrame = null;
  }

  function startFrameLoop() {
    stopFrameLoop();
    function next() {
      drawFrame();
      updateTime();
      if (video.paused || video.ended) {frameCallback = fallbackFrame = null; return;}
      if (video.requestVideoFrameCallback) frameCallback = video.requestVideoFrameCallback(next);
      else fallbackFrame = requestAnimationFrame(next);
    }
    next();
  }

  async function playIfVisible() {
    if (mode3d || !scenes.length || !wantsPlay || !inView || document.hidden || failed) {
      video.pause();
      updateControls();
      return;
    }
    const token = selectionToken;
    try {
      await video.play();
      if (token !== selectionToken) return;
      blocked = false;
      updateControls();
    } catch (error) {
      if (token !== selectionToken || error.name === 'AbortError') return;
      if (error.name === 'NotAllowedError') blocked = true;
      else failed = true;
      updateControls();
    }
  }

  function selectScene(index, userAction = false) {
    if (!scenes.length) return;
    if (mode3d) leave3d(false);
    selected = (index + scenes.length) % scenes.length;
    const scene = scenes[selected];
    ++selectionToken;
    stopFrameLoop();
    video.pause();
    blocked = failed = false;
    if (userAction) wantsPlay = true;
    stage.classList.remove('has-frame');
    stage.style.setProperty('--wide-ratio', `${scene.width} / ${scene.height}`);
    $('mobile-poster').srcset = scene.mobilePoster;
    $('wide-poster').src = scene.poster;
    $('wide-poster').alt = `${scene.label}: original render, ground truth photo, removed scene, and GraftGS`;
    $('wide-poster').width = scene.width;
    $('wide-poster').height = scene.height;
    $('scene-title').textContent = scene.label;
    $('scene-counter').textContent = `${String(selected + 1).padStart(2, '0')} / ${scenes.length}`;
    video.setAttribute('aria-label', `${scene.label}: original render, ground truth photo, removed scene, and GraftGS`);
    $('result-version').textContent = `${scene.label} · ${scene.version}`;
    $('lineage-note').textContent = scene.directAncestor
      ? 'Before is the corrected object-removal model directly upstream of the After base model.'
      : 'Before is a genuine matching deletion model from an independent historical run. It is not the direct ancestor of After; this visual display is not a common-initialization controlled comparison.';
    $('teacher-note').textContent = scene.historicalTeacherFitting
      ? 'The After model includes historical post-processed teacher fitting. The displayed native renders have no new image retouching; residual artifacts remain visible.'
      : 'The displayed native renders have no new image retouching; residual artifacts remain visible.';
    $('source-original').href = scene.sourceVideos.original;
    $('source-gt').href = scene.sourceVideos.gt;
    $('source-comparison').href = scene.sourceVideos.comparison;
    $('source-metadata').href = scene.metadata;
    for (const button of $('scene-gallery').children) {
      button.setAttribute('aria-pressed', String(button.dataset.scene === scene.id));
    }
    progress.max = scene.duration;
    progress.disabled = true;
    fitFrame();
    video.src = scene.video;
    video.load();
    updateTime();
    updateControls();
    if (userAction && (!inView || player.getBoundingClientRect().top < -80)) {
      player.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth', block: 'start'});
    }
    // One progressive MP4 at a time. No eager download of the other ten scenes.
    playIfVisible();
  }

  function makeGallery() {
    const fragment = document.createDocumentFragment();
    scenes.forEach((scene, index) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'scene-card';
      button.dataset.scene = scene.id;
      button.setAttribute('aria-label', `Play ${scene.label}`);
      button.setAttribute('aria-pressed', 'false');
      const imageWrap = document.createElement('div');
      imageWrap.className = 'scene-image';
      const img = document.createElement('img');
      img.src = scene.thumbnail;
      img.alt = '';
      img.width = 384;
      img.height = Math.round(384 * scene.height / scene.width);
      img.loading = 'lazy';
      img.decoding = 'async';
      const indicator = document.createElement('span');
      indicator.className = 'scene-active';
      indicator.setAttribute('aria-hidden', 'true');
      for (let i = 0; i < 3; i++) indicator.append(document.createElement('i'));
      imageWrap.append(img, indicator);
      const label = document.createElement('span');
      label.className = 'scene-name';
      const title = document.createElement('span');
      title.textContent = scene.label;
      const number = document.createElement('small');
      number.textContent = scene.id === 'cube' ? '3D' : String(index + 1).padStart(2, '0');
      label.append(title, number);
      button.append(imageWrap, label);
      button.addEventListener('click', () => selectScene(index, true));
      fragment.append(button);
    });
    $('scene-gallery').replaceChildren(fragment);
  }

  function togglePlayback() {
    if (blocked || failed) {
      wantsPlay = true;
      if (failed) {selectScene(selected, true); return;}
      blocked = false;
    } else wantsPlay = !wantsPlay;
    playIfVisible();
  }

  $('play-pause').addEventListener('click', togglePlayback);
  $('play-overlay').addEventListener('click', togglePlayback);
  $('previous').addEventListener('click', () => selectScene(selected - 1, true));
  $('next').addEventListener('click', () => selectScene(selected + 1, true));
  $('auto-tour').addEventListener('click', () => {
    autoTour = !autoTour;
    $('auto-tour').setAttribute('aria-checked', String(autoTour));
    $('auto-tour').title = autoTour ? 'Automatically advance through all 11 scenes' : 'Repeat the selected scene';
  });
  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (player.requestFullscreen) await player.requestFullscreen();
      else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen();
    } catch { if (mode3d) $('player-state').textContent = 'Full screen is unavailable'; else updateControls('Full screen is unavailable'); }
  }
  $('fullscreen').addEventListener('click', toggleFullscreen);
  $('cube-fullscreen').addEventListener('click', toggleFullscreen);
  progress.addEventListener('input', () => {
    if (!Number.isFinite(video.duration)) return;
    video.currentTime = Math.min(Number(progress.value), Math.max(0, video.duration - 0.025));
    updateTime();
  });
  video.addEventListener('loadedmetadata', () => {
    const scene = scenes[selected];
    if (!scene) return;
    if (video.videoWidth !== scene.width || video.videoHeight !== scene.height || Math.abs(video.duration - scene.duration) > .1) {
      failed = true;
      video.pause();
      updateControls('Video dimensions do not match');
      return;
    }
    fitFrame();
    progress.disabled = false;
  });
  video.addEventListener('loadeddata', drawFrame);
  video.addEventListener('canplay', () => {if (!blocked) playIfVisible();});
  video.addEventListener('playing', () => {blocked = false; drawFrame(); startFrameLoop(); updateControls();});
  video.addEventListener('pause', () => {stopFrameLoop(); updateControls();});
  video.addEventListener('waiting', () => {if (wantsPlay && inView) updateControls('Buffering…');});
  video.addEventListener('seeked', () => {drawFrame(); updateTime();});
  video.addEventListener('timeupdate', updateTime);
  video.addEventListener('ended', () => {
    if (mode3d || !wantsPlay || !inView || document.hidden) return;
    if (autoTour) selectScene(selected + 1);
    else {video.currentTime = 0; playIfVisible();}
  });
  video.addEventListener('error', () => {failed = true; updateControls();});
  document.addEventListener('visibilitychange', () => playIfVisible());
  new IntersectionObserver(entries => {
    inView = entries[0].isIntersecting && entries[0].intersectionRatio > .08;
    cubeViewer?.setActive(mode3d && inView);
    playIfVisible();
  }, {threshold: [0, .08, .2]}).observe(stage);
  new ResizeObserver(fitFrame).observe(stage);

  function leave3d(resume = true) {
    if (!scenes.length) return;
    mode3d=false;++cubeToken;
    cubeViewer?.setActive(false);
    if (cubeViewer && !cubeViewer.ready) {++cubeEpoch;cubeViewer.destroy();cubeViewer=null;cubePromise=null;}
    frame.hidden=false;$('three-frame').hidden=true;
    $('video-controls').hidden=false;$('cube-controls').hidden=true;$('cube-render-note').hidden=true;
    $('mode-video').setAttribute('aria-pressed','true');$('mode-3d').setAttribute('aria-pressed','false');
    $('mode-hint').textContent='Three linked models · 110 MB on first visit';
    stage.style.setProperty('--wide-ratio',`${scenes[selected].width} / ${scenes[selected].height}`);
    fitFrame();updateTime();if(resume){wantsPlay=true;playIfVisible();}
  }

  async function enter3d() {
    if (!scenes.length) return;
    if (mode3d && cubePromise && !cubeViewer?.failed) return;
    const index=scenes.findIndex(s=>s.id==='cube');
    if(selected!==index) selectScene(index,true);
    mode3d=true;const token=++cubeToken;
    video.pause();stopFrameLoop();frame.hidden=true;$('three-frame').hidden=false;
    $('video-controls').hidden=true;$('cube-controls').hidden=false;$('cube-render-note').hidden=false;
    $('mode-video').setAttribute('aria-pressed','false');$('mode-3d').setAttribute('aria-pressed','true');
    $('mode-hint').textContent='Drag and zoom · three views move together';
    stage.style.setProperty('--wide-ratio','1475 / 954');fitFrame();
    if(cubeViewer?.ready) {
      cubeViewer.setActive(inView);$('player-state').textContent='3D ready · linked views';
      const pose=cubeViewer.snapshot();
      $('view-state').textContent=pose.preset<0?'Free view':`Matched · View ${pose.preset+1}`;
      return;
    }
    if(cubeViewer){cubeViewer.destroy();cubeViewer=null;cubePromise=null;}
    const epoch=++cubeEpoch;
    $('cube-loading').hidden=false;$('cube-retry').hidden=true;$('cube-load-progress').hidden=false;
    $('cube-load-progress').value=0;$('cube-load-text').textContent='Loading Cube · about 110 MB on first visit';
    $('player-state').textContent='Preparing 3D…';$('view-state').textContent='Reference · View 1';
    for(const name of ['original','removed','graftgs'])$(`cube-${name}-poster`).hidden=false;
    for(const button of $('cube-controls').querySelectorAll('[data-camera],#cube-reset'))button.disabled=true;
    try {
      cubePromise ??= import('./cube-viewer.js?v=20261208-3d1');
      const {createCubeViewer}=await cubePromise;
      if(token!==cubeToken)return;
      const viewer=await createCubeViewer({canvas:$('cube-canvas'),frame:$('three-frame'),
        onStatus(text,error=false,progressValue){
          if(epoch!==cubeEpoch||!mode3d)return;
          $('player-state').textContent=text;$('cube-load-text').textContent=text;
          if(progressValue!==undefined)$('cube-load-progress').value=progressValue;
          if(error){$('cube-loading').hidden=false;$('cube-retry').hidden=false;$('cube-load-progress').hidden=true;}
        },
        onPose({preset,reference}) {
          $('view-state').textContent=preset<0?'Free view':`Matched · View ${preset+1}`;
          $('gt-reference-label').textContent=`${preset<0?'Fixed reference':'Matched camera'} · View ${reference+1}`;
          for(const button of $('cube-controls').querySelectorAll('[data-camera]'))button.setAttribute('aria-pressed',String(Number(button.dataset.camera)===preset));
        },
        onReady(){
          if(epoch!==cubeEpoch||!mode3d)return;
          $('cube-loading').hidden=true;
          for(const button of $('cube-controls').querySelectorAll('[data-camera],#cube-reset'))button.disabled=false;
        }
      });
      if(token!==cubeToken){viewer.destroy();return;}
      cubeViewer=viewer;cubeViewer.setActive(inView);
    } catch(error) {
      if(token!==cubeToken)return;
      $('cube-load-text').textContent=error.message;$('player-state').textContent='3D unavailable';
      $('cube-retry').hidden=false;$('cube-load-progress').hidden=true;cubePromise=null;
    }
  }
  $('mode-3d').addEventListener('click',enter3d);
  $('mode-video').addEventListener('click',()=>leave3d());
  $('cube-cancel').addEventListener('click',()=>leave3d());
  $('cube-retry').addEventListener('click',enter3d);
  $('cube-reset').addEventListener('click',()=>cubeViewer?.reset());
  for(const button of $('cube-controls').querySelectorAll('[data-camera]'))button.addEventListener('click',()=>cubeViewer?.preset(Number(button.dataset.camera)));
  // Read-only diagnostics for verifying actual camera synchronization and rendering.
  window.graftgsViewerState=()=>({mode:mode3d?'3d':'video',scene:scenes[selected]?.id,viewer:cubeViewer?.snapshot()||null});

  fetch('./assets/results.json?v=20261208-fourgrid1').then(response => {
    if (!response.ok) throw new Error('Scene manifest unavailable');
    return response.json();
  }).then(manifest => {
    if (manifest.schemaVersion !== 3 || manifest.scenes.length !== 11 || manifest.packing.join('|') !== 'Original|Ground truth|Removed|GraftGS') throw new Error('Unexpected scene manifest');
    scenes = manifest.scenes;
    makeGallery();
    const requested = new URLSearchParams(location.search).get('scene') || manifest.defaultScene;
    const index = scenes.findIndex(scene => scene.id === requested);
    selectScene(index < 0 ? 0 : index);
  }).catch(() => {
    failed = true;
    wantsPlay = false;
    $('page-error').hidden = false;
    $('page-error').textContent = 'The scene list could not be loaded. Refresh the page to try again.';
    updateControls('Unable to load scenes');
    $('play-overlay').hidden = true;
  });
})();
