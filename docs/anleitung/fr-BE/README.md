# 📘 N8 Gateway – Pas à pas

<sub>Langue: [🇩🇪 Deutsch](../de/README.md) · [🇬🇧 English](../en/README.md) · [🇫🇷 Français](../fr/README.md) · **🇧🇪 Français (Belgique)** · [🇭🇺 Magyar](../hu/README.md) · [🇸🇪 Svenska](../sv/README.md) · [🇳🇱 Nederlands](../nl/README.md) · [🇮🇹 Italiano](../it/README.md) · [🇪🇸 Español](../es/README.md)</sub>

N8 Gateway relie une radio ou un module SA818 à un salon FRN. Ce guide vous accompagne de la carte SD vierge jusqu’à la passerelle en service.

> ⚠️ **Ne jamais émettre sans antenne !** Branchez une antenne ou une charge fictive 50 Ω avant la première émission.

## Sommaire

1. [Installer](#1-installer)
2. [Se connecter et choisir un mot de passe](#2-se-connecter-et-choisir-un-mot-de-passe)
3. [Confirmer le panneau d’avertissement](#3-confirmer-le-panneau-davertissement)
4. [Assistant de configuration](#4-assistant-de-configuration)
5. [SA818 : canal ou fréquence radioamateur](#5-sa818--canal-ou-fréquence-radioamateur)
6. [Configurer l’écran](#6-configurer-lécran)
7. [Vue en direct](#7-vue-en-direct)
8. [Mettre à jour](#8-mettre-à-jour)
9. [Sauvegarder](#9-sauvegarder)
10. [Brochage et LED d’état](#10-brochage-et-led-détat)
11. [Régler l’audio](#11-régler-laudio)

## 1. Installer

**Le plus simple :** avec le **N8 Gateway Image-Builder** (Windows, macOS, Linux) : choisir la carte, encoder Wi-Fi et mot de passe, créer l'image, l'écrire avec Raspberry Pi Imager, brancher l'antenne, allumer et patienter 15 à 30 minutes. Détails avec images (en allemand) : [image prête](../../IMAGE.md).

<p align="center"><img src="../../screenshots/image-builder/en-platine.png" alt="N8 Gateway Image-Builder" width="80%"></p>

**Nouveau en 1.0.0 :** à l’étape **Wiring** (câblage), le builder affiche pour chaque carte un schéma de raccordement du SA818, de l’audio et de l’écran – aussi en image à imprimer.

<p align="center"><img src="../../screenshots/image-builder/en-verdrahtung.png" alt="N8 Gateway Image-Builder – Verdrahtung" width="80%"></p>

**À la main :** Copiez DietPi sur la carte SD, terminez la configuration initiale et installez `git`. Ensuite :

```bash
apt-get install -y git
git clone https://github.com/dhartmann1979/N8-Gateway.git
cd N8-Gateway
sudo ./install.sh
```

L’installateur vérifie d’abord le **réseau** (avec dietpi-config si besoin), active **UART, I2C et SPI**, crée le service et affiche l’adresse, p. ex. `http://192.168.1.50/`. Si des interfaces ont été activées, redémarrez une fois.

## 2. Se connecter et choisir un mot de passe

<p align="center"><img src="../../screenshots/anmeldung.png" alt="Se connecter et choisir un mot de passe" width="60%"></p>

En haut à droite **🔐 Connexion** avec **n8schicht / n8schicht**. L’interface demande aussitôt votre propre mot de passe (8 caractères minimum).

## 3. Confirmer le panneau d’avertissement

<p align="center"><img src="../../screenshots/banner-antenne-assistent.png" alt="Confirmer le panneau d’avertissement" width="90%"></p>

Tant qu’aucune antenne n’est confirmée, la page affiche le **panneau d’avertissement** rouge et la passerelle n’émet pas. Branchez d’abord l’antenne ou la charge, puis confirmez. À côté, **🧭 Lancer la configuration** ouvre l’assistant.

Une fois confirmé, le panneau devient une **fine barre jaune** (« Ne jamais émettre sans antenne ! ✅ Antenne confirmée »). Si la confirmation est retirée sous 📡 SA818, le grand panneau revient aussitôt.

<p align="center"><img src="../../screenshots/antenne-leiste-bestaetigt.png" alt="✅" width="90%"></p>

## 4. Assistant de configuration

<p align="center"><img src="../../screenshots/assistent-2.png" alt="Assistant de configuration" width="60%"></p>

L’assistant demande en six étapes : **module radio** (SA818 70 cm ou 2 m, 🔎 la recherche lit le firmware), **canal**, **interface** (PTT/squelch via GPIO, CM108 ou série), compte **FRN** et enfin un résumé avec **Enregistrer et démarrer**.

<p align="center"><img src="../../screenshots/assistent-3.png" alt="Assistant de configuration" width="60%"></p>

## 5. SA818 : canal ou fréquence radioamateur

<p align="center"><img src="../../screenshots/admin-sa818.png" alt="SA818 : canal ou fréquence radioamateur" width="90%"></p>

Sous **⚙️ Admin → 📻 SA818**, le mode **sans licence** est préréglé : liste **PMR446** (70 cm) ou **Freenet** (2 m). Le mode **radioamateur** propose un curseur de fréquence et la saisie directe (144–146 / 430–440 MHz). CTCSS/DCS, squelch, volume et filtres se règlent séparément. À chaque démarrage, la passerelle vérifie le module et ne le réécrit qu’en cas d’écart.

**Nouveau en 1.8.0 – SA868S :** si le module indique un firmware comme `SA868S_V1.0`, **🧩 Détecté : SA868S** apparaît en haut. En mode radioamateur, on choisit alors la **puissance d’émission** (basse / haute ≈ 2 W ; sans licence toujours basse) au lieu de la largeur de canal (fixe 12,5 kHz), les filtres suivent la fiche technique du SA868S et **📶 Écouter les canaux** montre quels canaux sont occupés (rien n’est émis). Toutes les fonctions SA868S viennent de la fiche technique NiceRF SA868S V1.7 et sont marquées **« non testé sur le matériel »**.

## 6. Configurer l’écran

<p align="center"><img src="../../screenshots/admin-display-stil.png" alt="Configurer l’écran" width="90%"></p>

Sous **🖥️ Écran → Matériel**, choisissez le pilote (p. ex. SSD1306, SH1107, ST7789, ILI9341), le bus et la taille. Sous **🎨 Style et aspect**, couleurs, police et disposition – l’aperçu s’actualise aussitôt.

<p align="center"><img src="../../screenshots/display-ssd1306-128x64.png" width="30%"> <img src="../../screenshots/display-st7789-240x240.png" width="30%"></p>

## 7. Vue en direct

<p align="center"><img src="../../screenshots/live-funk.png" alt="Vue en direct" width="90%"></p>

L’onglet **Live** montre qui parle (FRN ou radio), les niveaux, le spectre audio, le signal et les dernières stations entendues.

## 8. Mettre à jour

<p align="center"><img src="../../screenshots/admin-update.png" alt="Mettre à jour" width="90%"></p>

**⚙️ Admin → 🖥️ Système → ⬆️ Mise à jour** : la passerelle cherche des mises à jour toutes les heures. **Mettre à jour** l’installe ; si la nouvelle version ne démarre pas, la précédente est restaurée automatiquement.

## 9. Sauvegarder

<p align="center"><img src="../../screenshots/admin-backup.png" alt="Sauvegarder" width="90%"></p>

**💾 Sauvegarde** télécharge un fichier `.n8gbak` avec tous les réglages. Lors d’une nouvelle installation, l’installateur propose de le restaurer.

## 10. Brochage et LED d’état

<p align="center"><img src="../../screenshots/admin-status-leds.png" alt="Brochage et LED d’état" width="90%"></p>

Sous **📻 Radio et interface**, **📌 Appliquer le brochage** règle les broches : Orange Pi Zero avec **VoltNode** (PTT broche 12, squelch broche 26, SA818 sur `/dev/ttyS1`) ou Raspberry Pi. Chaque broche reste modifiable. Sous **💡 LED d’état**, chacune des 8 LED reçoit une fonction (marche, TX, RX, FRN, RS232, CM108, erreur …), une broche GPIO et sa logique ; **💡 Test** l’allume 3 s. La vue en direct montre les mêmes LED.

## 11. Régler l’audio

<p align="center"><img src="../../screenshots/admin-audio.png" alt="Audio" width="90%"></p>

Dans **🔊 Audio**, choisis la carte son (🍊 codec de l’Orange Pi ou 🎧 CM108) et appuie sur **⭐ Réglage recommandé** : les réglages importants sont corrects et l’écoute de retour est coupée. Fais ensuite parler quelqu’un sur la fréquence et appuie sur **🎯 Mesurer 6 s** : la passerelle propose le bon niveau d’enregistrement, **✔ Appliquer** le règle. **⏺ Enregistrer 5 s et écouter** joue le son de la radio dans le navigateur, **🔈 Tonalité de test sans PTT** vérifie la sortie. Tout est enregistré et réappliqué au démarrage. S’il reste « default », la page propose la bonne carte ; le branchement et le débranchement sont détectés automatiquement. **🔍 Détecter le canal** trouve si la radio est sur le canal gauche ou droit. Le **spectre** montre pendant le réglage si le CTCSS (sous 300 Hz) passe et où se trouve la voix.

La page est une **table de mixage** : déplacez les faders, **REC** sous *Depuis la radio* doit s’allumer en rouge (la carte enregistre), **MUTE** (jaune) coupe une voie et les **VU-mètres** montrent l’entrée et la sortie en direct.

<p align="center"><img src="../../screenshots/admin-audio-spektrum.png" alt="Spektrum" width="90%"></p>

**Tic chaque seconde ?** Corrigé en 1.13.0 : en réception, le S-mètre n’interroge le SA818 qu’**une fois à l’ouverture du squelch** (coupé pendant ce temps) – avant, chaque seconde, et chaque requête claquait dans l’audio. Réglage : 📡 SA818 → *S-Meter bei Empfang*.

## 12. Configurer le Wi-Fi (dès 1.9.0)

<p align="center"><img src="../../screenshots/en-admin-wlan.png" alt="Wi-Fi" width="90%"></p>

Sous **⚙️ Admin → 🌐 Réseau, ports et domaines → 📶 Wi-Fi**, touchez **🔍 Rechercher des réseaux**, puis **📶 Connecter** sur le réseau et saisissez le mot de passe. **⭐ Profils Wi-Fi** gère plusieurs réseaux : créer, modifier, supprimer, ordre avec ▲ ▼ et **Automatique** par profil. La passerelle se connecte d’elle-même au premier profil à portée ; **📶 Basculer** change aussitôt. Si une connexion échoue, l’ancien réglage revient en 1½ minute environ – le LAN n’est jamais touché. Sur l’Orange Pi Zero, la page montre aussi le pilote XR819 et sa surveillance.

## 13. CPS : sans licence ⇄ radioamateur, canaux et profils (dès 1.12.0)

<p align="center"><img src="../../screenshots/en-admin-cps.png" alt="CPS" width="90%"></p>
<p align="center"><img src="../../screenshots/menue-betriebsart-baum.png" alt="Menu" width="220"></p>

En haut du **menu admin**, **Mode radio : 🆓 Sans licence | 🎓 Radioamateur** bascule – sans licence = PMR446 (70 cm, 500 mW PAR max.) ou Freenet (2 m, 1 W PAR max.) ; radioamateur seulement avec licence. Sous **⚙️ Admin → 🗂️ CPS – canaux et profils**, la page montre les **niveaux de puissance du module** (SA868S : bas/haut par logiciel, SA818 : broche H/L) et bloque ce qui dépasse la limite. La **mémoire des canaux** enregistre le réglage actuel et importe CHIRP-CSV, CSV ou JSON (RepeaterMap, avec aperçu ; relais numériques ignorés, le module ne fait que la FM). Les **profils** sauvegardent les réglages de base, **⭐** fixe le préréglage, **⬇️** l’exporte en fichier. **Plans de bande** : plan IARU intégré, les vôtres en CSV/JSON.

---

Tous les réglages en détail : [Manuel (allemand)](../../HANDBUCH.md) · Problèmes : [Dépannage (allemand)](../../FEHLERSUCHE.md)
