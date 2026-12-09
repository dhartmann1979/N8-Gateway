#!/usr/bin/env node
/* Erzeugt die Doku-Screenshots aus dem laufenden Demo-Server (tests/demo_server.py).
 *
 *   python3 tests/demo_server.py &                       → normale Ansicht
 *   node tests/screenshots.js main
 *   N8G_DEMO_SETUP=1 N8G_DEMO_ANT=1 python3 tests/demo_server.py &   → frisch installiert (Assistent, Warntafel)
 *   node tests/screenshots.js setup
 *   node tests/screenshots.js audio                      → nur die 🔊 Audio-Seite (Mischpult mit Kanalzügen, VU, Einpegeln)
 *   node tests/screenshots.js security                   → nur Benutzer, Sitzungen, Protokoll, Keep-Alive, Berechtigungen (docs/SICHERHEIT.md)
 *   N8G_DEMO_SA868S=1 N8G_DEMO_SMETER=95 python3 tests/demo_server.py &   → Modul meldet „SA868S_V1.0“, S-Meter zeigt S7
 *   node tests/screenshots.js sa868s                     → SA818-Seite mit SA868S-Zusatzfunktionen (lizenzfrei, AFU, Kanäle abhören)
 *   node tests/screenshots.js cps                        → 🗂️ CPS (Freifunk/AFU, Leistung, Kanalspeicher, Import, Profile) und Menü-Schalter
 *                                                          (am besten mit N8G_DEMO_SA868S=1)
 *   node tests/screenshots.js klang                      → nur 🎚️ Klang & AGC (Brumm-Filter, Torschwelle)
 *   node tests/screenshots.js wifi                       → nur die 📶 WLAN-Seite (Status, XR819, Suche, Verbinden, Rückfall, Englisch)
 *   node tests/screenshots.js display                    → nur die 🖥️ Display-Seiten (Hardware, Stil, Beispiele, Zeichen-LCD)
 *   (Beispielbilder aller Display-Vorlagen: python3 tools/display_examples.py)
 *
 * Braucht Playwright (Node) mit Chromium. Bilder landen in docs/screenshots/.
 */
const path = require('path');
const { chromium } = require('playwright');
const BASE = process.env.N8G_BASE || 'http://127.0.0.1:8098';
const OUT = path.join(__dirname, '..', 'docs', 'screenshots');
const MODE = process.argv[2] || 'main';
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitLive(page, src, timeout = 40000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    const ok = await page.evaluate(s => { const o = document.getElementById('onair'); const k = document.getElementById('oaKicker');
      return o && k && o.classList.contains('live') && k.textContent.includes(s); }, src);
    if (ok) { await sleep(1200); return; }
    await sleep(200);
  }
}
async function login(page) {
  await page.evaluate(() => fetch('/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-N8': '1' },
    body: JSON.stringify({ username: 'demo', password: 'demo12345' }) }));
  await page.reload(); await sleep(2500);
  await page.evaluate(() => document.querySelectorAll('.n8-crash-ov').forEach(e => e.remove()));
}
async function admin(page, sec, file, full = true) {
  await page.evaluate(s => { S.adminSec = s; loadAdmin(); }, sec);
  await sleep(1800);
  await page.screenshot({ path: path.join(OUT, file), fullPage: full });
}
async function shot(ctx, file, url, png) {   // Display-Vorschau direkt als Bild
  const r = await ctx.request.post(BASE + '/api/admin/display/preview', { headers: { 'X-N8': '1' }, data: { options: png, scale: 3 } });
  require('fs').writeFileSync(path.join(OUT, file), await r.body());
}

(async () => {
  const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1, locale: 'de-DE' });
  await ctx.addCookies([{ name: 'n8_lang', value: 'de', url: BASE }]);
  const page = await ctx.newPage();
  page.on('dialog', d => d.accept());
  page.on('pageerror', e => console.log('Seitenfehler:', e.message));
  await page.goto(BASE); await sleep(2500);

  if (MODE === 'klang') {                     // 🎚️ Klang & AGC – Brumm-Filter, Torschwelle (1.10.0)
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'audio', 'admin-klang.png');
    const y = await page.evaluate(() => { const e = document.querySelector('[id$="radio_out_hpf_hz"]');
      return e ? e.getBoundingClientRect().top + window.scrollY : null; });
    if (y !== null) await page.screenshot({ path: path.join(OUT, 'admin-klang-brummfilter.png'), fullPage: true,
      clip: { x: 0, y: Math.max(0, y - 380), width: 1440, height: 560 } });
    else console.log('Feld radio_out_hpf_hz nicht gefunden');
    await b.close(); return;
  }
  if (MODE === 'wifi') {
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'wifi', 'admin-wlan.png');
    await page.click('#wfScan'); await sleep(2500);
    await page.screenshot({ path: path.join(OUT, 'admin-wlan-suche.png'), fullPage: true });
    const tbl = await page.$('#wfRoot .card table'); if (tbl) { const c = await tbl.evaluateHandle(e => e.closest('.card')); await c.asElement().screenshot({ path: path.join(OUT, 'admin-wlan-netze.png') }); }
    const pr = await page.$('h2:has-text("WLAN-Profile")'); if (pr) { await pr.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 20)); await sleep(300);
      const b1 = await pr.boundingBox(), b2 = await (await page.$('#wfProf')).boundingBox();
      await page.screenshot({ path: path.join(OUT, 'admin-wlan-profile.png'), clip: { x: b1.x - 8, y: b1.y - 8, width: 1110, height: b2.y - b1.y + 8 } }); }
    await page.click('[data-edit="Werkstatt"]'); await sleep(600);
    const pf = await page.$('#wfProf .wf-pick'); if (pf) await pf.screenshot({ path: path.join(OUT, 'admin-wlan-profil-bearbeiten.png') });
    await page.click('#wpCancel');
    await page.click('[data-pick="FRITZ!Box 7590 XY"]'); await sleep(600);
    await page.fill('#wfPw', 'falsch123');
    const pk = await page.$('.wf-pick'); if (pk) await pk.screenshot({ path: path.join(OUT, 'admin-wlan-verbinden.png') });
    await page.click('#wfGo'); await sleep(3200);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(OUT, 'admin-wlan-pruefen.png'), clip: { x: 0, y: 0, width: 1440, height: 640 } });
    await sleep(6500);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(OUT, 'admin-wlan-rueckfall.png'), clip: { x: 0, y: 0, width: 1440, height: 640 } });
    const xr = await page.$('h2:has-text("XR819")'); if (xr) { await xr.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 20)); await sleep(300);
      const card = await xr.evaluateHandle(e => e.nextElementSibling); const b1 = await xr.boundingBox(), b2 = await card.asElement().boundingBox();
      await page.screenshot({ path: path.join(OUT, 'admin-wlan-xr819.png'), clip: { x: b1.x - 8, y: b1.y - 8, width: b2.width + 16, height: b2.y + b2.height - b1.y + 16 } }); }
    const ip = await page.$('h2:has-text("IP-Adresse im WLAN")'); if (ip) { await page.click('input[name=wfmode][value=static]'); await ip.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 20)); await sleep(300);
      const b1 = await ip.boundingBox(), b2 = await (await page.$('#wfCcSave')).boundingBox();
      await page.screenshot({ path: path.join(OUT, 'admin-wlan-ip.png'), clip: { x: b1.x - 8, y: b1.y - 8, width: 1100, height: b2.y + b2.height - b1.y + 16 } }); }
    await ctx.addCookies([{ name: 'n8_lang', value: 'en', url: BASE }]);
    await page.reload(); await sleep(2500);
    await page.evaluate(() => document.querySelectorAll('.n8-crash-ov').forEach(e => e.remove()));
    await page.click('button[data-tab=admin]'); await sleep(1000);
    await admin(page, 'wifi', 'en-admin-wlan.png', false);
    await b.close(); return;
  }
  if (MODE === 'audio') {
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'radio', 'admin-funkgeraet.png');
    await admin(page, 'audio', 'admin-klang.png');
    await admin(page, 'sound', 'admin-audio-werkszustand.png', false);
    const mix = await page.$('#sndMixer');
    if (mix) await mix.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 200));
    if (mix) await mix.screenshot({ path: path.join(OUT, 'admin-audio-warnungen.png') });
    await page.click('#mxRec'); await sleep(1500);
    await waitLive(page, 'Funk');                                  // Sprache vom Funkgerät für Pegel und Einpegeln
    await page.click('#sndCal'); await sleep(7500);
    await page.screenshot({ path: path.join(OUT, 'admin-audio.png'), fullPage: true });
    const mx2 = await page.$('#sndMixer'); if (mx2) await mx2.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 200)); if (mx2) await mx2.screenshot({ path: path.join(OUT, 'admin-audio-kanalzuege.png') });
    const desk = await page.$('#desk');                            // 🎚️ Hauptpult mit laufenden VU-Metern (Funk spricht)
    if (desk) { await desk.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 160)); await waitLive(page, 'Funk'); await sleep(400);
      await desk.screenshot({ path: path.join(OUT, 'admin-audio-mischpult.png') }); }
    const cal = await page.$('#sndCal'); if (cal) { await cal.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 400)); const box = await cal.evaluateHandle(e => e.closest('.snd-box')); await box.asElement().screenshot({ path: path.join(OUT, 'admin-audio-einpegeln.png') }); }
    const sp = await page.$('.snd-spec'); if (sp) await sp.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 420));
    await waitLive(page, 'Funk'); await sleep(300);
    if (sp) await sp.screenshot({ path: path.join(OUT, 'admin-audio-spektrum.png') });
    await waitLive(page, 'Funk'); await page.click('#sndChDet'); await sleep(3800);
    const kb = await page.$('#snd_ch'); if (kb) { const f = await kb.evaluateHandle(e => e.closest('.form')); await f.asElement().evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 200)); await sleep(300); await f.asElement().screenshot({ path: path.join(OUT, 'admin-audio-kanal.png') }); }
    await waitLive(page, 'Funk');
    const m = await page.$('#deskBridge'); if (m) { await m.evaluate(e => window.scrollTo(0, e.getBoundingClientRect().top + scrollY - 300)); await sleep(300); } if (m) await m.screenshot({ path: path.join(OUT, 'admin-audio-pegel.png') });
    const strip = await page.$('#deskMain .strip.in'); if (strip) await strip.screenshot({ path: path.join(OUT, 'admin-audio-kanalzug.png') });
    await b.close(); return;
  }
  if (MODE === 'security') {
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    for (const [s, f] of [['users', 'admin-benutzer'], ['sessions', 'admin-sitzungen'], ['audit', 'admin-protokoll'],
                          ['sys-keepalive', 'admin-keepalive'], ['sys-perms', 'admin-berechtigungen']]) await admin(page, s, f + '.png');
    await b.close(); return;
  }
  if (MODE === 'display') {
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'disp-hw', 'admin-display-hardware.png');
    await admin(page, 'disp-style', 'admin-display-stil.png');
    await page.evaluate(s => { S.adminSec = s; loadAdmin(); }, 'disp-gallery'); await sleep(8000);
    await page.screenshot({ path: path.join(OUT, 'admin-display-beispiele.png'), fullPage: true });
    await page.screenshot({ path: path.join(OUT, 'admin-display-beispiele-oben.png') });
    await page.evaluate(s => { S.adminSec = s; loadAdmin(); }, 'disp-hw'); await sleep(1500);
    await page.selectOption('#f_display_profile', 'lcd1602'); await sleep(2500);
    const form = await page.$('.disp-studio'); if (form) await form.scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(OUT, 'admin-display-zeichen-lcd.png') });
    for (const [f, o] of [['display-lcd1602.png', { driver: 'hd44780', width: 16, height: 2, _scene: 'demo_rx' }],
                          ['display-lcd2004.png', { driver: 'hd44780', width: 20, height: 4, _scene: 'demo_idle0' }],
                          ['display-lcd1602-blau.png', { driver: 'hd44780', width: 16, height: 2, lcd_color: 'blau', _scene: 'demo_idle0' }],
                          ['display-lcd2004-gruen.png', { driver: 'hd44780', width: 20, height: 4, lcd_color: 'gruen', _scene: 'demo_tx' }],
                          ['display-hdmi-1280x800.png', { driver: 'fbdev', width: 1280, height: 800, _scene: 'demo_rx' }],
                          ['display-ili9486-480x320.png', { driver: 'ili9486', width: 480, height: 320, _scene: 'demo_tx' }]]) {
      const r = await ctx.request.post(BASE + '/api/admin/display/preview', { headers: { 'X-N8': '1' }, data: { options: o, scale: o.width > 400 ? 1 : 2 } });
      require('fs').writeFileSync(path.join(OUT, f), await r.body());
    }
    await b.close(); return;
  }
  if (MODE === 'cps') {                       // 🗂️ CPS und Umschaltung Freifunk ⇄ AFU im Menü (1.12.0)
    await login(page);
    const post = (u, b) => page.evaluate(([u, b]) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-N8': '1' }, body: JSON.stringify(b) }).then(r => r.json()), [u, b]);
    const demo = require('fs').readFileSync(path.join(__dirname, 'fixtures', 'repeatermap-demo.csv'), 'utf8');
    await post('/api/admin/sa818/op', { op: 'free' }); await sleep(1500);
    await post('/api/admin/cps/locator', { locator: 'JO42' });
    await post('/api/admin/cps/channels', { channels: [{ service: 'pmr446', channel: 1, name: 'Gateway PMR K1', rx_tone_type: 'ctcss', rx_tone: '88.5', tx_tone_type: 'ctcss', tx_tone: '88.5' },
      { service: 'pmr446', channel: 8, name: 'Ortsrunde K8' }] });
    await post('/api/admin/cps/import', { what: 'channels', text: demo, source: 'repeatermap-demo.csv' });
    await post('/api/admin/cps/profile/save', { name: 'Grundeinstellung PMR', default: true });
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'cps', 'admin-cps.png');
    const nav = await page.$('#opSwitch'); if (nav) await nav.screenshot({ path: path.join(OUT, 'menue-betriebsart.png') });
    const tree = await page.$('#adminNav'); if (tree) await tree.screenshot({ path: path.join(OUT, 'menue-betriebsart-baum.png') });
    const op = await page.$('.cps-op'); if (op) await op.screenshot({ path: path.join(OUT, 'admin-cps-freifunk.png') });
    // Import mit Vorschau (RepeaterMap-Export)
    const fi = await page.$('#cpsImpCh'); await fi.setInputFiles({ name: 'repeatermap-demo.csv', mimeType: 'text/csv', buffer: Buffer.from(demo) }); await sleep(1500);
    const pv = await page.$('#cpsPrev .cps-prev'); if (pv) { await pv.evaluate(e => { e.querySelector('details')?.setAttribute('open', ''); }); await pv.screenshot({ path: path.join(OUT, 'admin-cps-import.png') }); }
    await page.click('#cpsImpX'); await sleep(300);
    const tbl = await page.$('.cps-tbl'); if (tbl) await tbl.screenshot({ path: path.join(OUT, 'admin-cps-kanalspeicher.png') });
    const pr = await page.$('.cps-profs'); if (pr) { const h = await pr.evaluateHandle(e => e.previousElementSibling.previousElementSibling.previousElementSibling);
      const b1 = await h.asElement().boundingBox(), b2 = await pr.boundingBox();
      await page.screenshot({ path: path.join(OUT, 'admin-cps-profile.png'), fullPage: true, clip: { x: b1.x - 8, y: b1.y - 8, width: b2.width + 16, height: b2.y + b2.height - b1.y + 16 } }); }
    // auf AFU umschalten (Dialog wird bestätigt) – Bandplan und beide Leistungsstufen
    await page.click('#opSwitch button[data-o=afu]'); await sleep(2500);
    await page.evaluate(() => document.getElementById('statusModal')?.classList.remove('open'));
    await sleep(2500); await page.evaluate(() => { S.adminSec = 'cps'; loadAdmin(); }); await sleep(1800);
    await page.evaluate(() => window.scrollTo(0, 0)); await sleep(400);
    await page.screenshot({ path: path.join(OUT, 'admin-cps-afu.png') });
    const nav2 = await page.$('#opSwitch'); if (nav2) await nav2.screenshot({ path: path.join(OUT, 'menue-betriebsart-afu.png') });
    const plan = await page.$('.cps-plan'); if (plan) await plan.screenshot({ path: path.join(OUT, 'admin-cps-bandplan.png') });
    const pw = await page.$('.cps-power'); if (pw) await pw.screenshot({ path: path.join(OUT, 'admin-cps-leistung-afu.png') });
    await post('/api/admin/sa818/op', { op: 'free' }); await sleep(3000);
    await ctx.addCookies([{ name: 'n8_lang', value: 'en', url: BASE }]); await page.reload(); await sleep(2500);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'cps', 'en-admin-cps.png', false);
    await b.close(); return;
  }
  if (MODE === 'sa868s') {
    await login(page);
    await page.click('button[data-tab=admin]'); await sleep(1200);
    // Abhören ohne Hardware: Antwort wie vom SA868S (Kanal 3 und 9 belegt)
    await page.route('**/api/admin/sa818/listen', r => r.fulfill({ json: { ok: true, version: 'SA868S_V1.0', restored: true,
      results: Array.from({ length: 16 }, (_, i) => ({ channel: i + 1, freq: (446.00625 + i * 0.0125).toFixed(5), busy: i === 2 || i === 8 })) } }));
    // S-Meter (N8G_DEMO_SMETER=95 → S7): Live-Instrument, SA818-Karte und Kopf der SA818-Seite
    await page.click('button[data-tab=live]'); await sleep(1500);
    const inst = await page.$('.rd-inst'); if (inst) await inst.screenshot({ path: path.join(OUT, 'live-smeter.png') });
    await page.click('button[data-tab=admin]'); await sleep(1200);
    await admin(page, 'sa818', 'admin-sa868s.png');
    const smb = await page.$('.sa-smeter'); if (smb) await smb.screenshot({ path: path.join(OUT, 'admin-smeter.png') });
    // 1.13.0: S-Meter bei Empfang (einmal beim Öffnen – kein Ticken im Sekundentakt)
    const rf = await page.$('#f_sa818_rssi_rx');
    if (rf) { const fl = (await rf.evaluateHandle(e => e.closest('.field'))).asElement(); await fl.scrollIntoViewIfNeeded(); await sleep(300);
      await fl.screenshot({ path: path.join(OUT, 'admin-smeter-empfang.png') }); }
    await page.click('#saListen'); await sleep(1200);
    const box = await page.$('#saListenBox'); if (box) { await box.scrollIntoViewIfNeeded(); await box.screenshot({ path: path.join(OUT, 'admin-sa868s-abhoeren.png') }); }
    await page.evaluate(() => { Object.assign(S.cfg.sa818, { op: 'afu', tx_freq: '438.5000', rx_freq: '438.5000', tx_power: 'high' }); renderSa818(); }); await sleep(1800);
    const pw = await page.$('#saPow'); if (pw) await pw.scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(OUT, 'admin-sa868s-afu.png') });
    await b.close(); return;
  }
  if (MODE === 'setup') {
    await login(page);
    await page.click('button[data-tab=live]'); await sleep(800);
    await page.screenshot({ path: path.join(OUT, 'banner-antenne-assistent.png'), clip: { x: 0, y: 0, width: 1440, height: 520 } });
    await page.evaluate(() => openWizard()); await sleep(1500);
    for (let i = 0; i < 6; i++) {
      const m = await page.$('#wizModal .modal-content');
      if (m) await m.screenshot({ path: path.join(OUT, `assistent-${i + 1}.png`) });
      if (i === 5) break;
      const ack = await page.$('#wizModal input[type=checkbox][id*=Ant], #wizModal #wzAnt');
      if (ack && !(await ack.isChecked())) await ack.check();
      const next = await page.$('#wzNext'); if (!next) break;
      await next.click(); await sleep(1400);
    }
    await b.close(); return;
  }

  await waitLive(page, 'FRN');
  await page.screenshot({ path: path.join(OUT, 'live-frn.png'), fullPage: true });
  await waitLive(page, 'Funk');
  await page.screenshot({ path: path.join(OUT, 'live-funk.png') });
  await page.click('button[data-tab=stats]'); await sleep(1500);
  await page.screenshot({ path: path.join(OUT, 'statistik.png'), fullPage: true });
  await page.click('button[data-tab=nets]'); await sleep(1200);
  await page.screenshot({ path: path.join(OUT, 'netze.png'), fullPage: true });

  await page.evaluate(() => openLogin('login')); await sleep(800);
  const lm = await page.$('.n8-login-ov > *');
  if (lm) await lm.screenshot({ path: path.join(OUT, 'anmeldung.png') });
  await page.evaluate(() => document.querySelectorAll('.n8-login-ov').forEach(o => o.remove()));
  await login(page);
  await page.click('button[data-tab=admin]'); await sleep(1200);
  for (const [s, f] of [['general', 'admin-allgemein'], ['routes', 'admin-betriebsart'], ['frn', 'admin-frn'], ['radio', 'admin-funkgeraet'],
                        ['sa818', 'admin-sa818'], ['sound', 'admin-audio'], ['vox', 'admin-vox'], ['leds', 'admin-status-leds'], ['audio', 'admin-klang'], ['disp-hw', 'admin-display-hardware'],
                        ['disp-style', 'admin-display-stil'], ['disp-gallery', 'admin-display-beispiele'], ['users', 'admin-benutzer'], ['ports', 'admin-ports'], ['domains', 'admin-domains'],
                        ['sys-dbcrypt', 'admin-dbcrypt'], ['sys-update', 'admin-update'], ['sys-perms', 'admin-berechtigungen'], ['sys-services', 'admin-dienste'],
                        ['sys-keepalive', 'admin-keepalive'], ['sys-crashes', 'admin-abstuerze'], ['backup', 'admin-backup']]) {
    await admin(page, s, f + '.png');
  }
  // Display-Vorschau in mehreren Größen und Stilen
  for (const [f, o] of [['display-ssd1306-128x64.png', { driver: 'ssd1306', width: 128, height: 64 }],
                        ['display-ssd1306-128x32.png', { driver: 'ssd1306', width: 128, height: 32 }],
                        ['display-sh1107-128x128.png', { driver: 'sh1107', width: 128, height: 128, oled_color: 'gelb' }],
                        ['display-st7789-240x240.png', { driver: 'st7789', width: 240, height: 240, style: 'n8nacht' }],
                        ['display-ili9341-320x240.png', { driver: 'ili9341', width: 320, height: 240, layout: 'pegel' }],
                        ['display-st7735-160x80.png', { driver: 'st7735', width: 160, height: 80, layout: 'gross' }]]) {
    await shot(ctx, f, null, o);
  }
  // Französische Kopfleiste
  await ctx.addCookies([{ name: 'n8_lang', value: 'fr', url: BASE }]);
  await page.reload(); await sleep(2500);
  await page.evaluate(() => document.querySelectorAll('.n8-crash-ov').forEach(e => e.remove()));
  await page.screenshot({ path: path.join(OUT, 'kopfleiste-franzoesisch.png'), clip: { x: 0, y: 0, width: 1440, height: 100 } });
  // Englische Oberfläche
  await ctx.addCookies([{ name: 'n8_lang', value: 'en', url: BASE }]);
  await page.reload(); await sleep(2500);
  await page.evaluate(() => document.querySelectorAll('.n8-crash-ov').forEach(e => e.remove()));
  await page.click('button[data-tab=live]'); await sleep(600);
  await waitLive(page, '');
  await page.screenshot({ path: path.join(OUT, 'en-live.png') });
  await page.click('button[data-tab=admin]'); await sleep(1000);
  await admin(page, 'sa818', 'en-admin-sa818.png');
  await b.close();
})();
