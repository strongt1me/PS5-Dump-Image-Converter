# -*- coding: utf-8 -*-
"""Gesamtpruefung 09.12.2026, elfte Runde: Mindesthoehe der PKG-Seiten und kurze italienische Stufentexte."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.ui import pkg_fpkg_seite, ps4_dump_image, ps5_pkg_fenster
from ps5_validator.utils.i18n import STRINGS
from test_pkg_plattform import cnt_paket, fih_paket


def alle(wurzel: tk.Misc) -> list:
    gefunden, stapel = [], [wurzel]
    while stapel:
        w = stapel.pop()
        stapel.extend(w.winfo_children())
        gefunden.append(w)
    return gefunden


class MindesthoeheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def sprache(self, kuerzel: str) -> None:
        self.app._current_language = kuerzel
        self.app._apply_language()
        self.ruhen(0.6)

    def setUp(self) -> None:
        self.app._ansicht_setzen("umwandeln")
        self.app._pkg_fpkg_seite_verbergen()
        alte = getattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT, None)
        if alte is not None:
            try:
                alte.rahmen.destroy()
            except tk.TclError:
                pass
            delattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT)
        vorbau = mock.patch.object(pkg_fpkg_seite.PkgFpkgSeite, "_VORBAU_NACH_MS", 600000)
        vorbau.start()
        self.addCleanup(vorbau.stop)
        self.ordner = tempfile.mkdtemp(prefix="gp5r11_")
        self.addCleanup(shutil.rmtree, self.ordner, ignore_errors=True)
        # Ein grosser Bildschirm, damit die Hoehe nie an der Grenze haengt und der Start-Knopf immer geprueft werden kann (R11C-3).
        for name, wert in (("_bildschirm_fuer_fenster", (3840, 2400)), ("_arbeitsbereich_fenster", (0, 0, 3840, 2360))):
            patch = mock.patch.object(self.app, name, return_value=wert)
            patch.start()
            self.addCleanup(patch.stop)
        # Auch die Hoechstgroesse: ``_mindesthoehe_setzen`` begrenzt mit ``root.maxsize()``, und die kommt vom echten Bildschirm.
        # Auf 1920 x 1080 griff sonst die Stufe "eng" trotz des grossen Bildschirms oben (Mindestbreite 1924 statt 1600, 11.12.2026).
        alt_max = tuple(self.root.maxsize())
        self.root.maxsize(3840, 2400)
        self.addCleanup(self.root.maxsize, *alt_max)
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")
        self.addCleanup(self.sprache, "de")
        self.sprache("de")
        self.root.geometry("1260x700+0+0")
        self.ruhen(0.5)
        self.basis = tuple(self.root.minsize())
        self.app._show_pkg_fpkg_seite()
        self.seite = getattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT)

    def _pruefen(self, bereich) -> None:
        self.ruhen(1.5)
        self.assertTrue(self.seite._gewaehlt)
        fehlt = self.seite.bereich.winfo_reqheight() - self.seite.bereich.winfo_height()
        self.assertGreater(self.root.minsize()[1], self.basis[1], "Die Mindesthoehe ist angehoben")
        self.assertLessEqual(fehlt, 0, "Der Bereich passt in die Hoehe")
        start = bereich.start_knopf
        self.assertLessEqual(start.winfo_rooty() + start.winfo_height(),
                             self.root.winfo_rooty() + self.root.winfo_height(), "Der Start-Knopf liegt im Fenster")
        self.app._pkg_fpkg_seite_verbergen()
        self.ruhen(0.6)
        self.assertEqual(self.basis, tuple(self.root.minsize()), "Beim Verlassen gilt die alte Mindestgroesse")

    def test_ps5_seite_hebt_die_mindesthoehe(self) -> None:
        """R10D-6: Zielordner und Start-Knopf lagen im kleinen Fenster unter dem Rand."""
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self._pruefen(getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT))

    def test_ps4_seite_hebt_die_mindesthoehe(self) -> None:
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.seite.quelle_waehlen([cnt_paket(os.path.join(self.ordner, "Spiel_CUSA00001.pkg"))])
        self._pruefen(getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT))

    def test_fehlermeldung_laesst_das_fenster_mitwachsen(self) -> None:
        """R11D-1: Eine zweizeilige Hinweiszeile nach der Wahl machte das Protokoll zu 2 px, das Fenster wuchs nicht mit."""
        self.root.geometry("1440x700+0+0")
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.seite.quelle_waehlen([cnt_paket(os.path.join(self.ordner, "Spiel_CUSA00001.pkg"))])
        self.ruhen(1.5)
        vorher = self.root.minsize()[1]
        self.seite._hinweis_setzen("Das ist keine gueltige Quelle. " * 12, fehler=True)
        self.ruhen(1.5)
        fehlt = self.seite.bereich.winfo_reqheight() - self.seite.bereich.winfo_height()
        self.assertLessEqual(fehlt, 0)
        self.assertGreater(self.root.minsize()[1], vorher, "Die Mindesthoehe waechst mit der Meldung")

    def test_die_obergrenze_zaehlt_den_arbeitsbereich(self) -> None:
        """R11C-2: Die Hoehe ging bis Bildschirm - 72; die Taskleiste und der Fensterrahmen blieben unberuecksichtigt."""
        rahmen = APP.knopfmass(self.app._FENSTER_RAHMEN_HOEHE, self.root)
        with mock.patch.object(self.app, "_arbeitsbereich_fenster", return_value=(0, 0, 3840, 900)):
            with mock.patch.object(self.app, "_bildschirm_fuer_fenster", return_value=(3840, 1200)):
                self.seite.fpkg_zeigen()
                self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
                self.ruhen(1.5)
        self.assertLessEqual(self.root.minsize()[1], 900 - rahmen)

    def test_zu_viel_gewachsene_hoehe_geht_zurueck(self) -> None:
        """R11D-3: Die erste Messung sah ein unfertiges Layout, das Fenster blieb 46-55 px zu hoch. Eine vom Nutzer gezogene Hoehe bleibt."""
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.5)
        hoehe = self.root.winfo_height()
        self.assertEqual(hoehe, self.seite._gesetzte_hoehe)
        bedarf = self.seite.bereich.winfo_reqheight()
        # Der Bereich meldet dauerhaft 50 px weniger Bedarf (so wie nach dem Fertiglegen des Layouts).
        with mock.patch.object(self.seite.bereich, "winfo_reqheight", return_value=bedarf - 50):
            # Unter Last sieht schon die erste Messung ein unfertiges Layout und verbraucht das einmalige Schrumpfen.
            self.seite._geschrumpft = False
            self.seite._mindesthoehe_setzen()
            self.ruhen(0.8)
            self.assertEqual(hoehe - 50, self.root.winfo_height())
            gezogen = self.root.winfo_height() + 30              # der Nutzer zieht das Fenster hoeher
            self.root.geometry("%dx%d" % (self.root.winfo_width(), gezogen))
            self.ruhen(0.8)
            self.assertEqual(gezogen, self.root.winfo_height(), "Eine gezogene Hoehe bleibt")

    def test_schrumpfen_bleibt_ueber_der_hoehe_von_vorher(self) -> None:
        """gp5 R12C-1: Fenster 1000 -> waechst auf 1132 -> nach dem Verbreitern zurueck auf 894 statt auf 1000."""
        paket = fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))
        self.seite.quelle_waehlen([paket])
        self.ruhen(1.5)
        voll = self.root.winfo_height()
        self.app._pkg_fpkg_seite_verbergen()
        self.ruhen(0.4)
        vorher = voll - 60                                   # die Hoehe, die der Nutzer hatte
        self.root.geometry("%dx%d" % (self.root.winfo_width(), vorher))
        self.ruhen(0.4)
        self.app._show_pkg_fpkg_seite()
        self.ruhen(1.5)
        self.assertEqual(voll, self.root.winfo_height(), "die Seite hebt das Fenster wieder")
        bedarf = self.seite.bereich.winfo_reqheight()
        with mock.patch.object(self.seite.bereich, "winfo_reqheight", return_value=bedarf - 150):
            self.seite._geschrumpft = False              # wie oben: unabhaengig davon, wie das Layout sich vorher legte
            self.seite._mindesthoehe_setzen()
            self.ruhen(0.8)
            self.assertEqual(vorher, self.root.winfo_height(), "zurueck auf die Hoehe von vorher, nicht darunter")

    def test_wechsel_ps4_ps5_darf_wieder_schrumpfen(self) -> None:
        """gp5 R12D-2: Die PS4-Seite verbrauchte das einmalige Schrumpfen, nach dem Wechsel auf PS5 blieb das Fenster 173 px zu hoch."""
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.seite.quelle_waehlen([cnt_paket(os.path.join(self.ordner, "Spiel_CUSA00001.pkg"))])
        self.ruhen(1.5)
        self.seite._geschrumpft, self.seite._letzter_versuch = True, (1, 2, 3)
        with mock.patch.object(self.seite, "_mindesthoehe_planen"), mock.patch.object(self.seite, "_mindesthoehe_setzen"):
            self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.assertFalse(self.seite._geschrumpft, "der neue Bereich darf wieder einmal schrumpfen")
        self.assertIsNone(self.seite._letzter_versuch)

    def test_auf_dem_zweiten_bildschirm_springt_das_fenster_nicht_weg(self) -> None:
        """gp5 R13C-1: Gerechnet wurde immer mit dem ersten Bildschirm - vom tiefer stehenden zweiten sprang das Fenster
        nach oben, bis die Titelleiste ueber dessen Rand lag."""
        echt = type(self.app)._arbeitsbereich_fenster.__get__(self.app)
        for ziel, name, wert in ((APP, "_system_arbeitsbereich", (0, 0, 2560, 1392)),
                                 (APP, "_system_arbeitsbereich_am_punkt", (2560, 360, 1920, 1032))):
            patch = mock.patch.object(ziel, name, return_value=wert)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.root.geometry, "+0+0")
        with mock.patch.object(self.app, "_arbeitsbereich_fenster", side_effect=echt):
            self.root.geometry("1260x700+2700+400")
            self.ruhen(0.5)
            self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
            self.ruhen(1.5)
            rahmen = APP.knopfmass(self.app._FENSTER_RAHMEN_HOEHE, self.root)
            self.assertGreater(self.root.winfo_height(), 700, "das Fenster ist gewachsen")
            self.assertLessEqual(self.root.winfo_height(), 1032 - rahmen, "nicht hoeher als der zweite Bildschirm")
            self.assertGreaterEqual(self.root.winfo_y(), 360, "und bleibt auf ihm")

    def test_eine_kleiner_gewaehlte_aufloesung_begrenzt_die_hoehe(self) -> None:
        with mock.patch.object(self.app, "_aufloesung_verkleinert", return_value=True), \
                mock.patch.object(self.app, "_bildschirm_fuer_fenster", return_value=(3840, 900)):
            self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
            self.ruhen(1.5)
            self.assertLessEqual(self.root.minsize()[1], 900 - 72)

    def test_zielformat_nach_sprachwechsel_auf_der_verlassenen_seite(self) -> None:
        """gp5 R13D-1: Italienisch zeigen, Seite verlassen, Franzoesisch, wieder oeffnen: "Extraire vers la..." blieb
        gekuerzt, obwohl es passt - nach der alten Beschriftung pruefte niemand mehr."""
        self.sprache("it")
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.5)
        self.app._pkg_fpkg_seite_verbergen()
        self.ruhen(0.5)
        self.sprache("fr")
        self.app._show_pkg_fpkg_seite()
        self.ruhen(1.5)
        fenster = getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT)
        box = fenster.format_box
        self.assertFalse(fenster.einbau._eng)
        self.assertEqual(fenster.format_var.get(), box.itemcget(box._knopf.text, "text"), "ohne Auslassung")

    def _simuliert(self, bedarf):
        """Hoehe des Fensters und Bedarf des Bereichs nachgebildet: ``bedarf(hoehe)`` -> fehlende Pixel. Gibt die Liste der
        angeforderten Hoehen zurueck (je ``root.geometry`` mit Groesse eine)."""
        root, seite = self.root, self.seite
        echt = root.geometry
        hoehe = [root.winfo_height()]
        gesetzt: list = []

        def geometrie(*args):
            if not args:
                return echt()
            groesse = str(args[0]).split("+")[0]
            hoehe[0] = int(groesse.split("x")[1])
            gesetzt.append(hoehe[0])
            return ""

        for ziel, name, wert in ((root, "geometry", geometrie), (root, "winfo_height", lambda: hoehe[0]),
                                 (root, "state", lambda *a: "normal"),
                                 (seite.bereich, "winfo_height", lambda: 500),
                                 (seite.bereich, "winfo_reqheight", lambda: 500 + bedarf(hoehe[0]))):
            patch = mock.patch.object(ziel, name, side_effect=wert)
            patch.start()
            self.addCleanup(patch.stop)
        return hoehe, gesetzt

    def test_kein_endloses_wachsen_und_schrumpfen(self) -> None:
        """Haenger im Grosslauf 09.12.2026: Haengt der Bedarf von der Hoehe ab, wuchs und schrumpfte das Fenster ohne Ende
        (``update`` kam nicht mehr zurueck). Hoechstens einmal verkleinern je Einblenden, dasselbe Ziel nicht zweimal."""
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.0)
        start = self.root.winfo_height()
        self.seite._gesetzte_hoehe, self.seite._geschrumpft, self.seite._letzter_versuch = start, False, None
        _hoehe, gesetzt = self._simuliert(lambda h: 40 if h < start + 20 else -40)
        for _ in range(10):
            self.seite._mindesthoehe_setzen()
        self.assertLessEqual(len(gesetzt), 2, gesetzt)

    def test_vergebliches_wachsen_wird_nicht_wiederholt(self) -> None:
        """Bleibt das Fenster trotz Anforderung kleiner (Fensterverwaltung), wird dasselbe Ziel nicht immer wieder angefordert."""
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.0)
        hoehe, gesetzt = self._simuliert(lambda h: 40)
        start = hoehe[0]

        def nichts(*args):                                   # die Fensterverwaltung laesst die Hoehe, wie sie ist
            if args:
                gesetzt.append(start)
            return ""

        self.root.geometry.side_effect = nichts
        for _ in range(5):
            self.seite._mindesthoehe_setzen()
        self.assertEqual(1, len(gesetzt), gesetzt)

    def test_mindesthoehe_bleibt_unter_maxsize(self) -> None:
        self.addCleanup(self.root.maxsize, *self.root.maxsize())
        self.root.maxsize(4000, 820)
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.5)
        self.assertLessEqual(self.root.minsize()[1], 820)

    def test_italienische_anleitungen_nennen_die_stufen_wie_das_programm(self) -> None:
        """R11C-1: Die Anleitungen sagten "6 – Equilibrata", die Liste zeigt "6 – Media"."""
        wurzel = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        stufe = STRINGS["compression.balanced"]["it"]
        for datei in ("BENUTZERHANDBUCH_IT.html", "FAQ_IT.html"):
            with self.subTest(datei=datei):
                text = open(os.path.join(wurzel, datei), encoding="utf-8").read()
                self.assertIn("\u201c%s\u201d" % stufe, text)
                self.assertNotIn("Equilibrata", text)

    def test_pillen_zeigen_jeden_wert_ganz(self) -> None:
        """R11D-2: Zielformat der PS5-Seite, Packstufe und Format der PS4-Seite kuerzten Werte mit "..." (feste Zeichenbreite)."""
        self.root.geometry("1700x1200+0+0")                      # breit genug: im engen Fenster schrumpft ZIELFORMAT absichtlich
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            ps4 = self.seite.pkg_zeigen()
        ps5 = getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT)
        for kuerzel in ("de", "es", "it", "fr", "en"):
            self.sprache(kuerzel)
            self.seite.fpkg_zeigen()
            self.ruhen(0.5)
            pillen = {"ps5 zielformat": ps5.format_box, "ps5 packstufe": ps5.einbau.felder.get("packstufe")}
            self.seite.pkg_zeigen()
            self.ruhen(0.5)
            pillen["ps4 format"] = ps4.format_box
            for name, feld in pillen.items():
                if feld is None:
                    continue
                z = feld._z
                for wert in list(feld.values):
                    with self.subTest(sprache=kuerzel, pille=name, wert=wert):
                        self.assertLessEqual(z.messen("knopf", wert), int(feld.winfo_reqwidth()) - z.px(30),
                                             "der Text passt in die Pille")

    def test_italienische_stufentexte_sind_kurz(self) -> None:
        """Der Pfeil der Pruefstufe ragte bei 1260 px Breite in Italienisch 18 px ueber den Kartenrand."""
        texte = [STRINGS[k]["it"] for k in ("compression.fastest", "compression.fast", "compression.balanced",
                                           "compression.maximum")]
        self.assertLessEqual(max(len(t) for t in texte), len("9 – Massima"), texte)

    def test_pruefstufe_in_italienisch_ragt_nicht_heraus(self) -> None:
        self.sprache("it")
        self.root.geometry("1260x1100+0+0")
        self.seite.quelle_waehlen([fih_paket(os.path.join(self.ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.5)
        quick = self.app._t("verify.quick")
        boxen = [w for w in alle(self.root) if type(w).__name__ == "Combobox" and w.winfo_viewable() and w.get() == quick]
        self.assertTrue(boxen, "Die Pruefstufe steht da")
        for box in boxen:
            rechts = box.winfo_rootx() + box.winfo_width()
            ahn = box.master
            while ahn is not None and ahn is not self.root:
                if ahn.winfo_viewable() and ahn.winfo_width() > 1:
                    self.assertLessEqual(rechts, ahn.winfo_rootx() + ahn.winfo_width() + 1, "Eltern %s" % ahn)
                ahn = ahn.master


if __name__ == "__main__":
    unittest.main()
