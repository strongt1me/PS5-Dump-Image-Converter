# -*- coding: utf-8 -*-
"""Die Huelle um die Befehlszeile von **Dump Forge** (``ps5-dump-forge``) - der dritte, waehlbare Paketersteller.

Auftrag (Nutzer, 16.11.2026): ``.ffpkg``, ``.ffpfsc``, ``.ffpfs``, ``.exfat`` und Dump-Ordner sollen im Bereich
"PKG / FPKG" in ein PKG (FPKG) umgewandelt werden - "1:1 so wie bei der aktuellsten Version von Dump Forge". Dieses
Modul ruft darum Forge selbst auf, statt seinen Weg nachzubauen: ``ps5-dump-forge convert <Quelle> --to pkg`` liest
die Quelle ueber seinen Lesebaum (ohne Zwischenordner, auch das Abbild in einer ``.ffpfsc``), baut das Debug-Paket,
liest es zurueck und prueft es.

Dump Forge (quer3q, GPL-3.0-or-later) liegt als fertige Befehlszeile je Plattform unter
``Dump-Forge-CLI/<Plattform>/`` (Windows und Linux je x64 und arm64, macOS seit Forge 0.6.0 je Architektur statt universal;
Quelle, Fassung und Pruefsummen in ``Dump-Forge-CLI/README.md``). Forge schreibt den Fortschritt als **eine JSON-Zeile je Ereignis** auf stdout
(``{"kind": "stages"|"progress"|"log"|"done", ...}``) und eine Kurzfassung fuer Menschen auf stderr; beides kommt hier
ueber :func:`ps5_validator.utils.ps5_pkg_werkzeug.laufen` an (gleiche Abbruch-, Fenster- und Aufraeumregeln wie bei
den anderen Werkzeugen).

Das Modul kennt keine Oberflaeche: Der Fortschritt geht als ``(Prozent, Stufe)`` an das Fenster, das die Stufe uebersetzt.
Forges englische Protokollzeilen, Fehlertexte und Befunde gibt es seit 28.12.2026 in der Sprache des Programms - das Fenster ruft
dafuer :func:`zeile_verstaendlich`, :func:`fehler_verstaendlich` und :func:`befund_verstaendlich` (Tabellen in
:mod:`forge_meldungen`); ein Wortlaut, den die Tabellen nicht kennen, bleibt, wie Forge ihn schreibt.
"""
from __future__ import annotations

import base64
import binascii
import json
import logging
import os
import platform
import re
import stat
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Iterable

from . import forge_meldungen
from . import konsole_ftp
from . import param_check
from . import playgo_paketbau
from . import programm_sdk
from . import ps5_pkg_werkzeug as wz
from .plattform import temp_ordner_anlegen
#: Die Abbildformate, die Forge als Quelle liest, nach Endung (klein) - der Wert ist Forges eigener Formatname.
from .pkg_plattform import ENDUNGEN_ABBILD, quelle_ist_ps4

logger = logging.getLogger(__name__)

#: Ordner im Projekt (und im Bau), darin je Plattform ein Unterordner.
ORDNER = "Dump-Forge-CLI"

#: Forges Kompressionsstufen fuer ``--to pkg`` (``--kraken``), die erste ist die Vorgabe dieses Programms (es reicht die Stufe
#: immer mit). Forge selbst nimmt seit 0.6.2 am Rechner "smallest" (laut Hilfetext Sonys Stufe 7 am naechsten), auf der PS5 "fast";
#: bis 0.6.1 war "fast" auch Forges Vorgabe.
KRAKEN_STUFEN = ("fast", "balanced", "smallest", "stored")

#: Der Teil der Werkzeugausgabe, der ein Ereignis ist (die menschenlesbare Fassung beginnt nie so).
_EREIGNIS_ANFANG = '{"kind"'

#: Von diesen Protokollzeilen Forges kommen bei grossen Spielen hunderte gleichartige - es werden so viele gezeigt,
#: der Rest wird gezaehlt und am Ende als eine Zeile gemeldet (gemessen an einem Spiel mit 72 Dateien: 14 + 13 Zeilen).
_GRUPPEN = ("fpkg: leaving out ", "fpkg: repairing ")
_GRUPPE_ZEIGEN = 5

#: Forges Zeilen zu den PlayGo-Chunks eines Pakets (seit 0.6.2, Forge-Issue #87, Vendor-Patch 0027). Fragt ein Spiel PlayGo nach
#: einer Chunk-ID, die das Paket nicht hat, wartet es an der Konsole ewig auf einen "Download" (Forum 14.12.2026: Pakete von Resident
#: Evil Village und Alan Wake, als Ordner liefen beide). Gemessen 14.12.2026 an einem Testspiel, dessen ``sce_sys/playgo-chunkdefs.xml``
#: Chunk-ID 5 nennt: Forge 0.6.4 schreibt "fpkg: PlayGo: 6 chunks, from the chunk ids the game's files name" und eine Chunk-Tabelle
#: (``plgx``) mit 6 Chunks ins Paket, 0.6.0 (wie 0.6.1 bis Programm v2.0.5) keine Zeile und 1 Chunk. Bekommt das Paket weniger Chunks,
#: als das Spiel nutzt (hoechstens 255, nicht mehr als 64-KiB-Einheiten), schreibt Forge die Warnung - das Programm uebersetzt beide
#: (:func:`zeile_verstaendlich`) und wiederholt die Warnung nach dem Bau (:func:`playgo_warnung`).
PLAYGO_CHUNKS = re.compile(r"^(?:\w+: )?PlayGo: (?P<n>\d+) chunks, from the chunk ids the game's files name$")
PLAYGO_ZU_WENIG = re.compile(r"^(?:\w+: )?warning: the game uses (?P<spiel>\d+) PlayGo chunks; the package gets (?P<paket>\d+)$")

#: Forges Zeilen zur eigenen PlayGo-Aufteilung des Spiels (seit 0.7.3, ``build.rs``): Bringt der Dump ``playgo-chunk.dat``,
#: ``playgo-hash-table.dat`` und ``playgo-ficm.dat`` mit und ordnet die Dateiliste mindestens 90 % der Daten zu, behaelt das Paket Chunks,
#: Sprachen und Szenarien des Spiels samt der Zuordnung jeder Datei; sonst legt Forge wie bisher eine eigene Aufteilung an und nennt den
#: Grund. Gemessen 28.12.2026 an einem Testspiel mit 4 Chunks: 0.7.2 verwarf die Tabellen, 0.7.3 behaelt sie.
#: Fehlen dem Dump nur Hash-Tabelle oder Dateiliste, traegt das Paket trotzdem die Chunk-Zahl aus ``playgo-chunk.dat`` (gemessen am selben
#: Tag: 4, obwohl kein Dateiname einen Chunk nennt) - nur die Zuordnung Datei -> Chunk legt Forge dann selbst an. Der Mangel, den Sonys
#: Tabelle behebt (ein Chunk statt mehrerer, :func:`_paket_nur_ein_chunk`), tritt dort nicht auf; die Frage danach gilt nur dem Dump ganz
#: ohne Tabelle. Ob ein Spiel an der Konsole auf Forges Zuordnung anders reagiert als auf die eigene, ist nicht gemessen.
PLAYGO_EIGEN = re.compile(r"^(?:\w+: )?PlayGo: keeping the game's own layout: (?P<n>\d+) chunks, (?P<szenarien>\d+) scenarios; "
                          r"(?P<da>\d+) of (?P<alle>\d+) files placed from playgo-ficm\.dat$")
PLAYGO_EIGEN_NICHT = re.compile(r"^(?:\w+: )?PlayGo: the game's own layout is not kept \((?P<grund>.+)\); building the generated layout$")
PLAYGO_OHNE_ZUORDNUNG = re.compile(r"^(?:\w+: )?PlayGo: (?P<n>\d+) file\(s\) not in the game's file map went to chunk 0: (?P<liste>.+)$")
PLAYGO_LEER = re.compile(r"^(?:\w+: )?PlayGo: (?P<n>\d+) chunk\(s\) hold no data in this dump and stay empty: (?P<liste>.+)$")
#: Die Gruende dafuer stehen seit 28.12.2026 in ``forge_meldungen`` (gemessen etwa "playgo-ficm.dat puts every file in chunk 0",
#: "playgo-hash-table.dat is damaged"); ein unbekannter bleibt, wie Forge ihn schreibt.

#: Forge signiert unsignierte Programme selbst - bei PS5-Spielen seit 0.5.4, bei PS4-Spielen seit 0.7.3 - und laesst beim PS4-Paket die
#: Kopien eines Dumpers weg (``convert.rs``). Bis 0.7.2 tat und meldete das bei PS4 das Programm (:mod:`ps4_paket_signieren`).
SIGNIERT = re.compile(r"^fself: signing (?P<n>\d+) unsigned executables: (?P<liste>.+?)(?: and (?P<mehr>\d+) more)?$")
DUMPER_KOPIEN = re.compile(r"^PS4: leaving out decrypted/: (?P<n>\d+) files, a dumper's unsigned copies$")

#: Forge lehnt einen PS4-Ordner oder ein Abbild ab, dessen ``param.sfo`` ein Update nennt (CATEGORY ``gp``). Seit 0.7.3 gibt es dafuer
#: ``--whole-game`` ("das ganze Spiel mit eingespieltem Update"); das Programm setzt den Schalter nicht.
PS4_UPDATE_ALLEIN = "a PS4 update holds only the files it changed"

#: Forges Zeilen zu ``convert --restore-metadata`` (``metadata.rs``, Forge 0.6.4; Forum 14.12.2026, Nutzerwunsch "Weg 1 einbauen"). Einem Dump
#: fehlt die PlayGo-Tabelle meist, weil sie in Sonys Paket-Metadaten liegt. Mit der Option holt Forge die ``sce_sys``-Dateien derselben Fassung
#: von Sonys Update-Server (``param.json`` -> ``versionFileUri``, nur das Metadatenstueck), darunter ``playgo-chunk.dat``; der Bau nimmt dann
#: deren Chunk-Zahl (``playgo::chunks_for_game``: "the count its own playgo-chunk.dat declares"). Scheitert es, baut Forge wie bisher
#: ("warning: metadata not restored, building the game as it is: <Grund>").
METADATEN_GEHOLT = re.compile(r"^(?:\w+: )?metadata: the output gets Sony's (?P<n>\d+) files? \([^)]*\): (?P<namen>.+)$")
METADATEN_NICHT = re.compile(r"^(?:\w+: )?warning: metadata not restored, building the game as it is: (?P<grund>.+)$")
METADATEN_GLEICH = re.compile(r"^(?:\w+: )?metadata: nothing to restore\b")

#: So heisst Sonys Chunk-Tabelle in Forges Liste der geholten Dateien.
METADATEN_TABELLE = "sce_sys/playgo-chunk.dat"

_Zeile = Callable[[str], None]
_Abbruch = Callable[[], bool]


def unterordner() -> str:
    """Die Plattform dieses Rechners, wie die Ordner unter ``Dump-Forge-CLI`` heissen; ``""``, wenn es keine gibt.

    Windows = ``win-x64``, auf einem ARM-Rechner ``win-arm64`` - auch mit einem x64-Python bzw. der x64-EXE: Python 3.14 liest die
    Architektur ueber WMI (``platform._get_machine_win32``, "WOW64 processes mask the native architecture") und meldet dort ``ARM64``.
    Gesucht wird deshalb in :func:`unterordner_reihe` (arm64, dann x64);
    macOS auf Apple Silicon = ``macos-arm64``, auf Intel = ``macos-x64`` (seit Forge 0.6.0 liefert der Autor je Architektur eine
    Datei, vorher eine gemeinsame ``macos-universal``); Linux auf x86-64 = ``linux-x64``, auf arm64 = ``linux-arm64`` (beide
    statisch gebunden).
    """
    arm = platform.machine().lower() in ("arm64", "aarch64")
    if sys.platform == "win32":
        return "win-arm64" if arm else "win-x64"
    if sys.platform == "darwin":
        return "macos-arm64" if arm else "macos-x64"
    if platform.machine().lower() in ("x86_64", "amd64"):
        return "linux-x64"
    return "linux-arm64" if arm else ""


def unterordner_reihe() -> tuple[str, ...]:
    """Die Unterordner in der Suchreihenfolge: Windows arm64 fuehrt auch die x64-Fassung aus (Emulation) - fehlt die native (die
    Windows-EXE buendelt nur ``win-x64``), gilt diese. Ohne Plattform leer."""
    unter = unterordner()
    if not unter:
        return ()
    return (unter, "win-x64") if unter == "win-arm64" else (unter,)


def dateiname() -> str:
    return "ps5-dump-forge.exe" if sys.platform == "win32" else "ps5-dump-forge"


def werkzeug_suchen(wurzeln: "list[str] | None" = None) -> str:
    """Pfad zur Befehlszeile (``.exe`` unter Windows), sonst ``""`` - derselbe Suchweg wie bei ``ffpfsc-pkg-tool``."""
    for ordner in unterordner_reihe():
        for wurzel in wurzeln or []:
            kandidat = os.path.join(wurzel, ORDNER, ordner, dateiname())
            if os.path.isfile(kandidat):
                return kandidat
    return ""


#: So viele Bytes darf der Name einer Ausgabe ohne Endung haben, sonst haengt ShadowMount+ sie nicht ein und Forge
#: lehnt den Namen ab (``preflight::stem_limit``; auch fuer ``.pkg``).
STAMM_GRENZE = 63


def stamm_kuerzen(dateiname: str, grenze: int = STAMM_GRENZE) -> str:
    """Kuerzt den Namen ohne Endung auf ``grenze`` Bytes (UTF-8, an einer Zeichengrenze, ohne Leerzeichen und Punkte am Ende)."""
    stamm, endung = os.path.splitext(str(dateiname))
    kurz = stamm.encode("utf-8")[:max(1, int(grenze))].decode("utf-8", errors="ignore").rstrip(" .")
    return (kurz or "Spiel") + endung


def ist_paket(pfad: str) -> bool:
    """Ein ``.pkg`` (Datei): Forge liest es im Strom (``inspect``, ``convert``), ohne etwas zu entpacken."""
    return os.path.splitext(str(pfad))[1].lower() == ".pkg" and os.path.isfile(str(pfad))


def abbild_art(pfad: str) -> str:
    """Forges Formatname (``ffpkg``, ``ffpfsc``, ``ffpfs``, ``exfat``) einer Abbilddatei nach der Endung, sonst ``""``."""
    return ENDUNGEN_ABBILD.get(os.path.splitext(str(pfad))[1].lower(), "")


def ist_abbild(pfad: str) -> bool:
    return bool(abbild_art(pfad)) and os.path.isfile(pfad)


# ---------------------------------------------------------------------------------------------------------------- lesen
def _cover_schreiben(daten_url: str, ordner: str) -> str:
    """Schreibt Forges Cover (``data:image/png;base64,...``) als ``icon0.png`` in ``ordner``; ``""``, wenn keins brauchbar."""
    if not isinstance(daten_url, str) or not daten_url.startswith("data:image/png;base64,"):
        return ""
    try:
        png = base64.b64decode(daten_url.split(",", 1)[1], validate=False)
    except (binascii.Error, ValueError):
        return ""
    if not png.startswith(b"\x89PNG"):
        return ""
    pfad = os.path.join(ordner, "icon0.png")
    try:
        with open(pfad, "wb") as f:
            f.write(png)
    except OSError:
        return ""
    return pfad


def inspect_daten(werkzeug: str, pfad: str, *, abbruch: "_Abbruch | None" = None, popen_extra: "dict | None" = None,
                  vorspann: "tuple[str, ...]" = ()) -> dict:
    """``inspect <Quelle> --json``: Forges Beschreibung eines Abbilds oder Spielordners als Woerterbuch.

    Raises:
        wz.Fehler: die Befehlszeile laesst sich nicht starten, liest die Quelle nicht oder antwortet nicht mit JSON.
    """
    rc, aus = wz.laufen(werkzeug, [*vorspann, "inspect", pfad, "--json"], abbruch=abbruch, popen_extra=popen_extra,
                        einzug=True)                 # die Folgezeilen eines Fehlers sind nur am Einzug zu erkennen
    if rc == -1:
        raise wz.Fehler("abgebrochen")
    if rc != 0:
        raise wz.Fehler(_fehlertext(aus))
    return wz._json_aus(aus)  # noqa: SLF001 - dieselbe Aufbereitung wie bei ffpfsc-pkg-tool


def eigener_passcode(werkzeug: str, pfad: str, *, abbruch: "_Abbruch | None" = None, popen_extra: "dict | None" = None) -> bool:
    """Weist Dump Forge das Paket ab, weil es nicht mit dem Standard-Passcode gebaut ist? Die Befehlszeile hat keinen Schalter dafuer."""
    try:
        inspect_daten(werkzeug, pfad, abbruch=abbruch, popen_extra=popen_extra)
    except wz.Fehler as exc:
        return wz.passcode_passt_nicht(str(exc))
    return False


def braucht_ampr(daten: dict) -> "bool | None":
    """Braucht das Spiel AMPR EMU - und bringt keinen mit? Nach Forges ``inspect``-Antwort.

    ``True``: Die ``eboot.bin`` importiert ``libSceAmpr`` (``lz4.imports_ampr``), und weder eine Laufzeit
    (``lz4.runtime``) noch ein Emulator namens AMPR liegt im Spiel. ``False``: kein Import oder ein Emulator ist da.
    ``None``: Die Antwort sagt dazu nichts (kein Schluessel ``lz4`` - eine aeltere Befehlszeile), dann nichts raten.

    Gemessen (16.11.2026) an Arcade Game Zone: ohne Einbau ``imports_ampr`` wahr, ``runtime`` "none", ``emulators``
    leer; mit AMPR EMU ``runtime`` "other" und ``emulators`` mit ``fakelib/libSceAmpr.sprx`` (Name "AMPR"). Ein Spiel
    ohne Import (Jobee's Lair) hat ``lz4`` gleich ``null``.
    """
    if not isinstance(daten, dict) or "lz4" not in daten:
        return None
    lz4 = daten.get("lz4")
    if not isinstance(lz4, dict) or lz4.get("imports_ampr") is not True:
        return False
    if str(lz4.get("runtime") or "none").strip().lower() != "none":
        return False
    for emulator in daten.get("emulators") or []:
        if not isinstance(emulator, dict):
            continue
        if (str(emulator.get("name", "")).strip().lower() == "ampr"
                or str(emulator.get("path", "")).strip().lower().endswith("libsceampr.sprx")):
            return False
    return True


def ampr_bedarf(werkzeug: str, pfad: str, *, abbruch: "_Abbruch | None" = None, popen_extra: "dict | None" = None,
                vorspann: "tuple[str, ...]" = ()) -> "bool | None":
    """Liest die Quelle mit ``inspect`` und sagt, ob AMPR EMU fehlt (:func:`braucht_ampr`); ``None``, wenn nicht lesbar.

    Kein Fehler dringt nach aussen: Es ist eine Hilfe vor dem Lauf, kein Hindernis (auch ein Abbruch ergibt ``None``).
    """
    try:
        return braucht_ampr(inspect_daten(werkzeug, pfad, abbruch=abbruch, popen_extra=popen_extra, vorspann=vorspann))
    except wz.Fehler:
        return None


#: Dateien, mit denen ein Titel PlayGo-Inhalte erklaert (wie ``PS5ConverterGUI._PLAYGO_MERKMALE``; ein Test haelt beide gleich).
PLAYGO_MERKMALE = ("sce_sys/playgo-scenario.json", "sce_sys/playgo-chunk.dat", "sce_sys/playgo_chunk.dat")

#: Woraus Dump Forge (seit 0.6.2) die Zahl der PlayGo-Chunks eines Pakets nimmt - der groesste Wert zaehlt (Forge 0.6.4, ``build.rs``
#: und ``playgo.rs``): die eigene Tabelle des Spiels nur unter genau ``sce_sys/playgo-chunk.dat``, die Chunk-IDs in
#: ``playgo-chunkdefs.xml`` und ``titlechunks.json`` in ``sce_sys/`` oder im Hauptordner, und Unreals Paks ``pakchunk<N>...`` an jeder
#: Stelle mit der hoechsten Nummer + 1 (``pakchunk0`` allein ergibt also auch nur einen Chunk). Hat ein Spiel nichts davon, bekommt sein
#: Paket genau einen Chunk - gemessen 14.12.2026 mit 0.6.4 an einem Testspiel ohne diese Dateien: zwei ``plgx``-Tabellen mit je
#: 1 Chunk, weder eine Zeile noch eine Warnung von Forge. Fragt das Spiel PlayGo nach einem anderen Chunk, wartet es an der Konsole auf
#: einen "Download" (Forum 14.12.2026: Resident Evil Village, als Ordner lief es; der Bericht sagte "kein PlayGo-Inhalt in der Quelle -
#: nichts noetig"). Die Pfade relativ zum Spielordner, klein geschrieben, wie Forges ``inspect`` sie liefert.
PLAYGO_TABELLEN = ("sce_sys/playgo-chunk.dat", "sce_sys/playgo-chunkdefs.xml", "playgo-chunkdefs.xml", "sce_sys/titlechunks.json",
                   "titlechunks.json")
_UNREAL_PAKS = re.compile(r"^pakchunk(?P<n>\d+).*\.(?:pak|utoc|ucas)$")

#: Ab dieser Hauptversion der Konsole zaehlt die Firmware der ``param.json`` (``requiredSystemSoftwareVersion``) nicht als Hindernis:
#: gemessen am 05.12.2026 an FW 12.00 (``QuellFakten.verlangt_teile``). Darunter rechnet ``QuellFakten.verlangt_fuer`` sie wieder mit.
PARAM_FIRMWARE_FREI_AB = 12


def ordner_stempel(pfad: str) -> tuple:
    """Woran ein Spielordner zu erkennen ist, der sich seit dem Lesen geaendert hat: Name, Groesse und Zeit der Dateien im Stamm,
    in ``sce_sys`` und in ``fakelib`` (dort stehen PlayGo-Tabelle, ``param.json`` und die Emulatoren), dazu die Namen der Ordner im
    Stamm (Asset-Packs). Die Spieldaten darunter zaehlen nicht - ein ganzer Durchgang dauerte so lange wie ``inspect`` selbst.
    Ein leerer Ordner und ein nicht lesbarer ergeben einen Stempel, der zu keinem Spiel passt.
    """
    eintraege: list[tuple] = [("", "", 0, 0)]
    for unter in ("", "sce_sys", "fakelib"):
        ordner = os.path.join(pfad, unter) if unter else pfad
        try:
            namen = sorted(os.listdir(ordner))
        except OSError:
            continue
        for name in namen:
            try:
                st = os.stat(os.path.join(ordner, name))
            except OSError:
                continue
            datei = stat.S_ISREG(st.st_mode)
            eintraege.append((unter, name, st.st_size if datei else -1, st.st_mtime_ns if datei else 0))
    return tuple(eintraege)


@dataclass
class QuellFakten:
    """Was Forges ``inspect`` ueber eine Quelle sagt, soweit die Rueckfragen des Programms es brauchen.

    Eine Antwort von Forge versorgt AMPR EMU (inklusive der NG-Packs), DLC EMU und PlayGo gemeinsam - auch fuer ein
    ``.ffpkg``, das die eigene Dateiliste des Programms nicht lesen kann.
    """

    #: Die ``eboot.bin`` laedt ``libSceAmpr``.
    ampr_importiert: bool = False
    #: ``True``: AMPR EMU wird gebraucht und liegt nicht im Spiel (:func:`braucht_ampr`); ``None``: nicht zu sagen.
    ampr_fehlt: "bool | None" = None
    #: ``""`` (ungepackt), ``"lz4"`` (``ampr_assets``-Packs) oder ``"zstd"`` (``ampr_zstd``-Packs).
    gepackt: str = ""
    #: Forges Name der Laufzeit in ``fakelib/libSceAmpr.sprx``: ``none``, ``other``, ``zstd`` (ampr-emu-ng) usw.
    laufzeit: str = ""
    #: Die Fassung dieser Laufzeit (Forges ``lz4.runtime_version``, ``"0.5.0"``), sonst ``""``.
    laufzeit_version: str = ""
    #: Forges ``lz4.shipped_runtime_version`` (``"0.4.2.1"``): bis 0.5.7 die Fassung, die es bei einem Austausch einsetzte; seit 0.6.0
    #: veraltet (Forge setzt ampr-emu-ng ein, :func:`quellbericht.laufzeit_neu_name`).
    laufzeit_neu: str = ""
    #: Was Forge bei einer einfachen Umwandlung mit der Laufzeit tut (``lz4.runtime_action``): ``install``, ``replace`` oder ``keep``;
    #: ``""`` = Forge sagt es nicht (aeltere Befehlszeile oder ein Spiel ohne ``libSceAmpr``-Import).
    laufzeit_aktion: str = ""
    #: Was Forge beim **Paketbau** mit der Laufzeit tut (``lz4.pkg_runtime_action``, seit Forge 0.6.0): ``omit`` = ein ``.pkg`` traegt
    #: keine AMPR-Laufzeit, die im Spiel bleibt draussen. ``""`` = Forge sagt es nicht (bis 0.5.7; dort galt ``runtime_action``).
    laufzeit_aktion_paket: str = ""
    #: Die Emulatoren in ``fakelib/`` (Namen klein): ``ampr``, ``dlc``, ``playgo``, ``other``.
    emulatoren: tuple = ()
    #: Das Spiel traegt Zusatzinhalte (Forges ``dlcs``) ...
    dlc_vorhanden: bool = False
    #: ... und DLC EMU meldet sie schon (Emulator DLC oder ein Eintrag in ``dlc_emu.ini``).
    dlc_emuliert: bool = False
    #: Woran Forge das erste DLC erkannt hat (sein Ordner, sonst die Content-ID) - fuer die Rueckfrage.
    dlc_merkmal: str = ""
    #: Das erste PlayGo-Merkmal unter den Dateien (``sce_sys/playgo-scenario.json`` usw.), sonst ``""`` - auch dann, wenn die Dateien nur
    #: vom Paketbau stammen (:mod:`playgo_paketbau`). Bei einem ``.pkg`` zaehlt, was das Spiel in dessen Metadaten hinterlassen hat.
    playgo_merkmal: str = ""
    #: Die PlayGo-Dateien der Quelle stammen nur vom Paketbau und sagen nichts ueber das Spiel (:attr:`playgo_paketbau.Befund.nur_paketbau`).
    playgo_nur_paketbau: bool = False
    #: Ein Paket dieses Spiels bekaeme von Dump Forge nur einen PlayGo-Chunk: keine PlayGo-Tabelle, keine Chunk-IDs, kein Unreal-Pak
    #: ab ``pakchunk1`` (:data:`PLAYGO_TABELLEN`). ``False`` auch, wenn Forge keine Dateiliste liefert - dann ist es nicht zu sagen.
    paket_ein_chunk: bool = False
    #: Die Datei, in der das Spiel Chunk-IDs nennt, ohne eigene Tabelle (``playgo-chunkdefs.xml``, ``titlechunks.json``), sonst ``""``.
    chunk_angaben: str = ""
    #: Die Quelle ist ein PS4-Spiel: AMPR EMU, PlayGo, DLC EMU und BACKPORT gelten dafuer nicht (``pkg_plattform.quelle_ist_ps4``).
    ps4: bool = False
    #: Die Angaben der ``param.json``: ``sdkVersion`` und ``requiredSystemSoftwareVersion`` (Forge: ``"7.00"``, ``"9.60"``) - nicht das SDK
    #: der Programme (das steht in ``eboot_sdk``, ``module_sdk``, ``backport_firmware``).
    sdk: str = ""
    firmware: str = ""
    #: Das Spiel traegt schon einen Backport: Ersatzbibliotheken in ``fakelib/`` (Forge: ``backport``). Nicht ``backport_firmware``: Forge
    #: setzt es, sobald irgendeine Datei in ``fakelib/`` liegt, auch bei einem Spiel nur mit AMPR EMU, PlayGo oder DLC EMU dort
    #: (gemessen 18.11.2026: ``backport`` leer, ``backport_firmware`` "2.00"; Forges eigene Ausgabe wertet nur ``backport``).
    backport_vorhanden: bool = False
    #: Forges ``backport_firmware``: das hoechste SDK der Programme (``eboot.bin``, ``.prx``/``.sprx``), ``"7.00"`` - nur bei einem Spiel mit
    #: ``fakelib/``-Ordner, sonst ``""``. Ohne diesen Ordner nennt Forge es nicht.
    backport_firmware: str = ""
    #: Das SDK der ``eboot.bin``, vom Programm selbst gelesen (``programm_sdk``: Spielordner, ``.ffpkg``, ``.exfat``, ``.ffpfs``,
    #: ``.ffpfsc``, ``.pkg``); ``""``: nicht zu lesen (ein ``.pkg`` als Verkaufsfassung, mit fremdem Passcode oder einem anderen Verfahren).
    eboot_sdk: str = ""
    #: Das hoechste SDK der Module in ``sce_module`` (``programm_sdk.module_sdk_im_ordner``), nur bei einem Spielordner, sonst ``""``.
    #: Ohne es galt ein halb herabgesetztes Spiel (eboot.bin schon herabgesetzt, die Module noch nicht) als "schon eingebaut".
    module_sdk: str = ""
    #: Forge sah nur ein eingepacktes Abbild (:func:`_nur_huelle`): Zu AMPR EMU, Packs, PlayGo und DLC ist nichts bekannt, die Felder stehen
    #: auf "nichts gefunden". Nur ``eboot_sdk`` gilt - das liest das Programm durch die Huelle hindurch.
    nur_huelle: bool = False

    @property
    def programme_sdk(self) -> str:
        """Das hoechste SDK der Programme, soweit bekannt: ``eboot_sdk``, ``module_sdk`` und Forges ``backport_firmware``; ``""``, wenn
        keins bekannt ist.

        Das prueft die Konsole beim Start - nicht die Angaben der ``param.json``.
        """
        bekannt = [(t, text) for text in (self.eboot_sdk, self.module_sdk, self.backport_firmware)
                   for t in (_teile(text),) if t and t[0] > 0]
        return max(bekannt)[1] if bekannt else ""

    @property
    def programme_gemessen(self) -> bool:
        """Das SDK der Programme ist gelesen: die ``eboot.bin`` selbst oder Forges ``backport_firmware`` (alle Programme).

        ``module_sdk`` allein zaehlt nicht - es sieht nur ``sce_module``.
        """
        return any(t and t[0] > 0 for t in (_teile(self.eboot_sdk), _teile(self.backport_firmware)))

    @property
    def herabgesetzt(self) -> bool:
        """Die Programme tragen ein niedrigeres SDK, als die ``param.json`` angibt: Ein Backport hat sie herabgesetzt.

        Gemessen an echten Spielen (20.11.2026): Backports aus der Szene (Fallout 4, Trackmania, Big Helmet Heroes) senken das SDK der
        Programme und legen Ersatzbibliotheken in ``fakelib/``, die ``param.json`` bleibt aber auf den Werten des Originals; ein anderes
        (Ghost of Yotei, SDK 8.00 bei ``sdkVersion`` 11.00) hat in ``fakelib/`` nur AMPR EMU. Beides sind keine Spiele, die noch einen
        Backport brauchen - ihre ``param.json`` sagt nur nicht mehr, was die Programme verlangen.

        ``module_sdk`` darf das Urteil nur anheben, nicht allein tragen: Es sieht nur ``sce_module``. Ohne gelesene ``eboot.bin`` und ohne
        Forges ``backport_firmware`` (alle Programme) gilt ein Spiel nicht als herabgesetzt.
        """
        if not self.programme_gemessen:
            return False
        programme, angabe = _teile(self.programme_sdk), _teile(self.sdk)
        return bool(programme and angabe and programme[0] > 0 and angabe[0] > 0 and programme < angabe)

    def backport_schon_da(self, konsole: str) -> bool:
        """Das Spiel traegt einen Backport, der fuer ``konsole`` reicht: Ersatzbibliotheken in ``fakelib/``, oder seine Programme sind
        herabgesetzt (:attr:`herabgesetzt`) und verlangen nicht mehr, als die Konsole hat."""
        return self.backport_vorhanden or (self.herabgesetzt and not self.backport_noetig(konsole))

    @property
    def verlangt_teile(self) -> "tuple[int, int] | None":
        """Das Meiste, was das Spiel verlangt, als (Haupt-, Nebenversion).

        Ist das SDK der Programme gelesen (:attr:`programme_gemessen`), verlangt das Spiel genau das: Die Konsole prueft beim Start das
        SDK der Programme (Kernel: "Prospero SDK version ... is newer than system version", processSpawn 0x80020063), nicht die Angaben
        der ``param.json``. Gemessen am 05.12.2026 an einer PS5 mit FW 12.00: Marsupilami 2 als ``.pkg`` ohne Backport, Programme
        SDK 12.00, ``requiredSystemSoftwareVersion`` 13.60 - installiert (native 0x00000000) und gestartet (``createApp``,
        ``EXEC /app0``, ``libSceSaveData init``). Bei einem schon herabgesetzten Spiel (:attr:`herabgesetzt`) sind die Angaben der
        ``param.json`` ohnehin Reste des Originals. Die Firmware der ``param.json`` nennt :meth:`param_firmware_hinweis` nur noch.
        Das gilt fuer Konsolen ab FW 12 (:data:`PARAM_FIRMWARE_FREI_AB`); was eine bestimmte Konsole verlangt, sagt :meth:`verlangt_fuer`.

        Ohne gelesenes SDK der Programme (verschluesseltes Paket, fremdes Verfahren, unlesbares Abbild) bleibt nur die ``param.json``:
        dann zaehlt das Meiste aus ihrem SDK, ihrer Firmware und dem, was von den Programmen bekannt ist (``module_sdk``).
        """
        programme = _teile(self.programme_sdk)
        programme = programme if programme and programme[0] > 0 else None
        if self.programme_gemessen:
            return programme
        teile = [t for t in (_teile(self.sdk), _teile(self.firmware), programme) if t and t[0] > 0]
        return max(teile) if teile else None

    def verlangt_fuer(self, konsole: str) -> "tuple[int, int] | None":
        """Was das Spiel von dieser Konsole verlangt, als (Haupt-, Nebenversion).

        Ab Firmware :data:`PARAM_FIRMWARE_FREI_AB` (gemessen an 12.00) nur :attr:`verlangt_teile` - bei gelesenem SDK der Programme
        also nur dieses. Darunter zaehlen die Angaben der ``param.json`` wieder mit, wie vor dem 05.12.2026: Laut einem Kommentar im
        Quelltext von ps5upload-fpkg (``source.rs``) lehnte eine Konsole mit FW 5.10 ein Paket ab, dessen ``param.json`` 12.60 verlangte
        (``0x80a3000d``); an einer Firmware unter 12 ist das hier nicht gemessen. Ein schon herabgesetztes Spiel (:attr:`herabgesetzt`)
        verlangt auch dort nur, was seine Programme tragen. ``konsole`` wie bei :meth:`backport_noetig`; unbekannt (``""``) zaehlt wie
        eine Konsole unter 12.
        """
        ist = _teile(konsole)
        if ist and ist[0] >= PARAM_FIRMWARE_FREI_AB:
            return self.verlangt_teile
        programme = _teile(self.programme_sdk)
        programme = programme if programme and programme[0] > 0 else None
        if self.herabgesetzt:
            return programme
        teile = [t for t in (_teile(self.sdk), _teile(self.firmware), programme) if t and t[0] > 0]
        return max(teile) if teile else None

    def verlangt_text_fuer(self, konsole: str) -> str:
        """:meth:`verlangt_fuer` in Forges Schreibweise (``"10.01"``); ``""``, wenn nichts bekannt ist."""
        teile = self.verlangt_fuer(konsole)
        return "%d.%02d" % teile if teile else ""

    @property
    def verlangt_haupt(self) -> int:
        """Die Hauptversion dazu (0 = unbekannt)."""
        teile = self.verlangt_teile
        return teile[0] if teile else 0

    @property
    def verlangt_text(self) -> str:
        """Die Angabe dazu in Forges Schreibweise (``"10.00"``); ``""``, wenn nichts bekannt ist."""
        teile = self.verlangt_teile
        return "%d.%02d" % teile if teile else ""

    def backport_noetig(self, konsole: str) -> bool:
        """Verlangt das Spiel mehr, als die Konsole hat - und ist es noch nicht herabgesetzt?

        Verlangt ist :meth:`verlangt_fuer` (ab FW 12 bei gelesenem SDK der Programme nur dieses, darunter auch die ``param.json``),
        verglichen wie in der Bibliothek (Haupt- und Nebenversion, ``bibliothek.firmware_vergleichen``). ``konsole`` ist ihre Firmware als
        Text (``"12.00"``); ``"7.99"`` steht fuer "irgendeine 7.xx" (nur die Hauptversion bekannt), ``""`` fuer unbekannt - dann ist nichts
        noetig.
        """
        ist = _teile(konsole)
        verlangt = self.verlangt_fuer(konsole)
        return bool(not self.ps4 and not self.backport_vorhanden and ist and ist[0] > 0 and verlangt and verlangt > ist)

    def param_firmware_hinweis(self, konsole: str) -> bool:
        """Die ``param.json`` nennt eine hoehere Firmware als die Konsole hat, die Programme verlangen sie aber nicht.

        Dann ist kein Backport noetig (gemessen 05.12.2026, :attr:`verlangt_teile`); der Bericht nennt die Angabe nur als Hinweis,
        damit niemand sie fuer ein uebersehenes Hindernis haelt. Nur bei gelesenem SDK der Programme und ohne vorhandenen Backport -
        und nur ab FW 12: darunter zaehlt die Angabe mit (:meth:`verlangt_fuer`), :meth:`backport_noetig` ist dann wahr.
        """
        ist, angabe = _teile(konsole), _teile(self.firmware)
        return bool(self.programme_gemessen and not self.backport_vorhanden and ist and ist[0] >= PARAM_FIRMWARE_FREI_AB and angabe
                    and angabe > ist and not self.backport_noetig(konsole))

    @property
    def laufzeit_ersetzt(self) -> bool:
        """Dump Forge setzt beim Paketbau - und bei jeder anderen Umwandlung ausser dem Packen, auch ``.pkg`` direkt in ein Abbild - seine
        eigene Laufzeit an die Stelle der des Spiels (``lz4.runtime_action`` = ``replace``).

        Das gilt auch fuer ampr-emu-ng: Forge bringt NG nur durch Packen in ein Spiel, jede andere Umwandlung ersetzt es durch die Release-Laufzeit,
        ohne Schalter (Forges Entwicklerhinweise, ``AGENTS.md``); gemessen 21.11.2026 mit Forge 0.5.6: NG 0.5.0 (715.264 Byte) und AMPR EMU 0.3.6.6
        (255.126 Byte) wurden im ``.pkg`` zu ampr_emu 0.4.2.1 (423.350 Byte). Ein gepacktes Spiel zaehlt nicht: Dort entpackt das Programm
        ohnehin (``--lz4-unpack`` / ``--zstd-unpack``) und sagt es im Protokoll. Ohne Laufzeit im Spiel (``none``) legt Forge sie nur dazu
        (``ampr_fehlt``).

        Das ist der Stand bis Forge 0.5.7. Seit 0.6.0 nennt ``inspect`` den Paketbau eigens (``pkg_runtime_action``): Dort wird die
        Laufzeit weggelassen (:attr:`laufzeit_entfaellt`), nicht ersetzt - dann ist das hier ``False``.
        """
        aktion = self.laufzeit_aktion_paket or self.laufzeit_aktion
        return bool(self.ampr_importiert and not self.gepackt and aktion == "replace"
                    and str(self.laufzeit or "").strip().lower() not in ("", "none"))

    @property
    def paket_ohne_laufzeit(self) -> bool:
        """Ein Paket aus dieser Quelle traegt keine AMPR-Laufzeit (Forge ab 0.6.0, ``pkg_runtime_action`` = ``omit``).

        Gemessen 26.11.2026 mit Forge 0.6.0 an einem Spiel mit AMPR EMU 0.3.6.6: "LZ4: leaving out fakelib/libSceAmpr.sprx: a .pkg carries
        no AMPR runtime, the console's loader provides it"; das zurueckgelesene Paket enthaelt die Datei nicht. Vorher (0.5.6/0.5.7) setzte
        Forge dort seine ampr_emu 0.4.2.1 ein.
        """
        return bool(self.ampr_importiert and self.laufzeit_aktion_paket == "omit")

    @property
    def laufzeit_entfaellt(self) -> bool:
        """Das Spiel bringt eine AMPR-Laufzeit mit, und Dump Forge laesst sie beim Paketbau weg (:attr:`paket_ohne_laufzeit`).

        Auch bei einem gepackten Spiel: Im Paket steht sie in keinem Fall. Ohne Laufzeit im Spiel (``none``) entfaellt nichts.
        """
        return bool(self.paket_ohne_laufzeit and str(self.laufzeit or "").strip().lower() not in ("", "none"))

    @property
    def dlc_fehlt(self) -> bool:
        """Zusatzinhalte im Spiel, aber nichts meldet sie an der Konsole."""
        return self.dlc_vorhanden and not self.dlc_emuliert and not self.ps4

    @property
    def playgo_fehlt(self) -> bool:
        """Das Spiel erklaert PlayGo-Inhalte, und der PlayGo-Stub liegt nicht darin."""
        return bool(self.playgo_merkmal) and "playgo" not in self.emulatoren and not self.ps4


def _teile(text) -> "tuple[int, int] | None":
    """Haupt- und Nebenversion einer Angabe wie ``"10.00"`` oder ``"9.60"``; ``None``, wenn es keine ist."""
    treffer = re.match(r"\s*(\d{1,2})\.(\d{1,2})", str(text or ""))
    return (int(treffer.group(1)), int(treffer.group(2))) if treffer else None


def _playgo_merkmal_in(pfade) -> str:
    gesehen = {str(p or "").replace("\\", "/").lower().lstrip("/") for p in pfade}
    for merkmal in PLAYGO_MERKMALE:
        if merkmal in gesehen or any(p.endswith("/" + merkmal) for p in gesehen):
            return merkmal
    return ""


def _paket_nur_ein_chunk(pfade) -> bool:
    """Bekaeme ein Paket aus diesen Dateien von Forge nur einen PlayGo-Chunk (:data:`PLAYGO_TABELLEN`)?

    ``False`` ohne Dateiliste: Dann laesst es sich nicht sagen, und ein Hinweis auf Verdacht hilft niemandem.
    Wie Forge (Pruefung 15.12.2026): Eine gleichnamige Datei tiefer im Spiel liest Forge nicht, sie zaehlt hier also auch nicht, und ein
    Unreal-Pak hebt die Zahl erst ab ``pakchunk1``. Was die Chunk-ID-Dateien nennen, liest das Programm nicht: Nennen sie nur Chunk 0,
    bleibt es auch bei einem Chunk, ohne Hinweis.
    """
    relativ = [re.sub(r"^(?:\./|/)+", "", str(p or "").replace("\\", "/")).lower() for p in pfade]
    if not relativ:
        return False
    for pfad in relativ:
        if pfad in PLAYGO_TABELLEN:
            return False
        pak = _UNREAL_PAKS.match(pfad.rsplit("/", 1)[-1])
        if pak and int(pak.group("n")) >= 1:
            return False
    return True


def _chunk_angaben_in(pfade) -> str:
    """Die Datei, in der das Spiel Chunk-IDs nennt, wenn es keine eigene Tabelle hat (:data:`PLAYGO_TABELLEN`), sonst ``""``."""
    relativ = {re.sub(r"^(?:\./|/)+", "", str(p or "").replace("\\", "/")).lower() for p in pfade}
    tabelle, *angaben = PLAYGO_TABELLEN
    return "" if tabelle in relativ else next((a for a in angaben if a in relativ), "")


def quellfakten(daten: dict, pfad: "str | None" = None) -> QuellFakten:
    """Die Fakten aus Forges ``inspect``-Antwort.

    Mit ``pfad`` (Spielordner, ``.ffpkg``, ``.exfat``, ``.ffpfs``, ``.ffpfsc`` oder ``.pkg``) liest das Programm zusaetzlich das SDK der
    ``eboot.bin`` selbst (:func:`programm_sdk.eboot_sdk`: von der ``eboot.bin`` nur einige KiB; dazu die Koepfe und Verzeichnisse des
    Abbilds - bei einem flachen ``.ffpfs`` die ganze Inode-Tabelle und den Baum, die Forges ``inspect`` gerade eben auch gelesen hat):
    Forge nennt es nur bei einem Spiel mit ``fakelib/``.
    Ohne ``pfad`` - und bei jeder Quelle, die sich so nicht lesen laesst (ein ``.pkg`` als Verkaufsfassung oder mit fremdem Passcode,
    ein Archiv) - bleibt ``eboot_sdk`` leer. Sonst rein, ohne Start.
    """
    if not isinstance(daten, dict):
        return QuellFakten()
    if _nur_huelle(daten):
        return QuellFakten(nur_huelle=True, eboot_sdk=programm_sdk.eboot_sdk(str(pfad)) if pfad else "")
    lz4 = daten.get("lz4") if isinstance(daten.get("lz4"), dict) else {}
    gepackt = "lz4" if lz4.get("packed") is not None else ("zstd" if daten.get("zstd_packed") is True else "")
    emulatoren = tuple(sorted({str(e.get("name", "")).strip().lower()
                               for e in (daten.get("emulators") or []) if isinstance(e, dict) and e.get("name")}))
    dlcs = [d for d in (daten.get("dlcs") or []) if isinstance(d, dict)]
    dateien = daten.get("files") if isinstance(daten.get("files"), list) else []
    pfade = [str(f.get("path", "")) for f in dateien if isinstance(f, dict)]
    playgo, chunk_pfade = playgo_paketbau.Befund(_playgo_merkmal_in(pfade)), pfade
    if pfad:
        # PlayGo-Dateien, die erst ein Paketbau erzeugt hat, sagen nichts ueber das Spiel (17.12.2026). Kannte er keine Chunk-IDs, nennt
        # ihre Tabelle genau einen Chunk: Fuer den naechsten Paketbau ist das dasselbe wie gar keine - auch dann, wenn das Spiel eine
        # eigene ``playgo-scenario.json`` hat, aber keine Tabelle (Gegenpruefung 17.12.2026: die Frage nach Sonys Tabelle entfiel).
        playgo = playgo_paketbau.befund(str(pfad), playgo.merkmal)
        if playgo.tabelle_zaehlt_nicht:
            chunk_pfade = [p for p in pfade if p.replace("\\", "/").rsplit("/", 1)[-1].lower() != playgo_paketbau.TABELLE]
    ps4 = bool(pfad) and quelle_ist_ps4(str(pfad))
    return QuellFakten(
        ps4=ps4,
        chunk_angaben=_chunk_angaben_in(chunk_pfade),
        ampr_importiert=lz4.get("imports_ampr") is True,
        ampr_fehlt=braucht_ampr(daten),
        gepackt=gepackt,
        laufzeit=str(lz4.get("runtime") or ""),
        laufzeit_version=str(lz4.get("runtime_version") or ""),
        laufzeit_neu=str(lz4.get("shipped_runtime_version") or ""),
        laufzeit_aktion=str(lz4.get("runtime_action") or "").strip().lower(),
        laufzeit_aktion_paket=str(lz4.get("pkg_runtime_action") or "").strip().lower(),
        emulatoren=emulatoren,
        dlc_vorhanden=bool(dlcs),
        dlc_emuliert="dlc" in emulatoren or any(d.get("emulated") for d in dlcs),
        dlc_merkmal=str((dlcs[0].get("folder") or dlcs[0].get("content_id") or "") if dlcs else ""),
        playgo_merkmal=playgo.merkmal,
        playgo_nur_paketbau=playgo.nur_paketbau,
        paket_ein_chunk=_paket_nur_ein_chunk(chunk_pfade) and not ps4,
        sdk=str(daten.get("sdk") or ""),
        firmware=str(daten.get("firmware") or ""),
        backport_vorhanden=bool(daten.get("backport")),
        backport_firmware=str(daten.get("backport_firmware") or ""),
        eboot_sdk=programm_sdk.eboot_sdk(str(pfad)) if pfad else "",
        module_sdk=programm_sdk.module_sdk_im_ordner(str(pfad)) if pfad and os.path.isdir(str(pfad)) else "",
    )


def _nur_huelle(daten: dict) -> bool:
    """Sieht Forge nur ein eingepacktes Abbild statt des Spiels darin?

    Ein ``.ffpfs``, das MkPFS ohne ``--raw`` um ein exFAT gelegt hat (dieses Programm baut seit v1.9.10 flach):
    ``inspect`` nennt dort als einzige Datei ``PPSA99999.exfat`` (gemessen 17.12.2026 mit 0.6.4). Ein Spiel hat nie nur eine Datei.
    """
    dateien = daten.get("files") if isinstance(daten, dict) else None
    if not isinstance(dateien, list) or len(dateien) != 1 or not isinstance(dateien[0], dict):
        return False
    pfad = str(dateien[0].get("path", "")).replace("\\", "/").lstrip("./").lower()
    return "/" not in pfad and pfad.endswith((".exfat", ".ffpkg", ".ffpfs", ".dat"))      # an der Wurzel, nicht ``sce_sys/playgo-chunk.dat``


def quellfakten_lesen(werkzeug: str, pfad: str, *, abbruch: "_Abbruch | None" = None, popen_extra: "dict | None" = None,
                      vorspann: "tuple[str, ...]" = ()) -> "QuellFakten | None":
    """Liest die Quelle mit ``inspect`` und gibt ihre :class:`QuellFakten`; ``None``, wenn Forge sie nicht lesen konnte.

    Kein Fehler dringt nach aussen: Es ist eine Hilfe vor dem Lauf, kein Hindernis (auch ein Abbruch ergibt ``None``).
    """
    try:
        daten = inspect_daten(werkzeug, pfad, abbruch=abbruch, popen_extra=popen_extra, vorspann=vorspann)
    except wz.Fehler:
        return None
    if ist_ps4_paket(daten):
        return None
    return quellfakten(daten, pfad)


def ist_ps4_paket(daten: object) -> bool:
    """Ist Forges ``inspect``-Antwort die eines PS4-Pakets (``\\x7fCNT``)?

    Seit Dump Forge 0.7.0 liest ``inspect`` auch PS4-Pakete und nennt die Art in ``ps4_kind`` (``game``, ...). Bis 0.6.4 scheiterte es
    daran ("not a PS5 package: this is a PS4 package"), und :func:`quellfakten_lesen` gab ``None``. Dabei bleibt es: Die Fakten gelten
    PS5-Spielen (AMPR, PlayGo-Stub, Backport) - an einem PS4-Paket ergaeben sie "PlayGo fehlt", weil jedes eine
    ``sce_sys/playgo-chunk.dat`` traegt und keines einen PlayGo-Emulator (gemessen 19.12.2026 mit 0.7.0 an einem echten PS4-Paket).
    PS4-Pakete fuehrt das Programm ueber :mod:`pkg_quelle` (OrbisPkgTool, PS4 FFPFSC), nicht ueber Forge.
    """
    return isinstance(daten, dict) and str(daten.get("kind") or "").strip().lower() == "pkg" and bool(daten.get("ps4_kind"))


#: Die Wurzeldateien, an denen ein Spielordner als gepackt zu erkennen ist: der Index der zstd-Packs (ampr-emu-ng) und das Manifest der
#: LZ4-Packs (``ampr_assets``-Bestand des Packwerkzeugs). Ein Test haelt beide Namen gleich denen der Packmodule.
PACK_INDEXE = (("ampr_zstd.index", "zstd"), ("ampr_assets.index", "lz4"))


def gepackt_im_ordner(ordner: str) -> str:
    """``"zstd"`` oder ``"lz4"``, wenn im Spielordner ein Pack-Index liegt, sonst ``""`` - ohne Forge, nur nach den Dateien an der Wurzel.

    Die zweite Meinung zu Forges ``inspect`` (:attr:`QuellFakten.gepackt`): Ein Manifest, das Forge nicht lesen kann (beschaedigt, fremde
    Fassung), meldet es nicht als gepackt - die Pack-Baender liegen aber trotzdem im Spiel.
    """
    try:
        for name, verfahren in PACK_INDEXE:
            if os.path.isfile(os.path.join(ordner, name)):
                return verfahren
    except (OSError, TypeError, ValueError):
        pass
    return ""


def content_id_aus_sfo(ordner: str) -> str:
    """Die ``CONTENT_ID`` aus ``sce_sys/param.sfo`` eines PS4-Spielordners - leer, wenn sie dort nicht (lesbar) steht.

    ``inspect`` nennt bis Dump Forge 0.7.0 fuer einen PS4-Ordner keine Content ID: Die ``param.json``, die Forge dafuer erzeugt,
    traegt keine (dort #122, behoben mit #123 nach 0.7.0). Der Bau war nie betroffen - das Paket bekam sie aus der ``param.sfo``
    (gemessen 22.12.2026) -, aber die Seite "PKG / FPKG" zeigte keine, und ``{region}`` im Ausgabenamen blieb leer.
    """
    try:
        with open(os.path.join(ordner, "sce_sys", "param.sfo"), "rb") as fh:
            wert = param_check.sfo_werte(fh.read(1 << 20)).get("CONTENT_ID")
    except OSError:
        return ""
    return wert.strip() if isinstance(wert, str) else ""


def lesen(werkzeug: str, pfad: str, arbeitsordner: "str | None" = None, *, abbruch: "_Abbruch | None" = None,
          popen_extra: "dict | None" = None, vorspann: "tuple[str, ...]" = ()) -> "wz.PaketInfo":
    """Liest ein Abbild (oder einen Spielordner) fuer die Anzeige: ``inspect --json`` und das Cover.

    Forge liest dazu nur, was es braucht (``param.json``, Cover, Dateiliste) - ein ``.exfat`` oder ``.ffpfsc`` wird
    nicht entpackt. ``vorspann`` steht nur fuer Tests (ein Skript statt der echten Befehlszeile).

    Raises:
        wz.Fehler: die Befehlszeile laesst sich nicht starten, liest die Quelle nicht oder antwortet nicht mit JSON.
    """
    daten = inspect_daten(werkzeug, pfad, abbruch=abbruch, popen_extra=popen_extra, vorspann=vorspann)
    param = daten.get("param_json")
    param = param if isinstance(param, dict) else {}
    art = str(daten.get("kind", "") or "")
    info = wz.PaketInfo(
        pfad=pfad,
        groesse=os.path.getsize(pfad) if os.path.isfile(pfad) else int(daten.get("total_bytes", 0) or 0),
        typ=wz.TYP_ORDNER if art == "folder" else wz.TYP_ABBILD,
        content_id=str(daten.get("content_id", "") or "") or (content_id_aus_sfo(pfad) if art == "folder" else ""),
        title_id=str(daten.get("title_id", "") or ""),
        titel=str(daten.get("title_name", "") or "") or wz.titel_aus_param(param),
        param=param,
        abbild=art,
        befunde=[str(z) for z in (daten.get("findings") or [])],
        zusatzinhalt=bool(daten.get("additional_content")),
        patch=bool(daten.get("patch")),
        fakten=quellfakten(daten, pfad),
    )
    try:
        ordner = temp_ordner_anlegen("ps5conv_pkgcover_", arbeitsordner or None)
    except OSError:
        return info
    info.arbeit = ordner
    info.icon = _cover_schreiben(daten.get("cover"), ordner)
    return info


# ---------------------------------------------------------------------------------------------------------------- bauen
@dataclass
class ForgeBau:
    """Was ein Bau ergab (aus Forges ``done``-Ereignis)."""

    pfad: str
    bytes: int = 0
    dateien: int = 0
    #: Forges Pruefzeilen ("fpkg verify: ...", "check: ..."), je Zeile eine bestandene Pruefung.
    pruefungen: list = field(default_factory=list)
    #: ``fast`` (Stichprobe, Vorgabe) oder ``full`` (jedes Byte).
    modus: str = "fast"
    geprueft_bytes: int = 0
    gesamt_bytes: int = 0
    proben: int = 0
    #: ``(Chunks des Spiels, Chunks des Pakets)``, wenn Forge warnte, das Paket bekomme weniger PlayGo-Chunks (:data:`PLAYGO_ZU_WENIG`).
    playgo_zu_wenig: "tuple[int, int] | None" = None
    #: Was ``--restore-metadata`` ergab: ``""`` (nicht verlangt), ``"geholt"``, ``"nicht"`` (gescheitert), ``"gleich"`` oder ``"unklar"``
    #: (verlangt, aber Forge schrieb keine der drei Zeilen - :func:`bauen`).
    metadaten: str = ""
    #: Sonys ``playgo-chunk.dat`` war unter den geholten Dateien (:data:`METADATEN_TABELLE`).
    metadaten_playgo: bool = False
    #: Forges Grund, wenn ``metadaten == "nicht"``.
    metadaten_grund: str = ""


#: Die Abbildformate, in die ``convert`` ein Paket (oder einen Ordner) im Strom schreibt - ohne Zwischenordner.
ABBILD_ZIELE = ("ffpkg", "ffpfsc", "ffpfs", "exfat")

#: So viele Bytes darf der Name einer ``.ffpfsc`` ohne Endung haben (Forge: ``preflight::stem_limit``, 58 statt 63).
STAMM_GRENZE_FFPFSC = 58


#: Die Packverfahren, die Forge beim Umwandeln entpacken kann (``--lz4-unpack``, ``--zstd-unpack``); ``""`` = nicht entpacken.
ENTPACK_VERFAHREN = ("lz4", "zstd")


def convert_argumente(quelle: str, ziel: str, *, kraken: str = "fast", voll_pruefen: bool = False,
                      backport_entfernen: bool = False, kerne: int = 0, format: str = "pkg",
                      stufe: "int | None" = None, entpacken: str = "", sony_metadaten: bool = False) -> "list[str]":
    """Die Argumente fuer ``ps5-dump-forge convert <Quelle> --to <Format>`` (rein, ohne Start - das ist testbar).

    ``sony_metadaten``: ``--restore-metadata`` - Forge holt Sonys ``sce_sys``-Dateien dieser Fassung samt PlayGo-Tabelle (Internet; die
    Quelle bleibt unveraendert, scheitert es, baut Forge wie ohne). Nur auf Rueckfrage (:data:`METADATEN_GEHOLT`).

    ``format`` ist ``pkg`` (Vorgabe; dann gilt ``kraken``) oder eines der Abbildformate :data:`ABBILD_ZIELE`; fuer ``ffpfsc``
    nimmt ``stufe`` (0 bis 9) die zlib-Stufe (``--level``). Ein Paket (``.pkg``) als Quelle liest Forge im Strom - es wird
    nichts entpackt (gemessen 17.11.2026: ``.pkg`` -> ``.ffpkg``, ``.exfat`` und Ordner ohne Zwischenordner).

    ``entpacken``: ``"lz4"`` oder ``"zstd"`` - die Quelle ist so gepackt, und Forge entpackt die Packs, **waehrend** es das Paket
    schreibt (``--lz4-unpack`` / ``--zstd-unpack``: ein Auftrag, im Strom, ohne Zwischenordner; ``ampr_emu.index`` wird neu
    geschrieben, die Laufzeit der Packs bis Forge 0.5.7 durch ampr_emu 0.4.2.1 ersetzt, seit 0.6.0 weggelassen - gemessen 27.11.2026
    an einem zstd- und einem LZ4-gepackten Spiel: "leaving out fakelib/libSceAmpr.sprx"). So macht es Forge selbst (Reiter "Pack",
    Aktion "Unpack", Ziel ``.pkg``); ohne die Option traegt die Umwandlung die Packs als gewoehnliche Dateien ins Paket,
    und ein solches FPKG laeuft an der PS5 nicht (mit Kraken Mount). Gemessen am 18.11.2026 (Forge 0.5.6, 250-MB-Spiel): aus
    dem zstd- wie aus dem LZ4-gepackten Ordner entsteht mit der Option ein Paket gleicher Groesse (164'412'910 Byte, 58 Dateien)
    wie aus dem ungepackten Spiel; ohne sie 170'236'756 Byte in 44 Dateien (die Packs).

    Seit Forge 0.6.2 folgt ein Paket den Regeln von sdk-fpkg279-fix15: Es laesst ``fakelib/libScePlayGo.sprx`` ("PlayGo emulator:
    a package has the console's own PlayGo"), ``sce_sys/lem_notification.dat`` und bei einem **ungepackten** Spiel ``ampr_emu.index``
    weg (gemessen 05.12.2026 an einem 262-MB-Spiel mit AMPR EMU und PlayGo-Stub: 0.6.1 schrieb beide ins Paket, 0.6.2 keinen).
    Forge 0.6.3 behaelt den PlayGo-Stub wieder ("fpkg: keeping fakelib/libScePlayGo.sprx (pgo_stub)", gemessen 09.12.2026), legt
    aber keinen dazu, wenn das Spiel keinen hat; ``ampr_emu.index`` eines ungepackten Spiels bleibt weiter draussen.
    """
    if format != "pkg" and format not in ABBILD_ZIELE:
        raise wz.Fehler("Unbekanntes Zielformat: %s" % format)
    if kraken not in KRAKEN_STUFEN:
        raise wz.Fehler("Unbekannte Kompressionsstufe: %s" % kraken)
    if entpacken and entpacken not in ENTPACK_VERFAHREN:
        raise wz.Fehler("Unbekanntes Packverfahren: %s" % entpacken)
    argumente = ["convert", quelle, "--to", format, "-o", ziel]
    if entpacken:
        argumente.append("--%s-unpack" % entpacken)
    if format == "pkg":
        argumente += ["--kraken", kraken]
    elif format == "ffpfsc" and stufe is not None and 0 <= int(stufe) <= 9:
        argumente += ["--level", str(int(stufe))]
    if int(kerne) > 0:
        argumente += ["--threads", str(int(kerne))]
    if voll_pruefen:
        argumente.append("--full-verify")
    if backport_entfernen:
        argumente.append("--remove-backport")
    if sony_metadaten:
        argumente.append("--restore-metadata")
    return argumente


def _fehlertext(ausgabe: str) -> str:
    """Der Fehlersatz aus der Ausgabe: Forges ``failed: ...``/``ps5-dump-forge: ...``-Zeile samt Folgezeilen, sonst die letzten Zeilen.

    Ein Fehler ueber mehrere Zeilen (``... holds entries that cannot be converted:`` und je Eintrag eine eingerueckte Zeile,
    ``preflight failed:`` und je Ursache eine) kommt ganz zurueck. Bis zum 28.12.2026 blieb nur die erste Zeile: Beim Lesen einer
    Quelle (``inspect``) stand dann "enthaelt Eintraege, die sich nicht umwandeln lassen:" im Fenster, und die Liste fehlte (gemessen
    an einem Spielordner mit Junction). Folgezeilen sind nur die eingerueckten direkt dahinter - was sonst folgt, gehoert nicht dazu
    (nach einem falschen Schalter etwa Forges Hilfetext). Den Einzug liefert ``wz.laufen`` nur mit ``einzug=True``.
    """
    zeilen = [z.rstrip() for z in str(ausgabe).splitlines() if z.strip() and not z.lstrip().startswith(_EREIGNIS_ANFANG)]
    for anfang in ("ps5-dump-forge: failed:", "ps5-dump-forge:"):
        for nr in range(len(zeilen) - 1, -1, -1):
            kopf = zeilen[nr].lstrip()
            if not kopf.startswith(anfang):
                continue
            satz = [kopf[len(anfang):].strip()]
            for folge in zeilen[nr + 1:]:
                if folge[:1] not in (" ", "\t"):
                    break
                satz.append(folge)
            return "\n".join(satz)
    return " | ".join(z.strip() for z in zeilen[-3:]) or EIGENE_SAETZE["ohne_text"]


#: Die eigenen Saetze dieses Moduls - (Kennung -> deutscher Klartext fuer Protokolldatei und Ausnahme). Uebersetzt werden sie im Fenster
#: und im Hauptmodul ueber :func:`fehler_verstaendlich` / :func:`zeile_verstaendlich` mit ``ps5pkg.forge_<kennung>`` (08.12.2026: bis
#: dahin standen sie deutsch im Protokoll jeder Sprache). Die Platzhalter heissen wie die des Textschluessels.
EIGENE_SAETZE = {
    "ohne_text": "Dump Forge meldet einen Fehler ohne Text.",
    "beendet": "Dump Forge wurde unerwartet beendet (Rueckgabewert {rc}). Letzte Zeilen: {zeilen}",
    "kein_ergebnis": "Dump Forge meldet kein Ergebnis: {grund}",
    "ausgabe_fehlt": "Dump Forge meldet Erfolg, aber die Ausgabedatei fehlt: {pfad}",
    "ng_nicht_drin": "Dump Forge meldet Erfolg, im Abbild liegt aber ampr-emu-ng {fassung}",
    "ps4_nicht_drin": "Dump Forge meldet Erfolg, im Paket steht aber noch die alte Datei {datei}",
    "weitere_zeilen": "... und {n} weitere Zeilen dieser Art",
    "protokoll_bleibt": "Dump Forge meldet Erfolg, aber {pfad} liegt noch neben dem Abbild",
    "in_gebrauch": "{pfad} wird gerade von einem anderen Programm verwendet: {wer}",
    "wird_geaendert": "{pfad} wird gerade geaendert - die Datei oder ihr Protokoll aendert sich noch",
}


def _satz_muster(vorlage: str) -> "re.Pattern[str]":
    """Die Vorlage als Muster: ``{name}`` wird zur Gruppe; davor darf der Name einer Ausnahme stehen (``"Fehler: ..."``)."""
    teile = re.split(r"\{(\w+)\}", vorlage)
    muster = "".join(re.escape(t) if i % 2 == 0 else "(?P<%s>.*)" % t for i, t in enumerate(teile))
    return re.compile(r"^(?:\w+: )?" + muster + r"$", re.S)


_SATZ_MUSTER = {kennung: _satz_muster(vorlage) for kennung, vorlage in EIGENE_SAETZE.items()}


def _satz_genau(text: str, t: "Callable[..., str]") -> "str | None":
    """Genau einer der :data:`EIGENE_SAETZE` (ganzer Text) in der Sprache von ``t`` - sonst ``None``."""
    for kennung, muster in _SATZ_MUSTER.items():
        treffer = muster.match(str(text).strip())
        if treffer:
            werte = treffer.groupdict()
            if "grund" in werte:
                werte["grund"] = fehler_verstaendlich(werte["grund"], t)   # "kein Ergebnis: <Satz ohne Text>"
            return t("ps5pkg.forge_" + kennung, **werte)
    return None


def _eigener_satz(text: str, t: "Callable[..., str]") -> "str | None":
    """Einer der :data:`EIGENE_SAETZE` in der Sprache von ``t`` - ``None``, wenn ``text`` keiner ist.

    Auch zusammengesetzt als ``<Satz> (<Fehler>)`` oder ``<Fehler> (<Satz>)``, wie :func:`ng_einsetzen` ihn baut, wenn nach einem
    gescheiterten ``edit`` auch ``inspect`` scheitert (gp5 R2U-6: das verankerte Muster liess "Dump Forge meldet einen Fehler ohne
    Text. (...)" deutsch stehen). Geprueft werden nur die erste und die letzte Klammer, je Teil ohne weitere Zerlegung.
    """
    satz = _satz_genau(text, t)
    if satz is not None:
        return satz
    text = str(text).strip()
    if not text.endswith(")"):
        return None
    for stelle in sorted({text.find(" ("), text.rfind(" (")}):
        if stelle <= 0:
            continue
        kopf, innen = text[:stelle], text[stelle + 2:-1]
        kopf_satz, innen_satz = _satz_genau(kopf, t), _satz_genau(innen, t)
        if kopf_satz is not None or innen_satz is not None:
            return "%s (%s)" % (kopf if kopf_satz is None else kopf_satz, innen if innen_satz is None else innen_satz)
    return None


def zeile_verstaendlich(text: str, t: "Callable[..., str]") -> str:
    """Eine Protokollzeile von :func:`bauen`/:func:`ng_einsetzen` in der Sprache von ``t``.

    Forges eigene Zeilen kommen in der Sprache von ``t``, soweit ihr Wortlaut bekannt ist: die zu den PlayGo-Chunks
    (:data:`PLAYGO_CHUNKS` und folgende), zum Signieren (:data:`SIGNIERT`, :data:`DUMPER_KOPIEN`) und zu Sonys Metadaten
    (:data:`METADATEN_NICHT` und folgende) hier, alle uebrigen ueber die Tabelle in :mod:`forge_meldungen`. Eine unbekannte Zeile
    bleibt, wie sie ist.
    """
    satz = _eigener_satz(text, t)
    if satz is None:
        satz = _playgo_satz(text, t)
    if satz is None:
        satz = _signatur_satz(text, t)
    if satz is None:
        satz = _metadaten_zeile(text, t)
    if satz is None:
        satz = forge_meldungen.zeile(text, t)
    return text if satz is None else satz


def befund_verstaendlich(text: str, t: "Callable[..., str]") -> str:
    """Ein Befund aus ``inspect`` (``PaketInfo.befunde``) in der Sprache von ``t``; ein unbekannter bleibt, wie Forge ihn schreibt."""
    return forge_meldungen.befund(text, t)


#: Die Zeilen zu ``--restore-metadata`` im gemessenen Wortlaut (0.6.4 bis 0.7.3) - enger als :data:`METADATEN_GEHOLT` und
#: :data:`METADATEN_GLEICH`, die nur das Ergebnis lesen: Uebersetzt wird, was genau so geschrieben ist.
_METADATEN_GEHOLT_GENAU = re.compile(r"^(?:\w+: )?metadata: the output gets Sony's (?P<n>\d+) files? "
                                     r"\((?P<neu>\d+) added, (?P<ersetzt>\d+) replaced\): (?P<namen>.+)$")
_METADATEN_GLEICH_GENAU = re.compile(r"^(?:\w+: )?metadata: nothing to restore: the game's files match Sony's$")


def _metadaten_zeile(text: str, t: "Callable[..., str]") -> "str | None":
    """Forges Zeile zu Sonys Metadaten in der Sprache von ``t`` - ``None``, wenn ``text`` keine ist oder anders lautet als gemessen.

    Bis 28.12.2026 stand sie englisch im Protokoll, und erst nach dem Bau folgte :func:`metadaten_satz`. Den Grund fuer "nicht geholt"
    uebersetzt :func:`metadaten_grund_text`; ein unbekannter bleibt in der Klammer, wie Forge ihn schreibt.
    """
    roh = str(text).strip()
    treffer = METADATEN_NICHT.match(roh)
    if treffer:
        return t("ps5pkg.forge_metadaten_nicht", grund=metadaten_grund_text(treffer.group("grund"), t))
    treffer = _METADATEN_GEHOLT_GENAU.match(roh)
    if treffer:
        return t("ps5pkg.forge_metadaten_geholt", **treffer.groupdict())
    if _METADATEN_GLEICH_GENAU.match(roh):
        return t("ps5pkg.forge_metadaten_gleich")
    return None


def _signatur_satz(text: str, t: "Callable[..., str]") -> "str | None":
    """Forges Zeile zum Signieren in der Sprache von ``t`` - ``None``, wenn ``text`` keine ist."""
    roh = str(text).strip()
    treffer = SIGNIERT.match(roh)
    if treffer:
        return t("ps5pkg.forge_signiert", n=treffer.group("n"), liste=treffer.group("liste") + (", …" if treffer.group("mehr") else ""))
    treffer = DUMPER_KOPIEN.match(roh)
    if treffer:
        return t("ps5pkg.forge_dumper_kopien", n=treffer.group("n"))
    return None


def _playgo_satz(text: str, t: "Callable[..., str]") -> "str | None":
    """Forges Zeile zu den PlayGo-Chunks in der Sprache von ``t`` - ``None``, wenn ``text`` keine ist."""
    roh = str(text).strip()
    treffer = PLAYGO_ZU_WENIG.match(roh)
    if treffer:
        return t("ps5pkg.forge_playgo_zu_wenig", spiel=treffer.group("spiel"), paket=treffer.group("paket"))
    treffer = PLAYGO_CHUNKS.match(roh)
    if treffer:
        return t("ps5pkg.forge_playgo_chunks", n=treffer.group("n"))
    treffer = PLAYGO_EIGEN_NICHT.match(roh)
    if treffer:
        # Satz und Gruende stehen in der Tabelle; der Rueckfall gilt nur, falls sie den Satz einmal nicht mehr fuehrt.
        return forge_meldungen.zeile(roh, t) or t("ps5pkg.forge_playgo_eigen_nicht", grund=treffer.group("grund"))
    for muster, schluessel in ((PLAYGO_EIGEN, "ps5pkg.forge_playgo_eigen"), (PLAYGO_LEER, "ps5pkg.forge_playgo_leer"),
                               (PLAYGO_OHNE_ZUORDNUNG, "ps5pkg.forge_playgo_ohne_zuordnung")):
        treffer = muster.match(roh)
        if treffer:
            return t(schluessel, **treffer.groupdict())
    return None


def playgo_warnung(bau: "ForgeBau", t: "Callable[..., str]") -> str:
    """Die Warnung, dass das Paket weniger PlayGo-Chunks hat, als das Spiel nutzt, in der Sprache von ``t`` - sonst ``""``.

    Nach dem Bau noch einmal ins Protokoll (Fenster PKG / FPKG, Aufgaben 5 und 6): Im Strom der Zeilen geht sie leicht unter.
    """
    if not bau.playgo_zu_wenig:
        return ""
    spiel, paket = bau.playgo_zu_wenig
    return t("ps5pkg.forge_playgo_zu_wenig", spiel=spiel, paket=paket)


#: Warum Forge Sonys Metadaten nicht holte - die bekannten Gruende (Forge 0.6.4, ``metadata.rs``). Am haeufigsten: Sonys
#: ``version.xml`` fuehrt die Fassung des Dumps nicht. Forge haelt sie gegen jede Fassung, die dort fuer dieses Spiel steht, und nennt
#: sie mit Komma getrennt oder als "no version"; meist ist es nur die neueste (gemessen 15.12.2026 an 25 echten Dumps: 17 abweichend,
#: z. B. "Sony's version XML offers 01.000.005 but not this game's version 01.000.003: give the manifest's or the _sc.pkg's URL or
#: file for 01.000.003"). Bis dahin stand der englische Satz im deutschen.
_GRUND_FASSUNG = re.compile(r"Sony's version XML offers (?P<sony>no version|\d[\d.]*\d(?:, \d[\d.]*\d)*) "
                            r"but not this game's version (?P<eigen>\d[\d.]*\d)")
_GRUND_OHNE_ADRESSE = re.compile(r"param\.json names no versionFileUri")


def metadaten_grund_text(grund: str, t: "Callable[..., str]") -> str:
    """Forges Grund fuer "nicht geholt" in der Sprache von ``t``; ein unbekannter bleibt, wie Forge ihn schreibt."""
    treffer = _GRUND_FASSUNG.search(grund or "")
    if treffer and treffer.group("sony") == "no version":
        return t("ps5pkg.sony_grund_keine_fassung")
    if treffer:
        return t("ps5pkg.sony_grund_fassung", sony=treffer.group("sony"), eigen=treffer.group("eigen"))
    if _GRUND_OHNE_ADRESSE.search(grund or ""):
        return t("ps5pkg.sony_grund_ohne_adresse")
    return grund


def metadaten_satz(bau: "ForgeBau", t: "Callable[..., str]") -> str:
    """Nach einem Bau mit ``--restore-metadata``: was aus Sonys PlayGo-Tabelle wurde, in der Sprache von ``t`` - sonst ``""``.

    Forge sagt es nur auf Englisch und mitten im Strom; die Chunk-Zahl selbst schreibt es nicht, wenn sie aus der Tabelle kommt.
    Warnte Forge, das Paket bekomme weniger Chunks als das Spiel nutzt (``playgo_zu_wenig``, eigene Zeile), gibt es kein "[OK]" daneben.
    """
    if bau.metadaten == "geholt" and bau.metadaten_playgo:
        return "" if bau.playgo_zu_wenig else t("ps5pkg.sony_metadaten_playgo")
    if bau.metadaten == "unklar":
        return t("ps5pkg.sony_metadaten_unklar")
    if bau.metadaten in ("geholt", "gleich"):
        return t("ps5pkg.sony_metadaten_ohne_playgo")
    if bau.metadaten == "nicht":
        return t("ps5pkg.sony_metadaten_nicht", grund=metadaten_grund_text(bau.metadaten_grund, t))
    return ""


#: Wie Dump Forge einen Spielordner ablehnt, der Eintraege enthaelt, die sich nicht umwandeln lassen (``scan.rs``, gemessen 19.11.2026 an der
#: echten Befehlszeile): erst "<Ordner> holds entries that cannot be converted:", dann je Eintrag eine Zeile "  <Art>: <Pfad>", bei vielen
#: gekuerzt mit "  <Art>: ... and N more". Der Wortlaut ist englisch; :func:`fehler_verstaendlich` uebersetzt ihn.
SCAN_KOPF = re.compile(r"^(?:\w+: )?(?P<ordner>.+?) holds entries that cannot be converted:\s*$")
SCAN_MEHR = re.compile(r"^\.\.\. and (?P<n>\d+) more$")
#: Forges Art -> Schluessel des Texts. Forge nennt auch einen Windows-Reparsepunkt (OneDrive-Platzhalter) "symlink (not followed)".
SCAN_ARTEN = {
    "symlink (not followed)": "ps5pkg.forge_scan_link",
    "name is not valid UTF-8": "ps5pkg.forge_scan_utf8",
    "name contains a backslash": "ps5pkg.forge_scan_backslash",
    "hard link (more than one name)": "ps5pkg.forge_scan_hardlink",
    "special file": "ps5pkg.forge_scan_special",
    "unreadable": "ps5pkg.forge_scan_unreadable",
}


def fehler_verstaendlich(text: str, t: "Callable[..., str]") -> str:
    """Forges Fehlertext in der Sprache des Fensters: die Liste "Eintraege, die sich nicht umwandeln lassen", die Absage an ein
    PS4-Update (:data:`PS4_UPDATE_ALLEIN`) und seit 28.12.2026 jeder Fehler, dessen Wortlaut :mod:`forge_meldungen` kennt (etwa die
    Absage an Namen ausserhalb von ASCII im PS4-Paket und die Ursachen unter ``preflight failed:``).

    Jeder andere Text kommt unveraendert zurueck, ebenso eine Zeile mit einer Art, die Forge neu eingefuehrt hat. ``t`` ist die
    Uebersetzungsfunktion des Fensters (``t(schluessel, **werte)``).
    """
    satz = _eigener_satz(text, t)                 # die eigenen Saetze des Moduls (08.12.2026)
    if satz is not None:
        return satz
    if PS4_UPDATE_ALLEIN in str(text):
        return t("ps5pkg.forge_ps4_update")
    zeilen = str(text).splitlines()
    kopf = SCAN_KOPF.match(zeilen[0].strip()) if zeilen else None
    if kopf is None:
        return forge_meldungen.fehler(text, t)
    erg = [t("ps5pkg.forge_scan_kopf", ordner=kopf.group("ordner"))]
    for zeile in zeilen[1:]:
        art, trenner, rest = zeile.strip().partition(": ")
        schluessel = SCAN_ARTEN.get(art)
        if not trenner or schluessel is None:
            erg.append(zeile)                                  # eine unbekannte Art oder Folgezeile: so lassen, nichts verschlucken
            continue
        mehr = SCAN_MEHR.match(rest)
        if mehr:
            # Forge kuerzt die Liste je Art (``MAX_LISTED``), "... and N more" gehoert also zur Art davor. Bei genau einem weiteren Eintrag steht die
            # Einzahl da ("und ein weiterer", "e un altro"): "und 1 weitere" und "e altri 1" waeren falsch.
            rest = t("ps5pkg.forge_scan_mehr_eins") if mehr.group("n") == "1" else t("ps5pkg.forge_scan_mehr", n=mehr.group("n"))
        # Die Zeile baut der Text der Sprache (``forge_scan_zeile``): Franzoesisch setzt ein Leerzeichen vor den Doppelpunkt.
        erg.append(t("ps5pkg.forge_scan_zeile", art=t(schluessel), rest=rest))
    return "\n".join(erg)


def _ganzzahl(wert) -> int:
    """Eine Zahl aus Forges JSON - was keine ist, zaehlt als 0.

    Fortschritt und die Zahlen des Ergebnisses sind Anzeige: Ein Feld in falscher Form darf den Lauf nicht beenden
    (Gesamtpruefung 22.12.2026: ``"total": "viel"`` warf ValueError, ``"stages": 5`` TypeError aus dem Zeilen-Rueckruf - zugesagt
    ist ``wz.Fehler``, die Aufgaben 5 und 6 fangen nur den). Was bisher eine Zahl ergab, ergibt dieselbe.
    """
    try:
        return int(wert or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


class _Strom:
    """Liest Forges Zeilen: Ereignisse (JSON) nach dem Fenster, den Rest verwerfen oder als Fehlertext merken."""

    def __init__(self, zeile: "_Zeile | None", fortschritt: "Callable[[int, str], None] | None") -> None:
        self.zeile = zeile
        self.fortschritt = fortschritt
        self.ergebnis: "dict | None" = None      # Forges {"Ok": {...}} oder {"Err": "..."}
        self.stufen: list = []
        self._gruppen: dict = {}
        self.verworfen = 0
        self.playgo_zu_wenig: "tuple[int, int] | None" = None    # :data:`PLAYGO_ZU_WENIG`, auch ohne ``zeile``
        self.metadaten = ""                      # :data:`METADATEN_GEHOLT` / ``_NICHT`` / ``_GLEICH``, auch ohne ``zeile``
        self.metadaten_playgo = False
        self.metadaten_grund = ""

    def jede(self, text: str) -> None:
        if not text.startswith(_EREIGNIS_ANFANG):
            return                               # die Kurzfassung auf stderr: der Fehlertext kommt aus ``done``
        try:
            e = json.loads(text)
        except ValueError:
            return
        art = e.get("kind")
        if art == "stages":
            stufen = e.get("stages")
            self.stufen = list(stufen) if isinstance(stufen, list) else []
        elif art == "progress" and self.fortschritt:
            gesamt = _ganzzahl(e.get("total"))
            prozent = min(99, int(_ganzzahl(e.get("done")) * 100 / gesamt)) if gesamt > 0 else 0
            self.fortschritt(prozent, str(e.get("stage", "") or ""))
        elif art == "log":
            zeile = str(e.get("line", "") or "")
            treffer = PLAYGO_ZU_WENIG.match(zeile.strip())
            if treffer:
                self.playgo_zu_wenig = (int(treffer.group("spiel")), int(treffer.group("paket")))
            self._metadaten_lesen(zeile.strip())
            self._protokoll(zeile)
        elif art == "done":
            self.ergebnis = e.get("result") if isinstance(e.get("result"), dict) else {}

    def _metadaten_lesen(self, zeile: str) -> None:
        treffer = METADATEN_GEHOLT.match(zeile)
        if treffer:
            self.metadaten = "geholt"
            namen = [n.strip() for n in treffer.group("namen").split(",")]
            self.metadaten_playgo = METADATEN_TABELLE in namen
            return
        treffer = METADATEN_NICHT.match(zeile)
        if treffer:
            self.metadaten, self.metadaten_grund = "nicht", treffer.group("grund").strip()
        elif METADATEN_GLEICH.match(zeile):
            self.metadaten = "gleich"

    def _protokoll(self, zeile: str) -> None:
        if not zeile or not self.zeile:
            return
        for gruppe in _GRUPPEN:
            if zeile.startswith(gruppe):
                n = self._gruppen.get(gruppe, 0) + 1
                self._gruppen[gruppe] = n
                if n > _GRUPPE_ZEIGEN:
                    self.verworfen += 1
                    return
        self.zeile(zeile)

    def rest_melden(self) -> None:
        if self.verworfen and self.zeile:
            self.zeile(EIGENE_SAETZE["weitere_zeilen"].format(n=self.verworfen))


def bauen(werkzeug: str, quelle: str, ziel: str, *, kraken: str = "fast", voll_pruefen: bool = False,
          backport_entfernen: bool = False, kerne: int = 0, zeile: "_Zeile | None" = None,
          fortschritt: "Callable[[int, str], None] | None" = None, abbruch: "_Abbruch | None" = None,
          popen_extra: "dict | None" = None, vorspann: "tuple[str, ...]" = (), format: str = "pkg",
          stufe: "int | None" = None, entpacken: str = "", sony_metadaten: bool = False) -> ForgeBau:
    """Baut aus einem Spielordner oder Abbild ein Debug-Paket (``convert --to pkg``) und gibt das Ergebnis zurueck.

    Mit ``format`` eines der Abbildformate (:data:`ABBILD_ZIELE`) entsteht statt des Pakets ein Abbild - aus einem Ordner,
    einem Abbild oder einem ``.pkg``, im Strom und ohne Zwischenordner (``stufe``: zlib-Stufe fuer ``ffpfsc``).

    Args:
        ziel: Der vollstaendige Pfad der entstehenden ``.pkg`` (**Datei**). Forge schreibt zuerst ``<ziel>.<Kennung>.part``
            daneben, liest es zurueck und benennt es erst nach bestandener Pruefung um (``rename_no_replace``: eine
            vorhandene Datei wird nicht ersetzt - das Fenster fragt vorher).
        kraken: ``fast`` (Vorgabe des Programms), ``balanced``, ``smallest`` (~2,6 % kleiner, ~9-mal langsamer; Forges eigene
            Vorgabe am Rechner seit 0.6.2) oder ``stored``.
        voll_pruefen: ``--full-verify`` - das Ergebnis wird Byte fuer Byte gelesen (Vorgabe: Stichprobe).
        backport_entfernen: ``--remove-backport`` - die Backport-Bibliotheken aus ``fakelib/`` weglassen (bei einem gepackten
            Spiel nur zusammen mit ``entpacken``: Forge verweigert es sonst).
        entpacken: ``"lz4"`` oder ``"zstd"``: die Packs der Quelle beim Bauen entpacken (:func:`convert_argumente`).
        sony_metadaten: ``--restore-metadata`` (nur nach Ja des Anwenders); was daraus wurde, steht in ``ForgeBau.metadaten``.
        zeile: Protokollzeilen Forges (gruppierte Wiederholungen gekuerzt).
        fortschritt: ``(Prozent 0..99, Stufe)``; die Stufen heissen ``scan``, ``preflight``, ``check``, ``plan``,
            ``compress``, ``write``, ``verify``, ``finalize`` (``extract`` zuerst bei einem Archiv).
        vorspann: nur fuer Tests (``werkzeug`` ist dann der Python-Aufruf, ``vorspann`` das Skript).

    Raises:
        wz.Fehler: Forge scheitert (mit seinem Text), liefert kein Ergebnis oder die Ausgabedatei fehlt; ``abgebrochen``
            beim Abbruch (``wz.laufen`` beendet den Prozess samt Kindern; das Fenster raeumt die ``.part`` danach weg).
    """
    if (backport_entfernen or sony_metadaten) and quelle_ist_ps4(quelle):
        # Forge lehnt beide Schalter bei einem PS4-Spiel ab ("a PS4 game takes no ... backport ..."): Die gespeicherte Wahl
        # "Backport-Bibliotheken weglassen" liess jedes PS4-Paket scheitern (Gesamtpruefung 28.12.2026).
        backport_entfernen = sony_metadaten = False
    argumente = [*vorspann, *convert_argumente(quelle, ziel, kraken=kraken, voll_pruefen=voll_pruefen,
                                               backport_entfernen=backport_entfernen, kerne=kerne, format=format,
                                               stufe=stufe, entpacken=entpacken, sony_metadaten=sony_metadaten)]
    os.makedirs(os.path.dirname(os.path.abspath(ziel)) or ".", exist_ok=True)
    erg = _ausfuehren(werkzeug, argumente, ziel, zeile=zeile, fortschritt=fortschritt, abbruch=abbruch, popen_extra=popen_extra)
    if sony_metadaten and not erg.metadaten:
        # Verlangt, aber keine der Zeilen kam (anderer Wortlaut einer neuen Forge-Fassung): Das Protokoll soll das sagen, statt zu
        # schweigen (Pruefung 15.12.2026).
        erg.metadaten = "unklar"
    return erg


def _ausfuehren(werkzeug: str, argumente: "list[str]", ziel: str, *, zeile: "_Zeile | None", fortschritt, abbruch: "_Abbruch | None",
                popen_extra: "dict | None") -> ForgeBau:
    """Startet Forge mit ``argumente`` (``convert`` oder ``edit``: beide melden sich mit demselben Ereignisstrom) und liest das Ergebnis."""
    strom = _Strom(zeile, fortschritt)
    rc, aus = wz.laufen(werkzeug, argumente, zeile=strom.jede, abbruch=abbruch, popen_extra=popen_extra, einzug=True)
    if rc == -1:
        raise wz.Fehler("abgebrochen")
    strom.rest_melden()
    ergebnis = strom.ergebnis
    if ergebnis is not None and "Err" in ergebnis:
        raise wz.Fehler(str(ergebnis["Err"]))
    if rc != 0:
        text = _fehlertext(aus)
        if ergebnis is None and not any(z.lstrip().startswith("ps5-dump-forge:") for z in str(aus).splitlines()):
            # Kein Fehlersatz, kein Ergebnis: Forge starb (Virenscanner, Speicher, Absturz). Bis zum 30.12.2026 stand die letzte
            # gewoehnliche Protokollzeile als Fehler da (Gesamtpruefung).
            text = EIGENE_SAETZE["beendet"].format(rc=rc, zeilen="-" if text == EIGENE_SAETZE["ohne_text"] else text)
        raise wz.Fehler(text)
    if ergebnis is None or not isinstance(ergebnis.get("Ok"), dict):
        raise wz.Fehler(EIGENE_SAETZE["kein_ergebnis"].format(grund=_fehlertext(aus)))
    ok = ergebnis["Ok"]
    pruef = ok.get("verify") if isinstance(ok.get("verify"), dict) else {}
    pfad = str(ok.get("output", "") or ziel)
    if not os.path.isfile(pfad):
        raise wz.Fehler(EIGENE_SAETZE["ausgabe_fehlt"].format(pfad=pfad))
    return ForgeBau(
        pfad=pfad, bytes=_ganzzahl(ok.get("bytes")), dateien=_ganzzahl(ok.get("files")),
        pruefungen=[str(z) for z in ok["checks"]] if isinstance(ok.get("checks"), list) else [],
        modus=str(pruef.get("mode", "fast") or "fast"),
        geprueft_bytes=_ganzzahl(pruef.get("checked_bytes")), gesamt_bytes=_ganzzahl(pruef.get("total_bytes")),
        proben=_ganzzahl(pruef.get("samples")), playgo_zu_wenig=strom.playgo_zu_wenig, metadaten=strom.metadaten,
        metadaten_playgo=strom.metadaten_playgo, metadaten_grund=strom.metadaten_grund)


# ------------------------------------------------------------------------------------------------------- NG nachsetzen
# Nutzerwunsch 05.12.2026: "die aktuellste AMPR EMU NG Version fuer Dump Forge nutzen". Forge setzt beim Umwandeln in ein Abbild die
# ampr-emu-ng ein, die es selbst mitbringt (0.6.2: 0.5.1, "replacing the game's runtime at fakelib/libSceAmpr.sprx with the bundled
# ampr-emu-ng 0.5.1"), auch wenn das Programm schon eine neuere im Versionsspeicher hat. Einen Schalter fuer eine andere Laufzeit hat
# ``convert`` nicht; ``edit --add`` tauscht die Datei im fertigen Abbild. Gemessen 05.12.2026 mit Forge 0.6.2 am Testspiel (262 MB):
# ``.ffpkg``, ``.exfat`` und Ordner an Ort und Stelle, ``.ffpfs``/``.ffpfsc`` nur mit ``--rebuild``; ungepackt schreibt Forge dabei
# ``ampr_emu.index`` neu ("the edits change them"), in einem LZ4- oder zstd-gepackten Abbild bleibt der Index unberuehrt (1 Aenderung);
# ``inspect`` danach in allen sechs Faellen ``runtime_version`` 0.5.2. Eine spaetere Umwandlung behaelt die neuere NG.

#: Wo die AMPR-Laufzeit im Spiel liegt (Forges Spielpfad, mit ``/``).
LAUFZEIT_PFAD = "fakelib/libSceAmpr.sprx"

#: So nennt Forges ``inspect`` die Laufzeit ampr-emu-ng (``lz4.runtime``) - nach dem Format seiner Packs, auch in einem Spiel ohne Packs
#: (gemessen 05.12.2026: ``"zstd"`` mit ``runtime_version`` "0.5.1"; der AMPR EMU von drakmor heisst ``"other"``).
LAUFZEIT_NG = "zstd"

#: Diese Abbilder aendert ``edit`` nur mit ``--rebuild`` (ein neues Abbild neben dem alten, das danach darueber umbenannt wird); ``.ffpkg``,
#: ``.exfat`` und einen Ordner an Ort und Stelle (mit einem Rueckgaengig-Journal daneben).
EDIT_NEU_SCHREIBEN = ("ffpfs", "ffpfsc")


@dataclass
class NgTausch:
    """Was :func:`ng_einsetzen` an einem fertigen Abbild getan hat."""

    #: Die Fassung von ampr-emu-ng im Abbild vor dem Tausch; ``""``: keine NG darin (oder Forge konnte das Abbild nicht lesen).
    vorher: str = ""
    #: Die Fassung danach, nachgemessen mit ``inspect`` (gleich ``vorher``, wenn nichts zu tun war).
    nachher: str = ""
    #: Forges Text, wenn ``inspect`` oder ``edit`` scheiterte - das Abbild ist dann lesbar und traegt ``nachher`` (meist ``vorher``).
    fehler: str = ""

    @property
    def getauscht(self) -> bool:
        return bool(self.vorher and self.nachher and self.vorher != self.nachher and not self.fehler)


def fassung_teile(text) -> "tuple[int, ...]":
    """``"0.5.2"`` -> ``(0, 5, 2)``; ``()`` ohne Ziffern. Hoechstens 18 Ziffern je Zahl (``int`` wirft bei sehr langen Folgen)."""
    return tuple(int(z) for z in re.findall(r"[0-9]{1,18}", str(text or "")))


def ng_fassung(daten: dict) -> str:
    """Die Fassung von ampr-emu-ng in einem Spiel nach Forges ``inspect``-Antwort; ``""``, wenn keine NG darin liegt."""
    lz4 = daten.get("lz4") if isinstance(daten, dict) and isinstance(daten.get("lz4"), dict) else {}
    if str(lz4.get("runtime") or "").strip().lower() != LAUFZEIT_NG:
        return ""
    return str(lz4.get("runtime_version") or "").strip()


def ng_aelter(im_spiel: str, neueste: str) -> bool:
    """Ist die NG im Spiel aelter als ``neueste``? Fehlt auf einer Seite eine lesbare Fassung: nein (nichts raten)."""
    ist, neu = fassung_teile(im_spiel), fassung_teile(neueste)
    return bool(ist and neu and ist < neu)


def edit_argumente(abbild: str, hinzu, *, neu_schreiben: bool = False, loeschen: "Iterable[str]" = (), kraken: str = "",
                   ausgabe: str = "") -> "list[str]":
    """Die Argumente fuer ``ps5-dump-forge edit <abbild> --add <von>:<nach> ...`` (rein, ohne Start).

    ``hinzu``: Paare (Datei oder Ordner auf dem Rechner, Spielpfad mit ``/``). Forge trennt am **ersten** Doppelpunkt, ein Laufwerk
    (``C:\\x``) bleibt dabei auf der linken Seite (Hilfetext). ``neu_schreiben``: ``--rebuild`` (:data:`EDIT_NEU_SCHREIBEN`).

    ``loeschen``: Dateien oder Ordner im Spiel; ein Pfad, den es dort nicht gibt, laesst ``edit`` scheitern (gemessen 25.12.2026).
    ``kraken``: Kompressionsstufe eines Pakets - ohne sie nimmt ``edit`` die staerkste, nicht die des Baus. ``ausgabe``: in eine neue
    Datei schreiben, das Abbild bleibt unberuehrt.
    """
    argumente = ["edit", abbild]
    for von, nach in hinzu:
        argumente += ["--add", "%s:%s" % (von, str(nach).replace("\\", "/").lstrip("/"))]
    for pfad in loeschen:
        argumente += ["--delete", pfad]
    if neu_schreiben:
        argumente.append("--rebuild")
    if kraken in KRAKEN_STUFEN:
        argumente += ["--kraken", kraken]
    if ausgabe:
        argumente += ["-o", ausgabe]
    return argumente


def aendern(werkzeug: str, argumente: "list[str]", ziel: str, *, zeile: "_Zeile | None" = None,
            fortschritt: "Callable[[int, str], None] | None" = None, abbruch: "_Abbruch | None" = None,
            popen_extra: "dict | None" = None) -> ForgeBau:
    """Startet ``edit`` mit den Argumenten aus :func:`edit_argumente`; ``ziel`` ist die Datei, die danach da sein muss.

    Raises:
        wz.Fehler: ``abgebrochen`` oder Forges Fehlermeldung.
    """
    return _ausfuehren(werkzeug, argumente, ziel, zeile=zeile, fortschritt=fortschritt, abbruch=abbruch, popen_extra=popen_extra)


#: Forges Protokoll zum Rueckgaengigmachen einer Aenderung an Ort und Stelle (``edit`` ohne ``--rebuild``): ``<Abbild>.forge-undo``
#: neben dem Abbild (``ps5-dump-forge-patch``, ``journal_path``). Wird ``edit`` hart beendet, bleibt es liegen - und solange es da
#: liegt, lehnt Forge ``convert`` fuer diese Datei ab ("an earlier edit of this image was interrupted: open it in Edit to restore it
#: first"; gemessen 28.12.2026 an Forge 0.7.3 mit ``.exfat``, ``.ffpkg``, ``.ffpfsc`` und ``.pkg``, auch mit einer fremden Datei
#: dieses Namens). ``inspect`` liest ein solches Abbild ohne Fehler und ohne Befund (nur das Feld ``interrupted_edit`` sagt es).
JOURNAL_ENDUNG = ".forge-undo"
#: Nur bei diesen Endungen setzt Forge die Sperre (``Kind::of``: Abbilder und Pakete). Einen Ordner oder ein Archiv aendert es nie an
#: Ort und Stelle - eine gleichnamige Datei daneben stoert dort nicht, und ``edit --check`` raeumt sie auch nicht weg.
_JOURNAL_FUER = (".exfat", ".ffpkg", ".ufs2", ".ffpfs", ".ffpfsc", ".pkg")
#: ``edit`` verlangt eine Aenderung; mit ``--check`` wird dieser Ordner nie angelegt (:func:`wiederherstellen`).
_PROBE_ORDNER = "ps5conv_wiederherstellen"


def aendern_unterbrochen(pfad: str) -> bool:
    """Liegt neben dieser Datei Forges Protokoll einer unterbrochenen Aenderung (:data:`JOURNAL_ENDUNG`)?

    Dasselbe Merkmal, an dem Forge die Datei ablehnt (``refuse_interrupted_edit``) - ohne einen Aufruf der Befehlszeile. Ein
    Spielordner oder Archiv hat keines (:data:`_JOURNAL_FUER`).
    """
    try:
        return (str(pfad).lower().endswith(_JOURNAL_FUER) and os.path.isfile(pfad)
                and os.path.lexists(str(pfad) + JOURNAL_ENDUNG))
    except (OSError, ValueError):
        return False


#: Pausen, in denen :func:`in_gebrauch` einem Programm Zeit laesst, das die Datei nur kurz offen hat (Virenwaechter, Indexdienst,
#: ein Lesen des Programms selbst), bevor es "in Gebrauch" meldet. Ein Aendern in Dump Forge haelt das Abbild die ganze Zeit offen.
_GEBRAUCH_PAUSEN = (0.4, 0.6)
#: Name fuer ein Programm, das die Datei aendert, sich aber nicht benennen laesst (:func:`_aendert_sich`).
GEBRAUCH_UNBEKANNT = "?"


def _benutzer_windows(pfade: "list[str]") -> "list[str] | None":
    """Windows: die Programme, die eine der Dateien offen haben - ueber den Neustart-Manager, ohne die Datei selbst zu oeffnen.

    Ein Oeffnen "ohne Teilen" faende es auch heraus, sperrte die Datei aber fuer einen Augenblick gegen alle anderen - auch gegen
    ein Dump Forge, das sie in diesem Augenblick oeffnen will. ``RmGetList`` fragt nur. Der eigene Prozess zaehlt nicht.
    """
    import ctypes
    from ctypes import wintypes

    class _Prozess(ctypes.Structure):
        _fields_ = [("dwProcessId", wintypes.DWORD), ("ProcessStartTime", wintypes.FILETIME)]

    class _Info(ctypes.Structure):
        _fields_ = [("Process", _Prozess), ("strAppName", wintypes.WCHAR * 256), ("strServiceShortName", wintypes.WCHAR * 64),
                    ("ApplicationType", ctypes.c_int), ("AppStatus", wintypes.ULONG), ("TSSessionId", wintypes.DWORD),
                    ("bRestartable", wintypes.BOOL)]

    try:
        rm = ctypes.WinDLL("rstrtmgr", use_last_error=True)
    except OSError:
        return None
    sitzung = wintypes.DWORD(0)
    if rm.RmStartSession(ctypes.byref(sitzung), 0, ctypes.create_unicode_buffer(33)):
        return None
    try:
        dateien = (wintypes.LPCWSTR * len(pfade))(*pfade)
        if rm.RmRegisterResources(sitzung, len(pfade), dateien, 0, None, 0, None):
            return None
        for _versuch in range(3):                    # zwischen beiden Aufrufen kann ein Programm dazukommen: dann noch einmal
            noetig, anzahl, gruende = wintypes.UINT(0), wintypes.UINT(0), wintypes.DWORD(0)
            rc = rm.RmGetList(sitzung, ctypes.byref(noetig), ctypes.byref(anzahl), None, ctypes.byref(gruende))
            if rc == 0:
                return []
            if rc != 234:                            # ERROR_MORE_DATA heisst: Es gibt Eintraege
                return None
            infos = (_Info * noetig.value)()
            anzahl = wintypes.UINT(noetig.value)
            rc = rm.RmGetList(sitzung, ctypes.byref(noetig), ctypes.byref(anzahl), infos, ctypes.byref(gruende))
            if rc == 0:
                eigen = os.getpid()
                return [str(i.strAppName) or "PID %d" % i.Process.dwProcessId
                        for i in infos[:anzahl.value] if i.Process.dwProcessId != eigen]
            if rc != 234:
                return None
        return None
    finally:
        rm.RmEndSession(sitzung)


def _benutzer_proc(pfade: "list[str]", wurzel: str = "/proc") -> "list[str] | None":
    """Linux: die Programme, die eine der Dateien offen haben - aus ``/proc/<pid>/fd``. Fremde Prozesse anderer Benutzer bleiben
    unsichtbar (kein Lesezugriff); der eigene Prozess zaehlt nicht."""
    try:
        eintraege = os.listdir(wurzel)
    except OSError:
        return None
    ziele = {os.path.realpath(p) for p in pfade}
    eigen = str(os.getpid())
    namen = []
    for pid in eintraege:
        if not pid.isdigit() or pid == eigen:
            continue
        ordner = os.path.join(wurzel, pid, "fd")
        try:
            offen = os.listdir(ordner)
        except OSError:
            continue
        for fd in offen:
            try:
                if os.readlink(os.path.join(ordner, fd)) not in ziele:
                    continue
            except OSError:
                continue
            try:
                with open(os.path.join(wurzel, pid, "comm"), encoding="utf-8", errors="replace") as datei:
                    name = datei.read().strip()
            except OSError:
                name = ""
            namen.append(name or "PID " + pid)
            break
    return namen


def _benutzer_lsof(pfade: "list[str]") -> "list[str] | None":
    """macOS (und was sonst ``lsof`` hat): die Programme, die eine der Dateien offen haben. Der eigene Prozess zaehlt nicht."""
    try:
        lauf = subprocess.run(["lsof", "-F", "pc", "--", *pfade], capture_output=True, text=True, timeout=10,
                              stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if lauf.returncode not in (0, 1):                # 1 = niemand hat sie offen
        return None
    eigen, namen, pid = str(os.getpid()), [], ""
    for zeile in lauf.stdout.splitlines():
        if zeile.startswith("p"):
            pid = zeile[1:].strip()
        elif zeile.startswith("c") and pid and pid != eigen:
            namen.append(zeile[1:].strip() or "PID " + pid)
            pid = ""
    return namen


def _benutzer(pfade: "list[str]") -> "list[str] | None":
    """Die fremden Programme, die eine der Dateien gerade offen haben; ``None``, wenn es sich hier nicht feststellen laesst."""
    if os.name == "nt":
        return _benutzer_windows(pfade)
    if os.path.isdir("/proc/self/fd"):
        return _benutzer_proc(pfade)
    return _benutzer_lsof(pfade)


def _aendert_sich(pfade: "list[str]", pausen: "tuple[float, ...]" = _GEBRAUCH_PAUSEN) -> bool:
    """Aendern sich Groesse oder Zeitstempel einer der Dateien, waehrend man zusieht? Der Ersatz, wo sich die Programme nicht
    auflisten lassen (:func:`_benutzer` liefert ``None``)."""
    def stand() -> list:
        werte = []
        for pfad in pfade:
            try:
                angaben = os.stat(pfad)
                werte.append((angaben.st_size, angaben.st_mtime_ns))
            except OSError:
                werte.append(None)
        return werte

    vorher = stand()
    for pause in pausen:
        time.sleep(pause)
        if stand() != vorher:
            return True
    return False


def in_gebrauch(pfad: str) -> str:
    """Hat gerade ein anderes Programm dieses Abbild oder sein Protokoll offen - laeuft das Aendern in Dump Forge also noch?

    Forge sperrt ein Abbild beim Aendern nicht (es oeffnet es zum Lesen und Schreiben ohne Ausschluss), und sein Protokoll liegt
    waehrenddessen genauso daneben wie nach einem harten Ende. Ein Wiederherstellen mitten hinein zerstoerte das Abbild. Bis zum
    28.12.2026 stand davor nur ein Satz in der Rueckfrage; seitdem prueft das Programm es selbst (gemessen an Forge 0.7.3 unter
    Windows und Linux: waehrend ``edit`` laeuft, nennt die Abfrage ``ps5-dump-forge``; nach seinem Ende und nach einem harten
    Ende niemanden).

    Ein Programm, das die Datei nur kurz offen hat, zaehlt nicht (:data:`_GEBRAUCH_PAUSEN`): Nur wer nach den Pausen immer noch
    daran haengt, haelt sie in Gebrauch. Das kostet nur dann Zeit, wenn beim ersten Blick jemand die Datei offen hat.

    Returns:
        ``""``: frei. Sonst die Namen der Programme (mit Komma getrennt) - oder :data:`GEBRAUCH_UNBEKANNT`, wo sich die Programme
        nicht auflisten lassen und die Datei oder ihr Protokoll sich gerade aendert.
    """
    ganz = os.path.abspath(str(pfad))
    pfade = [p for p in (ganz, ganz + JOURNAL_ENDUNG) if os.path.isfile(p)]
    if not pfade:
        return ""
    wer: "list[str] | None" = []
    for pause in (0.0, *_GEBRAUCH_PAUSEN):
        if pause:
            time.sleep(pause)
        try:
            wer = _benutzer(pfade)
        except Exception as exc:  # noqa: BLE001 - eine Vorsicht vor dem Wiederherstellen, kein Hindernis fuer den Lauf
            logger.debug("Wer %s offen hat, ist nicht feststellbar: %s", ganz, exc)
            wer = None
        if not wer:
            break
    if wer is None:
        return GEBRAUCH_UNBEKANNT if _aendert_sich(pfade) else ""
    return ", ".join(sorted(set(wer)))


def gebrauch_fehler(pfad: str) -> str:
    """Der eigene Satz (:data:`EIGENE_SAETZE`), wenn das Abbild gerade in Gebrauch ist (:func:`in_gebrauch`) - sonst ``""``.

    Deutsch fuer Protokolldatei und Ausnahme; im Fenster uebersetzt ihn :func:`fehler_verstaendlich`.
    """
    wer = in_gebrauch(pfad)
    if not wer:
        return ""
    if wer == GEBRAUCH_UNBEKANNT:
        return EIGENE_SAETZE["wird_geaendert"].format(pfad=str(pfad))
    return EIGENE_SAETZE["in_gebrauch"].format(pfad=str(pfad), wer=wer)


def ist_gebrauch_fehler(text: str) -> bool:
    """Ob ``text`` einer der beiden Saetze von :func:`gebrauch_fehler` ist (auch als Text der Ausnahme aus :func:`wiederherstellen`).

    Fuer die Aufrufer: Das ist kein Fehler von Dump Forge und gilt nur fuer den Augenblick - kein "Dump Forge meldet einen Fehler"
    davor, und nichts, was sich ein Lauf als Ergebnis merkt.
    """
    text = str(text).strip()
    return any(_SATZ_MUSTER[kennung].match(text) for kennung in ("in_gebrauch", "wird_geaendert"))


def wiederherstellen(werkzeug: str, abbild: str, *, abbruch: "_Abbruch | None" = None, popen_extra: "dict | None" = None,
                     vorspann: "tuple[str, ...]" = ()) -> None:
    """Laesst Forge ein Abbild nach einer unterbrochenen Aenderung wiederherstellen (das Protokoll daneben abschliessen).

    Forge schliesst das Protokoll ab, bevor es ein Abbild zum Aendern oeffnet - auch bei ``edit --check``, das selbst nichts aendert
    ("an interrupted edit's undo journal beside the image is settled first"). Gemessen am 28.12.2026 an Forge 0.7.3: nach 14 hart
    beendeten Aenderungen an ``.exfat`` und ``.ffpkg`` war das Protokoll danach weg und der Inhalt Datei fuer Datei der des unberuehrten
    Abbilds; ein Abbild ohne Protokoll bleibt Byte fuer Byte gleich. Der Ordnername hinter ``--mkdir`` spielt keine Rolle (gemessen
    auch mit einem, den es im Abbild schon gibt).

    Das aendert die Quelle des Anwenders: Wer das aufruft, hat vorher gefragt (Fenster "7. PKG / FPKG" und Aufgaben 5/6). Laeuft das
    Aendern in Dump Forge gerade noch, stellt diese Funktion nicht wieder her (:func:`in_gebrauch`): Forge sperrt das Abbild dabei
    nicht, und sein Protokoll liegt dann ebenso daneben. Geprueft wird hier, unmittelbar vor dem Aufruf - die Rueckfrage davor kann
    lange offen gestanden haben.

    Raises:
        wz.Fehler: ``abgebrochen`` (nur solange das Protokoll noch daneben liegt: Kam der Abbruch erst, als Forge es schon
            abgeschlossen hatte, ist das Abbild wiederhergestellt, und die Funktion kehrt normal zurueck);
            :data:`EIGENE_SAETZE` ``in_gebrauch`` / ``wird_geaendert``, wenn ein anderes Programm das Abbild
            gerade offen hat (nichts wird angefasst); Forges Meldung, wenn es das Protokoll nicht auswerten kann (es bleibt dann
            liegen und das Abbild unberuehrt - gemessen mit einer fremden Datei, dem Protokoll eines anderen Abbilds und einem
            beschaedigten); oder :data:`EIGENE_SAETZE` ``protokoll_bleibt``, wenn es ohne Meldung liegen blieb.
    """
    belegt = gebrauch_fehler(abbild)
    if belegt:
        raise wz.Fehler(belegt)
    rc, aus = wz.laufen(werkzeug, [*vorspann, "edit", abbild, "--mkdir", _PROBE_ORDNER, "--check"], abbruch=abbruch,
                        popen_extra=popen_extra)
    if not aendern_unterbrochen(abbild):
        # Der Rueckgabewert zaehlt nicht: ``--check`` meldet auch eigene Befunde mit 1. Auch ein Abbruch aendert daran nichts, wenn
        # er erst kam, als Forge das Protokoll schon abgeschlossen hatte (es pruefte noch): Das Abbild ist wiederhergestellt. Bis zum
        # Gegenlesen am 28.12.2026 hiess das "abgebrochen" - und der Aufrufer rechnete weiter mit dem, was er vom halb geaenderten
        # Abbild wusste (keine Zeile "wiederhergestellt", keine neue Pruefung der Quelle).
        return
    if rc == -1:
        raise wz.Fehler("abgebrochen")
    # Forges Befund steht hinter "ps5-dump-forge:" (stderr); daneben liegt auf stdout der Bericht von ``--check`` (mehrzeiliges JSON).
    befunde = [z.split(":", 1)[1].strip() for z in str(aus).splitlines() if z.startswith("ps5-dump-forge:")]
    raise wz.Fehler("\n".join(befunde) or EIGENE_SAETZE["protokoll_bleibt"].format(pfad=str(abbild) + JOURNAL_ENDUNG))


def ng_einsetzen(werkzeug: str, abbild: str, laufzeit: str, neueste: str, *, zeile: "_Zeile | None" = None,
                 fortschritt: "Callable[[int, str], None] | None" = None, abbruch: "_Abbruch | None" = None,
                 popen_extra: "dict | None" = None, vorspann: "tuple[str, ...]" = ()) -> NgTausch:
    """Setzt die neueste ampr-emu-ng (``laufzeit``, Fassung ``neueste``) in ein fertiges Abbild, wenn darin eine aeltere NG liegt.

    Nur eine NG wird getauscht: ein Abbild ohne AMPR-Laufzeit oder mit einer anderen (``other``, ``forge_*``) bleibt, wie es ist. Danach
    wird mit ``inspect`` nachgemessen, nicht Forges Erfolgsmeldung geglaubt.

    Raises:
        wz.Fehler: ``abgebrochen``; oder das Abbild laesst sich nach einem gescheiterten ``edit`` nicht mehr lesen - dann taugt es nicht
            zum Ablegen.
    """
    try:
        vorher = ng_fassung(inspect_daten(werkzeug, abbild, abbruch=abbruch, popen_extra=popen_extra, vorspann=vorspann))
    except wz.Fehler as exc:
        if str(exc) == "abgebrochen":
            raise
        return NgTausch(fehler=konsole_ftp.Meldung(str(exc), exc))      # gp5 R5S-1: die Kennung geht mit
    if not ng_aelter(vorher, neueste):
        return NgTausch(vorher=vorher, nachher=vorher)
    argumente = [*vorspann, *edit_argumente(abbild, [(laufzeit, LAUFZEIT_PFAD)],
                                            neu_schreiben=abbild_art(abbild) in EDIT_NEU_SCHREIBEN)]
    fehler = ""
    try:
        _ausfuehren(werkzeug, argumente, abbild, zeile=zeile, fortschritt=fortschritt, abbruch=abbruch, popen_extra=popen_extra)
    except wz.Fehler as exc:
        if str(exc) == "abgebrochen":
            raise
        fehler = konsole_ftp.Meldung(str(exc), exc)
    try:
        nachher = ng_fassung(inspect_daten(werkzeug, abbild, abbruch=abbruch, popen_extra=popen_extra, vorspann=vorspann))
    except wz.Fehler as exc:
        if str(exc) == "abgebrochen":
            raise
        raise wz.Fehler.aus("pkgwz_zweimal", erst=fehler or "Dump Forge edit",
                            dann=konsole_ftp.Meldung(str(exc), exc)) from exc      # gp5 R6C-2: beide Kennungen gehen mit
    if not fehler and nachher != neueste:
        fehler = EIGENE_SAETZE["ng_nicht_drin"].format(fassung=nachher or "-")
    return NgTausch(vorher=vorher, nachher=nachher, fehler=fehler)
