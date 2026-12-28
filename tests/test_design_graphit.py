# -*- coding: utf-8 -*-
"""Die Designs "Ruhig Graphit", "Mitternachtsblau" und "Hell und klar" (Entwuerfe A, B, C; v1.9.79) - und dass die
vier aelteren Designs bleiben, wie sie waren.

Nutzerauftrag (15.10.2026): die Oberflaeche "einheitlich, harmonisch, ruhig, professionell und modern" gestalten, nach
dem Umbau muesse alles "noch so funktionieren wie jetzt". Gewaehlt wurde A, danach auch B und C - alle als
**zusaetzliche** Designs: Wer sie nicht will, waehlt ein anderes; die alten Paletten sind hier mit Pruefsumme
festgehalten.
"""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"

#: Die neuen Designs (Schluessel im Programm) und ihre Namen.
NEUE = {"graphit": "Ruhig Graphit", "mitternacht": "Mitternachtsblau", "klar": "Hell und klar"}

#: SHA-256 von ``json.dumps(palette, sort_keys=True)`` je altem Design, gemessen am 15.10.2026. Aendert jemand mit
#: Absicht eine dieser Paletten, wird die Summe hier nachgezogen - ohne Absicht faellt sie auf.
#: Nachgezogen am 28.12.2026: Schrift- und Knopffarben fuer den Kontrast 4,5:1 (``tests/test_gp7_kontrast.py``).
ALTE_PALETTEN = {
    "futuristisch": "f18c580f38d892436777da62819ca180e46477aaccb3e3edefa5c5e719726d86",
    "dunkel": "055ad66eeceb756953c699af3525e1933d00ebdd0b5b2741d6bb2737dc8cf1d6",
    "hell": "e7fdd42c8dd8213b0d082e996513df160f58557b77c3ff151adef0c99c2fbd8d",
    "metallisch": "0d15b5729ca0d5d64d7368ac8fb5def4a57a5b21b4cf229dbfd6f98c5e0638ca",
}


def _lade_hauptprogramm():
    import importlib.util
    if "hauptprogramm" in sys.modules:
        return sys.modules["hauptprogramm"]
    spec = importlib.util.spec_from_file_location("hauptprogramm", HAUPTDATEI)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["hauptprogramm"] = modul
    spec.loader.exec_module(modul)
    return modul


class PaletteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.haupt = _lade_hauptprogramm()
        cls.klasse = cls.haupt.PS5ConverterGUI

    def test_die_vier_alten_paletten_sind_unveraendert(self) -> None:
        for name, soll in ALTE_PALETTEN.items():
            with self.subTest(design=name):
                roh = json.dumps(self.klasse._THEMES[name], sort_keys=True).encode()
                self.assertEqual(soll, hashlib.sha256(roh).hexdigest(),
                                 "Die Palette von %s hat sich geaendert." % name)

    def test_die_neuen_designs_haben_dieselben_schluessel_wie_die_anderen(self) -> None:
        soll = set(self.klasse._THEMES["metallisch"])
        for name in NEUE:
            with self.subTest(design=name):
                self.assertEqual(soll, set(self.klasse._THEMES[name]))

    def test_die_neuen_designs_sind_zusaetzlich(self) -> None:
        self.assertEqual({"futuristisch", "dunkel", "hell", "metallisch", *NEUE}, set(self.klasse._THEMES))

    def test_die_vorgabe_bleibt_dunkel(self) -> None:
        """Wer nichts waehlt, sieht wie bisher das dunkle Design - "Ruhig Graphit" ist eine Wahl, kein Zwang."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        self.assertIn('self._load_setting_static("theme", "dunkel")', quelle)
        self.assertIn('_THEMES["dunkel"])', quelle)

    def test_ein_unsinniger_typ_faellt_auf_dunkel_zurueck(self) -> None:
        """Gesamtpruefung 01.12.2026 (T9): ``"theme": []`` in der Einstellungsdatei warf beim Start TypeError (``[] in dict``),
        und das Programm startete nicht. Gemessen am echten Block aus ``__init__``, ausgefuehrt mit einer Attrappe."""
        import textwrap
        import types
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        anfang = quelle.index('        _saved_theme = self._load_setting_static("theme", "dunkel")')
        ende = quelle.index("\n", quelle.index("self._current_theme: str = str(_saved_theme)", anfang))
        block = textwrap.dedent(quelle[anfang:ende])
        for wert, soll in (([], "dunkel"), ({"a": 1}, "dunkel"), (7, "dunkel"), ("hell", "hell"), ("gibtsnicht", "dunkel")):
            with self.subTest(wert=wert):
                attrappe = types.SimpleNamespace(_THEMES=self.klasse._THEMES,
                                                 _load_setting_static=lambda _k, _d, w=wert: w)
                exec(block, {"self": attrappe})
                self.assertEqual(soll, attrappe._current_theme)

    def test_farbschwaeche_kennt_die_neuen_designs(self) -> None:
        for satz in (self.klasse._FARBSCHWAECHE_ROTGRUEN, self.klasse._FARBSCHWAECHE_ACHROMAT):
            for name in NEUE:
                with self.subTest(design=name):
                    self.assertIn(name, satz)
                    self.assertEqual(set(satz["dunkel"]), set(satz[name]))

    def test_ein_akzent_und_ruhige_nebenknoepfe(self) -> None:
        """Der Kern von Entwurf A: Der Nebenknopf ist kein Tuerkis mehr, sondern ein Schiefergrau - Gruen ist es nicht."""
        pal = self.klasse._THEMES["graphit"]
        r, g, b = (int(pal["tuerkis_btn"][i:i + 2], 16) for i in (1, 3, 5))
        self.assertLess(abs(g - r), 40, "Der Nebenknopf soll grau-blau sein, nicht tuerkis: %s" % pal["tuerkis_btn"])
        self.assertGreater(b, r)


class RuhigeOberflaecheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.haupt = _lade_hauptprogramm()
        cls.klasse = cls.haupt.PS5ConverterGUI

    def test_die_neuen_designs_sind_ruhig_die_alten_nicht(self) -> None:
        self.assertEqual(frozenset(NEUE), self.klasse._RUHIGE_DESIGNS)

    def test_zwei_designs_schreiben_dunkel(self) -> None:
        """Hell und Hell und klar haben helle Flaechen - dort braucht das Hintergrundbild helle Farben."""
        self.assertEqual(frozenset({"hell", "klar"}), self.klasse._HELLE_DESIGNS)
        for design in self.klasse._THEMES:
            g = self._gui(design)
            with self.subTest(design=design):
                self.assertEqual(design not in ("hell", "klar"), g._design_ist_dunkel())

    def _gui(self, design: str):
        g = self.klasse.__new__(self.klasse)
        g._current_theme = design
        g._COLORS = dict(self.klasse._THEMES[design])
        return g

    def test_die_menueleiste_hat_in_den_neuen_designs_eine_farbe(self) -> None:
        for design in NEUE:
            g = self._gui(design)
            soll = g._COLORS["fg_secondary"]
            for rolle in ("fg_accent", "fg_warning", "fg_success", "fg_secondary"):
                with self.subTest(design=design, rolle=rolle):
                    self.assertEqual(soll, g._titelleisten_schrift(rolle))

    def test_die_menueleiste_bleibt_in_den_alten_designs_bunt(self) -> None:
        for design in ("futuristisch", "dunkel", "hell", "metallisch"):
            g = self._gui(design)
            with self.subTest(design=design):
                for rolle in ("fg_accent", "fg_warning", "fg_success"):
                    self.assertEqual(g._COLORS[rolle], g._titelleisten_schrift(rolle),
                                     "%s/%s: die Leiste hat sich veraendert" % (design, rolle))

    def test_die_leiste_ist_in_den_neuen_designs_lesbar(self) -> None:
        for design in NEUE:
            g = self._gui(design)
            with self.subTest(design=design):
                k = self.haupt.kontrastverhaeltnis(g._titelleisten_schrift("fg_accent"), g._COLORS["header_bg"])
                self.assertGreaterEqual(k, 4.5)

    def test_die_ueberschrift_folgt_dem_design(self) -> None:
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        self.assertIn('foreground=(c["fg_primary"] if getattr(self, "_current_theme", "") in self._RUHIGE_DESIGNS',
                      quelle)

    def test_credits_und_js_loader_nehmen_die_leistenfarbe(self) -> None:
        """Sonst bliebe beim Start CREDITS blau und JS LOADER orange, obwohl das Nachziehen sie vereinheitlicht."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        for name, rolle in (("_btn_credits_title", "fg_accent"), ("_btn_jsloader_title", "fg_warning")):
            with self.subTest(knopf=name):
                self.assertIn('fg=self._titelleisten_schrift("%s"),' % rolle, quelle)
                self.assertIn('%s.config(fg=self._titelleisten_schrift("%s")' % (name, rolle), quelle)

    def test_der_designdialog_listet_das_neue_design(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        for design, name in NEUE.items():
            with self.subTest(design=design):
                self.assertIn('("%s", self._t("theme_dialog.theme_%s_label")' % (design, design), quelle)
                for schluessel in ("theme_dialog.theme_%s_label" % design, "theme_dialog.theme_%s_desc" % design):
                    for sprache in ("de", "en"):
                        self.assertTrue(STRINGS[schluessel][sprache].strip(), "%s/%s fehlt" % (schluessel, sprache))
                self.assertEqual(name, STRINGS["theme_dialog.theme_%s_label" % design]["de"])


if __name__ == "__main__":
    unittest.main()
