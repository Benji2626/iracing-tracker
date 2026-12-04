// Baron Lap Lab charts: smooth SVG line and bar charts with a hover guide and tooltip.
// Pages call lineChart() / barChart() to get a placeholder; mountCharts() then draws each one at the real size of
// its box (and again whenever that size changes, e.g. when the window is resized or a folded box opens).
(function () {
  "use strict";
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const r1 = v => Math.round(v * 10) / 10;
  const FONT = '500 11px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif';
  const ctx = document.createElement("canvas").getContext("2d");
  const textW = s => { ctx.font = FONT; return ctx.measureText(String(s)).width; };
  const specs = new Map();
  let seq = 0, tip = null;
  const ro = new ResizeObserver(entries => entries.forEach(e => draw(e.target)));

  // ---------------------------------------------------------------- public
  function place(spec) {
    const id = "c" + (++seq);
    specs.set(id, spec);
    if (specs.size > 300) specs.delete(specs.keys().next().value);   // pages that were never shown
    const legend = spec.series.length > 1 || spec.opt.legend;
    return `<div class="chart" data-chart="${id}" style="height:${(spec.opt.height || 220) + (legend ? 28 : 0)}px"></div>`;
  }
  const hasData = series => series.some(s => s.values.some(v => v != null));
  const none = '<div class="chart-empty">No data yet.</div>';

  // labels: x-axis labels; series: [{name, color, values, dashed?, colors?, pointColors?, dots?}]
  // opt: {fmt (tooltip values), axis (y-axis labels), title(i), note(i), height, stacked, max, legend, area}
  window.lineChart = (labels, series, opt = {}) => hasData(series) ? place({ type: "line", labels, series, opt }) : none;
  window.barChart = (labels, series, opt = {}) =>
    labels.length && hasData(series) ? place({ type: "bar", labels, series, opt }) : none;

  window.mountCharts = (root, animate = true) => root.querySelectorAll(".chart[data-chart]").forEach(el => {
    if (el._spec) return;
    el._spec = specs.get(el.dataset.chart);
    specs.delete(el.dataset.chart);
    if (!el._spec) return;
    el._anim = animate;
    ro.observe(el);           // draws as soon as the box has a size
  });
  window.unmountCharts = root => {
    root.querySelectorAll(".chart[data-chart]").forEach(el => ro.unobserve(el));
    hideTip();
  };

  // ---------------------------------------------------------------- drawing
  function draw(el) {
    const spec = el._spec, W = Math.floor(el.clientWidth);
    if (!spec || W < 80 || W === el._w) return;
    el._w = W;
    const H = spec.opt.height || 220;
    const c = spec.type === "line" ? line(spec, W, H) : bar(spec, W, H);
    el.innerHTML = c.svg + legend(spec);
    const svg = el.firstElementChild;
    if (el._anim) { el._anim = false; animateIn(svg); }
    hover(svg, c);
  }

  function niceTicks(min, max, count) {
    if (!(max > min)) { min -= 1; max += 1; }
    const span = max - min, mag = Math.pow(10, Math.floor(Math.log10(span / count)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= count) || 10 * mag;
    const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, out = [];
    for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(6));
    return out;
  }

  function padding(ticks, axis, opt) {
    const w = Math.max(14, ...ticks.map(t => textW(axis(t))));
    return { l: Math.ceil(w) + 16, r: 14, t: 10, b: opt.compact ? 24 : 28 };
  }

  function yAxis(ticks, axis, y, W, P) {
    return ticks.map((t, i) => {
      const yy = r1(y(t));
      return `<line class="${i === 0 ? "base" : "gl"}" x1="${P.l}" x2="${W - P.r}" y1="${yy}" y2="${yy}"/>` +
        `<text x="${P.l - 10}" y="${r1(yy + 3.5)}" text-anchor="end">${esc(axis(t))}</text>`;
    }).join("");
  }

  function xAxis(labels, x, W, H, P) {
    const n = labels.length, widths = labels.map(l => textW(l));
    const step = Math.max(1, Math.ceil((Math.max(...widths) + 16) * n / (W - P.l - P.r)));
    let out = "", prev = null;
    for (let i = 0; i < n; i += step) {
      if (labels[i] === prev) continue;       // e.g. several points on the same day: label the day once
      prev = labels[i];
      const xx = x(i), half = widths[i] / 2;
      const anchor = xx - half < 2 ? "start" : xx + half > W - 2 ? "end" : "middle";
      out += `<text x="${r1(anchor === "start" ? Math.max(xx - 6, 0) : xx)}" y="${H - 8}" text-anchor="${anchor}">${esc(labels[i])}</text>`;
    }
    return out;
  }

  function wrap(W, H, P, defs, content) {
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><defs>${defs}</defs>${content}<g class="hov"></g>` +
      `<rect class="hit" x="${P.l}" y="0" width="${W - P.l - P.r}" height="${H - P.b}" fill="transparent"/></svg>`;
  }

  function legend(spec) {
    if (!(spec.series.length > 1 || spec.opt.legend)) return "";
    return `<div class="legend">${spec.series.map(s =>
      `<span><i class="${spec.type === "bar" ? "sq" : s.dashed ? "dash" : ""}" style="--c:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>`;
  }

  // ---------------------------------------------------------------- line chart
  function line(spec, W, H) {
    const { labels, series, opt } = spec, fmt = opt.fmt || (v => v), axis = opt.axis || fmt;
    const vals = series.flatMap(s => s.values).filter(v => v != null);
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo) * 0.15 || Math.max(Math.abs(hi) * 0.01, 1);
    const ticks = niceTicks(lo - pad, hi + pad, H < 150 ? 3 : 4);
    const P = padding(ticks, axis, opt);
    const n = labels.length, plotW = W - P.l - P.r, plotH = H - P.t - P.b;
    const x = i => n === 1 ? P.l + plotW / 2 : P.l + 8 + (plotW - 16) * i / (n - 1);
    const y0 = ticks[0], y1 = ticks[ticks.length - 1];
    const y = v => P.t + plotH * (1 - (v - y0) / (y1 - y0 || 1));
    let defs = "", body = "";
    series.forEach((s, k) => {
      const segs = segments(s.values.map((v, i) => v == null ? null : [x(i), y(v)]));
      if (s.area ?? (k === 0 && !s.dashed && opt.area !== false)) {
        const id = "cg" + (++seq);
        defs += `<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${s.color}" stop-opacity=".28"/>` +
          `<stop offset="1" stop-color="${s.color}" stop-opacity="0"/></linearGradient>`;
        const base = H - P.b;
        body += `<path class="area" fill="url(#${id})" d="${segs.filter(g => g.length > 1).map(g =>
          curve(g) + `L${r1(g[g.length - 1][0])},${base}L${r1(g[0][0])},${base}Z`).join("")}"/>`;
      }
      body += `<path class="ln${s.dashed ? " dashed" : ""}" stroke="${s.color}" d="${segs.map(curve).join("")}"/>`;
      const all = s.dots !== false && n <= 40;
      s.values.forEach((v, i) => {
        const special = s.pointColors && s.pointColors[i];
        if (v == null || (!all && !special)) return;
        body += `<circle class="dot" cx="${r1(x(i))}" cy="${r1(y(v))}" r="${special ? 4 : 3}" fill="${special || s.color}"/>`;
      });
    });
    const index = mx => n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((mx - P.l - 8) / ((plotW - 16) / (n - 1)))));
    const marker = i => `<line class="guide" x1="${r1(x(i))}" x2="${r1(x(i))}" y1="${P.t}" y2="${H - P.b}"/>` +
      series.map(s => s.values[i] == null ? "" : `<circle class="hdot" cx="${r1(x(i))}" cy="${r1(y(s.values[i]))}" r="5" ` +
        `fill="${(s.pointColors && s.pointColors[i]) || s.color}"/>`).join("");
    return { svg: wrap(W, H, P, defs, yAxis(ticks, axis, y, W, P) + xAxis(labels, x, W, H, P) + body), index, marker,
      tip: i => tipHtml(spec, i) };
  }

  function segments(pts) {
    const out = [];
    let cur = [];
    pts.forEach(p => { if (p) cur.push(p); else if (cur.length) { out.push(cur); cur = []; } });
    if (cur.length) out.push(cur);
    return out;
  }

  // a smooth curve through the points that never overshoots them (monotone cubic, Fritsch–Carlson)
  function curve(p) {
    const n = p.length, pt = q => `${r1(q[0])},${r1(q[1])}`;
    if (n < 3) return `M${pt(p[0])}` + (n === 2 ? `L${pt(p[1])}` : "");
    const dx = [], m = [];
    for (let i = 0; i < n - 1; i++) { dx[i] = p[i + 1][0] - p[i][0]; m[i] = (p[i + 1][1] - p[i][1]) / dx[i]; }
    const t = [m[0]];
    for (let i = 1; i < n - 1; i++) t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2;
    t[n - 1] = m[n - 2];
    for (let i = 0; i < n - 1; i++) {
      if (m[i] === 0) { t[i] = t[i + 1] = 0; continue; }
      const a = t[i] / m[i], b = t[i + 1] / m[i], s = a * a + b * b;
      if (s > 9) { const k = 3 / Math.sqrt(s); t[i] = k * a * m[i]; t[i + 1] = k * b * m[i]; }
    }
    let d = `M${pt(p[0])}`;
    for (let i = 0; i < n - 1; i++) {
      const h = dx[i] / 3;
      d += `C${r1(p[i][0] + h)},${r1(p[i][1] + h * t[i])} ${r1(p[i + 1][0] - h)},${r1(p[i + 1][1] - h * t[i + 1])} ${pt(p[i + 1])}`;
    }
    return d;
  }

  // ---------------------------------------------------------------- bar chart
  function bar(spec, W, H) {
    const { labels, series, opt } = spec, fmt = opt.fmt || (v => v), axis = opt.axis || fmt;
    const n = labels.length;
    const tops = labels.map((_, i) => opt.stacked
      ? series.reduce((a, s) => a + (s.values[i] || 0), 0)
      : Math.max(0, ...series.map(s => s.values[i] || 0)));
    const ticks = niceTicks(0, opt.max != null ? opt.max : (Math.max(...tops) * 1.08 || 1), H < 150 ? 3 : 4);
    const P = padding(ticks, axis, opt);
    const plotW = W - P.l - P.r, plotH = H - P.t - P.b, slot = plotW / n;
    const cx = i => P.l + slot * (i + 0.5);
    const top = ticks[ticks.length - 1];
    const y = v => P.t + plotH * (1 - v / (top || 1));
    const bw = Math.max(6, Math.min(46, slot * 0.6));
    const grads = {};
    let defs = "", body = "";
    const grad = c => {
      if (!grads[c]) {
        grads[c] = "cg" + (++seq);
        defs += `<linearGradient id="${grads[c]}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c}"/>` +
          `<stop offset="1" stop-color="${c}" stop-opacity=".5"/></linearGradient>`;
      }
      return grads[c];
    };
    labels.forEach((_, i) => {
      let base = 0;
      const drawn = series.map((s, k) => (s.values[i] || 0) > 0 ? k : -1).filter(k => k >= 0);
      series.forEach((s, k) => {
        const v = s.values[i];
        if (!(v > 0)) return;
        const w = opt.stacked ? bw : bw / series.length;
        const x0 = opt.stacked ? cx(i) - bw / 2 : cx(i) - bw / 2 + w * k;
        const yt = y(base + v), yb = y(base);
        const radius = !opt.stacked || k === drawn[drawn.length - 1] ? 4 : 0;
        body += `<path class="bar" fill="url(#${grad((s.colors && s.colors[i]) || s.color)})" ` +
          `style="animation-delay:${Math.min(i * 30, 600)}ms" d="${barPath(x0 + 1, yt, w - 2, yb - yt, radius)}"/>`;
        if (opt.stacked) base += v;
      });
    });
    const index = mx => { const i = Math.floor((mx - P.l) / slot); return i >= 0 && i < n ? i : null; };
    const marker = i => `<rect class="band" x="${r1(P.l + slot * i + 2)}" y="${P.t}" width="${r1(Math.max(slot - 4, 2))}" ` +
      `height="${r1(plotH)}" rx="6"/>`;
    return { svg: wrap(W, H, P, defs, yAxis(ticks, axis, y, W, P) + xAxis(labels, cx, W, H, P) + body), index, marker,
      tip: i => tipHtml(spec, i) };
  }

  function barPath(x, y, w, h, r) {
    if (h <= 0 || w <= 0) return "";
    r = Math.min(r, w / 2, h);
    return `M${r1(x)},${r1(y + h)}V${r1(y + r)}Q${r1(x)},${r1(y)} ${r1(x + r)},${r1(y)}H${r1(x + w - r)}` +
      `Q${r1(x + w)},${r1(y)} ${r1(x + w)},${r1(y + r)}V${r1(y + h)}Z`;
  }

  // ---------------------------------------------------------------- hover + animation
  function tipHtml(spec, i) {
    const { labels, series, opt } = spec, fmt = opt.fmt || (v => v);
    const rows = series.filter(s => s.values[i] != null).map(s =>
      `<div class="row"><i class="sw" style="background:${(s.colors && s.colors[i]) || (s.pointColors && s.pointColors[i]) || s.color}"></i>` +
      `${esc(s.name)}<b>${esc(fmt(s.values[i]))}</b></div>`).join("");
    const note = opt.note ? opt.note(i) : "";
    return `<div class="tt">${esc(opt.title ? opt.title(i) : labels[i])}</div>${rows}${note ? `<div class="note">${note}</div>` : ""}`;
  }

  function hover(svg, c) {
    const hit = svg.querySelector(".hit"), hov = svg.querySelector(".hov");
    let cur = null;
    const leave = () => { cur = null; hov.innerHTML = ""; hideTip(); };
    hit.addEventListener("mousemove", ev => {
      const i = c.index(ev.clientX - svg.getBoundingClientRect().left);
      if (i == null) return leave();
      if (i !== cur) { cur = i; hov.innerHTML = c.marker(i); showTip(c.tip(i)); }
      moveTip(ev.clientX, ev.clientY);
    });
    hit.addEventListener("mouseleave", leave);
  }

  function showTip(html) {
    if (!tip) { tip = document.createElement("div"); tip.className = "chart-tip"; document.body.appendChild(tip); }
    tip.innerHTML = html;
    tip.classList.add("show");
  }
  function moveTip(cx, cy) {
    const w = tip.offsetWidth, h = tip.offsetHeight;
    let x = cx + 16, y = cy - h - 14;
    if (x + w > window.innerWidth - 8) x = cx - w - 16;
    if (y < 8) y = cy + 18;
    tip.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  }
  function hideTip() { if (tip) tip.classList.remove("show"); }

  function animateIn(svg) {
    svg.classList.add("in");
    svg.querySelectorAll(".ln:not(.dashed)").forEach(p => {
      const len = p.getTotalLength();
      if (!len) return;
      p.style.strokeDasharray = `${len} ${len}`;
      p.style.strokeDashoffset = len;
      p.getBoundingClientRect();
      p.style.transition = "stroke-dashoffset 1s cubic-bezier(.3, .7, .2, 1)";
      p.style.strokeDashoffset = "0";
      setTimeout(() => { p.style.strokeDasharray = p.style.strokeDashoffset = p.style.transition = ""; }, 1100);
    });
  }
})();
