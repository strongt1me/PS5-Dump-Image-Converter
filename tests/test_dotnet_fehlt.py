# -*- coding: utf-8 -*-
"""Fehlt die .NET-Laufzeit, sagt das Programm das - und wie man sie bekommt (Forenmeldung 02.01.2027).

Unter Ubuntu stand beim Lesen eines Pakets nur die letzte Zeile des Werkzeugs: ein Verweis auf aka.ms.
"""
from __future__ import annotations

import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import PS5ImageConverter_Pro_FINAL_revised as APP   # noqa: E402
from ps5_validator.utils import konsole_ftp, ps5_pkg_werkzeug as wz   # noqa: E402
from ps5_validator.utils.i18n import STRINGS   # noqa: E402

#: Wortgleich gemessen am 02.01.2027 unter Ubuntu 26.04 ohne .NET (Rueckgabe 131), Pfad gekuerzt.
OHNE_LAUFZEIT = """You must install .NET to run this application.
App: /tmp/x/ffpfsc-pkg-tool
Architecture: x64
App host version: 10.0.12
.NET location: Not found
Learn more:
https://aka.ms/dotnet/app-launch-failed
Download the .NET runtime:
https://aka.ms/dotnet-core-applaunch?missing_runtime=true&arch=x64&rid=linux-x64&os=ubuntu.26.04&apphost_version=10.0.12
"""
#: So meldet es sich, wenn nur eine aeltere Laufzeit da ist (Wortlaut des .NET-Starters).
ZU_ALT = "You must install or update .NET to run this application.\n"
SYSTEME = {"linux": "linux", "win32": "windows", "darwin": "mac"}


def _t(sprache: str):
    return lambda schluessel, **w: STRINGS[schluessel][sprache].format(**w)


class DotnetFehltTests(unittest.TestCase):
    def test_die_meldung_des_werkzeugs_wird_erkannt(self) -> None:
        for text in (OHNE_LAUFZEIT, ZU_ALT, OHNE_LAUFZEIT.splitlines()[-1]):
            self.assertTrue(wz._lauf_fehler(text).art.startswith("pkgwz_dotnet_"), text)

    def test_andere_fehler_bleiben_wie_sie_sind(self) -> None:
        for text in ("[error] IOException: disk full\n", "[error] System.NullReferenceException in Spiel.NET\n"):
            self.assertEqual("", wz._lauf_fehler(text).art)

    def test_jedes_system_bekommt_seinen_weg_in_jeder_sprache(self) -> None:
        for system, kurz in SYSTEME.items():
            with mock.patch.object(wz.sys, "platform", system):
                fehler = wz.dotnet_fehler()
            self.assertEqual("pkgwz_dotnet_" + kurz, fehler.art)
            self.assertIn(wz.DOTNET_ADRESSE, str(fehler))
            for sprache in ("de", "en", "es", "it", "fr"):
                satz = konsole_ftp.fehler_text(fehler, _t(sprache))
                self.assertIn(wz.DOTNET_ADRESSE, satz)
                self.assertNotIn("aka.ms", satz)
                self.assertEqual(system == "linux", "sudo apt install dotnet-runtime-10.0" in satz, (system, sprache))

    def test_lesen_eines_pakets_nennt_die_laufzeit(self) -> None:
        with mock.patch.object(wz, "laufen", return_value=(131, OHNE_LAUFZEIT)):
            for aufruf in (lambda: wz.inspect("w", "p.pkg"), lambda: wz.pruefen("w", "p.pkg")):
                with self.assertRaises(wz.Fehler) as gefangen:
                    aufruf()
                self.assertTrue(gefangen.exception.art.startswith("pkgwz_dotnet_"))

    def test_entpacken_versucht_es_ohne_laufzeit_nicht_noch_einmal(self) -> None:
        zeilen: list[str] = []
        with mock.patch.object(wz, "laufen", return_value=(131, OHNE_LAUFZEIT)) as lauf, \
                mock.patch.object(wz, "baum", return_value=[{"path": "eboot.bin", "type": "file", "size": 5}]):
            with self.assertRaises(wz.Fehler) as gefangen:
                wz.extrahieren("w", "p.pkg", os.path.join(os.sep, "gibtsnicht"), zeile=zeilen.append)
        self.assertTrue(gefangen.exception.art.startswith("pkgwz_dotnet_"))
        entpackt = [a for a in lauf.call_args_list if "extract-inner" in a.args[1]]
        self.assertEqual(1, len(entpackt))

    def test_aufgabe_mit_paketquelle_nennt_den_weg_und_den_ausweg(self) -> None:
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        log: list[str] = []
        gui._t = _t("de")
        gui._append_to_log = log.append
        gui._archiv_wurzeln = lambda: []
        with mock.patch.object(APP.ps5_pkg_werkzeug, "werkzeug_suchen", return_value="w"), \
                mock.patch.object(APP.ps5_pkg_werkzeug, "dotnet_ordner", return_value=""):
            self.assertFalse(gui._paket_ps5_ueber_ordner(types.SimpleNamespace(pfad="p.pkg"), "", "x", "ffpfsc"))
        self.assertEqual(1, len(log))
        self.assertIn(wz.DOTNET_ADRESSE, log[0])
        self.assertIn(STRINGS["pkgquelle.kein_dotnet"]["de"], log[0])


if __name__ == "__main__":
    unittest.main()
