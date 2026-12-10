# -*- coding: utf-8 -*-
"""SDK-Hilfswerkzeuge aus dem PlayStation-SDK (derzeit Windows-only).

Das SDK liegt unter ``libs/sdk/`` naeben der EXE.  Jede Funktion prueft,
ob das Werkzeug vorhanden ist, und wirft ``Fehler``, wenn es fehlt oder
der Lauf scheitert.
"""
from __future__ import annotations

import os
import subprocess
import sys
from typing import Callable

_Zeile = Callable[[str], None]

#: Ordner mit den SDK-Werkzeugen (relativ zur Projektwurzel oder neben der EXE).
SDK_ORDNER = os.path.join("libs", "sdk")

DDS2PNG_NAME = "prospero-dds2png.exe" if sys.platform == "win32" else "prospero-dds2png"


#: Die Fehlersaetze: Kennung -> deutscher Satz fuer ``str(exc)`` (Protokoll). Die Oberflaeche bildet den Satz ueber
#: ``konsole_ftp.fehler_text`` aus ``ftp.fehler.<kennung>`` (gp5 R4S-4, 08.12.2026).
SAETZE = {
    "sdk_fehlt": "prospero-dds2png nicht gefunden",
    "sdk_quelle_fehlt": "Quelldatei nicht gefunden: {pfad}",
    "sdk_nicht_ausfuehrbar": "prospero-dds2png nicht ausfuehrbar: {grund}",
    "sdk_zeit": "Zeitueberschreitung bei der Konvertierung",
    "sdk_rueckgabe": "Rueckgabe {code}: {ausgabe}",
}


class Fehler(Exception):
    """Ein SDK-Werkzeug ist gescheitert: ``art`` (Kennung aus :data:`SAETZE`) und ``werte``."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, art: str, **werte: object) -> None:
        super().__init__(SAETZE[art].format(**werte))
        self.art = art
        self.werte = dict(werte)


def dds2png_suchen(wurzeln: list[str] | None = None) -> str:
    """Pfad zu ``prospero-dds2png`` (``.exe`` unter Windows), sonst ``""``."""
    for wurzel in (wurzeln or []):
        kandidat = os.path.join(wurzel, SDK_ORDNER, DDS2PNG_NAME)
        if os.path.isfile(kandidat):
            return kandidat
    return ""


def dds_zu_png(werkzeug: str, quelle: str, ziel: str, *,
               preserve_alpha: bool = False, zeile: _Zeile | None = None) -> None:
    """Konvertiert eine DDS-Datei nach PNG mit ``prospero-dds2png``.

    Args:
        werkzeug: Pfad zur EXE.
        quelle: Eingabedatei (.dds).
        ziel: Ausgabedatei (.png).
        preserve_alpha: ``--preserve-alpha`` weiterreichen.
        zeile: Fortschritts-/Protokollrueckruf.

    Raises:
        Fehler: Werkzeug fehlt, Quelldatei fehlt oder Lauf gescheitert.
    """
    if not werkzeug or not os.path.isfile(werkzeug):
        raise Fehler("sdk_fehlt")
    if not os.path.isfile(quelle):
        raise Fehler("sdk_quelle_fehlt", pfad=quelle)

    argumente = [werkzeug, "decode-dds", quelle, ziel]
    if preserve_alpha:
        argumente.append("--preserve-alpha")

    if zeile:
        zeile("DDS → PNG: %s" % os.path.basename(quelle))

    try:
        proc = subprocess.run(argumente, capture_output=True, timeout=60)
    except OSError as exc:
        # gp5 V4S-2: auch "keine gueltige Anwendung" oder "Zugriff verweigert" - bis dahin flog das ungefangen aus dem Knopf.
        raise Fehler("sdk_nicht_ausfuehrbar", grund=exc) from exc
    except subprocess.TimeoutExpired as exc:
        raise Fehler("sdk_zeit") from exc

    ausgabe = (proc.stdout + proc.stderr).decode("utf-8", errors="replace").strip()
    if ausgabe and zeile:
        zeile(ausgabe)
    if proc.returncode != 0:
        raise Fehler("sdk_rueckgabe", code=proc.returncode, ausgabe=ausgabe or "-")
