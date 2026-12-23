// DTMF tone of the dialer keys, played here: instant, no engine sound card, and also in web mode.
(() => {
  const FREQS = {
    1: [697, 1209], 2: [697, 1336], 3: [697, 1477], 4: [770, 1209], 5: [770, 1336],
    6: [770, 1477], 7: [852, 1209], 8: [852, 1336], 9: [852, 1477], '*': [941, 1209],
    0: [941, 1336], '#': [941, 1477],
  };
  const TONE_S = 0.12;
  let ctx = null;
  document.addEventListener('pointerdown', (event) => {
    const key = event.target.closest('[data-key^="key-"]');
    if (!key || !document.querySelector('[data-key="key-tones-on"]')) return;
    const pair = FREQS[key.dataset.key.slice(4)];
    if (!pair) return;
    ctx ??= new AudioContext();
    const gain = ctx.createGain();
    gain.gain.value = 0.08;
    gain.connect(ctx.destination);
    const end = ctx.currentTime + TONE_S;
    for (const hz of pair) {
      const osc = ctx.createOscillator();
      osc.frequency.value = hz;
      osc.connect(gain);
      osc.start();
      osc.stop(end);
    }
  });
})();
