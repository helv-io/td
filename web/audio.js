const VARIANTS = {
  bolt: 4, hit: 4, click: 4,
  mortar: 3, frost: 3, lance: 3, death: 3, coin: 3, place: 3,
  upgrade: 3, sell: 3, wave: 3, invalid: 3, boom: 3, leak: 2,
};
const LIMITS = { bolt: 4, hit: 5, death: 3, click: 2, coin: 3, mortar: 3, boom: 2 };

let ctx = null;
let master = null;
const buffers = new Map();
const voices = new Map();

export async function unlockAudioBus() {
  if (!ctx) {
    ctx = new AudioContext();
    master = ctx.createGain();
    master.gain.value = 1;
    master.connect(ctx.destination);
  }
  if (ctx.state !== "running") await ctx.resume();
}

export function setSfxGain(value) {
  if (master) master.gain.value = value;
}

async function loadBuffer(name) {
  if (buffers.has(name)) return buffers.get(name);
  const pending = fetch(`/assets/audio/${name}.ogg`)
    .then((res) => {
      if (!res.ok) throw new Error(name);
      return res.arrayBuffer();
    })
    .then((data) => ctx.decodeAudioData(data));
  buffers.set(name, pending);
  try {
    return await pending;
  } catch (err) {
    buffers.delete(name);
    throw err;
  }
}

export async function playSfxBus(name, opts = {}) {
  if (!ctx || !master) return;
  const count = VARIANTS[name] || 0;
  const file = count ? `${name}_${1 + Math.floor(Math.random() * count)}` : name;
  const active = voices.get(name) || 0;
  if (active >= (LIMITS[name] || 4)) return;
  voices.set(name, active + 1);
  let buffer;
  try {
    buffer = await loadBuffer(file);
  } catch {
    try { buffer = await loadBuffer(name); }
    catch {
      voices.set(name, Math.max(0, (voices.get(name) || 1) - 1));
      return;
    }
  }
  const src = ctx.createBufferSource();
  src.buffer = buffer;
  src.playbackRate.value = 0.94 + Math.random() * 0.12;
  const gain = ctx.createGain();
  const jitter = 0.94 + Math.random() * 0.12;
  gain.gain.value = Math.max(0, (opts.volume ?? 0.8) * jitter);
  let node = gain;
  if (opts.pan != null && ctx.createStereoPanner) {
    const panner = ctx.createStereoPanner();
    panner.pan.value = Math.max(-1, Math.min(1, opts.pan));
    gain.connect(panner);
    node = panner;
  }
  src.connect(gain);
  node.connect(master);
  src.onended = () => voices.set(name, Math.max(0, (voices.get(name) || 1) - 1));
  src.start();
}
