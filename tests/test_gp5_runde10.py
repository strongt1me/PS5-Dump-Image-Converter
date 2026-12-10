# -*- coding: utf-8 -*-
"""Gesamtpruefung 09.12.2026, zehnte Runde: offene Fenster, Titel, Statuszeile und Einstellungsdialog beim Sprachwechsel."""
from __future__ import annotations

import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from tkinter import ttk
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.ui import updates_fenster
from ps5_validator.utils import umbeschriften
from ps5_validator.utils import werkzeug_updates as wu
from ps5_validator.utils.i18n import STRINGS
from test_werkzeug_updates import FakeNetz


def alle(wurzel: tk.Misc) -> list:
    gefunden, stapel = [], [wurzel]
    while stapel:
        w = stapel.pop()
        stapel.extend(w.winfo_children())
        gefunden.append(w)
    return gefunden


class OffeneFensterSprachwechselTests(unittest.TestCase):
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
        self.ruhen(0.5)

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")
        self.root.geometry("1600x900+-4000+0")
        self.sprache("de")
        self.addCleanup(self.sprache, "de")

    def test_fenstertitel_wechseln_mit(self) -> None:
        """R10C-2: ``win.title`` ist keine Widget-Option; die Titel offener Fenster blieben in der alten Sprache."""
        fenster = self.app._build_modern_toplevel(self.app._t("settings_dialog.title_bar"), 400, 300)
        self.addCleanup(fenster.destroy)
        eigen = self.app._build_modern_toplevel("Eigener Titel ohne Schluessel", 400, 300)
        self.addCleanup(eigen.destroy)
        for kuerzel in ("en", "fr", "de"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                self.assertEqual(self.app._t("settings_dialog.title_bar"), fenster.title())
                self.assertEqual("Eigener Titel ohne Schluessel", eigen.title())

    def test_engine_texte_wechseln_mit(self) -> None:
        """R10C-1: Abschlusstext und Teilschritt-Vorlagen der laufenden Engine blieben in der Startsprache."""
        engine = self.app.progress_engine
        engine.fertig_text = self.app._t("progress.abgeschlossen")
        engine.teil_texte = self.app._teil_texte()
        engine._status_text = engine.fertig_text
        self.sprache("en")
        self.assertEqual(STRINGS["progress.abgeschlossen"]["en"], engine.fertig_text)
        self.assertEqual(STRINGS["progress.abgeschlossen"]["en"], engine._status_text)
        self.assertEqual(self.app._teil_texte(), engine.teil_texte)
        self.assertNotEqual(STRINGS["progress.teil_seit"]["de"], engine.teil_texte["seit"])

    def test_textvariable_eines_labels(self) -> None:
        """R10C-3: Ein Anzeige-Label mit Textvariable ("Bereit.") bleibt nicht in der alten Sprache stehen."""
        schluessel = next(k for k, e in STRINGS.items()
                          if e["de"] and e["en"] and e["de"] != e["en"] and "{" not in e["de"] and len(e["de"]) > 6)
        var = tk.StringVar(master=self.root, value=STRINGS[schluessel]["de"])
        etikett = tk.Label(self.root, textvariable=var)
        self.addCleanup(etikett.destroy)
        eingabe_var = tk.StringVar(master=self.root, value=STRINGS[schluessel]["de"])
        eingabe = tk.Entry(self.root, textvariable=eingabe_var)
        self.addCleanup(eingabe.destroy)
        uebersetzer = umbeschriften.Uebersetzer(STRINGS, "de", "en", benutzt={schluessel})
        umbeschriften.nachziehen(self.root, uebersetzer)
        self.assertEqual(STRINGS[schluessel]["en"], var.get())
        self.assertEqual(STRINGS[schluessel]["de"], eingabe_var.get(), "Eingaben bleiben unberuehrt")

    def test_geteilte_variable_bleibt_wert(self) -> None:
        """R11: Haengt ein Auswahlfeld an derselben Variable wie ein Anzeige-Label, ist sie ein Wert und wird nicht uebersetzt."""
        schluessel = next(k for k, e in STRINGS.items()
                          if e["de"] and e["en"] and e["de"] != e["en"] and "{" not in e["de"] and len(e["de"]) > 6)
        var = tk.StringVar(master=self.root, value=STRINGS[schluessel]["de"])
        etikett = tk.Label(self.root, textvariable=var)
        auswahl = ttk.Combobox(self.root, textvariable=var, values=(STRINGS[schluessel]["de"],))
        for w in (etikett, auswahl):
            self.addCleanup(w.destroy)
        umbeschriften.nachziehen(self.root, umbeschriften.Uebersetzer(STRINGS, "de", "en", benutzt={schluessel}))
        self.assertEqual(STRINGS[schluessel]["de"], var.get())

    def test_webkit_symbole_nur_deutsch_oder_englisch(self) -> None:
        """R10C-6: Spanisch, Italienisch und Franzoesisch bekamen den deutschen Bildtext."""
        gefragt = []
        with mock.patch.object(self.app, "_webkit_symbol_laden", side_effect=lambda art, sprache: gefragt.append(sprache)):
            self.app._webkit_symbolschilder = {"x": tk.Label(self.root)}
            self.addCleanup(self.app._webkit_symbolschilder["x"].destroy)
            for kuerzel, soll in (("de", "de"), ("en", "en"), ("es", "en"), ("it", "en"), ("fr", "en")):
                self.app._current_language = kuerzel
                self.app._webkit_symbole_setzen()
                self.assertEqual(soll, gefragt[-1], kuerzel)

    def test_updates_fenster_zieht_nach(self) -> None:
        """R10C-5: Gruppen, Status und Knopf des Updates-Fensters blieben in der alten Sprache."""
        wurzel, basis = tempfile.mkdtemp(prefix="uf_w_"), tempfile.mkdtemp(prefix="uf_b_")
        self.addCleanup(shutil.rmtree, wurzel, ignore_errors=True)
        self.addCleanup(shutil.rmtree, basis, ignore_errors=True)
        app = self.app
        app._updates_basis = lambda: basis
        app._mitgeliefert_finden = lambda rel, datei=False: os.path.join(wurzel, rel)
        app._updates_ampr_vorhanden = lambda: []
        app._updates_ampr_ordner = lambda: os.path.join(basis, "AMPR EMU updates")
        for name in ("_updates_basis", "_mitgeliefert_finden", "_updates_ampr_vorhanden", "_updates_ampr_ordner"):
            self.addCleanup(app.__dict__.pop, name, None)
        with mock.patch.object(wu.urllib.request, "urlopen", side_effect=AssertionError("nie ins Netz")) as netz_stub:
            fenster = updates_fenster.oeffnen(app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt, netz=FakeNetz(releases={}),
                                              automatisch=False)
            self.addCleanup(app.__dict__.pop, updates_fenster.FENSTER_ATTRIBUT, None)
            self.addCleanup(lambda: fenster.win.winfo_exists() and fenster.win.destroy())
            self.ruhen(0.5)

            def zeilen() -> list:
                return [tuple(str(v) for v in fenster.liste.item(i, "values")) for i in fenster.liste.get_children()]

            self.assertTrue(zeilen())
            self.sprache("en")
            en = zeilen()
            self.sprache("de")
            de = zeilen()
            self.assertNotEqual(de, en, "Gruppen und Status ziehen mit")
            self.assertIn(app._t("updates.gruppe_payload"), [z[1] for z in de])
            self.assertEqual(app._t("updates.window_title"), fenster.win.title())
            netz_stub.assert_not_called()

    def test_fenster_waechst_nach_sprachwechsel(self) -> None:
        """R10D-1: Labels mit fester Zeichenbreite und die Fenstergroesse blieben die der alten Sprache."""
        import tkinter.font as tkfont

        app = self.app
        schluessel = max((k for k, e in STRINGS.items() if e["de"] and "{" not in e["de"] and len(e["de"]) < 22
                          and len(e["es"]) >= len(e["de"]) + 6 and ":" not in e["de"]),
                         key=lambda k: len(STRINGS[k]["es"]) - len(STRINGS[k]["de"]))
        fenster = app._build_modern_toplevel("T", 300, 200)
        self.addCleanup(fenster.destroy)
        etikett = tk.Label(fenster, text=STRINGS[schluessel]["de"], width=len(STRINGS[schluessel]["de"]),
                           font=(APP.UI_SCHRIFT, APP.pt(10)))
        etikett.pack(padx=4, pady=4)
        self.ruhen(0.6)
        app._t(schluessel)                                   # abgerufen: entscheidet bei gleichlautenden Texten
        self.sprache("es")
        self.ruhen(0.8)
        text = str(etikett.cget("text"))
        self.assertEqual(STRINGS[schluessel]["es"], text)
        breite = tkfont.Font(root=fenster, font=etikett.cget("font")).measure(text)
        self.assertGreaterEqual(etikett.winfo_reqwidth(), breite, "Das Label ist breit genug fuer den neuen Text")

    def test_label_mit_angehaengtem_doppelpunkt(self) -> None:
        """R10D-3: ``self._t(schluessel) + ":"`` fand keinen Schluessel und blieb in der alten Sprache."""
        schluessel = next(k for k, e in STRINGS.items()
                          if e["de"] and e["en"] and e["de"] != e["en"] and "{" not in e["de"] and ":" not in e["de"]
                          and ":" not in e["en"] and len(e["de"]) > 5)
        etikett = tk.Label(self.root, text=STRINGS[schluessel]["de"] + ":")
        self.addCleanup(etikett.destroy)
        umbeschriften.nachziehen(self.root, umbeschriften.Uebersetzer(STRINGS, "de", "en", benutzt={schluessel}))
        self.assertEqual(STRINGS[schluessel]["en"] + ":", str(etikett.cget("text")))

    def test_info_popup_knopf_wird_nicht_gequetscht(self) -> None:
        """R10D-4: Eine lange Statusmeldung drueckte den Knopf "Angefangene Downloads loeschen" zusammen."""
        app = self.app
        fenster = app._build_info_popup()
        self.addCleanup(fenster.destroy)
        self.ruhen(0.5)
        app._patch_status_var.set(" ".join(["Eine sehr lange Statusmeldung, die in mehreren Saetzen erklaert, was passiert ist."] * 4))
        self.ruhen(0.8)
        knopf = next(w for w in alle(fenster) if type(w).__name__ == "Button"
                     and str(w.cget("text")) == app._t("info_popup.teil_loeschen"))
        self.assertGreaterEqual(knopf.winfo_width(), knopf.winfo_reqwidth())
        self.assertTrue(knopf.winfo_viewable())

    def test_einstellungsdialog_auswahlfelder(self) -> None:
        """R10C-4: Auswahlfelder behielten die alte Sprache; der gewaehlte Schluessel bleibt, die Rueckuebersetzung stimmt."""
        app = self.app
        app._show_settings_dialog()
        dlg = [k for k in self.root.winfo_children() if isinstance(k, tk.Toplevel) and k.winfo_exists()][-1]
        self.addCleanup(lambda: dlg.winfo_exists() and dlg.destroy())
        self.ruhen(0.5)

        def felder() -> dict:
            return {w: [str(v) for v in w.values] for w in alle(dlg) if type(w).__name__ == "Combobox"}

        def fw_feld():
            return next(w for w, werte in felder().items() if "9.xx" in werte)

        box = fw_feld()
        keine_de = app._t("konsole_fw.keine")
        box.set(keine_de)
        box.event_generate("<<ComboboxSelected>>")
        self.ruhen(0.2)
        self.assertEqual("keine", str(app._load_setting(app._KONSOLE_FW_SETTING, "")))
        for kuerzel in ("en", "it", "de"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                box = fw_feld()
                self.assertEqual(app._t("konsole_fw.keine"), box.get())
                self.assertIn(app._t("konsole_fw.neuer"), [str(v) for v in box.values])
                self.assertEqual(app._t("settings_dialog.title_bar"), dlg.title())
        # Eine Auswahl nach dem Wechsel speichert den richtigen Schluessel (nicht den Anzeigetext).
        self.sprache("en")
        box = fw_feld()
        box.set(app._t("konsole_fw.neuer"))
        box.event_generate("<<ComboboxSelected>>")
        self.ruhen(0.2)
        self.assertEqual("13", str(app._load_setting(app._KONSOLE_FW_SETTING, "")))
        app._save_setting(app._KONSOLE_FW_SETTING, "")


if __name__ == "__main__":
    unittest.main()
