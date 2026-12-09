/* N8 Gateway – Dashboard & Adminportal (FRN ⇄ Funk, SA818, Display) */
// 🛡️ 1.11: keine Inline-Handler mehr (Content-Security-Policy ohne 'unsafe-inline'). Bilder melden sich über data-Attribute:
// data-load="klasse" setzt nach dem Laden eine Klasse, data-err="remove" entfernt ein Bild, das nicht lädt.
// load/error steigen nicht auf – deshalb in der Capture-Phase am Dokument abgefangen.
document.addEventListener('load', ev => { const el = ev.target; if (el && el.dataset && el.dataset.load) el.classList.add(el.dataset.load); }, true);
document.addEventListener('error', ev => { const el = ev.target; if (el && el.dataset && el.dataset.err === 'remove') el.remove(); }, true);
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const NET = { frn: { label: 'FRN', icon: '🌐' }, radio: { label: 'Funk', icon: '📻' } };
const ORDER = ['frn', 'radio'];
let S = { state: null, me: null, lh: [], lhLimit: 25, cfg: null, range: 'today', adminSec: 'general' };

/* ---------- Helfer ---------- */
function fmtDur(s) {
  s = Math.round(s || 0);
  if (s < 60) return s + ' s';
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}` : `${m}:${String(r).padStart(2, '0')}`;
}
function fmtTime(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const t = d.toLocaleTimeString(N8Kit.locale(), { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === now.toDateString() ? t : d.toLocaleDateString(N8Kit.locale(), { day: '2-digit', month: '2-digit' }) + ' ' + t;
}
function ago(ts) {
  const s = Date.now() / 1000 - ts;
  if (s < 60) return 'gerade eben'; if (s < 3600) return Math.floor(s / 60) + ' min';
  if (s < 86400) return Math.floor(s / 3600) + ' h'; return Math.floor(s / 86400) + ' d';
}
function initials(name) {
  const p = String(name || '?').trim().split(/\s+/);
  return (p[0] || '?').slice(0, 2).toUpperCase();
}
function splitName(t) {               // "DL1ABC Hans" -> ["DL1ABC", "Hans"]
  const n = String(t?.name || '').trim(); const cs = t?.callsign || '';
  if (cs && n.toUpperCase().startsWith(cs.toUpperCase())) return [cs, n.slice(cs.length).trim()];
  return [n || cs || '?', cs && cs !== n ? cs : ''];
}
const AVV = Math.floor(Date.now() / 86400000);   // Netz-Logos max. 1 Tag im Browser-Cache
function avatarKey(src, o) { return o.callsign || o.name || ''; }
function avatar(src, key, label, cls = 'avatar', style = '') {      // Gateway: Initialen statt Profilbild
  return `<span class="${cls} ${ncls(src)}" ${style}><span class="av-fb">${esc(initials(label))}</span></span>`;
}
const ncls = k => k === 'radio' ? 'rf' : k;      // „radio“ ist schon die Klasse des Funkgeräts (N8 Hotspot-Optik)
const badge = (k, extra = '') => `<span class="badge ${ncls(k)} ${extra}">${esc(NET[k]?.label || k)}</span>`;
/* Status-Popup: statusPopup('busy'|'ok'|'err', Titel, Text) */
function statusPopup(state, title, text = '') {
  const box = $('#statusBox');
  box.classList.remove('ok', 'err'); if (state !== 'busy') box.classList.add(state);
  $('#spIcon').innerHTML = state === 'busy' ? '<span class="spinner"></span>' : state === 'ok' ? '✅' : '⚠️';
  $('#spTitle').textContent = title; $('#spText').textContent = text;
  $('#spOk').hidden = state === 'busy';
  $('#statusModal').classList.add('open');
}
function toast(msg) { const t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 2800); }
async function api(path, opts = {}) {
  const o = { headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, credentials: 'same-origin', ...opts };
  if (o.body && typeof o.body !== 'string') o.body = JSON.stringify(o.body);
  const r = await fetch(path, o);
  let data = null; try { data = await r.json(); } catch { /* leer */ }
  if (!r.ok) throw new Error(data?.detail || r.statusText);
  return data;
}

/* ---------- Tabs & Abschnitte ---------- */
function showTab(name) {
  $$('#mainTabs button').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
  $$('.tab-pane').forEach(p => p.classList.toggle('hidden', p.id !== 'tab-' + name));
  if (name === 'stats') loadStats();
  if (name === 'nets') renderNetDetails();
  if (name === 'admin') loadAdmin();
  history.replaceState(null, '', '#' + name);
}
$$('#mainTabs button').forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));
$$('.collapsible').forEach(h => {
  const key = 'n8g_c_' + h.dataset.section, body = $(`[data-body="${h.dataset.section}"]`);
  const set = (c) => { h.classList.toggle('collapsed', c); body.classList.toggle('hidden', c); };
  set(localStorageGet(key) === '1');
  h.addEventListener('click', () => { const c = !h.classList.contains('collapsed'); set(c); localStorageSet(key, c ? '1' : '0'); });
});
function localStorageGet(k) { try { return localStorage.getItem(k); } catch { return null; } }
function localStorageSet(k, v) { try { localStorage.setItem(k, v); } catch { /* egal */ } }
$('#linksBtn').addEventListener('click', (e) => { e.stopPropagation(); $('#linksMenu').classList.toggle('open'); });
document.addEventListener('click', () => $('#linksMenu').classList.remove('open'));

/* ---------- WebSocket ---------- */
let ws, wsRetry = 1000;
function connectWS() {
  ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
  ws.onopen = () => { wsRetry = 1000; $('#ssLive').className = 'ss on'; loadLastHeard(); loadToday(); loadEvents(); };
  ws.onclose = () => { $('#ssLive').className = 'ss'; setTimeout(connectWS, wsRetry); wsRetry = Math.min(wsRetry * 2, 15000); };
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.type === 'state') { S.state = m; renderState(); }
    if (m.type === 'meter') { onMeter(m); return; }
    else if (m.type === 'talk_start' || m.type === 'talk_end') { loadLastHeard(); if (m.type === 'talk_end') loadToday(); }
    else if (m.type === 'event') addEvent(m);
  };
}
$('#ssLive').addEventListener('click', () => location.reload());

/* ---------- Live-Status ---------- */
function renderState() {
  const st = S.state; if (!st) return;
  const ports = st.ports || {};
  const online = ORDER.filter(k => ports[k]?.enabled && ports[k]?.online).length;
  const enabled = ORDER.filter(k => ports[k]?.enabled).length;
  $('#stNets').textContent = `${online}/${enabled}`;
  // Statusleiste
  for (const k of ORDER) {
    const p = ports[k] || {}; const el = $('#ss' + k[0].toUpperCase() + k.slice(1));
    let cls = 'ss'; if (!p.enabled) cls += ' warn'; else if (p.online) cls += ' on';
    if (p.tx) cls = 'ss tx'; else if (p.rx) cls = 'ss rx';
    el.className = cls;
    $('#ss' + k[0].toUpperCase() + k.slice(1) + 'Lbl').innerHTML = '&nbsp;' + esc(!p.enabled ? 'aus' : p.tx ? 'sendet' : p.rx ? 'empfängt' : p.online ? 'online' : p.state || 'offline');
  }
  const rp = ports.radio || {}, sa = rp.sa818, dp = st.display;
  if (rp.enabled) {     // Funk: TX = PTT, RX = Squelch offen
    $('#ssRadio').className = 'ss ' + (rp.ptt ? 'tx' : rp.cos ? 'rx' : rp.online ? 'on' : '');
    $('#ssRadioLbl').innerHTML = '&nbsp;' + esc(rp.ptt ? 'sendet' : rp.cos ? 'empfängt' : rp.muted ? 'nur hören' : rp.online ? 'bereit' : rp.state || 'offline');
  }
  $('#ssSa').className = 'ss ' + (!sa ? 'warn' : sa.ok ? 'on' : sa.ok === false ? '' : 'warn');
  $('#ssSaLbl').innerHTML = '&nbsp;' + esc(!sa ? 'aus' : sa.ok ? (sa.version ? sa.version : 'ok') : sa.ok === false ? 'Fehler' : 'prüft …');
  $('#ssDisp').className = 'ss ' + (!dp || !dp.enabled ? 'warn' : dp.state === 'läuft' ? 'on' : '');
  $('#ssDispLbl').innerHTML = '&nbsp;' + esc(!dp || !dp.enabled ? 'aus' : dp.state === 'läuft' ? dp.size : 'Fehler');
  antennaCheck(); renderRadioLive(); voxLive();
  const act = st.active;
  $('#ssTalk').classList.toggle('live', !!act);
  $('#ssTalker').innerHTML = act ? `🎙 ${esc(act.talker.name || act.talker.callsign || '')} <span style="color:var(--text-dim);font-weight:400">· ${esc(NET[act.source]?.label || act.source)}</span>` : 'Ruhe';
  // Rückfall, falls (noch) keine Spektrum-Meldungen kommen: Pegel aus dem Status
  if (act && performance.now() - MTR.t > 500) { MTR.tl = st.ports[act.source]?.rx_level ?? -90; MTR.src = act.source; MTR.idle = false; }
  renderOnAir(); renderNetCards(); renderRoom();
  const up = st.update;
  if (!S.me?.user) $('#updateBanner').hidden = true;
  else if (JSON.stringify(up || {}) !== S.updSig) {
    S.updSig = JSON.stringify(up || {});
    N8Kit.update.banner($('#updateBanner'), kitUpdate(up), { app: 'n8g', onInstall: () => startUpdate(),
      onDetails: () => { S.adminSec = 'sys-update'; showTab('admin'); } });
  }
  if ($('#tab-nets') && !$('#tab-nets').classList.contains('hidden')) renderNetDetails();
}

/* ---------- On Air: Display wie ein Funkgerät, mit Pegel, Audio-Spektrum, Funkmodul und Tagesstatistik ---------- */
const OA = { talk: 0, peak: -90, sum: 0, n: 0, voc0: null, src: '' };
(function buildVu() {
  const m = $('#oaVu'); if (!m) return;
  m.innerHTML = Array.from({ length: 30 }, (_, i) => { const db = -60 + (i + 1) * 2; return `<i class="${db > -6 ? 'r' : db > -18 ? 'y' : 'g'}"></i>`; }).join('');
})();
const VU = { n: -1, pk: -1, segs: null };
function setVu(lvl, peak) {
  const segs = VU.segs || (VU.segs = $$('#oaVu i')); if (!segs.length) return;
  const n = Math.max(0, Math.min(30, Math.round((lvl + 60) / 2))), pk = peak > -60 ? Math.max(0, Math.min(30, Math.round((peak + 60) / 2))) - 1 : -1;
  if (n === VU.n && pk === VU.pk) return;          // nur ändern, was sich ändert
  VU.n = n; VU.pk = pk;
  segs.forEach((el, i) => { el.classList.toggle('lit', i < n); el.classList.toggle('peak', i === pk); });
}
function cssVar(name, fb) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fb; }

/* Live-Anzeige in Echtzeit: der Server schickt für JEDEN 20-ms-Tonrahmen Pegel, Spitze und 48 Spektrum-Bänder
 * (0 Hz bis 4 kHz, Mel-Skala). Rahmen, die gebündelt ankommen (FRN 200 ms, DMR/Zello 60 ms), spielt die Seite im
 * 20-ms-Takt ab – wie der Ton selbst. Gezeichnet wird mit der Bildwiederholrate; Anstieg sofort, Abfall schnell. */
const MB64 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_';
const MTR = { n: 48, fmax: 4000, q: [], due: 0, cur: null, curT: 0, t: 0, tf: 0, src: '', tl: -90, l: -90, vp: -90, vpT: 0,
  b: new Float32Array(48), pk: new Float32Array(48), pkT: new Float64Array(48), last: 0, idle: false };
function onMeter(m) {
  const now = performance.now(), fr = m.f || [];
  if (!fr.length) return;
  const n = fr[0][2].length;
  if (n !== MTR.n) { MTR.n = n; MTR.b = new Float32Array(n); MTR.pk = new Float32Array(n); MTR.pkT = new Float64Array(n); }
  MTR.fmax = m.fmax || 4000; MTR.src = m.src; MTR.t = MTR.tf = now; MTR.idle = false;
  if (!MTR.q.length && now - MTR.due > 30) MTR.due = now;          // nach einer Pause: sofort weiter
  for (const [l, p, bs] of fr) {
    const b = new Float32Array(n);
    for (let i = 0; i < n; i++) b[i] = MB64.indexOf(bs[i]) / 63;
    MTR.q.push({ l, p, b });
    if (l > -60) { OA.peak = Math.max(OA.peak, l); OA.sum += l; OA.n++; }
  }
  if (MTR.q.length > 15) { MTR.q.splice(0, MTR.q.length - 12); MTR.due = now; }   // nie mehr als ~250 ms hinterher
}
function meterFrame(now) {
  requestAnimationFrame(meterFrame);
  const dt = Math.min(0.1, (now - (MTR.last || now)) / 1000); MTR.last = now;
  const live = !!S.state?.active;
  if (now - MTR.due > 200) MTR.due = now;                          // Tab war im Hintergrund
  while (MTR.q.length && now >= MTR.due) { MTR.cur = MTR.q.shift(); MTR.curT = now; MTR.due += 20; }
  // Ziel: aktueller Rahmen; kommt nichts mehr (Pause, Ende), fällt die Anzeige ab
  const fresh = live && MTR.cur && now - MTR.curT < 60;
  const tl = fresh ? MTR.cur.l : (live && now - MTR.t > 500 ? MTR.tl : -90);   // Rückfall: Pegel aus dem Status
  // Pegel: Anstieg sofort, Abfall 60 dB/s; Spitzenmarke hält 0,8 s und fällt dann mit 30 dB/s
  MTR.l = tl >= MTR.l ? tl : Math.max(tl, MTR.l - 60 * dt);
  if (MTR.l >= MTR.vp) { MTR.vp = MTR.l; MTR.vpT = now; } else if (now - MTR.vpT > 800) MTR.vp = Math.max(-90, MTR.vp - 30 * dt);
  let busy = MTR.l > -61 || MTR.vp > -61;
  for (let i = 0; i < MTR.n; i++) {
    const t = fresh ? MTR.cur.b[i] : 0, v = MTR.b[i];
    MTR.b[i] = t >= v ? t : Math.max(t, v - 2.8 * dt);           // Abfall: ganze Höhe in ~0,35 s
    if (MTR.b[i] >= MTR.pk[i]) { MTR.pk[i] = MTR.b[i]; MTR.pkT[i] = now; } else if (now - MTR.pkT[i] > 350) MTR.pk[i] = Math.max(0, MTR.pk[i] - 0.9 * dt);
    if (MTR.b[i] > .003 || MTR.pk[i] > .003) busy = true;
  }
  if (!busy && MTR.idle) return;                                   // alles in Ruhe und schon gezeichnet: nichts zu tun
  MTR.idle = !busy;
  setVu(MTR.l, MTR.vp);
  setSegMeter(MTR.l);
  const db = MTR.l > -60 ? `${Math.round(MTR.l)} dB` : '– dB', e = $('#oaDb');
  if (e && e.textContent !== db) e.textContent = db;
  drawSpectrum(NETCOL[MTR.src] || '#5ac8fa');
}
const mel = f => 2595 * Math.log10(1 + f / 700);
function drawSpectrum(col) {
  const c = $('#oaSpec'); if (!c) return;
  const w = c.clientWidth || 300, h = c.clientHeight || 150, dpr = window.devicePixelRatio || 1;
  if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
  const g = c.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
  const axis = 13, top = 4, ph = h - axis - top, n = MTR.n, gap = Math.max(1.5, w / n * 0.2), bw = (w - gap * (n - 1)) / n;
  // Raster und leere Balken wie auf einem LCD
  g.fillStyle = 'rgba(207,239,255,.055)';
  for (let i = 0; i < n; i++) g.fillRect(i * (bw + gap), top, bw, ph);
  g.strokeStyle = 'rgba(207,239,255,.07)'; g.lineWidth = 1;
  [.25, .5, .75].forEach(f => { const y = Math.round(top + ph * f) + .5; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); });
  // Balken: Farbe des sprechenden Netzes, nach oben heller, mit Glühen
  const gr = g.createLinearGradient(0, top + ph, 0, top);
  gr.addColorStop(0, col + 'cc'); gr.addColorStop(.6, col); gr.addColorStop(1, '#eafcff');
  g.save(); g.shadowColor = col; g.shadowBlur = 8; g.fillStyle = gr;
  g.beginPath();
  for (let i = 0; i < n; i++) { const v = MTR.b[i]; if (v > .004) { const bh = v * ph; g.rect(i * (bw + gap), top + ph - bh, bw, bh); } }
  g.fill(); g.restore();
  // waagerechte Fugen -> Segmente wie bei einer LED-Kette
  g.save(); g.globalCompositeOperation = 'destination-out'; g.fillStyle = '#000';
  for (let y = top + ph - 4; y > top; y -= 4) g.fillRect(0, y, w, 1);
  g.restore();
  // Spitzenwerte
  g.fillStyle = 'rgba(255,255,255,.9)';
  for (let i = 0; i < n; i++) { const v = MTR.pk[i]; if (v > .01) g.fillRect(i * (bw + gap), Math.round(top + ph - v * ph) - 2, bw, 2); }
  // Frequenzachse (Mel-Skala, 0 Hz bis Nyquist)
  g.fillStyle = 'rgba(207,239,255,.45)'; g.font = '9px ' + cssVar('--n8-mono', 'monospace'); g.textBaseline = 'bottom';
  const M = mel(MTR.fmax), lx = f => mel(f) / M * w;
  const ticks = [[0, '0'], [250, '250'], [500, '500'], [1000, '1k'], [2000, '2k'], [3000, '3k'], [4000, '4k'], [6000, '6k'], [8000, '8k']].filter(([f]) => f <= MTR.fmax);
  ticks.forEach(([f, t]) => { const x = lx(f), tw = g.measureText(t).width; g.fillText(t, Math.max(0, Math.min(w - tw, x - tw / 2)), h); });
}
requestAnimationFrame(meterFrame);
function drawHours(hours, now) {
  const c = $('#oaHours'); if (!c || !hours) return;
  const w = c.clientWidth || 300, h = c.clientHeight || 70, dpr = window.devicePixelRatio || 1;
  if (c.width !== w * dpr) { c.width = w * dpr; c.height = h * dpr; }
  const g = c.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
  const max = Math.max(1, ...hours), bw = w / 24, acc = cssVar('--accent', '#5ac8fa');
  hours.forEach((v, i) => {
    const bh = v ? Math.max(3, (v / max) * (h - 12)) : 2;
    g.fillStyle = i === now ? acc : v ? acc + '88' : 'rgba(255,255,255,.08)';
    g.fillRect(i * bw + 1.5, h - 10 - bh, bw - 3, bh);
  });
  g.fillStyle = 'rgba(235,240,250,.45)'; g.font = '9px ' + (cssVar('--n8-mono', 'monospace'));
  [0, 6, 12, 18].forEach(hh => g.fillText(String(hh).padStart(2, '0'), hh * bw + 1, h - 1));
}
const NETCOL = { frn: '#0a84ff', radio: '#ff2dd1' };
function renderInstruments(a) {
  const st = S.state || {};
  const now = Date.now() / 1000;
  if (a && OA.talk !== a.since) { OA.talk = a.since; OA.peak = -90; OA.sum = 0; OA.n = 0; OA.src = a.source; }
  $('#oaLvlInfo').textContent = OA.n ? `Spitze ${Math.round(OA.peak)} dB · Ø ${Math.round(OA.sum / OA.n)} dB` + (a ? '' : ' (letzter Durchgang)') : 'Spitze – · Ø –';
  const tdy = S.today || {};
  $('#oaGraphInfo').textContent = a ? `${NET[a.source]?.label || a.source} · 0–${MTR.fmax / 1000} kHz` : `0–${MTR.fmax / 1000} kHz`;
  $('#oaPkts').textContent = tdy.talks ? `Ø ${fmtDur((tdy.airtime || 0) / tdy.talks)} je Durchgang · ${tdy.talks} heute` : 'noch kein Durchgang heute';
  // Funkmodul: mit SA818 Signalstärke (RSSI), Firmware und Prüfung beim Start – sonst Pegel und Leitungen des Interfaces
  const rp = (st.ports || {}).radio || {}, sa = rp.sa818, ring = $('#oaVocRing');
  const smBox = $('#oaSmeter');
  if (smBox) { smBox.hidden = !sa?.smeter; if (sa?.smeter) smBox.innerHTML = smeterHtml(sa.smeter, sa.smeter_peak, false); }
  if (!sa) {
    const lv = rp.level ?? -90;
    $('#oaVocQ').textContent = rp.ptt ? 'TX' : rp.cos ? 'RX' : rp.ready ? 'bereit' : (rp.enabled ? 'Interface fehlt' : 'aus');
    ring.style.strokeDashoffset = 113.1 * (1 - Math.max(0, Math.min(1, (lv + 60) / 60)));
    ring.style.stroke = rp.ptt ? 'var(--red)' : rp.cos ? '#ff2dd1' : 'var(--text-dim)';
    $('#oaVocT').innerHTML = `PTT <b>${esc(rp.ptt_desc || '–')}</b><br>Squelch <b>${esc(rp.cos_desc || '–')}</b>${rp.uses_vox ? '<br>VOX <b>an</b>' : ''}`;
    $('#oaVocF').textContent = rp.freq || '–';
    return;
  }
  const rssi = sa.rssi, sm = sa.smeter;
  $('#oaVocQ').textContent = sa.ok === false ? 'Fehler' : rssi == null ? (sa.ok ? 'geprüft' : 'prüft …') : sm ? sm.label : `RSSI ${rssi}`;
  ring.style.strokeDashoffset = 113.1 * (1 - (rssi == null ? (sa.ok ? 1 : 0) : sm ? sm.frac : Math.min(1, rssi / 255)));
  ring.style.stroke = sa.ok === false || rp.ptt ? 'var(--red)' : rp.cos ? '#ff2dd1' : 'var(--green)';
  $('#oaVocT').innerHTML = `${esc(rp.freq || '')}<br>Firmware <b>${esc(sa.version || '–')}</b><br>${sa.ok === false ? '⚠️ ' + esc(sa.message || '') : sa.changed ? 'beim Start neu geschrieben' : 'Einstellung geprüft ✓'}`;
  $('#oaVocF').textContent = `${rp.ptt ? '● sendet' : rp.cos ? '● empfängt' : '○ bereit'} · PTT ${rp.ptt_desc || '–'} · SQL ${rp.cos_desc || '–'}`;
}
function renderToday() {
  const t = S.today; if (!t) return;
  $('#oaTodayN').textContent = `${t.talks} Durchg.`;
  drawHours(t.hours, new Date().getHours());
  const by = t.by_source || {};
  $('#oaTodayF').textContent = `${fmtDur(t.airtime)} Sendezeit · ${t.stations} Stationen` + ORDER.filter(k => by[k]?.talks).map(k => ` · ${NET[k].label} ${by[k].talks}`).join('');
}
function renderOnAir() {
  const a = S.state?.active, box = $('#onair');
  const ports = S.state?.ports || {};
  // LEDs wie beim N8 Hotspot: RX Magenta · TX Rot · Dienst ok Grün (aus = Gelb, offline = Rot)
  const led = (id, cls) => { const e = $('#' + id); if (e) e.className = 'led ' + cls; };
  led('oaRx', a ? 'on m pulse' : '');
  led('oaTx', ports.radio?.ptt ? 'on r' : '');
  led('ledSql', ports.radio?.cos ? 'on m' : ports.radio?.cos_raw ? 'on a' : '');
  ORDER.forEach(k => { const p = ports[k] || {}; led('led' + k[0].toUpperCase() + k.slice(1), !p.enabled ? 'dim' : p.online ? 'on g' : 'on r'); });
  const sa = ports.radio?.sa818; led('ledSa', !sa ? 'dim' : sa.ok ? 'on g' : sa.ok === false ? 'on r' : 'on a');
  // Status-LEDs (gleiche Zustände wie an den GPIO-LEDs): RS232, CM108, GPIO, Fehler – an = bereit, flackert = PTT/Squelch, blinkt rot = Fehler
  const ls = S.state?.leds?.state || {};
  const ifc = v => v === 'on' ? 'on g' : v === 'fast' ? 'on b fast' : v === 'blink' ? 'on r blink' : 'dim';
  led('ledSer', ifc(ls.serial)); led('ledCm', ifc(ls.cm108)); led('ledGpio', ifc(ls.gpio));
  led('ledErr', ls.error === 'on' ? 'on r' : '');
  ['ledSer', 'ledCm', 'ledGpio'].forEach(id => { const e = $('#' + id); if (e) e.hidden = !ls[{ ledSer: 'serial', ledCm: 'cm108', ledGpio: 'gpio' }[id]] || ls[{ ledSer: 'serial', ledCm: 'cm108', ledGpio: 'gpio' }[id]] === 'off'; });
  if (!a) {
    box.classList.remove('live');
    $('#stActive').textContent = '–';
    $('#oaKicker').textContent = 'Ruhe'; $('#oaRoute').innerHTML = '';
    const last = S.lh.find(x => x.status !== 'blocked');
    $('#oaName').textContent = 'Ruhe auf dem Kanal';
    if ($('#oaAv').dataset.k) { $('#oaAv').outerHTML = '<div class="big-av" id="oaAv"><span class="av-fb">N8</span></div>'; }
    $('#oaSub').innerHTML = last ? `Zuletzt: <b>${esc(last.name || last.callsign)}</b> ${badge(last.source)} · vor ${ago(last.ts_end || last.ts_start)} · ${fmtDur(last.duration)}` : 'Warte auf die nächste Durchsage …';
    box.style.removeProperty('--srccol');
    $('#oaTimer').textContent = '00:00';
    renderInstruments(null);
    return;
  }
  const t = a.talker, [cs] = splitName(t);
  box.classList.add('live');
  box.style.setProperty('--srccol', `var(--${a.source})`);
  $('#stActive').textContent = cs;
  const k = avatarKey(a.source, t);
  if ($('#oaAv').dataset.k !== a.source + k) { $('#oaAv').dataset.k = a.source + k; $('#oaAv').outerHTML = avatar(a.source, k, cs, 'big-av').replace('class="big-av', 'id="oaAv" data-k="' + esc(a.source + k) + '" class="big-av'); }
  $('#oaKicker').textContent = `On Air · über ${NET[a.source].label}`;
  $('#oaRoute').innerHTML = `${badge(a.source)} <span class="arrow">→</span> ${a.targets.length ? a.targets.map(x => badge(x)).join(' ') : '<span class="badge off">kein Ziel online</span>'}`;
  $('#oaName').textContent = t.name || cs;
  const parts = [t.detail, t.city, t.extra?.country, t.extra?.band, t.extra?.via ? 'über ' + t.extra.via : ''].filter(Boolean).map(esc);
  $('#oaSub').innerHTML = parts.join(' · ');
  renderInstruments(a);
}

/* Segmentierte Pegelanzeige: 20 Segmente à 3 dB (−60 … 0 dBFS), grün bis −18, gelb bis −6, rot darüber, mit Spitzenwert */
const SEG = { n: 20, peak: -90, peakT: 0 };
(function buildSegMeter() {
  const m = $('#ssMeter'); if (!m) return;
  m.innerHTML = Array.from({ length: SEG.n }, (_, i) => {
    const db = -60 + (i + 1) * 3;
    return `<i class="${db > -6 ? 'r' : db > -18 ? 'y' : 'g'}"></i>`;
  }).join('');
})();
function setSegMeter(lvl) {
  const segs = $$('#ssMeter i'); if (!segs.length) return;
  const n = Math.max(0, Math.min(SEG.n, Math.round((lvl + 60) / 3)));
  const now = Date.now();
  if (lvl > SEG.peak || now - SEG.peakT > 1500) { SEG.peak = lvl; SEG.peakT = now; }
  const pk = Math.max(0, Math.min(SEG.n, Math.round((SEG.peak + 60) / 3))) - 1;
  const key = n * 100 + (SEG.peak > -60 ? pk : -1);
  if (key !== SEG.key) { SEG.key = key; segs.forEach((el, i) => { el.classList.toggle('lit', i < n); el.classList.toggle('peak', i === pk && SEG.peak > -60); }); }
  const t = lvl > -60 ? `${Math.round(lvl)} dB` : '', d = $('#ssMeterDb'); if (d.textContent !== t) d.textContent = t;
}
setInterval(() => {
  const a = S.state?.active;
  const ck = $('#lcdClock'); if (ck) ck.textContent = new Date().toLocaleTimeString(N8Kit.locale());
  if (a) { const d = Math.max(0, Date.now() / 1000 - a.since); $('#oaTimer').textContent = `${String(Math.floor(d / 60)).padStart(2, '0')}:${String(Math.floor(d % 60)).padStart(2, '0')}`; }
}, 250);

function routeChips(k) {
  const r = S.state?.routes || {};
  return ORDER.filter(o => o !== k).map(o => `<span class="badge ${r[k + '_' + o] ? o : 'dim'}" title="${NET[k].label} → ${NET[o].label}">→ ${NET[o].label} ${r[k + '_' + o] ? '✓' : '✕'}</span>`).join('');
}

function netLogo(k, icon) {
  const img = k !== 'frn' ? '<img src="/static/n8gateway-icon.svg" alt="" data-load="ok" data-err="remove">'
    : `<img src="/api/neticon/${k}?d=${AVV}" alt="" data-load="ok" data-err="remove">`;
  return `<span class="nc-logo" data-k="${k}">${icon}${img}</span>`;
}
function renderNetCards() {
  const ports = S.state?.ports || {}, act = S.state?.active;
  const cards = ORDER.map(k => {
    const p = ports[k] || {}; const n = NET[k];
    const dot = !p.enabled ? 'warn' : p.online ? 'on' : 'off';
    let now = '';
    if (p.tx && p.tx_talker) now = `🔴 sendet <b>${esc(p.tx_talker.name)}</b> ${badge(p.tx_talker.source)}`;
    else if (k === 'radio' && p.ptt) now = '🔴 PTT – sendet';
    else if (p.rx && act?.source === k) now = `🟣 empfängt <b>${esc(act.talker.name)}</b>`;
    else if (p.rx) now = '🟡 Empfang gesperrt (Gateway belegt)';
    else now = `<span style="color:var(--text-dim)">${esc(p.enabled ? (p.online ? 'bereit' : (p.state || 'offline')) : 'deaktiviert')}</span>`;
    const meta = [];
    if (k === 'frn') { if (p.cluster) meta.push(p.cluster.on === 'master' ? 'Master' : '<span style="color:var(--amber)">Backup</span>'); if (p.access) meta.push('Zugang ' + esc(p.access)); }
    if (k === 'frn' && p.band) meta.push(esc(p.client_type === 1 ? 'Gateway' : 'Crosslink') + ' · ' + esc(p.band));
    if (k === 'radio') { meta.push(`PTT ${esc(p.ptt_desc || '–')}`, `SQL ${esc(p.cos_desc || '–')}`); if (p.uses_vox) meta.push('VOX'); if (p.muted) meta.push('<span style="color:var(--amber)">nur hören</span>'); }
    if (p.watchdog?.reconnects) meta.push(`🔁 ${p.watchdog.reconnects}`);
    const c = p.counters || {};
    meta.push(`⇣ ${c.rx || 0} · ⇡ ${c.tx || 0}`);
    return `<div class="net-card ${ncls(k)} ${p.tx ? 'txing' : ''} ${p.rx && act?.source === k ? 'rxing' : ''}">
      <div class="nc-head">${netLogo(k, n.icon)}
        <div class="grow"><div class="nc-title"><span class="nc-dot ${dot}"></span>${n.label}</div><div class="nc-sub">${esc(p.detail || p.state || '')}</div></div>
        <div class="rt"><span class="rx ${p.rx ? 'on' : ''}">RX</span><span class="tx ${p.tx ? 'on' : ''}">TX</span></div></div>
      <div class="nc-now">${now}</div>
      <div class="nc-meta">${meta.filter(Boolean).map(m => `<span>${m}</span>`).join('<span>·</span>')}</div>
      <div class="nc-foot"><div class="nc-routes">${routeChips(k)}</div></div></div>`;
  });
  const sa = ports.radio?.sa818, dp = S.state?.display;
  if (sa) cards.push(`<div class="net-card sa ${ports.radio?.ptt ? 'txing' : ports.radio?.cos ? 'rxing' : ''}">
      <div class="nc-head">${netLogo('sa', '📡')}
        <div class="grow"><div class="nc-title"><span class="nc-dot ${sa.ok ? 'on' : sa.ok === false ? 'off' : 'warn'}"></span>SA818</div><div class="nc-sub">${esc(ports.radio?.freq || '')}</div></div>
        <div class="rt"><span class="rx ${ports.radio?.cos ? 'on' : ''}">SQL</span><span class="tx ${ports.radio?.ptt ? 'on' : ''}">PTT</span></div></div>
      <div class="nc-now">${sa.ok === false ? '⚠️ ' + esc(sa.message || 'keine Antwort') : sa.ok ? `<span style="color:var(--text-dim)">${sa.changed ? 'beim Start neu eingestellt' : 'Einstellung beim Start geprüft ✓'}</span>` : '<span style="color:var(--text-dim)">wird geprüft …</span>'}</div>
      ${sa.smeter ? smeterHtml(sa.smeter, sa.smeter_peak, false) : ''}
      <div class="nc-meta"><span>Firmware ${esc(sa.version || '–')}</span>${sa.rssi != null ? `<span>·</span><span>RSSI ${sa.rssi}${sa.smeter ? ' · ' + esc(sa.smeter.label) : ''}</span>` : ''}</div>
      <div class="nc-foot"><div class="nc-routes"><span class="badge dim">${esc(S.cfgLite?.band || '')}</span></div></div></div>`);
  if (dp?.enabled) cards.push(`<div class="net-card disp">
      <div class="nc-head">${netLogo('disp', '🖥️')}
        <div class="grow"><div class="nc-title"><span class="nc-dot ${dp.state === 'läuft' ? 'on' : 'off'}"></span>Display</div><div class="nc-sub">${esc(dp.driver || '')} · ${esc(dp.size || '')}</div></div></div>
      <div class="nc-now">${dp.state === 'läuft' ? `<span style="color:var(--text-dim)">${dp.hidden ? 'ausgeschaltet (Ruhe)' : 'zeigt den Status'}</span>` : '⚠️ ' + esc(dp.error || dp.state)}</div>
      <div class="nc-meta"><span>${dp.frames || 0} Bilder</span></div></div>`);
  // Logos bleiben stehen (kein Neuladen/Flackern bei jeder Statusmeldung)
  const keep = {}; $$('#netGrid .nc-logo[data-k]').forEach(el => { keep[el.dataset.k] = el; });
  $('#netGrid').innerHTML = cards.join('');
  $$('#netGrid .nc-logo[data-k]').forEach(el => { const o = keep[el.dataset.k]; if (o) el.replaceWith(o); });
}

function renderRoom() {
  const p = S.state?.ports?.frn; const list = p?.clients || [];
  $('#roomCount').textContent = p?.online ? `${list.length} · ${p.net || ''}` : '';
  if (!p?.online) { $('#roomList').innerHTML = `<div class="empty">${p?.enabled ? 'Keine FRN-Verbindung.' : 'FRN ist deaktiviert.'}</div>`; return; }
  if (!list.length) { $('#roomList').innerHTML = '<div class="empty">Keine Stationen im Raum.</div>'; return; }
  const activeCs = S.state.active?.source === 'frn' ? S.state.active.talker.callsign : '';
  $('#roomList').innerHTML = `<table class="tbl"><thead><tr><th>Station</th><th>Ort</th><th>Band / Kanal</th><th>Typ</th></tr></thead><tbody>${
    list.map(c => `<tr ${c.callsign === activeCs ? 'style="background:rgba(255,45,209,.12)"' : ''}><td><div class="lh-user">${avatar('frn', c.callsign, c.callsign)}
      <div><div class="lh-cs">${esc(c.callsign)}${c.callsign === activeCs ? ' 🎙️' : ''}${c.muted ? ' 🔇' : ''}</div><div class="lh-name">${esc(c.name)}</div></div></div></td>
      <td>${esc(c.city)}${c.country ? ' · ' + esc(c.country) : ''}</td><td>${esc(c.band)}</td><td>${esc(c.type)}</td></tr>`).join('')}</tbody></table>`;
}

/* ---------- Last Heard ---------- */
async function loadLastHeard() {
  try { S.lh = await api('/api/lastheard?limit=' + S.lhLimit); } catch { return; }
  renderLH(); renderOnAir();
}
function renderLH() {
  const list = S.lh;
  $('#lhCount').textContent = list.length ? list.length : '';
  if (!list.length) { $('#lhList').innerHTML = '<div class="empty">Noch nichts gehört.</div>'; return; }
  $('#lhList').innerHTML = list.map(e => {
    const [cs, nm] = splitName(e);
    const live = e.status === 'live', blocked = e.status === 'blocked';
    const dur = live ? '<span class="badge ok">LIVE</span>' : fmtDur(e.duration);
    const status = blocked ? '<span class="badge warn">blockiert</span>' : e.status === 'timeout' ? '<span class="badge off">Time-Out</span>' : live ? '<span class="badge ok">on air</span>' : '<span class="badge">ok</span>';
    const targets = blocked ? '<span style="color:var(--text-dim)">–</span>' : (e.targets || []).length ? e.targets.map(t => badge(t)).join('') : '<span style="color:var(--text-dim)">kein Ziel</span>';
    return `<div class="lh-row ${live ? 'live' : ''} ${blocked ? 'blocked' : ''}">
      <div class="lh-time" title="${new Date(e.ts_start * 1000).toLocaleString(N8Kit.locale())}">${fmtTime(e.ts_start)}</div>
      <div class="lh-user">${avatar(e.source, avatarKey(e.source, e), cs)}<div style="min-width:0"><div class="lh-cs">${esc(cs)}</div>
        <div class="lh-name">${esc(nm)}</div></div></div>
      <div>${badge(e.source)}</div>
      <div class="lh-detail">${esc(e.detail || '')}</div>
      <div class="lh-targets">${targets}</div>
      <div class="lh-dur">${dur}</div>
      <div class="lh-status">${status}</div></div>`;
  }).join('');
  $('#lhMore').classList.toggle('hidden', list.length < S.lhLimit);
}
$('#lhMore').addEventListener('click', () => { S.lhLimit += 25; loadLastHeard(); });
setInterval(() => { if (S.lh.length) renderLH(); }, 30000);

async function loadToday() {
  try {
    const s = await api('/api/stats?range=today');
    S.today = s; renderToday();
    $('#stTalks').textContent = s.talks; $('#stAir').textContent = fmtDur(s.airtime);
    $('#stStations').textContent = s.stations; $('#stBlocked').textContent = s.blocked;
  } catch { /* egal */ }
}

/* ---------- Ereignisse ---------- */
const EV = [];
async function loadEvents() {
  try { const l = await api('/api/events?limit=20'); EV.length = 0; l.reverse().forEach(addEvent); } catch { /* egal */ }
}
function addEvent(m) {
  EV.unshift(m); EV.length = Math.min(EV.length, 40);
  $('#evList').innerHTML = EV.map(e => `<div class="ev-row ${e.level === 'warn' ? 'warn' : ''}"><time>${new Date(e.ts * 1000).toLocaleTimeString(N8Kit.locale())}</time><div>${esc(e.text)}</div></div>`).join('');
}

/* ---------- Statistik ---------- */
$$('#rangeSeg button').forEach(b => b.addEventListener('click', () => {
  $$('#rangeSeg button').forEach(x => x.classList.toggle('active', x === b)); S.range = b.dataset.r; loadStats();
}));
async function loadStats() {
  let s; try { s = await api('/api/stats?range=' + S.range); } catch { return; }
  $('#s2Talks').textContent = s.talks; $('#s2Air').textContent = fmtDur(s.airtime);
  $('#s2Stations').textContent = s.stations; $('#s2Blocked').textContent = s.blocked;
  const max = Math.max(1, ...ORDER.map(k => s.by_source[k]?.airtime || 0));
  $('#srcBars').innerHTML = ORDER.map(k => {
    const d = s.by_source[k] || { talks: 0, airtime: 0 };
    return `<div class="bar-row">${badge(k)}<div class="bar"><i style="width:${d.airtime / max * 100}%;--col:var(--${k})"></i></div><div style="text-align:right;color:var(--text-dim)">${d.talks} · ${fmtDur(d.airtime)}</div></div>`;
  }).join('');
  const hm = Math.max(1, ...s.hours);
  $('#hours').innerHTML = s.hours.map((h, i) => `<div title="${i}–${i + 1} Uhr: ${h}" style="height:${h / hm * 100}%"></div>`).join('');
  $('#hoursLbl').innerHTML = s.hours.map((_, i) => `<span>${i % 3 === 0 ? i : ''}</span>`).join('');
  $('#topBody').innerHTML = s.top.length ? s.top.map(t => {
    const [cs, nm] = splitName({ name: t.name, callsign: t.callsign });
    return `<tr><td><div class="lh-user">${avatar(t.source, cs, cs)}<div><div class="lh-cs">${esc(cs)}</div><div class="lh-name">${esc(nm)}</div></div></div></td>
      <td>${badge(t.source)}</td><td class="num">${t.talks}</td><td class="num">${fmtDur(t.airtime)}</td></tr>`;
  }).join('') : '<tr><td colspan="4" class="empty">Keine Daten im Zeitraum.</td></tr>';
}

/* ---------- Netze-Details ---------- */
function kv(rows) { return `<dl class="kv">${rows.filter(r => r[1] !== undefined && r[1] !== null && r[1] !== '').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>`; }
function renderNetDetails() {
  const p = S.state?.ports || {}, dp = S.state?.display;
  const on = (x) => !x?.enabled ? '<span class="badge warn">deaktiviert</span>' : x.online ? '<span class="badge ok">online</span>' : `<span class="badge off">${esc(x.state || 'offline')}</span>`;
  const f = p.frn || {}, r = p.radio || {}, sa = r.sa818;
  const wd = (x) => [['Watchdog', `${x.watchdog?.reconnects || 0} Wiederverbindungen · ${x.watchdog?.wd_restarts || 0} Neuaufbauten${x.watchdog?.wd_reason ? ' (zuletzt: ' + esc(x.watchdog.wd_reason) + ')' : ''}`],
    [x.online ? 'Online seit' : 'Offline seit', (x.online ? x.watchdog?.online_since : x.watchdog?.offline_since) ? new Date((x.online ? x.watchdog.online_since : x.watchdog.offline_since) * 1000).toLocaleString(N8Kit.locale()) : '–']];
  const card = (k, title, body) => `<div><h2 class="section-header">${NET[k]?.icon || ({ sa: '📡', disp: '🖥️' }[k] || '🎛️')} ${title}</h2><div class="card">${body}</div></div>`;
  const au = r.audio || {};
  $('#netDetails').innerHTML =
    card('frn', 'FRN – FreeRadioNetwork', kv([['Status', on(f)], ['Server', esc(f.server)], ['Raum', esc(f.net)], ['Zugang', esc(f.access)],
      ['Anmeldung als', esc(f.client_type === 1 ? 'Gateway (CL 1)' : 'Crosslink (CL 0)')], ['Band / Kanal', esc(f.band)],
      ['Server-Version', esc(f.server_version)], ['Stationen im Raum', (f.clients || []).length], ['Sende-Status', esc(f.tx_state)],
      ['Durchgänge', `⇣ ${f.counters?.rx || 0} empfangen · ⇡ ${f.counters?.tx || 0} gesendet`], ...wd(f)])) +
    card('radio', 'Funk – Funkgerät & Interface', kv([['Status', on(r)], ['Frequenz', esc(r.freq)], ['PTT', esc(r.ptt_desc) + (r.ptt ? ' <span class="badge tx">AN</span>' : '')],
      ['Squelch', esc(r.cos_desc) + (r.cos ? ' <span class="badge rx">OFFEN</span>' : '')], ['VOX', r.uses_vox ? 'an' : (r.vox ? 'an, aber Squelch-Leitung vorhanden' : 'aus')],
      ['Pegel', r.level != null ? Math.round(r.level) + ' dBFS' : '–'], ['Soundkarte', `${esc(au.in || '–')} / ${esc(au.out || '–')}`],
      ['Rahmen', `⇣ ${au.frames_in || 0} · ⇡ ${au.frames_out || 0} · Puffer ${au.pending_ms || 0} ms`], ['Senden', r.muted ? '<span class="badge warn">gesperrt (nur hören)</span>' : 'frei'],
      ['Kennung', r.ident?.enabled ? 'CW, zuletzt ' + (r.ident.last ? new Date(r.ident.last * 1000).toLocaleTimeString(N8Kit.locale()) : '–') : 'aus'],
      ['Fehler', esc(r.error || r.audio_error || '')], ['Durchgänge', `⇣ ${r.counters?.rx || 0} empfangen · ⇡ ${r.counters?.tx || 0} gesendet`], ...wd(r)])) +
    card('sa', 'SA818 Funkmodul', sa ? kv([['Status', sa.ok ? '<span class="badge ok">geprüft</span>' : sa.ok === false ? '<span class="badge off">Fehler</span>' : '<span class="badge warn">prüft</span>'],
      ['Firmware', esc(sa.version || '–')], ['Beim Start', sa.changed ? 'abweichend – neu geschrieben' : 'Einstellung stimmte'], ['Meldung', esc(sa.message)],
      ['Signalstärke', sa.rssi != null ? 'RSSI ' + sa.rssi + (sa.smeter ? ` · ${esc(sa.smeter.label)} (≈ ${sa.smeter.dbm.toFixed(0)} dBm, ungeprüft)` : '') : '–'], ['Geprüft', sa.at ? new Date(sa.at * 1000).toLocaleString(N8Kit.locale()) : '–']]) : '<div class="empty">SA818-Steuerung ist aus – externes Funkgerät.</div>') +
    card('disp', 'Display', dp?.enabled ? kv([['Status', dp.state === 'läuft' ? '<span class="badge ok">läuft</span>' : `<span class="badge off">${esc(dp.state)}</span>`],
      ['Treiber', esc(dp.driver)], ['Größe', esc(dp.size)], ['Bilder', dp.frames], ['Fehler', esc(dp.error)]]) + '<div class="disp-mirror big"><img src="/api/display.png?scale=3" alt=""></div>' : '<div class="empty">Kein Display eingerichtet.</div>');
}

/* ---------- Login / Setup ---------- */
let loginMode = 'login';
// N8 Kit 1.6: the same login window as in every N8 system (first start: create the superadmin)
function openLogin(mode = 'login') {
  const setup = mode === 'setup';
  N8Kit.login.open({
    logo: document.querySelector('header img.logo')?.src || '/static/n8gateway-icon.svg',
    title: setup ? 'Superadmin anlegen' : (document.querySelector('header h1')?.textContent || 'N8 Gateway'),
    subtitle: setup ? 'Erster Start: lege das Superadmin-Konto an (Passwort min. 8 Zeichen).' : 'Adminbereich des N8 Gateway.',
    setup, minLength: setup ? 8 : 0,
    submit: async ({ username, password }) => {
      let r = {};
      if (setup) await api('/api/setup', { method: 'POST', body: { username, password } });
      else r = await api('/api/login', { method: 'POST', body: { username, password } });
      // 🔑 wie beim N8 Hotspot: mit dem Werks-Login geht danach sofort „Mein Konto“ auf
      setTimeout(async () => { await loadMe(); showTab('admin'); toast('Angemeldet als ' + username); if (r && r.default_login) openAccount(true); }, 0);
    },
  });
  if (!setup) factoryHint();
}
// 🔑 frisches Gateway: die Werks-Zugangsdaten stehen im Login-Fenster, bis ein eigenes Passwort gesetzt ist (wie beim N8 Hotspot 3.3)
function factoryHint() {
  const f = document.querySelector('.n8-login-ov .n8-login');
  if (!f || !S.me?.factory_login || f.querySelector('.n8-login-factory')) return;
  const T = s => N8Kit.t ? N8Kit.t(s) : s;
  const d = document.createElement('div');
  d.className = 'n8-login-factory';
  d.innerHTML = `<b>🔑 ${esc(T('Erste Anmeldung'))}</b><span>${esc(T('Benutzer'))}: <code>n8schicht</code></span><span>${esc(T('Passwort'))}: <code>n8schicht</code></span>
    <small>${esc(T('Danach eigenes Passwort setzen – der Werks-Login gilt dann nicht mehr.'))}</small>`;
  d.title = T('Eintragen');
  d.addEventListener('click', () => { f.username.value = 'n8schicht'; f.password.value = 'n8schicht'; f.querySelector('.n8-login-go').focus(); });
  (f.querySelector('.n8-login-sub') || f.querySelector('h2')).after(d);
}
// 🔑 Mein Konto – Dialog, Felder, Prüfungen und Texte wie beim N8 Hotspot
function accModal(html) {
  closeAccModal();
  const ov = document.createElement('div');
  ov.className = 'modal-overlay open acc-ov'; ov.id = 'accModal';
  ov.innerHTML = `<div class="modal-content acc-modal">${html}</div>`;
  ov.addEventListener('click', e => { if (e.target === ov) closeAccModal(); });
  document.body.appendChild(ov);
}
function closeAccModal() { $('#accModal')?.remove(); }
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeAccModal(); });
function openAccount(force) {
  if (!S.me?.user) return openLogin();
  accModal(`<h2>🔑 Mein Konto</h2>
    ${force ? '<p class="dim acc-force">Du nutzt den Werks-Login. Wähle einen eigenen Benutzernamen und ein eigenes Passwort – der Werks-Login funktioniert danach nicht mehr.</p>' : ''}
    <form id="accForm">
      <div class="row"><label>Benutzername</label><input type="text" name="username" value="${esc(S.me.user)}" autocomplete="username"></div>
      <div class="row"><label>Aktuelles Passwort</label><input type="password" name="old" required autocomplete="current-password"></div>
      <div class="row"><label>Neues Passwort (mind. 8)</label><input type="password" name="new" required minlength="8" autocomplete="new-password"></div>
      <div class="row"><label>Wiederholen</label><input type="password" name="rep" required minlength="8" autocomplete="new-password"></div>
      <div class="err" id="accErr"></div>
      <div class="actions"><button type="button" class="btn secondary" id="accLater">Später</button><button class="btn primary">Speichern</button></div>
    </form>`);
  $('#accLater').addEventListener('click', closeAccModal);
  $('#accForm').addEventListener('submit', e => { e.preventDefault(); saveAccount(e.target); });
  (force ? $('#accForm').old : $('#accForm').username).focus();
}
async function saveAccount(f) {
  const T = s => N8Kit.t ? N8Kit.t(s) : s;
  if (f.new.value !== f.rep.value) { $('#accErr').textContent = T('Die neuen Passwörter sind verschieden.'); return; }
  try {
    await api('/api/auth/password', { method: 'POST', body: { old: f.old.value, new: f.new.value, username: f.username.value.trim() } });
    closeAccModal(); toast(T('Gespeichert. Bitte neu anmelden.'));
    setTimeout(() => location.reload(), 1200);
  } catch (e) { $('#accErr').textContent = e.message; }
}
$('#setupBtn').addEventListener('click', () => openLogin('setup'));
async function loadMe() {
  const before = S.me ? !!S.me.user : null;
  S.me = await api('/api/me');
  // Ohne Anmeldung liefert der Server keine IPs/Ports – nach An- oder Abmelden Live-Verbindung und Kopf neu laden
  if (before !== null && before !== !!S.me.user) { if (ws) ws.close(); loadInfo(); loadEvents(); }
  $('#setupBanner').hidden = true;
  $('#pwBanner').hidden = !S.me.default_password;
  $('#tabAdminBtn').hidden = !S.me.user;
  $('#listenMenu').hidden = !S.me.user;
  if (!S.me.user && typeof L !== 'undefined' && L.on) listenStop();
  // N8 Kit 1.6: 🔐 Anmelden – or avatar + name ▾ with admin area and log out, the same in every N8 system
  const ROLE = { superadmin: 'Superadmin', admin: 'Admin', user: 'Benutzer' };
  N8Kit.userMenu($('#userArea'), S.me.user && { name: S.me.user, role: S.me.role || 'admin' }, {
    btnClass: S.me.user ? 'hdr-btn' : 'hdr-btn login', roleLabel: ROLE[S.me.role] || S.me.role,
    onLogin: () => openLogin(S.me.setup_required ? 'setup' : 'login'),
    onLogout: async () => { await api('/api/logout', { method: 'POST' }); await loadMe(); showTab('live'); },
    items: [
      { icon: '⚙️', label: 'Adminbereich', onClick: () => showTab('admin') },
      { icon: '🔑', label: 'Mein Konto', onClick: () => openAccount() },
    ],
  });
  if (S.me.user) { checkCrashes(before === false); checkDbcrypt(); loadLite(); checkLegal(); }      // gerade angemeldet: neue Abstürze sofort zeigen
  else { $('#wizardBanner').hidden = true; $('#dbcryptBanner').hidden = true; const lb = $('#legalBanner'); if (lb) lb.hidden = true; }
}
// kleine Admin-Daten für die Live-Seite: Einrichtung offen? Antenne bestätigt? Band?
async function loadLite() {
  try { const c = (await api('/api/admin/config')).config; S.cfg = S.cfg || c;
    S.cfgLite = { setup_done: !!c.general.setup_done, antenna_ack: !!c.sa818.antenna_ack, band: c.sa818.enabled ? (c.sa818.band === '2m' ? '2 m' : '70 cm') + (c.sa818.op === 'afu' ? ' · AFU' : ' · lizenzfrei') : '' };
    $('#wizardBanner').hidden = S.cfgLite.setup_done; antennaCheck(); } catch { /* egal */ }
}
async function loadInfo() {
  const i = await api('/api/info');
  // 🔗 oben, über Kreuz wie Master & Backup: die anderen Systeme des N8-Netzes (Portal, HBlink4, Hotspot …) mit ihrem N8schicht-Logo
  const net = (i.net_links || []).map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener" class="net-link"><img src="${esc(l.logo)}" alt="" class="net-logo">${esc(l.label)}</a>`);
  const own = (i.links || []).filter(l => !(i.net_links || []).some(n => n.url.replace(/\/$/, '') === String(l.url || '').replace(/\/$/, '')))
    .map(l => `<a href="${esc(l.url)}" target="_blank" rel="noopener">🔗 ${esc(l.name)}</a>`);
  $('#linksPop').innerHTML = [...net, ...(net.length && own.length ? ['<hr class="links-sep">'] : []), ...own].join('') || '<a>Keine Links</a>';
  $('#announceBanner').hidden = !i.announcement; $('#announceText').textContent = i.announcement || '';
  if (i.nets_label) {   // nur die eingeschalteten Netze
    $('#serverName').textContent = [i.nets_label, i.server_name].filter(Boolean).join(' · ');
    if ($('#footNets')) $('#footNets').textContent = i.nets_label;
  }
}

/* ---------- Admin ---------- */
const F = (key, label, type = 'text', opt = {}) => ({ key, label, type, ...opt });
const SCHEMA = {
  general: { title: '🏠 Allgemein', fields: [
    F('title', 'Titel im Dashboard'), F('server_name', 'Servername / Domain'),
    F('hang_time_ms', 'Sperrzeit nach Aussendung (ms)', 'number', { help: 'Schützt vor Ping-Pong zwischen FRN und Funk' }),
    F('tot_s', 'Time-Out-Timer pro Durchgang (s)', 'number'), F('keep_days', 'Last Heard aufbewahren (Tage)', 'number'),
    F('watchdog_offline_s', 'Watchdog: FRN/Funk nach … s offline komplett neu aufbauen', 'number', { help: 'Zusätzlich zur normalen Wiederverbindung (Standard 120 s)' }),
    F('update_check', 'Stündlich (zur vollen Stunde) auf Updates prüfen', 'bool'),
    F('update_repo', 'GitHub-Repository für Updates'), F('update_branch', 'Branch'),
    F('portal_feed', '📰 Live-Daten für die Portal-Seite des adn-frn-server', 'bool', { wide: true, help: 'Das Portal zeigt Status, wer gerade spricht und Last Heard dieses Gateways als Widget – nur im LAN, verschlüsselt mit dem Sync-Schlüssel, ohne IP-Adressen, Ports und Konten' }),
    F('portal_feed_key', 'Sync-Schlüssel für das Portal', 'password', { wide: true, help: 'Aus dem Portal kopieren (adn-frn-server: 📰 Portal → 🧩 Widgets → 🎲 Neuer Schlüssel), mindestens 24 Zeichen · leer lassen = unverändert' }),
    F('announcement', 'Hinweis-Banner im Dashboard', 'text', { wide: true }),
    F('links', 'Links-Menü (JSON-Liste mit name/url)', 'json', { wide: true }),
    F('announce_enabled', '🔊 Sprachansage des Rufzeichens am Anfang eines Durchgangs', 'bool', { wide: true, help: 'Computerstimme (espeak-ng) sagt das Rufzeichen an, danach folgt der Ton – der Durchgang läuft um die Länge der Ansage verzögert' }),
    F('announce_radio', 'Ansage aufs Funkgerät', 'bool'), F('announce_frn', 'Ansage nach FRN', 'bool'),
    F('announce_spell', 'Rufzeichen sprechen als', 'select', { options: [['letters', 'Buchstaben (D O 1 T E S T)'], ['nato', 'NATO-Alphabet (Delta Oscar Eins …)']] }),
    F('announce_text', 'Ansagetext', 'text', { help: 'Platzhalter: {call} = Rufzeichen, {name} = Name – z. B. „{call}“ oder „{call} {name}“' }),
    F('announce_repeat_min', 'Je Station höchstens alle … Minuten', 'number', { help: '0 = bei jedem Durchgang' }),
    F('announce_without_call', 'Auch ohne Rufzeichen (Name ansagen)', 'bool'),
    F('announce_speed', 'Sprechtempo (Wörter/Min.)', 'number'), F('announce_level_db', 'Lautstärke (dBFS Spitze)', 'number', { step: 0.5 }),
    F('announce_pause_ms', 'Pause nach der Ansage (ms)', 'number'),
  ], extra: `<div class="banner" style="margin:12px 4px 0">🔊 <span class="grow">Ansage probehören – mit den Werten aus dem Formular: <input id="annCall" value="DO1TEST" style="width:120px;margin-left:8px;background:rgba(255,255,255,.06);color:inherit;border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:5px 9px;font:inherit"></span>
      <button class="btn secondary" type="button" id="annBtn">▶ Ansage anhören</button></div>` },
  setup: { title: '🧭 Einrichtung', custom: renderSetupPage },
  routes: { title: '🔀 Betriebsart & Routing', custom: renderRoutes },
  audio: { title: '🎚️ Klang & AGC', fields: [
    F('agc_in_frn', 'AGC Eingang FRN', 'bool'), F('agc_in_radio', 'AGC Eingang Funk', 'bool'),
    F('agc_out_frn', 'AGC Ausgang FRN', 'bool'), F('agc_out_radio', 'AGC Ausgang Funk', 'bool'),
    F('in_target_dbfs', 'Zielpegel Eingang (dBFS RMS)', 'number', { step: 0.5, help: 'Worauf jede Seite geregelt wird, bevor sie weitergeht. −20 dBFS ist ein guter Wert.' }),
    F('out_target_dbfs', 'Zielpegel Ausgang (dBFS RMS)', 'number', { step: 0.5, help: 'Pegel zum Funkgerät und nach FRN (−18 dBFS); der Limiter hält die Spitzen unter der Decke.' }),
    F('agc_max_gain_db', 'Höchste Verstärkung (dB)', 'number', { step: 0.5, help: 'So viel hebt die AGC leise Stationen höchstens an (15 dB).' }),
    F('agc_max_cut_db', 'Höchste Absenkung (dB)', 'number', { step: 0.5, help: 'So viel nimmt sie laute Stationen höchstens zurück (20 dB).' }),
    F('agc_attack_ms', 'Angriffszeit (ms)', 'number', { help: 'Wie schnell sie bei zu lauten Stellen zurückregelt – schnell: 5–15 ms.' }),
    F('agc_release_ms', 'Rückstellzeit (ms)', 'number', { help: 'Wie schnell sie danach wieder anhebt – 200–500 ms klingt natürlich, kürzer „pumpt“.' }),
    F('agc_gate_dbfs', 'Torschwelle (dBFS)', 'number', { help: 'Darunter gilt es als Pause/Rauschen: die Verstärkung bleibt stehen, Brummen und Rauschen werden nicht hochgezogen (−42 dBFS).' }),
    F('limiter_dbfs', 'Limiter-Decke (dBFS Spitze)', 'number', { step: 0.5, help: 'Keine Spitze geht darüber – nichts übersteuert (−1 dBFS).' }),
    F('frn_hpf_hz', 'FRN: Tiefen-Filter (Hz)', 'number', { help: 'Entfernt Rumpeln, Brummen und Wind aus dem FRN-Ton (GSM) – 100–150 Hz.' }),
    F('frn_presence_db', 'FRN: Mitten anheben (dB, 2,2 kHz)', 'number', { step: 0.5, help: 'GSM klingt dumpf – die Präsenz macht Stimmen verständlicher (3 dB).' }),
    F('frn_treble_db', 'FRN: Höhen anheben (dB, ab 3 kHz)', 'number', { step: 0.5, help: 'Etwas mehr Brillanz aus dem FRN-Ton (2 dB). Zu viel macht Rauschen hörbar.' }),
    F('radio_hpf_hz', 'Funk: Tiefen-Filter (Hz)', 'number', { help: 'Entfernt CTCSS-Reste und Brummen vom Funkgerät, bevor es nach FRN geht – 250–300 Hz, 24 dB/Oktave.' }),
    F('radio_out_hpf_hz', 'Senden: Brumm-Filter (Hz)', 'number', { help: 'Hochpass vor dem Mikrofon-Eingang des Funkmoduls: Brummen (50/100/150 Hz) und Gleichanteil raus – 300 Hz, 24 dB/Oktave. 0 = aus.' }),
  ], extra: `<div class="banner" style="margin:12px 4px 0">🎚️ <span class="grow">Kette je Durchgang: <b>Quelle → Filter → AGC (nur einmal) → Limiter → Ziel</b>. Regelt das Ziel selbst (AGC Ausgang), regelt der Eingang nicht zusätzlich – sonst würde Brummen in den Sprechpausen doppelt angehoben. Änderungen wirken sofort, ohne Neustart.</span></div>` },
  frn: { title: '🌐 FRN', fields: [
    F('enabled', 'FRN aktiv', 'bool'), F('server', 'Server'), F('port', 'Port', 'number'),
    F('backup_server', 'Backup-Server'), F('backup_port', 'Backup-Port', 'number'),
    F('cluster_auto', 'Master & Backup erkennen, Master hat Vorrang', 'bool', { help: 'Fragt das Dashboard des FRN-Servers (ADN-FRN-Server ab 2.21), wer Master und wer Backup ist. Nach einem Ausfall geht es zum Backup und zwischen zwei Durchgängen zurück zum Master.' }),
    F('email', 'E-Mail (FRN-Konto)'), F('password', 'Passwort (FRN)', 'password', { help: 'leer lassen = unverändert' }),
    F('callsign', 'Rufzeichen'), F('op_name', 'Name / Bezeichnung'),
    F('band', 'Band (nur Betriebsart Crosslink)', 'text', { help: 'Im Gateway-Betrieb kommt das Band automatisch aus Frequenz und Ton, z. B. 446.00625FM CTC88.5' }),
    F('net', 'Raum (Net)', 'room', { help: 'Liste vom FRN-Server – „🔄“ liest sie neu aus. Fehlt ein Raum (z. B. versteckt), „✏️ Anderer Raum …“ wählen.' }), F('description', 'Beschreibung'), F('country', 'Land'), F('city', 'Ort – Ortsteil / Locator'),
    F('version', 'Protokollversion'), F('rx_timeout_ms', 'Ende-Erkennung RX (ms)', 'number', { help: 'Kein Sprachpaket für diese Zeit = Durchgang beendet (SvxLink: 1000)' }),
    F('rx_gain_db', 'Pegel FRN → Gateway (dB)', 'number', { step: 0.5 }), F('tx_gain_db', 'Pegel Gateway → FRN (dB)', 'number', { step: 0.5 }),
    F('text_messages', 'Sprechername als FRN-Textnachricht', 'bool', { help: 'Vor jedem Durchgang über Funk, z. B. „Funk (PMR K1)“' }),
    F('text_targets', 'Textnachricht nur an diese Stationen (privat)', 'text', { help: 'Rufzeichen mit Komma – leer = öffentlich an alle im Raum.' }),
    F('sysman_server', 'System Manager (für „Passwort anfordern“)', 'text', { help: 'Standard sysman.freeradionetwork.eu – bei eigenem FRN-Netz dessen System Manager' }),
    F('sysman_port', 'System-Manager-Port', 'number'),
  ], extra: `<div class="banner" style="margin:12px 4px 0">🔑 <span class="grow">Noch kein FRN-Passwort? Rufzeichen, Name, E-Mail, Land und Ort ausfüllen und anfordern – das Passwort kommt per E-Mail.</span>
      <button class="btn" type="button" id="frnPwBtn">📧 Passwort anfordern</button></div>
    <h2 class="section-header">📋 FRN-Fehlerprotokoll <span id="frnElBadge"></span></h2>
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">Bei Problemen zuerst hier schauen: Das öffentliche Fehlerprotokoll von freeradionetwork.de nennt den Grund für abgelehnte Anmeldungen (falsches FRN-Passwort, Mehrfachverbindung, Port nicht erreichbar …), den der FRN-Server selbst nicht mitteilt. Gezeigt werden Einträge zu deinem Rufzeichen und deinen FRN-Servern; das Gateway schaut nach jeder Ablehnung von selbst hinein.</p>
    <div class="card" id="frnElList"><div class="empty">lade …</div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn secondary" type="button" id="frnElReload">🔄 Neu laden</button>
      <a class="btn secondary" href="http://log.freeradionetwork.de:60080/error_log.php" target="_blank" rel="noopener">📋 Komplettes Fehlerprotokoll öffnen ↗</a></div>` },
  radio: { title: '📻 Funkgerät & Interface', custom: renderRadio },
  sa818: { title: '📡 SA818 Funkmodul', custom: renderSa818 },
  cps: { title: '🗂️ CPS – Kanäle & Profile', custom: () => renderCps() },
  sound: { title: '🔊 Audio', custom: () => renderSound() },
  vox: { title: '🎙️ VOX & Kennung', custom: renderVox },
  leds: { title: '💡 Status-LEDs', custom: renderLeds },
  'disp-hw': { title: '🔌 Hardware', custom: renderDisplayHw },
  'disp-style': { title: '🎨 Stil & Optik', custom: renderDisplayStyle },
  'disp-gallery': { title: '🖼️ Beispiele & Größen', custom: renderDisplayGallery },
  appearance: { title: '🎨 Aussehen', custom: renderAppearance },
  emergency: { title: '🆘 Notzugang', custom: () => { const el = $('#adminBody'); el.classList.remove('card');
    return N8Emergency.view(el, { req: legalReq, toast: (m, bad) => toast(m, bad) }); } },
  legal: { title: '⚖️ Impressum & Datenschutz', custom: () => { const el = $('#adminBody'); el.classList.remove('card');
    return N8Legal.view(el, { req: legalReq, toast: m => toast(m), onChange: checkLegal }); } },
  backup: { title: '💾 Backup & Neuanfang', custom: renderBackup },
  users: { title: '👥 Benutzer', custom: () => accessView('users') },
  sessions: { title: '🔑 Sitzungen', custom: () => accessView('sessions') },
  audit: { title: '📜 Protokoll', custom: () => accessView('audit') },
  wifi: { title: '📶 WLAN', custom: renderWifi },
  ports: { title: '🔌 Ports', custom: renderPorts },
  domains: { title: '🔒 Domains & HTTPS', custom: renderDomains },
  system: { title: '🛠️ Gateway & Ereignisse', custom: renderSystem },
  'sys-dbcrypt': { title: '🔐 Datenbank-Verschlüsselung', custom: renderDbcrypt },
  'sys-update': { title: '⬆️ Update', custom: () => sysView('update') },
  'sys-services': { title: '🧩 Dienste', custom: () => sysView('services') },
  'sys-perms': { title: '🔐 Berechtigungen & sudo', custom: () => sysView('perms') },
  'sys-keepalive': { title: '💓 Keep-Alive', custom: () => sysView('keepalive') },
  'sys-crashes': { title: '💥 Abstürze', custom: () => sysView('crashes') },
};
// Admin-Menü: derselbe Baum wie in allen N8-Systemen (N8 Kit) – Betrieb · Display · Benutzer & Zugang · Darstellung · Netz & Domains · System
const ADMIN_GROUPS = [['betrieb', ['general', 'setup', 'routes', 'frn', 'radio', 'sa818', 'cps', 'sound', 'vox', 'leds', 'audio']], ['display', ['disp-hw', 'disp-style', 'disp-gallery']], ['zugang', ['users', 'sessions', 'emergency', 'audit']], ['darstellung', ['appearance', 'legal']],
  ['netz', ['wifi', 'ports', 'domains']], ['system', ['system', 'sys-dbcrypt', 'sys-update', 'sys-services', 'sys-perms', 'sys-keepalive', 'sys-crashes', 'backup']]];
const GROUP_LABELS = { display: '🖥️ Display' };
const ADMIN_OLD = { update: 'sys-update' };
// System → Update, Dienste, Berechtigungen & sudo, Keep-Alive: die N8-Kit-Ansichten, in allen N8-Systemen gleich
function sysView(name) {
  const el = $('#adminBody'); el.classList.remove('card');
  return N8Kit.sys.view(el, name, {
    req: (m, u, b) => api(u, m === 'GET' ? {} : { method: m, body: b || {} }), console: 'sudo /opt/n8gateway/scripts/n8-admin.sh',
    update: { load: async (force) => { if (force) await api('/api/admin/update/check', { method: 'POST' }); return kitUpdate(await api('/api/admin/update')); },
              onInstall: () => startUpdate() },
    onAck: crashAcked,
  });
}
// Abstürze: Hinweisfenster nach der Anmeldung (N8 Kit), Zähler im Admin-Menü
async function checkCrashes(force) {
  const d = await N8Kit.sys.crashPopup({ req: (m, u, b) => api(u, m === 'GET' ? {} : { method: m, body: b || {} }), force, onAck: crashAcked,
    open: () => { S.adminSec = 'sys-crashes'; showTab('admin'); } });
  const n = d ? d.unacked || 0 : 0;
  if (n !== (S.crashNew || 0)) { S.crashNew = n; if (!$('#tab-admin')?.classList.contains('hidden') && S.me?.user) loadAdmin(); }
}
// ⚖️ Impressum & Datenschutz (N8 Legal): Hinweisbalken für Admins, solange nicht bestätigt oder unvollständig; „!“ im Admin-Menü
const legalReq = (m, u, b) => api(u, m === 'GET' ? {} : { method: m, body: b || {} });
async function checkLegal() {
  if (!S.me?.user || !window.N8Legal) return;
  let d; try { d = await api('/api/admin/legal'); } catch (e) { return; }
  const w = !!(d.warnings || []).length;
  if (w !== !!S.legalWarn) { S.legalWarn = w; if (!$('#tab-admin')?.classList.contains('hidden')) loadAdmin(); }
  N8Legal.banner($('#legalBanner'), { req: legalReq, onOpen: () => { S.adminSec = 'legal'; showTab('admin'); } });
}
function crashAcked() { if (S.crashNew) { S.crashNew = 0; if (!$('#tab-admin')?.classList.contains('hidden')) loadAdmin(); } }

async function loadAdmin() {
  if (!S.me?.user) return;
  try { S.cfg = (await api('/api/admin/config')).config; } catch (e) { toast(e.message); return; }
  S.adminSec = ADMIN_OLD[S.adminSec] || S.adminSec;
  if (!SCHEMA[S.adminSec]) S.adminSec = 'general';
  N8Kit.nav.tree($('#adminNav'), ADMIN_GROUPS.map(([g, ids]) => ({ id: g, label: GROUP_LABELS[g] || N8Kit.nav.GROUPS[g], items: ids.map(id => ({ id, label: SCHEMA[id].title,
      ...(id === 'sys-crashes' && S.crashNew ? { badge: String(S.crashNew), badgeClass: 'bad' } : {}),
      ...(id === 'legal' && S.legalWarn ? { badge: '!', badgeClass: 'warn' } : {}) })) })),
    { active: S.adminSec, key: 'n8g-admin', onSelect: id => { S.adminSec = id; loadAdmin(); } });
  opSwitchMount($('#adminNav'));             // 🆓 Freifunk ⇄ 🎓 AFU – immer oben im Menü (gateway-cps.js)
  $('#adminBody').classList.add('card'); $('#adminBody').classList.remove('n8-sys');
  const sec = SCHEMA[S.adminSec];
  if (sec.custom) return sec.custom();
  renderForm(S.adminSec, sec.fields, sec.extra || '');
  if (S.adminSec === 'frn') { initRoomPick();
    $('#frnPwBtn').onclick = requestFrnPassword; $('#frnElReload').onclick = () => loadFrnErrorlog(true); loadFrnErrorlog(); }
  if (S.adminSec === 'general') $('#annBtn').onclick = previewAnnounce;
}

// FRN: Raum-Auswahl aus der Raumliste des Servers (live · Dashboard · kurze Anmeldung)
const ROOM_OTHER = '__other__';
function initRoomPick() {
  const sel = $('#f_frn_net'); if (!sel) return;
  $('#frnRoomsBtn').onclick = () => loadRooms(true);
  sel.onchange = () => {
    if (sel.value !== ROOM_OTHER) return;
    const cur = sel.dataset.prev || '';
    const v = (prompt('Name des Raums (genau wie auf dem FRN-Server):', cur) || '').trim();
    if (v && ![...sel.options].some(o => o.value === v)) sel.insertBefore(new Option(v + '  (eigene Eingabe)', v), sel.querySelector(`option[value="${ROOM_OTHER}"]`));
    sel.value = v || cur;
  };
  sel.onfocus = () => { if (sel.value !== ROOM_OTHER) sel.dataset.prev = sel.value; };
  ['#f_frn_server', '#f_frn_port'].forEach(q => { const el = $(q); if (el) el.addEventListener('change', () => loadRooms(true)); });
  loadRooms(false);
}
async function loadRooms(manual) {
  const sel = $('#f_frn_net'), note = $('#frnRoomsNote'), btn = $('#frnRoomsBtn'); if (!sel) return;
  const cur = sel.value, server = ($('#f_frn_server')?.value || '').trim(), port = ($('#f_frn_port')?.value || '').trim();
  note.textContent = 'Räume werden ausgelesen …'; note.className = 'room-note'; btn.disabled = true;
  try {
    const d = await api(`/api/admin/frn/rooms?server=${encodeURIComponent(server)}&port=${encodeURIComponent(port)}`);
    if ($('#f_frn_net') !== sel) return;
    const rooms = d.rooms || [];
    const names = rooms.map(r => r.name);
    const opts = rooms.map(r => [r.name, r.name + (r.clients != null ? `  · ${r.clients} ${r.clients === 1 ? 'Station' : 'Stationen'}` : '')]);
    if (cur && !names.includes(cur)) opts.unshift([cur, cur + (rooms.length ? '  (nicht in der Liste)' : '')]);
    if (!opts.length) opts.push(['', '– Raum wählen –']);
    sel.innerHTML = opts.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join('') + `<option value="${ROOM_OTHER}">✏️ Anderer Raum …</option>`;
    sel.value = cur || opts[0][0];
    note.textContent = rooms.length ? `${rooms.length} ${rooms.length === 1 ? 'Raum' : 'Räume'} ${d.note || ''}` : (d.note || 'Keine Räume gefunden');
    note.className = 'room-note ' + (rooms.length ? 'ok' : 'warn');
    if (manual && rooms.length) toast(`🔄 ${rooms.length} Räume ausgelesen`);
  } catch (e) { note.textContent = '⚠️ ' + e.message; note.className = 'room-note warn'; }
  finally { btn.disabled = false; }
}

function fieldHtml(sec, f, val) {
  const id = `f_${sec}_${f.key}`, help = f.help ? `<small>${esc(f.help)}</small>` : '';
  if (f.type === 'bool') return `<div class="field ${f.wide ? 'wide' : ''}"><label class="switch"><input type="checkbox" id="${id}" ${val ? 'checked' : ''}><span></span>${esc(f.label)}</label>${help}</div>`;
  let input;
  if (f.type === 'room') input = `<div class="room-pick"><select id="${id}"><option value="${esc(val)}" selected>${esc(val || '– Raum wählen –')}</option></select>
    <button class="btn secondary" type="button" id="frnRoomsBtn" title="Räume vom FRN-Server auslesen">🔄</button></div><small id="frnRoomsNote" class="room-note">Räume werden ausgelesen …</small>`;
  else if (f.type === 'select') input = `<select id="${id}">${f.options.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(val) ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
  else if (f.type === 'textarea') input = `<textarea id="${id}" placeholder="${val === '********' ? 'gesetzt – leer lassen = unverändert' : ''}">${val === '********' ? '' : esc(val)}</textarea>`;
  else if (f.type === 'json') input = `<textarea id="${id}">${esc(JSON.stringify(val, null, 2))}</textarea>`;
  else if (f.type === 'password') input = `<input type="password" id="${id}" autocomplete="new-password" placeholder="${val ? 'gesetzt – leer lassen = unverändert' : ''}">`;
  else input = `<input type="${f.type === 'number' ? 'number' : 'text'}" ${f.step ? `step="${f.step}"` : f.type === 'number' ? 'step="any"' : ''} id="${id}" value="${esc(val)}">`;
  return `<div class="field ${f.wide ? 'wide' : ''}"><label for="${id}">${esc(f.label)}</label>${input}${help}</div>`;
}
function readField(sec, f) {
  const el = $(`#f_${sec}_${f.key}`); if (!el) return undefined;
  if (f.type === 'bool') return el.checked;
  if (f.type === 'room' && el.value === ROOM_OTHER) return el.dataset.prev || '';
  if (f.type === 'json') { try { return JSON.parse(el.value); } catch { throw new Error(f.label + ': ungültiges JSON'); } }
  return el.value;
}
function renderForm(sec, fields, extraTop = '') {
  const c = S.cfg[sec];
  $('#adminBody').innerHTML = `${extraTop}<div class="form">${fields.map(f => fieldHtml(sec, f, c[f.key])).join('')}</div>
    <div class="form-actions"><button class="btn" id="saveBtn">💾 Speichern</button></div>`;
  $('#saveBtn').onclick = () => saveSection(sec, fields);
}
async function saveSection(sec, fields, extra = {}) {
  try {
    const vals = { ...extra };
    for (const f of fields) vals[f.key] = readField(sec, f);
    const r = await api('/api/admin/config', { method: 'POST', body: { [sec]: vals } });
    toast('✅ Gespeichert');
    if (r.restart_required) $('#restartBanner').hidden = false;
    loadInfo();
  } catch (e) { toast('⚠️ ' + e.message); }
}
$('#restartNowBtn').addEventListener('click', async () => {
  await api('/api/admin/restart', { method: 'POST' }); $('#restartBanner').hidden = true; toast('🔄 Gateway startet neu …');
});

function renderRoutes() {
  const r = S.cfg.routes, g = S.cfg.general;
  $('#adminBody').innerHTML = `<h2 class="section-header">🔀 Betriebsart</h2>
    <div class="wiz-cards">
      <button type="button" class="wiz-card ${g.op_mode !== 'crosslink' ? 'active' : ''}" data-m="gateway"><b>📻 Gateway</b><span>FRN-Client-Typ 1 (Gateway)</span><small>Ein Funkgerät/SA818 hängt am Gateway – FRN sieht Frequenz und Ton im Band-Feld (z. B. 446.00625FM CTC88.5).</small></button>
      <button type="button" class="wiz-card ${g.op_mode === 'crosslink' ? 'active' : ''}" data-m="crosslink"><b>🔗 Crosslink</b><span>FRN-Client-Typ 0 (Crosslink)</span><small>Verbindet FRN mit einem anderen Funknetz über das Interface – Band-Feld frei (FRN → Band).</small></button></div>
    <p class="intro">Eine Client-Funktion (PC-Only) gibt es bewusst nicht – N8 Gateway ist nur Gateway oder Crosslink.</p>
    <h2 class="section-header">🔀 Routing</h2>
    <p class="intro">Welche Richtung wird übertragen? Änderungen wirken sofort.</p>
    <div class="form">
      <div class="field"><label class="switch"><input type="checkbox" id="r_frn_radio" ${r.frn_radio ? 'checked' : ''}><span></span>${badge('frn')} → ${badge('radio')} &nbsp;FRN aufs Funkgerät</label></div>
      <div class="field"><label class="switch"><input type="checkbox" id="r_radio_frn" ${r.radio_frn ? 'checked' : ''}><span></span>${badge('radio')} → ${badge('frn')} &nbsp;Funk nach FRN</label></div></div>
    <div class="form-actions"><button class="btn" id="saveBtn">💾 Speichern</button></div>`;
  let mode = g.op_mode || 'gateway';
  $$('#adminBody .wiz-card').forEach(c => c.onclick = () => { mode = c.dataset.m; $$('#adminBody .wiz-card').forEach(x => x.classList.toggle('active', x === c)); });
  $('#saveBtn').onclick = async () => {
    const res = await api('/api/admin/config', { method: 'POST', body: { routes: { frn_radio: $('#r_frn_radio').checked, radio_frn: $('#r_radio_frn').checked },
      ...(mode !== g.op_mode ? { general: { op_mode: mode } } : {}) } });
    g.op_mode = mode; toast('✅ Gespeichert'); if (res.restart_required) $('#restartBanner').hidden = false; loadInfo();
  };
}



// 👥 Benutzer & 🔑 Sitzungen – die Ansichten des N8 Kit nach dem Vorbild von HBlink4-FreeRadioID, gleich in allen N8-Systemen
function accessView(name) {
  const el = $('#adminBody'); el.classList.remove('card');
  return N8Kit.access.view(el, name, {
    req: (m, u, b) => api(u, m === 'GET' ? {} : { method: m, body: b || {} }), me: { username: S.me.user, role: S.me.role || 'admin' },
    roles: [{ id: 'superadmin', label: 'Superadmin', assign: 'superadmin' }, { id: 'admin', label: 'Admin', assign: 'all' }],
    fields: ['display_name'], toast: (m, bad) => toast((bad ? '⚠️ ' : '✅ ') + m),
    intro: 'Wer sich am Adminbereich anmelden darf. Superadmins dürfen zusätzlich Backups wiederherstellen, alles zurücksetzen und andere Superadmins verwalten.',
    locked: (u, me) => u.username === me.username ? '' : (u.role === 'superadmin' && me.role !== 'superadmin' ? 'nur Superadmin' : ''),
    openSelf: name === 'users' && S.openSelf ? (S.openSelf = false, true) : false,
    onSelfPassword: () => { if (S.me.role === 'superadmin') toast('🔐 Neue Backups verschlüsselt jetzt das neue Passwort. Ältere Backups öffnest du weiter mit dem alten Passwort.'); loadMe(); },
  });
}

// ---------------------------------------------------------------- 🔌 Ports – alles an einer Stelle (wie „HTTPS & web“ bei HBlink4)
async function renderPorts() {
  let d; try { d = await api('/api/admin/ports'); } catch (e) { $('#adminBody').innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const v = d.values;
  const row = (key, label, dir, proto, help, min = 1) => `<tr><td><b>${esc(label)}</b><div class="lh-name">${help}</div></td>
      <td><span class="badge ${dir === 'ein' ? 'warn' : ''}">${dir === 'ein' ? '⬇ eingehend' : '⬆ ausgehend'}</span> <span class="badge">${proto}</span></td>
      <td class="num"><input type="number" class="pt-in" data-k="${key}" min="${min}" max="65535" value="${esc(v[key] ?? '')}"></td></tr>`;
  const restartNote = d.running.web_port !== v['general.web_port'] || d.running.web_host !== v['general.web_host']
    ? `<div class="banner">♻️ <span class="grow">Gespeichert, aber noch nicht aktiv: Das Webinterface läuft noch auf ${esc(d.running.web_host)}:${esc(d.running.web_port)}. Dienst neu starten, damit ${esc(v['general.web_host'])}:${esc(v['general.web_port'])} gilt.</span><button class="btn" id="ptSvc">♻️ Dienst neu starten</button></div>` : '';
  $('#adminBody').innerHTML = `<h2 class="section-header">🔌 Ports</h2>
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">Alle Ports von N8 Gateway an einer Stelle. <b>Eingehend</b> heißt: in Firewall/Router freigeben, wenn von außen erreichbar sein soll. <b>Ausgehend</b>: die Gegenstelle muss erreichbar sein. Gespeichert wird alles mit einem Knopf; was einen Neustart braucht, steht danach oben.</p>
    ${restartNote}
    <h2 class="section-header">🌐 Webinterface</h2>
    <div class="card"><table class="tbl"><tbody>
      <tr><td><b>Web-Adresse (Bind)</b><div class="lh-name">0.0.0.0 = alle Schnittstellen (IPv4) · :: = alle (IPv4 und IPv6) · 127.0.0.1 = nur dieser Rechner (dann nur über die Domain)</div></td>
        <td><span class="badge warn">⬇ eingehend</span></td><td class="num"><input type="text" class="pt-in" data-k="general.web_host" value="${esc(v['general.web_host'] || '0.0.0.0')}" style="width:150px"></td></tr>
      ${row('general.web_port', 'Web-Port', 'ein', 'TCP', 'Webinterface und Live-Daten (http://IP:Port). Unter 1024 (z. B. 80) geht ohne root – nginx braucht dann andere Ports. Neustart des Dienstes.')}
    </tbody></table></div>
    <h2 class="section-header">🔒 Domains &amp; HTTPS (nginx)</h2>
    <div class="card"><table class="tbl"><tbody>
      ${row('https.http_port', 'HTTP-Port', 'ein', 'TCP', 'http:// der Domains und Let\'s-Encrypt-Prüfung. Let\'s Encrypt kommt immer auf Port 80 – ein anderer Port nur mit Weiterleitung im Router (außen 80 → innen dieser Port).')}
      ${row('https.https_port', 'HTTPS-Port', 'ein', 'TCP', 'https:// der Domains (Standard 443; sonst https://domain:Port). Wird sofort auf alle Domains angewandt.')}
    </tbody></table></div>
    <h2 class="section-header">🌐 FRN</h2>
    <div class="card"><table class="tbl"><tbody>
      ${row('frn.port', 'FRN-Server-Port', 'aus', 'TCP', `zu ${esc(d.frn_server || '–')} (Standard 10024)`)}
      ${row('frn.backup_port', 'FRN-Backup-Port', 'aus', 'TCP', 'zum Backup-Server, falls eingetragen')}
      ${row('frn.sysman_port', 'FRN-System-Manager-Port', 'aus', 'TCP', 'Anmeldung/Passwort beim SystemManager (Standard 10025)')}
    </tbody></table></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="ptSave">💾 Ports speichern</button></div>
    <pre id="ptOut" style="font-size:11.5px;white-space:pre-wrap;color:var(--text-dim);padding:0 4px"></pre>`;
  if ($('#ptSvc')) $('#ptSvc').onclick = async () => { await api('/api/admin/service-restart', { method: 'POST' }); toast('♻️ Dienst startet neu – danach unter der neuen Adresse öffnen'); };
  $('#ptSave').onclick = async (e) => {
    const body = {};
    $$('.pt-in').forEach(i => { body[i.dataset.k] = i.type === 'number' ? Number(i.value) : i.value.trim(); });
    e.target.disabled = true;
    try {
      const r = await api('/api/admin/ports', { method: 'POST', body });
      const lines = [r.changed && r.changed.length ? 'Geändert: ' + r.changed.join(', ') : (r.message || 'Nichts geändert')];
      if (r.nginx) lines.push('nginx: ' + (r.nginx.message || ''));
      if (r.restart_bridge) { lines.push('FRN: gilt nach einem Neustart des Gateways.'); $('#restartBanner').hidden = false; }
      $('#ptOut').textContent = lines.join('\n'); toast('✅ Ports gespeichert');
      if (r.restart_service) renderPorts();
    } catch (err) { toast('⚠️ ' + err.message); }
    e.target.disabled = false;
  };
}

// ---------------------------------------------------------------- 📶 WLAN – suchen, verbinden, gespeicherte Netze, IP (root-Helfer n8g-wifi.sh)
const WF = { scan: null, scanning: false, order: null, pick: null, prof: null, timer: null };
const WF_SEC = { 'wpa2': 'WPA2', 'wpa2/wpa3': 'WPA2/WPA3', 'wpa3': 'WPA3', 'wpa': 'WPA', 'sae': 'WPA3', 'wep': 'WEP', 'enterprise': 'Enterprise', 'open': 'offen' };
const WF_PHASE = { wartet: 'Startet', schreibe: 'Schreibe Einstellung', verbinde: 'Verbinde', 'prüfe': 'Prüfe Verbindung', 'zurück': 'Keine Verbindung – stelle alte Einstellung wieder her' };
const WF_WHAT = { connect: 'Verbinden mit', save: 'Profil gespeichert:', ip: 'IP-Einstellung', forget: 'Netz löschen', priority: 'Reihenfolge der Netze', country: 'Ländercode' };
const WF_WHY = { none: 'Kein Netz verbunden – Netz außer Reichweite oder Passwort falsch?', other: 'Das Gateway blieb im bisherigen Netz – Passwort falsch?', noip: 'Keine IP-Adresse bekommen' };
const wfWhat = a => `<span>${esc(WF_WHAT[a.kind] || a.desc || '')}</span>${['connect', 'save'].includes(a.kind) && a.target ? ` <b>${esc(a.target)}</b>` : ''}`;
function wfLast(l) {
  const ip = (l.ipv4 || [])[0];
  if (l.ok) return `${wfWhat(l)} · <span>übernommen</span>${l.ssid ? ` · <span>verbunden mit</span> <b>${esc(l.ssid)}</b>` : ''}${ip ? ` · IP <b>${esc(ip.split('/')[0])}</b>` : ''}`;
  if (l.rolled_back && l.reason_code) return `${wfWhat(l)} · <b>${esc(WF_WHY[l.reason_code] || l.reason || '')}</b><br><span>Die alte Einstellung ist wiederhergestellt.</span>${l.back && l.ssid ? ` <span>Wieder verbunden mit</span> <b>${esc(l.ssid)}</b>` : ''}`;
  return esc(l.message || '');
}
const WF_CC = ['DE', 'AT', 'CH', 'NL', 'BE', 'LU', 'FR', 'IT', 'ES', 'HU', 'SE', 'DK', 'PL', 'CZ', 'GB', 'US'];
function wfBars(pct) {
  const n = pct == null ? 0 : pct >= 75 ? 4 : pct >= 50 ? 3 : pct >= 25 ? 2 : 1;
  return `<span class="wf-bars l${n}" title="${pct == null ? '' : pct + ' %'}"><i></i><i></i><i></i><i></i></span>`;
}
const wfSecBadge = s => `<span class="badge ${s === 'open' ? 'warn' : ['wep', 'enterprise'].includes(s) ? 'off' : ''}">${s === 'open' ? '🔓' : '🔒'} ${esc(WF_SEC[s] || s)}</span>`;
async function renderWifi() {
  clearTimeout(WF.timer);
  const body = $('#adminBody');
  if (!body.querySelector('#wfRoot')) body.innerHTML = '<div class="empty">Lade WLAN …</div>';
  let d; try { d = await api('/api/admin/wifi'); } catch (e) { body.innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  if (S.adminSec !== 'wifi') return;
  WF.d = d;
  if (!WF.order || !d.apply) WF.order = null;
  const nets = d.networks || [], lan = (d.lan || []).filter(l => l.up && (l.ipv4 || []).length), x = d.xr819;
  const ip0 = (d.ipv4 || [])[0] || '';
  const running = d.apply;
  const last = d.last && d.last.time && Date.now() / 1000 - d.last.time < 900 ? d.last : null;
  const banners = [];
  if (d.missing || d.ok === false) banners.push(`<div class="banner warn">⚠️ <span class="grow">${esc(d.message || 'WLAN-Status nicht lesbar')}</span></div>`);
  if (running) banners.push(`<div class="banner"><span class="wf-spin"></span><span class="grow">${wfWhat(running)} · <span>${esc(WF_PHASE[running.phase] || running.phase || '')}</span> …<br><small>Kommt keine Verbindung, stellt das Gateway die alte Einstellung von selbst wieder her (bis etwa 1½ Minuten)</small></span></div>`);
  else if (last) banners.push(`<div class="banner ${last.ok ? '' : 'warn'}">${last.ok ? '✅' : last.rolled_back ? '↩️' : '⚠️'} <span class="grow">${wfLast(last)}</span>
      <button class="btn secondary" id="wfLastOk">OK</button></div>`);
  if (d.ok !== false && !d.present) banners.push(`<div class="banner warn">📵 <span class="grow"><span>Keine WLAN-Schnittstelle gefunden.</span>${d.dietpi_disabled ? ' <span>WLAN ist in DietPi abgeschaltet – auf der Konsole</span> <code>dietpi-config</code> <span>→ Network Options: Adapters → WiFi einschalten und neu starten.</span>' : ''}${x && !x.driver_loaded ? ' <span>Der XR819-Treiber ist nicht geladen (siehe unten)</span>' : ''}</span></div>`);
  if (d.rfkill) banners.push(`<div class="banner warn">📵 <span class="grow"><span>WLAN ist per rfkill gesperrt – auf der Konsole:</span> <code>sudo rfkill unblock wifi</code></span></div>`);
  if (d.via_wlan) banners.push(`<div class="banner warn">📶 <span class="grow">Du bist gerade über dieses WLAN mit dem Gateway verbunden. Wechselt es das Netz oder die IP-Adresse, reißt die Verbindung zum Browser ab – danach unter der neuen Adresse öffnen (steht im Router). Klappt die Verbindung nicht, geht das Gateway von selbst zurück.</span></div>`);
  const st = d.state === 'connected' ? '<span class="badge ok">verbunden</span>' : d.state === 'connecting' ? '<span class="badge warn">verbindet …</span>' : d.state === 'down' ? '<span class="badge off">keine Schnittstelle</span>' : '<span class="badge off">nicht verbunden</span>';
  const kv = (k, v) => `<div class="wf-kv"><span>${k}</span><b>${v}</b></div>`;
  const statusCard = `<div class="card wf-status">
      <div class="wf-head">${wfBars(d.connected ? d.pct : null)}<div class="grow"><div class="wf-ssid">${d.ssid ? esc(d.ssid) : '<span style="color:var(--text-dim)">–</span>'}</div><div class="lh-name">${esc(d.iface || 'wlan0')} · ${d.backend === 'networkmanager' ? 'NetworkManager' : 'ifupdown + wpa_supplicant'}</div></div>${st}</div>
      <div class="wf-grid">${kv('IP-Adresse', ip0 ? esc(ip0) + (d.ip && d.ip.mode === 'static' ? ' <span class="badge">fest</span>' : ' <span class="badge">DHCP</span>') : '–')}
        ${kv('Signal', d.dbm != null ? `${esc(d.dbm)} dBm · ${esc(d.pct)} %` : '–')}
        ${kv('Kanal', d.channel ? `${esc(d.channel)} · ${esc(d.band)}` : '–')}
        ${kv('Router', d.uplink === d.iface && d.router ? esc(d.router) : '–')}
        ${kv('Zugangspunkt', esc(d.bssid || '–'))}${kv('Übertragung', esc(d.rate || '–'))}${kv('MAC', esc(d.mac || '–'))}
        ${kv('Ländercode', esc(d.country || '–'))}
        ${kv('LAN', lan.length ? lan.map(l => `${esc(l.iface)} ${esc((l.ipv4[0] || '').split('/')[0])}`).join(', ') + ' <span class="badge ok">bleibt unberührt</span>' : '<span class="badge warn">kein LAN</span>')}
        ${kv('Internet über', esc(d.uplink || '–'))}</div></div>`;
  const xr = x ? `<h2 class="section-header">🧩 WLAN-Treiber XR819 (Orange Pi Zero)</h2>
    <div class="card"><div class="wf-grid">
      ${kv('Treiber', x.driver_origin === 'dkms' ? `<span class="badge ok">N8-DKMS</span> ${esc(x.driver_version || '')}` : x.driver_origin === 'kernel' ? `<span class="badge warn">aus dem Kernel</span> ${esc(x.driver_version || '')}` : '<span class="badge off">fehlt</span>')}
      ${kv('Geladen', x.driver_loaded ? '<span class="badge ok">ja</span>' + (x.power_save ? ` · power_save=${esc(x.power_save)}` : '') : '<span class="badge off">nein</span>')}
      ${kv('N8-Paket', esc(x.n8_package || '–'))}
      ${kv('Firmware', x.firmware_missing ? `<span class="badge off"><span>fehlt</span>: ${esc(x.firmware_missing)}</span>` : '<span class="badge ok">vorhanden</span>')}
      ${kv('WLAN-Wächter', x.watch ? '<span class="badge ok">aktiv (jede Minute)</span>' : '<span class="badge warn">aus</span>')}
      ${kv('Schwere Treiberfehler', `<span class="badge ${x.fatal_errors ? 'warn' : 'ok'}">${esc(x.fatal_errors ?? 0)}</span> <span>seit dem Start</span>`)}
      ${kv('Zuletzt neu geladen', esc(x.last_reload || '–'))}</div>
      ${x.driver_origin !== 'dkms' ? '<p class="lh-name" style="padding:8px 4px 0"><span>Den gepflegten N8-Treiber mit Stabilitäts-Fixes baut (einige Minuten)</span> <code>sudo /opt/n8gateway/install.sh --wlan</code></p>' : ''}
      ${(x.log || []).length ? `<pre class="wf-log">${esc(x.log.join('\n'))}</pre>` : ''}</div>` : '';
  const order = WF.order || nets.map(n => n.ssid);
  const byS = Object.fromEntries(nets.map(n => [n.ssid, n]));
  const inRange = s => { const m = (WF.scan?.networks || []).find(x => x.ssid === s); return !WF.scan?.networks ? '' : m ? ` <span class="badge">in Reichweite · ${esc(m.pct)} %</span>` : ' <span class="badge dim">nicht in Reichweite</span>'; };
  const savedRows = order.filter(s => byS[s]).map((s, i, a) => { const n = byS[s]; return `<tr><td class="num" style="width:34px">${i + 1}</td>
      <td><b>${esc(s)}</b> ${n.current ? '<span class="badge ok">verbunden</span>' : ''}${n.hidden ? ' <span class="badge">versteckt</span>' : ''}${inRange(s)}</td>
      <td>${wfSecBadge(n.security)}</td>
      <td><label class="switch" title="Automatisch verbinden, wenn in Reichweite"><input type="checkbox" data-auto="${esc(s)}" ${n.disabled ? '' : 'checked'} ${running ? 'disabled' : ''}><span></span>Automatisch</label></td>
      <td class="num"><button class="btn secondary" data-up="${i}" ${i === 0 || running ? 'disabled' : ''} title="nach oben">▲</button>
        <button class="btn secondary" data-down="${i}" ${i === a.length - 1 || running ? 'disabled' : ''} title="nach unten">▼</button>
        <button class="btn secondary" data-edit="${esc(s)}" ${running ? 'disabled' : ''}>✏️ Bearbeiten</button>
        <button class="btn secondary" data-wfconn="${esc(s)}" ${running || n.current ? 'disabled' : ''} title="Jetzt zu diesem Profil umschalten">📶 Umschalten</button>
        <button class="btn secondary" data-forget="${esc(s)}" ${running ? 'disabled' : ''}>🗑️ Löschen</button></td></tr>`; }).join('');
  const sc = WF.scan;
  const scanRows = sc && sc.networks ? sc.networks.map(n => `<tr class="${n.current ? 'wf-cur' : ''}"><td style="width:48px">${wfBars(n.pct)}</td>
      <td><b>${esc(n.ssid)}</b> ${n.current ? '<span class="badge ok">verbunden</span>' : n.known ? '<span class="badge">gespeichert</span>' : ''}
        <div class="lh-name">${n.dbm != null ? esc(n.dbm) + ' dBm · ' : ''}${n.aps > 1 ? esc(n.aps) + ' <span>Zugangspunkte</span> · ' : ''}${esc((n.bands || []).join(' + '))}</div></td>
      <td>${n.channel ? `<span class="lh-name">Kanal</span> ${esc(n.channel)}` : ''}</td><td>${wfSecBadge(n.security)}</td>
      <td class="num">${n.supported ? `<button class="btn ${n.current ? 'secondary' : ''}" data-pick="${esc(n.ssid)}" ${running ? 'disabled' : ''}>${n.current ? '🔑 Passwort ändern' : '📶 Verbinden'}</button>` : '<span class="lh-name">nicht unterstützt</span>'}</td></tr>`).join('') : '';
  const ip = d.ip || { mode: 'dhcp' };
  body.innerHTML = `<div id="wfRoot"><h2 class="section-header">📶 WLAN</h2>
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">Netze in Reichweite suchen, mit Passwort verbinden, gespeicherte Netze ordnen und die IP-Adresse festlegen. Jede Änderung wird geprüft: Kommt die Verbindung nicht, stellt das Gateway die alte Einstellung von selbst wieder her. Das LAN bleibt dabei unberührt.</p>
    ${banners.join('')}${statusCard}${xr}
    <h2 class="section-header">🔍 Netze in Reichweite ${sc && sc.networks ? `<span class="badge">${esc(sc.networks.length)}</span>` : ''}</h2>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wfScan" ${!d.present || running || WF.scanning ? 'disabled' : ''}>${WF.scanning ? '<span class="wf-spin"></span> Suche läuft …' : '🔍 Netze suchen'}</button>
      <button class="btn secondary" id="wfHidden" ${!d.present || running ? 'disabled' : ''}>➕ Verstecktes Netz</button>
      ${sc && sc.time ? `<span class="lh-name"><span>gesucht</span> ${esc(new Date(sc.time * 1000).toLocaleTimeString())}${sc.hidden ? ` · ${esc(sc.hidden)} <span>versteckte Netze ohne Namen</span>` : ''}</span>` : ''}</div>
    ${sc && sc.ok === false ? `<div class="banner warn">⚠️ <span class="grow">${esc(sc.message || '')}</span></div>` : ''}
    ${scanRows ? `<div class="card"><table class="tbl"><thead><tr><th></th><th>Netz</th><th>Kanal</th><th>Sicherheit</th><th></th></tr></thead><tbody>${scanRows}</tbody></table></div>` : sc && sc.ok ? '<div class="card"><div class="empty">Keine Netze gefunden.</div></div>' : ''}
    <div id="wfPick"></div>
    <h2 class="section-header">⭐ WLAN-Profile <span class="badge">${esc(nets.length)}</span></h2>
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">Das Gateway verbindet sich von selbst mit dem obersten Profil, das in Reichweite ist und auf „Automatisch“ steht – fällt ein Netz weg, nimmt es das nächste. Mit ▲ ▼ die Reihenfolge ändern, mit „Umschalten“ sofort wechseln (das Profil rückt dabei nach oben)</p>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wfNewProf" ${running ? 'disabled' : ''}>➕ Profil anlegen</button></div>
    <div class="card">${savedRows ? `<table class="tbl"><thead><tr><th>#</th><th>Profil</th><th>Sicherheit</th><th>Verbinden</th><th></th></tr></thead><tbody>${savedRows}</tbody></table>` : '<div class="empty">Noch kein Profil gespeichert.</div>'}</div>
    <div id="wfProf"></div>
    ${WF.order ? '<div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wfOrderSave">💾 Reihenfolge speichern</button><button class="btn secondary" id="wfOrderUndo">Verwerfen</button></div>' : ''}
    <h2 class="section-header">🌐 IP-Adresse im WLAN</h2>
    <div class="form"><div class="field wide"><div class="seg" id="wfMode"><label><input type="radio" name="wfmode" value="dhcp" ${ip.mode !== 'static' ? 'checked' : ''}> Automatisch (DHCP)</label>
        <label><input type="radio" name="wfmode" value="static" ${ip.mode === 'static' ? 'checked' : ''}> Feste IP-Adresse</label></div></div>
      <div class="field wf-st"><label>IP-Adresse</label><input type="text" id="wfAddr" value="${esc(ip.address || (ip0 ? ip0.split('/')[0] : ''))}" placeholder="192.168.1.50"></div>
      <div class="field wf-st"><label>Präfix</label><input type="number" id="wfPrefix" min="8" max="30" value="${esc(ip.prefix || (ip0 ? ip0.split('/')[1] : 24))}"><small>24 = 255.255.255.0</small></div>
      <div class="field wf-st"><label>Gateway (Router)</label><input type="text" id="wfGw" value="${esc(ip.gateway || (d.uplink === d.iface ? d.router || '' : ''))}" placeholder="192.168.1.1"></div>
      <div class="field wf-st"><label>DNS-Server</label><input type="text" id="wfDns" value="${esc((ip.dns || []).join(' '))}" placeholder="192.168.1.1 9.9.9.9"><small>bis zu drei, mit Leerzeichen getrennt</small></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wfIpSave" ${running || !d.present ? 'disabled' : ''}>💾 IP-Einstellung übernehmen</button></div>
    <h2 class="section-header">🗺️ Land</h2>
    <div class="form"><div class="field"><label>Ländercode</label><select id="wfCc">${[...new Set([d.country || 'DE', ...WF_CC])].filter(Boolean).map(c => `<option ${c === (d.country || 'DE') ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select>
      <small>Bestimmt die erlaubten Kanäle und Sendeleistung (DE: Kanal 1–13)</small></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn secondary" id="wfCcSave" ${running ? 'disabled' : ''}>💾 Ländercode speichern</button></div>
    ${d.config_file ? `<p class="lh-name" style="padding:4px"><span>Einstellungen:</span> <code>${esc(d.config_file)}</code> · <span>Sicherung und Protokoll:</span> <code>/var/lib/n8gateway/wifi/</code></p>` : ''}</div>`;
  if (WF.pick) wfPickForm();
  if (WF.prof) wfProfForm();
  $('#wfNewProf').onclick = () => { WF.prof = { new: true, ssid: '', security: 'wpa', hidden: false, auto: true }; wfProfForm(true); };
  $$('[data-edit]').forEach(b => b.onclick = () => { const n = byS[b.dataset.edit]; WF.prof = { ssid: n.ssid, old: n.ssid, security: n.security, hidden: n.hidden, auto: !n.disabled, current: n.current }; wfProfForm(true); });
  $$('[data-auto]').forEach(c => c.onchange = () => { const n = byS[c.dataset.auto];
    if (!c.checked && n.current && !confirm(`„${n.ssid}“ ist gerade verbunden. Ohne „Automatisch“ trennt das Gateway und wechselt zum nächsten Profil. Weiter?`)) { c.checked = true; return; }
    wfAct('/api/admin/wifi/save', { ssid: n.ssid, old_ssid: n.ssid, password: '', security: n.security, hidden: n.hidden, auto: c.checked }); });
  const stMode = () => { const st = $('input[name=wfmode]:checked')?.value === 'static'; $$('.wf-st').forEach(f => f.style.display = st ? '' : 'none'); };
  $$('input[name=wfmode]').forEach(r => r.onchange = stMode); stMode();
  if ($('#wfLastOk')) $('#wfLastOk').onclick = e => { e.target.closest('.banner').remove(); };
  $('#wfScan').onclick = wfScan;
  $('#wfHidden').onclick = () => { WF.pick = { ssid: '', security: 'wpa', hidden: true, manual: true }; wfPickForm(true); };
  $$('[data-pick]').forEach(b => b.onclick = () => { const n = (WF.scan?.networks || []).find(x => x.ssid === b.dataset.pick); WF.pick = { ssid: n.ssid, security: n.security, known: n.known, current: n.current }; wfPickForm(true); });
  $$('[data-wfconn]').forEach(b => b.onclick = () => { const n = byS[b.dataset.wfconn]; wfConnect({ ssid: n.ssid, password: '', security: n.security, hidden: n.hidden }); });
  $$('[data-forget]').forEach(b => b.onclick = async () => {
    const s = b.dataset.forget;
    if (!confirm(`„${s}“ löschen? Das gespeicherte Passwort ist danach weg.`)) return;
    wfAct('/api/admin/wifi/forget', { ssid: s });
  });
  const move = (i, dlt) => { const o = [...order]; const j = i + dlt; [o[i], o[j]] = [o[j], o[i]]; WF.order = o; renderWifi(); };
  $$('[data-up]').forEach(b => b.onclick = () => move(+b.dataset.up, -1));
  $$('[data-down]').forEach(b => b.onclick = () => move(+b.dataset.down, 1));
  if ($('#wfOrderSave')) $('#wfOrderSave').onclick = () => { const o = WF.order; WF.order = null; wfAct('/api/admin/wifi/priority', { order: o }); };
  if ($('#wfOrderUndo')) $('#wfOrderUndo').onclick = () => { WF.order = null; renderWifi(); };
  $('#wfIpSave').onclick = () => {
    const mode = $('input[name=wfmode]:checked').value;
    const b = mode === 'dhcp' ? { mode } : { mode, address: $('#wfAddr').value.trim(), prefix: Number($('#wfPrefix').value), gateway: $('#wfGw').value.trim(), dns: $('#wfDns').value.trim() };
    if (d.via_wlan && !confirm('Du bist über dieses WLAN verbunden. Ändert sich die IP-Adresse, ist das Webinterface danach unter der neuen Adresse erreichbar. Weiter?')) return;
    wfAct('/api/admin/wifi/ip', b);
  };
  $('#wfCcSave').onclick = () => wfAct('/api/admin/wifi/country', { country: $('#wfCc').value });
  if (running) WF.timer = setTimeout(() => { if (S.adminSec === 'wifi' && !$('#tab-admin')?.classList.contains('hidden')) renderWifi(); }, 2500);
}
function wfProfForm(scroll) {
  const p = WF.prof, el = $('#wfProf'); if (!el || !p) return;
  const sec = ['wpa2', 'wpa2/wpa3', 'wpa'].includes(p.security) ? 'wpa' : p.security === 'wpa3' ? 'sae' : p.security;
  el.innerHTML = `<div class="card wf-pick"><h3 style="margin:0 0 8px">${p.new ? '➕ <span>Neues WLAN-Profil</span>' : `✏️ <span>Profil bearbeiten</span> <b>${esc(p.old)}</b>`}</h3>
    <div class="form"><div class="field"><label>Netzname (SSID)</label><input type="text" id="wpSsid" maxlength="32" autocomplete="off" value="${esc(p.ssid)}"></div>
      <div class="field"><label>Sicherheit</label><select id="wpSec"><option value="wpa" ${sec === 'wpa' ? 'selected' : ''}>WPA2 / WPA (Passwort)</option><option value="sae" ${sec === 'sae' ? 'selected' : ''}>WPA3 (SAE)</option><option value="open" ${sec === 'open' ? 'selected' : ''}>offen (ohne Passwort)</option></select></div>
      <div class="field wp-pw"><label>Passwort</label><div class="wf-pwrow"><input type="password" id="wpPw" maxlength="64" autocomplete="new-password" placeholder="${p.new ? '8–63 Zeichen' : 'leer lassen = gespeichertes Passwort'}"><button class="btn secondary" type="button" id="wpEye" title="Passwort zeigen">👁️</button></div></div>
      <div class="field"><label class="switch"><input type="checkbox" id="wpHid" ${p.hidden ? 'checked' : ''}><span></span>Netz ist versteckt</label>
        <label class="switch"><input type="checkbox" id="wpAuto" ${p.auto ? 'checked' : ''}><span></span>Automatisch verbinden, wenn in Reichweite</label></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wpSave">💾 Speichern</button><button class="btn secondary" id="wpSaveGo">📶 Speichern &amp; umschalten</button><button class="btn secondary" id="wpCancel">Abbrechen</button></div>
    <p class="lh-name" style="padding:0 4px;white-space:normal">Speichern legt das Profil nur ab – das Gateway bleibt im aktuellen Netz (neue Profile kommen ans Ende der Liste). Betrifft die Änderung das gerade verbundene Netz, wird neu verbunden und geprüft; klappt es nicht, gilt wieder die alte Einstellung.</p></div>`;
  const ps = () => { $('.wp-pw').style.display = $('#wpSec').value === 'open' ? 'none' : ''; }; $('#wpSec').onchange = ps; ps();
  $('#wpEye').onclick = () => { const i = $('#wpPw'); i.type = i.type === 'password' ? 'text' : 'password'; };
  $('#wpCancel').onclick = () => { WF.prof = null; el.innerHTML = ''; };
  const body = () => {
    const b = { ssid: $('#wpSsid').value, password: $('#wpPw').value, security: $('#wpSec').value, hidden: $('#wpHid').checked, auto: $('#wpAuto').checked };
    if (!p.new) b.old_ssid = p.old;
    if (!b.ssid) { $('#wpSsid').focus(); return null; }
    const needPw = b.security !== 'open' && (p.new || b.ssid !== p.old || b.security !== sec);
    if ((needPw || b.password) && (b.password.length < 8 || b.password.length > 64) && b.security !== 'open') { toast('⚠️ Passwort: 8–63 Zeichen'); $('#wpPw').focus(); return null; }
    return b;
  };
  $('#wpSave').onclick = () => { const b = body(); if (!b) return; WF.prof = null; wfAct('/api/admin/wifi/save', b); };
  $('#wpSaveGo').onclick = async () => { const b = body(); if (!b) return; WF.prof = null;
    try { const r = await api('/api/admin/wifi/save', { method: 'POST', body: b }); if (!r.ok) { toast('⚠️ ' + (r.message || '')); renderWifi(); return; } } catch (e) { toast('⚠️ ' + e.message); return; }
    await wfWaitIdle(); wfConnect({ ssid: b.ssid, password: '', security: b.security, hidden: b.hidden }); };
  if (scroll) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  $(p.new ? '#wpSsid' : '#wpPw')?.focus();
}
async function wfWaitIdle() { for (let i = 0; i < 60; i++) { try { const d = await api('/api/admin/wifi'); if (!d.apply) return; } catch (e) { return; } await new Promise(r => setTimeout(r, 1500)); } }
function wfPickForm(scroll) {
  const p = WF.pick, el = $('#wfPick'); if (!el || !p) return;
  const sec = ['wpa2', 'wpa2/wpa3', 'wpa'].includes(p.security) ? 'wpa' : p.security === 'wpa3' ? 'sae' : p.security;
  el.innerHTML = `<div class="card wf-pick"><h3 style="margin:0 0 8px">📶 <span>${p.manual ? 'Verstecktes Netz verbinden' : 'Verbinden mit'}</span> ${p.manual ? '' : `<b>${esc(p.ssid)}</b>`}</h3>
    <div class="form">${p.manual ? '<div class="field"><label>Netzname (SSID)</label><input type="text" id="wfSsid" maxlength="32" autocomplete="off"></div>' : ''}
      <div class="field"><label>Sicherheit</label><select id="wfSec" ${p.manual ? '' : 'disabled'}><option value="wpa" ${sec === 'wpa' ? 'selected' : ''}>WPA2 / WPA (Passwort)</option><option value="sae" ${sec === 'sae' ? 'selected' : ''}>WPA3 (SAE)</option><option value="open" ${sec === 'open' ? 'selected' : ''}>offen (ohne Passwort)</option></select></div>
      <div class="field wf-pw"><label>Passwort</label><div class="wf-pwrow"><input type="password" id="wfPw" maxlength="64" autocomplete="new-password" placeholder="${p.known ? 'leer lassen = gespeichertes Passwort' : '8–63 Zeichen'}"><button class="btn secondary" type="button" id="wfEye" title="Passwort zeigen">👁️</button></div></div>
      ${p.manual ? '' : '<div class="field"><label>&nbsp;</label><label class="switch"><input type="checkbox" id="wfHid"><span></span>Netz ist versteckt</label></div>'}</div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wfGo">📶 Verbinden</button><button class="btn secondary" id="wfCancel">Abbrechen</button></div>
    <p class="lh-name" style="padding:0 4px;white-space:normal">Das Netz wird gespeichert, ganz nach oben gesetzt und sofort verbunden. Klappt es nicht (z. B. falsches Passwort), gilt nach spätestens etwa 1½ Minuten wieder die alte Einstellung.</p></div>`;
  const ps = () => { const o = $('#wfSec').value === 'open'; $('.wf-pw').style.display = o ? 'none' : ''; }; $('#wfSec').onchange = ps; ps();
  $('#wfEye').onclick = () => { const i = $('#wfPw'); i.type = i.type === 'password' ? 'text' : 'password'; };
  $('#wfCancel').onclick = () => { WF.pick = null; el.innerHTML = ''; };
  $('#wfGo').onclick = () => {
    const ssid = p.manual ? $('#wfSsid').value : p.ssid, security = $('#wfSec').value, password = $('#wfPw').value;
    if (!ssid) { $('#wfSsid').focus(); return; }
    if (security !== 'open' && !p.known && (password.length < 8 || password.length > 64)) { toast('⚠️ Passwort: 8–63 Zeichen'); $('#wfPw').focus(); return; }
    wfConnect({ ssid, password, security, hidden: p.manual || !!$('#wfHid')?.checked });
  };
  if (scroll) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  (p.manual ? $('#wfSsid') : $('#wfPw'))?.focus();
}
async function wfScan() {
  WF.scanning = true; renderWifi();
  try { WF.scan = await api('/api/admin/wifi/scan', { method: 'POST' }); } catch (e) { WF.scan = { ok: false, message: e.message }; }
  WF.scanning = false; if (S.adminSec === 'wifi') renderWifi();
}
function wfConnect(b) {
  if (WF.d?.via_wlan && !WF.d?.networks?.find(n => n.ssid === b.ssid)?.current
      && !confirm(`Du bist über dieses WLAN verbunden. Wechselt das Gateway zu „${b.ssid}“, reißt die Verbindung zum Browser ab – danach unter der neuen Adresse öffnen. Klappt es nicht, geht das Gateway von selbst zurück. Weiter?`)) return;
  WF.pick = null; wfAct('/api/admin/wifi/connect', b);
}
async function wfAct(url, b) {
  try {
    const r = await api(url, { method: 'POST', body: b });
    toast(r.ok ? (r.started ? '⏳ Wird angewandt – die Verbindung wird geprüft' : '✅ Übernommen') : '⚠️ ' + (r.message || ''));
  } catch (e) {
    toast(WF.d?.via_wlan && /fetch|network/i.test(e.message) ? '📶 Verbindung zum Gateway unterbrochen – es wechselt gerade das Netz' : '⚠️ ' + e.message);
  }
  renderWifi();
}

// ---------------------------------------------------------------- Domains & HTTPS (Let's Encrypt)
async function renderDomains() {
  $('#adminBody').innerHTML = '<div class="empty">Lade Domains …</div>';
  let d;
  try { d = await api('/api/admin/domains'); } catch (e) { $('#adminBody').innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const set = d.settings || {};
  const days = c => c && c.days != null ? (c.days < 0 ? 'abgelaufen' : `noch ${c.days} Tage`) : '';
  const certBadge = s => !s.cert ? '<span class="badge warn">kein Zertifikat</span>'
    : s.cert.staging ? '<span class="badge warn">Test-Zertifikat</span>'
    : s.cert.days != null && s.cert.days < 14 ? `<span class="badge off">${esc(days(s.cert))}</span>` : `<span class="badge ok">gültig · ${esc(days(s.cert))}</span>`;
  const conflict = [Number(d.http_port || 80), Number(d.https_port || 443)].includes(Number(d.web_port));
  const deps = d.nginx && d.certbot;
  const hint = d.missing ? `<div class="banner">⚠️ <span class="grow">${esc(d.message)}</span></div>`
    : !d.ok ? `<div class="banner">⚠️ <span class="grow">${esc(d.message || 'Status nicht lesbar')}</span></div>`
    : conflict ? `<div class="banner">⚠️ <span class="grow">N8 Gateway lauscht selbst auf Port ${esc(d.web_port)}, den nginx für HTTP/HTTPS braucht – unter <b>🔌 Ports</b> den Web-Port (z. B. 8070) oder die nginx-Ports ändern.</span></div>`
    : !deps ? `<div class="banner">📦 <span class="grow">Für Let's Encrypt braucht es <b>nginx</b> und <b>certbot</b> auf diesem Rechner.</span><button class="btn" id="dmDeps">📦 Benötigte Pakete installieren</button></div>`
    : d.port80 && d.port80 !== 'nginx' ? `<div class="banner">⚠️ <span class="grow">Port ${esc(d.http_port || 80)} belegt <b>${esc(d.port80)}</b> – nginx kann dort nicht lauschen. Let's Encrypt prüft die Domain über Port 80.</span></div>` : '';
  const rows = (d.sites || []).map(s => `<tr><td><b>${esc(s.domain)}</b>${s.legacy ? ' <span class="badge">vom Installer</span>' : ''}
      <div class="lh-name">${s.dns && s.dns.length ? 'DNS: ' + s.dns.map(esc).join(', ') : '⚠️ DNS: kein Eintrag gefunden'} · Ports ${esc((s.listen || []).join('/'))} → 127.0.0.1:${esc(s.upstream || '?')}${s.ports_ok === false ? ' · <b style="color:#ffd60a">passt nicht zu den Ports</b>' : ''}</div></td>
      <td>${s.https ? '<span class="badge ok">HTTPS</span>' : '<span class="badge warn">nur HTTP</span>'} ${certBadge(s)}
        ${s.cert ? `<div class="lh-name">${esc(s.cert.issuer || '')} · bis ${esc(s.cert.expires || '')}</div>` : ''}</td>
      <td class="num"><a class="btn secondary" href="https://${esc(s.domain)}/" target="_blank" rel="noopener">↗</a>
        ${s.cert ? `<button class="btn secondary" data-renew="${esc(s.domain)}">🔄 Erneuern</button>` : `<button class="btn secondary" data-retry="${esc(s.domain)}">🔒 Zertifikat holen</button>`}
        <button class="btn secondary" data-rm="${esc(s.domain)}">Entfernen</button></td></tr>`).join('');
  const anyHttps = (d.sites || []).some(s => s.https);
  const mismatch = (d.sites || []).some(s => s.ports_ok === false);
  $('#adminBody').innerHTML = `<h2 class="section-header">🔒 Domains &amp; HTTPS ${d.renew_timer ? '<span class="badge ok">automatische Erneuerung an</span>' : deps ? '<span class="badge warn">Erneuerung nicht geplant</span>' : ''}</h2>
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">Eigene Domains für dieses Webinterface mit kostenlosem Zertifikat von <b>Let's Encrypt</b>. nginx nimmt die Domain auf Port ${esc(d.http_port || 80)}/${esc(d.https_port || 443)} an und leitet zu N8 Crosslink (127.0.0.1:${esc(d.web_port)}) weiter; certbot holt das Zertifikat und erneuert es automatisch rechtzeitig vor Ablauf. Voraussetzung: Die Domain zeigt per DNS auf diesen Server und Port 80 (Let's Encrypt prüft immer dort – sonst Weiterleitung im Router) und ${esc(d.https_port || 443)} sind aus dem Internet erreichbar.</p>
    ${hint}
    <p style="padding:0 4px;color:var(--text-dim);font-size:13px">nginx lauscht auf <b>HTTP ${esc(d.http_port || 80)}</b> und <b>HTTPS ${esc(d.https_port || 443)}</b> und leitet zu 127.0.0.1:${esc(d.web_port)} – ändern unter <a href="#" id="dmPorts">🔌 Ports</a>.</p>
    ${mismatch ? `<div class="banner warn">⚠️ <span class="grow">Mindestens eine Domain nutzt noch andere Ports als eingestellt.</span><button class="btn" id="dmApply">🔁 Ports auf alle Domains anwenden</button></div>` : ''}
    <div class="card">${rows ? `<table class="tbl"><thead><tr><th>Domain</th><th>Zertifikat</th><th></th></tr></thead><tbody>${rows}</tbody></table>` : '<div class="empty">Noch keine Domain.</div>'}</div>
    <h2 class="section-header">➕ Domain hinzufügen</h2>
    <div class="form"><div class="field"><label>Domain</label><input type="text" id="dmName" placeholder="gateway.example.org" autocomplete="off"></div>
      <div class="field"><label>E-Mail für Let's Encrypt</label><input type="text" inputmode="email" id="dmMail" value="${esc(set.email || '')}" placeholder="sysop@example.org" autocomplete="email"><small>Für Hinweise zum Ablauf des Zertifikats</small></div>
      <div class="field wide"><label class="switch"><input type="checkbox" id="dmStaging" ${set.staging ? 'checked' : ''}><span></span>Test-Zertifikat (Let's-Encrypt-Staging, zum Ausprobieren ohne Limits)</label></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="dmAdd" ${!d.ok || conflict || !deps ? 'disabled' : ''}>🔒 Domain anlegen &amp; Zertifikat holen</button></div>
    <pre id="dmOut" style="font-size:11.5px;white-space:pre-wrap;color:var(--text-dim);padding:0 4px"></pre>
    ${anyHttps ? `<h2 class="section-header">🛡️ Nur noch über HTTPS</h2><div class="form"><div class="field wide"><label class="switch"><input type="checkbox" id="dmLocal" ${d.web_host === '127.0.0.1' ? 'checked' : ''}><span></span>Webinterface nur noch über die Domain erreichbar (lauscht auf 127.0.0.1 statt allen Schnittstellen)</label>
      <small>Danach ist http://IP:${esc(d.web_port)} von außen zu. Der Dienst startet dafür neu.</small></div></div>` : ''}`;
  const out = (r) => { $('#dmOut').textContent = (r.message || '') + (r.log ? '\n\n' + r.log : ''); toast((r.ok ? '✅ ' : '⚠️ ') + (r.message || '')); };
  const busy = (b, t) => { b.disabled = true; b.textContent = t; $('#dmOut').textContent = 'Läuft – das kann bis zu einer Minute dauern …'; };
  $('#dmPorts').onclick = (e) => { e.preventDefault(); S.adminSec = 'ports'; loadAdmin(); };
  if ($('#dmApply')) $('#dmApply').onclick = async (e) => { busy(e.target, '🔁 …'); out(await api('/api/admin/ports/apply', { method: 'POST' })); renderDomains(); };
  if ($('#dmDeps')) $('#dmDeps').onclick = async (e) => { busy(e.target, '📦 Installiere …'); out(await api('/api/admin/domains/deps', { method: 'POST' })); renderDomains(); };
  const add = async (domain, btn) => {
    const email = $('#dmMail').value.trim();
    if (!email) { toast('⚠️ Bitte die E-Mail für Let\'s Encrypt eintragen'); $('#dmMail').focus(); return; }
    busy(btn, '🔒 Hole Zertifikat …');
    try { out(await api('/api/admin/domains', { method: 'POST', body: { domain, email, staging: $('#dmStaging').checked } })); } catch (e) { toast('⚠️ ' + e.message); }
    renderDomains();
  };
  $('#dmAdd').onclick = (e) => { const v = $('#dmName').value.trim(); if (!v) { $('#dmName').focus(); return; } add(v, e.target); };
  $$('[data-retry]').forEach(b => b.onclick = () => add(b.dataset.retry, b));
  $$('[data-renew]').forEach(b => b.onclick = async () => { busy(b, '🔄 …'); out(await api(`/api/admin/domains/${encodeURIComponent(b.dataset.renew)}/renew`, { method: 'POST' })); renderDomains(); });
  $$('[data-rm]').forEach(b => b.onclick = async () => {
    if (!confirm(`${b.dataset.rm} entfernen? Weiterleitung und Zertifikat werden gelöscht.`)) return;
    out(await api(`/api/admin/domains/${encodeURIComponent(b.dataset.rm)}`, { method: 'DELETE' })); renderDomains();
  });
  if ($('#dmLocal')) $('#dmLocal').onchange = async (e) => {
    const on = e.target.checked;
    if (!confirm(on ? 'Webinterface nur noch über die Domain erreichbar machen? Der Dienst startet neu.' : 'Webinterface wieder an allen Schnittstellen öffnen? Der Dienst startet neu.')) { e.target.checked = !on; return; }
    await api('/api/admin/domains/local-only', { method: 'POST', body: { on } }); toast('♻️ Dienst startet neu …');
  };
}

async function renderSystem() {
  const [ev, sy] = await Promise.all([api('/api/admin/events?limit=150'), api('/api/admin/system')]);
  $('#adminBody').innerHTML = `<h2 class="section-header">Gateway</h2>
    <div class="form-actions" style="justify-content:flex-start">
      <button class="btn" id="sysRestart">🔄 Gateway neu starten</button>
      <button class="btn secondary" id="sysSvc">♻️ Dienst neu starten</button>
      <a class="btn secondary" href="/api/admin/export">⬇️ Konfiguration exportieren</a>
      <label class="btn secondary" style="cursor:pointer">⬆️ Importieren<input type="file" id="sysImp" accept=".json" hidden></label>
      ${sy.reboot ? `<button class="btn danger" id="sysReboot" ${sy.sudo ? '' : 'disabled'}>⏻ Server neu starten</button>` : ''}</div>
    <h2 class="section-header">Ereignisprotokoll</h2>
    <div class="ev-list">${ev.map(e => `<div class="ev-row ${e.level === 'warn' ? 'warn' : ''}"><time>${new Date(e.ts * 1000).toLocaleString(N8Kit.locale())}</time><div>${esc(e.text)}</div></div>`).join('') || '<div class="empty">Leer.</div>'}</div>`;
  if ($('#sysReboot')) $('#sysReboot').onclick = async () => { if (!confirm('Den ganzen Server jetzt neu starten?')) return; const r = await api('/api/admin/system/reboot', { method: 'POST' }); toast(r.message); };
  $('#sysRestart').onclick = async () => { await api('/api/admin/restart', { method: 'POST' }); toast('🔄 Gateway startet neu …'); };
  $('#sysSvc').onclick = async () => { if (!confirm('Dienst komplett neu starten? Das Dashboard ist ein paar Sekunden weg.')) return; await api('/api/admin/service-restart', { method: 'POST' }); toast('♻️ Dienst startet neu …'); };
  $('#sysImp').onchange = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    try { await api('/api/admin/import', { method: 'POST', body: JSON.parse(await f.text()) }); toast('✅ Importiert'); $('#restartBanner').hidden = false; }
    catch (err) { toast('⚠️ ' + err.message); }
  };
}

function updNotes(t) {
  return t ? esc(t).replace(/^### (.*)$/gm, '<b>$1</b>').replace(/^## (.*)$/gm, '<h4 style="margin:8px 0 4px">$1</h4>').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\n/g, '<br>') : '';
}
function kitUpdate(u) {
  if (!u) return null;
  return { available: !!u.available, current: u.current, latest: u.latest || '', notes: updNotes(u.notes), checked: u.checked,
           can_install: !!(u.available && (u.systemd ?? true)), error: u.error || '', result: u.result || null, log: u.log || '',
           schedule: S.cfg?.general && !S.cfg.general.update_check ? 'aus' : 'stündlich zur vollen Stunde',
           reason: u.systemd === false ? 'Update-Dienst fehlt – einmal <code>sudo /opt/n8gateway/update.sh</code> ausführen.' : '',
           extra: [['Update-Dienst', u.systemd ? '<span class="n8-badge ok">eingerichtet</span>' : '<span class="n8-badge warn">fehlt</span>']] };
}
async function startUpdate(u) {
  if (!u) { try { u = await api('/api/admin/update'); } catch (e) { toast(e.message); return; } }
  const k = kitUpdate(u);
  return N8Kit.update.run({
    from: k.current, to: k.latest, text: k.notes,
    install: async () => {
      const r = await api('/api/admin/update/now', { method: 'POST' });
      if (!r.ok) throw new Error(r.message || 'Update konnte nicht gestartet werden');
      $('#updateBanner').hidden = true;
      return r;
    },
    version: async () => (await api('/api/me')).version,
    timeout: 600000,
  });
}
function openOwnAccount() { S.openSelf = true; S.adminSec = 'users'; showTab('admin'); }
$('#pwChangeBtn')?.addEventListener('click', () => openAccount(true));

$('#spOk').addEventListener('click', () => $('#statusModal').classList.remove('open'));

/* ---------- FRN: öffentliches Fehlerprotokoll (freeradionetwork.de) ---------- */
async function loadFrnErrorlog(force) {
  const box = $('#frnElList'); if (!box) return;
  box.innerHTML = '<div class="empty">lade das Fehlerprotokoll …</div>';
  let d; try { d = await api('/api/admin/frn/errorlog' + (force ? '?force=1' : '')); } catch (e) { box.innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const n = d.mine.reduce((a, g) => a + g.count, 0);
  $('#frnElBadge').innerHTML = d.error ? '<span class="badge warn">nicht erreichbar</span>' : n ? `<span class="badge off">${n} Einträge zu dir</span>` : '<span class="badge ok">nichts zu dir</span>';
  const row = (g) => `<tr><td style="white-space:nowrap">${esc(g.ts.slice(8, 10) + '.' + g.ts.slice(5, 7) + '. ' + g.ts.slice(11, 16))}${g.count > 1 ? `<div class="lh-name">${g.count}× seit ${esc(g.first.slice(11, 16))}</div>` : ''}</td>
      <td><span class="badge">${g.kind === 'Client' ? '👤 Client' : '🖥️ Server'}</span><div class="lh-name">${esc(g.id)}${g.name ? ', ' + esc(g.name) : ''}</div></td>
      <td><b>${esc(g.message)}</b>${g.hint ? `<div style="margin-top:3px">💡 ${esc(g.hint)}</div>` : g.hint_en ? `<div class="lh-name">${esc(g.hint_en)}</div>` : ''}</td></tr>`;
  const scope = `Rufzeichen ${esc(d.scope.callsigns.join(', ') || '–')} · Server ${esc(d.scope.servers.join(', ') || '–')}`;
  box.innerHTML = (d.error ? `<div class="empty">⚠️ ${esc(d.error)}</div>` : '')
    + (d.mine.length ? `<table class="tbl"><thead><tr><th>Zeit</th><th>Wer</th><th>Meldung</th></tr></thead><tbody>${d.mine.map(row).join('')}</tbody></table>`
      : d.error ? '' : `<div class="empty">✅ Keine Einträge zu dir in den letzten ${d.total} Einträgen des Protokolls${d.span ? ` (${esc(d.span[0].slice(11, 16))}–${esc(d.span[1].slice(11, 16))} Uhr)` : ''}.</div>`)
    + `<div class="lh-name" style="padding:8px 12px">${scope}${d.others && d.others.length ? ` · andere Stationen im Protokoll: ${d.others.slice(0, 6).map(g => esc(g.id)).join(', ')}` : ''}</div>`;
}

/* ---------- FRN: Passwort anfordern ---------- */
async function requestFrnPassword() {
  const v = {};
  for (const k of ['callsign', 'op_name', 'email', 'band', 'description', 'country', 'city', 'sysman_server', 'sysman_port']) {
    const el = $(`#f_frn_${k}`); if (el) v[k] = el.value.trim();
  }
  const miss = [['callsign', 'Rufzeichen'], ['op_name', 'Name'], ['email', 'E-Mail'], ['band', 'Band/Kanal'], ['country', 'Land'], ['city', 'Ort']].filter(([k]) => !v[k]).map(([, l]) => l);
  if (miss.length) return statusPopup('err', 'Angaben fehlen', 'Bitte ausfüllen: ' + miss.join(', '));
  if (!confirm(`FRN-Passwort für „${v.callsign}, ${v.op_name}“ an ${v.email} anfordern?`)) return;
  statusPopup('busy', 'Passwort wird angefordert …', `Verbinde mit ${v.sysman_server || 'sysman.freeradionetwork.eu'}:${v.sysman_port || 10025}`);
  try {
    const r = await api('/api/admin/frn/request-password', { method: 'POST', body: v });
    statusPopup(r.ok ? 'ok' : 'err', r.title, r.message);
  } catch (e) { statusPopup('err', 'Fehler', e.message); }
}

/* ---------- Sprachansage probehören ---------- */
async function previewAnnounce() {
  const v = { callsign: $('#annCall').value.trim() };
  for (const k of ['announce_spell', 'announce_text', 'announce_speed', 'announce_level_db', 'announce_pause_ms']) {
    const el = $(`#f_general_${k}`); if (el) v[k] = el.value;
  }
  try {
    const r = await fetch('/api/admin/announce/preview', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, body: JSON.stringify(v) });
    if (!r.ok) { const j = await r.json().catch(() => ({})); return toast('⚠️ ' + (j.detail || 'Ansage nicht möglich')); }
    const a = new Audio(URL.createObjectURL(await r.blob())); a.play();
  } catch (e) { toast('⚠️ ' + e.message); }
}

/* ---------- Backup & Neuanfang ---------- */
function renderBackup() {
  $('#adminBody').innerHTML = `
    <div class="banner warn" style="margin:12px 0;align-items:flex-start">🔐 <div class="grow"><b>WICHTIG – Superadmin-Passwort = Schlüssel des Backups</b><br>
      Das Backup wird vollständig verschlüsselt (AES-256-GCM, kein Klartext). Der Schlüssel ist das <b>Passwort des Superadmins</b> zum Zeitpunkt des Backups.
      Ohne dieses Passwort lässt sich das Backup <b>nicht</b> wiederherstellen – auch nicht vom Entwickler.
      Bitte das Superadmin-Passwort im <b>Passwortsafe</b> aufbewahren (z. B. zusammen mit dem Backup-Dateinamen).</div></div>
    <h2 class="section-header">Backup herunterladen</h2>
    <p style="color:var(--text-dim);font-size:13px;padding:0 4px">Enthält alles: Einstellungen inkl. FRN-Zugang, Funk, SA818 und Display, Benutzer, Last Heard, Statistik und Ereignisse. Eine verschlüsselte Datenbank (DB-Crypt) wird dafür entschlüsselt und im Backup neu verschlüsselt.</p>
    <div class="form"><div class="field"><label>Superadmin-Passwort (dein aktuelles Passwort)</label><input type="password" id="bkPw" autocomplete="current-password"></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="bkBtn">💾 Verschlüsseltes Backup erstellen</button><span id="bkMsg" style="font-size:13px;color:var(--text-dim)"></span></div>

    <h2 class="section-header">Backup wiederherstellen</h2>
    <div class="form"><div class="field"><label>Backupdatei (.n8gbak)</label><input type="file" id="rsFile" accept=".n8gbak"></div>
      <div class="field"><label>Superadmin-Passwort zum Zeitpunkt des Backups</label><input type="password" id="rsPw" autocomplete="off"></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn secondary" id="rsCheck">🔍 Prüfen</button><button class="btn" id="rsBtn" disabled>♻️ Wiederherstellen</button></div>
    <div id="rsInfo" style="padding:0 4px"></div>

    <h2 class="section-header">Von vorn beginnen</h2>
    <p style="color:var(--text-dim);font-size:13px;padding:0 4px">Vorher am besten ein Backup erstellen. Komplett deinstallieren geht auf dem Server mit <code>sudo /opt/n8gateway/uninstall.sh</code> (siehe Doku „Deinstallation“).</p>
    <div class="form"><div class="field"><label>Was zurücksetzen?</label><select id="rsScope">
        <option value="history">Last Heard, Statistik und Ereignisse löschen</option>
        <option value="settings">Alle Einstellungen auf Standard (Benutzer und Verlauf bleiben)</option>
        <option value="all">Alles – wie neu installiert (Login danach n8schicht / n8schicht)</option></select></div>
      <div class="field"><label>Superadmin-Passwort zur Bestätigung</label><input type="password" id="rsPw2" autocomplete="current-password"></div></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn danger" id="rsReset">⚠️ Zurücksetzen</button></div>`;
  const b64 = (f) => new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); });
  $('#bkBtn').onclick = async () => {
    $('#bkMsg').textContent = 'verschlüssele …';
    const r = await fetch('/api/admin/backup', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, body: JSON.stringify({ password: $('#bkPw').value }) });
    if (!r.ok) { let d = {}; try { d = await r.json(); } catch { /* leer */ } $('#bkMsg').textContent = '⚠️ ' + (d.detail || r.statusText); return; }
    const name = (r.headers.get('Content-Disposition') || '').match(/filename="([^"]+)"/)?.[1] || 'n8gateway-backup.n8gbak';
    const url = URL.createObjectURL(await r.blob()); const a = document.createElement('a'); a.href = url; a.download = name; a.click(); URL.revokeObjectURL(url);
    $('#bkPw').value = ''; $('#bkMsg').textContent = '✅ ' + name + ' – Passwort im Passwortsafe aufbewahren!';
  };
  let file64 = null;
  $('#rsCheck').onclick = async () => {
    const f = $('#rsFile').files[0]; if (!f) return toast('Bitte eine .n8gbak-Datei wählen');
    file64 = await b64(f);
    try {
      const r = await api('/api/admin/restore/inspect', { method: 'POST', body: { file: file64, password: $('#rsPw').value } }); const m = r.manifest;
      $('#rsInfo').innerHTML = kv([['Erstellt', new Date(m.created * 1000).toLocaleString(N8Kit.locale()) + ' von ' + esc(m.created_by)], ['Version', esc(m.version)], ['Rechner', esc(m.host)],
        ['Inhalt', esc((m.contents || []).join(', '))], ['Umfang', `${m.counts?.users} Benutzer · ${(m.counts?.lastheard || 0).toLocaleString(N8Kit.locale())} Last-Heard-Einträge`]]);
      $('#rsBtn').disabled = false;
    } catch (e) { $('#rsInfo').innerHTML = `<div class="err">⚠️ ${esc(e.message)}</div>`; $('#rsBtn').disabled = true; }
  };
  $('#rsBtn').onclick = async () => {
    if (!confirm('Backup jetzt einspielen? Alle aktuellen Daten werden ersetzt, das Gateway startet neu.')) return;
    try { await api('/api/admin/restore', { method: 'POST', body: { file: file64, password: $('#rsPw').value } }); toast('✅ Backup eingespielt – bitte neu anmelden'); setTimeout(() => location.reload(), 2000); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#rsReset').onclick = async () => {
    const sc = $('#rsScope').value;
    if (!confirm(`Wirklich zurücksetzen: ${$('#rsScope').selectedOptions[0].text}?`)) return;
    try { const r = await api('/api/admin/reset', { method: 'POST', body: { scope: sc, password: $('#rsPw2').value } }); toast('✅ Zurückgesetzt'); setTimeout(() => location.reload(), r.relogin ? 1500 : 800); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
}

/* ---------- Mithören (nur angemeldete Admins) ---------- */
const L = { ws: null, ctx: null, gain: null, next: 0, on: false };
function listenStart() {
  L.ctx = L.ctx || new (window.AudioContext || window.webkitAudioContext)();
  L.ctx.resume();
  if (!L.gain) { L.gain = L.ctx.createGain(); L.gain.connect(L.ctx.destination); }
  L.gain.gain.value = $('#listenVol').value / 100;
  L.ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/audio');
  L.ws.binaryType = 'arraybuffer';
  L.ws.onmessage = (ev) => {
    if (typeof ev.data === 'string') { const m = JSON.parse(ev.data); if (m.type === 'start') L.next = 0; return; }
    const pcm = new Int16Array(ev.data), buf = L.ctx.createBuffer(1, pcm.length, 8000), ch = buf.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
    const src = L.ctx.createBufferSource(); src.buffer = buf; src.connect(L.gain);
    const now = L.ctx.currentTime;
    if (L.next < now + 0.05 || L.next > now + 1.0) L.next = now + 0.25;   // Jitterpuffer 250 ms
    src.start(L.next); L.next += buf.duration;
  };
  L.ws.onclose = (ev) => { if (L.on && ev.code !== 4401 && ev.code !== 4403) setTimeout(() => { if (L.on) listenStart(); }, 2000); else listenStop(); };
  L.on = true; $('#listenBtn').classList.add('on'); $('#listenLbl').textContent = ' Mithören aktiv'; $('#ssListen').hidden = false;
}
function listenStop() {
  L.on = false; if (L.ws) { L.ws.onclose = null; L.ws.close(); L.ws = null; }
  $('#listenBtn').classList.remove('on'); $('#listenLbl').textContent = ' Mithören'; $('#ssListen').hidden = true;
}
$('#listenBtn').addEventListener('click', () => L.on ? listenStop() : listenStart());
function setListenVol(v, save = true) {
  $('#listenVol').value = v; $('#listenVolVal').textContent = v + ' %';
  if (L.gain) L.gain.gain.value = v / 100;
  if (save) try { localStorage.setItem('n8g_listen_vol', String(v)); } catch { /* privater Modus */ }
}
$('#listenVol').addEventListener('input', () => setListenVol(parseInt($('#listenVol').value, 10)));
$('#listenCaret').addEventListener('click', (e) => { e.stopPropagation(); $('#linksMenu').classList.remove('open'); $('#listenMenu').classList.toggle('open'); });
$('#listenPop').addEventListener('click', (e) => e.stopPropagation());
document.addEventListener('click', () => $('#listenMenu').classList.remove('open'));
try { const v = parseInt(localStorage.getItem('n8g_listen_vol'), 10); if (v >= 0 && v <= 200) setListenVol(v, false); } catch { /* ohne Speicher */ }

/* ---------- Start ---------- */
(async () => {
  try { await loadMe(); await loadInfo(); } catch { /* offline */ }
  connectWS();
  const h = location.hash.slice(1);
  if (['stats', 'nets'].includes(h) || (h === 'admin' && S.me?.user)) showTab(h);
})();

// ------------------------------------------------------------ 🎨 Aussehen (N8 Theme 2, wie in den anderen N8schicht-Projekten)
async function renderAppearance() {
  const { theme } = await api('/api/theme');
  $('#adminBody').innerHTML = `<div class="card" style="padding:16px">
      <p style="color:var(--text-dim);font-size:13px;margin-bottom:12px">Gleiche Farbtechnik wie HBlink4-FreeRadioID, adn-frn-server und N8-HotSpot:
        Profil wählen, dann jede Farbe ändern – die ganze Seite zeigt es sofort, gespeichert wird erst mit „Speichern“.</p>
      <div id="apEditor">${N8Theme.editorHtml(theme, 'ap')}</div>
      <div class="form-actions" style="justify-content:flex-start">
        <button class="btn" id="apSave">💾 Aussehen speichern</button>
        <button class="btn secondary" id="apReset">↺ N8-Standard</button></div></div>`;
  const root = $('#apEditor');
  N8Theme.bindEditor(root, t => N8Theme.apply(t));
  $('#apSave').onclick = async () => {
    try { const r = await api('/api/admin/theme', { method: 'POST', body: { theme: N8Theme.readEditor(root) } }); N8Theme.apply(r.theme); toast('Aussehen gespeichert'); }
    catch (e) { toast(e.message); }
  };
  $('#apReset').onclick = () => { N8Theme.setEditor(root, { preset: 'n8' }); N8Theme.apply({ preset: 'n8' }); };
}

/* ====================================================================== N8 Gateway: Funk, SA818, Display, DB-Crypt, Einrichtung */
const ANT_TEXT = 'Nie ohne Antenne senden! Ein SA818/SA868 oder Funkgerät ohne Antenne oder Dummy-Load kann beim Senden in Sekunden die Endstufe zerstören.';
// ⚠️ Warntafel – überall, wo gesendet werden kann (Einrichtung, SA818-Seite, PTT-Test)
/* ---------- 💡 Status-LEDs an GPIO – jede LED mit freier Funktion, Leitung und Logik; ohne Leitung nur in der Oberfläche ---------- */
const LED_CLS = { on: 'on g', blink: 'on a blink', fast: 'on b fast', beat: 'on g pulse', off: '' };
function ledCls(func, v) {
  if (v === 'off' || !v) return '';
  if (func === 'error' || func === 'antenna') return 'on r' + (v === 'blink' ? ' blink' : '');
  if (func === 'tx') return 'on r';
  if (func === 'rx') return 'on m';
  if (['serial', 'cm108', 'gpio', 'sa818'].includes(func) && v === 'blink') return 'on r blink';
  return LED_CLS[v] || '';
}
async function applyBoardPreset(board, after) {
  if (!confirm('Pinbelegung für diese Platine übernehmen? PTT, Squelch, SA818-UART und Status-LEDs werden überschrieben.')) return;
  try {
    const r = await api('/api/admin/board-preset', { method: 'POST', body: { board } });
    toast('📌 ' + r.title + ' übernommen'); $('#restartBanner').hidden = false;
    S.cfg = (await api('/api/admin/config')).config; if (after) after(r);
  } catch (e) { toast('⚠️ ' + e.message); }
}
function presetButton(dev, board) {
  const key = board === 'auto' ? dev.detected?.board : board, title = dev.presets?.[key];
  return title ? `<button class="btn secondary" type="button" data-preset="${esc(key)}">📌 Belegung übernehmen: ${esc(title)}</button>` : '';
}
async function renderLeds() {
  let d = {}; try { d = await api('/api/admin/leds'); } catch (e) { toast(e.message); return; }
  const c = S.cfg.leds, rc = S.cfg.radio, det = d.detected || {};
  const bkey = rc.board === 'auto' ? det.board : rc.board, board = d.boards?.[bkey];
  const fopts = v => Object.entries(d.funcs).map(([k, l]) => `<option value="${k}" ${k === v ? 'selected' : ''}>${esc(l)}</option>`).join('');
  const rows = d.slots.map(s => `<tr data-slot="${s.slot}">
      <td><span class="led ${ledCls(s.func, s.state)}" id="lv${s.slot}"><i></i>${s.slot}</span></td>
      <td><select id="lf${s.slot}">${fopts(s.func)}</select></td>
      <td><input type="number" id="ll${s.slot}" value="${s.line}" min="-1" max="1023" style="width:90px"></td>
      <td><label class="switch"><input type="checkbox" id="li${s.slot}" ${s.invert ? 'checked' : ''}><span></span>aktiv low</label></td>
      <td><input type="text" id="ln${s.slot}" value="${esc(s.name)}" placeholder="z. B. Pin 29 grün"></td>
      <td>${s.hw ? '🟢 GPIO' : s.line >= 0 && c.enabled ? '🔴' : '<small>nur Oberfläche</small>'} <button class="btn secondary" type="button" data-test="${s.slot}">💡 Test</button></td></tr>`).join('');
  const ledLines = Object.fromEntries(d.slots.filter(s => s.func !== 'off' && s.line >= 0).map(s => [s.line, s]));
  const pins = board?.pins?.length ? `<table class="tbl pin-tbl"><thead><tr><th>Pin</th><th>Leitung</th><th>Hinweis</th></tr></thead><tbody>${board.pins.map(([pin, line, note]) => {
      const l = ledLines[line], ptt = rc.ptt_mode === 'gpio' && line == rc.gpio_ptt_line, sql = rc.cos_mode === 'gpio' && line == rc.gpio_cos_line;
      return `<tr ${l || ptt || sql ? 'class="hl"' : ''}><td class="num">${pin}</td><td><code>${line}</code>${ptt ? ' <span class="badge tx">PTT</span>' : ''}${sql ? ' <span class="badge rx">SQL</span>' : ''}${l ? ` <span class="badge">LED ${l.slot}</span>` : ''}</td><td>${esc(note)}</td></tr>`; }).join('')}</tbody></table>` : '';
  $('#adminBody').innerHTML = `<h2 class="section-header">💡 Status-LEDs</h2>
    <p class="intro">LEDs an freien GPIO-Pins zeigen Betrieb, Senden, Empfang, FRN, die Interfaces (<b>RS232</b>, <b>CM108</b>, GPIO), das SA818 und Fehler – dieselben Zustände leuchten oben in der Live-Ansicht.
      Jede LED: Funktion, <b>Leitung</b> (GPIO-Nummer wie bei PTT/Squelch, −1 = nur in der Oberfläche) und Logik. LED mit Vorwiderstand (z. B. 330 Ω) zwischen Pin und GND, bei „aktiv low“ zwischen 3,3 V und Pin.</p>
    <div class="kv-strip">🖥️ <b>${esc(det.model || '–')}</b> · ${esc(board?.title || bkey || '–')} · ${c.enabled ? '🟢 eingeschaltet' : '○ aus'}</div>
    ${(d.errors || []).concat(d.conflicts || []).map(e => `<div class="banner warn">⚠️ <span class="grow">${esc(e)}</span></div>`).join('')}
    <div class="form">
      ${fieldHtml('leds', F('enabled', 'Status-LEDs an GPIO schalten', 'bool'), c.enabled)}
      ${fieldHtml('leds', F('gpio_chip', 'GPIO-Chip', 'text', { help: 'auto = Chip mit den Header-Pins' }), c.gpio_chip)}
      ${fieldHtml('leds', F('error_after_s', 'Fehler-LED nach … s Verbindungsausfall', 'number'), c.error_after_s)}
    </div>
    <div class="card" style="overflow-x:auto"><table class="tbl led-tbl"><thead><tr><th></th><th>Funktion</th><th>Leitung</th><th>Logik</th><th>Bezeichnung</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="form-actions">${presetButton(d, rc.board)}<button class="btn" id="saveBtn">💾 Speichern</button></div>
    <h2 class="section-header">🔆 Alle Zustände (live)</h2>
    <div class="led-grid" id="ledAll">${d.ui.map(f => `<span class="led ${ledCls(f, d.state[f])}" data-f="${f}"><i></i>${esc(d.funcs[f].split(' (')[0])}</span>`).join('')}</div>
    <p class="intro">Blinkt langsam = verbindet bzw. Fehler am Interface, flackert = PTT oder Squelch über dieses Interface, Herzschlag = Gateway läuft.</p>
    ${pins ? `<h2 class="section-header">📌 Pinbelegung ${esc(board.title)}</h2><p class="intro">${esc(board.hint || '')}</p><div class="card">${pins}</div>` : ''}`;
  $('#saveBtn').onclick = async () => {
    const v = { enabled: $('#f_leds_enabled').checked, gpio_chip: $('#f_leds_gpio_chip').value, error_after_s: $('#f_leds_error_after_s').value };
    d.slots.forEach(s => { const i = s.slot; v[`led${i}_func`] = $('#lf' + i).value; v[`led${i}_line`] = $('#ll' + i).value; v[`led${i}_invert`] = $('#li' + i).checked; v[`led${i}_name`] = $('#ln' + i).value; });
    try { await api('/api/admin/config', { method: 'POST', body: { leds: v } }); toast('✅ Gespeichert – LEDs neu geschaltet'); S.cfg = (await api('/api/admin/config')).config; setTimeout(renderLeds, 400); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
  $$('[data-test]').forEach(b => b.onclick = async () => { const r = await api('/api/admin/leds/test', { method: 'POST', body: { slot: Number(b.dataset.test) } });
    toast(r.hw ? '💡 LED ' + b.dataset.test + ' leuchtet 3 s' : 'LED ' + b.dataset.test + ' ist nicht an einen GPIO geschaltet (speichern, eingeschaltet?)'); });
  $$('[data-preset]').forEach(b => b.onclick = () => applyBoardPreset(b.dataset.preset, () => renderLeds()));
  clearInterval(S.ledTimer);
  S.ledTimer = setInterval(async () => {
    if (S.adminSec !== 'leds' || !$('#ledAll')) { clearInterval(S.ledTimer); return; }
    try { const x = await api('/api/admin/leds');
      x.slots.forEach(s => { const e = $('#lv' + s.slot); if (e) e.className = 'led ' + ledCls(s.func, s.state); });
      $$('#ledAll [data-f]').forEach(e => { e.className = 'led ' + ledCls(e.dataset.f, x.state[e.dataset.f]); }); } catch { /* weiter */ }
  }, 1000);
}

// Warntafel: groß, bis die Antenne bestätigt ist – danach nur noch eine schmale Leiste (data-ant, antennaSync()).
// Im Einrichtungsassistenten bleibt sie immer groß (wizard = true).
function antennaPanel(extra = '', wizard = false) {
  const slim = !wizard && antennaAcked();
  return `<div class="antenna-warn big${slim ? ' slim' : ''}" role="${slim ? 'note' : 'alert'}" ${wizard ? '' : 'data-ant'}><div class="aw-sign">⚠️</div><div class="grow"><b>Nie ohne Antenne senden!</b>
    <span class="aw-long">Ein SA818/SA868 oder Funkgerät ohne Antenne oder Dummy-Load kann beim Senden in Sekunden die Endstufe zerstören.
    Vor dem ersten Einschalten Antenne (oder 50-Ω-Dummy-Load) anschließen – auch beim PTT-Test und beim Programmieren.</span>
    <span class="aw-short">✅ Antenne bestätigt</span>${extra}</div></div>`;
}
// gespeicherte Bestätigung (nicht die nur für diese Sitzung aus ensureAntenna)
function antennaAcked() { return S.cfg?.sa818 ? !!S.cfg.sa818.antenna_ack : !!S.cfgLite?.antenna_ack; }
function antennaSync() {
  const slim = antennaAcked();
  document.querySelectorAll('[data-ant]').forEach((el) => { el.classList.toggle('slim', slim); el.setAttribute('role', slim ? 'note' : 'alert'); });
}
function antennaOk() { return !!S.cfg?.sa818?.antenna_ack || !!S.antAck; }
function antennaCheck() {
  const sa = S.state?.ports?.radio?.sa818;
  const need = !!S.me?.user && !!sa && !(S.cfgLite?.antenna_ack ?? S.cfg?.sa818?.antenna_ack);
  $('#antennaBanner').hidden = !need;
  antennaSync();
}
$('#antennaAckBtn').addEventListener('click', async () => {
  if (!confirm('⚠️ ' + ANT_TEXT + '\n\nIst eine Antenne oder ein Dummy-Load angeschlossen?')) return;
  try { await api('/api/admin/sa818/antenna', { method: 'POST', body: { ack: true } }); S.cfgLite = { ...(S.cfgLite || {}), antenna_ack: true };
    if (S.cfg?.sa818) S.cfg.sa818.antenna_ack = true; antennaCheck(); toast('✅ Bestätigt – danke!'); } catch (e) { toast('⚠️ ' + e.message); }
});
async function ensureAntenna() {
  if (antennaOk()) return true;
  if (!confirm('⚠️ ' + ANT_TEXT + '\n\nIst eine Antenne oder ein Dummy-Load angeschlossen?')) return false;
  S.antAck = true; return true;
}

// ---------------------------------------------------------------- 📻 Funkgerät & Interface
const PTT_MODES = [['cm108', 'CM108-Soundkarte (GPIO der USB-Soundkarte)'], ['serial', 'Serielle Schnittstelle (RTS/DTR)'], ['gpio', 'GPIO am 40-Pin-Header'], ['none', 'keine (nur Empfang/VOX)']];
const COS_MODES = [['cm108', 'CM108-Soundkarte (Taste/GPIO)'], ['serial', 'Serielle Schnittstelle (CTS/DSR/DCD/RI)'], ['gpio', 'GPIO am 40-Pin-Header (SA818: SQ)'], ['none', 'keine – dann VOX']];
const RADIO_FIELDS = [
  F('enabled', 'Funkseite aktiv', 'bool'), F('simulate', 'Vorführmodus (ohne Soundkarte und Interface)', 'bool', { help: 'Nur zum Ausprobieren – es wird nichts gesendet' }),
  F('audio_in', 'Soundkarte Aufnahme (vom Funkgerät)', 'audio-in'), F('audio_out', 'Soundkarte Wiedergabe (zum Funkgerät)', 'audio-out'),
  F('audio_buffer_ms', 'Puffer Wiedergabe (ms)', 'number', { help: '80 ms passen fast immer. Bei Knacksern höher.' }),
  F('set_mixer', 'Mischpult der Soundkarte beim Start setzen', 'bool'), F('mixer_capture_pct', 'Aufnahme-Pegel (%)', 'number'), F('mixer_playback_pct', 'Wiedergabe-Pegel (%)', 'number'),
  F('rx_gain_db', 'Pegel Funk → FRN (dB)', 'number', { step: 0.5 }), F('tx_gain_db', 'Pegel FRN → Funk (dB)', 'number', { step: 0.5 }),
  F('ptt_mode', 'PTT (Sendetaste)', 'select', { options: PTT_MODES }), F('cos_mode', 'Squelch (COS / SQ)', 'select', { options: COS_MODES }),
  F('serial_port', 'Serielle Schnittstelle', 'serial'), F('ptt_line', 'PTT-Leitung (seriell)', 'select', { options: [['rts', 'RTS'], ['dtr', 'DTR']] }),
  F('ptt_invert', 'PTT invertieren', 'bool'), F('cos_line', 'Squelch-Leitung (seriell)', 'select', { options: [['cts', 'CTS'], ['dsr', 'DSR'], ['dcd', 'DCD'], ['ri', 'RI']] }),
  F('cos_invert', 'Squelch invertieren', 'bool'),
  F('cm108_device', 'CM108-Gerät (hidraw)', 'cm108', { help: 'leer = automatisch die erste CM108/CM119-Soundkarte' }),
  F('cm108_gpio', 'CM108 PTT-GPIO', 'select', { options: [[1, 'GPIO1'], [2, 'GPIO2'], [3, 'GPIO3 (üblich)'], [4, 'GPIO4']] }), F('cm108_ptt_invert', 'CM108-PTT invertieren', 'bool'),
  F('cm108_cos', 'CM108 Squelch-Eingang', 'select', { options: [['voldn', 'Volume- (üblich)'], ['volup', 'Volume+'], ['mute', 'Mute'], ['gpio1', 'GPIO1'], ['gpio2', 'GPIO2'], ['gpio4', 'GPIO4']] }),
  F('cm108_cos_invert', 'CM108-Squelch invertieren', 'bool'),
  F('board', 'Platine', 'select', { options: [['auto', 'automatisch erkennen'], ['rpi', 'Raspberry Pi (40 Pin)'], ['opi-zero', 'OrangePi Zero / Zero LTS (H2+/H3)'], ['opi-zero3', 'OrangePi Zero 2/3 (H616/H618)'], ['tinker', 'ASUS Tinker Board (RK3288)'], ['other', 'andere']] }),
  F('gpio_chip', 'GPIO-Chip', 'gpiochip', { help: 'auto = der Chip mit den Header-Pins' }),
  F('gpio_ptt_line', 'PTT-GPIO (Leitungsnummer)', 'number', { help: 'Leitungsnummer des Chips (Raspberry Pi: BCM-Nummer). Tabelle unten.' }), F('gpio_ptt_invert', 'PTT-GPIO invertieren', 'bool'),
  F('gpio_cos_line', 'Squelch-GPIO (Leitungsnummer)', 'number'), F('gpio_cos_invert', 'Squelch-GPIO invertieren (SA818: SQ = LOW bei Empfang)', 'bool'),
  F('gpio_cos_pull', 'Pull-Widerstand Squelch', 'select', { options: [['up', 'Pull-up'], ['down', 'Pull-down'], ['none', 'keiner']] }),
  F('sql_hang_ms', 'Squelch-Nachlauf (ms)', 'number'), F('tail_ms', 'PTT-Nachlauf (ms)', 'number'), F('tx_delay_ms', 'Vorlauf vor dem Ton (ms)', 'number', { help: 'Zeit, bis das Funkgerät nach dem Tasten wirklich sendet' }),
  F('lockout_ms', 'Sperrzeit nach dem Senden (ms)', 'number', { help: 'Squelch wird so lange nach PTT-Ende ignoriert (kein Echo)' }), F('radio_timeout_s', 'Sende-Höchstdauer (s)', 'number'),
  F('freq', 'Frequenz (ohne SA818, für FRN)', 'text', { help: 'Nur Anzeige und FRN-Band – mit SA818 kommt sie vom Modul' }),
  F('tone_type', 'Ton (ohne SA818)', 'select', { options: [['none', 'keiner'], ['ctcss', 'CTCSS'], ['dcs', 'DCS']] }), F('tone', 'CTCSS/DCS (ohne SA818)'),
  F('rx_name', 'Name im Last Heard für Durchgänge über Funk'),
];
const MODE_SHOW = { serial: ['serial_port', 'ptt_line', 'ptt_invert', 'cos_line', 'cos_invert'], cm108: ['cm108_device', 'cm108_gpio', 'cm108_ptt_invert', 'cm108_cos', 'cm108_cos_invert'],
  gpio: ['board', 'gpio_chip', 'gpio_ptt_line', 'gpio_ptt_invert', 'gpio_cos_line', 'gpio_cos_invert', 'gpio_cos_pull'] };
async function renderRadio() {
  let dev = {}; try { dev = await api('/api/admin/radio/devices'); } catch { /* ohne Geräteliste */ }
  S.dev = dev;
  const c = S.cfg.radio;
  const opt = (list, val, auto) => (auto ? `<option value="${esc(auto[0])}">${esc(auto[1])}</option>` : '') + list.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(val) ? 'selected' : ''}>${esc(l)}</option>`).join('')
    + (val && !list.some(([v]) => String(v) === String(val)) && !(auto && auto[0] === val) ? `<option value="${esc(val)}" selected>${esc(val)} (nicht gefunden)</option>` : '');
  const aud = (dir) => opt((dev.audio?.[dir] || []).map(d => [d.id, d.name]), c[dir === 'capture' ? 'audio_in' : 'audio_out'], ['default', 'default (Systemstandard)']);
  const custom = {
    'audio-in': (f, v) => `<select id="f_radio_${f.key}">${aud('capture')}</select>`,
    'audio-out': (f, v) => `<select id="f_radio_${f.key}">${aud('playback')}</select>`,
    serial: (f, v) => `<select id="f_radio_${f.key}">${opt((dev.serial || []).map(d => [d.path, d.path + (d.desc ? ' – ' + d.desc : '')]), v)}</select>`,
    cm108: (f, v) => `<select id="f_radio_${f.key}">${opt((dev.cm108 || []).map(d => [d.path, d.path + ' – ' + d.name]), v, ['', 'automatisch'])}</select>`,
    gpiochip: (f, v) => `<select id="f_radio_${f.key}">${opt((dev.gpiochips || []).map(d => [d.path, `${d.path} – ${d.label} (${d.lines} Leitungen)`]), v, ['auto', 'automatisch'])}</select>`,
  };
  const field = (f) => custom[f.type] ? `<div class="field" data-k="${f.key}"><label for="f_radio_${f.key}">${esc(f.label)}</label>${custom[f.type](f, c[f.key])}${f.help ? `<small>${esc(f.help)}</small>` : ''}</div>`
    : fieldHtml('radio', f, c[f.key]).replace('<div class="field', `<div data-k="${f.key}" class="field`);
  const det = dev.detected || {};
  const board = dev.boards?.[c.board === 'auto' ? det.board : c.board];
  const pins = board ? `<table class="tbl pin-tbl"><thead><tr><th>Pin</th><th>Leitung</th><th>Hinweis</th></tr></thead><tbody>${board.pins.map(([pin, line, note]) =>
    `<tr ${line == c.gpio_ptt_line || line == c.gpio_cos_line ? 'class="hl"' : ''}><td class="num">${pin}</td><td><code>${line}</code>${line == c.gpio_ptt_line ? ' <span class="badge tx">PTT</span>' : ''}${line == c.gpio_cos_line ? ' <span class="badge rx">SQL</span>' : ''}</td><td>${esc(note)}</td></tr>`).join('')}</tbody></table>` : '';
  $('#adminBody').innerHTML = `<h2 class="section-header">📻 Funkgerät & Interface</h2>
    <p class="intro">Soundkarte und Steuerleitungen des Funkgeräts oder SA818. PTT und Squelch über <b>CM108</b>-USB-Soundkarte, <b>seriell</b> (RTS/DTR, CTS/DSR/DCD) oder <b>GPIO</b> am 40-Pin-Header. Ohne Squelch-Leitung arbeitet das Gateway mit <b>VOX</b> (Standard: aus, siehe 🎙️ VOX & Kennung).</p>
    <div class="kv-strip">🖥️ <b>${esc(det.model || '–')}</b> · erkannt als <b>${esc(dev.boards?.[det.board]?.title || det.board || '–')}</b> · ${(dev.audio?.capture || []).length} Aufnahme- / ${(dev.audio?.playback || []).length} Wiedergabegeräte · ${(dev.serial || []).length} seriell · ${(dev.cm108 || []).length} CM108 · ${(dev.gpiochips || []).length} GPIO-Chips</div>
    <div class="banner">🔊 <span class="grow">Mischpult der Soundkarte Regler für Regler, Pegel live, Einpegeln und Aufnahme-Test: <a href="#" id="rdToSound"><b>🔊 Audio</b></a>${Object.keys(c.mixer_saved || {}).length ? ' – dort gespeicherte Regler ersetzen beim Start die einfachen Pegel in % unten.' : ''}</span></div>
    <div class="form">${RADIO_FIELDS.map(field).join('')}</div>
    <div class="form-actions"><button class="btn secondary" id="rdRescan">🔄 Geräte neu suchen</button><button class="btn" id="saveBtn">💾 Speichern</button></div>
    ${pins ? `<h2 class="section-header">📌 Pinbelegung ${esc(board.title)}</h2><p class="intro">${esc(board.hint || '')}</p><div class="form-actions" style="justify-content:flex-start">${presetButton(dev, c.board)}</div><div class="card">${pins}</div>` : ''}
    <h2 class="section-header">🧪 Test</h2>
    ${antennaPanel()}
    <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap">
      <button class="btn danger" id="rdPtt">📡 PTT-Test 2 s mit 1-kHz-Ton</button>
      <button class="btn secondary" id="rdIdent">📟 Kennung jetzt senden</button>
      <button class="btn secondary" id="rdMute">${S.state?.ports?.radio?.muted ? '🔈 Senden wieder freigeben' : '🔇 Nur hören (Senden sperren)'}</button>
      ${c.simulate ? '<button class="btn secondary" id="rdSim">🟣 Squelch simulieren (3 s)</button>' : ''}</div>
    <div class="live-if" id="rdLive"></div>`;
  const vis = () => {
    const pm = $('#f_radio_ptt_mode').value, cm = $('#f_radio_cos_mode').value;
    const show = new Set([...(MODE_SHOW[pm] || []), ...(MODE_SHOW[cm] || [])]);
    Object.values(MODE_SHOW).flat().forEach(k => { const el = $(`#adminBody .field[data-k="${k}"]`); if (el) el.hidden = !show.has(k); });
    ['ptt_line', 'ptt_invert'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && pm !== 'serial') el.hidden = true; });
    ['cos_line', 'cos_invert'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && cm !== 'serial') el.hidden = true; });
    ['cm108_gpio', 'cm108_ptt_invert'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && pm !== 'cm108') el.hidden = true; });
    ['cm108_cos', 'cm108_cos_invert'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && cm !== 'cm108') el.hidden = true; });
    ['gpio_ptt_line', 'gpio_ptt_invert'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && pm !== 'gpio') el.hidden = true; });
    ['gpio_cos_line', 'gpio_cos_invert', 'gpio_cos_pull'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el && cm !== 'gpio') el.hidden = true; });
    const sa = !!S.cfg.sa818?.enabled;
    ['freq', 'tone_type', 'tone'].forEach(k => { const el = $(`[data-k="${k}"]`); if (el) el.hidden = sa; });
  };
  $('#f_radio_ptt_mode').onchange = vis; $('#f_radio_cos_mode').onchange = vis; vis();
  $('#saveBtn').onclick = () => saveSection('radio', RADIO_FIELDS);
  $('#rdRescan').onclick = () => renderRadio();
  $('#rdToSound').onclick = (e) => { e.preventDefault(); S.adminSec = 'sound'; loadAdmin(); };
  $$('[data-preset]').forEach(b => b.onclick = () => applyBoardPreset(b.dataset.preset, () => renderRadio()));
  $('#rdPtt').onclick = async () => {
    if (!await ensureAntenna()) return;
    try { await api('/api/admin/radio/ptt-test', { method: 'POST', body: { seconds: 2, antenna: true } }); toast('📡 PTT 2 s …'); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#rdIdent').onclick = async () => {
    if (!await ensureAntenna()) return;
    try { await api('/api/admin/radio/ident', { method: 'POST', body: { antenna: true } }); toast('📟 Kennung wird gesendet'); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#rdMute').onclick = async () => {
    const on = !S.state?.ports?.radio?.muted;
    try { await api('/api/admin/radio/mute', { method: 'POST', body: { on } }); toast(on ? '🔇 Senden gesperrt – nur hören' : '🔈 Senden wieder frei');
      if (S.state?.ports?.radio) S.state.ports.radio.muted = on; renderRadio(); } catch (e) { toast('⚠️ ' + e.message); }
  };
  if ($('#rdSim')) $('#rdSim').onclick = async () => {
    await api('/api/admin/radio/sim-cos', { method: 'POST', body: { on: true } });
    setTimeout(() => api('/api/admin/radio/sim-cos', { method: 'POST', body: { on: false } }), 3000);
  };
  renderRadioLive();
}
function renderRadioLive() {
  const el = $('#rdLive'); if (!el) return;
  const r = S.state?.ports?.radio || {};
  const lv = Math.max(0, Math.min(100, ((r.level ?? -90) + 60) / 60 * 100));
  el.innerHTML = `<span class="led ${r.ptt ? 'on r' : ''}"><i></i>PTT</span><span class="led ${r.cos ? 'on m' : r.cos_raw ? 'on a' : ''}"><i></i>SQL</span>
    <span class="led ${r.ready ? 'on g' : 'on r'}"><i></i>IF</span><span class="lvl"><i style="width:${lv}%"></i></span><b>${r.level != null ? Math.round(r.level) + ' dBFS' : '–'}</b>
    <span class="dim">${esc(r.error || r.audio_error || r.detail || '')}</span>`;
}

// ---------------------------------------------------------------- 🎙️ VOX & Kennung
const VOX_FIELDS = [
  F('vox', 'VOX einschalten (nur ohne Squelch-Leitung)', 'bool', { wide: true, help: 'Standard: aus. VOX öffnet nach FRN, sobald der Ton vom Funkgerät lauter als die Schwelle ist – nur wenn „Squelch“ auf „keine“ steht.' }),
  F('vox_db', 'VOX-Schwelle (dBFS)', 'range', { min: -60, max: -10, step: 1 }), F('vox_attack_ms', 'VOX-Ansprechzeit (ms)', 'number'), F('vox_hang_ms', 'VOX-Haltezeit (ms)', 'number'),
  F('courtesy_tone', 'Quittungston nach FRN-Durchgang (aufs Funkgerät)', 'bool'), F('courtesy_hz', 'Quittungston (Hz)', 'number'), F('courtesy_ms', 'Länge (ms)', 'number'), F('courtesy_db', 'Pegel (dBFS)', 'number', { step: 0.5 }),
  F('ident_enabled', 'Kennung in Morse (CW) senden', 'bool', { help: 'Für den Amateurfunk-Betrieb – lizenzfrei nicht nötig' }), F('ident_text', 'Kennung (leer = FRN-Rufzeichen)'),
  F('ident_interval_min', 'Alle … Minuten', 'number'), F('ident_after_activity', 'Nur nach Betrieb', 'bool'),
  F('ident_wpm', 'Tempo (WpM)', 'number'), F('ident_hz', 'Tonhöhe (Hz)', 'number'), F('ident_db', 'Pegel (dBFS)', 'number', { step: 0.5 }),
];
function renderVox() {
  const c = S.cfg.radio;
  const noSql = c.cos_mode === 'none';
  $('#adminBody').innerHTML = `<h2 class="section-header">🎙️ VOX & Kennung</h2>
    ${noSql ? '' : `<div class="banner">ℹ️ <span class="grow">Squelch kommt gerade über <b>${esc(c.cos_mode)}</b> – VOX ist damit wirkungslos. Für VOX unter 📻 Funkgerät & Interface „Squelch: keine“ wählen.</span></div>`}
    <div class="form">${VOX_FIELDS.map(f => f.type === 'range' ? `<div class="field"><label for="f_radio_${f.key}">${esc(f.label)} <b id="voxDbV">${c[f.key]} dBFS</b></label>
      <input type="range" id="f_radio_${f.key}" min="${f.min}" max="${f.max}" step="${f.step}" value="${esc(c[f.key])}"><div class="live-if" id="voxLive"></div></div>` : fieldHtml('radio', f, c[f.key])).join('')}</div>
    <div class="form-actions"><button class="btn" id="saveBtn">💾 Speichern</button></div>`;
  $('#f_radio_vox_db').oninput = (e) => { $('#voxDbV').textContent = e.target.value + ' dBFS'; voxLive(); };
  $('#saveBtn').onclick = () => saveSection('radio', VOX_FIELDS);
  voxLive();
}
function voxLive() {
  const el = $('#voxLive'); if (!el) return;
  const r = S.state?.ports?.radio || {}, thr = Number($('#f_radio_vox_db')?.value || -38), lv = r.level ?? -90;
  const pct = v => Math.max(0, Math.min(100, (v + 60) / 50 * 100));
  el.innerHTML = `<span class="lvl vox"><i style="width:${pct(lv)}%"></i><em style="left:${pct(thr)}%"></em></span><b>${Math.round(lv)} dBFS</b><span class="dim">${lv > thr ? '🟣 über der Schwelle' : 'darunter'}</span>`;
}

// ---------------------------------------------------------------- 📡 SA818-Funkmodul
const SA = { meta: null, scan: null };
// S-Meter (IARU: S9 = -93 dBm, 6 dB je Stufe) aus dem RSSI des Moduls – Umrechnung ungeprüft, siehe sa818.py
function smeterHtml(sm, peak, big) {
  const scale = `<div class="sm-scale">${[1, 3, 5, 7, 9].map(n => `<span>S${n}</span>`).join('')}<span class="ov">+20</span><span class="ov">+40</span><span class="ov">+60</span></div>`;
  if (!sm) return `<div class="smeter ${big ? 'big' : ''} off">${scale}<div class="sm-bar"><i style="clip-path:inset(0 100% 0 0)"></i></div><div class="sm-val">S– <small>kein RSSI</small></div></div>`;
  const pk = peak && peak.dbm > sm.dbm ? `<b class="sm-peak" style="left:${(peak.frac * 100).toFixed(1)}%"></b>` : '';
  return `<div class="smeter ${big ? 'big' : ''} ${sm.over ? 'over' : ''}">${scale}
    <div class="sm-bar"><i style="clip-path:inset(0 ${(100 - sm.frac * 100).toFixed(1)}% 0 0)"></i>${pk}</div><div class="sm-val">${esc(sm.label)} <small>≈ ${sm.dbm.toFixed(0)} dBm</small></div></div>`;
}

function listenHtml(r) {
  if (!r?.ok) return `<small class="bad">⚠️ ${esc(r?.error || 'Abhören fehlgeschlagen')}</small>`;
  return `<small>📶 Abgehört ${new Date().toLocaleTimeString(N8Kit.locale())}${r.restored ? ' · eigene Einstellung wieder geschrieben' : ' · ⚠️ eigene Einstellung konnte nicht zurückgeschrieben werden – Modul prüfen'}</small>
    <div class="sa-listen-grid">${r.results.map(x => `<div class="${x.busy == null ? 'unk' : x.busy ? 'busy' : 'free'}"><b>${esc(String(x.channel))}</b><span>${esc(x.freq)}</span><em>${x.busy == null ? '?' : x.busy ? 'belegt' : 'frei'}</em></div>`).join('')}</div>`;
}

function chanOptions(meta, band, cur) {
  const l = meta.channel_lists[band];
  return l.channels.map(([n, f]) => `<option value="${n}" ${Number(cur) === n ? 'selected' : ''}>K${n} · ${f} MHz</option>`).join('');
}
function toneSel(id, meta, type, val) {
  const list = type === 'dcs' ? meta.dcs.flatMap(c => [c + 'N', c + 'I']) : meta.ctcss;
  return `<select id="${id}">${list.map(v => `<option ${String(v) === String(val) ? 'selected' : ''}>${esc(v)}</option>`).join('')}</select>`;
}
async function renderSa818() {
  try { SA.meta = await api('/api/admin/sa818'); } catch (e) { $('#adminBody').innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const m = SA.meta, c = S.cfg.sa818, st = m.state || {}, band = c.band === '2m' ? '2m' : '70cm', afu = c.op === 'afu';
  const caps = m.caps || { family: 'sa818', label: 'SA818', features: [] }, is868 = caps.family === 'sa868s';
  const modName = (b) => is868 ? `SA868S (${b === '2m' ? 'VHF' : 'UHF'})` : (b === '2m' ? 'SA818-V' : 'SA818-U');
  const hiPow = afu && c.tx_power === 'high';
  const capsHtml = is868 ? `<div class="sa-caps"><div class="sa-caps-head"><b>🧩 Erkannt: ${esc(caps.label)}</b><span class="dim">Firmware ${esc(caps.version || c.firmware || '?')} · Zusatzfunktionen aus dem ${esc((caps.features.find(f => f.source) || {}).source || 'Datenblatt')}</span></div>
      <ul>${caps.features.map(f => `<li><span>${esc(f.title)}</span>${f.tested ? '<em class="ok">geprüft</em>' : '<em>an Hardware ungetestet</em>'}</li>`).join('')}</ul></div>` : '';
  const [lo, hi] = m.afu_ranges[band];
  const freq = (k) => `<div class="freq-pick"><input type="range" id="sa_${k}_r" min="${lo}" max="${hi}" step="0.0125" value="${esc(c[k] || lo)}">
      <input type="text" id="sa_${k}" value="${esc(c[k] || '')}" inputmode="decimal"><span>MHz</span></div>`;
  const tone = (side) => `<div class="field"><label>${side === 'tx' ? 'Ton beim Senden' : 'Ton beim Empfang (öffnet Squelch nur mit Ton)'}</label>
      <div class="tone-pick"><select id="sa_${side}_tone_type">${[['none', 'kein Ton'], ['ctcss', 'CTCSS'], ['dcs', 'DCS']].map(([v, l]) => `<option value="${v}" ${c[side + '_tone_type'] === v ? 'selected' : ''}>${l}</option>`).join('')}</select>
      <span id="sa_${side}_tone_box">${c[side + '_tone_type'] === 'none' ? '' : toneSel('sa_' + side + '_tone', m, c[side + '_tone_type'], c[side + '_tone'])}</span></div></div>`;
  const ok = st.ok === true, bad = st.ok === false;
  $('#adminBody').innerHTML = `<h2 class="section-header">📡 SA818 Funkmodul</h2>
    ${antennaPanel(`<div class="aw-extra"><label class="switch"><input type="checkbox" id="sa_ack" ${c.antenna_ack ? 'checked' : ''}><span></span>Antenne bzw. Dummy-Load ist angeschlossen (gespeichert)</label></div>`)}
    <div class="sa-head ${ok ? 'ok' : bad ? 'bad' : ''}">
      <div class="sa-chip">${esc(caps.label)}</div>
      <div class="grow"><b>${c.enabled ? (ok ? '✅ Modul geprüft' : bad ? '⚠️ Modul antwortet nicht richtig' : '⏳ noch nicht geprüft') : '○ Steuerung aus'}</b>
        <div class="dim">${esc(st.message || (c.enabled ? 'Beim Start wird das Modul gesucht, die Firmware gelesen und die Einstellung geprüft.' : 'Einschalten, dann sucht das Gateway das Modul beim Start.'))}</div></div>
      <div class="sa-fw"><small>Firmware</small><b>${esc(st.version || c.firmware || '–')}</b>${st.rssi != null ? `<small>RSSI ${st.rssi}</small>` : ''}</div>
    </div>
    ${c.rssi_poll ? `<div class="sa-smeter"><div class="sa-smeter-h"><b>📶 S-Meter (Empfang)</b><span class="dim">aus dem RSSI des Moduls · IARU: S9 = −93 dBm, 6 dB je Stufe · Umrechnung ungeprüft – kalibrieren</span></div><div id="saSmeter">${smeterHtml(st.smeter, st.smeter_peak, true)}</div></div>` : ''}
    ${capsHtml}
    <div class="form">
      ${fieldHtml('sa818', F('enabled', 'SA818/SA868 direkt steuern', 'bool', { help: 'Frequenz, Ton, Squelch, Lautstärke und Filter werden per AT-Befehl gesetzt' }), c.enabled)}
      ${fieldHtml('sa818', F('program_on_start', 'Bei jedem Start prüfen und bei Abweichung neu schreiben', 'bool'), c.program_on_start)}
      <div class="field"><label>Schnittstelle des Moduls</label><div class="room-pick"><select id="f_sa818_port">${[...new Set([c.port, ...((SA.scan?.ports || []).map(p => p.port))])].filter(Boolean).map(p => `<option ${p === c.port ? 'selected' : ''}>${esc(p)}</option>`).join('')}</select>
        <button class="btn secondary" type="button" id="saScan" title="Alle seriellen Schnittstellen nach dem Modul absuchen">🔎 Suchen</button></div><small id="saScanNote">${SA.scan ? esc(SA.scan.found ? `Gefunden an ${SA.scan.found.port} (${SA.scan.found.baud} Baud), Firmware ${SA.scan.found.version || '?'}` : 'Kein Modul gefunden') : 'OrangePi Zero: meist /dev/ttyS1 (UART1) · Raspberry Pi: /dev/serial0'}</small></div>
      ${fieldHtml('sa818', F('baud', 'Baudrate', 'select', { options: [[9600, '9600 (Standard)'], [19200, '19200'], [4800, '4800'], [38400, '38400']] }), c.baud)}
      <div class="field"><label>Funkmodul / Band</label><div class="seg band-seg" id="saBand"><button type="button" data-b="70cm" class="${band === '70cm' ? 'active' : ''}">70 cm · ${modName('70cm')}</button><button type="button" data-b="2m" class="${band === '2m' ? 'active' : ''}">2 m · ${modName('2m')}</button></div></div>
      <div class="field"><label>Betriebsart</label><div class="seg band-seg" id="saOp"><button type="button" data-o="free" class="${!afu ? 'active' : ''}">🆓 Lizenzfrei (${band === '2m' ? 'Freenet' : 'PMR446'})</button><button type="button" data-o="afu" class="${afu ? 'active' : ''}">🎓 Amateurfunk (AFU)</button></div>
        <small>${afu ? 'Nur mit Amateurfunk-Zulassung! Frequenz frei im Band ' + lo + '–' + hi + ' MHz.' : 'Standard: lizenzfrei – vorbereitete Kanalliste, 12,5 kHz, RX = TX.'}</small></div>
      ${afu ? `<div class="field"><label>Sendefrequenz (TX)</label>${freq('tx_freq')}</div><div class="field"><label>Empfangsfrequenz (RX)</label>${freq('rx_freq')}<small><label class="switch" style="display:inline-flex"><input type="checkbox" id="saSame" ${c.rx_freq === c.tx_freq ? 'checked' : ''}><span></span>gleich wie TX (Simplex)</label></small></div>
        ${is868 ? `<div class="field"><label>Sendeleistung (${esc(caps.label)})</label><div class="seg band-seg" id="saPow"><button type="button" data-p="low" class="${!hiPow ? 'active' : ''}">🔋 Niedrig (24–26 dBm)</button><button type="button" data-p="high" class="${hiPow ? 'active' : ''}">⚡ Hoch (≈ 2 W, 31–33 dBm)</button></div>
          <small>Laut Datenblatt per AT-Befehl (erstes Feld von DMOSETGROUP) · Liegt der H/L-Pin auf GND, ist das Modul fest auf niedrig. Kanalbreite beim ${esc(caps.label)} fest 12,5 kHz.</small></div>`
        : fieldHtml('sa818', F('bandwidth', 'Kanalbreite', 'select', { options: [[0, '12,5 kHz (schmal)'], [1, '25 kHz (breit)']] }), c.bandwidth)}`
      : `<div class="field"><label>${esc(m.channel_lists[band].title)}</label><select id="f_sa818_channel">${chanOptions(m, band, c.channel)}</select>${is868 ? '<small>Sendeleistung: <b>niedrig</b> (lizenzfrei fest – „Hoch“ gibt es nur im AFU-Modus)</small>' : ''}</div>`}
      ${tone('tx')}${tone('rx')}
      <div class="field"><label>Squelch (SQL) <b id="saSqV">${c.squelch}</b></label><input type="range" id="f_sa818_squelch" min="0" max="8" step="1" value="${c.squelch}"><small>0 = offen · 1 = empfindlich … 8 = nur starke Signale</small></div>
      <div class="field"><label>Lautstärke (Modul) <b id="saVolV">${c.volume}</b></label><input type="range" id="f_sa818_volume" min="1" max="8" step="1" value="${c.volume}"><small>Pegel am NF-Ausgang zur Soundkarte (6 ist meist richtig)</small></div>
      ${fieldHtml('sa818', F('emphasis', 'Pre-/De-Emphasis', 'bool'), c.emphasis)}
      ${fieldHtml('sa818', F('highpass', 'Hochpass (unterdrückt CTCSS im NF)', 'bool'), c.highpass)}
      ${fieldHtml('sa818', F('lowpass', 'Tiefpass', 'bool'), c.lowpass)}
      ${fieldHtml('sa818', F('close_tail', is868 ? 'Squelch-Tail unterdrücken (nicht im SA868S-Datenblatt – wird nur versucht)' : 'Squelch-Tail unterdrücken', 'bool'), c.close_tail)}
      ${fieldHtml('sa818', F('rssi_poll', 'Signalstärke (RSSI) und S-Meter anzeigen', 'bool'), c.rssi_poll)}
      ${fieldHtml('sa818', F('rssi_rx', 'S-Meter bei Empfang', 'select', { options: [['start', 'Einmal beim Öffnen (Standard)'], ['off', 'Bei Empfang nicht abfragen'], ['live', 'Jede Sekunde – tickt im Ton!']],
        help: 'Jede Abfrage über die serielle Leitung des SA818 ist im Ton als Ticken zu hören. Standard: eine Abfrage beim Öffnen, dabei ist der Ton ins Netz ca. 0,2 s stumm. Bei ruhigem Kanal wird alle 5 s gefragt.' }), c.rssi_rx || 'start')}
      <div class="field"><label>S-Meter Nullpunkt (dBm bei RSSI 0)</label><div class="room-pick"><input type="number" id="f_sa818_rssi_dbm_offset" step="0.5" value="${esc(c.rssi_dbm_offset ?? -200)}">
        <button class="btn secondary" type="button" id="saSmZero" title="Jetzigen RSSI-Wert (Kanal ohne Signal) als S0 übernehmen">🎯 Ruhe = S0</button></div><small>dBm = Nullpunkt + RSSI × Steigung. Kein Datenblattwert – „Ruhe = S0“ bei freiem Kanal, mit Messsender genauer.</small></div>
      <div class="field"><label>S-Meter Steigung (dB je RSSI-Schritt)</label><input type="number" id="f_sa818_rssi_dbm_slope" step="0.05" min="0.1" max="5" value="${esc(c.rssi_dbm_slope ?? 1)}"><small>Vorgabe 1,0 (ungeprüft)</small></div>
    </div>
    <div class="sa-cmd"><small>Wird ins Modul geschrieben</small><code id="saCmd">${esc(m.command || m.error)}</code><code id="saFilt">${esc(m.filter)}</code><small>FRN-Band: <b id="saFrn">${esc(m.frn_band)}</b></small></div>
    <div class="form-actions"><button class="btn secondary" id="saVerify">🔍 Modul prüfen</button>${caps.scan ? '<button class="btn secondary" id="saListen" title="Kanäle mit S+ abhören (sendet nicht)">📶 Kanäle abhören</button>' : ''}<button class="btn danger" id="saProg">⚡ Jetzt ins Modul schreiben</button><button class="btn" id="saSave">💾 Speichern</button></div>
    ${caps.scan ? `<div class="sa-listen" id="saListenBox">${SA.listen ? listenHtml(SA.listen) : '<small class="dim">📶 Kanäle abhören: das Modul prüft jede Frequenz der Kanalliste (im AFU-Modus die eingestellte) auf ein Signal – belegt oder frei. Es wird nicht gesendet. Geht nicht mit Squelch 0.</small>'}</div>` : ''}
    ${st.log?.length ? `<details class="sa-log"><summary>📜 Letzter Austausch mit dem Modul (${new Date((st.at || 0) * 1000).toLocaleTimeString(N8Kit.locale())})</summary><pre>${esc(st.log.join('\n'))}</pre></details>` : ''}`;
  const read = () => {
    const v = { enabled: $('#f_sa818_enabled').checked, program_on_start: $('#f_sa818_program_on_start').checked, port: $('#f_sa818_port').value, baud: Number($('#f_sa818_baud').value),
      band: $('#saBand .active').dataset.b, op: $('#saOp .active').dataset.o, squelch: Number($('#f_sa818_squelch').value), volume: Number($('#f_sa818_volume').value),
      emphasis: $('#f_sa818_emphasis').checked, highpass: $('#f_sa818_highpass').checked, lowpass: $('#f_sa818_lowpass').checked, close_tail: $('#f_sa818_close_tail').checked,
      rssi_poll: $('#f_sa818_rssi_poll').checked, rssi_rx: $('#f_sa818_rssi_rx').value, rssi_dbm_offset: Number($('#f_sa818_rssi_dbm_offset').value), rssi_dbm_slope: Number($('#f_sa818_rssi_dbm_slope').value) || 1 };
    v.model = v.band === '2m' ? 'SA818-V' : 'SA818-U';
    if (v.op === 'afu') { v.tx_freq = $('#sa_tx_freq').value.replace(',', '.'); v.rx_freq = $('#saSame').checked ? v.tx_freq : $('#sa_rx_freq').value.replace(',', '.');
      v.bandwidth = $('#f_sa818_bandwidth') ? Number($('#f_sa818_bandwidth').value) : 0; if ($('#saPow')) v.tx_power = $('#saPow .active').dataset.p; }
    else v.channel = Number($('#f_sa818_channel').value);
    for (const s of ['tx', 'rx']) { v[s + '_tone_type'] = $(`#sa_${s}_tone_type`).value; if ($(`#sa_${s}_tone`)) v[s + '_tone'] = $(`#sa_${s}_tone`).value; }
    return v;
  };
  let tmr = 0;
  const check = () => { clearTimeout(tmr); tmr = setTimeout(async () => {
    try { const r = await api('/api/admin/sa818/check', { method: 'POST', body: read() });
      $('#saCmd').textContent = r.ok ? r.command : '⚠️ ' + r.error; $('#saCmd').classList.toggle('bad', !r.ok); if (r.filter) $('#saFilt').textContent = r.filter; } catch { /* egal */ } }, 200); };
  $('#adminBody').addEventListener('input', check); $('#adminBody').addEventListener('change', check);
  check();                                   // ungespeicherte Umschaltung (Band, AFU, Leistung) gleich im Befehl zeigen
  $('#f_sa818_squelch').oninput = e => { $('#saSqV').textContent = e.target.value; };
  $('#f_sa818_volume').oninput = e => { $('#saVolV').textContent = e.target.value; };
  const keep = async (patch) => { Object.assign(S.cfg.sa818, read(), patch); renderSa818(); };
  $$('#saBand button').forEach(b => b.onclick = () => keep({ band: b.dataset.b, model: b.dataset.b === '2m' ? 'SA818-V' : 'SA818-U', channel: 1,
    tx_freq: String(m.afu_ranges[b.dataset.b][0] + (b.dataset.b === '2m' ? 1.5 : 3.5)), rx_freq: String(m.afu_ranges[b.dataset.b][0] + (b.dataset.b === '2m' ? 1.5 : 3.5)) }));
  $$('#saOp button').forEach(b => b.onclick = () => {
    if (b.dataset.o === 'afu' && !confirm('Amateurfunk-Betrieb nur mit gültiger Zulassung und eigenem Rufzeichen. Weiter?')) return;
    const ch = m.channel_lists[band].channels.find(x => x[0] === Number(c.channel)) || m.channel_lists[band].channels[0];
    keep(b.dataset.o === 'afu' ? { op: 'afu', tx_freq: c.op === 'afu' ? c.tx_freq : String((lo + hi) / 2), rx_freq: c.op === 'afu' ? c.rx_freq : String((lo + hi) / 2) } : { op: 'free', channel: ch[0] });
  });
  for (const s of ['tx', 'rx']) $(`#sa_${s}_tone_type`).onchange = (e) => { const t = e.target.value;
    $(`#sa_${s}_tone_box`).innerHTML = t === 'none' ? '' : toneSel('sa_' + s + '_tone', m, t, t === 'dcs' ? '023N' : '88.5'); check(); };
  if (afu) for (const k of ['tx_freq', 'rx_freq']) {
    const r = $(`#sa_${k}_r`), t = $(`#sa_${k}`);
    r.oninput = () => { t.value = Number(r.value).toFixed(5); if (k === 'tx_freq' && $('#saSame').checked) { $('#sa_rx_freq').value = t.value; $('#sa_rx_freq_r').value = t.value; } };
    t.onchange = () => { const f = Number(t.value.replace(',', '.')); if (f) { const q = Math.round(f / 0.00625) * 0.00625; t.value = q.toFixed(5); r.value = q; } if (k === 'tx_freq' && $('#saSame').checked) { $('#sa_rx_freq').value = t.value; $('#sa_rx_freq_r').value = t.value; } };
  }
  $('#saSmZero').onclick = async () => { try { const r = await api('/api/admin/sa818/smeter-zero', { method: 'POST' });
    S.cfg.sa818.rssi_dbm_offset = r.rssi_dbm_offset; $('#f_sa818_rssi_dbm_offset').value = r.rssi_dbm_offset; if ($('#saSmeter')) $('#saSmeter').innerHTML = smeterHtml(r.smeter, null, true);
    toast(`🎯 RSSI ${r.rssi} ist jetzt S0`); } catch (e) { toast('⚠️ ' + e.message); } };
  $$('#saPow button').forEach(b => b.onclick = () => { $$('#saPow button').forEach(x => x.classList.toggle('active', x === b)); check(); });
  if ($('#saListen')) $('#saListen').onclick = async (e) => {
    e.target.disabled = true; $('#saListenBox').innerHTML = '<small>📶 Höre die Kanäle ab …</small>';
    try { SA.listen = await api('/api/admin/sa818/listen', { method: 'POST' }); } catch (err) { SA.listen = { ok: false, error: err.message }; }
    $('#saListenBox').innerHTML = listenHtml(SA.listen); e.target.disabled = false; };
  $('#sa_ack').onchange = async (e) => { await api('/api/admin/sa818/antenna', { method: 'POST', body: { ack: e.target.checked } }); S.cfg.sa818.antenna_ack = e.target.checked; S.cfgLite = { ...(S.cfgLite || {}), antenna_ack: e.target.checked }; antennaCheck(); };
  $('#saScan').onclick = async (e) => {
    e.target.disabled = true; $('#saScanNote').textContent = '🔎 Suche an allen seriellen Schnittstellen …';
    try { SA.scan = await api('/api/admin/sa818/scan', { method: 'POST' }); if (SA.scan.found) { Object.assign(S.cfg.sa818, read(), { port: SA.scan.found.port, baud: SA.scan.found.baud, firmware: SA.scan.found.version }); toast(`✅ SA818 an ${SA.scan.found.port} gefunden`); }
      else toast('Kein SA818 gefunden – Verkabelung (TX/RX gekreuzt?) und UART prüfen'); renderSa818(); }
    catch (err) { toast('⚠️ ' + err.message); e.target.disabled = false; }
  };
  const save = async (quiet) => { const v = read(); const r = await api('/api/admin/config', { method: 'POST', body: { sa818: v } }); Object.assign(S.cfg.sa818, v); if (!quiet) toast('✅ Gespeichert'); if (r.restart_required) $('#restartBanner').hidden = false; loadInfo(); };
  $('#saSave').onclick = () => save().catch(e => toast('⚠️ ' + e.message));
  $('#saVerify').onclick = async () => { try { await save(true); statusPopup('busy', 'Modul wird geprüft …');
    const r = await api('/api/admin/sa818/program', { method: 'POST', body: { force: false } });
    statusPopup(r.ok ? 'ok' : 'err', r.ok ? (r.changed ? 'Modul neu eingestellt' : 'Modul passt') : 'Modul antwortet nicht', (r.version ? 'Firmware ' + r.version + ' · ' : '') + (r.message || '')); renderSa818(); }
    catch (e) { statusPopup('err', 'Prüfung fehlgeschlagen', e.message); } };
  $('#saProg').onclick = async () => { if (!await ensureAntenna()) return; try { await save(true); statusPopup('busy', 'Schreibe ins Modul …');
    const r = await api('/api/admin/sa818/program', { method: 'POST', body: { force: true } });
    statusPopup(r.ok ? 'ok' : 'err', r.ok ? 'Modul programmiert' : 'Programmieren fehlgeschlagen', (r.version ? 'Firmware ' + r.version + ' · ' : '') + (r.message || '')); renderSa818(); }
    catch (e) { statusPopup('err', 'Programmieren fehlgeschlagen', e.message); } };
}

// ---------------------------------------------------------------- 🖥️ Display: Hardware, 🎨 Stil & Optik, 🖼️ Beispiele & Größen
const DISP = { meta: null, t: 0, gscene: 'demo_rx' };
async function dispMeta() { if (!DISP.meta) DISP.meta = await api('/api/admin/display'); return DISP.meta; }
const dispIsChar = d => d?.mode === 'char';
const dispSizeLabel = (d, w, h) => dispIsChar(d) ? `${w} Zeichen × ${h} Zeilen` : `${w} × ${h}`;
const dispInch = i => String(i).replace('.', ',') + '″';
// Anschlusshinweis je Displayart – im N8-Stil als kleine Infokarte
function dispWiring(drv, bus) {
  if (drv === 'hd44780') return `<b>🔤 Zeichen-LCD mit I2C-Adapter (PCF8574)</b><br>GND → GND · VCC → <b>5 V</b> (Pin 2/4) · SDA → SDA (Pin 3) · SCL → SCL (Pin 5).<br>
    ⚠️ Der Adapter zieht SDA/SCL mit seinen Widerständen auf 5 V – der Orange Pi und der Raspberry Pi vertragen an den GPIOs nur 3,3 V.
    Entweder die beiden Pull-up-Widerstände auf dem Adapter entfernen oder einen Pegelwandler (z. B. BSS138-Modul) dazwischen setzen.<br>
    Kontrast stellt das blaue Poti am Adapter ein. Adresse meist <code>0x27</code> (PCF8574) oder <code>0x3F</code> (PCF8574A).`;
  if (bus === 'fb') return `<b>🖥️ Großes Display über den Framebuffer</b><br>HDMI und DSI erscheinen als <code>/dev/fb0</code>. SPI-Panels ab 3,5″ (ST7796, ILI9486, ILI9488 …) laufen über den Kerneltreiber
    (<code>dtoverlay=…</code> in <code>/boot/config.txt</code> bzw. <code>dietpi-config</code>) und erscheinen meist als <code>/dev/fb1</code>.<br>
    Mit „Erkennen“ siehst du alle Framebuffer samt Auflösung. Der Benutzer <code>n8gateway</code> braucht die Gruppe <code>video</code> (macht der Installer).`;
  if (bus === 'i2c') return `<b>⚫ I2C-OLED</b><br>GND → GND · VCC → 3,3 V (Pin 1) · SDA → SDA (Pin 3) · SCL → SCL (Pin 5). Adresse <code>0x3C</code>, selten <code>0x3D</code>.`;
  return `<b>🟦 SPI-Display</b><br>VCC → 3,3 V · GND · SCL/SCK → SCLK (Pin 23) · SDA/MOSI → MOSI (Pin 19) · CS → CE0 (Pin 24) · DC → frei wählbare GPIO · RST → frei wählbare GPIO · BL → 3,3 V oder GPIO.<br>
    Ist das Bild verschoben oder sind Rot und Blau vertauscht: „Versatz“ bzw. „Farben BGR“ anpassen.`;
}
async function dispThumb(img, opt, scale) {
  try { const r = await fetch('/api/admin/display/preview', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, body: JSON.stringify({ options: opt, scale }) });
    if (r.ok && img) { const u = URL.createObjectURL(await r.blob()); const old = img.src; img.src = u; if (old.startsWith('blob:')) URL.revokeObjectURL(old); } } catch { /* egal */ }
}
const dispScale = (d, w) => dispIsChar(d) ? 1 : w <= 96 ? 4 : w <= 160 ? 3 : w <= 320 ? 2 : 1;
async function renderDisplayHw() {
  const m = await dispMeta(), c = S.cfg.display, drv = m.drivers[c.driver] || m.drivers.ssd1306;
  let info = {}, prof = ''; try { const r = await api('/api/admin/display'); info = r.info; prof = r.profile; } catch { /* egal */ }
  const groups = Object.entries(m.profile_groups).map(([g, gl]) => `<optgroup label="${esc(gl)}">${m.profiles.filter(p => p.group === g).map(p => `<option value="${p.id}" ${p.id === prof ? 'selected' : ''}>${esc(p.title)}</option>`).join('')}</optgroup>`).join('');
  const addrs = ['0x3C', '0x3D', '0x27', '0x3F', '0x20', '0x21', '0x22', '0x23', '0x24', '0x25', '0x26', '0x38', '0x39', '0x3A', '0x3B', '0x3E'];
  if (!addrs.includes(c.i2c_address)) addrs.unshift(c.i2c_address);
  $('#adminBody').innerHTML = `<h2 class="section-header">🔌 Display – Hardware</h2>
    <p class="intro">Von 0,91″ bis 10,1″: Zeichen-LCD (16×2, 20×4) und OLED an I2C, OLED und TFT an SPI, große Displays über HDMI, DSI oder einen SPI-Kerneltreiber (Framebuffer).
      Am einfachsten oben eine <b>Vorlage</b> wählen – Treiber, Anschluss, Größe und Versatz werden dann passend gesetzt. Auf DietPi I2C/SPI mit <code>dietpi-config</code> → Advanced Options einschalten – der Installer macht das auf Wunsch.</p>
    <div class="kv-strip">${info.enabled ? (info.state === 'läuft' ? '🟢 läuft' : '🔴 ' + esc(info.error || info.state)) : '○ aus'} · ${esc(drv.title)} · ${esc(dispSizeLabel(drv, c.width, c.height))} · ${info.frames || 0} Bilder</div>
    <div class="disp-studio">
      <div class="disp-prev"><div class="disp-bezel"><img id="dpHwPrev" alt="Beispiel"></div><small id="dpHwNote"></small>
        <div class="disp-wiring" id="dpWiring"></div></div>
      <div class="form">
      ${fieldHtml('display', F('enabled', 'Display verwenden', 'bool'), c.enabled)}
      <div class="field wide"><label for="f_display_profile">Vorlage (Modell)</label><select id="f_display_profile"><option value="">– eigene Einstellung –</option>${groups}</select>
        <small>Setzt Treiber, Anschluss, Größe und Versatz. Pins und Stil bleiben, wie sie sind.</small></div>
      <div class="field"><label for="f_display_driver">Displaytyp (Treiber)</label><select id="f_display_driver">${Object.entries(m.drivers).map(([k, d]) => `<option value="${k}" ${k === c.driver ? 'selected' : ''}>${esc(d.title)}</option>`).join('')}</select></div>
      <div class="field"><label for="f_display_bus">Anschluss</label><select id="f_display_bus">${drv.bus.map(b => `<option value="${b}" ${b === c.bus ? 'selected' : ''}>${b === 'fb' ? 'Framebuffer' : b.toUpperCase()}</option>`).join('')}</select></div>
      <div class="field"><label for="f_display_size" id="dpSizeL">${dispIsChar(drv) ? 'Größe (Zeichen × Zeilen)' : 'Größe (Pixel)'}</label><select id="f_display_size">${drv.sizes.map(([w, h]) => `<option value="${w}x${h}" ${w === c.width && h === c.height ? 'selected' : ''}>${dispSizeLabel(drv, w, h)}</option>`).join('')}</select></div>
      <div data-drv="graphic">${fieldHtml('display', F('rotate', 'Drehen', 'select', { options: [[0, '0°'], [1, '90°'], [2, '180°'], [3, '270°']] }), c.rotate)}</div>
      <div data-bus="i2c">${fieldHtml('display', F('i2c_port', 'I2C-Bus', 'number', { help: 'Raspberry Pi: 1 · OrangePi Zero: 0' }), c.i2c_port)}</div>
      <div data-bus="i2c"><div class="field"><label for="f_display_i2c_address">I2C-Adresse</label><div class="room-pick"><select id="f_display_i2c_address">${addrs.map(a => `<option ${a === c.i2c_address ? 'selected' : ''}>${a}</option>`).join('')}</select>
        <button class="btn secondary" type="button" id="dpDetect">🔎 Suchen</button></div><small id="dpDetNote">OLED: 0x3C/0x3D · Zeichen-LCD: 0x27 (PCF8574) oder 0x3F (PCF8574A)</small></div></div>
      <div data-drv="char">${fieldHtml('display', F('backlight_active', 'Hintergrundlicht am Adapter', 'select', { options: [['high', 'normal (P3 = an)'], ['low', 'umgekehrt (P3 = aus)']] }), c.backlight_active)}</div>
      <div data-bus="fb"><div class="field"><label for="f_display_fb_device">Framebuffer</label><div class="room-pick"><input id="f_display_fb_device" value="${esc(c.fb_device || '/dev/fb0')}">
        <button class="btn secondary" type="button" id="dpFb">🔎 Erkennen</button></div><small id="dpFbNote">HDMI/DSI: /dev/fb0 · SPI-Panel mit Kerneltreiber: meist /dev/fb1 · auto = letzter gefundener</small></div></div>
      <div data-bus="spi">${fieldHtml('display', F('spi_port', 'SPI-Bus', 'number'), c.spi_port)}</div>
      <div data-bus="spi">${fieldHtml('display', F('spi_device', 'SPI-Gerät (CE)', 'number'), c.spi_device)}</div>
      <div data-bus="spi">${fieldHtml('display', F('spi_speed_hz', 'SPI-Takt (Hz)', 'number'), c.spi_speed_hz)}</div>
      <div data-bus="spi">${fieldHtml('display', F('gpio_dc', 'DC-Leitung (GPIO)', 'number'), c.gpio_dc)}</div>
      <div data-bus="spi">${fieldHtml('display', F('gpio_rst', 'RST-Leitung (GPIO)', 'number'), c.gpio_rst)}</div>
      <div data-bus="spi">${fieldHtml('display', F('gpio_backlight', 'Hintergrundlicht (GPIO, −1 = keins)', 'number'), c.gpio_backlight)}</div>
      <div data-bus="spi">${fieldHtml('display', F('gpio_chip', 'GPIO-Chip', 'text', { help: 'auto = Chip mit den Header-Pins' }), c.gpio_chip)}</div>
      <div data-bus="spi">${fieldHtml('display', F('h_offset', 'Versatz waagerecht', 'number'), c.h_offset)}</div>
      <div data-bus="spi">${fieldHtml('display', F('v_offset', 'Versatz senkrecht', 'number'), c.v_offset)}</div>
      <div data-bus="spi">${fieldHtml('display', F('bgr', 'Farben BGR statt RGB', 'bool'), c.bgr)}</div>
      <div data-bus="spi">${fieldHtml('display', F('invert_lcd', 'Farben invertieren (IPS-Panels / ST7789 ohne IPS)', 'bool'), c.invert_lcd)}</div>
    </div></div>
    <div class="form-actions"><button class="btn secondary" id="dpRestart">🔄 Display neu starten</button><button class="btn" id="saveBtn">💾 Speichern</button></div>`;
  const setVal = (k, v) => { const el = $('#f_display_' + k); if (!el) return; if (el.type === 'checkbox') el.checked = !!v; else el.value = v; };
  const vis = () => { const b = $('#f_display_bus').value, d = m.drivers[$('#f_display_driver').value];
    $$('[data-bus]').forEach(el => { el.hidden = el.dataset.bus !== b; });
    $$('[data-drv]').forEach(el => { el.hidden = (el.dataset.drv === 'char') !== dispIsChar(d); });
    $('#dpSizeL').textContent = dispIsChar(d) ? 'Größe (Zeichen × Zeilen)' : 'Größe (Pixel)';
    $('#dpWiring').innerHTML = dispWiring($('#f_display_driver').value, b); thumb(); };
  const fillDrv = (k, bus, size) => { const d = m.drivers[k];
    $('#f_display_driver').value = k;
    $('#f_display_bus').innerHTML = d.bus.map(b => `<option value="${b}">${b === 'fb' ? 'Framebuffer' : b.toUpperCase()}</option>`).join('');
    if (bus && d.bus.includes(bus)) $('#f_display_bus').value = bus;
    $('#f_display_size').innerHTML = d.sizes.map(([w, h]) => `<option value="${w}x${h}">${dispSizeLabel(d, w, h)}</option>`).join('');
    if (size && d.sizes.some(([w, h]) => `${w}x${h}` === size)) $('#f_display_size').value = size; };
  const thumb = () => { const [w, h] = $('#f_display_size').value.split('x').map(Number), d = m.drivers[$('#f_display_driver').value];
    const p = m.profiles.find(x => x.id === $('#f_display_profile').value);
    $('#dpHwNote').textContent = (p ? dispInch(p.inch) + ' · ' : '') + d.title + ' · ' + dispSizeLabel(d, w, h) + ' – Beispielbild';
    dispThumb($('#dpHwPrev'), { ...S.cfg.display, driver: $('#f_display_driver').value, width: w, height: h, _scene: 'demo_rx' }, dispScale(d, w)); };
  $('#f_display_profile').onchange = () => { const p = m.profiles.find(x => x.id === $('#f_display_profile').value); if (!p) return;
    const s = p.set; fillDrv(s.driver, s.bus, `${s.width}x${s.height}`);
    Object.entries(s).forEach(([k, v]) => { if (!['driver', 'bus', 'width', 'height'].includes(k)) setVal(k, v); });
    if (!('h_offset' in s)) { setVal('h_offset', 0); setVal('v_offset', 0); }
    vis(); };
  $('#f_display_driver').onchange = () => { fillDrv($('#f_display_driver').value); $('#f_display_profile').value = ''; vis(); };
  $('#f_display_size').onchange = () => { $('#f_display_profile').value = ''; thumb(); };
  $('#f_display_bus').onchange = vis; vis();
  $('#dpDetect').onclick = async () => { const r = await api('/api/admin/display/detect', { method: 'POST', body: { i2c_port: Number($('#f_display_i2c_port').value) } });
    $('#dpDetNote').textContent = r.addresses.length ? 'Gefunden: ' + r.addresses.map(a => `${a} (${r.kinds[a]})`).join(', ') : `Nichts gefunden an /dev/i2c-${r.i2c_port}` + (r.i2c.length ? ` (vorhanden: ${r.i2c.join(', ')})` : ' – I2C eingeschaltet?');
    if (r.addresses[0]) { const a = r.addresses[0].replace('0x', '0x').toUpperCase().replace('0X', '0x'); if (![...$('#f_display_i2c_address').options].some(o => o.value === a)) $('#f_display_i2c_address').add(new Option(a)); $('#f_display_i2c_address').value = a; } };
  $('#dpFb').onclick = async () => { const r = await api('/api/admin/display/detect', { method: 'POST', body: {} });
    $('#dpFbNote').textContent = r.fb.length ? 'Gefunden: ' + r.fb.map(f => `${f.device} ${f.name} ${f.width}×${f.height} ${f.bpp} Bit`).join(' · ') : 'Kein Framebuffer gefunden – HDMI/DSI angeschlossen bzw. Overlay aktiv?';
    const f = r.fb[r.fb.length - 1]; if (f) { $('#f_display_fb_device').value = f.device; const s = `${f.width}x${f.height}`;
      if (![...$('#f_display_size').options].some(o => o.value === s) && f.width) $('#f_display_size').add(new Option(`${f.width} × ${f.height}`, s)); if (f.width) $('#f_display_size').value = s; thumb(); } };
  $('#dpRestart').onclick = async () => { const r = await api('/api/admin/display/restart', { method: 'POST' }); toast(r.info.state === 'läuft' ? '✅ Display läuft' : '⚠️ ' + (r.info.error || r.info.state)); renderDisplayHw(); };
  $('#saveBtn').onclick = async () => {
    const [w, h] = $('#f_display_size').value.split('x').map(Number);
    const keys = ['enabled', 'rotate', 'i2c_port', 'i2c_address', 'backlight_active', 'fb_device', 'spi_port', 'spi_device', 'spi_speed_hz', 'gpio_dc', 'gpio_rst', 'gpio_backlight', 'gpio_chip', 'h_offset', 'v_offset', 'bgr', 'invert_lcd'];
    const v = { driver: $('#f_display_driver').value, bus: $('#f_display_bus').value, width: w, height: h, profile: $('#f_display_profile').value };
    keys.forEach(k => { const el = $('#f_display_' + k); if (el) v[k] = el.type === 'checkbox' ? el.checked : el.value; });
    try { await api('/api/admin/config', { method: 'POST', body: { display: v } }); Object.assign(S.cfg.display, v); toast('✅ Gespeichert – Display startet neu'); setTimeout(renderDisplayHw, 1200); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
}
const STYLE_FIELDS = ['style', 'font', 'layout', 'idle_screen', 'header_text', 'oled_color', 'lcd_color', 'invert', 'show_clock', 'show_freq', 'show_room', 'show_level', 'show_ip',
  'contrast', 'dim_after_s', 'dim_contrast', 'off_after_s', 'pixel_shift', 'fps'];
async function renderDisplayStyle() {
  const m = await dispMeta(), c = S.cfg.display, drv = m.drivers[c.driver] || {};
  const sel = (k, obj) => `<select id="f_display_${k}">${Object.entries(obj).map(([v, l]) => `<option value="${v}" ${v === c[k] ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`;
  const mono = drv.mode === '1', chr = dispIsChar(drv), g = chr ? 'hidden' : '';
  $('#adminBody').innerHTML = `<h2 class="section-header">🎨 Display – Stil & Optik</h2>
    <p class="intro">So sieht das Gerätedisplay aus – Vorschau mit den echten Daten des Gateways, Änderungen sofort sichtbar. Gespeichert wird mit „Speichern“, das Display übernimmt es ohne Neustart.
      ${chr ? 'Beim Zeichen-LCD gibt es keine Schriften und Farben – es zeigt Rufzeichen, Sprechzeit, Pegelbalken, Frequenz und Uhr in festen Zeilen. Die Modulfarbe wirkt nur auf Vorschau und Live-Ansicht.' : ''}</p>
    <div class="disp-studio">
      <div class="disp-prev"><div class="disp-bezel ${mono ? 'mono' : ''}"><img id="dpPrev" alt="Vorschau"></div>
        <small>${esc(drv.title || c.driver)} · ${esc(dispSizeLabel(drv, c.width, c.height))} · ${chr ? 'Zeichen-LCD' : mono ? 'einfarbig' : drv.mode === 'L' ? 'Graustufen' : 'Farbe'}</small>
        <div class="seg" id="dpScene"><button data-s="live" class="active">Live</button><button data-s="idle">Ruhe</button><button data-s="demo_rx">Beispiel Funk</button><button data-s="demo_tx">Beispiel FRN</button></div></div>
      <div class="form">
        <div class="field wide" ${g}><label>Farbstil</label><div class="style-grid" id="dpStyles">${Object.entries(m.styles).map(([k, l]) => `<button type="button" data-v="${k}" class="sty ${k === c.style ? 'active' : ''}" style="--sw:var(--sty-${k})"><i class="sw sw-${k}"></i>${esc(l)}</button>`).join('')}</div></div>
        <div class="field" ${chr ? '' : 'hidden'}><label for="f_display_lcd_color">Farbe des LCD-Moduls</label>${sel('lcd_color', m.lcd_colors)}</div>
        <div class="field" ${g}><label for="f_display_font">Schrift</label>${sel('font', m.fonts)}</div>
        <div class="field" ${g}><label for="f_display_layout">Aufteilung</label>${sel('layout', m.layouts)}</div>
        <div class="field" ${g}><label for="f_display_idle_screen">In Ruhe zeigen</label>${sel('idle_screen', m.idle)}</div>
        ${fieldHtml('display', F('header_text', chr ? 'Titel (4-zeilige LCDs)' : 'Kopfzeile'), c.header_text)}
        <div class="field" ${mono ? '' : 'hidden'}><label for="f_display_oled_color">OLED-Farbe (nur für die Vorschau)</label>${sel('oled_color', { weiss: 'Weiß', blau: 'Blau', gelbblau: 'Gelb/Blau (zweifarbig)', gelb: 'Gelb', gruen: 'Grün' })}</div>
        <div ${g}>${fieldHtml('display', F('invert', 'Invertiert (hell auf dunkel tauschen)', 'bool'), c.invert)}</div>
        ${fieldHtml('display', F('show_clock', 'Uhrzeit', 'bool'), c.show_clock)}
        ${fieldHtml('display', F('show_freq', 'Frequenz / Kanal', 'bool'), c.show_freq)}
        ${fieldHtml('display', F('show_room', 'FRN-Raum', 'bool'), c.show_room)}
        ${fieldHtml('display', F('show_level', 'Pegel', 'bool'), c.show_level)}
        <div ${g}>${fieldHtml('display', F('show_ip', 'IP-Adresse', 'bool'), c.show_ip)}</div>
        <div class="field" ${g}><label for="f_display_contrast">Helligkeit / Kontrast <b id="dpCv">${c.contrast}</b></label><input type="range" id="f_display_contrast" min="1" max="255" value="${c.contrast}"></div>
        ${fieldHtml('display', F('dim_after_s', chr ? 'Hintergrundlicht aus nach … s Ruhe (0 = nie)' : 'Abdunkeln nach … s Ruhe (0 = nie)', 'number'), c.dim_after_s)}
        <div ${g}>${fieldHtml('display', F('dim_contrast', 'Helligkeit abgedunkelt', 'number'), c.dim_contrast)}</div>
        ${fieldHtml('display', F('off_after_s', 'Ausschalten nach … s Ruhe (0 = nie)', 'number', { help: 'Schont OLEDs vor dem Einbrennen' }), c.off_after_s)}
        <div ${g}>${fieldHtml('display', F('pixel_shift', 'Pixelversatz jede Minute (gegen Einbrennen)', 'bool'), c.pixel_shift)}</div>
        ${fieldHtml('display', F('fps', chr ? 'Aktualisierungen je Sekunde (Zeichen-LCD höchstens 4)' : 'Bilder je Sekunde beim Sprechen', 'number'), c.fps)}
      </div></div>
    <div class="form-actions"><button class="btn" id="saveBtn">💾 Speichern</button></div>`;
  const read = () => { const v = {}; STYLE_FIELDS.forEach(k => { const el = $('#f_display_' + k); if (el) v[k] = el.type === 'checkbox' ? el.checked : el.type === 'range' || el.type === 'number' ? Number(el.value) : el.value; });
    v.style = $('#dpStyles .active')?.dataset.v || c.style; return v; };
  let scene = 'live';
  const draw = async () => { clearTimeout(DISP.t);
    const opt = { ...read(), ...(scene !== 'live' ? { _scene: scene } : {}) };
    await dispThumb($('#dpPrev'), opt, chr ? 2 : c.width <= 128 ? 3 : c.width <= 240 ? 2 : 1);
    if ($('#dpPrev')) DISP.t = setTimeout(draw, 1500); };
  $('#adminBody').addEventListener('input', () => { if ($('#dpCv')) $('#dpCv').textContent = $('#f_display_contrast').value; draw(); });
  $('#adminBody').addEventListener('change', draw);
  $$('#dpStyles .sty').forEach(b => b.onclick = () => { $$('#dpStyles .sty').forEach(x => x.classList.toggle('active', x === b)); draw(); });
  $$('#dpScene button').forEach(b => b.onclick = () => { $$('#dpScene button').forEach(x => x.classList.toggle('active', x === b)); scene = b.dataset.s; draw(); });
  $('#saveBtn').onclick = async () => { const v = read(); try { await api('/api/admin/config', { method: 'POST', body: { display: v } }); Object.assign(S.cfg.display, v); toast('✅ Stil gespeichert'); } catch (e) { toast('⚠️ ' + e.message); } };
  draw();
}
// 🖼️ Beispiele & Größen: jede Vorlage mit dem eingestellten Stil, von 0,91″ bis 10,1″ – ein Klick übernimmt sie
async function renderDisplayGallery() {
  const m = await dispMeta(), c = S.cfg.display;
  const scenes = [['demo_rx', '📻 Funk → FRN'], ['demo_tx', '🌐 FRN → Funk'], ['demo_idle', '💤 Ruhe']];
  $('#adminBody').innerHTML = `<h2 class="section-header">🖼️ Display – Beispiele & Größen</h2>
    <p class="intro">So sieht N8 Gateway auf jedem unterstützten Display aus – mit deinem Farbstil „${esc(m.styles[c.style] || c.style)}“ und Beispieldaten.
      Jedes Bild zeigt den echten Bildinhalt in der Auflösung des Displays (kleine Displays vergrößert). „Übernehmen“ setzt die Vorlage unter 🔌 Hardware; die Pins bleiben, wie sie sind.</p>
    <div class="seg" id="dgScene">${scenes.map(([k, l]) => `<button data-s="${k}" class="${k === DISP.gscene ? 'active' : ''}">${l}</button>`).join('')}</div>
    ${Object.entries(m.profile_groups).map(([g, gl]) => `<h3 class="disp-gal-h">${esc(gl)}</h3><div class="disp-gal">${m.profiles.filter(p => p.group === g).map(p => {
      const d = m.drivers[p.set.driver], cur = p.set.driver === c.driver && p.set.width === c.width && p.set.height === c.height;
      return `<figure class="disp-card ${cur ? 'cur' : ''} ${p.inch >= 3.5 && !dispIsChar(d) || p.set.width >= 40 && dispIsChar(d) ? 'big' : ''}"><div class="disp-card-img"><img data-p="${p.id}" alt="${esc(p.title)}" class="${p.set.width > 400 ? 'smooth' : ''}"></div>
        <figcaption><span class="inch">${dispInch(p.inch)}</span><b>${esc(p.title)}</b><small>${esc(dispSizeLabel(d, p.set.width, p.set.height))} · ${p.set.bus === 'fb' ? 'Framebuffer' : p.set.bus.toUpperCase()}</small>
        ${cur ? '<span class="badge ok">eingestellt</span>' : `<button class="btn secondary sm" data-use="${p.id}">Übernehmen</button>`}</figcaption></figure>`; }).join('')}</div>`).join('')}`;
  const load = () => $$('.disp-card img').forEach(img => { const p = m.profiles.find(x => x.id === img.dataset.p), d = m.drivers[p.set.driver];
    dispThumb(img, { ...c, ...p.set, _scene: DISP.gscene }, dispScale(d, p.set.width)); });
  $$('#dgScene button').forEach(b => b.onclick = () => { DISP.gscene = b.dataset.s; $$('#dgScene button').forEach(x => x.classList.toggle('active', x === b)); load(); });
  $$('[data-use]').forEach(b => b.onclick = async () => { const p = m.profiles.find(x => x.id === b.dataset.use);
    const v = { h_offset: 0, v_offset: 0, bgr: false, invert_lcd: false, ...p.set, profile: p.id };
    try { await api('/api/admin/config', { method: 'POST', body: { display: v } }); Object.assign(S.cfg.display, v); toast(`✅ Vorlage „${p.title}“ übernommen – Pins unter 🔌 Hardware prüfen`); renderDisplayGallery(); }
    catch (e) { toast('⚠️ ' + e.message); } });
  load();
}
// Abbild des Gerätedisplays in der Live-Ansicht
function refreshDispMirror() {
  const d = S.state?.display, box = $('#oaDispBox'); if (!box) return;
  box.hidden = !d?.enabled;
  if (!d?.enabled || document.hidden || $('#tab-live').classList.contains('hidden')) return;
  $('#oaDispT').textContent = d.state === 'läuft' ? d.size : 'Fehler';
  const img = $('#oaDisp'); const u = '/api/display.png?scale=2&t=' + Date.now();
  const pre = new Image(); pre.onload = () => { img.src = pre.src; }; pre.src = u;
}
setInterval(refreshDispMirror, 2000);

// ---------------------------------------------------------------- 🔐 Datenbank-Verschlüsselung (N8 DB-Crypt, wie adn-frn-server)
const DBC = { st: null, step: 0, mode: 'gen', salt: '', fp: '', kind: '', again: '' };
const DBC_ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const DBC_STEPS = ['Was passiert', 'Salt', 'Aufschreiben', 'Erneut eingeben', 'Verschlüsseln'];
function dbcNorm(s) {
  s = String(s || '').normalize('NFC').trim();
  const g = s.replace(/[\s\-_]+/g, '').toUpperCase();
  if (g.length === 40 && [...g].every(c => DBC_ALPHA.includes(c))) return g.match(/.{5}/g).join('-');
  return s.replace(/\s+/g, ' ');
}
async function checkDbcrypt() {
  if (!S.me?.user) { $('#dbcryptBanner').hidden = true; return; }
  let d; try { d = await api('/api/admin/dbcrypt'); } catch { return; }
  DBC.st = d;
  const sa = S.me.role === 'superadmin';
  $('#dbcryptBanner').innerHTML = `🔐 <span class="grow"><b>Die Datenbank ist noch nicht verschlüsselt.</b> Ein Assistent führt Schritt für Schritt durch die Verschlüsselung (SQLCipher, AES-256) – mit einem Salt, das nur du kennst.${sa ? '' : ' Nur der Superadmin kann sie einschalten.'}</span>
    ${sa ? '<button class="btn" data-dbc-open>🧭 Assistent starten</button>' : ''}<button class="btn secondary" data-dbc-later>Später (7 Tage)</button>`;
  $('#dbcryptBanner').hidden = !d.banner;
  const r = d.result;
  if (r && r.time && String(r.time) !== localStorageGet('n8g-dbc-seen')) {
    localStorageSet('n8g-dbc-seen', String(r.time));
    toast(r.ok ? `🔐 Datenbank verschlüsselt – Fingerabdruck ${r.fingerprint}` : `🔐 Verschlüsselung fehlgeschlagen: ${r.error}`);
  }
}
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-dbc-open],[data-dbc-later]'); if (!b) return;
  if (b.dataset.dbcOpen !== undefined) { S.adminSec = 'sys-dbcrypt'; showTab('admin'); return; }
  try { await api('/api/admin/dbcrypt/later', { method: 'POST' }); $('#dbcryptBanner').hidden = true; toast('Hinweis für 7 Tage ausgeblendet'); } catch (err) { toast('⚠️ ' + err.message); }
});
async function renderDbcrypt() {
  DBC.st = await api('/api/admin/dbcrypt');
  if (DBC.st.pending) return dbcProgress();
  DBC.step = 0; drawDbc();
}
function drawDbc() {
  const d = DBC.st, sa = S.me?.role === 'superadmin';
  const state = d.encrypted
    ? `<div class="dbc-state ok"><div class="dbc-ico">🔐</div><div><b>Verschlüsselt</b><div class="dim">${esc(d.library || 'SQLCipher')} · AES-256 · HMAC-SHA512 je Seite</div></div></div>`
    : `<div class="dbc-state warn"><div class="dbc-ico">🔓</div><div><b>Nicht verschlüsselt</b><div class="dim">Wer eine Kopie der Datenbankdatei bekommt, kann sie lesen.</div></div></div>`;
  const head = `<h2 class="section-header">🔐 Datenbank-Verschlüsselung</h2>
    <p class="intro">Die SQLite-Datenbank enthält alles: Einstellungen, Benutzer und Passwort-Hashes, FRN-Zugang, Last Heard und Statistik. Verschlüsselt ist die Datei ohne Schlüssel unlesbar – Kopien, Speicherkarte ausgebaut, Backups im Netz.</p>
    <div class="card">${state}${kv([['Bibliothek', d.available ? esc(d.library) : '<span class="cl-bad">fehlt</span> – Update oder „Berechtigungen → Reparieren“ installiert sie'],
      ['Fingerabdruck', d.fingerprint ? `<code>${esc(d.fingerprint)}</code>` : '–'], ['Seit', d.since ? new Date(d.since * 1000).toLocaleString(N8Kit.locale()) + ' von ' + esc(d.by || '') : '–'],
      ['Salt', d.kind ? (d.kind === 'generated' ? 'vom Assistenten erzeugt' : 'eigenes') : '–'], ['Schlüsseldatei', `<code>${esc(d.key_path)}</code>`],
      ['Größe', ((d.db_size || 0) / 1024).toFixed(0) + ' KB']])}</div>`;
  if (DBC.step === 0) {
    $('#adminBody').innerHTML = head + (sa ? `<div class="form-actions" style="justify-content:flex-start"><button class="btn" id="dbcGo">🧭 ${d.encrypted ? 'Schlüssel wechseln (neues Salt)' : 'Assistent starten'}</button></div>
      <p class="intro">Schlüssel verloren? Auf der Konsole: <code>sudo n8gateway db-key-recover</code> – fragt das Salt ab und legt die Schlüsseldatei neu an.</p>` : '<p class="intro">Nur der Superadmin kann die Verschlüsselung einschalten.</p>');
    if ($('#dbcGo')) $('#dbcGo').onclick = () => { DBC.step = 1; drawDbc(); };
    return;
  }
  const steps = `<ol class="dbc-steps">${DBC_STEPS.map((t, i) => `<li class="${i + 1 === DBC.step ? 'cur' : i + 1 < DBC.step ? 'done' : ''}">${i + 1}. ${esc(t)}</li>`).join('')}</ol>`;
  let body = '';
  if (DBC.step === 1) body = `<p>Das Gateway leitet aus einem <b>Salt</b> (einer langen Geheimfolge) den Schlüssel ab (scrypt) und verschlüsselt die Datenbank beim nächsten Start. Gespeichert wird nur der abgeleitete Schlüssel in <code>.dbkey</code> – das Salt selbst <b>nirgends</b>.</p>
    <p><b>Schreib das Salt auf und bewahre es sicher auf.</b> Ist die Schlüsseldatei weg (Speicherkarte neu, Rechner getauscht), öffnet nur das Salt die Datenbank wieder.</p>
    ${d.available ? '' : '<div class="banner warn">⚠️ <span class="grow">SQLCipher fehlt – zuerst unter System → Berechtigungen & sudo „Reparieren“ ausführen.</span></div>'}
    <div class="form-actions"><button class="btn secondary" data-dbc-back>Abbrechen</button><button class="btn" data-dbc-next ${d.available ? '' : 'disabled'}>Weiter</button></div>`;
  if (DBC.step === 2) body = `<div class="seg" id="dbcMode"><button data-m="gen" class="${DBC.mode === 'gen' ? 'active' : ''}">🎲 Salt erzeugen (empfohlen)</button><button data-m="own" class="${DBC.mode === 'own' ? 'active' : ''}">✏️ Eigenes Salt</button></div>
    ${DBC.mode === 'gen' ? `<div class="dbc-salt" id="dbcSalt">${esc(DBC.salt || '…')}</div><div class="form-actions" style="justify-content:flex-start"><button class="btn secondary" id="dbcNew">🎲 Neues Salt</button><button class="btn secondary" id="dbcCopy">📋 Kopieren</button></div>`
      : `<div class="field"><label>Eigenes Salt (mindestens ${d.min_own} Zeichen)</label><input type="text" id="dbcOwn" value="${esc(DBC.salt)}" autocomplete="off" spellcheck="false"></div>`}
    <div class="form-actions"><button class="btn secondary" data-dbc-prev>Zurück</button><button class="btn" data-dbc-next>Weiter</button></div>`;
  if (DBC.step === 3) body = `<p>Notiere jetzt das Salt – auf Papier oder im Passwortsafe:</p><div class="dbc-salt">${esc(DBC.salt)}</div>
    <p>Fingerabdruck des Schlüssels: <code>${esc(DBC.fp)}</code> (steht danach auch auf dieser Seite – zum Vergleichen).</p>
    <label class="switch"><input type="checkbox" id="dbcWritten"><span></span>Ich habe das Salt aufgeschrieben.</label>
    <div class="form-actions"><button class="btn secondary" data-dbc-prev>Zurück</button><button class="btn" data-dbc-next disabled>Weiter</button></div>`;
  if (DBC.step === 4) body = `<p>Zur Kontrolle das Salt bitte aus der Notiz <b>erneut eingeben</b>:</p>
    <div class="field"><input type="text" id="dbcAgain" autocomplete="off" spellcheck="false" placeholder="${DBC.kind === 'generated' ? 'XXXXX-XXXXX-…' : ''}"></div><small id="dbcAgainNote"></small>
    <div class="form-actions"><button class="btn secondary" data-dbc-prev>Zurück</button><button class="btn" data-dbc-next disabled>Weiter</button></div>`;
  if (DBC.step === 5) body = `<p>Alles bereit. Beim Klick startet der Dienst neu, verschlüsselt die Datenbank und läuft danach normal weiter (wenige Sekunden).</p>
    <div class="form-actions"><button class="btn secondary" data-dbc-prev>Zurück</button><button class="btn danger" id="dbcStart">🔐 Jetzt verschlüsseln</button></div>`;
  $('#adminBody').innerHTML = head + `<div class="card dbc-wiz">${steps}${body}</div>`;
  $$('[data-dbc-back]').forEach(b => b.onclick = () => { DBC.step = 0; drawDbc(); });
  $$('[data-dbc-prev]').forEach(b => b.onclick = () => { DBC.step--; drawDbc(); });
  const next = $('[data-dbc-next]');
  if (DBC.step === 2) {
    $$('#dbcMode button').forEach(b => b.onclick = async () => { DBC.mode = b.dataset.m; DBC.salt = ''; if (DBC.mode === 'gen') DBC.salt = (await api('/api/admin/dbcrypt/salt', { method: 'POST' })).salt; drawDbc(); });
    if (DBC.mode === 'gen' && !DBC.salt) api('/api/admin/dbcrypt/salt', { method: 'POST' }).then(r => { DBC.salt = r.salt; $('#dbcSalt').textContent = r.salt; });
    if ($('#dbcNew')) $('#dbcNew').onclick = async () => { DBC.salt = (await api('/api/admin/dbcrypt/salt', { method: 'POST' })).salt; $('#dbcSalt').textContent = DBC.salt; };
    if ($('#dbcCopy')) $('#dbcCopy').onclick = () => { navigator.clipboard?.writeText(DBC.salt); toast('📋 Kopiert'); };
  }
  if (next && DBC.step === 1) next.onclick = () => { DBC.step = 2; drawDbc(); };
  if (next && DBC.step === 2) next.onclick = async () => {
    if (DBC.mode === 'own') DBC.salt = $('#dbcOwn').value;
    try { const r = await api('/api/admin/dbcrypt/check', { method: 'POST', body: { salt: DBC.salt } }); DBC.salt = r.salt; DBC.fp = r.fingerprint; DBC.kind = r.kind; DBC.step = 3; drawDbc(); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
  if (DBC.step === 3) { $('#dbcWritten').onchange = e => { next.disabled = !e.target.checked; }; next.onclick = () => { DBC.step = 4; drawDbc(); }; }
  if (DBC.step === 4) { $('#dbcAgain').oninput = e => { const ok = dbcNorm(e.target.value) === dbcNorm(DBC.salt); next.disabled = !ok; $('#dbcAgainNote').textContent = e.target.value ? (ok ? '✅ stimmt' : 'stimmt noch nicht') : ''; DBC.again = e.target.value; };
    next.onclick = () => { DBC.step = 5; drawDbc(); }; }
  if (DBC.step === 5) $('#dbcStart').onclick = async () => {
    try { await api('/api/admin/dbcrypt/start', { method: 'POST', body: { salt: DBC.salt, confirm: DBC.again } }); DBC.salt = DBC.again = ''; dbcProgress(); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
}
async function dbcProgress() {
  $('#adminBody').innerHTML = `<h2 class="section-header">🔐 Datenbank wird verschlüsselt …</h2><div class="card"><div class="dbc-state"><div class="dbc-ico"><span class="spinner"></span></div><div><b>Dienst startet neu</b><div class="dim">Die Seite lädt gleich von selbst.</div></div></div></div>`;
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 2000));
    try { const d = await api('/api/admin/dbcrypt'); if (!d.pending) { DBC.st = d; DBC.step = 0; drawDbc(); checkDbcrypt(); return; } } catch { /* Dienst noch weg */ }
  }
}

// ---------------------------------------------------------------- 🧭 Einrichtung im Webinterface (nach dem Shell-Installer)
const WIZ = { step: 0, d: null, v: {} };
const WIZ_STEPS = ['Willkommen', 'Funkmodul', 'Kanal', 'Interface', 'FRN', 'Fertig'];
async function openWizard() {
  try { WIZ.d = await api('/api/admin/setup'); } catch (e) { return toast('⚠️ ' + e.message); }
  const d = WIZ.d;
  WIZ.v = { sa: { ...d.sa818, enabled: d.sa818.enabled || true }, radio: { ...d.radio }, frn: { ...d.frn }, ack: !!d.sa818.antenna_ack, useSa: true };
  WIZ.step = 0; $('#wizModal').classList.add('open'); drawWizard();
}
function drawWizard() {
  const d = WIZ.d, v = WIZ.v, sa = v.sa, band = sa.band === '2m' ? '2m' : '70cm', afu = sa.op === 'afu';
  const [lo, hi] = d.afu_ranges[band];
  const steps = `<ol class="wiz-steps">${WIZ_STEPS.map((t, i) => `<li class="${i === WIZ.step ? 'cur' : i < WIZ.step ? 'done' : ''}">${esc(t)}</li>`).join('')}</ol>`;
  let b = '';
  if (WIZ.step === 0) b = `<h2>🧭 N8 Gateway einrichten</h2><p>Der Shell-Installer hat das System vorbereitet, das Netzwerk steht. Jetzt in wenigen Schritten: <b>Funkmodul und Band</b>, <b>Kanal</b>, <b>Anschluss</b> und <b>FRN-Zugang</b>. Alles lässt sich später im Adminbereich fein einstellen.</p>
    <div class="kv-strip">🖥️ ${esc(d.board?.model || '')}</div>${antennaPanel('', true)}`;
  if (WIZ.step === 1) b = `<h2>📡 Welches Funkmodul?</h2>
    <label class="switch"><input type="checkbox" id="wzUseSa" ${v.useSa ? 'checked' : ''}><span></span>SA818/SA868-Modul direkt steuern (AT-Befehle über UART)</label>
    <div class="wiz-cards ${v.useSa ? '' : 'off'}">
      <button type="button" class="wiz-card ${band === '70cm' ? 'active' : ''}" data-b="70cm"><b>70 cm</b><span>SA818-U / SA868-U · 400–480 MHz</span><small>Kanalliste PMR446 (16 Kanäle)</small></button>
      <button type="button" class="wiz-card ${band === '2m' ? 'active' : ''}" data-b="2m"><b>2 m</b><span>SA818-V / SA868-V · 134–174 MHz</span><small>Kanalliste Freenet (6 Kanäle)</small></button></div>
    <div class="field"><label>Schnittstelle</label><div class="room-pick"><input type="text" id="wzPort" value="${esc(sa.port)}"><button class="btn secondary" type="button" id="wzScan">🔎 Modul suchen</button></div><small id="wzScanNote">${sa.firmware ? 'Firmware ' + esc(sa.firmware) : 'Sucht an allen seriellen Schnittstellen und liest die Firmware'}</small></div>`;
  if (WIZ.step === 2) b = `<h2>📻 Betriebsart und Kanal</h2>
    <div class="seg band-seg" id="wzOp"><button type="button" data-o="free" class="${!afu ? 'active' : ''}">🆓 Lizenzfrei (Standard)</button><button type="button" data-o="afu" class="${afu ? 'active' : ''}">🎓 Amateurfunk</button></div>
    ${afu ? `<div class="field"><label>Frequenz (${lo}–${hi} MHz)</label><div class="freq-pick"><input type="range" id="wzFr" min="${lo}" max="${hi}" step="0.0125" value="${esc(sa.tx_freq)}"><input type="text" id="wzF" value="${esc(sa.tx_freq)}"><span>MHz</span></div><small>Nur mit gültiger Amateurfunk-Zulassung.</small></div>`
      : `<div class="field"><label>${esc(d.channel_lists[band].title)}</label><div class="chan-grid">${d.channel_lists[band].channels.map(([n, f]) => `<button type="button" class="chan ${Number(sa.channel) === n ? 'active' : ''}" data-c="${n}"><b>K${n}</b><small>${f}</small></button>`).join('')}</div></div>`}
    <div class="field"><label>CTCSS-Ton (Senden und Empfang)</label><select id="wzTone"><option value="">kein Ton</option>${d.ctcss.map(t => `<option ${sa.tx_tone_type === 'ctcss' && sa.tx_tone === t ? 'selected' : ''}>${t}</option>`).join('')}</select><small>Feinheiten (DCS, getrennte Töne) später unter 📡 SA818</small></div>
    <div class="field"><label>Squelch <b id="wzSqV">${sa.squelch}</b></label><input type="range" id="wzSq" min="0" max="8" value="${sa.squelch}"></div>
    <div class="field"><label>Lautstärke <b id="wzVolV">${sa.volume}</b></label><input type="range" id="wzVol" min="1" max="8" value="${sa.volume}"></div>`;
  if (WIZ.step === 3) b = `<h2>🔌 PTT und Squelch</h2><p class="intro">Wie ist das Modul angeschlossen? Für ein SA818 am 40-Pin-Header: <b>GPIO</b>. Mit USB-Soundkarte (CM108): <b>CM108</b>.</p>
    <div class="form">${['ptt_mode', 'cos_mode'].map(k => `<div class="field"><label>${k === 'ptt_mode' ? 'PTT' : 'Squelch'}</label><select id="wz_${k}">${(k === 'ptt_mode' ? PTT_MODES : COS_MODES).map(([o, l]) => `<option value="${o}" ${v.radio[k] === o ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></div>`).join('')}
    <div class="field"><label>PTT-GPIO (Leitung)</label><input type="number" id="wz_gpio_ptt_line" value="${esc(v.radio.gpio_ptt_line)}"></div>
    <div class="field"><label>Squelch-GPIO (Leitung)</label><input type="number" id="wz_gpio_cos_line" value="${esc(v.radio.gpio_cos_line)}"></div></div>
    ${d.presets?.[d.board?.board] ? `<div class="banner">📌 <span class="grow">Erkannt: <b>${esc(d.presets[d.board.board])}</b> – PTT, Squelch, SA818-UART und Status-LEDs vorbelegen?</span><button class="btn secondary" type="button" id="wzPreset">Belegung übernehmen</button></div>` : ''}
    <p class="intro">VOX bleibt aus (Standard). Die Pinbelegung deiner Platine steht unter 📻 Funkgerät & Interface, die Status-LEDs unter 💡 Status-LEDs.</p>`;
  if (WIZ.step === 4) b = `<h2>🌐 FRN-Zugang</h2><div class="form">
    ${['callsign:Rufzeichen', 'op_name:Name / Bezeichnung', 'city:Ort – Locator', 'country:Land', 'server:FRN-Server', 'port:Port', 'net:Raum', 'email:E-Mail (FRN-Konto)'].map(x => { const [k, l] = x.split(':'); return `<div class="field"><label>${esc(l)}</label><input type="text" id="wzf_${k}" value="${esc(v.frn[k] ?? '')}"></div>`; }).join('')}
    <div class="field"><label>FRN-Passwort</label><input type="password" id="wzf_password" autocomplete="new-password" placeholder="leer = unverändert"></div></div>
    <p class="intro">Noch kein FRN-Passwort? Später unter ⚙️ FRN „📧 Passwort anfordern“.</p>`;
  if (WIZ.step === 5) b = `<h2>✅ Fast geschafft</h2>${kv([['Funkmodul', v.useSa ? (band === '2m' ? 'SA818-V · 2 m' : 'SA818-U · 70 cm') : 'externes Funkgerät'],
      ['Betrieb', v.useSa ? (afu ? 'Amateurfunk · ' + esc(sa.tx_freq) + ' MHz' : esc(d.channel_lists[band].title) + ' · K' + sa.channel) : '–'],
      ['Ton', sa.tx_tone_type === 'ctcss' ? 'CTCSS ' + esc(sa.tx_tone) : 'kein'], ['PTT / Squelch', esc(v.radio.ptt_mode) + ' / ' + esc(v.radio.cos_mode)],
      ['FRN', esc(v.frn.callsign) + ' @ ' + esc(v.frn.server) + ' · ' + esc(v.frn.net)]])}
    ${antennaPanel(`<div class="aw-extra"><label class="switch"><input type="checkbox" id="wzAck" ${v.ack ? 'checked' : ''}><span></span><b>Antenne bzw. Dummy-Load ist angeschlossen</b></label></div>`, true)}`;
  $('#wizBox').innerHTML = `<div class="wiz-head"><img src="/static/n8gateway-icon.svg" alt=""><b>N8 Gateway</b><button class="btn secondary" id="wzClose">✕</button></div>${steps}<div class="wiz-body">${b}</div>
    <div class="form-actions">${WIZ.step ? '<button class="btn secondary" id="wzPrev">Zurück</button>' : ''}<button class="btn" id="wzNext">${WIZ.step === 5 ? '✅ Speichern und starten' : 'Weiter'}</button></div>`;
  $('#wzClose').onclick = () => $('#wizModal').classList.remove('open');
  if ($('#wzPrev')) $('#wzPrev').onclick = () => { collectWizard(); WIZ.step--; drawWizard(); };
  $('#wzNext').onclick = async () => {
    collectWizard();
    if (WIZ.step < 5) { WIZ.step++; drawWizard(); return; }
    if (v.useSa && !v.ack) return toast('⚠️ Bitte bestätigen, dass eine Antenne angeschlossen ist');
    const body = { sa818: { ...sa, enabled: v.useSa, antenna_ack: v.ack }, radio: v.radio, frn: v.frn };
    try { await api('/api/admin/setup', { method: 'POST', body }); $('#wizModal').classList.remove('open'); $('#wizardBanner').hidden = true; toast('✅ Eingerichtet – Gateway startet neu'); setTimeout(() => { loadAdmin(); loadInfo(); }, 2500); }
    catch (e) { toast('⚠️ ' + e.message); }
  };
  if (WIZ.step === 1) {
    $$('.wiz-card').forEach(c => c.onclick = () => { collectWizard(); Object.assign(sa, { band: c.dataset.b, model: c.dataset.b === '2m' ? 'SA818-V' : 'SA818-U', channel: 1 }); drawWizard(); });
    $('#wzUseSa').onchange = e => { v.useSa = e.target.checked; drawWizard(); };
    $('#wzScan').onclick = async (e) => { e.target.disabled = true; $('#wzScanNote').textContent = '🔎 suche …';
      try { const r = await api('/api/admin/sa818/scan', { method: 'POST' });
        if (r.found) { sa.port = r.found.port; sa.baud = r.found.baud; sa.firmware = r.found.version; $('#wzPort').value = sa.port; $('#wzScanNote').textContent = `✅ Gefunden an ${r.found.port}, Firmware ${r.found.version || '?'}`; }
        else $('#wzScanNote').textContent = 'Kein Modul gefunden – Verkabelung und UART prüfen (dietpi-config → Advanced → Serial)'; } catch (err) { $('#wzScanNote').textContent = '⚠️ ' + err.message; }
      e.target.disabled = false; };
  }
  if (WIZ.step === 3 && $('#wzPreset')) $('#wzPreset').onclick = async () => {
    try { const r = await api('/api/admin/board-preset', { method: 'POST', body: { board: d.board.board } });
      Object.assign(v.radio, r.radio); if (r.sa818?.port) sa.port = r.sa818.port; toast('📌 ' + r.title + ' übernommen'); drawWizard(); } catch (e) { toast('⚠️ ' + e.message); } };
  if (WIZ.step === 2) {
    $$('#wzOp button').forEach(x => x.onclick = () => { collectWizard(); if (x.dataset.o === 'afu' && !confirm('Amateurfunk-Betrieb nur mit gültiger Zulassung. Weiter?')) return;
      sa.op = x.dataset.o; if (sa.op === 'afu' && (Number(sa.tx_freq) < lo || Number(sa.tx_freq) > hi)) sa.tx_freq = sa.rx_freq = ((lo + hi) / 2).toFixed(5); drawWizard(); });
    $$('.chan').forEach(x => x.onclick = () => { $$('.chan').forEach(y => y.classList.toggle('active', y === x)); sa.channel = Number(x.dataset.c); });
    if ($('#wzFr')) { $('#wzFr').oninput = () => { $('#wzF').value = Number($('#wzFr').value).toFixed(5); }; $('#wzF').onchange = () => { $('#wzFr').value = $('#wzF').value; }; }
    $('#wzSq').oninput = e => { $('#wzSqV').textContent = e.target.value; }; $('#wzVol').oninput = e => { $('#wzVolV').textContent = e.target.value; };
  }
}
function collectWizard() {
  const v = WIZ.v, sa = v.sa, g = (id) => $('#' + id);
  if (WIZ.step === 1 && g('wzPort')) sa.port = g('wzPort').value.trim();
  if (WIZ.step === 2) {
    if (g('wzF')) { sa.tx_freq = sa.rx_freq = g('wzF').value.replace(',', '.'); }
    const t = g('wzTone').value; sa.tx_tone_type = sa.rx_tone_type = t ? 'ctcss' : 'none'; if (t) sa.tx_tone = sa.rx_tone = t;
    sa.squelch = Number(g('wzSq').value); sa.volume = Number(g('wzVol').value);
  }
  if (WIZ.step === 3) ['ptt_mode', 'cos_mode', 'gpio_ptt_line', 'gpio_cos_line'].forEach(k => { v.radio[k] = g('wz_' + k).value; });
  if (WIZ.step === 4) { ['callsign', 'op_name', 'city', 'country', 'server', 'port', 'net', 'email'].forEach(k => { v.frn[k] = g('wzf_' + k).value.trim(); });
    if (g('wzf_password').value) v.frn.password = g('wzf_password').value; }
  if (WIZ.step === 5 && g('wzAck')) v.ack = g('wzAck').checked;
}
$('#wizardBtn').addEventListener('click', openWizard);
function renderSetupPage() {
  $('#adminBody').innerHTML = `<h2 class="section-header">🧭 Einrichtungsassistent</h2><p class="intro">Funkmodul, Band, Kanal, Anschluss und FRN-Zugang in fünf Schritten – wie nach der Installation. Bestehende Werte werden vorgeschlagen.</p>
    ${antennaPanel()}<div class="form-actions" style="justify-content:flex-start"><button class="btn" id="wzOpen">🧭 Assistent öffnen</button></div>`;
  $('#wzOpen').onclick = openWizard;
}
