/* N8 Gateway – 🗂️ CPS (Kanäle, Profile, Bandpläne, RepeaterMap) und die Umschaltung Freifunk ⇄ AFU im Admin-Menü.
   Nur was das Funkmodul kann: analoges FM, Leistung niedrig/hoch (SA868S per AT-Befehl, SA818 über den H/L-Pin). */
const CPS = { d: null, preview: null, filter: '' };
const CPS_SVC = { pmr446: '📻 PMR446', freenet: '📻 Freenet', afu: '🎓 AFU' };

function cpsSvcLabel(s) { return CPS_SVC[s] || s; }
function cpsTone(ch) {
  const t = (k) => ch[k + '_tone_type'] === 'ctcss' ? ch[k + '_tone'] + ' Hz' : ch[k + '_tone_type'] === 'dcs' ? 'DCS ' + ch[k + '_tone'] : '';
  const tx = t('tx'), rx = t('rx');
  return tx && rx && tx === rx ? tx + ' (TSQL)' : [tx && 'TX ' + tx, rx && 'RX ' + rx].filter(Boolean).join(' · ') || '–';
}
function cpsShift(ch) {
  const d = Number(ch.tx_freq) - Number(ch.rx_freq);
  return Math.abs(d) < 0.0001 ? 'Simplex' : (d > 0 ? '+' : '−') + Math.abs(d).toFixed(3).replace('.', ',') + ' MHz';
}
const mhz = (f) => String(f ?? '').replace('.', ',');

// ---------------------------------------------------------------- Umschaltung im Admin-Menü
async function opSwitch(op, after) {
  let body = { op };
  if (op === 'afu') {
    if (!confirm('🎓 Amateurfunk-Betrieb nur mit gültiger Zulassung und eigenem Rufzeichen.\n\nAuf AFU umschalten? Die Frequenz ist dann frei im Amateurfunkband, Leistung niedrig/hoch.')) return;
    body.confirm = true;
  }
  try {
    statusPopup('busy', op === 'afu' ? 'Schalte auf AFU …' : 'Schalte auf Freifunk …');
    const r = await api('/api/admin/sa818/op', { method: 'POST', body });
    if (S.cfg?.sa818) S.cfg.sa818.op = r.op;
    S.cfgLite = { ...(S.cfgLite || {}), band: S.cfgLite?.band ? S.cfgLite.band.replace(/ · (AFU|lizenzfrei)$/, r.op === 'afu' ? ' · AFU' : ' · lizenzfrei') : '' };
    statusPopup('ok', r.op === 'afu' ? '🎓 AFU eingeschaltet' : '🆓 Freifunk eingeschaltet',
      `${cpsSvcLabel(r.service)} · TX ${mhz(r.tx_freq)} MHz${r.op === 'free' ? ' · Kanal ' + r.channel + ' · Leistung niedrig' : ''}` +
      (r.applied ? ' · Funkseite startet neu, das Modul wird geprüft und neu geschrieben.' : ' · SA818-Steuerung ist aus – wirkt, sobald sie eingeschaltet ist.'));
    setTimeout(() => (after || loadAdmin)(), 900);
  } catch (e) { statusPopup('err', 'Umschalten fehlgeschlagen', e.message); }
}
// kleiner Schalter oben im Admin-Baummenü – immer sichtbar, auch auf dem Handy über dem eingeklappten Menü
function opSwitchMount(nav) {
  if (!nav || !S.cfg?.sa818) return;
  const c = S.cfg.sa818, afu = c.op === 'afu', svc = afu ? 'AFU' : (c.band === '2m' ? 'Freenet' : 'PMR446');
  nav.insertAdjacentHTML('afterbegin', `<div class="op-switch ${afu ? 'afu' : 'free'}" id="opSwitch">
    <div class="op-sw-h"><span>Funkbetrieb</span><b>${svc}</b></div>
    <div class="op-sw-btns"><button type="button" data-o="free" class="${!afu ? 'on' : ''}" title="Lizenzfrei: ${c.band === '2m' ? 'Freenet, höchstens 1 W ERP' : 'PMR446, höchstens 500 mW ERP'} – feste Kanäle">🆓 Freifunk</button>
      <button type="button" data-o="afu" class="${afu ? 'on' : ''}" title="Amateurfunk – nur mit Zulassung">🎓 AFU</button></div>
    ${c.enabled ? '' : '<small>SA818-Steuerung ist aus</small>'}</div>`);
  nav.querySelectorAll('#opSwitch button').forEach(b => b.onclick = () => { if (b.dataset.o !== (c.op || 'free')) opSwitch(b.dataset.o); });
}

// ---------------------------------------------------------------- 🗂️ CPS-Seite
function cpsPowerHtml(p) {
  const at = p.switch === 'at';
  return `<div class="cps-power">
    <div class="cps-power-h"><b>⚡ Sendeleistung</b><span class="dim">Grenze ${esc(SERVICES_TITLE(p.service))}: <b>${esc(p.limit)}</b>${p.limit_mw ? ' ERP' : ''} · ${esc(p.source)}</span></div>
    <div class="cps-levels">${p.levels.map(l => `<button type="button" class="cps-lvl ${l.active ? 'on' : ''} ${l.allowed ? '' : 'no'}" data-l="${l.id}" ${at && l.allowed ? '' : 'disabled'}>
        <b>${l.title === 'hoch' ? '🔺 Hoch' : '🔻 Niedrig'}</b><span>${esc(l.range)}</span><small>${esc(l.dbm)}</small>${l.allowed ? '' : `<em>⛔ ${esc(l.why)}</em>`}</button>`).join('')}</div>
    <small class="dim">${esc(p.how)} ${esc(p.fine_note)}</small>${p.warn ? `<div class="banner warn" style="margin:8px 0 0">⚠️ <span class="grow">${esc(p.warn)}</span></div>` : ''}</div>`;
}
const SERVICES_TITLE = (s) => CPS.d?.services?.[s]?.title || s;

function cpsPlanBar(d) {
  const band = d.current.band, [lo, hi] = d.afu_ranges[band];
  const plan = d.bandplans.find(p => p.name === (CPS.plan || '')) || d.bandplans[0];
  const segs = plan.segments.filter(s => s.to > lo && s.from < hi);
  const pos = (f) => Math.max(0, Math.min(100, (f - lo) / (hi - lo) * 100));
  const cur = Number(d.current.tx_freq), inBand = cur >= lo && cur <= hi;
  return `<div class="cps-plan">
    <div class="cps-plan-h"><b>🗺️ Bandplan ${band === '2m' ? '2 m' : '70 cm'}</b>
      <select id="cpsPlanSel">${d.bandplans.filter(p => p.segments.some(s => s.to > lo && s.from < hi)).map(p => `<option ${p.name === plan.name ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div>
    <div class="cps-bar">${segs.map(s => `<i class="${s.fm ? 'fm' : ''}" style="left:${pos(s.from).toFixed(2)}%;width:${(pos(s.to) - pos(s.from)).toFixed(2)}%" title="${esc(mhz(s.from))}–${esc(mhz(s.to))} MHz: ${esc(s.label)}"></i>`).join('')}
      ${inBand ? `<b class="cps-mark" style="left:${pos(cur).toFixed(2)}%"></b>` : ''}</div>
    <div class="cps-bar-scale"><span>${mhz(lo)}</span><span>${mhz((lo + hi) / 2)}</span><span>${mhz(hi)} MHz</span></div>
    <small>${d.segment ? `Aktuelle Sendefrequenz ${mhz(d.current.tx_freq)} MHz liegt in <b>${esc(d.segment.label)}</b>${d.segment.fm ? '' : ' – ⚠️ dort ist FM nicht vorgesehen'} <span class="dim">(${esc(d.segment.plan)})</span>`
      : `Aktuelle Sendefrequenz ${mhz(d.current.tx_freq)} MHz – kein Segment im Bandplan`}</small>
    <small class="dim">${esc(plan.source || '')}</small></div>`;
}

function cpsChanRows(d) {
  const f = CPS.filter.toLowerCase();
  const rows = d.channels.map((ch, i) => [ch, i]).filter(([ch]) => !f || [ch.name, ch.place, ch.locator, ch.rx_freq, ch.note].join(' ').toLowerCase().includes(f));
  if (!rows.length) return `<tr><td colspan="7"><div class="empty">${d.channels.length ? 'Kein Treffer' : 'Noch keine Kanäle – aktuelle Einstellung speichern oder eine Frequenzliste / RepeaterMap importieren.'}</div></td></tr>`;
  const cur = d.current;
  return rows.map(([ch, i]) => {
    const on = ch.service === cur.service && (ch.service === 'afu' ? ch.tx_freq === Number(cur.tx_freq).toFixed(4) && ch.rx_freq === Number(cur.rx_freq).toFixed(4) : Number(ch.channel) === Number(cur.channel));
    return `<tr class="${on ? 'on' : ''}"><td><b>${esc(ch.name)}</b>${ch.source ? `<br><small class="dim">${esc(ch.source)}</small>` : ''}</td>
      <td><span class="badge ${ch.service === 'afu' ? 'warn' : 'ok'}">${esc(cpsSvcLabel(ch.service))}${ch.service !== 'afu' ? ' K' + ch.channel : ''}</span></td>
      <td class="num">${mhz(ch.rx_freq)}</td><td>${ch.service === 'afu' ? cpsShift(ch) : 'Simplex'}</td><td>${esc(cpsTone(ch))}</td>
      <td>${esc([ch.place, ch.locator].filter(Boolean).join(' · ') || '–')}${ch.km != null ? `<br><small class="dim">${String(ch.km).replace('.', ',')} km</small>` : ''}</td>
      <td class="cps-act"><button class="btn sm" data-a="use" data-i="${i}" title="Ins Modul übernehmen">▶</button><button class="btn sm secondary" data-a="ren" data-i="${i}" title="Umbenennen">✏️</button><button class="btn sm secondary" data-a="del" data-i="${i}" title="Löschen">🗑️</button></td></tr>`;
  }).join('');
}

function cpsPreviewHtml(p) {
  if (!p) return '';
  if (p.what === 'channels') return `<div class="cps-prev"><b>📥 Vorschau: ${p.channels.length} von ${p.rows} Einträgen passen zum Modul</b> <span class="dim">(${p.kind === 'chirp' ? 'CHIRP-CSV' : p.kind.toUpperCase()})</span>
      ${p.channels.length ? `<div class="cps-prev-list">${p.channels.slice(0, 8).map(c => `<span>${esc(c.name)} · ${mhz(c.rx_freq)}${c.km != null ? ' · ' + String(c.km).replace('.', ',') + ' km' : ''}</span>`).join('')}${p.channels.length > 8 ? `<span>… und ${p.channels.length - 8} weitere</span>` : ''}</div>` : ''}
      ${p.skipped.length ? `<details><summary>${p.skipped.length} übersprungen</summary><ul>${p.skipped.slice(0, 40).map(s => `<li>${esc(s.name)}: ${esc(s.why)}</li>`).join('')}</ul></details>` : ''}
      <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="cpsImpAdd" ${p.channels.length ? '' : 'disabled'}>➕ Anhängen</button><button class="btn secondary" id="cpsImpRep" ${p.channels.length ? '' : 'disabled'}>♻️ Kanalspeicher ersetzen</button><button class="btn secondary" id="cpsImpX">Abbrechen</button></div></div>`;
  if (p.what === 'bandplan') return `<div class="cps-prev"><b>🗺️ Bandplan „${esc(p.bandplan.name)}“: ${p.bandplan.segments.length} Segmente</b>
      <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="cpsImpAdd">💾 Übernehmen</button><button class="btn secondary" id="cpsImpX">Abbrechen</button></div></div>`;
  const s = p.profile.settings;
  return `<div class="cps-prev"><b>👤 Profil „${esc(p.profile.name || '')}“</b> <span class="dim">${esc(p.profile.created || '')}</span>
    <div class="cps-prev-list"><span>${s.band === '2m' ? '2 m' : '70 cm'}</span><span>${s.op === 'afu' ? '🎓 AFU ' + mhz(s.tx_freq) + ' MHz' : '🆓 Freifunk K' + s.channel}</span><span>Squelch ${s.squelch ?? '–'}</span><span>${p.profile.channels} Kanäle</span></div>
    <div class="form-actions" style="justify-content:flex-start"><button class="btn" id="cpsImpAdd">💾 Als Profil speichern</button><button class="btn secondary" id="cpsImpX">Abbrechen</button></div></div>`;
}

const readFileText = (f) => new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => bad(new Error('Datei nicht lesbar')); r.readAsText(f); });

async function renderCps() {
  try { CPS.d = await api('/api/admin/cps'); } catch (e) { $('#adminBody').innerHTML = `<div class="empty">⚠️ ${esc(e.message)}</div>`; return; }
  const d = CPS.d, cur = d.current, afu = cur.op === 'afu', band = cur.band;
  const free = band === '2m' ? 'freenet' : 'pmr446';
  $('#adminBody').innerHTML = `<h2 class="section-header">🗂️ CPS – Kanäle & Profile</h2>
    <p class="intro">Die <b>CPS</b> (Kanal-Programmier-Software) des Gateways: Betriebsart umschalten, Kanäle speichern, Frequenzlisten, RepeaterMap und Bandpläne importieren und die <b>Grundeinstellungen als Profil sichern</b> und voreinstellen. Es gibt nur, was das ${esc(d.caps.label)} wirklich kann: <b>analoges FM</b> (kein DMR) und die Leistungsstufen des Moduls.</p>
    ${d.enabled ? '' : '<div class="banner warn">ℹ️ <span class="grow">Die SA818-Steuerung ist aus. Einstellungen werden gespeichert und gehen ins Modul, sobald sie unter 📡 SA818 Funkmodul eingeschaltet ist.</span></div>'}
    <div class="cps-op ${afu ? 'afu' : 'free'}">
      <div class="cps-op-sw"><button type="button" data-o="free" class="${!afu ? 'on' : ''}"><b>🆓 Freifunk</b><span>${esc(d.services[free].title)} · ${esc(d.services[free].note)}</span></button>
        <button type="button" data-o="afu" class="${afu ? 'on' : ''}"><b>🎓 AFU</b><span>${esc(d.services.afu.note)}</span></button></div>
      <div class="cps-now"><span class="dim">Jetzt</span><b>${afu ? mhz(cur.tx_freq) + ' MHz' : esc(d.services[free].title) + ' K' + cur.channel + ' · ' + mhz(cur.tx_freq) + ' MHz'}</b>
        <span>${afu && cur.rx_freq !== cur.tx_freq ? 'RX ' + mhz(cur.rx_freq) + ' MHz · ' : ''}FM analog · 12,5 kHz${afu && d.caps.bandwidth_25 ? ' oder 25 kHz' : ''}</span></div>
      ${cpsPowerHtml(d.power)}
    </div>
    ${afu ? cpsPlanBar(d) : ''}

    <h2 class="section-header">📒 Kanalspeicher <span class="badge dim">${d.channels.length}/${d.limits.channels}</span></h2>
    <div class="cps-tools"><input type="search" id="cpsFilter" placeholder="Suchen: Name, Ort, Locator …" value="${esc(CPS.filter)}">
      <button class="btn secondary" id="cpsAddCur">➕ Aktuelle Einstellung speichern</button>
      <label class="btn secondary cps-file">📥 Frequenzliste / RepeaterMap importieren<input type="file" id="cpsImpCh" accept=".csv,.json,.txt,text/csv,application/json"></label>
      <a class="btn secondary" href="/api/admin/cps/export?what=chirp" download>⬇️ CHIRP-CSV</a></div>
    <div class="cps-loc"><label>📍 Eigener Locator (für Entfernungen)</label><input type="text" id="cpsLoc" maxlength="6" placeholder="${esc(d.own_locator || 'JO42')}" value="${esc(d.locator)}"><button class="btn sm secondary" id="cpsLocSave">Speichern</button>
      <small class="dim">Leer = aus dem FRN-Ort (${esc(d.own_locator || '–')}). Formate: CHIRP-CSV, CSV mit Kopfzeile (Rufzeichen; QRG; Ablage; CTCSS; Locator; Ort; Betriebsart) oder JSON – z. B. ein RepeaterMap-Export. Digitale Relais (DMR, D-STAR, C4FM …) werden übersprungen.</small></div>
    <div id="cpsPrev">${CPS.preview?.what === 'channels' ? cpsPreviewHtml(CPS.preview) : ''}</div>
    <div class="card cps-tbl"><table class="tbl"><thead><tr><th>Name</th><th>Betriebsart</th><th class="num">RX MHz</th><th>Ablage</th><th>Ton</th><th>Ort</th><th></th></tr></thead><tbody id="cpsRows">${cpsChanRows(d)}</tbody></table></div>

    <h2 class="section-header">👤 Profile – Grundeinstellungen sichern & voreinstellen</h2>
    <p class="intro">Ein Profil sichert Band, Betriebsart, Kanal/Frequenz, Töne, Squelch, Lautstärke, Filter, S-Meter und den Kanalspeicher. ⭐ = <b>Voreinstellung</b>: „Auf Voreinstellung zurücksetzen“ lädt sie. Profile lassen sich als Datei sichern und auf einem anderen Gateway laden.</p>
    <div class="cps-tools"><button class="btn" id="cpsProfSave">💾 Grundeinstellung als Profil sichern</button>
      <button class="btn secondary" id="cpsProfReset" ${d.default_profile ? '' : 'disabled'}>↩️ Auf Voreinstellung zurücksetzen${d.default_profile ? ' („' + esc(d.default_profile) + '“)' : ''}</button>
      <label class="btn secondary cps-file">📥 Profil-Datei laden<input type="file" id="cpsImpProf" accept=".json,application/json"></label>
      <a class="btn secondary" href="/api/admin/cps/export?what=profile" download>⬇️ Aktuelle Einstellung als Datei</a></div>
    <div id="cpsPrevProf">${CPS.preview?.what === 'profile' ? cpsPreviewHtml(CPS.preview) : ''}</div>
    <div class="cps-profs">${d.profiles.length ? d.profiles.map(p => `<div class="cps-prof ${p.name === d.default_profile ? 'def' : ''}">
        <div class="grow"><b>${p.name === d.default_profile ? '⭐ ' : ''}${esc(p.name)}</b><small>${esc(p.created)} · ${p.band === '2m' ? '2 m' : '70 cm'} · ${p.op === 'afu' ? '🎓 AFU' : '🆓 Freifunk'} · ${p.channels} Kanäle</small></div>
        <button class="btn sm" data-p="load" data-n="${esc(p.name)}">▶ Laden</button>
        <button class="btn sm secondary" data-p="def" data-n="${esc(p.name)}" ${p.name === d.default_profile ? 'disabled' : ''}>⭐ Voreinstellung</button>
        <a class="btn sm secondary" href="/api/admin/cps/profile/export?name=${encodeURIComponent(p.name)}" download>⬇️</a>
        <button class="btn sm secondary" data-p="del" data-n="${esc(p.name)}">🗑️</button></div>`).join('') : '<div class="empty">Noch kein Profil gesichert.</div>'}</div>

    <h2 class="section-header">🗺️ Bandpläne</h2>
    <p class="intro">Eingebaut: vereinfachter IARU-Region-1-Bandplan für 2 m und 70 cm sowie die lizenzfreien Bereiche. Eigene Pläne als CSV (<code>von;bis;nutzung;fm</code>) oder JSON (<code>{"name", "segments": [{"from", "to", "label", "fm"}]}</code>) importieren.</p>
    <div class="cps-tools"><label class="btn secondary cps-file">📥 Bandplan importieren<input type="file" id="cpsImpPlan" accept=".csv,.json,.txt"></label>
      <a class="btn secondary" href="/api/admin/cps/export?what=bandplan" download>⬇️ Bandplan als JSON</a></div>
    <div id="cpsPrevPlan">${CPS.preview?.what === 'bandplan' ? cpsPreviewHtml(CPS.preview) : ''}</div>
    <div class="cps-profs">${d.bandplans.map((p, i) => `<div class="cps-prof"><div class="grow"><b>${esc(p.name)}</b><small>${p.segments.length} Segmente · ${i < 2 ? 'eingebaut' : esc(p.source || 'Import')}</small></div>
      ${i < 2 ? '' : `<button class="btn sm secondary" data-b="${esc(p.name)}">🗑️</button>`}</div>`).join('')}</div>`;

  // Betriebsart + Leistung
  $$('.cps-op-sw button').forEach(b => b.onclick = () => { if (b.dataset.o !== cur.op) opSwitch(b.dataset.o, renderCps); });
  $$('.cps-lvl').forEach(b => b.onclick = async () => {
    try { await api('/api/admin/cps/power', { method: 'POST', body: { level: b.dataset.l } }); toast('✅ Leistung ' + (b.dataset.l === 'high' ? 'hoch' : 'niedrig') + ' – Modul wird neu geschrieben'); setTimeout(renderCps, 700); }
    catch (e) { toast('⚠️ ' + e.message); } });
  const ps = $('#cpsPlanSel'); if (ps) ps.onchange = () => { CPS.plan = ps.value; renderCps(); };

  // Kanalspeicher
  $('#cpsFilter').oninput = (e) => { CPS.filter = e.target.value; $('#cpsRows').innerHTML = cpsChanRows(d); bindRows(); };
  const saveChans = async (chans, msg) => { const r = await api('/api/admin/cps/channels', { method: 'POST', body: { channels: chans } }); d.channels = r.channels; $('#cpsRows').innerHTML = cpsChanRows(d); bindRows(); if (msg) toast(msg); };
  function bindRows() {
    $$('#cpsRows button').forEach(b => b.onclick = async () => {
      const i = Number(b.dataset.i), ch = d.channels[i];
      if (b.dataset.a === 'del') { if (confirm(`Kanal „${ch.name}“ löschen?`)) saveChans(d.channels.filter((_, k) => k !== i), '🗑️ Gelöscht').catch(e => toast('⚠️ ' + e.message)); return; }
      if (b.dataset.a === 'ren') { const n = (prompt('Neuer Name (höchstens 24 Zeichen):', ch.name) || '').trim(); if (n) saveChans(d.channels.map((c, k) => k === i ? { ...c, name: n } : c), '✏️ Umbenannt').catch(e => toast('⚠️ ' + e.message)); return; }
      const body = { index: i };
      if (ch.service === 'afu' && cur.op !== 'afu') { if (!confirm('🎓 Dieser Kanal ist Amateurfunk – nur mit Zulassung und eigenem Rufzeichen. Auf AFU umschalten?')) return; body.confirm = true; }
      try { statusPopup('busy', `Stelle „${ch.name}“ ein …`); const r = await api('/api/admin/cps/channel/apply', { method: 'POST', body });
        statusPopup('ok', `▶ ${r.name}`, `TX ${mhz(r.tx_freq)} / RX ${mhz(r.rx_freq)} MHz` + (r.applied ? ' · Funkseite startet neu, das Modul wird geschrieben.' : ' · gespeichert (SA818-Steuerung ist aus).'));
        if (S.cfg?.sa818) S.cfg.sa818.op = r.op; setTimeout(loadAdmin, 900); }
      catch (e) { statusPopup('err', 'Kanal nicht übernommen', e.message); }
    });
  }
  bindRows();
  $('#cpsAddCur').onclick = async () => { const n = (prompt('Name für den Kanal (z. B. „Ortsrunde“):', '') ?? null); if (n === null) return;
    try { const r = await api('/api/admin/cps/channel/current', { method: 'POST', body: { name: n } }); d.channels = r.channels; $('#cpsRows').innerHTML = cpsChanRows(d); bindRows(); toast('➕ Gespeichert'); } catch (e) { toast('⚠️ ' + e.message); } };
  $('#cpsLocSave').onclick = async () => { try { await api('/api/admin/cps/locator', { method: 'POST', body: { locator: $('#cpsLoc').value } }); toast('📍 Gespeichert'); renderCps(); } catch (e) { toast('⚠️ ' + e.message); } };

  // Import (mit Vorschau)
  const imp = async (input, what, box) => {
    const f = input.files[0]; if (!f) return;
    if (f.size > d.limits.import_bytes) { toast('⚠️ Datei zu groß (höchstens 1 MB)'); return; }
    try { const text = await readFileText(f); const body = { what, text, preview: true, source: f.name.slice(0, 40) };
      if (what === 'bandplan') body.name = f.name.replace(/\.[a-z]+$/i, '').slice(0, 60);
      const r = await api('/api/admin/cps/import', { method: 'POST', body });
      CPS.preview = { ...r, what, text, name: body.name, source: body.source }; $(box).innerHTML = cpsPreviewHtml(CPS.preview); bindPrev(box); }
    catch (e) { toast('⚠️ ' + e.message); } finally { input.value = ''; }
  };
  function bindPrev(box) {
    const p = CPS.preview, done = () => { CPS.preview = null; renderCps(); };
    $(box + ' #cpsImpX').onclick = () => { CPS.preview = null; $(box).innerHTML = ''; };
    const go = async (mode) => { try {
      const body = { what: p.what, text: p.text, mode, source: p.source };
      if (p.what === 'bandplan') body.name = p.name;
      if (p.what === 'profile') { const n = (prompt('Name für das Profil:', p.profile.name || 'Import') || '').trim(); if (!n) return; body.name = n; }
      const r = await api('/api/admin/cps/import', { method: 'POST', body });
      toast(p.what === 'channels' ? `📥 ${r.channels.length} Kanäle übernommen` : '💾 Gespeichert'); done(); } catch (e) { toast('⚠️ ' + e.message); } };
    $(box + ' #cpsImpAdd').onclick = () => go('append');
    const rep = $(box + ' #cpsImpRep'); if (rep) rep.onclick = () => { if (confirm('Den ganzen Kanalspeicher durch die importierte Liste ersetzen?')) go('replace'); };
  }
  if (CPS.preview) { const box = { channels: '#cpsPrev', profile: '#cpsPrevProf', bandplan: '#cpsPrevPlan' }[CPS.preview.what]; if ($(box + ' #cpsImpX')) bindPrev(box); }
  $('#cpsImpCh').onchange = (e) => imp(e.target, 'channels', '#cpsPrev');
  $('#cpsImpProf').onchange = (e) => imp(e.target, 'profile', '#cpsPrevProf');
  $('#cpsImpPlan').onchange = (e) => imp(e.target, 'bandplan', '#cpsPrevPlan');

  // Profile
  $('#cpsProfSave').onclick = async () => { const n = (prompt('Name für das Profil (z. B. „Grundeinstellung PMR“):', '') || '').trim(); if (!n) return;
    const def = !d.default_profile || confirm('Dieses Profil als ⭐ Voreinstellung festlegen?');
    try { await api('/api/admin/cps/profile/save', { method: 'POST', body: { name: n, default: def } }); toast('💾 Profil gesichert'); renderCps(); } catch (e) { toast('⚠️ ' + e.message); } };
  const loadProf = async (url, body, title) => {
    const p = d.profiles.find(x => x.name === (body.name || d.default_profile));
    if (p?.op === 'afu' && cur.op !== 'afu') { if (!confirm('🎓 Das Profil schaltet auf Amateurfunk – nur mit Zulassung und eigenem Rufzeichen. Weiter?')) return; body.confirm = true; }
    try { statusPopup('busy', title + ' …'); const r = await api(url, { method: 'POST', body });
      statusPopup('ok', `${title}: „${r.name}“`, `${cpsSvcLabel(r.service)} · TX ${mhz(r.tx_freq)} MHz` + (r.applied ? ' · Funkseite startet neu, das Modul wird geschrieben.' : ''));
      if (S.cfg?.sa818) S.cfg.sa818.op = r.op; setTimeout(loadAdmin, 900); } catch (e) { statusPopup('err', title + ' fehlgeschlagen', e.message); } };
  $('#cpsProfReset').onclick = () => { if (confirm(`Alle Funkmodul-Einstellungen auf die Voreinstellung „${d.default_profile}“ zurücksetzen?`)) loadProf('/api/admin/cps/profile/reset', {}, 'Voreinstellung geladen'); };
  $$('.cps-prof button[data-p]').forEach(b => b.onclick = async () => {
    const n = b.dataset.n;
    if (b.dataset.p === 'load') return loadProf('/api/admin/cps/profile/apply', { name: n }, 'Profil geladen');
    try {
      if (b.dataset.p === 'def') await api('/api/admin/cps/profile/default', { method: 'POST', body: { name: n } });
      if (b.dataset.p === 'del') { if (!confirm(`Profil „${n}“ löschen?`)) return; await api('/api/admin/cps/profile/delete', { method: 'POST', body: { name: n } }); }
      renderCps();
    } catch (e) { toast('⚠️ ' + e.message); }
  });
  $$('.cps-prof button[data-b]').forEach(b => b.onclick = async () => { if (!confirm(`Bandplan „${b.dataset.b}“ löschen?`)) return;
    try { await api('/api/admin/cps/bandplan/delete', { method: 'POST', body: { name: b.dataset.b } }); renderCps(); } catch (e) { toast('⚠️ ' + e.message); } });
}
