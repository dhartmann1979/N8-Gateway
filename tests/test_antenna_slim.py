"""1.7.2: ⚠️ Antennen-Warntafel – groß bis zur Bestätigung, danach nur eine schmale Leiste."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "n8gateway" / "web" / "static"
JS = (STATIC / "gateway.js").read_text()
CSS = (STATIC / "gateway.css").read_text()
I18N = (STATIC / "i18n-gateway.js").read_text()


def _panel() -> str:
    m = re.search(r"function antennaPanel\(extra = '', wizard = false\) \{(.*?)\n\}", JS, re.S)
    assert m, "antennaPanel(extra, wizard) fehlt"
    return m.group(1)


def test_tafel_wird_nach_bestaetigung_schmal():
    body = _panel()
    assert "const slim = !wizard && antennaAcked();" in body
    assert "' slim'" in body and "data-ant" in body
    # voller Warntext bleibt im Markup (für den Fall der Rücknahme), dazu die Kurzform
    assert 'class="aw-long"' in body and 'class="aw-short"' in body


def test_bestaetigung_nur_gespeichert_nicht_sitzung():
    # ensureAntenna() merkt sich ein „Ja“ nur für die Sitzung (S.antAck) – die Tafel darf davon nicht schmal werden
    m = re.search(r"function antennaAcked\(\) \{(.*?)\}\n", JS, re.S)
    assert m and "antAck" not in m.group(1) and "antenna_ack" in m.group(1)


def test_umschalten_ohne_neu_zeichnen():
    assert "function antennaSync()" in JS
    check = re.search(r"function antennaCheck\(\) \{(.*?)\n\}", JS, re.S).group(1)
    assert "antennaSync();" in check
    # Schalter auf der SA818-Seite hält beide Merker aktuell
    assert "S.cfgLite = { ...(S.cfgLite || {}), antenna_ack: e.target.checked }; antennaCheck();" in JS


def test_assistent_bleibt_gross():
    assert JS.count(", true)}`;") >= 1 and "antennaPanel('', true)" in JS
    assert "Antenne bzw. Dummy-Load ist angeschlossen</b></label></div>`, true)" in JS


def test_css_schmale_leiste():
    for sel in (".antenna-warn.slim {", ".antenna-warn.slim .aw-long { display: none; }",
                ".antenna-warn .aw-short { display: none; }", ".antenna-warn.slim .aw-short { display: inline;",
                'html[data-theme-mode="light"] .antenna-warn.slim'):
        assert sel in CSS, sel
    assert 'style="margin-top:8px"><label class="switch"><input type="checkbox" id="sa_ack"' not in JS


def test_uebersetzungen():
    assert '"Antenne bestätigt": "Antenna confirmed"' in I18N
    for lang, word in (("es", "Antena confirmada"), ("fr", "Antenne confirmée"), ("hu", "Antenna megerősítve"),
                       ("it", "Antenna confermata"), ("nl", "Antenne bevestigd"), ("sv", "Antenn bekräftad")):
        assert f'{lang}: {{"Antenna confirmed": "{word}"' in I18N, lang
