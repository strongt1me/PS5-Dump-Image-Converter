# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026 (gp5), Darstellungsbefunde - gemessen an den echten Fenstern in allen fuenf Sprachen.

* G1  Fenster "Ressourcen": Der Knopf "Automatisch installieren" stand hinter seinem Text in der Packreihenfolge und
  wurde in es/fr unter seine Breite gequetscht (fr 199 statt 249 px) - die Beschriftung war angeschnitten.
* G2  Dialog "Kurz nachgefragt" (AMPR EMU): Frage und Erlaeuterungen mit festem Umbruch 620/600 px - bei der
  Mindestbreite 640 in jeder Sprache abgeschnitten.
* G3  Fenster "Credits": Textbloecke mit festem Umbruch 500/620 px - bei Mindestbreite 480 abgeschnitten.
* G4  Einstellungen: Mindestbreite 520 von Hand - Klappliste und "Waehlen ..." gequetscht (braucht 610-650 px).
* G5  Design-Dialog: Mindestbreite 560 von Hand, Hinweis mit festem Umbruch 560 - abgeschnitten.
* R2D-1 Groessenfeld neben dem Balken: ragte bei schmalem Fenster rechts aus der Leiste (Runde 2).
* R2D-2 Statuszeile der Bibliothek: brach nicht um, "Start unklar" mit langem Titel abgeschnitten (Runde 2).
"""
from __future__ import annotations

import sys
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp5_darstellung")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")


def setUpModule() -> None:
    pruefumgebung.umlenken("gp5_darstellung")


class _MitFenster(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Eine Wurzel je Prozess, nie zerstoeren - siehe test_fensterlayout.py.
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


class RessourcenKnopfTests(_MitFenster):
    """G1: Jeder Installieren-Knopf behaelt die Breite seiner Beschriftung, der Text daneben bricht um."""

    def setUp(self) -> None:
        self.root.geometry("800x600+-4000+100")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)

    def _oeffnen(self, sprache: str, breite: int | None = None) -> tk.Toplevel:
        self.app._current_language = sprache
        self.app._show_resources()
        win = self.app._res_win
        self.addCleanup(self._zu)
        if breite:
            win.geometry("%dx%d+-4000+50" % (breite, 700))
        self.ruhen(0.6)
        return win

    def _zu(self) -> None:
        win = getattr(self.app, "_res_win", None)
        try:
            if win is not None:
                win.destroy()
        except tk.TclError:
            pass
        self.app._res_win = None

    def _zeilen(self, win: tk.Toplevel) -> list:
        """(Text, Knopf) je Installieren-Zeile - der Knopf ist ein ``RoundedButton`` mit ``diagnose_wunschmass``."""
        zeilen = []
        rest = [win]
        while rest:
            w = rest.pop()
            rest.extend(w.winfo_children())
            knoepfe = [k for k in w.winfo_children() if callable(getattr(k, "diagnose_wunschmass", None))
                       and k.diagnose_beschriftung() == self.app._t("resources.install_button")]
            texte = [k for k in w.winfo_children() if isinstance(k, tk.Label)]
            if knoepfe and texte:
                zeilen.append((texte[0], knoepfe[0]))
        return zeilen

    def _pruefen(self, win: tk.Toplevel, ort: str) -> None:
        zeilen = self._zeilen(win)
        self.assertGreaterEqual(len(zeilen), 3, ort)
        for text, knopf in zeilen:
            with self.subTest(ort=ort, zeile=text.cget("text")[:30]):
                wunsch_b, _h = knopf.diagnose_wunschmass()
                self.assertGreater(wunsch_b, 0)
                self.assertGreaterEqual(knopf.winfo_width() + 2, wunsch_b,
                                        "Knopf %d px, Beschriftung braucht %d px" % (knopf.winfo_width(), wunsch_b))
                self.assertGreaterEqual(text.winfo_width() + 2, text.winfo_reqwidth(),
                                        "Text %d px breit, braucht %d px" % (text.winfo_width(), text.winfo_reqwidth()))

    def test_in_jeder_sprache_passt_der_knopf(self) -> None:
        for sprache in SPRACHEN:
            win = self._oeffnen(sprache, breite=960)
            self._pruefen(win, sprache)
            self._zu()

    def test_schmales_fenster_bricht_den_text_um_statt_den_knopf_zu_quetschen(self) -> None:
        win = self._oeffnen("fr", breite=620)
        self._pruefen(win, "fr@620")


_TEXTKLASSEN = ("Label", "Button", "Checkbutton", "Radiobutton")


def gekuerzt(top: tk.Misc) -> list[str]:
    """Jedes sichtbare Text-Element unter ``top``, das schmaler oder niedriger ist, als sein Text braucht.

    Bei Knoepfen auf einer Leinwand (``RoundedButton``) zaehlt ``diagnose_wunschmass`` - deren ``reqwidth`` ist die
    vom Packer zugeteilte Breite, nicht der Bedarf der Beschriftung.
    """
    befunde = []
    rest = [top]
    while rest:
        w = rest.pop()
        for kind in w.winfo_children():
            if kind.winfo_toplevel() is top.winfo_toplevel():
                rest.append(kind)
        if w is top or not w.winfo_ismapped():
            continue
        b, h = w.winfo_width(), w.winfo_height()
        if b <= 1 or h <= 1:
            continue
        eigen = getattr(w, "diagnose_wunschmass", None)
        if callable(eigen):
            wb, wh = eigen()
            text = str(w.diagnose_beschriftung() or "")
        elif w.winfo_class() in _TEXTKLASSEN:
            try:
                text = str(w.cget("text") or "")
            except tk.TclError:
                continue
            wb, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        else:
            continue
        if not text.strip():
            continue
        if wb > b + 2 or wh > h + 2:
            befunde.append("%r: %dx%d statt %dx%d" % (text[:40], b, h, wb, wh))
    return befunde


class _BeiMindestgroesse(_MitFenster):
    """Oeffnet ein Fenster in jeder Sprache, zieht es auf seine Mindestgroesse und sucht gekuerzte Texte."""

    def setUp(self) -> None:
        self.root.geometry("1200x800+-4000+100")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)

    def _neues_fenster(self, oeffnen) -> tk.Toplevel:
        vorher = {str(w) for w in self.root.winfo_children()}
        oeffnen()
        self.ruhen(0.5)
        neu = [w for w in self.root.winfo_children()
               if str(w) not in vorher and isinstance(w, tk.Toplevel) and w.winfo_exists()]
        self.assertTrue(neu, "kein neues Fenster")
        return neu[-1]

    def _messen(self, oeffnen, sprache: str) -> list[str]:
        self.app._current_language = sprache
        win = self._neues_fenster(oeffnen)
        try:
            breite, hoehe = win.minsize()
            win.geometry("%dx%d+-4000+50" % (breite, max(hoehe, 700)))
            self.ruhen(0.8)
            self.assertLessEqual(abs(win.winfo_width() - breite), 2, "Fenster nicht auf Mindestbreite")
            return gekuerzt(win)
        finally:
            win.destroy()
            self.ruhen(0.1)

    def _alle_sprachen(self, oeffnen) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertEqual([], self._messen(oeffnen, sprache))


class EntscheidungsdialogTests(_BeiMindestgroesse):
    """G2: Frage, Begruendung und Erlaeuterungen brechen an der Breite um, die der Dialog laesst."""

    def _oeffnen(self) -> None:
        t = self.app._t
        with mock.patch.object(tk.Misc, "wait_window", lambda *_a, **_k: None), \
                mock.patch.object(tk.Misc, "grab_set", lambda *_a, **_k: None):
            self.app._ampr_gen_dialog(
                self.root, t("amprgen.q_offline"), t("amprgen.q_offline_why"),
                [("lokal", t("amprgen.q_offline_local"), t("amprgen.q_offline_local_why")),
                 ("stop", t("amprgen.q_offline_stop"), t("amprgen.q_offline_stop_why"))])

    def test_bei_mindestbreite_in_jeder_sprache_vollstaendig(self) -> None:
        self._alle_sprachen(self._oeffnen)

    def test_breiter_gezogen_waechst_der_umbruch_wieder(self) -> None:
        """Gegenrichtung: Der Umbruch folgt nach oben bis zur Vorgabe, er bleibt nicht auf dem schmalen Wert."""
        self.app._current_language = "de"
        win = self._neues_fenster(self._oeffnen)
        self.addCleanup(win.destroy)
        frage = [w for w in win.winfo_children()
                 if isinstance(w, tk.Label) and w.cget("text") == self.app._t("amprgen.q_offline")][0]
        win.geometry("640x600+-4000+50")
        self.ruhen(0.6)
        schmal = int(float(str(frage.cget("wraplength"))))
        win.geometry("1100x600+-4000+50")
        self.ruhen(0.6)
        self.assertLess(schmal, 620)
        self.assertEqual(620, int(float(str(frage.cget("wraplength")))))


class CreditsTests(_BeiMindestgroesse):
    """G3: Kein Textblock der Credits ist bei Mindestbreite abgeschnitten."""

    def _oeffnen(self) -> None:
        self.app._cred_win = None
        self.app._show_credits()

    def test_bei_mindestbreite_in_jeder_sprache_vollstaendig(self) -> None:
        self._alle_sprachen(self._oeffnen)


class EinstellungenTests(_BeiMindestgroesse):
    """G4: Die Mindestbreite der Einstellungen reicht fuer Knopfzeilen und Klapplisten."""

    def test_bei_mindestbreite_in_jeder_sprache_vollstaendig(self) -> None:
        self._alle_sprachen(self.app._show_settings_dialog)

    def test_untergrenze_bleibt(self) -> None:
        self.app._current_language = "de"
        win = self._neues_fenster(self.app._show_settings_dialog)
        self.addCleanup(win.destroy)
        self.assertGreaterEqual(win.minsize()[0], self.app._EINSTELLUNGEN_MINDESTENS[0])


class DesignDialogTests(_BeiMindestgroesse):
    """G5: Theme-Zeilen und Neustart-Hinweis passen bei Mindestbreite."""

    def test_bei_mindestbreite_in_jeder_sprache_vollstaendig(self) -> None:
        self._alle_sprachen(self.app._show_theme_dialog)


class GroessenfeldTests(_MitFenster):
    """R2D-1/R2S-2: Das Feld neben dem Balken ragte bei schmalem Fenster rechts aus der Leiste (bei Mindestgroesse ganz)."""

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.app.progress.grid()
        self.app.percent_label.grid()
        self.addCleanup(self.app.progress.grid_remove)
        self.addCleanup(self.app.percent_label.grid_remove)
        self.addCleanup(self.app.size_label.config, text="")
        self.ruhen(1.0)                       # der Programmstart leert das Feld noch einmal

    def _messen(self, breite: int, text: str) -> "tuple[int, int, int, bool]":
        self.root.geometry("%dx900+-4000+0" % breite)
        self.app.size_label.config(text=text)
        self.ruhen(0.5)
        self.assertEqual(text, str(self.app.size_label.cget("text")), "der Text blieb nicht stehen")
        self.assertTrue(self.app.size_label.winfo_ismapped(), "das Feld ist nicht zu sehen")
        leiste, feld = self.app.action_bar, self.app.size_label
        rechts_leiste = leiste.winfo_rootx() + leiste.winfo_width()
        rechts_feld = feld.winfo_rootx() + feld.winfo_width()
        return rechts_feld, rechts_leiste, feld.winfo_reqwidth() - feld.winfo_width(), self.app._groessenfeld_unten

    def test_bei_jeder_breite_steht_das_feld_ganz_in_der_leiste(self) -> None:
        muster = self.app._fortschrittstext_muster()
        laengste = max(muster, key=len)
        for breite in (1260, 1400, 1600, 1800, 1920):
            for text in (laengste, muster[0]):
                with self.subTest(breite=breite, text=text[:24]):
                    rechts_feld, rechts_leiste, fehlt, unten = self._messen(breite, text)
                    self.assertLessEqual(rechts_feld, rechts_leiste + 1,
                                         "Feld endet %d px hinter der Leiste" % (rechts_feld - rechts_leiste))
                    self.assertLessEqual(fehlt, 2, "Text %d px breiter als das Feld" % fehlt)
        # Bei Mindestgroesse steht es unten, bei genug Breite wieder neben dem Balken - mit Spalte und Umbruch von vorher.
        self.assertTrue(self._messen(1260, laengste)[3])
        self._messen(1920, laengste)
        leiste = self.app.action_bar
        bedarf = (int(leiste.grid_bbox(2, 0)[0]) + 200 + max(56, self.app.percent_label.winfo_reqwidth() + 15)
                  + self.app._fortschrittstext_breite() + 15)
        self.assertEqual(leiste.winfo_width() < bedarf, self.app._groessenfeld_unten,
                         "Leiste %d px, Bedarf %d px" % (leiste.winfo_width(), bedarf))
        if not self.app._groessenfeld_unten:
            self.assertEqual("4", str(self.app.size_label.grid_info()["column"]))
            self.assertEqual(self.app._fortschrittstext_breite(),
                             int(float(str(self.app.size_label.cget("wraplength")))))


class BibliothekStatuszeileTests(_MitFenster):
    """R2D-2: Die Statuszeile der Bibliothek brach nicht um - "Start unklar" mit langem Titel war rechts abgeschnitten."""

    def _statuslabel(self) -> "tk.Label | None":
        """Die Zeile neben dem Punkt "●" (wie das Messskript des Pruefers R2D)."""
        rest = [self.root]
        while rest:
            w = rest.pop()
            rest.extend(w.winfo_children())
            if isinstance(w, tk.Label) and str(w.cget("text")) == "●" and w.winfo_ismapped():
                for g in w.master.winfo_children():
                    if g is not w and isinstance(g, tk.Label) and str(g.cget("textvariable")):
                        return g
        return None

    def test_lange_meldung_bricht_um(self) -> None:
        from ps5_validator.utils import i18n
        self.root.geometry("1260x800+-4000+0")
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.ruhen(0.8)
        zeile = self._statuslabel()
        self.assertIsNotNone(zeile, "Statuszeile der Bibliothek nicht gefunden")
        for sprache in SPRACHEN:
            for schluessel, werte in (("library.gesperrt_holen_installiert", {}), ("library.ps5_nicht_gefunden", {}),
                                      ("library.ps5_ohne_ftp", {"host": "10.0.0.5", "zustand": "PlayStation 5, eingeschaltet"})):
                with self.subTest(sprache=sprache, schluessel=schluessel):
                    text = i18n.translate(sprache, schluessel, **werte)
                    self.root.setvar(str(zeile.cget("textvariable")), text)
                    self.ruhen(0.2)
                    self.assertLessEqual(zeile.winfo_reqwidth(), zeile.winfo_width() + 2,
                                         "Zeile %d px, Text braucht %d px" % (zeile.winfo_width(),
                                                                              zeile.winfo_reqwidth()))
                    self.assertLessEqual(zeile.winfo_reqheight(), zeile.winfo_height() + 2, "Zeile zu niedrig")


if __name__ == "__main__":
    unittest.main()
