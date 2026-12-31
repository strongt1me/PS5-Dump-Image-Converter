# -*- coding: utf-8 -*-
"""Was Designwechsel und Diagnosebericht kuerzer macht (30.12.2026) - und dabei nichts Falsches zeigen darf.

* T1  Ein Haken misst seine Groesse nur neu, wenn sich etwas aendert, das sie bestimmt
* T2  Ein Designwechsel liest die Hintergrundbilder nicht neu: Sie haengen nicht vom Design ab
* T3  Der Detailverlust eines Hintergrundbilds wird je Bild und Faktor einmal gemessen
* T4  Der Treiberspeicher wird fuer den Bericht vorab gelesen - die Antwort gilt nur einmal und nur kurz
"""
from __future__ import annotations

import inspect
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp10_tempo")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import anzeige_diagnose, osfmount_treiber as ot   # noqa: E402

try:
    import tkinter as tk
    from PIL import Image
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:  # noqa: BLE001
    TK_DA = False

GUI = APP.PS5ConverterGUI


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class HakenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.top = tk.Toplevel(_WURZEL)
        self.top.withdraw()
        self.addCleanup(self.top.destroy)
        self.haken = APP.RunderHaken(self.top, text="AMPR EMU", variable=tk.BooleanVar(master=self.top), padx=2, bd=0,
                                     selectcolor="#101010", activebackground="#202020")

    def _breite(self) -> int:
        return int(self.haken["width"])

    def test_farben_messen_nicht_neu(self) -> None:
        with mock.patch.object(self.haken, "_groesse_setzen") as messen:
            self.haken.configure(bg="#303030", fg="#ffffff", selectcolor="#404040", activebackground="#505050")
            self.haken.configure(padx=2)          # derselbe Wert
        messen.assert_not_called()
        self.assertEqual("#404040", self.haken._zwilling_optionen["selectcolor"], "Gemerkt wird die Farbe trotzdem.")

    def test_polsterung_text_und_schrift_messen_neu(self) -> None:
        vorher = self._breite()
        self.haken.configure(padx=20)
        mit_rand = self._breite()
        self.assertGreater(mit_rand, vorher)
        self.haken.configure(text="AMPR EMU und noch viel mehr")
        mit_text = self._breite()
        self.assertGreater(mit_text, mit_rand)
        self.haken.configure(font=(APP.UI_SCHRIFT, APP.pt(18)))
        self.assertGreater(self._breite(), mit_text)

    def test_jede_massoption_ist_eine_option_des_zwillings(self) -> None:
        self.assertLessEqual(set(APP.RunderHaken._MASS_OPTIONEN), set(APP.RunderHaken._NUR_CHECKBUTTON))


class HintergrundbildTests(unittest.TestCase):
    def test_der_designwechsel_liest_die_bilder_nicht_neu(self) -> None:
        rumpf = inspect.getsource(GUI._apply_theme)
        self.assertNotIn("_load_bg_image_cache()", rumpf)
        self.assertNotIn("_load_sidebar_bg_image_cache()", rumpf)

    def test_die_bilder_haengen_nicht_vom_design_ab(self) -> None:
        """Der Grund, aus dem das Neulesen wegfallen darf. Mischt jemand wieder eine Designfarbe ein, muss es zurueck."""
        for laden in (GUI._load_bg_image_cache, GUI._load_sidebar_bg_image_cache):
            with self.subTest(laden=laden.__name__):
                self.assertNotIn("_COLORS", inspect.getsource(laden))

    @unittest.skipUnless(TK_DA, "Pillow fehlt")
    def test_der_detailverlust_wird_je_bild_einmal_gemessen(self) -> None:
        g = GUI.__new__(GUI)
        flaeche = mock.Mock(winfo_width=lambda: 400, winfo_height=lambda: 200)
        g.content_area = g.sidebar = flaeche
        g.content_bg_photo = g.sidebar_bg_photo = None
        g._bg_image_cache = g._sidebar_bg_image_cache = Image.new("RGB", (100, 50))
        with mock.patch.object(anzeige_diagnose, "messe_hochrechnungsverlust", side_effect=(1.5, 2.5)) as messen:
            for _ in range(3):
                self.assertEqual([1.5, 1.5], [b.verlust for b in g._diagnose_bilder_sammeln()])
            messen.assert_called_once()
            g._bg_image_cache = g._sidebar_bg_image_cache = Image.new("RGB", (100, 50), "red")     # neues Bild, neue Messung
            self.assertEqual([2.5, 2.5], [b.verlust for b in g._diagnose_bilder_sammeln()])


class TreiberspeicherTests(unittest.TestCase):
    def setUp(self) -> None:
        ot._vorab.clear()
        self.addCleanup(ot._vorab.clear)

    def test_die_vorgezogene_antwort_gilt_genau_einmal(self) -> None:
        faeden = []

        def _abfragen():
            faeden.append(threading.current_thread())
            return len(faeden) == 1

        with mock.patch.object(ot, "_treiberspeicher_abfragen", _abfragen):
            ot.treiberspeicher_vorab_lesen()
            self.assertIs(ot._im_treiberspeicher_lesen(), True)
            self.assertEqual(1, len(faeden))
            self.assertIsNot(faeden[0], threading.current_thread(), "Die Abfrage lief im Hintergrund.")
            self.assertIs(ot._im_treiberspeicher_lesen(), False, "Danach wird wieder frisch gefragt.")
            self.assertEqual(2, len(faeden))

    def test_eine_alte_antwort_gilt_nicht(self) -> None:
        """Zwischen Bericht und naechster Pruefung kann der Treiber eingerichtet worden sein."""
        with mock.patch.object(ot, "_treiberspeicher_abfragen", side_effect=(False, True)):
            ot.treiberspeicher_vorab_lesen()
            ot._vorab[0][1].join(5)
            with mock.patch.object(ot, "_VORAB_GILT_S", -1.0):
                self.assertIs(ot._im_treiberspeicher_lesen(), True)

    def test_scheitert_der_faden_wird_selbst_gefragt(self) -> None:
        with mock.patch.object(threading, "excepthook"), \
                mock.patch.object(ot, "_treiberspeicher_abfragen", side_effect=(OSError("x"), None)):
            ot.treiberspeicher_vorab_lesen()
            self.assertIsNone(ot._im_treiberspeicher_lesen())


if __name__ == "__main__":
    unittest.main()
