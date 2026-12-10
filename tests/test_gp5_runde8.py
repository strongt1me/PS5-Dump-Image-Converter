# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026, achte Runde: Schrift der PKG-Seiten in den hellen Designs, Kartenbild nach Hoehenwechsel."""
from __future__ import annotations

import time
import tkinter as tk
import unittest

import pytest  # noqa: F401  (Dialogsperre aus conftest)
from PIL import ImageChops, ImageTk

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.utils import bibliothek_zeichnen


class _Fenster(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")
        self.root.geometry("1600x900+-4000+0")
        self.ruhen(0.5)


class PkgSeitenSchriftTests(_Fenster):
    """R8D-6: In "Hell" stand die dunkle Schrift der PKG-Seiten auf dem dunklen Hintergrundbild (1,0 bis 1,8 : 1)."""

    def setUp(self) -> None:
        super().setUp()
        vorher = self.app._current_theme
        self.addCleanup(self.design, vorher)
        self.app._set_mode_from_sidebar("pkg_fpkg")
        self.addCleanup(self.app._set_mode_from_sidebar, "pack_folder")
        self.app._show_pkg_fpkg_seite()
        self.ruhen(1.0)
        self.seite = self.app._pkg_fpkg_seite
        self.assertIsNotNone(self.app._bg_image_cache, "ohne Hintergrundbild misst der Test nichts")

    def design(self, name: str) -> None:
        self.app._apply_theme(name)
        self.ruhen(1.2)

    def bereich(self, welcher: str):
        self.seite._gewaehlt = True
        bereich = self.seite.pkg_zeigen() if welcher == "ps4" else self.seite.fpkg_zeigen()
        bereich.rest_zeigen(True)
        self.ruhen(1.2)
        return bereich

    def beschriftungen(self) -> list:
        gefunden, stapel = [], [self.seite.rahmen]
        while stapel:
            w = stapel.pop()
            stapel.extend(w.winfo_children())
            if w.winfo_class() == "Label" and w.winfo_viewable() and str(w.cget("text")).strip() \
                    and (getattr(w, "_sb_foto", None) is not None or w in self.seite._auf_bild):
                gefunden.append(w)
        return gefunden

    def kontrast(self, label) -> float:
        """Schriftfarbe gegen den Bildausschnitt, den das Label zeigt (Mittel der Streifen)."""
        grund = bibliothek_zeichnen.streifenfarben(
            self.seite.bild_hinter(label, label.winfo_width(), label.winfo_height()))
        r, g, b = (v // 257 for v in self.root.winfo_rgb(str(label.cget("fg"))))
        werte = sorted(bibliothek_zeichnen.kontrastverhaeltnis("#%02x%02x%02x" % (r, g, b), f) for f in grund)
        return werte[len(werte) // 2]

    def schwach(self) -> list:
        labels = self.beschriftungen()
        self.assertGreater(len(labels), 5, "zu wenig Beschriftungen - der Test misst nichts")
        return [(str(w.cget("text"))[:30], str(w.cget("fg")), round(self.kontrast(w), 2))
                for w in labels if self.kontrast(w) < 2.0]

    def test_lesbar_in_allen_hellen_designs_und_zurueck(self) -> None:
        for welcher in ("ps5", "ps4"):
            for design in ("dunkel", "hell", "klar", "dunkel"):
                self.design(design)
                self.bereich(welcher)
                with self.subTest(bereich=welcher, design=design):
                    self.assertEqual([], self.schwach())

    def test_dunkles_design_behaelt_seine_farben(self) -> None:
        """Nach dem Ausflug ins helle Design stehen wieder die Rollenfarben des dunklen da, nicht das Ersatzweiss."""
        self.design("dunkel")
        self.bereich("ps5")
        vorher = {str(w): str(w.cget("fg")).lower() for w in self.beschriftungen()}
        self.design("hell")
        self.design("dunkel")
        nachher = {str(w): str(w.cget("fg")).lower() for w in self.beschriftungen()}
        gemeinsam = set(vorher) & set(nachher)
        self.assertGreater(len(gemeinsam), 5)
        self.assertEqual({k: vorher[k] for k in gemeinsam}, {k: nachher[k] for k in gemeinsam})

    def test_neue_farbe_vom_programmteil_gilt_und_bleibt_lesbar(self) -> None:
        self.design("hell")
        self.bereich("ps5")
        label = next(w for w in self.beschriftungen() if getattr(w, "_sb_foto", None) is not None
                     and getattr(w, "_caption_fg_role", "") == "fg_primary")
        self.addCleanup(label.configure, fg=self.app._COLORS["fg_primary"])
        label.configure(fg=self.app._COLORS["fg_warning"])
        self.assertEqual("fg_warning", label._caption_fg_role)
        self.assertGreaterEqual(self.kontrast(label), 2.0)
        label.configure(fg="#123456")                       # keine Rolle: bleibt, wie sie ist
        self.ruhen(0.3)
        self.assertEqual("#123456", str(label.cget("fg")))


class KartenbildHoeheTests(_Fenster):
    """R8D-7: Wurde nur die Inhaltsflaeche niedriger (zweite Knopfzeile), blieb der alte Kartenausschnitt stehen."""

    def test_kartenbild_folgt_der_inhaltshoehe(self) -> None:
        self.app._set_mode_from_sidebar("pack_folder")
        self.addCleanup(self.root.maxsize, *self.root.maxsize())
        self.root.maxsize(6000, 4000)
        self.root.geometry("1700x1400+-4000+0")
        self.ruhen(1.5)
        flaeche, karte = self.app.content_area, self.app.path_card
        breite, hoehe = flaeche.winfo_width(), flaeche.winfo_height()
        groesse = (karte.winfo_width(), karte.winfo_height())
        self.app._apply_content_bg_resize(breite, hoehe)
        # Die Flaeche wird niedriger, ohne dass sich die Karte aendert: genau das meldet nur die Inhaltsflaeche.
        self.root.geometry("1700x1280")
        self.ruhen(1.0)
        self.assertLess(flaeche.winfo_height(), hoehe)
        self.assertEqual(groesse, (karte.winfo_width(), karte.winfo_height()), "Karte hat sich mitgeaendert")
        soll = self.app._compute_card_bg_image(*groesse).convert("RGB")
        ist = ImageTk.getimage(self.app.card_bg_photo).convert("RGB")
        self.assertIsNone(ImageChops.difference(soll, ist).getbbox())


if __name__ == "__main__":
    unittest.main()
