(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const video = $('scene-video'), stage = $('stage'), player = $('player');
  const canvas = $('mobile-video'), ctx = canvas.getContext('2d', {alpha: false});
  const mobile = matchMedia('(max-width: 640px)');
  const progress = $('timeline');
  let scenes = [], selected = 0, selectionToken = 0;
  let wantsPlay = true, autoTour = true, inView = true, blocked = false, failed = false;
  let frameCallback = null, fallbackFrame = null;
  video.muted = true;
  video.defaultMuted = true;
  video.playsInline = true;

  function formatTime(value) {
    const seconds = Math.floor(Number.isFinite(value) ? value : 0);
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  }

  function updateControls(message) {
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
    const duration = scenes[selected]?.duration || 8;
    const time = Math.min(video.currentTime || 0, duration);
    progress.value = time;
    progress.style.setProperty('--progress', `${100 * time / duration}%`);
    progress.setAttribute('aria-valuetext', `${formatTime(time)} of ${formatTime(duration)}`);
    $('time-label').textContent = `${formatTime(time)} / ${formatTime(duration)}`;
  }

  function sizeCanvas() {
    const scene = scenes[selected];
    if (!scene || !mobile.matches) return;
    const width = Math.min(scene.width / 2, Math.ceil(stage.clientWidth * Math.min(devicePixelRatio || 1, 2)));
    const height = Math.round(width * scene.height / (scene.width / 2)) * 2;
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
  }

  function drawFrame() {
    if (video.readyState < 2 || !video.videoWidth) return;
    if (mobile.matches) {
      const half = video.videoWidth / 2, height = video.videoHeight;
      ctx.drawImage(video, 0, 0, half, height, 0, 0, canvas.width, canvas.height / 2);
      ctx.drawImage(video, half, 0, half, height, 0, canvas.height / 2, canvas.width, canvas.height / 2);
    }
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
    if (!scenes.length || !wantsPlay || !inView || document.hidden || failed) {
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
    selected = (index + scenes.length) % scenes.length;
    const scene = scenes[selected];
    ++selectionToken;
    stopFrameLoop();
    video.pause();
    blocked = failed = false;
    if (userAction) wantsPlay = true;
    stage.classList.remove('has-frame');
    stage.style.setProperty('--wide-ratio', `${scene.width} / ${scene.height}`);
    stage.style.setProperty('--stack-ratio', `${scene.width / 2} / ${scene.height * 2}`);
    $('mobile-poster').srcset = scene.mobilePoster;
    $('wide-poster').src = scene.poster;
    $('wide-poster').alt = `${scene.label} before and after completion`;
    $('wide-poster').width = scene.width;
    $('wide-poster').height = scene.height;
    $('scene-title').textContent = scene.label;
    $('scene-counter').textContent = `${String(selected + 1).padStart(2, '0')} / ${scenes.length}`;
    video.setAttribute('aria-label', `${scene.label}: before and after completion video`);
    $('result-version').textContent = `${scene.label} · ${scene.version}`;
    $('lineage-note').textContent = scene.directAncestor
      ? 'Before is the corrected object-removal model directly upstream of the After base model.'
      : 'Before is a genuine matching deletion model from an independent historical run. It is not the direct ancestor of After; this visual display is not a common-initialization controlled comparison.';
    $('teacher-note').textContent = scene.historicalTeacherFitting
      ? 'The After model includes historical post-processed teacher fitting. The displayed native renders have no new image retouching; residual artifacts remain visible.'
      : 'The displayed native renders have no new image retouching; residual artifacts remain visible.';
    $('source-video').href = scene.originalVideo;
    $('source-metadata').href = scene.metadata;
    for (const button of $('scene-gallery').children) {
      button.setAttribute('aria-pressed', String(button.dataset.scene === scene.id));
    }
    progress.max = scene.duration;
    progress.disabled = true;
    sizeCanvas();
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
      img.height = Math.round(384 * scene.height / (scene.width / 2));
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
      number.textContent = String(index + 1).padStart(2, '0');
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
  $('fullscreen').addEventListener('click', async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (player.requestFullscreen) await player.requestFullscreen();
      else if (video.webkitEnterFullscreen) video.webkitEnterFullscreen();
    } catch { updateControls('Full screen is unavailable'); }
  });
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
    sizeCanvas();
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
    if (!wantsPlay || !inView || document.hidden) return;
    if (autoTour) selectScene(selected + 1);
    else {video.currentTime = 0; playIfVisible();}
  });
  video.addEventListener('error', () => {failed = true; updateControls();});
  document.addEventListener('visibilitychange', () => playIfVisible());
  new IntersectionObserver(entries => {
    inView = entries[0].isIntersecting && entries[0].intersectionRatio > .08;
    playIfVisible();
  }, {threshold: [0, .08, .2]}).observe(stage);
  new ResizeObserver(() => {sizeCanvas(); drawFrame();}).observe(stage);
  mobile.addEventListener('change', () => {sizeCanvas(); drawFrame();});

  fetch('./assets/results.json?v=20261208-video1').then(response => {
    if (!response.ok) throw new Error('Scene manifest unavailable');
    return response.json();
  }).then(manifest => {
    if (manifest.schemaVersion !== 2 || manifest.scenes.length !== 11) throw new Error('Unexpected scene manifest');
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
