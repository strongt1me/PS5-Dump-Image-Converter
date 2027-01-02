# -*- coding: utf-8 -*-
"""Ruft ``prosperopkg`` auf - das Werkzeug, das PS5-Pakete liest.

Warum ein eigener Prozess und keine eingebundene Bibliothek: Darunter
liegt LibProsperoPkg unter **GPL-3**. Fest dazugelinkt schlaegt die
Lizenz auf das ganze Programm durch. Ueber die Prozessgrenze bleibt die
Trennung sauber - denselben Weg gehen ``mkpfs`` und ``UFS2Tool`` schon.
Einzelheiten stehen in ``ProsperoPkg-2.5/UPSTREAM.md``.

Das Programm nutzt nur ``read`` ("PS4 & PS5 PKG lesen").
"PKG bauen" ist seit dem 02.10.2026 ausgebaut: Die gebauten Pakete
installierten sich, starteten auf der Konsole aber nicht (CE-100096-6).

Das Werkzeug meldet sich zeilenweise; die letzte Zeile traegt das
Ergebnis (``RESULT: <Typ>``). Alles davor ist Fortschritt.
"""
from __future__ import annotations

import logging
import os
import platform
import subprocess
import sys
import threading
from typing import Any, Callable, Iterable

logger = logging.getLogger("PS5Converter.prosperopkg")

#: Der Ordner des Werkzeugs, relativ zum Programm.
WERKZEUGORDNER = "ProsperoPkg-2.5"

#: Die ausfuehrbare Datei je Plattform.
PROGRAMMNAME = "prosperopkg.exe" if sys.platform == "win32" else "prosperopkg"

#: Unterordner je Plattform - wie bei UFS2Tool.
#:
#: Auf dem Mac entscheidet zusaetzlich der Prozessor: Ein x86_64-Bau
#: laeuft auf Apple Silicon nur ueber Rosetta 2, und ohne Rosetta findet
#: macOS gar keine passende Architektur. Deshalb liegen beide Bauten da.
PLATTFORMORDNER = {
    "win32": "win-x64",
    "linux": "linux-x64",
    "darwin": "osx-x64",
}


def plattformordner() -> str:
    """Der Ordnername des Baus fuer diesen Rechner.

    Dieselbe Unterscheidung wie in
    ``werkzeuge_bereitstellen.ufs2tool_kennung``: Betriebssystem **und**
    Prozessor. Ohne den zweiten Teil bekaeme ein Mac mit M-Prozessor den
    Intel-Bau untergeschoben.

    Returns:
        Der Unterordner, oder der Windows-Bau als letzte Zuflucht.
    """
    maschine = (platform.machine() or "").lower()
    arm = maschine in ("arm64", "aarch64")
    if sys.platform == "darwin":
        return "osx-arm64" if arm else "osx-x64"
    return PLATTFORMORDNER.get(sys.platform, "win-x64")


class ProsperoFehler(Exception):
    """Das Werkzeug fehlt, bricht ab oder antwortet unverstaendlich."""


def _suchwurzeln() -> list[str]:
    """Die Stellen, an denen mitgelieferte Ordner liegen koennen.

    Gleiche Reihenfolge wie ``PS5ConverterGUI._mitgeliefert_finden``: im
    entpackten Bundle, neben der Programmdatei, im Arbeitsverzeichnis.
    """
    wurzeln = [getattr(sys, "_MEIPASS", "")]
    try:
        wurzeln.append(os.path.dirname(os.path.abspath(sys.argv[0])))
    except Exception:  # noqa: BLE001
        pass
    wurzeln.append(os.getcwd())
    wurzeln.append(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    return [w for w in wurzeln if w]


def _eigene_bibliotheken_vorziehen(pfad: str) -> str:
    """Liegt in ``libs`` eine eigene Bibliothek, wird aus der Kopie gestartet.

    Der Normalfall - leerer ``libs``-Ordner - kostet nichts: Dann gibt
    ``einsatzordner`` den mitgelieferten Ordner unveraendert zurueck. Ein
    Fehler beim Spiegeln darf einen Aufruf nie verhindern; dann laeuft eben
    das mitgelieferte Werkzeug.
    """
    try:
        from ps5_validator.utils import eigene_bibliotheken
        from ps5_validator.utils.einstellungen import konfigurationsordner

        ordner = eigene_bibliotheken.einsatzordner(
            os.path.dirname(pfad), konfigurationsordner())
        neuer = os.path.join(ordner, os.path.basename(pfad))
        if ordner and os.path.isfile(neuer):
            return neuer
    except Exception as fehler:  # noqa: BLE001
        logger.warning("Eigene Bibliothek nicht einsetzbar: %s", fehler)
    return pfad


def werkzeug_finden() -> str:
    """Der Pfad zu ``prosperopkg``.

    Liegt im Ordner ``libs`` eine eigene ``LibProsperoPkg.dll`` (oder
    ``libScePubTools``), wird stattdessen der Pfad in der Arbeitskopie
    geliefert, in der diese Datei ueber der mitgelieferten liegt - siehe
    ``eigene_bibliotheken``. Der mitgelieferte Ordner bleibt unberuehrt.

    Returns:
        Der Pfad, oder ein leerer String, wenn das Werkzeug fehlt.
    """
    unterordner = plattformordner()
    for wurzel in _suchwurzeln():
        pfad = os.path.join(wurzel, WERKZEUGORDNER, unterordner, PROGRAMMNAME)
        if os.path.isfile(pfad):
            pfad = _eigene_bibliotheken_vorziehen(pfad)
            # Das Ausfuehrungsrecht ueberlebt weder NTFS noch eine ZIP-Datei.
            # Ohne diese Zeile startet der Linux-Bau nicht - derselbe Grund,
            # aus dem werkzeuge_bereitstellen es fuer UFS2Tool setzt.
            if sys.platform != "win32" and not os.access(pfad, os.X_OK):
                try:
                    os.chmod(pfad, os.stat(pfad).st_mode | 0o111)
                except OSError:
                    pass
            return pfad
    return ""


#: Die Sätze, die der Anwender zu sehen bekommt - als Vorgabe. Die
#: Oberfläche reicht über ``texte`` die übersetzte Fassung herein; dieses
#: Modul darf ``i18n`` nicht einbinden und bleibt so ohne Fenster benutzbar.
#: Dasselbe Muster wie in ``pkg_merger.MELDUNGEN``.
MELDUNGEN: dict[str, str] = {
    'nicht_gefunden':
        'prosperopkg wurde nicht gefunden (erwartet in {ordner}/{plattform}/).',
    'zeitgrenze':
        'prosperopkg hat die Zeitgrenze von {sekunden} s überschritten.',
    'lesen_gescheitert':
        'prosperopkg read endete mit {code}: {ausgabe}',
}


def _satz(texte: "dict[str, str] | None", kennung: str, **werte) -> str:
    """Eine Vorlage, übersetzt wenn möglich."""
    vorlage = (texte or {}).get(kennung) or MELDUNGEN[kennung]
    try:
        return vorlage.format(**werte)
    except (KeyError, IndexError, ValueError):
        return MELDUNGEN[kennung].format(**werte)

def _umgebung() -> "dict[str, str] | None":
    """Die Umgebung des Werkzeugs: mit der mitgelieferten .NET-Laufzeit (seit v2.0.17), sonst ``None`` (die eigene, unveraendert)."""
    from ps5_validator.utils import ps5_pkg_werkzeug as wz

    ordner = wz.mitgelieferte_laufzeit(wz.werkzeug_suchen(_suchwurzeln()))
    if not ordner:
        return None
    env = dict(os.environ)
    wz.laufzeit_eintragen(env, ordner)
    return env


def _laufen_lassen(argumente: list[str],
                   melden: Callable[[str], None] | None = None,
                   zeitgrenze: float = 7200.0,
                   prozess_ablage: dict | None = None,
                   texte: "dict[str, str] | None" = None) -> tuple[int, list[str]]:
    """Startet das Werkzeug und reicht jede Zeile weiter, sobald sie kommt.

    Args:
        argumente: Was hinter dem Programmnamen steht.
        melden: Bekommt jede Ausgabezeile. ``None`` schweigt.
        prozess_ablage: Nimmt den laufenden Prozess unter ``"prozess"`` auf,
            damit ein Abbruch ihn beenden kann. Ohne das laeuft er weiter,
            wenn der Aufrufer sein Fenster schliesst - und schreibt weiter in
            den Zielordner. Dasselbe Muster benutzt ``ps4_werkzeug.lauf``.
        zeitgrenze: Nach so vielen Sekunden wird abgebrochen.

    Returns:
        ``(Rueckgabewert, Zeilen)``.
    """
    programm = werkzeug_finden()
    if not programm:
        raise ProsperoFehler(_satz(texte, "nicht_gefunden",
                                   ordner=WERKZEUGORDNER,
                                   plattform=plattformordner()))

    anlauf: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
        "env": _umgebung(),
    }
    if sys.platform == "win32":
        # Ohne das blitzt fuer jeden Aufruf ein Fenster auf.
        anlauf["creationflags"] = 0x08000000     # CREATE_NO_WINDOW

    zeilen: list[str] = []
    # Die Zeitgrenze braucht einen eigenen Wecker. Sie hing bis zum 05.09.2026
    # allein an ``lauf.wait(timeout=...)`` - und dorthin kommt der Ablauf erst,
    # wenn die Schleife darueber fertig ist. ``for zeile in lauf.stdout``
    # blockiert aber ohne jede Frist: Solange das Werkzeug haengt, ohne seine
    # Ausgabe zu schliessen, wartete der Aufrufer unbegrenzt, und der
    # ``TimeoutExpired``-Zweig war praktisch unerreichbar. Der Fall ist nicht
    # gedacht - ein Bau lief am 29.08.2026 ueber 134 Minuten ohne Ergebnis.
    abgelaufen = threading.Event()
    with subprocess.Popen([programm] + argumente, **anlauf) as lauf:
        if prozess_ablage is not None:
            prozess_ablage["prozess"] = lauf

        def _zeit_ist_um() -> None:
            abgelaufen.set()
            try:
                lauf.kill()
            except OSError:
                pass

        wecker = threading.Timer(zeitgrenze, _zeit_ist_um)
        wecker.daemon = True
        wecker.start()
        try:
            for zeile in lauf.stdout or ():
                sauber = zeile.rstrip("\r\n")
                zeilen.append(sauber)
                if melden is not None:
                    melden(sauber)
            lauf.wait()
        finally:
            wecker.cancel()
        if abgelaufen.is_set():
            raise ProsperoFehler(_satz(texte, "zeitgrenze", sekunden="%.0f" % zeitgrenze))
    return (lauf.returncode, zeilen)


def _ergebniszeile(zeilen: Iterable[str]) -> str:
    """Der Wert hinter ``RESULT:``, oder ein leerer String."""
    for zeile in reversed(list(zeilen)):
        if zeile.startswith("RESULT:"):
            return zeile.split(":", 1)[1].strip()
    return ""


#: Was ``read`` als letzte Zeile meldet, wenn die Datei keine PS5-PKG ist.
KEINE_PKG = "NOT_A_PS5_PKG"


def paket_lesen(datei: str,
                melden: Callable[[str], None] | None = None,
                texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Liest den aeusseren Container einer PS5-PKG-Datei.

    Das eigene Entpackwerk des Programms kommt an PS5-Pakete nicht heran -
    an 31 Dateien gemessen. LibProsperoPkg kann es, und die Bibliothek liegt
    ohnehin bei; bis v1.9.2 bot die Huelle davon nur ``build`` an.

    **Gelesen wird nur der aeussere Container.** Kopf, Content-ID und die
    Eintragstabelle. Die eingebettete PFS bleibt ungelesen; die Eintraege
    sind die des Pakets (``param.json``, ``playgo-chunk.dat``, Bilder), nicht
    die des Spielinhalts.

    Args:
        datei: Die ``.pkg``-Datei.
        melden: Bekommt jede Ausgabezeile, sobald sie anfaellt.
        texte: Uebersetzte Fassung von :data:`MELDUNGEN`.

    Returns:
        ``{"ist_pkg": bool, "typ": str, "kopf": {...}, "eintraege": [...],
        "unvollstaendig": int, "zeilen": [str]}``

        ``typ`` ist ``Meta`` (nur Metadaten, ``\\x7FCNT``), ``FullDebug``
        oder ``FullRetail`` (finalisiertes Abbild, ``\\x7FFIH``).
        ``unvollstaendig`` nennt die fehlenden Bytes eines geteilten Satzes,
        sonst 0.

    Raises:
        ProsperoFehler: Das Werkzeug fehlt oder bricht unerwartet ab.
    """
    code, zeilen = _laufen_lassen(["read", "--source", datei], melden,
                                  zeitgrenze=300.0, texte=texte)
    ergebnis = _ergebniszeile(zeilen)

    # Rueckgabewert 3 hat zwei Bedeutungen: "keine PS5-PKG" ist eine
    # Feststellung, kein Fehler - das Programm soll sie anzeigen duerfen,
    # ohne eine Ausnahme zu fangen. Alles andere bleibt ein Fehler.
    if ergebnis == KEINE_PKG:
        return {"ist_pkg": False, "typ": "", "kopf": {}, "eintraege": [],
                "unvollstaendig": 0, "zeilen": zeilen}
    if code != 0:
        raise ProsperoFehler(_satz(texte, "lesen_gescheitert", code=code, ausgabe=" | ".join(zeilen[-3:])))

    kopf: dict = {}
    eintraege: list = []
    fehlend = 0
    for zeile in zeilen:
        if zeile.startswith("ENTRY\t"):
            teile = zeile.split("\t")
            if len(teile) >= 7:
                eintraege.append({
                    "name": teile[1] if teile[1] != "-" else "",
                    "id": teile[2],
                    "offset": _zahl(teile[3]),
                    "groesse": _zahl(teile[4]),
                    "verschluesselt": teile[5] == "encrypted",
                    "schluesselindex": _zahl(teile[6]),
                })
        elif zeile.startswith("UNVOLLSTAENDIG:"):
            fehlend = _zahl(zeile.split(":", 1)[1].split()[0])
        elif ":" in zeile and not zeile.startswith(("RESULT:", "HINWEIS:")):
            name, _, wert = zeile.partition(":")
            name = name.strip()
            if name:
                kopf[name] = wert.strip()

    return {
        "ist_pkg": True,
        "typ": ergebnis,
        "kopf": kopf,
        "eintraege": eintraege,
        "unvollstaendig": fehlend,
        "zeilen": zeilen,
    }


def _zahl(text: str) -> int:
    """Eine Zahl aus einer Ausgabezeile, oder 0.

    Bewusst nachsichtig: Eine unlesbare Zahl darf die uebrigen Angaben nicht
    mitnehmen - der Kopf ist auch ohne sie brauchbar.
    """
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return 0
