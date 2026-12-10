// Baron Lap Lab: the app window. Pages are drawn from data the tracker sends (see tracker/views.py);
// charts come from charts.js.
"use strict";
const TOKEN = new URLSearchParams(location.search).get("t") || "";
const $ = (s, root = document) => root.querySelector(s);
const main = $("#main");
const COLORS = { "Sports Car": "#4c8dff", "Formula": "#ff5a64", "Oval": "#2dd4bf", "Dirt Road": "#ff9533", "Dirt Oval": "#e3b341" };
const OTHER = ["#2dd4bf", "#ff9533", "#a78bfa", "#94a3b8"];
const C = { purple: "#b57bff", green: "#3ddc84", dim: "#5a6475", orange: "#ff9533", orangeDim: "#a8672f",
  yellow: "#f7c548", slate: "#64748b", teal: "#2dd4bf", red: "#ff5a64" };

// ------------------------------------------------------------------ icons
const ICON = {
  chev: '<path d="m6 9 6 6 6-6"/>',
  arrow: '<path d="M5 12h14m-5-5 5 5-5 5"/>',
  target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r=".8"/>',
  star: '<path d="m12 3.5 2.6 5.3 5.9.9-4.25 4.1 1 5.8L12 16.9l-5.25 2.7 1-5.8L3.5 9.7l5.9-.9Z"/>',
  bolt: '<path d="M13 3 5 13.5h6L10 21l8-10.5h-6Z"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  alert: '<path d="M12 4 2.8 19.5h18.4Z"/><path d="M12 10v4.5M12 17.2v.1"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.1"/>',
  clock: '<circle cx="12" cy="13.5" r="7.5"/><path d="M12 13.5v-4M9.5 2.5h5"/>',
  wheel: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.5"/><path d="m3.6 10.6 6 .9M14.4 11.5l6-.9M12 14.5v6"/>',
  flag: '<path d="M5 21V4.5"/><path d="M5 4.5c4-2 7 2 11 0v8c-4 2-7-2-11 0"/>',
  grid: '<rect x="3.5" y="3.5" width="7" height="9" rx="2"/><rect x="13.5" y="3.5" width="7" height="5" rx="2"/><rect x="13.5" y="11.5" width="7" height="9" rx="2"/><rect x="3.5" y="15.5" width="7" height="5" rx="2"/>',
  plug: '<path d="M9 3.5v4M15 3.5v4M6.5 7.5h11V11a5.5 5.5 0 0 1-11 0Z"/><path d="M12 16.5v4"/>',
  road: '<path d="M7.5 18.5H16a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h8.5"/><circle cx="5.5" cy="18.5" r="2"/><circle cx="18.5" cy="4.5" r="2"/>',
  power: '<path d="M12 3.5V11"/><path d="M6.7 6.9a7.5 7.5 0 1 0 10.6 0"/>',
};
const ico = (name, cls = "") => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICON[name] || ""}</svg>`;

// ------------------------------------------------------------------ formatting
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const enc = encodeURIComponent;
function lt(sec) {               // lap time 1:23.456
  if (sec == null) return "—";
  const ms = Math.round(sec * 1000), m = Math.floor(ms / 60000);
  return `${m}:${((ms - m * 60000) / 1000).toFixed(3).padStart(6, "0")}`;
}
function ltAxis(sec) {           // shorter lap time for chart axes: 1:23.4
  const ds = Math.round(sec * 10), m = Math.floor(ds / 600);
  return `${m}:${((ds - m * 600) / 10).toFixed(1).padStart(4, "0")}`;
}
const sec3 = v => v == null ? "—" : v.toFixed(3);
const signed = (v, d = 3) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "±") + Math.abs(v).toFixed(d);
const pct = v => v == null ? "—" : Math.round(v * 100) + "%";
const int = v => v == null ? "—" : Math.round(v).toLocaleString();
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const dshort = iso => { if (!iso) return "—"; const [, m, d] = iso.slice(0, 10).split("-"); return `${MONTHS[+m - 1]} ${+d}`; };
const dlong = iso => { if (!iso) return "—"; const [y, m, d] = iso.slice(0, 10).split("-"); return `${MONTHS[+m - 1]} ${+d}, ${y}`; };
const CAT_CLASS = { "Sports Car": "sc", "Formula": "f", "Oval": "ov", "Dirt Road": "dr", "Dirt Oval": "do" };
const catClass = c => CAT_CLASS[c] || "o";
const acc = c => "acc-" + catClass(c);
const catColor = (c, i = 0) => COLORS[c] || OTHER[i % OTHER.length];
const catPill = c => `<span class="cat ${acc(c)}">${esc(c)}</span>`;
const catDot = c => `<span class="cdot ${acc(c)}" title="${esc(c)}"></span>`;
const lic = (l, sr) => l ? `<span class="lic lic-${esc(l)}"><span class="lic-l">${esc(l)}</span>` +
  `${sr != null ? `<span class="lic-sr">${sr.toFixed(2)}</span>` : ""}</span>` : "—";
const finTxt = r => r.finished ? "P" + r.finished : r.outcome === "DNF" ? "DNF" : "—";
const tm = (v, cls = "") => `<span class="t ${cls}">${lt(v)}</span>`;
const tone = v => v == null ? "" : v > 0 ? "good" : v < 0 ? "bad" : "";

// ------------------------------------------------------------------ building blocks
function header({ title, sub = "", crumbs = null, eyebrow = "", actions = "" }) {
  const cr = crumbs ? `<nav class="crumbs">${crumbs.map(([t, h]) => `<a href="${h}">${esc(t)}</a>`).join("<span>/</span>")}</nav>` : "";
  return `<header class="page-hd"><div class="page-hd-main">${cr}${eyebrow ? `<div class="eyebrow">${eyebrow}</div>` : ""}
    <h1>${title}</h1>${sub ? `<p class="sub">${sub}</p>` : ""}</div>${actions ? `<div class="page-actions">${actions}</div>` : ""}</header>`;
}
const tile = (k, v, s = "", cls = "") =>
  `<div class="tile ${cls}"><div class="k">${k}</div><div class="v">${v}</div>${s ? `<div class="s">${s}</div>` : ""}</div>`;
const secHd = (title, right = "") => `<div class="sec-hd"><h2>${title}</h2>${right}</div>`;
const panel = (title, body, note = "") => `<section class="panel"><div class="panel-hd"><h3>${title}</h3>` +
  `${note ? `<span class="panel-note">${note}</span>` : ""}</div>${body}</section>`;
const empty = (title, text = "", icon = "flag") => `<div class="empty">${ico(icon, "big")}<div class="empty-title">${title}</div>` +
  `${text ? `<div class="empty-text">${text}</div>` : ""}</div>`;
const chartNote = text => `<div class="chart-empty">${text}</div>`;
const focusBox = f => f ? `<div class="focus">${ico("target")}<div>Work on <b>Sector ${f.sector}</b>: on average you lose ` +
  `<b>${sec3(f.loss)} s</b> there compared with your best sector.</div></div>` : "";
const KEY = `<div class="key"><span><i class="sw rec"></i>Current record</span><span><i class="sw fast"></i>Fastest lap of the session</span>
  <span><i class="sw inv"></i>Invalid (hover for why)</span></div>`;
const ESTIMATE_NOTE = '<p class="muted small" style="margin-top:12px">* estimate, replaced with the real number at your next official session.</p>';
const FOLD_BUTTONS = '<button class="btn ghost sm" data-fold-all="1">Collapse all</button><button class="btn ghost sm" data-fold-all="0">Expand all</button>';
const skeleton = () => `<div class="page"><div class="skel skel-title"></div><div class="skel skel-sub"></div>
  <div class="tiles">${'<div class="skel skel-tile"></div>'.repeat(5)}</div><div class="skel skel-block"></div></div>`;
function setHTML(el, html) { if (el && el._html !== html) { el.innerHTML = html; el._html = html; } }
function setText(el, text) { if (el && el.textContent !== text) el.textContent = text; }

// ------------------------------------------------------------------ data
async function api(name, params = {}, method = "GET") {
  const q = new URLSearchParams(params).toString();
  const r = await fetch(`/api/${name}${q ? "?" + q : ""}`, { method, headers: { "X-Token": TOKEN } });
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}
const state = { live: null, version: -1, all: null, cache: {}, route: "", filter: "All", lastHtml: "", stopped: false };
const pages = {}, after = {};
// (the caches can be emptied by poll() while a request is on its way, so always return what was fetched)
async function all() {
  if (state.all) return state.all;
  const data = await api("all");
  state.all = data;
  return data;
}
async function cached(name, params) {
  const k = name + JSON.stringify(params);
  if (k in state.cache) return state.cache[k];
  const data = await api(name, params);
  state.cache[k] = data;
  return data;
}

// ------------------------------------------------------------------ routing
function route() {
  const h = location.hash.replace(/^#\/?/, "") || "live";
  const [page, ...rest] = h.split("/");
  return { page, arg: rest.length ? decodeURIComponent(rest.join("/")) : null };
}
const NAV_ALIAS = { session: "sessions", laps: "practice", track: "tracks", serie: "series" };
function markNav(page) {
  const n = NAV_ALIAS[page] || page;
  document.querySelectorAll("[data-nav]").forEach(a => a.classList.toggle("on", a.dataset.nav === n));
}

let renderSeq = 0;
async function render() {
  const { page, arg } = route();
  markNav(page);
  const fn = pages[page] || pages.live;
  const key = page + "|" + (arg || "");
  const same = state.route === key;
  const scroll = same ? main.scrollTop : 0;
  state.route = key;
  const seq = ++renderSeq;
  // only show the loading shimmer if the page takes a moment
  const slow = same ? 0 : setTimeout(() => { if (seq === renderSeq) swap(skeleton(), false, 0); }, 180);
  let html;
  try { html = await fn(arg); }
  catch (e) { html = empty("Couldn't load this page", esc(e.message), "alert"); }
  clearTimeout(slow);
  if (seq !== renderSeq || html == null) return;
  swap(`<div class="page${same ? " still" : ""}">${html}</div>`, same, scroll);
  if (after[page]) after[page]();
}
function swap(html, same, scroll) {
  if (same && html === state.lastHtml) return;        // nothing changed: leave the page alone
  state.lastHtml = html;
  unmountCharts(main);
  main.innerHTML = html;
  main.scrollTop = scroll;
  mountCharts(main, !same);
}
window.addEventListener("hashchange", () => { state.route = ""; render(); });

// poll the tracker: live data every 250 ms; when a lap is saved, refresh the history pages
async function poll() {
  if (state.stopped) return;
  try {
    const L = await api("live");
    state.live = L;
    setStatus(L);
    if (L.version !== state.version) {
      const first = state.version === -1;
      state.version = L.version; state.all = null; state.cache = {};
      if (!first && route().page !== "live") await render();
    }
    if (route().page === "live") drawLive();
  } catch (e) {
    setStatus(null);
  }
  setTimeout(poll, route().page === "live" ? 250 : 1000);
}

function setStatus(L) {
  const st = $("#status");
  if (!st) return;
  const cur = L && L.live;
  let cls, text, sub;
  if (!L) [cls, text, sub] = ["err", "App stopped", "Reopen Baron Lap Lab"];
  else if (L.error) [cls, text, sub] = ["err", "Not recording", "See the Log page"];
  else if (L.demo) [cls, text, sub] = ["on", "Demo data", "Made-up example sessions"];
  else if (L.connected && cur) [cls, text, sub] = ["on", "Recording", `${cur.session.car} · ${cur.session.track}`];
  else if (L.connected) [cls, text, sub] = ["on", "Connected", "Waiting for a session"];
  else [cls, text, sub] = ["wait", "Waiting for iRacing", "Start iRacing to record"];
  const c = "status-card " + cls;
  if (st.className !== c) st.className = c;
  setText($(".status-text", st), text);
  setText($(".status-sub", st), sub);
  st.title = `${text} · ${sub}`;
  document.body.classList.toggle("is-live", !!(L && L.connected && cur && cur.on_track));
}

// ------------------------------------------------------------------ LIVE
const live = { mode: null, sid: null, v: -1, data: null, busy: false, lastNo: null, pct: null };
let timer = null;      // the running lap clock: {lap, elapsed, at, running, polled}

pages.live = async () => { live.mode = null; return '<div id="live"></div>'; };
after.live = () => drawLive();

const LIVE_SKELETON = `
  <div id="lv-head"></div>
  <div class="live-grid">
    <section class="timer-card" id="lv-cur">
      <div class="card-hd"><span class="eyebrow" id="lv-lapno">Current lap</span><span id="lv-state"></span></div>
      <div class="timer idle" id="lv-timer">–:––.–––</div>
      <div class="progress off" id="lv-prog"><div class="bar" id="lv-bar"></div>
        <span class="mark" style="left:33.333%"></span><span class="mark" style="left:66.667%"></span></div>
      <div class="secs" id="lv-secs"></div>
    </section>
    <section class="timer-card" id="lv-lastcard"><div id="lv-last"></div></section>
  </div>
  <div class="tiles" id="lv-tiles"></div>
  <div id="lv-focus"></div>
  <div id="lv-race"></div>
  <div class="sec-hd"><h2>This session</h2><span class="muted" id="lv-count"></span></div>
  <div id="lv-laps"></div>`;

const heroLinks = `<div class="hero-links"><a class="btn ghost sm" href="#/dashboard">${ico("grid")}Dashboard</a>
  <a class="btn ghost sm" href="#/practice">${ico("wheel")}Test drives</a><a class="btn ghost sm" href="#/official">${ico("flag")}Official races</a></div>`;
const waitHero = () => `<div class="hero"><div class="hero-ring">${ico("wheel")}</div><h1>Waiting for iRacing</h1>
  <p>Open iRacing and get in the car. Every lap is recorded automatically, and this screen turns into your live timing screen.</p>${heroLinks}</div>`;
const idleHero = demo => `<div class="hero ok"><div class="hero-ring">${ico(demo ? "star" : "plug")}</div>
  <h1>${demo ? "Demo mode" : "Connected to iRacing"}</h1>
  <p>${demo ? "This window shows made-up example data. Have a look around the pages on the left."
    : "Waiting for a session to load. Get in the car and the timing screen appears."}</p>${heroLinks}</div>`;

async function drawLive() {
  const root = document.getElementById("live");
  if (!root || !state.live || live.busy) return;
  live.busy = true;
  try { await updateLive(root); }
  catch (e) { console.error(e); }
  finally { live.busy = false; }
}

async function updateLive(root) {
  const L = state.live, cur = L.live;
  const mode = !L.connected && !L.demo ? "wait" : cur ? "on" : "idle";
  if (mode !== live.mode) {
    live.mode = mode; live.sid = null; live.lastNo = null; live.pct = null;
    root.innerHTML = mode === "on" ? LIVE_SKELETON : mode === "wait" ? waitHero() : idleHero(L.demo);
  }
  if (mode !== "on") { timer = null; return; }

  const s = cur.session;
  if (s.id !== live.sid || live.v !== state.version) {
    const data = await api("session", { id: s.id }).catch(() => null);
    if (!root.isConnected || live.mode !== "on") return;
    if (s.id !== live.sid) live.lastNo = null;
    live.sid = s.id; live.v = state.version; live.data = data;
  }
  const ses = live.data || { laps: [], session: {} }, sr = ses.session || {};
  const bestSec = sr.best_sectors || [null, null, null];
  const lap = cur.lap, last = cur.last_lap;

  setHTML($("#lv-head"), liveHead(s));

  // current lap: label, state, sectors, clock, progress
  setHTML($("#lv-lapno"), lap ? `Current lap · Lap ${lap.number}` : "Current lap");
  setHTML($("#lv-state"), !lap ? `<span class="pill">${cur.on_pit_road ? "In the pits" : cur.on_track ? "Out lap" : "In the garage"}</span>`
    : lap.invalid ? `<span class="pill invalid">${ico("alert")}Invalid · ${esc(lap.invalid)}</span>`
      : `<span class="pill valid">${ico("check")}Valid so far</span>`);
  $("#lv-cur").classList.toggle("invalid", !!(lap && lap.invalid));
  setHTML($("#lv-secs"), [0, 1, 2].map(i => secBox(i, lap ? lap.sectors[i] : null, bestSec[i], !!lap && i === lap.sectors.length)).join(""));
  syncTimer(lap, cur.on_track);
  const prog = $("#lv-prog"), bar = $("#lv-bar");
  const p = cur.pct == null ? null : Math.min(1, Math.max(0, cur.pct));
  prog.classList.toggle("off", p == null || !cur.on_track);
  if (p != null) {
    if (live.pct != null && p < live.pct - 0.3) {        // crossed the line: jump back without animating
      bar.style.transition = "none"; bar.style.width = p * 100 + "%"; void bar.offsetWidth; bar.style.transition = "";
    } else bar.style.width = (p * 100).toFixed(2) + "%";
    live.pct = p;
  }

  // last lap (with a glow when a new one comes in)
  setHTML($("#lv-last"), lastLapHtml(last, bestSec));
  if (last && last.number !== live.lastNo) {
    if (live.lastNo != null) flash($("#lv-lastcard"), last.new_record ? "flash-rec" : "flash");
    live.lastNo = last.number;
  }

  setHTML($("#lv-tiles"), [
    tile("Session best", tm(s.best), sr.laps ? "this session" : "no valid lap yet", s.best != null && s.best === s.record ? "purple" : ""),
    tile("Record", tm(s.record), s.record_before == null ? "first visit with this car" : "this car + track", "purple"),
    tile("Theoretical best", tm(sr.theoretical), "best sectors combined"),
    tile("Valid laps", `${sr.valid ?? 0}<span class="v-sub">/ ${sr.laps ?? 0}</span>`, sr.laps ? pct(sr.valid_pct) + " clean" : "this session"),
    tile("Gap to record", s.best != null && s.record != null ? signed(s.best - s.record) : "—", "session best vs record"),
  ].join(""));
  setHTML($("#lv-focus"), focusBox(sr.focus));
  setHTML($("#lv-race"), ses.race ? raceTiles(ses.race) : "");
  setHTML($("#lv-count"), ses.laps && ses.laps.length ? plural(ses.laps.length, "lap") : "");
  setHTML($("#lv-laps"), ses.laps && ses.laps.length ? `<div class="tbl">${lapTable([...ses.laps].reverse().map(lapRow).join(""))}</div>`
    : empty("No laps yet", "Laps appear here as you finish them.", "clock"));
}

const liveHead = s => `<div class="live-hd"><div>
    <div class="eyebrow">${catPill(s.category)}<span class="pill">${esc(s.type)}</span>${s.series ? `<span class="pill">${esc(s.series)}</span>` : ""}</div>
    <h1>${esc(s.car)}</h1><p class="sub">${esc(s.track)}</p></div>
  ${s.ir || s.lic ? `<div class="live-rating">${s.lic ? lic(s.lic, s.sr) : ""}${s.ir ? `<div class="ir"><span>iRating</span><b>${int(s.ir)}</b></div>` : ""}</div>` : ""}</div>`;

function secBox(i, v, best, next = false) {
  if (v == null) return `<div class="sec ${next ? "next" : ""}"><div class="k">S${i + 1}</div><div class="v">—</div><div class="d">&nbsp;</div></div>`;
  const d = best != null ? v - best : null;
  const cls = d == null ? "" : d <= 0.0005 ? "green" : "yellow";
  return `<div class="sec ${cls}"><div class="k">S${i + 1}</div><div class="v">${sec3(v)}</div>` +
    `<div class="d">${d == null ? "&nbsp;" : d <= 0.0005 ? "best" : signed(d)}</div></div>`;
}

function lastLapHtml(last, bestSec) {
  if (!last) return `<div class="card-hd"><span class="eyebrow">Last lap</span></div><div class="last-empty">No laps finished yet this session.</div>`;
  const cls = !last.valid ? "inv" : last.new_record ? "rec" : last.session_best ? "fast" : "";
  const vsBest = last.prev_best != null ? last.time - last.prev_best : null;
  const vsRec = last.prev_record != null ? last.time - last.prev_record : null;
  const badge = !last.valid ? `<span class="pill invalid">${ico("alert")}Invalid · ${esc(last.reason)}</span>`
    : last.new_record ? `<span class="pill rec">${ico("star")}New record</span>`
      : last.session_best ? `<span class="pill valid">${ico("check")}Session best</span>` : `<span class="pill valid">${ico("check")}Valid</span>`;
  const delta = (label, v) => `<div class="delta ${v == null ? "" : v < 0 ? "good" : v > 0 ? "warn" : ""}"><span>${label}</span>` +
    `<b class="t">${signed(v)}</b></div>`;
  return `<div class="card-hd"><span class="eyebrow">Last lap · Lap ${last.number}</span>${badge}</div>
    <div class="last-time ${cls}">${lt(last.time)}</div>
    <div class="deltas">${delta("vs session best", vsBest)}${delta("vs record", vsRec)}</div>
    <div class="secs">${last.sectors.map((v, i) => secBox(i, v, last.valid ? bestSec[i] : null)).join("")}</div>`;
}

const raceTiles = R => secHd("Race") + `<div class="tiles">${tile("Strength of field", int(R.sof), R.field_size ? R.field_size + " cars" : "")}
  ${tile("Qualified", R.qualified ? "P" + R.qualified : "—")}${tile("Finished", finTxt(R), "", R.outcome === "DNF" ? "red" : "")}
  ${tile("Incidents", R.incidents != null ? R.incidents + "x" : "—")}
  ${tile("iRating", R.ir_change != null ? signed(R.ir_change, 0) : "—", R.ir_status === "Estimated" ? "estimate" : "",
    R.ir_change > 0 ? "green" : R.ir_change < 0 ? "red" : "")}</div>`;

// The lap clock counts up smoothly between polls, and only re-syncs when it drifts (or the sim pauses).
function syncTimer(lap, onTrack) {
  if (!lap) { timer = null; return; }
  const same = timer && timer.lap === lap.number;
  const advancing = !same || lap.elapsed > timer.polled;
  if (!same || !advancing || !timer.running || Math.abs(timerNow() - lap.elapsed) > 0.2) {
    timer = { lap: lap.number, elapsed: lap.elapsed, at: performance.now(), running: advancing && onTrack, polled: lap.elapsed };
  } else timer.polled = lap.elapsed;
}
const timerNow = () => timer ? timer.elapsed + (timer.running ? (performance.now() - timer.at) / 1000 : 0) : null;
(function tick() {
  const el = document.getElementById("lv-timer");
  if (el) {
    const v = timerNow();
    setText(el, v == null ? "–:––.–––" : lt(v));
    if (el.classList.contains("idle") !== (v == null)) el.classList.toggle("idle", v == null);
  }
  requestAnimationFrame(tick);
})();

function flash(el, cls) {
  if (!el) return;
  el.classList.remove("flash", "flash-rec");
  void el.offsetWidth;
  el.classList.add(cls);
  el.addEventListener("animationend", () => el.classList.remove(cls), { once: true });
}

// ------------------------------------------------------------------ tables
const lapTable = rows => `<table><thead><tr><th>Lap</th><th class="r">Time</th><th class="r">S1</th><th class="r">S2</th>
  <th class="r">S3</th><th class="r">Gap</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>`;
function lapRow(l) {
  const hl = !l.valid ? "" : l.record ? "rec" : l.fastest ? "fast" : "";
  const secs = l.sectors.map((v, i) => `<td class="r num ${l.best_sector[i] ? "secbest" : ""}">${sec3(v)}</td>`).join("");
  const status = !l.valid ? `<span class="pill invalid sm">${esc(l.reason || "Invalid")}</span>`
    : l.record ? `<span class="pill rec sm">${ico("star")}Current record</span>`
      : l.fastest ? '<span class="pill valid sm">Fastest lap</span>' : "";
  return `<tr class="${l.valid ? "" : "inv"}"><td class="lapn num">${l.lap}</td><td class="r"><span class="hl ${hl}">${lt(l.time)}</span></td>
    ${secs}<td class="r num muted">${l.gap ? signed(l.gap) : ""}</td><td>${status}</td></tr>`;
}
const sessionTable = rows => `<table><thead><tr><th>Date</th><th>Session</th><th>Car</th><th>Track</th><th class="r">Laps</th>
  <th class="r">Valid</th><th class="r">Best lap</th><th class="r">Theoretical</th><th class="r">Consistency</th><th>Work on</th></tr></thead>
  <tbody>${rows}</tbody></table>`;
function sessionRow(r) {
  const res = r.finished || r.outcome === "DNF"
    ? ` <span class="pill sm ${r.outcome === "DNF" ? "invalid" : r.finished <= 3 ? "rec" : ""}">${finTxt(r)}</span>` : "";
  return `<tr class="click" data-href="#/session/${r.id}"><td>${dlong(r.date)}</td><td>${esc(r.type)}${res}</td>
    <td>${catDot(r.category)}${esc(r.car_short)}</td><td>${esc(r.track_short)}</td>
    <td class="r num">${r.laps}</td><td class="r num">${pct(r.valid_pct)}</td>
    <td class="r"><span class="hl ${r.holds_record ? "rec" : ""}">${lt(r.best)}</span></td>
    <td class="r num muted">${lt(r.theoretical)}</td>
    <td class="r num">${r.consistency != null ? "±" + sec3(r.consistency) : "—"}</td>
    <td>${r.focus ? `<span class="pill warn sm">Sector ${r.focus.sector} · ${sec3(r.focus.loss)} s</span>` : '<span class="dim">—</span>'}</td></tr>`;
}
const lossChart = x => barChart(["Sector 1", "Sector 2", "Sector 3"], [{ name: "Avg time lost", color: C.orange,
  colors: x.sector_loss.map((v, i) => x.focus.sector === i + 1 ? C.orange : C.orangeDim), values: x.sector_loss }],
  { fmt: v => "+" + v.toFixed(3) + " s", axis: v => v.toFixed(2) });

// ------------------------------------------------------------------ DASHBOARD
pages.dashboard = async () => {
  const A = await all(), D = A.dashboard, T = D.totals;
  const cards = D.ratings.map((r, i) => ratingCard(r, D.ir_history[r.category] || [], i)).join("");
  const days = D.laps_per_day, cats = [...new Set(days.flatMap(r => Object.keys(r).filter(k => k !== "date")))];
  const lpd = barChart(days.map(r => dshort(r.date)),
    cats.map((c, i) => ({ name: c, color: catColor(c, i), values: days.map(r => r[c] || 0) })),
    { stacked: true, legend: true, fmt: v => plural(v, "lap"), axis: v => v });
  const vs = D.valid_by_session;
  const vbs = barChart(vs.map(r => dshort(r.date)), [{ name: "Valid laps", color: C.teal, colors: vs.map(r => catColor(r.category)),
    values: vs.map(r => r.valid_pct * 100) }], { max: 100, fmt: v => Math.round(v) + "%", note: i => esc(vs[i].car) });
  const g = D.race_gaps;
  const gaps = barChart(g.map(r => dshort(r.date)), [{ name: "Gap to fastest lap", color: C.red, values: g.map(r => r.gap) }],
    { fmt: v => "+" + v.toFixed(3) + " s", axis: v => +v.toFixed(2) + " s", note: i => esc(g[i].series) });
  const recent = D.recent.map(sessionRow).join("");
  return header({ title: "Dashboard", sub: "Your ratings, practice and progress at a glance." }) +
    `<div class="rating-grid">${cards}</div>` +
    secHd("Practice") +
    `<div class="tiles">${tile("Laps logged", int(T.laps))}${tile("Valid laps", pct(T.valid_pct), "clean driving", T.valid_pct >= 0.85 ? "green" : "")}
      ${tile("Sessions", int(T.sessions))}${tile("Practice sessions", int(T.practice), "test drive / time attack")}
      ${tile("Records broken", int(T.records_broken), "", T.records_broken ? "purple" : "")}${tile("Car + track combos", int(T.combos))}</div>` +
    `<div class="grid-3">${panel("Laps driven per day", lpd)}${panel("Clean driving", vbs, "valid laps per session")}
      ${panel("Race pace", g.length ? gaps : chartNote("Shows after your first official race."), "gap to the race's fastest lap")}</div>` +
    secHd("Recent sessions", `<a class="link" href="#/sessions">All sessions${ico("arrow")}</a>`) +
    (recent ? `<div class="tbl">${sessionTable(recent)}</div>` : empty("No sessions yet", "Go drive! Your sessions show up here.", "wheel"));
};

function ratingCard(r, h, i) {
  const chart = h.length > 1 ? lineChart(h.map(p => dshort(p.date)),
    [{ name: "iRating", color: catColor(r.category, i), values: h.map(p => p.value) }],
    { height: 120, compact: true, fmt: v => Math.round(v).toLocaleString(), axis: v => Math.round(v),
      title: j => (h[j].race ? "After race · " : "") + dlong(h[j].date) }) : "";
  return `<section class="rating-card ${acc(r.category)}">
    <div class="rating-hd"><span class="eyebrow">${esc(r.category)}</span>${r.lic ? lic(r.lic, r.sr) : ""}</div>
    <div class="rating-main">
      <div><div class="rating-ir">${int(r.ir)}</div><div class="rating-ir-sub">iRating${r.estimated ? " · estimate" : ""}</div></div>
      <div class="rating-stats"><div><b>${r.races}</b><span>Races</span></div><div><b>${r.avg_finish ?? "—"}</b><span>Avg finish</span></div>
        <div><b>${r.avg_incidents ?? "—"}</b><span>Avg incidents</span></div></div></div>
    ${r.ir == null ? "<div class=\"note\">Your ratings appear after your first official session (test drives don't report them).</div>" : chart}
  </section>`;
}

// ------------------------------------------------------------------ SESSIONS
pages.sessions = async () => {
  const A = await all();
  const cats = ["All", ...new Set(A.sessions.map(s => s.category))];
  if (!cats.includes(state.filter)) state.filter = "All";
  const list = A.sessions.filter(s => state.filter === "All" || s.category === state.filter);
  const seg = cats.length > 2 ? `<div class="seg">${cats.map(c =>
    `<button class="${state.filter === c ? "on" : ""}" data-filter="${esc(c)}">${esc(c)}</button>`).join("")}</div>` : "";
  return header({ title: "Sessions", sub: `${plural(A.sessions.length, "session")}, newest first. Click one to see every lap.`, actions: seg }) +
    (list.length ? `<div class="tbl">${sessionTable(list.map(sessionRow).join(""))}</div>`
      : empty("No sessions yet", "Go drive! Every session you do shows up here.", "clock"));
};

pages.session = async id => {
  const S = await cached("session", { id });
  if (!S) return empty("Session not found", "", "alert");
  const s = S.session, laps = S.laps;
  const chart = lineChart(laps.map(l => "Lap " + l.lap), [{ name: "Lap time", color: catColor(s.category), values: laps.map(l => l.time),
    pointColors: laps.map(l => !l.valid ? C.dim : l.record ? C.purple : l.fastest ? C.green : null) }],
    { fmt: lt, axis: ltAxis, note: i => { const l = laps[i];
      return !l.valid ? "Invalid · " + esc(l.reason || "") : l.record ? "★ Current record" : l.fastest ? "Fastest lap of the session" : ""; } });
  const loss = s.focus ? lossChart(s) : chartNote("Needs at least two valid laps with sector times.");
  return header({ crumbs: [["Sessions", "#/sessions"], [s.track_short, "#/track/" + enc(s.track)]],
      eyebrow: `${catPill(s.category)}<span class="pill">${esc(s.type)}</span>${s.series ? `<span class="pill">${esc(s.series)}</span>` : ""}`,
      title: esc(s.car), sub: `${esc(s.track)} · ${dlong(s.started_at)}` }) +
    `<div class="tiles">${tile("Best lap", tm(s.best), s.holds_record ? "★ current record" : "this session", s.holds_record ? "purple" : "")}
      ${tile("Theoretical best", tm(s.theoretical), "best sectors combined")}${tile("Average lap", tm(s.average), "valid laps")}
      ${tile("Consistency", s.consistency != null ? "±" + sec3(s.consistency) : "—", "seconds, valid laps")}
      ${tile("Valid laps", `${s.valid}<span class="v-sub">/ ${s.laps}</span>`, pct(s.valid_pct) + " clean")}
      ${tile("Record", tm(S.record), "this car + track")}</div>` +
    focusBox(s.focus) + (S.race ? raceBlock(S.race) : "") +
    `<div class="grid-2">${panel("Lap times", chart, "gray dots = invalid")}${panel("Where you lose time", loss, "avg sector vs your best")}</div>` +
    secHd("Every lap", `<span class="muted">${plural(laps.length, "lap")}</span>`) +
    (laps.length ? `<div class="tbl">${lapTable(laps.map(lapRow).join(""))}</div>` : empty("No laps in this session", "", "clock"));
};

function raceBlock(R) {
  const fastest = R.fastest_time ? `<div class="fastest"><div class="fl-ico">${ico("bolt")}</div><div>
      <div class="k">Race's fastest lap</div>
      <div class="fl-main">${tm(R.fastest_time, R.fastest_is_me ? "rec" : "")} by <b>${R.fastest_is_me ? "you!" : esc(R.fastest_by || "—")}</b>
        ${R.fastest_is_me ? "" : `<span class="muted">· ${lic(R.fastest_lic, R.fastest_sr)} · iRating ${int(R.fastest_ir)}</span>`}</div>
      ${R.gap != null && !R.fastest_is_me ? `<div class="muted small">Your best was ${lt(R.my_best)}, ${signed(R.gap)} s off the pace.</div>` : ""}
    </div></div>` : "";
  return secHd("Race result") + `<div class="tiles">
    ${tile("Finished", finTxt(R), R.qualified ? "started P" + R.qualified : "", R.outcome === "DNF" ? "red" : R.finished && R.finished <= 3 ? "purple" : "")}
    ${tile("Places gained", R.gained != null ? signed(R.gained, 0) : "—", "", R.gained > 0 ? "green" : R.gained < 0 ? "red" : "")}
    ${tile("Strength of field", int(R.sof), R.field_size ? R.field_size + " cars" : "")}
    ${tile("Incidents", R.incidents != null ? R.incidents + "x" : "—")}
    ${tile("iRating", R.ir_after ? int(R.ir_after) : "—", R.ir_change != null ? signed(R.ir_change, 0) + (R.ir_status === "Estimated" ? " · estimate" : "") : "")}
    ${tile("Safety Rating", R.sr_after != null ? R.sr_after.toFixed(2) : R.sr_before != null ? R.sr_before.toFixed(2) : "—",
      R.sr_after != null && R.sr_before != null ? signed(R.sr_after - R.sr_before, 2) : "updates next session")}</div>${fastest}`;
}

// ------------------------------------------------------------------ TEST DRIVES + OFFICIAL RACES (boxes you can fold)
const folded = new Set((() => { try { return JSON.parse(localStorage.getItem("folded") || "[]"); } catch (e) { return []; } })());
function saveFolded() { try { localStorage.setItem("folded", JSON.stringify([...folded])); } catch (e) { } }
function foldBox(key, cls, head, summary, body) {
  const f = folded.has(key);
  return `<section class="carbox ${cls}${f ? " folded" : ""}" data-fold="${esc(key)}">
    <div class="carbox-hd" role="button" tabindex="0" aria-expanded="${!f}" title="Click to fold or unfold">${ico("chev", "chev")}${head}</div>
    ${summary ? `<div class="fold-summary">${summary}</div>` : ""}
    <div class="fold-body"><div class="fold-inner"><div class="trackcols">${body}</div></div></div></section>`;
}
function toggleFold(box, fold) {
  if (!box) return;
  const f = fold ?? !box.classList.contains("folded");
  box.classList.toggle("folded", f);
  box.querySelector(".carbox-hd").setAttribute("aria-expanded", String(!f));
  if (f) folded.add(box.dataset.fold); else folded.delete(box.dataset.fold);
  saveFolded();
  state.lastHtml = "";
}
const lapCell = l => `<div class="cell ${!l.valid ? "inv" : l.record ? "rec" : l.fastest ? "fast" : ""}"${l.valid ? "" : ` title="${esc(l.reason || "Invalid")}"`}>
  <span class="n">${l.lap}</span><span class="t">${lt(l.time)}</span></div>`;
// one column of laps for a session; `top` is the first line of its header
function sessionColumn(c, top) {
  const s = c.session;
  return `<div class="trackcol"><div class="track-hd" data-href="#/session/${s.id}" title="Open this session">${top}
      <div class="ses-best t ${s.holds_record ? "rec" : ""}">${lt(s.best)}</div>
      <div class="meta">${s.laps ? `${s.valid} of ${s.laps} valid` : "No laps"}</div></div>
    <div class="cells">${c.laps.map(lapCell).join("")}</div></div>`;
}

pages.practice = async () => {
  const cols = await cached("laps", {});
  const hd = header({ title: "Test Drives", sub: "Test drives and time attack: a box for each car, with a column for each session.",
    actions: cols.length ? FOLD_BUTTONS : "" });
  if (!cols.length) return hd + empty("No test drive laps yet", "Do a test drive or time attack and your laps show up here.", "wheel");
  // car (in the order you first drove them) → track (first visit first) → sessions
  const cars = new Map();
  for (const c of cols) {
    const s = c.session;
    if (!cars.has(s.car)) cars.set(s.car, { s, tracks: new Map() });
    const tracks = cars.get(s.car).tracks;
    if (!tracks.has(s.track)) tracks.set(s.track, []);
    tracks.get(s.track).push(c);
  }
  return hd + KEY + [...cars.values()].map(({ s: first, tracks }) => {
    const list = [...tracks.values()].flat();
    const columns = list.map(c => sessionColumn(c, `<a href="#/track/${enc(c.session.track)}">${esc(c.session.track_short)}</a>
      <div class="meta">${dshort(c.session.date)} · ${esc(c.session.type)}</div>`)).join("");
    const recs = [...tracks.values()].map(ts => {
      const rec = ts.flatMap(c => c.laps).find(l => l.record);
      return rec ? `<span class="rec-chip">${esc(ts[0].session.track_short)} ${tm(rec.time)}</span>` : "";
    }).join("");
    return foldBox("car:" + first.car, acc(first.category),
      `<span class="name">${esc(first.car)}</span>${catPill(first.category)}
       <span class="meta-r">${plural(list.length, "session")} · ${plural(tracks.size, "track")}</span>`, recs, columns);
  }).join("");
};
pages.laps = pages.practice;

pages.official = async () => {
  const events = await cached("official", {});
  const hd = header({ title: "Official Races", sub: "Each race event in its own box: practice, qualifying and the race, with your result.",
    actions: events.length ? FOLD_BUTTONS : "" });
  if (!events.length) return hd + empty("No official races yet", "Your official races show up here: practice, qualifying and the race, together.", "flag");
  return hd + KEY + eventBoxes(events) + (events.some(e => e.race && e.race.ir_status === "Estimated") ? ESTIMATE_NOTE : "");
};

// race weekends (official, career or AI), one fold box each
function eventBoxes(events) {
  return events.map(e => {
    const R = e.race;
    const chips = R ? [
      `<span class="pill ${R.outcome === "DNF" ? "invalid" : R.finished && R.finished <= 3 ? "rec" : ""}">` +
        `${R.qualified ? "P" + R.qualified + " → " : ""}${finTxt(R)}${R.finished && R.field_size ? " of " + R.field_size : ""}</span>`,
      R.sof ? `<span class="pill">SoF ${int(R.sof)}</span>` : "",
      R.incidents != null ? `<span class="pill">${R.incidents}x</span>` : "",
      R.ir_change != null ? `<span class="pill ${R.ir_change > 0 ? "valid" : R.ir_change < 0 ? "invalid" : ""}">` +
        `iR ${signed(R.ir_change, 0)}${R.ir_status === "Estimated" ? "*" : ""}</span>` : "",
    ].join("") : '<span class="pill">No race</span>';
    // practice sessions you joined but didn't drive in only add empty columns, so leave them out
    const driven = e.sessions.filter(c => c.session.laps || !/Practice/.test(c.session.type));
    const skipped = driven.length ? e.sessions.length - driven.length : 0;
    const columns = (driven.length ? driven : e.sessions).map(c => sessionColumn(c,
      `<b>${esc(c.session.type.replace(/^(Official|Career|AI) /, ""))}</b><div class="meta">${esc(c.session.track_short)}</div>`)).join("");
    return foldBox(`race:${e.date}|${e.car}|${e.track}|${e.sessions[0].session.id}`, acc(e.category),
      `<div><div class="name">${e.series ? (e.mode === "Official" ? `<a href="#/series/${enc(e.series)}">${esc(e.series)}</a>` : esc(e.series)) : esc(e.mode + " session")}</div>
        <div class="sub-line">${dlong(e.date)} · ${esc(e.car)} · <a href="#/track/${enc(e.track)}">${esc(e.track)}</a>
          ${skipped ? ` · ${plural(skipped, "practice session")} with no laps not shown` : ""}</div></div>
       <div class="meta-r">${chips}</div>`, "", columns);
  }).join("");
}

// ------------------------------------------------------------------ CAREER MODE
pages.careermode = async () => {
  const A = await all(), M = A.career_mode;
  const anyAI = M.ai.events.length;
  const hd = header({ title: "Career Mode", sub: "iRacing's single-player Career Mode: your championships and every race weekend against the AI." +
    " These races don't change your iRating or Safety Rating, so they're kept out of your official stats.",
    actions: M.career.events.length || anyAI ? FOLD_BUTTONS : "" });
  const block = (m, title) => {
    const T = m.totals;
    const champs = m.championships.map(c => `<tr><td><b>${esc(c.series)}</b><div class="muted small">${esc(c.car)}</div></td>
      <td>${catPill(c.category)}</td><td class="r num">${c.starts}</td><td class="r num ${c.wins ? "good" : ""}">${c.wins}</td>
      <td class="r num">${c.podiums}</td><td class="r num">${c.top5}</td><td class="r num">${c.poles}</td>
      <td class="r num ${c.dnfs ? "bad" : ""}">${c.dnfs}</td><td class="r num">${c.best_finish ? "P" + c.best_finish : "—"}</td>
      <td class="r num">${c.avg_finish != null ? "P" + c.avg_finish : "—"}</td><td class="r num">${c.avg_incidents ?? "—"}</td></tr>`).join("");
    return (title ? secHd(title) : "") +
      `<div class="tiles">${tile("Starts", T.starts)}${tile("Wins", T.wins, "", T.wins ? "green" : "")}${tile("Podiums", T.podiums, "", T.podiums ? "purple" : "")}
        ${tile("Top 5", T.top5)}${tile("Poles", T.poles)}${tile("DNFs", T.dnfs, "", T.dnfs ? "red" : "")}</div>` +
      (champs ? secHd("Championships") + `<div class="tbl"><table><thead><tr><th>Championship</th><th>Category</th><th class="r">Starts</th>
        <th class="r">Wins</th><th class="r">Podiums</th><th class="r">Top 5</th><th class="r">Poles</th><th class="r">DNF</th>
        <th class="r">Best</th><th class="r">Avg finish</th><th class="r">Avg inc</th></tr></thead>
        <tbody>${champs}</tbody></table></div>` : "") +
      secHd("Race weekends") + KEY + eventBoxes(m.events);
  };
  if (!M.career.events.length && !anyAI)
    return hd + empty("No Career Mode races yet", "Start a Career Mode race in iRacing and it shows up here, with practice, qualifying and the race together.", "flag");
  return hd + (M.career.events.length ? block(M.career, "") : empty("No Career Mode races yet", "Your Career Mode races show up here.", "flag")) +
    (anyAI ? block(M.ai, "Other races against the AI") : "");
};

// ------------------------------------------------------------------ TRACKS
pages.tracks = async () => {
  const A = await all();
  const hd = header({ title: "Tracks", sub: "Every track you've driven, with a section for each car." });
  if (!A.tracks.length) return hd + empty("No tracks yet", "Tracks show up here after your first session.", "road");
  return hd + `<div class="lcards">${A.tracks.map(t => `<a class="lcard" href="#/track/${enc(t.track)}">
      <div class="lcard-top"><div class="lcard-title">${esc(t.track)}</div>${ico("arrow", "go")}</div>
      <div class="lcard-big t rec">${lt(t.best)}</div>
      <div class="lcard-sub">${t.best != null ? "Record · " + esc(t.best_car || "") : "No valid lap yet"}</div>
      <div class="lcard-meta"><span>${plural(t.cars, "car")}</span><span>${plural(t.laps, "lap")}</span><span>Last ${dshort(t.last_visit)}</span></div>
    </a>`).join("")}</div>`;
};

pages.track = async name => {
  const T = await cached("track", { name });
  if (!T) return empty("Track not found", "", "alert");
  const t = T.totals;
  const cars = T.cars.map(c => {
    const ls = c.lap_series;
    const chart = lineChart(ls.map((p, i) => String(i + 1)), [
      { name: "Valid lap", color: catColor(c.category), values: ls.map(p => p.time), dots: ls.length <= 40 },
      { name: "5-lap average", color: C.yellow, values: ls.map(p => p.avg), dashed: true, dots: false }],
      { fmt: lt, axis: ltAxis, title: i => `Valid lap ${i + 1} · ${dshort(ls[i].date)}` });
    const loss = c.focus ? lossChart(c) : chartNote("Needs at least two valid laps with sector times.");
    return `<div class="car-head ${acc(c.category)}"><h2>${esc(c.car)}</h2>${catPill(c.category)}</div>
      <div class="tiles">${tile("Record", tm(c.record), "", "purple")}${tile("Theoretical best", tm(c.theoretical), "best sectors ever")}
        ${tile("Laps", c.laps, pct(c.valid_pct) + " valid")}${tile("Sessions", c.sessions.length)}
        ${tile("Improvement", c.improvement ? "−" + sec3(c.improvement) + " s" : "—", "first session → now", c.improvement ? "green" : "")}
        ${tile("Records broken", c.broken)}</div>
      ${focusBox(c.focus)}
      <div class="grid-2">${panel("Every valid lap", chart, "lower = faster")}${panel("Where you lose time", loss, "avg sector vs your best")}</div>
      <div class="tbl" style="margin-top:14px">${sessionTable(c.sessions.map(sessionRow).join(""))}</div>`;
  }).join("");
  return header({ crumbs: [["Tracks", "#/tracks"]], title: esc(T.track), sub: "Every car you've driven here, fastest first." }) +
    `<div class="tiles">${tile("Fastest lap", tm(t.best), esc(t.best_car || ""), "purple")}${tile("Cars driven", t.cars)}${tile("Laps", t.laps)}
      ${tile("Valid", pct(t.valid_pct))}${tile("Sessions", t.sessions)}${tile("Last visit", dshort(t.last_visit))}</div>` + cars;
};

// ------------------------------------------------------------------ SERIES
pages.series = async name => {
  if (name) return pages.serie(name);
  const A = await all();
  const hd = header({ title: "Series", sub: "Every official series you've raced." });
  if (!A.series.length) return hd + empty("No series yet", "Official series show up here after your first official race.", "flag");
  return hd + `<div class="lcards">${A.series.map(s => `<a class="lcard" href="#/series/${enc(s.series)}">
      <div class="lcard-top"><div><div class="lcard-title">${esc(s.series)}</div><div style="margin-top:8px">${catPill(s.category)}</div></div>
        ${ico("arrow", "go")}</div>
      <div class="lcard-big ${s.best_finish && s.best_finish <= 3 ? "rec-text" : ""}">${s.best_finish ? "P" + s.best_finish : "—"}</div>
      <div class="lcard-sub">${s.best_finish ? "best finish" : "no finish yet"}</div>
      <div class="lcard-meta"><span>${plural(s.races, "race")}</span><span>iRating <b class="${tone(s.ir_change)}">${signed(s.ir_change, 0)}</b></span>
        <span>Last ${dshort(s.last)}</span></div></a>`).join("")}</div>`;
};

pages.serie = async name => {
  const S = await cached("series", { name });
  if (!S) return empty("Series not found", "", "alert");
  const t = S.totals, races = [...S.races].reverse();
  const labels = races.map(r => dshort(r.date));
  const ir = lineChart(["Start", ...labels], [{ name: "iRating", color: catColor(S.category),
    values: [races[0]?.ir_before ?? null, ...races.map(r => r.ir_after)] }],
    { fmt: v => Math.round(v).toLocaleString(), axis: v => Math.round(v) });
  const pos = barChart(labels, [{ name: "Qualified", color: C.slate, values: races.map(r => r.qualified) },
    { name: "Finished", color: catColor(S.category), values: races.map(r => r.finished) }],
    { fmt: v => "P" + v, axis: v => Number.isInteger(v) ? "P" + v : "", note: i => races[i].outcome === "DNF" ? "Did not finish" : "" });
  const rows = S.races.map(r => `<tr class="click" data-href="#/session/${r.id}"><td>${dlong(r.date)}</td><td>${esc(r.track_short || r.track)}</td>
    <td>${esc(r.car)}</td><td class="r num">${int(r.sof)}</td><td class="r num">${r.qualified ? "P" + r.qualified : "—"}</td>
    <td class="r num">${r.outcome === "DNF" ? '<span class="pill invalid sm">DNF</span>' : finTxt(r)}</td>
    <td class="r num ${tone(r.gained)}">${r.gained != null ? signed(r.gained, 0) : "—"}</td><td class="r num">${r.incidents ?? "—"}</td>
    <td class="r num ${tone(r.ir_change)}">${r.ir_change != null ? signed(r.ir_change, 0) : "—"}${r.ir_status === "Estimated" ? "*" : ""}</td>
    <td class="r"><span class="hl">${lt(r.my_best)}</span></td><td class="r"><span class="hl ${r.fastest_is_me ? "rec" : ""}">${lt(r.fastest_time)}</span></td>
    <td>${esc(r.fastest_is_me ? "You" : r.fastest_by || "—")}</td><td class="r num muted">${r.gap != null ? signed(r.gap) : "—"}</td></tr>`).join("");
  return header({ crumbs: [["Series", "#/series"]], eyebrow: catPill(S.category), title: esc(S.series), sub: "Every race you've run in this series." }) +
    `<div class="tiles">${tile("Races", t.races)}${tile("Best finish", t.best_finish ? "P" + t.best_finish : "—", "", t.best_finish && t.best_finish <= 3 ? "purple" : "")}
      ${tile("Avg finish", t.avg_finish ?? "—")}${tile("Avg strength of field", int(t.avg_sof))}
      ${tile("iRating gained", signed(t.ir_change, 0), "", t.ir_change > 0 ? "green" : t.ir_change < 0 ? "red" : "")}${tile("Avg incidents", t.avg_incidents ?? "—")}</div>` +
    `<div class="grid-2">${panel("iRating through this series", ir)}${panel("Started vs finished", pos, "lower = better")}</div>` +
    secHd("Races", `<span class="muted">${plural(S.races.length, "race")}</span>`) +
    `<div class="tbl"><table><thead><tr><th>Date</th><th>Track</th><th>Car</th><th class="r">SoF</th><th class="r">Qualified</th>
      <th class="r">Finished</th><th class="r">Gained</th><th class="r">Inc</th><th class="r">iRating</th><th class="r">Your best</th>
      <th class="r">Fastest lap</th><th>By</th><th class="r">Gap</th></tr></thead><tbody>${rows}</tbody></table></div>` +
    (S.races.some(r => r.ir_status === "Estimated") ? ESTIMATE_NOTE : "");
};

// ------------------------------------------------------------------ CAREER
pages.career = async () => {
  const A = await all(), K = A.career, T = K.totals;
  const hd = header({ title: "Career", sub: "Everything you've done in iRacing, across all five license categories." });
  if (!T.sessions) return hd + empty("Your career starts with your first session", "Drive anything and it shows up here.", "flag");
  const rows = K.categories.map(c => `<tr class="${c.sessions ? "" : "inv"}"><td>${catPill(c.category)}</td>
    <td class="r num">${c.sessions}</td><td class="r num">${int(c.laps)}</td><td class="r num">${c.starts}</td>
    <td class="r num ${c.wins ? "good" : ""}">${c.wins}</td><td class="r num">${c.podiums}</td><td class="r num">${c.top5}</td>
    <td class="r num">${c.poles}</td><td class="r num ${c.dnfs ? "bad" : ""}">${c.dnfs}</td>
    <td class="r num">${c.avg_start != null ? "P" + c.avg_start : "—"}</td><td class="r num">${c.avg_finish != null ? "P" + c.avg_finish : "—"}</td>
    <td class="r num">${c.avg_incidents ?? "—"}</td><td>${c.lic ? lic(c.lic, c.sr) : '<span class="dim">—</span>'}</td>
    <td class="r num">${int(c.ir)}</td><td class="r num">${int(c.peak_ir)}</td>
    <td class="r num ${tone(c.ir_change)}">${c.starts ? signed(c.ir_change, 0) : "—"}</td></tr>`).join("");
  // iRating over time: one line per category on a shared timeline (each line holds its last value)
  const cats = Object.keys(K.ir_history).filter(c => K.ir_history[c].length);
  const dates = [...new Set(cats.flatMap(c => K.ir_history[c].map(p => p.date)))].sort();
  const series = cats.map((c, i) => {
    let last = null;
    const by = {};
    K.ir_history[c].forEach(p => { by[p.date] = p.value; });
    return { name: c, color: catColor(c, i), values: dates.map(dt => (last = by[dt] ?? last)) };
  });
  const irChart = dates.length > 1 ? lineChart(dates.map(dshort), series, { fmt: v => Math.round(v).toLocaleString(), axis: v => Math.round(v), area: false, legend: true })
    : chartNote("Shows once you have ratings from at least two sessions.");
  const miles = K.milestones.map(m => `<li class="mile"><span class="mile-date">${dlong(m.date)}</span>
    <span class="mile-dot"></span><span><b>${esc(m.title)}</b><span class="muted"> · ${esc(m.detail)}</span></span></li>`).join("");
  return hd +
    `<div class="tiles">${tile("Official starts", T.starts)}${tile("Wins", T.wins, "", T.wins ? "green" : "")}${tile("Podiums", T.podiums, "", T.podiums ? "purple" : "")}
      ${tile("Top 5", T.top5)}${tile("Poles", T.poles)}${tile("DNFs", T.dnfs, "", T.dnfs ? "red" : "")}
      ${tile("Sessions", int(T.sessions))}${tile("Laps", int(T.laps))}</div>` +
    secHd("By category") + `<div class="tbl"><table><thead><tr><th>Category</th><th class="r">Sessions</th><th class="r">Laps</th>
      <th class="r">Starts</th><th class="r">Wins</th><th class="r">Podiums</th><th class="r">Top 5</th><th class="r">Poles</th><th class="r">DNF</th>
      <th class="r">Avg start</th><th class="r">Avg finish</th><th class="r">Avg inc</th><th>License</th><th class="r">iRating</th>
      <th class="r">Peak</th><th class="r">iR from races</th></tr></thead><tbody>${rows}</tbody></table></div>` +
    `<div class="grid-2">${panel("iRating over time", irChart, "every category")}
      ${panel("Milestones", miles ? `<ol class="miles">${miles}</ol>` : chartNote("Your milestones show up here."), "newest first")}</div>`;
};

// ------------------------------------------------------------------ RECORDS
pages.records = async () => {
  const A = await all();
  const hd = header({ title: "Records", sub: "Your best valid lap for every car + track combo. The theoretical best adds up your best sectors: the gap is what's still out there." });
  if (!A.records.length) return hd + empty("No records yet", "Your records show up here after your first valid lap.", "star");
  const gaps = A.records.map(r => r.theoretical != null ? Math.max(0, r.record - r.theoretical) : 0);
  const most = Math.max(...gaps, 0.001);
  const rows = A.records.map((r, i) => `<tr class="click" data-href="#/track/${enc(r.track)}"><td>${catDot(r.category)}${esc(r.car)}</td>
    <td>${esc(r.track)}</td><td class="r"><span class="hl rec">${lt(r.record)}</span></td><td>${dlong(r.date)}</td>
    <td class="r num muted">${lt(r.theoretical)}</td>
    <td class="r num">${r.theoretical != null ? `<span class="gapbar"><i style="width:${gaps[i] > 0 ? Math.max(6, gaps[i] / most * 100) : 0}%"></i></span>${sec3(gaps[i])} s` : "—"}</td>
    <td class="r num">${r.laps}</td><td class="r num">${r.broken}</td></tr>`).join("");
  return hd + `<div class="tbl"><table><thead><tr><th>Car</th><th>Track</th><th class="r">Record</th><th>Set on</th><th class="r">Theoretical</th>
    <th class="r">Still to find</th><th class="r">Laps</th><th class="r">Times broken</th></tr></thead><tbody>${rows}</tbody></table></div>`;
};

// ------------------------------------------------------------------ LOG
pages.log = async () => {
  const L = await api("log");
  const lines = L.lines.map(line => {
    const m = /^(\[\d\d:\d\d:\d\d\])\s?(.*)$/s.exec(line);
    const [ts, msg] = m ? [m[1], m[2]] : ["", line];
    const cls = /NEW RECORD|first record/.test(msg) ? "rec"
      : /INVALID|problem|crashed|Couldn't|error/i.test(msg) ? "bad"
        : /Connected|finished|Sent to Discord|Exported/.test(msg) ? "ok" : "";
    return `<span class="ts">${esc(ts)}</span> <span class="${cls}">${esc(msg)}</span>`;
  }).join("\n");
  return header({ title: "Log", sub: "What the app has been doing, newest at the bottom." }) +
    `<div class="log" id="logbox">${lines || "Nothing yet."}</div>`;
};
after.log = () => { const b = $("#logbox"); if (b) b.scrollTop = b.scrollHeight; };

// ------------------------------------------------------------------ clicks, buttons, dialogs
main.addEventListener("click", e => {
  const f = e.target.closest("[data-filter]");
  if (f) { state.filter = f.dataset.filter; render(); return; }
  const fa = e.target.closest("[data-fold-all]");
  if (fa) { main.querySelectorAll("[data-fold]").forEach(b => toggleFold(b, fa.dataset.foldAll === "1")); return; }
  if (e.target.closest("a")) return;                  // links do their own thing
  const hd = e.target.closest(".carbox-hd");
  if (hd) { toggleFold(hd.closest("[data-fold]")); return; }
  const go = e.target.closest("[data-href]");
  if (go) location.hash = go.dataset.href;
});
main.addEventListener("keydown", e => {
  if ((e.key === "Enter" || e.key === " ") && e.target.classList.contains("carbox-hd")) {
    e.preventDefault();
    toggleFold(e.target.closest("[data-fold]"));
  }
});

function toast(msg, kind = "info", ms = 4000) {
  const t = $("#toast");
  t.className = "toast " + kind;
  t.innerHTML = ico(kind === "ok" ? "check" : kind === "err" ? "alert" : "info") + `<span>${esc(msg)}</span>`;
  void t.offsetWidth;
  t.classList.add("show");
  clearTimeout(toast.h);
  toast.h = setTimeout(() => t.classList.remove("show"), ms);
}

function confirmBox(title, text, ok = "OK") {
  return new Promise(resolve => {
    const wrap = document.createElement("div");
    wrap.className = "modal-wrap";
    wrap.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><h3>${esc(title)}</h3><p>${esc(text)}</p>
      <div class="modal-actions"><button class="btn ghost" data-v="0">Cancel</button><button class="btn primary" data-v="1">${esc(ok)}</button></div></div>`;
    document.body.appendChild(wrap);
    requestAnimationFrame(() => wrap.classList.add("show"));
    const done = v => {
      document.removeEventListener("keydown", key);
      wrap.classList.remove("show");
      setTimeout(() => wrap.remove(), 200);
      resolve(v);
    };
    const key = e => { if (e.key === "Escape") done(false); };
    document.addEventListener("keydown", key);
    wrap.addEventListener("click", e => {
      const b = e.target.closest("[data-v]");
      if (b) done(b.dataset.v === "1");
      else if (e.target === wrap) done(false);
    });
    wrap.querySelector('[data-v="1"]').focus();
  });
}

$("#export").addEventListener("click", async () => {
  const b = $("#export");
  if (b.disabled) return;
  b.disabled = true;
  b.classList.add("busy");
  toast("Building the Excel file…", "info", 20000);
  try {
    const r = await api("export", {}, "POST");
    toast(r.message || "Done.", r.ok === false ? "err" : "ok", 6000);
  } catch (e) {
    toast("Couldn't export: " + e.message, "err", 6000);
  } finally {
    b.disabled = false;
    b.classList.remove("busy");
  }
});

$("#quit").addEventListener("click", async () => {
  if (!await confirmBox("Quit Baron Lap Lab?", "Laps are only recorded while the app is open.", "Quit")) return;
  state.stopped = true;
  try { await api("quit", {}, "POST"); } catch (e) { }
  document.body.innerHTML = `<div class="stopped"><div><div class="hero-ring" style="margin:0 auto">${ico("power")}</div>
    <h1>Baron Lap Lab has stopped</h1><p class="sub">You can close this window.</p></div></div>`;
  setTimeout(() => window.close(), 500);
});

render();
poll();
