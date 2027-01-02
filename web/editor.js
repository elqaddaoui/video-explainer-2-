// The sound timeline: move, trim, replace, mute and set the volume of every effect.
import { LENGTH, library, beds, state, save, reset, audible, addFile } from './sound.js';

const $ = id => document.getElementById(id);
const round = v => Math.round(v * 100) / 100;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const label = n => n.replaceAll('_', ' ');
const effects = () => Object.keys(library).filter(n => n !== 'voice' && !beds.includes(n));
let selected = null, hooks;

const changed = () => { save(); draw(); hooks.changed(); };
const duration = c => library[c.sound]?.duration ?? c.offset + c.length;

export function draw() {
  const playing = new Set(audible(state.clips));
  const lanes = [];
  $('lanes').replaceChildren();
  for (const c of [...state.clips].sort((a, b) => a.start - b.start)) {
    let lane = lanes.findIndex(end => end <= c.start + 1e-6);
    if (lane < 0) { lane = lanes.length; lanes.push(0); }
    lanes[lane] = c.start + c.length;
    const el = document.createElement('div');
    el.className = 'clip' + (c === selected ? ' selected' : '') + (c.muted ? ' muted' : playing.has(c) ? '' : ' skipped');
    el.style.cssText = `left:${c.start / LENGTH * 100}%;width:${c.length / LENGTH * 100}%;top:${lane * 34}px`;
    el.title = `${label(c.sound)} · ${c.start.toFixed(2)} s`;
    el.innerHTML = '<i data-edge="left"></i><span></span><i data-edge="right"></i>';
    el.querySelector('span').textContent = label(c.sound);
    el.onpointerdown = e => drag(e, c);
    $('lanes').append(el);
  }
  $('lanes').style.height = `${Math.max(2, lanes.length) * 34}px`;
  inspector(playing);
}

function drag(e, c) {
  e.preventDefault();
  selected = c;
  const edge = e.target.dataset.edge;
  const scale = LENGTH / $('lanes').clientWidth, x0 = e.clientX, was = { ...c };
  let moved = false;
  const move = ev => {
    const d = (ev.clientX - x0) * scale;
    if (Math.abs(ev.clientX - x0) > 2) moved = true;
    if (!moved) return;
    if (edge === 'left') {
      const cut = clamp(d, -Math.min(was.offset, was.start), was.length - 0.1);
      c.start = round(was.start + cut); c.offset = round(was.offset + cut); c.length = round(was.length - cut);
    } else if (edge === 'right') {
      c.length = round(clamp(was.length + d, 0.1, Math.min(duration(c) - c.offset, LENGTH - c.start)));
    } else c.start = round(clamp(was.start + d, 0, LENGTH - c.length));
    draw();
  };
  const up = () => {
    removeEventListener('pointermove', move);
    removeEventListener('pointerup', up);
    removeEventListener('pointercancel', up);
    if (moved) changed(); else draw();
  };
  addEventListener('pointermove', move);
  addEventListener('pointerup', up);
  addEventListener('pointercancel', up);
}

function inspector(playing) {
  const c = selected;
  $('inspector').hidden = !c;
  $('hint').hidden = !!c;
  if (!c) return;
  const names = effects();
  if (!names.includes(c.sound)) names.push(c.sound);
  $('sound').replaceChildren(...names.map(n => new Option(label(n) + (library[n] ? '' : ' (file not loaded)'), n, false, n === c.sound)));
  $('start').value = c.start.toFixed(2);
  $('length').value = c.length.toFixed(2);
  $('offset').value = c.offset.toFixed(2);
  $('volume').value = c.volume;
  $('volumeText').textContent = `${Math.round(c.volume * 100)}%`;
  $('mute').checked = !!c.muted;
  $('note').textContent = c.muted ? 'Muted.' : playing.has(c) ? '' : 'Not playing: two other effects already play at this moment. Move or mute one of them.';
}

function replace(name) {
  selected.sound = name;
  selected.offset = 0;
  selected.length = round(Math.min(selected.length, library[name]?.duration ?? selected.length, LENGTH - selected.start));
  changed();
}

export function init(h) {
  hooks = h;
  const number = (id, apply) => { $(id).onchange = e => { const v = parseFloat(e.target.value); if (Number.isFinite(v)) apply(selected, v); changed(); }; };
  number('start', (c, v) => { c.start = round(clamp(v, 0, LENGTH - c.length)); });
  number('offset', (c, v) => { c.offset = round(clamp(v, 0, duration(c) - 0.1)); c.length = round(Math.min(c.length, duration(c) - c.offset)); });
  number('length', (c, v) => { c.length = round(clamp(v, 0.1, Math.min(duration(c) - c.offset, LENGTH - c.start))); });
  $('volume').oninput = e => { selected.volume = +e.target.value; $('volumeText').textContent = `${Math.round(selected.volume * 100)}%`; };
  $('volume').onchange = changed;
  $('mute').onchange = e => { selected.muted = e.target.checked; changed(); };
  $('sound').onchange = e => replace(e.target.value);
  $('file').onchange = async e => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    try { replace(await addFile(h.ctx, f)); } catch { alert('This file could not be read as audio.'); }
  };
  $('add').onclick = () => {
    const sound = effects()[0];
    const start = round(clamp(h.time(), 0, LENGTH - 0.5));
    selected = { id: Date.now(), sound, start, offset: 0, length: round(Math.min(library[sound].duration, LENGTH - start)), volume: 0.4, priority: 1 };
    state.clips.push(selected);
    changed();
  };
  $('remove').onclick = () => { state.clips.splice(state.clips.indexOf(selected), 1); selected = null; changed(); };
  $('reset').onclick = () => { if (confirm('Restore the original sound timeline?')) { reset(); selected = null; changed(); } };
  $('zoom').oninput = e => { $('tracks').style.width = `${e.target.value * 100}%`; };
  $('ruler').onclick = e => h.seek(clamp((e.clientX - $('ruler').getBoundingClientRect().left) / $('ruler').clientWidth * LENGTH, 0, LENGTH));
  for (const s of h.shots) {
    const el = document.createElement('b');
    el.style.left = `${s / LENGTH * 100}%`;
    el.textContent = h.shots.indexOf(s) + 1;
    $('ruler').append(el);
  }
  draw();
}
