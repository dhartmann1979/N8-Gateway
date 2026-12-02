"""Platinen: Erkennung aus dem Device-Tree-Modell, Pinbelegung und Vorbelegung – gleich wie im Image-Builder (image/boards.json)."""
import json
import pathlib
import subprocess
import unittest

from n8gateway.radio import control

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "image" / "boards.json").read_text(encoding="utf-8"))


class BoardKeyTest(unittest.TestCase):
    MODELS = {
        "Xunlong Orange Pi Zero": "opi-zero",
        "OrangePi Zero3": "opi-zero3",
        "Orange Pi Zero2": "opi-zero3",
        "FriendlyARM NanoPi NEO": "nanopi-neo",
        "FriendlyElec NanoPi NEO2": "nanopi-neo2",
        "FriendlyElec NanoPi NEO2 Black": "nanopi-neo2",
        "Radxa ROCK Pi S": "rockpi-s",
        "Rockchip RK3308 Rock Pi S": "rockpi-s",
        "Rockchip RK3288 Asus Tinker Board S": "tinker",
        "Raspberry Pi 4 Model B Rev 1.4": "rpi",
        "Pine64 Something": "other",
    }

    def test_python(self):
        for model, key in self.MODELS.items():
            self.assertEqual(control.board_key(model), key, model)

    def test_installer_gleich(self):
        """detect_board() in install.sh muss dieselben Schlüssel liefern wie board_key()."""
        src = (ROOT / "install.sh").read_text(encoding="utf-8")
        start = src.index("detect_board() {")
        fn = src[start:src.index("\n}\n", start) + 3]
        for model, key in self.MODELS.items():
            script = fn.replace("tr -d '\\0' 2>/dev/null </proc/device-tree/model || uname -m", f"echo '{model}'") + "\ndetect_board; echo $BOARD"
            out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(out, key, model)


class CatalogMatchTest(unittest.TestCase):
    def test_jede_platine_des_builders_bekannt(self):
        for b in CATALOG["boards"]:
            self.assertIn(b["gateway_board"], control.BOARDS, b["id"])

    def test_ptt_und_squelch_gleich_wie_im_builder(self):
        for b in CATALOG["boards"]:
            key = b["gateway_board"]
            preset = control.BOARD_PRESETS.get(key)
            if not preset or b["id"] in ("opi-zero2",):
                continue
            pins = {p[0]: p[1] for p in control.BOARDS[key]["pins"]}
            use = {p.get("use"): p["pin"] for p in b["pins"] if p.get("use") in ("ptt", "sql")}
            self.assertEqual(pins[use["ptt"]], preset["radio"]["gpio_ptt_line"], b["id"])
            self.assertEqual(pins[use["sql"]], preset["radio"]["gpio_cos_line"], b["id"])
            self.assertEqual(preset["sa818"]["port"], b["uart"], b["id"])

    def test_neue_platinen_mit_vorbelegung(self):
        for key in ("nanopi-neo", "nanopi-neo2", "rockpi-s"):
            p = control.board_preset(key)
            self.assertTrue(p["radio"]["gpio_ptt_invert"], key)
            self.assertIn("display", p)
        rps = control.BOARD_PRESETS["rockpi-s"]
        lines = {p[0]: p for p in control.BOARDS["rockpi-s"]["pins"]}
        self.assertIn("gpiochip2", lines[12][2])
        self.assertIn("gpiochip2", lines[16][2])
        self.assertEqual(rps["radio"]["gpio_chip"], "gpiochip2")
        self.assertEqual(rps["display"]["gpio_chip"], "gpiochip0")


if __name__ == "__main__":
    unittest.main()
