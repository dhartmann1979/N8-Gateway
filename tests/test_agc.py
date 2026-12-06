"""Klangaufbereitung: AGC regelt leise und laute Quellen auf den Zielpegel, Limiter hält die Decke, Pausen werden nicht
hochgezogen, Mitten-/Höhenanhebung vor dem Encoder übersteuert nicht."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from n8gateway.audio.agc import AGC, ToneEQ, chain_from, to_f  # noqa: E402
from n8gateway.db import DEFAULTS  # noqa: E402

T = np.arange(16000) / 8000


def _run(chain, x):
    pcm = x.astype("<i2").tobytes()
    out = b"".join(chain.process(pcm[i:i + 320]) for i in range(0, len(pcm), 320))
    return np.frombuffer(out, "<i2").astype(float)


def _rms_db(a):
    return 20 * np.log10(np.sqrt(np.mean(a * a)) / 32768 + 1e-12)


def test_agc_levels_and_limiter():
    a = DEFAULTS["audio"]
    for net in ("frn", "radio"):
        for amp in (600, 3000, 30000):                 # −35, −21, −1 dBFS Spitze
            c = chain_from(a, net, "in")
            y = _run(c, np.sin(2 * np.pi * 700 * T) * amp)
            tail = y[8000:]
            assert abs(_rms_db(tail) - a["in_target_dbfs"]) < 4, (net, amp, _rms_db(tail))
            assert np.max(np.abs(y)) <= 32767 * 10 ** (a["limiter_dbfs"] / 20) + 2


def test_gate_keeps_noise_down():
    c = chain_from(DEFAULTS["audio"], "radio", "in")
    y = _run(c, np.random.default_rng(1).normal(0, 40, 16000))
    assert _rms_db(y) < -50


def test_eq_is_continuous_and_pre_lift_safe():
    eq = ToneEQ(120, 3, 2200, 2, 3000)
    x = np.sin(2 * np.pi * 3000 * T) * 8000
    whole = eq.process_f(x.copy())
    eq2 = ToneEQ(120, 3, 2200, 2, 3000)
    parts = np.concatenate([eq2.process_f(x[i:i + 160].copy()) for i in range(0, len(x), 160)])
    assert np.allclose(whole, parts)                  # keine Knackser an den Rahmengrenzen
    assert _rms_db(whole[4000:]) > _rms_db(x) + 1.5   # Mitten/Höhen angehoben
    y = _run(chain_from(DEFAULTS["audio"], "frn", "in"), np.sin(2 * np.pi * 3200 * T) * 32000)
    assert np.max(np.abs(y)) <= 32767 * 10 ** (DEFAULTS["audio"]["limiter_dbfs"] / 20) + 2   # Höhenanhebung übersteuert nicht


def test_agc_reset_per_talk():
    g = AGC()
    g.process_f(to_f((np.sin(2 * np.pi * 500 * T) * 300).astype("<i2").tobytes()))
    assert g.gain_db > 5
    g.reset()
    assert g.gain_db == 0


def test_brummfilter_senden_4_ordnung():
    """1.10.0: Zum Sender (radio out) und vom Funkgerät (radio in) Hochpass 300 Hz mit 24 dB/Oktave – 100 Hz Brummen
    mindestens 30 dB leiser, Sprache (1 kHz) fast unverändert."""
    a = dict(DEFAULTS["audio"], agc_out_radio=False, agc_in_radio=False)
    for d in ("out", "in"):
        c = chain_from(a, "radio", d)
        hum = _run(c, np.sin(2 * np.pi * 100 * T) * 8000)[4000:]
        voice = _run(chain_from(a, "radio", d), np.sin(2 * np.pi * 1000 * T) * 8000)[4000:]
        ref = _rms_db(np.sin(2 * np.pi * 100 * T) * 8000)
        assert ref - _rms_db(hum) > 30, d
        assert abs(ref - _rms_db(voice)) < 1, d
    assert not chain_from(dict(a, radio_out_hpf_hz=0), "radio", "out")


def test_keine_doppelte_agc_hebt_brummen_nicht_zweimal():
    """Leises Brummen (−45 dBFS) liegt unter der Torschwelle (−42): die AGC hebt es nicht an. Mit agc=False regelt der
    Eingang gar nicht (nur Filter + Limiter)."""
    a = DEFAULTS["audio"]
    assert a["agc_gate_dbfs"] == -42.0
    hum = np.sin(2 * np.pi * 400 * T) * 32768 * 10 ** (-42 / 20)        # RMS ≈ −45 dBFS
    c = chain_from(a, "frn", "in")
    y = _run(c, hum)[4000:]
    assert _rms_db(y) < _rms_db(hum) + 4          # Präsenz/Höhen ein paar dB, aber kein AGC-Hub (+15 dB)
    c2 = chain_from(a, "frn", "in")
    pcm = (np.sin(2 * np.pi * 700 * T) * 600).astype("<i2").tobytes()
    out = np.frombuffer(b"".join(c2.process(pcm[i:i + 320], agc=False) for i in range(0, len(pcm), 320)), "<i2").astype(float)
    assert abs(_rms_db(out[4000:]) - _rms_db(np.sin(2 * np.pi * 700 * T) * 600)) < 4     # nicht auf −20 gezogen
