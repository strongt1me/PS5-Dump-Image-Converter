# -*- coding: utf-8 -*-
"""Welche Programmfenster arbeiten gerade in einem Arbeitsordner?

Das Aufraeumen alter ``ps5conv_*``-Ordner (am Ende jeder Aufgabe nach zwoelf Stunden, beim Programmstart nach 24) kannte bis
zum 22.12.2026 nur den eigenen Prozess: Stand in einem ersten Programmfenster seit dem Vortag "Abbild bearbeiten" offen,
loeschte ein zweites Fenster dessen Arbeitsordner am Ende seiner naechsten Aufgabe - der Ordner aendert seine Zeit nicht mehr,
sobald er angelegt ist (Gesamtpruefung 22.12.2026).

Darum traegt sich jeder Prozess, der in einem Arbeitsordner anlegt, dort mit einer kleinen Datei ein
(``.ps5conv_fenster_<PID>.json``: PID und Startzeit des Prozesses). Das Aufraeumen liest die Eintraege der ANDEREN Prozesse,
entfernt die von beendeten (PID weg oder Startzeit anders - die PID wurde neu vergeben) und laesst jeden Ordner stehen, der
erst entstand, nachdem das aelteste andere laufende Fenster gestartet war: Nur so einer kann ihm gehoeren. Was aelter ist als
jedes laufende Fenster, ist ein Rest wie bisher.

Ohne ``psutil`` (in jeder gebauten Fassung enthalten) bleibt alles beim Alten: Es wird weder eingetragen noch geschuetzt.
In den Arbeitsordnern selbst liegt nichts - eine Datei darin kaeme mit ins Abbild.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import sys
import threading

logger = logging.getLogger(__name__)

#: Name der Eintragsdatei: ``ANFANG`` + PID + ``ENDE``. Kein Name, den ``betriebsdiagnose.rest_art`` als Rest meldet.
ANFANG = ".ps5conv_fenster_"
ENDE = ".json"
#: So viel frueher als der Start des aeltesten anderen Fensters darf ein Ordner entstanden sein und gilt noch als moeglicher
#: Besitz (Uhren und Zeitstempel der Dateisysteme sind nicht sekundengenau; FAT rundet auf zwei Sekunden).
TOLERANZ_S = 120.0
#: Weicht die Startzeit des Prozesses mit dieser PID so weit von der eingetragenen ab, ist es ein anderer Prozess.
_GLEICHER_PROZESS_S = 2.0

_SCHLOSS = threading.Lock()
#: normalisierter Ordner -> Pfad der eigenen Eintragsdatei.
_EIGENE: "dict[str, str]" = {}
#: normalisierter Ordner -> frueheste Entstehungszeit eines Ordners, den dieses Fenster von einem frueheren Lauf uebernommen hat.
_SEIT: "dict[str, float]" = {}


def _startzeit(pid: int) -> "float | None":
    """Die Startzeit des Prozesses ``pid`` in Sekunden seit 1970 - ``None``, wenn es ihn nicht (mehr) gibt.

    Raises:
        RuntimeError: nicht feststellbar (kein ``psutil``, Zugriff verweigert) - der Aufrufer entscheidet dann vorsichtig.
    """
    try:
        import psutil  # noqa: PLC0415 - erst hier: nur das Aufraeumen und das Anlegen brauchen es
    except ImportError as exc:
        raise RuntimeError("psutil fehlt") from exc
    try:
        if not psutil.pid_exists(pid):
            return None
        return float(psutil.Process(pid).create_time())
    except (psutil.NoSuchProcess, OverflowError):
        return None                                     # auch eine Nummer, die kein Prozess tragen kann (``OverflowError``)
    except (psutil.Error, OSError) as exc:
        raise RuntimeError(str(exc)) from exc


def _starttakte(pid: int) -> str:
    """Linux: die Startzeit in Takten seit dem Hochfahren (``/proc/<pid>/stat``, Feld 22) - sonst leer.

    ``create_time`` rechnet dort die Hochfahrzeit der **heutigen** Uhr dazu: Nach einem Uhrsprung (Abgleich nach dem Ruhezustand)
    galt ein laufendes Fenster als "PID neu vergeben", und sein Eintrag verschwand. Die Takte aendern sich nicht.
    """
    if not sys.platform.startswith("linux"):
        return ""
    try:
        with open("/proc/%d/stat" % pid, "rb") as fh:
            return fh.read().rpartition(b")")[2].split()[19].decode("ascii")
    except (OSError, IndexError, ValueError):
        return ""


def eintragsdatei(ordner: str, pid: int) -> str:
    """Der Pfad der Eintragsdatei des Prozesses ``pid`` in ``ordner``."""
    return os.path.join(ordner, "%s%d%s" % (ANFANG, int(pid), ENDE))


def anmelden(ordner: str, seit: "float | None" = None) -> bool:
    """Traegt diesen Prozess als Nutzer des Arbeitsordners ``ordner`` ein - einmal je Ordner, beim Beenden wieder ausgetragen.

    ``seit``: Ab wann entstandene Ordner diesem Fenster gehoeren koennen, wenn das vor seinem Start liegt - ein fortgesetzter Lauf
    arbeitet im Ordner des abgebrochenen weiter (:func:`fortgesetzt`).

    Kein Fehler dringt nach aussen: Der Eintrag ist ein Schutz fuer andere Fenster, kein Hindernis fuer die Arbeit.
    """
    if not ordner:
        return False
    schluessel = os.path.normcase(os.path.abspath(ordner))
    with _SCHLOSS:
        bisher = _SEIT.get(schluessel)
        if seit is None or (bisher is not None and bisher <= seit):
            seit = bisher
        if os.path.isfile(_EIGENE.get(schluessel, "")) and seit == bisher:
            return True                                 # fehlt die Datei inzwischen (von Hand geloescht), wird sie neu geschrieben
        try:
            start = _startzeit(os.getpid())
        except RuntimeError as exc:
            logger.debug("Programmfenster nicht eintragbar (%s)", exc)
            return False
        if start is None:
            return False
        pfad = eintragsdatei(ordner, os.getpid())
        try:
            with open(pfad, "w", encoding="utf-8") as fh:
                json.dump({"pid": os.getpid(), "start": start, "takte": _starttakte(os.getpid()), "seit": seit}, fh)
        except OSError as exc:
            logger.debug("Programmfenster in %s nicht eintragbar: %s", ordner, exc)
            return False
        if not _EIGENE:
            atexit.register(abmelden)
        _EIGENE[schluessel] = pfad
        if seit is not None:
            _SEIT[schluessel] = seit
        return True


def fortgesetzt(pfad: str) -> bool:
    """Dieses Fenster setzt einen abgebrochenen Lauf in dessen Arbeitsordner ``pfad`` fort: Er ist aelter als das Fenster und gehoert
    ihm trotzdem (Gegenlesen 22.12.2026)."""
    try:
        return anmelden(os.path.dirname(os.path.abspath(pfad)), entstanden(pfad))
    except OSError:
        return False


def abmelden() -> None:
    """Entfernt alle Eintraege dieses Prozesses (beim Beenden)."""
    with _SCHLOSS:
        pfade = list(_EIGENE.values())
        _EIGENE.clear()
        _SEIT.clear()
    for pfad in pfade:
        try:
            os.remove(pfad)
        except OSError:
            pass


def fremde_starts(ordner: str) -> "list[float]":
    """Die Startzeiten der ANDEREN laufenden Programmfenster, die in ``ordner`` eingetragen sind.

    Eintraege beendeter Prozesse werden dabei entfernt, auch unlesbare (Absturz beim Schreiben). Ein Eintrag, dessen Prozess
    sich nicht pruefen laesst, zaehlt als laufend (lieber einen Rest zu lange liegen lassen als einen Arbeitsordner loeschen).
    Kein Fehler dringt nach aussen - gerufen wird das vor jedem Anlegen eines Arbeitsordners.
    """
    try:
        namen = os.listdir(ordner)
    except OSError:
        return []
    starts: list[float] = []
    for name in namen:
        if not (name.startswith(ANFANG) and name.endswith(ENDE)):
            continue
        kern = name[len(ANFANG):-len(ENDE)]
        # ``isascii``: ``isdigit`` nimmt auch hochgestellte Ziffern, an denen ``int`` scheitert.
        if not (kern.isascii() and kern.isdigit()) or int(kern) == os.getpid():
            continue
        pfad = os.path.join(ordner, name)
        start: "float | None" = None
        seit: "float | None" = None
        takte = ""
        try:
            with open(pfad, "r", encoding="utf-8") as fh:
                daten = json.load(fh)
            start = float(daten["start"])
            takte = str(daten.get("takte") or "")
            seit = float(daten["seit"]) if daten.get("seit") is not None else None
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            pass                                        # unlesbar: es entscheidet, ob der Prozess lebt
        try:
            jetzt = _startzeit(int(kern))
        except RuntimeError:
            if start is not None:
                starts.append(start if seit is None else min(start, seit))
            continue
        if jetzt is not None and start is not None:
            heute = _starttakte(int(kern)) if takte else ""
            if (heute != takte) if heute else (abs(jetzt - start) > _GLEICHER_PROZESS_S):
                jetzt = None                            # die PID gehoert inzwischen einem anderen Prozess
        if jetzt is None:
            try:
                os.remove(pfad)
            except OSError:
                pass
            continue
        # Der fruehere Wert zaehlt: Nach einem Uhrsprung nach hinten entstehen Ordner "vor" der eingetragenen Startzeit.
        starts.append(min(wert for wert in (jetzt, start, seit) if wert is not None))
    return starts


def entstanden(pfad: str) -> float:
    """Wann ``pfad`` entstand: die Erstellzeit, wo das Dateisystem sie fuehrt - sonst die letzte Aenderung am Eintrag.

    Unter Windows ist ``st_ctime`` die Erstellzeit (``st_birthtime`` seit Python 3.12), unter Linux die letzte Aenderung am
    Verzeichniseintrag - sie liegt nie vor der Erstellung, der Vergleich bleibt also auf der sicheren Seite.
    """
    st = os.stat(pfad)
    return float(getattr(st, "st_birthtime", 0.0) or st.st_ctime)


def kann_fremdem_gehoeren(pfad: str, starts: "list[float]") -> bool:
    """Kann ``pfad`` einem der anderen laufenden Fenster (``starts`` aus :func:`fremde_starts`) gehoeren?

    Ja, wenn er erst entstand, nachdem das aelteste von ihnen gestartet war. Laesst sich das nicht feststellen: ja.
    """
    if not starts:
        return False
    try:
        return entstanden(pfad) >= min(starts) - TOLERANZ_S
    except OSError:
        return True
