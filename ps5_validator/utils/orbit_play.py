# -*- coding: utf-8 -*-
"""Orbit Play: Remote Play fuer die gejailbreakte PS5 - Helfer auf der Konsole, App auf dem PC.

Knopf 13 der Ansicht KONSOLE (Nutzerwunsch 12.12.2026). Orbit Play (saawant12,
https://github.com/saawant12/orbit-play-ps5) besteht aus zwei Teilen:

* dem **PS5-Helfer** (``orbit-play-<Fassung>-ps5.elf``, GPL-3.0-or-later), der in
  ``helloworld/`` beiliegt (``orbit-play-ps5_v<Fassung>.elf``). Er zeigt auf der
  Konsole den sechsstelligen Vertrauenscode, tauscht die Remote-Play-PIN selbst aus
  und lauscht mit seinem Steuerkanal auf **TCP 34179** (``guides/ps5-helper.md``).
  Den Code legt er zusaetzlich in ``/data/orbit-play/trust-code.txt`` ab - fuer
  Konsolen ohne Bildschirm, laut derselben Anleitung per FTP lesbar.
* der **Desktop-App** (AGPL-3.0, 170-250 MB je System) - sie wird nicht mitgeliefert,
  das Programm findet sie, startet sie oder laedt sie auf Knopfdruck in der Fassung des
  Helfers, prueft sie gegen ``release.json`` und richtet sie ein (unten). Die App sendet
  ihren Helfer auf Wunsch auch selbst (Payload Manager 8084, sonst ELF-Loader 9021) und
  verlangt einen Helfer **derselben Fassung**.

Reine Logik ohne Tk; FTP und Sockets bekommt das Modul von aussen (``ftplib.FTP``),
damit die Tests es ohne Konsole messen koennen. Wo die App unter Windows landet, sagt
die Anleitung nicht woertlich ("installs Orbit Play for your user account, without
administrator rights, with a Start menu entry"): gesucht wird deshalb im Startmenue
nach der Verknuepfung und in den ueblichen Ordnern nach ``OrbitPlay.exe`` (Name aus
der ZIP-Anleitung: "Open OrbitPlay.exe inside the extracted Orbit Play folder") -
an einer echten Installation nicht nachgemessen; wer sie anderswo hat, waehlt sie
einmal selbst (gemerkt als Einstellung :data:`EINSTELLUNG_APP`).
"""
from __future__ import annotations

import ftplib
import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from . import programm_update
from .plattform import temp_ordner_anlegen

#: Das Repo des Autors (Quelle fuer "Updates" und die Freigabeseite).
QUELLE = "saawant12/orbit-play-ps5"
#: Die Freigabeseite der neuesten Fassung - dort liegen die Desktop-Apps fuer Windows, macOS und Linux.
FREIGABE_SEITE = "https://github.com/%s/releases/latest" % QUELLE
#: Die Anleitungen des Autors (englisch).
ANLEITUNG_SEITE = "https://github.com/%s/blob/main/guides/getting-started.md" % QUELLE
#: Schluessel des Dienstes in ``konsole_dienste.KATALOG``.
DIENST = "orbitplay"
#: Steuerkanal des Helfers (``guides/ps5-helper.md``: "local HTTP on TCP port 34179").
PORT = 34179
#: Muster der beiliegenden ELF in ``helloworld/``.
MUSTER = "orbit-play-ps5_v*.elf"
#: Wo der Helfer den Vertrauenscode ablegt (``guides/ps5-helper.md``, Tabelle "Your codes").
VERTRAUENSCODE_PFAD = "/data/orbit-play/trust-code.txt"
#: Mehr liest das Programm von der Datei nicht aus - gelesen wird sie trotzdem bis zum Ende
#: (ein abgebrochenes RETR legt ftpsrv lahm), nur der Rest wird verworfen.
VERTRAUENSCODE_HOECHSTENS = 4096
#: Einstellung in ``paths.json``: der vom Nutzer gewaehlte Pfad der Desktop-App.
EINSTELLUNG_APP = "orbitplay_app"

_CODE = re.compile(r"(?<!\d)(\d{3})[\s-]?(\d{3})(?!\d)")
_FASSUNG = re.compile(r"_v(\d+(?:\.\d+)+)\.elf$", re.IGNORECASE)


def fassung_aus_datei(pfad: str) -> str:
    """Die Fassung aus dem Dateinamen der beiliegenden ELF (``orbit-play-ps5_v0.8.1.elf`` -> ``0.8.1``)."""
    treffer = _FASSUNG.search(os.path.basename(pfad or ""))
    return treffer.group(1) if treffer else ""


def vertrauenscode_aus_text(text: str) -> str:
    """Der sechsstellige Vertrauenscode aus dem Inhalt von ``trust-code.txt``, "" wenn keiner drinsteht.

    Die Datei enthaelt laut Anleitung den Code; ob mit Zeilenende, Leerzeichen in der Mitte oder Bindestrich,
    sagt sie nicht - alle drei Schreibweisen werden angenommen, mehr als sechs Ziffern am Stueck nicht.
    """
    treffer = _CODE.search(text or "")
    return treffer.group(1) + treffer.group(2) if treffer else ""


def vertrauenscode_lesen(verbindung: ftplib.FTP, pfad: str = VERTRAUENSCODE_PFAD) -> "str | None":
    """Liest ``trust-code.txt`` von der Konsole: der Code, "" (Datei ohne Code) oder ``None`` (keine Datei).

    Die Datei wird immer ganz gelesen (``ps5_ftp_abbruch``: nie teilweise laden), behalten werden nur die ersten
    :data:`VERTRAUENSCODE_HOECHSTENS` Bytes. ftpsrv meldet jeden Fehler mit 550; ohne ``SIZE`` gilt 550 als "keine
    Datei" (der Helfer lief noch nie), mit ``SIZE`` als Lesefehler - wie ``konsole_ftp.datei_holen``.
    """
    try:
        groesse = verbindung.size(pfad)
    except Exception:  # noqa: BLE001 - SIZE ist optional; ohne Antwort entscheidet RETR
        groesse = None
    puffer = bytearray()

    def _block(daten: bytes) -> None:
        rest = VERTRAUENSCODE_HOECHSTENS - len(puffer)
        if rest > 0:
            puffer.extend(daten[:rest])

    try:
        verbindung.retrbinary("RETR %s" % pfad, _block)
    except ftplib.error_perm:
        if groesse is not None:
            raise
        return None
    return vertrauenscode_aus_text(bytes(puffer).decode("utf-8", "replace"))


def _plattform(system: str = "") -> str:
    system = (system or sys.platform).lower()
    if system.startswith("win"):
        return "windows"
    if system.startswith("darwin") or system == "macos":
        return "macos"
    return "linux"


def app_kandidaten(system: str = "", umgebung: "Mapping[str, str] | None" = None,
                   heim: "str | None" = None) -> list[str]:
    """Wo die Desktop-App ueblicherweise liegt - Muster, noch ungeprueft, in Suchreihenfolge.

    Windows: die Startmenue-Verknuepfung des Setups, dann ``OrbitPlay.exe`` in den Programmordnern des Benutzers und
    des Systems. macOS: ``Orbit Play.app`` in den Programme-Ordnern (Anleitung: "drag Orbit Play.app to
    Applications"). Linux: die AppImage in ``~/Applications`` und im Download-Ordner.
    """
    umgebung = os.environ if umgebung is None else umgebung
    heim = heim if heim is not None else str(Path.home())
    art = _plattform(system)
    muster: list[str] = []
    if art == "windows":
        appdata = umgebung.get("APPDATA", "")
        lokal = umgebung.get("LOCALAPPDATA", "")
        alle = umgebung.get("PROGRAMDATA", "")
        for basis in (appdata, alle):
            if basis:
                start = os.path.join(basis, "Microsoft", "Windows", "Start Menu", "Programs")
                muster += [os.path.join(start, "Orbit Play*.lnk"), os.path.join(start, "*", "Orbit Play*.lnk")]
        if lokal:
            muster += [os.path.join(lokal, "Programs", "*", "OrbitPlay.exe"), os.path.join(lokal, "*", "OrbitPlay.exe"),
                       # Das Setup 0.8.1 (Inno Setup) legt zwei Ebenen tief ab - gemessen 13.12.2026:
                       # %LOCALAPPDATA%\Programs\Orbit Play\Orbit Play\OrbitPlay.exe. Ohne Startmenue-Eintrag (im
                       # Assistenten abwaehlbar) fand die Suche die App sonst nicht.
                       os.path.join(lokal, "Programs", "*", "*", "OrbitPlay.exe")]
            # Die portable Fassung, wie sie das Programm selbst einrichtet (zielordner: je Fassung ein Ordner).
            portabel = os.path.join(lokal, "Programs", "Orbit Play Portable")
            muster += [os.path.join(portabel, "*", "OrbitPlay.exe"), os.path.join(portabel, "*", "*", "OrbitPlay.exe")]
        for name in ("ProgramFiles", "ProgramW6432"):
            if umgebung.get(name):
                muster.append(os.path.join(umgebung[name], "*", "OrbitPlay.exe"))
    elif art == "macos":
        muster += ["/Applications/Orbit Play.app", os.path.join(heim, "Applications", "Orbit Play.app")]
    else:
        for ordner in ("Applications", "Downloads", "Anwendungen", ""):
            muster.append(os.path.join(heim, ordner, "OrbitPlay-*.AppImage") if ordner
                          else os.path.join(heim, "OrbitPlay-*.AppImage"))
    return muster


def app_finden(gemerkt: str = "", system: str = "", umgebung: "Mapping[str, str] | None" = None,
               heim: "str | None" = None) -> str:
    """Der Pfad der Desktop-App: zuerst der gemerkte, sonst der erste Fund aus :func:`app_kandidaten`, sonst "".

    Mehrere AppImages (alte Fassungen im Download-Ordner) - es gewinnt die zuletzt geaenderte Datei.
    """
    if gemerkt and os.path.exists(gemerkt):
        return gemerkt
    for muster in app_kandidaten(system, umgebung, heim):
        treffer = [t for t in glob.glob(muster) if os.path.exists(t)]
        if treffer:
            treffer.sort(key=lambda t: (os.path.getmtime(t), t), reverse=True)
            return treffer[0]
    return ""


def app_tauglich(pfad: str, system: str = "") -> bool:
    """Ist das, was der Nutzer gewaehlt hat, ueberhaupt eine startbare Orbit-Play-App fuer dieses System?"""
    if not pfad or not os.path.exists(pfad):
        return False
    art = _plattform(system)
    endung = os.path.splitext(pfad)[1].lower()
    if art == "windows":
        return endung in (".exe", ".lnk") and os.path.isfile(pfad)
    if art == "macos":
        return endung == ".app" and os.path.isdir(pfad)
    return os.path.isfile(pfad)


def startbefehl(pfad: str, system: str = "") -> "tuple[str, list[str]]":
    """Wie die App gestartet wird: (``"datei"``, [pfad]) fuer ``os.startfile`` (Windows) oder (``"befehl"``, argv).

    macOS oeffnet das Buendel ueber ``open`` (Gatekeeper fragt dann selbst), Linux startet die AppImage direkt.
    """
    art = _plattform(system)
    if art == "windows":
        return "datei", [pfad]
    if art == "macos":
        return "befehl", ["open", pfad]
    return "befehl", [pfad]


def kindumgebung(basis: "Mapping[str, str]") -> dict[str, str]:
    """Die Umgebung fuer die App: ohne die Bibliothekspfade des gebauten Programms (PyInstaller unter Linux).

    PyInstaller setzt ``LD_LIBRARY_PATH`` auf seinen Entpackordner und merkt den alten Wert in
    ``LD_LIBRARY_PATH_ORIG``; eine fremde AppImage laedt sonst unsere Bibliotheken statt ihrer eigenen.
    """
    umgebung = dict(basis)
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        alt = umgebung.pop(name + "_ORIG", None)
        if alt is not None:
            umgebung[name] = alt
        elif getattr(sys, "frozen", False):
            umgebung.pop(name, None)
    return umgebung


# ---------------------------------------------------------------------------
# Herunterladen und einrichten (Nutzerwunsch 12.12.2026: "nicht extra auf die Github seite gehen ... sondern direkt die datei die
# man braucht (Windows Portable, Windows Setup, linux oder Mac) in einer liste anklicken koennen, der rest wird automatisch
# erledigt, damit die App startet").
#
# Geladen wird die App in DERSELBEN Fassung wie der beiliegende Helfer (die App verlangt einen Helfer derselben Fassung, siehe
# INSTALL-*.txt: "Orbit Play sends the helper included with this 0.8.1 release"). Groesse und SHA-256 stehen in der
# ``release.json``, die der Autor jeder Freigabe beilegt (0.8.1: "artifacts" mit file/bytes/sha256) - ohne sie wird nichts
# geladen. Das Laden selbst macht :func:`programm_update.laden` (``.part``, Pruefung, nie eine halbe Datei).
# ---------------------------------------------------------------------------

#: Nur Anhaenge der Freigaben des Autors werden geladen - eine verbogene Antwort kann nicht auf einen fremden Server zeigen.
ANHANG_ANFANG = "https://github.com/%s/releases/download/" % QUELLE
#: Die Dateiliste mit Groessen und Pruefsummen, die jeder Freigabe beiliegt.
RELEASE_JSON = "release.json"
#: Mehr wird von ``release.json`` nicht gelesen (0.8.1: 2342 Byte).
RELEASE_JSON_HOECHSTENS = 1 << 20

_DATEINAME = re.compile(r"^[A-Za-z0-9._-]{1,200}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_FASSUNG_ROH = re.compile(r"^\d{1,9}(?:\.\d{1,9}){1,3}$")


@dataclass(frozen=True)
class Angebot:
    """Eine Datei der Freigabe, die das Programm laden und einrichten kann."""

    #: Kennung (auch Teil des Sprachschluessels ``orbitplay.angebot_<schluessel>``).
    schluessel: str
    #: ``windows``, ``macos`` oder ``linux`` - angeboten wird nur, was zum laufenden System passt.
    system: str
    #: Dateiname mit ``{fassung}`` (Namen der Freigabe 0.8.1).
    vorlage: str
    #: ``zip`` (auspacken), ``setup`` (Installer ausfuehren), ``appimage`` (ausfuehrbar machen), ``dmg`` (nach Programme kopieren).
    art: str

    def datei(self, fassung: str) -> str:
        return self.vorlage.format(fassung=fassung)


ANGEBOTE = (
    Angebot("windows_portable", "windows", "OrbitPlay-{fassung}-windows-x64.zip", "zip"),
    Angebot("windows_setup", "windows", "OrbitPlay-{fassung}-windows-x64-setup.exe", "setup"),
    Angebot("linux_x64", "linux", "OrbitPlay-{fassung}-linux-x64.AppImage", "appimage"),
    Angebot("linux_arm64", "linux", "OrbitPlay-{fassung}-linux-arm64.AppImage", "appimage"),
    Angebot("macos_arm64", "macos", "OrbitPlay-{fassung}-macos-arm64.dmg", "dmg"),
)


def apple_silicon(maschine: str = "", ausfuehren: Callable = subprocess.run) -> bool:
    """Ist dieser Mac ein Apple-Silicon-Mac (M1 und neuer)?

    ``platform.machine()`` allein genuegt nicht: Laeuft die x86_64-Fassung dieses Programms unter Rosetta, meldet sie
    ``x86_64``, obwohl die Hardware arm64 ist. ``sysctl -n hw.optional.arm64`` sagt es auch dann ("1"); auf Intel-Macs
    fehlt der Schluessel oder steht auf 0.
    """
    if (maschine or platform.machine()).lower() in ("arm64", "aarch64"):
        return True
    try:
        antwort = ausfuehren(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return str(getattr(antwort, "stdout", "") or "").strip() == "1"


def angebote(system: str = "", maschine: str = "", ausfuehren: Callable = subprocess.run) -> list[Angebot]:
    """Die Dateien fuer dieses System; unter Linux die passende Architektur zuerst.

    macOS: Der Autor liefert nur eine DMG fuer Apple Silicon - auf einem Intel-Mac bleibt die Liste leer, die Seite sagt
    dann warum (Nutzerwunsch 12.12.2026).
    """
    art = _plattform(system)
    liste = [a for a in ANGEBOTE if a.system == art]
    if art == "macos" and not apple_silicon(maschine, ausfuehren):
        return []
    if art == "linux":
        arm = (maschine or platform.machine()).lower() in ("aarch64", "arm64", "armv8l")
        erste = "linux_arm64" if arm else "linux_x64"
        liste.sort(key=lambda a: a.schluessel != erste)
    return liste


def anhang_adresse(fassung: str, datei: str) -> str:
    """Die Adresse einer Datei der Freigabe ``v<fassung>``."""
    if not _FASSUNG_ROH.match(fassung or "") or not _DATEINAME.match(datei or ""):
        raise ValueError("ungueltige Fassung oder Datei: %r %r" % (fassung, datei))
    return "%sv%s/%s" % (ANHANG_ANFANG, fassung, datei)


def adresse_pruefen(adresse: str) -> str:
    """``adresse``, wenn sie auf eine Freigabe des Autors zeigt; sonst ``programm_update.LadeFehler`` der Art ``adresse``."""
    if not str(adresse or "").startswith(ANHANG_ANFANG):
        raise programm_update.LadeFehler("adresse", "Keine Adresse der Orbit-Play-Freigaben: %s" % adresse,
                                         adresse=str(adresse or ""))
    return str(adresse)


def anhaenge_lesen(rohtext, fassung: str) -> "dict[str, programm_update.Anhang]":
    """``release.json`` -> ``{Dateiname: Anhang}``; leer, wenn die Datei nicht passt.

    Nur Eintraege mit gueltigem Namen, Groesse und SHA-256 zaehlen; gehoert die Datei zu einer anderen Fassung als
    ``fassung``, gilt sie als unbrauchbar (dann passten App und Helfer nicht zusammen).
    """
    try:
        daten = json.loads(rohtext.decode("utf-8") if isinstance(rohtext, (bytes, bytearray)) else rohtext)
    except (ValueError, TypeError, UnicodeDecodeError):
        return {}
    if not isinstance(daten, dict) or str(daten.get("version", "")) != fassung:
        return {}
    ergebnis: dict = {}
    for eintrag in daten.get("artifacts") or []:
        if not isinstance(eintrag, dict):
            continue
        name = str(eintrag.get("file", ""))
        summe = str(eintrag.get("sha256", "")).lower()
        groesse = eintrag.get("bytes")
        if (not _DATEINAME.match(name) or not _SHA256.match(summe) or not isinstance(groesse, int)
                or isinstance(groesse, bool) or groesse <= 0):
            continue
        ergebnis[name] = programm_update.Anhang(name=name, adresse=anhang_adresse(fassung, name),
                                                groesse=groesse, sha256=summe)
    return ergebnis


def zielordner(system: str = "", umgebung: "Mapping[str, str] | None" = None, heim: "str | None" = None) -> str:
    """Wohin die App kommt: Windows ``%LOCALAPPDATA%\\Programs\\Orbit Play Portable``, sonst ``~/Applications``.

    macOS: ``~/Applications`` statt ``/Applications`` - dafuer braucht es keine Administratorrechte; beide durchsucht
    :func:`app_kandidaten`.
    """
    umgebung = os.environ if umgebung is None else umgebung
    heim = heim if heim is not None else str(Path.home())
    if _plattform(system) == "windows":
        lokal = umgebung.get("LOCALAPPDATA") or os.path.join(heim, "AppData", "Local")
        return os.path.join(lokal, "Programs", "Orbit Play Portable")
    return os.path.join(heim, "Applications")


def download_ordner() -> str:
    """Der Ablageort waehrend des Ladens (ZIP, Setup, DMG) - danach wird dort wieder aufgeraeumt."""
    return os.path.join(tempfile.gettempdir(), "PS5Conv_OrbitPlay")


def _exe_suchen(ordner: str) -> str:
    """Die flachste ``OrbitPlay.exe`` unter ``ordner`` ("" ohne Fund)."""
    funde = []
    for wurzel, _ordner, dateien in os.walk(ordner):
        for name in dateien:
            if name.lower() == "orbitplay.exe":
                pfad = os.path.join(wurzel, name)
                funde.append((pfad.count(os.sep), pfad))
    return min(funde)[1] if funde else ""


def zip_entpacken(zip_pfad: str, ziel: str, fortschritt: "Callable[[int, int], None] | None" = None) -> str:
    """Packt die Windows-ZIP nach ``ziel`` aus und gibt den Pfad von ``OrbitPlay.exe`` zurueck.

    Erst nach ``ziel + ".neu"``, dann getauscht - ein halber Ordner bleibt nie stehen. Eintraege, die aus dem Ordner
    fuehren wuerden (``..``, absolute Pfade), brechen ab. Laeuft eine alte Kopie am selben Ort noch, scheitert das
    Loeschen mit ``PermissionError`` (dann zuerst Orbit Play beenden).

    ``fortschritt(erledigt, gesamt)`` in entpackten Bytes, nach jedem Eintrag: Die ZIP der Fassung 0.8.1 (249 MB, 2.210 Dateien)
    braucht gemessen 23-28 s (13.12.2026, drei Laeufe) - bis dahin stand der Balken dabei still.
    """
    neu = ziel + ".neu"
    shutil.rmtree(neu, ignore_errors=True)
    os.makedirs(neu)
    wurzel = os.path.realpath(neu)
    try:
        with zipfile.ZipFile(zip_pfad) as archiv:
            eintraege = archiv.infolist()
            for info in eintraege:
                pfad = os.path.realpath(os.path.join(wurzel, info.filename))
                if pfad != wurzel and not pfad.startswith(wurzel + os.sep):
                    raise ValueError("Eintrag ausserhalb des Ordners: %s" % info.filename)
            gesamt = sum(info.file_size for info in eintraege)
            erledigt = 0
            for info in eintraege:
                archiv.extract(info, wurzel)
                erledigt += info.file_size
                if fortschritt is not None:
                    fortschritt(erledigt, gesamt)
        exe = _exe_suchen(neu)
        if not exe:
            raise FileNotFoundError("OrbitPlay.exe fehlt in %s" % os.path.basename(zip_pfad))
        if os.path.exists(ziel):
            shutil.rmtree(ziel)
        os.replace(neu, ziel)
    except BaseException:
        shutil.rmtree(neu, ignore_errors=True)
        raise
    return os.path.join(ziel, os.path.relpath(exe, neu))


def appimage_einrichten(pfad: str) -> str:
    """Macht die AppImage ausfuehrbar (INSTALL-linux.txt: ``chmod +x``)."""
    os.chmod(pfad, 0o755)
    return pfad


def dmg_einrichten(dmg: str, ordner: str, ausfuehren: Callable = subprocess.run,
                   fortschritt: "Callable[[int, int], None] | None" = None) -> str:
    """Haengt die DMG ein, kopiert ``Orbit Play.app`` nach ``ordner`` (eine alte Kopie dort wird ersetzt) und haengt aus.

    Wie INSTALL-macos.txt ("Drag Orbit Play.app to the Applications shortcut. Choose Replace if asked"), nur ohne Finder.
    ``ditto`` erhaelt Signatur und Rechte des Buendels. ``fortschritt(schritt, 3)`` nach Einhaengen, Entfernen der alten
    Kopie und Kopieren - jeder Schritt dauert bei einem Buendel von rund 600 MB Sekunden.

    Der Einhaengeordner entsteht ueber ``temp_ordner_anlegen`` (erbt die Rechte), nicht mit ``tempfile.mkdtemp`` (Waechter
    ``test_temp_rechte``, Volllauf 13.12.2026).
    """
    def _schritt(nummer: int) -> None:
        if fortschritt is not None:
            fortschritt(nummer, 3)

    einhaengen = temp_ordner_anlegen("orbitplay_dmg_")
    try:
        ausfuehren(["hdiutil", "attach", "-nobrowse", "-readonly", "-noautoopen", "-mountpoint", einhaengen, dmg],
                   check=True, capture_output=True, timeout=300)
        try:
            _schritt(1)
            buendel = sorted(n for n in os.listdir(einhaengen) if n.endswith(".app"))
            if not buendel:
                raise FileNotFoundError("Kein .app in %s" % os.path.basename(dmg))
            os.makedirs(ordner, exist_ok=True)
            ziel = os.path.join(ordner, buendel[0])
            if os.path.exists(ziel):
                shutil.rmtree(ziel)
            _schritt(2)
            ausfuehren(["ditto", os.path.join(einhaengen, buendel[0]), ziel], check=True, capture_output=True, timeout=900)
            _schritt(3)
        finally:
            ausfuehren(["hdiutil", "detach", einhaengen, "-force"], check=False, capture_output=True, timeout=120)
    finally:
        try:
            os.rmdir(einhaengen)
        except OSError:
            pass
    return ziel


def app_laeuft(system: str = "", ausfuehren: Callable = subprocess.run) -> bool:
    """Laeuft ``OrbitPlay.exe`` schon? Nur Windows (nach dem Setup, das die App am Ende selbst starten kann); sonst False."""
    if _plattform(system) != "windows":
        return False
    try:
        antwort = ausfuehren(["tasklist", "/FI", "IMAGENAME eq OrbitPlay.exe", "/NH", "/FO", "CSV"],
                             capture_output=True, text=True, timeout=20,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return False
    return "orbitplay.exe" in str(getattr(antwort, "stdout", "") or "").lower()
