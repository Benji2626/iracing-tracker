// Baron Lap Lab: the app window. Pages are drawn from data the tracker sends (see tracker/views.py).
"use strict";
const TOKEN = new URLSearchParams(location.search).get("t") || "";
const $ = s => document.querySelector(s);
const main = $("#main");
const COLORS = { "Sports Car": "#3b82f6", "Formula": "#f0464b" };
const OTHER = ["#14b8a6", "#f08a24", "#a78bfa", "#94a3b8"];

// ------------------------------------------------------------------ helpers
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
function lt(sec) {               // lap time 1:23.456
  if (sec == null) return "—";
  const m = Math.floor(sec / 60), s = sec - m * 60;
  return `${m}:${s.toFixed(3).padStart(6, "0")}`;
}
const sec3 = v => v == null ? "—" : v.toFixed(3);
const signed = (v, d = 3) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "±") + Math.abs(v).toFixed(d);
const pct = v => v == null ? "—" : Math.round(v * 100) + "%";
const int = v => v == null ? "—" : Math.round(v).toLocaleString();
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function dshort(iso) { if (!iso) return "—"; const [y, m, d] = iso.slice(0, 10).split("-"); return `${MONTHS[+m - 1]} ${+d}`; }
function dlong(iso) { if (!iso) return "—"; const [y, m, d] = iso.slice(0, 10).split("-"); return `${MONTHS[+m - 1]} ${+d}, ${y}`; }
function catClass(c) { return c === "Sports Car" ? "sc" : c === "Formula" ? "f" : "o"; }
const catPill = c => `<span class="cat cat-${catClass(c)}">${esc(c)}</span>`;
const lic = (l, sr) => l ? `<span class="lic lic-${esc(l)}">${esc(l)}</span>${sr != null ? " " + sr.toFixed(2) : ""}` : "—";
const catColor = (c, i = 0) => COLORS[c] || OTHER[i % OTHER.length];
const finTxt = r => r.finished ? "P" + r.finished : r.outcome === "DNF" ? "DNF" : "—";
const tile = (k, v, s = "", cls = "") => `<div class="tile"><div class="k">${k}</div><div class="v ${cls}">${v}</div>${s ? `<div class="s">${s}</div>` : ""}</div>`;
const enc = encodeURIComponent;

async function api(name, params = {}, method = "GET") {
  const q = new URLSearchParams(params).toString();
  const r = await fetch(`/api/${name}${q ? "?" + q : ""}`, { method, headers: { "X-Token": TOKEN } });
  if (!r.ok) throw new Error(`${r.status}`);
  return r.json();
}
function toast(msg, ms = 3500) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("show"), ms);
}

// ------------------------------------------------------------------ state + routing
const state = { live: null, version: -1, all: null, cache: {}, route: "", filter: "All" };
const pages = {};

function route() {
  const h = location.hash.replace(/^#\/?/, "") || "live";
  const [page, ...rest] = h.split("/");
  return { page, arg: rest.length ? decodeURIComponent(rest.join("/")) : null };
}

async function render() {
  const { page, arg } = route();
  document.querySelectorAll("[data-nav]").forEach(a => a.classList.toggle("on",
    a.dataset.nav === page || (a.dataset.nav === "sessions" && page === "session") || (a.dataset.nav === "practice" && page === "laps") ||
    (a.dataset.nav === "tracks" && page === "track") || (a.dataset.nav === "series" && page === "serie")));
  const fn = pages[page] || pages.live;
  const key = page + "|" + (arg || "");
  const scroll = state.route === key ? main.scrollTop : 0;
  state.route = key;
  try {
    const html = await fn(arg);
    if (html != null) { main.innerHTML = html; main.scrollTop = scroll; }
  } catch (e) {
    main.innerHTML = `<div class="empty">Couldn't load this page (${esc(e.message)}).</div>`;
  }
}
window.addEventListener("hashchange", () => { state.route = ""; render(); });

async function all() {
  if (!state.all) state.all = await api("all");
  return state.all;
}
async function cached(name, params) {
  const k = name + JSON.stringify(params);
  if (!(k in state.cache)) state.cache[k] = await api(name, params);
  return state.cache[k];
}

// poll the tracker: live data every 250 ms; when a lap is saved, refresh the history pages
async function poll() {
  try {
    const live = await api("live");
    state.live = live;
    const st = $("#status");
    st.className = "status " + (live.connected ? "on" : "wait");
    st.querySelector(".status-text").textContent = live.error ? "Not recording: see Log" : live.demo ? "Demo data" :
      live.connected ? "Connected to iRacing" : "Waiting for iRacing";
    if (live.error) st.className = "status";
    if (live.version !== state.version) {
      const first = state.version === -1;
      state.version = live.version; state.all = null; state.cache = {};
      if (!first || route().page !== "live") await render();
    }
    if (route().page === "live") drawLive();
  } catch (e) {
    $("#status").className = "status";
    $("#status .status-text").textContent = "Tracker stopped";
  }
  setTimeout(poll, route().page === "live" ? 250 : 1000);
}

// ------------------------------------------------------------------ LIVE
let liveSession = null, liveSessionId = null, timerBase = null;

pages.live = async () => {
  main.innerHTML = '<div id="live"></div>';
  liveSessionId = null;
  drawLive();
  return null;
};

async function drawLive() {
  const el = $("#live");
  if (!el || !state.live) return;
  const L = state.live, cur = L.live;
  if (!L.connected && !L.demo) {
    el.innerHTML = `<div class="wait-card"><span class="pulse"></span><div class="big">Waiting for iRacing</div>
      <div class="muted">Open iRacing and get in the car. Every lap is recorded automatically.<br>
      Your history is in the menu on the left.</div></div>`;
    return;
  }
  if (!cur) {
    el.innerHTML = `<div class="wait-card"><span class="pulse"></span><div class="big">${L.demo ? "Demo mode" : "Connected"}</div>
      <div class="muted">${L.demo ? "This window shows made-up example data. Look around the pages on the left." :
        "Waiting for a session to load…"}</div></div>`;
    return;
  }
  const s = cur.session;
  if (s.id !== liveSessionId || liveSession?._v !== state.version) {
    liveSessionId = s.id;
    liveSession = await api("session", { id: s.id }).catch(() => null);
    if (liveSession) liveSession._v = state.version;
  }
  const ses = liveSession || { laps: [], session: {} };
  const bestSec = ses.session.best_sectors || [null, null, null];
  const last = cur.last_lap;

  // current lap timer: count up smoothly between polls
  timerBase = cur.lap ? { elapsed: cur.lap.elapsed, at: performance.now(), running: cur.on_track } : null;
  const secBox = (i, v) => {
    let cls = "";
    if (v != null && bestSec[i] != null) cls = v <= bestSec[i] ? "green" : "yellow";
    return `<div class="sec ${cls}"><div class="k">S${i + 1}</div><div class="v">${v != null ? sec3(v) : "—"}</div></div>`;
  };
  const lapState = !cur.lap ? `<span class="pill">${cur.on_pit_road ? "In the pits" : cur.on_track ? "Out lap" : "In the garage"}</span>` :
    cur.lap.invalid ? `<span class="pill invalid">Invalid · ${esc(cur.lap.invalid)}</span>` : `<span class="pill valid">Valid so far</span>`;

  let lastHtml = `<div class="muted" style="padding:22px 0">No laps finished yet this session.</div>`;
  if (last) {
    const cls = !last.valid ? "inv" : last.new_record ? "rec" : last.session_best ? "fast" : "";
    const vsBest = last.prev_best != null ? last.time - last.prev_best : null;
    const vsRec = last.prev_record != null ? last.time - last.prev_record : null;
    lastHtml = `${last.new_record ? '<div class="banner rec">★ New record! ' + signed(vsRec) + " s</div>" : ""}
      <div class="last ${cls}">${lt(last.time)}</div>
      <div class="deltas">
        <span><b>vs session best</b><span class="${vsBest < 0 ? "good" : vsBest > 0 ? "warn" : ""}">${signed(vsBest)}</span></span>
        <span><b>vs record</b><span class="${vsRec < 0 ? "good" : vsRec > 0 ? "warn" : ""}">${signed(vsRec)}</span></span>
      </div>
      <div>${last.valid ? '<span class="pill valid">Valid</span>' : `<span class="pill invalid">Invalid · ${esc(last.reason)}</span>`}
        ${last.session_best && !last.new_record && last.valid ? ' <span class="pill valid">Session best</span>' : ""}</div>
      <div class="secs" style="margin-top:12px">${last.sectors.map((v, i) => {
        let c = ""; if (v != null && bestSec[i] != null && last.valid) c = v <= bestSec[i] ? "green" : "yellow";
        return `<div class="sec ${c}"><div class="k">S${i + 1}</div><div class="v">${v != null ? sec3(v) : "—"}</div></div>`;
      }).join("")}</div>`;
  }

  const sr = ses.session;
  const focus = sr.focus ? `<div class="focus">Work on <b>Sector ${sr.focus.sector}</b>: on average you lose <b>${sec3(sr.focus.loss)} s</b> there compared with your best sector this session.</div>` : "";
  const race = ses.race;
  const raceTiles = race ? `<h2>Race</h2><div class="tiles">${tile("Strength of field", int(race.sof))}${tile("Field", int(race.field_size))}
      ${tile("Qualified", race.qualified ? "P" + race.qualified : "—")}${tile("Finished", finTxt(race))}
      ${tile("Incidents", race.incidents ?? "—")}${tile("iRating", race.ir_change != null ? signed(race.ir_change, 0) : "—", race.ir_status === "Estimated" ? "estimate" : "")}</div>` : "";

  const rows = [...ses.laps].reverse().map(l => lapRow(l)).join("");
  el.innerHTML = `
    <div class="live-head">${catPill(s.category)} <span class="pill">${esc(s.type)}</span>
      <span class="car">${esc(s.car)}</span><span class="trk">${esc(s.track)}</span>
      ${s.series ? `<span class="pill">${esc(s.series)}</span>` : ""}
      <span style="margin-left:auto" class="muted">${s.lic ? lic(s.lic, s.sr) : ""} ${s.ir ? " · iRating " + int(s.ir) : ""}</span></div>
    <div class="live-grid">
      <div class="timer-card"><div class="lbl"><span>Current lap${cur.lap ? " · Lap " + cur.lap.number : ""}</span>${lapState}</div>
        <div class="timer ${cur.lap ? "" : "idle"}" id="timer">${cur.lap ? lt(cur.lap.elapsed) : "–:––.–––"}</div>
        <div class="secs">${[0, 1, 2].map(i => secBox(i, cur.lap ? cur.lap.sectors[i] : null)).join("")}</div></div>
      <div class="timer-card"><div class="lbl"><span>Last lap${last ? " · Lap " + last.number : ""}</span></div>${lastHtml}</div>
    </div>
    <div class="tiles" style="margin-top:14px">
      ${tile("Session best", lt(s.best), "", "t")}
      ${tile("Record", lt(s.record), s.record_before == null ? "first visit" : "car + track", "t")}
      ${tile("Theoretical best", lt(sr.theoretical), "best sectors combined", "t")}
      ${tile("Laps", `${sr.valid ?? 0} <span class="muted" style="font-size:15px">/ ${sr.laps ?? 0} valid</span>`)}
      ${tile("Gap to record", s.best != null && s.record != null ? signed(s.best - s.record) : "—", "session best", "t")}
    </div>${focus}${raceTiles}
    <h2>This session</h2>
    ${rows ? `<div class="tbl">${lapTable(rows)}</div>` : '<div class="empty">Laps appear here as you finish them.</div>'}`;
}

// smooth running timer
(function tickTimer() {
  const t = $("#timer");
  if (t && timerBase && timerBase.running) t.textContent = lt(timerBase.elapsed + (performance.now() - timerBase.at) / 1000);
  requestAnimationFrame(tickTimer);
})();

function lapTable(rows, withGap = true) {
  return `<table><thead><tr><th>Lap</th><th class="r">Time</th><th class="r">S1</th><th class="r">S2</th><th class="r">S3</th>
    ${withGap ? '<th class="r">Gap</th>' : ""}<th>Status</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function lapRow(l, withGap = true) {
  const cls = !l.valid ? "inv" : "";
  const tcls = l.record ? "rec" : l.fastest ? "fast" : "";
  const secs = l.sectors.map((v, i) => `<td class="r t ${l.best_sector[i] ? "secbest" : ""}">${sec3(v)}</td>`).join("");
  const status = l.valid ? (l.record ? '<span class="pill rec">★ Current record</span>' : l.fastest ? '<span class="pill valid">Fastest lap</span>' : "")
    : `<span class="pill invalid">${esc(l.reason || "Invalid")}</span>`;
  return `<tr class="${cls}"><td>${l.lap}</td><td class="r t ${tcls}">${lt(l.time)}</td>${secs}
    ${withGap ? `<td class="r t">${l.gap ? signed(l.gap) : ""}</td>` : ""}<td>${status}</td></tr>`;
}

// ------------------------------------------------------------------ DASHBOARD
pages.dashboard = async () => {
  const A = await all(), D = A.dashboard, T = D.totals;
  const cards = D.ratings.map((r, i) => {
    const h = D.ir_history[r.category] || [];
    const chart = h.length > 1 ? lineChart(h.map(p => dshort(p.date)), [{ name: "iRating", color: catColor(r.category, i),
      values: h.map(p => p.value) }], { fmt: v => Math.round(v) }) : "";
    return `<div class="tile rating-card ${catClass(r.category)}">
      <div class="k">${esc(r.category)}</div>
      <div class="rating-row"><div><div class="big">${int(r.ir)}</div><div class="s muted">iRating${r.estimated ? " (estimate)" : ""}</div></div>
        <div><div class="big" style="font-size:26px">${lic(r.lic, r.sr)}</div><div class="s muted">License · SR</div></div></div>
      <div class="rating-row" style="font-size:13px;color:var(--muted)">
        <span>Races <b style="color:var(--text)">${r.races}</b></span><span>Avg finish <b style="color:var(--text)">${r.avg_finish ?? "—"}</b></span>
        <span>Avg incidents <b style="color:var(--text)">${r.avg_incidents ?? "—"}</b></span></div>
      ${r.ir == null ? '<div class="s muted" style="margin-top:8px">Your ratings appear after your first official session (test drives don\'t report them).</div>' : ""}${chart}</div>`;
  }).join("");
  const lpdCats = [...new Set(D.laps_per_day.flatMap(r => Object.keys(r).filter(k => k !== "date")))];
  const lpd = barChart(D.laps_per_day.map(r => dshort(r.date)),
    lpdCats.map((c, i) => ({ name: c, color: catColor(c, i), values: D.laps_per_day.map(r => r[c] || 0) })), { stacked: true });
  const vbs = barChart(D.valid_by_session.map(r => dshort(r.date)),
    [{ name: "Valid laps", color: "#14b8a6", colors: D.valid_by_session.map(r => catColor(r.category)),
       values: D.valid_by_session.map(r => r.valid_pct * 100) }], { max: 100, fmt: v => Math.round(v) + "%" });
  const gaps = barChart(D.race_gaps.map(r => dshort(r.date)),
    [{ name: "Gap to fastest lap", color: "#f0464b", values: D.race_gaps.map(r => r.gap) }], { fmt: v => v.toFixed(2) + " s" });

  const recent = D.recent.map(r => sessionRow(r)).join("");
  return `<h1>Dashboard</h1><p class="sub">Your ratings, practice and progress at a glance.</p>
    <div class="two" style="align-items:start">${cards || '<div class="empty">Ratings appear after your first session.</div>'}</div>
    <h2>Practice</h2>
    <div class="tiles">${tile("Laps logged", int(T.laps))}${tile("Valid laps", pct(T.valid_pct))}${tile("Sessions", int(T.sessions))}
      ${tile("Test drive / time attack", int(T.practice))}${tile("Records broken", int(T.records_broken))}${tile("Car + track combos", int(T.combos))}</div>
    <div class="two" style="margin-top:14px">
      <div class="panel"><h3>Laps driven per day</h3>${lpd}</div>
      <div class="panel"><h3>Clean driving: valid laps per session</h3>${vbs}</div>
      <div class="panel"><h3>Race pace: your gap to the race's fastest lap</h3>${D.race_gaps.length ? gaps : '<div class="muted">Shows after your first official race.</div>'}</div>
    </div>
    <h2>Recent sessions</h2>
    ${recent ? `<div class="tbl">${sessionTable(recent)}</div>` : '<div class="empty">No sessions yet. Go drive!</div>'}`;
};

function sessionTable(rows) {
  return `<table><thead><tr><th>Date</th><th>Type</th><th>Car</th><th>Track</th><th class="r">Laps</th><th class="r">Valid</th>
    <th class="r">Best lap</th><th class="r">Theoretical</th><th class="r">Consistency</th><th>Work on</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function sessionRow(r) {
  return `<tr class="click" onclick="location.hash='#/session/${r.id}'"><td>${dlong(r.date)}</td><td>${esc(r.type)}${r.finished || r.outcome === "DNF" ? " · " + finTxt(r) : ""}</td>
    <td>${catPill(r.category)} ${esc(r.car_short)}</td><td>${esc(r.track_short)}</td><td class="r">${r.laps}</td><td class="r">${pct(r.valid_pct)}</td>
    <td class="r t ${r.holds_record ? "rec" : ""}">${lt(r.best)}${r.holds_record ? " ★" : ""}</td><td class="r t">${lt(r.theoretical)}</td>
    <td class="r t">${r.consistency != null ? "± " + sec3(r.consistency) : "—"}</td>
    <td>${r.focus ? `<span class="warn">Sector ${r.focus.sector}</span> <span class="muted">(${sec3(r.focus.loss)} s)</span>` : "—"}</td></tr>`;
}

// ------------------------------------------------------------------ SESSIONS
pages.sessions = async () => {
  const A = await all();
  const cats = ["All", ...new Set(A.sessions.map(s => s.category))];
  const rows = A.sessions.filter(s => state.filter === "All" || s.category === state.filter).map(sessionRow).join("");
  return `<h1>Sessions</h1><p class="sub">Every session, newest first. Click one to see every lap.</p>
    <div class="chips">${cats.map(c => `<button class="chip ${state.filter === c ? "on" : ""}" onclick="state.filter='${esc(c)}';render()">${esc(c)}</button>`).join("")}</div>
    ${rows ? `<div class="tbl">${sessionTable(rows)}</div>` : '<div class="empty">No sessions yet.</div>'}`;
};

pages.session = async id => {
  const S = await cached("session", { id });
  if (!S) return '<div class="empty">Session not found.</div>';
  const s = S.session;
  const labels = S.laps.map(l => "Lap " + l.lap);
  const chart = lineChart(labels, [{ name: "Lap time", color: catColor(s.category),
      values: S.laps.map(l => l.time),
      pointColors: S.laps.map(l => !l.valid ? "#5b6577" : l.record ? "#b26bff" : l.fastest ? "#2fd36b" : null) }],
    { fmt: v => lt(v) });
  const loss = s.focus ? barChart(["Sector 1", "Sector 2", "Sector 3"], [{ name: "Avg time lost", color: "#f08a24",
    colors: s.sector_loss.map((v, i) => s.focus && s.focus.sector === i + 1 ? "#f08a24" : "#7a5226"), values: s.sector_loss }],
    { fmt: v => v.toFixed(3) + " s" }) : '<div class="muted">Needs at least two valid laps with sector times.</div>';
  const R = S.race;
  const race = R ? `<h2>Race result</h2><div class="tiles">${tile("Finished", finTxt(R), R.qualified ? "started P" + R.qualified : "")}
      ${tile("Places gained", R.gained != null ? signed(R.gained, 0) : "—")}${tile("Strength of field", int(R.sof), R.field_size ? R.field_size + " cars" : "")}
      ${tile("Incidents", R.incidents ?? "—")}${tile("iRating", R.ir_after ? int(R.ir_after) : "—", R.ir_change != null ? signed(R.ir_change, 0) + (R.ir_status === "Estimated" ? " (estimate)" : "") : "")}
      ${tile("Safety Rating", R.sr_after != null ? R.sr_after.toFixed(2) : R.sr_before != null ? R.sr_before.toFixed(2) : "—", R.sr_after != null && R.sr_before != null ? signed(R.sr_after - R.sr_before, 2) : "")}</div>
      ${R.fastest_time ? `<div class="panel" style="margin-top:12px"><h3>Race's fastest lap</h3>
      <div style="font-size:18px"><span class="t ${R.fastest_is_me ? "rec" : ""}" style="font-weight:700">${lt(R.fastest_time)}</span>
        by <b>${esc(R.fastest_is_me ? "you!" : R.fastest_by || "—")}</b> ${R.fastest_is_me ? "" : `<span class="muted">· ${lic(R.fastest_lic, R.fastest_sr)} · iRating ${int(R.fastest_ir)}</span>`}</div>
      ${R.gap != null && !R.fastest_is_me ? `<div class="muted" style="margin-top:4px">Your best was ${lt(R.my_best)}, ${signed(R.gap)} s off.</div>` : ""}</div>` : ""}` : "";
  return `<div class="crumbs"><a href="#/sessions">Sessions</a> › <a href="#/track/${enc(s.track)}">${esc(s.track_short)}</a></div>
    <h1>${esc(s.car)}</h1><p class="sub">${catPill(s.category)} ${esc(s.type)} at ${esc(s.track)} · ${dlong(s.started_at)}${s.series ? " · " + esc(s.series) : ""}</p>
    <div class="tiles">${tile("Best lap", lt(s.best), s.holds_record ? "★ current record" : "", "t")}${tile("Theoretical best", lt(s.theoretical), "", "t")}
      ${tile("Average lap", lt(s.average), "valid laps", "t")}${tile("Consistency", s.consistency != null ? "± " + sec3(s.consistency) : "—", "seconds", "t")}
      ${tile("Laps", s.laps)}${tile("Valid", pct(s.valid_pct), `${s.valid} of ${s.laps}`)}${tile("Record", lt(S.record), "car + track", "t")}</div>
    ${s.focus ? `<div class="focus">Work on <b>Sector ${s.focus.sector}</b>: on average you lost <b>${sec3(s.focus.loss)} s</b> there compared with your best sector.</div>` : ""}
    ${race}
    <div class="two" style="margin-top:14px"><div class="panel"><h3>Lap times (gray = invalid)</h3>${chart}</div>
      <div class="panel"><h3>Where you lose time: avg sector vs your best</h3>${loss}</div></div>
    <h2>Every lap</h2><div class="tbl">${lapTable(S.laps.map(l => lapRow(l)).join(""))}</div>`;
};

// ------------------------------------------------------------------ TEST DRIVES (laps by car) + OFFICIAL RACES
const lapCell = l => `<div class="cell ${!l.valid ? "inv" : l.record ? "rec" : l.fastest ? "fast" : ""}" title="${l.valid ? "" : esc(l.reason || "Invalid")}">
    <span class="n">${l.lap}</span><span>${lt(l.time)}</span></div>`;
const LEGEND = `<span style="color:var(--purple)">Purple</span> = current record · <span class="good">green</span> = fastest lap of the session ·
    <span class="muted"><i>gray</i></span> = invalid (hover for why). Click a column's header to see that session in full.`;
// one column of laps for a session; `top` is the first line of its header
function sessionColumn(c, top) {
  const s = c.session;
  return `<div class="trackcol"><div class="track-hd" onclick="location.hash='#/session/${s.id}'" style="cursor:pointer">
      ${top}<div class="t ${s.holds_record ? "track-rec" : "ses-best"}">${lt(s.best)}</div>
      <div class="meta">${s.laps ? `${s.valid} of ${s.laps} valid` : "No laps"}</div></div>${c.laps.map(lapCell).join("")}</div>`;
}

// Boxes you can fold up by clicking their header. Which ones are folded is remembered on this PC.
const folded = new Set((() => { try { return JSON.parse(localStorage.getItem("folded") || "[]"); } catch (e) { return []; } })());
function saveFolded() { try { localStorage.setItem("folded", JSON.stringify([...folded])); } catch (e) { } }
function foldBox(key, cls, head, summary, body) {
  return `<section class="carbox ${cls} ${folded.has(key) ? "folded" : ""}" data-fold="${esc(key)}">
    <div class="carbox-hd" title="Click to fold or unfold"><span class="chev">▾</span>${head}</div>${summary}
    <div class="trackcols">${body}</div></section>`;
}
const foldButtons = () => `<div class="chips"><button class="chip" data-fold-all="1">Collapse all</button>
  <button class="chip" data-fold-all="0">Expand all</button></div>`;
main.addEventListener("click", e => {
  const all = e.target.closest("[data-fold-all]");
  if (all) {
    main.querySelectorAll("[data-fold]").forEach(box => {
      const fold = all.dataset.foldAll === "1";
      box.classList.toggle("folded", fold);
      fold ? folded.add(box.dataset.fold) : folded.delete(box.dataset.fold);
    });
    return saveFolded();
  }
  const hd = e.target.closest(".carbox-hd");
  if (!hd || e.target.closest("a")) return;            // links in the header still work
  const box = hd.closest("[data-fold]");
  if (!box) return;
  const key = box.dataset.fold;
  box.classList.toggle("folded") ? folded.add(key) : folded.delete(key);
  saveFolded();
});

pages.practice = async () => {
  const cols = await cached("laps", {});
  if (!cols.length) return '<h1>Test Drives</h1><div class="empty">No test drive laps yet.</div>';
  // group sessions: car (in the order you first drove them) → track (first visit first) → sessions
  const cars = new Map();
  for (const c of cols) {
    const s = c.session;
    if (!cars.has(s.car)) cars.set(s.car, { s, tracks: new Map() });
    const tracks = cars.get(s.car).tracks;
    if (!tracks.has(s.track)) tracks.set(s.track, []);
    tracks.get(s.track).push(c);
  }
  const html = [...cars.values()].map(({ s: first, tracks }) => {
    // one column per session; sessions at the same track sit together, oldest first
    const sesCols = [...tracks.values()].flat().map(c => sessionColumn(c,
      `<a href="#/track/${enc(c.session.track)}" onclick="event.stopPropagation()">${esc(c.session.track_short)}</a>
       <div class="meta">${dshort(c.session.date)} · ${esc(c.session.type)}</div>`)).join("");
    const n = [...tracks.values()].flat().length;
    // shown when the box is folded: your record at each track with this car
    const recs = [...tracks.values()].map(list => {
      const rec = list.flatMap(c => c.laps).find(l => l.record);
      return rec ? `<span>${esc(list[0].session.track_short)} <b class="t rec-text">${lt(rec.time)}</b></span>` : "";
    }).filter(Boolean).join("");
    return foldBox("car:" + first.car, catClass(first.category),
      `<span class="name">${esc(first.car)}</span>${catPill(first.category)}
       <span class="muted" style="margin-left:auto">${n} session${n === 1 ? "" : "s"} · ${tracks.size} track${tracks.size === 1 ? "" : "s"}</span>`,
      recs ? `<div class="fold-summary">${recs}</div>` : "", sesCols);
  }).join("");
  return `<h1>Test Drives</h1><p class="sub">Test drives and time attack: a box for each car, with a column for each session.
    ${LEGEND}</p>${foldButtons()}${html}`;
};
pages.laps = pages.practice;

pages.official = async () => {
  const events = await cached("official", {});
  if (!events.length) return '<h1>Official Races</h1><div class="empty">Your official races show up here: practice, qualifying and the race, together.</div>';
  const html = events.map(e => {
    const R = e.race;
    const chips = R ? [
      `<span class="pill ${R.outcome === "DNF" ? "invalid" : R.finished && R.finished <= 3 ? "rec" : ""}">${R.qualified ? "P" + R.qualified + " → " : ""}${finTxt(R)}${R.field_size ? " of " + R.field_size : ""}</span>`,
      R.sof ? `<span class="pill">SoF ${int(R.sof)}</span>` : "",
      R.incidents != null ? `<span class="pill">${R.incidents}x</span>` : "",
      R.ir_change != null ? `<span class="pill ${R.ir_change > 0 ? "valid" : R.ir_change < 0 ? "invalid" : ""}">iR ${signed(R.ir_change, 0)}${R.ir_status === "Estimated" ? "*" : ""}</span>` : "",
    ].join(" ") : '<span class="pill">No race</span>';
    const cols = e.sessions.map(c => sessionColumn(c,
      `<b>${esc(c.session.type.replace("Official ", ""))}</b><div class="meta">${esc(c.session.track_short)}</div>`)).join("");
    return foldBox(`race:${e.date}|${e.car}|${e.track}|${e.sessions[0].session.id}`, catClass(e.category),
      `<div><div class="name">${e.series ? `<a href="#/series/${enc(e.series)}" style="text-decoration:none">${esc(e.series)}</a>` : "Official session"}</div>
         <div class="muted" style="font-size:13px">${dlong(e.date)} · ${esc(e.car)} · <a href="#/track/${enc(e.track)}">${esc(e.track)}</a></div></div>
       <div style="margin-left:auto;display:flex;gap:6px;flex-wrap:wrap">${chips}</div>`, "", cols);
  }).join("");
  return `<h1>Official Races</h1><p class="sub">Each race event in its own box: practice, qualifying and the race, with your result.
    ${LEGEND}</p>${foldButtons()}${html}<p class="muted" style="font-size:12px">* estimate, replaced with the real number at your next official session.</p>`;
};

// ------------------------------------------------------------------ TRACKS
pages.tracks = async () => {
  const A = await all();
  if (!A.tracks.length) return '<h1>Tracks</h1><div class="empty">No tracks yet.</div>';
  return `<h1>Tracks</h1><p class="sub">Every track you've driven, with a section for each car.</p><div class="cards">${A.tracks.map(t =>
    `<a class="card" href="#/track/${enc(t.track)}"><div class="title">${esc(t.track)}</div>
      <div class="big t" style="color:var(--purple)">${lt(t.best)}</div><div class="muted">${esc(t.best_car || "")}</div>
      <div class="muted" style="margin-top:8px">${t.cars} car${t.cars === 1 ? "" : "s"} · ${t.laps} laps · last ${dshort(t.last_visit)}</div></a>`).join("")}</div>`;
};

pages.track = async name => {
  const T = await cached("track", { name });
  if (!T) return '<div class="empty">Track not found.</div>';
  const t = T.totals;
  const cars = T.cars.map(c => {
    const labels = c.lap_series.map((p, i) => i + 1);
    const chart = lineChart(labels, [
      { name: "Valid lap", color: catColor(c.category), values: c.lap_series.map(p => p.time), dots: c.lap_series.length <= 60 },
      { name: "5-lap average", color: "#f5c542", values: c.lap_series.map(p => p.avg), dashed: true, dots: false }], { fmt: v => lt(v) });
    const loss = c.focus ? barChart(["Sector 1", "Sector 2", "Sector 3"], [{ name: "Avg time lost", color: "#f08a24",
      colors: c.sector_loss.map((v, i) => c.focus && c.focus.sector === i + 1 ? "#f08a24" : "#7a5226"), values: c.sector_loss }],
      { fmt: v => v.toFixed(3) + " s" }) : '<div class="muted">Needs at least two valid laps with sector times.</div>';
    return `<div class="car-head ${catClass(c.category) === "f" ? "f" : ""}"><span class="name">${esc(c.car)}</span>${catPill(c.category)}</div>
      <div class="tiles">${tile("Record", lt(c.record), "", "t")}${tile("Theoretical best", lt(c.theoretical), "best sectors ever", "t")}
        ${tile("Laps", c.laps)}${tile("Valid", pct(c.valid_pct))}${tile("Sessions", c.sessions.length)}
        ${tile("Improvement", c.improvement ? "−" + sec3(c.improvement) : "—", "first session → now", "t")}${tile("Records broken", c.broken)}</div>
      ${c.focus ? `<div class="focus">Work on <b>Sector ${c.focus.sector}</b>: on average you lose <b>${sec3(c.focus.loss)} s</b> there.</div>` : ""}
      <div class="two" style="margin-top:12px"><div class="panel"><h3>Every valid lap (lower = faster)</h3>${chart}</div>
        <div class="panel"><h3>Where you lose time</h3>${loss}</div></div>
      <div class="tbl" style="margin-top:12px">${sessionTable(c.sessions.map(sessionRow).join(""))}</div>`;
  }).join("");
  return `<div class="crumbs"><a href="#/tracks">Tracks</a></div><h1>${esc(T.track)}</h1>
    <p class="sub">Every car you've driven here, fastest first.</p>
    <div class="tiles">${tile("Fastest lap", lt(t.best), esc(t.best_car || ""), "t")}${tile("Cars driven", t.cars)}${tile("Laps", t.laps)}
      ${tile("Valid", pct(t.valid_pct))}${tile("Sessions", t.sessions)}${tile("Last visit", dshort(t.last_visit))}</div>${cars}`;
};

// ------------------------------------------------------------------ SERIES
pages.series = async name => {
  if (name) return pages.serie(name);
  const A = await all();
  if (!A.series.length) return '<h1>Series</h1><div class="empty">Official series show up here after your first official race.</div>';
  return `<h1>Series</h1><p class="sub">Every official series you've raced.</p><div class="cards">${A.series.map(s =>
    `<a class="card" href="#/series/${enc(s.series)}"><div class="title">${esc(s.series)}</div>
      <div style="margin-top:6px">${catPill(s.category)}</div>
      <div class="muted" style="margin-top:8px">${s.races} race${s.races === 1 ? "" : "s"} · best finish ${s.best_finish ? "P" + s.best_finish : "—"} ·
      iRating <span class="${s.ir_change > 0 ? "good" : s.ir_change < 0 ? "bad" : ""}">${signed(s.ir_change, 0)}</span></div></a>`).join("")}</div>`;
};

pages.serie = async name => {
  const S = await cached("series", { name });
  if (!S) return '<div class="empty">Series not found.</div>';
  const t = S.totals, races = [...S.races].reverse();
  const labels = races.map(r => dshort(r.date));
  const ir = lineChart(["Start", ...labels], [{ name: "iRating", color: catColor(S.category),
    values: [races[0]?.ir_before ?? null, ...races.map(r => r.ir_after)] }], { fmt: v => Math.round(v) });
  const pos = barChart(labels, [{ name: "Qualified", color: "#64748b", values: races.map(r => r.qualified) },
    { name: "Finished", color: catColor(S.category), values: races.map(r => r.finished) }],
    { fmt: v => Number.isInteger(v) ? "P" + v : "" });
  const rows = S.races.map(r => `<tr class="click" onclick="location.hash='#/session/${r.id}'"><td>${dlong(r.date)}</td><td>${esc(r.track_short || r.track)}</td>
      <td>${esc(r.car)}</td><td class="r">${int(r.sof)}</td><td class="r">${r.qualified ? "P" + r.qualified : "—"}</td><td class="r">${finTxt(r)}</td>
      <td class="r ${r.gained > 0 ? "good" : r.gained < 0 ? "bad" : ""}">${r.gained != null ? signed(r.gained, 0) : "—"}</td><td class="r">${r.incidents ?? "—"}</td>
      <td class="r ${r.ir_change > 0 ? "good" : r.ir_change < 0 ? "bad" : ""}">${r.ir_change != null ? signed(r.ir_change, 0) : "—"}${r.ir_status === "Estimated" ? "*" : ""}</td>
      <td class="r t">${lt(r.my_best)}</td><td class="r t">${lt(r.fastest_time)}</td><td>${esc(r.fastest_is_me ? "You" : r.fastest_by || "—")}</td>
      <td class="r t">${r.gap != null ? signed(r.gap) : "—"}</td></tr>`).join("");
  return `<div class="crumbs"><a href="#/series">Series</a></div><h1>${esc(S.series)}</h1><p class="sub">${catPill(S.category)} Every race you've run in this series.</p>
    <div class="tiles">${tile("Races", t.races)}${tile("Best finish", t.best_finish ? "P" + t.best_finish : "—")}${tile("Avg finish", t.avg_finish ?? "—")}
      ${tile("Avg strength of field", int(t.avg_sof))}${tile("iRating gained", signed(t.ir_change, 0))}${tile("Avg incidents", t.avg_incidents ?? "—")}</div>
    <div class="two" style="margin-top:14px"><div class="panel"><h3>iRating through this series</h3>${ir}</div>
      <div class="panel"><h3>Started vs finished (lower = better)</h3>${pos}</div></div>
    <h2>Races</h2><div class="tbl"><table><thead><tr><th>Date</th><th>Track</th><th>Car</th><th class="r">SoF</th><th class="r">Qualified</th>
      <th class="r">Finished</th><th class="r">Gained</th><th class="r">Inc</th><th class="r">iRating</th><th class="r">Your best</th>
      <th class="r">Fastest lap</th><th>By</th><th class="r">Gap</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="muted" style="font-size:12px">* estimate, replaced with the real number at your next official session.</p>`;
};

// ------------------------------------------------------------------ RECORDS
pages.records = async () => {
  const A = await all();
  if (!A.records.length) return '<h1>Records</h1><div class="empty">Your records show up here after your first valid lap.</div>';
  const rows = A.records.map(r => `<tr class="click" onclick="location.hash='#/track/${enc(r.track)}'"><td>${catPill(r.category)} ${esc(r.car)}</td>
      <td>${esc(r.track)}</td><td class="r t rec">${lt(r.record)}</td><td>${dlong(r.date)}</td><td class="r t">${lt(r.theoretical)}</td>
      <td class="r t">${r.theoretical != null ? sec3(Math.max(0, r.record - r.theoretical)) + " s" : "—"}</td><td class="r">${r.laps}</td><td class="r">${r.broken}</td></tr>`).join("");
  return `<h1>Records</h1><p class="sub">Your best valid lap for every car + track combo. The theoretical best adds up your best sectors: the gap is what's still out there.</p>
    <div class="tbl"><table><thead><tr><th>Car</th><th>Track</th><th class="r">Record</th><th>Set on</th><th class="r">Theoretical</th>
    <th class="r">Still to find</th><th class="r">Laps</th><th class="r">Times broken</th></tr></thead><tbody>${rows}</tbody></table></div>`;
};

// ------------------------------------------------------------------ LOG
pages.log = async () => {
  const L = await api("log");
  return `<h1>Log</h1><p class="sub">What the tracker has been doing (newest at the bottom).</p>
    <div class="log" id="logbox">${esc(L.lines.join("\n")) || "Nothing yet."}</div>`;
};

// ------------------------------------------------------------------ buttons
$("#export").onclick = async () => {
  toast("Building the Excel file…", 10000);
  try { const r = await api("export", {}, "POST"); toast(r.message, 6000); }
  catch (e) { toast("Couldn't export: " + e.message); }
};
$("#quit").onclick = async () => {
  if (!confirm("Quit Baron Lap Lab? Laps are only recorded while the app is open.")) return;
  try { await api("quit", {}, "POST"); } catch (e) { }
  document.body.innerHTML = '<div class="wait-card" style="margin:40px"><div class="big">Baron Lap Lab has stopped.</div><div class="muted">You can close this window.</div></div>';
  setTimeout(() => window.close(), 400);
};

render();
poll();
