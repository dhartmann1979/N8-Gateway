"""🗂️ CPS: Freifunk ⇄ AFU, Leistungsstufen nach Hardware, Kanalspeicher, Import (CHIRP/CSV/JSON/RepeaterMap), Bandpläne, Profile."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway.db import DEFAULTS  # noqa: E402
from n8gateway.radio import cps, sa818  # noqa: E402
from tests.test_web_security import login, make_client  # noqa: E402

SA868S = sa818.capabilities("SA868S_V1.0")
SA818 = sa818.capabilities("SA818_V4.2")


def cfg(**kw):
    return {**DEFAULTS["sa818"], **kw}


# ------------------------------------------------------------------ Leistung: nur, was die Hardware kann
def test_pmr_power_only_low_on_sa868s():
    p = cps.power_info(cfg(band="70cm", op="free"), SA868S)
    assert p["service"] == "pmr446" and p["limit_mw"] == 500 and p["switch"] == "at" and p["fine"] is False
    lv = {x["id"]: x for x in p["levels"]}
    assert lv["low"]["allowed"] and not lv["high"]["allowed"] and lv["low"]["active"]


def test_freenet_limit_1w_high_still_blocked():
    p = cps.power_info(cfg(band="2m", model="SA818-V", op="free"), SA868S)
    assert p["service"] == "freenet" and p["limit_mw"] == 1000
    lv = {x["id"]: x for x in p["levels"]}
    assert lv["low"]["allowed"] and not lv["high"]["allowed"]          # SA868S hoch ≈ 1,26–2 W > 1 W


def test_afu_both_levels_and_sa818_pin_only():
    p = cps.power_info(cfg(op="afu", tx_freq="438.5", rx_freq="438.5", tx_power="high"), SA868S)
    assert p["service"] == "afu" and all(x["allowed"] for x in p["levels"]) and p["levels"][1]["active"]
    q = cps.power_info(cfg(op="free"), SA818)
    assert q["switch"] == "pin" and "H/L" in q["how"] and "H/L-Pin auf Masse" in q["warn"]
    assert not any(x["active"] for x in q["levels"])                    # Software weiß den Pin nicht


def test_switch_op_remembers_afu_frequency():
    a = cps.switch_op(cfg(op="free"), "afu")
    assert a["tx_freq"] == "433.4500"
    back = cps.switch_op(cfg(op="afu", tx_freq="438.6500", rx_freq="431.0500"), "free")
    assert back["tx_power"] == "low" and back["afu_last"]["tx_freq"] == "438.6500"
    again = cps.switch_op(cfg(op="free", afu_last=back["afu_last"]), "afu")
    assert again["tx_freq"] == "438.6500" and again["rx_freq"] == "431.0500"
    with pytest.raises(cps.CpsError):
        cps.switch_op(cfg(), "dmr")


# ------------------------------------------------------------------ Kanalspeicher
def test_channel_check_free_and_afu():
    ch = cps.channel_check({"service": "pmr446", "tx_freq": "446.04375", "rx_tone_type": "ctcss", "rx_tone": "88.5"}, "70cm")
    assert ch["channel"] == 4 and ch["tx_power"] == "low" and ch["name"] == "PMR446 K4"
    with pytest.raises(cps.CpsError):
        cps.channel_check({"service": "freenet", "channel": 1}, "70cm")      # Freenet ist 2 m
    with pytest.raises(cps.CpsError):
        cps.channel_check({"service": "afu", "tx_freq": "446.00625"}, "70cm")  # PMR ist kein AFU-Band
    a = cps.channel_check({"service": "afu", "tx_freq": "431.05", "rx_freq": "438.65", "bandwidth": 1}, "70cm", SA868S)
    assert a["bandwidth"] == 0                                              # SA868S kann nur 12,5 kHz


CHIRP = """Location,Name,Frequency,Duplex,Offset,Tone,rToneFreq,cToneFreq,DtcsCode,DtcsPolarity,Mode,TStep,Skip,Comment
0,DB0XY,438.650000,-,7.600000,Tone,67.0,88.5,023,NN,NFM,12.50,,Minden
1,DB0DMR,439.100000,-,7.600000,,88.5,88.5,023,NN,DMR,12.50,,
2,DB0ZZ,145.600000,-,0.600000,TSQL,88.5,77.0,023,NN,FM,12.50,,
3,PMR3,446.031250,,0.000000,TSQL,88.5,94.8,023,NN,NFM,12.50,,
"""


def test_import_chirp():
    r = cps.import_channels(CHIRP, "70cm", SA818)
    assert r["kind"] == "chirp" and r["rows"] == 4
    names = [c["name"] for c in r["channels"]]
    assert names == ["DB0XY", "PMR3"]
    xy = r["channels"][0]
    assert xy["rx_freq"] == "438.6500" and xy["tx_freq"] == "431.0500" and xy["tx_tone"] == "67.0" and xy["service"] == "afu"
    assert r["channels"][1]["service"] == "pmr446" and r["channels"][1]["channel"] == 3 and r["channels"][1]["rx_tone"] == "94.8"
    why = {s["name"]: s["why"] for s in r["skipped"]}
    assert "digital" in why["DB0DMR"] and "passt nicht" in why["DB0ZZ"]


def test_import_repeatermap_csv_and_json():
    csvt = "Rufzeichen;QRG;Ablage;CTCSS;Locator;Ort;Betriebsart\nDB0AB;438,925;-7,6;67,0;JO42AA;Bielefeld;FM\nDB0CD;439,200;-7.6;;JO31;Essen;DMR\n"
    r = cps.import_channels(csvt, "70cm", SA818, own_locator="JO42")
    assert len(r["channels"]) == 1 and r["channels"][0]["tx_freq"] == "431.3250" and r["channels"][0]["place"] == "Bielefeld"
    assert r["channels"][0]["km"] < 100
    js = json.dumps({"relais": [{"callsign": "DB0EF", "output": 145.725, "input": 145.125, "ctcss": "88.5", "mode": "FM",
                                 "lat": 52.3, "lon": 8.9}]})
    r2 = cps.import_channels(js, "2m", SA818, own_locator="JO42")
    assert r2["kind"] == "json" and r2["channels"][0]["tx_freq"] == "145.1250" and r2["channels"][0]["km"] is not None


def test_export_chirp_roundtrip():
    chans = cps.import_channels(CHIRP, "70cm", SA818)["channels"]
    back = cps.import_channels(cps.export_chirp(chans), "70cm", SA818)["channels"]
    assert [(c["tx_freq"], c["rx_freq"], c["tx_tone_type"]) for c in back] == [(c["tx_freq"], c["rx_freq"], c["tx_tone_type"]) for c in chans]


# ------------------------------------------------------------------ Bandplan
def test_bandplan_builtin_and_import():
    seg = cps.segment_of([cps.BANDPLAN_IARU], "145.5")
    assert "Simplex" in seg["label"] and seg["fm"]
    assert not cps.segment_of([cps.BANDPLAN_IARU], "144.3")["fm"]
    p = cps.import_bandplan("von;bis;nutzung\n144,0;144,5;CW/SSB\n144,5;146,0;FM alle\n", "Test")
    assert p["name"] == "Test" and len(p["segments"]) == 2 and p["segments"][1]["fm"] and not p["segments"][0]["fm"]
    with pytest.raises(cps.CpsError):
        cps.import_bandplan('{"segments": [{"from": 145, "to": 144}]}')


# ------------------------------------------------------------------ Profile
def test_profile_roundtrip_and_validation():
    p = cps.make_profile(cfg(band="2m", model="SA818-V", channel=3, squelch=5), "Freenet K3")
    s = cps.check_profile(json.loads(json.dumps(p)), DEFAULTS["sa818"])
    assert s["band"] == "2m" and s["channel"] == 3 and s["squelch"] == 5 and "port" not in s
    with pytest.raises(cps.CpsError):
        cps.check_profile({"format": "etwas"}, DEFAULTS["sa818"])
    bad = cps.make_profile(cfg(op="afu", tx_freq="446.00625", rx_freq="446.00625"), "x")
    with pytest.raises(cps.CpsError):
        cps.check_profile(bad, DEFAULTS["sa818"])
    evil = cps.make_profile(cfg(port="/etc/passwd"), "x")
    with pytest.raises(cps.CpsError):
        cps.check_profile(evil, DEFAULTS["sa818"], with_hw=True)


# ------------------------------------------------------------------ Webinterface
def client(monkeypatch):
    c, gw = make_client()

    async def no_restart():
        return None
    monkeypatch.setattr(gw, "restart", no_restart)
    login(c)
    return c, gw


def test_api_menu_switch_needs_confirm(monkeypatch):
    c, gw = client(monkeypatch)
    assert c.post("/api/admin/sa818/op", json={"op": "afu"}).status_code == 428
    r = c.post("/api/admin/sa818/op", json={"op": "afu", "confirm": True})
    assert r.status_code == 200 and r.json()["op"] == "afu" and r.json()["service"] == "afu"
    assert gw.db.load_config()["sa818"]["op"] == "afu"
    r = c.post("/api/admin/sa818/op", json={"op": "free"}).json()
    assert r["service"] == "pmr446" and gw.db.load_config()["sa818"]["tx_power"] == "low"


def test_api_power_levels(monkeypatch):
    c, gw = client(monkeypatch)
    gw.db.save_section("sa818", {"firmware": "SA868S_V1.0"})
    assert c.post("/api/admin/cps/power", json={"level": "high"}).status_code == 400       # PMR: hoch zu stark
    c.post("/api/admin/sa818/op", json={"op": "afu", "confirm": True})
    assert c.post("/api/admin/cps/power", json={"level": "high"}).status_code == 200
    assert gw.db.load_config()["sa818"]["tx_power"] == "high"
    gw.db.save_section("sa818", {"firmware": "SA818_V4.2"})
    assert "H/L" in c.post("/api/admin/cps/power", json={"level": "low"}).json()["detail"]


def test_api_import_apply_profile(monkeypatch):
    c, gw = client(monkeypatch)
    prev = c.post("/api/admin/cps/import", json={"what": "channels", "text": CHIRP, "preview": True}).json()
    assert len(prev["channels"]) == 2 and gw.db.load_config()["cps"]["channels"] == []
    r = c.post("/api/admin/cps/import", json={"what": "channels", "text": CHIRP}).json()
    assert r["total"] == 2
    assert c.post("/api/admin/cps/channel/apply", json={"index": 0}).status_code == 428       # Relais = AFU → bestätigen
    r = c.post("/api/admin/cps/channel/apply", json={"index": 0, "confirm": True}).json()
    sa = gw.db.load_config()["sa818"]
    assert r["op"] == "afu" and sa["tx_freq"] == "431.0500" and sa["rx_freq"] == "438.6500" and sa["tx_tone"] == "67.0"
    # Grundeinstellung sichern → Voreinstellung → verstellen → zurücksetzen
    s = c.post("/api/admin/cps/profile/save", json={"name": "Relais Minden"}).json()
    assert s["default_profile"] == "Relais Minden"
    c.post("/api/admin/sa818/op", json={"op": "free"})
    assert gw.db.load_config()["sa818"]["op"] == "free"
    assert c.post("/api/admin/cps/profile/reset", json={}).status_code == 428
    assert c.post("/api/admin/cps/profile/reset", json={"confirm": True}).json()["op"] == "afu"
    # Export → Import als neues Profil
    f = c.get("/api/admin/cps/profile/export", params={"name": "Relais Minden"})
    assert f.status_code == 200 and "attachment" in f.headers["content-disposition"]
    r = c.post("/api/admin/cps/import", json={"what": "profile", "text": f.text, "name": "Kopie"}).json()
    assert r["name"] == "Kopie"
    d = c.get("/api/admin/cps").json()
    assert {p["name"] for p in d["profiles"]} == {"Relais Minden", "Kopie"} and d["current"]["service"] == "afu"
    assert d["segment"] and d["power"]["service"] == "afu"
    assert c.get("/api/admin/cps/export", params={"what": "chirp"}).text.startswith("Location,Name")


def test_api_bandplan_and_locator(monkeypatch):
    c, gw = client(monkeypatch)
    r = c.post("/api/admin/cps/import", json={"what": "bandplan", "name": "Ortsplan",
                                               "text": '{"segments":[{"from":438,"to":440,"label":"FM Relais"}]}'}).json()
    assert r["bandplan"]["name"] == "Ortsplan"
    assert any(p["name"] == "Ortsplan" for p in c.get("/api/admin/cps").json()["bandplans"])
    c.post("/api/admin/cps/bandplan/delete", json={"name": "Ortsplan"})
    assert not any(p["name"] == "Ortsplan" for p in c.get("/api/admin/cps").json()["bandplans"])
    assert c.post("/api/admin/cps/locator", json={"locator": "XX99"}).status_code == 400
    assert c.post("/api/admin/cps/locator", json={"locator": "jo42ab"}).json()["locator"] == "JO42AB"
    assert c.get("/api/admin/cps").json()["own_locator"] == "JO42AB"


def test_api_requires_login():
    c, _ = make_client()
    assert c.get("/api/admin/cps").status_code == 401
    assert c.post("/api/admin/sa818/op", json={"op": "afu", "confirm": True}).status_code == 401


def test_ui_menu_switch_and_page_present():
    root = Path(__file__).resolve().parents[1]
    js = (root / "n8gateway/web/static/gateway.js").read_text()
    assert "'sa818', 'cps', 'sound'" in js and "opSwitchMount($('#adminNav'))" in js
    html = (root / "n8gateway/web/templates/index.html").read_text()
    assert html.index("/static/gateway-cps.js") < html.index("/static/gateway.js?")
    cjs = (root / "n8gateway/web/static/gateway-cps.js").read_text()
    assert "onclick=\"" not in cjs and "DMR" in cjs                     # strenge CSP: keine Inline-Handler
