# -*- coding: utf-8 -*-
"""Eine Sperre zwischen mehreren Programmfenstern fuer die gemeinsamen Dateien im Einstellungsordner.

``paths.json``, ``runtime_checkpoint.json`` und das OSFMount-Register werden gelesen, geaendert und ganz zurueckgeschrieben. Die
Schloesser im Programm (``threading``) gelten nur im eigenen Prozess: Speicherten zwei Fenster im selben Augenblick, schrieb das
zweite den Stand von vor der Aenderung des ersten zurueck - dessen Einstellung war weg (Gesamtpruefung 30.12.2026).

Gesperrt wird eine Datei daneben (``<Datei>.sperre``), nicht die Datei selbst: Die wird beim Schreiben ersetzt. Das Betriebssystem
hebt die Sperre auf, wenn der Prozess endet - auch nach einem Absturz bleibt nichts haengen. Die leere Sperrdatei bleibt liegen.

Eine Sperre, die nicht zu bekommen ist, haelt das Speichern nie auf: Nach hoechstens :data:`FRIST_S` geht es ohne sie weiter wie
frueher, und in der folgenden Minute wird gar nicht erst gewartet (der Fortschrittstakt schreibt aus dem Hauptfaden).
"""
from __future__ import annotations

import contextlib
import errno
import logging
import os
import threading
import time
from typing import Callable, Iterator

try:
    import msvcrt
except ImportError:                                   # Linux, macOS
    msvcrt = None                                     # type: ignore[assignment]
try:
    import fcntl
except ImportError:                                   # Windows
    fcntl = None                                      # type: ignore[assignment]

logger = logging.getLogger("PS5Converter.utils.dateisperre")

ENDUNG = ".sperre"
#: So lange wird auf ein anderes Fenster gewartet; ein Schreibvorgang dauert Millisekunden.
FRIST_S = 1.0
#: So lange wird nach einem vergeblichen Warten nicht noch einmal gewartet.
RUHE_S = 60.0
_TAKT_S = 0.01
#: "Haelt gerade ein anderer" - alles andere (Netzordner ohne Sperren, kein Schreibrecht) wird nicht wiederholt.
_BELEGT = frozenset({errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK, errno.EDEADLK, getattr(errno, "EDEADLOCK", errno.EDEADLK)})


class _Eintrag:
    def __init__(self) -> None:
        self.schloss = threading.RLock()
        self.tiefe = 0
        self.gehalten = False
        self.ruhe_bis = 0.0


_eintraege: "dict[str, _Eintrag]" = {}
_eintraege_schloss = threading.Lock()


def _nehmen(fd: int) -> None:
    """Nimmt die Sperre oder wirft sofort ``OSError``."""
    if msvcrt is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    elif fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    else:
        raise OSError(errno.ENOSYS, "keine Dateisperre auf diesem System")


def _geben(fd: int) -> None:
    if msvcrt is not None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    elif fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextlib.contextmanager
def gesperrt(pfad: str, frist: float = FRIST_S, warten: Callable[[float], object] = time.sleep) -> Iterator[bool]:
    """Haelt ``pfad`` fuer ein Lesen-Aendern-Schreiben gegen andere Programmfenster fest.

    Liefert ``True``, wenn die Sperre gehalten wird, sonst ``False`` - der Block laeuft in beiden Faellen. Im selben Faden darf der
    Aufruf verschachtelt sein; ein zweiter Faden dieses Prozesses wartet, bis der erste fertig ist.
    """
    pfad = os.path.abspath(pfad)
    with _eintraege_schloss:
        eintrag = _eintraege.setdefault(os.path.normcase(pfad), _Eintrag())
    with eintrag.schloss:
        if eintrag.tiefe:
            eintrag.tiefe += 1
            try:
                yield eintrag.gehalten
            finally:
                eintrag.tiefe -= 1
            return
        fd = -1
        try:
            fd = os.open(pfad + ENDUNG, os.O_RDWR | os.O_CREAT, 0o600)
            ende = time.monotonic() + (0.0 if time.monotonic() < eintrag.ruhe_bis else max(0.0, frist))
            while True:
                try:
                    _nehmen(fd)
                    eintrag.gehalten, eintrag.ruhe_bis = True, 0.0
                    break
                except OSError as exc:
                    if exc.errno in _BELEGT and time.monotonic() < ende:
                        warten(_TAKT_S)
                        continue
                    if time.monotonic() >= eintrag.ruhe_bis:
                        eintrag.ruhe_bis = time.monotonic() + RUHE_S
                        logger.warning("Sperre fuer %s nicht zu bekommen (%s) - es wird ohne sie gespeichert", pfad, exc)
                    break
        except OSError as exc:
            logger.debug("Sperrdatei fuer %s nicht zu oeffnen: %s", pfad, exc)
        eintrag.tiefe = 1
        try:
            yield eintrag.gehalten
        finally:
            eintrag.tiefe = 0
            if fd >= 0:
                try:
                    if eintrag.gehalten:
                        _geben(fd)
                except OSError as exc:
                    logger.debug("Sperre fuer %s nicht freigegeben: %s", pfad, exc)
                finally:
                    os.close(fd)
            eintrag.gehalten = False
