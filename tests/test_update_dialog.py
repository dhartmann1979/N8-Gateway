"""Update-Dialog (n8-kit.js): meldet „zurückgenommen“ nur, wenn update.sh das wirklich geschrieben hat (1.7.4).

Vorher brach der Dialog nach 20 s ab, sobald noch die alte Version antwortete – auf dem Orange Pi Zero lief der
Installer da noch (apt/pip), und der Dialog zeigte fälschlich „Das Update wurde zurückgenommen“."""
import functools
import http.server
import threading
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
KIT = Path(__file__).resolve().parent.parent / "n8gateway/web/static/n8-kit.js"

JS = """async ([switchAt, to, rolled]) => {
  let now = 1e9; const realST = window.setTimeout; Date.now = () => now;
  window.setTimeout = (f, ms) => { now += ms; return realST(f, 0); };
  window.fetch = async () => ({ json: async () => ({ result: rolled
      ? { ok: false, time: now / 1000, message: 'zurückgesetzt auf 1.6.3' } : { ok: false, time: 1, message: 'alt' } }) });
  N8Kit.update.run({ from: '1.6.3', to: '1.7.4', confirm: false, reload: false, timeout: 600000,
      install: async () => ({ ok: true }), version: async () => (now > 1e9 + switchAt ? to : '1.6.3') });
  for (let i = 0; i < 300; i++) {
    const m = document.querySelector('.n8-upd-msg');
    if (m && m.textContent) return [m.textContent, Math.round((now - 1e9) / 1000)];
    await new Promise(r => realST(r, 20));
  }
  return ['', 0];
}"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("kit")
    (d / "index.html").write_text("<html><head><meta charset=\"utf-8\"></head><body></body></html>")
    (d / "n8-kit.js").write_text(KIT.read_text(encoding="utf-8"), encoding="utf-8")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(d)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:  # noqa: BLE001
            alt = Path("/opt/pw-browsers/chromium")      # vorinstalliertes Chromium, falls Playwright-Version abweicht
            if not alt.exists():
                pytest.skip(f"kein Chromium: {e}")
            b = p.chromium.launch(executable_path=str(alt))
        pg = b.new_page()
        pg.base = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
        yield pg
        b.close()
    srv.shutdown()


def run(page, switch_at, to, rolled):
    page.goto(page.base)                                   # frische Seite: Uhr/Timer-Attrappen je Fall neu
    page.add_script_tag(url="n8-kit.js")
    return page.evaluate(JS, [switch_at, to, rolled])


def test_installer_braucht_70_s_dialog_wartet(page):
    text, secs = run(page, 70000, "1.7.4", False)
    assert ("installiert" in text or "installed" in text) and secs >= 70, text


def test_ohne_ergebnis_kein_falsches_zurueckgenommen(page):
    text, _ = run(page, 10**12, "", False)
    assert "zurückgenommen" not in text and "rolled back" not in text, text
    assert "Hintergrund" in text or "background" in text, text


def test_echter_rollback_wird_gemeldet(page):
    text, secs = run(page, 10**12, "", True)
    assert ("zurückgenommen" in text or "rolled back" in text) and secs < 60, text
