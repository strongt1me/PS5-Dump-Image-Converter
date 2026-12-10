# -*- coding: utf-8 -*-
"""Ein Spiel auf der PS5 starten - ueber websrv.

Wunsch des Nutzers vom 27.09.2026: "einen Knopf, damit man von der Bibliothek
aus die Spiele starten kann auf der PS5".

Keiner der Dienste, die das Programm sonst anspricht, kann das: ShadowMount+
1.7beta2 hat 23 API-Pfade, aber keinen zum Starten (es haengt sich nur in den
Start der Konsole ein), der Payload Manager startet nur Payloads und den
Browser. **websrv** (ps5-payload-dev, John Toernblom, GPLv3; liegt als
``helloworld/websrv-ps5_v*.elf`` bei, Port 8080) nimmt dagegen

    GET /launch?titleId=<TITLE_ID>

entgegen und ruft auf der Konsole ``sceSystemServiceLaunchApp`` auf. Am
Quelltext nachgelesen (``src/websrv.c`` ``launch_request``, ``src/ps5/sys.c``
``sys_launch_title``, in den Tags v0.20 bis v0.34 und im Hauptzweig gleich):

* **Vorher beendet websrv ein laufendes Spiel** (``sceSystemServiceKillApp``)
  - wer startet, muss das wissen; die Bibliothek fragt deshalb vorher.
* 400: keine Kennung. Einen Pfad, den er nicht kennt, beantwortet er aus
  seiner Dateiauslieferung - ein Webserver ohne ``/launch`` antwortet also 404.
* **200 oder 503 sagt nichts ueber den Start.** websrv schickt 503 fuer
  *jede* Rueckgabe von ``sceSystemServiceLaunchApp`` ungleich 0 - auch fuer
  die positive eines gelungenen Starts. An der Konsole gemessen am 05.12.2026
  (FW 12.00, websrv 0.34): Sackboy (PPSA01288, installiertes Paket) startete
  und lief, websrv antwortete 503; Worms Armageddon (PPSA20052, Abbild-Titel
  ohne erreichbare Quelle) wurde abgelehnt, ebenfalls 503. Bis dahin hiess
  503 hier "abgelehnt", und die Bibliothek warnte auch bei gelungenem Start.

Das Ergebnis kommt deshalb aus dem **Kernel-Protokoll** (klogsrv, Port 3232,
reiner Lesesocket): Waehrend des Starts wird es mitgelesen, und es entscheidet
``createApp <ID>`` (gestartet) gegen ``LaunchFlowError.<ID>`` bzw.
``launchApp: …0x…`` nach ``launchApp(<ID>)`` (abgelehnt, mit Code). klogsrv
schickt beim Verbinden den Verlauf der letzten Minuten mit; der zaehlt nicht,
sonst gaelte ein frueherer Start desselben Titels als Bestaetigung. Ohne
klogsrv bleibt das Ergebnis nach 503 offen (:data:`UNKLAR`; lief klogsrv mit und
schwieg, :data:`UNKLAR_KLOG`).

Ueber ``http.client`` statt ``urllib``: ``urllib`` nimmt eingestellte
Proxys, und ein Proxy kann die Konsole im eigenen Netz nicht erreichen.
"""
from __future__ import annotations

import http.client
import re
import socket
import threading
import time
import urllib.parse

from .logger import get_logger

log = get_logger(__name__)

#: Der Port von websrv (siehe ``konsole_dienste``).
PORT = 8080

#: Der Port von klogsrv - Vorgabe; die Oberflaeche reicht die Einstellung durch.
KLOG_PORT = 3232

#: Die Ergebnisse von :func:`titel_starten`.
GESTARTET = "gestartet"
ABGELEHNT = "abgelehnt"
#: websrv hat den Befehl angenommen (503), kein Kernel-Protokoll (klogsrv nicht erreichbar) - ob der Titel laeuft,
#: zeigt nur die Konsole selbst.
UNKLAR = "unklar"
#: Wie :data:`UNKLAR`, aber klogsrv lief mit und schwieg zum Start. Eigene Kennung seit 08.12.2026 (H1-4): Die Oberflaeche
#: riet sonst auch hier, klogsrv zu starten.
UNKLAR_KLOG = "unklar_klog"
UNBEKANNTER_PFAD = "unbekannter_pfad"
NICHT_ERREICHBAR = "nicht_erreichbar"
FEHLER = "fehler"

#: So sieht eine Title-ID aus - PS5 (PPSA) wie PS4 (CUSA) und Homebrew.
KENNUNG = re.compile(r"[A-Z]{4}\d{5}")

#: Der Fehlercode einer Ablehnung - ``lnc_manager.cpp(497) launchApp: LNC_ISOK::0x80940033`` (Abbild-Titel ohne
#: Quelle, 05.12.2026) oder ``launchApp: 0x80551618`` (PS4-Abbild ohne param.json, 01.12.2026). Nicht zu verwechseln
#: mit ``launchApp(<ID>)``, der Zeile, mit der jeder Start beginnt.
_ABLEHNUNG_CODE = re.compile(r"launchApp:\s*(?:LNC_\w+::)?(0x[0-9a-fA-F]{8})")

#: So lange darf der Verlauf beim Verbinden mit klogsrv laufen, bevor der Start hinausgeht (Sekunden).
VORLAUF_RUHE = 0.5
VORLAUF_HOECHSTENS = 3.0
#: So lange wird nach der Antwort von websrv auf das Ergebnis im Kernel-Protokoll gewartet (Sekunden).
KLOG_WARTEZEIT = 20.0
#: Mehr wird nicht mitgelesen (Bytes) - waehrend eines Starts schreibt die Konsole einige zehn Kilobyte.
_KLOG_GRENZE = 8 * 1024 * 1024


def startpfad(kennung: str) -> str:
    """Der Anfragepfad fuer websrv, mit sauber kodierter Kennung."""
    return "/launch?" + urllib.parse.urlencode({"titleId": kennung})


def klog_auswerten(text: str, kennung: str) -> tuple[str, str] | None:
    """Was das Kernel-Protokoll ueber den Start von ``kennung`` sagt - oder ``None``, solange es nichts sagt.

    ``text`` ist nur, was **nach** dem Absenden des Starts kam (siehe Moduldoku).

    Returns:
        ``(GESTARTET, "createApp")``, ``(ABGELEHNT, code)`` mit dem Code der Konsole (``"0x80940033"``; ohne Code
        ``"LaunchFlowError"``) oder ``None``. Ein Code allein entscheidet nur zusammen mit dem Fehlerdialog;
        :func:`titel_starten` nimmt ihn erst nach Ablauf der Wartezeit als Ablehnung.
    """
    kennung = str(kennung or "").strip().upper()
    if not KENNUNG.fullmatch(kennung):
        return None
    startzeile = re.compile(r"launchApp\(%s\)" % kennung)
    erfolg = re.compile(r"\bcreateApp\s+%s\b" % kennung)
    fehlerdialog = re.compile(r"\bLaunchFlowError\.%s\b" % kennung)
    angekommen = False
    code = ""
    for zeile in text.splitlines():
        if erfolg.search(zeile):
            return GESTARTET, "createApp"
        if startzeile.search(zeile):
            angekommen = True
            continue
        if angekommen and not code:
            treffer = _ABLEHNUNG_CODE.search(zeile)
            if treffer:
                code = treffer.group(1).lower()
        if fehlerdialog.search(zeile):
            return ABGELEHNT, code or "LaunchFlowError"
    return None


def _klog_code(text: str, kennung: str) -> str:
    """Der Ablehnungscode nach ``launchApp(<ID>)`` - fuer das Ende der Wartezeit ohne Fehlerdialog."""
    angekommen = False
    for zeile in text.splitlines():
        if "launchApp(%s)" % kennung in zeile:
            angekommen = True
            continue
        if angekommen:
            treffer = _ABLEHNUNG_CODE.search(zeile)
            if treffer:
                return treffer.group(1).lower()
    return ""


class _Klogmitschnitt:
    """Liest klogsrv mit - im eigenen Faden, nur lesend; :meth:`neu` liefert, was nach der Marke kam."""

    def __init__(self, adresse: str, port: int, zeit: float) -> None:
        self._sock = socket.create_connection((adresse, port), timeout=zeit)
        self._sock.settimeout(0.25)
        self._puffer = bytearray()
        self._sperre = threading.Lock()
        self._marke = 0
        self._zuletzt = time.monotonic()
        self._halt = threading.Event()
        self._faden = threading.Thread(target=self._lesen, daemon=True, name="titelstart-klog")
        self._faden.start()

    def _lesen(self) -> None:
        while not self._halt.is_set():
            try:
                teil = self._sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                break
            if not teil:
                break
            with self._sperre:
                if len(self._puffer) < _KLOG_GRENZE:
                    self._puffer.extend(teil)
                self._zuletzt = time.monotonic()

    @property
    def offen(self) -> bool:
        return self._faden.is_alive()

    def vorlauf_abwarten(self, ruhe: float = VORLAUF_RUHE, hoechstens: float = VORLAUF_HOECHSTENS) -> None:
        """Wartet, bis der Verlauf durch ist (``ruhe`` Sekunden nichts Neues, hoechstens ``hoechstens``), und setzt
        die Marke dahinter."""
        ende = time.monotonic() + hoechstens
        while time.monotonic() < ende and self.offen:
            with self._sperre:
                still = time.monotonic() - self._zuletzt
            if still >= ruhe:
                break
            time.sleep(0.05)
        with self._sperre:
            self._marke = len(self._puffer)

    def neu(self) -> str:
        with self._sperre:
            roh = bytes(self._puffer[self._marke:])
        return roh.decode("utf-8", "replace")

    def schliessen(self) -> None:
        self._halt.set()
        try:
            self._sock.close()
        except OSError:
            pass
        self._faden.join(1.0)


def _klog_oeffnen(adresse: str, port: int | None, zeit: float) -> _Klogmitschnitt | None:
    if not port:
        return None
    try:
        return _Klogmitschnitt(adresse, int(port), min(zeit, 3.0))
    except (OSError, ValueError) as exc:
        log.debug("Titelstart: klogsrv %s:%s nicht erreichbar (%s)", adresse, port, exc)
        return None


def titel_starten(adresse: str, kennung: str, *, port: int = PORT,
                  zeit: float = 15.0, klog_port: int | None = KLOG_PORT,
                  klog_wartezeit: float = KLOG_WARTEZEIT) -> tuple[str, str]:
    """Bittet websrv auf der Konsole, den Titel ``kennung`` zu starten, und stellt fest, was daraus wurde.

    Laeuft im Arbeitsfaden - die Konsole antwortet erst, wenn ein laufendes
    Spiel beendet und das neue angestossen ist, und das Kernel-Protokoll wird
    danach bis zu ``klog_wartezeit`` Sekunden mitgelesen.

    Args:
        klog_port: Port von klogsrv; ``None`` oder 0 = nicht mitlesen.

    Returns:
        ``(ergebnis, einzelheit)`` - ``ergebnis`` ist eine der Konstanten
        dieses Moduls, ``einzelheit`` ein Text fuer Protokoll und Meldung
        (bei :data:`ABGELEHNT` aus dem Kernel-Protokoll der Code der Konsole).
    """
    kennung = str(kennung or "").strip().upper()
    if not KENNUNG.fullmatch(kennung):
        return FEHLER, "keine gueltige Title-ID: %r" % kennung
    if not str(adresse or "").strip():
        return FEHLER, "keine Adresse"
    mitschnitt = _klog_oeffnen(adresse, klog_port, zeit)
    try:
        if mitschnitt is not None:
            mitschnitt.vorlauf_abwarten()
        verbindung = None
        try:
            # Der Konstruktor steht im try (gp5 R2U-4): eine Adresse mit Leerzeichen, Tab oder NUL ("192.168.1 .5") wirft hier
            # schon ``http.client.InvalidURL`` - bis dahin flog sie aus dem Faden, und die Statuszeile blieb auf "Start laeuft".
            verbindung = http.client.HTTPConnection(adresse, port, timeout=zeit)
            verbindung.request("GET", startpfad(kennung),
                               headers={"Connection": "close"})
            antwort = verbindung.getresponse()
            status = antwort.status
            antwort.read()
        except (ConnectionError, socket.timeout, OSError) as exc:
            log.debug("Titelstart: websrv %s:%d nicht erreichbar (%s)", adresse, port, exc)
            return NICHT_ERREICHBAR, str(exc)
        except http.client.InvalidURL as exc:
            log.debug("Titelstart: Adresse %r unbrauchbar (%s)", adresse, exc)
            return FEHLER, "%s: %s" % (adresse, exc)
        except http.client.HTTPException as exc:
            log.debug("Titelstart: Antwort unlesbar (%s)", exc)
            return FEHLER, str(exc)
        except ValueError as exc:
            # Ein Rechnername, den es nie geben kann ("ps5..local", ein Teil ueber 63 Zeichen): idna wirft
            # UnicodeError - bis zum 08.12.2026 flog er aus dem Faden, und die Statuszeile blieb auf "Start laeuft"
            # (Gesamtpruefung). FEHLER, nicht NICHT_ERREICHBAR: Sonst boete die Oberflaeche an, websrv zu senden.
            log.debug("Titelstart: Adresse %r unbrauchbar (%s)", adresse, exc)
            return FEHLER, "%s: %s" % (adresse, exc)
        finally:
            if verbindung is not None:
                verbindung.close()
        log.info("Titelstart %s auf %s: HTTP %d", kennung, adresse, status)
        if status == 404:
            return UNBEKANNTER_PFAD, "HTTP 404"
        if status not in (200, 503):
            return FEHLER, "HTTP %d" % status
        if mitschnitt is not None:
            ende = time.monotonic() + max(0.0, klog_wartezeit)
            while True:
                urteil = klog_auswerten(mitschnitt.neu(), kennung)
                if urteil is not None:
                    log.info("Titelstart %s: Kernel-Protokoll sagt %s (%s)", kennung, urteil[0], urteil[1])
                    return urteil
                if time.monotonic() >= ende or not mitschnitt.offen:
                    break
                time.sleep(0.2)
            code = _klog_code(mitschnitt.neu(), kennung)
            if code:
                log.info("Titelstart %s: Kernel-Protokoll meldet %s", kennung, code)
                return ABGELEHNT, code
        if status == 200:
            return GESTARTET, ""
        if mitschnitt is not None:
            return UNKLAR_KLOG, "HTTP 503, Kernel-Protokoll ohne Ergebnis"
        return UNKLAR, "HTTP 503, kein Kernel-Protokoll"
    finally:
        if mitschnitt is not None:
            mitschnitt.schliessen()
