# -*- coding: utf-8 -*-
"""Authenticode-Signatur einer Windows-Datei pruefen - vor dem Start eines Installers mit Adminrechten.

Gesamtpruefung 28.11.2026 (Sicherheit): Die Installer von FileZilla, OSFMount und Dokan wurden geladen und sofort mit
Administratorrechten gestartet, ohne Pruefung, von wem sie stammen. Gefragt wird Windows selbst
(``Get-AuthenticodeSignature``): gueltige Signatur mit vertrauenswuerdiger Kette, und wer unterschrieben hat.

PowerShell kommt ueber den festen Pfad unter ``%SystemRoot%\\System32`` (nicht ueber ``PATH``), der Dateipfad ueber eine
Umgebungsvariable (nicht in den Befehlstext eingesetzt - keine Maskierungsfragen).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

#: Ergebnis, wenn Windows keine Auskunft gab (keine PowerShell, Zeitgrenze, kein Windows).
UNBEKANNT = "Unbekannt"
#: Die Antwort von ``Get-AuthenticodeSignature`` fuer eine gueltige Signatur.
GUELTIG = "Valid"

_ZEIT_S = 60.0
_VARIABLE = "PS5CONV_SIGNATUR_PFAD"
_SKRIPT = ("$s = Get-AuthenticodeSignature -LiteralPath $env:%s; "
           "$s.Status.ToString(); if ($s.SignerCertificate) { $s.SignerCertificate.Subject }" % _VARIABLE)


def windows_ordner() -> str:
    """Der Windows-Ordner, von Windows selbst erfragt (``GetSystemWindowsDirectoryW``) - nicht aus ``%SystemRoot%``: Eine
    Umgebungsvariable kann der Anwender ueberschreiben, auch fuer einen erhoehten Prozess (Runde 2, 28.11.2026). "" ohne Windows."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes  # noqa: PLC0415

        puffer = ctypes.create_unicode_buffer(520)
        laenge = ctypes.windll.kernel32.GetSystemWindowsDirectoryW(puffer, 520)
        if 0 < laenge < 520 and os.path.isdir(puffer.value):
            return puffer.value
    except (OSError, AttributeError, ValueError):
        pass
    return r"C:\Windows" if os.path.isdir(r"C:\Windows") else ""


def powershell() -> str:
    """Der feste Pfad der Windows PowerShell ("" ohne Windows oder wenn sie fehlt)."""
    wurzel = windows_ordner()
    if not wurzel:
        return ""
    pfad = os.path.join(wurzel, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return pfad if os.path.isfile(pfad) else ""


def systembefehl(name: str) -> str:
    """Der feste Pfad eines Windows-Befehls: ``taskkill`` -> ``C:\\Windows\\System32\\taskkill.exe``. Ohne Windows der blosse Name.

    Windows sucht einen blossen Namen zuerst neben der eigenen EXE und im Arbeitsordner. Eine ``taskkill.exe`` im Download-Ordner
    waere so mit den Adminrechten des Programms gelaufen (Gesamtpruefung 28.12.2026, am Quelltext nachgestellt).
    """
    wurzel = windows_ordner()
    if not wurzel:
        return name
    datei = name if name.lower().endswith(".exe") else name + ".exe"
    return os.path.join(wurzel, datei) if datei.lower() == "explorer.exe" else os.path.join(wurzel, "System32", datei)


def im_suchpfad(name: str) -> str:
    """Wie ``shutil.which``, aber unter Windows nie aus dem Arbeitsordner und nie von neben der EXE ("" ohne Treffer).

    ``which`` sieht unter Windows zuerst im Arbeitsordner nach. Das ist beim Doppelklick der Ordner der EXE, meist "Downloads", und das
    Gefundene liefe mit den Adminrechten des Programms (Gesamtpruefung 28.12.2026).
    """
    gefunden = shutil.which(name) or ""
    if sys.platform != "win32" or not gefunden:
        return gefunden
    tabu = {os.path.normcase(os.path.abspath(os.getcwd()))}
    if getattr(sys, "frozen", False):
        tabu.add(os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))))
    if os.path.normcase(os.path.dirname(os.path.abspath(gefunden))) not in tabu:
        return gefunden
    for ort in os.environ.get("PATH", "").split(os.pathsep):
        if os.path.isabs(ort) and os.path.normcase(os.path.abspath(ort)) not in tabu:
            # Mit ".exe" fuer Python 3.11: Bei einem vollen Pfad haengt ``which`` die Endung erst ab 3.12 selbst an.
            gefunden = shutil.which(os.path.join(ort, name)) or shutil.which(os.path.join(ort, name + ".exe")) or ""
            if gefunden:
                return gefunden
    return ""


def pruefen(pfad: str) -> "tuple[str, str]":
    """``(Status, Unterzeichner)`` der Datei - ``Status`` wie ``Get-AuthenticodeSignature`` ihn nennt (``Valid``,
    ``NotSigned``, ``HashMismatch``, ``NotTrusted`` ...), sonst :data:`UNBEKANNT`."""
    programm = powershell()
    if not programm or not os.path.isfile(pfad):
        return UNBEKANNT, ""
    umgebung = dict(os.environ)
    umgebung[_VARIABLE] = os.path.abspath(pfad)
    extra: dict = {}
    if sys.platform == "win32":
        extra["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        lauf = subprocess.run([programm, "-NoProfile", "-NonInteractive", "-Command", _SKRIPT], env=umgebung,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=_ZEIT_S,
                              **extra)
    except (OSError, subprocess.SubprocessError):
        return UNBEKANNT, ""
    zeilen = [z.strip() for z in (lauf.stdout or "").splitlines() if z.strip()]
    if lauf.returncode != 0 or not zeilen:
        return UNBEKANNT, ""
    return zeilen[0], (zeilen[1] if len(zeilen) > 1 else "")
