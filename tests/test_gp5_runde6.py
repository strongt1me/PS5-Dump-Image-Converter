# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026, Runde 6: Beschriftungen auf dem Hintergrundbild, Klapplisten, Stufenzeile."""
from __future__ import annotations

import sys
import time
import tkinter as tk
import unittest
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP

SPRACHEN = ("de", "en", "es", "it", "fr")
GRUPPEN = ("_content_caption_labels", "_card_caption_labels", "_sidebar_caption_labels")
KLAPPLISTEN = (("format_combo", "target_format"), ("compression_combo", "compression_level_var"),
               ("bauform_combo", "bauform_var"), ("ampr_version_combo", "ampr_version_var"),
               ("ampr_stufe_combo", "_ampr_stufe_var"))


class _MitOberflaeche(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")             # maximiert nimmt keine Groesse an
        self.root.geometry("1600x900+-4000+0")
        self.sprache("de")
        self.addCleanup(self.sprache, "de")
        self.app._set_mode_from_sidebar("pack_folder")
        self.ruhen(0.8)

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def sprache(self, kuerzel: str) -> None:
        self.app._current_language = kuerzel
        self.app._apply_language()

    def hintergruende_sicherstellen(self) -> None:
        from PIL import Image
        for name in ("_bg_image_cache", "_bg_image_raw", "_sidebar_bg_image_cache"):
            if getattr(self.app, name, None) is None:
                setattr(self.app, name, Image.new("RGB", (1920, 1080), (30, 60, 90)))
        self.app._redraw_all_captions()
        self.ruhen(0.5)

    def kaesten(self) -> "tuple[list, int]":
        """Beschriftungen, die breiter sind als ihr Bild - und wie viele gemessen wurden."""
        schlecht, gemessen = [], 0
        for gruppe in GRUPPEN:
            for label in getattr(self.app, gruppe, []):
                if not label.winfo_ismapped() or not str(label.cget("text")) or getattr(label, "_chips_aktiv", False):
                    continue
                foto = getattr(label, "_caption_bg_photo", None)
                if foto is None:
                    continue
                gemessen += 1
                if label.winfo_width() - foto.width() > 2:
                    schlecht.append((gruppe, str(label.cget("text"))[:40], label.winfo_width(), foto.width()))
        return schlecht, gemessen


class BeschriftungBeimAnzeigenTests(_MitOberflaeche):
    """R6D-1/R6D-2: Was waehrend der Ansicht KONSOLE seinen Text wechselt, wird beim Zurueckkehren neu zugeschnitten."""

    def test_sprachwechsel_in_der_konsole_ansicht(self) -> None:
        self.hintergruende_sicherstellen()
        with mock.patch.object(self.app, "_beschriftungen_nach_text_pruefen"):      # der Sekundentakt soll nicht aushelfen
            for kuerzel in ("fr", "es"):
                with self.subTest(sprache=kuerzel):
                    self.sprache("de")
                    self.ruhen(0.4)
                    self.app._ansicht_setzen("konsole")
                    self.addCleanup(self.app._ansicht_setzen, "umwandeln")
                    self.ruhen(0.4)
                    self.sprache(kuerzel)
                    self.ruhen(0.4)
                    self.app._ansicht_setzen("umwandeln")
                    self.ruhen(1.0)
                    schlecht, gemessen = self.kaesten()
                    self.assertGreater(gemessen, 5, "zu wenig Beschriftungen gemessen")
                    self.assertEqual([], schlecht)


class KuerzererTextTests(_MitOberflaeche):
    """R6D-3: Nach einem kuerzeren Text wird neu zugeschnitten, gleich wer ihn gesetzt hat."""

    def test_statuszeile_nach_kurzem_text(self) -> None:
        self.hintergruende_sicherstellen()
        label = self.app.status_label
        label.config(text="Eine ziemlich lange Meldung, die die Statuszeile weit nach links zieht - und noch ein Stueck")
        self.app._redraw_content_captions()
        self.ruhen(0.5)
        breit = label._caption_bg_photo.width()
        label.config(text="OK")                       # wie die vielen Stellen, die nur den Text setzen
        self.ruhen(1.8)                               # ein Sekundentakt
        self.assertLess(label._caption_bg_photo.width(), breit / 2)
        self.assertLessEqual(label._caption_bg_photo.width(), self.app._caption_natuerliche_groesse(label)[0] + 2)


class KlapplistenBreiteTests(_MitOberflaeche):
    """R6D-4: Der gewaehlte Wert steht ganz im Feld - und nichts wird dafuer aus der Karte geschoben."""

    def vorbereiten(self, kuerzel: str) -> None:
        self.sprache(kuerzel)
        self.app._set_mode_from_sidebar("pack_folder")
        vorher = bool(self.app.ampr_integrate_var.get())
        self.addCleanup(self.app.ampr_integrate_var.set, vorher)
        self.app.ampr_integrate_var.set(True)                      # dann gibt es auch "Dump-Ordner (mit Einbau)"
        self.app._refresh_target_format_options("pack_folder")
        self.ruhen(0.6)

    def werte(self):
        """Jeder Wert jeder angezeigten Klappliste, nacheinander gesetzt."""
        for feld_name, wert_name in KLAPPLISTEN:
            feld, wert = getattr(self.app, feld_name), getattr(self.app, wert_name)
            if not feld.winfo_ismapped():
                continue
            vorher = wert.get()
            for eintrag in [str(w) for w in feld.cget("values")]:
                wert.set(eintrag)
                self.root.update()
                self.root.update()
                yield feld_name, feld, eintrag
            wert.set(vorher)
            self.root.update()

    def test_kein_wert_ist_abgeschnitten(self) -> None:
        # Bei 100 % ist die Schrift schmaler: Schon bei 1600 rueckt die Einbauzeile neben die Formatzeile und nimmt den Listen
        # den Platz (dann hilft der Kurzhinweis). Gemessen wird dort das maximierte Fenster auf 1920 Punkten.
        if float(self.root.tk.call("tk", "scaling")) < 1.5:
            self.root.geometry("1904x900+-4000+0")
        geprueft, einbau = set(), False
        for kuerzel in SPRACHEN:
            self.vorbereiten(kuerzel)
            for feld_name, feld, eintrag in self.werte():
                with self.subTest(sprache=kuerzel, feld=feld_name, wert=eintrag):
                    self.assertGreaterEqual(feld.xview()[1], 0.999)
                    geprueft.add(feld_name)
                    einbau = einbau or (feld_name == "format_combo" and "(" in eintrag and not eintrag.startswith("."))
        self.assertEqual({name for name, _wert in KLAPPLISTEN}, geprueft, "ein Feld wurde nie gemessen")
        self.assertTrue(einbau, "das Ziel 'Dump-Ordner (mit Einbau)' wurde nicht gemessen")

    def test_mindestgroesse_nichts_ragt_hinaus(self) -> None:
        breit, hoch = self.root.minsize()
        self.root.geometry("%dx%d+-4000+0" % (breit or 1260, hoch or 700))
        self.ruhen(0.5)
        karte = self.app.format_combo.master
        gekuerzt = 0
        for kuerzel in SPRACHEN:
            self.vorbereiten(kuerzel)
            for feld_name, feld, eintrag in self.werte():
                with self.subTest(sprache=kuerzel, feld=feld_name, wert=eintrag):
                    for rand_name in ("verify_combo", "backport_fw_combo"):
                        rand = getattr(self.app, rand_name)
                        rechts = rand.winfo_rootx() - karte.winfo_rootx() + rand.winfo_width()
                        self.assertLessEqual(rechts, karte.winfo_width(), rand_name)
                    if feld.xview()[1] < 0.999:
                        gekuerzt += 1
                        self.assertIn(feld_name, ("format_combo", "ampr_version_combo"))
                        self.assertEqual(eintrag, feld._ganzer_wert.text, "gekuerzt ohne Kurzhinweis")
        # Mit den schmaleren Linux-Schriften und bei 100 % Skalierung passt auch bei Mindestgroesse alles.
        if sys.platform == "win32" and float(self.root.tk.call("tk", "scaling")) >= 1.5:
            self.assertGreater(gekuerzt, 0, "nichts gekuerzt - der Test misst die Grenze nicht")

    def test_kurzer_wert_gibt_den_platz_zurueck(self) -> None:
        self.vorbereiten("de")
        feld = self.app.format_combo
        grund = int(feld._grundbreite)
        self.app.target_format.set("x" * 30)
        self.ruhen(0.3)
        self.assertGreater(int(str(feld.cget("width"))), grund)
        self.app.target_format.set("x")
        self.ruhen(0.3)
        self.assertEqual(grund, int(str(feld.cget("width"))))
        self.assertEqual("", feld._ganzer_wert.text)


class EinbauzeileBleibtTests(_MitOberflaeche):
    """R7C-1: Die Wahl in einer Klappliste setzt die Einbauzeile nicht um und macht die Karte nicht hoeher."""

    def vorbereiten(self, kuerzel: str) -> None:
        KlapplistenBreiteTests.vorbereiten(self, kuerzel)

    def stand(self) -> tuple:
        self.ruhen(0.4)
        return bool(self.app._einbauzeile_daneben), self.app.path_card.winfo_height()

    def pruefen_innen(self) -> None:
        karte = self.app.path_card
        for name in ("verify_combo", "backport_fw_combo"):
            rand = getattr(self.app, name)
            self.assertLessEqual(rand.winfo_rootx() - karte.winfo_rootx() + rand.winfo_width(), karte.winfo_width(), name)

    def test_breites_fenster(self) -> None:
        daneben_gemessen = 0
        for breite in (1920, 2560):
            self.root.geometry("%dx1009+-4000+0" % breite)
            for kuerzel in SPRACHEN:
                self.vorbereiten(kuerzel)
                feld, wert = self.app.format_combo, self.app.target_format
                werte = [str(w) for w in feld.cget("values")]
                wert.set(min(werte, key=len))
                vorher = self.stand()
                daneben_gemessen += vorher[0]
                for eintrag in werte:
                    with self.subTest(breite=breite, sprache=kuerzel, wert=eintrag):
                        wert.set(eintrag)
                        self.assertEqual(vorher, self.stand())
                        self.pruefen_innen()
                        if feld.xview()[1] < 0.999:
                            self.assertEqual(eintrag, feld._ganzer_wert.text, "gekuerzt ohne Kurzhinweis")
        self.assertGreater(daneben_gemessen, 0, "die Einbauzeile stand nie daneben - der Test misst nichts")

    def test_verbreitern_mit_langem_wert(self) -> None:
        """Wer erst den langen Wert waehlt und dann das Fenster zieht, bekommt dieselbe Anordnung wie mit kurzem."""
        self.vorbereiten("en")
        werte = [str(w) for w in self.app.format_combo.cget("values")]
        daneben_gemessen = 0
        for breite in range(1560, 2000, 40):
            staende = []
            for eintrag in (min(werte, key=len), max(werte, key=len)):
                self.root.geometry("1400x1009+-4000+0")
                self.app.target_format.set(eintrag)
                self.ruhen(0.4)
                self.root.geometry("%dx1009+-4000+0" % breite)
                staende.append(self.stand())
                with self.subTest(breite=breite, wert=eintrag):
                    self.pruefen_innen()
            with self.subTest(breite=breite):
                self.assertEqual(staende[0], staende[1])
            daneben_gemessen += staende[0][0]
        self.assertGreater(daneben_gemessen, 0, "die Einbauzeile stand nie daneben - der Test misst nichts")


class AmprBreiteUnabhaengigVonVorherTests(_MitOberflaeche):
    """R7D-3: Die Breite der AMPR-Fassung haengt nicht davon ab, was vorher gewaehlt war."""

    def test_formatwechsel(self) -> None:
        self.root.geometry("1920x1009+-4000+0")
        ganz_gemessen = 0
        for kuerzel in SPRACHEN:
            KlapplistenBreiteTests.vorbereiten(self, kuerzel)
            feld, wert = self.app.ampr_version_combo, self.app.ampr_version_var
            vorher = wert.get()
            self.addCleanup(wert.set, vorher)
            formate = [str(w) for w in self.app.format_combo.cget("values")]
            self.app.target_format.set(formate[0])
            wert.set(max((str(w) for w in feld.cget("values")), key=len))
            self.ruhen(0.6)
            gewaehlt = (int(str(feld.cget("width"))), feld.xview()[1] >= 0.999)
            ganz_gemessen += gewaehlt[1]
            for eintrag in formate[:3] + formate[:1]:
                with self.subTest(sprache=kuerzel, format=eintrag):
                    self.app.target_format.set(eintrag)
                    self.ruhen(0.6)
                    stand = (int(str(feld.cget("width"))), feld.xview()[1] >= 0.999)
                    self.app._klapplisten_einpassen()                 # ein zweiter Lauf findet nichts Neues
                    self.ruhen(0.3)
                    self.assertEqual(stand, (int(str(feld.cget("width"))), feld.xview()[1] >= 0.999))
                    if eintrag == formate[0]:
                        self.assertEqual(gewaehlt, stand)
        self.assertGreater(ganz_gemessen, 0, "die lange Fassung stand nie ganz im Feld - der Test misst nichts")


class LeeresGroessenfeldTests(_MitOberflaeche):
    """R7D-1: Das leere Groessenfeld belegt keine zweite Zeile der Knopfleiste; mit Text steht es da."""

    def test_zweite_zeile_nur_mit_text(self) -> None:
        feld = self.app.size_label
        vorher = str(feld.cget("text"))
        self.addCleanup(lambda: feld.config(text=vorher))
        self.root.geometry("1400x900+-4000+0")
        feld.config(text="")
        self.ruhen(0.6)
        self.assertTrue(self.app._groessenfeld_unten, "das Fenster ist nicht schmal - der Test misst nichts")
        self.assertFalse(feld.winfo_ismapped())
        leiste = feld.master.winfo_height()
        feld.config(text="Quelle: 12,3 GB")
        self.ruhen(0.6)
        self.assertTrue(feld.winfo_ismapped())
        self.assertGreater(feld.master.winfo_height(), leiste + 10)
        feld["text"] = ""
        self.ruhen(0.6)
        self.assertFalse(feld.winfo_ismapped())
        self.assertEqual(leiste, feld.master.winfo_height())


class HinweisImFeldTests(unittest.TestCase):
    """R7D-4: Ein zu langer grauer Hinweis wird an Satz- oder Wortgrenzen gekuerzt, nicht abgeschnitten."""

    def test_kuerzung_folgt_der_breite(self) -> None:
        from tkinter import ttk

        from ps5_validator.utils import hinweisfeld

        root = tk._default_root or tk.Tk()
        fenster = tk.Toplevel(root)
        self.addCleanup(fenster.destroy)
        fenster.geometry("900x80+-4000+0")
        variable = tk.StringVar(master=fenster)
        feld = ttk.Entry(fenster, textvariable=variable, width=10)
        feld.pack(fill="x")
        text = "Datei oder Ordner hierher ziehen oder mit dem Knopf waehlen. Die Art wird am Paket erkannt."
        hinweisfeld.Hinweisfeld(feld, variable, lambda: text)

        def bei(breite: int) -> str:
            fenster.geometry("%dx80+-4000+0" % breite)
            for _i in range(5):
                fenster.update()
            self.assertGreaterEqual(feld.xview()[1], 0.999, feld.get())
            return feld.get()

        self.assertEqual(text, bei(900))
        mittel = bei(460)
        self.assertTrue(text.startswith(mittel.rstrip(" ….")), mittel)
        self.assertLess(len(mittel), len(text))
        self.assertTrue(bei(200).endswith("…"))
        self.assertEqual(text, bei(900), "nach dem Verbreitern fehlt der Rest")


class StufenzeileTests(_MitOberflaeche):
    """R6D-5: Die Stufenzeile bricht an der Zellbreite um, statt rechts hinauszulaufen."""

    def test_mindestgroesse(self) -> None:
        breit, hoch = self.root.minsize()
        self.root.geometry("%dx%d+-4000+0" % (breit or 1260, hoch or 700))
        self.ruhen(0.5)
        self.assertLessEqual(self.root.winfo_width(), (breit or 1260) + 2, "das Fenster ist nicht schmal - der Test misst nichts")
        label = self.app.stufen_label
        text = " · ".join("✓ Abschnitt mit einem laengeren Namen 12:34" for _ in range(6))
        with mock.patch.object(self.app, "_stufenzeile_zeigen"):          # der Sekundentakt naehme die Zeile wieder weg
            self.addCleanup(label.grid_remove)
            self.addCleanup(label.config, text="")
            label.config(text=text)
            label.grid()
            self.ruhen(1.0)
            zelle = self.app.content_area.grid_bbox(0, 7)
            self.assertGreater(zelle[2], 50)
            self.assertLessEqual(label.winfo_reqwidth(), zelle[2])


if __name__ == "__main__":
    unittest.main()
