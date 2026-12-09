# 📘 N8 Gateway – Paso a paso

<sub>Idioma: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · [🇧🇪 Français (Belgique)](../fr-BE/README.md) · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · **🇪🇸 Español**</sub>

N8 Gateway conecta una radio o un módulo SA818 con una sala FRN. Esta guía te lleva desde la tarjeta SD vacía hasta la pasarela en marcha.

> ⚠️ **¡Nunca transmitas sin antena!** Conecta una antena o una carga ficticia de 50 Ω antes de la primera transmisión.

## Contenido

1. [Instalar](#1-instalar)
2. [Iniciar sesión y fijar contraseña](#2-iniciar-sesión-y-fijar-contraseña)
3. [Confirmar el cartel de aviso](#3-confirmar-el-cartel-de-aviso)
4. [Asistente de configuración](#4-asistente-de-configuración)
5. [SA818: canal o frecuencia de radioaficionado](#5-sa818-canal-o-frecuencia-de-radioaficionado)
6. [Configurar la pantalla](#6-configurar-la-pantalla)
7. [Vista en directo](#7-vista-en-directo)
8. [Actualizar](#8-actualizar)
9. [Copia de seguridad](#9-copia-de-seguridad)
10. [Asignación de pines y LED de estado](#10-asignación-de-pines-y-led-de-estado)
11. [Ajustar el audio](#11-ajustar-el-audio)

## 1. Instalar

**Lo más fácil:** con el **N8 Gateway Image-Builder** (Windows, macOS, Linux): elegir la placa, introducir Wi-Fi y contraseña, crear la imagen, grabarla con Raspberry Pi Imager, conectar la antena, encender y esperar 15–30 minutos. Detalles con imágenes (en alemán): [imagen lista](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Novedad en 1.0.0:** en el paso **Wiring** (cableado) el builder muestra para cada placa un esquema de cómo conectar el SA818, el audio y la pantalla – también como imagen para imprimir.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**A mano:** Graba DietPi en la tarjeta SD, completa la configuración inicial e instala `git`. Después:

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

El instalador comprueba primero la **red** (con dietpi-config si hace falta), activa **UART, I2C y SPI**, crea el servicio y al final muestra la dirección, p. ej. `http://192.168.1.50/`. Si se activaron interfaces, reinicia una vez.

## 2. Iniciar sesión y fijar contraseña

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Iniciar sesión y fijar contraseña" width="60%"></p>

Arriba a la derecha **🔐 Iniciar sesión** con **n8schicht / n8schicht**. La interfaz web pide enseguida una contraseña propia (mínimo 8 caracteres).

## 3. Confirmar el cartel de aviso

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Confirmar el cartel de aviso" width="90%"></p>

Mientras no se confirme una antena, la página muestra el **cartel de aviso** rojo y la pasarela no transmite. Conecta primero la antena o la carga ficticia y luego confirma. Al lado, **🧭 Iniciar configuración** abre el asistente.

Tras confirmar, el cartel se reduce a una **barra amarilla estrecha** («¡Nunca transmitir sin antena! ✅ Antena confirmada»). Si se retira la confirmación en 📡 SA818, vuelve enseguida el cartel grande.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Asistente de configuración

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Asistente de configuración" width="60%"></p>

El asistente pregunta en seis pasos: **módulo de radio** (SA818 70 cm o 2 m, 🔎 la búsqueda lee el firmware), **canal**, **interfaz** (PTT/squelch por GPIO, CM108 o serie), cuenta **FRN** y al final un resumen con **Guardar e iniciar**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Asistente de configuración" width="60%"></p>

## 5. SA818: canal o frecuencia de radioaficionado

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818: canal o frecuencia de radioaficionado" width="90%"></p>

En **⚙️ Admin → 📻 SA818** viene preseleccionado **sin licencia**: lista de canales **PMR446** (70 cm) o **Freenet** (2 m). El modo **radioaficionado** ofrece un deslizador de frecuencia y entrada directa (144–146 / 430–440 MHz). CTCSS/DCS, squelch, volumen y filtros se ajustan por separado. En cada arranque la pasarela comprueba el módulo y solo lo reescribe si hay diferencias.

**Novedad en 1.8.0 – SA868S:** Si el módulo informa un firmware como `SA868S_V1.0`, aparece arriba **🧩 Detectado: SA868S**. En modo radioaficionado se elige la **potencia de emisión** (baja / alta ≈ 2 W; sin licencia siempre baja) en lugar del ancho de canal (fijo 12,5 kHz), los filtros siguen la hoja de datos del SA868S y **📶 Escuchar canales** muestra qué canales están ocupados (no se transmite). Todas las funciones extra del SA868S proceden de la hoja de datos NiceRF SA868S V1.7 y están marcadas como **«sin probar en hardware»**.

## 6. Configurar la pantalla

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Configurar la pantalla" width="90%"></p>

En **🖥️ Pantalla → Hardware** elige controlador (p. ej. SSD1306, SH1107, ST7789, ILI9341), bus y tamaño. En **🎨 Estilo y aspecto** colores, fuente y disposición – la vista previa se actualiza al instante.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Vista en directo

<p align="center"><img src="../../screenshots/live-funk.png" alt="Vista en directo" width="90%"></p>

La pestaña **Live** muestra quién habla (FRN o radio), niveles, espectro de audio, intensidad de señal y últimos escuchados.

## 8. Actualizar

<p align="center"><img src="../../screenshots/admin-update.png" alt="Actualizar" width="90%"></p>

**⚙️ Admin → 🖥️ Sistema → ⬆️ Actualización**: la pasarela busca actualizaciones cada hora. **Actualizar ahora** la instala; si la nueva versión no arranca, se restaura automáticamente la anterior.

## 9. Copia de seguridad

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Copia de seguridad" width="90%"></p>

**💾 Copia de seguridad** descarga un archivo `.n8gbak` con todos los ajustes. En una instalación nueva el instalador ofrece restaurarlo.

## 10. Asignación de pines y LED de estado

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Asignación de pines y LED de estado" width="90%"></p>

En **📻 Radio e interfaz**, **📌 Aplicar asignación de pines** ajusta los pines: Orange Pi Zero con **VoltNode** (PTT pin 12, squelch pin 26, SA818 en `/dev/ttyS1`) o Raspberry Pi. Cada pin sigue siendo configurable. En **💡 LED de estado** cada uno de los 8 LED recibe una función (en marcha, TX, RX, FRN, RS232, CM108, error …), un pin GPIO y su lógica; **💡 Prueba** lo enciende 3 s. La vista en directo muestra los mismos LED.

## 11. Ajustar el audio

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

En **🔊 Audio**, elige la tarjeta de sonido (🍊 códec del Orange Pi o 🎧 CM108) y pulsa **⭐ Ajuste recomendado**: los controles importantes quedan bien y la escucha de retorno se apaga. Luego deja que alguien hable en la frecuencia y pulsa **🎯 Medir 6 s**: el gateway propone el nivel de captura adecuado y **✔ Aplicar** lo ajusta. **⏺ Grabar 5 s y escuchar** reproduce el audio de la radio en el navegador, **🔈 Tono de prueba sin PTT** comprueba la salida. Todo se guarda y se vuelve a aplicar al arrancar. Si aún pone «default», la página propone la tarjeta adecuada; conectar y desconectar se detecta solo. **🔍 Detectar canal** averigua si la radio está en el canal izquierdo o derecho. El **espectro** muestra al ajustar si pasa el CTCSS (por debajo de 300 Hz) y dónde está la voz.

La página es una **mesa de mezclas**: mueve los faders, **REC** bajo *Desde la radio* debe encenderse en rojo (la tarjeta graba), **MUTE** (amarillo) silencia una vía y los **vúmetros** muestran entrada y salida en directo.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**¿Tic cada segundo?** Corregido en 1.13.0: al recibir, el S-metro consulta el SA818 solo **una vez al abrir el squelch** (en silencio) – antes cada segundo, y cada consulta sonaba en el audio. Ajuste: 📡 SA818 → *S-Meter bei Empfang*.

## 12. Configurar el Wi-Fi (desde 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

En **⚙️ Admin → 🌐 Red, puertos y dominios → 📶 Wi-Fi** pulsa **🔍 Buscar redes**, luego **📶 Conectar** en la red e introduce la contraseña. **⭐ Perfiles Wi-Fi** gestiona varias redes: crear, editar, borrar, ordenar con ▲ ▼ y **Automático** por perfil. La pasarela se conecta sola al perfil más alto al alcance; **📶 Cambiar** cambia al momento. Si una conexión falla, restaura sola la configuración anterior en aprox. 1½ minutos – la LAN no se toca nunca. En el Orange Pi Zero la página muestra también el controlador XR819 y su vigilante.

## 13. CPS: libre de licencia ⇄ radioaficionado, canales y perfiles (desde 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

Arriba del **menú admin**, **Modo de radio: 🆓 Libre de licencia | 🎓 Radioaficionado** conmuta – libre de licencia = PMR446 (70 cm, máx. 500 mW PRA) o Freenet (2 m, máx. 1 W PRA); radioaficionado solo con licencia. En **⚙️ Admin → 🗂️ CPS – canales y perfiles** la página muestra los **niveles de potencia del módulo** (SA868S: bajo/alto por software, SA818: pin H/L en la placa) y bloquea lo que supera el límite. La **memoria de canales** guarda el ajuste actual e importa CHIRP-CSV, CSV o JSON (RepeaterMap, con vista previa; los repetidores digitales se omiten, el módulo solo hace FM). Los **perfiles** guardan los ajustes básicos, **⭐** = preajuste, **⬇️** exporta como archivo. **Planes de banda**: plan IARU integrado, propios en CSV/JSON.

---

Todos los ajustes en detalle: [Manual (alemán)](../../HANDBUCH.md) · Problemas: [Solución de problemas (alemán)](../../FEHLERSUCHE.md)
