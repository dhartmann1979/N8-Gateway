/* 🔊 N8 Gateway – Audio-Einstellungen im Webinterface (Admin → Betrieb → 🔊 Audio)
 *
 * Soundkarte wählen, Mischpult mit Kanalzügen (Fader, REC, MUTE, VU-Meter flüssig über /ws/sound), Spektrum, Einpegeln
 * mit Vorschlag, Aufnahme-Test (anhören im Browser), Testton mit/ohne PTT, digitale Pegel und VOX.
 * Braucht gateway.js (api, $, esc, toast, S, ensureAntenna, antennaPanel). Backend: n8gateway/web/sound_api.py
 */
'use strict';
const SND = { data: null, mixer: {}, mx: {}, card: null, timer: null, ws: null, raf: null, busy: false, peakHold: -90, peakAt: 0 };

const dbPct = (v, lo = -60, hi = 0) => Math.max(0, Math.min(100, ((v ?? -90) - lo) / (hi - lo) * 100));
const fmtDb = v => (v == null || v <= -89.5) ? '–' : `${v > 0 ? '+' : ''}${Number(v).toFixed(1).replace('.', ',')} dB`;

async function renderSound() {
  const body = $('#adminBody');
  body.innerHTML = '<div class="empty">lade …</div>';
  try { SND.data = await api('/api/admin/sound'); } catch (e) { body.innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const d = SND.data, c = d.config;
  const cards = d.cards || [];
  const cardOf = id => (String(id || '').match(/CARD=([^,]+)/) || [])[1] || '';
  const opt = (list, val) => [`<option value="default" ${val === 'default' ? 'selected' : ''}>default (Systemstandard)</option>`]
    .concat(list.filter(x => x.id !== 'default').map(x => { const k = cards.find(k => k.card === x.card);
      return `<option value="${esc(x.id)}" ${x.id === val ? 'selected' : ''}>${k ? k.icon + ' ' : ''}${esc(x.name)}</option>`; }))
    .concat(val && val !== 'default' && !list.some(x => x.id === val) ? [`<option value="${esc(val)}" selected>${esc(val)} (nicht gefunden)</option>`] : []).join('');
  const inUse = d.in_use || [], det = d.detected;
  const cardOk = v => { const k = cardOf(v); const x = cards.find(y => y.card === k); return !!x && x.kind !== 'hdmi'; };   // default / fehlt / HDMI → Vorschlag zeigen
  SND.rev = d.cards_rev; SND.edges = d.spec_edges || [];
  if (!SND.card || !cards.some(k => k.card === SND.card)) SND.card = inUse.find(x => cards.some(k => k.card === x)) || cards[0]?.card || null;
  const sw = (id, on, label) => `<label class="switch"><input type="checkbox" id="${id}" ${on ? 'checked' : ''}><span></span>${label}</label>`;
  const range = (id, label, val, lo, hi, step, unit, help) => `<div class="field"><label for="${id}">${label} <b id="${id}V">${esc(val)} ${unit}</b></label>
      <input type="range" id="${id}" min="${lo}" max="${hi}" step="${step}" value="${esc(val)}" data-unit="${unit}">${help ? `<small>${help}</small>` : ''}</div>`;

  body.innerHTML = `<h2 class="section-header">🔊 Audio</h2>
    <p class="intro">Alles rund um den Ton zum und vom Funkgerät an einer Stelle: <b>Soundkarte</b>, das <b>Mischpult</b> der Karte (wie <code>alsamixer</code>, aber im Browser),
      <b>Pegel live</b>, <b>Einpegeln</b> mit Vorschlag, <b>Aufnahme-</b> und <b>Ausgangstest</b>, digitale Pegel und <b>VOX</b>. Regler wirken sofort und werden gespeichert –
      beim Start setzt das Gateway sie wieder.</p>
    ${d.simulate ? '<div class="banner">🟣 <span class="grow"><b>Vorführmodus</b> – Soundkarten und Mischpult sind nachgebildet, es wird nichts an echter Hardware verstellt.</span></div>' : ''}
    ${!d.amixer ? '<div class="banner warn">⚠️ <span class="grow"><b>amixer</b> fehlt – Paket <code>alsa-utils</code> installieren (System → Berechtigungen → Korrigieren). Ohne amixer lässt sich das Mischpult nicht stellen.</span></div>' : ''}

    <h2 class="section-header">🎛️ Soundkarte <span class="grow"></span><span class="dim" style="text-transform:none;letter-spacing:0">🔌 Ein- und Ausstecken wird von selbst erkannt</span></h2>
    ${det && [c.audio_in, c.audio_out].some(v => !cardOk(v)) ? `<div class="banner">🔍 <span class="grow"><b>Erkannt:</b> ${esc(det.why)}${c.audio_in === 'default' ? ' – noch ist „default“ eingestellt.' : ' – die eingestellte Karte fehlt.'}</span>
      <button class="btn" id="sndDetApply">✔ Diese Karte verwenden</button></div>` : ''}
    <div class="snd-cards">${cards.map(k => `<button type="button" class="snd-card ${k.card === SND.card ? 'active' : ''}" data-card="${esc(k.card)}">
        <span class="snd-ic">${k.icon}</span><b>${esc(k.name)}</b><small>${esc(k.title)}</small>
        <span class="snd-tags">${k.capture ? '<span class="badge rf">🎙️ Aufnahme</span>' : ''}${k.playback ? '<span class="badge frn">🔈 Wiedergabe</span>' : ''}
        ${inUse.includes(k.card) ? '<span class="badge ok">in Betrieb</span>' : ''}${(d.saved_cards || []).includes(k.card) ? '<span class="badge">💾 gespeichert</span>' : ''}</span></button>`).join('')
      || '<div class="empty">Keine Soundkarte gefunden – USB-Soundkarte (CM108) anstecken oder beim Orange Pi den analogen Codec einschalten (DietPi: <code>dietpi-config</code> → Audio).</div>'}</div>
    <div class="form">
      <div class="field"><label for="snd_in">Aufnahme (vom Funkgerät)</label><select id="snd_in">${opt(d.devices.capture || [], c.audio_in)}</select></div>
      <div class="field"><label for="snd_out">Wiedergabe (zum Funkgerät)</label><select id="snd_out">${opt(d.devices.playback || [], c.audio_out)}</select></div>
      <div class="field"><label for="snd_buf">Puffer Wiedergabe (ms)</label><input type="number" id="snd_buf" min="40" max="1000" step="10" value="${esc(c.audio_buffer_ms)}"><small>80 ms passen fast immer. Bei Knacksern höher.</small></div>
      <div class="field"><label for="snd_ch">Aufnahme-Kanal</label><div class="snd-chpick"><select id="snd_ch">${[['mix', 'Mono-Mix (beide Kanäle)'], ['left', 'Linker Kanal'], ['right', 'Rechter Kanal']]
        .map(([v, l]) => `<option value="${v}" ${c.capture_channel === v ? 'selected' : ''}>${l}</option>`).join('')}</select><button class="btn secondary" type="button" id="sndChDet">🔍 Kanal erkennen</button></div>
        <small id="sndChNote">Am Orange-Pi-Codec hängt das Funkgerät oft nur an einem Kanal – Mono-Mix kostet dann 6 dB. Wirkt sofort.</small></div>
      <div class="field">${sw('snd_setmix', c.set_mixer, 'Mischpult beim Start setzen')}<small>Setzt die gespeicherten Regler (unten) bei jedem Start – sonst bleibt die Karte, wie sie ist.</small></div>
    </div>
    <div class="form-actions"><button class="btn secondary" id="sndRescan">🔄 Geräte neu suchen</button><button class="btn secondary" id="sndAuto">🔍 Automatisch wählen</button><button class="btn" id="sndSaveCard">💾 Soundkarte übernehmen</button></div>

    <h2 class="section-header">🎚️ Mischpult <span class="grow"></span><span class="dim" style="text-transform:none;letter-spacing:0">Fader ziehen · REC und MUTE unter dem Regler · VU-Meter live</span></h2>
    <div class="desk" id="desk">
      <div class="desk-row" id="deskMain"><div class="empty">lade …</div></div>
      <div class="desk-bridge" id="deskBridge">
        <div class="br-h">MASTER</div>
        <div class="br-meters">
          <div class="br-m"><i class="clip-led" data-clip="in"></i><canvas class="vu big" data-vu="l" data-vox="1"></canvas><small>L</small></div>
          <div class="br-m"><i class="clip-led" data-clip="in"></i><canvas class="vu big" data-vu="r" data-vox="1"></canvas><small>R</small></div>
          <div class="br-scale">${VU_TICKS.map(v => `<span style="top:${vuY(v) * 100}%">${v > 0 ? '+' + v : v}</span>`).join('')}</div>
          <div class="br-m"><i class="clip-led" data-clip="out"></i><canvas class="vu big" data-vu="out"></canvas><small>OUT</small></div>
        </div>
        <div class="br-read"><span>🎙️ IN</span><b id="sndInV">–</b><span>🔈 OUT</span><b id="sndOutV">–</b></div>
        <div class="led-row br-leds" id="sndLeds"></div>
      </div>
    </div>
    <div class="snd-spec card">
      <div class="snd-spec-h"><b>🎛️ Spektrum vom Funkgerät</b><span class="dim">0 – 4 kHz · 64 Bänder · Spitzen halten 1 s</span><span class="grow"></span><span id="sndPkHz" class="snd-hz">–</span></div>
      <canvas id="sndSpec" width="1100" height="200"></canvas>
      <canvas id="sndFall" width="1100" height="90"></canvas>
      <div class="snd-spec-k"><span><i class="k-ctcss"></i>CTCSS/Brummen &lt; 300 Hz – sollte nach dem Filter leise sein</span><span><i class="k-voice"></i>Sprache 300 – 3000 Hz</span><span>Testton → Spitzenfrequenz oben rechts</span></div>
    </div>

    <h2 class="section-header">🎛️ Kanalzüge der Karte <span class="grow"></span><span id="sndMixTitle" class="dim" style="text-transform:none;letter-spacing:0"></span></h2>
    <div id="sndMixer"><div class="empty">lade …</div></div>

    <h2 class="section-header">🎯 Einpegeln</h2>
    <div class="card snd-box">
      <p class="intro" style="margin-top:0">Lass jemanden auf der Frequenz sprechen (oder sprich selbst mit einem zweiten Funkgerät) und starte die Messung. Das Gateway misst
        den Sprachpegel und schlägt vor, wie der Aufnahme-Regler der Karte stehen sollte. Ziel sind <b id="sndTgtV">${esc(c.level_target_dbfs)} dBFS</b> (RMS) – Spitzen bleiben dann sicher unter 0 dBFS.</p>
      <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap">
        <label class="dim">Ziel <input type="number" id="sndTgt" min="-40" max="-6" step="1" value="${esc(c.level_target_dbfs)}" style="width:80px"> dBFS</label>
        <button class="btn" id="sndCal">🎯 6 s messen</button></div>
      <div id="sndCalOut"></div>
    </div>

    <h2 class="section-header">🎧 Aufnahme-Test &amp; 🔊 Ausgangstest</h2>
    <div class="snd-tests">
      <div class="card snd-box"><b>🎧 Vom Funkgerät anhören</b>
        <p class="dim">Nimmt 5 s direkt von der Soundkarte auf (so, wie der Ton nach FRN geht – vor AGC) und spielt sie hier im Browser ab.</p>
        <canvas id="sndWave" width="600" height="70"></canvas>
        <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="sndRec">⏺ 5 s aufnehmen &amp; anhören</button><button class="btn secondary" id="sndPlay" disabled>▶ Nochmal</button></div></div>
      <div class="card snd-box"><b>🔊 Testton zum Funkgerät</b>
        <p class="dim">Ohne PTT nur zur Kontrolle des Ausgangs (Kopfhörer/Oszilloskop am Ausgang). <b>Mit PTT</b> sendet das Funkgerät – nie ohne Antenne!</p>
        <div class="snd-tone">
          <label>Ton <input type="number" id="sndToneHz" min="100" max="3400" step="50" value="1000"> Hz</label>
          <label>Pegel <input type="number" id="sndLv" min="-40" max="-3" step="1" value="-14"> dBFS</label>
          <label>Dauer <input type="number" id="sndSec" min="0.5" max="10" step="0.5" value="3"> s</label></div>
        ${antennaPanel()}
        <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap"><button class="btn secondary" id="sndTone">🔈 Testton ohne PTT</button><button class="btn danger" id="sndTonePtt">📡 Testton mit PTT</button></div></div>
    </div>

    <h2 class="section-header">🎙️ VOX</h2>
    ${d.cos_mode !== 'none' ? `<div class="banner">ℹ️ <span class="grow">Squelch kommt über <b>${esc(d.cos_mode)}</b> – VOX ist damit wirkungslos. Für VOX unter 📻 Funkgerät &amp; Interface „Squelch: keine“ wählen.</span></div>` : ''}
    <div class="form">
      <div class="field">${sw('snd_vox', c.vox, 'VOX einschalten (Standard: aus)')}<small>Öffnet nach FRN, sobald der Ton vom Funkgerät lauter als die Schwelle ist – nur ohne Squelch-Leitung.</small></div>
      ${range('snd_voxdb', 'VOX-Schwelle', c.vox_db, -60, -10, 1, 'dBFS', 'Die pinke Linie in den VU-Metern L/R zeigt die Schwelle.')}
      <div class="field"><label for="snd_voxa">VOX-Ansprechzeit (ms)</label><input type="number" id="snd_voxa" min="0" max="2000" value="${esc(c.vox_attack_ms)}"></div>
      <div class="field"><label for="snd_voxh">VOX-Haltezeit (ms)</label><input type="number" id="snd_voxh" min="0" max="10000" value="${esc(c.vox_hang_ms)}"></div>
    </div>
    <div class="form-actions"><button class="btn" id="sndSaveLv">💾 VOX speichern</button></div>
    <p class="intro">AGC, Limiter und Klangfilter: <a href="#" id="sndToAgc">🎚️ Klang &amp; AGC</a>.</p>`;

  // Soundkarte
  $$('.snd-card').forEach(b => b.onclick = () => { SND.card = b.dataset.card; $$('.snd-card').forEach(x => x.classList.toggle('active', x === b)); loadMixer(); });
  $('#adminBody').onclick = deskClick;
  $('#sndRescan').onclick = () => renderSound();
  $('#sndAuto').onclick = () => autoDetect(true);
  if ($('#sndDetApply')) $('#sndDetApply').onclick = () => autoDetect(true);
  $('#snd_ch').onchange = () => setChannel($('#snd_ch').value);
  $('#sndChDet').onclick = channelDetect;
  $('#sndSaveCard').onclick = () => saveSound({ audio_in: $('#snd_in').value, audio_out: $('#snd_out').value, audio_buffer_ms: $('#snd_buf').value, set_mixer: $('#snd_setmix').checked });
  ['#snd_in', '#snd_out'].forEach(q => $(q).addEventListener('change', e => { const k = cardOf(e.target.value); if (k && cards.some(x => x.card === k)) { SND.card = k;
    $$('.snd-card').forEach(x => x.classList.toggle('active', x.dataset.card === k)); loadMixer(); } }));
  // Pegel & VOX
  $$('#adminBody input[type=range]').forEach(r => r.addEventListener('input', () => { $('#' + r.id + 'V').textContent = `${r.value} ${r.dataset.unit}`; if (r.id === 'snd_voxdb') voxMark(); }));
  $('#snd_vox').onchange = voxMark;
  $('#sndSaveLv').onclick = () => saveSound({ vox: $('#snd_vox').checked, vox_db: $('#snd_voxdb').value,
    vox_attack_ms: $('#snd_voxa').value, vox_hang_ms: $('#snd_voxh').value });
  $('#sndToAgc').onclick = (e) => { e.preventDefault(); S.adminSec = 'audio'; loadAdmin(); };
  // Einpegeln, Tests
  $('#sndCal').onclick = calibrate;
  $('#sndRec').onclick = recordTest; $('#sndPlay').onclick = () => playRec();
  $('#sndTone').onclick = () => testTone(false); $('#sndTonePtt').onclick = () => testTone(true);
  voxMark();
  SND.mx = {};
  loadMixer();
  SND.spec = null; SND.specPk = null;
  startLevel();
}

/* ---------- 🔍 Erkennung: Karte und Kanal ---------- */
async function autoDetect(apply) {
  try {
    const r = await api('/api/admin/sound/autodetect', { method: 'POST', body: { apply } });
    toast(`🔍 ${r.card}: ${r.why}`);
    if (r.restart_required) $('#restartBanner').hidden = false;
    Object.assign(S.cfg.radio, { audio_in: r.audio_in, audio_out: r.audio_out }); SND.card = r.card; renderSound();
  } catch (e) { toast('⚠️ ' + e.message); }
}
async function channelDetect() {
  const b = $('#sndChDet'), note = $('#sndChNote'); b.disabled = true; const old = b.textContent; b.textContent = '🔍 höre 3 s …';
  note.textContent = 'Bitte jetzt sprechen oder Squelch öffnen …';
  try {
    const r = await api('/api/admin/sound/channel-detect', { method: 'POST', body: { seconds: 3, apply: true } });
    note.innerHTML = r.ok ? `${esc(r.message)} <b>L ${fmtDb(r.left).replace(' dB', '')} · R ${fmtDb(r.right).replace(' dB', '')} dBFS</b>${r.applied ? ' – übernommen ✔' : ''}` : '⚠️ ' + esc(r.message);
    if (r.ok) { $('#snd_ch').value = r.channel; S.cfg.radio.capture_channel = r.channel; SND.data.config.capture_channel = r.channel;
      $$('#adminBody [data-ch]').forEach(x => x.classList.toggle('on', x.dataset.ch === r.channel)); toast('🔍 ' + r.message); }
  } catch (e) { note.textContent = '⚠️ ' + e.message; } finally { b.disabled = false; b.textContent = old; }
}

/* ---------- 🎛️ Spektrum und Wasserfall ---------- */
function drawSpec(bands, hz) {
  const cv = $('#sndSpec'), wf = $('#sndFall'); if (!cv || !bands) return;
  const n = bands.length, now = performance.now();
  SND.spec = SND.spec || new Array(n).fill(0); SND.specPk = SND.specPk || new Array(n).fill(0); SND.pkT = SND.pkT || new Array(n).fill(0);
  for (let i = 0; i < n; i++) {
    SND.spec[i] = bands[i] > SND.spec[i] ? bands[i] : Math.max(bands[i], SND.spec[i] - 3);          // schnell hoch, weich runter
    if (bands[i] >= SND.specPk[i]) { SND.specPk[i] = bands[i]; SND.pkT[i] = now; } else if (now - SND.pkT[i] > 1000) SND.specPk[i] = Math.max(bands[i], SND.specPk[i] - 1.5);
  }
  const g = cv.getContext('2d'), W = cv.width, H = cv.height, padB = 18, h = H - padB, css = getComputedStyle(document.documentElement);
  const acc = (css.getPropertyValue('--accent') || '#5ac8fa').trim(), edges = SND.edges || [];
  g.clearRect(0, 0, W, H);
  const xOf = f => { if (!edges.length) return f / 4000 * W; let i = edges.findIndex(e => e >= f); if (i <= 0) return 0; const a = edges[i - 1], b = edges[i]; return ((i - 1) + (f - a) / Math.max(1, b - a)) / (edges.length - 1) * W; };
  g.fillStyle = 'rgba(255,69,58,.07)'; g.fillRect(0, 0, xOf(300), h);                                   // CTCSS / Brummen
  g.fillStyle = 'rgba(48,209,88,.05)'; g.fillRect(xOf(300), 0, xOf(3000) - xOf(300), h);               // Sprache
  g.strokeStyle = 'rgba(255,255,255,.08)'; g.fillStyle = 'rgba(235,240,250,.5)'; g.font = '11px system-ui, sans-serif'; g.textAlign = 'center';
  for (const db of [-12, -24, -36, -48, -60]) { const y = h * (1 - (db + 72) / 72); g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); g.textAlign = 'left'; g.fillText(db + ' dB', 4, y - 2); }
  g.textAlign = 'center';
  for (const f of [100, 200, 300, 500, 750, 1000, 1500, 2000, 3000, 4000]) { const x = Math.min(W - 14, xOf(f)); g.fillText(f >= 1000 ? (f / 1000) + 'k' : String(f), x, H - 4); g.beginPath(); g.moveTo(x, h); g.lineTo(x, h - 4); g.stroke(); }
  const bw = W / n;
  for (let i = 0; i < n; i++) {
    const v = SND.spec[i] / 63, y = h * (1 - v), grad = g.createLinearGradient(0, h, 0, 0);
    grad.addColorStop(0, acc); grad.addColorStop(0.7, '#30d158'); grad.addColorStop(0.9, '#ffd60a'); grad.addColorStop(1, '#ff453a');
    g.fillStyle = grad; g.fillRect(i * bw + 1, y, bw - 2, h - y);
    const py = h * (1 - SND.specPk[i] / 63); g.fillStyle = '#fff'; g.fillRect(i * bw + 1, py - 1, bw - 2, 2);
  }
  if (hz) { const x = xOf(hz); g.strokeStyle = '#ff2dd1'; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); g.setLineDash([]); }
  $('#sndPkHz').innerHTML = hz ? `Spitze bei <b>${Math.round(hz).toLocaleString('de-DE')} Hz</b>` : '–';
  // Wasserfall: eine Zeile je Abfrage, ältere wandern nach unten
  if (wf) { const w = wf.getContext('2d'); w.drawImage(wf, 0, 0, wf.width, wf.height - 2, 0, 2, wf.width, wf.height - 2);
    for (let i = 0; i < n; i++) { const v = bands[i] / 63; w.fillStyle = `hsl(${220 - v * 220}, 95%, ${8 + v * 52}%)`; w.fillRect(i * wf.width / n, 0, wf.width / n + 1, 2); } }
}

async function saveSound(vals) {
  try {
    const r = await api('/api/admin/sound', { method: 'POST', body: vals });
    Object.assign(S.cfg.radio, vals);
    toast(r.restart_required ? '✅ Gespeichert – Soundkarte wird nach dem Neustart geöffnet' : '✅ Gespeichert – wirkt sofort');
    if (r.restart_required) $('#restartBanner').hidden = false;
  } catch (e) { toast('⚠️ ' + e.message); }
}

function voxMark() {
  const on = $('#snd_vox')?.checked && SND.data?.cos_mode === 'none';
  SND.voxDb = on ? Number($('#snd_voxdb')?.value || -38) : null;      // pinke Linie in den VU-Metern L/R
}

/* ---------- 🎚️ Mischpult: Kanalzüge mit Fader, REC, MUTE und VU-Meter ----------
 * Oben die vier Wege des Gateways (Karte → digital → FRN, FRN → digital → Karte) und MASTER mit großen VU-Metern,
 * darunter alle Regler der gewählten Karte als Kanalzüge. REC = Aufnahmeschalter der Karte (ALSA „capture switch“),
 * MUTE = Wiedergabeschalter aus bzw. digital stumm. Die VU-Meter laufen über /ws/sound (25 Werte je Sekunde) und werden
 * mit requestAnimationFrame flüssig gezeichnet: schnell hoch, 24 dB/s runter, Spitze hält 1,5 s.
 */
const VU_LO = -60, VU_HI = 3, VU_TICKS = [3, 0, -6, -12, -18, -24, -36, -48, -60];
const vuY = db => (VU_HI - Math.max(VU_LO, Math.min(VU_HI, db))) / (VU_HI - VU_LO);     // 0 oben … 1 unten
const SVU = { tgt: {}, pkIn: {}, cur: {}, pk: {}, pkT: {}, clipT: {} };
const cardOfDev = id => (String(id || '').match(/CARD=([^,]+)/) || [])[1] || '';
const hwRead = v => v ? (v.db != null ? fmtDb(v.db) : `${v.pct} %`) : '–';

async function mixerOf(card, fresh) {
  if (!card) return null;
  if (!fresh && SND.mx[card]) return SND.mx[card];
  try { SND.mx[card] = await api('/api/admin/sound/mixer?card=' + encodeURIComponent(card)); } catch (e) { SND.mx[card] = { card, error: e.message, controls: [] }; }
  return SND.mx[card];
}

// Ein Fader: Skala links, senkrechter Regler, Wert darunter
function fader({ cls = '', val, min = 0, max = 100, step = 1, ticks, read, data = '', dis = false, label = '' }) {
  return `<div class="fd ${cls}"><span class="fd-l">${label}</span><div class="fd-body">
      <div class="fd-scale">${ticks.map(([v, l]) => `<span style="top:${(1 - (v - min) / (max - min)) * 100}%">${l}</span>`).join('')}</div>
      <div class="fd-slot"></div>
      <input type="range" class="fd-in" min="${min}" max="${max}" step="${step}" value="${esc(val)}" ${data} ${dis ? 'disabled' : ''} aria-label="${esc(label || 'Fader')}"></div>
    <output class="fd-out">${read}</output></div>`;
}
const PCT_TICKS = [[100, '100'], [75, '75'], [50, '50'], [25, '25'], [0, '0']];
const DB_TICKS = [[20, '+20'], [10, '+10'], [6, '+6'], [0, '0'], [-6, '−6'], [-10, '−10'], [-20, '−20']];
const btn = (kind, on, data, title, txt) => `<button type="button" class="st-b ${kind} ${on ? 'on' : ''}" ${data} title="${esc(title)}">${txt || kind.toUpperCase()}</button>`;
const meter = (k, vox) => `<div class="st-vu"><i class="clip-led" data-clip="${k === 'l' || k === 'r' ? 'in' : k}"></i><canvas class="vu" data-vu="${k}" ${vox ? 'data-vox="1"' : ''}></canvas></div>`;

// Kanalzug eines Hardware-Reglers (ALSA). opt: {title, sub, meters, main}
function hwStrip(card, c, opt = {}) {
  if (!c) return `<div class="strip off"><div class="st-top"></div><div class="st-mid"><div class="empty">${esc(opt.empty || 'keine Karte')}</div></div>
    <div class="st-name"><b>${opt.title || ''}</b><small>${esc(opt.sub || '')}</small></div></div>`;
  const d = `data-card="${esc(card)}" data-id="${esc(c.id)}"`, faders = [];
  const pt = v => v && v.max - v.min > 0 ? Math.max(1, Math.round(100 / (v.max - v.min))) : 1;
  const only = opt.key ? [opt.key] : ['cvol', 'pvol'];
  for (const key of only) { const v = c[key]; if (!v) continue;
    const two = !opt.key && c.cvol && c.pvol, mon = key === 'pvol' && !c.cvol && c.cswitch != null;   // Wiedergabe eines Eingangs = Mithören
    faders.push(fader({ val: v.pct, step: pt(v), ticks: PCT_TICKS, read: hwRead(v), data: `${d} data-hw="${key}"`, label: two ? (key === 'cvol' ? 'REC' : 'MON') : mon ? 'MON' : '' })); }
  const btns = [];
  if (opt.rec !== undefined) {               // Eingang: REC = Aufnahme-Schalter der Karte (kann ein anderer Regler sein, z. B. Codec „Mic1“)
    const r = opt.rec;
    btns.push(r ? btn('rec', r.cswitch, `data-card="${esc(card)}" data-id="${esc(r.id)}" data-hw="cswitch"`, `Aufnahme an/aus – ${r.name} (ALSA capture switch)`)
      : '<span class="st-nof">kein REC-Schalter</span>');
  } else if (c.cswitch != null) btns.push(btn('rec', c.cswitch, `${d} data-hw="cswitch"`, 'Aufnahme an/aus (ALSA capture switch)'));
  if (opt.rec === undefined && c.pswitch != null) btns.push(c.pvol || c.cvol ? btn('mute', !c.pswitch, `${d} data-hw="pswitch" data-inv="1"`, 'Stumm (Wiedergabeschalter aus)')
    : btn('onoff', c.pswitch, `${d} data-hw="pswitch"`, 'Schalter an/aus', c.pswitch ? 'AN' : 'AUS'));
  const top = c.enum ? `<select class="st-sel" ${d} data-hw="enum" title="${esc(c.name)}">${c.enum.items.map(i => `<option ${i === c.enum.value ? 'selected' : ''}>${esc(i)}</option>`).join('')}</select>` : (opt.top || '');
  return `<div class="strip ${opt.cls || ''} ${c.main ? 'main' : ''}" data-strip="${esc(c.id)}">
    <div class="st-top">${top}</div>
    <div class="st-mid">${(opt.meters || []).map(k => meter(k, opt.vox)).join('')}${faders.join('') || `<div class="st-nof">${c.enum ? 'Auswahl ↑' : 'Schalter'}</div>`}</div>
    <div class="st-btns">${btns.join('')}</div>
    <div class="st-name"><b>${opt.title || esc(c.name)}${c.saved ? ' <span title="wird beim Start gesetzt">💾</span>' : ''}</b><small>${esc(opt.sub || (c.index ? '#' + c.index : ' '))}</small></div></div>`;
}

// Digitaler Kanalzug (Pegel im Gateway): rx_gain_db / tx_gain_db mit Stumm
function digStrip(key, muteKey, title, sub, vu) {
  const c = SND.data.config, v = Number(c[key] || 0);
  return `<div class="strip dig">
    <div class="st-top"><span class="st-tag">DIGITAL</span></div>
    <div class="st-mid">${meter(vu)}${fader({ val: v, min: -20, max: 20, step: 0.5, ticks: DB_TICKS, read: fmtDb(v).replace('–', '0,0 dB'), data: `data-dig="${key}"` })}</div>
    <div class="st-btns">${btn('mute', c[muteKey], `data-dmute="${muteKey}"`, 'Stumm – Squelch und PTT laufen weiter, nur der Ton ist still')}<button type="button" class="st-b zero" data-zero="${key}" title="auf 0 dB">0 dB</button></div>
    <div class="st-name"><b>${title}</b><small>${sub}</small></div></div>`;
}

async function loadMixer() {
  const el = $('#sndMixer'); if (!el) return;
  const c = SND.data.config, inCard = cardOfDev(c.audio_in), outCard = cardOfDev(c.audio_out);
  const [mi, mo, m] = [await mixerOf(inCard, true), await mixerOf(outCard, outCard !== inCard), SND.card ? await mixerOf(SND.card, SND.card !== inCard && SND.card !== outCard) : null];
  if ($('#sndMixer') !== el) return;
  SND.mixer = m || {};
  // Hauptpult: Eingang · Funk → FRN · FRN → Funk · Ausgang
  const ci = mi && !mi.error ? mi.controls.find(x => x.id === mi.capture_main) : null, co = mo && !mo.error ? mo.controls.find(x => x.id === mo.playback_main) : null;
  const ch = c.capture_channel || 'mix';
  const chSel = `<div class="st-ch">${[['left', 'L'], ['mix', 'MIX'], ['right', 'R']].map(([v, l]) => `<button type="button" class="${ch === v ? 'on' : ''}" data-ch="${v}" title="Aufnahme-Kanal ${l}">${l}</button>`).join('')}
    <button type="button" data-chdet="1" title="Kanal erkennen (3 s zuhören)">🔍</button></div>`;
  $('#deskMain').innerHTML = [
    hwStrip(inCard, ci, { title: '🎙️ Vom Funkgerät', sub: ci ? `${inCard} · ${ci.name}` : '', meters: ['l', 'r'], vox: true, top: chSel, cls: 'in', key: ci?.cvol ? 'cvol' : 'pvol',
      rec: mi && !mi.error ? mi.controls.find(x => x.id === mi.capture_switch) || null : null,
      empty: inCard ? 'kein Aufnahme-Regler' : 'Aufnahme-Karte wählen' }),
    digStrip('rx_gain_db', 'rx_mute', '📡 Funk → FRN', 'nach der Karte', 'frn'),
    digStrip('tx_gain_db', 'tx_mute', '📻 FRN → Funk', 'vor der Karte', 'tx'),
    hwStrip(outCard, co, { title: '🔈 Zum Funkgerät', sub: co ? `${outCard} · ${co.name}` : '', meters: ['out'], cls: 'out', key: 'pvol',
      empty: outCard ? 'kein Wiedergabe-Regler' : 'Wiedergabe-Karte wählen' }),
  ].join('');
  // Kanalzüge der gewählten Karte
  if (!m) { el.innerHTML = '<div class="empty">Keine Soundkarte gewählt.</div>'; return; }
  $('#sndMixTitle').textContent = `${m.icon || ''} ${m.card} · ${m.title || ''}`;
  if (m.error) { el.innerHTML = `<div class="banner warn">⚠️ <span class="grow">${esc(m.error)}</span></div>`; return; }
  const main = m.controls.filter(x => x.main), rest = m.controls.filter(x => !x.main), mk = x => hwStrip(m.card, x, {
    meters: x.id === m.capture_main && m.card === inCard ? ['l', 'r'] : x.id === m.playback_main && m.card === outCard ? ['out'] : [] });
  el.innerHTML = `${m.hint ? `<p class="intro">${esc(m.hint)}</p>` : ''}
    ${(m.warnings || []).map(w => `<div class="banner warn">⚠️ <span class="grow">${esc(w)}</span></div>`).join('')}
    <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap">
      ${m.recommended?.length ? `<button class="btn" id="mxRec">⭐ Empfohlene Einstellung für ${esc(m.title)}</button>` : ''}
      <button class="btn secondary" id="mxSave" title="Alle Regler so speichern, wie sie gerade stehen – auch was am Gerät mit alsamixer gestellt wurde">💾 Alle Regler speichern</button>
      ${m.saved ? `<button class="btn secondary" id="mxForget">↺ Gespeichertes verwerfen (${m.saved})</button>` : ''}
      <button class="btn secondary" id="mxReload">🔄 Neu lesen</button></div>
    <div class="desk desk-card"><div class="desk-row">${(main.length ? main : rest).map(mk).join('')}</div></div>
    ${main.length && rest.length ? `<details class="mx-more"><summary>Alle Kanalzüge der Karte (${rest.length} weitere)</summary><div class="desk desk-card"><div class="desk-row">${rest.map(mk).join('')}</div></div></details>` : ''}`;
  if ($('#mxRec')) $('#mxRec').onclick = async () => {
    try { const r = await api('/api/admin/sound/mixer/recommended', { method: 'POST', body: { card: SND.card } });
      toast('⭐ ' + (r.done.length ? r.done.slice(0, 4).join(' · ') + (r.done.length > 4 ? ' …' : '') : 'Nichts zu tun')); SND.mx = {}; loadMixer(); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#mxSave').onclick = async () => { try { const r = await api('/api/admin/sound/mixer/save', { method: 'POST', body: { card: SND.card } }); toast(`💾 ${r.saved} Regler gespeichert`); SND.mx = {}; loadMixer(); } catch (e) { toast('⚠️ ' + e.message); } };
  if ($('#mxForget')) $('#mxForget').onclick = async () => {
    if (!confirm('Gespeicherte Regler dieser Karte verwerfen? Beim Start werden dann nur noch die einfachen Pegel (Aufnahme/Wiedergabe in %) gesetzt.')) return;
    try { await api('/api/admin/sound/mixer/forget', { method: 'POST', body: { card: SND.card } }); toast('↺ Verworfen'); SND.mx = {}; loadMixer(); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#mxReload').onclick = () => { SND.mx = {}; loadMixer(); };
  bindFaders();
}

function bindFaders() {
  $$('#adminBody .fd-in').forEach(r => {
    if (r.dataset.bound) return; r.dataset.bound = 1;
    const out = r.closest('.fd').querySelector('.fd-out');
    r.addEventListener('input', () => {
      if (r.dataset.dig) { out.textContent = fmtDb(Number(r.value)).replace('–', '0,0 dB'); clearTimeout(r._t); r._t = setTimeout(() => liveSet({ [r.dataset.dig]: Number(r.value) }), 90); return; }
      out.textContent = r.value + ' %'; sameHw(r, x => { if (x !== r) x.value = r.value; });
      clearTimeout(r._t); r._t = setTimeout(() => hwSet(r.dataset.card, r.dataset.id, { [r.dataset.hw]: Number(r.value) }), 90);
    });
    r.addEventListener('dblclick', () => { if (r.dataset.dig) { r.value = 0; r.dispatchEvent(new Event('input')); } });   // Doppelklick: 0 dB
  });
  $$('#adminBody .st-sel').forEach(sel => { if (sel.dataset.bound) return; sel.dataset.bound = 1; sel.onchange = () => hwSet(sel.dataset.card, sel.dataset.id, { enum: sel.value }); });
}
const sameHw = (el, fn) => $$(`#adminBody [data-card="${CSS.escape(el.dataset.card)}"][data-id="${CSS.escape(el.dataset.id)}"][data-hw="${el.dataset.hw}"]`).forEach(fn);

// Hardware-Regler stellen; alle Kanalzüge mit demselben Regler nachziehen
async function hwSet(card, id, vals) {
  try {
    const r = await api('/api/admin/sound/mixer', { method: 'POST', body: { card, id, ...vals } }), c = r.control;
    const m = SND.mx[card]; if (m) { const i = m.controls.findIndex(x => x.id === id); if (i >= 0) m.controls[i] = { ...m.controls[i], ...c, saved: true }; }
    $$(`#adminBody [data-card="${CSS.escape(card)}"][data-id="${CSS.escape(id)}"]`).forEach(e => {
      const k = e.dataset.hw;
      if (e.classList.contains('fd-in') && c[k]) { if (document.activeElement !== e) e.value = c[k].pct; e.closest('.fd').querySelector('.fd-out').textContent = hwRead(c[k]); }
      else if (e.classList.contains('st-b') && c[k] != null) { const on = e.dataset.inv ? !c[k] : !!c[k]; e.classList.toggle('on', on); if (e.classList.contains('onoff')) e.textContent = on ? 'AN' : 'AUS'; }
    });
    clearTimeout(SND.warnT); SND.warnT = setTimeout(refreshWarnings, 500);
  } catch (e) { toast('⚠️ ' + e.message); SND.mx = {}; loadMixer(); }
}
async function refreshWarnings() {   // Warnungen neu, ohne die Kanalzüge unter der Maus neu aufzubauen
  try { const m = await api('/api/admin/sound/mixer?card=' + encodeURIComponent(SND.card)); const el = $('#sndMixer'); if (!el) return;
    el.querySelectorAll(':scope > .banner.warn').forEach(b => b.remove());
    const first = el.querySelector('.form-actions');
    (m.warnings || []).forEach(w => { const b = document.createElement('div'); b.className = 'banner warn'; b.innerHTML = `⚠️ <span class="grow">${esc(w)}</span>`; el.insertBefore(b, first); });
  } catch { /* egal */ }
}

// Digitale Werte sofort und leise speichern (ohne Meldung im Ereignisprotokoll bei jedem Fader-Schritt)
async function liveSet(vals) {
  try { await api('/api/admin/sound', { method: 'POST', body: { ...vals, quiet: true } }); Object.assign(S.cfg.radio, vals); Object.assign(SND.data.config, vals); }
  catch (e) { toast('⚠️ ' + e.message); }
}
async function setChannel(ch) {
  await liveSet({ capture_channel: ch });
  $$('#adminBody [data-ch]').forEach(b => b.classList.toggle('on', b.dataset.ch === ch));
  if ($('#snd_ch')) $('#snd_ch').value = ch;
  toast(`🎙️ Aufnahme-Kanal: ${({ mix: 'Mono-Mix', left: 'links', right: 'rechts' })[ch]}`);
}

function deskClick(e) {
  const b = e.target.closest('button'); if (!b || !b.closest('.desk')) return;
  if (b.dataset.hw) { const on = b.classList.contains('on'), want = b.dataset.inv ? on : !on; hwSet(b.dataset.card, b.dataset.id, { [b.dataset.hw]: want }); return; }
  if (b.dataset.dmute) { const on = !b.classList.contains('on'); b.classList.toggle('on', on); liveSet({ [b.dataset.dmute]: on });
    toast(on ? `🔇 ${b.dataset.dmute === 'rx_mute' ? 'Funk → FRN' : 'FRN → Funk'} stumm` : '🔊 wieder laut'); return; }
  if (b.dataset.zero) { const r = $(`#adminBody .fd-in[data-dig="${b.dataset.zero}"]`); if (r) { r.value = 0; r.dispatchEvent(new Event('input')); } return; }
  if (b.dataset.ch) { setChannel(b.dataset.ch); return; }
  if (b.dataset.chdet) channelDetect();
}

/* ---------- VU-Meter: Daten über /ws/sound (Rückfall: Abfrage alle 120 ms), Zeichnen mit requestAnimationFrame ---------- */
function startLevel() {
  clearInterval(SND.timer); SND.timer = null;
  if (SND.ws) { try { SND.ws.onclose = null; SND.ws.close(); } catch { /* */ } SND.ws = null; }
  let ws;
  try { ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/sound'); } catch { pollLevel(); return; }
  SND.ws = ws;
  ws.onopen = () => { clearInterval(SND.timer); SND.timer = null; };
  ws.onmessage = e => { try { onVu(JSON.parse(e.data)); } catch { /* */ } };
  ws.onclose = () => { if (SND.ws !== ws) return; SND.ws = null; if (!$('#desk')) return; pollLevel(); setTimeout(() => { if ($('#desk') && !SND.ws) startLevel(); }, 5000); };
  if (!SND.raf) SND.raf = requestAnimationFrame(vuFrame);
}
function pollLevel() {
  if (SND.timer) return;
  SND.timer = setInterval(async () => {
    if (!$('#desk')) { clearInterval(SND.timer); SND.timer = null; return; }
    if (SND.busy || document.hidden) return; SND.busy = true;
    try { const l = await api('/api/admin/sound/level'), c = SND.data?.config || {};
      onVu({ t: 'vu', i: l.in, ip: l.peak, l: l.lr?.[0] ?? l.in, r: l.lr?.[1] ?? l.in, o: l.out, run: l.running, frn: c.rx_mute ? -90 : Math.min(0, l.in + Number(c.rx_gain_db || 0)),
        tx: -90, spec: l.spec, hz: l.hz, cos: l.cos, cos_raw: l.cos_raw, ptt: l.ptt, clips: l.clips, channel: l.channel, cards_rev: l.cards_rev, uses_vox: l.uses_vox, error: l.error });
    } catch { /* nächster Versuch */ } finally { SND.busy = false; }
  }, 120);
  if (!SND.raf) SND.raf = requestAnimationFrame(vuFrame);
}

function onVu(m) {
  if (m.t !== 'vu') return;
  const set = (k, v, pk) => { SVU.tgt[k] = v ?? -90; SVU.pkIn[k] = pk ?? v ?? -90; };
  const crest = Math.max(0, (m.ip ?? -90) - (m.i ?? -90));             // Spitze über RMS – gilt für L und R gleich
  set('l', m.l, (m.l ?? -90) + crest); set('r', m.r, (m.r ?? -90) + crest);
  set('in', m.i, m.ip); set('out', m.o); set('frn', m.frn); set('tx', m.tx);
  const now = performance.now();
  if ((m.ip ?? -90) > -0.5) SVU.clipT.in = now;
  if ((m.o ?? -90) > -1) SVU.clipT.out = now;
  SND.last = m;
  if ((m.ip ?? -90) >= SND.peakHold || now - SND.peakAt > 1500) { SND.peakHold = m.ip ?? -90; SND.peakAt = now; }
  const iv = $('#sndInV'), ov = $('#sndOutV');
  if (iv) iv.innerHTML = m.run === false ? 'aus' : `${fmtDb(m.i).replace(' dB', '')} <small>Spitze ${fmtDb(SND.peakHold).replace(' dB', '')}</small>`;
  if (ov) ov.textContent = (m.o ?? -90) > -89 ? fmtDb(m.o).replace(' dB', ' dBFS') : 'Ruhe';
  if (m.spec) {
    drawSpec(m.spec, m.hz);
    const leds = $('#sndLeds');
    if (leds) leds.innerHTML = `<span class="led ${m.cos ? 'on m' : m.cos_raw ? 'on a' : ''}"><i></i>SQL${m.uses_vox ? ' (VOX)' : ''}</span><span class="led ${m.ptt ? 'on r' : ''}"><i></i>PTT</span>
      <span class="led ${m.run ? 'on g' : 'on r'}"><i></i>KARTE</span><span class="led ${m.clips ? 'on a' : ''}"><i></i>CLIP ${m.clips || 0}×</span>
      ${m.error ? `<span class="dim">${esc(m.error)}</span>` : ''}`;
    if (m.channel) $$('#adminBody [data-ch]').forEach(b => b.classList.toggle('on', b.dataset.ch === m.channel));
    ['rx_mute', 'tx_mute'].forEach(k => { if (m[k] != null) { const b = $(`#adminBody [data-dmute="${k}"]`); if (b) b.classList.toggle('on', m[k]); } });
    if (m.cards_rev != null && SND.rev != null && m.cards_rev !== SND.rev) { SND.rev = m.cards_rev; toast('🔌 Soundkarte ein- oder ausgesteckt – Liste neu'); renderSound(); }
  }
}

function vuFrame(t) {
  const cvs = document.querySelectorAll('#adminBody canvas.vu');
  if (!cvs.length || !$('#desk')) { SND.raf = null; if (SND.ws) { SND.ws.onclose = null; try { SND.ws.close(); } catch { /* */ } SND.ws = null; } clearInterval(SND.timer); SND.timer = null; return; }
  SND.raf = requestAnimationFrame(vuFrame);
  const dt = Math.min(0.1, (t - (SND.lastT || t)) / 1000); SND.lastT = t;
  for (const k of Object.keys(SVU.tgt)) {                                // Ballistik: schnell hoch, 24 dB/s runter, Spitze hält 1,5 s
    const tgt = Math.max(-90, SVU.tgt[k]); let cur = SVU.cur[k] ?? -90;
    cur = tgt > cur ? cur + (tgt - cur) * Math.min(1, dt * 40) : Math.max(tgt, cur - 24 * dt);
    SVU.cur[k] = cur;
    const p = Math.max(SVU.pkIn[k] ?? tgt, cur); let pk = SVU.pk[k] ?? -90;
    if (p >= pk) { pk = p; SVU.pkT[k] = t; } else if (t - (SVU.pkT[k] || 0) > 1500) pk = Math.max(cur, pk - 18 * dt);
    SVU.pk[k] = pk;
  }
  cvs.forEach(cv => drawVu(cv, SVU.cur[cv.dataset.vu] ?? -90, SVU.pk[cv.dataset.vu] ?? -90, cv.dataset.vox ? SND.voxDb : null));
  $$('#adminBody .clip-led').forEach(l => l.classList.toggle('on', t - (SVU.clipT[l.dataset.clip] || -1e9) < 2000));
}

function drawVu(cv, v, pk, vox) {
  const dpr = window.devicePixelRatio || 1, W = Math.round(cv.clientWidth * dpr), H = Math.round(cv.clientHeight * dpr);
  if (!W || !H) return;
  if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
  const key = `${v.toFixed(1)}|${pk.toFixed(1)}|${vox}`; if (cv._k === key) return; cv._k = key;
  const g = cv.getContext('2d'), seg = Math.max(3, Math.round(4 * dpr)), gap = Math.max(1, Math.round(dpr)), n = Math.floor(H / (seg + gap));
  g.clearRect(0, 0, W, H);
  const pkSeg = Math.floor((1 - vuY(pk)) * n - 0.001);
  for (let i = 0; i < n; i++) {
    const db = VU_LO + (i + 0.5) / n * (VU_HI - VU_LO), y = H - (i + 1) * (seg + gap) + gap;
    const col = db > -6 ? '255,69,58' : db > -18 ? '255,214,10' : '48,209,88';
    g.fillStyle = db <= v ? `rgb(${col})` : i === pkSeg && pk > VU_LO ? `rgba(${col},.95)` : `rgba(${col},.11)`;
    g.fillRect(0, y, W, seg);
  }
  if (vox != null) { const y = vuY(vox) * H; g.fillStyle = '#ff2dd1'; g.fillRect(0, y - dpr, W, 2 * dpr); }
}

/* ---------- Einpegeln ---------- */
async function calibrate() {
  const out = $('#sndCalOut'), btn = $('#sndCal'), tgt = Number($('#sndTgt').value || -20);
  btn.disabled = true;
  try {
    if (tgt !== Number(S.cfg.radio.level_target_dbfs)) await saveSound({ level_target_dbfs: tgt });
    $('#sndTgtV').textContent = tgt + ' dBFS';
    let left = 6; out.innerHTML = `<div class="live-if">⏺ Messe … bitte sprechen <b id="calLeft">${left} s</b></div>`;
    const t = setInterval(() => { left -= 1; const e = $('#calLeft'); if (e) e.textContent = Math.max(0, left) + ' s'; }, 1000);
    let r; try { r = await api('/api/admin/sound/calibrate', { method: 'POST', body: { seconds: 6 } }); } finally { clearInterval(t); }
    if (!r.ok) { out.innerHTML = `<div class="banner warn">⚠️ <span class="grow">${esc(r.message)}</span></div>`; return; }
    const col = r.verdict === 'passt' ? 'ok' : r.verdict === 'übersteuert' ? 'off' : 'warn', s = r.suggest;
    out.innerHTML = `<div class="snd-cal"><div><span class="badge ${col}">${({ 'passt': '✅ passt', 'zu leise': '🔉 zu leise', 'zu laut': '🔊 zu laut', 'übersteuert': '🟥 übersteuert' })[r.verdict] || esc(r.verdict)}</span></div>
      <div>Sprache <b>${fmtDb(r.rms).replace(' dB', ' dBFS')}</b></div><div>Spitze <b>${fmtDb(r.peak).replace(' dB', ' dBFS')}</b></div>
      <div>Ziel <b>${r.target} dBFS</b></div><div>${r.clips ? `<span class="badge off">übersteuert ${r.clips}×</span>` : '<span class="dim">keine Übersteuerung</span>'}</div></div>
      ${s ? `<div class="banner">💡 <span class="grow">${s.id ? `Vorschlag: <b>${esc(s.name)}</b> ${s.key === 'cvol' ? '(Aufnahme)' : ''} von <b>${s.from} %</b> auf <b>${s.to} %</b> (${fmtDb(s.db)})` : ''}
        ${s.rx_gain_db != null ? `${s.id ? ' und' : 'Vorschlag:'} digital <b>Pegel Funk → FRN ${fmtDb(s.rx_gain_db)}</b>` : ''}</span>
        <button class="btn" id="calApply">✔ Übernehmen</button></div>` : ''}`;
    if (s && $('#calApply')) $('#calApply').onclick = async () => {
      try {
        if (s.id) await api('/api/admin/sound/mixer', { method: 'POST', body: { card: s.card, id: s.id, [s.key]: s.to } });
        if (s.rx_gain_db != null) { await saveSound({ rx_gain_db: s.rx_gain_db }); SND.data.config.rx_gain_db = s.rx_gain_db; }
        toast('✔ Übernommen – zur Kontrolle nochmal messen'); SND.mx = {}; loadMixer();
      } catch (e) { toast('⚠️ ' + e.message); }
    };
  } catch (e) { out.innerHTML = `<div class="banner warn">⚠️ <span class="grow">${esc(e.message)}</span></div>`; } finally { btn.disabled = false; }
}

/* ---------- Aufnahme-Test ---------- */
async function recordTest() {
  const btn = $('#sndRec'); btn.disabled = true; const old = btn.textContent; btn.textContent = '⏺ nimmt auf …';
  try {
    SND.ctx = SND.ctx || new (window.AudioContext || window.webkitAudioContext)();
    if (SND.ctx.state === 'suspended') await SND.ctx.resume();
    const r = await fetch('/api/admin/sound/record', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, body: JSON.stringify({ seconds: 5 }) });
    if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch { /* */ } throw new Error(m); }
    SND.rec = await SND.ctx.decodeAudioData(await r.arrayBuffer());
    drawWave(SND.rec); playRec(); $('#sndPlay').disabled = false;
  } catch (e) { toast('⚠️ ' + e.message); } finally { btn.disabled = false; btn.textContent = old; }
}
function playRec() {
  if (!SND.rec || !SND.ctx) return;
  const src = SND.ctx.createBufferSource(); src.buffer = SND.rec; src.connect(SND.ctx.destination); src.start();
}
function drawWave(buf) {
  const cv = $('#sndWave'); if (!cv) return;
  const g = cv.getContext('2d'), d = buf.getChannelData(0), w = cv.width, h = cv.height, n = Math.ceil(d.length / w);
  const css = getComputedStyle(document.documentElement);
  g.clearRect(0, 0, w, h);
  g.fillStyle = 'rgba(255,255,255,.06)'; g.fillRect(0, h / 2, w, 1);
  for (let x = 0; x < w; x++) {
    let mx = 0; for (let i = x * n; i < Math.min(d.length, (x + 1) * n); i++) mx = Math.max(mx, Math.abs(d[i]));
    g.fillStyle = mx > 0.97 ? (css.getPropertyValue('--red') || '#ff453a') : mx > 0.5 ? (css.getPropertyValue('--amber') || '#ffd60a') : (css.getPropertyValue('--accent') || '#5ac8fa');
    const y = Math.max(1, mx * h / 2); g.fillRect(x, h / 2 - y, 1, y * 2);
  }
}

/* ---------- Testton ---------- */
async function testTone(ptt) {
  if (ptt && !await ensureAntenna()) return;
  const body = { hz: $('#sndToneHz').value, db: $('#sndLv').value, seconds: $('#sndSec').value, ptt, antenna: ptt ? true : undefined };
  try { const r = await api('/api/admin/sound/tone', { method: 'POST', body }); toast(ptt ? `📡 Sendet ${r.seconds} s Testton …` : `🔈 Testton ${r.seconds} s (ohne PTT)`); } catch (e) { toast('⚠️ ' + e.message); }
}
