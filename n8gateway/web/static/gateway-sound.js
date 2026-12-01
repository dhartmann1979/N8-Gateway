/* 🔊 N8 Gateway – Audio-Einstellungen im Webinterface (Admin → Betrieb → 🔊 Audio)
 *
 * Soundkarte wählen, Mischpult der Karte (ALSA) Regler für Regler, Pegel live mit Spitze und Übersteuerung, Einpegeln
 * mit Vorschlag, Aufnahme-Test (anhören im Browser), Testton mit/ohne PTT, digitale Pegel und VOX.
 * Braucht gateway.js (api, $, esc, toast, S, ensureAntenna, antennaPanel). Backend: n8gateway/web/sound_api.py
 */
'use strict';
const SND = { data: null, mixer: {}, card: null, timer: null, busy: false, peakHold: -90, peakAt: 0 };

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
      <div class="field"><label for="snd_ch">Aufnahme-Kanal</label><div class="snd-chpick"><select id="snd_ch">${[['mix', 'Mono-Mix (beide Kanäle)'], ['left', 'Links'], ['right', 'Rechts']]
        .map(([v, l]) => `<option value="${v}" ${c.capture_channel === v ? 'selected' : ''}>${l}</option>`).join('')}</select><button class="btn secondary" type="button" id="sndChDet">🔍 Kanal erkennen</button></div>
        <small id="sndChNote">Am Orange-Pi-Codec hängt das Funkgerät oft nur an einem Kanal – Mono-Mix kostet dann 6 dB. Wirkt sofort.</small></div>
      <div class="field">${sw('snd_setmix', c.set_mixer, 'Mischpult beim Start setzen')}<small>Setzt die gespeicherten Regler (unten) bei jedem Start – sonst bleibt die Karte, wie sie ist.</small></div>
    </div>
    <div class="form-actions"><button class="btn secondary" id="sndRescan">🔄 Geräte neu suchen</button><button class="btn secondary" id="sndAuto">🔍 Automatisch wählen</button><button class="btn" id="sndSaveCard">💾 Soundkarte übernehmen</button></div>

    <h2 class="section-header">📊 Pegel live</h2>
    <div class="snd-meters card">
      <div class="snd-meter"><span class="snd-ml">🎙️ Vom Funkgerät</span><span class="snd-bar" id="sndInBar"><i></i><s></s><em id="sndVoxMark" ${d.uses_vox ? '' : 'hidden'}></em></span><b id="sndInV">–</b></div>
      <div class="snd-meter"><span class="snd-ml">🔈 Zum Funkgerät</span><span class="snd-bar" id="sndOutBar"><i></i></span><b id="sndOutV">–</b></div>
      <div class="snd-scale"><span>−60</span><span>−48</span><span>−36</span><span>−24</span><span>−18</span><span>−12</span><span>−6</span><span>0 dBFS</span></div>
      <div class="snd-lr"><span>Kanal <b id="sndChLbl"></b></span><span class="snd-lrbar" id="sndL"><i></i><small>L</small></span><span class="snd-lrbar" id="sndR"><i></i><small>R</small></span></div>
      <div class="led-row" id="sndLeds"></div>
      <div class="snd-quick" id="sndQuick"></div>
    </div>
    <div class="snd-spec card">
      <div class="snd-spec-h"><b>🎛️ Spektrum vom Funkgerät</b><span class="dim">0 – 4 kHz · 64 Bänder · Spitzen halten 1 s</span><span class="grow"></span><span id="sndHz" class="snd-hz">–</span></div>
      <canvas id="sndSpec" width="1100" height="200"></canvas>
      <canvas id="sndFall" width="1100" height="90"></canvas>
      <div class="snd-spec-k"><span><i class="k-ctcss"></i>CTCSS/Brummen &lt; 300 Hz – sollte nach dem Filter leise sein</span><span><i class="k-voice"></i>Sprache 300 – 3000 Hz</span><span>Testton → Spitzenfrequenz oben rechts</span></div>
    </div>

    <h2 class="section-header">🎚️ Mischpult <span class="grow"></span><span id="sndMixTitle" class="dim" style="text-transform:none;letter-spacing:0"></span></h2>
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
          <label>Ton <input type="number" id="sndHz" min="100" max="3400" step="50" value="1000"> Hz</label>
          <label>Pegel <input type="number" id="sndLv" min="-40" max="-3" step="1" value="-14"> dBFS</label>
          <label>Dauer <input type="number" id="sndSec" min="0.5" max="10" step="0.5" value="3"> s</label></div>
        ${antennaPanel()}
        <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap"><button class="btn secondary" id="sndTone">🔈 Testton ohne PTT</button><button class="btn danger" id="sndTonePtt">📡 Testton mit PTT</button></div></div>
    </div>

    <h2 class="section-header">🎚️ Digitale Pegel &amp; 🎙️ VOX</h2>
    ${d.cos_mode !== 'none' ? `<div class="banner">ℹ️ <span class="grow">Squelch kommt über <b>${esc(d.cos_mode)}</b> – VOX ist damit wirkungslos. Für VOX unter 📻 Funkgerät &amp; Interface „Squelch: keine“ wählen.</span></div>` : ''}
    <div class="form">
      ${range('snd_rxg', 'Pegel Funk → FRN', c.rx_gain_db, -20, 20, 0.5, 'dB', 'Digital, nach dem Mischpult. Erst die Karte einpegeln, dann hier fein nachstellen.')}
      ${range('snd_txg', 'Pegel FRN → Funk', c.tx_gain_db, -20, 20, 0.5, 'dB', 'Digital, vor der Soundkarte. Zu viel übersteuert den Modulator des Funkgeräts.')}
      <div class="field">${sw('snd_vox', c.vox, 'VOX einschalten (Standard: aus)')}<small>Öffnet nach FRN, sobald der Ton vom Funkgerät lauter als die Schwelle ist – nur ohne Squelch-Leitung.</small></div>
      ${range('snd_voxdb', 'VOX-Schwelle', c.vox_db, -60, -10, 1, 'dBFS', 'Die weiße Marke in „Vom Funkgerät“ zeigt die Schwelle.')}
      <div class="field"><label for="snd_voxa">VOX-Ansprechzeit (ms)</label><input type="number" id="snd_voxa" min="0" max="2000" value="${esc(c.vox_attack_ms)}"></div>
      <div class="field"><label for="snd_voxh">VOX-Haltezeit (ms)</label><input type="number" id="snd_voxh" min="0" max="10000" value="${esc(c.vox_hang_ms)}"></div>
    </div>
    <div class="form-actions"><button class="btn" id="sndSaveLv">💾 Pegel &amp; VOX speichern</button></div>
    <p class="intro">AGC, Limiter und Klangfilter: <a href="#" id="sndToAgc">🎚️ Klang &amp; AGC</a>.</p>`;

  // Soundkarte
  $$('.snd-card').forEach(b => b.onclick = () => { SND.card = b.dataset.card; $$('.snd-card').forEach(x => x.classList.toggle('active', x === b)); loadMixer(); });
  $('#sndRescan').onclick = () => renderSound();
  $('#sndAuto').onclick = () => autoDetect(true);
  if ($('#sndDetApply')) $('#sndDetApply').onclick = () => autoDetect(true);
  $('#snd_ch').onchange = () => saveSound({ capture_channel: $('#snd_ch').value });
  $('#sndChDet').onclick = channelDetect;
  $('#sndSaveCard').onclick = () => saveSound({ audio_in: $('#snd_in').value, audio_out: $('#snd_out').value, audio_buffer_ms: $('#snd_buf').value, set_mixer: $('#snd_setmix').checked });
  ['#snd_in', '#snd_out'].forEach(q => $(q).addEventListener('change', e => { const k = cardOf(e.target.value); if (k && cards.some(x => x.card === k)) { SND.card = k;
    $$('.snd-card').forEach(x => x.classList.toggle('active', x.dataset.card === k)); loadMixer(); } }));
  // Pegel & VOX
  $$('#adminBody input[type=range]').forEach(r => r.addEventListener('input', () => { $('#' + r.id + 'V').textContent = `${r.value} ${r.dataset.unit}`; if (r.id === 'snd_voxdb') voxMark(); }));
  $('#snd_vox').onchange = voxMark;
  $('#sndSaveLv').onclick = () => saveSound({ rx_gain_db: $('#snd_rxg').value, tx_gain_db: $('#snd_txg').value, vox: $('#snd_vox').checked, vox_db: $('#snd_voxdb').value,
    vox_attack_ms: $('#snd_voxa').value, vox_hang_ms: $('#snd_voxh').value });
  $('#sndToAgc').onclick = (e) => { e.preventDefault(); S.adminSec = 'audio'; loadAdmin(); };
  // Einpegeln, Tests
  $('#sndCal').onclick = calibrate;
  $('#sndRec').onclick = recordTest; $('#sndPlay').onclick = () => playRec();
  $('#sndTone').onclick = () => testTone(false); $('#sndTonePtt').onclick = () => testTone(true);
  voxMark();
  loadMixer();
  loadQuick();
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
    if (r.ok) { $('#snd_ch').value = r.channel; S.cfg.radio.capture_channel = r.channel; }
  } catch (e) { note.textContent = '⚠️ ' + e.message; } finally { b.disabled = false; b.textContent = old; }
}

/* ---------- Schnellregler: Aufnahme- und Wiedergabe-Lautstärke der Karte in Betrieb ---------- */
async function loadQuick() {
  const el = $('#sndQuick'); if (!el) return;
  const c = S.cfg.radio, card = id => (String(id || '').match(/CARD=([^,]+)/) || [])[1] || '';
  const rows = [];
  for (const [dir, dev] of [['cap', c.audio_in], ['pb', c.audio_out]]) {
    const k = card(dev); if (!k) continue;
    let m; try { m = await api('/api/admin/sound/mixer?card=' + encodeURIComponent(k)); } catch { continue; }
    const id = dir === 'cap' ? m.capture_main : m.playback_main, ctl = (m.controls || []).find(x => x.id === id); if (!ctl) continue;
    const key = dir === 'cap' ? (ctl.cvol ? 'cvol' : 'pvol') : 'pvol', v = ctl[key];
    rows.push(`<div class="snd-q"><span>${dir === 'cap' ? '🎙️ Aufnahme-Lautstärke' : '🔈 Wiedergabe-Lautstärke'} <small class="dim">${esc(k)} · ${esc(ctl.name)}</small></span>
      <input type="range" min="0" max="100" step="${Math.max(1, Math.round(100 / Math.max(1, v.max - v.min)))}" value="${v.pct}" data-card="${esc(k)}" data-id="${esc(ctl.id)}" data-key="${key}">
      <output>${v.pct} %</output><small class="dim" data-db>${v.db != null ? fmtDb(v.db) : ''}</small></div>`);
  }
  if ($('#sndQuick') !== el) return;
  el.innerHTML = rows.join('') || '<small class="dim">Schnellregler erscheinen, sobald eine Soundkarte (nicht „default“) gewählt ist.</small>';
  el.querySelectorAll('input[type=range]').forEach(r => {
    r.oninput = () => { r.nextElementSibling.textContent = r.value + ' %'; clearTimeout(r._t); r._t = setTimeout(() => quickSet(r), 120); };
    r.onchange = () => quickSet(r);
  });
}
async function quickSet(r) {
  try { const x = await api('/api/admin/sound/mixer', { method: 'POST', body: { card: r.dataset.card, id: r.dataset.id, [r.dataset.key]: Number(r.value) } });
    const v = x.control?.[r.dataset.key]; const db = r.parentElement.querySelector('[data-db]'); if (v && db) db.textContent = v.db != null ? fmtDb(v.db) : '';
    if (r.dataset.card === SND.card && !r._reload) { r._reload = setTimeout(() => { r._reload = null; loadMixer(); }, 900); }
  } catch (e) { toast('⚠️ ' + e.message); }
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
  $('#sndHz').innerHTML = hz ? `Spitze bei <b>${Math.round(hz).toLocaleString('de-DE')} Hz</b>` : '–';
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
  const m = $('#sndVoxMark'); if (!m) return;
  const on = $('#snd_vox')?.checked && SND.data?.cos_mode === 'none';
  m.hidden = !on; m.style.left = dbPct(Number($('#snd_voxdb')?.value || -38)) + '%';
}

/* ---------- Mischpult ---------- */
async function loadMixer() {
  const el = $('#sndMixer'); if (!el) return;
  if (!SND.card) { el.innerHTML = '<div class="empty">Keine Soundkarte gewählt.</div>'; return; }
  let m;
  try { m = await api('/api/admin/sound/mixer?card=' + encodeURIComponent(SND.card)); } catch (e) { el.innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  if ($('#sndMixer') !== el) return;
  SND.mixer = m;
  $('#sndMixTitle').textContent = `${m.icon || ''} ${m.card} · ${m.title || ''}`;
  if (m.error) { el.innerHTML = `<div class="banner warn">⚠️ <span class="grow">${esc(m.error)}</span></div>`; return; }
  const main = m.controls.filter(c => c.main), rest = m.controls.filter(c => !c.main);
  el.innerHTML = `${m.hint ? `<p class="intro">${esc(m.hint)}</p>` : ''}
    ${(m.warnings || []).map(w => `<div class="banner warn">⚠️ <span class="grow">${esc(w)}</span></div>`).join('')}
    <div class="form-actions" style="justify-content:flex-start;flex-wrap:wrap">
      ${m.recommended?.length ? `<button class="btn" id="mxRec">⭐ Empfohlene Einstellung für ${esc(m.title)}</button>` : ''}
      <button class="btn secondary" id="mxSave" title="Alle Regler so speichern, wie sie gerade stehen – auch was am Gerät mit alsamixer gestellt wurde">💾 Alle Regler speichern</button>
      ${m.saved ? `<button class="btn secondary" id="mxForget">↺ Gespeichertes verwerfen (${m.saved})</button>` : ''}
      <button class="btn secondary" id="mxReload">🔄 Neu lesen</button></div>
    <div class="mx-grid">${(main.length ? main : rest).map(mxCtl).join('')}</div>
    ${main.length && rest.length ? `<details class="mx-more"><summary>Alle Regler der Karte (${rest.length} weitere)</summary><div class="mx-grid">${rest.map(mxCtl).join('')}</div></details>` : ''}`;
  if ($('#mxRec')) $('#mxRec').onclick = async () => {
    try { const r = await api('/api/admin/sound/mixer/recommended', { method: 'POST', body: { card: SND.card } });
      toast('⭐ ' + (r.done.length ? r.done.slice(0, 4).join(' · ') + (r.done.length > 4 ? ' …' : '') : 'Nichts zu tun')); loadMixer(); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#mxSave').onclick = async () => { try { const r = await api('/api/admin/sound/mixer/save', { method: 'POST', body: { card: SND.card } }); toast(`💾 ${r.saved} Regler gespeichert`); loadMixer(); } catch (e) { toast('⚠️ ' + e.message); } };
  if ($('#mxForget')) $('#mxForget').onclick = async () => {
    if (!confirm('Gespeicherte Regler dieser Karte verwerfen? Beim Start werden dann nur noch die einfachen Pegel (Aufnahme/Wiedergabe in %) gesetzt.')) return;
    try { await api('/api/admin/sound/mixer/forget', { method: 'POST', body: { card: SND.card } }); toast('↺ Verworfen'); loadMixer(); } catch (e) { toast('⚠️ ' + e.message); }
  };
  $('#mxReload').onclick = loadMixer;
  $$('#sndMixer [data-mx]').forEach(inp => {
    inp.dataset.bound = 1;
    if (inp.type === 'range') inp.addEventListener('input', () => { const o = inp.parentElement.querySelector('output'); if (o) o.textContent = inp.value + ' %'; });
    inp.addEventListener('change', () => mxSet(inp));
  });
}

function mxCtl(c) {
  const id = esc(c.id), vol = (key, label) => { const v = c[key]; if (!v) return '';
    return `<div class="mx-vol"><span>${label}</span><input type="range" min="0" max="100" step="${Math.max(1, Math.round(100 / Math.max(1, v.max - v.min)))}" value="${v.pct}" data-mx="${key}" data-id="${id}">
      <output>${v.pct} %</output><small>${v.db != null ? fmtDb(v.db) : `${v.value}/${v.max}`}</small></div>`; };
  const swi = (key, label) => c[key] == null ? '' : `<label class="switch mx-sw"><input type="checkbox" data-mx="${key}" data-id="${id}" ${c[key] ? 'checked' : ''}><span></span>${label}</label>`;
  const en = c.enum ? `<div class="mx-vol"><span>Auswahl</span><select data-mx="enum" data-id="${id}">${c.enum.items.map(i => `<option ${i === c.enum.value ? 'selected' : ''}>${esc(i)}</option>`).join('')}</select></div>` : '';
  const pLabel = c.cvol || c.cswitch != null ? '🔈 Mithören / Wiedergabe' : '🔈 Wiedergabe';
  return `<div class="mx-ctl ${c.main ? 'main' : ''}"><div class="mx-h"><b>${esc(c.name)}</b>${c.index ? ` <span class="dim">#${c.index}</span>` : ''}${c.saved ? ' <span class="badge" title="wird beim Start gesetzt">💾</span>' : ''}</div>
    ${vol('cvol', '🎙️ Aufnahme')}${vol('pvol', c.pvol?.generic ? '🎚️ Verstärkung' : pLabel)}${en}
    <div class="mx-sws">${swi('cswitch', '🎙️ nimmt auf')}${swi('pswitch', c.pvol || c.cvol ? '🔈 an' : 'an')}</div></div>`;
}

async function mxSet(inp) {
  const key = inp.dataset.mx, val = inp.type === 'checkbox' ? inp.checked : inp.type === 'range' ? Number(inp.value) : inp.value;
  try {
    const r = await api('/api/admin/sound/mixer', { method: 'POST', body: { card: SND.card, id: inp.dataset.id, [key]: val } });
    const box = inp.closest('.mx-ctl'), c = r.control;
    if (box && c) { const fresh = document.createElement('div'); fresh.innerHTML = mxCtl({ ...c, main: box.classList.contains('main'), saved: true });
      box.replaceWith(fresh.firstElementChild); $$('#sndMixer [data-mx]').forEach(i => { if (!i.dataset.bound) { i.dataset.bound = 1;
        if (i.type === 'range') i.addEventListener('input', () => { const o = i.parentElement.querySelector('output'); if (o) o.textContent = i.value + ' %'; });
        i.addEventListener('change', () => mxSet(i)); } }); }
    clearTimeout(SND.warnT); SND.warnT = setTimeout(refreshWarnings, 400);
  } catch (e) { toast('⚠️ ' + e.message); loadMixer(); }
}
async function refreshWarnings() {   // Warnungen neu, ohne die Regler unter der Maus neu aufzubauen
  try { const m = await api('/api/admin/sound/mixer?card=' + encodeURIComponent(SND.card)); const el = $('#sndMixer'); if (!el) return;
    el.querySelectorAll(':scope > .banner.warn').forEach(b => b.remove());
    const first = el.querySelector('.form-actions');
    (m.warnings || []).forEach(w => { const b = document.createElement('div'); b.className = 'banner warn'; b.innerHTML = `⚠️ <span class="grow">${esc(w)}</span>`; el.insertBefore(b, first); });
  } catch { /* egal */ }
}

/* ---------- Pegel live ---------- */
function startLevel() {
  clearInterval(SND.timer);
  SND.timer = setInterval(async () => {
    if (!$('#sndInBar') || document.hidden) { if (!$('#sndInBar')) clearInterval(SND.timer); return; }
    if (SND.busy) return; SND.busy = true;
    try { const l = await api('/api/admin/sound/level'); showLevel(l); drawSpec(l.spec, l.hz);
      if (l.cards_rev != null && SND.rev != null && l.cards_rev !== SND.rev) { SND.rev = l.cards_rev; toast('🔌 Soundkarte ein- oder ausgesteckt – Liste neu'); renderSound(); }
    } catch { /* nächster Versuch */ } finally { SND.busy = false; }
  }, 120);
}
function showLevel(l) {
  const ib = $('#sndInBar'), ob = $('#sndOutBar'); if (!ib) return;
  const now = performance.now();
  if ((l.peak ?? -90) >= SND.peakHold || now - SND.peakAt > 1500) { SND.peakHold = l.peak ?? -90; SND.peakAt = now; }
  ib.querySelector('i').style.clipPath = `inset(0 ${100 - dbPct(l.in)}% 0 0)`;
  ib.querySelector('s').style.left = dbPct(SND.peakHold) + '%';
  ib.classList.toggle('clip', SND.peakHold > -0.5);
  ob.querySelector('i').style.clipPath = `inset(0 ${100 - dbPct(l.out)}% 0 0)`;
  if (l.lr) { [['#sndL', 0], ['#sndR', 1]].forEach(([q, i]) => { const e = $(q); if (e) { e.querySelector('i').style.width = dbPct(l.lr[i]) + '%';
      e.classList.toggle('used', l.channel === 'mix' || (l.channel === 'left') === (i === 0)); } });
    $('#sndChLbl').textContent = ({ mix: 'Mono-Mix', left: 'links', right: 'rechts' })[l.channel] || l.channel; }
  $('#sndInV').innerHTML = l.running === false ? 'aus' : `${fmtDb(l.in).replace(' dB', '')} <small>Spitze ${fmtDb(SND.peakHold).replace(' dB', '')}</small>`;
  $('#sndOutV').textContent = l.out > -89 ? fmtDb(l.out).replace(' dB', ' dBFS') : 'Ruhe';
  $('#sndLeds').innerHTML = `<span class="led ${l.cos ? 'on m' : l.cos_raw ? 'on a' : ''}"><i></i>SQL${l.uses_vox ? ' (VOX)' : ''}</span><span class="led ${l.ptt ? 'on r' : ''}"><i></i>PTT</span>
    <span class="led ${l.running ? 'on g' : 'on r'}"><i></i>SOUNDKARTE</span><span class="led ${l.clips ? 'on a' : ''}"><i></i>ÜBERSTEUERT ${l.clips || 0}×</span>
    ${l.error ? `<span class="dim">${esc(l.error)}</span>` : ''}`;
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
        if (s.rx_gain_db != null) { await saveSound({ rx_gain_db: s.rx_gain_db }); const r2 = $('#snd_rxg'); if (r2) { r2.value = s.rx_gain_db; $('#snd_rxgV').textContent = s.rx_gain_db + ' dB'; } }
        toast('✔ Übernommen – zur Kontrolle nochmal messen'); loadMixer();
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
  const body = { hz: $('#sndHz').value, db: $('#sndLv').value, seconds: $('#sndSec').value, ptt, antenna: ptt ? true : undefined };
  try { const r = await api('/api/admin/sound/tone', { method: 'POST', body }); toast(ptt ? `📡 Sendet ${r.seconds} s Testton …` : `🔈 Testton ${r.seconds} s (ohne PTT)`); } catch (e) { toast('⚠️ ' + e.message); }
}
