// Procedural Web Audio API sound effects (100% offline, zero external files)

let audioCtx = null;
let muted = false;

function getCtx() {
  if (muted) return null;
  if (!audioCtx) {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return null;
    audioCtx = new AudioContext();
  }
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

export function setMuted(m) {
  muted = m;
}

export function isMuted() {
  return muted;
}

export function unlockAudio() {
  getCtx();
}

export function playMeow(isKonyan = true) {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;

  const osc = ctx.createOscillator();
  const osc2 = ctx.createOscillator();
  const filter = ctx.createBiquadFilter();
  const gain = ctx.createGain();

  const fStart = isKonyan ? 720 : 540;
  const fPeak = isKonyan ? 1120 : 880;
  const fEnd = isKonyan ? 640 : 480;

  osc.type = 'sawtooth';
  osc2.type = 'triangle';
  osc.frequency.setValueAtTime(fStart, now);
  osc.frequency.exponentialRampToValueAtTime(fPeak, now + 0.14);
  osc.frequency.exponentialRampToValueAtTime(fEnd, now + 0.52);

  osc2.frequency.setValueAtTime(fStart * 2.0, now);
  osc2.frequency.exponentialRampToValueAtTime(fPeak * 2.0, now + 0.14);
  osc2.frequency.exponentialRampToValueAtTime(fEnd * 2.0, now + 0.52);

  filter.type = 'bandpass';
  filter.Q.setValueAtTime(3.2, now);
  filter.frequency.setValueAtTime(1100, now);
  filter.frequency.exponentialRampToValueAtTime(isKonyan ? 2400 : 1950, now + 0.16);
  filter.frequency.exponentialRampToValueAtTime(980, now + 0.52);

  gain.gain.setValueAtTime(0.001, now);
  gain.gain.linearRampToValueAtTime(0.14, now + 0.05);
  gain.gain.exponentialRampToValueAtTime(0.11, now + 0.25);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.55);

  const g2 = ctx.createGain();
  g2.gain.setValueAtTime(0.25, now);

  osc.connect(filter);
  osc2.connect(g2);
  g2.connect(filter);
  filter.connect(gain);
  gain.connect(ctx.destination);

  osc.start(now);
  osc2.start(now);
  osc.stop(now + 0.58);
  osc2.stop(now + 0.58);
}

export function playBell() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  [2180, 3260, 4420].forEach((freq, i) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, now);
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.06 / (i + 1), now + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.0005, now + 0.45);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.48);
  });
}

export function playPurr() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const lfo = ctx.createOscillator();
  const lfoGain = ctx.createGain();
  const gain = ctx.createGain();

  osc.type = 'triangle';
  osc.frequency.setValueAtTime(62, now);
  lfo.type = 'sine';
  lfo.frequency.setValueAtTime(24, now);
  lfoGain.gain.setValueAtTime(0.035, now);

  gain.gain.setValueAtTime(0.001, now);
  gain.gain.linearRampToValueAtTime(0.055, now + 0.08);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.42);

  lfo.connect(lfoGain);
  lfoGain.connect(gain.gain);
  osc.connect(gain);
  gain.connect(ctx.destination);

  osc.start(now);
  lfo.start(now);
  osc.stop(now + 0.45);
  lfo.stop(now + 0.45);
}

export function playEat() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  for (let i = 0; i < 3; i++) {
    const t = now + i * 0.14;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(290 + i * 35, t);
    osc.frequency.exponentialRampToValueAtTime(160, t + 0.09);
    gain.gain.setValueAtTime(0.001, t);
    gain.gain.linearRampToValueAtTime(0.09, t + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.10);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.11);
  }
}

export function playDrink() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  for (let i = 0; i < 3; i++) {
    const t = now + i * 0.16;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(420 + i * 80, t);
    osc.frequency.exponentialRampToValueAtTime(760 + i * 60, t + 0.1);
    gain.gain.setValueAtTime(0.001, t);
    gain.gain.linearRampToValueAtTime(0.07, t + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.13);
  }
}

export function playDig() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const bufSize = Math.floor(ctx.sampleRate * 0.12);
  const buf = ctx.createBuffer(1, bufSize, ctx.sampleRate);
  const data = buf.getChannelData(0);
  for (let i = 0; i < bufSize; i++) {
    data[i] = (Math.random() * 2 - 1) * (1 - i / bufSize);
  }
  const src = ctx.createBufferSource();
  src.buffer = buf;
  const filter = ctx.createBiquadFilter();
  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(620, now);
  const gain = ctx.createGain();
  gain.gain.setValueAtTime(0.11, now);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12);
  src.connect(filter);
  filter.connect(gain);
  gain.connect(ctx.destination);
  src.start(now);
}

export function playPop() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'sine';
  osc.frequency.setValueAtTime(520, now);
  osc.frequency.exponentialRampToValueAtTime(980, now + 0.11);
  gain.gain.setValueAtTime(0.001, now);
  gain.gain.linearRampToValueAtTime(0.09, now + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + 0.15);
}

export function playLullaby() {
  const ctx = getCtx();
  if (!ctx) return;
  const now = ctx.currentTime;
  const notes = [523.25, 659.25, 783.99, 659.25];
  notes.forEach((freq, i) => {
    const t = now + i * 0.22;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, t);
    gain.gain.setValueAtTime(0.001, t);
    gain.gain.linearRampToValueAtTime(0.055, t + 0.03);
    gain.gain.exponentialRampToValueAtTime(0.0005, t + 0.55);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(t);
    osc.stop(t + 0.58);
  });
}

// =========================================================================
// Original Cozy のほほん BGM Composer (100% Offline Web Audio Synthesizer)
// 3 Arrangements:
//   - 'home'  : のほほん昼下がり (~92 BPM, C Major warm kalimba + Rhodes maj7 chords + bass)
//   - 'walk'  : ご近所お散歩 (~108 BPM, bouncy sunny stroll melody)
//   - 'sleep' : おやすみオルゴール (~68 BPM, soft twinkling music-box lullaby)
// =========================================================================

let bgmMuted = false;
let bgmMode = 'home';
let bgmGainNode = null;
let bgmTimer = null;
let bgmNextTime = 0;
let bgmStep = 0;

function midiToFreq(m) {
  return 440 * Math.pow(2, (m - 69) / 12);
}

// Note table (eighth-note steps; 8 steps = 1 bar)
const BGM_TRACKS = {
  home: {
    bpm: 92,
    // 8-bar cozy Cmaj7 -> Am7 -> Dm7 -> G7 -> Em7 -> A7 -> Dm9 -> G13
    chords: [
      [48, 55, 59, 64], // Cmaj7
      [45, 52, 55, 60], // Am7
      [50, 57, 60, 65], // Dm7
      [43, 50, 55, 59], // G6
      [40, 52, 55, 59], // Em7
      [45, 52, 55, 61], // A7
      [50, 57, 60, 64], // Dm9
      [43, 50, 55, 59], // G
    ],
    bass: [36, 45, 38, 43, 40, 45, 38, 43],
    // Playful laid-back cat-step pentatonic melody (null = rest)
    melody: [
      76, null, 72, null, 74, 76, 79, null,
      81, null, 79, null, 76, null, 72, null,
      74, null, 72, 69,   72, null, 74, null,
      76, 74,   72, null, 67, null, null, null,
      76, null, 79, null, 81, 79,   76, null,
      74, null, 73, null, 74, 76,   79, null,
      77, null, 76, null, 74, 72,   69, null,
      72, null, 74, null, 72, null, null, null,
    ],
  },
  walk: {
    bpm: 108,
    chords: [
      [55, 59, 62, 66], // Gmaj7
      [52, 55, 59, 62], // Em7
      [48, 55, 59, 64], // Cmaj7
      [50, 57, 60, 66], // D7
    ],
    bass: [43, 40, 36, 38],
    melody: [
      79, null, 83, null, 81, 79,   74, null,
      76, null, 79, null, 76, null, 71, null,
      72, null, 76, 79,   81, null, 79, null,
      78, null, 76, 74,   79, null, null, null,
    ],
  },
  sleep: {
    bpm: 68,
    chords: [
      [48, 55, 60, 64], // C
      [45, 52, 57, 60], // Am
      [41, 48, 53, 57], // F
      [43, 50, 55, 59], // G
    ],
    bass: [36, 45, 41, 43],
    melody: [
      76, null, null, 79, null, null, 72, null,
      76, null, null, 74, null, null, 69, null,
      72, null, null, 77, null, null, 76, null,
      74, null, null, 71, null, null, null, null,
    ],
  },
};

function getBgmCtx() {
  if (bgmMuted) return null;
  if (!audioCtx) {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return null;
    audioCtx = new AudioContext();
  }
  if (!bgmGainNode) {
    bgmGainNode = audioCtx.createGain();
    bgmGainNode.gain.setValueAtTime(bgmMuted ? 0 : 0.28, audioCtx.currentTime);
    bgmGainNode.connect(audioCtx.destination);
  }
  return audioCtx;
}

function scheduleNote(ctx, freq, startTime, dur, type, vol, cutoff = 2200) {
  const osc = ctx.createOscillator();
  const filter = ctx.createBiquadFilter();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, startTime);
  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(cutoff, startTime);
  gain.gain.setValueAtTime(0.0001, startTime);
  gain.gain.linearRampToValueAtTime(vol, startTime + Math.min(0.03, dur * 0.25));
  gain.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);
  osc.connect(filter);
  filter.connect(gain);
  gain.connect(bgmGainNode);
  osc.start(startTime);
  osc.stop(startTime + dur + 0.04);
}

function bgmTick() {
  const ctx = getBgmCtx();
  if (!ctx || ctx.state !== 'running' || bgmMuted) return;
  const track = BGM_TRACKS[bgmMode] || BGM_TRACKS.home;
  const stepDur = 60 / track.bpm / 2; // eighth note duration
  const totalSteps = track.melody.length;

  if (bgmNextTime < ctx.currentTime) {
    bgmNextTime = ctx.currentTime + 0.05;
  }

  while (bgmNextTime < ctx.currentTime + 0.26) {
    const s = bgmStep % totalSteps;
    const bar = Math.floor(s / 8);
    const beatInBar = s % 8;

    // Soft warm chord pad on beat 1 (and gentle bounce on beat 5 in walk mode)
    if (beatInBar === 0) {
      const chord = track.chords[bar % track.chords.length];
      chord.forEach((m) => {
        scheduleNote(ctx, midiToFreq(m), bgmNextTime, stepDur * (bgmMode === 'sleep' ? 7.6 : 6.2), 'sine', bgmMode === 'sleep' ? 0.04 : 0.05, 1100);
      });
      // Soft cozy bass pluck
      const bMidi = track.bass[bar % track.bass.length];
      scheduleNote(ctx, midiToFreq(bMidi), bgmNextTime, stepDur * 3.8, 'triangle', 0.085, 420);
    } else if (bgmMode === 'walk' && beatInBar === 4) {
      const bMidi = track.bass[bar % track.bass.length] + 7;
      scheduleNote(ctx, midiToFreq(bMidi), bgmNextTime, stepDur * 2.4, 'triangle', 0.06, 460);
    } else if (bgmMode === 'home' && beatInBar === 4) {
      const bMidi = track.bass[bar % track.bass.length] + 7;
      scheduleNote(ctx, midiToFreq(bMidi), bgmNextTime, stepDur * 2.2, 'sine', 0.05, 460);
    }

    // Melody voice (warm kalimba/marimba in home/walk, music box in sleep)
    const mNote = track.melody[s];
    if (mNote !== null) {
      const isSleep = bgmMode === 'sleep';
      const freq = midiToFreq(mNote);
      scheduleNote(ctx, freq, bgmNextTime, stepDur * (isSleep ? 3.8 : 2.1), isSleep ? 'sine' : 'triangle', isSleep ? 0.085 : 0.11, isSleep ? 2800 : 1900);
      if (isSleep) {
        scheduleNote(ctx, freq * 2, bgmNextTime, stepDur * 1.9, 'sine', 0.025, 4200);
      }
    }

    bgmNextTime += stepDur;
    bgmStep += 1;
  }
}

export function ensureBgmStarted() {
  const ctx = getBgmCtx();
  if (!ctx) return;
  if (ctx.state === 'suspended') {
    ctx.resume().catch(() => {});
  }
  if (!bgmTimer) {
    bgmNextTime = ctx.currentTime + 0.08;
    bgmTimer = setInterval(bgmTick, 120);
  }
}

let autoplayFallbackAttached = false;
export function attachAutoplayFallback() {
  if (autoplayFallbackAttached) return;
  autoplayFallbackAttached = true;
  const resumeOnGesture = () => {
    if (audioCtx && audioCtx.state === 'suspended') {
      audioCtx.resume().catch(() => {});
    }
    if (!bgmMuted) ensureBgmStarted();
  };
  ['pointerdown', 'touchstart', 'keydown'].forEach((ev) => {
    window.addEventListener(ev, resumeOnGesture, { once: true, passive: true });
  });
}

export function setBgmMode(mode) {
  const next = mode === 'walk' || mode === 'sleep' ? mode : 'home';
  if (bgmMode === next) return;
  bgmMode = next;
  bgmStep = 0;
  if (audioCtx) {
    bgmNextTime = audioCtx.currentTime + 0.08;
  }
}

export function setBgmMuted(m) {
  bgmMuted = m;
  if (bgmGainNode && audioCtx) {
    bgmGainNode.gain.cancelScheduledValues(audioCtx.currentTime);
    bgmGainNode.gain.setTargetAtTime(m ? 0 : 0.28, audioCtx.currentTime, 0.08);
  }
  if (!m) ensureBgmStarted();
}

export function isBgmMuted() {
  return bgmMuted;
}
