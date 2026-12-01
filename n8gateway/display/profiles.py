"""Display-Vorlagen von 0,91″ bis 10,1″: ein Klick im Adminbereich setzt Treiber, Anschluss, Größe und Versatz.

Jede Vorlage beschreibt ein im Handel übliches Modul. ``set`` sind die Werte, die in die Einstellungen ``display``
übernommen werden; alles andere (Pins, Stil) bleibt, wie es ist. Die Vorlagen sind nach Diagonale sortiert und dienen
auch als Liste für die Beispielbilder (``tools/display_examples.py``) und die Galerie im Adminbereich.

Werte für Versatz/Farbreihenfolge stammen aus Datenblättern und gängigen Beispielen – nicht jedes Modul ist an echter
Hardware geprüft. Ist das Bild verschoben oder sind Rot und Blau vertauscht, hilft „Versatz“ bzw. „BGR“ unter Hardware.
"""
from __future__ import annotations

# Gruppen für die Auswahlliste
GROUPS = {
    "char": "🔤 Zeichen-LCD (I2C, 2 oder 4 Zeilen)",
    "oled": "⚫ OLED (I2C/SPI)",
    "tft": "🟦 TFT-LCD (SPI)",
    "big": "🖥️ Große Displays (Framebuffer: SPI-Kerneltreiber, HDMI, DSI)",
}

PROFILES: list[dict] = [
    # ---------------------------------------------------------------- Zeichen-LCDs (HD44780 + PCF8574-Rucksack)
    {"id": "lcd0802", "group": "char", "inch": 1.9, "title": "LCD 8×2 (HD44780, I2C-Adapter)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 8, "height": 2, "i2c_address": "0x27"}},
    {"id": "lcd1602", "group": "char", "inch": 2.6, "title": "LCD 16×2 „1602“ (HD44780, I2C-Adapter PCF8574)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 16, "height": 2, "i2c_address": "0x27"}},
    {"id": "lcd2002", "group": "char", "inch": 3.3, "title": "LCD 20×2 (HD44780, I2C-Adapter)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 20, "height": 2, "i2c_address": "0x27"}},
    {"id": "lcd1604", "group": "char", "inch": 2.9, "title": "LCD 16×4 (HD44780, I2C-Adapter)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 16, "height": 4, "i2c_address": "0x27"}},
    {"id": "lcd2004", "group": "char", "inch": 3.8, "title": "LCD 20×4 „2004“ (HD44780, I2C-Adapter PCF8574)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 20, "height": 4, "i2c_address": "0x27"}},
    {"id": "lcd4002", "group": "char", "inch": 6.0, "title": "LCD 40×2 (HD44780, I2C-Adapter)",
     "set": {"driver": "hd44780", "bus": "i2c", "width": 40, "height": 2, "i2c_address": "0x27"}},
    # ---------------------------------------------------------------- OLED
    {"id": "oled091", "group": "oled", "inch": 0.91, "title": "0,91″ OLED 128×32 (SSD1306, I2C)",
     "set": {"driver": "ssd1306", "bus": "i2c", "width": 128, "height": 32, "i2c_address": "0x3C"}},
    {"id": "oled095c", "group": "oled", "inch": 0.95, "title": "0,95″ Farb-OLED 96×64 (SSD1331, SPI)",
     "set": {"driver": "ssd1331", "bus": "spi", "width": 96, "height": 64}},
    {"id": "oled096", "group": "oled", "inch": 0.96, "title": "0,96″ OLED 128×64 (SSD1306, I2C)",
     "set": {"driver": "ssd1306", "bus": "i2c", "width": 128, "height": 64, "i2c_address": "0x3C"}},
    {"id": "oled096spi", "group": "oled", "inch": 0.96, "title": "0,96″ OLED 128×64 (SSD1306, SPI, 7 Pins)",
     "set": {"driver": "ssd1306", "bus": "spi", "width": 128, "height": 64}},
    {"id": "oled13", "group": "oled", "inch": 1.3, "title": "1,3″ OLED 128×64 (SH1106, I2C)",
     "set": {"driver": "sh1106", "bus": "i2c", "width": 128, "height": 64, "i2c_address": "0x3C"}},
    {"id": "oled15", "group": "oled", "inch": 1.5, "title": "1,5″ OLED 128×128 Graustufen (SSD1327, I2C)",
     "set": {"driver": "ssd1327", "bus": "i2c", "width": 128, "height": 128, "i2c_address": "0x3D"}},
    {"id": "oled15sh", "group": "oled", "inch": 1.5, "title": "1,5″ OLED 128×128 (SH1107, I2C)",
     "set": {"driver": "sh1107", "bus": "i2c", "width": 128, "height": 128, "i2c_address": "0x3C"}},
    {"id": "oled15c", "group": "oled", "inch": 1.5, "title": "1,5″ Farb-OLED 128×128 (SSD1351, SPI)",
     "set": {"driver": "ssd1351", "bus": "spi", "width": 128, "height": 128}},
    {"id": "oled242", "group": "oled", "inch": 2.42, "title": "2,42″ OLED 128×64 (SSD1309, I2C/SPI)",
     "set": {"driver": "ssd1309", "bus": "spi", "width": 128, "height": 64}},
    {"id": "oled312", "group": "oled", "inch": 3.12, "title": "3,12″ OLED 256×64 Graustufen (SSD1322, SPI)",
     "set": {"driver": "ssd1322", "bus": "spi", "width": 256, "height": 64}},
    # ---------------------------------------------------------------- SPI-TFT (luma.lcd)
    {"id": "tft096", "group": "tft", "inch": 0.96, "title": "0,96″ IPS 160×80 (ST7735S, SPI)",
     "set": {"driver": "st7735", "bus": "spi", "width": 160, "height": 80, "h_offset": 1, "v_offset": 26, "bgr": True,
             "invert_lcd": True}},
    {"id": "tft114", "group": "tft", "inch": 1.14, "title": "1,14″ IPS 240×135 (ST7789, SPI)",
     "set": {"driver": "st7789", "bus": "spi", "width": 240, "height": 135, "h_offset": 40, "v_offset": 53}},
    {"id": "tft13", "group": "tft", "inch": 1.3, "title": "1,3″ IPS 240×240 (ST7789, SPI)",
     "set": {"driver": "st7789", "bus": "spi", "width": 240, "height": 240, "h_offset": 0, "v_offset": 0}},
    {"id": "tft144", "group": "tft", "inch": 1.44, "title": "1,44″ TFT 128×128 (ST7735, SPI)",
     "set": {"driver": "st7735", "bus": "spi", "width": 128, "height": 128, "h_offset": 2, "v_offset": 1}},
    {"id": "tft169", "group": "tft", "inch": 1.69, "title": "1,69″ IPS 280×240 (ST7789, SPI)",
     "set": {"driver": "st7789", "bus": "spi", "width": 280, "height": 240, "h_offset": 20, "v_offset": 0}},
    {"id": "tft18", "group": "tft", "inch": 1.8, "title": "1,8″ TFT 160×128 (ST7735, SPI)",
     "set": {"driver": "st7735", "bus": "spi", "width": 160, "height": 128, "h_offset": 0, "v_offset": 0}},
    {"id": "tft19", "group": "tft", "inch": 1.9, "title": "1,9″ IPS 320×170 (ST7789, SPI)",
     "set": {"driver": "st7789", "bus": "spi", "width": 320, "height": 170, "h_offset": 0, "v_offset": 35}},
    {"id": "tft20", "group": "tft", "inch": 2.0, "title": "2,0″ IPS 320×240 (ST7789, SPI)",
     "set": {"driver": "st7789", "bus": "spi", "width": 320, "height": 240, "h_offset": 0, "v_offset": 0}},
    {"id": "tft24", "group": "tft", "inch": 2.4, "title": "2,4″ TFT 320×240 (ILI9341, SPI)",
     "set": {"driver": "ili9341", "bus": "spi", "width": 320, "height": 240}},
    {"id": "tft28", "group": "tft", "inch": 2.8, "title": "2,8″ TFT 320×240 (ILI9341, SPI)",
     "set": {"driver": "ili9341", "bus": "spi", "width": 320, "height": 240}},
    {"id": "tft32", "group": "tft", "inch": 3.2, "title": "3,2″ TFT 320×240 (ILI9341, SPI)",
     "set": {"driver": "ili9341", "bus": "spi", "width": 320, "height": 240}},
    {"id": "tft35", "group": "tft", "inch": 3.5, "title": "3,5″ TFT 480×320 (ILI9486, SPI – z. B. „3.5inch RPi LCD (A)“)",
     "set": {"driver": "ili9486", "bus": "spi", "width": 480, "height": 320, "spi_speed_hz": 16000000}},
    {"id": "tft35b", "group": "tft", "inch": 3.5, "title": "3,5″ TFT 480×320 (ILI9488, SPI)",
     "set": {"driver": "ili9488", "bus": "spi", "width": 480, "height": 320, "spi_speed_hz": 24000000}},
    # ---------------------------------------------------------------- Framebuffer (Kernel zeichnet: fbtft/mipi-dbi, HDMI, DSI)
    {"id": "fb40", "group": "big", "inch": 4.0, "title": "4,0″ IPS 480×320 (ST7796, SPI über Kerneltreiber → /dev/fb1)",
     "set": {"driver": "fbdev", "bus": "fb", "width": 480, "height": 320, "fb_device": "/dev/fb1"}},
    {"id": "fb50", "group": "big", "inch": 5.0, "title": "5″ HDMI 800×480",
     "set": {"driver": "fbdev", "bus": "fb", "width": 800, "height": 480, "fb_device": "/dev/fb0"}},
    {"id": "fb70dsi", "group": "big", "inch": 7.0, "title": "7″ DSI 800×480 (offizielles Raspberry-Pi-Touch-Display)",
     "set": {"driver": "fbdev", "bus": "fb", "width": 800, "height": 480, "fb_device": "/dev/fb0"}},
    {"id": "fb70", "group": "big", "inch": 7.0, "title": "7″ HDMI 1024×600",
     "set": {"driver": "fbdev", "bus": "fb", "width": 1024, "height": 600, "fb_device": "/dev/fb0"}},
    {"id": "fb101", "group": "big", "inch": 10.1, "title": "10,1″ HDMI 1280×800",
     "set": {"driver": "fbdev", "bus": "fb", "width": 1280, "height": 800, "fb_device": "/dev/fb0"}},
]

BY_ID = {p["id"]: p for p in PROFILES}


def find(o: dict) -> str:
    """Welche Vorlage passt zu den aktuellen Einstellungen? (für die Vorauswahl im Adminbereich, sonst \"\")."""
    if o.get("profile") in BY_ID:
        p = BY_ID[o["profile"]]
        if all(o.get(k) == v for k, v in p["set"].items() if k in ("driver", "width", "height")):
            return p["id"]
    for p in PROFILES:
        if all(o.get(k) == v for k, v in p["set"].items() if k in ("driver", "width", "height", "bus")):
            return p["id"]
    return ""
