# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026: Einmal gebaute Seiten wechseln beim Sprachwechsel mit - ohne Werte anzufassen."""
from __future__ import annotations

import time
import tkinter as tk
import unittest
from tkinter import ttk

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.utils import i18n, umbeschriften

TABELLE = {
    "a.wahl": {"de": "Wählen", "en": "Choose", "fr": "Choisir"},
    "b.wahl": {"de": "Auswählen", "en": "Choose", "fr": "Sélectionner"},
    "c.art": {"de": "Spielordner", "en": "Game folder", "fr": "Dossier de jeu"},
    "d.stufe": {"de": "Stufe:", "en": "Level:", "fr": "Niveau :"},
    "e.fassung": {"de": "Fassung", "en": "Version", "fr": "Version"},
    "f.version": {"de": "Version", "en": "Release", "fr": "Parution"},
    "g.satz": {"de": "Erkannt: {art}", "en": "Detected: {art}", "fr": "Détecté : {art}"},
}


class UebersetzerTests(unittest.TestCase):
    def test_fester_text_grossbuchstaben_und_ohne_doppelpunkt(self) -> None:
        ue = umbeschriften.Uebersetzer(TABELLE, "de", "fr")
        self.assertEqual("Choisir", ue.text("Wählen")[0])
        self.assertEqual("CHOISIR", ue.text("WÄHLEN")[0])
        self.assertEqual("NIVEAU", ue.text("STUFE")[0])
        self.assertIsNone(ue.text("Mein Spiel.pkg"))
        self.assertIsNone(ue.text("   "))

    def test_zusammengesetzte_meldungen_bleiben(self) -> None:
        """Vorlagen trafen den falschen Schluessel ("Cannot read Das Paket") - Meldungen behalten ihre Sprache."""
        self.assertIsNone(umbeschriften.Uebersetzer(TABELLE, "de", "en").text("Erkannt: Spielordner"))

    def test_schon_in_der_neuen_sprache(self) -> None:
        """"Version" steht in beiden Sprachen: Wer es schon richtig dastehen hat, bekommt nicht "Fassung"."""
        self.assertIsNone(umbeschriften.Uebersetzer(TABELLE, "en", "de").text("Version"))

    def test_fremdes_wort_in_grossbuchstaben_haelt_nicht_auf(self) -> None:
        """"WORKER" blieb stehen, weil ein anderer Text "worker" lautet."""
        tabelle = {"karte": {"de": "WORKER", "en": "WORKERS"}, "wort": {"de": "Arbeiter", "en": "worker"}}
        self.assertEqual("WORKERS", umbeschriften.Uebersetzer(tabelle, "de", "en").text("WORKER")[0])

    def test_benutzte_abgeleitete_form_vor_unbenutzter_genauer(self) -> None:
        tabelle = {"exakt": {"de": "STUFE", "en": "STAGE"}, "titel": {"de": "Stufe:", "en": "Level:"},
                   "titel2": {"de": "Stufe:", "en": "Level:"}}
        self.assertEqual("STAGE", umbeschriften.Uebersetzer(tabelle, "de", "en").text("STUFE")[0])
        self.assertEqual("LEVEL", umbeschriften.Uebersetzer(tabelle, "de", "en", benutzt={"titel"}).text("STUFE")[0])

    def test_gleichlautend_entscheidet_der_benutzte_schluessel(self) -> None:
        self.assertEqual("Auswählen", umbeschriften.Uebersetzer(TABELLE, "en", "de", benutzt={"b.wahl"}).text("Choose")[0])
        self.assertEqual("Wählen", umbeschriften.Uebersetzer(TABELLE, "en", "de", benutzt={"a.wahl"}).text("Choose")[0])

    def test_gemerkter_schluessel_rutscht_nicht_ab(self) -> None:
        erst = umbeschriften.Uebersetzer(TABELLE, "de", "en").text("Auswählen")
        dann = umbeschriften.Uebersetzer(TABELLE, "en", "fr").text(*erst)
        self.assertEqual("Sélectionner", dann[0])


class WidgetTests(unittest.TestCase):
    def fenster(self) -> tk.Toplevel:
        root = tk._default_root or tk.Tk()
        fenster = tk.Toplevel(root)
        fenster.withdraw()
        self.addCleanup(fenster.destroy)
        return fenster

    def test_beschriftungen_ja_werte_nein(self) -> None:
        fenster = self.fenster()
        wert = tk.StringVar(master=fenster, value="Wählen")
        etikett = tk.Label(fenster, text="Wählen")
        knopf = ttk.Button(fenster, text="Wählen")
        mit_variable = tk.Label(fenster, textvariable=wert)
        eingabe = tk.Entry(fenster)
        eingabe.insert(0, "Wählen")
        liste = ttk.Combobox(fenster, textvariable=wert, values=("Wählen",))
        tabelle = ttk.Treeview(fenster, columns=("a",))
        tabelle.heading("a", text="Wählen", anchor="e")
        zeile = tabelle.insert("", "end", values=("Wählen",))
        flaeche = tk.Canvas(fenster)
        element = flaeche.create_text(0, 0, text="Wählen")
        tipp = APP.DelayedTooltip(etikett, "Spielordner")
        for w in (etikett, knopf, mit_variable, eingabe, liste, tabelle, flaeche):
            w.pack()
        umbeschriften.nachziehen(fenster, umbeschriften.Uebersetzer(TABELLE, "de", "en"))
        self.assertEqual("Choose", str(etikett.cget("text")))
        self.assertEqual("Choose", str(knopf.cget("text")))
        self.assertEqual("Choose", str(tabelle.heading("a", "text")))
        self.assertEqual("e", str(tabelle.heading("a", "anchor")))
        self.assertEqual("Game folder", tipp.text)
        self.assertEqual("Wählen", wert.get(), "Variablen sind Werte")
        self.assertEqual("Wählen", eingabe.get())
        self.assertEqual("Wählen", tabelle.item(zeile, "values")[0])
        self.assertEqual("Wählen", flaeche.itemcget(element, "text"), "gezeichnete Texte sind auch Spieletitel")

    def test_grauer_hinweis_im_feld(self) -> None:
        from ps5_validator.utils import hinweisfeld

        fenster = self.fenster()
        variable = tk.StringVar(master=fenster)
        feld = ttk.Entry(fenster, textvariable=variable, width=60)
        feld.pack()
        sprache = ["de"]
        hinweisfeld.Hinweisfeld(feld, variable, lambda: TABELLE["c.art"][sprache[0]])
        self.assertEqual("Spielordner", feld.get())
        sprache[0] = "en"
        umbeschriften.nachziehen(fenster, umbeschriften.Uebersetzer(TABELLE, "de", "en"))
        self.assertEqual("Game folder", feld.get())


class SeitenSprachwechselTests(unittest.TestCase):
    """Die Seite PKG / FPKG und der AMPR EMU Manager wurden einmal gebaut und blieben in der alten Sprache."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()
        #: Texte, die es so nur auf Deutsch gibt.
        eintraege = i18n.STRINGS.values()
        gleich = {w for e in eintraege for k, w in e.items() if k != "de"}
        cls.nur_deutsch = {e["de"] for e in eintraege if "{" not in e["de"] and e["de"] not in gleich}
        #: In Grossbuchstaben gesetzte Titel ("WORKER"), die es so auch in einer anderen Sprache gibt.
        cls.auch_anderswo = {w.upper() for w in gleich}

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
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")
        self.root.geometry("1600x900+-4000+0")
        self.sprache("de")
        self.addCleanup(self.sprache, "de")

    def deutsche_texte(self, wurzel: tk.Misc) -> set:
        gefunden, stapel = set(), [wurzel]
        while stapel:
            w = stapel.pop()
            stapel.extend(w.winfo_children())
            if w.winfo_toplevel() is not self.root:
                continue
            try:
                text = w.get() if w.winfo_class() in ("Entry", "TEntry") else str(w.cget("text"))
            except (tk.TclError, ValueError):
                continue
            if text in self.nur_deutsch or (text.title() in self.nur_deutsch and text.upper() not in self.auch_anderswo):
                gefunden.add(text)
        return gefunden

    def pkg_seite(self):
        self.app._set_mode_from_sidebar("pkg_fpkg")
        self.addCleanup(self.app._set_mode_from_sidebar, "pack_folder")
        self.app._show_pkg_fpkg_seite()
        self.ruhen(1.0)
        return self.app._pkg_fpkg_seite

    def test_pkg_fpkg_seite(self) -> None:
        rahmen = self.pkg_seite().rahmen
        self.assertGreater(len(self.deutsche_texte(rahmen)), 10, "zu wenig deutsche Texte - der Test misst nichts")
        for kuerzel in ("en", "fr"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                self.assertEqual(set(), self.deutsche_texte(rahmen))
        self.sprache("de")
        self.assertGreater(len(self.deutsche_texte(rahmen)), 10, "zurueck auf Deutsch fehlen Texte")

    def test_ps5_auswahlfelder(self) -> None:
        bereich = self.pkg_seite().fpkg_zeigen()
        self.ruhen(0.6)
        bereich.status_var.set(self.app._t("ps5pkg.status_idle"))
        for kuerzel in ("en", "es", "it", "fr", "de"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                eintraege = [e[2] for e in bereich._format_eintraege()]
                self.assertEqual(eintraege, [str(w) for w in bereich.format_box.values])
                self.assertIn(bereich.format_var.get(), eintraege + [""])
                if bereich.bauform_box is not None:
                    self.assertEqual(list(self.app._bauform_options), [str(w) for w in bereich.bauform_box.values])
                    self.assertIn(self.app.bauform_var.get(), self.app._bauform_options)
                self.assertEqual(self.app._t("ps5pkg.status_idle"), bereich.status_var.get())

    def test_ps4_zielformat_bleibt(self) -> None:
        from ps5_validator.utils import ps4_abbild as ab

        from ps5_validator.ui import ps4_dump_image as seite4

        bereich = self.pkg_seite().pkg_zeigen()
        self.ruhen(0.6)
        # Eine Dump-Quelle (aus der Einstellung eines frueheren Tests) liesse nur Abbildformate zu: Dump und Paket
        # wuerden dann zu ffpfsc. Hier geht es um die Sprache, also die Quelle fest wählen.
        self.addCleanup(bereich.art_var.set, bereich.art_var.get())
        bereich.art_var.set(seite4.QUELLE_ORDNER)
        self.addCleanup(bereich.format_var.set, bereich._formate[ab.FORMAT_FFPFSC])
        for kennung in (ab.FORMAT_DUMP, ab.FORMAT_EXFAT, ab.FORMAT_PKG):
            self.sprache("de")
            bereich.format_var.set(bereich._formate[kennung])
            for kuerzel in ("en", "es", "it", "fr", "de"):
                self.sprache(kuerzel)
                with self.subTest(format=kennung, sprache=kuerzel):
                    self.assertEqual(kennung, bereich._format_name())
                    self.assertIn(bereich.format_var.get(), [str(w) for w in bereich.format_box.values])

    def test_ps4_listenzeilen_wechseln_mit(self) -> None:
        """gp5 R8D-5: "2 Basispakete, ..." und "nicht baubar" blieben in der alten Sprache."""
        from ps5_validator.utils import ps4pkg_bibliothek as bib

        bereich = self.pkg_seite().pkg_zeigen()
        self.ruhen(0.6)

        def paket(pfad, tid, typ):
            return bib.PkgEintrag(pfad=pfad, lesbar=True, title_id=tid, titel="Spiel " + tid, typ=typ,
                                  app_ver="01.00", groesse=1000)

        self.addCleanup(self._ps4_leeren, bereich)
        bereich.pakete = [paket("E:/a.pkg", "CUSA00001", bib.TYP_BASIS), paket("E:/b.pkg", "CUSA00001", bib.TYP_BASIS),
                          paket("E:/c.pkg", "CUSA00002", bib.TYP_BASIS)]
        bereich._gruppieren()
        self.ruhen(0.3)
        bereich.liste.selection_set(("CUSA00001", "CUSA00002"))
        self.ruhen(0.3)
        for kuerzel in ("fr", "en", "de"):
            self.sprache(kuerzel)
            teile = str(bereich.liste.item("CUSA00001", "values")[4])
            with self.subTest(sprache=kuerzel):
                self.assertIn(self.app._t("ps4dib.basen_zaehler", anzahl=2), teile)
                self.assertEqual(("CUSA00001", "CUSA00002"), tuple(bereich.liste.selection()))

    def _ps4_leeren(self, bereich) -> None:
        bereich.pakete = []
        bereich._gruppieren()

    def test_ps5_listenzeilen_wechseln_mit(self) -> None:
        from ps5_validator.utils import ps5_pkg_werkzeug as wz

        bereich = self.pkg_seite().fpkg_zeigen()
        self.ruhen(0.6)
        vorher = list(bereich.pakete)

        def leeren():
            bereich.pakete = vorher
            bereich._liste_fuellen()

        self.addCleanup(leeren)
        info = wz.PaketInfo(pfad="E:/Spiel PPSA01234", titel="Spiel", title_id="PPSA01234", groesse=1000,
                            typ=wz.TYP_ORDNER)
        bereich.pakete = [info]
        bereich._liste_fuellen()
        # Die Auswahl ohne ihre Folgen (Cover, Anzeige) - geprueft wird nur, ob sie stehen bleibt.
        bereich.liste.unbind("<<TreeviewSelect>>")
        self.addCleanup(bereich.liste.bind, "<<TreeviewSelect>>", bereich._liste_gewaehlt)
        bereich.liste.selection_set(info.pfad)
        for kuerzel in ("it", "en", "de"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                self.assertEqual(self.app._t("ps5pkg.src_folder_short"), str(bereich.liste.item(info.pfad, "values")[2]))
                self.assertEqual(self.app._t("ps5pkg.counter", shown=1, total=1), bereich.zaehler_var.get())
                self.assertEqual((info.pfad,), tuple(bereich.liste.selection()), "Auswahl verloren")

    def test_einbau_gruppe_passt_nach_sprachwechsel(self) -> None:
        """gp5 R8D-4: Nach dem Wechsel ragte die Gruppe aus der Karte, bis jemand das Fenster zog."""
        from ps5_validator.ui import pkg_einbau_karte as ek

        seite = self.pkg_seite()
        seite._gewaehlt = True
        bereich = seite.fpkg_zeigen()
        bereich.rest_zeigen(True)
        self.ruhen(1.0)
        e = bereich.einbau
        # Die Breite so, dass die Gruppe auf Deutsch gerade noch in zwei Zeilen daneben passt.
        breit, _schmal = e._gruppe_breiten()
        soll = e.reihe.winfo_reqwidth() + ek.GRUPPE_LUFT + breit + 8
        fenster = self.root.winfo_width() + soll - e.rahmen.winfo_width()
        self.root.maxsize(6000, 4000)
        self.root.geometry("%dx900+-6000+0" % fenster)
        self.ruhen(1.2)
        self.assertTrue(e._neben and not e._schmal, "Ausgangslage nicht erreicht - der Test misst nichts")
        for kuerzel in ("it", "fr", "es"):
            self.sprache(kuerzel)
            rand = e.rahmen.winfo_rootx() + e.rahmen.winfo_width()
            ueber, stapel = {}, [e.rahmen]
            while stapel:
                w = stapel.pop()
                stapel.extend(w.winfo_children())
                if w.winfo_ismapped() and w.winfo_rootx() + w.winfo_width() > rand + 1:
                    ueber[str(w)] = w.winfo_rootx() + w.winfo_width() - rand
            with self.subTest(sprache=kuerzel):
                self.assertEqual({}, ueber)

    def test_ampr_ablageweg(self) -> None:
        from ps5_validator.ui import ampr_seite

        ampr_seite.zeigen(self.app)
        self.ruhen(0.6)
        seite = ampr_seite.seite(self.app)
        for kuerzel in ("en", "de"):
            self.sprache(kuerzel)
            gewaehlt = self.app._ampr_ablage_wahl()
            with self.subTest(sprache=kuerzel):
                self.assertEqual("✓ " + self.app._t("ampr_auswahl.ablage_%s" % gewaehlt),
                                 str(seite.wegknoepfe[gewaehlt].cget("text")))


if __name__ == "__main__":
    unittest.main()
