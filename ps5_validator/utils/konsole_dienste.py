# -*- coding: utf-8 -*-
"""Welche Dienste laufen gerade auf der Konsole?

Die haeufigste Ursache, wenn etwas mit der PS5 nicht klappt, ist banal: Das
Payload laeuft nicht. Statt das an jeder Stelle einzeln zu merken, fragt
dieses Modul alle bekannten Ports auf einmal ab und liefert eine Ampel.

Geprueft wird mit einem TCP-Verbindungsversuch. Das ist absichtlich stumpf -
wer die Verbindung annimmt, laeuft; was er danach spricht, interessiert hier
nicht. Ein Dienst kann also "laeuft" melden und trotzdem streiken; die
Gegenprobe ist immer der eigentliche Aufruf.

**Zum Port des ELF-Loaders:** Die Quellen sind sich nicht einig - das README
von elfldr 0.26 nennt 9020, ps5upload und ActRemoteLink senden an 9021, und
an der Konsole des Nutzers ist 9021 der arbeitende Port (payload_versand).
Beide stehen im Katalog; welcher antwortet, sagt die Abfrage.

Das Modul bindet ``i18n`` nicht ein: Es traegt nur Schluessel, die
Oberflaeche uebersetzt sie (wie ``prosperopkg.MELDUNGEN``).

Vorlage: ``konsole/dienste.py`` aus den vorbereiteten Dateien des Nutzers
(nur Standardbibliothek). Hier angepasst: Textschluessel statt fester
Beschriftungen, der Payload-Manager (8084) dazu - ueber ihn laeuft der
zweite Sendeweg -, und die Muster der mitgelieferten ELF-Dateien.
"""
from __future__ import annotations

import os
import re
import socket
import struct
import sys
import threading
import time
from dataclasses import dataclass, field

#: Wie lange auf eine Verbindung gewartet wird. Im LAN antwortet ein
#: laufender Dienst weit darunter; ist nichts da, kommt die Ablehnung
#: sofort. Der Wert greift nur bei stillen Paketverlusten.
ZEITSCHRANKE = 0.6

#: So viele Dienste fragt :func:`pruefen` hoechstens gleichzeitig - mehr, als der Katalog hat: alle auf einmal. Gemessen am
#: 19.12.2026 an der PS5 (FW 12.00, 3 Laeufe je Weise): Sie weist einen geschlossenen Port nicht ab, sondern schweigt - jeder
#: kostet die volle Zeitschranke. Mit 8 gleichzeitig dauerte die Abfrage 2,5 s statt 0,6 s, die Antworten waren bei 38
#: gleichzeitigen Verbindungen dieselben. Eine Begrenzung bringt dort nichts und kostet bei jedem Verbinden zwei Sekunden.
GLEICHZEITIG = 64

#: Wie lange nach dem Senden eines Dienst-Payloads dessen Ausgabe mitgelesen
#: wird (Sekunden Stille). Ein Dienst laeuft dauerhaft und schliesst die
#: Verbindung zu elfldr nie; mit der allgemeinen Vorgabe von 30 s wartete
#: deshalb jeder Start im Fenster "Konsole & Payloads" die vollen 30 s ab,
#: die Grundausstattung (drei Payloads) ueber anderthalb Minuten (bis zum
#: 26.09.2026). Seine Startmeldung schreibt ein Dienst sofort; ob er laeuft,
#: sagt danach :func:`warten_bis_bereit`.
LESEZEIT = 3.0

#: So viel wird von einer Versionsabfrage hoechstens gelesen. Gelesen wird
#: sonst bis zum Ende der Antwort: Ein Abbruch mitten in der Uebertragung soll
#: keinen Dienst der Konsole aus dem Tritt bringen (den ftpsrv legt ein
#: abgebrochener Download lahm). Die Antwort von "/version" hat 157 Bytes.
SEITE_HOECHSTENS = 64 * 1024


@dataclass(frozen=True)
class Dienst:
    """Ein Dienst auf der Konsole - Port, Textschluessel, Startdatei."""

    schluessel: str
    port: int
    #: Muster der mitgelieferten ELF-Datei (helloworld/), "" = keine.
    payload_muster: str = ""
    #: Muster einer mitgelieferten Datei, aus der **nur die Version** der Spalte
    #: "Version" kommt - ohne dass der Eintrag daraus gestartet wird
    #: (``payload_muster`` bleibt leer). Fuer Dienste, die das Programm bewusst
    #: nicht von selbst schickt: ShadowMount+ (laeuft ueblicherweise aus dem Autoload; auf Klick geht es),
    #: der zweite Port des ELF-Loaders (derselbe Dienst wie 9021) und DPI v2 (ein
    #: OnionHEN-Plugin, das OnionHEN selbst startet). Seit dem 05.10.2026 -
    #: vorher stand dort immer ein Strich.
    datei_muster: str = ""
    #: Pfad der Weboberflaeche, oder "" fuer keine.
    web: str = ""
    #: Port der Weboberflaeche, wenn er vom Dienstport abweicht (0 = derselbe Port).
    web_port: int = 0
    #: Nur einer aus dieser Gruppe muss laufen (die beiden Loader-Ports).
    gruppe: str = ""
    #: Sekunden, die dieser Dienst nach dem Start zum Hochkommen braucht.
    anlaufzeit: float = 1.5
    #: Dieser Dienst begruesst von sich aus (FTP: "220 ..."). Dann wird der
    #: Gruss mitgelesen - ein offener Port allein taeuscht hier.
    begruessung: bool = False
    #: Woran der laufende Dienst seine Version verraet: ein Muster mit einer
    #: Gruppe, gesucht im Gruss (``begruessung``) oder in der Antwort auf
    #: ``version_pfad``. "" = er nennt keine.
    version_muster: str = ""
    #: HTTP-Pfad, unter dem der Dienst seine Version nennt, "" = keiner.
    version_pfad: str = ""
    #: Wie ``version_pfad``, aber als ``POST`` mit leerem JSON-Objekt - so fragt die
    #: Schnittstelle von ShadowMount+ (jede Anfrage dort ist ein POST).
    version_post: str = ""
    #: Ein **Plugin**, keine eigenstaendige ELF: Pfad auf der Konsole, unter dem es
    #: liegen muss, damit sein Wirt (``plugin_wirt``) es beim Start laedt. Solche
    #: Eintraege schickt "Ausgewaehltes starten" nie an den ELF-Loader; die Seite
    #: legt sie stattdessen per FTP dorthin (Nutzer 06.10.2026, DPI v2 fuer OnionHEN).
    plugin_pfad: str = ""
    #: Das Programm auf der Konsole, das das Plugin laedt - es muss installiert sein.
    plugin_wirt: str = ""
    #: Muster der Startseite (``/``) eines **anderen** Dienstes auf demselben Port. Trifft es, gehoert der offene Port
    #: jenem, und dieser Dienst laeuft nicht. Fuer den Web-Dateimanager (8888): Seit zftpd 1.7.0 liegt dessen Seite fest
    #: auf 8888 - die Tabelle zeigte dann "Web-Dateimanager laeuft", ein Favorit wurde nie gestartet, und der Knopf der
    #: Bibliothek oeffnete die Seite von zftpd (Gesamtpruefung 28.11.2026).
    fremde_seite: str = ""
    #: Die Portabfrage hart trennen (RST statt normalem Ende). Fuer gdbsrv: Dessen Leseschleife (``gdb_getchar`` in
    #: ``src/gdb_pkt.c``, 0.9) wartet nach einem normalen Ende endlos weiter - jede Abfrage liess auf der PS5 einen Faden
    #: zurueck, der eine CPU voll belegte. Nach etwa acht Abfragen hing die Oberflaeche der PS5 70 s und wurde vom System neu
    #: gestartet (an der Konsole gemessen, 26.12.2026). Ein RST liefert dort einen Fehler, und der Faden endet.
    hart_trennen: bool = False
    #: Schalter **im Payload** (Wortlaut seiner Seite), ohne den die Weboberflaeche nur an der PS5 selbst aufgeht. "" = keiner.
    web_freigabe: str = ""

    @property
    def ist_plugin(self) -> bool:
        return bool(self.plugin_pfad)

    @property
    def name_schluessel(self) -> str:
        return "dienst.%s" % self.schluessel

    @property
    def zweck_schluessel(self) -> str:
        return "dienst.%s_zweck" % self.schluessel


#: Reihenfolge = Anzeigereihenfolge. Oben steht, was ohne alles andere nicht
#: geht: ohne ELF-Loader laesst sich nichts nachladen.
#:
#: Die Versionsquellen sind an der Konsole gemessen (26.09.2026): der ftpsrv
#: gruesst mit "220-Version: 1.16-ng-stable (built ...)", der Payload-Manager
#: antwortet auf "/version" mit "0.5.1" (seine eigene Weboberflaeche fragt
#: dort; die Startseite waere 725.540 Bytes, und Teilanfragen kennt er nicht).
#: ELF-Loader und Kernel-Protokoll haben keinen Weg dafuer; Webserver
#: ("Homebrew Launcher") und BFpilot nennen auf ihrer Startseite keine.
#: **Stand 26.12.2026:** Jede Zeile mit ``payload_muster`` ist an der Konsole (FW 12.00) ueber "Ausgewaehltes starten" gelaufen;
#: Port und Weboberflaeche stimmen. Ausgenommen Home Hider (8090 war dort belegt). "NICHT nachgemessen" bei einzelnen Zeilen gilt
#: seitdem nur noch fuer den Weg der Versionsabfrage und die Verhaltensangaben, nicht fuer Port und Seite.
KATALOG: tuple[Dienst, ...] = (
    Dienst("elfldr9021", 9021, "elfldr*.elf", gruppe="elfldr", anlaufzeit=2.5),
    # Derselbe Dienst auf dem zweiten bekannten Port: gestartet wird er ueber die
    # Zeile 9021, hier steht nur die Version der beiliegenden Datei (seit 05.10.2026).
    Dienst("elfldr9020", 9020, "", gruppe="elfldr", datei_muster="elfldr*.elf"),
    Dienst("pldmgr", 8084, "pldmgr*.elf", web="/", anlaufzeit=2.0,
           version_muster=r"^\s*v?(\d[\w.-]*)", version_pfad="/version"),
    Dienst("ftpsrv", 2121, "ftpsrv-ps5*.elf", begruessung=True,
           version_muster=r"Version:\s*([^\s(]+)"),
    Dienst("klogsrv", 3232, "klogsrv*.elf", anlaufzeit=1.0),
    # Der PKG Manager haelt zwei weitere Ports offen: 18841 (Paketstrom) und
    # 18842 (Direct Install). Beide gehoeren zum selben Payload und kommen mit
    # ihm hoch - geprueft wird deshalb nur die Weboberflaeche auf 8844.
    Dienst("pkgmgr", 8844, "pkgmgr*.elf", web="/", anlaufzeit=2.0),
    # 8888 auch die Weboberflaeche von zftpd (siehe unten): Deren Startseite heisst "zftpd" (Titel im ELF, an der Konsole
    # am 29.10.2026 gesehen) - dann gehoert der Port nicht dem Web-Dateimanager.
    Dienst("webfm", 8888, "web-file-mgr*.elf", web="/", anlaufzeit=2.0, fremde_seite=r"<title>\s*zftpd\s*</title>"),
    Dienst("garlic", 8082, "garlic-savemgr*.elf", web="/", anlaufzeit=2.0),
    Dienst("bfpilot", 5905, "bfpilot*.elf", web="/"),
    # Anlaufzeit: Beim Start meldet er seine Kachel an, und die PS5 geht dabei alle installierten Titel durch. An der Konsole
    # gemessen (62 Titel, 26.12.2026): 13,2 s bis zum offenen Port - mit der Vorgabe (6 s) stand dort immer eine Warnung.
    Dienst("websrv", 8080, "websrv-ps5*.elf", web="/", anlaufzeit=8.0),
    # Kein payload_muster (bewusst): ShadowMount+ laeuft ueblicherweise
    # dauerhaft aus dem Autoload. Ein blosser TCP-Check kann "aus, weil
    # api_bind_address=127.0.0.1" nicht von "laeuft wirklich nicht" unterscheiden -
    # deshalb kein Favorit und keine Sendung von selbst. Auf Klick schickt es der Knopf 6 und
    # seit dem 26.12.2026 auch "Ausgewaehltes starten" (Datei aus ``datei_muster``, nur wenn
    # 10101 nicht antwortet); eine zweite Instanz loest die erste geordnet ab ("[RESTART]
    # Previous instance stopped" im ELF der 1.7beta14a). Die API/Weboberflaeche lauschte bis 1.7beta7 ab Werk
    # nur auf 127.0.0.1 (seit 1.7beta8 auf 0.0.0.0); lauscht sie nur dort, ist sie von
    # diesem PC aus erst erreichbar, wenn api_bind_address in der config.ini auf die
    # PS5-Adresse oder 0.0.0.0 zeigt (ShadowMount+-Editor in "WEITERE TOOLS").
    #
    # Version seit dem 05.10.2026 (der Nutzer: "bei ShadowMount+ steht nie die Version"):
    # Ist die Schnittstelle von diesem PC aus erreichbar, nennt ShadowMount+ sie selbst -
    # ``POST /api/v1/version`` liefert ``"shadowmount_version"`` (docs/api.md). Sonst
    # (Normalfall: nur 127.0.0.1) steht die Version der beiliegenden Datei da.
    Dienst("shadowmount", 10101, web="/", datei_muster="shadowmountplus_v*.elf",
           version_muster=r'"shadowmount_version"\s*:\s*"([^"]+)"',
           version_post="/api/v1/version"),
    # Alles-in-einem-Weboberflaeche (Dateimanager, PKG-Installer, Spielstaende,
    # Payloads, Autoloader ...) - ein einzelnes ELF, startet ueblicherweise auf
    # Knopfdruck wie webfm/pkgmgr, deshalb MIT payload_muster (anders als
    # ShadowMount+ oben).
    Dienst("prosperomgr", 7070, "ProsperoMgr*.elf", web="/", anlaufzeit=2.0),
    # Port 9120 (AVA1) seit ps5upload 6.x - vorher 9113/9114. Beleg: ``payload/README.md`` und
    # ``client/src/lib/addr.ts`` (``PS5_AVA1_PORT``) des Autors, README "Quick start" (12.10.2026).
    #
    # Weboberflaeche seit 18.11.2026: "PS5Upload Minion", die Seite des Helfers auf Port 9180 (README des Autors,
    # ``payload/README.md``: ``WEBUI_PORT``). An der Konsole gemessen (ps5upload 12.6.8): Ab Werk bindet sie nur an
    # 127.0.0.1 (``webui: serving on 127.0.0.1:9180`` im Protokoll, ``webui.json`` fehlt = ``lan:false``) - fuer den
    # Browser der PS5 selbst, vom PC aus ConnectionRefused. Erst mit der Einstellung "Allow other devices on the
    # network" in Minion (schreibt ``lan:true`` nach ``/data/ps5upload/webui.json``, wirkt nach einem Neustart des
    # Helfers) lauscht sie auf 0.0.0.0, antwortet dann mit 200 (gzip, eine in sich geschlossene Seite) und hat
    # KEIN Passwort. Der Dienstport bleibt 9120, die Seite liegt auf ``web_port`` (wie bei zftpd).
    Dienst("upload", 9120, "ps5upload*.elf", web="/", web_port=9180, web_freigabe="Allow other devices on the network"),
    # --- Weitere Payloads mit Port (seit 02.10.2026) ---------------------------
    # Ports und Weboberflaechen stammen aus den Beschreibungen der Autoren und,
    # wo vorhanden, aus einer Zeichenkette im ELF selbst (CheatRunner 9999,
    # Game Compressor 5910, gdbsrv 2159); an der Konsole noch NICHT nachgemessen.
    # Bewusst nicht aufgenommen:
    # * shsrv (Telnet-Shell, 2323): startet je Verbindung einen Shell-Prozess
    #   (``elfldr_spawn`` in der Annahmeschleife) - der Statuscheck wuerde bei
    #   jeder Abfrage einen Prozess auf der Konsole erzeugen.
    # * MemDBG: sein TCP-Port ist 9020, hier der zweite Port des ELF-Loaders.
    # * garlic-worker: der Port ist nur ein Startparameter, kein Standardwert.
    # * nanoDNS: horcht auf 53, die Abfrage prueft aber nur TCP.
    # * OnionHEN (eigene Ladekette auf 9020), PIZZA-HEN (kein Port belegt) und
    #   ActRemoteLink (Remote Play ist aus dem Programm genommen).
    Dienst("cheatrunner", 9999, "CheatRunner_v*.elf", web="/", anlaufzeit=2.0),
    # Die laufende Version nennt der App Dumper selbst: ``GET /api/whb/self`` (webhb-Kern, seit 2.x) liefert
    # ``{"version":"2.10", ...}``. Aus dem Quelltext 2.10 gelesen, an der Konsole noch nicht nachgemessen.
    Dienst("appdumper", 8081, "ps5-app-dumper_v*.elf", web="/", anlaufzeit=2.0,
           version_muster=r'"version"\s*:\s*"([^"]+)"', version_pfad="/api/whb/self"),
    Dienst("gamecompressor", 5910, "game-compressor_v*.elf", web="/", anlaufzeit=2.0),
    # Seit 03.12.2026 liegt WelcomeHubActivator bei, dessen Seite ebenfalls auf 7777 liegt (Quelltext ``dev/config.h``, die Seite
    # traegt im ELF als einzige ``<title>Payload</title>``; SMPlusGui heisst "SMPlusGui by Karner"). Laeuft der Aktivator, gehoert
    # der Port ihm - aus dem ELF gelesen, an der Konsole nicht gemessen.
    Dienst("smplusgui", 7777, "SMPlusGui_v*.elf", web="/", anlaufzeit=2.0, fremde_seite=r"<title>\s*Payload\s*</title>"),
    # AriaNg steckt im ELF und liegt auf demselben Port wie die RPC-Schnittstelle.
    Dienst("aria2", 6800, "aria2-v*.elf", web="/", anlaufzeit=3.0),
    # Nur die zhttp-Fassung traegt die Weboberflaeche. Bis 1.6.0 spiegelte der HTTP-Port den FTP-Port (auf Konsolen
    # 2120); seit 1.7.0 hat die Weboberflaeche einen festen Port 8888 (README der Freigabe: "The web UI has a fixed
    # port", an der echten Konsole am 29.10.2026 gemessen: 2120 spricht nur FTP, 8888 liefert die Seite "zftpd").
    Dienst("zftpd", 2120, "zftpd-ps5-zhttp-v*.elf", web="/", web_port=8888, anlaufzeit=2.5),
    Dienst("gdbsrv", 2159, "gdbsrv-ps5_v*.elf", hart_trennen=True),
    Dienst("ps5debug", 744, "ps5debug-NG_v*.elf", anlaufzeit=2.0),
    # --- AnyPad PS5 (seit 04.10.2026) -----------------------------------------
    # Bluetooth-Controller (DualShock 4, Xbox, Switch Pro, 8BitDo ...) an der
    # PS5. Port und Weboberflaeche (koppeln, vergessen, Protokoll, beenden) aus
    # dem README des Autors (v0.5.5-beta, unveraendert in v0.6.0-beta vom
    # 06.10.2026 - das Projekt liegt seitdem auf Codeberg) und aus dem ELF
    # selbst ("deeplinkUri": "http://127.0.0.1:8095/"); an der Konsole noch
    # NICHT nachgemessen. Die
    # Seite fragt keine PIN ab. Eine zweite Instanz verhindert das Payload
    # selbst (Sperrdatei); gestartet wird hier ohnehin nur, wenn der Port zu
    # ist. Anlaufzeit geschaetzt (Bluetooth kommt mit hoch), nicht gemessen.
    Dienst("anypad", 8095, "AnyPad-PS5-*.elf", web="/", anlaufzeit=3.0),
    # --- DPI v2 (seit 05.10.2026) ----------------------------------------------
    # Paketinstaller im Browser, ein Plugin fuer OnionHEN. Auftrag des Nutzers: Was von
    # den ELFs in helloworld/ eine Weboberflaeche hat, steht in dieser Tabelle. Port
    # 12800 (WebUI) laut README des Autors (OnionBuddies/onionHEN-dpiv2-plugin), dort
    # einstellbar; der Uebertragungsport 9090 gehoert zum selben Plugin. An der Konsole
    # noch NICHT nachgemessen. Kein payload_muster (bewusst): Das Plugin liegt unter
    # /data/OnionHEN/plugins/DPIV00001.elf und wird von OnionHEN gestartet - sein
    # main() verbindet sich beim Start mit dem OnionHEN-Daemon (Quelltext main.c) -,
    # "Ausgewaehltes starten" soll es nicht ueber den ELF-Loader schicken. Aus der
    # Datei kommt nur die Version der Spalte.
    Dienst("dpiv2", 12800, web="/", datei_muster="dpiv2-*.elf",
           plugin_pfad="/data/OnionHEN/plugins/DPIV00001.elf", plugin_wirt="OnionHEN"),
    # --- PS5 Cooling & System Center - Pro (seit 05.10.2026) -------------------
    # Die eigene App des Projektinhabers (helloworld/PS5_Cooling_System_Center_v*.elf):
    # Luefter- und Temperatursteuerung, Systeminfo, Spielebibliothek, Pakete installieren ... im
    # Browser. Port und Weboberflaeche aus dem ELF selbst: ``"deeplinkUri": "http://127.0.0.1:8086"``,
    # der Port ist die Einstellung ``http_port`` (Vorgabe 8086), ``bind_address`` steht ab Werk auf
    # 0.0.0.0 (im LAN erreichbar). Die Weboberflaeche lehnt Anfragen ab, die nicht ueber die IP-Adresse
    # der Konsole kommen (``forbidden_origin``) - hier geht alles ueber die IP. Die laufende Version
    # nennt ``GET /api/v1/system`` als ``"app_version"``. Mit payload_muster: startet auf Knopfdruck
    # (Knopf 5 der Ansicht KONSOLE) und ueber "Ausgewaehltes starten". Ist ein anderer Port eingestellt,
    # gilt die Zeile nicht - Anlaufzeit geschaetzt (Sensoren und Kachel-Dienst kommen mit hoch). An der
    # Konsole noch NICHT nachgemessen.
    Dienst("coolsyscent", 8086, "PS5_Cooling_System_Center_v*.elf", web="/", anlaufzeit=3.0,
           version_muster=r'"app_version"\s*:\s*"([^"]+)"', version_pfad="/api/v1/system"),
    # --- PS4Mount (seit 14.10.2026) --------------------------------------------
    # PS4-Fake-PKGs von einem USB-Laufwerk spielen, ohne sie zu installieren (gasb07/ps4mount, GPL-3.0-or-later).
    # Port 8770 und Weboberflaeche laut README des Autors ("http://<PS5 IP>:8770", das Panel liegt auch im Medien-Tab)
    # und aus dem ELF selbst ("deeplinkUri": "http://127.0.0.1:8770/"; ``WEB_PORT`` in ``src/web.h``). Die laufende Version
    # nennt ``GET /api/games`` als ``{"version":"PS4Mount 0.4.4","games":[...]}`` - aus dem Quelltext 0.4.1 und 0.4.4 gelesen, an der
    # Konsole noch NICHT nachgemessen. Gestartet wird das ELF wie beschrieben ueber den ELF-Loader (payload_muster); es
    # liest das Kernel-Protokoll (klogsrv auf 3232 oder kein anderer Leser von /dev/klog) und scannt beim Start die
    # USB-Laufwerke. Anlaufzeit: 14,5 s beim ersten Start (er meldet dabei seine Kachel an; an der Konsole gemessen, 26.12.2026).
    Dienst("ps4mount", 8770, "ps4mount_v*.elf", web="/", anlaufzeit=8.0,
           version_muster=r'"version"\s*:\s*"PS4Mount\s+([^"]+)"', version_pfad="/api/games"),
    # --- NeoEnabler (seit 16.10.2026) -------------------------------------------
    # PS4-Spiele auf der PS5 im PS4-Pro-Modus starten (gasb07/NeoEnabler, GPL-3.0; ``neo-manager.elf``). Port 8765 und
    # Weboberflaeche laut README des Autors ("http://<PS5 IP>:8765", das Panel liegt auch im Medien-Tab) und aus dem ELF
    # selbst ("deeplinkUri": "http://127.0.0.1:8765/"; ``PORT`` in ``src/manager.c``, bindet auf INADDR_ANY). Die laufende
    # Version nennt ``GET /status`` als erste Zeile ``build: NeoEnabler 0.3.0`` (Quelltext 0.2.1 und 0.3.0 gelesen, an der Konsole
    # noch NICHT nachgemessen). Gestartet wird das ELF ueber den ELF-Loader (payload_muster) - aber erst NACH
    # ps-patch-system (illusionyy), das der Nutzer vorher selbst laden muss; ohne es meldet das Panel das. Ist der Port
    # belegt, bleibt alles unveraendert ("Web panel port %d unavailable"). Anlaufzeit geschaetzt.
    Dienst("neo_manager", 8765, "neo-manager_v*.elf", web="/", anlaufzeit=3.0,
           version_muster=r'build:\s*NeoEnabler\s+(\S+)', version_pfad="/status"),
    # --- exFAT2AMPR (seit 18.10.2026) ------------------------------------------
    # Konvertiert exFAT-Dumps auf der PS5 selbst ins AMPR-LZ4-Format (V-10, GPL-3.0).
    # Port 6972 laut README ("Une notification affiche l'adresse, par exemple http://192.168.1.20:6972/").
    # Die laufende Version nennt ``GET /api/state`` als ``"version"`` im JSON-Objekt - aus dem
    # Quelltext (app/src/api.c: json_str(d.root, "version", "?")) gelesen, an der Konsole
    # noch NICHT nachgemessen. Anlaufzeit geschaetzt (Scanner der Speicherlaufwerke + HTTP-Server).
    Dienst("exfat2ampr", 6972, "exfat2ampr*.elf", web="/", anlaufzeit=4.0,
           version_muster=r'"version"\s*:\s*"([^"]+)"', version_pfad="/api/state"),
    # --- PatchDL (seit 19.10.2026) ----------------------------------------------
    # Laedt offizielle PS5/PS4-Updates direkt von Sony-CDN-Servern herunter.
    # Port 12880 laut Quelltext (src/main.go: ":12880"). Statusabfrage: GET /api/status.
    # Titelabfrage: GET /api/titles. Download: POST /api/titles/{titleId}/download.
    # SHA-256: 60f9b91efe87fb65a8daaafd73b72417f0164d69ef8f6152fbb4647baf594d66
    # Anlaufzeit: 13,2 s beim ersten Start (Kachel anmelden; an der Konsole gemessen, 26.12.2026).
    Dienst("patchdl", 12880, "patchdl_*.elf", web="/", anlaufzeit=8.0,
           version_muster=r'"version"\s*:\s*"([^"]+)"', version_pfad="/api/status"),
    # --- Home Hider (seit 24.10.2026) --------------------------------------------
    # Startbildschirm der PS5 anpassen: Kacheln verstecken, Ordner, Namen/Bilder/Hintergruende, Live-Hintergrund (Euphoric-Dev/
    # HomeHider, GPL-3.0; mit eingebauter LiveShell Engine von ZiZc3, die auf Port 9050 lauscht - der eigene Dienst von
    # Home Hider ist 8090). Port 8090 und Weboberflaeche laut README ("http://<PS5-IP>:8090") und Quelltext (src/main.c:
    # ``HH_PORT 8090``). Die laufende Version nennt ``GET /api/status`` als ``"version"`` (``handle_status``; Quelltext 2.0.0
    # gelesen, an der Konsole noch NICHT nachgemessen; die seit 26.11.2026 mitgelieferte 2.1.0 traegt dieselben Zeichenketten
    # im ELF - Seite, "/api/status", ``"version":"%s","port":%d``). Gestartet wird das ELF ueber den ELF-Loader (payload_muster); der
    # Autor beschreibt den Start ueber den Payload-Manager. Anlaufzeit geschaetzt.
    # "PS5-Tools" (nicht mitgeliefert) belegt denselben Port und nennt seine Fassung am selben Pfad - die Tabelle zeigte dort
    # "Home Hider laeuft, 1.3.4" (an der Konsole gelesen, 26.12.2026).
    Dienst("homehider", 8090, "HomeHider_v*.elf", web="/", anlaufzeit=3.0, fremde_seite=r"<title>\s*PS5-Tools\s*</title>",
           version_muster=r'"version"\s*:\s*"([^"]+)"', version_pfad="/api/status"),
    # --- Kraken Mount (seit 16.11.2026) -------------------------------------------
    # Spieleinbinder von quer3q (GPL-3.0-or-later): Spielordner (unverpackt, zstd oder LZ4), Debug-FPKG-.pkg und seit 0.4.2 Abbilder
    # (.exfat/.ffpkg/.ffpfs/.ffpfsc, nur lesend) erscheinen mit eigener Kachel auf dem Startbildschirm, ohne installiert zu werden;
    # ampr-emu-ng liegt bei. Seit 0.4.1 antwortet es auch auf ShadowMount+s Schnittstelle - laut README 0.4.4 auf Port 8097 und auf
    # 127.0.0.1:10101 (10101 ist vom PC aus nicht zu sehen, die Erkennung von ShadowMount+ hier bleibt unberuehrt). Seit 0.4.3
    # regelt es auf Wunsch den Luefter (Einstellung ``fan_on``, ab Werk aus; ``GET /api/fan``). Seit 0.4.4 Reiter Files, Scan-Regeln
    # (``include``, ``scan_depth``) und ``web_ui = "loopback"`` (nur 127.0.0.1 - vom PC aus waere die Seite dann gesperrt); die Seite
    # steckt gzip-komprimiert im ELF, ``/api/state`` steht dort darum nicht mehr im Klartext, die Route ``GET /api/state`` steht im
    # Quelltext v0.4.4 (web.rs) unveraendert, Port 8097 ebenso. Port 8097 und Weboberflaeche aus
    # dem DESIGN.md des Autors ("take port 8097", ``GET /api/state``) und aus dem ELF ("web UI on port"); das Payload nimmt den
    # Port, bevor es auf das Ende von ShadowMount+ wartet (bis 0.3.2 auch auf kstuff) - die Seite ist also schon da, wenn noch
    # nichts gemountet wird (``waiting`` in ``/api/state``). Gestartet wird das ELF ueber den ELF-Loader (payload_muster, README:
    # ``nc -w 3 <IP> 9021 < kraken-mount.elf``), aber nur, wenn ShadowMount+ NICHT laeuft - sonst wartet es nur; seit 0.4.0 braucht
    # es zum Start kein kstuff mehr (ein fake-signiertes Spiel weiter). Keine version_muster: ``/api/state`` nennt ``version`` erst
    # hinter den Spielen (Reihenfolge der Schluessel nicht gemessen), es gaebe sonst eine Spielfassung aus. An der Konsole nur
    # lesend gemessen (24.11.2026, Fassung 0.3.2): Port 8097 antwortet, ``/api/state`` liefert ``version``. Anlaufzeit geschaetzt.
    # Seit 0.5.0 auch PS4-Spiele (Ordner und Abbilder mit param.sfo, Schein-Installation fake-signierter PS4-Basispakete);
    # Port 8097 und ``GET /api/state`` laut Quelltext v0.5.1 (web.rs) unveraendert (0.5.1: PS4-Pakete auch von der M.2,
    # die Bibliothek des letzten Suchlaufs steht gleich beim Start da).
    Dienst("kraken_mount", 8097, "kraken-mount_v*.elf", web="/", anlaufzeit=3.0),
    # --- NTFS Browser, Linux Flasher, PS5 Cleanup (seit 23.11.2026, Nutzerwunsch) ----------------------------------------
    # NTFS Browser (abcde6543, GPL-3.0): NTFS-USB-Laufwerke an der PS5 durchsuchen, kopieren, hochladen, loeschen. Port 8085 laut
    # README des Autors ("http://<ps5-ip>:8085", ``make PORT=...``, Vorgabe 8085). Die laufende Version nennt ``GET /api/status``
    # als ``"version"`` (``route_status`` in src/api.c, Quelltext 1.4.0 gelesen, an der Konsole NICHT nachgemessen).
    Dienst("ntfs_browser", 8085, "ntfs-browser_v*.elf", web="/", anlaufzeit=2.0,
           version_muster=r'"version"\s*:\s*"([^"]+)"', version_pfad="/api/status"),
    # Linux Flasher (abrocoma, GPL-3.0-or-later): ein Linux-Abbild auf ein USB-Laufwerk schreiben. Port 9077 aus dem Quelltext
    # (src/main.c ``#define PORT 9077``, bindet an INADDR_ANY) und aus dem ELF ("deeplinkUri": "http://127.0.0.1:9077/"). An der
    # Konsole NICHT nachgemessen; Anlaufzeit geschaetzt.
    Dienst("linux_flasher", 9077, "Linux_Flasher_v*.elf", web="/", anlaufzeit=2.0),
    # PS5 Cleanup (da_Chris86 / xXBneutzerNameXx, GPL-3.0): Reste von Spielen und Werkzeugen aufraeumen, startet im Testmodus.
    # Weboberflaeche laut README "meist http://<IP der PS5>:9100 - ist der Port belegt, der naechste freie bis 9109"; geprueft
    # wird hier nur 9100. Die Kachel im ELF zeigt auf 127.0.0.1:9099 (fuer den Browser der Konsole). An der Konsole gemessen
    # (1.9, 26.12.2026): Port 9100 offen nach 15,1 s beim ersten Start; es schliesst dabei das offene Spiel.
    # Seit 03.12.2026 liegt ps5-exporter (Marice) bei: Prometheus-Werte auf demselben Port 9100, ohne Weboberflaeche. Seine Antwort
    # auf ``/`` beginnt laut ELF mit "ps5-exporter <Fassung>" und den beiden Pfaden (``/metrics``, ``/health``) - laeuft er, gehoert
    # 9100 ihm, und PS5 Cleanup gilt nicht als laufend. Aus dem ELF gelesen, an der Konsole nicht gemessen.
    Dienst("ps5cleanup", 9100, "ps5cleanup_v*.elf", web="/", anlaufzeit=8.0, fremde_seite=r"ps5-exporter\s+v?\d"),
    # --- Aus dem itsPLK-Spiegel (seit 03.12.2026, Nutzerwunsch) ---------------------------------------------------------------
    # Ports und Seiten aus den READMEs und Quelltexten der Autoren und aus den ELFs; an der Konsole NICHT nachgemessen, Anlaufzeiten
    # geschaetzt. Bewusst nicht im Katalog (``AUSNAHMEN`` in test_weboberflaechen_im_katalog.py): WelcomeHubActivator
    # (einmaliger Aktivator, oeffnet seine Seite selbst im Browser der Konsole; Port 7777 wie SMPlusGui). Der PS5-Helfer von Orbit
    # Play steht seit dem 12.12.2026 als eigene Zeile ganz unten (Knopf 13). Ohne Seite: kstuff-ng, PS5Save, ps5-smbd (SMB auf 445),
    # ps5-homeassistant (nur 127.0.0.1:9160), ps5-exporter (9100, siehe oben), PS5 Web Browser Fullscreen und etaHEN.
    # PS5 Disk Space Analyzer (igorwojda, GPL-3.0-or-later): Port 8833 laut README und Quelltext (``src/main.cpp``; belegt: der
    # naechste freie bis +1000, geprueft wird hier nur 8833), lauscht auf allen Schnittstellen; vom PC aus zeigt er seine Seite erst
    # nach Einschalten von "Remote Management" (ab Werk aus) - der Port antwortet trotzdem.
    # Anlaufzeit: 12,7 s beim ersten Start (Kachel anmelden; an der Konsole gemessen, 26.12.2026).
    Dienst("diskspace", 8833, "ps5-disk-space-analyzer_v*.elf", web="/", anlaufzeit=8.0, web_freigabe="Remote Management"),
    # LiveShell (ZiZc3, GPL-3.0): Seite auf 9050 (``src/liveshell.hpp``, im ELF "http://127.0.0.1:9050/"), 9049 ist nur der
    # Stopp-Port. Home Hider bringt dieselbe LiveShell Engine mit, die dann ebenfalls auf 9050 antwortet - die Zeile zeigt in dem
    # Fall die eingebaute Engine als laufend (gleiche Seite, nicht zu unterscheiden).
    Dienst("liveshell", 9050, "LiveShell_v*.elf", web="/", anlaufzeit=2.0),
    # PrefBar (X1NONs, GPL-3.0): Control Center auf 8998, ohne Anmeldung, auf allen IPv4-Schnittstellen (README; im ELF "PrefBar
    # Control Center listening on port %u (all IPv4 interfaces, unrestricted clients)").
    Dienst("prefbar", 8998, "PrefBar_v*.elf", web="/", anlaufzeit=2.0),
    # ps-patch-system (illusionyy, Apache-2.0): Seite auf 23900 laut README ("http://127.0.0.1:23900", aus dem LAN ueber die IP der
    # Konsole). Mitgeliefert ist nur der PS5-Lader; er entpackt das Buendel erst und startet es dann - deshalb laengere Anlaufzeit.
    # Die Seite steckt gepackt im Lader, ``weboberflaechen_pruefen.py`` findet sie darum nicht.
    # Der erste Start meldet zusaetzlich die Kachel an: Nach 16 s war der Port noch zu, beim zweiten Start stand er nach 8,6 s
    # offen (an der Konsole gemessen, 26.12.2026).
    Dienst("pspatch", 23900, "ps-patch-system_*.elf", web="/", anlaufzeit=12.0),
    # Orbit Play (saawant12; Helfer GPL-3.0-or-later, Desktop-App AGPL-3.0) - seit dem 12.12.2026 eine Zeile (Nutzerwunsch: "den
    # Payload ... bei Konsole & Payloads hinzufuegen") und Knopf 13 (utils/orbit_play.py). Steuerkanal der Desktop-App auf 34179
    # ("local HTTP on TCP port 34179", guides/ps5-helper.md); ohne ``web``: Die Seite des Helfers ist die Medien-Kachel fuer den
    # Browser der Konsole (127.0.0.1:34179 im ELF) - vom PC aus spielt man ueber die App, nicht ueber eine Seite. An der Konsole
    # geprueft am 12.12.2026 (Senden, Port 34179 antwortet, Vertrauenscode gelesen); die Anlaufzeit ist geschaetzt und reichte dort
    # (der Helfer zeigt beim Start erst seinen Bildschirm mit dem Code).
    Dienst("orbitplay", 34179, "orbit-play-ps5_v*.elf", anlaufzeit=4.0),
)

#: Die Grundausstattung, in dieser Reihenfolge: Ohne Loader geht nichts,
#: danach die beiden Dienste, die fast jeder Weg braucht.
GRUNDAUSSTATTUNG: tuple[str, ...] = ("elfldr9021", "ftpsrv", "klogsrv")

_NACH_SCHLUESSEL = {d.schluessel: d for d in KATALOG}


@dataclass
class Stand:
    dienst: Dienst
    laeuft: bool = False
    #: Port offen, aber kein Gruss - der Dienst haengt. Am 17.08.2026 an der
    #: Konsole erlebt: ftpsrv nahm Verbindungen weiter an und antwortete
    #: nicht mehr; ein neu geladenes Payload half nicht, nur ein Neustart der
    #: Konsole. Ein reiner Portscan meldet hier faelschlich "laeuft".
    stumm: bool = False
    #: Die Version, die der laufende Dienst selbst nennt (siehe
    #: :func:`laufende_version`), "" = unbekannt.
    version: str = ""


@dataclass
class Uebersicht:
    adresse: str
    staende: list[Stand] = field(default_factory=list)

    def __iter__(self):
        return iter(self.staende)

    def __len__(self) -> int:
        return len(self.staende)

    def laeuft(self, schluessel: str) -> bool:
        return any(s.laeuft for s in self.staende
                   if s.dienst.schluessel == schluessel)

    def gruppe_laeuft(self, gruppe: str) -> bool:
        """Laeuft mindestens einer aus dieser Gruppe?"""
        return any(s.laeuft for s in self.staende if s.dienst.gruppe == gruppe)

    @property
    def loader_port(self) -> "int | None":
        """Der Port, auf dem der ELF-Loader tatsaechlich antwortet."""
        for stand in self.staende:
            if stand.dienst.gruppe == "elfldr" and stand.laeuft:
                return stand.dienst.port
        return None

    @property
    def anzahl_laufend(self) -> int:
        return sum(1 for s in self.staende if s.laeuft)

    @property
    def bereit(self) -> bool:
        """Ist die Konsole ansprechbar?

        Das entscheidet der ELF-Loader oder der Payload-Manager: Ueber einen
        von beiden laesst sich alles Weitere nachladen (siehe
        ``payload_versand``).
        """
        return self.gruppe_laeuft("elfldr") or self.laeuft("pldmgr")

    @property
    def ps5_typisch(self) -> bool:
        """Antwortet ein Dienst, den es so nur auf einer PS5 gibt (:data:`PS5_TYPISCH`)?

        Ein offener Port allein taugt nicht: 9100 ist zugleich der Rohdruck-Port von Netzdruckern, 8080/8081/8888 haben viele
        Geraete. Bekam die PS5 per DHCP eine neue Adresse und die alte ein Drucker, galt der als Konsole (Gesamtpruefung
        28.11.2026). ftpsrv zaehlt nur mit Gruss (:func:`dienst_pruefen`).
        """
        return any(s.laeuft and s.dienst.schluessel in PS5_TYPISCH for s in self.staende)


#: Dienste, deren Antwort eine PS5 kennzeichnet: der ELF-Loader auf beiden Ports, der Payload-Manager, ftpsrv (mit Gruss)
#: und der Kernel-Protokolldienst.
PS5_TYPISCH = frozenset({"elfldr9021", "elfldr9020", "pldmgr", "ftpsrv", "klogsrv"})

#: Die Eintraege von :data:`PS5_TYPISCH` - die Frage an eine Adresse, von der noch nicht feststeht, dass dort die PS5 steht.
#: Erst wenn eine davon antwortet (oder die Konsolensuche), folgt der ganze Katalog: Bis zum 19.12.2026 bekam eine alte
#: Adresse sofort alle Ports, und ps5cleanup (9100) schickte ``GET /`` - an einen Drucker auf 9100 ein Druckauftrag.
PS5_KENNDIENSTE: tuple[Dienst, ...] = tuple(d for d in KATALOG if d.schluessel in PS5_TYPISCH)


def dienst(schluessel: str) -> "Dienst | None":
    return _NACH_SCHLUESSEL.get(schluessel)


def startzeile(eintrag: "Dienst | None") -> "Dienst | None":
    """Ueber welche Zeile wird dieser Dienst gestartet? Meist ueber sich selbst.

    Ein Eintrag ohne eigene Startdatei, der mit einem anderen eine ``gruppe`` teilt (ELF-Loader 9020), ist derselbe Dienst auf
    einem zweiten Port - gestartet wird er ueber den Eintrag der Gruppe, der die Datei traegt.
    """
    if eintrag is None or eintrag.payload_muster or not eintrag.gruppe:
        return eintrag
    return next((d for d in KATALOG if d.gruppe == eintrag.gruppe and d.payload_muster), eintrag)


def favorit_moeglich(eintrag: "Dienst | None") -> bool:
    """Kann dieser Dienst Favorit sein - also vom Programm selbst gesendet werden?

    Nur, was ein ``payload_muster`` traegt (das Programm schickt die Datei) und kein Plugin ist. Der ELF-Loader
    zaehlt nicht: Er wird beim Senden der Favoriten **immer** zuerst geoeffnet (Port 9021, bei Bedarf ueber den
    Payload Manager) und braucht keinen Stern. ShadowMount+ und die zweite Loader-Zeile tragen bewusst kein
    ``payload_muster`` (siehe oben) - sie koennen es auch nicht werden.
    """
    return (eintrag is not None and bool(eintrag.payload_muster) and not eintrag.ist_plugin
            and eintrag.gruppe != "elfldr")


#: Die Favoriten, solange der Nutzer nichts gewaehlt hat: die bisherige Grundausstattung ohne den Loader (er kommt
#: immer zuerst und gehoert keinem Stern).
FAVORITEN_STANDARD: tuple[str, ...] = tuple(
    s for s in GRUNDAUSSTATTUNG if favorit_moeglich(_NACH_SCHLUESSEL.get(s)))


def favoriten_lesen(roh: object) -> list[str]:
    """Die Favoriten aus der gespeicherten Einstellung - in der Reihenfolge des Katalogs.

    ``None`` (noch nie gewaehlt) und alles, was keine Liste ist, ergibt :data:`FAVORITEN_STANDARD`; eine leere
    Liste ist eine bewusste Wahl (keine Favoriten). Unbekannte und unzulaessige Eintraege fallen weg: Der Katalog
    aendert sich mit dem Programm, die gespeicherte Einstellung nicht.
    """
    if not isinstance(roh, (list, tuple)):
        return list(FAVORITEN_STANDARD)
    gewaehlt = {str(s) for s in roh}
    return [d.schluessel for d in KATALOG if d.schluessel in gewaehlt and favorit_moeglich(d)]


#: Was beim Verbinden "nicht erreichbar" heisst. ``UnicodeError`` gehoert dazu: Eine Adresse mit leerem oder ueberlangem
#: Namensteil (``ps5..fritz.box``, ``.ps5``, ein Teil ueber 63 Zeichen) scheitert schon am IDNA-Kodieren in
#: ``socket.create_connection`` - vor jeder Namensaufloesung, und als ``UnicodeError``, nicht als ``OSError``
#: (Gesamtpruefung 22.12.2026: ``port_offen``, ``dienst_pruefen``, ``laufende_version`` und ``port_gehoert_fremdem`` warfen
#: damit, ``warten_bis_bereit`` ebenso, und in ``pruefen`` starben alle 38 Faeden). ``laufende_spiele`` faengt ihn schon.
_NICHT_ERREICHBAR = (OSError, UnicodeError)


def port_offen(adresse: str, port: int, zeit: float = ZEITSCHRANKE) -> bool:
    """Nimmt an diesem Port jemand Verbindungen an?"""
    try:
        with socket.create_connection((adresse, int(port)), timeout=zeit):
            return True
    except _NICHT_ERREICHBAR:
        return False


def _hart_trennen(verbindung: socket.socket) -> None:
    """Laesst das Schliessen ein RST senden (:attr:`Dienst.hart_trennen`)."""
    # Windows nimmt zwei ``u_short``, alle anderen zwei ``int``.
    verbindung.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))


def dienst_pruefen(adresse: str, eintrag: Dienst,
                   zeit: float = ZEITSCHRANKE) -> "tuple[bool, bool]":
    """Prueft einen Dienst.

    Returns:
        ``(laeuft, stumm)``. ``stumm`` ist True, wenn der Port zwar offen
        ist, ein erwarteter Gruss aber ausbleibt - dann haengt der Dienst
        (siehe :class:`Stand`), und ``laeuft`` ist False.
    """
    try:
        with socket.create_connection((adresse, int(eintrag.port)),
                                      timeout=zeit) as verbindung:
            if eintrag.hart_trennen:
                _hart_trennen(verbindung)
            if eintrag.begruessung:
                verbindung.settimeout(zeit)
                try:
                    gruss = verbindung.recv(64)
                except OSError:
                    gruss = b""
                if gruss:
                    _ftp_abmelden(verbindung, gruss, zeit)
                    return (True, False)
                return (False, True)
    except _NICHT_ERREICHBAR:
        return (False, False)
    if eintrag.fremde_seite and port_gehoert_fremdem(adresse, eintrag, zeit):
        return (False, False)
    return (True, False)


def port_gehoert_fremdem(adresse: str, eintrag: Dienst, zeit: float = ZEITSCHRANKE) -> bool:
    """Liefert der Port dieses Dienstes die Startseite eines anderen (:attr:`Dienst.fremde_seite`)?

    Ist die Seite nicht lesbar, gilt der Port als der eigene - wie vor dieser Pruefung.
    """
    if not eintrag.fremde_seite:
        return False
    try:
        seite = _seite_lesen(adresse, int(eintrag.port), "/", zeit)
    except _NICHT_ERREICHBAR:
        return False
    return re.search(eintrag.fremde_seite, seite, re.IGNORECASE) is not None


def version_aus_dateiname(name: str) -> str:
    """Die Version im Namen einer mitgelieferten ELF-Datei, oder "".

    ``elfldr-ps5_v0.26.elf`` -> ``0.26``, ``ftpsrv-ps5_v1.16-ng-stable.elf`` ->
    ``1.16-ng-stable``, ``ps5upload-5.33.2.elf`` -> ``5.33.2``,
    ``shadowmountplus_v1.7beta4.elf`` -> ``1.7beta4`` (Stufe ohne Trenner direkt
    hinter der Zahl, seit 05.10.2026). Eine Zahl ohne Punkt
    (``bdj_unpatch_1340.elf``) gilt nicht als Version.
    """
    stamm = os.path.basename(str(name or ""))
    if stamm.lower().endswith(".elf"):
        stamm = stamm[:-4]
    treffer = re.search(
        r"[_-]v?(\d+(?:\.\d+)+(?:[A-Za-z][A-Za-z0-9]*)?(?:[-_][A-Za-z0-9]+)*)$", stamm)
    return treffer.group(1) if treffer else ""


def laufende_version(adresse: str, eintrag: Dienst, zeit: float = ZEITSCHRANKE) -> str:
    """Die Version, die der laufende Dienst selbst nennt - oder "".

    Nur Dienste mit ``version_muster`` verraten sie (siehe :data:`KATALOG`).
    Ein Fehler oder ein fehlender Treffer ergibt "" - die Version ist eine
    Zugabe, sie entscheidet nie ueber "laeuft".
    """
    if not eintrag.version_muster or not str(adresse or "").strip():
        return ""
    muster = re.compile(eintrag.version_muster)
    try:
        if eintrag.begruessung:
            text = _gruss_lesen(adresse, eintrag.port, muster, zeit)
        elif eintrag.version_pfad:
            text = _seite_lesen(adresse, eintrag.port, eintrag.version_pfad, zeit)
        elif eintrag.version_post:
            text = _seite_lesen(adresse, eintrag.port, eintrag.version_post, zeit,
                                post=b"{}")
        else:
            return ""
    except _NICHT_ERREICHBAR:
        return ""
    treffer = muster.search(text)
    return treffer.group(1).strip() if treffer else ""


def _gruss_lesen(adresse: str, port: int, muster: "re.Pattern[str]",
                 zeit: float) -> str:
    """Liest den Gruss eines Dienstes, bis die Version darin steht.

    Der ftpsrv gruesst mehrzeilig ("220-..." bis "220 Service is ready"), und
    die Zeilen koennen in mehreren Stuecken kommen. Schluss ist beim Treffer,
    bei der letzten Zeile des Grusses (drei Ziffern und ein Leerzeichen) oder
    nach 4 KB.
    """
    gelesen = b""
    with socket.create_connection((adresse, int(port)), timeout=zeit) as verbindung:
        verbindung.settimeout(zeit)
        while len(gelesen) < 4096:
            try:
                stueck = verbindung.recv(1024)
            except OSError:
                break
            if not stueck:
                break
            gelesen += stueck
            text = gelesen.decode("utf-8", "replace")
            if muster.search(text) or re.search(r"(?:^|\n)\d{3} ", text):
                break
        _ftp_abmelden(verbindung, gelesen, zeit)
    return gelesen.decode("utf-8", "replace")


def _ftp_abmelden(verbindung: socket.socket, gruss: bytes, zeit: float) -> None:
    """Meldet sich nach einem FTP-Gruss ("220") mit ``QUIT`` ab und liest bis zur Antwort "221" oder bis die Gegenseite schliesst.

    Bis zum 19.12.2026 schloss die Probe die Verbindung mitten im Gruss: Der ftpsrv sah bei jeder Abfrage (Programmstart,
    "Konsole pruefen", vor jedem Favoriten) einen abgerissenen Zugang, und ungelesene Bytes machten unter Windows aus dem
    Schliessen einen Abbruch (RST). Wer nicht mit "220" gruesst, bekommt nichts geschickt. Fehler bleiben folgenlos - die
    Antwort "laeuft" steht vorher fest. An der PS5 gemessen am 19.12.2026 (ftpsrv 1.16-ng-stable): "221 Goodbye", danach
    schliesst die Konsole.
    """
    if not gruss.startswith(b"220"):
        return
    try:
        verbindung.settimeout(min(max(zeit, 0.3), 0.5))
        verbindung.sendall(b"QUIT\r\n")
        rest = b""
        while len(rest) < 8192:
            stueck = verbindung.recv(1024)
            if not stueck:
                break
            rest += stueck
            if re.search(rb"(?:^|\n)221[ -]", rest):
                break
    except OSError:
        pass


#: Ein Ordner unter ``/mnt/sandbox``, den die PS5 fuer eine laufende Anwendung anlegt: ``<Title-ID>_<Nummer>``. Nur die
#: Kennungen von Spielen zaehlen (dieselben wie ``_AMPR_GEN_SPIELKENNUNGEN`` im Hauptmodul); Systemanwendungen heissen
#: ``NPXS…``.
_SANDBOX_SPIEL = re.compile(r"^((?:CUSA|PUSA|PPSA|PPSS|PPUS|PPJP)\d{5})_\d{3}$", re.IGNORECASE)

#: Wo die Sandbox-Ordner liegen.
SANDBOX_ORDNER = "/mnt/sandbox"

#: Was im Sandbox-Ordner jeder laufenden Anwendung liegt: der Einhaengepunkt ihres Programms. Gemessen am 23.12.2026
#: (FW 12.00, gelesen ueber ftpsrv): in allen 16 Ordnern der Systemanwendungen und im Ordner eines laufenden Spiels
#: (CUSA45555, schon 3 s nach dem Startaufruf); der Ordner, der nach dem Ende einer Anwendung stehen blieb, hatte ihn nicht.
SANDBOX_LAUFMERKMAL = "app0"


def _letzter_teil(name) -> str:
    """Der Name am Ende eines Listeneintrags: ftpsrv nennt blanke Namen, andere Server den vollen Pfad."""
    return str(name).rstrip("/").rsplit("/", 1)[-1]


def _sandbox_belegt(ftp, ordner: str) -> bool:
    """Liegt im Sandbox-Ordner ``ordner`` das Merkmal einer laufenden Anwendung (:data:`SANDBOX_LAUFMERKMAL`)?

    Laesst sich der Inhalt nicht lesen, gilt der Ordner als belegt - so zaehlte er bis zum 23.12.2026 immer: lieber
    einmal zu vorsichtig, als in ein laufendes Spiel hinein zu senden.
    """
    import ftplib

    try:
        inhalt = ftp.nlst(SANDBOX_ORDNER + "/" + ordner)
    except ftplib.all_errors + (UnicodeError,):
        return True
    return any(_letzter_teil(name) == SANDBOX_LAUFMERKMAL for name in inhalt)


def laufende_spiele(adresse: str, port: int = 2121, zeit: float = 2.0) -> "list[str]":
    """Die Title-IDs der Spiele, die auf der PS5 gerade laufen - an ihrem Sandbox-Ordner, ueber ftpsrv, nur gelesen.

    Die Suchantwort der Konsole (``remoteplay.Konsole.laufende_anwendung``) nennt auf FW 12.00 kein laufendes Spiel:
    gemessen am 19.12.2026 mit ASTRO's PLAYROOM (PPSA01325, laut klog ``createApp``), viermal ueber 60 Sekunden, in beiden
    Protokollfassungen nur sechs Felder ohne ``running-app-*``. ftpsrv zeigt dagegen ``/mnt/sandbox/PPSA01325_000``
    neben den Ordnern der Systemanwendungen (``NPXS40000_000`` …); kein anderer der 41 Titel der Konsole stand dort.
    Gegenrichtung, gleich danach: Spiel an der Konsole geschlossen - der Ordner war weg, die Funktion lieferte ``[]``.

    Der Ordner allein genuegt nicht. Am 23.12.2026 stand ``/mnt/sandbox/PPSA86920_000`` noch da, nachdem die Anwendung
    beendet war (klog: ``Failed to rmdir … 0x80020042``, ``remains in FsSandbox root``; darin nur ein leerer Ordner
    ``mnt``, kein Prozess mehr): Bis zum naechsten Start der Konsole haette der Programmstart ein laufendes Spiel
    gemeldet und nichts von selbst gesendet. Ein Ordner zaehlt deshalb nur, wenn darin ``app0`` liegt
    (:data:`SANDBOX_LAUFMERKMAL`); gleich danach am laufenden Spiel gemessen (CUSA45555): Ordner mit ``app0`` - gezaehlt,
    der stehen gebliebene daneben nicht. Ist der Inhalt eines Ordners nicht lesbar, zaehlt er wie zuvor.

    Eine Anmeldung ohne Zugangsdaten, ein ``NLST`` fuer ``/mnt/sandbox`` und eins je Spielordner, ein ``QUIT`` - nichts
    wird geschrieben oder geladen. Laeuft kein ftpsrv auf ``port`` oder antwortet er nicht wie erwartet: ``[]`` (das
    beweist nicht, dass kein Spiel laeuft).
    """
    import ftplib  # erst hier: braucht nur der Programmstart

    ftp = ftplib.FTP()
    gefunden: list[str] = []
    try:
        ftp.connect(adresse, port, timeout=zeit)
        ftp.login()
        for name in ftp.nlst(SANDBOX_ORDNER):
            ordner = _letzter_teil(name)
            treffer = _SANDBOX_SPIEL.match(ordner)
            # Ein Titel kann zwei Ordner haben (``_000``, ``_001``): Er laeuft, sobald einer davon belegt ist.
            if treffer and treffer.group(1).upper() not in gefunden and _sandbox_belegt(ftp, ordner):
                gefunden.append(treffer.group(1).upper())
    except ftplib.all_errors + (UnicodeError,):
        gefunden = []
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors + (AttributeError,):
            ftp.close()
    return sorted(gefunden)


#: Der Ordner, dessen Aenderungszeit :func:`startmarke` liest: ``/dev`` legt die PS5 bei jedem Start neu an.
STARTMARKE_ORDNER = "/dev"

_STARTMARKE = re.compile(r"^213[ -](\d{14})(?:\.\d+)?$")


def startmarke(adresse: str, port: int = 2121, zeit: float = 2.0) -> str:
    """Eine Marke, die bis zum naechsten Start der PS5 gleich bleibt - ueber ftpsrv, nur gelesen. ``""``: nicht lesbar.

    Es ist die Aenderungszeit des Ordners ``/dev`` (``MDTM``, 14 Ziffern, Weltzeit). An der PS5 gemessen am 23.12.2026
    (FW 12.00, ftpsrv 1.16-ng-stable und 1.16.1-ng): ``213 20261223061048`` - die Zeit, zu der die Konsole an diesem Tag
    anlief (Cooling Center nannte zur selben Zeit eine Laufzeit, die auf 06:10:28 zurueckfuehrt; die Geraetedateien in
    ``/dev`` und die Ordner der Systemanwendungen unter ``/mnt/sandbox`` tragen 06:10 bis 06:11). Ueber eine halbe Stunde
    und sechs gesendete Payloads (darunter ein Tausch von ftpsrv selbst) blieb der Wert derselbe.

    Wozu: Das Programm merkt sich Favoriten, die ankamen, deren Port vom PC aus aber zu blieb, und schickt sie nicht noch
    einmal von selbst - bis die Konsole neu anlaeuft. Das erkannte es bisher nur daran, dass es den ELF-Loader selbst laden
    musste; laedt ihn ein Autoloader der Konsole, sah es den Neustart nicht.

    Eine Anmeldung ohne Zugangsdaten, ein ``MDTM``, ein ``QUIT`` - nichts wird geschrieben oder geladen. Laeuft kein ftpsrv
    auf ``port``, kennt er ``MDTM`` nicht oder antwortet er anders als erwartet: ``""`` (dann laesst sich ein Neustart so
    nicht erkennen).

    Auf den Gruss wartet die Abfrage hoechstens :data:`ZEITSCHRANKE` (wie die Uebersicht), erst danach gilt ``zeit``: Ein
    Port, auf dem nichts laeuft, lehnt auf der PS5 nicht ab, er antwortet gar nicht - gemessen am 23.12.2026 kostete die
    Frage dort die vollen 2,0 s, an ftpsrv selbst 12 bis 34 ms.
    """
    import ftplib  # erst hier: braucht nur das Senden der Favoriten

    ftp = ftplib.FTP()
    try:
        ftp.connect(adresse, port, timeout=min(zeit, ZEITSCHRANKE))
        if getattr(ftp, "sock", None) is not None:
            ftp.sock.settimeout(zeit)
        ftp.login()
        antwort = str(ftp.sendcmd("MDTM " + STARTMARKE_ORDNER))
    except ftplib.all_errors + (UnicodeError,):
        antwort = ""
    finally:
        try:
            ftp.quit()
        except ftplib.all_errors + (AttributeError,):
            ftp.close()
    treffer = _STARTMARKE.match(antwort.strip())
    return treffer.group(1) if treffer else ""


def _seite_lesen(adresse: str, port: int, pfad: str, zeit: float,
                 post: "bytes | None" = None) -> str:
    """Der Rumpf einer HTTP-Antwort - gelesen, bis die Konsole schliesst.

    HTTP/1.0 mit ``Connection: close``: Das Ende der Verbindung ist das Ende
    der Antwort. Abgebrochen wird nur bei :data:`SEITE_HOECHSTENS` oder wenn
    die Konsole mitten in der Antwort verstummt. Antwortet sie nicht mit 200
    (etwa 404 bei einer aelteren Fassung ohne diesen Pfad), ergibt das "".

    ``post``: ein JSON-Koerper - dann geht die Anfrage als ``POST`` mit
    ``Content-Type: application/json`` und ``Content-Length`` hinaus (so
    verlangt es die Schnittstelle von ShadowMount+: jede Anfrage dort ist ein
    POST mit einem Objekt, hoechstens 4096 Bytes).
    """
    if post is None:
        anfrage = ("GET %s HTTP/1.0\r\nHost: %s\r\nConnection: close\r\n\r\n"
                   % (pfad or "/", adresse)).encode("ascii")
    else:
        kopf = ("POST %s HTTP/1.0\r\nHost: %s\r\nConnection: close\r\n"
                "Content-Type: application/json\r\nContent-Length: %d\r\n\r\n"
                % (pfad or "/", adresse, len(post))).encode("ascii")
        anfrage = kopf + post
    teile: list[bytes] = []
    menge = 0
    with socket.create_connection((adresse, int(port)), timeout=zeit) as verbindung:
        verbindung.settimeout(max(zeit, 2.0))
        verbindung.sendall(anfrage)
        while menge < SEITE_HOECHSTENS:
            try:
                stueck = verbindung.recv(65536)
            except OSError:
                break
            if not stueck:
                break
            teile.append(stueck)
            menge += len(stueck)
    kopf, _trenner, rumpf = b"".join(teile).partition(b"\r\n\r\n")
    status = kopf.split(b"\r\n", 1)[0].split()
    if len(status) < 2 or status[1] != b"200":
        return ""
    return rumpf.decode("utf-8", "replace")


def warten_bis_bereit(adresse: str, eintrag: Dienst, grenze: "float | None" = None,
                      takt: float = 0.3, zeit: float = ZEITSCHRANKE) -> bool:
    """Wartet, bis der Dienst antwortet - hoechstens ``grenze`` Sekunden.

    Ersetzt seit dem 26.09.2026 das feste Abwarten der ``anlaufzeit``: Wer
    schon nach einer halben Sekunde antwortet, haelt nicht mehr die ganze
    Anlaufzeit auf; wer laenger braucht, bekommt bis zum Vierfachen davon
    (mindestens 6 s). Geprueft wird wie in der Ampel, mit Gruss wo einer
    erwartet wird (:func:`dienst_pruefen`).
    """
    frist = grenze if grenze is not None else max(6.0, 4.0 * eintrag.anlaufzeit)
    ende = time.monotonic() + frist
    while True:
        laeuft, _stumm = dienst_pruefen(adresse, eintrag, zeit)
        if laeuft:
            return True
        if time.monotonic() >= ende:
            return False
        time.sleep(takt)


def pruefen(adresse: str, zeit: float = ZEITSCHRANKE,
            dienste: "tuple[Dienst, ...]" = KATALOG, mit_version: bool = True) -> Uebersicht:
    """Fragt die Dienste nebenlaeufig ab - hoechstens :data:`GLEICHZEITIG` auf einmal (heute: alle).

    Nacheinander gefragt kostete das bei zehn Diensten und einer stillen
    Konsole das Zehnfache der Zeitschranke - nebenlaeufig kostet es eine
    Zeitschranke je :data:`GLEICHZEITIG` Dienste.

    Laufende Dienste, die ihre Version nennen, werden danach noch nach ihr
    gefragt (:func:`laufende_version`), in einer zweiten Runde: Eine langsame
    Versionsantwort haelt so keine Zustandsfrage auf. Der Zustand steht
    vorher fest: Kommt die Version zu spaet, fehlt nur sie.

    ``mit_version=False``: keine Versionsfragen - fuer eine Adresse, von der noch nicht feststeht, dass dort die PS5 steht
    (:data:`PS5_KENNDIENSTE`): Die Version des Payload-Managers ist ``GET /version`` an 8084.
    """
    ziel = (adresse or "").strip()
    if not ziel:
        return Uebersicht(adresse="", staende=[Stand(d) for d in dienste])

    ergebnisse: "dict[str, tuple[bool, bool, str]]" = {}
    sperre = threading.Lock()

    def zustand(eintrag: Dienst) -> None:
        laeuft, stumm = dienst_pruefen(ziel, eintrag, zeit)
        with sperre:
            ergebnisse[eintrag.schluessel] = (laeuft, stumm, "")

    def version(eintrag: Dienst) -> None:
        gelesen = laufende_version(ziel, eintrag, zeit)
        with sperre:
            laeuft, stumm, _alt = ergebnisse[eintrag.schluessel]
            ergebnisse[eintrag.schluessel] = (laeuft, stumm, gelesen)

    _nebenlaeufig(zustand, list(dienste), zeit)
    with sperre:
        zu_fragen = [d for d in dienste if d.version_muster and ergebnisse.get(d.schluessel, (False,))[0]]
    if mit_version and zu_fragen:
        _nebenlaeufig(version, zu_fragen, zeit)

    with sperre:
        staende = [Stand(d, *ergebnisse.get(d.schluessel, (False, False, "")))
                   for d in dienste]
    return Uebersicht(adresse=ziel, staende=staende)


def _nebenlaeufig(arbeit, eintraege: "list[Dienst]", zeit: float) -> None:
    """Fuehrt ``arbeit`` fuer jeden Eintrag aus - mit hoechstens :data:`GLEICHZEITIG` Faeden, gemeinsame Frist.

    Die Frist ist eine Zeitschranke je Runde und etwas Luft, damit ein knapp verspaeteter Faden noch zaehlt. Was danach
    noch laeuft, fehlt im Ergebnis (die Faeden sind Daemons und enden mit ihrer Zeitschranke).
    """
    offen = list(eintraege)
    schloss = threading.Lock()

    def arbeiter() -> None:
        while True:
            with schloss:
                if not offen:
                    return
                eintrag = offen.pop(0)
            arbeit(eintrag)

    anzahl = max(1, min(GLEICHZEITIG, len(eintraege)))
    faeden = [threading.Thread(target=arbeiter, daemon=True) for _ in range(anzahl)]
    for faden in faeden:
        faden.start()
    runden = -(-len(eintraege) // anzahl)
    ende = time.monotonic() + runden * zeit + 1.5
    for faden in faeden:
        faden.join(timeout=max(0.0, ende - time.monotonic()))


def web_adresse(eintrag: Dienst, adresse: str) -> str:
    """Die Adresse der Weboberflaeche - leer, wenn der Dienst keine hat."""
    if not eintrag.web or not str(adresse or "").strip():
        return ""
    return "http://%s:%d%s" % (str(adresse).strip(), eintrag.web_port or eintrag.port, eintrag.web)
