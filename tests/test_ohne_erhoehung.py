# -*- coding: utf-8 -*-
"""``ohne_erhoehung``: ein Programm aus dem erhoehten Konverter ohne dessen Adminrechte starten (seit 28.11.2026).

Anlass: Das vom Programm gestartete FileZilla erbte die Erhoehung (Stufe "high"), und Windows liess aus dem Explorer
nichts in sein Fenster ziehen. Die eigentliche Messung - das Kind laeuft auf der Stufe der Shell, ``Popen`` auf "high" -
geht nur erhoeht und laeuft deshalb im erhoehten Volllauf; ohne Erhoehung wird belegt, dass der Weg sauber mit
``OSError`` abbricht (der Aufrufer startet dann wie bisher).
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import ohne_erhoehung as oe   # noqa: E402

#: Das Kind meldet seine eigene Integritaetsstufe als Rueckgabewert (argv: Projekt). Nicht ueber eine Datei: Einen
#: Ordner aus ``tempfile.mkdtemp`` legt Python 3.13+ unter Windows nur fuer SYSTEM, Administratoren und den Besitzer an -
#: der Besitzer ist bei einem erhoehten Prozess die Gruppe Administratoren, und das Kind auf "medium" endete im ersten
#: erhoehten Lauf (28.11.2026) mit Rueckgabe 1, ohne die Datei zu schreiben.
_KIND = ("import sys; sys.path.insert(0, sys.argv[1]); "
         "from ps5_validator.utils import ohne_erhoehung as o; "
         "sys.exit(o.integritaetsstufe())")


def _pythonw() -> str:
    kandidat = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return kandidat if os.path.isfile(kandidat) else sys.executable


def _warten(pruefen, sekunden: float = 30.0) -> bool:
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if pruefen():
            return True
        time.sleep(0.1)
    return False


class OhneWindowsTests(unittest.TestCase):
    def test_ausserhalb_von_windows_oserror(self):
        with mock.patch.object(oe.sys, "platform", "linux"):
            with self.assertRaises(OSError):
                oe.starten(["filezilla"])

    def test_leerer_befehl(self):
        if sys.platform != "win32":
            self.skipTest("nur Windows")
        with self.assertRaises(ValueError):
            oe.starten([])


@unittest.skipUnless(sys.platform == "win32", "nur Windows")
class WindowsTests(unittest.TestCase):
    def setUp(self):
        self.stufe = oe.integritaetsstufe()

    def test_eigene_stufe_ist_lesbar(self):
        self.assertGreaterEqual(self.stufe, oe.STUFE_MEDIUM)

    def test_die_shell_ist_ein_explorer_dieser_sitzung(self):
        """Auf dem Desktop des Anwenders ueber ``GetShellWindow``, auf dem versteckten Testdesktop ueber die Liste."""
        import psutil

        self.assertEqual("explorer.exe", psutil.Process(oe._shell_pid()).name().lower())

    def test_ohne_erhoehung_bricht_der_weg_mit_oserror_ab(self):
        if self.stufe >= oe.STUFE_HIGH:
            self.skipTest("laeuft erhoeht - die Messung macht test_erhoeht_laeuft_das_kind_auf_der_stufe_der_shell")
        with self.assertRaises(OSError):
            oe.starten([_pythonw(), "-c", "pass"], ohne_fenster=True)

    def test_erhoeht_laeuft_das_kind_auf_der_stufe_der_shell(self):
        if self.stufe < oe.STUFE_HIGH:
            self.skipTest("nur erhoeht messbar (Volllauf mit Adminrechten)")
        shell = oe.integritaetsstufe(oe._shell_pid())
        self.assertLess(shell, oe.STUFE_HIGH, "die Shell selbst laeuft erhoeht - dann misst dieser Test nichts")

        kind = oe.starten([_pythonw(), "-c", _KIND, str(PROJEKT)], arbeitsordner=str(PROJEKT), ohne_fenster=True)
        self.assertTrue(_warten(lambda: kind.poll() is not None), "das Kind endet nicht")
        self.assertEqual(shell, kind.returncode, "das Kind laeuft nicht auf der Stufe der Shell")

        # Gegenprobe: derselbe Start ueber Popen erbt die Erhoehung - genau das sperrte das Ziehen.
        gegen = subprocess.run([_pythonw(), "-c", _KIND, str(PROJEKT)], timeout=60)
        self.assertGreaterEqual(gegen.returncode, oe.STUFE_HIGH)


if __name__ == "__main__":
    unittest.main(verbosity=2)
