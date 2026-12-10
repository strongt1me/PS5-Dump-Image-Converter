# -*- coding: utf-8 -*-
"""Gesamtpruefung 09.12.2026, neunte Runde: Sprachwechsel bei offenen Dialogen und waehrend eines Laufs."""
from __future__ import annotations

import time
import tkinter as tk
import unittest
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.ui import ampr_seite, ps4_dump_image, ps5_pkg_fenster
from ps5_validator.ui import ps5_pkg_optionen as optionen_ui
from ps5_validator.utils import ps4pkg_bibliothek as bib
from ps5_validator.utils import ps5_pkg_optionen as opt
from ps5_validator.utils import ps5_pkg_werkzeug as wz


def alle(wurzel: tk.Misc) -> list:
    gefunden, stapel = [], [wurzel]
    while stapel:
        w = stapel.pop()
        stapel.extend(w.winfo_children())
        gefunden.append(w)
    return gefunden


class SprachwechselMitOffenemTests(unittest.TestCase):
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

    def pkg_seite(self):
        self.app._set_mode_from_sidebar("pkg_fpkg")
        self.addCleanup(self.app._set_mode_from_sidebar, "pack_folder")
        self.app._show_pkg_fpkg_seite()
        self.ruhen(1.0)
        return self.app._pkg_fpkg_seite

    def test_optionen_dialog_behaelt_die_wahl(self) -> None:
        """R9C-1: Speichern nach dem Sprachwechsel stellte Stufe, Aktion und Sortierung still auf die Vorgaben."""
        bereich = self.pkg_seite().fpkg_zeigen()
        dialog = optionen_ui.oeffnen(bereich)
        self.addCleanup(dialog.schliessen)
        self.ruhen(0.5)
        dialog.sort_var.set(dialog._sortierungen()["groesse"])
        dialog.aktion_var.set(dialog._aktionen()["pruefen"])
        dialog.forge_kraken_var.set(dialog._forge_stufen()["stored"])
        for kuerzel in ("en", "es", "de"):
            self.sprache(kuerzel)
            werte = dialog.werte_aus_feldern()
            with self.subTest(sprache=kuerzel):
                self.assertEqual(("groesse", "pruefen", "stored"),
                                 (werte[opt.SORTIERUNG], werte[opt.AKTION], werte[opt.FORGE_KRAKEN]))
                self.assertEqual(dialog._sortierungen()["groesse"], dialog.sort_var.get())
                self.assertEqual(list(dialog._aktionen().values()), [str(w) for w in dialog.aktion_box.values])
                self.assertEqual(self.app._t("ps5pkg.opt_window_title"), dialog.win.title())

    def test_sendedialog_automatisch(self) -> None:
        """R9C-2: Nach dem Sprachwechsel ging das Wort "automatisch" als PC-Adresse hinaus."""
        bereich = self.pkg_seite().pkg_zeigen()
        self.ruhen(0.5)

        def leeren():
            bereich.pakete = []
            bereich._gruppieren()

        self.addCleanup(leeren)
        bereich.pakete = [bib.PkgEintrag(pfad="E:/a.pkg", lesbar=True, title_id="CUSA00001", titel="Spiel",
                                         typ=bib.TYP_BASIS, app_ver="01.00", groesse=1000)]
        bereich._gruppieren()
        bereich.liste.selection_set("CUSA00001")
        bereich._merken(ps4_dump_image.EINST_IP, "192.0.2.10")             # Beispieladresse, nichts geht ins Netz
        bereich._merken(ps4_dump_image.EINST_OTA_ART, ps4_dump_image.ART_RPI)
        self.addCleanup(bereich._merken, ps4_dump_image.EINST_IP, "")
        vorher = set(self.root.winfo_children())
        with mock.patch.object(ps4_dump_image.ota, "lokale_adressen", return_value=["192.0.2.1"]):
            bereich._senden()
        self.ruhen(0.5)
        dialoge = [w for w in set(self.root.winfo_children()) - vorher if isinstance(w, tk.Toplevel)]
        self.assertEqual(1, len(dialoge))
        dlg = dialoge[0]
        self.addCleanup(lambda: dlg.winfo_exists() and dlg.destroy())
        self.sprache("es")
        self.assertEqual(self.app._t("ps4dib.btn_senden"), dlg.title())
        felder = [w for w in alle(dlg) if hasattr(w, "values") and w.winfo_class() != "TCombobox"]
        werte = [str(v) for f in felder for v in f.values]
        self.assertIn(self.app._t("ps4ota.ota_pc_auto"), werte)
        knopf = next(w for w in alle(dlg) if self._text(w) == self.app._t("ps4ota.ota_senden"))
        gesendet, auftraege = {}, []
        with mock.patch.object(ps4_dump_image.messagebox, "askyesno", return_value=True), \
                mock.patch.object(bereich.warteschlange, "hinzufuegen",
                                  side_effect=lambda *a, **k: auftraege.append(a[2])), \
                mock.patch.object(ps4_dump_image.au, "arbeit_ota_rpi",
                                  side_effect=lambda *a, **k: gesendet.update(k)):
            knopf.invoke()
            auftraege[0](None)
        self.assertEqual("", gesendet["eigene_ip"])

    @staticmethod
    def _text(widget) -> str:
        try:
            return str(widget.cget("text"))
        except (tk.TclError, ValueError, AttributeError, KeyError):
            return ""

    def test_ps5_eigenschaften_plakette_und_menue(self) -> None:
        """R9C-3 und R9C-5: Eigenschaften, Plakette und Rechtsklickmenue blieben in der alten Sprache."""
        bereich = self.pkg_seite().fpkg_zeigen()
        self.ruhen(0.5)
        info = wz.PaketInfo(pfad="E:/Spiel.exfat", titel="Spiel", title_id="PPSA01234", groesse=1000,
                            typ=wz.TYP_ABBILD, abbild="exfat")

        def zeilen() -> list:
            return [tuple(str(v) for v in bereich.tech.item(i, "values")) for i in bereich.tech.get_children()]

        def soll() -> list:
            return [(str(a), str(b)) for a, b in ps5_pkg_fenster.uebersicht(info, bereich.t, bereich._fmt)]

        def leeren():
            bereich.aktuell = None
            bereich.tech.delete(*bereich.tech.get_children())
            bereich.paket_typ.configure(text="")
            bereich.paket_pfad.configure(text="")

        self.addCleanup(leeren)
        bereich.aktuell = info
        bereich.tech.delete(*bereich.tech.get_children())
        for werte in soll():
            bereich.tech.insert("", "end", values=werte)
        bereich.paket_typ.configure(text=bereich.t("ps5pkg.badge_image", art="EXFAT"))
        deutsch = zeilen()
        for kuerzel in ("en", "fr", "de"):
            self.sprache(kuerzel)
            with self.subTest(sprache=kuerzel):
                self.assertEqual(soll(), zeilen())
                self.assertEqual(bereich.t("ps5pkg.badge_image", art="EXFAT"), str(bereich.paket_typ.cget("text")))
                menue = bereich.protokoll_menue
                self.assertEqual(self.app._t("context.copy"), menue.entrycget(0, "label"))
                self.assertEqual(self.app._t("ps5pkg.open_output"), menue.entrycget(3, "label"))
                self.assertEqual(self.app._t("ps5pkg.nav_options"),
                                 menue.entrycget(bereich._menue_eintraege["optionen"], "label"))
        self.assertEqual(deutsch, zeilen())

    def test_ampr_ablauftexte(self) -> None:
        """R9C-4: "Gilt für", "Nicht für" und die Erklaerung blieben in der alten Sprache."""
        sm_gen = ampr_seite.sm_gen
        ampr_seite.zeigen(self.app)
        self.ruhen(0.5)
        seite = ampr_seite.seite(self.app)
        self.addCleanup(seite.zeigen_auswahl)
        seite.zeigen_ablauf(sm_gen.NEU, starten=False)
        self.ruhen(0.3)
        for kuerzel in ("en", "it", "de"):
            self.sprache(kuerzel)
            p = sm_gen.profil(sm_gen.NEU, texte=self.app._smgen_texte())
            with self.subTest(sprache=kuerzel):
                self.assertEqual(self.app._t("amprgen.applies", value=p["gilt_fuer"]), str(seite.gilt_label.cget("text")))
                self.assertEqual(self.app._t("amprgen.not_for", value=p["nicht_fuer"]),
                                 str(seite.nicht_label.cget("text")))
                self.assertEqual(self.app._t("amprgen.what_happens_text",
                                             folder=sm_gen.ablageordner(sm_gen.NEU, sm_gen.ORT_BACKPORT)),
                                 str(seite.was_label.cget("text")))

    def test_sprachwechsel_waehrend_eines_laufs(self) -> None:
        """R9C-6: Der Wechsel leerte die Spiel-Infos und schrieb die Aufgabenbeschreibung in die Statuszeile."""
        app = self.app
        app._set_mode_from_sidebar("pack_folder")
        self.ruhen(0.5)
        variablen = list(app._meta_labels.values())
        self.assertTrue(variablen)
        self.addCleanup(app._set_mode_from_sidebar, "pack_folder")
        self.addCleanup(setattr, app, "_deferred_meta_src", "")
        self.addCleanup(setattr, app, "is_running", False)
        app.is_running = True
        for i, var in enumerate(variablen):
            var.set("Wert %d" % i)
        app.status_label.config(text="Komprimiere … 42 %")
        self.sprache("en")
        self.assertEqual(["Wert %d" % i for i in range(len(variablen))], [v.get() for v in variablen])
        self.assertEqual("Komprimiere … 42 %", str(app.status_label.cget("text")))


if __name__ == "__main__":
    unittest.main()
