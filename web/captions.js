// Word-timed Darija captions in five looks, drawn on a 1080x1920 canvas.
export const STYLES = { pop: 'Bold pop', box: 'Highlight box', karaoke: 'Karaoke', band: 'Dark band', single: 'One word' };
const W = 1080, Y = 1450, GAP = 28;

function outlined(g, word, x, y, fill, line = 20) {
  g.shadowColor = 'rgba(0,0,0,.65)'; g.shadowBlur = 14; g.shadowOffsetY = 8;
  g.lineWidth = line; g.strokeStyle = '#0a0a0e'; g.strokeText(word, x, y);
  g.shadowColor = 'transparent'; g.fillStyle = fill; g.fillText(word, x, y);
}

// cue: [start, end, text, [word start times]]. Returns a key that changes only when the picture does.
export function captionState(cues, t, style) {
  const index = style ? cues.findIndex(c => t >= c[0] && t < c[1]) : -1;
  const c = cues[index];
  const active = c ? Math.max(0, c[3].reduce((a, s, i) => (s <= t + 0.02 ? i : a), 0)) : 0;
  const since = c ? t - (style === 'single' ? c[3][active] : c[0]) : 1;
  const k = Math.min(1, Math.max(0, since + 1 / 24) / 0.16);
  return { c, active, k, key: `${style}:${index}:${active}:${k.toFixed(3)}` };
}

export function drawCaption(g, { c, active, k }, style) {
  g.clearRect(0, 0, W, 1920);
  if (!c) return;
  let words = c[2].split(/\s+/);
  if (style === 'single') { words = [words[active].replace(/[«»]/g, '')]; active = 0; }
  const size = style === 'single' ? 170 : style === 'band' ? 82 : 100;
  g.font = `900 ${size}px Cairo`; g.direction = 'rtl'; g.textAlign = 'right'; g.textBaseline = 'alphabetic'; g.lineJoin = 'round';
  const widths = words.map(w => g.measureText(w).width);
  const total = (a, b) => widths.slice(a, b).reduce((x, y) => x + y + GAP, -GAP);
  let lines = [[0, words.length]];
  if (words.length > 1 && total(0, words.length) > 920) {
    let best = 1, cost = Infinity;
    for (let i = 1; i < words.length; i++) {
      const v = Math.max(total(0, i), total(i, words.length)) - (words[i].startsWith('«') ? 260 : 0);
      if (v < cost) { cost = v; best = i; }
    }
    lines = [[0, best], [best, words.length]];
  }
  const row = size * 1.4;
  const grow = k < 1 ? 0.82 + 0.18 * (1 - (1 - k) ** 2) + 0.24 * (1 - k) * k : 1;
  g.save();
  g.translate(W / 2, Y); g.scale(grow, grow);
  if (style === 'band') {
    const wide = Math.max(...lines.map(([a, b]) => total(a, b))) + 90, high = lines.length * row + 40;
    g.fillStyle = 'rgba(8,10,16,.72)'; g.beginPath(); g.roundRect(-wide / 2, -high / 2, wide, high, 44); g.fill();
  }
  lines.forEach(([a, b], n) => {
    let x = total(a, b) / 2;
    const y = (n - (lines.length - 1) / 2) * row + size * 0.35;
    for (let i = a; i < b; i++) {
      const on = i === active;
      if (style === 'box') {
        if (on) {
          g.fillStyle = '#ffde28'; g.beginPath(); g.roundRect(x - widths[i] - 14, y - size * 0.95, widths[i] + 28, size * 1.35, 26); g.fill();
          g.fillStyle = '#101018'; g.fillText(words[i], x, y);
        } else outlined(g, words[i], x, y, '#fff');
      } else if (style === 'karaoke') {
        g.globalAlpha = i > active ? 0.45 : 1;
        outlined(g, words[i], x, y, on ? '#35e0ff' : '#fff', 14);
        g.globalAlpha = 1;
      } else if (style === 'band') {
        g.fillStyle = on ? '#6dffa8' : '#fff'; g.fillText(words[i], x, y);
      } else if (style === 'single') {
        outlined(g, words[i], x, y, '#ffde28', 28);
      } else outlined(g, words[i], x, y, on ? '#ffde28' : '#fff');
      x -= widths[i] + GAP;
    }
  });
  g.restore();
}
