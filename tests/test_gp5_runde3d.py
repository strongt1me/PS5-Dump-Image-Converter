# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026 (gp5), Runde 3 - Darstellung (Pruefer R3D, Gegenpruefungen V3D/V3Db).

* R3D-1 ``_groessenfeld_einpassen`` setzte einen neuen Umbruch, aber nicht den gemerkten Bildzuschnitt zurueck: Das Feld
  trug bis zum naechsten Text ein Bild in alter Groesse (591x60 Feld, 256x60 Bild statt 591x40).
* R3D-8 (Gegenpruefung) Laufende: Der Schlusstext wurde ohne Neuzeichnen gesetzt und behielt das Bild des letzten
  Lauftexts - danach kommt kein Takt mehr, der es richtet.
* R3D-2 Ein geleertes Feld behielt das Bild des letzten Textes (fuer eine andere Stelle und Groesse geschnitten).
* R3D-7 Wurde das Feld durch sein neues, niedrigeres Bild senkrecht verschoben, sass der Ausschnitt 10 px zu hoch.
* R3D-3 INI-Editor: Die Tabelle war vor der Knopfzeile gepackt - bei mehrzeiliger Statuszeile verschwanden die Knoepfe.
* R3D-4 Y2JB-Seite: Der Ruhetext der beiden Statuszeilen blieb nach dem Sprachwechsel deutsch.
* R3D-5 Y2JB-Seite: Ein langer Statustext liess die Seite wachsen, ohne dass die Hinweise wichen - unten abgeschnitten.
* R3D-6 Y2JB-Seite: Der FTP-Fehler wurde auf 200 Zeichen gekuerzt (Waechter in test_gp5_sprachen).
"""
from __future__ import annotations

import ast
import sys
import time
import tkinter as tk
import tkinter.font  # noqa: F401
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp5_runde3d")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import fenster_pillen                 # noqa: E402

HAUPT = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"


def setUpModule() -> None:
    pruefumgebung.umlenken("gp5_runde3d")


def _alle(widget) -> list:
    raus = []
    for kind in widget.winfo_children():
        raus.append(kind)
        raus += _alle(kind)
    return raus


class _MitFenster(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        cls.root.withdraw()
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._current_language = "de"

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)


class GroessenfeldBildTests(_MitFenster):
    """R3D-1/2/7/8: Der Bildausschnitt hinter dem Groessenfeld passt zu Feld, Text und Lage."""

    def setUp(self) -> None:
        if self.app._bg_image_cache is None:
            self.skipTest("ohne Hintergrundbild")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.app.progress.grid()
        self.app.percent_label.grid()
        self.app.percent_label.config(text="88.8%")
        self.addCleanup(self.app.progress.grid_remove)
        self.addCleanup(self.app.percent_label.grid_remove)
        self.addCleanup(self._leeren)
        self.app.is_running = False

    def _leeren(self) -> None:
        self.app.size_label.config(text="")
        self.app._schedule_caption_redraw(self.app._redraw_content_captions)
        self.ruhen(0.2)

    def _breite(self, breite: int) -> None:
        self.root.geometry("%dx1000+-4000+0" % breite)
        self.ruhen(1.2)

    def _text(self, text: str) -> None:
        self.app.size_label.config(text=text)
        self.app._schedule_caption_redraw(self.app._redraw_content_captions)
        self.ruhen(0.8)

    def _laengste(self) -> str:
        return max(self.app._fortschrittstext_muster(), key=len)

    def _bild_passt(self, wo: str) -> None:
        feld = self.app.size_label
        foto = getattr(feld, "_caption_bg_photo", None)
        self.assertIsNotNone(foto, wo + ": kein Bild")
        frisch = self.app._caption_natuerliche_groesse(feld)
        self.assertEqual(frisch, (foto.width(), foto.height()), wo + ": Bild in alter Groesse")
        self.assertLessEqual(feld.winfo_height(), frisch[1] + 2, wo + ": Feld hoeher als sein Text")

    def test_neuer_umbruch_ohne_neuen_text(self) -> None:
        """R3D-1: Breite aendern, Text gleich - das Bild folgt dem neuen Umbruch."""
        self._breite(1260)
        self._text(self._laengste())
        self.assertTrue(self.app._groessenfeld_unten, "Vorbedingung: bei 1260 px steht das Feld unten")
        self._bild_passt("1260")
        for breite in (1920, 1260, 1600):
            with self.subTest(breite=breite):
                self._breite(breite)
                self._bild_passt(str(breite))

    def test_geleertes_feld_traegt_kein_altes_bild(self) -> None:
        """R3D-2: Nach dem Leeren steht kein alter Ausschnitt mehr am Feld - nur noch ein schmaler an seiner Stelle."""
        self._breite(1260)
        self._text(self._laengste())
        self.assertIsNotNone(getattr(self.app.size_label, "_caption_bg_photo", None))
        self.app._set_size_label_idle("")
        self.ruhen(0.6)
        if not self.app.size_label.winfo_ismapped():      # unten belegt das leere Feld keine Zeile (gp5 R7D-1)
            self.assertEqual("", str(self.app.size_label.cget("image")))
            self._breite(1920)                             # oben steht es wieder da - mit einem schmalen Ausschnitt
        foto = getattr(self.app.size_label, "_caption_bg_photo", None)
        self.assertIsNotNone(foto, "ohne Ausschnitt stuende das leere Feld als Strich in Fensterfarbe da (gp5 R6D-6)")
        self.assertLessEqual(foto.width(), 2)
        self.assertLessEqual(self.app.size_label.winfo_width(), 2)

    def test_ausschnitt_folgt_der_verschobenen_lage(self) -> None:
        """R3D-7: oben, Text 2 -> 1 Zeile: geschnitten wird an der Lage, an der das Feld danach steht."""
        self._breite(1920)
        if self.app._groessenfeld_unten:
            self.skipTest("bei dieser Skalierung steht das Feld auch bei 1920 px unten")
        schnitte: list = []
        original = self.app._compute_content_bg_crop

        def _merken(widget, breite, hoehe):
            if widget is self.app.size_label:
                schnitte.append(widget.winfo_rooty())
            return original(widget, breite, hoehe)

        # Genau zwei Zeilen (bei jeder Skalierung gebaut): Die Leiste behaelt ihre Hoehe und meldet kein <Configure> -
        # nur dann richtet kein anderer Weg den Ausschnitt.
        schrift = tk.font.Font(root=self.root, font=self.app.size_label.cget("font"))
        umbruch = int(float(str(self.app.size_label.cget("wraplength"))))
        zwei = "12.34 GB"
        while schrift.measure(zwei) < 1.4 * umbruch:
            zwei += " | 12.34 GB"
        self._text(zwei)
        zeile = int(schrift.metrics("linespace"))
        hoehe_leiste = self.app.action_bar.winfo_height()
        if not 2 * zeile <= self.app.size_label.winfo_height() < 3 * zeile:
            self.skipTest("Vorbedingung: der Text bricht oben in genau zwei Zeilen um")
        with mock.patch.object(self.app, "_compute_content_bg_crop", _merken):
            self._text("12.34 GB")
            self.ruhen(0.5)
        if self.app.action_bar.winfo_height() != hoehe_leiste:
            self.skipTest("Vorbedingung: die Leiste behaelt ihre Hoehe")
        self.assertTrue(schnitte)
        self.assertEqual(self.app.size_label.winfo_rooty(), schnitte[-1],
                         "letzter Schnitt bei y %d, das Feld steht bei y %d" % (schnitte[-1],
                                                                                self.app.size_label.winfo_rooty()))

    def test_laufende_zeichnet_den_schlusstext_neu(self) -> None:
        """R3D-8: Am Laufende folgt dem Schlusstext ein Neuzeichnen (danach kommt kein Takt mehr)."""
        baum = ast.parse(HAUPT.read_text(encoding="utf-8"))
        gefunden = 0
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.If):
                continue
            kopf = ast.unparse(knoten.test)
            if "_size_text" not in kopf or "size_label" not in kopf:
                continue
            koerper = "\n".join(ast.unparse(s) for s in knoten.body)
            if "size_label.config(text=_size_text)" in koerper:
                gefunden += 1
                self.assertIn("_schedule_caption_redraw", koerper)
        self.assertEqual(1, gefunden, "Die Schlussstelle des Laufs ist verschwunden - die Pruefung greift nicht mehr.")


class IniEditorKnoepfeTests(_MitFenster):
    """R3D-3: Auch bei mehrzeiliger Statuszeile behalten die vier Listenknoepfe ihre Hoehe."""

    def test_knoepfe_bei_langer_statuszeile(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        vorher = {str(w) for w in self.root.winfo_children()}
        with mock.patch.object(self.app, "_save_setting", lambda *a, **k: None):
            self.app._show_remote_ini_editor("Pruefung", "/data/shadowmount/config.ini", "/data/shadowmount/debug.log",
                                             {"api_port": "9021", "scanpath": "/mnt/usb0"}, "pruefung")
        fenster = [w for w in self.root.winfo_children() if str(w) not in vorher and isinstance(w, tk.Toplevel)][-1]
        self.addCleanup(lambda: fenster.winfo_exists() and fenster.destroy())
        fenster.geometry("820x660+-4000+0")
        self.ruhen(0.6)
        status = [w for w in _alle(fenster) if isinstance(w, tk.Label) and str(w.cget("textvariable"))
                  and int(float(str(w.cget("wraplength")) or 0)) == 720]
        self.assertEqual(1, len(status), "Statuszeile des Editors nicht gefunden")
        lang = " ".join(["Die Datei wurde nur unvollstaendig uebertragen, die alte liegt unter /data/x.alt."] * 5)
        fenster.setvar(str(status[0].cget("textvariable")), lang)
        self.ruhen(0.6)
        gesucht = {self.app._t(k).upper() for k in ("action.add_ellipsis", "action.edit_ellipsis", "action.remove",
                                                    "action.default_values")}
        knoepfe = [k for k in _alle(fenster) if isinstance(k, fenster_pillen.Button)
                   and str(k.cget("text")).upper() in gesucht]
        self.assertEqual(4, len(knoepfe), sorted(str(k.cget("text")) for k in _alle(fenster)
                                                 if isinstance(k, fenster_pillen.Button)))
        for knopf in knoepfe:
            with self.subTest(knopf=str(knopf.cget("text"))):
                self.assertTrue(knopf.winfo_ismapped(), "nicht abgebildet")
                self.assertGreaterEqual(knopf.winfo_height(), knopf.winfo_reqheight() - 2, "gequetscht")


class Y2jbSeiteTests(_MitFenster):
    """R3D-4/R3D-5: Ruhetext beim Sprachwechsel, Platz bei langem Statustext."""

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("y2jbupdater")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        self.ruhen(0.4)
        self.seite = self.app._konsole_y2jb

    def _sprache(self, sprache: str) -> None:
        self.app._current_language = sprache
        self.app._apply_language()
        self.ruhen(0.2)

    def test_ruhetext_folgt_der_sprache(self) -> None:
        zeilen = getattr(self.app, "_konsole_y2jb_ruhezeilen", ())
        self.assertEqual(2, len(zeilen))
        self.addCleanup(self._sprache, "de")
        for sprache in ("en", "fr", "de"):
            self._sprache(sprache)
            for variable in zeilen:
                with self.subTest(sprache=sprache):
                    self.assertEqual(self.app._t("y2jbupdater.status_keine_datei"), variable.get())
        # Eine Meldung eines Laufs bleibt, wie sie kam.
        zeilen[0].set("Meldung")
        self._sprache("en")
        self.assertEqual("Meldung", zeilen[0].get())
        zeilen[0].set(self.app._t("y2jbupdater.status_keine_datei"))
        zeilen[0]._ruhetext = zeilen[0].get()

    def test_langer_statustext_bleibt_auf_der_seite(self) -> None:
        self.root.geometry("%dx%d+-4000+0" % (self.root.minsize()[0] or 1260, self.root.minsize()[1] or 700))
        self.ruhen(1.0)
        zeilen = self.app._konsole_y2jb_ruhezeilen
        labels = [w for w in _alle(self.seite) if isinstance(w, tk.Label)
                  and getattr(w, "_volltext_var", None) in zeilen]
        self.assertEqual(2, len(labels))
        lang = self.app._t("ftp.fehler.ersetzen_unvollstaendig", pfad="/user/download/PPSA01650/download0.dat.tmp",
                           grund="550 Permission denied.", beiseite="/user/download/PPSA01650/download0.dat.alt",
                           zurueck="550 Permission denied.")
        self.addCleanup(lambda: [v.set(self.app._t("y2jbupdater.status_keine_datei")) for v in zeilen])
        voll = self.app._t("y2jbupdater.status_upload_failed", fehler=lang)
        for variable in zeilen:
            variable.set(voll)
        self.ruhen(1.5)
        unten_seite = self.seite.winfo_rooty() + self.seite.winfo_height()
        for label in labels:
            with self.subTest(zeile=str(label)):
                # Der volle Text geht nicht verloren: in der Variable und - wenn gekuerzt - im Tooltip.
                self.assertEqual(voll, label._volltext_var.get())
                angezeigt = str(label.cget("text"))
                if angezeigt != voll:
                    self.assertTrue(angezeigt.endswith(" …"))
                    self.assertEqual(voll, label._volltext_tipp.text)
                self.assertTrue(label.winfo_ismapped())
                self.assertLessEqual(label.winfo_rooty() + label.winfo_reqheight(), unten_seite + 1,
                                     "Statuszeile ragt %d px unter die Seite"
                                     % (label.winfo_rooty() + label.winfo_reqheight() - unten_seite))
        # Mit genug Platz steht wieder der volle Text da.
        self.root.geometry("1920x1050+-4000+0")
        self.ruhen(1.5)
        if self.seite.winfo_reqheight() <= self.seite.winfo_height():
            for label in labels:
                self.assertEqual(voll, str(label.cget("text")))


if __name__ == "__main__":
    unittest.main()
