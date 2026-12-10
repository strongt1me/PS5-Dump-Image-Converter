# -*- coding: utf-8 -*-
"""Gesamtpruefung, offene Punkte (10.12.2026): Messung bei 100, 125, 150 und 175 Prozent Windows-Skalierung."""
from __future__ import annotations

import os
import tempfile
import time
import tkinter as tk
import tkinter.font as tkfont
import types
import unittest
from tkinter import ttk
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.ui import pkg_datei_browser


def alle(wurzel: tk.Misc):
    for kind in wurzel.winfo_children():
        yield kind
        yield from alle(kind)


class KleineFensterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        cls._patches = [mock.patch.object(cls.app, "_metadaten_online_erlaubt", return_value=False),
                        mock.patch.object(cls.app, "_online_nachschlag_erlaubt", return_value=False)]
        for p in cls._patches:
            p.start()

    @classmethod
    def tearDownClass(cls) -> None:
        for p in cls._patches:
            p.stop()

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def ganz_zu_sehen(self, fenster: tk.Toplevel, widget: tk.Misc, name: str) -> None:
        self.assertTrue(widget.winfo_ismapped(), name + " fehlt")
        self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight() - 2, name + " ist gestaucht")
        unten = widget.winfo_rooty() + widget.winfo_height()
        self.assertLessEqual(unten, fenster.winfo_rooty() + fenster.winfo_height() + 2, name + " ragt unten hinaus")

    def test_die_knoepfe_der_paketdateien_bleiben_im_kleinen_fenster(self) -> None:
        g = types.SimpleNamespace(c=self.app._COLORS, F=APP.UI_SCHRIFT, pt=APP.pt, t=self.app._t,
                                  _arbeitsordner=tempfile.gettempdir)
        eltern = tk.Toplevel(self.root)
        self.addCleanup(eltern.destroy)
        with mock.patch.object(pkg_datei_browser.threading, "Thread"):
            browser = pkg_datei_browser.PkgDateiBrowser(eltern, g, "werkzeug", "C:/x/Spiel.pkg")
        self.addCleanup(browser.win.destroy)
        win = browser.win
        win.minsize(1, 1)
        win.geometry("680x240")            # kleiner als der Inhalt: so wirkt 680 x 460 bei hoher Skalierung
        self.ruhen(0.6)
        self.ganz_zu_sehen(win, browser._btn_auswahl, "Auswahl entpacken")
        self.ganz_zu_sehen(win, browser._btn_alle, "Alles entpacken")
        self.assertGreater(browser._btn_auswahl.winfo_rooty(), browser._tree.winfo_rooty(), "Knoepfe unter der Liste")

    def test_abbrechen_bleibt_bei_langer_erklaerung_im_kleinen_dialog(self) -> None:
        eltern = tk.Toplevel(self.root)
        self.addCleanup(eltern.destroy)
        geprueft = []

        def statt_warten(fenster=None) -> None:
            fenster.minsize(1, 1)
            fenster.geometry("640x300")
            self.ruhen(0.8)
            knoepfe = [w for w in alle(fenster) if self.app._t("action.cancel") in _beschriftung(w)]
            self.assertTrue(knoepfe, "kein Abbrechen-Knopf gefunden")
            self.ganz_zu_sehen(fenster, knoepfe[0], "Abbrechen")
            flaeche = [w for w in alle(fenster) if w.winfo_class() == "Canvas" and w.cget("yscrollcommand")][0]
            self.assertTrue(flaeche.winfo_ismapped() and flaeche.winfo_height() > 40, "die Auswahl ist verdraengt")
            geprueft.append(True)
            fenster.destroy()

        with mock.patch.object(eltern, "wait_window", side_effect=statt_warten), \
                mock.patch.object(tk.Toplevel, "grab_set"):
            self.app._ampr_gen_dialog(eltern, "Eine Frage?", "Ein langer Satz mit vielen Worten. " * 30,
                                      [("go", "Weiter", "Macht weiter."), ("stop", "Halt", "Haelt an.")])
        self.assertTrue(geprueft)

    def test_der_paketleser_zeigt_seine_spaltenkoepfe_ganz(self) -> None:
        vorher = {w for w in alle(self.root) if isinstance(w, tk.Toplevel)}
        self.app._render_pkg_reader_window(
            {"typ": "PS5 Debug", "kopf": {}, "eintraege": [{"name": "param.json", "id": 4096, "offset": 1,
                                                           "groesse": 5, "verschluesselt": True,
                                                           "schluesselindex": 3}]},
            os.path.join(tempfile.gettempdir(), "Spiel.pkg"))
        self.ruhen(0.6)
        neu = [w for w in alle(self.root) if isinstance(w, tk.Toplevel) and w not in vorher]
        for w in neu:
            self.addCleanup(lambda w=w: w.winfo_exists() and w.destroy())
        baeume = [w for f in neu for w in alle(f) if isinstance(w, ttk.Treeview)]
        self.assertEqual(1, len(baeume))
        baum = baeume[0]
        stil = str(baum.cget("style") or "Treeview")
        schrift = tkfont.Font(root=baum, font=ttk.Style(baum).lookup(stil + ".Heading", "font") or "TkHeadingFont")
        for spalte in baum.cget("columns"):
            with self.subTest(spalte=spalte):
                # Die Mindestbreite haelt auch bei hoher Skalierung, wo die festen Startbreiten nicht reichen.
                self.assertGreaterEqual(int(baum.column(spalte, "minwidth")),
                                        schrift.measure(str(baum.heading(spalte, "text"))) + 10)

    def test_schliessen_bleibt_im_kleinsten_qr_fenster(self) -> None:
        vorher = {w for w in alle(self.root) if isinstance(w, tk.Toplevel)}
        with mock.patch.object(self.app, "_build_modern_toplevel", wraps=self.app._build_modern_toplevel) as bau:
            self.app._qr_zeigen("http://192.168.0.5:8080/index.html")
        self.ruhen(0.8)
        fenster = [w for w in alle(self.root) if isinstance(w, tk.Toplevel) and w not in vorher][0]
        self.addCleanup(lambda: fenster.winfo_exists() and fenster.destroy())
        # Schmaler als beim Oeffnen bricht der Hinweis eine Zeile mehr um und schiebt den Knopf hinaus (bei 100 %).
        self.assertEqual(bau.call_args.args[1], bau.call_args.kwargs["min_width"], "Mindestbreite unter der Startbreite")
        fenster.geometry("%dx%d" % fenster.minsize())
        self.ruhen(0.6)
        knoepfe = [w for w in alle(fenster) if self.app._t("action.close") in _beschriftung(w)]
        self.assertTrue(knoepfe, "kein Schliessen-Knopf gefunden")
        self.ganz_zu_sehen(fenster, knoepfe[0], "Schliessen")


def _beschriftung(widget: tk.Misc) -> str:
    lesen = getattr(widget, "diagnose_beschriftung", None)
    if callable(lesen):
        return str(lesen())
    try:
        return str(widget.cget("text"))
    except tk.TclError:
        return ""


if __name__ == "__main__":
    unittest.main()
