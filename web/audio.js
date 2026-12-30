const VARIANTS = {
  bolt: 4, hit: 4, click: 4,
  mortar: 3, frost: 3, lance: 3, death: 3, coin: 3, place: 3,
  upgrade: 3, sell: 3, wave: 3, invalid: 3, boom: 3, leak: 2,
};
const ACE = {
  click: "ui_pluck",
  invalid: "ui_stab",
  wave: "wave_horn",
  upgrade: "upgrade_sparkle",
  frost: "frost_chime",
  mortar: "boom",
  boom: "boom",
  death: "coin_jingle",
  hit: "cymbal_hit",
  leak: "rumble",
  place: "war_drum",
  sell: "coin_jingle",
  win: "banner_fanfare",
  lose: "monster_growl",
};
const ACE_COUNT = { cymbal_hit: 2 };
const LIMITS = { bolt: 4, hit: 5, death: 3, click: 2, coin: 3, mortar: 3, boom: 2 };

let ctx = null;
let sfxGain = null;
let musicGain = null;
const buffers = new Map();
const voices = new Map();
let musicName = "";
let musicNode = null;
let musicVol = 0.55;

export function audioExt() {
  const probe = document.createElement("audio");
  const ogg = probe.canPlayType('audio/ogg; codecs="opus"');
  const apple = /iP(hone|ad|od)|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
  const safari = /^((?!chrome|android|crios|fxios).)*safari/i.test(navigator.userAgent);
  if (!ogg || apple || safari) return "m4a";
  return "ogg";
}

export async function unlockAudioBus() {
  if (!ctx) {
    ctx = new AudioContext();
    sfxGain = ctx.createGain();
    musicGain = ctx.createGain();
    sfxGain.connect(ctx.destination);
    musicGain.connect(ctx.destination);
  }
  if (ctx.state !== "running") await ctx.resume();
}

export function setSfxGain(value) {
  if (sfxGain) sfxGain.gain.value = value;
}

export function setMusicGain(value) {
  musicVol = value;
  if (musicGain) musicGain.gain.setTargetAtTime(value, ctx.currentTime, 0.05);
}

async function loadBuffer(url) {
  if (buffers.has(url)) return buffers.get(url);
  const pending = fetch(url)
    .then((res) => {
      if (!res.ok) throw new Error(url);
      return res.arrayBuffer();
    })
    .then((data) => ctx.decodeAudioData(data.slice(0)));
  buffers.set(url, pending);
  try {
    return await pending;
  } catch (err) {
    buffers.delete(url);
    throw err;
  }
}

async function loadNamed(folder, name) {
  const ext = audioExt();
  try {
    return await loadBuffer(`/assets/audio/${folder}${name}.${ext}`);
  } catch {
    const other = ext === "ogg" ? "m4a" : "ogg";
    return loadBuffer(`/assets/audio/${folder}${name}.${other}`);
  }
}

function playBuffer(buffer, volume, pan, rate) {
  const src = ctx.createBufferSource();
  src.buffer = buffer;
  src.playbackRate.value = rate;
  const gain = ctx.createGain();
  gain.gain.value = Math.max(0, volume);
  let node = gain;
  if (pan != null && ctx.createStereoPanner) {
    const panner = ctx.createStereoPanner();
    panner.pan.value = Math.max(-1, Math.min(1, pan));
    gain.connect(panner);
    node = panner;
  }
  src.connect(gain);
  node.connect(sfxGain);
  src.start();
}

export async function playSfxBus(name, opts = {}) {
  if (!ctx || !sfxGain) return;
  const count = VARIANTS[name] || 0;
  const file = count ? `${name}_${1 + Math.floor(Math.random() * count)}` : name;
  const active = voices.get(name) || 0;
  if (active >= (LIMITS[name] || 4)) return;
  voices.set(name, active + 1);
  const rate = 0.94 + Math.random() * 0.12;
  const jitter = 0.94 + Math.random() * 0.12;
  const volume = (opts.volume ?? 0.8) * jitter;
  try {
    const buffer = await loadNamed("", file).catch(() => loadNamed("", name));
    playBuffer(buffer, volume, opts.pan, rate);
  } catch { /* keep the ACE layer even if the synth clip is missing */ }
  const ace = ACE[name];
  if (ace) {
    const n = ACE_COUNT[ace] || 4;
    const aceName = `${ace}_${1 + Math.floor(Math.random() * n)}`;
    try {
      const buffer = await loadNamed("sfx/", aceName);
      playBuffer(buffer, volume * 0.85, opts.pan, 0.96 + Math.random() * 0.08);
    } catch { /* the base clip already played */ }
  }
  voices.set(name, Math.max(0, (voices.get(name) || 1) - 1));
}

export async function playMusicTrack(name) {
  if (!ctx || !musicGain || musicName === name) return;
  musicName = name;
  const buffer = await loadNamed("music/", name);
  if (musicName !== name) return;
  const next = ctx.createBufferSource();
  next.buffer = buffer;
  next.loop = true;
  const gain = ctx.createGain();
  gain.gain.value = 0;
  next.connect(gain);
  gain.connect(musicGain);
  next.start();
  const now = ctx.currentTime;
  gain.gain.linearRampToValueAtTime(1, now + 1.2);
  const prev = musicNode;
  musicNode = { src: next, gain };
  if (prev) {
    prev.gain.gain.cancelScheduledValues(now);
    prev.gain.gain.setValueAtTime(prev.gain.gain.value, now);
    prev.gain.gain.linearRampToValueAtTime(0, now + 1.2);
    setTimeout(() => { try { prev.src.stop(); } catch { /* already stopped */ } }, 1400);
  }
  musicGain.gain.setTargetAtTime(musicVol, now, 0.05);
}

export async function playStinger(name) {
  if (!ctx || !musicGain) return;
  const buffer = await loadNamed("music/", name);
  const src = ctx.createBufferSource();
  src.buffer = buffer;
  const gain = ctx.createGain();
  gain.gain.value = 1;
  src.connect(gain);
  gain.connect(musicGain);
  if (musicNode) musicNode.gain.gain.setTargetAtTime(0.25, ctx.currentTime, 0.08);
  src.start();
  src.onended = () => {
    if (musicNode) musicNode.gain.gain.setTargetAtTime(1, ctx.currentTime, 0.2);
  };
}
