# -*- coding: utf-8 -*-
"""Kontrast der Designs: Jede Schrift haelt auf ihrer Flaeche 4,5:1 (Gesamtpruefung 28.12.2026).

Bis dahin galt 2,0 als lesbar. Gemessen vor der Aenderung, alle 7 Designs mal 5 Farbschwaechen:

* weisse Schrift auf "Starten" im Design futuristisch 3,27:1, unter dem Zeiger 2,22;
* weisse Schrift auf dem Fehlerknopf 2,99 (futuristisch), auf den tuerkisen Knoepfen bis 2,33;
* "Erfolg" bei Achromatopsie im Design metallisch 1,45, im hellen Design 4,22;
* Nebenschrift im hellen Design 4,25, auf der Titelleiste 3,69;
* gedrueckte Knoepfe der Titelleiste im hellen Design: weiss auf weiss;
* markierter Text im Protokoll der dunklen Designs: weiss auf der hellen Akzentfarbe, 1,53 bis 2,41.

Zwei Ausnahmen blieben damals stehen: "Erfolg" bei Achromatopsie in den Designs futuristisch (3,97) und graphit (4,18).
Seit demselben Tag gibt es keine mehr - der Fehlerknopf ist dort die unterste der drei Helligkeitsstufen.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_kontrast")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek_zeichnen as z    # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

G = APP.PS5ConverterGUI
K = APP.kontrastverhaeltnis
QUELLE = Path(APP.__file__).read_text(encoding="utf-8")
ZIEL = 4.5


def _paletten():
    """Jedes Design mit jeder Farbschwaeche - so, wie das Programm die Palette baut."""
    for design in G._THEMES:
        for form in APP.FARBSCHWAECHEN:
            palette = dict(G._THEMES[design])
            palette.update(G._farbschwaeche_satz(form, design))
            yield design, form, palette


def _gui(design: str = "dunkel", palette: "dict | None" = None):
    gui = G.__new__(G)
    gui._current_language = "de"
    gui._current_theme = design
    gui._COLORS = dict(G._THEMES[design]) if palette is None else palette
    gui.root = mock.Mock()
    return gui


class SchwelleTests(unittest.TestCase):
    def test_die_schwelle_ist_der_wert_fuer_gewoehnliche_schrift(self) -> None:
        self.assertEqual(ZIEL, APP.MINDESTKONTRAST_SCHRIFT)

    def test_jede_schrift_ist_auf_ihrer_flaeche_lesbar(self) -> None:
        geprueft = 0
        for design, form, palette in _paletten():
            for schrift, gruende in APP.SCHRIFTPAARE.items():
                for grund in gruende:
                    with self.subTest(design=design, form=form, schrift=schrift, grund=grund):
                        soll = APP.KONTRAST_GRENZEN.get((design, form, schrift, grund), ZIEL)
                        self.assertGreaterEqual(K(palette[schrift], palette[grund]), soll)
                        geprueft += 1
        self.assertGreaterEqual(geprueft, 7 * 5 * 30, "Die Tabelle der Paare ist geschrumpft.")

    def test_weisse_beschriftung_haelt_auf_jeder_gefuellten_flaeche(self) -> None:
        for design, form, palette in _paletten():
            for flaeche in APP.WEISS_BESCHRIFTET:
                with self.subTest(design=design, form=form, flaeche=flaeche):
                    self.assertGreaterEqual(K("#FFFFFF", palette[flaeche]), ZIEL)

    def test_fehlerknoepfe_sind_mit_ihrer_gewaehlten_schrift_lesbar(self) -> None:
        for design, form, palette in _paletten():
            for flaeche in ("error_btn", "error_btn_hover"):
                with self.subTest(design=design, form=form, flaeche=flaeche):
                    self.assertGreaterEqual(K(APP.lesbare_schrift(palette[flaeche]), palette[flaeche]), ZIEL)

    def test_ohne_farbschwaeche_bleibt_die_schrift_der_fehlerknoepfe_weiss(self) -> None:
        """Die hoehere Schwelle soll kein Design auf schwarze Schrift umstellen - das Rot ist dafuer dunkler geworden."""
        for design, palette in G._THEMES.items():
            for flaeche in ("error_btn", "error_btn_hover"):
                with self.subTest(design=design, flaeche=flaeche):
                    self.assertEqual("#FFFFFF", APP.lesbare_schrift(palette[flaeche]))

    def test_es_gibt_keine_ausnahme_mehr(self) -> None:
        """Wer hier wieder eine eintraegt, hat eine Farbe zu aendern, nicht die Schwelle."""
        self.assertEqual({}, APP.KONTRAST_GRENZEN)

    def test_der_fehlerknopf_liegt_in_zwei_dunklen_designs_zwischen_karte_und_schrift(self) -> None:
        """Achromatopsie: drei Stufen mit je 20 Abstand, und beide Schriftfarben halten 4,5:1 - das geht nur so herum."""
        def hell(farbe: str) -> float:
            return APP.farbabstand(APP.farbe_wie_gesehen(farbe, "achromatopsie"), "#000000")

        for design in ("futuristisch", "graphit"):
            with self.subTest(design=design):
                palette = dict(G._THEMES[design])
                palette.update(G._farbschwaeche_satz("achromatopsie", design))
                stufen = [hell(palette[k]) for k in ("bg_card", "error_btn", "fg_success", "fg_warning")]
                for unten, oben in zip(stufen, stufen[1:]):
                    self.assertGreaterEqual(oben - unten, 20.0, stufen)
                for flaeche in ("error_btn", "error_btn_hover"):
                    self.assertEqual("#FFFFFF", APP.lesbare_schrift(palette[flaeche]))
                for schrift in ("fg_success", "remote_dir", "fg_warning"):
                    self.assertGreaterEqual(K(palette[schrift], palette["bg_card"]), ZIEL)

    def test_die_titelleiste_ist_in_jedem_design_lesbar(self) -> None:
        for design, form, palette in _paletten():
            gui = _gui(design, palette)
            for schluessel in sorted(set(G._TITELLEISTE_SCHRIFTFARBEN.values())):
                with self.subTest(design=design, form=form, schluessel=schluessel):
                    self.assertGreaterEqual(K(gui._titelleisten_schrift(schluessel), palette["header_bg"]), ZIEL)

    def test_die_bedeutung_bleibt_bei_achromatopsie_eine_helligkeitsleiter(self) -> None:
        """Die neuen Werte duerfen die drei Stufen nicht zusammenschieben (Abstand wie in test_farbschwaeche)."""
        for design in G._THEMES:
            with self.subTest(design=design):
                palette = dict(G._THEMES[design])
                palette.update(G._farbschwaeche_satz("achromatopsie", design))
                stufen = sorted(APP.farbe_wie_gesehen(palette[k], "achromatopsie") for k in ("fg_success", "fg_warning", "error_btn"))
                self.assertEqual(3, len(set(stufen)))


class FesteFarbenTests(unittest.TestCase):
    """Fest eingetragene Schriftfarben stehen nur dort, wo ihr Grund in jedem Design dazu passt."""

    def test_gedrueckte_knoepfe_der_titelleiste_tragen_die_hauptschrift(self) -> None:
        self.assertNotRegex(QUELLE, r'activebackground=self\._COLORS\["bg_card"\],\s+activeforeground="white"')
        neu = re.findall(r'activebackground=self\._COLORS\["bg_card"\],\s+activeforeground=self\._COLORS\["fg_primary"\]', QUELLE)
        self.assertGreaterEqual(len(neu), 11)

    def test_weisse_aktivschrift_steht_nur_auf_geprueften_flaechen(self) -> None:
        stellen = [m.start() for m in re.finditer(r'activeforeground="white"', QUELLE)]
        self.assertGreater(len(stellen), 20)
        for stelle in stellen:
            zeile = QUELLE.count("\n", 0, stelle) + 1
            davor = QUELLE[max(0, stelle - 400):stelle]
            flaechen = re.findall(r'activebackground=[\w.]+\["(\w+)"\]', davor)
            with self.subTest(zeile=zeile):
                self.assertTrue(flaechen, "keine Aktivflaeche in derselben Anweisung gefunden")
                self.assertIn(flaechen[-1], APP.WEISS_BESCHRIFTET)

    def test_markierter_text_hat_eine_eigene_schriftfarbe(self) -> None:
        """Ohne Angabe nimmt Tk die Systemfarbe - unter Windows weiss, auf der hellen Akzentfarbe unlesbar."""
        stellen = re.findall(r'selectbackground=[\w.]+\["fg_accent"\](.{0,60})', QUELLE)
        self.assertGreaterEqual(len(stellen), 13)
        for rest in stellen:
            with self.subTest(rest=rest):
                self.assertRegex(rest, r'^,\s*selectforeground=[\w.]+\["bg_(main|card)"\]')
        for design, form, palette in _paletten():
            for grund in ("bg_main", "bg_card"):
                with self.subTest(design=design, form=form, grund=grund):
                    self.assertGreaterEqual(K(palette[grund], palette["fg_accent"]), ZIEL)

    def test_keine_feste_weisse_schrift_auf_der_akzentfarbe(self) -> None:
        self.assertNotRegex(QUELLE, r'activebackground=[\w.]+\["fg_accent"\],\s*activeforeground="white"')
        self.assertNotIn('["hover"], activeforeground="white"', QUELLE)


class LesbareFarbeTests(unittest.TestCase):
    """``lesbare_farbe``: eine Flaechenfarbe, die an einer Stelle als Schrift oder Zeichen dient."""

    def test_das_knopfrot_wird_auf_dunklem_grund_heller_und_bleibt_rot(self) -> None:
        rot, karte = G._THEMES["futuristisch"]["error_btn"], G._THEMES["futuristisch"]["bg_card"]
        self.assertLess(K(rot, karte), ZIEL, "Voraussetzung: als Schrift waere das Knopfrot hier zu schwach.")
        neu = z.lesbare_farbe(rot, karte)
        self.assertGreaterEqual(K(neu, karte), ZIEL)
        self.assertGreater(z.helligkeit(neu), z.helligkeit(rot))
        r, g, b = z.hex_zu_rgb(neu)
        self.assertGreater(r, g)
        self.assertGreater(r, b)

    def test_auf_hellem_grund_wird_abgedunkelt(self) -> None:
        neu = z.lesbare_farbe("#FFD54A", "#FFFFFF")
        self.assertGreaterEqual(K(neu, "#FFFFFF"), ZIEL)
        self.assertLess(z.helligkeit(neu), z.helligkeit("#FFD54A"))

    def test_wer_lesbar_ist_bleibt_unveraendert(self) -> None:
        self.assertEqual("#FFFFFF", z.lesbare_farbe("#FFFFFF", "#101010"))
        self.assertEqual("#336699", z.lesbare_farbe("#336699", "#FFFFFF", mindest=3.0))

    def test_der_mindestwert_wird_auch_im_aeussersten_fall_erreicht(self) -> None:
        for grund in ("#000000", "#FFFFFF", "#777777", "#808080"):
            with self.subTest(grund=grund):
                self.assertGreaterEqual(K(z.lesbare_farbe(grund, grund), grund), ZIEL)

    def test_fehlerfarbe_als_schrift_und_als_zeichen_in_jedem_design(self) -> None:
        for design, form, palette in _paletten():
            for grund in ("bg_card", "bg_main"):
                with self.subTest(design=design, form=form, grund=grund):
                    self.assertGreaterEqual(K(z.lesbare_farbe(palette["error_btn"], palette[grund]), palette[grund]), ZIEL)

    def test_die_zwei_stellen_nutzen_die_hilfe(self) -> None:
        self.assertIn('fg=bibliothek_zeichnen.lesbare_farbe(c[rolle], c["bg_card"], MINDESTKONTRAST_SCHRIFT)', QUELLE)
        meldungen = (PROJEKT / "ps5_validator" / "ui" / "meldungen.py").read_text(encoding="utf-8")
        self.assertIn('bibliothek_zeichnen.lesbare_farbe(c.get(rolle, c["fg_accent"]), c["bg_main"])', meldungen)


class DiagnoseTests(unittest.TestCase):
    def test_die_diagnose_prueft_die_paare_in_jedem_design(self) -> None:
        for design in G._THEMES:
            with self.subTest(design=design):
                zeilen = _gui(design)._diagnose_schriftkontrast()
                self.assertFalse([e for e in zeilen if "ACHTUNG" in e], "\n".join(zeilen))
                self.assertTrue(any("Paare aus Schrift und Fläche" in e and "4.5:1" in e for e in zeilen), "\n".join(zeilen))

    def test_ein_zu_schwaches_paar_wird_genannt(self) -> None:
        themen = {name: dict(palette) for name, palette in G._THEMES.items()}
        themen["dunkel"]["fg_secondary"] = themen["dunkel"]["bg_card"]
        with mock.patch.object(G, "_THEMES", themen):
            zeilen = _gui("dunkel")._diagnose_schriftkontrast()
        self.assertTrue(any("ACHTUNG" in e for e in zeilen), "\n".join(zeilen))
        self.assertTrue(any("fg_secondary auf bg_card nur 1.00:1" in e for e in zeilen), "\n".join(zeilen))

    def test_weisse_schrift_auf_zu_heller_flaeche_wird_genannt(self) -> None:
        themen = {name: dict(palette) for name, palette in G._THEMES.items()}
        themen["dunkel"]["accent_btn"] = "#EEEEEE"
        with mock.patch.object(G, "_THEMES", themen):
            zeilen = _gui("dunkel")._diagnose_schriftkontrast()
        self.assertTrue(any("weiße Schrift auf accent_btn nur" in e for e in zeilen), "\n".join(zeilen))

    def test_bekannte_grenzen_stehen_im_bericht_aber_nicht_als_befund(self) -> None:
        """Ausnahmen gibt es keine mehr; der Weg dafuer bleibt geprueft - mit einer gestellten (dem Stand bis 28.12.2026)."""
        for design in G._THEMES:
            self.assertFalse([e for e in _gui(design)._diagnose_schriftkontrast() if "bekannte Grenze" in e], design)
        saetze = {name: dict(satz) for name, satz in G._FARBSCHWAECHE_ACHROMAT.items()}
        saetze["graphit"]["fg_success"] = "#888F9A"                      # 4,18:1 auf der Karte
        grenzen = {("graphit", "achromatopsie", "fg_success", "bg_card"): 4.1}
        with mock.patch.object(G, "_FARBSCHWAECHE_ACHROMAT", saetze), mock.patch.object(APP, "KONTRAST_GRENZEN", grenzen):
            zeilen = _gui("graphit")._diagnose_schriftkontrast()
        self.assertTrue(any("bekannte Grenze" in e and "fg_success auf bg_card" in e for e in zeilen), "\n".join(zeilen))
        self.assertFalse([e for e in zeilen if "ACHTUNG" in e])

    def test_unter_der_grenze_wird_auch_eine_ausnahme_zum_befund(self) -> None:
        saetze = {name: dict(satz) for name, satz in G._FARBSCHWAECHE_ACHROMAT.items()}
        saetze["graphit"]["fg_success"] = G._THEMES["graphit"]["bg_card"]
        with mock.patch.object(G, "_FARBSCHWAECHE_ACHROMAT", saetze):
            zeilen = _gui("graphit")._diagnose_schriftkontrast()
        self.assertTrue(any("achromatopsie: fg_success auf bg_card nur" in e for e in zeilen), "\n".join(zeilen))


class KnopfTests(unittest.TestCase):
    def test_der_umschalter_der_ansichten_ist_in_jedem_zustand_lesbar(self) -> None:
        for design, form, palette in _paletten():
            u = _gui(design, palette)._umschalter_farben()
            with self.subTest(design=design, form=form):
                self.assertGreaterEqual(K(u["hover_text"], u["hover"]), ZIEL, "unter dem Zeiger")
                self.assertGreaterEqual(K(u["kopf_farbe"], u["bg"]), ZIEL, "Kopfzeile")
                self.assertGreaterEqual(K(u["text"], u["bg"]), ZIEL, "Beschriftung")

    def test_die_titelleiste_zieht_die_gedrueckte_schrift_beim_designwechsel_nach(self) -> None:
        gui = _gui("hell")
        knopf = mock.Mock()
        for name in G._TITELLEISTE_SCHRIFTFARBEN:
            setattr(gui, name, knopf)
        gui._theme_titelleiste_nachziehen()
        gesetzt = [aufruf.kwargs for aufruf in knopf.configure.call_args_list if "activeforeground" in aufruf.kwargs]
        self.assertEqual(len(G._TITELLEISTE_SCHRIFTFARBEN), len(gesetzt))
        for werte in gesetzt:
            self.assertEqual(G._THEMES["hell"]["fg_primary"], werte["activeforeground"])
            self.assertEqual(G._THEMES["hell"]["bg_card"], werte["activebackground"])
            self.assertGreaterEqual(K(werte["activeforeground"], werte["activebackground"]), ZIEL)

    def test_die_fussknoepfe_der_seitenleiste_bekommen_ihre_aktivschrift(self) -> None:
        nachziehen = QUELLE[QUELLE.index("    def _theme_sidebar_fuss_nachziehen"):]
        nachziehen = nachziehen[:nachziehen.index("\n    def ", 10)]
        self.assertIn('activeforeground=c["bg_main"]', nachziehen)
        self.assertIn('activeforeground=u["hover_text"]', nachziehen)

    @unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
    def test_die_kopfzeile_traegt_unter_dem_zeiger_die_aktivschrift(self) -> None:
        """Die gedaempfte Kopfzeile blieb auch auf der Aktivflaeche gedaempft: Grau auf der hellen Akzentfarbe."""
        rahmen = tk.Frame(_WURZEL, bg="#0B0B0E")
        self.addCleanup(rahmen.destroy)
        knopf = APP.RoundedButton(rahmen, text="KONSOLE", kopfzeile="Ansicht", kopf_farbe="#9A9CA6", bg="#1E2633",
                                  fg="#7FB2FF", activebackground="#7FB2FF", activeforeground="#0B0B0E", height=58,
                                  pille=True)

        def schriften() -> dict:
            return {knopf.itemcget(i, "text"): knopf.itemcget(i, "fill").upper()
                    for i in knopf.find_all() if knopf.type(i) == "text"}

        with mock.patch.object(knopf, "winfo_width", return_value=220), \
                mock.patch.object(knopf, "winfo_height", return_value=58):
            knopf._redraw()
            self.assertEqual("#9A9CA6", schriften().get("Ansicht"), "In Ruhe bleibt die Kopfzeile gedaempft.")
            knopf._on_enter()
            self.assertEqual({"Ansicht": "#0B0B0E", "KONSOLE": "#0B0B0E"}, schriften())
            knopf._on_leave()
            self.assertEqual("#9A9CA6", schriften().get("Ansicht"))


if __name__ == "__main__":
    unittest.main()
