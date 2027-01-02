# -*- coding: utf-8 -*-
"""Die Seite „FPKG“ unter Aufgabe 7 „PKG / FPKG“ (seit v1.9.71 bis 12.10.2026 abends ein eigenes Fenster unter
WEITERE TOOLS: „PS5 PKG Dump & Image Converter“).

Eine Oberflaeche in Karten nach dem Vorbild von PS5-PKG-IMAGE-CONVERTER 1.5.3 (Nutzerwunsch 08.10.2026):

* **Umwandeln** - Quelle (ein PS5-Paket ``.pkg`` oder ein Spielordner, per Ablegen oder Klick), Aktion (Erstellen /
  Umwandeln, Extrahieren, Pruefen), Zielformat als Auswahlfeld, Auftrag mit Fortschritt, rechts das Ergebnis.
* **Bibliothek** - die Pakete und Spielordner mit Suche, Cover und technischer Uebersicht.

Die Arbeit am Paket macht ``ffpfsc-pkg-tool`` (:mod:`ps5_validator.utils.ps5_pkg_werkzeug`): lesen, pruefen,
entpacken, bauen. **Umwandeln** eines Pakets entpackt das Spiel in einen Arbeitsordner und uebergibt ihn an
**Aufgabe 1** des Hauptprogramms (``pack_folder`` mit dem gewaehlten Zielformat) - so gelten dort dieselben
Pruefungen, derselbe Fortschritt und die Haken fuer AMPR EMU und BACKPORT; ein Spielordner geht ohne Entpacken
direkt dorthin. **Extrahieren** schreibt den Dump-Ordner direkt ins Ziel. Das Format **Paket** baut aus einem
Spielordner ein Debug-Paket (FPKG) und prueft es danach.

**Faeden:** Arbeitsfaeden fassen nie ein Widget oder eine Tk-Variable an; sie schreiben unter ``self._sperre`` in
``self._z``, ein Takt im Fensterfaden (:meth:`_takt`) liest das (siehe ``project_tk_faden_variablen``).

Seit dem 12.10.2026 (Nutzerwunsch) baut :meth:`Ps5PkgFenster._bauen` ``self.win`` als ``tk.Frame`` statt als
eigenes Popup-Fenster - eingebettet in die Seite ``ui/pkg_fpkg_seite.py`` (Knopf "FPKG"). Name, Attribut
(``FENSTER_ATTRIBUT``) und ``oeffnen()`` blieben bewusst stehen (siehe ``ui/ps4_dump_image.py`` fuer die
ausfuehrlichere Begruendung) - nur ohne SCHLIESSEN mehr: die Seite bleibt wie die anderen Seiten stehen.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
import types
from tkinter import filedialog, messagebox
from typing import Callable

from ps5_validator.utils import ausgabename
from ps5_validator.utils import bibliothek_raster as raster
from ps5_validator.utils import file_io
from ps5_validator.utils import forge_cli as forge
from ps5_validator.utils import i18n
from ps5_validator.utils import konsole_ftp as ftp
from ps5_validator.utils import pfadvergleich
from ps5_validator.utils import pkg_direkt
from ps5_validator.utils import pkg_quelle
from ps5_validator.utils import plattform
from ps5_validator.utils import ps4_paket_signieren
from ps5_validator.utils import ps5_pkg_optionen as opt
from ps5_validator.utils import ps5_pkg_werkzeug as wz
from ps5_validator.utils import quelle_loeschen
from ps5_validator.utils import quellbericht as qb
from ps5_validator.utils import temp_instanzen
from ps5_validator.ui import hauptknoepfe
from ps5_validator.ui import pkg_einbau_karte as einbau_ui
from ps5_validator.ui import ps5_pkg_optionen as optionen_ui
from ps5_validator.ui import pkg_datei_browser as browser_ui
from ps5_validator.ui import spiel_detail_fenster as detail_ui
from ps5_validator.ui import umwandeln_stand

logger = logging.getLogger("PS5Converter.ui.ps5_pkg_fenster")

FENSTER_ATTRIBUT = "_ps5_pkg_fenster"
TAKT_MS = 250

#: Welche Reiter die Seite oben zeigt. Nutzerwunsch 30.10.2026: Bibliothek und Extras nicht mehr anzeigen - und weil
#: die Seite wie die Aufgaben 1 bis 6 aus einer Spalte besteht (Quellfeld im Kopf der Seite ``pkg_fpkg_seite``), gar keine
#: Reiterzeile mehr; "Optionen" ist ein Knopf der Knopfleiste. Die Seiten ``bibliothek`` und ``extras`` werden weiter
#: gebaut und ihr Code ist unveraendert - nur ihr Reiter fehlt. Zurueckholen: die Namen wieder in dieses Tupel schreiben.
SICHTBARE_REITER = ()

EINST_ZIEL = "ps5pkg_ziel"
EINST_FORMAT = "ps5pkg_format"
EINST_BIBLIOTHEK = "ps5pkg_bibliothek"
EINST_AKTION = "ps5pkg_aktion"
EINST_FERN = "ps5pkg_fern"

AKTION_UMWANDELN = "umwandeln"
AKTION_EXTRAHIEREN = "extrahieren"
AKTION_PRUEFEN = "pruefen"
#: Das Paket gleich auf die PS5 entpacken, ohne Kopie auf dem PC (:mod:`pkg_direkt`, seit v1.9.72).
AKTION_KONSOLE = "konsole"
AKTIONEN = (AKTION_UMWANDELN, AKTION_EXTRAHIEREN, AKTION_PRUEFEN, AKTION_KONSOLE)

#: Zielformate: (Schluessel des Hauptprogramms, Kachelname, Endung). ``pkg`` ist kein Format von Aufgabe 1, sondern der
#: Bau eines Debug-Pakets aus einem Spielordner (nur dort waehlbar).
FORMATE = (("ffpkg", "FFPKG", ".ffpkg"), ("ffpfsc", "FFPFSC", ".ffpfsc"), ("ffpfs", "FFPFS", ".ffpfs"),
           ("exfat", "exFAT", ".exfat"), ("pkg", "Paket", ".pkg"))
FORMAT_PAKET = "pkg"
#: Bei diesen Formaten nennt das Fenster nach der Wahl das Tempo der Entpackung auf der Konsole (``main.pfs_speed_hint``).
FORMATE_MIT_RUCKELHINWEIS = ("ffpfsc", "ffpfs")

#: Ein entpacktes Spiel ist groesser als sein Paket (gemessen: 939 MB -> 1,55 GB).
ENTPACKT_FAKTOR = 1.7
#: Dump Forge legt keine Kopie an und liest Abbilder ohne Zwischenordner; das Paket wird nur so gross wie das Spiel
#: (gemessen 16.11.2026: 261,97 MB Spielordner -> 164,41 MB Paket). Das Vielfache gilt der Quelle, die ein Abbild
#: kleiner als das Spiel sein kann (``.ffpfsc``).
FORGE_PLATZ_FAKTOR = 1.2
#: Bei einem LZ4-/zstd-gepackten Spiel: Das Paket entsteht aus den entpackten Dateien, die Quelle ist kleiner als das Spiel
#: (Packs gemessen: 0,9 bis 0,65 der Groesse; das Paket ist so gross wie aus dem ungepackten Spiel) - 1,2 / 0,65 gerundet.
FORGE_PLATZ_FAKTOR_ENTPACKT = 1.8
#: Die Stufen, die Dump Forge meldet - fuer jede gibt es einen Text ``ps5pkg.forge_stage_<Stufe>``.
FORGE_STUFEN = ("extract", "scan", "preflight", "check", "plan", "compress", "write", "verify", "finalize")

_UNZULAESSIG = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
#: Ein Pfad im Spiel (``Media/a/b.bundle``) - ohne Klammern und Doppelpunkt, die eine Meldung des Werkzeugs traegt.
_PFADARTIG = re.compile(r"^[^()\[\]:]+$")


def _haupt(gui):
    return sys.modules.get(type(gui).__module__)


def sauberer_name(text: str) -> str:
    """Ein Dateiname fuer Windows, Linux und macOS."""
    name = _UNZULAESSIG.sub(" ", text or "").strip(" .")
    return re.sub(r"\s+", " ", name)


def anzeigename(info: "wz.PaketInfo") -> str:
    """``Titel [PPSA00000]`` - so heissen Entpackordner und Abbilder."""
    name = os.path.basename(os.path.normpath(info.pfad))
    titel = sauberer_name(info.titel) or sauberer_name(name if info.ist_ordner else os.path.splitext(name)[0])
    if info.title_id and info.title_id not in titel:
        return "%s [%s]" % (titel, info.title_id) if titel else info.title_id
    # Nie leer: ``os.path.join(ziel, "")`` ist der Zielordner selbst, und "Ueberschreiben" leerte dann ihn ganz
    # (Gesamtpruefung 28.11.2026; Titel ungueltig, keine Title-ID, Dateistamm nur aus Punkten wie ". .pkg").
    return titel or "PKG"


def quellname(info: "wz.PaketInfo") -> str:
    """``{name}`` eines Ergebnisses von "Umwandeln": bei einem Paket der Spieltitel ohne Title-ID (Nutzerwahl 13.12.2026, wie
    ``pkg_quelle.titelname`` in den Aufgaben), bei einem Spielordner oder Abbild sein eigener Name ohne Endung (wie Aufgabe 1 bis 6).
    Nie leer - ``os.path.join(ziel, "")`` waere der Zielordner selbst."""
    name = os.path.basename(os.path.normpath(info.pfad))
    stamm = sauberer_name(name if info.ist_ordner else os.path.splitext(name)[0])
    if info.ist_quelle:
        return stamm or sauberer_name(info.titel) or "PKG"
    return sauberer_name(info.titel) or stamm or "PKG"


_GROESSE = re.compile(r"^(?:gr(?:ö|oe)(?:ß|ss)e|size):(<=|>=|<|>)?(\d+(?:[.,]\d+)?)\s*(kb|mb|gb|tb)?$", re.IGNORECASE)
_EINHEIT = {"kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3, "tb": 1024 ** 4, "": 1}
_FW = re.compile(r"^(?:fw|firmware):(<=|>=|<|>)?(\d+(?:[.,]\d+)?)$", re.IGNORECASE)
_SDK = re.compile(r"^sdk:(<=|>=|<|>)?(\d+(?:[.,]\d+)?)$", re.IGNORECASE)


def _fw_als_zahl(text: str) -> float:
    """'9.00' -> 9.0, '11.50' -> 11.5 fuer numerischen Vergleich."""
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return 0.0


def _param_fw_zahl(info: "wz.PaketInfo", schluessel: str) -> float:
    p = info.param if isinstance(info.param, dict) else {}
    return _fw_als_zahl(firmware_text(p.get(schluessel, "")))


def _wort_passt(info: "wz.PaketInfo", wort: str) -> bool:
    klein = wort.lower()
    for vorsatz in ("titel:", "title:"):
        if klein.startswith(vorsatz):
            return klein[len(vorsatz):] in (info.titel or "").lower()
    if klein.startswith("id:"):
        rest = klein[3:]
        return rest in info.title_id.lower() or rest in info.content_id.lower()
    treffer = _GROESSE.match(wort)
    if treffer:
        vergleich = treffer.group(1) or ">="
        grenze = float(treffer.group(2).replace(",", ".")) * _EINHEIT[(treffer.group(3) or "").lower()]
        return {"<": info.groesse < grenze, "<=": info.groesse <= grenze, ">": info.groesse > grenze,
                ">=": info.groesse >= grenze}[vergleich]
    treffer = _FW.match(wort)
    if treffer:
        vergleich, grenze = treffer.group(1) or ">=", _fw_als_zahl(treffer.group(2))
        wert = _param_fw_zahl(info, "requiredSystemSoftwareVersion")
        return {"<": wert < grenze, "<=": wert <= grenze, ">": wert > grenze, ">=": wert >= grenze}[vergleich]
    treffer = _SDK.match(wort)
    if treffer:
        vergleich, grenze = treffer.group(1) or ">=", _fw_als_zahl(treffer.group(2))
        wert = _param_fw_zahl(info, "sdkVersion")
        return {"<": wert < grenze, "<=": wert <= grenze, ">": wert > grenze, ">=": wert >= grenze}[vergleich]
    heu = " ".join([info.titel, info.title_id, info.content_id, os.path.basename(info.pfad)]).lower()
    return klein in heu


def _gruppe_passt(info: "wz.PaketInfo", gruppe: str) -> bool:
    """Alle Woerter einer UND-Gruppe muessen passen; leere Gruppe passt immer."""
    for wort in gruppe.split():
        ausschluss = wort.startswith("-") and len(wort) > 1
        passt = _wort_passt(info, wort[1:] if ausschluss else wort)
        if passt == ausschluss:
            return False
    return True


def suche_passt(info: "wz.PaketInfo", suche: str) -> bool:
    """Passt das Paket zur Suche? ``|`` trennt ODER-Gruppen (mindestens eine muss passen);
    innerhalb einer Gruppe: UND; ``-wort`` schliesst aus; ``titel:``, ``id:``, ``fw:>9.00``,
    ``sdk:>=5``, ``groesse:>50GB`` (auch ``<``, ``>=``, ``<=``) schraenken ein."""
    gruppen = suche.split("|")
    for gruppe in gruppen:
        if _gruppe_passt(info, gruppe.strip()):
            return True
    return False


def firmware_text(wert) -> str:
    """``0x0900000000000000`` -> ``9.00``; sonst der Wert, wie er ist."""
    try:
        zahl = int(str(wert), 16) if str(wert).lower().startswith("0x") else int(wert)
    except (TypeError, ValueError):
        return str(wert or "")
    haupt, neben = (zahl >> 56) & 0xFF, (zahl >> 48) & 0xFF
    return "%x.%02x" % (haupt, neben) if zahl else ""


KATEGORIEN = {0: "Spiel", 1: "Anwendung", 2: "Zusatzinhalt"}


def groesse_anzeige(info: "wz.PaketInfo", t: Callable[..., str], fmt: Callable[[int], str]) -> str:
    """Die Groesse eines Spiels fuer die Anzeige: "wird berechnet", "unbekannt", "mind. X" (unvollstaendig gezaehlt) oder die Zahl."""
    if getattr(info, "groesse_offen", False):
        return t("ps5pkg.size_pending")
    if getattr(info, "groesse_unbekannt", False):
        return t("ps5pkg.size_unknown")
    if getattr(info, "groesse_unvollstaendig", False):
        return t("ps5pkg.size_partial", groesse=fmt(info.groesse))
    return fmt(info.groesse)


def uebersicht(info: "wz.PaketInfo", t: Callable[..., str], fmt: Callable[[int], str]) -> list[tuple[str, str]]:
    """Die Zeilen der technischen Uebersicht - (Eigenschaft, Wert)."""
    p = info.param if isinstance(info.param, dict) else {}
    lokal = p.get("localizedParameters") if isinstance(p.get("localizedParameters"), dict) else {}
    zeilen = [
        ("title", info.titel or "-"),
        ("source", t("ps5pkg.src_folder") if info.ist_ordner
         else t("ps5pkg.src_image", art=info.abbild) if info.ist_abbild
         else (t("ps5pkg.src_debug") if info.debug else (info.typ or "-"))),
        ("size", groesse_anzeige(info, t, fmt)),
        ("title_id", info.title_id or "-"),
        ("content_id", info.content_id or "-"),
        ("concept", str(p.get("conceptId", "") or "-")),
        ("version", str(p.get("contentVersion", "") or "-")),
        ("master", str(p.get("masterVersion", "") or "-")),
        ("firmware", firmware_text(p.get("requiredSystemSoftwareVersion", "")) or "-"),
        ("sdk", firmware_text(p.get("sdkVersion", "")) or "-"),
        ("category", KATEGORIEN.get(p.get("applicationCategoryType"), str(p.get("applicationCategoryType", "-")))),
        ("drm", str(p.get("applicationDrmType", "") or info.drm_typ)),
        ("badge", str(p.get("contentBadgeType", "-"))),
        ("language", str(lokal.get("defaultLanguage", "") or "-")),
    ]
    return [(t("ps5pkg.prop_" + k), v) for k, v in zeilen]


class Ps5PkgFenster:
    """Die Seite. Eine Instanz je Programmlauf (Singleton, siehe :func:`oeffnen`)."""

    def __init__(self, gui, schrift: str, mono: str, pt: Callable[[int], int], vorgabe: str = "",
                 *, master: "tk.Misc | None" = None, karte_bauer: "Callable | None" = None,
                 quelle_bauer: "Callable | None" = None) -> None:
        self.g = gui
        #: Von der Seite ``pkg_fpkg_seite``: baut die Karte (wie ``path_card`` der Aufgabe 1) und das Quellfeld darin.
        self._karte_bauer = karte_bauer
        self._quelle_bauer = quelle_bauer
        self.t = gui._t
        self.c = gui._COLORS
        self.F = schrift
        self.M = mono
        self.pt = pt
        self._master = master
        self.pakete: list[wz.PaketInfo] = []
        self.aktuell: "wz.PaketInfo | None" = None
        self.format_schluessel = "ffpfsc"
        self._sperre = threading.Lock()
        self._z: dict = {"zeilen": [], "prozent": None, "schritt_text": None, "schritt": None, "fertig": None,
                         "gelesen": [], "lesen_laeuft": 0, "scan": [], "bericht": [], "nachlauf": [],
                         "groesse": [], "groesse_zaehler": {},
                         "zaehlt": {},                 # Pfad -> Marke des Zaehlers, der gerade gilt (ein neuer ersetzt den alten)
                         "verworfen": set(),           # Pfade, die aus der Liste genommen wurden: ihr Zaehlen endet
                         "wiederhergestellt": {}}      # Pfad -> Zeit, zu der sein Wiederherstellen endete (``_lesen_starten``)
        self._abbruch = False
        self._schliesst = False
        self._wandert = False                      # Schrittbalken im unbestimmten Modus (_balken_wandern)
        self._takt_id = None
        self._job: "dict | None" = None            # laufender Auftrag
        self._uebergabe: "dict | None" = None      # Hand-off an Aufgabe 1
        self._cover = None
        self._cover_ordner: list[str] = []
        self._staging: list[str] = []
        # Zeilen aus den Rueckfragen vor einem Bau (Laufzeit, Packs, Sonys Metadaten): erst ins Protokoll, wenn der Lauf wirklich
        # startet (:meth:`_protokoll_beim_start`, :meth:`_job_starten`) - sonst stand nach "Abbrechen" einer spaeteren Rueckfrage
        # im Protokoll, was geschehen wuerde, und nichts lief (Pruefung 15.12.2026).
        self._beim_start: list[str] = []
        self._bau: dict = {}                       # Arbeitsordner und Vorher-Stand des laufenden Baus
        self._werkzeug_pfad = ""
        self._werkzeug_forge_pfad = ""
        self._befunde_gezeigt: "set[str]" = set()   # Quellen, deren Vorabbefunde schon im Protokoll stehen
        self.einbau = None                         # die Einbau-Karte der Seite (``_seite_umwandeln``)
        self._bericht_faden: "tuple | None" = None  # (Quelle, Faden) der laufenden Pruefung - ein Bau wartet darauf
        self._bericht_start: float = 0.0            # ``time.monotonic()`` beim Start dieser Pruefung (Lebenszeichen, ``_pruefung_lebt``)
        self._pruefung_war = False                  # lief die Pruefung beim letzten Takt? (STARTEN nachziehen, wenn sie endet)
        self._groesse_status = ""                   # der Zwischenstand, den der Takt zuletzt in die Statuszeile schrieb
        self._einbauten_gemeldet: "tuple | None" = None   # (Pfad, Stand) der Quelle, deren [Pruefung]-Zeilen schon im Protokoll stehen
        self._nachlauf = False                     # die Quelle wird gerade nach einem Erfolg geloescht (``_nach_erfolg``)
        self._nachlauf_quelle = ""
        self._bauen(vorgabe)
        self._takt()

    # ------------------------------------------------------------------
    # Hilfen
    # ------------------------------------------------------------------
    def _einstellung(self, schluessel: str, vorgabe):
        try:
            return self.g._load_setting(schluessel, vorgabe)
        except Exception:  # noqa: BLE001
            return vorgabe

    def _merken(self, schluessel: str, wert) -> None:
        try:
            self.g._save_setting(schluessel, wert)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Einstellung %s nicht gespeichert: %s", schluessel, exc)

    def _wurzeln(self) -> list[str]:
        wurzeln = [os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))]
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            wurzeln.insert(0, str(meipass))
        return wurzeln

    def _werkzeug(self) -> str:
        if not self._werkzeug_pfad or not os.path.isfile(self._werkzeug_pfad):
            self._werkzeug_pfad = wz.werkzeug_suchen(self._wurzeln())
        return self._werkzeug_pfad

    def _werkzeug_forge(self) -> str:
        """Pfad zur Befehlszeile von Dump Forge (Ordner ``Dump-Forge-CLI``); ``""``, wenn es sie hier nicht gibt."""
        if not self._werkzeug_forge_pfad or not os.path.isfile(self._werkzeug_forge_pfad):
            self._werkzeug_forge_pfad = forge.werkzeug_suchen(self._wurzeln())
        return self._werkzeug_forge_pfad

    def _popen_extra(self) -> dict:
        haupt = _haupt(self.g)
        if sys.platform == "win32" and haupt is not None:
            return {"creationflags": getattr(haupt, "_NO_WIN_FLAGS", 0),
                    "startupinfo": haupt._silent_startupinfo()}
        return {}

    def _fmt(self, n: int) -> str:
        try:
            return self.g._fmt_bytes(int(n))
        except Exception:  # noqa: BLE001
            return "%d B" % n

    #: Eine Protokollzeile mit dieser Marke ist ein Hinweis und steht in der Warnfarbe (wie im Status-Log der Aufgaben 1 bis 6).
    HINWEIS_MARKE = "⚠"

    def _protokoll(self, text: str) -> None:
        try:
            self.protokoll.configure(state="normal")
            self.protokoll.insert("end", text + "\n", ("hinweis",) if text.lstrip().startswith(self.HINWEIS_MARKE) else ())
            self.protokoll.see("end")
            self.protokoll.configure(state="disabled")
        except tk.TclError:
            pass

    def _melden(self, text: str) -> None:
        """Aus jedem Faden: eine Zeile fuers Protokoll - die Ausgaben des Werkzeugs in Worten (:meth:`_lesbar`)."""
        text = self._lesbar(text)
        if not text:
            return
        with self._sperre:
            self._z["zeilen"].append(text)

    #: Ausgaben des Werkzeugs, die im Protokoll in Worten stehen - (Muster, Textschluessel). Der Rest bleibt, ohne
    #: die Kennung "[info]" davor. Nutzer 14.10.2026: "im Status-Log verstehe ich nur Bahnhof".
    _LESBAR = (
        (re.compile(r"^\[info\] Paketinhalt wird gelesen"), "ps5pkg.log_reading_contents"),
        (re.compile(r"^\[info\] Paketinhalt gelesen: (?P<anzahl>\d+) Eintraege in (?P<sekunden>\d+) s"),
         "ps5pkg.log_contents_read"),
        (re.compile(r"^\[info\] extract-inner \(members\).*\((?P<anzahl>\d+) member\(s\)\)\s*$"),
         "ps5pkg.log_extracting_files"),
        (re.compile(r"^\[info\] extract-inner\b"), "ps5pkg.log_extracting_all"),
        (re.compile(r"^OK\W+extracted (?P<anzahl>\d+) file"), "ps5pkg.log_extracted"),
        (re.compile(r"^\[info\] (kein Fortschritt je Datei|Entpacken je Datei gescheitert)"), "ps5pkg.log_whole_extract"),
        # Zeilen von wz.ordner_groesse (08.12.2026, standen bis dahin deutsch in jeder Sprache). Der Ordnername ist frei
        # (auch ": " darin), deshalb ist der Rest von rechts verankert ($); Warnungen bekommen die HINWEIS_MARKE.
        (re.compile(r"^\[info\] (?P<name>.+): (?P<anzahl>\d+) Dateien, (?P<gb>\d+\.\d+) GB$"), "ps5pkg.log_ordner_groesse"),
        (re.compile(r"^\[WARNUNG\] (?P<name>.+): (?P<anzahl>\d+) symbolische Verknuepfung\(en\), Junction\(s\) oder "
                    r"Reparsepunkt\(e\) \(z\. B\. OneDrive-Platzhalter\) im Ordner \((?P<beispiele>.*)\) - Dump Forge wandelt "
                    r"so einen Ordner nicht um; entferne sie vor dem Umwandeln$"), "ps5pkg.log_ordner_verknuepfungen"),
        (re.compile(r"^\[WARNUNG\] (?P<name>.+): (?P<anzahl>\d+) Eintraege nicht lesbar - die Groesse ist unvollstaendig "
                    r"\(mindestens (?P<gb>\d+\.\d+) GB in (?P<dateien>\d+) Dateien\)$"), "ps5pkg.log_ordner_unlesbar_mindestens"),
        (re.compile(r"^\[WARNUNG\] (?P<name>.+): (?P<anzahl>\d+) Eintraege nicht lesbar - die Groesse ist unvollstaendig$"),
         "ps5pkg.log_ordner_unlesbar"),
    )

    def _lesbar(self, text: str) -> str:
        text = str(text or "").strip()
        for muster, schluessel in self._LESBAR:
            treffer = muster.search(text)
            if treffer:
                return self.t(schluessel, **treffer.groupdict())
        if text.startswith("[info] "):
            return text[len("[info] "):]
        # Die eigenen Zeilen von forge_cli ("... und N weitere Zeilen dieser Art", 08.12.2026); Forges Zeilen bleiben.
        return forge.zeile_verstaendlich(text, self.t)

    def _status(self, text: str) -> None:
        try:
            self.status_var.set(text)
        except tk.TclError:
            pass

    def _arbeitsordner(self) -> str:
        """Ordner fuer Staging (Entpacken/Bauen/Extrahieren).

        Seit v1.9.83 geht ein eigener, in den Optionen gesetzter Temp-Ordner (``opt.TEMP_ORDNER``) vor - nur
        wenn er wirklich da ist, sonst wie bisher der Temp-Ordner aus den Haupteinstellungen bzw. System-Temp.
        Leer (Vorgabe) aendert nichts am bisherigen Verhalten.
        """
        eigener = str(self._einstellung(opt.TEMP_ORDNER, "")).strip()
        if eigener and os.path.isdir(eigener):
            return eigener
        try:
            basis = self.g._get_runtime_temp_dir()
        except Exception:  # noqa: BLE001
            basis = ""
        return basis if basis and os.path.isdir(basis) else tempfile.gettempdir()

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    def _karte(self, eltern, titel_schluessel: str, polster=(16, 12), flach: bool = False):
        """Eine runde Karte mit Ueberschrift; die Kinder entstehen in der Karte selbst.

        ``pw.Karte`` statt ``_runde_seitenkarte``: Das Hauptprogramm hielte jede Karte seiner Seiten in einer Liste fest,
        ein geschlossenes Fenster liesse sie samt Bildern stehen (``test_fenster_leck``).

        ``flach``: statt der Karte ein schlichter Abschnitt wie bei den Aufgaben 1 bis 6 - ein Rahmen in der Farbe der
        Seite, darueber (wenn ``titel_schluessel`` gesetzt ist) die Beschriftung in Grossbuchstaben.
        """
        if flach:
            abschnitt = tk.Frame(eltern, bg=self.c["bg_main"])
            if titel_schluessel:
                tk.Label(abschnitt, text=self.t(titel_schluessel).upper(), font=(self.F, self.pt(9), "bold"),
                         bg=self.c["bg_main"], fg=self.c["fg_primary"], anchor="w").pack(fill="x", pady=(0, 5))
            return abschnitt
        karte = self.g._pw.Karte(eltern, bg=self.c["bg_card"], padx=polster[0], pady=polster[1])
        tk.Label(karte, text=self.t(titel_schluessel).upper(), font=(self.F, self.pt(9), "bold"),
                 bg=self.c["bg_card"], fg=self.c["fg_primary"], anchor="w").pack(fill="x", pady=(0, 8))
        return karte

    def _pille(self, eltern, schluessel: str, befehl, akzent: bool = False, klein: bool = False):
        """Ein Knopf des Fensters (``pw.Button``: nichts davon bleibt im Hauptprogramm stehen)."""
        optionen = {"style": "Accent.TButton"} if akzent else {}
        return self.g._pw.Button(eltern, text=self.t(schluessel), command=befehl, **optionen)

    def _bauen(self, vorgabe: str) -> None:
        g, t, c = self.g, self.t, self.c
        F, pt = self.F, self.pt
        self.win = tk.Frame(self._master if self._master is not None else g.root, bg=c["bg_main"])
        if self._master is None:
            # Ohne eine Seite, die sie eingebettet reicht (z. B. direkt im Test erzeugt): eine feste Groesse wie
            # das fruehere Popup-Fenster (1240x840), sonst bleibt der Rahmen 1x1 px - Kinder, die auf ein echtes
            # Groessenereignis warten (etwa die FlussZeile der Aktions-Kacheln), bekommen dann nie eines.
            self.win.place(x=0, y=0, width=1240, height=840)
        self.status_var = tk.StringVar(value=t("ps5pkg.status_idle"))
        self.ziel_var = tk.StringVar(value=str(self._einstellung(EINST_ZIEL, "") or ""))
        if not self.ziel_var.get() and hasattr(g, "dest_path"):
            self.ziel_var.set(g.dest_path.get().strip())
        self.aktion_var = tk.StringVar(value=str(self._einstellung(EINST_AKTION, AKTION_UMWANDELN)))
        if self.aktion_var.get() not in AKTIONEN:
            self.aktion_var.set(AKTION_UMWANDELN)
        gespeichert = str(self._einstellung(EINST_FORMAT, opt.STANDARD_FORMAT))
        self.format_schluessel = gespeichert if gespeichert in [f[0] for f in FORMATE] else opt.STANDARD_FORMAT
        self.ueberschreiben_var = tk.BooleanVar(value=False)
        # Auf die PS5 entpacken: die Adresse ist die der Ansicht KONSOLE (ein Feld fuer alle Seiten), der Ordner gemerkt.
        self.adresse_var = g._konsole_ip_var()
        self.fern_var = tk.StringVar(value=str(self._einstellung(EINST_FERN, "/mnt/usb0") or "/mnt/usb0"))
        self._konsole_ansicht = False
        self._konsole_ziel = ("", "")              # (Adresse, Ordner) fuer den Arbeitsfaden - er liest keine Tk-Variable
        self.schritt_var = tk.StringVar(value="0 %")
        self.auftrag_var = tk.StringVar(value=t("ps5pkg.job_ready"))

        #: Fuer ``eng_setzen``: (Teil, "grid"/"pack", Abstand oben/unten normal, auf einem sehr niedrigen Bildschirm).
        self._knapp = self._engste = False
        self._abstaende: "list[tuple]" = []
        # Statuszeile und Knopfleiste unten (zuerst packen - sonst quetscht sie die Mindesthoehe weg)
        # Wie bei den Aufgaben 1 bis 6 (``status_label``, ``telemetry_label``): der Text rechts unten, kursiv, darunter klein, was
        # noch laeuft - hier das Lebenszeichen. Links steht nur der Zaehler der Quellen, und nur, wenn es mehrere sind.
        status = tk.Frame(self.win, bg=c["bg_main"], padx=14, pady=5)
        status.pack(side="bottom", fill="x")
        status.columnconfigure(1, weight=1)
        self._statuszeile = status
        self.zaehler_var = tk.StringVar(value="")
        self.zaehler_label = tk.Label(status, textvariable=self.zaehler_var, font=(F, pt(9), "italic"), bg=c["bg_main"],
                                      fg=c["fg_secondary"], anchor="w")
        self.zaehler_label.grid(row=0, column=0, sticky="w")
        self.zaehler_label.grid_remove()            # erst bei mehreren Quellen (``_liste_fuellen``)
        self.status_label = tk.Label(status, textvariable=self.status_var, font=(F, pt(9), "italic"), bg=c["bg_main"],
                                     fg=c["fg_secondary"], anchor="e", justify="right")
        self.status_label.grid(row=0, column=1, sticky="e")
        status.bind("<Configure>", lambda e: self.status_label.configure(wraplength=max(200, e.width - 200)), add="+")
        self.lebt_var = tk.StringVar(value="")
        self.lebt_label = tk.Label(status, textvariable=self.lebt_var, font=(F, pt(8)), bg=c["bg_main"],
                                   fg=c["fg_secondary"], anchor="e", justify="right")
        self.lebt_label.grid(row=1, column=0, columnspan=2, sticky="e")
        self.lebt_label.grid_remove()               # ohne Lauf ganz aus dem Raster (wie ``telemetry_label``)
        rumpf = tk.Frame(self.win, bg=c["bg_main"])
        rumpf.pack(fill="both", expand=True)
        rumpf.columnconfigure(0, weight=1)
        rumpf.rowconfigure(2, weight=1)
        # Seit 30.10.2026 keine Reiterzeile mehr (``SICHTBARE_REITER``): Die Seite besteht wie die Aufgaben 1 bis 6 aus
        # einer Spalte; Quelle waehlt das Quellfeld der Seite ``pkg_fpkg_seite``.
        self._navigation(rumpf)
        if self._nav:
            tk.Frame(rumpf, height=1, bg=c["border"]).grid(row=1, column=0, sticky="ew", padx=14)
        flaeche = tk.Frame(rumpf, bg=c["bg_main"])
        flaeche.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 0))
        flaeche.columnconfigure(0, weight=1)
        flaeche.rowconfigure(0, weight=1)
        self.seiten = {"umwandeln": tk.Frame(flaeche, bg=c["bg_main"]),
                       "bibliothek": tk.Frame(flaeche, bg=c["bg_main"]),
                       "extras": tk.Frame(flaeche, bg=c["bg_main"])}
        for seite in self.seiten.values():
            seite.grid(row=0, column=0, sticky="nsew")
        self._seite_umwandeln(self.seiten["umwandeln"])
        self._seite_bibliothek(self.seiten["bibliothek"])
        self._seite_extras(self.seiten["extras"])
        self._seite_zeigen("umwandeln")

        self.win.bind("<Destroy>", self._bei_zerstoerung, add="+")
        self._aktion_anwenden()
        self._bibliothek_laden()
        if vorgabe:
            self.win.after(200, lambda: self._pakete_hinzufuegen([p for p in vorgabe.split(os.pathsep) if p.strip()]))

    def eng_setzen(self, stufe: int) -> None:
        """Sehr niedriger Bildschirm (Stufe 2, siehe ``pkg_fpkg_seite``): Die Abschnitte ruecken zusammen, das Protokoll
        verlangt nur noch zwei Zeilen und der Hinweis zum Zielformat darf breiter umbrechen - sonst verschwand das Protokoll
        unter dem Rand (1080p bei 150 %). Stufe 3: dazu der Hinweis zum Zielformat in einer Zeile, und die Haken teilen sich die
        Zeilen (:meth:`_haken_anordnen`)."""
        knapp, engste = stufe >= 2, stufe >= 3
        if (knapp, engste) == (self._knapp, self._engste):
            return
        self._knapp, self._engste = knapp, engste
        self.einbau.hinweis_einzeilig_setzen(engste)
        self.paket_playgo.configure(font=(self.F, 1) if engste else (self.F, self.pt(9), "bold"))      # ist immer leer
        for teil, art, normal, eng in self._abstaende:
            weg = not teil.winfo_manager()                      # ausgeblendet (``rest_zeigen``): danach wieder herausnehmen
            getattr(teil, art + "_configure")(pady=eng if knapp else normal)
            if weg:
                getattr(teil, "grid_remove" if art == "grid" else "pack_forget")()
        self._statuszeile.configure(pady=0 if knapp else 5)
        self.protokoll.configure(height=1 if knapp else 3)            # den Rest der Hoehe nimmt es ohnehin
        if self.bauform_reihe.winfo_manager():
            self.bauform_reihe.pack_configure(pady=(2 if knapp else 12, 0))
        self._haken_ort = None                                        # die Zeilenabstaende der Haken neu setzen
        rahmen = next(iter(self.nach_erfolg_haken.values())).master
        self._haken_anordnen(rahmen.winfo_width() if rahmen.winfo_width() > 1 else 0)
        self.einbau.hinweis_breite_setzen(einbau_ui.HINWEIS_WEIT if knapp else einbau_ui.HINWEIS_MAX)

    def _navigation(self, eltern) -> None:
        c, F, pt = self.c, self.F, self.pt
        self._nav: dict[str, tuple[tk.Frame, tk.Label, tk.Label]] = {}
        if not SICHTBARE_REITER:
            return
        leiste = tk.Frame(eltern, bg=c["bg_main"])
        leiste.grid(row=0, column=0, sticky="ew", padx=14, pady=(8, 0))
        for schluessel, text in (("umwandeln", "ps5pkg.nav_convert"), ("bibliothek", "ps5pkg.nav_library"),
                                 ("extras", "ps5pkg.nav_extras"), ("optionen", "ps5pkg.nav_options")):
            if schluessel not in SICHTBARE_REITER:
                continue
            rahmen = tk.Frame(leiste, bg=c["bg_main"], cursor="hand2")
            rahmen.pack(side="left", padx=(0, 24))
            # Das Symbol der frueheren Leiste links entfaellt; das (leere, ungepackte) Label bleibt, damit ``_nav`` und
            # ``_seite_zeigen`` ihre Form behalten.
            symbol = tk.Label(rahmen, text="", bg=c["bg_main"], fg=c["fg_secondary"])
            name = tk.Label(rahmen, text=self.t(text), font=(F, pt(11)), bg=c["bg_main"], fg=c["fg_secondary"],
                            padx=2, pady=4)
            name.pack()
            strich = tk.Frame(rahmen, height=2, bg=c["bg_main"])
            strich.pack(fill="x")
            rahmen._strich = strich
            # "Optionen" ist keine Seite, sondern ein Dialog: Der Eintrag bleibt nie als gewaehlte Seite stehen.
            befehl = self._optionen_oeffnen if schluessel == "optionen" else (lambda s=schluessel: self._seite_zeigen(s))
            for w in (rahmen, name, strich):
                w.bind("<Button-1>", lambda _e, b=befehl: b())
            self._nav[schluessel] = (rahmen, symbol, name)

    def _seite_zeigen(self, schluessel: str) -> None:
        c = self.c
        self.seiten[schluessel].tkraise()
        for name, seite in self.seiten.items():          # per tkraise verdeckt ist "mapped", aber nie zu sehen: fuer die Diagnose
            seite.diagnose_verdeckt = name != schluessel
        for name, (rahmen, symbol, text) in self._nav.items():
            aktiv = name == schluessel
            text.configure(fg=c["fg_primary"] if aktiv else c["fg_secondary"])
            rahmen._strich.configure(bg=c["fg_accent"] if aktiv else c["bg_main"])
        self.aktuelle_seite = schluessel
        if hasattr(self, "start_knopf"):
            self._knoepfe_pruefen()

    # ---------------- Seite Umwandeln ----------------
    def _seite_umwandeln(self, seite) -> None:
        g, t, c = self.g, self.t, self.c
        F, pt = self.F, self.pt
        pw = g._pw
        seite.columnconfigure(0, weight=1)
        seite.rowconfigure(0, weight=1)

        # Seit dem 12.10.2026 (Nutzerwunsch) kein eigener Seitentitel mehr: Die Seite liegt eingebettet unter
        # "7. PKG / FPKG" (Knopf "FPKG"), die schon eine Ueberschrift traegt - und der Platz fehlte sonst der
        # Karte AUFTRAG (Schrittfortschritt/Auftragsschritte waren bei kleiner Fensterhoehe kaum noch zu sehen).
        # QUELLE+ZIELFORMAT+AUFTRAG stapeln sich hier; bei knapper Fensterhoehe reichten
        # sie ueber den sichtbaren Bereich hinaus, ohne jede Moeglichkeit zu rollen
        # (derselbe Fund wie bei den Seiten Extras und Bibliothek, 18.10.2026: gemessen
        # 901 px Inhalt gegen 750 px sichtbar). Nur diese Spalte wird eingepackt - die
        # rechte Spalte bleibt direkt in "seite", damit sie weiter ueber die Zeilenhoehe
        # von "seite" mitwaechst statt auf ihre eigene Inhaltsgroesse zu schrumpfen.
        # Seit 31.10.2026 (Nutzerwunsch) rollt die Seite nicht mehr: Sie steht in einem einfachen Rahmen, und das
        # Protokoll nimmt die uebrige Hoehe (es wird kuerzer, statt dass die Seite rollen muss).
        links = tk.Frame(seite, bg=c["bg_main"])
        links_aussen = links
        links_aussen.grid(row=0, column=0, sticky="nsew")
        links.columnconfigure(0, weight=1)
        links.rowconfigure(4, weight=1)
        # Seit 30.10.2026 eine einzige Spalte wie bei den Aufgaben 1 bis 6: Die Spalte rechts mit ERGEBNIS und Protokoll
        # ist weggefallen, beides steht unter AUFTRAG (``unten``) und rollt mit. ``spalte_rechts`` heisst weiter so
        # (Protokoll und Ergebnis liegen in ihr).
        rechts = tk.Frame(links, bg=c["bg_main"])
        rechts.grid(row=4, column=0, sticky="nsew", pady=(8, 4))
        self.spalte_rechts = rechts
        # Die Knopfleiste steht wie bei den Aufgaben 1 bis 6 unter den Abschnitten, das Protokoll darunter.
        self._leiste_bauen(links)

        # Die Karte wie ``path_card`` der Aufgabe 1 (getoent, runde Ecken): Quelle, Paket, Aktion, Ziel und Zielformat
        # stehen darin, Knopfleiste, Auftrag und Protokoll darunter auf dem Hauptbild. Ohne die Seite (``karte_bauer``
        # fehlt, z. B. im Test) stehen die Abschnitte lose in der Rollflaeche.
        if self._karte_bauer is not None:
            karte, konf = self._karte_bauer(links)
            karte.grid(row=0, column=0, sticky="ew")
            konf.columnconfigure(0, weight=1)
        else:
            konf = links
        basis = 0
        if self._quelle_bauer is not None:
            feld = self._quelle_bauer(konf)
            feld.grid(row=0, column=0, sticky="ew", pady=(0, 16))
            self._abstaende.append((feld, "grid", (0, 16), (0, 4)))
            basis = 1

        # QUELLE: Die Wahl trifft das Quellfeld oben in der Karte (``pkg_fpkg_seite``, erkennt PS4/PS5 selbst); hier
        # steht das gewaehlte Paket mit seinen Angaben und darunter, was damit geschehen soll. Die Ablagezone und ihre
        # beiden Knoepfe werden weiter gebaut (Befehle und Ziele unveraendert), aber nicht angezeigt.
        quelle = self._karte(konf, "", flach=True)
        self.quelle_karte = quelle
        quelle.grid(row=basis + 1, column=0, sticky="ew", pady=(6, 0))
        oben = tk.Frame(quelle, bg=c["bg_main"])
        oben.columnconfigure(0, weight=1)
        self.ablage = tk.Canvas(oben, height=74, bg=c["bg_main"], highlightthickness=0, cursor="hand2")
        self.ablage.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.ablage.bind("<Configure>", self._ablage_malen)
        self.ablage.bind("<Button-1>", lambda _e: self._datei_waehlen())
        rechts_k = tk.Frame(oben, bg=c["bg_main"])
        rechts_k.grid(row=0, column=1, sticky="ns")
        self._pille(rechts_k, "ps5pkg.choose_file", self._datei_waehlen, klein=True).pack(fill="x", pady=(0, 6))
        self._pille(rechts_k, "ps5pkg.choose_folder", self._ordner_waehlen, klein=True).pack(fill="x")
        haupt = _haupt(g)
        dnd = getattr(haupt, "DND_FILES", None)
        if dnd:
            try:
                self.ablage.drop_target_register(dnd)
                self.ablage.dnd_bind("<<Drop>>", self._abgelegt)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Ablegen nicht verfuegbar: %s", exc)

        # Das gewaehlte Paket steht fuer sich: kleine Ueberschrift, Titel, Pfad - und erst darunter, mit Abstand, die
        # Aktionen (Nutzer 11.10.2026: "viel zu nah beim Erstellen-Knopf, unuebersichtlich").
        self.paket_kopf = tk.Label(quelle, text=t("ps5pkg.selected_caption").upper(), font=(F, pt(9), "bold"),
                                   bg=c["bg_main"], fg=c["fg_primary"], anchor="w")
        # Seit 31.10.2026 nicht mehr angezeigt (Nutzerwunsch: "soll bitte weg aus der Anzeige"): Die Felder bleiben
        # bestehen und werden weiter gefuellt (Tests, Spielinfo), stehen aber nicht im Raster der Seite.
        self.paket_titel = tk.Label(quelle, text=t("ps5pkg.no_source"), font=(F, pt(13), "bold"),
                                    bg=c["bg_main"], fg=c["fg_primary"], anchor="w")
        zeile = tk.Frame(quelle, bg=c["bg_main"])
        self.paket_pfad = tk.Label(zeile, text="", font=(F, pt(9)), bg=c["bg_main"], fg=c["fg_secondary"], anchor="w")
        self.paket_pfad.pack(side="left", fill="x", expand=True)
        self.paket_typ = tk.Label(zeile, text="", font=(F, pt(9)), bg=c["bg_main"], fg=c["fg_accent"], padx=10)
        self.paket_typ.pack(side="right")
        self.paket_playgo = tk.Label(quelle, text="", font=(F, pt(9), "bold"), bg=c["bg_main"],
                                     fg=c.get("fg_warning", "#f0a32e"), anchor="w")
        self.paket_playgo.pack(fill="x")
        # Die Aktionen (Umwandeln, Extrahieren, Pruefen, Auf die PS5 entpacken) stehen seit 31.10.2026 im Auswahlfeld
        # ZIELFORMAT (``format_box``); die Aktionsvariable und alles, was von ihr abhaengt, ist unveraendert. Die Zeilen
        # Zielordner / Konsole haengen sich hinter das Paket (``aktion_reihe``).
        self.aktion_reihe = self.paket_playgo
        ziel = tk.Frame(quelle, bg=c["bg_main"])
        ziel.pack(fill="x", pady=(8, 0))
        self.ziel_reihe = ziel
        self._abstaende.append((ziel, "pack", (8, 0), (0, 0)))
        ziel.columnconfigure(1, weight=1)
        # Wie die Zielordner-Zeile der Aufgaben 1 bis 6: die Beschriftung in Grossbuchstaben darueber, Feld und Knopf darunter.
        tk.Label(ziel, text=t("ps5pkg.target_folder").upper(), font=(F, pt(9), "bold"), bg=c["bg_main"],
                 fg=c["fg_primary"], anchor="w").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 5))
        self.ziel_feld = pw.Entry(ziel, textvariable=self.ziel_var, font=(F, pt(12)), bg=c["bg_main"],
                                  fg=c["fg_primary"], insertbackground=c["fg_primary"], relief="flat")
        self.ziel_feld.grid(row=1, column=0, columnspan=2, sticky="ew", ipady=3)
        pw.Button(ziel, text=g._t("main.choose_folder_button"), command=self._ziel_waehlen, hoehe=36, fett=True).grid(
            row=1, column=2, padx=(8, 0))
        self._nach_erfolg_haken_bauen(quelle)       # baut auch "Vorhandenes ueberschreiben": alle fuenf Haken teilen sich ein Raster
        # Auf die PS5 entpacken: statt des Zielordners auf dem PC die Adresse und der Ordner auf der Konsole. Erst
        # sichtbar, wenn diese Aktion gewaehlt ist (:meth:`_aktion_anwenden`).
        fern = tk.Frame(quelle, bg=c["bg_main"])
        self.fern_reihe = fern
        fern.columnconfigure(1, weight=1)
        optionen = dict(font=(F, pt(10)), bg=c["bg_main"], fg=c["fg_primary"], insertbackground=c["fg_primary"],
                        relief="flat")
        tk.Label(fern, text=t("ps5pkg.console_address"), font=(F, pt(10)), bg=c["bg_main"], fg=c["fg_secondary"]).grid(
            row=0, column=0, sticky="w", padx=(0, 12))
        self.adresse_feld = pw.Entry(fern, textvariable=self.adresse_var, **optionen)
        self.adresse_feld.grid(row=0, column=1, sticky="ew", ipady=3)
        tk.Label(fern, text=t("ps5pkg.console_folder"), font=(F, pt(10)), bg=c["bg_main"], fg=c["fg_secondary"]).grid(
            row=1, column=0, sticky="w", padx=(0, 12), pady=(6, 0))
        self.fern_feld = pw.Entry(fern, textvariable=self.fern_var, **optionen)
        self.fern_feld.grid(row=1, column=1, sticky="ew", ipady=3, pady=(6, 0))
        self.fern_feld.bind("<KeyRelease>", lambda _e: self._ergebnis_fuellen(), add="+")
        hinweis = tk.Label(fern, text=t("ps5pkg.console_hint"), font=(F, pt(9)), bg=c["bg_main"], fg=c["fg_secondary"],
                           anchor="w", justify="left", wraplength=520)
        hinweis.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        # Der Umbruch folgt der Breite der Zeile (das Label selbst hat auf dem Hauptbild die Groesse seines Textes).
        fern.bind("<Configure>", lambda e: hinweis.configure(wraplength=max(120, e.width - 6)), add="+")

        # ZIELFORMAT
        formate = self._karte(konf, "", flach=True)
        formate.grid(row=basis, column=0, sticky="ew")
        # Wie die Karte der Aufgaben 1 bis 6 (Nutzerwunsch 17.11.2026: "so aussieht wie bei Aufgabe 1 bis 6"): ZIELFORMAT ->
        # KOMPRESSION (PFS) -> WORKER -> PRUEFUNG in einer Zeile mit Pfeilen, darunter der Hinweis, rechts daneben BEIM
        # ERSTELLEN EINBAUEN (AMPR EMU, PlayGo, DLC EMU, BACKPORT) - mit denselben Variablen und Befehlen wie dort
        # (``pkg_einbau_karte``). Der Lauf, der aus diesem Fenster an Aufgabe 1 geht, liest genau diese Felder.
        self.einbau = einbau_ui.EinbauKarte(self, formate)
        self.einbau.rahmen.pack(fill="x", anchor="w")
        format_titel = tk.Label(self.einbau.reihe, text=t("ps5pkg.card_format").upper(), font=(F, pt(9), "bold"),
                                bg=c["bg_main"], fg=c["fg_primary"], anchor="w")
        # Seit 31.10.2026 (Nutzerwunsch) ein Auswahlfeld wie ZIELFORMAT bei Aufgabe 1 (direkt unter QUELLE) statt fuenf
        # Kacheln und der Aktionszeile: die fuenf Formate ("Umwandeln zu ...") und die Aktionen Extrahieren, Pruefen und
        # Auf die PS5 entpacken. Wirkung wie zuvor: ``_format_waehlen`` und ``_aktion_geaendert``.
        self.format_var = tk.StringVar(value="")
        self.format_box = pw.Combobox(self.einbau.reihe, textvariable=self.format_var, state="readonly", kompakt=True,
                                      values=tuple(e[2] for e in self._format_eintraege()), font=(F, pt(10)))
        self.format_box.bind("<<ComboboxSelected>>", self._format_gewaehlt)
        self._format_anzeigen()
        self.einbau.kopf_bauen(format_titel, self.format_box)
        self._bauform_reihe_bauen(formate)

        # Der Auftrag steht wie bei den Aufgaben 1 bis 6 in der Aktionsleiste (``_leiste_bauen``): ein Balken mit Prozentzahl, rechts
        # daneben der Text. Die Werte des Schrittbalkens (``balken``) und des Gesamtbalkens (``balken_gesamt``) laufen weiter - der
        # Schrittbalken ist nicht zu sehen, die Leiste zeigt den Gesamtstand.
        self.datei_var = tk.StringVar(value="")

        # ERGEBNIS (Ausgabe, Titel-ID, Inhalt, Groesse, Freier Platz): Die Chips sind seit 31.10.2026 nicht mehr zu sehen
        # (Nutzerwunsch); die Werte werden weiter gefuellt (``_ergebnis_fuellen``), die Anzeige entfaellt.
        self.ergebnis_var = {schluessel: tk.StringVar(value="") for schluessel in
                             ("output", "title_id", "content", "size", "free")}
        # Das Cover steht seit dem 13.10.2026 (Nutzerwunsch) nicht mehr hier, sondern wie bei den Aufgaben 1 bis 6 in der
        # Seitenleiste (:meth:`_spielinfo_zeigen`); der Knopf "Vorschau oeffnen" ist entfallen.
        # Das Protokoll liegt unter dem Auftrag: In der Karte AUFTRAG blieb ihm bei normaler Fensterhoehe keine Hoehe -
        # der Text war nicht zu sehen. Es hat eine feste Hoehe (die Seite rollt); die Breite bestimmt die Spalte
        # (width=1), nicht der Text.
        self.protokoll = pw.Text(rechts, height=3, width=1, font=(self.M, pt(10)), bg=c["console_bg"],
                                 fg=c["console_fg"], relief="flat", wrap="word", state="disabled")
        self.protokoll.pack(fill="both", expand=True, pady=(4, 0))
        self._abstaende += [(rechts, "grid", (8, 4), (2, 0)), (self.protokoll, "pack", (4, 0), (0, 0))]
        # Hinweise ("⚠ PlayGo-Dateien gefunden ...", "⚠ DLC-Inhalte gefunden ...") in der Warnfarbe, fett - wie im Bild des Nutzers.
        self.protokoll.tag_configure("hinweis", foreground=c.get("fg_warning", "#f0a32e"), font=(self.M, pt(10), "bold"))
        self._protokoll_menue_einrichten()
        # Seit 17.11.2026 ohne Abstand nach jeder Meldung (frueher 14.10.2026 mit): Das Protokoll sieht aus wie bei den Aufgaben 1
        # bis 6 - Schrift 10 pt, Zeile an Zeile.
        # Alles unter dem Quellfeld: Zielformat, Paket, Knopfleiste, Auftrag, Protokoll (siehe ``rest_zeigen``).
        self._rest = (formate, quelle, self.leiste, rechts)
        self._rest_sichtbar = True

    def rest_zeigen(self, sichtbar: bool) -> bool:
        """Blendet alles unter dem Quellfeld ein oder aus (31.10.2026: Die Seite zeigt vor der ersten gueltigen Wahl nur QUELLE).

        Die Abschnitte bleiben gebaut und werden nur aus dem Raster genommen - ihre Werte, Befehle und das Protokoll
        arbeiten weiter. Liefert ``True``, wenn sich etwas geaendert hat.
        """
        if sichtbar == self._rest_sichtbar:
            return False
        for teil in self._rest:
            try:
                teil.grid() if sichtbar else teil.grid_remove()
            except tk.TclError:
                pass
        self._rest_sichtbar = sichtbar
        return True

    def _leiste_bauen(self, eltern) -> None:
        """Die Aktionsleiste wie bei den Aufgaben 1 bis 6 (``action_bar``): STARTEN, ABBRECHEN, dann - nur waehrend eines Laufs - der
        Fortschrittsbalken mit der Prozentzahl, und rechts daneben der Text (im Leerlauf die Groesse der Quelle, im Lauf die
        Dateizeile des Werkzeugs).

        Nutzerwunsch 17.11.2026: Fortschrittsbalken, Prozentzahl und Text sollen aussehen wie bei den anderen Aufgaben. "Updates
        Online", "Dateien anzeigen", "Details" und "Optionen" liegen im Rechtsklick-Menue des Protokolls
        (``_protokoll_menue_einrichten``). Die Leiste steht unter dem Abschnitt Quelle/Zielformat (Zeile 2 der Rollflaeche), darunter
        das Protokoll.
        """
        c, F, pt = self.c, self.F, self.pt
        leiste = tk.Frame(eltern, bg=c["bg_main"])
        leiste.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        self._abstaende.append((leiste, "grid", (14, 0), (4, 0)))
        # Wie ``action_bar`` des Hauptfensters: der Balken ist die einzige dehnbare Spalte und gibt den Platz her, den Prozentzahl
        # und Text rechts davon brauchen.
        leiste.columnconfigure(2, weight=1, minsize=200)
        leiste.columnconfigure(3, weight=0, minsize=56)
        self.leiste = leiste
        # STARTEN und ABBRECHEN wie bei Aufgabe 1 (``run_btn``/``abort_btn``): derselbe Text, dieselbe Groesse.
        haupt = hauptknoepfe.starten_abbrechen(self.g, leiste, self.g._t("action.start"), self._starten, self._abbrechen)
        if haupt is not None:
            self.start_knopf, self.abbrechen_knopf = haupt
        else:
            self.start_knopf = self._pille(leiste, "action.start", self._starten, akzent=True)
            self.abbrechen_knopf = self._pille(leiste, "action.cancel", self._abbrechen)
        self.start_knopf.grid(row=0, column=0, padx=(0, 12))
        self.abbrechen_knopf.grid(row=0, column=1, padx=(0, 24))
        self.abbrechen_knopf.configure(state="disabled")
        pw = self.g._pw
        # Der Schrittbalken ist nicht zu sehen (kein Elternfenster im Raster), laeuft aber mit - Tests und Anzeige-Logik lesen ihn.
        self._balken_versteck = tk.Frame(self.win)
        self.balken = pw.Progressbar(self._balken_versteck, mode="determinate", maximum=100.0)
        self.balken_gesamt = pw.Progressbar(leiste, mode="determinate", maximum=100.0)
        self.balken_gesamt.grid(row=0, column=2, sticky="ew", ipady=5)
        self.prozent_var = tk.StringVar(value="0 %")
        self.prozent_label = tk.Label(leiste, textvariable=self.prozent_var, width=5, anchor="e", font=(F, pt(11), "bold"),
                                      bg=c["bg_main"], fg=c["fg_accent"])
        self.prozent_label.grid(row=0, column=3, padx=(15, 0), sticky="e")
        self.groesse_var = tk.StringVar(value="")
        self.groesse_label = tk.Label(leiste, textvariable=self.groesse_var, font=(F, pt(9), "bold"), bg=c["bg_main"],
                                      fg=c["fg_primary"], anchor="w", justify="left", wraplength=520)
        self.groesse_label.grid(row=0, column=4, padx=(15, 0), sticky="w")
        self._fortschritt_sichtbar = True
        self._fortschritt_zeigen(False)             # im Leerlauf unsichtbar, wie ``progress`` und ``percent_label``

    def _fortschritt_zeigen(self, an: bool) -> None:
        """Balken und Prozentzahl nur waehrend eines Laufs (``_launch_task`` / Ende dort); der Text daneben bleibt."""
        if an == self._fortschritt_sichtbar:
            return
        self._fortschritt_sichtbar = an
        for teil in (self.balken_gesamt, self.prozent_label):
            try:
                teil.grid() if an else teil.grid_remove()
            except tk.TclError:
                pass

    def _groesse_text(self) -> str:
        """Der Text rechts neben dem Balken: im Lauf die Dateizeile (was gerade entsteht), sonst die Groesse der Quelle."""
        if self._job is not None:
            return self.datei_var.get()
        info = self.aktuell
        if info is not None and info.groesse_offen:
            return self.t("ps5pkg.size_pending")
        if info is not None and (info.groesse_unbekannt or info.groesse_unvollstaendig):
            return groesse_anzeige(info, self.t, self._fmt)
        if info is None or not info.groesse:
            return ""
        try:
            return self._fmt(int(info.groesse))
        except (TypeError, ValueError):
            return ""

    def _aktion_moeglich(self, aktion: str) -> bool:
        """Ein Spielordner oder Abbild kennt nur Erstellen / Umwandeln - entpacken und pruefen gibt es nur fuer Pakete."""
        info = self.aktuell
        return info is None or not info.ist_quelle or aktion == AKTION_UMWANDELN

    def _format_moeglich(self, schluessel: str) -> bool:
        """Das Format Paket (Bau eines Debug-Pakets) gibt es fuer einen Spielordner und ein Abbild.

        Aus einem Abbild geht hier nur das Paket: ``.ffpkg``, ``.ffpfsc``, ``.ffpfs`` und ``.exFAT`` baut das Hauptprogramm
        (Aufgaben 1 bis 6), nicht dieser Bereich.
        """
        info = self.aktuell
        if info is None:
            return True
        if info.ist_abbild:
            return schluessel == FORMAT_PAKET
        return schluessel != FORMAT_PAKET or info.ist_ordner

    def _format_eintraege(self) -> "list[tuple[str, str, str]]":
        """Die Eintraege des Auswahlfelds als (Art, Schluessel, Text): erst die Formate, dann die uebrigen Aktionen."""
        t = self.t
        # Seit 01.11.2026 nur die Endung (Nutzerwunsch: ".ffpkg", ".ffpfsc", ".ffpfs", ".exFAT", ".pkg" ohne "Umwandeln zu").
        liste = [("format", schluessel, ".exFAT" if schluessel == "exfat" else endung)
                 for schluessel, _name, endung in FORMATE]
        liste += [("aktion", AKTION_EXTRAHIEREN, t("ps5pkg.action_extract")),
                  ("aktion", AKTION_PRUEFEN, t("ps5pkg.action_check")),
                  ("aktion", AKTION_KONSOLE, t("ps5pkg.action_console"))]
        return liste

    def _format_anzeigen(self) -> None:
        """Zeigt Format beziehungsweise Aktion im Auswahlfeld (nach Wahl, Optionen, Aktionswechsel, beim Start)."""
        aktion = self.aktion_var.get()
        text = ""
        for art, schluessel, eintrag in self._format_eintraege():
            if (art == "aktion" and schluessel == aktion) or (
                    art == "format" and aktion == AKTION_UMWANDELN and schluessel == self.format_schluessel):
                text = eintrag
                break
        if self.format_var.get() != text:
            self.format_var.set(text)

    def sprache_nachziehen(self) -> None:
        """Nach einem Sprachwechsel: Auswahllisten und Ruhestatus in der neuen Sprache (``_seiten_umbeschriften``)."""
        self.format_box.configure(values=tuple(e[2] for e in self._format_eintraege()))
        self._format_anzeigen()
        optionen = getattr(self.g, "_bauform_options", None)
        if self.bauform_box is not None and optionen:
            self.bauform_box.configure(values=tuple(optionen))
        self._einbau_abgleichen()
        if self.einbau is not None:                  # andere Textbreiten: die Gruppe kann nicht mehr daneben passen
            self.einbau.rahmen.after_idle(self.einbau._platz_pruefen)
        if self.status_var.get() in set(i18n.STRINGS["ps5pkg.status_idle"].values()):
            self.status_var.set(self.t("ps5pkg.status_idle"))     # sonst haelt der Takt ihn fuer eine fremde Meldung
        if hasattr(self, "liste"):
            # Zeilen an Ort und Stelle: ein Neufuellen waehlte neu und setzte die Fortschrittsanzeige zurueck.
            for info in self.pakete:
                if self.liste.exists(info.pfad):
                    self.liste.item(info.pfad, values=self._listenwerte(info))
            if self.zaehler_var.get():
                self.zaehler_var.set(self.t("ps5pkg.counter", shown=len(self.liste.get_children()),
                                            total=len(self.pakete)))
        if self.aktuell is not None:                 # Quellzeile und Eigenschaften, ohne die Anzeige zurueckzusetzen
            self.paket_pfad.configure(text="%s · %s" % (self.aktuell.pfad, self._groesse_von(self.aktuell)))
            self.paket_typ.configure(text=self._plakette(self.aktuell))
            if hasattr(self, "tech"):
                self._tech_fuellen(self.aktuell)
        for platz, holen, schluessel in getattr(self, "_menue_texte", ()):
            self.protokoll_menue.entryconfigure(platz, label=holen(schluessel))
        dialog = getattr(self, optionen_ui.DIALOG_ATTRIBUT, None)
        if dialog is not None:
            dialog.sprache_nachziehen()

    def _format_gewaehlt(self, _e=None) -> None:
        wahl = self.format_var.get()
        for art, schluessel, eintrag in self._format_eintraege():
            if eintrag != wahl:
                continue
            if art == "format":
                self._format_waehlen(schluessel)
            elif not self._aktion_moeglich(schluessel):
                self._status(self.t("ps5pkg.action_only_package"))
                self._format_anzeigen()                  # das Feld springt auf die bisherige Wahl zurueck
            else:
                self.aktion_var.set(schluessel)
                self._aktion_geaendert()
            return
        self._format_anzeigen()

    def _format_waehlen(self, schluessel: str) -> None:
        if not self._format_moeglich(schluessel):
            self._status(self.t("ps5pkg.format_only_package" if self.aktuell is not None and self.aktuell.ist_abbild
                                else "ps5pkg.format_only_folder"))
            self._format_anzeigen()                  # das Feld springt auf das bisherige Format zurueck
            return
        if self.aktion_var.get() != AKTION_UMWANDELN:
            self.aktion_var.set(AKTION_UMWANDELN)
            self._aktion_geaendert()
        self.format_schluessel = schluessel
        self._merken(EINST_FORMAT, schluessel)
        self._format_anzeigen()
        self._ergebnis_fuellen()
        if schluessel in FORMATE_MIT_RUCKELHINWEIS:
            # Wie im Hauptfenster (``_format_hinweis_setzen``): das Tempo der Entpackung und die Empfehlung, ein Satz.
            self._status(self.t("main.pfs_speed_hint"))

    def _ablage_malen(self, _e=None) -> None:
        c = self.c
        a = self.ablage
        a.delete("all")
        b, h = max(a.winfo_width(), 40), max(a.winfo_height(), 40)
        a.create_rectangle(2, 2, b - 2, h - 2, outline=c["border"], dash=(4, 4), width=1)
        a.create_text(b // 2, h // 2 - 10, text=self.t("ps5pkg.drop_title"), font=(self.F, self.pt(11), "bold"),
                      fill=c["fg_primary"])
        a.create_text(b // 2, h // 2 + 14, text=self.t("ps5pkg.drop_hint"), font=(self.F, self.pt(9)), fill=c["fg_secondary"])

    # ---------------- Seite Bibliothek ----------------
    def _seite_bibliothek(self, seite) -> None:
        g, t, c = self.g, self.t, self.c
        F, pt = self.F, self.pt
        pw = g._pw
        seite.columnconfigure(0, weight=1)
        seite.rowconfigure(1, weight=1)
        kopf = tk.Frame(seite, bg=c["bg_main"])
        kopf.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(8, 8))
        tk.Label(kopf, text=t("ps5pkg.lib_title"), font=(F, pt(20), "bold"), bg=c["bg_main"], fg=c["fg_primary"],
                 anchor="w").pack(fill="x")
        tk.Label(kopf, text=t("ps5pkg.lib_subtitle"), font=(F, pt(10)), bg=c["bg_main"], fg=c["fg_secondary"],
                 anchor="w").pack(fill="x")
        links = self._karte(seite, "ps5pkg.card_library")
        links.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        # Die Karten COVER+TECH liefen bei knapper Fensterhoehe ueber den sichtbaren
        # Bereich hinaus, ohne jede Moeglichkeit zu rollen (derselbe Fund wie bei der
        # Seite Extras, 18.10.2026: gemessen 835 px Inhalt gegen 750 px sichtbar).
        rechts_rahmen = tk.Frame(seite, bg=c["bg_main"], width=420)
        rechts_rahmen.grid(row=1, column=1, sticky="ns")
        rechts_rahmen.grid_propagate(False)
        rechts_aussen, rechts = g._build_scrollable_body(rechts_rahmen)
        rechts_aussen.pack(fill="both", expand=True)

        zeile = tk.Frame(links, bg=c["bg_card"])
        zeile.pack(fill="x")
        zeile.columnconfigure(0, weight=1)
        self.suche_var = tk.StringVar(value="")
        self._suche_hinweis = False
        self.suche_feld = pw.Entry(zeile, textvariable=self.suche_var, font=(F, pt(10)))
        self.suche_feld.grid(row=0, column=0, sticky="ew", ipady=4, padx=(0, 8))
        self.suche_feld.bind("<FocusIn>", lambda _e: self._suche_hinweis_setzen(False), add="+")
        self.suche_feld.bind("<FocusOut>", lambda _e: self._suche_hinweis_setzen(True), add="+")
        # Der Sprachwechsel frischt den Hinweis auf (utils/umbeschriften).
        self.suche_feld._hinweisfeld = types.SimpleNamespace(aktualisieren=self._suche_hinweis_auffrischen)
        self._pille(zeile, "ps5pkg.lib_refresh", self._bibliothek_aktualisieren, klein=True).grid(row=0, column=1, padx=2)
        self._pille(zeile, "ps5pkg.lib_add_file", self._datei_waehlen_mehrere, klein=True).grid(row=0, column=2, padx=2)
        self._pille(zeile, "ps5pkg.lib_add_folder", self._ordner_waehlen, klein=True).grid(row=0, column=3, padx=2)
        raster.spur_bis_zerstoert(self.win, self.suche_var, self._suche_geaendert)
        rahmen = tk.Frame(links, bg=c["bg_card"])
        rahmen.pack(fill="both", expand=True, pady=(8, 0))
        spalten = ("titel", "title_id", "quelle", "groesse", "version")
        self.liste = pw.Treeview(rahmen, columns=spalten, show="headings", selectmode="browse")
        for spalte, breite in zip(spalten, (280, 100, 100, 100, 90)):
            self.liste.heading(spalte, text=t("ps5pkg.col_" + spalte), anchor="w")
            self.liste.column(spalte, width=breite, anchor="e" if spalte == "groesse" else "w")
        rolle = pw.Scrollbar(rahmen, orient="vertical", command=self.liste.yview)
        self.liste.configure(yscrollcommand=rolle.set)
        self.liste.pack(side="left", fill="both", expand=True)
        rolle.pack(side="right", fill="y")
        self.liste.bind("<<TreeviewSelect>>", self._liste_gewaehlt)
        for ereignis in ("<ButtonRelease-1>", "<KeyRelease-Up>", "<KeyRelease-Down>"):
            self.liste.bind(ereignis, self._liste_bedient, add="+")
        self.liste.bind("<Double-1>", lambda _e: self._zu_umwandeln())

        cover = self._karte(rechts, "ps5pkg.card_cover")
        cover.pack(fill="x")
        self.cover_label = tk.Label(cover, bg=c["bg_card"], fg=c["fg_secondary"], text=t("ps5pkg.no_cover"))
        self.cover_label.pack(pady=(0, 8), ipady=70, fill="x")
        self.cover_knopf = self._pille(cover, "ps5pkg.lib_convert", self._zu_umwandeln, akzent=True)
        self.cover_knopf.pack()
        tech = self._karte(rechts, "ps5pkg.card_tech")
        tech.pack(fill="both", expand=True, pady=(12, 0))
        self._pille(tech, "ps5pkg.copy_all", self._alles_kopieren, klein=True).pack(side="bottom", anchor="e", pady=(6, 0))
        self.tech = pw.Treeview(tech, columns=("eig", "wert"), show="headings", selectmode="browse", height=12)
        self.tech.heading("eig", text=t("ps5pkg.tech_prop"), anchor="w")
        self.tech.heading("wert", text=t("ps5pkg.tech_value"), anchor="w")
        self.tech.column("eig", width=170, anchor="w")
        self.tech.column("wert", width=210, anchor="w")
        rolle_tech = pw.Scrollbar(tech, orient="vertical", command=self.tech.yview)
        self.tech.configure(yscrollcommand=rolle_tech.set)
        self.tech.pack(fill="both", expand=True)

        self._suche_hinweis_setzen(True)       # erst jetzt: die Liste existiert

    # ---------------- Seite Extras (SDK-Werkzeuge) ----------------
    def _seite_extras(self, seite, mit_kopf: bool = True) -> None:
        """Die vier Werkzeug-Karten. ``mit_kopf=False``: ohne Ueberschrift (das eigene Fenster unter WEITERE TOOLS
        hat schon eine, siehe :mod:`ps5_validator.ui.pkg_extras_fenster`)."""
        g, t, c = self.g, self.t, self.c
        F, pt = self.F, self.pt
        pw = g._pw
        seite.columnconfigure(0, weight=1)
        seite.rowconfigure(1, weight=1)
        if mit_kopf:
            kopf = tk.Frame(seite, bg=c["bg_main"])
            kopf.grid(row=0, column=0, sticky="ew", pady=(8, 12))
            tk.Label(kopf, text=t("ps5pkg.nav_extras"), font=(F, pt(20), "bold"), bg=c["bg_main"],
                     fg=c["fg_primary"], anchor="w").pack(fill="x")

        # Vier Karten stapeln sich hier - bei kleineren Fenstern reichten sie
        # ueber den sichtbaren Bereich hinaus, ohne jede Moeglichkeit zu
        # rollen: der Entpacken-Knopf, der ganze Aufbauen-Bereich der dritten
        # Karte und die vierte Karte waren schlicht nicht erreichbar.
        aussen, innen = g._build_scrollable_body(seite)
        aussen.grid(row=1, column=0, sticky="nsew")
        innen.columnconfigure(0, weight=1)

        karte = self._karte(innen, "ps5pkg.dds_title")
        karte.grid(row=0, column=0, sticky="ew")

        # Innerer Frame fuer grid (Karte-Titel wurde per pack gesetzt; grid-Kinder muessen in einem eigenen Frame)
        inhalt = tk.Frame(karte, bg=c["bg_card"])
        inhalt.pack(fill="both", expand=True)
        inhalt.columnconfigure(1, weight=1)

        tk.Label(inhalt, text=t("ps5pkg.dds_hint"), font=(F, pt(9)), bg=c["bg_card"],
                 fg=c["fg_secondary"], wraplength=540, justify="left", anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))

        tk.Label(inhalt, text=t("ps5pkg.dds_lbl_source"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self._dds_quelle_var = tk.StringVar()
        pw.Entry(inhalt, textvariable=self._dds_quelle_var, font=(F, pt(10))).grid(
            row=1, column=1, sticky="ew", padx=(0, 8))
        self._pille(inhalt, "ps5pkg.dds_btn_source", self._dds_quelle_waehlen, klein=True).grid(row=1, column=2)

        tk.Label(inhalt, text=t("ps5pkg.dds_lbl_target"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        self._dds_ziel_var = tk.StringVar()
        pw.Entry(inhalt, textvariable=self._dds_ziel_var, font=(F, pt(10))).grid(
            row=2, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        self._pille(inhalt, "ps5pkg.dds_btn_target", self._dds_ziel_waehlen, klein=True).grid(row=2, column=2, pady=(8, 0))

        self._dds_alpha_var = tk.BooleanVar()
        pw.Checkbutton(inhalt, text=t("ps5pkg.dds_chk_alpha"), variable=self._dds_alpha_var,
                       font=(F, pt(10))).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self._dds_status = tk.Label(inhalt, text="", font=(F, pt(9)), bg=c["bg_card"],
                                    fg=c["fg_secondary"], anchor="w", wraplength=540)
        self._dds_status.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(6, 0))

        self._pille(inhalt, "ps5pkg.dds_btn_run", self._dds_konvertieren, akzent=True).grid(
            row=5, column=0, columnspan=3, pady=(12, 0), sticky="w")

        # ---- exFAT Boot-Sektor reparieren (Nr. 3) ----
        karte_rep = self._karte(innen, "ps5pkg.exfat_repair_title")
        karte_rep.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        ir = tk.Frame(karte_rep, bg=c["bg_card"])
        ir.pack(fill="both", expand=True)
        ir.columnconfigure(1, weight=1)
        tk.Label(ir, text=t("ps5pkg.exfat_repair_hint"), font=(F, pt(9)), bg=c["bg_card"],
                 fg=c["fg_secondary"], wraplength=540, justify="left", anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        tk.Label(ir, text=t("ps5pkg.exfat_repair_lbl_file"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self._exfat_rep_pfad_var = tk.StringVar()
        pw.Entry(ir, textvariable=self._exfat_rep_pfad_var, font=(F, pt(10))).grid(
            row=1, column=1, sticky="ew", padx=(0, 8))
        self._pille(ir, "ps5pkg.exfat_repair_btn_file", self._exfat_rep_waehlen, klein=True).grid(row=1, column=2)
        self._exfat_rep_status = tk.Label(ir, text="", font=(F, pt(9)), bg=c["bg_card"],
                                          fg=c["fg_secondary"], anchor="w", wraplength=540)
        self._exfat_rep_status.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self._pille(ir, "ps5pkg.exfat_repair_btn_run", self._exfat_reparieren, akzent=True).grid(
            row=3, column=0, columnspan=3, pady=(12, 0), sticky="w")

        # ---- exFAT-Inhalt bearbeiten (Nr. 2) ----
        karte_edit = self._karte(innen, "ps5pkg.exfat_edit_title")
        karte_edit.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        ie = tk.Frame(karte_edit, bg=c["bg_card"])
        ie.pack(fill="both", expand=True)
        ie.columnconfigure(1, weight=1)
        tk.Label(ie, text=t("ps5pkg.exfat_edit_hint"), font=(F, pt(9)), bg=c["bg_card"],
                 fg=c["fg_secondary"], wraplength=540, justify="left", anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        # Entpacken-Bereich
        tk.Label(ie, text=t("ps5pkg.exfat_edit_lbl_source"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self._exfat_edit_quelle_var = tk.StringVar()
        pw.Entry(ie, textvariable=self._exfat_edit_quelle_var, font=(F, pt(10))).grid(
            row=1, column=1, sticky="ew", padx=(0, 8))
        self._pille(ie, "ps5pkg.exfat_edit_btn_source", self._exfat_edit_quelle_waehlen, klein=True).grid(row=1, column=2)
        tk.Label(ie, text=t("ps5pkg.exfat_edit_lbl_folder"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        self._exfat_edit_ordner_var = tk.StringVar()
        pw.Entry(ie, textvariable=self._exfat_edit_ordner_var, font=(F, pt(10))).grid(
            row=2, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        self._pille(ie, "ps5pkg.exfat_edit_btn_folder", self._exfat_edit_ordner_waehlen, klein=True).grid(row=2, column=2, pady=(8, 0))
        self._exfat_edit_unpack_status = tk.Label(ie, text="", font=(F, pt(9)), bg=c["bg_card"],
                                                  fg=c["fg_secondary"], anchor="w", wraplength=540)
        self._exfat_edit_unpack_status.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self._pille(ie, "ps5pkg.exfat_edit_btn_unpack", self._exfat_entpacken, akzent=True).grid(
            row=4, column=0, columnspan=3, pady=(8, 0), sticky="w")
        # Aufbauen-Bereich
        trennlinie = tk.Frame(ie, bg=c["border"], height=1)
        trennlinie.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(14, 10))
        tk.Label(ie, text=t("ps5pkg.exfat_edit_lbl_source2"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=6, column=0, sticky="w", padx=(0, 8))
        self._exfat_edit_ordner2_var = tk.StringVar()
        pw.Entry(ie, textvariable=self._exfat_edit_ordner2_var, font=(F, pt(10))).grid(
            row=6, column=1, sticky="ew", padx=(0, 8))
        self._pille(ie, "ps5pkg.exfat_edit_btn_source2", self._exfat_edit_ordner2_waehlen, klein=True).grid(row=6, column=2)
        tk.Label(ie, text=t("ps5pkg.exfat_edit_lbl_target"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=7, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        self._exfat_edit_ziel_var = tk.StringVar()
        pw.Entry(ie, textvariable=self._exfat_edit_ziel_var, font=(F, pt(10))).grid(
            row=7, column=1, sticky="ew", padx=(0, 8), pady=(8, 0))
        self._pille(ie, "ps5pkg.exfat_edit_btn_target", self._exfat_edit_ziel_waehlen, klein=True).grid(row=7, column=2, pady=(8, 0))
        self._exfat_edit_pack_status = tk.Label(ie, text="", font=(F, pt(9)), bg=c["bg_card"],
                                                fg=c["fg_secondary"], anchor="w", wraplength=540)
        self._exfat_edit_pack_status.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self._pille(ie, "ps5pkg.exfat_edit_btn_pack", self._exfat_aufbauen, akzent=True).grid(
            row=9, column=0, columnspan=3, pady=(8, 0), sticky="w")

        # ---- FFPKG-Metadaten reparieren (Nr. 4) ----
        karte_ffpkg = self._karte(innen, "ps5pkg.ffpkg_repair_title")
        karte_ffpkg.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        ifp = tk.Frame(karte_ffpkg, bg=c["bg_card"])
        ifp.pack(fill="both", expand=True)
        ifp.columnconfigure(1, weight=1)
        tk.Label(ifp, text=t("ps5pkg.ffpkg_repair_hint"), font=(F, pt(9)), bg=c["bg_card"],
                 fg=c["fg_secondary"], wraplength=540, justify="left", anchor="w").grid(
            row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        tk.Label(ifp, text=t("ps5pkg.ffpkg_repair_lbl_file"), font=(F, pt(10)), bg=c["bg_card"],
                 fg=c["fg_primary"], anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 8))
        self._ffpkg_rep_pfad_var = tk.StringVar()
        pw.Entry(ifp, textvariable=self._ffpkg_rep_pfad_var, font=(F, pt(10))).grid(
            row=1, column=1, sticky="ew", padx=(0, 8))
        self._pille(ifp, "ps5pkg.ffpkg_repair_btn_file", self._ffpkg_rep_waehlen, klein=True).grid(row=1, column=2)
        self._ffpkg_rep_status = tk.Label(ifp, text="", font=(F, pt(9)), bg=c["bg_card"],
                                          fg=c["fg_secondary"], anchor="w", wraplength=540)
        self._ffpkg_rep_status.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self._pille(ifp, "ps5pkg.ffpkg_repair_btn_copy", self._ffpkg_befehl_kopieren, akzent=True).grid(
            row=3, column=0, columnspan=3, pady=(12, 0), sticky="w")

    def _dds_quelle_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title=self.t("ps5pkg.dds_btn_source"),
                                          filetypes=[(self.t("ps5pkg.dds_filetype"), "*.dds"),
                                                     (self.t("filetype.all_files"), "*.*")])
        if pfad:
            pfad = os.path.normpath(pfad)
            self._dds_quelle_var.set(pfad)
            if not self._dds_ziel_var.get():
                basis = os.path.splitext(pfad)[0]
                self._dds_ziel_var.set(basis + ".png")

    def _dds_ziel_waehlen(self) -> None:
        start = self._dds_ziel_var.get()
        vorschlag = os.path.basename(start) if start else "ausgabe.png"
        pfad = filedialog.asksaveasfilename(parent=self.win, title=self.t("ps5pkg.dds_btn_target"),
                                             defaultextension=".png",
                                             filetypes=[("PNG", "*.png"), (self.t("filetype.all_files"), "*.*")],
                                             initialfile=vorschlag)
        if pfad:
            self._dds_ziel_var.set(os.path.normpath(pfad))

    def _dds_konvertieren(self) -> None:
        from ps5_validator.utils import sdk_werkzeuge as sdk
        werkzeug = sdk.dds2png_suchen(self._wurzeln())
        if not werkzeug:
            self._dds_status.configure(fg=self.c["fg_error"] if "fg_error" in self.c else "red",
                                       text=self.t("ps5pkg.dds_err_no_tool"))
            return
        quelle = self._dds_quelle_var.get().strip()
        ziel = self._dds_ziel_var.get().strip()
        if not quelle:
            self._dds_status.configure(text=self.t("ps5pkg.dds_err_no_source"))
            return
        if not ziel:
            self._dds_status.configure(text=self.t("ps5pkg.dds_err_no_target"))
            return
        self._dds_status.configure(text="…", fg=self.c["fg_secondary"])
        self.win.update_idletasks()
        try:
            sdk.dds_zu_png(werkzeug, quelle, ziel,
                           preserve_alpha=bool(self._dds_alpha_var.get()),
                           zeile=lambda z: self._dds_status.configure(text=z))
            self._dds_status.configure(fg=self.c["fg_secondary"],
                                       text=self.t("ps5pkg.dds_ok", datei=os.path.basename(ziel)))
        except sdk.Fehler as exc:
            self._dds_status.configure(fg=self.c.get("fg_error", "red"), text=ftp.fehler_text(exc, self.t))

    # -- exFAT Boot-Sektor reparieren (Nr. 3) --
    def _exfat_rep_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title=self.t("ps5pkg.exfat_repair_lbl_file"),
                                          filetypes=[("exFAT", "*.exfat"), (self.t("filetype.all_files"), "*.*")])
        if pfad:
            self._exfat_rep_pfad_var.set(os.path.normpath(pfad))

    def _exfat_reparieren(self) -> None:
        from ps5_validator.utils import exfat_werkzeuge as ew
        pfad = self._exfat_rep_pfad_var.get().strip()
        if not pfad:
            self._exfat_rep_status.configure(text=self.t("ps5pkg.exfat_repair_err_no_file"),
                                             fg=self.c.get("fg_error", "red"))
            return
        self._exfat_rep_status.configure(text="…", fg=self.c["fg_secondary"])
        self.win.update_idletasks()
        ok, marker = ew.exfat_boot_sektor_reparieren(pfad, t=self.t)
        if ok:
            msg = (self.t("ps5pkg.exfat_repair_ok_already") if marker == ew.MARKER_PRIMAER_OK
                   else self.t("ps5pkg.exfat_repair_ok_done"))
            self._exfat_rep_status.configure(text=msg, fg=self.c["fg_secondary"])
        else:
            self._exfat_rep_status.configure(text=self.t("ps5pkg.exfat_repair_err", fehler=marker),
                                             fg=self.c.get("fg_error", "red"))

    # -- exFAT-Inhalt bearbeiten (Nr. 2) --
    def _exfat_edit_quelle_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title=self.t("ps5pkg.exfat_edit_lbl_source"),
                                          filetypes=[("exFAT", "*.exfat"), (self.t("filetype.all_files"), "*.*")])
        if pfad:
            self._exfat_edit_quelle_var.set(os.path.normpath(pfad))

    def _exfat_edit_ordner_waehlen(self) -> None:
        ordner = filedialog.askdirectory(parent=self.win, title=self.t("ps5pkg.exfat_edit_lbl_folder"))
        if ordner:
            self._exfat_edit_ordner_var.set(os.path.normpath(ordner))
            if not self._exfat_edit_ordner2_var.get():
                self._exfat_edit_ordner2_var.set(os.path.normpath(ordner))

    def _exfat_edit_ordner2_waehlen(self) -> None:
        ordner = filedialog.askdirectory(parent=self.win, title=self.t("ps5pkg.exfat_edit_lbl_source2"))
        if ordner:
            self._exfat_edit_ordner2_var.set(os.path.normpath(ordner))

    def _exfat_edit_ziel_waehlen(self) -> None:
        pfad = filedialog.asksaveasfilename(parent=self.win, title=self.t("ps5pkg.exfat_edit_lbl_target"),
                                            defaultextension=".exfat",
                                            filetypes=[("exFAT", "*.exfat"), (self.t("filetype.all_files"), "*.*")])
        if pfad:
            self._exfat_edit_ziel_var.set(os.path.normpath(pfad))

    def _exfat_entpacken(self) -> None:
        from ps5_validator.utils import exfat_werkzeuge as ew
        quelle = self._exfat_edit_quelle_var.get().strip()
        ordner = self._exfat_edit_ordner_var.get().strip()
        if not quelle:
            self._exfat_edit_unpack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_source"),
                                                     fg=self.c.get("fg_error", "red"))
            return
        if not ordner:
            self._exfat_edit_unpack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_folder"),
                                                     fg=self.c.get("fg_error", "red"))
            return
        if not ew.mkpfs_eltern_suchen(self._wurzeln()):
            self._exfat_edit_unpack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_tool"),
                                                     fg=self.c.get("fg_error", "red"))
            return
        self._exfat_lauf(
            self._exfat_edit_unpack_status,
            lambda abbruch, zeile: ew.exfat_entpacken(self._wurzeln(), quelle, ordner, zeile, abbruch, t=self.t),
            self.t("ps5pkg.exfat_edit_ok_unpack", pfad=ordner), schreibt=ordner, liest=quelle)

    @staticmethod
    def _exfat_fehlertext(ausgabe: str, grenze: int = 400) -> str:
        """Der Grund eines gescheiterten exFAT-Laufs fuer die Statuszeile.

        Bei einer langen MkPFS-Ausgabe steht der Grund am Ende - von ihr bleiben die letzten ``grenze`` Zeichen. Ein eigener
        Satz (eine Zeile, Kernaussage vorn) wird hinten gekuerzt. Bis 08.12.2026 (gp5 R3S-2) schnitt ``[-400:]`` auch die
        Kollisionsmeldung vorn ab: Anzahl und Ursache fehlten, und ``\\n`` hing am Ende.
        """
        text = str(ausgabe or "").strip()
        if len(text) <= grenze:
            return text
        if "\n" in text:
            return "… " + text[-grenze:].lstrip()
        return text[:grenze].rstrip() + " …"

    def _exfat_lauf(self, status: "tk.Label", arbeit: Callable[..., "tuple[bool, str]"], erfolg: str, *,
                    schreibt: str = "", liest: str = "") -> None:
        """Fuehrt ``arbeit(abbruch, zeile)`` in einem Faden aus und zeigt das Ergebnis in ``status`` (Gesamtpruefung 03.12.2026, PF-4).

        Vorher lief MkPFS im Bedienfaden: Das Fenster stand bei einem grossen Abbild minutenlang still (Windows meldete "reagiert
        nicht"), und es liess sich nichts beenden. Jetzt bleibt das Fenster bedienbar, die letzte Ausgabezeile von MkPFS steht im
        Status, und das Schliessen des Fensters beendet den Lauf samt MkPFS-Prozess. Ein zweiter Lauf wird abgewiesen, solange einer geht.

        Eigenstaendig: auch fuer :class:`pkg_extras_fenster.PkgExtras`, das nur ``g``, ``t``, ``c``, ``F``, ``M``, ``pt`` und ``win`` kennt.
        ``schreibt`` und ``liest`` nennen, woran der Lauf arbeitet: Was gerade woanders in Arbeit ist, wird nicht ueberschrieben, und
        umgekehrt sieht es das uebrige Programm (30.12.2026).
        """
        rot = self.c.get("fg_error", "red")
        if getattr(self, "_exfat_lauf_aktiv", False):
            status.configure(text=self.t("ps5pkg.exfat_edit_err_busy"), fg=rot)
            return
        if schreibt and self.g._ordner_in_arbeit_melden(schreibt, self.win):
            return
        self._exfat_lauf_aktiv = True
        status.configure(text="…", fg=self.c["fg_secondary"])
        abbruch = threading.Event()
        letzte = [""]
        ergebnis: "list[tuple[bool, str]]" = []

        def _zeile(text: str) -> None:
            letzte[0] = text

        def _faden() -> None:
            try:
                ergebnis.append(arbeit(abbruch.is_set, _zeile))
            except Exception as exc:  # noqa: BLE001 - jeder Fehler gehoert in den Status, nicht in den Faden
                ergebnis.append((False, str(exc) or exc.__class__.__name__))

        # Das Schliessen setzt nur den Abbruch dieses Fensters; der Lauf beendet seinen MkPFS-Prozess samt Nachkommen selbst (alle 0,2 s).
        # Kein ``ew.alle_beenden()`` beim Fensterschliessen: Das beendete auch den Lauf eines zweiten Fensters (Pruefrunde 03.12.2026);
        # beim Programmende ruft der Abbau es dagegen auf (``_shutdown`` im Hauptmodul, TK3-1). Das <Destroy>-Binding
        # steht einmal je Fenster (nicht je Lauf) und greift auf den jeweils laufenden Abbruch zu.
        self._exfat_abbruch = abbruch
        if not getattr(self, "_exfat_destroy_gebunden", False):
            def _schliessen(ereignis: "tk.Event") -> None:
                if ereignis.widget is self.win:              # <Destroy> kommt auch von jedem Kind des Fensters
                    laufender = getattr(self, "_exfat_abbruch", None)
                    if laufender is not None:
                        laufender.set()

            try:
                self.win.bind("<Destroy>", _schliessen, add="+")
                self._exfat_destroy_gebunden = True
            except tk.TclError:
                pass
        faden = threading.Thread(target=_faden, name="exfat-bearbeiten", daemon=True)
        from ps5_validator.utils import exfat_werkzeuge as _ew
        _ew.faden_anmelden(faden)           # der Abbau des Programms wartet auf ihn (TK3-1)
        if schreibt or liest:
            self.g._werkzeug_orte_merken(faden, schreibt=[schreibt], liest=[liest])
        faden.start()

        def _abfragen() -> None:
            try:
                if faden.is_alive():
                    if letzte[0]:
                        status.configure(text="… " + letzte[0][-100:], fg=self.c["fg_secondary"])
                    self.win.after(250, _abfragen)
                    return
                self._exfat_lauf_aktiv = False
                ok, ausgabe = ergebnis[0] if ergebnis else (False, "")
                if ok:
                    status.configure(text=erfolg, fg=self.c["fg_secondary"])
                else:
                    status.configure(text=self.t("ps5pkg.exfat_edit_err", fehler=self._exfat_fehlertext(ausgabe)), fg=rot)
            except tk.TclError:
                self._exfat_lauf_aktiv = False           # das Fenster ist schon weg

        self.win.after(250, _abfragen)

    def _exfat_aufbauen(self) -> None:
        from ps5_validator.utils import exfat_werkzeuge as ew
        ordner = self._exfat_edit_ordner2_var.get().strip()
        ziel = self._exfat_edit_ziel_var.get().strip()
        if not ordner:
            self._exfat_edit_pack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_folder"),
                                                   fg=self.c.get("fg_error", "red"))
            return
        if not ziel:
            self._exfat_edit_pack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_source"),
                                                   fg=self.c.get("fg_error", "red"))
            return
        if not ew.mkpfs_eltern_suchen(self._wurzeln()):
            self._exfat_edit_pack_status.configure(text=self.t("ps5pkg.exfat_edit_err_no_tool"),
                                                   fg=self.c.get("fg_error", "red"))
            return
        if ew.ziel_im_ordner(ordner, ziel):
            # Das Abbild enthielte sich selbst (und die Pruefung vor dem Bau sahe es als Datei im Ordner).
            self._exfat_edit_pack_status.configure(text=self.t("ps5pkg.exfat_edit_err_target_in_folder"),
                                                   fg=self.c.get("fg_error", "red"))
            return

        def _befund_text(befunde) -> str:
            # Dieselben Saetze wie vor den Aufgaben (``preflight.vorab_*``), in der gewaehlten Sprache.
            return " ".join(self.g._vorab_text(b) for b in befunde)

        self._exfat_lauf(
            self._exfat_edit_pack_status,
            lambda abbruch, zeile: ew.exfat_aufbauen(self._wurzeln(), ordner, ziel, zeile, abbruch, _befund_text, t=self.t),
            self.t("ps5pkg.exfat_edit_ok_pack", pfad=ziel), schreibt=ziel, liest=ordner)

    # -- FFPKG-Metadaten reparieren (Nr. 4) --
    def _ffpkg_rep_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title=self.t("ps5pkg.ffpkg_repair_lbl_file"),
                                          filetypes=[("FFPKG", "*.ffpkg"), (self.t("filetype.all_files"), "*.*")])
        if pfad:
            self._ffpkg_rep_pfad_var.set(os.path.normpath(pfad))

    def _ffpkg_befehl_kopieren(self) -> None:
        from ps5_validator.utils import werkzeuge_bereitstellen as wb
        pfad = self._ffpkg_rep_pfad_var.get().strip()
        if not pfad:
            self._ffpkg_rep_status.configure(text=self.t("ps5pkg.ffpkg_repair_err_no_file"),
                                             fg=self.c.get("fg_error", "red"))
            return
        try:
            wurzeln = self._wurzeln()
            def _suche(ordner_name: str) -> str:
                for w in wurzeln:
                    if os.path.isdir(os.path.join(w, ordner_name)):
                        return w
                return ""
            ufs2tool = wb.ufs2tool_bereitstellen(_suche)
        except Exception:
            ufs2tool = ""
        if not ufs2tool:
            self._ffpkg_rep_status.configure(text=self.t("ps5pkg.ffpkg_repair_err_no_tool"),
                                             fg=self.c.get("fg_error", "red"))
            return
        befehl = f'"{ufs2tool}" fsck_ufs -y "{pfad}"'
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(befehl)
        except Exception:
            pass
        self._ffpkg_rep_status.configure(text=self.t("ps5pkg.ffpkg_repair_copied"),
                                         fg=self.c["fg_secondary"])

    # ------------------------------------------------------------------
    # Quelle waehlen und lesen
    # ------------------------------------------------------------------
    def _datei_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title=self.t("ps5pkg.choose_file_title"),
                                          filetypes=[(self.t("ps5pkg.filetype_pkg"), "*.pkg"),
                                                     (self.t("filetype.all_files"), "*.*")])
        if pfad:
            self._pakete_hinzufuegen([os.path.normpath(pfad)], waehlen=True)

    def _datei_waehlen_mehrere(self) -> None:
        pfade = filedialog.askopenfilenames(parent=self.win, title=self.t("ps5pkg.choose_file_title"),
                                            filetypes=[(self.t("ps5pkg.filetype_pkg"), "*.pkg"),
                                                       (self.t("filetype.all_files"), "*.*")])
        if pfade:
            self._pakete_hinzufuegen([os.path.normpath(p) for p in pfade], waehlen=True)

    def _ordner_waehlen(self) -> None:
        ordner = filedialog.askdirectory(parent=self.win, title=self.t("ps5pkg.choose_folder_title"))
        if ordner:
            self._pakete_hinzufuegen([os.path.normpath(ordner)], waehlen=True)

    def _abgelegt(self, ereignis) -> None:
        try:
            pfade = [os.path.normpath(p) for p in self.win.tk.splitlist(ereignis.data)]
        except tk.TclError:
            return
        self._pakete_hinzufuegen(pfade, waehlen=True)

    @staticmethod
    def _ist_quelldatei(name: str) -> bool:
        """Ein ``.pkg`` oder ein Abbild (``.ffpkg``, ``.ffpfsc``, ``.ffpfs``, ``.exfat``) - was die Bibliothek aufnimmt."""
        klein = name.lower()
        return klein.endswith(".pkg") or bool(forge.abbild_art(klein))

    def _pkg_in(self, ordner: str) -> list[str]:
        """Die ``.pkg`` und Abbilder in einem Ordner - eine Ebene tief (Spiele liegen oft in je einem Unterordner)."""
        gefunden: list[str] = []
        try:
            for eintrag in sorted(os.scandir(ordner), key=lambda e: e.name.lower()):
                if eintrag.is_file() and self._ist_quelldatei(eintrag.name):
                    gefunden.append(eintrag.path)
                elif eintrag.is_dir():
                    try:
                        for tiefer in sorted(os.scandir(eintrag.path), key=lambda e: e.name.lower()):
                            if tiefer.is_file() and self._ist_quelldatei(tiefer.name):
                                gefunden.append(tiefer.path)
                    except OSError:
                        continue
        except OSError:
            return []
        return gefunden

    def _quellen_in(self, ordner: str) -> list[str]:
        """Was ein Ordner hergibt: er selbst, wenn er ein Spiel ist, sonst seine ``.pkg`` und Spielordner."""
        if wz.ordner_ist_spiel(ordner):
            return [ordner]
        gefunden = self._pkg_in(ordner)
        try:
            for eintrag in sorted(os.scandir(ordner), key=lambda e: e.name.lower()):
                if eintrag.is_dir() and wz.ordner_ist_spiel(eintrag.path):
                    gefunden.append(eintrag.path)
        except OSError:
            pass
        return gefunden

    def _pakete_hinzufuegen(self, pfade: list[str], waehlen: bool = False) -> None:
        if waehlen and pfade:
            self._wahl_offen = pfade[0]             # auch wenn gleich ein Werkzeug fehlt: STARTEN naehme sonst die vorige Quelle
        alle: list[str] = []
        for p in pfade:
            if os.path.isdir(p):
                alle.extend(self._quellen_in(p))
            elif os.path.isfile(p) and self._ist_quelldatei(p):
                alle.append(p)
        # Jeden Ort nur einmal, die erste Schreibweise bleibt (Gesamtpruefung 22.12.2026: Ordner + Datei darin, Ordner + Unterordner oder
        # dieselbe Datei zweimal ergaben dasselbe Paket doppelt - zweimal gelesen, zweimal in der Liste und in der gemerkten Bibliothek).
        einmal: dict = {}
        for p in alle:
            einmal.setdefault(os.path.normcase(os.path.abspath(p)), p)
        alle = list(einmal.values())
        # Ein Abbild liest Dump Forge, alles andere ffpfsc-pkg-tool: Es fehlt nur das Werkzeug, das die Quelle braucht.
        if (not alle or any(not forge.abbild_art(p) for p in alle)) and not self._werkzeug():
            self._fehler(self.t("ps5pkg.err_no_tool"))
            return
        if any(forge.abbild_art(p) for p in alle) and not self._werkzeug_forge():
            self._fehler(self.t("ps5pkg.err_no_tool_forge"))
            return
        neu = [p for p in alle if p not in {i.pfad for i in self.pakete}]
        if not alle:
            self._status(self.t("ps5pkg.no_pkg_found"))
            if pfade:
                messagebox.showinfo(self.t("ps5pkg.window_title"), self.t("ps5pkg.no_pkg_found"), parent=self.win)
            return
        if waehlen:
            self._wahl_offen = alle[0]
        self._lesen_starten(neu or [alle[0]], bekannt=not neu, waehlen=alle[0] if waehlen else "")

    def _lesen_starten(self, pfade: list[str], bekannt: bool = False, waehlen: str = "") -> None:
        """Liest die Pakete im Hintergrund (Kopfdaten, ``param.json``, Cover) und traegt sie danach ein."""
        werkzeug = self._werkzeug()
        forge_exe = self._werkzeug_forge()
        popen_extra = self._popen_extra()
        arbeit = self._arbeitsordner()
        beginn = time.monotonic()
        with self._sperre:
            self._z["lesen_laeuft"] += 1
            self._z["verworfen"].difference_update(pfade)      # wieder in der Liste (AKTUALISIEREN, dasselbe Spiel noch einmal)
        self._status(self.t("ps5pkg.status_reading", count=len(pfade)))

        def lauf() -> None:
            fertig: list = []
            for pfad in pfade:
                try:
                    if os.path.isdir(pfad):
                        # Titel und Cover sofort; die Groesse zaehlt der zweite Schritt unten nach. Bei einem Spiel mit
                        # zehntausenden Dateien dauert das Zaehlen Minuten (Ghost of Yotei: 348 s) - bis dahin erschien das
                        # Spiel nicht, und das vorige blieb stehen (Meldung des Nutzers 18.11.2026).
                        info = wz.ordner_lesen(pfad, arbeit, melden=self._melden, groesse=False)
                    elif forge.abbild_art(pfad):
                        info = forge.lesen(forge_exe, pfad, arbeit, popen_extra=popen_extra)
                    else:
                        info = wz.lesen(werkzeug, pfad, arbeit, passcode=self._passcode(), popen_extra=popen_extra)
                    fertig.append(info)
                except Exception as exc:  # noqa: BLE001
                    if not isinstance(exc, wz.Fehler):
                        logger.exception("Paket lesen")
                    # gp5 R3S-3: wz.Fehler mit Kennung (param.json, Antwort des Werkzeugs) in der Sprache des Fensters.
                    text = self.t("ps5pkg.log_read_failed", name=os.path.basename(pfad),
                                  grund=forge.fehler_verstaendlich(ftp.fehler_text(exc, self.t), self.t))   # gp5 R6C-1
                    self._melden(text)
                    with self._sperre:
                        self._z["lesefehler"] = text
            with self._sperre:
                # Ist das Fenster schon zu, uebernimmt niemand mehr das Ergebnis - auch nicht die Cover-Ordner, die das Lesen eben
                # angelegt hat (``ps5conv_pkgcover_*``); sie blieben bis zur Startpflege liegen (Vor-Release-Pruefung 14.12.2026).
                # Geprueft unter der Sperre, unter der auch ``_bei_zerstoerung`` die noch nicht uebernommenen Ergebnisse raeumt.
                # Was zu lesen begonnen wurde, bevor das Wiederherstellen einer Quelle zu Ende war (AKTUALISIEREN oder dieselbe Quelle
                # noch einmal gewaehlt, waehrend der Auftrag lief), kann den halb geaenderten Stand zeigen und gilt nicht: Der Auftrag
                # liest die Quelle an seinem Ende selbst neu (``_wiederhergestelltes_uebernehmen``, zweites Gegenlesen 28.12.2026).
                marken = self._z.get("wiederhergestellt") or {}
                ueberholt = [i for i in fertig if marken.get(i.pfad, 0.0) > beginn]
                if ueberholt:
                    fertig = [i for i in fertig if marken.get(i.pfad, 0.0) <= beginn]
                verwaist = [i.arbeit for i in fertig if getattr(i, "arbeit", "")] if self._schliesst else []
                verwaist += [i.arbeit for i in ueberholt if getattr(i, "arbeit", "")]
                if not self._schliesst:
                    self._z["gelesen"].append((fertig, waehlen))
                self._z["lesen_laeuft"] -= 1
            self._cover_ordner_entfernen(verwaist)
            # Zweiter Schritt: die Groesse der Spielordner zaehlen und nachtragen - mit Zwischenstand fuer die Anzeige. Das gewaehlte
            # Spiel zuerst: Bei einem Ordner mit mehreren Spielen wartete STARTEN sonst auf die Zaehlung aller vorigen.
            for info in sorted((i for i in fertig if getattr(i, "groesse_offen", False)), key=lambda i: i.pfad != waehlen):
                self._groesse_zaehlen(info.pfad, info)

        threading.Thread(target=lauf, daemon=True, name="ps5pkg-lesen").start()

    def _groesse_zaehlen(self, pfad: str, info: "wz.PaketInfo | None" = None) -> None:
        """Arbeitsfaden: zaehlt die Groesse eines Spielordners und legt sie fuer den Takt ab (``_groesse_nachtragen``).

        Je Pfad gilt ein Zaehler: Wird dasselbe Spiel noch einmal gelesen, waehrend gezaehlt wird, ersetzt der neue Zaehler den alten
        (seine ``Marke`` stimmt nicht mehr), und der alte endet beim naechsten Verzeichnis - es laufen nie zwei ``scandir`` ueber
        dasselbe Laufwerk. Auch ein Eintrag, der aus der Liste genommen wurde (``verworfen``), und das Schliessen des Fensters
        beenden das Zaehlen; dann gibt es kein Ergebnis. Scheitert das Zaehlen ganz (nichts lesbar), ist die Groesse unbekannt
        (``None``); traf es nur einzelne nicht lesbare Eintraege, ist die Summe eine untere Schranke (``unvollstaendig``).

        ``info`` ist das Paket, fuer das gezaehlt wird: Das Ergebnis traegt es mit - ein Ergebnis, das beim Takt schon bereitliegt, wenn
        dasselbe Spiel neu gelesen wurde, gehoert zum alten Paket und wird dort nicht uebernommen (Gegenlese 19.11.2026).
        """
        marke = object()
        with self._sperre:
            self._z["zaehlt"][pfad] = marke
            self._z["groesse_zaehler"][pfad] = 0

        def gilt() -> bool:
            return self._z["zaehlt"].get(pfad) is marke

        def abbrechen() -> bool:
            with self._sperre:
                return self._schliesst or pfad in self._z["verworfen"] or not gilt()

        def stand(anzahl: int) -> None:
            with self._sperre:
                if gilt():
                    self._z["groesse_zaehler"][pfad] = anzahl

        abgebrochen = False
        unvollstaendig = False
        summe: "int | None" = None
        try:
            summe = wz.ordner_groesse(pfad, self._melden, stand, abbruch=abbrechen)
        except wz.GroesseAbgebrochen:
            abgebrochen = True
        except wz.GroesseUnvollstaendig as exc:
            summe, unvollstaendig = exc.summe, True
        except Exception:  # noqa: BLE001 - ohne Groesse bleibt das Spiel anzeigbar: Groesse "unbekannt"
            logger.exception("Groesse von %s zaehlen", pfad)
        with self._sperre:
            if not gilt():
                return                            # ein neuerer Zaehler hat uebernommen: er meldet das Ergebnis
            del self._z["zaehlt"][pfad]
            if abgebrochen:
                self._z["groesse_zaehler"].pop(pfad, None)
            else:
                self._z["groesse"].append((pfad, summe, info, unvollstaendig))

    def _gelesen_uebernehmen(self, fertig: list, waehlen: str) -> None:
        vorhanden = {i.pfad: i for i in self.pakete}
        with self._sperre:
            verworfen = set(self._z["verworfen"])
        for info in fertig:
            if info.arbeit:
                self._cover_ordner.append(info.arbeit)       # nur der eigene Ordner mit der Kopie des Covers
            if info.pfad in verworfen:
                # In den Optionen entfernt, waehrend das Lesen noch lief: nicht wieder einblenden. Sein Zaehler endete schon (``verworfen``) -
                # das Spiel stuende sonst fuer immer auf "Groesse wird berechnet", und STARTEN bliebe gesperrt (Gegenlese 19.11.2026).
                continue
            alt = vorhanden.get(info.pfad)
            if alt is not None:
                self.pakete[self.pakete.index(alt)] = info
            else:
                self.pakete.append(info)
            # Auch das eben Eingetragene ist vorhanden: Derselbe Pfad zweimal in einem Stapel (eine gemerkte Bibliothek mit doppeltem
            # Eintrag) stand sonst zweimal in ``self.pakete`` - die Liste nimmt eine ``iid`` nur einmal an, ``_liste_fuellen`` endete in
            # TclError; stand der Pfad schon in der Liste, warf ``index`` beim zweiten Mal ValueError (Gesamtpruefung 22.12.2026).
            # Der Pfad zaehlt wie er ist: Er ist die ``iid`` der Liste.
            vorhanden[info.pfad] = info
        self._bibliothek_speichern()
        if self._wahl_offen and any(vorhanden.get(self._wahl_offen) is i for i in fertig):
            # Das Paket im Feld liess sich vorhin nicht lesen, jetzt schon (AKTUALISIEREN): Damit ist es gewaehlt.
            waehlen = self._wahl_offen
        if waehlen and waehlen != self._wahl_offen and (self._wahl_offen or self.aktuell is not None):
            # Seither wurde etwas anderes gewaehlt (Quellfeld oder Liste) und war schneller gelesen: Das gilt, nicht dieses hier. Sonst
            # zeigte das Feld das eine Paket, und STARTEN nahm das andere (Gesamtpruefung 28.12.2026).
            waehlen = ""
            self._liste_fuellen(auswaehlen=self.aktuell.pfad if self.aktuell is not None else "")
        else:
            self._liste_fuellen(auswaehlen=waehlen)
        if waehlen:
            gewaehlt = next((i for i in self.pakete if i.pfad == waehlen), None)
            if gewaehlt is not None:
                self._paket_waehlen(gewaehlen_info=gewaehlt)
        elif self.aktuell is None and self.pakete:
            self._paket_waehlen(gewaehlen_info=self.pakete[0])
        elif self.aktuell is not None:
            # Das gewaehlte Spiel wurde neu gelesen (AKTUALISIEREN, dasselbe Spiel noch einmal): Das neue Objekt ersetzt das alte in der
            # Liste. Bliebe ``aktuell`` das alte, behielte es "Groesse wird berechnet" fuer immer - der Nachtrag trifft nur das neue.
            neu = next((i for i in self.pakete if i.pfad == self.aktuell.pfad), None)
            if neu is not None and neu is not self.aktuell:
                self._paket_waehlen(gewaehlen_info=neu)
        self._status(self._lese_status())

    def _groesse_von(self, info: "wz.PaketInfo") -> str:
        """Die Groesse fuer die Anzeige - solange sie gezaehlt wird, steht dort "Groesse wird berechnet ...", nach einem Fehler "unbekannt"
        (nichts zu zaehlen) oder "mind. X" (Teilsumme, ``groesse_unvollstaendig``)."""
        return groesse_anzeige(info, self.t, self._fmt)

    def _groesse_nachtragen(self, pfad: str, summe: "int | None", fuer: "wz.PaketInfo | None" = None,
                            unvollstaendig: bool = False) -> None:
        """Die gezaehlte Groesse eines Spielordners eintragen und anzeigen, wo sie schon als "wird berechnet" stand.

        ``summe`` ist ``None``, wenn das Zaehlen ganz scheiterte (nichts lesbar): Das Spiel bleibt anzeigbar und startbar, die Groesse ist
        "unbekannt" (``groesse_unbekannt``, 0 gilt nicht) und steht im Protokoll. Traf es nur einzelne nicht lesbare Eintraege
        (``unvollstaendig``), ist ``summe`` eine untere Schranke: Sie geht in die Platzpruefung ein und steht als "mind. X" da - nie als
        echte Groesse.

        ``fuer`` ist das Paket, fuer das gezaehlt wurde. Steht inzwischen ein anderes Objekt desselben Pfads in der Liste (das Spiel
        wurde neu gelesen), gehoert das Ergebnis zum alten Paket und wird verworfen: Das neue zaehlt selbst, und sein Zaehlerstand
        bleibt unberuehrt.
        """
        info = next((i for i in self.pakete if i.pfad == pfad), None)
        if fuer is not None and info is not None and info is not fuer:
            return
        with self._sperre:
            self._z["groesse_zaehler"].pop(pfad, None)
        if info is not None:                              # sonst inzwischen aus der Liste genommen: nur die Statuszeile aufraeumen
            info.groesse_offen = False
            if summe is None:
                info.groesse_unbekannt = True
                self._protokoll(self.t("ps5pkg.size_failed", name=os.path.basename(os.path.normpath(pfad)) or pfad))
            else:
                info.groesse = int(summe)
                info.groesse_unvollstaendig = bool(unvollstaendig)
            if self.liste.exists(info.pfad):
                self.liste.item(info.pfad, values=self._listenwerte(info))
            if self.aktuell is info:
                self.paket_pfad.configure(text="%s · %s" % (info.pfad, self._groesse_von(info)))
                # Seitenleiste und Info-Box des Hauptfensters nur, wenn die Seite zu sehen ist: Das Zaehlen dauert, der Anwender kann
                # inzwischen bei einer anderen Aufgabe sein - dort gehoerten sie einer anderen Quelle (wie ``spielinfo_nachziehen``).
                try:
                    sichtbar = bool(self.win.winfo_ismapped())
                except tk.TclError:
                    sichtbar = False
                if sichtbar:
                    self._spielinfo_zeigen(info)
                self.tech.delete(*self.tech.get_children())
                for eig, wert in uebersicht(info, self.t, self._fmt):
                    self.tech.insert("", "end", values=(eig, wert))
                self._ergebnis_fuellen()
                self._knoepfe_pruefen()
        if self._job is None and self._uebergabe is None:
            with self._sperre:
                noch = bool(self._z["groesse_zaehler"])
            if not noch:
                self._status(self._lese_status())
                self._groesse_status = ""

    def _listenwerte(self, info: "wz.PaketInfo") -> tuple:
        """Die Spalten einer Zeile der Liste: Titel, Title-ID, Quelle, Groesse, Version."""
        quelle = (self.t("ps5pkg.src_folder_short") if info.ist_ordner
                  else self.t("ps5pkg.src_debug_short") if info.debug else (info.typ or "-"))
        return (info.titel or os.path.basename(info.pfad), info.title_id, quelle, self._groesse_von(info), info.version)

    def _lese_status(self) -> str:
        """Die Statuszeile nach dem Lesen: "Bereit." - oder warum das zuletzt gewaehlte Paket nicht lesbar war.

        Bis zum 03.11.2026 stand nach einem unlesbaren Paket nur "Bereit." da, und STARTEN blieb ohne Erklaerung grau.
        """
        if self._job is not None:
            return str(self.status_var.get())
        with self._sperre:
            fehler, self._z["lesefehler"] = self._z.get("lesefehler", ""), ""
        return fehler or self.t("ps5pkg.status_idle")

    def _bibliothek_speichern(self) -> None:
        self._merken(EINST_BIBLIOTHEK, [i.pfad for i in self.pakete])

    def _bibliothek_laden(self) -> None:
        """Beim Oeffnen des Fensters gerufen - liest die gemerkte Bibliothek NICHT von selbst.

        Nutzerwunsch (18.10.2026): "Beim Oeffnen ... soll bitte nicht ... bereits
        etwas gescannt werden. Man soll bitte zuerst manuell waehlen muessen,
        erst dann soll gescannt werden." Bis dahin las ``_lesen_starten`` hier
        ungefragt jede gemerkte Paketdatei neu ein (Kopfdaten, ``param.json``,
        Cover) - bei vielen oder grossen Paketen sichtbar spuerbar, noch bevor
        irgendetwas gewaehlt wurde. Die gemerkte Liste bleibt gespeichert; ein
        Klick auf "Aktualisieren" (:meth:`_bibliothek_aktualisieren`) holt sie
        bei Bedarf nach - das ist die manuelle Wahl.
        """
        # Option "Bibliothek beim Start aktualisieren": die Bibliotheksordner neu durchsuchen
        if self._einstellung(opt.START_SCAN, False) is True:
            ordner = self._einstellung(opt.ORDNER, [])
            if isinstance(ordner, list) and ordner:
                self._ordner_scan_starten([o for o in ordner if isinstance(o, str)],
                                          self._einstellung(opt.REKURSIV, False) is True)

    # ------------------------------------------------------------------
    # Optionen (Dialog: ps5_pkg_optionen)
    # ------------------------------------------------------------------
    def _optionen_oeffnen(self) -> None:
        optionen_ui.oeffnen(self)

    def _cover_an(self) -> bool:
        return self._einstellung(opt.COVER, True) is not False

    def _passcode(self) -> str:
        wert = self._einstellung(opt.PASSCODE, "")
        return wert if isinstance(wert, str) and wz.passcode_gueltig(wert) else ""

    def _ordner_scan_starten(self, ordner: list[str], rekursiv: bool) -> None:
        """Durchsucht die Bibliotheksordner im Hintergrund; neue Quellen traegt der Takt danach ein."""
        ordner = [o for o in ordner if os.path.isdir(o)]
        if not ordner:
            return

        def lauf() -> None:
            gefunden: list[str] = []
            for o in ordner:
                try:
                    gefunden.extend(opt.ordner_durchsuchen(o, wz.ordner_ist_spiel) if rekursiv else self._quellen_in(o))
                except Exception:  # noqa: BLE001 - ein unlesbarer Ordner darf die anderen nicht aufhalten
                    logger.exception("Bibliotheksordner %s", o)
            with self._sperre:
                self._z["scan"].append(gefunden)

        threading.Thread(target=lauf, daemon=True, name="ps5pkg-scan").start()

    def _scan_uebernehmen(self, ergebnisse: list[list[str]]) -> None:
        bekannt = {i.pfad for i in self.pakete}
        neu: list[str] = []
        for liste in ergebnisse:
            for pfad in liste:
                if pfad not in bekannt and pfad not in neu:
                    neu.append(pfad)
        if neu and (self._werkzeug() or self._werkzeug_forge()):
            self._lesen_starten(neu)
            self._protokoll(self.t("ps5pkg.opt_scan_found", count=len(neu)))
        else:
            self._status(self.t("ps5pkg.opt_scan_none"))

    def optionen_anwenden(self, werte: dict, alt: dict, entfernt: list[str], neue_quellen: list[str]) -> None:
        """Speichert die Optionen und setzt sie gleich um (vom Dialog beim Speichern gerufen)."""
        for schluessel in (opt.ORDNER, *opt.STANDARD):
            # Die drei stehen auch in der Bedienzeile (Zielformat .pkg). Hier nicht angefasst: Was dort inzwischen gewaehlt wurde, gilt.
            if schluessel in (opt.FORGE_KRAKEN, opt.FORGE_VOLL_PRUEFEN, opt.KRAKEN_KERNE) and werte[schluessel] == alt[schluessel]:
                continue
            self._merken(schluessel, werte[schluessel])
        # Auch der Hinweis unter ZIELFORMAT: Er sagt, ob ein Backport im Paket bleibt, und der Dialog sperrt das Hauptfenster nicht.
        for name in ("_paket_werte_zeigen", "_format_hinweis_setzen"):
            zeigen = getattr(self.g, name, None)
            if callable(zeigen):
                zeigen()
        if entfernt:
            with self._sperre:
                self._z["verworfen"].update(entfernt)      # ihr Zaehlen der Groesse endet (``_groesse_zaehlen``)
            self.pakete = [i for i in self.pakete if i.pfad not in entfernt]
            feld_ist_weg = self._wahl_offen in entfernt or (
                not self._wahl_offen and self.aktuell is not None and self.aktuell.pfad in entfernt)
            if self._wahl_offen in entfernt:
                self._wahl_offen = ""
            self._bibliothek_speichern()
            if self.aktuell is not None and self.aktuell.pfad in entfernt:
                self.aktuell = None
                self.paket_titel.configure(text=self.t("ps5pkg.no_source"))
                self.paket_pfad.configure(text="")
                self.paket_typ.configure(text="")
                self.paket_playgo.configure(text="")
                self._cover = None
                self.cover_label.configure(image="", text=self.t("ps5pkg.no_cover"))
                spielinfo_zuruecksetzen(self.g)
                if self.pakete:
                    self._paket_waehlen(gewaehlen_info=self.pakete[0])
            if feld_ist_weg and self.aus_liste_gewaehlt is not None:
                self.aus_liste_gewaehlt(self.aktuell.pfad if self.aktuell is not None else "")
        laeuft = self._job is not None or self._uebergabe is not None
        if not laeuft:
            if werte[opt.ZIEL] != alt[opt.ZIEL]:
                self.ziel_var.set(werte[opt.ZIEL])
            if werte[opt.AKTION] != alt[opt.AKTION] and self._aktion_moeglich(werte[opt.AKTION]):
                self.aktion_var.set(werte[opt.AKTION])
                self._aktion_geaendert()
            if werte[opt.FORMAT] != alt[opt.FORMAT] and self._format_moeglich(werte[opt.FORMAT]):
                self.format_schluessel = werte[opt.FORMAT]
                self._format_anzeigen()
        if self.aktuell is not None:
            self._cover_zeigen(self.aktuell)
            self._spielinfo_zeigen(self.aktuell)
        self._liste_fuellen(auswaehlen=self.aktuell.pfad if self.aktuell is not None else "")
        self._knoepfe_pruefen()
        if werte[opt.ORDNER] and (werte[opt.ORDNER] != alt[opt.ORDNER] or werte[opt.REKURSIV] != alt[opt.REKURSIV]):
            self._ordner_scan_starten(werte[opt.ORDNER], werte[opt.REKURSIV])
        if neue_quellen and (self._werkzeug() or self._werkzeug_forge()):
            self._pakete_hinzufuegen(neue_quellen)
        self._status(self.t("ps5pkg.opt_saved"))

    def _ausgabe_nach_erfolg(self) -> None:
        """Option "Ausgabeordner nach erfolgreichem Auftrag oeffnen"."""
        if self._einstellung(opt.OEFFNEN, False) is True:
            self._ausgabe_oeffnen()

    def _bibliothek_aktualisieren(self) -> None:
        """Der Knopf AKTUALISIEREN - die manuelle Wahl, die das Lesen auslöst.

        Steht noch nichts in der Liste (frischer Fensterstart, siehe
        :meth:`_bibliothek_laden`), kommt die zuletzt gemerkte Bibliothek von
        hier zurueck - ein bewusster Klick statt eines ungefragten Lesens beim
        Oeffnen.
        """
        if self.pakete:
            pfade = [i.pfad for i in self.pakete if os.path.exists(i.pfad)]
            with self._sperre:
                self._z["verworfen"].update(i.pfad for i in self.pakete)   # was nicht neu gelesen wird, braucht keine Groesse mehr
            self.pakete = []
            self._liste_fuellen()
        else:
            gemerkt = self._einstellung(EINST_BIBLIOTHEK, [])
            pfade = [p for p in gemerkt if isinstance(p, str) and os.path.exists(p)] \
                if isinstance(gemerkt, list) else []
        # Jeden Pfad nur einmal lesen (Gesamtpruefung 22.12.2026: Bis dahin konnte derselbe Pfad zweimal in der gemerkten Bibliothek
        # stehen - er wurde dann auch zweimal gelesen).
        pfade = list(dict.fromkeys(pfade))
        if pfade and self._werkzeug():
            # Das gewaehlte Spiel zuerst zaehlen (``_lesen_starten``): STARTEN wartet auf seine Groesse, nicht auf die der Liste davor.
            gewaehlt = self.aktuell.pfad if self.aktuell is not None and self.aktuell.pfad in pfade else ""
            self._lesen_starten(pfade, waehlen=gewaehlt)

    # ------------------------------------------------------------------
    # Anzeige
    # ------------------------------------------------------------------
    def _suche_hinweis_setzen(self, an: bool) -> None:
        """Zeigt den Hinweis in grau, solange das Feld leer ist und nicht benutzt wird."""
        if an and not self.suche_var.get() and not self._suche_hinweis:
            self._suche_hinweis = True
            self.suche_var.set(self.t("ps5pkg.search_hint"))
            tk.Entry.configure(self.suche_feld, fg=self.c["fg_secondary"])
        elif not an and self._suche_hinweis:
            self._suche_hinweis = False
            self.suche_var.set("")
            tk.Entry.configure(self.suche_feld, fg=self.c["fg_primary"])

    def _suche_hinweis_auffrischen(self) -> None:
        """Steht der graue Hinweis im Suchfeld, bekommt er die neue Sprache (er ist kein Suchtext)."""
        if self._suche_hinweis:
            # Still: Die Spur fuellte sonst die Liste neu - und die Auswahl darin waere weg.
            self._suche_still = True
            try:
                self.suche_var.set(self.t("ps5pkg.search_hint"))
            finally:
                self._suche_still = False

    def _suche_geaendert(self, *_a) -> None:
        if not getattr(self, "_suche_still", False):
            self._liste_fuellen()

    def _suche_text(self) -> str:
        return "" if self._suche_hinweis else self.suche_var.get().strip()

    def _liste_fuellen(self, auswaehlen: str = "") -> None:
        if not hasattr(self, "liste"):
            return
        suche = self._suche_text()
        self.liste.delete(*self.liste.get_children())
        gezeigt = 0
        sortierung = self._einstellung(opt.SORTIERUNG, "titel")
        if sortierung == "titel_id":
            reihenfolge = lambda i: (i.title_id or "~", (i.titel or i.pfad).lower())          # noqa: E731
        elif sortierung == "groesse":
            reihenfolge = lambda i: (-int(i.groesse or 0), (i.titel or i.pfad).lower())       # noqa: E731
        else:
            reihenfolge = lambda i: (i.titel or i.pfad).lower()                               # noqa: E731
        for info in sorted(self.pakete, key=reihenfolge):
            if suche and not suche_passt(info, suche):
                continue
            self.liste.insert("", "end", iid=info.pfad, values=self._listenwerte(info))
            gezeigt += 1
        self.zaehler_var.set(self.t("ps5pkg.counter", shown=gezeigt, total=len(self.pakete)))
        try:
            self.zaehler_label.grid() if len(self.pakete) > 1 else self.zaehler_label.grid_remove()
        except tk.TclError:
            pass
        if auswaehlen and self.liste.exists(auswaehlen):
            self.liste.selection_set(auswaehlen)

    #: Von der Seite "PKG / FPKG": ``vor_start`` ist ``False``, wenn das Quellfeld etwas anderes zeigt als die uebernommene Quelle;
    #: ``aus_liste_gewaehlt`` bekommt den Pfad des angeklickten Pakets.
    vor_start: "Callable[[], bool] | None" = None
    #: Die gewaehlte Quelle, solange sie nicht eingelesen ist (oder sich nicht lesen liess) - bis dahin ist ``aktuell`` die vorige.
    _wahl_offen: str = ""
    aus_liste_gewaehlt: "Callable[[str], None] | None" = None

    def _liste_bedient(self, _e=None) -> None:
        """Der Anwender waehlt in der Liste (anders als ``<<TreeviewSelect>>``, das auch beim Fuellen kommt): Das gilt."""
        auswahl = self.liste.selection()
        if auswahl and any(i.pfad == auswahl[0] for i in self.pakete):
            self._wahl_offen = ""
            if self.aus_liste_gewaehlt is not None:
                self.aus_liste_gewaehlt(auswahl[0])

    def _liste_gewaehlt(self, _e=None) -> None:
        auswahl = self.liste.selection()
        if not auswahl:
            return
        info = next((i for i in self.pakete if i.pfad == auswahl[0]), None)
        if info is not None:
            self._paket_waehlen(gewaehlen_info=info, aus_liste=True)

    def _paket_waehlen(self, gewaehlen_info: "wz.PaketInfo", aus_liste: bool = False) -> None:
        self.aktuell = gewaehlen_info
        info = gewaehlen_info
        if info.pfad == self._wahl_offen:
            self._wahl_offen = ""
        if self._job is None and self._uebergabe is None:
            self._anzeige_zuruecksetzen()
        self.paket_titel.configure(text="%s — %s" % (info.title_id, info.titel) if info.title_id and info.titel
                                   else (info.titel or os.path.basename(info.pfad)))
        self.paket_pfad.configure(text="%s · %s" % (info.pfad, self._groesse_von(info)))
        self.paket_typ.configure(text=self._plakette(info))
        # Der PlayGo-Hinweis ("⚠ PlayGo-Dateien gefunden (...) - PlayGo beim Backup einbinden!") steht seit 18.11.2026 im Protokoll
        # (orange, wie bei den Aufgaben 1 bis 6) und nicht mehr unter der Quelle: ``_bericht_aktualisieren`` unten liefert ihn samt
        # dem DLC-Hinweis fuer Ordner, Abbilder und Pakete (``_quelle_einbauten_zeilen``). Das Etikett bleibt als leerer Anker der Zeilen darunter.
        self.paket_playgo.configure(text="")
        # Was fuer diese Quelle nicht geht, springt auf den Vorgabewert zurueck (ohne es zu speichern).
        if not self._aktion_moeglich(self.aktion_var.get()):
            self.aktion_var.set(AKTION_UMWANDELN)
        if not self._format_moeglich(self.format_schluessel):
            # Zurueck auf die Vorgabe (.ffpkg), wenn sie fuer diese Quelle geht; aus einem Abbild geht hier nur das Paket.
            standard = opt.STANDARD_FORMAT
            self.format_schluessel = standard if self._format_moeglich(standard) else (FORMAT_PAKET if info.ist_abbild else "ffpfsc")
        self._aktion_anwenden()
        # Forges Vorabbefunde zur Quelle (Fehler und Warnungen): einmal je Quelle ins Protokoll, nicht stumm.
        if info.befunde and info.pfad not in self._befunde_gezeigt:
            self._befunde_gezeigt.add(info.pfad)
            for befund in info.befunde[:20]:
                self._protokoll("[Dump Forge] %s" % forge.befund_verstaendlich(befund, self.t))
        self._cover_zeigen(info)
        self._spielinfo_zeigen(info)
        self._bericht_aktualisieren()            # die [Pruefung]-Zeilen der Aufgaben 1 bis 6 ins Protokoll (eingebaut? PlayGo noetig?)
        self._tech_fuellen(info)
        if not aus_liste and self.liste.exists(info.pfad):
            self.liste.selection_set(info.pfad)
        self._knoepfe_pruefen()

    def _plakette(self, info: "wz.PaketInfo") -> str:
        """Die Art der Quelle rechts in der Quellzeile."""
        if info.ist_ordner:
            return self.t("ps5pkg.badge_folder")
        if info.ist_abbild:
            return self.t("ps5pkg.badge_image", art=info.abbild.upper())
        return self.t("ps5pkg.badge_debug") if info.debug else (info.typ or "")

    def _tech_fuellen(self, info: "wz.PaketInfo") -> None:
        """Die Tabelle der Eigenschaften."""
        self.tech.delete(*self.tech.get_children())
        for eig, wert in uebersicht(info, self.t, self._fmt):
            self.tech.insert("", "end", values=(eig, wert))

    def _cover_zeigen(self, info: "wz.PaketInfo") -> None:
        self._cover = None
        an = self._cover_an()
        if an and info.icon and os.path.isfile(info.icon):
            try:
                from PIL import Image, ImageDraw, ImageTk
                bild = Image.open(info.icon).convert("RGBA")
                bild.thumbnail((330, 330))
                # Abgerundete Ecken: ausserhalb der Rundung ist das Bild durchsichtig, dahinter steht der Kartengrund.
                maske = Image.new("L", bild.size, 0)
                ImageDraw.Draw(maske).rounded_rectangle((0, 0, bild.width - 1, bild.height - 1), radius=16, fill=255)
                bild.putalpha(maske)
                self._cover = ImageTk.PhotoImage(bild, master=self.win)
            except Exception as exc:  # noqa: BLE001
                logger.debug("Cover nicht lesbar: %s", exc)
        if self._cover is not None:
            self.cover_label.configure(image=self._cover, text="", compound="center")
            self.cover_label.configure(height=300)
        else:
            text = self.t("ps5pkg.no_cover") if an else ""        # ausgeschaltet: nichts anzeigen, auch keinen Hinweis
            self.cover_label.configure(image="", text=text)

    def _spielinfo_zeigen(self, info: "wz.PaketInfo") -> None:
        """Cover, Titel und Metadaten des gewaehlten Pakets in die Seitenleiste und das Fenster "Spiel Info - Updates &
        Patches": derselbe Weg (``_update_info_box``) wie bei den Aufgaben 1 bis 6 (Nutzerwunsch 13.10.2026)."""
        g = self.g
        try:
            meta = dict(g._meta_from_param_json_payload(info.param)) if info.param else {}
        except Exception as exc:  # noqa: BLE001
            logger.debug("Metadaten des Pakets nicht lesbar: %s", exc)
            meta = {}
        for schluessel, wert in (("title", info.titel), ("title_id", info.title_id), ("content_id", info.content_id)):
            if wert and str(meta.get(schluessel, "") or "–") in ("–", "-", ""):
                meta[schluessel] = wert
        meta["_metadata_method"] = self.t("ps5pkg.meta_method")
        cover = None
        if self._cover_an() and info.icon and os.path.isfile(info.icon):
            try:
                from PIL import Image
                cover = Image.open(info.icon).convert("RGBA")
                cover.load()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Cover fuer die Seitenleiste nicht lesbar: %s", exc)
                cover = None
        # Vor ``_update_info_box``: Die Zeilen ueber dem Cover (Backport, LZ4- oder zstd-Pack) liest es aus der Quelle - auf dieser Seite
        # ist das nicht das Quellfeld der Aufgaben 1 bis 6, sondern der Pfad des Pakets (``_pkg_spielinfo_pfad``).
        spielinfo_knopf_setzen(g, True, info.pfad)   # auch der Knopf "Spiel Info - Updates & Patches" der Seitenleiste, wie bei Aufgabe 1 bis 6
        g._update_info_box(meta, cover, self._groesse_von(info), "")
        # Was die Info-Box aus der Quelle der Aufgaben 1 bis 6 liest, gehoert nicht zu diesem Paket.
        for schluessel in ("sdk_stand", "ampr_emu"):
            if schluessel in g._meta_labels:
                g._meta_labels[schluessel].set("–")
        g._info_format_var.set(self.t("ps5pkg.badge_folder") if info.ist_ordner
                               else self.t("ps5pkg.badge_image", art=info.abbild.upper()) if info.ist_abbild
                               else self.t("ps5pkg.badge_debug") if info.debug else (info.typ or "–"))

    def spielinfo_nachziehen(self) -> None:
        """Zeigt die Angaben des gewaehlten Pakets erneut, wenn die Seite wieder erscheint.

        Der Wechsel zu Aufgabe 7 loest ueber ``current_mode`` eine Neuberechnung der Quelle aus (verzoegert um 180 ms),
        die Seitenleiste und Info-Box leert - deshalb kommt diese Anzeige kurz danach noch einmal."""
        def _lauf() -> None:
            try:
                if self.win.winfo_exists() and self.aktuell is not None and self.win.winfo_ismapped():
                    self._spielinfo_zeigen(self.aktuell)
            except tk.TclError:
                pass
        self.win.after(400, _lauf)

    def _ergebnis_stamm(self, info: "wz.PaketInfo", zielformat: str) -> str:
        """Der Name eines Ergebnisses von "Umwandeln" ohne Endung und ungekuerzt: ``{name}`` (:func:`quellname`) oder die Vorlage
        aus EINSTELLUNGEN -> AUSGABENAME.

        Bis zum 13.12.2026 uebging die Seite die Vorlage und hiess jedes Ergebnis ``Titel [PPSA00000]`` - ein Anwender meldete, die
        Kennung haenge trotz ``{name}`` immer am Namen. Die Angaben zum Spiel kommen aus dem, was die Seite schon gelesen hat (die
        ``param.json`` der Quelle, der Kopf des Pakets); ``{pack}`` bleibt leer: Auf dieser Seite packt Dump Forge nicht.
        """
        name = quellname(info)
        try:
            vorlage = self.g._ausgabe_vorlage()
        except Exception:  # noqa: BLE001 - ohne Hauptfenster (oder ohne Einstellung) gilt die Vorgabe
            vorlage = ausgabename.STANDARD
        if not isinstance(vorlage, str) or vorlage.strip() in ("", ausgabename.STANDARD):
            return name
        gemerkt = getattr(self, "_ergebnis_namen", None)
        if gemerkt is None:
            gemerkt = self._ergebnis_namen = {}
        schluessel = (os.path.normcase(os.path.abspath(info.pfad)), zielformat, vorlage)
        if schluessel not in gemerkt:
            try:
                if info.ist_quelle:
                    angaben = (self.g._meta_from_param_json_payload(info.param) if info.param
                               else self.g._read_game_meta(info.pfad))
                else:
                    angaben, _bild = pkg_quelle.vorschau(info.pfad)
                angaben = dict(angaben or {})
                # Was die Karte schon weiss (Titel, Kennung, Content-ID), fuellt Luecken der gelesenen Angaben - sonst fiele
                # {title}/{title_id} bei einer knappen param.json still weg (Gegenprobe im Test, 13.12.2026). Leer heisst, was die
                # Vorlage als leer liest: Der Leser setzt fuer ein fehlendes Feld "–" ein.
                vorhanden = ausgabename.werte_aus_angaben(angaben)
                for feld, teil, wert in (("title", "title", info.titel), ("title_id", "title_id", info.title_id),
                                         ("content_id", "region", getattr(info, "content_id", ""))):
                    if wert and not vorhanden.get(teil):
                        angaben[feld] = wert
                ergebnis = ausgabename.ausgabename(vorlage, angaben, name=name, pack="", zielformat=zielformat)
                gemerkt[schluessel] = ergebnis.name or name
            except Exception as exc:  # noqa: BLE001 - es bleibt der Name der Quelle
                logger.debug("Ausgabename nach Vorlage nicht bestimmbar: %s", exc)
                gemerkt[schluessel] = name
        return gemerkt[schluessel]

    def _forge_dateiname(self, info: "wz.PaketInfo") -> str:
        """Der Name des Pakets, das Dump Forge aus diesem Spielordner oder Abbild baut: wie in Aufgabe 6 (``_paket_ziel_stamm``) der
        Name der Quelle oder die Vorlage, auf 63 Bytes ohne Endung gekuerzt - laenger nimmt Dump Forge ihn nicht an."""
        return pkg_quelle.stamm_kuerzen(self._ergebnis_stamm(info, pkg_quelle.ZIEL_PAKET), pkg_quelle.ZIEL_PAKET) + ".pkg"

    def _ziel_name(self) -> str:
        """Name des Ergebnisses: Ordner oder Datei mit Endung."""
        if self.aktuell is None:
            return ""
        name = anzeigename(self.aktuell)
        if self.aktuell.ist_ordner:
            # Aufgabe 1 benennt das Ergebnis nach dem Ordner selbst (gemessen 03.11.2026: "PPSA19015 Arcade Game
            # Zone.exfat", im Protokoll stand der Anzeigename mit der Title-ID in Klammern).
            name = os.path.basename(os.path.normpath(self.aktuell.pfad)) or name
        if self.aktion_var.get() == AKTION_UMWANDELN:
            if self.format_schluessel == FORMAT_PAKET:
                return self._forge_dateiname(self.aktuell)
            if not self.aktuell.ist_quelle:
                # Ein Paket: Dump Forge schreibt das Abbild, oder Aufgabe 1 baut es aus dem entpackten Ordner, der genauso heisst.
                return self._forge_abbild_name(self.aktuell, self.format_schluessel)
            endung = next((e for s, _n, e in FORMATE if s == self.format_schluessel), "")
            return self._ergebnis_stamm(self.aktuell, self.format_schluessel) + endung
        return name

    def _ergebnis_fuellen(self) -> None:
        v = self.ergebnis_var
        info = self.aktuell
        if info is None:
            for var in v.values():
                var.set("")
            return
        aktion = self.aktion_var.get()
        if aktion == AKTION_PRUEFEN:
            v["output"].set("-")
        elif aktion == AKTION_KONSOLE:
            v["output"].set("%s:%s" % (self.adresse_var.get().strip() or "?", "/" + self.fern_var.get().strip().strip("/")))
        else:
            v["output"].set(self._ziel_name())
        v["title_id"].set(info.title_id)
        v["content"].set(info.content_id)
        v["size"].set(self._groesse_von(info) if info.groesse_offen or info.groesse_unbekannt or info.groesse_unvollstaendig
                      else "ca. " + self._fmt(info.groesse))
        ziel = self.ziel_var.get().strip()
        frei = ""
        try:
            if ziel and os.path.isdir(ziel) and aktion != AKTION_KONSOLE:
                frei = self._fmt(shutil.disk_usage(ziel).free)
        except OSError:
            frei = ""
        v["free"].set(frei)

    def _aktion_geaendert(self) -> None:
        """Der Anwender hat die Aktion gewaehlt: anwenden und merken."""
        self._merken(EINST_AKTION, self.aktion_var.get())
        self._aktion_anwenden()

    def _konsole_zeilen_zeigen(self) -> None:
        """Bei der Aktion "Auf die PS5 entpacken" stehen Adresse und Ordner der Konsole statt des Zielordners auf dem PC."""
        konsole = self.aktion_var.get() == AKTION_KONSOLE
        if konsole == self._konsole_ansicht or not hasattr(self, "fern_reihe"):
            return
        self._konsole_ansicht = konsole
        try:
            if konsole:
                self.ziel_reihe.pack_forget()
                self.fern_reihe.pack(fill="x", pady=(0 if self._knapp else 10, 0), after=self.aktion_reihe)
            else:
                self.fern_reihe.pack_forget()
                self.ziel_reihe.pack(fill="x", pady=(0 if self._knapp else 10, 0), after=self.aktion_reihe)
            # "Vorhandenes ueberschreiben" gehoert zum Zielordner auf dem PC; die uebrigen Haken ruecken zusammen.
            self._ueberschreiben_zeigen = not konsole
            # Noch nicht angezeigt (Breite 1): eine Spalte; das erste <Configure> beim Anzeigen verteilt sie auf die wirkliche Breite.
            self._haken_anordnen(int(self.nach_erfolg_rahmen.winfo_width()))
        except tk.TclError as exc:
            logger.debug("Zeilen der Aktion nicht umschaltbar: %s", exc)

    def _aktion_anwenden(self) -> None:
        """Zielformat, Ergebnis und Knoepfe zur Aktion nachziehen - ohne zu speichern (auch beim Oeffnen)."""
        self._konsole_zeilen_zeigen()
        self._format_anzeigen()
        self._ergebnis_fuellen()
        self._knoepfe_pruefen()

    def _knoepfe_pruefen(self) -> None:
        laeuft = self._job is not None or self._uebergabe is not None
        # Datei-Browser nur fuer .pkg-Dateien (list-inner braucht ein Paket, keinen Ordner)
        browser_ok = (self.aktuell is not None and not self.aktuell.ist_quelle
                      and bool(self._werkzeug()))
        # Detail-Fenster nur fuer Spielordner
        detail_ok = self.aktuell is not None and bool(self.aktuell.ist_ordner)
        # Updates Online nur fuer PS5-Spielpakete (PPSA/PPSS)
        update_ok = (self.aktuell is not None and bool(self.aktuell.title_id)
                     and self.aktuell.title_id.upper().startswith(("PPSA", "PPSS")))
        try:
            # Solange die Groesse eines Spielordners gezaehlt wird, ist STARTEN gesperrt: Die Platzpruefung braucht sie. Ebenso, solange
            # die Pruefung der Karte die Quelle liest (``_pruefung_laeuft``): Ein Bau wartete sonst im Hauptfaden darauf.
            offen = self.aktuell is not None and (self.aktuell.groesse_offen or self._pruefung_laeuft(self.aktuell))
            self.start_knopf.configure(state="disabled" if (laeuft or self.aktuell is None or offen) else "normal")
            self.abbrechen_knopf.configure(state="normal" if laeuft else "disabled")
            self.cover_knopf.configure(state="normal" if self.aktuell is not None else "disabled")
        except tk.TclError:
            pass
        # Die vier Zusatzfunktionen stehen im Rechtsklick-Menue des Protokolls: gesperrt, wo sie nichts bewirken.
        for name, frei in (("update", update_ok), ("browser", browser_ok), ("detail", detail_ok)):
            try:
                self.protokoll_menue.entryconfigure(self._menue_eintraege[name], state="normal" if frei else "disabled")
            except (tk.TclError, KeyError, AttributeError):
                pass

    def _fehler(self, text: str) -> None:
        self._protokoll(text)
        messagebox.showerror(self.t("ps5pkg.window_title"), text, parent=self.win)

    def _balken_wandern(self, an: bool) -> None:
        """Der Schrittbalken wandert, solange die Dauer unbekannt ist (Pruefen) - sonst zeigt er den Prozentwert."""
        if an == self._wandert:
            return
        self._wandert = an
        try:
            if an:
                for balken in (self.balken, self.balken_gesamt):
                    balken.configure(mode="indeterminate")
                    balken.start()
                self.schritt_var.set("…")
                self.prozent_var.set("…")
            else:
                for balken in (self.balken, self.balken_gesamt):
                    balken.stop()
                    balken.configure(mode="determinate")
        except tk.TclError:
            pass

    def _anzeige_setzen(self, schritt: float, gesamt: float) -> None:
        """Beide Balken und die Prozentzahl daneben - immer zusammen, damit Zahl und Balken nie auseinanderlaufen."""
        self._balken_wandern(False)
        self.balken["value"] = schritt
        self.balken_gesamt["value"] = gesamt
        self.schritt_var.set("%d %%" % int(schritt))
        self.prozent_var.set("%d %%" % int(gesamt))

    def _anzeige_zuruecksetzen(self) -> None:
        """Ein neu gewaehltes Paket beginnt bei 0: Balken, Zahl, Auftrag und Dateizeile des vorigen Laufs verschwinden.

        Gemeldet am 03.11.2026: Nach einem Lauf blieben beide Balken auf 100 % - wer danach ein anderes Spiel in die
        Quelle lud, sah "100 %", obwohl noch nichts geschehen war.
        """
        self._anzeige_setzen(0, 0)
        try:
            self.auftrag_var.set(self.t("ps5pkg.job_ready"))
            self.datei_var.set("")
        except tk.TclError:
            pass

    def beschaeftigt(self) -> bool:
        """Laeuft gerade ein Auftrag, die Umwandlung in Aufgabe 1 oder das Loeschen der Quelle danach?"""
        return self._job is not None or self._uebergabe is not None or self._nachlauf

    def pfade_in_arbeit(self) -> "tuple[list[str], list[str]]":
        """Quellen und Ziele des laufenden Auftrags - die Bibliothek laesst sie so lange weder verschieben noch umbenennen."""
        laeufe = [lauf for lauf in (self._job, self._uebergabe) if lauf]
        quellen = [str(getattr(lauf.get("info"), "pfad", "") or "") for lauf in laeufe]
        if self._nachlauf:
            quellen.append(self._nachlauf_quelle)         # sie wird gerade geloescht
        ziele = [str(lauf.get("ziel") or "") for lauf in laeufe]
        return [q for q in quellen if os.path.isabs(q)], [z for z in ziele if os.path.isabs(z)]

    def braucht_aufgabe_1(self) -> bool:
        """Entpackt die Seite gerade fuer Aufgabe 1, oder arbeitet Aufgabe 1 schon fuer sie?

        So lange startet im Hauptfenster keine andere Aufgabe (``_launch_task``) - wie umgekehrt Seite 7 nichts uebergibt, solange dort
        eine laeuft (``ps5pkg.err_main_busy``). Bis zum 17.12.2026 ging es: Seite 7 hielt den Lauf der anderen Aufgabe fuer ihren, meldete
        "Fertig" und loeschte mit "Quelle nach Erfolg loeschen" ein Paket, das nie umgewandelt worden war (Gesamtpruefung).
        """
        if self._schliesst:
            return False
        return self._uebergabe is not None or (self._job is not None and self._job.get("art") == "umwandeln")

    def meldet_herunterfahren(self) -> bool:
        """Stoesst die Seite die Pruefung "Herunterfahren nach Erfolg" selbst noch an (:meth:`_nach_erfolg_weiter`)?"""
        return self._uebergabe is not None or self._nachlauf

    def programmende(self, warten: float = 30.0) -> None:
        """Beim Beenden des Programms (aus dem Abbau-Faden): abbrechen, Werkzeuge beenden, Arbeitsordner wegraeumen.

        Bis zum 03.11.2026 setzte nur die Zerstoerung des Fensters den Abbruch - der Arbeitsfaden hing in ``read`` und
        starb mit dem Programm, das Werkzeug lief weiter und hielt die Dateien im Ziel offen.
        """
        self._abbruch = True
        ende = time.monotonic() + max(0.0, warten)
        wz.alle_beenden()
        while self._job is not None and time.monotonic() < ende:
            with self._sperre:
                if self._z.get("fertig") is not None:
                    break
            time.sleep(0.1)
        wz.alle_beenden()
        job = self._job or {}
        with self._sperre:
            fertig = self._z.get("fertig") or self._z.get("letztes_ende")
        # Kam das Ende des Laufs noch vor dem Takt an und war es ein Erfolg, ist das Ergebnis fertig - nicht wegraeumen
        # (bis zum 28.11.2026 ging auch ein fertiger Spielordner mit, Gesamtpruefung). Ein Abbruch meldet ebenfalls
        # ``ok`` (``_ende_bei_fehler``), traegt aber ``abgebrochen``.
        if not (isinstance(fertig, dict) and fertig.get("ok") and not fertig.get("abgebrochen")):
            if job.get("art") == "extrahieren":
                self._teilergebnis_wegraeumen(job.get("ziel", ""))
            if job.get("art") in ("bauen", "abbild"):
                self._unfertiges_wegraeumen(job.get("ziel", ""), getattr(self, "_bau", {}) or {})
        self._staging_raeumen()

    def _teilergebnis_wegraeumen(self, ordner: str) -> None:
        """Ein abgebrochenes oder gescheitertes Entpacken hinterlaesst einen halben Spielordner - er ist unbrauchbar.

        Der Ordner ist immer einer dieses Laufs: Ein vorhandener, nicht leerer wird vor dem Start nur mit dem Haken
        "Ueberschreiben" angenommen und dann geleert (``_starten``).
        """
        if not ordner or not os.path.isdir(ordner):
            return
        try:
            _haupt(self.g)._rmtree_force(ordner, ignore_errors=True)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Halber Spielordner %s nicht entfernbar: %s", ordner, exc)
        if os.path.isdir(ordner):
            self._protokoll(self.t("ps5pkg.err_cannot_clear", pfad=ordner))

    def _browser_oeffnen(self) -> None:
        """Oeffnet den Datei-Browser fuer das aktuell gewaehlte .pkg-Paket."""
        if self.aktuell is None or self.aktuell.ist_ordner:
            return
        vorh = getattr(self.win, browser_ui.FENSTER_ATTRIBUT, None)
        if vorh is not None:
            try:
                vorh.win.lift()
                vorh.win.focus_set()
                return
            except tk.TclError:
                pass
        browser_ui.PkgDateiBrowser(self.win, self, self._werkzeug(),
                                    self.aktuell.pfad, passcode=self._passcode())

    def _updates_online(self) -> None:
        """Oeffnet die Spielinfo-Box mit den PS5-Updates fuer das gewaehlte Paket."""
        info = self.aktuell
        if info is None or not info.title_id:
            self._status(self.t("ps5pkg.kein_ps5_spiel"))
            return
        tid = info.title_id.upper()
        if not tid.startswith(("PPSA", "PPSS")):
            self._status(self.t("ps5pkg.kein_ps5_spiel"))
            return
        g = self.g
        g._letzte_meta = {
            "title_id": tid,
            "version_file_uri": str(info.param.get("versionFileUri", "") or ""),
        }
        g._cached_title_id = tid
        g._show_info_box()

    def _detail_oeffnen(self) -> None:
        """Oeffnet das Spiel-Detail-Fenster fuer den aktuell gewaehlten Spielordner."""
        if self.aktuell is None or not self.aktuell.ist_ordner:
            return
        vorh = getattr(self.win, detail_ui.FENSTER_ATTRIBUT, None)
        if vorh is not None:
            try:
                vorh.win.lift()
                vorh.win.focus_set()
                return
            except tk.TclError:
                pass
        detail_ui.SpielDetailFenster(self.win, self, self.aktuell.pfad, titel=self.aktuell.titel or "")

    def _zu_umwandeln(self) -> None:
        self._seite_zeigen("umwandeln")

    def _alles_kopieren(self) -> None:
        zeilen = ["%s\t%s" % (self.tech.set(i, "eig"), self.tech.set(i, "wert")) for i in self.tech.get_children()]
        if zeilen:
            self.win.clipboard_clear()
            self.win.clipboard_append("\n".join(zeilen))
            self._status(self.t("ps5pkg.copied"))

    def _ziel_waehlen(self) -> None:
        ordner = filedialog.askdirectory(parent=self.win, title=self.t("ps5pkg.choose_target_title"),
                                         initialdir=self.ziel_var.get() or None)
        if ordner:
            self.ziel_var.set(os.path.normpath(ordner))
            self._merken(EINST_ZIEL, self.ziel_var.get())
            self._ergebnis_fuellen()

    def _protokoll_menue_einrichten(self) -> None:
        """Rechtsklick im Protokoll: Kopieren, Alles waehlen - und "Ausgabe oeffnen" / "Verlauf leeren" (31.10.2026).

        Die beiden Knoepfe unter dem Auftrag sind entfallen; ihre Funktionen liegen hier. Das Menue ersetzt auf dem
        Protokoll das allgemeine Bearbeiten-Menue des Programms (nur Kopieren und Alles waehlen waren dort nutzbar).
        """
        c, t = self.c, self.t
        menue = tk.Menu(self.protokoll, tearoff=0, bg=c["bg_card"], fg=c["fg_primary"], activebackground=c["fg_accent"],
                        activeforeground=c["bg_main"], font=(self.F, self.pt(10)))
        self._menue_texte: list = []                 # (Platz, Uebersetzer, Schluessel) - fuer den Sprachwechsel

        def eintrag(holen, schluessel: str, befehl) -> None:
            menue.add_command(label=holen(schluessel), command=befehl)
            self._menue_texte.append((menue.index("end"), holen, schluessel))

        eintrag(self.g._t, "context.copy", lambda: self.protokoll.event_generate("<<Copy>>"))
        eintrag(self.g._t, "context.select_all", lambda: self.protokoll.tag_add("sel", "1.0", "end-1c"))
        menue.add_separator()
        eintrag(t, "ps5pkg.open_output", self._ausgabe_oeffnen)
        eintrag(t, "ps5pkg.clear_log", self._verlauf_leeren)
        # Seit 17.11.2026 hier statt als Knoepfe in der Leiste (sie soll aussehen wie bei den Aufgaben 1 bis 6).
        menue.add_separator()
        self._menue_eintraege: "dict[str, int]" = {}
        for name, schluessel, befehl in (("update", "ps5pkg.btn_update", self._updates_online),
                                         ("browser", "ps5pkg.browser_button", self._browser_oeffnen),
                                         ("detail", "ps5pkg.detail_button", self._detail_oeffnen),
                                         ("optionen", "ps5pkg.nav_options", self._optionen_oeffnen)):
            eintrag(t, schluessel, befehl)
            self._menue_eintraege[name] = menue.index("end")
        self.protokoll_menue = menue

        def zeigen(ereignis) -> str:
            try:
                menue.tk_popup(ereignis.x_root, ereignis.y_root)
            finally:
                menue.grab_release()
            return "break"

        for taste in ("<Button-3>", "<Button-2>") if sys.platform == "darwin" else ("<Button-3>",):
            self.protokoll.bind(taste, zeigen)

    def _verlauf_leeren(self) -> None:
        try:
            self.protokoll.configure(state="normal")
            self.protokoll.delete("1.0", "end")
            self.protokoll.configure(state="disabled")
        except tk.TclError:
            pass

    def _ausgabe_oeffnen(self) -> None:
        ziel = self._z.get("ausgabe") or self.ziel_var.get().strip()
        if ziel and os.path.exists(ziel):
            try:
                if sys.platform == "win32":
                    os.startfile(ziel)  # noqa: S606
                else:
                    import subprocess
                    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", ziel])
            except OSError as exc:
                self._protokoll(str(exc))

    # ------------------------------------------------------------------
    # Starten
    # ------------------------------------------------------------------
    def _starten(self) -> None:
        if self._job is not None or self._uebergabe is not None:
            return
        if self.vor_start is not None and not self.vor_start():
            return
        if self._wahl_offen:
            # Das Feld nennt schon die neue Quelle, ``aktuell`` ist noch die vorige: STARTEN wandelte sie ohne Rueckfrage um
            # (Gesamtpruefung 28.12.2026).
            if self._z["lesen_laeuft"]:
                self._status(self.t("ps5pkg.wahl_liest"))
            else:
                self._fehler(self.t("ps5pkg.wahl_unlesbar", name=os.path.basename(os.path.normpath(self._wahl_offen))))
            return
        info = self.aktuell
        if info is None:
            return
        if info.groesse_offen:                    # die Platzpruefung braucht die Groesse; sie wird noch gezaehlt (Statuszeile)
            self._status(self.t("ps5pkg.size_wait"))
            return
        if self._pruefung_laeuft(info):           # Dump Forge liest die Quelle noch (Lebenszeichen): kein zweites Lesen im Hauptfaden
            self._status(self.t("ps5pkg.pruefung_wait"))
            return
        aktion = self.aktion_var.get()
        # Zuerst das Ziel: Fehlt es, sollen keine Rueckfragen (BACKPORT, "Entpacken und einbauen?") und keine angehakten Kaestchen von
        # Aufgabe 1 vorangehen, deren Folgen der Anwender dann nicht mehr los wird (Pruefung 18.11.2026).
        ziel = self.ziel_var.get().strip()
        if aktion not in (AKTION_PRUEFEN, AKTION_KONSOLE) and (not ziel or not os.path.isdir(ziel)):
            self._fehler(self.t("ps5pkg.err_no_target"))
            return
        # Den Bau eines Pakets aus einem Abbild oder Spielordner macht Dump Forge, seit 17.11.2026 als einziger Paketersteller
        # (LibProsperoPkg und ProsperoPkgTool bauen nicht mehr): Es braucht weder ffpfsc-pkg-tool noch die .NET-Laufzeit.
        # Ein ``.pkg`` schreibt Dump Forge im Strom in ein Abbild (Nutzerwunsch 17.11.2026, kein Zwischenordner): auch dafuer
        # braucht es weder ffpfsc-pkg-tool noch die .NET-Laufzeit.
        direkt = aktion == AKTION_UMWANDELN and not info.ist_quelle and self._abbild_direkt_moeglich(info)
        forge_weg = direkt or (info.ist_quelle and aktion == AKTION_UMWANDELN and self.format_schluessel == FORMAT_PAKET)
        if forge_weg:
            if not self._werkzeug_forge():
                self._fehler(self.t("ps5pkg.err_no_tool_forge"))
                return
        else:
            werkzeug = self._werkzeug()
            if not werkzeug:
                self._fehler(self.t("ps5pkg.err_no_tool"))
                return
            if not wz.dotnet_ordner(werkzeug):
                self._fehler(ftp.fehler_text(wz.dotnet_fehler(), self.t))
                return
        if aktion == AKTION_PRUEFEN:
            self._job_starten("pruefen", self._lauf_pruefen, info, "")
            return
        # Neben der Quelle liegt Forges Protokoll einer unterbrochenen Aenderung: Auch "Extrahieren", "Konsole" und das Umwandeln ueber
        # den Arbeitsordner fragen jetzt (Nachtrag 28.12.2026). Bis dahin fragten nur die Wege ueber Dump Forge
        # (``_forge_bauen_starten``) - mit der Begruendung, ein Paket koenne nie halb geaendert sein; Forge legt sein Protokoll aber
        # auch neben ein Paket (``forge._JOURNAL_FUER``). "Pruefen" sieht nur an und fragt nicht.
        if not forge_weg and forge.aendern_unterbrochen(info.pfad):
            self._wiederherstellen_dann_starten(info)
            return
        if aktion == AKTION_KONSOLE:
            self._konsole_starten(info)
            return
        self._merken(EINST_ZIEL, ziel)
        if aktion == AKTION_EXTRAHIEREN:
            ordner = os.path.join(ziel, anzeigename(info))
            leeren: dict = {}
            if os.path.exists(ordner) and os.listdir(ordner):
                if not self.ueberschreiben_var.get():
                    messagebox.showinfo(self.t("ps5pkg.window_title"), self.t("ps5pkg.err_exists", pfad=ordner),
                                        parent=self.win)
                    return
                # Liegt das Paket (oder der Spielordner) in dem Ordner, der geleert wuerde, ginge die Quelle mit - oft die einzige Kopie, und
                # das Entpacken scheiterte danach. Das Hauptprogramm weist denselben Fall mit ``dialog.msg.ziel_enthaelt_quelle`` ab
                # (Gesamtpruefung 03.12.2026, D-2). Auch umgekehrt: Liegt der Ordner in einer Quelle, die ein Ordner ist.
                if pfadvergleich.liegt_in(info.pfad, ordner) or pfadvergleich.liegt_in(ordner, info.pfad):
                    messagebox.showerror(self.t("ps5pkg.window_title"),
                                         self.t("dialog.msg.ziel_enthaelt_quelle", ziel=ordner, quelle=info.pfad),
                                         parent=self.win)
                    return
                # Der alte Ordner wird erst geleert, wenn der Lauf feststeht (``_job_starten``): Die Frage "Quelle nach Erfolg loeschen?"
                # kann noch mit "Abbrechen" enden - dann muss er unberuehrt bleiben (Pruefung 18.11.2026).
                leeren = {"vorher_leeren": ordner}
            self._job_starten("extrahieren", self._lauf_extrahieren, info, ordner, **leeren)
            return
        if info.ist_quelle and self.format_schluessel == FORMAT_PAKET:
            self._forge_bauen_starten(info, ziel)
            return
        # Umwandeln: ein Paket wird erst entpackt (Arbeitsordner), ein Spielordner geht gleich an Aufgabe 1
        if getattr(self.g, "is_running", False):
            messagebox.showinfo(self.t("ps5pkg.window_title"), self.t("ps5pkg.err_main_busy"), parent=self.win)
            return
        if getattr(self.g, "_archiv_laeuft", False):       # Aufgabe 1 wiese die Uebergabe ab, solange dort ein Archiv entpackt wird
            messagebox.showinfo(self.t("ps5pkg.window_title"), self.t("quelle.archiv_noch_aktiv"), parent=self.win)
            return
        if info.ist_ordner:
            self._protokoll(self.t("ps5pkg.log_start_uebergabe", name=os.path.basename(info.pfad)))
            self.auftrag_var.set(self.t("ps5pkg.job_handoff"))
            self._anzeige_setzen(0, 0)
            self._uebergabe = self._uebergabe_neu("", info, info.pfad)
            if not self._uebergeben(info.pfad):
                self._uebergabe_nicht_begonnen()
            self._knoepfe_pruefen()
            return
        # Ein Paket schreibt Dump Forge im Strom in das Abbild: ohne Entpacken, ohne Arbeitsordner.
        if direkt:
            self._forge_bauen_starten(info, ziel, abbild=self.format_schluessel)
            return
        arbeit = self._arbeitsordner()
        if not self._platz_reicht(arbeit, int(info.groesse * ENTPACKT_FAKTOR)):
            return
        temp_instanzen.anmelden(arbeit)         # ein zweites Programmfenster laesst den Ordner beim Aufraeumen stehen
        # Der Ordner heisst wie das Ergebnis nach {name} (Spieltitel ohne Kennung): Aufgabe 1 nennt das Abbild nach ihm.
        staging = os.path.join(plattform.temp_ordner_anlegen("ps5conv_ps5pkg_", arbeit), quellname(info))
        self._staging.append(os.path.dirname(staging))
        self._job_starten("umwandeln", self._lauf_extrahieren, info, staging)

    def _konsole_starten(self, info: "wz.PaketInfo") -> None:
        """Prueft Adresse und Ordner und startet das Entpacken auf die PS5 (der Arbeitsfaden fragt und sendet)."""
        adresse = self.adresse_var.get().strip()
        fern = "/" + self.fern_var.get().strip().strip("/")
        if not adresse:
            self._fehler(self.t("ps5pkg.err_no_address"))
            return
        if fern == "/":                         # die Wurzel der Konsole ist kein Ziel fuer ein Spiel
            self._fehler(self.t("ps5pkg.err_no_remote"))
            return
        self._merken(EINST_FERN, fern)
        self.fern_var.set(fern)
        self._konsole_ziel = (adresse, fern)
        self._job_starten("konsole", self._lauf_konsole, info, fern)

    def _platz_fuer_entpacken(self, ziel: str, gesamt: int) -> str:
        """Arbeitsfaden: reicht der Platz fuer das entpackte Spiel (``gesamt`` Bytes, aus dem Paketinhalt)? "" = ja.

        Die Schaetzung vor dem Start (Paketgroesse x ENTPACKT_FAKTOR) kennt die Kompression nicht: Fuer LEGO Batman
        nannte sie 54 GB, entpackt waren es 110 GB (14.10.2026). Hier steht die echte Zahl fest.
        """
        ordner = ziel
        while ordner and not os.path.isdir(ordner):
            ordner = os.path.dirname(ordner)
        try:
            frei = int(shutil.disk_usage(ordner or ziel).free)
        except OSError:
            return ""
        noetig = int(gesamt) + (1 << 30)
        if frei >= noetig:
            return ""
        return self.t("ps5pkg.err_space_unpacked", ordner=ordner, frei=self._fmt(frei), noetig=self._fmt(noetig))

    def _platz_reicht(self, ordner: str, noetig: int, nachfragen: bool = False) -> bool:
        """Genug freier Platz in ``ordner``? Knapp: Rueckfrage (``nachfragen``); weniger als gebraucht: Absage."""
        try:
            frei = int(shutil.disk_usage(ordner).free)
        except OSError:
            return True                   # nicht messbar - dann nicht im Weg stehen
        if frei >= noetig:
            return True
        self._protokoll(self.t("ps5pkg.err_space", ordner=ordner, frei=self._fmt(frei), noetig=self._fmt(noetig)))
        if nachfragen and frei >= noetig // 2:
            return bool(messagebox.askyesno(self.t("ps5pkg.window_title"), self.t(
                "ps5pkg.ask_space", ordner=ordner, frei=self._fmt(frei), noetig=self._fmt(noetig)), parent=self.win))
        messagebox.showerror(self.t("ps5pkg.window_title"), self.t(
            "ps5pkg.err_space", ordner=ordner, frei=self._fmt(frei), noetig=self._fmt(noetig)), parent=self.win)
        return False

    def _forge_bauen_starten(self, info: "wz.PaketInfo", ziel: str, abbild: str = "") -> None:
        """Baut das Paket mit Dump Forge: Name und Platz pruefen, Arbeitsordner im Zielordner anlegen, los.

        Dump Forge prueft die Quelle selbst (Vorabbefunde, Kennungen, Signaturen) und das Ergebnis danach (Struktur und
        Inhalt) - das Programm legt keine Pruefung davor (anders als bei LibProsperoPkg, wo ``param.json`` vorher
        repariert wird) und keine danach.
        """
        if not self._werkzeug_forge():
            self._fehler(self.t("ps5pkg.err_no_tool_forge"))
            return
        self._beim_start = []                   # Zeilen eines frueher abgebrochenen Starts gelten nicht mehr
        # Neben der Quelle liegt Forges Protokoll einer unterbrochenen Aenderung (``<Abbild>.forge-undo``): So lehnt Forge sie ab, und
        # bis zum 28.12.2026 verwies die Meldung dazu nur auf Dump Forge selbst. Jetzt fragt das Fenster und laesst Forge wiederherstellen -
        # als eigenen Auftrag vor allem anderen: Was das Fenster ueber die Quelle weiss (Name, Groesse, was ihr fehlt), stammt vom halb
        # geaenderten Abbild (gemessen 28.12.2026: ``inspect`` nennt dort Dateien, die es nach dem Wiederherstellen nicht mehr gibt). Der
        # Auftrag liest die Quelle danach neu und ruft diesen Bau noch einmal (``_job_beendet``) - mit allen Rueckfragen am neuen Stand.
        if forge.aendern_unterbrochen(info.pfad):
            if self._wiederherstellen_fragen(info):
                arbeit = self._arbeitsordner()
                self._job_starten("wiederherstellen", lambda i, _ziel, _art: self._lauf_wiederherstellen(i, abbild, arbeit), info, ziel)
            return
        # Ein gepacktes Spiel (LZ4 oder zstd) laeuft als FPKG nur entpackt (mit Kraken Mount): Dump Forge entpackt die Packs, waehrend
        # es das Paket schreibt - wie in seinem Reiter "Pack", Aktion "Unpack", Ziel .pkg (Nutzerwunsch 18.11.2026).
        entpacken = "" if abbild else self._gepackt_verfahren(info)
        # ``abbild``: das Formatkuerzel (``ffpkg`` usw.), wenn Forge ein Paket direkt in ein Abbild wandelt - im Strom, ohne
        # Entpacken (Nutzerwunsch 17.11.2026: kein Zwischenordner in Aufgabe 7). Leer: das Paket wird gebaut.
        name = self._forge_abbild_name(info, abbild) if abbild else self._forge_dateiname(info)
        datei = os.path.join(ziel, name)
        # Eine Datei gleichen Namens im Ziel wird nur mit dem Haken ersetzt, und erst, wenn die neue fertig und geprueft ist.
        if os.path.exists(datei) and not self.ueberschreiben_var.get():
            messagebox.showinfo(self.t("ps5pkg.window_title"),
                                self.t("ps5pkg.err_exists_abbild" if abbild else "ps5pkg.err_exists_pkg", pfad=datei),
                                parent=self.win)
            return
        # Das Paket wird aus den entpackten Dateien gebaut: so gross wie aus dem ungepackten Spiel (gemessen: gleich), und das ist
        # mehr als die gepackte Quelle gross ist.
        faktor = ENTPACKT_FAKTOR if abbild else FORGE_PLATZ_FAKTOR_ENTPACKT if entpacken else FORGE_PLATZ_FAKTOR
        if not self._platz_reicht(ziel, int(info.groesse * faktor), nachfragen=True):
            return
        if not abbild and not self._emulatoren_fragen(info):
            return
        # Auch ein gepacktes Spiel (``entpacken``): Seit Forge 0.6.0 laesst es die Laufzeit dort ebenso weg (gemessen 27.11.2026 an
        # einem zstd- und einem LZ4-gepackten Spiel: "leaving out fakelib/libSceAmpr.sprx") - also dieselbe Rueckfrage. Bis 0.5.7 setzte
        # Forge beim Entpacken seine eigene ein; dazu fragt das Fenster weiter nicht (:meth:`_laufzeit_fragen`, ``gepackt``).
        if not abbild and not self._laufzeit_fragen(info, gepackt=bool(entpacken)):
            return
        sony_metadaten = False if abbild else self._sony_metadaten_fragen(info)
        if entpacken:
            self._protokoll_beim_start(self.t("ps5pkg.packs_entpacken_log", verfahren="LZ4" if entpacken == "lz4" else "zstd"))
        # Der Bau entsteht im Zielordner (gleiches Laufwerk: das Umbenennen am Ende kostet nichts), unter einem
        # Arbeitsordner, den das Fenster bei Abbruch oder Fehler wieder entfernt. Nicht mit tempfile.mkdtemp: Das fertige Paket
        # nahm dessen Rechteliste ins Ziel mit, und der angemeldete Nutzer kam nicht hinein (Gesamtpruefung 28.11.2026).
        try:
            temp = plattform.temp_ordner_anlegen("ps5conv_forge_", ziel)
        except OSError:
            temp = plattform.temp_ordner_anlegen("ps5conv_forge_", self._arbeitsordner())
            temp_instanzen.anmelden(os.path.dirname(temp))
        self._staging.append(temp)
        self._bau = {"temp": temp, "forge": True, "format": abbild or "pkg", "name": name,
                     "entpacken": entpacken, "ersetzen": bool(self.ueberschreiben_var.get()),
                     "sony_metadaten": sony_metadaten}
        self._job_starten("abbild" if abbild else "bauen", self._lauf_bauen, info, ziel)

    def _wiederherstellen_dann_starten(self, info: "wz.PaketInfo") -> None:
        """Hauptfaden: fragen, Dump Forge wiederherstellen lassen, die Quelle neu lesen - danach beginnt STARTEN von vorn.

        Fuer die Wege, die nicht ueber Dump Forge gehen ("Extrahieren", "Konsole", Umwandeln ueber den Arbeitsordner): derselbe Auftrag
        "wiederherstellen" wie vor dem Bau, nur dass danach nicht der Bau gerufen wird, sondern :meth:`_starten` - mit allen Pruefungen
        und Rueckfragen am wiederhergestellten Stand. Wiederherstellen kann nur Dump Forge: Fehlt seine Befehlszeile, steht das als
        Grund da, und die Quelle wird in diesem Zustand nicht verwendet.
        """
        if not self._werkzeug_forge():
            name = os.path.basename(os.path.normpath(info.pfad))
            self._fehler(self.t("ps5pkg.forge_unterbrochen_ohne_forge", name=name, journal=name + forge.JOURNAL_ENDUNG))
            return
        self._beim_start = []                   # Zeilen eines frueher abgebrochenen Starts gelten nicht mehr
        if self._wiederherstellen_fragen(info):
            arbeit = self._arbeitsordner()
            # Was STARTEN jetzt ausfuehren wuerde: Nur dafuer gilt das Ja - ``_job_beendet`` beginnt danach nichts anderes von selbst.
            wahl = self._start_wahl()
            self._job_starten("wiederherstellen",
                              lambda i, _ziel, _art: self._lauf_wiederherstellen(i, "", arbeit, danach="starten", wahl=wahl),
                              info, "")

    def _start_wahl(self) -> tuple:
        """Was STARTEN gerade ausfuehren wuerde: Aktion, Ziel und Zielformat - fuer den Vergleich nach dem Wiederherstellen."""
        return (self.aktion_var.get(), self.ziel_var.get().strip(), self.format_schluessel)

    def _wiederherstellen_fragen(self, info: "wz.PaketInfo") -> bool:
        """Vor dem Bau: Ein frueheres Aendern der Quelle mit Dump Forge wurde unterbrochen - soll Forge sie wiederherstellen?

        Neben der Quelle liegt dann ``<Name>.forge-undo`` (:func:`forge.aendern_unterbrochen`), und Forge wandelt sie nicht um, bis
        das Protokoll abgeschlossen ist. Wiederherstellen aendert die Quelle (macht das halbe Aendern rueckgaengig) - deshalb nur nach
        Ja. Die Arbeit macht ein eigener Auftrag vor dem Bau (:meth:`_lauf_wiederherstellen`), mit zwei Zeilen im Protokoll.

        Vor der Frage (Nachtrag 28.12.2026): Arbeitet gerade ein anderes Programm an der Datei - Dump Forge in einem anderen Fenster,
        dessen Aendern noch laeuft -, wird nicht gefragt und nichts angefasst (:func:`forge.gebrauch_fehler`). Bis dahin stand das nur
        als Warnung in der Frage; ein Wiederherstellen neben einem laufenden Aendern zerstoerte das Abbild.

        Returns:
            ``True`` bei Ja. Bei Nein startet nichts, und das Protokoll sagt, warum.
        """
        name = os.path.basename(os.path.normpath(info.pfad))
        belegt = forge.gebrauch_fehler(info.pfad)
        if belegt:
            self._fehler(forge.fehler_verstaendlich(belegt, self.t))
            return False
        if messagebox.askyesno(self.t("ps5pkg.forge_unterbrochen_titel"),
                               self.t("ps5pkg.forge_unterbrochen_frage", name=name, journal=name + forge.JOURNAL_ENDUNG),
                               parent=self.win):
            return True
        self._protokoll(self.t("ps5pkg.forge_unterbrochen_log_nein", name=name))
        return False

    def _lauf_wiederherstellen(self, info: "wz.PaketInfo", abbild: str, arbeit: str, danach: str = "",
                               wahl: "tuple | None" = None) -> None:
        """Arbeitsfaden: Dump Forge macht das unterbrochene Aendern der Quelle rueckgaengig, danach wird sie neu gelesen.

        Beide Schritte stehen im Protokoll - an der Quelle aendert sich nichts still. Das Ende traegt die neu gelesene Quelle (``neu``)
        und das Ziel des Baus, um den es ging (``abbild``: leer = Paket); ``_job_beendet`` uebernimmt sie und ruft den Bau noch einmal.
        ABBRECHEN beendet Forge; das Protokoll neben der Quelle bleibt dann meist liegen, und der naechste Start fragt wieder. War
        Forge schon fertig (das Protokoll ist weg), traegt das Ende ``neu_lesen``: Die Quelle wird neu gelesen, gebaut wird nicht.
        ``danach="starten"``: Es ging nicht um einen Bau mit Dump Forge - ``_job_beendet`` ruft dann :meth:`_starten` von vorn
        (:meth:`_wiederherstellen_dann_starten`), aber nur, wenn dann noch gewaehlt ist, was beim Ja gewaehlt war (``wahl``,
        :meth:`_start_wahl`).
        """
        try:
            exe = self._werkzeug_forge()
            extra = self._popen_extra()
            forge.wiederherstellen(exe, info.pfad, abbruch=lambda: self._abbruch, popen_extra=extra)
            self._melden(self.t("ps5pkg.forge_wiederhergestellt_log", name=os.path.basename(os.path.normpath(info.pfad))))
            # Neu lesen wie ``_lesen_starten``: ein Abbild mit Dump Forge, ein Paket mit ffpfsc-pkg-tool. Bis zum Gegenlesen am
            # 28.12.2026 las hier immer Dump Forge - ein Paket (Weg Paket -> Abbild) stand danach als Abbild in der Liste.
            if forge.abbild_art(info.pfad):
                neu = forge.lesen(exe, info.pfad, arbeit, abbruch=lambda: self._abbruch, popen_extra=extra)
            else:
                neu = wz.lesen(self._werkzeug(), info.pfad, arbeit, passcode=self._passcode(), popen_extra=extra)
            ende = {"ok": True, "neu": neu, "abbild": abbild}
            if danach:
                ende["danach"] = danach
            if wahl is not None:
                ende["wahl"] = wahl
        except wz.Fehler as exc:
            ende = self._ende_bei_fehler(exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Abbild wiederherstellen")
            ende = {"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}
        if "neu" not in ende and not forge.aendern_unterbrochen(info.pfad):
            # Das Protokoll ist weg: Die Quelle ist wiederhergestellt, auch wenn der Auftrag danach abgebrochen wurde oder das
            # Neu-Lesen scheiterte. Was das Fenster ueber sie weiss, gilt nicht mehr - ``_job_beendet`` laesst sie neu lesen.
            ende["neu_lesen"] = True
        with self._sperre:
            # Ist das Fenster schon zu, uebernimmt niemand mehr die neu gelesene Quelle - auch nicht ihren Cover-Ordner
            # (``ps5conv_pkgcover_*``, wie in ``_lesen_starten``).
            neu = ende.get("neu")
            verwaist = [neu.arbeit] if neu is not None and getattr(neu, "arbeit", "") and self._schliesst else []
            self._z["fertig"] = ende
        self._cover_ordner_entfernen(verwaist)

    def _forge_abbild_name(self, info: "wz.PaketInfo", abbild: str) -> str:
        """Der Name des Abbilds, das Dump Forge aus diesem Paket schreibt: wie bei den Aufgaben 1 bis 6 (``{name}`` = Spieltitel ohne
        Title-ID, oder die Vorlage), auf Forges Grenze gekuerzt."""
        endung = next((e for s, _n, e in FORMATE if s == abbild), "." + abbild)
        name = (self._ergebnis_stamm(info, abbild) + endung)
        grenze = forge.STAMM_GRENZE_FFPFSC if abbild == "ffpfsc" else forge.STAMM_GRENZE
        return forge.stamm_kuerzen(name, grenze)

    def _quellfakten(self, info: "wz.PaketInfo") -> "forge.QuellFakten | None":
        """Forges Fakten zur Quelle (DLC, PlayGo, AMPR): bei einem Abbild aus dem Lesen, bei einem Spielordner jetzt.

        Einen Spielordner liest ``ffpfsc-pkg-tool`` - Dump Forge sieht ihn erst hier (``inspect``, bei kleinen Spielen unter
        einer Sekunde; die Listen der Bibliothek bleiben so schnell). Bei einem sehr grossen Spielordner dauert es: gemessen
        18.11.2026 an Ghost of Yotei (84.218 Dateien) rund 230 s - darum steht die Pruefmeldung schon, wenn auf den Faden der
        Karte gewartet wird, nicht erst vor dem eigenen Lesen. Das Ergebnis bleibt an der Quelle haengen, solange der Spielordner
        so aussieht wie beim Lesen (``forge.ordner_stempel``): Wer ``playgo-chunk.dat`` nachlegte, wurde sonst bis zur naechsten
        Wahl der Quelle weiter nach Sonys Tabelle gefragt (16.12.2026).
        """
        faden = getattr(self, "_bericht_faden", None)
        if info.fakten is None and faden is not None and faden[0] is info and faden[1].is_alive():
            self._status_emu_pruefen()
            faden[1].join(60)                    # die Pruefung der Karte laeuft schon fuer diese Quelle: nicht noch einmal lesen
        stempel = forge.ordner_stempel(info.pfad) if info.ist_ordner else ()
        if info.fakten is not None and (not info.fakten_stempel or info.fakten_stempel == stempel):
            return info.fakten
        exe = self._werkzeug_forge()
        if not exe or not (info.ist_ordner or forge.ist_paket(info.pfad)):
            return None
        self._status_emu_pruefen()
        info.fakten = self._fakten_lesen(exe, info, self._popen_extra())
        info.fakten_stempel = stempel
        return info.fakten

    def _fakten_lesen(self, exe: str, info: "wz.PaketInfo", popen_extra: dict) -> "forge.QuellFakten | None":
        """Forges Fakten zu ``info``: Ein Paket liest das Hauptfenster nur einmal je Datei - Seitenleiste, ``[Pruefung]``-Zeilen und diese
        Seite teilen sich die Antwort (``_quellfakten_der_quelle``).

        Bis 22.12.2026 las diese Seite jedes Paket ein zweites Mal (Forenmeldung, gemessen an LEGO Batman, 34 GB: zweimal ``inspect`` und
        zweimal das SDK der ``eboot.bin``). Einen Spielordner merkt das Hauptfenster nicht: Er kann sich unter den Haenden aendern.
        """
        gemeinsam = None if info.ist_ordner else getattr(self.g, "_quellfakten_der_quelle", None)
        if callable(gemeinsam):
            try:
                fakten = gemeinsam(info.pfad)
            except Exception as exc:  # noqa: BLE001 - dann liest die Seite selbst
                logger.debug("Gemeinsame Fakten zu %s nicht lesbar: %s", info.pfad, exc)
                fakten = None
            if isinstance(fakten, forge.QuellFakten):
                return fakten
        return forge.quellfakten_lesen(exe, info.pfad, popen_extra=popen_extra)

    def _status_emu_pruefen(self) -> None:
        """Zeigt "Pruefe, was der Quelle fehlt ..." und zeichnet sofort - danach kann ein langes Lesen den Hauptfaden belegen."""
        self._status(self.t("ps5pkg.emu_pruefen"))
        try:
            self.win.update_idletasks()
        except tk.TclError:
            pass

    def _gepackt_verfahren(self, info: "wz.PaketInfo") -> str:
        """``"lz4"`` oder ``"zstd"``, wenn das Spiel Asset-Packs traegt, sonst ``""`` - das Verfahren, das Dump Forge beim Bauen
        des FPKG entpacken muss (``forge_cli.convert_argumente(entpacken=...)``).

        Ein gepacktes Spiel laeuft als FPKG nur entpackt (mit Kraken Mount, Nutzerwunsch 17.11.2026); Dump Forge entpackt die Packs
        waehrend des Bauens (Nutzerwunsch 18.11.2026: "schau es dir bei Dump Forge ab"). Als Abbild (``.ffpkg``, ``.ffpfsc`` ...) laeuft
        ein gepacktes Spiel, dort liest AMPR EMU die Packs - das gilt nur fuers Paket.

        Zuerst Forges ``inspect`` (liest auch ein Abbild, ohne es zu entpacken); bei einem Spielordner zaehlt zusaetzlich der
        Pack-Index an der Wurzel - auch einer, den Forge nicht lesen kann (beschaedigt, fremde Fassung): Dann meldet Forge beim
        Entpacken selbst, was nicht stimmt, statt dass ein Paket mit unlesbaren Packs entsteht."""
        fakten = self._quellfakten(info)
        gepackt = fakten.gepackt if fakten is not None else ""
        if not gepackt and info.ist_ordner:
            gepackt = forge.gepackt_im_ordner(info.pfad)
        return gepackt if gepackt in forge.ENTPACK_VERFAHREN else ""

    def _emulatoren_fragen(self, info: "wz.PaketInfo") -> bool:
        """Vor dem Bau: sucht im Spiel nach AMPR EMU, Asset-Packs, PlayGo, DLC und BACKPORT und fragt, wenn etwas fehlt.

        Nutzerwunsch 17.11.2026: Die Seite soll wie die Aufgaben 1 bis 6 selbst nachsehen und fragen. Die Antwort von Dump
        Forge (``inspect``) steht als Bericht im Protokoll - auch wenn nichts fehlt. Fehlt etwas, das das Spiel braucht,
        fragt das Fenster: Dump Forge uebernimmt die Programmdateien und ``fakelib`` der Quelle unveraendert ins Paket
        (gemessen am Abbild mit AMPR EMU, PlayGo und Backport: das Paket traegt alle drei), ein Paket nimmt also nichts auf.
        Bei einem Spielordner bietet die Frage den Weg an, der es kann: ein Abbild (``.ffpkg``) mit den Kaestchen der
        Aufgabe 1 (:meth:`_als_abbild_mit_einbau`). Bei einem Abbild bleibt nur "trotzdem bauen" - in ein fertiges Abbild laesst
        sich nichts einlegen. AMPR EMU legt Dump Forge fuer ein Spiel, das ``libSceAmpr`` laedt, selbst dazu (Hinweis, keine
        Frage).

        Returns:
            ``False``, wenn nicht gebaut wird (abgebrochen, oder als Abbild neu gestartet).
        """
        fakten, fehlt, liste = self._quelle_pruefen(info, paket=True)
        if not fehlt:
            return True
        if self._abbild_mit_einbau_moeglich(info):
            gewaehlt = self.g._auswahl_dialog(
                self.t("ps5pkg.emu_titel"), self.t("ps5pkg.emu_frage_wahl", liste=liste),
                [self.t("ps5pkg.emu_wahl_abbild"), self.t("ps5pkg.emu_wahl_paket")], parent=self.win)
            if not gewaehlt:
                self._status(self.t("ps5pkg.emu_abgebrochen"))
                return False
            if gewaehlt == self.t("ps5pkg.emu_wahl_abbild"):
                self._als_abbild_mit_einbau(info, fakten, fehlt)
                return False
        elif not messagebox.askyesno(self.t("ps5pkg.emu_titel"), self.t("ps5pkg.emu_frage", liste=liste),
                                     parent=self.win):
            self._status(self.t("ps5pkg.emu_abgebrochen"))
            return False
        # Erst wenn der Lauf feststeht (Schlusspruefung 15.12.2026: nach "Nein" bei einer spaeteren Rueckfrage stand die Zeile sonst da).
        self._protokoll_beim_start(self.t("ps5pkg.emu_log"))
        return True

    def _laufzeit_fragen(self, info: "wz.PaketInfo", gepackt: bool = False) -> bool:
        """Vor dem Bau eines Pakets: Dump Forge ersetzt die AMPR-Laufzeit des Spiels durch seine eigene - sagt es und nennt den Weg, falls sie bleiben soll.

        Nutzerwunsch 21.11.2026: Das Programm richtet sich nach Dump Forge; will ein Anwender etwas anderes, als Forge vorgibt (hier: die
        Laufzeit des Spiels, auch ampr-emu-ng, im Paket behalten), erscheint eine Meldung, die genau sagt, wie es geht. Gemessen mit Forge 0.5.6:
        NG 0.5.0 und AMPR EMU 0.3.6.6 werden im ``.pkg`` zu ampr_emu 0.4.2.1, ohne Schalter (:attr:`forge_cli.QuellFakten.laufzeit_ersetzt`).
        Den Weg, auf dem die Laufzeit bleibt, gibt es hier: ein Abbild aus den Aufgaben 1 bis 6, das ShadowMount+ startet.

        Seit Forge 0.6.0 (gemessen 26.11.2026) ersetzt Forge die Laufzeit im ``.pkg`` nicht mehr, es laesst sie weg ("a .pkg carries no AMPR
        runtime, the console's loader provides it", :attr:`forge_cli.QuellFakten.laufzeit_entfaellt`): gleiche Rueckfrage, eigener Text.

        Returns:
            ``False``, wenn nicht gebaut wird (der Anwender sagt Nein).
        """
        fakten = self._quellfakten(info)
        if fakten is not None and fakten.laufzeit_entfaellt:
            if not messagebox.askyesno(self.t("ps5pkg.laufzeit_weg_titel"),
                                       self.t("ps5pkg.laufzeit_weg_frage", alt=qb.laufzeit_name(fakten)), parent=self.win):
                self._status(self.t("ps5pkg.laufzeit_weg_abbruch"))
                return False
            self._protokoll_beim_start(self.t("ps5pkg.laufzeit_weg_log"))
            return True
        # Gepackt und Forge bis 0.5.7: Es setzt beim Entpacken seine Laufzeit ein - keine Frage (das Protokoll nennt das Entpacken).
        if gepackt or fakten is None or not fakten.laufzeit_ersetzt:
            return True
        if not messagebox.askyesno(self.t("ps5pkg.laufzeit_titel"),
                                   self.t("ps5pkg.laufzeit_frage", alt=qb.laufzeit_name(fakten), neu=qb.laufzeit_neu_name(fakten)),
                                   parent=self.win):
            self._status(self.t("ps5pkg.laufzeit_abbruch"))
            return False
        self._protokoll_beim_start(self.t("ps5pkg.laufzeit_log"))
        return True

    def _sony_metadaten_fragen(self, info: "wz.PaketInfo") -> bool:
        """Vor dem Bau eines Pakets: Bringt das Spiel keine PlayGo-Tabelle mit, fragt das Fenster, ob Dump Forge Sonys holen soll.

        Forum 14.12.2026 (Resident Evil Village, Alan Wake: das ``.pkg`` wartet an der Konsole auf einen "Download", der Ordner laeuft),
        Nutzerwunsch "Weg 1 einbauen": Ohne Tabelle bekommt das Paket nur einen Chunk (gemessen mit Forge 0.6.4). ``--restore-metadata``
        holt die ``sce_sys``-Dateien derselben Fassung von Sonys Update-Server, darunter ``playgo-chunk.dat``, und Forge nimmt deren
        Chunk-Zahl (:data:`forge.METADATEN_GEHOLT`). Ein Download - deshalb nur nach Ja und mit Nein vorbelegt (Daten gehen an einen
        fremden Dienst, Pruefung 15.12.2026); Nein baut wie bisher.

        Returns:
            ``True``, wenn Forge die Metadaten holen soll.
        """
        fakten = self._quellfakten(info)
        # Mit dem PlayGo-Stub im Spiel sagt der Quellbericht "[OK] PlayGo" - dann keine Frage (Gesamtpruefung 15.12.2026).
        if fakten is None or not fakten.paket_ein_chunk or "playgo" in getattr(fakten, "emulatoren", ()):
            return False
        ja = bool(messagebox.askyesno(self.t("ps5pkg.sony_metadaten_titel"),
                                      self.t("ps5pkg.sony_metadaten_frage", name=info.titel or info.title_id or
                                             os.path.basename(os.path.normpath(info.pfad))),
                                      default=messagebox.NO, parent=self.win))
        self._protokoll_beim_start(self.t("ps5pkg.sony_metadaten_log_ja" if ja else "ps5pkg.sony_metadaten_log_nein"))
        return ja

    def _protokoll_beim_start(self, zeile: str) -> None:
        """Merkt eine Zeile aus einer Rueckfrage vor dem Bau vor: :meth:`_job_starten` schreibt sie erst, wenn der Lauf feststeht."""
        self._beim_start.append(zeile)

    def _quelle_pruefen(self, info: "wz.PaketInfo", paket: bool,
                        forge_wandelt: bool = False) -> "tuple[forge.QuellFakten | None, list[str], str]":
        """Sucht in der Quelle nach AMPR EMU, Packs, PlayGo, DLC und BACKPORT, schreibt den Bericht und liefert, was fehlt.

        ``forge_wandelt``: Dump Forge schreibt das Abbild direkt aus dem Paket (:meth:`_abbild_direkt_moeglich`) - der Bericht sagt dann
        auch, dass es dabei die Laufzeit des Spiels ersetzt (``quellbericht.zeilen``).

        Returns:
            ``(Fakten, Schluessel dessen, was fehlt, die Punkte dazu als Text fuer die Frage)``; ohne Fakten (Quelle nicht
            pruefbar) steht eine Zeile im Protokoll und es fehlt nichts.
        """
        fakten = self._quellfakten(info)
        if fakten is None:
            self._protokoll(self.t("bericht.nicht_pruefbar"))
            return None, [], ""
        # BACKPORT zuerst: Kennt das Programm die Firmware der Konsole nicht, fragt es hier einmal (``_backport_plan``).
        backport = self._backport_zeile(fakten)
        konsole = self.g._konsole_fw_bekannt() or ""
        zeilen = qb.zeilen(fakten, self.t, konsole, forge_ergaenzt_ampr=paket, forge_wandelt=forge_wandelt, paket=paket)
        for text in qb.protokoll(zeilen, self.t):
            self._protokoll(text)
        self._protokoll(self.t("bericht.einbau_paket" if paket else "bericht.einbau_nichts"))
        fehlt = [s for s in qb.fehlendes(zeilen) if s != "backport" or backport]
        punkte = {"ampr": lambda: self.t("ps5pkg.emu_zeile_ampr"),
                  "dlc": lambda: self.t("ps5pkg.emu_zeile_dlc", merkmal=fakten.dlc_merkmal or "-"),
                  "playgo": lambda: self.t("ps5pkg.emu_zeile_playgo", merkmal=fakten.playgo_merkmal),
                  "backport": lambda: backport}
        return fakten, fehlt, "\n".join(punkte[s]() for s in fehlt)

    def _abbild_mit_einbau_moeglich(self, info: "wz.PaketInfo") -> bool:
        """Kann dieselbe Quelle als Abbild mit den Kaestchen der Aufgabe 1 entstehen? Nur ein Spielordner, und nur, wenn Aufgabe 1 frei ist."""
        return bool(info.ist_ordner and not getattr(self.g, "is_running", False))

    def _als_abbild_mit_einbau(self, info: "wz.PaketInfo", fakten: "forge.QuellFakten", fehlt: "list[str]") -> None:
        """Haekt an, was fehlt (die Kaestchen der Aufgabe 1), stellt das Format auf ``.ffpkg`` und startet noch einmal.

        Das Format wird **nicht gemerkt** (``_merken``): Es gilt fuer diesen Lauf, die Wahl des Anwenders bleibt. Der Lauf geht
        an Aufgabe 1 und stellt dort die uebrigen Rueckfragen (Fassung und Packverfahren von AMPR EMU usw.).
        """
        namen = self._einbau_ankreuzen(fakten, fehlt)
        self.format_schluessel = "ffpkg"
        self._format_anzeigen()
        self._ergebnis_fuellen()
        self._protokoll(self.t("ps5pkg.emu_abbild_log", liste=", ".join(namen) or "-"))
        self.win.after(150, self._starten)

    def _einbau_ankreuzen(self, fakten: "forge.QuellFakten", fehlt: "list[str]") -> "list[str]":
        """Haekt die Kaestchen der Aufgabe 1 fuer das an, was fehlt (dieselben Wege wie die Rueckfragen dort); liefert ihre Namen."""
        g = self.g
        namen: list[str] = []
        for schluessel in fehlt:
            if schluessel == "ampr" and getattr(g, "_ampr_versionsauswahl", None):
                g._ampr_einschalten()
                namen.append("AMPR EMU")
            elif schluessel == "playgo":
                g._playgo_einschalten()
                namen.append("PlayGo")
            elif schluessel == "dlc":
                g._dlc_einschalten()
                namen.append("DLC EMU")
            elif schluessel == "backport":
                plan = g._backport_plan(fakten, erfragen=False)
                if plan is not None:
                    g._backport_einschalten(plan[1])
                    namen.append("BACKPORT")
        self._einbau_abgleichen()
        return namen

    def _backport_zeile(self, fakten: "forge.QuellFakten") -> str:
        """Die Zeile zu BACKPORT, wenn das Spiel eine neuere Firmware verlangt, als die Konsole hat - sonst ``""``.

        Die Firmware der Konsole kennt das Hauptprogramm (gemessen in der Ansicht KONSOLE); kennt es sie nicht und verlangt
        das Spiel etwas, wird sie jetzt einmal erfragt (dieselbe Frage wie vor einem Lauf der Aufgaben 1 bis 6; ``_backport_plan``).
        Ein Paket nimmt BACKPORT nicht auf - Dump Forge baut die Quelle, wie sie ist -, darum steht es nur als Hinweis da.
        """
        plan = self.g._backport_plan(fakten, erfragen=True)
        if plan is None:
            return ""
        return self.t("ps5pkg.emu_zeile_backport", spiel=fakten.verlangt_text_fuer(plan[0]),
                      konsole=self.g._konsole_fw_anzeige(plan[0]))

    # ------------------------------------------------------------------
    # Einbau-Karte, Pruefung der Quelle, Lebenszeichen (Nutzerwunsch 17.11.2026)
    # ------------------------------------------------------------------
    def _einbau_gilt(self) -> bool:
        """Wirkt der Einbau bei dem, was die Seite gerade tut? Nur beim Umwandeln in ein Abbild - ein Paket nimmt ihn nicht auf."""
        return self.aktion_var.get() == AKTION_UMWANDELN and self.format_schluessel != FORMAT_PAKET

    # ------------------------------------------------------------------
    # BAUFORM (Container): nur beim Zielformat .ffpfsc (Nutzerwunsch 17.11.2026: ".ffpfsc ist ein Abbild - gilt das dort nicht auch?")
    # ------------------------------------------------------------------
    def _bauform_reihe_bauen(self, eltern) -> None:
        """BAUFORM (Container) wie bei den Aufgaben 1 bis 6 (``bauform_title``, ``bauform_combo``): Zwilling der Liste dort - dieselbe
        Variable (``bauform_var``), derselbe Befehl (``_on_bauform_changed``), derselbe Tooltip mit dem Vergleich beider Formen.
        Die Reihe steht nur, wenn sie etwas bewirkt (``_BAUFORM_WIRKT_BEI``: der ``.ffpfsc``-Container)."""
        g, c, F, pt = self.g, self.c, self.F, self.pt
        self.bauform_box = None
        self.bauform_reihe = tk.Frame(eltern, bg=c["bg_main"])
        self._bauform_an = False
        self._bauform_tooltip = None
        var, optionen = getattr(g, "bauform_var", None), getattr(g, "_bauform_options", None)
        if var is None or not optionen:
            return
        tk.Label(self.bauform_reihe, text=g._t("bauform.label"), font=(F, pt(9), "bold"), bg=c["bg_main"],
                 fg=c["fg_primary"], anchor="w").pack(side="left", padx=(0, 16))
        self.bauform_box = g._pw.Combobox(self.bauform_reihe, textvariable=var, state="readonly", values=tuple(optionen), font=(F, pt(10)))
        self.bauform_box.bind("<<ComboboxSelected>>", lambda _e: g._on_bauform_changed())
        self.bauform_box.pack(side="left")
        klasse = getattr(sys.modules.get(type(g).__module__), "DelayedTooltip", None)
        if klasse is not None:
            self._bauform_tooltip = klasse(self.bauform_box, g._bauform_erklaerung(), delay_ms=900, wraplength=430)

    def _bauform_sichtbar(self) -> bool:
        """Wirkt die Bauform bei dem, was die Seite tut? Beim Umwandeln in einen ``.ffpfsc`` (wie ``_BAUFORM_WIRKT_BEI`` dort)."""
        return (self.aktion_var.get() == AKTION_UMWANDELN
                and self.format_schluessel in getattr(self.g, "_BAUFORM_WIRKT_BEI", ("ffpfsc",)))

    def _bauform_zeigen(self, an: bool) -> None:
        if self.bauform_box is None:
            return
        if an and self._bauform_tooltip is not None:
            self._bauform_tooltip.text = self.g._bauform_erklaerung()      # der Satz zur gewaehlten Form steht voran
        if an == self._bauform_an:
            return
        self._bauform_an = an
        try:
            self.bauform_reihe.pack(fill="x", pady=(2 if self._knapp else 12, 0)) if an else self.bauform_reihe.pack_forget()
        except tk.TclError as exc:
            logger.debug("BAUFORM nicht schaltbar: %s", exc)

    def _bauform_pfs_gewaehlt(self) -> bool:
        """Ist beim Zielformat ``.ffpfsc`` die Bauform "PFS im Container" gewaehlt? Dann baut Dump Forge nicht im Strom."""
        g = self.g
        if self.format_schluessel not in getattr(g, "_BAUFORM_WIRKT_BEI", ("ffpfsc",)):
            return False
        exfat = getattr(_haupt(g), "BAUFORM_EXFAT", "exfat")
        return str(getattr(g, "bauform", exfat)) != exfat

    def _einbau_abgleichen(self) -> None:
        """Zieht Auswahllisten und Sperren der Einbau-Karte aus dem Hauptfenster nach (im Takt, nur wenn die Seite zu sehen ist)."""
        karte = self.einbau
        if karte is None or not self._rest_sichtbar:
            return
        gilt = self._einbau_gilt()
        wirkt = gilt and self.format_schluessel in getattr(self.g, "_KOMPRESSION_WIRKT_BEI", ("ffpfsc",))
        karte.abgleichen(gilt, wirkt, self.aktion_var.get() == AKTION_UMWANDELN and self.format_schluessel == FORMAT_PAKET)
        karte.format_hinweis_setzen(self._format_hinweis())
        self._bauform_zeigen(self._bauform_sichtbar())

    def _format_hinweis(self) -> str:
        """Der Hinweis unter dem ZIELFORMAT, wie ``_zielformat_hinweis`` im Hauptfenster: das Ziel, bei den PFS-Containern das
        Tempo samt Empfehlung, sonst die Einstufung des Autors von ShadowMount+ - und beim Paket, dass es ohne Einbau gebaut wird und
        ob ein Backport im Spiel mitkommt."""
        t = self.t
        if self.aktion_var.get() != AKTION_UMWANDELN:
            return ""
        if self.format_schluessel == FORMAT_PAKET:
            if self._einstellung(opt.FORGE_BACKPORT_ENTFERNEN, False) is True:
                return "\n".join((t("main.ziel_hint", formats=".pkg"), t("pkgquelle.ziel_hint_ohne_backport")))
            return t("ps5pkg.einbau_nur_abbild")
        if self.format_schluessel in FORMATE_MIT_RUCKELHINWEIS:
            return "\n".join((t("main.ziel_hint", formats="ffpfsc/ffpfs"), t("main.pfs_speed_hint")))
        endung = next((e for s, _n, e in FORMATE if s == self.format_schluessel), "")
        zeilen = [t("main.ziel_hint", formats=endung)]
        einstufung = getattr(self.g, "_SMP_EINSTUFUNG", {}).get(self.format_schluessel)
        if einstufung:
            zeilen.append(t(einstufung))
        return "\n".join(zeilen)

    def haken_nachziehen(self) -> None:
        """Die Seite kommt (wieder) nach vorn: Die Haken PlayGo und DLC EMU gehoeren zum Spiel dieser Seite, nicht zu dem, was eine
        andere Aufgabe zuletzt gesetzt hat (Gegenlese 19.11.2026).

        Ohne gewaehltes Spiel gehen die vom Programm gesetzten Haken zurueck. Mit einem Spiel wird nur der Haken-Teil der Pruefung
        wiederholt - ohne ``[Pruefung]``-Zeilen im Protokoll und ohne neues ``inspect`` von Dump Forge -, es sei denn, die Pruefung der
        Karte liest noch: Sie setzt die Haken selbst, sobald sie fertig ist.
        """
        if self._job is not None or self._uebergabe is not None:
            return                                   # waehrend eines Laufs wird nichts angefasst (``_haken_nach_quelle_setzen``)
        info = self.aktuell
        if info is None:
            self.g._haken_auto_zuruecknehmen()
            return
        if self._pruefung_laeuft(info):
            return
        self._einbauten_gemeldet = None
        self._bericht_aktualisieren(nur_haken=True)

    def _bericht_aktualisieren(self, nur_haken: bool = False) -> None:
        """Wie in den Aufgaben 1 bis 6: Ist eine Quelle gewaehlt, steht im Protokoll, was in dem Spiel schon eingebaut ist
        (BACKPORT, AMPR EMU, Asset-Pack, PlayGo) - und, wenn nichts eingebaut ist, ob das Spiel PlayGo braeuchte.

        Nutzerwunsch 17.11.2026: "es soll automatisch im Spiel nach DLC, PlayGo, LZ4, zstd und AMPR EMU Inhalt gesucht
        werden, wie in Aufgabe 1-6 bereits". Es sind dieselben ``[Pruefung]``-Zeilen (``_quelle_einbauten_zeilen`` des
        Hauptfensters), einmal je Quelle und Stand. Gelesen wird im Hintergrund, das Fenster bleibt bedienbar; eine Antwort, die
        zu einer inzwischen anderen Quelle gehoert, wird verworfen. Danach liest Dump Forge die Fakten fuer die Rueckfragen vor
        dem Lauf vor (``inspect``, meist unter einer Sekunde) - ein Bau, der waehrenddessen startet, wartet darauf
        (``_quellfakten``) und liest nicht ein zweites Mal.

        ``nur_haken``: Die Seite kam wieder nach vorn (``haken_nachziehen``) - es werden nur die Haken nachgezogen, die Zeilen stehen
        schon im Protokoll, und die Fakten sind gelesen oder werden es noch.
        """
        info = self.aktuell
        if info is None:
            return
        try:
            schluessel = (os.path.normcase(os.path.abspath(info.pfad)), int(os.path.getmtime(info.pfad)))
        except OSError:
            return
        if schluessel == self._einbauten_gemeldet and self._bericht_faden is not None and self._bericht_faden[0] is info:
            return                                   # die Liste meldet eine Wahl mehrfach (dasselbe Objekt); ein neu gelesenes wird neu geprueft
        self._einbauten_gemeldet = schluessel
        exe = self._werkzeug_forge()
        popen_extra = self._popen_extra()

        def lauf() -> None:
            zeilen = None
            try:
                zeilen = self.g._quelle_einbauten_zeilen(info.pfad, lambda: self.aktuell is info, self._ist_aktive_aufgabe)
            except Exception as exc:  # noqa: BLE001 - eine Auskunft, kein Hindernis fuer den Lauf
                logger.debug("Einbauten von %s nicht pruefbar: %s", info.pfad, exc)
            # Gemeldet wird im Takt des Fensters (``_takt_arbeiten``), wie alles, was ein Faden meldet: Ein Faden fasst
            # kein Widget an, und ``after`` aus einem Faden braucht die laufende Hauptschleife.
            with self._sperre:
                self._z["bericht"].append((info, None if nur_haken else zeilen))
            if nur_haken:
                return
            if info.fakten is None and exe and (info.ist_ordner or forge.ist_paket(info.pfad)):
                stempel = forge.ordner_stempel(info.pfad) if info.ist_ordner else ()
                fakten = self._fakten_lesen(exe, info, popen_extra)
                if fakten is not None:
                    info.fakten_stempel = stempel            # vor den Fakten: Wer sie sieht, sieht auch ihren Stempel
                    info.fakten = fakten

        faden = threading.Thread(target=lauf, daemon=True, name="ps5pkg-bericht")
        self._bericht_faden = (info, faden)
        self._bericht_start = time.monotonic()
        faden.start()
        # Solange die Pruefung liest, ist STARTEN gesperrt (``_pruefung_laeuft``). ``_pruefung_war`` gleich mit: Endet der Faden vor dem
        # naechsten Takt (die meisten Spiele: unter einer Sekunde), muss der Takt das Ende trotzdem bemerken und STARTEN freigeben.
        self._pruefung_war = True
        self._knoepfe_pruefen()

    @staticmethod
    def _dauer_text(sekunden: float) -> str:
        """``3:07`` oder ``1:02:09`` - so lange laeuft etwas schon."""
        s = max(0, int(sekunden))
        h, rest = divmod(s, 3600)
        m, s = divmod(rest, 60)
        return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)

    def _werkzeug_name(self, art: str, info: "wz.PaketInfo") -> str:
        """Welches Werkzeug den Auftrag ausfuehrt, wie der Anwender es kennt: Dump Forge baut (und stellt ein Abbild nach einem
        unterbrochenen Aendern wieder her), LibProsperoPkg liest, prueft und entpackt."""
        return "Dump Forge" if art in ("bauen", "abbild", "wiederherstellen") else "LibProsperoPkg"

    #: Ab so vielen Sekunden ohne neue Meldung sagt die Seite, dass nichts Neues kam (und dass das bei grossen Dateien normal ist).
    STILLE_AB = 20.0

    def _lebenszeichen_zeigen(self) -> None:
        """Wie lange der Lauf schon geht, mit welchem Werkzeug - und wenn es still wird, seit wann nichts Neues kam.

        Nutzerwunsch 17.11.2026: "man sieht nicht, ob etwas passiert, oder ob das Programm haengt". Der Zaehler laeuft im Takt
        des Fensters, unabhaengig vom Werkzeug; stehen Fortschritt und Dateizeile still, sagt die zweite Zeile es offen.
        """
        job = self._job
        if job is None:
            if self._uebergabe is None:
                self._lebt_setzen(self._pruefung_lebt())
            return
        jetzt = time.monotonic()
        start = job.get("start") or jetzt
        text = self.t("ps5pkg.lebt_zeit", dauer=self._dauer_text(jetzt - start),
                      werkzeug=self._werkzeug_name(job.get("art", ""), job.get("info")) if job.get("info") is not None else "")
        still = jetzt - (job.get("letzte") or jetzt)
        if still >= self.STILLE_AB:
            text += "\n" + self.t("ps5pkg.lebt_still", still=self._dauer_text(still))
        self._lebt_setzen(text)

    #: Erst ab so vielen Sekunden zeigt die Seite, dass die Pruefung der Karte noch liest - die meisten Spiele sind nach weniger als einer Sekunde durch.
    PRUEFUNG_LEBT_AB = 3.0

    def _ist_aktive_aufgabe(self) -> bool:
        """Zeigt das Hauptfenster gerade Aufgabe 7? Nur dann darf die Pruefung die gemeinsamen Haken PlayGo und DLC EMU setzen."""
        try:
            return str(self.g.current_mode.get()) == "pkg_fpkg"
        except (AttributeError, tk.TclError):
            return True

    #: So lange (Sekunden) sperrt eine Pruefung der Karte hoechstens STARTEN: Dump Forges ``inspect`` hat keine Zeitgrenze, und ein
    #: haengendes darf den Knopf nicht fuer immer grau lassen.
    PRUEFUNG_SPERRE_MAX = 900.0

    def _pruefung_laeuft(self, info: "wz.PaketInfo | None") -> bool:
        """Liest die Pruefung der Karte (Dump Forge ``inspect``, Hintergrundfaden) gerade genau diese Quelle?

        Ein Bau, der waehrenddessen startet, wartet im Hauptfaden auf den Faden (``_quellfakten``, bis 60 s) und liest danach ein
        zweites Mal - bei Ghost of Yotei (84.218 Dateien, ``inspect`` rund 216 s) stuende das Fenster Minuten ohne Rueckmeldung.
        Seit die Groesse in rund 14 s gezaehlt ist (``file_io.groesse_summieren``), deckte die Groessensperre das nicht mehr zu.
        Darum bleibt STARTEN gesperrt, bis die Pruefung fertig ist; das Lebenszeichen sagt, warum (``_pruefung_lebt``).
        """
        bericht = self._bericht_faden
        if info is None or bericht is None or bericht[0] is not info or not bericht[1].is_alive():
            return False
        return (time.monotonic() - self._bericht_start) < self.PRUEFUNG_SPERRE_MAX

    def _pruefsperre_nachziehen(self) -> None:
        """Im Takt: Endet die Pruefung (oder beginnt sie), muss STARTEN neu bewertet werden."""
        laeuft = self._pruefung_laeuft(self.aktuell)
        if laeuft != self._pruefung_war:
            self._pruefung_war = laeuft
            self._knoepfe_pruefen()

    def _pruefung_lebt(self) -> str:
        """Das Lebenszeichen waehrend die Karte das gewaehlte Spiel im Hintergrund prueft, sonst ``""``.

        Nutzerwunsch 18.11.2026: Dump Forges ``inspect`` liest einen sehr grossen Spielordner lange (gemessen: Ghost of Yotei,
        84.218 Dateien, rund 230 s) und meldet dabei nichts - ``inspect`` gibt erst am Ende eine Antwort. Eine Prozentzahl gibt es
        deshalb nicht; die Seite zeigt, seit wann geprueft wird, und dass das bei grossen Spielen dauert (wie beim Lauf).
        """
        bericht = self._bericht_faden
        if bericht is None or not bericht[1].is_alive() or bericht[0] is not self.aktuell:
            return ""
        dauer = time.monotonic() - self._bericht_start
        if dauer < self.PRUEFUNG_LEBT_AB:
            return ""
        return self.t("ps5pkg.pruefung_lebt", dauer=self._dauer_text(dauer))

    def _lebt_setzen(self, text: str) -> None:
        """Das Lebenszeichen rechts unten (klein, unter der Statuszeile); ohne Text ganz aus dem Raster, wie ``telemetry_label``."""
        if self.lebt_var.get() != text:
            self.lebt_var.set(text)
        try:
            if text and not self.lebt_label.winfo_ismapped():
                self.lebt_label.grid()
            elif not text and self.lebt_label.winfo_manager():
                self.lebt_label.grid_remove()
        except tk.TclError:
            pass

    def _abbild_direkt_moeglich(self, info: "wz.PaketInfo") -> bool:
        """Kann Dump Forge dieses ``.pkg`` im Strom in das gewaehlte Abbild schreiben - ohne Entpacken, ohne Zwischenordner?

        Nutzerwunsch 17.11.2026 ("im Strom bauen wie bei Aufgabe 1 bis 6"). Gemessen: ``convert x.pkg --to ffpkg|exfat|folder``
        liest das Paket im Strom. Der Einbau (AMPR EMU, PlayGo, DLC EMU, BACKPORT) braucht den entpackten Ordner - dann bleibt
        der Weg ueber den Arbeitsordner und Aufgabe 1. Fehlt dem Spiel etwas, fragt das Fenster, ob entpackt und eingebaut wird.
        """
        if info.ist_quelle or self.format_schluessel not in forge.ABBILD_ZIELE:
            return False
        if not self._werkzeug_forge() or not forge.ist_paket(info.pfad):
            return False
        if self._bauform_pfs_gewaehlt():
            # Dump Forge baut im Strom nur die Bauform exFAT im Container; wer "PFS im Container" gewaehlt hat, bekommt sie vom Weg
            # ueber Aufgabe 1 - nicht still die andere (wie ``_strom_nach_container_gewaehlt`` dort).
            self._protokoll(self.t("ps5pkg.log_bauform_braucht_ordner"))
            return False
        liste = self.g._einbau_liste()
        if liste:
            self._protokoll(self.t("ps5pkg.log_einbau_braucht_ordner", liste=", ".join(liste)))
            return False
        fakten, fehlt, punkte = self._quelle_pruefen(info, paket=False, forge_wandelt=True)
        if fehlt and messagebox.askyesno(self.t("ps5pkg.emu_titel"), self.t("ps5pkg.emu_frage_entpacken", liste=punkte),
                                         parent=self.win):
            namen = self._einbau_ankreuzen(fakten, fehlt)
            self._protokoll(self.t("ps5pkg.log_einbau_braucht_ordner", liste=", ".join(namen) or "-"))
            return False
        return True

    def _kopie_melden(self, kopiert: int, gesamt: int) -> None:
        """Arbeitsfaden: Stand der Kopie neben das Ziel - ein eigener Schritt nach dem Bau (``_lauf_bauen_forge``).

        Der Schrittbalken zaehlt die Kopie, der Gesamtbalken bleibt bei 99 % stehen. Vorher lief die Kopie unter Forges Stufe
        "Abschliessen", und beide Balken fielen von 100 % auf 0 zurueck (Pruefung 28.12.2026).
        """
        with self._sperre:
            self._z["prozent"] = kopiert * 100.0 / max(1, gesamt)
            self._z["gesamt"] = 99.0
            self._z["schritt_text"] = self.t("ps5pkg.step_ablegen")

    def _forge_stufe_text(self, stufe: str) -> str:
        """Die Stufe aus Forges Fortschrittsstrom in der Sprache des Programms (unbekannte Stufen bleiben, wie sie sind)."""
        return self.t("ps5pkg.forge_stage_" + stufe) if stufe in FORGE_STUFEN else stufe

    def _bilder_melden(self, info: "wz.PaketInfo") -> None:
        """Arbeitsfaden, vor dem Bau eines Pakets: eine Zeile je beschaedigtem PNG in ``sce_sys`` (``wz.bilder_befunde``) - aus einem
        Spielordner und seit 23.11.2026 auch aus einem Abbild (gelesen, ohne es zu entpacken).

        Dump Forge packt so ein Bild unveraendert ins Paket und warnt nicht (gemessen 22.11.2026, Forge 0.5.7); im Dump
        ``PPSA02195-Trackmania`` liegt eine ``pic2.png`` aus 532 Zufallsbytes. Eine Warnung, kein Abbruch: Ob die Konsole ein solches
        Paket startet, ist nicht geprueft. Das Programm aendert den Spielordner nicht (kein Ersatz aus der ``.dds``).
        """
        try:
            befunde = wz.bilder_befunde(info.pfad)
        except Exception:  # noqa: BLE001 - die Pruefung darf den Bau nie aufhalten
            logger.debug("PNG-Pruefung der sce_sys-Bilder", exc_info=True)
            return
        for name, groesse, art in befunde:
            self._melden(self.t("ps5pkg.bild_kaputt", datei="sce_sys/" + name, groesse="%d B" % groesse,
                                grund=self.t("ps5pkg.bild_grund_" + art)))

    def _lauf_bauen_forge(self, info: "wz.PaketInfo", ziel: str, bau: dict) -> dict:
        """Arbeitsfaden: ``convert --to pkg`` in den Arbeitsordner, danach das fertige Paket an seinen Platz im Ziel."""
        def fortschritt(prozent: int, stufe: str) -> None:
            with self._sperre:
                self._z["prozent"] = float(prozent)
                self._z["gesamt"] = float(prozent)
                self._z["schritt_text"] = self._forge_stufe_text(stufe)

        paket = temp = ""            # ``paket``: erst gesetzt, wenn Dump Forge das Paket fertig geschrieben hat (siehe ``_paket_behalten``)
        signaturwarnung = ""
        try:
            temp = str(bau.get("temp") or "")
            abbild = str(bau.get("format") or "pkg")
            name = str(bau.get("name") or "") or self._forge_dateiname(info)
            kraken = str(self._einstellung(opt.FORGE_KRAKEN, opt.STANDARD[opt.FORGE_KRAKEN]))
            if abbild == "pkg":
                grund = self.g._ps4_kennung_grund(info.pfad)      # vor dem langen Bau; wie Aufgabe 5 und 6
                if grund:
                    raise wz.Fehler(grund)
                self._bilder_melden(info)
                erg = forge.bauen(
                    self._werkzeug_forge(), info.pfad, os.path.join(temp, name),
                    kraken=kraken if kraken in forge.KRAKEN_STUFEN else "fast",
                    voll_pruefen=bool(self._einstellung(opt.FORGE_VOLL_PRUEFEN, False)),
                    backport_entfernen=bool(self._einstellung(opt.FORGE_BACKPORT_ENTFERNEN, False)),
                    kerne=int(self._einstellung(opt.KRAKEN_KERNE, 0)),
                    entpacken=str(bau.get("entpacken") or ""), sony_metadaten=bool(bau.get("sony_metadaten")),
                    zeile=self._melden, fortschritt=fortschritt, abbruch=lambda: self._abbruch,
                    popen_extra=self._popen_extra())
                grund = self.g._ps4_kennung_grund(erg.pfad)
                if grund:
                    raise wz.Fehler(grund)
                if not self._abbruch:
                    # Einfache ELF in einem PS4-Paket signieren (Dump Forge tut es nur bei PS5-Spielen), noch im Arbeitsordner; wie
                    # Aufgabe 5 und 6, ``PS5ConverterGUI._ps4_paket_nachsignieren``.
                    signaturwarnung = self.g._ps4_paket_nachsignieren(
                        self._werkzeug_forge(), erg.pfad, info.pfad, kraken=kraken, melden=self._melden, fortschritt=fortschritt,
                        abbruch=lambda: self._abbruch, popen_extra=self._popen_extra())
            else:
                # Ein Abbild aus einem Paket: Die Felder KOMPRESSION (PFS), WORKER-THREADS und PRUEFUNG der Karte gelten
                # (dieselben Einstellungen wie in den Aufgaben 1 bis 6, gelesen aus dem Speicher - nie eine Tk-Variable im Faden).
                # Ohne gespeicherte Wahl gilt, was das Feld zeigt (``zstd_level`` des Hauptfensters) - bis 17.12.2026 stand hier fest 6,
                # waehrend das Feld "9 - Maximal" zeigte.
                angezeigt = int(getattr(self.g, "zstd_level", 9))
                try:
                    stufe = int(self.g._load_setting("zstd_level", angezeigt))
                except (TypeError, ValueError):
                    stufe = angezeigt
                try:
                    kerne = int(self.g._load_setting("worker_count", 0) or 0)
                except (TypeError, ValueError):
                    kerne = 0
                erg = forge.bauen(
                    self._werkzeug_forge(), info.pfad, os.path.join(temp, name), format=abbild, stufe=stufe, kerne=kerne,
                    voll_pruefen=str(self.g._load_setting("mkpfs_verify", "schnell") or "") == "voll",
                    zeile=self._melden, fortschritt=fortschritt, abbruch=lambda: self._abbruch,
                    popen_extra=self._popen_extra())
                if not self._abbruch:
                    # Die neueste ampr-emu-ng aus dem Versionsspeicher statt Forges mitgebrachter, noch im Arbeitsordner (Nutzerwunsch
                    # 05.12.2026; wie Aufgabe 1 bis 6, ``PS5ConverterGUI._forge_ng_nachsetzen``).
                    self.g._forge_ng_nachsetzen(self._werkzeug_forge(), erg.pfad, melden=self._melden, fortschritt=fortschritt,
                                                abbruch=lambda: self._abbruch, popen_extra=self._popen_extra())
            paket = erg.pfad
            with self._sperre:
                self._z["prozent"] = 100.0
                self._z["gesamt"] = 99.0            # 100 erst, wenn die Datei im Ziel liegt (siehe ``_kopie_melden``)
                self._z["schritt_text"] = self._forge_stufe_text("finalize")
            endgueltig = os.path.join(ziel, name)
            if self._abbruch:
                # ABBRECHEN kam, als der Bau schon fertig war: nichts ablegen (der Arbeitsordner mit dem Paket wird entfernt).
                return self._ende_bei_fehler(wz.Fehler("abgebrochen"))
            # Eine vorhandene Datei gibt es hier nur mit dem Haken "Vorhandene ersetzen" (siehe _forge_bauen_starten) - die Pruefung beim
            # Start gilt aber nur fuer diesen Augenblick: Ist waehrend des langen Baus eine gleichnamige Datei entstanden, wird sie ohne den
            # Haken nicht still ueberschrieben (Pruefung 18.11.2026). Ohne die Angabe in ``bau`` gilt der Haken als gesetzt.
            if os.path.exists(endgueltig) and not bau.get("ersetzen", True):
                raise wz.Fehler(self.t("ps5pkg.err_exists_pkg" if abbild == "pkg" else "ps5pkg.err_exists_abbild", pfad=endgueltig))
            # Sie wird nicht vorher geloescht: ``os.replace`` ersetzt atomar. Geht das nicht (Arbeitsordner auf einem anderen Laufwerk,
            # gesperrte Datei), wird erst neben das Ziel kopiert und dann ersetzt: Eine abgebrochene Kopie (Platte voll) laesst die alte
            # Datei unberuehrt - ``shutil.move`` schriebe unter Windows mitten in sie hinein (Pruefung 18.11.2026).
            try:
                os.replace(erg.pfad, endgueltig)
            except OSError:
                zwischen = endgueltig + ".ps5conv_neu"
                try:
                    # In Bloecken, mit Anzeige und Abbruch dazwischen: ``shutil.copy2`` lief bei einem grossen Paket Minuten am Stueck,
                    # ABBRECHEN wirkte in der Zeit nicht, und der Lauf endete als Erfolg (Gesamtpruefung 28.12.2026).
                    file_io.datei_kopieren_abbrechbar(erg.pfad, zwischen, abbruch=lambda: self._abbruch, fortschritt=self._kopie_melden)
                    os.replace(zwischen, endgueltig)
                except BaseException:
                    try:
                        os.remove(zwischen)
                    except FileNotFoundError:
                        pass
                    except OSError:
                        logger.warning("Rest der Kopie nicht entfernt: %s", zwischen, exc_info=True)
                    raise
            with self._sperre:                      # erst jetzt liegt die Datei im Ziel
                self._z["prozent"] = 100.0
                self._z["gesamt"] = 100.0
        except file_io.KopieAbgebrochen:
            # ABBRECHEN waehrend der Kopie neben das Ziel: wie ein Abbruch vor dem Ablegen - nichts bleibt, auch nicht das fertige Paket.
            return self._ende_bei_fehler(wz.Fehler("abgebrochen"))
        except wz.Fehler as exc:
            return self._paket_behalten(self._ende_bei_fehler(exc), paket, temp)
        except OSError as exc:
            logger.exception("Paket von Dump Forge ablegen")
            if self._abbruch:
                return self._ende_bei_fehler(exc)
            return self._paket_behalten({"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}, paket, temp)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Paket bauen mit Dump Forge")
            if self._abbruch:
                return self._ende_bei_fehler(exc)
            return self._paket_behalten({"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}, paket, temp)
        t = self.t
        if erg.modus == "full":
            pruefung = t("ps5pkg.forge_check_full", n=len(erg.pruefungen), gesamt=self._fmt(erg.gesamt_bytes))
        else:
            pruefung = t("ps5pkg.forge_check_fast", n=len(erg.pruefungen), menge=self._fmt(erg.geprueft_bytes),
                         gesamt=self._fmt(erg.gesamt_bytes), proben=erg.proben)
        warnung = "\n".join(w for w in (signaturwarnung, forge.playgo_warnung(erg, t)) if w)
        self.g._ergebnis_warnung_merken(endgueltig, bool(warnung))      # mit Warnung bleibt die Quelle (``_quelle_loeschen_lauf``)
        return {"ok": True, "text": endgueltig, "ausgabe": ziel, "pkg": endgueltig, "pruefung": pruefung, "befund": False,
                "warnung": warnung,
                "metadaten": forge.metadaten_satz(erg, t), "ps4": ps4_paket_signieren.ist_ps4_datei(endgueltig)}

    def _job_starten(self, art: str, ziel_funktion, info: "wz.PaketInfo", ziel: str, vorher_leeren: str = "") -> None:
        # Der Haken "Quelle nach Erfolg loeschen": vor dem Start bestaetigen, nie still. Abbrechen startet nichts.
        weiter, loeschen = self._loeschen_vorbereiten(art, info)
        vorab, self._beim_start = self._beim_start, []
        if not weiter:
            self._staging_raeumen()
            self._bau = None
            return
        if vorher_leeren:
            # Erst jetzt, da der Lauf feststeht: ein bestehender Ordner, der ersetzt werden soll (Haken "Vorhandenes ueberschreiben").
            if not _haupt(self.g)._rmtree_force(vorher_leeren, ignore_errors=True) and os.path.exists(vorher_leeren):
                self._fehler(self.t("ps5pkg.err_cannot_clear", pfad=vorher_leeren))
                self._staging_raeumen()
                self._bau = None
                return
        self._abbruch = False
        jetzt = time.monotonic()
        # "start" und "letzte" fuer das Lebenszeichen (``_lebenszeichen_zeigen``): seit wann der Lauf geht, wann zuletzt etwas kam.
        self._job = {"art": art, "info": info, "ziel": ziel, "start": jetzt, "letzte": jetzt, "zeichen": None,
                     "loeschen": loeschen}
        if art == "umwandeln":
            # Aufgabe 1 startet erst nach dem Entpacken. Waehlt der Anwender derweil dort ein anderes Spiel, hakt das Programm
            # PlayGo und DLC EMU fuer jenes um - uebergeben wird, was beim Start dieses Laufs galt (``_uebergeben``).
            self._job["haken"] = self.g._haken_stand()
        with self._sperre:
            # "prozent" erst mit der ersten Meldung des Laufs: Beim Pruefen kommt keine, der Balken wandert dann.
            self._z.update({"prozent": None, "fertig": None, "letztes_ende": None, "ausgabe": "", "gesamt": None,
                            "schritt_text": None})
        self._anzeige_setzen(0, 0)
        self.datei_var.set("")
        text = {"pruefen": "ps5pkg.job_checking", "extrahieren": "ps5pkg.job_extracting",
                "umwandeln": "ps5pkg.job_extracting_for", "bauen": "ps5pkg.job_building",
                "abbild": "ps5pkg.job_abbild", "konsole": "ps5pkg.job_console",
                "wiederherstellen": "ps5pkg.job_wiederherstellen"}[art]
        self.auftrag_var.set(self.t(text, name=anzeigename(info)))
        # Auch die Statuszeile sagt, dass gearbeitet wird - sie stand bisher waehrend des ganzen Laufs auf "Bereit."
        self._status(self.t(text, name=anzeigename(info)))
        if art in ("pruefen", "wiederherstellen"):          # beide melden keinen Fortschritt: der Balken wandert
            self._balken_wandern(True)
        # Das Wiederherstellen nennt im Protokoll die Datei und was mit ihr geschieht - dieselbe Zeile wie in den Aufgaben 5 und 6.
        self._protokoll(self.t("ps5pkg.forge_wiederherstellen_log", name=os.path.basename(os.path.normpath(info.pfad)))
                        if art == "wiederherstellen" else self.t("ps5pkg.log_start_" + art, name=os.path.basename(info.pfad)))
        # Womit gearbeitet wird (Nutzerwunsch 17.11.2026): das Protokoll nennt das Werkzeug.
        if art in ("bauen", "abbild"):
            self._protokoll(self.t("ps5pkg.log_bauer", name=self._werkzeug_name(art, info)))
        # Erst jetzt steht der Lauf fest (:meth:`_protokoll_beim_start`); Zeilen eines Baus nur bei einem Bau.
        for zeile in (vorab if art in ("bauen", "abbild") else ()):
            self._protokoll(zeile)
        self._knoepfe_pruefen()
        threading.Thread(target=ziel_funktion, args=(info, ziel, art), daemon=True, name="ps5pkg-" + art).start()

    def _paket_behalten(self, ende: dict, paket: str, temp: str) -> dict:
        """Ein Fehlschlag, nachdem Dump Forge das Paket schon fertig geschrieben hatte (das Ablegen im Ziel scheiterte): Es bleibt liegen.

        Ein Bau dauert lang und das Paket ist gross; es ist nach dem Fehler nicht wertlos. Der Arbeitsordner wird deshalb nicht
        weggeraeumt (``_job_beendet`` nimmt ihn aus der Liste), und das Protokoll nennt den Pfad. Ein Abbruch durch den Anwender und ein
        Fehler des Baus selbst (``paket`` leer) bleiben, wie sie waren: dort wird alles entfernt.
        """
        if ende.get("ok") or ende.get("abgebrochen") or not paket or not os.path.isfile(paket):
            return ende
        return dict(ende, text="%s %s" % (ende["text"], self.t("ps5pkg.paket_behalten", pfad=paket)), behalten=temp)

    def _ende_bei_fehler(self, exc: Exception) -> dict:
        """Das Ende eines Laufs, der mit ``exc`` endete: nach ABBRECHEN ein Abbruch, sonst ein Fehlschlag.

        Bis zum 03.11.2026 stand nach ABBRECHEN "Fehlgeschlagen" und "[FEHLER] abgebrochen" da.
        """
        if self._abbruch:
            return {"ok": True, "abgebrochen": True, "text": self.t("ps4pkg.status_cancelled")}
        # gp5 R2S-1: ein Fehler aus konsole_ftp (auch ueber pkg_direkt) in der Sprache des Fensters, alles andere wie bisher.
        return {"ok": False, "text": ftp.fehler_text(exc, self.t)}

    def _lauf_pruefen(self, info: "wz.PaketInfo", _ziel: str, _art: str) -> None:
        try:
            ergebnis = wz.pruefen(self._werkzeug(), info.pfad, passcode=self._passcode(), abbruch=lambda: self._abbruch,
                                  popen_extra=self._popen_extra())
            for r in ergebnis.get("results", []):
                stufe = str(r.get("Level", ""))
                if stufe != "pass":
                    self._melden("[%s] %s: %s" % (stufe.upper(), r.get("Check", ""), r.get("Message", "")))
            # Ein abgeschlossener Pruefdurchlauf ist ein Ergebnis, kein Fehlschlag - auch mit Befunden.
            ende = {"ok": True, "befund": int(ergebnis.get("fail", 0)) > 0,
                    "text": self.t("ps5pkg.check_summary", ok=ergebnis.get("pass", 0), warn=ergebnis.get("warn", 0),
                                   fail=ergebnis.get("fail", 0))}
        except wz.Fehler as exc:
            ende = self._ende_bei_fehler(exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Paket pruefen")
            ende = {"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}
        with self._sperre:
            self._z["fertig"] = ende

    def _lauf_extrahieren(self, info: "wz.PaketInfo", ziel: str, art: str) -> None:
        def fortschritt(prozent: int, datei: str) -> None:
            with self._sperre:
                self._z["prozent"] = float(prozent)
                self._z["schritt_text"] = datei

        self.g._ergebnis_warnung_merken(info.pfad, False)

        def geblieben(namen: "list[str]") -> None:
            self._melden(self.t("pkgquelle.namen_geblieben", n=len(namen), beispiele=", ".join(namen[:3])))
            self.g._ergebnis_warnung_merken(info.pfad, True)    # falsche Namen im Ergebnis: das Paket bleibt liegen

        try:
            schluss = wz.extrahieren(self._werkzeug(), info.pfad, ziel, passcode=self._passcode(),
                                     zeile=self._melden, fortschritt=fortschritt,
                                     abbruch=lambda: self._abbruch, popen_extra=self._popen_extra(),
                                     platz_pruefen=lambda gesamt: self._platz_fuer_entpacken(ziel, gesamt),
                                     namen_geblieben=geblieben)
            ende = {"ok": True, "text": schluss, "ausgabe": ziel}
        except wz.Fehler as exc:
            ende = self._ende_bei_fehler(exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Paket entpacken")
            ende = {"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}
        with self._sperre:
            self._z["fertig"] = ende

    def _lauf_konsole(self, info: "wz.PaketInfo", fern: str, art: str) -> None:
        """Arbeitsfaden: das Paket direkt auf die PS5 entpacken (:func:`pkg_direkt.direkt_entpacken`).

        Die Rueckfragen laufen ueber den Fensterfaden (``_im_hauptfaden``), der Faden selbst fasst kein Widget an.
        Liegt das Ziel schon auf der Konsole, entscheidet der Anwender zwischen Fortsetzen (fertige Dateien
        ueberspringen, angefangene weiterschreiben), alles neu schreiben und Abbrechen; sonst bestaetigt er Groesse und
        Dauer. Abgebrochen wird nach der laufenden Datei.
        """
        adresse = self._konsole_ziel[0]
        titel = self.t("ps5pkg.window_title")

        def fortschritt(stand) -> None:
            with self._sperre:
                self._z["prozent"] = stand.anteil * 100.0
                self._z["schritt_text"] = self.t(
                    "ps5pkg.console_status", datei=stand.aktuell, dateien=min(stand.dateien + 1, stand.dateien_gesamt),
                    gesamt=stand.dateien_gesamt, menge=ftp.menge_lesbar(stand.bytes))

        try:
            if ftp.vorhanden(adresse, fern):
                antwort = self.g._im_hauptfaden(messagebox.askyesnocancel, titel,
                                                self.t("ps5pkg.ask_console_exists", ziel=fern), default="cancel",
                                                parent=self.win)
                if antwort is None:
                    with self._sperre:
                        self._z["fertig"] = {"ok": True, "nichts": True, "text": self.t("ps5pkg.console_nothing")}
                    return
                fortsetzen = bool(antwort)
            else:
                minuten = max(1, int(ftp.dauer_schaetzen(info.groesse, ftp.TEMPO_HOCH) / 60))
                if not self.g._im_hauptfaden(
                        messagebox.askyesno, titel,
                        self.t("ps5pkg.ask_console", name=anzeigename(info), ziel="%s:%s" % (adresse, fern),
                               menge=self._fmt(info.groesse), tempo=ftp.tempo_lesbar(ftp.TEMPO_HOCH), minuten=minuten),
                        default="no", parent=self.win):
                    with self._sperre:
                        self._z["fertig"] = {"ok": True, "nichts": True, "text": self.t("ps5pkg.console_nothing")}
                    return
                fortsetzen = False
            stand = pkg_direkt.direkt_entpacken(
                self._werkzeug(), info.pfad, adresse, fern, fortsetzen=fortsetzen, passcode=self._passcode(),
                auf_fortschritt=fortschritt, abbruch=lambda: self._abbruch, zeile=self._melden,
                popen_extra=self._popen_extra(), arbeitsordner=self._arbeitsordner())
            if stand.abgebrochen:
                ende = {"ok": True, "abgebrochen": True,
                        "text": self.t("ps5pkg.log_console_cancelled", dateien=stand.dateien, ziel=fern)}
            else:
                ende = {"ok": True, "text": self.t(
                    "ps5pkg.log_console_done", dateien=stand.dateien, menge=ftp.menge_lesbar(stand.bytes), ziel=fern,
                    uebersprungen=stand.uebersprungen, fortgesetzt=stand.fortgesetzt, wiederholt=stand.wiederholt)}
        except (ftp.FtpFehler, wz.Fehler) as exc:
            ende = self._ende_bei_fehler(exc)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Paket auf die PS5 entpacken")
            ende = {"ok": False, "text": "%s: %s" % (type(exc).__name__, exc)}
        with self._sperre:
            self._z["fertig"] = ende

    def _lauf_bauen(self, info: "wz.PaketInfo", ziel: str, art: str) -> None:
        """Arbeitsfaden: Dump Forge baut das Paket (bei ``art == "abbild"`` das Abbild aus dem Paket) und prueft es danach selbst."""
        bau = getattr(self, "_bau", {}) or {}
        ende = self._lauf_bauen_forge(info, ziel, bau)
        with self._sperre:
            self._z["fertig"] = ende

    @staticmethod
    def _unfertiges_wegraeumen(ziel: str, bau: dict) -> None:
        """Nach einem abgebrochenen Bau: nur die Kopie neben dem Ziel (``<Name>.ps5conv_neu``), die das Ablegen ueber Laufwerke
        hinweg anlegt (``_lauf_bauen_forge``). Dump Forge selbst schreibt in den Arbeitsordner, den ``_staging_raeumen`` entfernt.

        Bis zum 28.11.2026 entfernte diese Methode jede Datei, die seit Baubeginn neu im Zielordner lag. Forge schreibt dort aber
        nie direkt hin - getroffen wurden nur fremde: ein Ergebnis der Aufgaben 1 bis 6 (die parallel laufen duerfen, mit "Quelle
        nach Erfolg loeschen" die einzige Kopie) oder ein Download des Anwenders (Gesamtpruefung).
        """
        name = str(bau.get("name") or "")
        if not ziel or not name:
            return
        rest = os.path.join(ziel, name + ".ps5conv_neu")
        try:
            if os.path.isfile(rest):
                os.remove(rest)
        except OSError as exc:
            logger.debug("Unfertige Kopie nicht entfernbar: %s", exc)

    def _abbrechen(self) -> None:
        if self._job is not None:
            self._abbruch = True
            self._status(self.t("ps5pkg.status_cancelling"))
        elif self._uebergabe is not None:
            self._uebergabe["abgebrochen"] = True
            self._status(self.t("ps5pkg.status_cancelling"))
            if self._uebergabe.get("startet"):
                return                        # Aufgabe 1 fragt noch nach: ``_uebergeben`` bricht sie ab, falls sie doch anfaengt
            try:
                self.g._kill_task()
            except Exception as exc:  # noqa: BLE001
                logger.debug("Abbruch der Aufgabe 1: %s", exc)

    # ------------------------------------------------------------------
    # Hand-off an Aufgabe 1
    # ------------------------------------------------------------------
    def _uebergabe_neu(self, staging: str, info: "wz.PaketInfo", quelle: str) -> dict:
        """Der Stand der Uebergabe an Aufgabe 1 - samt dem, was vorher im Ziel lag (fuer einen Abbruch)."""
        ziel = self.ziel_var.get().strip()
        try:
            vorher = sorted(os.listdir(ziel)) if ziel and os.path.isdir(ziel) else None
        except OSError:
            vorher = None
        return {"staging": staging, "gesehen": False, "info": info, "ziel": ziel, "ziel_vorher": vorher,
                "name": os.path.basename(os.path.normpath(quelle)) if quelle else ""}

    def _uebergeben(self, staging: str, quelle_schon_gefragt: bool = False) -> bool:
        """Traegt den entpackten Ordner in Aufgabe 1 ein und startet sie. ``True`` nur, wenn dort wirklich ein neuer Lauf begonnen hat.

        Erkannt wird er am Aufgabenfaden (wie in ``abbild_bearbeiten_fenster``): ``_launch_task`` kehrt auch dann wortlos zurueck, wenn es
        den Start abgewiesen hat oder der Anwender eine Rueckfrage verneint. Der Faden steht danach in ``_uebergabe["faden"]``.

        ``quelle_schon_gefragt``: ``staging`` ist ein Arbeitsordner, nicht die Quelle des Anwenders - die Rueckfrage zu "Quelle nach
        Erfolg loeschen" hat Seite 7 beim Start gestellt (fuer das Paket), Aufgabe 1 soll nicht noch einmal nach dem Arbeitsordner
        fragen. Der Haken bleibt dabei, wie er war."""
        g = self.g
        u = self._uebergabe if self._uebergabe is not None else {}
        ziel = self.ziel_var.get().strip()
        var = getattr(g, "quelle_loeschen_var", None)
        war = None
        faden_vorher = getattr(g, "_task_thread", None)
        if quelle_schon_gefragt and var is not None:
            war = bool(var.get())
            var.set(False)
        try:
            u["vorher"] = umwandeln_stand.merken(g)    # der Stand von UMWANDELN; ``_uebergabe_zurueckgeben`` stellt ihn wieder her
            # Beim Umschalten steht in Aufgabe 1 noch ihre alte (oder keine) Quelle. Die Haken PlayGo und DLC EMU, die Seite 7 fuer dieses
            # Spiel gesetzt und eben noch als Einbau angekuendigt hat, galten dabei als Rest des vorigen Spiels: Aufgabe 1 nahm sie
            # zurueck und fragte gleich danach "PlayGo einschalten?" (gemessen 17.12.2026 an Sniper Ghost Warrior Contracts 2).
            g._haken_behalten = True
            try:
                g._set_mode_from_sidebar("pack_folder")
            finally:
                g._haken_behalten = False
            g._batch_sources = []
            g.source_path.set(staging)
            g._einbauten_pruefung = None               # eine eben angestossene Pruefung der alten Quelle hakt nichts mehr um
            g._haken_stand_herstellen(u.get("haken"))  # und was sie waehrend des Entpackens fuer ein anderes Spiel umgehakt hat, geht zurueck
            g.dest_path.set(ziel)
            g.target_format.set(g._zielformat_label(self.format_schluessel, "pack_folder", staging))
            g._last_task_ok = False                    # der Erfolg eines frueheren Laufs ist nicht der dieser Uebergabe
            u["startet"] = g._seite7_uebergibt = True
            try:
                g._launch_task()
            finally:
                u["startet"] = g._seite7_uebergibt = False
        except Exception as exc:  # noqa: BLE001
            logger.exception("Uebergabe an Aufgabe 1")
            self._fehler(self.t("ps5pkg.err_handoff", grund=str(exc)))
            return False
        finally:
            if war is not None and var is not None:
                var.set(war)
        faden = getattr(g, "_task_thread", None)
        if faden is None or faden is faden_vorher:
            return False
        u["faden"] = faden
        u["gesehen"] = True
        g._format_gewaehlt = ""                        # was ab jetzt gewaehlt wird, gilt dem naechsten Lauf
        u["gesetzt"] = {"quelle": str(g.source_path.get()), "ziel": str(g.dest_path.get())}
        if u.get("abgebrochen"):                       # ABBRECHEN, waehrend Aufgabe 1 noch nachfragte
            g._kill_task()
        return True

    def _uebergabe_zurueckgeben(self, u: dict, *, aufgabe_lassen: bool = False) -> None:
        """Gibt UMWANDELN nach der Uebergabe seinen Stand zurueck: Aufgabe, QUELLE, ZIEL, Zielformat und Sammelliste.

        Bis zum 30.12.2026 blieb dort der Stand der Uebergabe stehen: der schon entfernte Arbeitsordner als QUELLE, der Zielordner der
        Seite 7 als ZIEL. Was der Anwender waehrend des Laufs selbst gewaehlt hat, gilt weiter (``umwandeln_stand.herstellen``).
        Nach einem Fehlschlag (``aufgabe_lassen``) bleibt Aufgabe 1 gewaehlt - ihr Protokoll nennt den Grund."""
        if u.get("vorher"):
            umwandeln_stand.herstellen(self.g, u["vorher"], u.get("gesetzt"), "pack_folder", aufgabe_lassen=aufgabe_lassen)

    def _uebergabe_nicht_begonnen(self) -> None:
        """Aufgabe 1 hat gar nicht angefangen (Rueckfrage verneint, Pruefung gescheitert, Start abgewiesen): sagen und aufraeumen.

        Die Quelle bleibt in jedem Fall liegen - "Quelle nach Erfolg loeschen" gilt nur nach einem eigenen, gelungenen Lauf."""
        u = self._uebergabe or {}
        abgebrochen = bool(u.get("abgebrochen"))
        self._uebergabe = None
        self._uebergabe_zurueckgeben(u)
        self.datei_var.set("")
        self._status(self.t("ps5pkg.status_idle"))
        self.auftrag_var.set(self.t("ps4pkg.status_cancelled" if abgebrochen else "ps5pkg.job_failed"))
        self._protokoll(self.t("ps4pkg.status_cancelled" if abgebrochen else "ps5pkg.log_convert_not_done"))
        self._anzeige_setzen(0, 0)
        self._staging_raeumen()

    # ------------------------------------------------------------------
    # Takt
    # ------------------------------------------------------------------
    def _takt(self) -> None:
        if self._schliesst:
            return
        try:
            self._takt_arbeiten()
            self._takt_tcl = ""
        except tk.TclError as fehler:
            # Nur ein geschlossenes Fenster beendet den Takt (Gesamtpruefung 22.12.2026: Ein TclError bei lebendem Fenster - eine doppelte
            # ``iid`` in der Liste - beendete ihn fuer immer: kein Protokoll, kein Fortschritt, kein Auftragsende mehr bis zum Neustart).
            try:
                lebt = not self._schliesst and bool(self.win.winfo_exists())
            except tk.TclError:
                lebt = False
            if not lebt:
                return
            if str(fehler) != getattr(self, "_takt_tcl", ""):
                # Derselbe Fehler in jedem Takt (vier je Sekunde) soll das Protokoll nicht fuellen: gemeldet wird er einmal.
                self._takt_tcl = str(fehler)
                logger.exception("Takt des PS5-PKG-Fensters (Tk)")
        except Exception:  # noqa: BLE001
            logger.exception("Takt des PS5-PKG-Fensters")
        try:
            self._takt_id = self.win.after(TAKT_MS, self._takt)
        except tk.TclError:
            self._takt_id = None

    def _groessen_nachtragen(self, groessen: list, zaehler: dict) -> None:
        """Im Takt: die fertigen Groessen eintragen (je Spiel einzeln abgesichert) und STARTEN neu beurteilen.

        ``zaehler`` ist der Zwischenstand vom Anfang des Takts; was fertig ist, wird daraus gestrichen, damit er die Statuszeile nicht
        mehr setzt. Ein Eintrag ist ``(pfad, summe[, paket[, unvollstaendig]])``.
        """
        for eintrag in groessen:
            pfad = eintrag[0]
            try:
                self._groesse_nachtragen(*eintrag)
            except tk.TclError:
                pass
            except Exception:  # noqa: BLE001 - ein Fehler bei einem Spiel darf die Groessen der uebrigen und den Rest des Takts nicht verlieren
                logger.exception("Groesse von %s nachtragen", pfad)
            zaehler.pop(pfad, None)                    # fertig: sein Zwischenstand (vor dem Nachtrag gemerkt) darf die Statuszeile nicht mehr setzen
        if groessen:
            try:
                self._knoepfe_pruefen()                # auch wenn ein Nachtrag mitten drin scheiterte: ``groesse_offen`` ist dann schon False
            except tk.TclError:
                pass
            except Exception:  # noqa: BLE001
                logger.exception("Knoepfe nach der Groesse pruefen")

    def _takt_arbeiten(self) -> None:
        with self._sperre:
            zeilen, self._z["zeilen"] = self._z["zeilen"], []
            prozent = self._z["prozent"]
            datei = self._z["schritt_text"]
            # Nur ansehen - geleert wird ``fertig`` erst unten, unmittelbar vor ``_job_beendet`` (Gesamtpruefung 22.12.2026: Hier schon
            # geleert, verlor eine Ausnahme in diesem Takt das Ende des Auftrags; ``_job`` blieb gesetzt und STARTEN gesperrt).
            fertig = self._z["fertig"]
            if fertig is not None:
                # Fuer programmende: Holt der Takt das Ende ab, waehrend das Programm schliesst, steht es noch hier
                # (Runde 2, 28.11.2026 - sonst sah programmende "kein Ende" und raeumte einen fertigen Spielordner weg).
                self._z["letztes_ende"] = fertig
            gelesen, self._z["gelesen"] = self._z["gelesen"], []
            liest = self._z["lesen_laeuft"]
            gesamt = self._z.get("gesamt")
            scan, self._z["scan"] = self._z["scan"], []
            berichte, self._z["bericht"] = self._z.get("bericht", []), []
            # Zusammen mit ``gelesen`` und im selben Zug: Die Groesse eines Spielordners kommt erst, nachdem der Lesefaden das Paket
            # abgegeben hat - kommen beide in einem Takt an, muss ``_gelesen_uebernehmen`` vor ``_groesse_nachtragen`` laufen
            # (sonst fehlt das Paket noch in der Liste, und die Groesse ginge verloren).
            groessen, self._z["groesse"] = self._z["groesse"], []
            zaehler = dict(self._z["groesse_zaehler"])
        try:
            for quelle, einbauten in berichte:
                if self.aktuell is quelle and einbauten:    # die Antwort einer inzwischen anderen Quelle zeigt niemand
                    for text in einbauten:
                        self._protokoll(text.rstrip("\n"))
            with self._sperre:
                nachlauf, self._z["nachlauf"] = self._z["nachlauf"], []
            for art, ergebnis in nachlauf:
                self._nachlauf = False
                self._nach_erfolg_weiter(art, ergebnis)
            if self._job is not None:
                # Etwas Neues kam: eine Zeile des Werkzeugs, ein anderer Prozentwert oder eine andere Dateizeile (Lebenszeichen).
                zeichen = (prozent, datei)
                if zeilen or zeichen != self._job.get("zeichen"):
                    self._job["letzte"] = time.monotonic()
                    self._job["zeichen"] = zeichen
            for z in zeilen:
                self._protokoll(z)
            if scan:
                self._scan_uebernehmen(scan)
            for paket_liste, waehlen in gelesen:
                self._gelesen_uebernehmen(paket_liste, waehlen)
            if gelesen and liest and self._job is None:
                self._status(self.t("ps5pkg.status_reading", count=liest))     # ein weiteres Lesen laeuft noch
        finally:
            # Die Groesse eines Spielordners wird nach dem Anzeigen gezaehlt (``_lesen_starten``): fertige Werte eintragen, der Zwischenstand
            # steht in der Statuszeile - ein langer Vorgang ohne Anzeige gilt nicht (Dauerauftrag "keine stillen Aktionen"). Auch wenn
            # ein Schritt davor scheitert: Die abgeholten Ergebnisse gingen sonst verloren, das Spiel stuende fuer immer auf "wird
            # berechnet" und STARTEN bliebe gesperrt (Gegenlese 19.11.2026).
            self._groessen_nachtragen(groessen, zaehler)
        if zaehler and self._job is None and self._uebergabe is None:
            aktuell = self.aktuell.pfad if self.aktuell is not None else ""
            pfad = aktuell if aktuell in zaehler else next(iter(zaehler))
            text = self.t("ps5pkg.size_progress", name=os.path.basename(os.path.normpath(pfad)) or pfad, count=zaehler[pfad])
            # Eine andere Meldung (Lesefehler, "Groesse wird noch berechnet" nach einem Klick auf STARTEN, gespeicherte Optionen) bleibt
            # stehen, bis das Zaehlen endet - nur "Bereit." und der vorige Zwischenstand werden ersetzt.
            jetzt_text = str(self.status_var.get())
            if jetzt_text in ("", self.t("ps5pkg.status_idle"), self._groesse_status):
                self._status(text)
                self._groesse_status = text
        elif self._groesse_status and not zaehler:
            # Es zaehlt nichts mehr (auch ohne Nachtrag: ein beendeter Zaehler, dessen Eintrag aus der Liste kam): Der Zwischenstand darf
            # nicht stehen bleiben - nur was noch der eigene Text ist, wird zurueckgesetzt, eine andere Meldung nie.
            if self._job is None and self._uebergabe is None and str(self.status_var.get()) == self._groesse_status:
                self._status(self._lese_status())
            self._groesse_status = ""
        if prozent is not None and self._job is not None:
            self._anzeige_setzen(prozent, gesamt if gesamt is not None
                                 else prozent if self._job["art"] != "umwandeln" else prozent / 2.0)
            if datei:
                # Nur der Dateiname, nicht der Ordnerpfad im Spiel - sonst lief die Zeile rechts aus der Karte. Das gilt
                # nur fuer einen Pfad: Eine Meldung des Baus ("... (SHA3/ihsh/rhsh): started (2,462 blocks total)")
                # wurde sonst am letzten "/" zerschnitten und zeigte " 2,462 blocks)." (gemessen 03.11.2026).
                erster, _trenner, rest = datei.partition(" \u00b7 ")
                kurz = erster
                if _PFADARTIG.match(erster):
                    kurz = erster.replace("\\", "/").rsplit("/", 1)[-1] or erster
                self.datei_var.set(kurz + (" \u00b7 " + rest if rest else ""))
        if fertig is not None:
            with self._sperre:
                if self._z["fertig"] is fertig:        # abgeholt (siehe oben); ein neueres Ende bliebe stehen
                    self._z["fertig"] = None
        if fertig is not None and self._job is not None:
            self.datei_var.set("")
            self._job_beendet(fertig)
        if self._uebergabe is not None:
            self._uebergabe_beobachten()
        self._einbau_abgleichen()
        self._pruefsperre_nachziehen()
        self._lebenszeichen_zeigen()
        self._fortschritt_zeigen(self._job is not None)
        groesse = self._groesse_text()
        if self.groesse_var.get() != groesse:
            self.groesse_var.set(groesse)

    def _wiederhergestelltes_uebernehmen(self, alt: "wz.PaketInfo", ende: dict) -> dict:
        """Hauptfaden, am Ende des Auftrags "wiederherstellen": Was das Fenster ueber die Quelle wusste, galt dem halb geaenderten Abbild.

        Ist sie wiederhergestellt, ersetzt die neu gelesene Quelle (``neu``) die alte in Liste und Anzeige - auch wenn der Auftrag
        danach abgebrochen wurde. Liess sie sich im Auftrag nicht mehr lesen (``neu_lesen``: Abbruch, Lesefehler), liest das Fenster
        sie wie nach AKTUALISIEREN neu: Sonst baute der naechste STARTEN ohne Frage mit dem alten Stand (Gegenlesen 28.12.2026). Bis
        sie gelesen ist, gilt sie als gewaehlt, aber noch nicht eingelesen (``_wahl_offen``): STARTEN wartet und baut auch dann nicht
        mit dem alten Objekt, wenn das Lesen wieder scheitert (zweites Gegenlesen 28.12.2026). Ein nach der Namensvorlage gemerkter
        Ergebnisname der Quelle gilt ebenfalls nicht mehr, und ein Lesen, das vor diesem Augenblick begann, auch nicht.

        Returns:
            Das Ende des Auftrags. Nach ABBRECHEN ist es ein Abbruch, auch wenn der Auftrag gerade noch fertig wurde: Dann folgt kein Bau.
        """
        neu = ende.get("neu")
        if neu is not None or ende.get("neu_lesen"):
            schluessel = os.path.normcase(os.path.abspath(alt.pfad))
            gemerkt = getattr(self, "_ergebnis_namen", None)
            if isinstance(gemerkt, dict):
                for eintrag in [k for k in gemerkt if k[0] == schluessel]:
                    del gemerkt[eintrag]
            with self._sperre:
                self._z.setdefault("wiederhergestellt", {})[alt.pfad] = time.monotonic()
                # Aus der Liste genommen (Optionen)? Der Pfad zaehlt, nicht das Objekt: Nach AKTUALISIEREN waehrend des Auftrags
                # steht dort ein anderes oder noch keins.
                entfernt = alt.pfad in self._z["verworfen"]
            if neu is not None:
                self._gelesen_uebernehmen([neu], neu.pfad)
            elif not entfernt:
                if self.aktuell is alt and not self._wahl_offen:
                    self._wahl_offen = alt.pfad
                self._lesen_starten([alt.pfad])
        if self._abbruch and ende.get("ok") and not ende.get("abgebrochen"):
            ende = dict(ende, abgebrochen=True, text=self.t("ps4pkg.status_cancelled"))
        return ende

    def _job_beendet(self, ende: dict) -> None:
        job, self._job = self._job, None
        art = job["art"]
        self._balken_wandern(False)
        self._status(self.t("ps5pkg.status_idle"))
        self.lebt_var.set("")
        if art == "wiederherstellen":
            ende = self._wiederhergestelltes_uebernehmen(job["info"], ende)
        if ende.get("nichts") or ende.get("abgebrochen"):
            # Der Anwender hat bei der Rueckfrage verzichtet oder abgebrochen: kein Fehlschlag. Ein abgebrochener Lauf
            # zeigt 0 % (nicht den Stand beim Abbruch) - fertig ist nichts.
            self.auftrag_var.set(ende["text"])
            self._protokoll(ende["text"])
            if ende.get("nichts") or art != "konsole":
                self._anzeige_setzen(0, 0)
            if ende.get("abgebrochen"):
                self._lauf_reste_wegraeumen(job)
            self._knoepfe_pruefen()
            return
        if not ende["ok"]:
            self.auftrag_var.set(self.t("ps5pkg.job_failed"))
            # Dump Forge lehnt einen Ordner mit Verknuepfung, Junction oder Reparsepunkt englisch ab ("symlink (not followed)"): hier auf Deutsch.
            self._protokoll(self.t("ps5pkg.log_failed", grund=forge.fehler_verstaendlich(ende["text"], self.t)))
            self._anzeige_setzen(0, 0)
            behalten = ende.get("behalten")
            if behalten and behalten in self._staging:
                self._staging.remove(behalten)       # dort liegt das fertige Paket (``_paket_behalten``): nicht mit wegraeumen
            self._lauf_reste_wegraeumen(job)
            self._knoepfe_pruefen()
            return
        if art == "wiederherstellen":
            # Die Quelle ist wiederhergestellt und neu gelesen (``_lauf_wiederherstellen``): Das neue Objekt ersetzt das alte in der Liste
            # und in der Anzeige. Danach der Bau, um den es ging - mit Name, Platz und allen Rueckfragen am wiederhergestellten Abbild.
            neu = ende["neu"]                     # in Liste und Anzeige schon uebernommen (``_wiederhergestelltes_uebernehmen``)
            self.auftrag_var.set("")
            self._anzeige_setzen(0, 0)
            self._knoepfe_pruefen()
            # Nur wenn diese Quelle noch gewaehlt ist und das Quellfeld keine andere nennt (``_wahl_offen``: Dort steht schon eine
            # neue Quelle, die noch gelesen wird - STARTEN wiese das ab, Gegenlesen 28.12.2026). Sonst baut STARTEN, nicht dieser Auftrag.
            if self.aktuell is neu and not self._wahl_offen:
                if ende.get("danach") == "starten":
                    # Extrahieren, Konsole, Umwandeln ueber den Arbeitsordner: von vorn, am neuen Stand - aber nur, wenn noch gewaehlt
                    # ist, was beim Ja gewaehlt war. Wer waehrend des Wiederherstellens Aktion, Ziel oder Zielformat umstellt, bekam
                    # bis zum Gegenlesen am 28.12.2026 das Neue ohne eigenen Klick gestartet; jetzt beginnt es erst STARTEN.
                    if ende.get("wahl") in (None, self._start_wahl()):
                        self._starten()
                else:
                    self._forge_bauen_starten(neu, job["ziel"], str(ende.get("abbild") or ""))
            return
        if art == "bauen":
            self._staging_raeumen()
            self.auftrag_var.set(self.t("ps5pkg.job_done_build", datei=os.path.basename(ende["pkg"])))
            self._protokoll(self.t("ps5pkg.log_built", pfad=ende["pkg"]))
            self._protokoll(("[BEFUND] " if ende.get("befund") else "[OK] ") + ende["pruefung"])
            if ende.get("warnung"):
                # Weniger PlayGo-Chunks als das Spiel nutzt: im Strom der Zeilen geht Forges Warnung unter (Forum 14.12.2026).
                self._protokoll(ende["warnung"])
            if ende.get("metadaten"):
                # Was aus Sonys PlayGo-Tabelle wurde (--restore-metadata nach Ja, Forum 14.12.2026).
                self._protokoll(ende["metadaten"])
            # Der Hinweis zum Start an der Konsole nennt "das Werkzeug" (ps5-fpkg-converter) - fuer ein Paket von Dump Forge
            # gilt Forges eigener Hinweis (kstuff, fpkg-enable, ppr-patch).
            self._protokoll(self.t("ps5pkg.forge_note_ps4" if ende.get("ps4") else "ps5pkg.forge_note"))
            with self._sperre:
                self._z["ausgabe"] = job["ziel"]
            self._anzeige_setzen(100, 100)
            self._knoepfe_pruefen()
            self._nach_erfolg("bauen", ende["pkg"], job.get("loeschen"), bool(ende.get("befund")))
            return
        if art == "abbild":
            # Dump Forge hat das Paket im Strom in ein Abbild geschrieben (kein Entpacken, kein Zwischenordner).
            self._staging_raeumen()
            self.auftrag_var.set(self.t("ps5pkg.job_done_convert"))
            self._protokoll(self.t("ps5pkg.log_done_convert", name=os.path.basename(ende["pkg"])))
            self._protokoll(("[BEFUND] " if ende.get("befund") else "[OK] ") + ende["pruefung"])
            with self._sperre:
                self._z["ausgabe"] = job["ziel"]
            self._anzeige_setzen(100, 100)
            self._knoepfe_pruefen()
            self._ausgabe_nach_erfolg()
            self._nach_erfolg("abbild", ende["pkg"], job.get("loeschen"), bool(ende.get("befund")))
            return
        if art == "pruefen":
            self.auftrag_var.set(ende["text"])
            self._protokoll(("[BEFUND] " if ende.get("befund") else "[OK] ") + ende["text"])
            self._anzeige_setzen(100, 100)
            self._knoepfe_pruefen()
            self._nach_erfolg("pruefen", "", None, bool(ende.get("befund")))
            return
        if art == "konsole":
            self.auftrag_var.set(self.t("ps5pkg.job_done_console", ziel=job["ziel"]))
            self._protokoll(ende["text"])
            self._anzeige_setzen(100, 100)
            self._knoepfe_pruefen()
            self._nach_erfolg("konsole", "", None)
            return
        if art == "extrahieren":
            self.auftrag_var.set(self.t("ps5pkg.job_done_extract", ordner=job["ziel"]))
            self._protokoll(ende["text"])
            with self._sperre:
                self._z["ausgabe"] = job["ziel"]
            self._anzeige_setzen(100, 100)
            self._knoepfe_pruefen()
            self._ausgabe_nach_erfolg()
            self._nach_erfolg("extrahieren", job["ziel"], job.get("loeschen"))
            return
        # umwandeln: entpackt - nun Aufgabe 1
        self._protokoll(ende["text"])
        self.auftrag_var.set(self.t("ps5pkg.job_handoff"))
        self._uebergabe = self._uebergabe_neu(job["ziel"], job["info"], job["ziel"])
        self._uebergabe["loeschen"] = job.get("loeschen")      # die Quelle ist die des Pakets, nicht der Arbeitsordner
        self._uebergabe["haken"] = job.get("haken")
        self._anzeige_setzen(0, 50)
        if not self._uebergeben(job["ziel"], quelle_schon_gefragt=True):
            self._uebergabe_nicht_begonnen()
        self._knoepfe_pruefen()

    def _lauf_reste_wegraeumen(self, job: dict) -> None:
        """Nach Abbruch oder Fehlschlag: was der Lauf halb angelegt hat (Arbeitsordner, halber Spielordner)."""
        art = job.get("art")
        if art in ("umwandeln", "bauen", "abbild"):
            self._staging_raeumen()
        elif art == "extrahieren":
            self._teilergebnis_wegraeumen(job.get("ziel", ""))

    def _a1_arbeitet_noch(self) -> bool:
        """Arbeitet Aufgabe 1 noch - ihr Faden oder ein nach dem Abbruch weiterlaufendes mkpfs?"""
        g = self.g
        laeuft_noch = getattr(g, "_vorgang_laeuft_noch", None)
        if callable(laeuft_noch) and laeuft_noch():
            return True
        offen = getattr(g, "_pending_mkpfs_engine_done", None)
        return isinstance(offen, threading.Event) and not offen.is_set()

    def _abbruch_ergebnis_wegraeumen(self, u: dict) -> None:
        """Nach ABBRECHEN waehrend Aufgabe 1: was dabei neu im Ziel entstand und den Namen des Spiels traegt, ist kein
        gewolltes Ergebnis (``<Name>.ffpfsc``, ``.tmp``, ``.partial``) - es wird entfernt."""
        ziel, vorher, name = u.get("ziel", ""), u.get("ziel_vorher"), u.get("name", "")
        if not ziel or vorher is None or not name or not os.path.isdir(ziel):
            return
        try:
            neu = [n for n in set(os.listdir(ziel)) - set(vorher) if n.startswith(name)]
        except OSError:
            return
        for eintrag in neu:
            pfad = os.path.join(ziel, eintrag)
            try:
                if os.path.isdir(pfad):
                    _haupt(self.g)._rmtree_force(pfad, ignore_errors=True)
                else:
                    os.remove(pfad)
                self._protokoll(self.t("ps5pkg.log_removed_partial", pfad=pfad))
            except Exception as exc:  # noqa: BLE001
                logger.debug("Teilergebnis %s nicht entfernbar: %s", pfad, exc)

    def _a1_stand_zeigen(self) -> None:
        """Waehrend Aufgabe 1 umwandelt: ihren Fortschritt auch hier zeigen (zweite Haelfte des Gesamtbalkens).

        Gemeldet am 03.11.2026: Nach dem Entpacken stand die Seite minutenlang still auf 100 % / 50 % - ob noch etwas
        geschah, war nicht zu sehen.
        """
        g = self.g
        self._status(self.t("ps5pkg.job_handoff"))
        try:
            prozent = max(0.0, min(100.0, float(g.progress_var.get())))
        except (AttributeError, tk.TclError, ValueError):
            return
        # Ein Spielordner geht ohne Entpacken an Aufgabe 1: Dann ist ihr Fortschritt der ganze Lauf.
        entpackt = bool((self._uebergabe or {}).get("staging"))
        self._anzeige_setzen(prozent, 50.0 + prozent / 2.0 if entpackt else prozent)
        try:
            text = str(g.size_label.cget("text") or "")
        except (AttributeError, tk.TclError):
            text = ""
        self.datei_var.set(text)

    def _uebergabe_beobachten(self) -> None:
        u = self._uebergabe
        if u.get("startet"):
            return                            # ``_launch_task`` ist noch bei seinen Rueckfragen (die Schleife des Fensters laeuft dabei weiter)
        # Nur der eigene Lauf zaehlt: Ein anderer Faden heisst, dass hier schon etwas anderes arbeitet (``braucht_aufgabe_1`` verhindert es).
        eigener = u.get("faden") is None or u["faden"] is getattr(self.g, "_task_thread", None)
        laeuft = eigener and bool(getattr(self.g, "is_running", False))
        if laeuft:
            u["gesehen"] = True
            if not u.get("abgebrochen"):
                self._a1_stand_zeigen()
            return
        if u.get("abgebrochen"):
            # ``_kill_task`` setzt ``is_running`` sofort zurueck, mkpfs (im Programm, nicht unterbrechbar) liest aber
            # noch im Arbeitsordner und schreibt ins Ziel: Erst nach seinem Ende wird geraeumt. Gemessen 03.11.2026:
            # ohne das Warten FileNotFoundError in mkpfs und eine halbe ".ffpfsc.tmp" im Ziel; mit dem Warten auf den
            # Aufgabenfaden allein eine fertige ".ffpfsc" trotz Abbruch.
            if eigener and self._a1_arbeitet_noch():
                return
            self._abbruch_ergebnis_wegraeumen(u)
            self._uebergabe = None
            if eigener:
                self._uebergabe_zurueckgeben(u)
            self.datei_var.set("")
            self._status(self.t("ps5pkg.status_idle"))
            self.auftrag_var.set(self.t("ps4pkg.status_cancelled"))
            self._protokoll(self.t("ps4pkg.status_cancelled"))
            self._anzeige_setzen(0, 0)
            self._staging_raeumen()
            self._knoepfe_pruefen()
            return
        if eigener and self._a1_arbeitet_noch():
            return                        # Aufgabe 1 raeumt noch auf - erst danach den Arbeitsordner entfernen
        ok = eigener and bool(u["gesehen"]) and bool(getattr(self.g, "_last_task_ok", False))
        self._uebergabe = None
        if eigener:
            self._uebergabe_zurueckgeben(u, aufgabe_lassen=not ok)
        self.datei_var.set("")
        self._status(self.t("ps5pkg.status_idle"))
        if ok:
            self.auftrag_var.set(self.t("ps5pkg.job_done_convert"))
            self._anzeige_setzen(100, 100)
            self._protokoll(self.t("ps5pkg.log_done_convert", name=self._ziel_name()))
            self._ausgabe_nach_erfolg()
            if u.get("loeschen"):                 # Senden und Herunterfahren hat Aufgabe 1 selbst erledigt; die Quelle loescht Seite 7
                self._nach_erfolg("umwandeln", str(getattr(self.g, "task_final_output_path", "") or ""), u["loeschen"])
        else:
            self.auftrag_var.set(self.t("ps5pkg.job_failed"))
            self._anzeige_setzen(0, 0)
            self._protokoll(self.t("ps5pkg.log_convert_not_done"))
        self._staging_raeumen()
        self._knoepfe_pruefen()
        if ok and not u.get("loeschen"):
            self._nach_erfolg_weiter("umwandeln", "")

    # ------------------------------------------------------------------
    # Nach einem Erfolg: Quelle loeschen, Ergebnis an die PS5 senden, Rechner herunterfahren (Nutzerwunsch 17.11.2026: die Haken
    # der Aufgaben 1 bis 6 auch hier). Dieselben Tk-Variablen, Einstellungen, Rueckfragen und Texte wie dort.
    # ------------------------------------------------------------------
    #: Auftraege, die ein Ergebnis auf dem Rechner hinterlassen: nur bei ihnen gilt "Quelle nach Erfolg loeschen".
    ERGEBNIS_ARTEN = ("bauen", "abbild", "extrahieren", "umwandeln")
    #: Auftraege, nach denen Seite 7 selbst "Vorgang erfolgreich abgeschlossen" meldet. Bei ``umwandeln`` laeuft Aufgabe 1, und die
    #: meldet es dort selbst (``_finish_success`` im Hauptfenster) - eine zweite Meldung waere doppelt.
    MELDUNG_ARTEN = ("bauen", "abbild", "extrahieren")

    #: Die fuenf Haken unter dem Zielordner in der Reihenfolge, in der sie die Spalten fuellen (von oben nach unten, dann nach rechts).
    HAKEN_REIHENFOLGE = ("ueberschreiben", "arbeitskopie", "herunterfahren", "senden", "loeschen")
    #: Hoechstens so viele Spalten nebeneinander; Abstand zwischen den Spalten in Pixeln.
    HAKEN_SPALTEN_MAX = 3
    HAKEN_ABSTAND = 32

    def _nach_erfolg_haken_bauen(self, quelle) -> None:
        """Die Haken unter dem Zielordner: "Vorhandenes ueberschreiben", die Arbeitskopie und die drei Haken der Aufgabe 1
        (herunterfahren, senden, Quelle loeschen), auf so viele Spalten verteilt, wie nebeneinander passen.

        Die drei Haken der Aufgabe 1 und die Arbeitskopie sind Zwillinge der Haken im Hauptfenster (gleiche Variablen, gleiche
        Befehle): Eine Wahl hier gilt dort und umgekehrt. Die Arbeitskopie wirkt, wo in einen Spielordner eingebaut wird (der
        Weg ueber Aufgabe 1)."""
        g, c, F, pt = self.g, self.c, self.F, self.pt
        rahmen = tk.Frame(quelle, bg=c["bg_main"])
        rahmen.pack(fill="x", pady=(6, 0))
        self.nach_erfolg_rahmen = rahmen
        self.nach_erfolg_haken: "dict[str, object]" = {}
        self.ueberschreiben = g._pw.Checkbutton(rahmen, text=self.t("ps5pkg.overwrite"), variable=self.ueberschreiben_var,
                                                font=(F, pt(9)))
        self.nach_erfolg_haken["ueberschreiben"] = self.ueberschreiben
        # (Name, Text, Variable im Hauptfenster, Befehl dort)
        for name, text, variable, befehl in (
                ("herunterfahren", "main.shutdown_after_success", "shutdown_after_success", "_on_shutdown_setting_changed"),
                ("senden", "main.senden_nach_erfolg", "senden_nach_erfolg_var", "_on_senden_nach_erfolg_changed"),
                ("loeschen", "main.quelle_loeschen", "quelle_loeschen_var", ""),
                ("arbeitskopie", "main.arbeitskopie_vorher", "arbeitskopie_vorher", "_on_arbeitskopie_setting_changed")):
            var = getattr(g, variable, None)
            if var is None:
                continue
            kommando = getattr(g, befehl, None) if befehl else None
            self.nach_erfolg_haken[name] = g._pw.Checkbutton(rahmen, text=g._t(text), variable=var, command=kommando,
                                                            font=(F, pt(9)))
        self._ueberschreiben_zeigen = True
        self._haken_ort: "tuple | None" = None
        self._haken_anordnen(0)         # zunaechst schmal (eine Spalte); das erste <Configure> verteilt sie auf die wirkliche Breite
        rahmen.bind("<Configure>", lambda e: self._haken_anordnen(e.width) if e.width > 1 else None, add="+")

    def _haken_spalten(self, sichtbar: "list[str]", breite: int) -> "list[list[str]]":
        """Verteilt die Haken auf drei, zwei oder eine Spalte - auf so viele, wie in ``breite`` Pixel nebeneinander passen.

        Jede Spalte wird von oben nach unten gefuellt (bei fuenf Haken und drei Spalten 2 + 2 + 1, bei zwei Spalten 3 + 2), die
        Karte bleibt so niedrig wie moeglich. Reicht die Breite fuer zwei Spalten nicht, stehen alle untereinander."""
        haken = self.nach_erfolg_haken
        for n in range(self.HAKEN_SPALTEN_MAX, 1, -1):
            zeilen = -(-len(sichtbar) // n)
            spalten = [sichtbar[i:i + zeilen] for i in range(0, len(sichtbar), zeilen)]
            noetig = sum(max(int(haken[h].winfo_reqwidth()) for h in s) for s in spalten) + self.HAKEN_ABSTAND * (len(spalten) - 1)
            if noetig <= breite:
                return spalten
        return [list(sichtbar)]

    def _haken_anordnen(self, breite: int) -> None:
        """Legt die sichtbaren Haken ins Raster. Reicht die Breite fuer die Spalten nicht, rutschen die letzten nach unten (wie
        ``_optionskaesten_ordnen`` im Hauptfenster): Sonst ragte ein Haken aus der Karte, unsichtbar und nicht anklickbar."""
        haken = getattr(self, "nach_erfolg_haken", {})
        sichtbar = [n for n in self.HAKEN_REIHENFOLGE
                    if n in haken and (n != "ueberschreiben" or getattr(self, "_ueberschreiben_zeigen", True))]
        if not sichtbar:
            return
        try:
            spalten = self._haken_spalten(sichtbar, breite)
            allein = ""
            if self._engste and len(spalten) == 1:      # niedrigster Bildschirm: die langen links, die kurzen rechts
                nach_laenge = sorted(sichtbar, key=lambda n: -int(haken[n].winfo_reqwidth()))
                dicht = self._haken_spalten(nach_laenge, breite)
                if len(dicht) == 1 and len(nach_laenge) > 2:        # (fr, it) der laengste bekommt eine Zeile fuer sich
                    rest = self._haken_spalten(nach_laenge[1:], breite)
                    if len(rest) > 1:
                        allein, dicht = nach_laenge[0], rest
                spalten = [sorted(s, key=sichtbar.index) for s in dicht]
            ort = (allein, *(tuple(s) for s in spalten))
            if ort == getattr(self, "_haken_ort", None):
                return
            self._haken_ort = ort
            for name, h in haken.items():
                if name not in sichtbar:
                    h.grid_remove()
            if allein:
                haken[allein].grid(row=0, column=0, columnspan=len(spalten), sticky="w", padx=0, pady=0)
            for spalte, namen in enumerate(spalten):
                for zeile, name in enumerate(namen, 1 if allein else 0):
                    haken[name].grid(row=zeile, column=spalte, columnspan=1, sticky="w",
                                     padx=(self.HAKEN_ABSTAND if spalte else 0, 0),
                                     pady=((1 if self._knapp else 6) if zeile else 0, 0))
        except tk.TclError as exc:
            logger.debug("Haken nicht anordenbar: %s", exc)

    def _loeschen_vorbereiten(self, art: str, info: "wz.PaketInfo") -> "tuple[bool, dict | None]":
        """Fragt vor dem Start, ob die Quelle nach Erfolg geloescht wird (``_quelle_loeschen_bestaetigen`` der Aufgaben 1 bis 6).

        Returns:
            ``(False, None)``: nichts starten (Abbrechen). Sonst ``(True, None)`` ohne Loeschen oder ``(True, {"quelle", "stempel"})`` -
            der Stempel merkt, wie die Quelle jetzt aussieht: Wer sie waehrend des Laufs aendert, behaelt sie.
        """
        g = self.g
        gewaehlt = getattr(g, "_quelle_loeschen_gewaehlt", None)
        if art not in self.ERGEBNIS_ARTEN or not callable(gewaehlt) or not gewaehlt():
            return True, None
        antwort = g._quelle_loeschen_bestaetigen("pkg_fpkg", info.pfad)
        if antwort is None:
            return False, None
        if not antwort:
            return True, None
        quelle = g._quelle_zum_loeschen(info.pfad)
        return True, {"quelle": quelle, "stempel": quelle_loeschen.stempel_nehmen(quelle)}

    def _nach_erfolg(self, art: str, ergebnis: str, loeschen: "dict | None", befund: bool = False) -> None:
        """Hauptfaden, nach einem Auftrag, der gut ausgegangen ist: Quelle loeschen, Ergebnis senden, herunterfahren.

        Ein Befund der Pruefung zaehlt nicht als Erfolg: Dann bleibt die Quelle, nichts wird gesendet, der Rechner bleibt an.
        Das Loeschen laeuft im Faden (ein Spielordner braucht Sekunden bis Minuten); danach geht der Takt weiter
        (:meth:`_nach_erfolg_weiter`) - der Rechner faehrt nie mitten im Loeschen herunter.
        """
        if befund:
            return
        if loeschen and ergebnis:
            self._nachlauf, self._nachlauf_quelle = True, str(loeschen["quelle"])
            threading.Thread(target=self._quelle_loeschen_lauf, args=(art, ergebnis, loeschen), daemon=True,
                             name="ps5pkg-loeschen").start()
            return
        self._nach_erfolg_weiter(art, ergebnis)

    def _quelle_loeschen_lauf(self, art: str, ergebnis: str, loeschen: dict) -> None:
        """Faden: loescht die Quelle, wenn alles stimmt (``quelle_loeschen.pruefen``); sonst bleibt sie, und das Protokoll sagt warum."""
        g = self.g
        quelle = loeschen["quelle"]
        try:
            grund = (quelle_loeschen.pruefen(quelle, ergebnis, loeschen.get("stempel"))
                     or g._quelle_loeschen_sperre(quelle, ergebnis))
            if grund:
                self._melden(g._t("log.quelle_bleibt", pfad=quelle, grund=g._t("quelle_loeschen.grund." + grund)))
            else:
                self._melden(g._t("log.quelle_wird_geloescht", pfad=quelle))
                haupt = _haupt(g)
                fehler = quelle_loeschen.loeschen(quelle, ordner_loeschen=lambda p: haupt._rmtree_force(p, ignore_errors=False),
                                                  datei_loeschen=file_io.datei_entfernen)
                if fehler == "bleibt":
                    fehler = g._t("quelle_loeschen.grund.bleibt")
                self._melden(g._t("log.quelle_loeschen_fehler", pfad=quelle, fehler=fehler) if fehler
                             else g._t("log.quelle_geloescht", pfad=quelle))
        except Exception as exc:  # noqa: BLE001 - im Zweifel bleibt die Quelle
            logger.exception("Quelle loeschen")
            self._melden(g._t("log.quelle_loeschen_fehler", pfad=quelle, fehler=str(exc)))
        finally:
            with self._sperre:
                self._z["nachlauf"].append((art, ergebnis))

    def _nach_erfolg_weiter(self, art: str, ergebnis: str) -> None:
        """Erfolgsmeldung, Ergebnis an die PS5 senden (nur nach Rueckfrage, und nicht, wenn der Rechner herunterfaehrt - niemand wuerde
        antworten), danach herunterfahren - in der Reihenfolge der Aufgaben 1 bis 6. Ueber Aufgabe 1 (``umwandeln``) hat sie alles
        schon selbst erledigt."""
        g = self.g
        if art == "umwandeln":
            if getattr(g, "_shutdown_nachholen", False):   # ihre Pruefung fiel in das Loeschen oder Raeumen hier
                g._maybe_shutdown_after_task()
            return
        herunterfahren = bool(getattr(g, "_shutdown_after_success_enabled", lambda: False)())
        if not herunterfahren and art in self.MELDUNG_ARTEN:
            self._erfolg_melden()
        senden = getattr(g, "_senden_nach_erfolg_enabled", None)
        if (not herunterfahren and ergebnis and art in ("bauen", "abbild", "extrahieren") and callable(senden) and senden()):
            self._senden_fragen(ergebnis)
        if herunterfahren:
            g._last_task_ok = True                 # ``_should_shutdown_after_task`` liest den Erfolg aus diesem Merker
            g._maybe_shutdown_after_task()

    def _erfolg_melden(self) -> None:
        """Dieselbe Meldung wie nach einem Lauf der Aufgaben 1 bis 6: Titel "Erfolg", Text "Vorgang erfolgreich abgeschlossen!".

        Beim Herunterfahren entfaellt sie (der Aufrufer prueft das): Sie wartete auf eine Bestaetigung, die niemand gibt - der Sinn
        des Hakens ist ja, den Rechner unbeaufsichtigt zu lassen. Der Erfolg steht dann in der Statuszeile und im Protokoll.
        """
        g = self.g
        messagebox.showinfo(g._t("dialog.title.success"), g._t("dialog.msg.task_completed_successfully"), parent=self.win)

    def _senden_fragen(self, ergebnis: str) -> None:
        """Dieselbe Rueckfrage wie nach einem Lauf der Aufgaben 1 bis 6 (``_nach_erfolg_senden_fragen``), dann Senden."""
        g = self.g
        name = os.path.basename(os.path.normpath(ergebnis))
        if not messagebox.askyesno(g._t("dialog.title.nach_erfolg_senden"), g._t("dialog.msg.nach_erfolg_senden_frage", name=name),
                                   parent=self.win):
            return
        g._nach_erfolg_senden_starten([ergebnis])

    def _staging_raeumen(self) -> None:
        haupt = _haupt(self.g)
        for ordner in self._staging:
            if os.path.isdir(ordner):
                try:
                    haupt._rmtree_force(ordner, ignore_errors=True)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Entpackordner %s nicht entfernbar: %s", ordner, exc)
        self._staging = [o for o in self._staging if os.path.isdir(o)]

    # ------------------------------------------------------------------
    # Schliessen
    # ------------------------------------------------------------------
    def _schliessen(self) -> None:
        if self._job is not None or self._uebergabe is not None:
            if not messagebox.askyesno(self.t("ps5pkg.window_title"), self.t("ps5pkg.close_running"), parent=self.win):
                return
            self._abbruch = True
        self.win.destroy()

    def _bei_zerstoerung(self, ereignis) -> None:
        if ereignis.widget is not self.win:
            return
        self._schliesst = True
        self._abbruch = True
        if self._job is not None:
            # Der Arbeitsfaden haengt womoeglich im Lesen der Werkzeugausgabe - der Prozess muss sofort enden.
            wz.alle_beenden()
        if self._takt_id is not None:
            try:
                self.win.after_cancel(self._takt_id)
            except tk.TclError:
                pass
        if self._uebergabe is None:
            self._staging_raeumen()
        dialog = getattr(self, optionen_ui.DIALOG_ATTRIBUT, None)
        if dialog is not None:
            dialog.schliessen()
        self._cover = None
        # Dazu die Cover-Ordner gelesener Pakete, die der Takt noch nicht uebernommen hatte (``_z["gelesen"]``) - ein Lesen, das
        # erst nach diesem Punkt endet, raeumt seine selbst (``_lesen_starten``).
        with self._sperre:
            liegen_geblieben = [i.arbeit for fertig, _waehlen in self._z["gelesen"] for i in fertig if getattr(i, "arbeit", "")]
            self._z["gelesen"] = []
            # Ebenso die neu gelesene Quelle eines fertigen Auftrags "wiederherstellen", den der Takt nicht mehr abgeholt hat.
            ende = self._z.get("fertig")
            neu = ende.get("neu") if isinstance(ende, dict) else None
            if neu is not None and getattr(neu, "arbeit", ""):
                liegen_geblieben.append(neu.arbeit)
        self._cover_ordner_entfernen(list(self._cover_ordner) + liegen_geblieben)
        if getattr(self.g, FENSTER_ATTRIBUT, None) is self:
            setattr(self.g, FENSTER_ATTRIBUT, None)

    def _cover_ordner_entfernen(self, ordner_liste: "list[str]") -> None:
        """Entfernt die Cover-Ordner (``ps5conv_pkgcover_*``) gelesener Pakete; auch aus dem Lesefaden gerufen (nur Dateisystem)."""
        for ordner in ordner_liste:
            try:
                _haupt(self.g)._rmtree_force(ordner, ignore_errors=True)
            except Exception as exc:  # noqa: BLE001 - ein Rest raeumt die Startpflege
                logger.debug("Cover-Ordner %s nicht entfernbar: %s", ordner, exc)


def spielinfo_knopf_setzen(gui, frei: bool, pfad: str = "") -> None:
    """Gibt den Knopf "Spiel Info - Updates & Patches" der Seitenleiste frei oder sperrt ihn, solange Aufgabe 7 ein Spiel zeigt.

    Bei den Aufgaben 1 bis 6 schaltet ihn das Programm selbst, sobald das Quellfeld eine gueltige Quelle nennt. Aufgabe 7 hat
    dieses Feld nicht - die Seite liest ihr Spiel selbst und merkt es sich in ``_pkg_spielinfo_da``, damit auch eine spaetere
    Neuberechnung (Wechsel der Aufgabe, der Sprache ...) den Knopf nicht wieder sperrt (``_on_source_path_changed``).

    ``pfad``: das Spiel, das die Seite zeigt (``_pkg_spielinfo_pfad``). Die Info-Box und die Zeilen ueber dem Cover lesen die
    Quelle daraus statt aus dem Quellfeld der Aufgaben 1 bis 6 (``_anzeige_quelle``), das hier leer oder veraltet ist."""
    try:
        gui._pkg_spielinfo_da = bool(frei)
        gui._pkg_spielinfo_pfad = str(pfad or "") if frei else ""
        knopf = getattr(gui, "info_toggle_btn", None)
        if knopf is not None:
            knopf.config(state=tk.NORMAL if frei else tk.DISABLED)
    except tk.TclError as exc:
        logger.debug("Knopf Spiel Info nicht schaltbar: %s", exc)


def spielinfo_zuruecksetzen(gui) -> None:
    """Nimmt die Angaben dieser Seite aus Seitenleiste und Info-Box und laesst das Programm die Quelle der gewaehlten
    Aufgabe neu lesen (derselbe Weg wie bei einem Wechsel der Quelle)."""
    spielinfo_knopf_setzen(gui, False)
    try:
        gui._last_preview_ctx = None
        gui._on_source_path_changed()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Spiel Info nicht zuruecksetzbar: %s", exc)


def oeffnen(gui, schrift: str, mono: str, pt: Callable[[int], int], vorgabe: str = "",
            *, master: "tk.Misc | None" = None, karte_bauer: "Callable | None" = None,
            quelle_bauer: "Callable | None" = None) -> Ps5PkgFenster:
    """Gibt die Seite zurueck - einmalig gebaut, danach immer dieselbe (mit der neuen Vorgabe, falls es eine gibt).

    ``master``: wohin die Seite (einmalig) gebaut wird, siehe :func:`ps5_validator.ui.ps4_dump_image.oeffnen`.
    """
    vorhanden = getattr(gui, FENSTER_ATTRIBUT, None)
    if vorhanden is not None:
        try:
            if vorhanden.win.winfo_exists():
                if vorgabe:
                    vorhanden._pakete_hinzufuegen([p for p in vorgabe.split(os.pathsep) if p.strip()], waehlen=True)
                return vorhanden
        except tk.TclError:
            pass
    fenster = Ps5PkgFenster(gui, schrift, mono, pt, vorgabe, master=master, karte_bauer=karte_bauer,
                            quelle_bauer=quelle_bauer)
    setattr(gui, FENSTER_ATTRIBUT, fenster)
    return fenster
