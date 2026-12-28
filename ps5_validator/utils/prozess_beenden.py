# -*- coding: utf-8 -*-
"""Einen Prozess samt allen Nachkommen beenden (seit v1.9.71).

Warum nicht ``Popen.terminate()``: Das Programm startet seine Werkzeuge zum Teil als Selbstaufruf
(``PS5_Dump_Image_Converter.exe --ps4ffpsc``, darin ``--ps4-mkpfs`` und dessen Arbeiter). Eine PyInstaller-Onefile-EXE
besteht aber aus **zwei** Prozessen - dem Starter, den ``Popen`` kennt, und dem eigentlichen Programm darunter. Wer nur den
Starter beendet, laesst das Programm weiterlaufen; es haelt auch die Ausgabeleitung offen, und das lesende Fenster
wartet dann, bis der ganze Lauf von selbst zu Ende ist. Gemessen am 09.10.2026 mit einer gebauten Onefile-Probe:
nach ``terminate()`` lebten drei von vier Prozessen weiter (unter der ``.venv`` nicht, deren Starter nimmt seinen
Kindprozess in einen Job mit - deshalb fiel es in der Entwicklung nie auf).

:func:`baum_beenden` merkt sich erst alle Nachkommen und beendet dann von oben nach unten, damit niemand Arbeiter
nachstartet; danach sucht es noch einmal nach Prozessen, die in der Zwischenzeit entstanden sind.
"""
from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import time

from .authenticode import systembefehl

logger = logging.getLogger("PS5Converter.prozess_beenden")

#: Wie oft nach neu entstandenen Nachkommen gesucht wird, nachdem die erste Runde beendet wurde.
_NACHSUCHEN = 4


def _psutil():
    try:
        import psutil
    except ImportError:         # pragma: no cover - psutil gehoert zu den Abhaengigkeiten, ist aber optional
        return None
    return psutil


def _einfach_beenden(prozess) -> None:
    """Fuer Objekte ohne brauchbare Kennung (Tests, Attrappen): wenigstens ``terminate()``."""
    try:
        prozess.terminate()
    except Exception as exc:  # noqa: BLE001 - ein Prozess, der schon weg ist, ist kein Fehler
        logger.debug("terminate() fehlgeschlagen: %s", exc)


def _elternliste(psutil) -> "dict | None":
    """``{Kennung: Kennung des Elternprozesses}`` fuer alle Prozesse aus EINER Abfrage des Systems - oder ``None``.

    Unter Windows nennt psutil den Elternprozess eines einzelnen Prozesses nur, indem es die ganze Prozessliste neu abfragt
    (``Process.ppid`` -> ``ppid_map``). ``process_iter([..., "ppid", ...])`` tat das fuer jeden Prozess einmal: gemessen am
    23.12.2026 8 ms je Prozess, also 2,2 s bei 275 Prozessen und 9 bis 12 s bei rund 500 Prozessen unter Last - so lange blieb
    das erste "Abbrechen" eines Programmlaufs stehen, auch wenn gar nichts nachzusuchen war. Die Liste selbst ist in 8 ms da.

    ``_ppid_map`` ist die Funktion, mit der psutil selbst ``Process.children`` beschleunigt (seit psutil 2.x, auf jedem
    System vorhanden). Fehlt sie einer kuenftigen Fassung oder scheitert sie, gilt der alte Weg (``None``).
    """
    holen = getattr(psutil, "_ppid_map", None)
    if not callable(holen):
        return None
    try:
        return dict(holen())
    except Exception as exc:  # noqa: BLE001 - dann der alte Weg
        logger.debug("Elternliste nicht lesbar: %s", exc)
        return None


def _kinder_bekannter(psutil, bekannt: dict):
    """Liefert ``(Prozess, Elternprozess)`` fuer jeden laufenden Prozess, dessen Elternkennung in ``bekannt`` steht.

    Ob der Prozess wirklich ein Kind ist (und nicht nur die Kennung eines beendeten Prozesses geerbt hat), entscheidet der
    Aufrufer an den Startzeiten. Prozesse aus ``bekannt`` selbst kommen nicht noch einmal.
    """
    karte = _elternliste(psutil)
    if karte is None:
        for q in psutil.process_iter(["pid", "ppid", "create_time"]):
            eltern = bekannt.get(q.info.get("ppid"))
            if eltern is not None and q.pid not in bekannt:
                yield q, eltern
        return
    for kennung, elternkennung in karte.items():
        eltern = bekannt.get(elternkennung)
        if eltern is None or kennung in bekannt:
            continue
        try:
            yield psutil.Process(kennung), eltern
        except psutil.Error:           # zwischen Liste und Nachsehen beendet (oder nicht zugaenglich)
            continue


def _mit_psutil(psutil, prozess, pid: int, frist: float) -> bool:
    bekannt: dict = {}                 # pid -> Process (die Kennung enthaelt die Startzeit, PID-Wiederverwendung faellt auf)
    reihenfolge: list = []

    def aufnehmen(p) -> bool:
        if p.pid in bekannt or p.pid == os.getpid():
            return False
        bekannt[p.pid] = p
        reihenfolge.append(p)
        return True

    try:
        wurzel = psutil.Process(pid)
    except psutil.NoSuchProcess:
        wurzel = None
    if wurzel is not None:
        aufnehmen(wurzel)
        try:
            for kind in wurzel.children(recursive=True):
                aufnehmen(kind)
        except psutil.NoSuchProcess:
            pass

    def beenden(runde: list) -> None:
        for p in runde:                # von oben nach unten: Wer Arbeiter nachstartet, ist dann schon tot
            try:
                p.kill()
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied as exc:
                logger.warning("Prozess %s nicht beendbar: %s", p.pid, exc)

    beenden(list(reihenfolge))
    # Den eigenen Prozess zuerst ueber ``Popen`` abholen: ``psutil.wait_procs`` unten holt unter Linux/macOS sonst den Endstatus
    # ab, ``Popen`` findet das Kind nicht mehr und meldet 0 - ein abgebrochener Lauf galt als gelungen.
    _abholen(prozess, frist=0.5)
    ende = time.monotonic() + max(0.5, float(frist))
    for _ in range(_NACHSUCHEN):
        psutil.wait_procs(list(reihenfolge), timeout=min(1.0, max(0.05, ende - time.monotonic())))
        neu: list = []
        try:
            for q, eltern in _kinder_bekannter(psutil, bekannt):
                try:
                    jung_genug = q.create_time() >= eltern.create_time() - 0.01
                except psutil.Error:
                    jung_genug = False
                if jung_genug and aufnehmen(q):
                    neu.append(q)
        except psutil.Error as exc:
            logger.debug("Prozessliste nicht lesbar: %s", exc)
        if not neu:
            break
        beenden(neu)
    uebrig = [p for p in reihenfolge if _lebt(psutil, p)]
    if uebrig and time.monotonic() < ende:
        _gesamt, uebrig = psutil.wait_procs(uebrig, timeout=max(0.05, ende - time.monotonic()))
        uebrig = [p for p in uebrig if _lebt(psutil, p)]
    if uebrig:
        logger.warning("Nach dem Beenden leben noch %d Prozesse: %s", len(uebrig), [p.pid for p in uebrig])
    else:
        logger.info("Prozessbaum beendet (%d Prozesse)", len(reihenfolge))
    _abholen(prozess, frist=0.5)
    return not uebrig


def _lebt(psutil, p) -> bool:
    try:
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except psutil.Error:
        return False


def _abholen(prozess, frist: float) -> None:
    """Holt den Rueckgabewert des eigenen Kindes ab (sonst bleibt unter Linux/macOS ein Zombie stehen)."""
    try:
        prozess.wait(timeout=frist)
    except Exception as exc:  # noqa: BLE001
        logger.debug("wait() nach dem Beenden: %s", exc)


def _ohne_psutil(prozess, pid: int, frist: float) -> bool:
    try:
        if sys.platform == "win32":
            subprocess.run([systembefehl("taskkill"), "/F", "/T", "/PID", str(pid)], capture_output=True, check=False,
                           timeout=max(1.0, frist), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            try:
                if os.getpgid(pid) == pid:      # eigene Prozessgruppe: ganze Gruppe
                    os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass
            prozess.kill()
    except Exception as exc:  # noqa: BLE001
        logger.debug("Beenden ohne psutil: %s", exc)
        _einfach_beenden(prozess)
    try:
        prozess.wait(timeout=max(0.5, frist))
    except Exception:  # noqa: BLE001
        return False
    return True


def baum_beenden(prozess, *, frist: float = 10.0) -> bool:
    """Beendet ``prozess`` und alle seine Nachkommen (Kinder, Enkel, ...).

    Args:
        prozess: Ein ``subprocess.Popen``. Ein Objekt ohne ``pid`` bekommt nur ``terminate()``.
        frist: So lange wird hoechstens darauf gewartet, dass alle weg sind (Sekunden).

    Returns:
        ``True``, wenn danach keiner der Prozesse mehr lebt.
    """
    pid = getattr(prozess, "pid", None)
    if not isinstance(pid, int) or pid <= 0:
        _einfach_beenden(prozess)
        return True
    abfrage = getattr(prozess, "poll", None)
    if callable(abfrage):
        try:
            if abfrage() is not None:
                # Schon beendet und abgeholt: Die Kennung kann inzwischen einem fremden Prozess gehoeren (eine Ablage
                # haelt den Prozess der vorigen Stufe, bis die naechste einen neuen anmeldet).
                return True
        except Exception as exc:  # noqa: BLE001
            logger.debug("poll() fehlgeschlagen: %s", exc)
    psutil = _psutil()
    if psutil is not None:
        try:
            return _mit_psutil(psutil, prozess, pid, frist)
        except Exception:  # noqa: BLE001 - dann mit den Bordmitteln des Systems
            logger.exception("Prozessbaum nicht mit psutil beendet")
    return _ohne_psutil(prozess, pid, frist)
