// Voice + sound effects + vocal bed: mixing (live and offline) and the edit state.
export const LENGTH = 20, MAX_AT_ONCE = 2;
export const library = {};          // name -> AudioBuffer
export const beds = [];             // names of the vocal-bed buffers in `library`
export const state = { clips: [], bed: { on: true, name: '', volume: 0.25 }, captions: { on: true, style: 'pop' } };
const STORE = 'naas-editor-v1';
let defaults = [];

export const save = () => localStorage.setItem(STORE, JSON.stringify(state));
export const reset = () => { state.clips = structuredClone(defaults); save(); };

export async function load(ctx) {
  const get = async url => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    return r;
  };
  const [list, timeline] = await Promise.all(['assets/sounds.json', 'assets/timeline.json'].map(u => get(u).then(r => r.json())));
  await Promise.all([['voice', 'assets/sfx/voice.wav'], ...list.sounds.map(n => [n, `assets/sfx/${n}.wav`]),
    ...list.beds.map(b => [b.name, `assets/${b.file}`])].map(async ([name, url]) => {
    library[name] = await ctx.decodeAudioData(await (await get(url)).arrayBuffer());
  }));
  beds.push(...list.beds.map(b => b.name));
  defaults = timeline.clips;
  state.clips = structuredClone(defaults);
  try {
    const saved = JSON.parse(localStorage.getItem(STORE));
    if (saved) Object.assign(state, saved);
  } catch { /* unreadable: keep the defaults */ }
  if (!beds.includes(state.bed.name)) state.bed.name = beds[0] || '';
}

export async function addFile(ctx, file) {
  let name = file.name.replace(/\.[^.]+$/, '');
  for (let base = name, n = 2; library[name]; n++) name = `${base} (${n})`;  // never overwrite a loaded sound
  library[name] = await ctx.decodeAudioData(await file.arrayBuffer());
  return name;
}

// Which clips play: by priority, skipping any that would be a third effect at the same moment.
export function audible(clips) {
  const kept = [];
  for (const c of clips.filter(c => !c.muted && library[c.sound]).sort((a, b) => a.priority - b.priority || a.start - b.start)) {
    const points = [c.start, ...kept.map(k => k.start).filter(s => s > c.start && s < c.start + c.length)];
    if (points.every(p => kept.filter(k => k.start <= p && p < k.start + k.length).length < MAX_AT_ONCE)) kept.push(c);
  }
  return kept;
}

// Plays everything from time `from`; returns a function that stops it.
export function start(ctx, from = 0) {
  const t0 = ctx.currentTime, sources = [];
  const out = ctx.createDynamicsCompressor();       // a safety limiter
  out.threshold.value = -2; out.knee.value = 0; out.ratio.value = 20; out.attack.value = 0.002; out.release.value = 0.1;
  out.connect(ctx.destination);
  const play = (name, at, offset, length, volume, loop = false, fadeIn = 0.005, fadeOut = 0.08) => {
    const end = at + length;
    if (!library[name] || end <= from) return;
    const src = ctx.createBufferSource(), gain = ctx.createGain();
    src.buffer = library[name]; src.loop = loop;
    const skip = Math.max(0, from - at), begin = t0 + Math.max(0, at - from), stop = t0 + end - from;
    gain.gain.setValueAtTime(skip ? volume : 0, begin);
    if (!skip) gain.gain.linearRampToValueAtTime(volume, begin + Math.min(fadeIn, length / 2));
    gain.gain.setValueAtTime(volume, Math.max(begin + Math.min(fadeIn, length / 2), stop - fadeOut));
    gain.gain.linearRampToValueAtTime(0, stop);
    src.connect(gain).connect(out);
    const position = offset + skip;
    src.start(begin, loop ? position % src.buffer.duration : position);
    src.stop(stop);
    sources.push(src);
  };
  play('voice', 0, 0, Math.min(LENGTH, library.voice.duration), 1);
  for (const c of audible(state.clips)) play(c.sound, c.start, c.offset, c.length, c.volume);
  if (state.bed.on && state.bed.name) play(state.bed.name, 0, 0, LENGTH, state.bed.volume, true, 0.6, 1.2);
  return () => { for (const s of sources) s.stop(); out.disconnect(); };
}

export async function render() {
  const ctx = new OfflineAudioContext(2, LENGTH * 48000, 48000);
  start(ctx, 0);
  return ctx.startRendering();
}
