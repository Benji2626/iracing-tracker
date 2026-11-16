// Small SVG charts: lineChart and barChart. Hovering a point or bar shows its value.
(function () {
  const W = 640, H = 240, PAD = { l: 52, r: 14, t: 14, b: 34 };
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function niceTicks(min, max, count = 5) {
    if (min === max) { min -= 1; max += 1; }
    const span = max - min, raw = span / count, mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= count) || 10 * mag;
    const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, out = [];
    for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(6));
    return out;
  }

  function frame(ticks, fmt, labels, xAt) {
    const y0 = ticks[0], y1 = ticks[ticks.length - 1];
    const yAt = v => PAD.t + (H - PAD.t - PAD.b) * (1 - (v - y0) / (y1 - y0 || 1));
    let g = '<g class="grid">';
    for (const t of ticks) g += `<line x1="${PAD.l}" x2="${W - PAD.r}" y1="${yAt(t)}" y2="${yAt(t)}"/>` +
      `<text x="${PAD.l - 8}" y="${yAt(t) + 4}" text-anchor="end">${esc(fmt(t))}</text>`;
    g += "</g>";
    const every = Math.max(1, Math.ceil(labels.length / 10));
    labels.forEach((l, i) => {
      if (i % every === 0 || i === labels.length - 1)
        g += `<text x="${xAt(i)}" y="${H - PAD.b + 18}" text-anchor="middle">${esc(l)}</text>`;
    });
    return { g, yAt };
  }

  function legend(series) {
    if (series.length < 2) return "";
    return '<div class="legend">' + series.map(s =>
      `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("") + "</div>";
  }

  // series: [{name, color, values: [number|null], dashed}], labels: [string]
  window.lineChart = function (labels, series, opt = {}) {
    const fmt = opt.fmt || (v => v), all = series.flatMap(s => s.values).filter(v => v != null);
    if (!all.length) return '<div class="muted">No data yet.</div>';
    const pad = (Math.max(...all) - Math.min(...all)) * 0.08 || 1;
    const ticks = niceTicks(Math.min(...all) - pad, Math.max(...all) + pad);
    const n = labels.length;
    const xAt = i => n === 1 ? (PAD.l + W - PAD.r) / 2 : PAD.l + 10 + (W - PAD.l - PAD.r - 20) * i / (n - 1);
    const { g, yAt } = frame(ticks, fmt, labels, xAt);
    let body = "";
    for (const s of series) {
      let d = "", pen = false;
      s.values.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        d += `${pen ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(v).toFixed(1)}`; pen = true;
      });
      body += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2.2}"` +
        (s.dashed ? ' stroke-dasharray="6 5"' : "") + ' stroke-linejoin="round" stroke-linecap="round"/>';
      if (s.dots !== false && n <= 80) s.values.forEach((v, i) => {
        if (v == null) return;
        const c = (s.pointColors && s.pointColors[i]) || s.color;
        body += `<circle cx="${xAt(i)}" cy="${yAt(v)}" r="3.4" fill="${c}"><title>${esc(labels[i])}: ${esc(fmt(v))}</title></circle>`;
      });
    }
    return `<div class="chart"><svg viewBox="0 0 ${W} ${H}">${g}${body}</svg>${legend(series)}</div>`;
  };

  // series: [{name, color, values}] — stacked when opt.stacked, otherwise side by side
  window.barChart = function (labels, series, opt = {}) {
    const fmt = opt.fmt || (v => v), n = labels.length;
    if (!n) return '<div class="muted">No data yet.</div>';
    const tops = labels.map((_, i) => opt.stacked
      ? series.reduce((a, s) => a + (s.values[i] || 0), 0)
      : Math.max(...series.map(s => s.values[i] || 0)));
    const ticks = niceTicks(0, opt.max != null ? opt.max : Math.max(...tops, 0) * 1.08 || 1);
    const slot = (W - PAD.l - PAD.r) / n, xAt = i => PAD.l + slot * (i + 0.5);
    const { g, yAt } = frame(ticks, fmt, labels, xAt);
    const bw = Math.min(56, slot * 0.66);
    let body = "";
    labels.forEach((l, i) => {
      let base = 0;
      series.forEach((s, k) => {
        const v = s.values[i]; if (v == null) return;
        const w = opt.stacked ? bw : bw / series.length;
        const x = opt.stacked ? xAt(i) - bw / 2 : xAt(i) - bw / 2 + w * k;
        const y = yAt(base + v), h = yAt(base) - y;
        const c = (s.colors && s.colors[i]) || s.color;
        body += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${Math.max(1, w - 2).toFixed(1)}" height="${Math.max(0, h).toFixed(1)}" rx="3" fill="${c}">` +
          `<title>${esc(l)} · ${esc(s.name)}: ${esc(fmt(v))}</title></rect>`;
        if (opt.stacked) base += v;
      });
    });
    return `<div class="chart"><svg viewBox="0 0 ${W} ${H}">${g}${body}</svg>${legend(series)}</div>`;
  };
})();
