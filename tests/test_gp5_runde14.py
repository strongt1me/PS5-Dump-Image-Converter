# -*- coding: utf-8 -*-
"""Gesamtpruefung, Runde 14 (10.12.2026): abgeschnittene Texte in Fenstern, die bis dahin kaum geprueft wurden."""
from __future__ import annotations

import os
import shutil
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
from ps5_validator.ui import pkg_datei_browser, ps4_dump_image, ps5_pkg_fenster
from ps5_validator.utils import anzeige_diagnose as ad
from ps5_validator.utils import pkg_merger
from ps5_validator.utils.i18n import STRINGS
from test_pkg_plattform import cnt_paket, fih_paket

SPRACHEN = ("de", "en", "es", "it", "fr")


def alle(wurzel: tk.Misc):
    for kind in wurzel.winfo_children():
        yield kind
        yield from alle(kind)


def kontrast(widget: tk.Misc, a: str, b: str) -> float:
    def hell(farbe: str) -> float:
        werte = [w / 65535.0 for w in widget.winfo_rgb(farbe)]
        lin = [w / 12.92 if w <= 0.03928 else ((w + 0.055) / 1.055) ** 2.4 for w in werte]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    x, y = sorted((hell(a), hell(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


class FensterTexteTests(unittest.TestCase):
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

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def sprache(self, kuerzel: str) -> None:
        self.app._current_language = kuerzel
        self.app._apply_language()
        self.ruhen(0.4)

    def setUp(self) -> None:
        self.addCleanup(self.sprache, "de")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)

    def neue_fenster(self, aufbau) -> "list[tk.Toplevel]":
        vorher = {w for w in alle(self.root) if isinstance(w, tk.Toplevel)}
        aufbau()
        self.ruhen(0.8)
        neu = [w for w in alle(self.root) if isinstance(w, tk.Toplevel) and w not in vorher]
        for w in neu:
            self.addCleanup(lambda w=w: w.winfo_exists() and w.destroy())
        return neu

    def kopfbreite(self, baum: ttk.Treeview, spalte: str) -> int:
        stil = str(baum.cget("style") or "Treeview")
        schrift = tkfont.Font(root=baum, font=ttk.Style(baum).lookup(stil + ".Heading", "font") or "TkHeadingFont")
        return schrift.measure(str(baum.heading(spalte, "text")))

    def spalten_pruefen(self, baum: ttk.Treeview) -> None:
        for spalte in baum.cget("columns"):
            self.assertGreaterEqual(int(baum.column(spalte, "width")), self.kopfbreite(baum, spalte) + 10,
                                    "%s: %r" % (spalte, baum.heading(spalte, "text")))

    # -- R14D-1 ------------------------------------------------------------------------------------------------
    def test_der_infoknopf_der_bibliothek_zeigt_seinen_text_ganz(self) -> None:
        einstellungen = {"library_scan_folders": [], "library_quelle": "pc", "library_ansicht": "liste"}
        echt = self.app._load_setting
        with mock.patch.object(self.app, "_load_setting", side_effect=lambda k, v=None: einstellungen.get(k, echt(k, v))), \
                mock.patch.object(self.app, "_save_setting"):
            self.addCleanup(self.app._ansicht_setzen, "umwandeln")
            self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
            for kuerzel in ("es", "fr"):
                with self.subTest(sprache=kuerzel):
                    self.sprache(kuerzel)
                    self.app._ansicht_setzen("konsole")
                    self.app._konsole_seite_setzen("bibliothek")
                    self.ruhen(0.6)
                    knopf = self.app._bibliothek["streifen_knoepfe"]["info"]
                    self.assertEqual(self.app._t("library.karte_info"), knopf.itemcget(knopf._knopf.text, "text"))

    def test_der_franzoesische_kartentext_ist_nicht_laenger_als_der_spanische(self) -> None:
        """Auf den Kacheln stand franzoesisch "Informations et..." - der spanische Text passt dort."""
        z = self.app._bibliothek_zeichner()
        self.assertLessEqual(z.messen("knopf", STRINGS["library.karte_info"]["fr"]),
                             z.messen("knopf", STRINGS["library.karte_info"]["es"]))

    # -- R14D-2 ------------------------------------------------------------------------------------------------
    def test_ps4_spieleliste_schneidet_titel_id_und_version_nicht_ab(self) -> None:
        ordner = tempfile.mkdtemp(prefix="gp5r14_")
        self.addCleanup(shutil.rmtree, ordner, ignore_errors=True)
        self.addCleanup(self.app._pkg_fpkg_seite_verbergen)
        self.app._ansicht_setzen("umwandeln")
        self.app._show_pkg_fpkg_seite()
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.app._pkg_fpkg_seite.quelle_waehlen([cnt_paket(os.path.join(ordner, "Spiel_CUSA00001.pkg"))])
        self.ruhen(1.0)
        baum = getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT).liste
        baum.delete(*baum.get_children())
        zellen = tkfont.Font(root=baum, font=ttk.Style(baum).lookup(str(baum.cget("style") or "Treeview"), "font")
                             or "TkDefaultFont")
        baum.insert("", "end", values=("CUSA00000", "PS4", "Ein Spiel mit einem ziemlich langen Namen", "01.00", "Spiel + Update"))
        for breite in (1920, 1260, 1700, 1260):
            self.root.state("normal")
            self.root.geometry("%dx900+0+0" % breite)
            self.ruhen(0.6)
            with self.subTest(breite=breite):
                self.assertGreaterEqual(int(baum.column("title_id", "width")), zellen.measure("CUSA00000") + 10)
                self.assertGreaterEqual(int(baum.column("version", "width")), self.kopfbreite(baum, "version") + 10)
                summe = sum(int(baum.column(s, "width")) for s in baum.cget("columns"))
                self.assertLessEqual(summe, baum.winfo_width() + 2, "nichts ragt rechts hinaus")

    # -- R14D-3 ------------------------------------------------------------------------------------------------
    def test_die_spaltenkoepfe_der_paketliste_passen_auch_bei_mindestgroesse(self) -> None:
        saetze = [pkg_merger.SplitSet("Spiel_PPSA00001", numbered={1: "a_1.pkg"}),
                  pkg_merger.SplitSet("Anderes_PPSA00002", numbered={0: "b_0.pkg", 1: "b_1.pkg"}, meta="b_sc.pkg")]
        for kuerzel in SPRACHEN:
            with self.subTest(sprache=kuerzel):
                self.sprache(kuerzel)
                fenster = self.neue_fenster(lambda: self.app._render_pkg_merger_window("C:/x", saetze, []))
                self.assertTrue(fenster)
                win = fenster[0]
                baum = next(w for w in alle(win) if isinstance(w, ttk.Treeview))
                win.geometry("%dx%d" % tuple(win.minsize()))
                self.ruhen(0.6)
                self.spalten_pruefen(baum)
                zellen = tkfont.Font(root=baum, font=ttk.Style(baum).lookup(str(baum.cget("style") or "Treeview"), "font")
                                     or "TkDefaultFont")
                for zeile in baum.get_children():
                    self.assertGreaterEqual(int(baum.column("status", "width")), zellen.measure(baum.set(zeile, "status")) + 8)
                summe = sum(int(baum.column(s, "width")) for s in baum.cget("columns"))
                self.assertLessEqual(summe, baum.winfo_width() + 2, "bei Mindestgroesse ragt nichts hinaus")
                win.destroy()

    def test_die_spaltenkoepfe_der_downloads_passen(self) -> None:
        for kuerzel in SPRACHEN:
            with self.subTest(sprache=kuerzel):
                self.sprache(kuerzel)
                fenster = self.neue_fenster(self.app._show_downloads_manager)
                self.assertTrue(fenster)
                self.spalten_pruefen(self.app._downloads_tree)
                fenster[0].destroy()
                self.app._downloads_win = None

    # -- R15 ------------------------------------------------------------------------------------------------------
    def test_spaltenkoepfe_passen_auch_nach_einem_sprachwechsel_bei_offenem_fenster(self) -> None:
        saetze = [pkg_merger.SplitSet("Spiel_PPSA00001", numbered={1: "a_1.pkg"})]
        for name, aufbau in (("Paketliste", lambda: self.app._render_pkg_merger_window("C:/x", saetze, [])),
                             ("Downloads", self.app._show_downloads_manager)):
            with self.subTest(fenster=name):
                self.sprache("de")
                fenster = self.neue_fenster(aufbau)
                win = fenster[0]
                baum = next(w for w in alle(win) if isinstance(w, ttk.Treeview))
                for groesse in ("%dx%d" % tuple(win.minsize()), win.geometry().split("+")[0]):
                    win.geometry(groesse)
                    self.ruhen(0.4)
                    for kuerzel in ("de", "fr", "it", "es", "en"):
                        self.sprache(kuerzel)
                        with self.subTest(groesse=groesse, sprache=kuerzel):
                            self.spalten_pruefen(baum)
                            summe = sum(int(baum.column(s, "width")) for s in ("#0",) + tuple(baum.cget("columns"))
                                        if s != "#0" or "tree" in str(baum.cget("show")))
                            self.assertLessEqual(summe, baum.winfo_width() + 2, "nichts ragt rechts hinaus")
                win.destroy()
                self.app._downloads_win = None

    def test_sendedialog_ps4_zeigt_nach_dem_umschalten_auf_rpi_alle_knoepfe(self) -> None:
        ordner = tempfile.mkdtemp(prefix="gp5r15_")
        self.addCleanup(shutil.rmtree, ordner, ignore_errors=True)
        self.addCleanup(self.app._pkg_fpkg_seite_verbergen)
        self.app._ansicht_setzen("umwandeln")
        self.app._show_pkg_fpkg_seite()
        with mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"):
            self.app._pkg_fpkg_seite.quelle_waehlen([cnt_paket(os.path.join(ordner, "Spiel_CUSA00001.pkg"))])
        self.ruhen(0.6)
        f = getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT)
        paket = types.SimpleNamespace(pfad=os.path.join(ordner, "Spiel_CUSA00001.pkg"), groesse=0)
        spiel = types.SimpleNamespace(dump_ordner="", title_id="CUSA00001", groesse=lambda: 0,
                                      pakete=lambda mit_zusaetzen=True: [paket])
        einstellungen = {ps4_dump_image.EINST_OTA_ART: ps4_dump_image.ART_DPI}
        for kuerzel in ("es", "fr"):
            with self.subTest(sprache=kuerzel):
                self.sprache(kuerzel)
                with mock.patch.object(f, "_frei", return_value=True), \
                        mock.patch.object(f, "_gewaehlt", return_value=[spiel]), \
                        mock.patch.object(f, "_basen_klaeren", return_value=True), \
                        mock.patch.object(f, "_merken"), \
                        mock.patch.object(f, "_einstellung", side_effect=lambda k, v="": einstellungen.get(k, v)):
                    fenster = self.neue_fenster(f._senden)
                self.assertTrue(fenster)
                dlg = fenster[0]
                rpi = next(w for w in alle(dlg) if "radio" in type(w).__name__.lower()
                           and w.cget("text") == self.app._t("ps4ota.ota_art_rpi"))
                rpi.invoke()
                self.ruhen(0.6)
                knoepfe = [w for w in alle(dlg) if isinstance(w, tk.Widget) and w.winfo_ismapped()
                           and "button" in type(w).__name__.lower()]
                self.assertGreaterEqual(len(knoepfe), 3)
                for knopf in knoepfe:
                    self.assertGreaterEqual(knopf.winfo_height(), knopf.winfo_reqheight() - 1, type(knopf).__name__)
                felder = [w for w in alle(dlg) if isinstance(w, (tk.Entry, ttk.Entry)) and w.winfo_manager()]
                for feld in felder:
                    self.assertGreater(feld.winfo_width(), 1)
                dlg.destroy()

    def test_die_kurzinfo_verschwindet_beim_verlassen_und_beim_rollen(self) -> None:
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.root.geometry("1260x700+0+0")
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("uebersicht")
        self.ruhen(1.0)
        tabelle = self.app._konsole_tafel_tabelle
        kurz = self.app._konsole_tafel_kurzinfo
        self.addCleanup(kurz._hide)
        tabelle.yview_moveto(0)
        self.ruhen(0.3)

        def zeigen() -> None:
            zeile = next(z for z in tabelle.get_children() if tabelle.bbox(z))
            x, y, _b, h = tabelle.bbox(zeile)
            tabelle.event_generate("<Leave>")
            tabelle.event_generate("<Motion>", x=x + 5, y=y + h // 2)
            self.ruhen(0.1)
            self.assertTrue(kurz.text)
            kurz._cancel_schedule()
            kurz._show()
            self.assertIsNotNone(kurz._tip_window)

        zeigen()
        tabelle.event_generate("<Leave>")
        kurz._show()
        self.assertIsNone(kurz._tip_window, "nach dem Verlassen bleibt keine alte Zeile gemerkt")
        zeigen()
        tabelle.yview_scroll(3, "units")
        self.ruhen(0.3)
        self.assertIsNone(kurz._tip_window, "nach dem Rollen steht keine Kurzinfo der alten Zeile")
        kurz._show()
        self.assertIsNone(kurz._tip_window)

    # -- R16 ------------------------------------------------------------------------------------------------------
    def texte(self, fenster: tk.Misc) -> "list[str]":
        werte = []
        for w in alle(fenster):
            if "combobox" in type(w).__name__.lower():      # der gewaehlte Wert, z. B. "automatisch (1920 x 1080)"
                werte.append(str(w.get()))
                continue
            try:
                text = str(w.cget("text"))
            except (tk.TclError, ValueError, AttributeError, KeyError):
                continue
            try:
                name = str(w.cget("textvariable"))
                if name:
                    text = str(w.getvar(name))
            except (tk.TclError, ValueError, AttributeError, KeyError):
                pass
            if text.strip():
                werte.append(text)
        return sorted(werte)

    def vergleich_mit_frisch_geoeffnet(self, oeffnen, merker: str) -> None:
        """Fenster in DE oeffnen, Sprache wechseln: Es zeigt dieselben Texte wie ein frisch geoeffnetes."""
        def holen() -> tk.Toplevel:
            setattr(self.app, merker, None)
            fenster = self.neue_fenster(oeffnen)
            self.assertTrue(fenster, "kein Fenster")
            self.ruhen(0.6)
            return fenster[0]

        def zu(fenster) -> None:
            if fenster.winfo_exists():
                fenster.destroy()
            setattr(self.app, merker, None)

        for kuerzel in ("fr", "en"):
            with self.subTest(sprache=kuerzel):
                self.sprache("de")
                offen = holen()
                self.sprache(kuerzel)
                nachgezogen = self.texte(offen)
                zu(offen)
                frisch_fenster = holen()
                frisch = self.texte(frisch_fenster)
                zu(frisch_fenster)
                # Ein gleichbedeutendes Wort der neuen Sprache ("Supprimer" statt "Retirer") ist kein Rest der alten.
                neue_sprache = {eintrag.get(kuerzel) for eintrag in STRINGS.values()}
                self.assertEqual([], sorted(set(nachgezogen) - set(frisch) - neue_sprache),
                                 "in der alten Sprache stehengeblieben")

    def test_credits_wechseln_die_sprache_ganz(self) -> None:
        self.vergleich_mit_frisch_geoeffnet(self.app._show_credits, "_cred_win")

    def test_ressourcen_wechseln_die_sprache_ganz(self) -> None:
        self.vergleich_mit_frisch_geoeffnet(self.app._show_resources, "_res_win")

    def test_ressourcen_text_neben_den_knoepfen_bricht_nach_dem_sprachwechsel_neu_um(self) -> None:
        self.sprache("en")
        self.app._res_win = None
        fenster = self.neue_fenster(self.app._show_resources)[0]
        self.addCleanup(setattr, self.app, "_res_win", None)
        fenster.geometry("960x840")
        self.ruhen(0.6)
        for kuerzel in ("fr", "es", "de", "it", "en", "es"):
            self.sprache(kuerzel)
            texte = [w for w in alle(fenster) if isinstance(w, tk.Label)
                     and str(w.cget("text"))[:4] in ("19. ", "20. ", "21. ")]
            self.assertEqual(3, len(texte))
            for text in texte:
                with self.subTest(sprache=kuerzel, eintrag=str(text.cget("text"))[:2]):
                    self.assertLessEqual(text.winfo_reqwidth(), text.winfo_width() + 1, "rechts abgeschnitten")
        fenster.destroy()

    def test_y2jb_loader_wechselt_die_sprache_ganz(self) -> None:
        self.vergleich_mit_frisch_geoeffnet(self.app._show_js_loader, "_js_loader_win")

    def test_laufender_log_server_behaelt_beim_sprachwechsel_seine_beschriftung(self) -> None:
        self.sprache("de")
        self.app._js_loader_win = None
        fenster = self.neue_fenster(self.app._show_js_loader)[0]
        start = self.app._t("jsloader.start_logserver_button", port=self.app._JS_LOGSERVER_PORT)
        knopf = next(w for w in alle(fenster) if "button" in type(w).__name__.lower() and w.cget("text") == start)
        with mock.patch("http.server.ThreadingHTTPServer"):      # kein echter Port
            knopf.invoke()
            self.ruhen(0.3)
            self.sprache("fr")
            self.assertEqual(self.app._t("jsloader.stop_logserver_button", port=self.app._JS_LOGSERVER_PORT),
                             knopf.cget("text"))
            knopf.invoke()
            self.ruhen(0.3)
        self.assertEqual(self.app._t("jsloader.start_logserver_button", port=self.app._JS_LOGSERVER_PORT),
                         knopf.cget("text"))
        fenster.destroy()
        self.app._js_loader_win = None

    def test_einstellungen_wechseln_die_sprache_ganz(self) -> None:
        with mock.patch.object(self.app, "_save_setting"):
            self.vergleich_mit_frisch_geoeffnet(self.app._show_settings_dialog, "_einstellungen_dialog")

    # -- R14D-4 ------------------------------------------------------------------------------------------------
    def test_diagnose_zaehlt_verdeckte_unterseiten_nicht_mit(self) -> None:
        paket_ordner = tempfile.mkdtemp(prefix="gp5r14_")
        self.addCleanup(shutil.rmtree, paket_ordner, ignore_errors=True)
        self.addCleanup(self.app._pkg_fpkg_seite_verbergen)
        self.app._ansicht_setzen("umwandeln")
        self.app._show_pkg_fpkg_seite()
        seite = getattr(self.app, "_pkg_fpkg_seite")
        seite.quelle_waehlen([fih_paket(os.path.join(paket_ordner, "Spiel_PPSA00001.pkg"))])
        self.ruhen(1.5)
        f = getattr(self.app, ps5_pkg_fenster.FENSTER_ATTRIBUT)
        with mock.patch.object(self.app, "_diagnose_widget_name", side_effect=str):
            namen = [fl.name for fl in self.app._diagnose_flaechen_sammeln()]
        self.assertTrue([n for n in namen if n.startswith(str(f.seiten["umwandeln"]))], "die sichtbare Seite zaehlt")
        for verdeckt in ("extras", "bibliothek"):
            self.assertEqual([], [n for n in namen if n.startswith(str(f.seiten[verdeckt]))], verdeckt)

    def test_256_bilder_sind_keine_warnung(self) -> None:
        self.assertGreater(ad.TK_BILDER_GRENZE, 256)

    # -- R14D-5 ------------------------------------------------------------------------------------------------
    def test_die_kurzinfo_der_dienstetabelle_nennt_den_ganzen_zweck(self) -> None:
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.sprache("fr")
        self.root.geometry("1260x900+0+0")
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("uebersicht")
        self.ruhen(1.0)
        tabelle = self.app._konsole_tafel_tabelle
        zeile = tabelle.get_children()[1]
        tabelle.see(zeile)
        self.ruhen(0.3)
        x, y, _b, h = tabelle.bbox(zeile)
        tabelle.event_generate("<Motion>", x=x + 5, y=y + h // 2)
        self.ruhen(0.1)
        kurz = self.app._konsole_tafel_kurzinfo
        self.assertEqual(tabelle.set(zeile, "zweck"), kurz.text)
        self.assertTrue(kurz.text)
        kurz._cancel_schedule()
        kurz._show()
        self.addCleanup(kurz._hide)
        self.ruhen(0.2)
        texte = [str(w.cget("text")) for w in alle(kurz._tip_window) if w.winfo_class() == "Label"]
        self.assertEqual([tabelle.set(zeile, "zweck")], texte)

    # -- R14D-6 ------------------------------------------------------------------------------------------------
    def test_der_entpacken_knopf_ist_in_jedem_zustand_lesbar(self) -> None:
        g = types.SimpleNamespace(c=self.app._COLORS, F=APP.UI_SCHRIFT, pt=APP.pt, t=self.app._t,
                                  _arbeitsordner=tempfile.gettempdir)
        with mock.patch.object(pkg_datei_browser.threading, "Thread"):
            eltern = tk.Toplevel(self.root)
            self.addCleanup(eltern.destroy)
            browser = pkg_datei_browser.PkgDateiBrowser(eltern, g, "werkzeug", "C:/x/Spiel.pkg")
        self.addCleanup(browser.win.destroy)
        knopf = browser._btn_auswahl
        for zustand, frei in (("vor dem Laden", None), ("freigegeben", True), ("wieder gesperrt", False)):
            with self.subTest(zustand=zustand):
                if frei is not None:
                    browser._auswahl_knopf(frei)
                gesperrt = str(knopf.cget("state")) == "disabled"
                farbe = str(knopf.cget("disabledforeground" if gesperrt else "fg"))
                self.assertGreaterEqual(kontrast(knopf, farbe, str(knopf.cget("bg"))), 3.0)
        stil = ttk.Style(browser.win)
        for zustand, farbe in stil.map("PkgBrowser.Treeview", "foreground"):
            grund = dict((z, f) for z, f in stil.map("PkgBrowser.Treeview", "background"))[zustand]
            self.assertGreaterEqual(kontrast(knopf, str(farbe), str(grund)), 3.0, "markierte Zeile")


if __name__ == "__main__":
    unittest.main()
