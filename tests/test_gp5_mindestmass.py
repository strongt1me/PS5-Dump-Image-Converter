# -*- coding: utf-8 -*-
"""Mindestmass der PKG-Seite (10.12.2026): Mindestbreite und -hoehe, damit nichts rollen muss und nichts unter den Rand faellt;
auf niedrigen Bildschirmen ruecken die Abstaende zusammen (1080p: Stufe 1, 1080p bei 150 Prozent: Stufe 2)."""
from __future__ import annotations

import os
import sys
import tkinter as tk
import unittest
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import test_gp5_runde11 as r11
from ps5_validator.ui import ps4_dump_image, ps5_pkg_fenster
from test_pkg_plattform import cnt_paket, fih_paket


#: Die Bildschirmhoehen unten sind auf die Windows-Schriften abgestimmt; unter Linux (96 dpi, schmaler) greifen die Stufen erst
#: darunter - dort am 10.12.2026 nachgemessen: Beide Bereiche passen bei 1020, 940 und 800 px Hoehe.
nur_windows = unittest.skipUnless(sys.platform == "win32", "Pixelhoehen mit den Windows-Schriften gemessen")


def stufe(bei_125: int, bei_100: int) -> int:
    """Wie weit die Seite zusammenrueckt: Bei 100 % braucht sie weniger Hoehe (gemessen 16.12.2026)."""
    return bei_125 if float(tk._default_root.tk.call("tk", "scaling")) >= 1.5 else bei_100


class MindestmassTests(unittest.TestCase):
    setUpClass = classmethod(r11.MindesthoeheTests.setUpClass.__func__)
    setUp = r11.MindesthoeheTests.setUp                 # kleines Fenster, die PKG-Seite offen, riesiger Bildschirm
    ruhen = r11.MindesthoeheTests.ruhen
    sprache = r11.MindesthoeheTests.sprache

    def bildschirm(self, breite: int, hoehe: int) -> None:
        for name, wert in (("_arbeitsbereich_fenster", (0, 0, breite, hoehe)),
                           ("_bildschirm_fuer_fenster", (breite, hoehe + 48))):
            patch = mock.patch.object(self.app, name, return_value=wert)
            patch.start()
            self.addCleanup(patch.stop)

    def ps5(self):
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.8)
        return getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT)

    def ps4(self):
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.seite.quelle_waehlen([cnt_paket(os.path.join(self.ordner, "Spiel_CUSA00001.pkg"))])
        self.ruhen(1.8)
        return getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT)

    def formate(self, fenster, schluessel: str) -> None:
        text = next(e[2] for e in fenster._format_eintraege() if e[1] == schluessel)
        vorher = fenster.format_var.get()
        fenster.format_var.set(text)
        fenster._format_gewaehlt()
        self.addCleanup(lambda: (fenster.format_var.set(vorher), fenster._format_gewaehlt()))

    def passt(self, fenster) -> None:
        fehlt = self.seite.bereich.winfo_reqheight() - self.seite.bereich.winfo_height()
        self.assertLessEqual(fehlt, 0, "Der Bereich passt in die Hoehe")
        start = fenster.start_knopf
        self.assertLessEqual(start.winfo_rooty() + start.winfo_height(),
                             self.root.winfo_rooty() + self.root.winfo_height(), "Der Start-Knopf liegt im Fenster")

    def test_die_seite_hat_eine_mindestbreite_und_gibt_sie_zurueck(self) -> None:
        self.ps5()
        faktor = float(self.root.tk.call("tk", "scaling")) / self.seite._MASSE_BEI
        erwartet = round(self.seite._MINDESTBREITE * faktor)
        self.assertEqual(erwartet, self.root.minsize()[0])
        self.assertGreaterEqual(self.root.winfo_width(), erwartet)
        self.assertEqual(0, self.seite._eng, "auf einem grossen Bildschirm bleiben die Abstaende")
        self.app._pkg_fpkg_seite_verbergen()
        self.ruhen(0.6)
        self.assertEqual(self.basis, tuple(self.root.minsize()), "Beim Verlassen gilt die alte Mindestgroesse")

    @nur_windows
    def test_auf_1080p_passt_der_ps4_bereich_in_voller_breite(self) -> None:
        self.bildschirm(1920, 1020)
        fenster = self.ps4()
        self.assertEqual(stufe(1, 0), self.seite._eng)
        faktor = float(self.root.tk.call("tk", "scaling")) / self.seite._MASSE_BEI
        volle_breite = 1920 - self.seite.h.knopfmass(16, self.root)
        self.assertEqual(volle_breite if self.seite._eng else round(self.seite._MINDESTBREITE * faktor), self.root.minsize()[0])
        self.assertLessEqual(self.root.minsize()[1], 1020)
        self.passt(fenster)

    @nur_windows
    def test_auf_sehr_niedrigem_bildschirm_rueckt_alles_zusammen_und_wieder_zurueck(self) -> None:
        self.bildschirm(1920, 940)
        for name, oeffnen, hoch in (("ps5", self.ps5, 3), ("ps4", self.ps4, 1)):
            with self.subTest(bereich=name):
                fenster = oeffnen()
                if name == "ps5":
                    self.formate(fenster, "ffpfsc")           # mit der Zeile BAUFORM der hoechste Aufbau
                    self.ruhen(1.2)
                self.assertEqual(stufe(2, 1), self.seite._eng)
                if self.seite._eng == 2:
                    self.assertTrue(fenster._knapp)
                    self.assertEqual("", self.seite._untertitel.winfo_manager(), "der Untertitel weicht")
                    self.assertEqual(1, int(fenster.protokoll.cget("height")))
                self.passt(fenster)
                self.assertGreater(fenster.protokoll.winfo_height(), 10, "das Protokoll ist zu sehen")
        self.bildschirm(3840, 2360)
        self.seite._neu_messen()
        self.ruhen(1.5)
        self.assertEqual(0, self.seite._eng)
        self.assertEqual("grid", self.seite._untertitel.winfo_manager())
        ps5 = getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT)
        self.assertEqual((False, 3), (ps5._knapp, int(ps5.protokoll.cget("height"))))
        self.assertFalse(getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT)._knapp)

    @nur_windows
    def test_eine_neue_zeile_in_der_karte_laesst_das_fenster_wachsen(self) -> None:
        """Die Zeile BAUFORM (.ffpfsc) aendert die Seite nicht - nur die Karte; das Fenster blieb 50 px zu niedrig."""
        fenster = self.ps5()
        # Fruehere Tests koennen .ffpfsc gespeichert und das Fenster schon hoch hinterlassen haben - dann gaebe es nichts zu
        # wachsen: erst ein Format ohne die Zeile BAUFORM waehlen und das Fenster auf die Mindesthoehe zuruecksetzen.
        self.formate(fenster, "ffpkg")
        self.ruhen(1.2)
        self.root.geometry("%dx%d" % (self.root.winfo_width(), self.root.minsize()[1]))
        self.ruhen(0.8)
        vorher = self.root.winfo_height()
        self.formate(fenster, "ffpfsc")
        self.ruhen(1.5)
        self.assertGreater(self.root.winfo_height(), vorher)
        self.passt(fenster)

    def test_ausgeblendete_teile_bleiben_beim_zusammenruecken_ausgeblendet(self) -> None:
        fenster = self.ps5()
        self.addCleanup(lambda: (fenster.eng_setzen(0), fenster.rest_zeigen(True)))
        fenster.rest_zeigen(False)
        weg = [teil for teil in fenster._rest if not teil.winfo_manager()]
        self.assertTrue(weg)
        for stufe in (2, 0):
            fenster.eng_setzen(stufe)
            self.assertEqual([], [teil for teil in weg if teil.winfo_manager()], stufe)


if __name__ == "__main__":
    unittest.main()
