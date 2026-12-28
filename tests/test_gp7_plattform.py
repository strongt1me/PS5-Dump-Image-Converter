# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026: Linux/macOS (G1-G5) und Fassungsangabe im Handbuch (J1)."""
from __future__ import annotations

import re
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_plattform")
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek_raster as br     # noqa: E402
from ps5_validator.utils import i18n                        # noqa: E402
from ps5_validator.utils import konsole_dienste as kd       # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False


class RechteMaustasteTests(unittest.TestCase):

    def test_am_mac_ist_es_knopf_2(self) -> None:
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertEqual(("<Button-3>", "<Button-2>"), APP.rechtsklick_tasten())
            self.assertEqual(("<Button-3>", "<Button-2>", "<Control-Button-1>"), APP.rechtsklick_tasten(mit_strg=True))

    def test_sonst_bleibt_es_bei_knopf_3(self) -> None:
        for plattform in ("win32", "linux"):
            with mock.patch.object(sys, "platform", plattform):
                self.assertEqual(("<Button-3>",), APP.rechtsklick_tasten(mit_strg=True))

    def test_keine_stelle_bindet_knopf_3_ohne_den_mac(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertEqual([], re.findall(r'\.bind(?:_all|_class)?\([^\n]*"<Button-3>".*', quelle))


class RollenTests(unittest.TestCase):

    def test_bei_rollen_nur_wenn_sich_die_lage_aendert(self) -> None:
        lage = {"y": 0.0}
        gerufen: list = []
        ich = types.SimpleNamespace(balken=types.SimpleNamespace(set=lambda *_a: None), _posters_nachziehen=lambda: None,
                                    flaeche=types.SimpleNamespace(canvasy=lambda _y: lage["y"]), bei_rollen=lambda: gerufen.append(1))
        rollt = next(k for k in vars(br).values() if isinstance(k, type) and "_rollt" in vars(k))._rollt
        rollt(ich, "0", "0.5")                       # neu gezeichnet, nicht gerollt
        self.assertEqual([], gerufen)
        lage["y"] = 120.0
        rollt(ich, "0.1", "0.6")
        rollt(ich, "0.1", "0.6")
        self.assertEqual([1], gerufen)


@unittest.skipUnless(_TK_DA, "keine Anzeige verfuegbar")
class DiagnoseTests(unittest.TestCase):

    def test_nebenfenster_zaehlen_nicht_zum_hauptfenster(self) -> None:
        haupt = tk.Toplevel(_WURZEL)
        self.addCleanup(haupt.destroy)
        haupt.withdraw()
        tk.Label(haupt, text="im Hauptfenster").pack()
        neben = tk.Toplevel(haupt)
        neben.withdraw()
        tk.Label(neben, text="im Startbild").pack()
        haupt.update_idletasks()
        g = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        g.root = haupt
        self.assertEqual(["Label"], [f.klasse for f in g._diagnose_flaechen_sammeln()])


class TexteTests(unittest.TestCase):

    def test_dateimanager_heisst_nur_unter_windows_explorer(self) -> None:
        for sprache in ("de", "en", "es", "it", "fr"):
            text = i18n.translate(sprache, "library.im_dateimanager_button")
            self.assertNotEqual("library.im_dateimanager_button", text)
            self.assertNotRegex(text.lower(), "explor|esplora")

    def test_macos_bau_behaelt_seine_architektur(self) -> None:
        spec = (PROJEKT / "PS5ImageConverter_Pro_macos.spec").read_text(encoding="utf-8")
        self.assertEqual(1, len(re.findall(r"^\s*(?:_arch\s*=|for _arch in )", spec, re.M)))

    def test_handbuch_nennt_die_beiliegende_fassung_des_cooling_center(self) -> None:
        namen = [p.name for p in (PROJEKT / "helloworld").glob("*.elf") if "cooling" in p.name.lower()]
        self.assertEqual(1, len(namen), namen)
        fassung = kd.version_aus_dateiname(namen[0]).lstrip("v")
        self.assertRegex(fassung, r"^\d+\.\d+")
        for datei in sorted(PROJEKT.glob("BENUTZERHANDBUCH*.html")):
            with self.subTest(datei=datei.name):
                genannt = set(re.findall(r"\b%s\.\d+(?:\.\d+)?\b" % fassung.split(".")[0], "\n".join(
                    z for z in re.split(r"</p>|</li>", datei.read_text(encoding="utf-8")) if "Cooling" in z)))
                self.assertIn(fassung, genannt)
                self.assertEqual({fassung}, {g for g in genannt if g.count(".") == 2}, "Eine alte Fassung steht noch da.")


if __name__ == "__main__":
    unittest.main()
