// The recording player: play, seek on the bar or on the drawing, and mute one side.
// Everything is delegated from the document, because the page may redraw the player.
(() => {
  const box = (node) => node.closest?.('.rec');
  const audioOf = (rec) => rec.querySelector('audio');
  const clock = (s) => {
    const whole = Number.isFinite(s) ? Math.floor(s) : 0;
    const two = (n) => String(n).padStart(2, '0');
    const [h, m] = [Math.floor(whole / 3600), Math.floor(whole / 60) % 60];
    return `${h ? `${h}:` : ''}${two(m)}:${two(whole % 60)}`;
  };

  const paint = (rec) => {
    const audio = audioOf(rec);
    const part = audio.duration > 0 ? audio.currentTime / audio.duration : 0;
    rec.style.setProperty('--played', `${part * 100}%`);
    rec.querySelector('.rec-seek').value = part * 1000;
    rec.querySelector('.rec-time').textContent =
      `${clock(audio.currentTime)} / ${clock(audio.duration)}`;
    rec.classList.toggle('playing', !audio.paused);
  };
  const seek = (rec, part) => {
    const audio = audioOf(rec);
    if (!(audio.duration > 0)) return;
    audio.currentTime = Math.min(Math.max(part, 0), 1) * audio.duration;
    paint(rec);
  };

  // Each side has its own volume and both come out in both ears.
  const mixer = (audio) => {
    if (audio.mixer) return audio.mixer;
    const ctx = new AudioContext();
    const split = ctx.createChannelSplitter(2);
    ctx.createMediaElementSource(audio).connect(split);
    const sides = [0, 1].map((side) => {
      const gain = ctx.createGain();
      gain.channelCount = 1;
      gain.channelCountMode = 'explicit';
      split.connect(gain, side);
      gain.connect(ctx.destination);
      return gain;
    });
    audio.mixer = { ctx, sides };
    return audio.mixer;
  };

  let current = null; // the audio playing: one at a time, and none after its player is gone
  const stop = () => {
    if (!current) return;
    current.pause();
    if (!current.isConnected) current.mixer?.ctx.close();
    current = null;
  };
  new MutationObserver(() => {
    if (current && !current.isConnected) stop();
  }).observe(document.documentElement, { childList: true, subtree: true });

  const toggle = async (rec) => {
    const audio = audioOf(rec);
    if (!audio.paused) return audio.pause();
    if (current !== audio) stop();
    current = audio;
    if (rec.dataset.sides === '2') {
      const { ctx, sides } = mixer(audio);
      rec.querySelectorAll('[data-side]').forEach((button) => {
        sides[button.dataset.side].gain.value = button.ariaPressed === 'true' ? 1 : 0;
      });
      await ctx.resume();
    }
    await audio.play();
  };

  document.addEventListener('click', (ev) => {
    const rec = box(ev.target);
    if (!rec) return;
    const side = ev.target.closest('[data-side]');
    const wave = ev.target.closest('.rec-wave');
    if (ev.target.closest('.rec-play')) {
      toggle(rec);
    } else if (side) {
      const on = side.ariaPressed !== 'true';
      side.ariaPressed = String(on);
      const sides = audioOf(rec).mixer?.sides;
      if (sides) sides[side.dataset.side].gain.value = on ? 1 : 0;
    } else if (wave) {
      const area = wave.getBoundingClientRect();
      seek(rec, (ev.clientX - area.left) / area.width);
    }
  });
  document.addEventListener('input', (ev) => {
    if (ev.target.matches?.('.rec-seek')) seek(box(ev.target), ev.target.value / 1000);
  });
  for (const name of ['loadedmetadata', 'timeupdate', 'play', 'pause', 'ended']) {
    document.addEventListener(name, (ev) => {
      const rec = box(ev.target);
      if (rec) paint(rec);
    }, true); // media events do not bubble: caught on the way down
  }
})();
