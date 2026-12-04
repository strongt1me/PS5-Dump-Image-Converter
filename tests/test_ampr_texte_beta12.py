# -*- coding: utf-8 -*-
"""AMPR-Meldungen nennen bei ShadowMount+ ab 1.7beta12 die richtige Datei (Nutzerwunsch 16.11.2026).

Ab 1.7beta12 (Format 2) stehen Einstellungen je Spiel (``fakelib_exclude``, ``fakelib_mode``, ``global_fakelib_exclude`` ...) in der
``profiles.ini``, die Vorgaben fuer alle Spiele (``fakelib_default_mode``) bleiben in der ``config.ini``. Die Schluesselnamen in den
Meldungen uebersetzt ``_t`` schon (``shadowmount_config.uebersetzen``); die Dateiangabe aber lautete in drei Texten immer "In der
config.ini steht ...": ``amprgen.excluded``, ``amprmitschnitt.sm_excluded`` und ``amprmitschnitt.q_excluded_why``. Sie tragen jetzt
den Platzhalter ``{datei}``, den ``_sm_datei_des_eintrags`` fuellt.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ampr_texte_beta12")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import shadowmount_config as sm_cfg   # noqa: E402
from ps5_validator.utils import shadowmount_generation as sm_gen   # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

G = APP.PS5ConverterGUI
QUELLE = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
SCHLUESSEL = ("amprgen.excluded", "amprmitschnitt.sm_excluded", "amprmitschnitt.q_excluded_why")
SPRACHEN = ("de", "en", "es", "it", "fr")


def _gui(format_: str):
    gui = G.__new__(G)
    gui._current_language = "de"
    gui._sm_format_gespeichert = lambda: format_
    return gui


class DateiDesEintragsTests(unittest.TestCase):
    def test_format_2_je_spiel_steht_in_der_profiles_ini(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        for eintrag in ("fakelib_exclude=PPSA01234", "fakelib_mode=PPSA01234:disabled", "global_fakelib_exclude=PPSA01234"):
            with self.subTest(eintrag=eintrag):
                self.assertEqual("profiles.ini", gui._sm_datei_des_eintrags(eintrag))

    def test_format_2_die_vorgabe_fuer_alle_bleibt_in_der_config_ini(self) -> None:
        self.assertEqual("config.ini", _gui(sm_cfg.FORMAT_V2)._sm_datei_des_eintrags("fakelib_default_mode=disabled"))

    def test_vor_beta12_ist_alles_die_config_ini(self) -> None:
        for format_ in (sm_cfg.FORMAT_V1, ""):
            for eintrag in ("fakelib_exclude=PPSA01234", "fakelib_mode=PPSA01234:disabled", "fakelib_default_mode=disabled"):
                with self.subTest(format=format_, eintrag=eintrag):
                    self.assertEqual("config.ini", _gui(format_)._sm_datei_des_eintrags(eintrag))

    def test_ein_leerer_oder_unbekannter_eintrag_bleibt_bei_der_config_ini(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        for eintrag in ("", "irgendwas", "update_emulators=1"):
            with self.subTest(eintrag=eintrag):
                self.assertEqual("config.ini", gui._sm_datei_des_eintrags(eintrag))


class TexteTests(unittest.TestCase):
    def test_alle_drei_texte_haben_in_jeder_sprache_den_platzhalter_und_kein_festes_config_ini(self) -> None:
        for schluessel in SCHLUESSEL:
            for sprache in SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = STRINGS[schluessel][sprache]
                    self.assertIn("{datei}", text)
                    self.assertIn("{eintrag}", text)
                    self.assertNotIn("config.ini", text, "die Datei kommt aus dem Platzhalter")

    def test_format_2_nennt_die_profiles_ini(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        text = gui._t("amprgen.excluded", title_id="PPSA01234", eintrag="fakelib_exclude=PPSA01234",
                      datei=gui._sm_datei_des_eintrags("fakelib_exclude=PPSA01234"))
        self.assertTrue(text.startswith("In der profiles.ini von ShadowMount+ steht"), text)
        self.assertNotIn("In der config.ini", text)

    def test_vor_beta12_bleibt_es_wie_es_war(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V1)
        text = gui._t("amprgen.excluded", title_id="PPSA01234", eintrag="fakelib_exclude=PPSA01234",
                      datei=gui._sm_datei_des_eintrags("fakelib_exclude=PPSA01234"))
        self.assertEqual("In der config.ini von ShadowMount+ steht „fakelib_exclude=PPSA01234“ – ab ShadowMount+ 1.7beta4 wird für "
                         "PPSA01234 dadurch keine fakelib eingehängt.", text)

    def test_die_vorgabe_fuer_alle_spiele_nennt_auch_bei_beta12_die_config_ini(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        text = gui._t("amprmitschnitt.sm_excluded", title_id="PPSA01234", eintrag="fakelib_default_mode=disabled",
                      datei=gui._sm_datei_des_eintrags("fakelib_default_mode=disabled"))
        self.assertTrue(text.startswith("In der config.ini steht"), text)

    def test_der_hinweistext_im_dialog_nennt_die_datei_des_eintrags(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        text = gui._t("amprmitschnitt.q_excluded_why", title_id="PPSA01234", eintrag="fakelib_mode=PPSA01234:disabled",
                      datei=gui._sm_datei_des_eintrags("fakelib_mode=PPSA01234:disabled"))
        self.assertTrue(text.startswith("In der profiles.ini steht"), text)


class EintragImSatzTests(unittest.TestCase):
    """Pruefung 04.12.2026: ``_t`` schreibt den fertigen Satz samt eingesetzter Werte um.

    Roh eingesetzt wurde ``fakelib_mode=PPSA01234:disabled`` zu „profiles.ini [game:ID] fakelib=PPSA01234:disabled“ (und
    ``fakelib_exclude=PPSA01234`` zu „profiles.ini [game:ID] fakelib = disabled=PPSA01234“); die Belege der Fassungserkennung
    laufen an ``_t`` vorbei und nannten "config.ini nennt update_emulators". Jetzt steht im Format 2 die Zeile samt Abschnitt,
    wie ``zurueckschreiben`` sie schriebe, und der neue Name.
    """

    ZEILEN = {
        "fakelib_exclude=PPSA01234": "[game:PPSA01234] fakelib = disabled",
        "fakelib_mode=PPSA01234:disabled": "[game:PPSA01234] fakelib = disabled",
        "global_fakelib_exclude=PPSA01234": "[game:PPSA01234] ignore_global_fakelib = on",
        "fakelib_default_mode=disabled": "[fakelib] default_mode = disabled",
    }

    def test_format_2_nennt_den_eintrag_wie_er_in_der_datei_steht(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        for sprache in SPRACHEN:
            gui._current_language = sprache
            for eintrag, zeile in self.ZEILEN.items():
                for schluessel in SCHLUESSEL + ("amprgen.q_excluded_why",):
                    with self.subTest(sprache=sprache, eintrag=eintrag, schluessel=schluessel):
                        text = gui._t(schluessel, title_id="PPSA01234", eintrag=gui._sm_eintrag_anzeige(eintrag),
                                      datei=gui._sm_datei_des_eintrags(eintrag))
                        self.assertIn(zeile, text)
                        self.assertNotIn("=PPSA", text)
                        self.assertNotIn("=disabled", text)

    def test_vor_beta12_bleibt_der_eintrag_wie_er_ist(self) -> None:
        for format_ in (sm_cfg.FORMAT_V1, ""):
            gui = _gui(format_)
            for eintrag in self.ZEILEN:
                with self.subTest(format=format_, eintrag=eintrag):
                    self.assertEqual(eintrag, gui._sm_eintrag_anzeige(eintrag))
                    text = gui._t("amprgen.excluded", title_id="PPSA01234", eintrag=gui._sm_eintrag_anzeige(eintrag),
                                  datei=gui._sm_datei_des_eintrags(eintrag))
                    self.assertIn("„%s“" % eintrag, text)

    def test_belege_der_fassungserkennung(self) -> None:
        ansicht = sm_cfg.ansicht("[config]\nversion = 2\n[emulators]\nupdate_enabled = on\nauto_update_ampr = on\n")
        erwartet = {
            sm_cfg.FORMAT_V2: ["config.ini hat Abschnitte (Format ab 1.7beta12)",
                               "config.ini nennt [emulators] update_enabled, [emulators] auto_update_ampr",
                               "/data/shadowmount/cache/ existiert", "debug.log enthält 'using cache for'"],
            sm_cfg.FORMAT_V1: ["config.ini hat Abschnitte (Format ab 1.7beta12)",
                               "config.ini nennt update_emulators, auto_update_ampr",
                               "/data/shadowmount/cache/ existiert", "debug.log enthält 'using cache for'"],
        }
        for format_, saetze in erwartet.items():
            gui = _gui(format_)
            befund = sm_gen.generation_erkennen(config_text=ansicht, cache_ordner_da=True, log_text="x using cache for y",
                                                texte=gui._modul_texte(sm_gen.MELDUNGEN, "smgen."))
            with self.subTest(format=format_):
                self.assertEqual(saetze, [gui._sm_namen(beleg) for _kennung, beleg in befund["belege"]])


class WertImSatzTests(unittest.TestCase):
    """Pruefung 04.12.2026: Was das Programm in die config.ini schreibt, nannten die Meldungen als ``0``/``1`` - im Format 2 steht
    danach ``off``/``on`` in der Datei ("[emulators] update_enabled: on -> 0")."""

    def test_format_2_nennt_den_wert_wie_er_in_der_datei_steht(self) -> None:
        gui = _gui(sm_cfg.FORMAT_V2)
        for schluessel, wert, erwartet in (("update_emulators", "0", "off"), ("backport_fakelib", "1", "on"),
                                           ("global_fakelib_priority", "game", "game")):
            with self.subTest(schluessel=schluessel):
                self.assertEqual(erwartet, gui._sm_wert_anzeige(schluessel, wert))
        for sprache in SPRACHEN:
            gui._current_language = sprache
            with self.subTest(sprache=sprache):
                text = gui._t("amprgen.q_config_why",
                              lines="   update_emulators: 1 -> " + gui._sm_wert_anzeige("update_emulators", "0"))
                self.assertIn("   [emulators] update_enabled: 1 -> off", text)

    def test_vor_beta12_bleibt_der_wert_wie_er_ist(self) -> None:
        for format_ in (sm_cfg.FORMAT_V1, ""):
            gui = _gui(format_)
            for schluessel, wert in (("update_emulators", "0"), ("backport_fakelib", "1"), ("global_fakelib_priority", "game")):
                with self.subTest(format=format_, schluessel=schluessel):
                    self.assertEqual(wert, gui._sm_wert_anzeige(schluessel, wert))

    def test_die_vorgabe_in_der_rueckfrage_von_aufgabe_7(self) -> None:
        """Ein fehlender Eintrag laeuft auf der Vorgabe: ``sm_gen.ng_abweichungen`` liefert ``1 (Vorgabe)``. Im Format 2 stand
        daneben ``-> off``, und "(Vorgabe)" stand in jeder Sprache auf Deutsch da (Pruefung 04.12.2026)."""
        ist = "1" + sm_gen.NG_VORGABE_ZUSATZ
        self.assertEqual([("update_emulators", ist, "0")], sm_gen.ng_abweichungen({}, sm_gen.ORT_SPIEL))
        erwartet = {sm_cfg.FORMAT_V2: "on", sm_cfg.FORMAT_V1: "1", "": "1"}
        for format_, vorgabe in erwartet.items():
            gui = _gui(format_)
            for sprache in SPRACHEN:
                gui._current_language = sprache
                with self.subTest(format=format_, sprache=sprache):
                    anzeige = gui._ampr_gen_ist_anzeige("update_emulators", ist)
                    self.assertEqual(STRINGS["amprgen.zustand_vorgabe"][sprache].format(zustand=vorgabe), anzeige)
                    self.assertEqual("1", gui._ampr_gen_ist_anzeige("update_emulators", "1"), "ein Wert der Datei bleibt")
                    self.assertEqual(STRINGS["amprgen.diag_missing"][sprache], gui._ampr_gen_ist_anzeige("x", ""))
        gui = _gui(sm_cfg.FORMAT_V2)
        zeile = "   update_emulators: %s -> %s" % (gui._ampr_gen_ist_anzeige("update_emulators", ist),
                                                   gui._sm_wert_anzeige("update_emulators", "0"))
        self.assertIn("   [emulators] update_enabled: on (Vorgabe) -> off", gui._t("amprgen.q_config_why", lines=zeile))


class AufrufTests(unittest.TestCase):
    def test_jede_stelle_gibt_die_datei_mit(self) -> None:
        """Ohne ``datei=`` bliebe im Text der Platzhalter ``{datei}`` stehen (und ``format`` scheiterte)."""
        for schluessel in SCHLUESSEL:
            anfang = 0
            gefunden = 0
            while True:
                anfang = QUELLE.find('self._t("%s"' % schluessel, anfang)
                if anfang < 0:
                    break
                gefunden += 1
                aufruf = QUELLE[anfang:QUELLE.index(")", QUELLE.index("sperr_eintrag", anfang) + 60) + 1]
                with self.subTest(schluessel=schluessel, stelle=gefunden):
                    self.assertIn("datei=self._sm_datei_des_eintrags(sperr_eintrag)", aufruf)
                anfang += 10
            self.assertGreaterEqual(gefunden, 1, schluessel)

    def test_nur_diese_drei_stellen_benutzen_die_texte(self) -> None:
        """Wer einen der drei Schluessel ohne ``datei`` aufriefe, bekaeme ``{datei}`` im Text - es gibt genau die drei Aufrufe."""
        for schluessel in SCHLUESSEL:
            with self.subTest(schluessel=schluessel):
                self.assertEqual(1, QUELLE.count('self._t("%s"' % schluessel))

    def test_der_sperr_eintrag_geht_ueberall_durch_die_anzeige(self) -> None:
        """Roh eingesetzt (``eintrag=sperr_eintrag``) machte ``_t`` bei Format 2 aus dem Eintrag einen schiefen Satz."""
        werte = re.findall(r"\beintrag=([^\n]*?sperr_eintrag\)?)", QUELLE)
        self.assertEqual(["self._sm_eintrag_anzeige(sperr_eintrag)"] * 4, werte)

    def test_die_belege_gehen_durch_die_neuen_namen(self) -> None:
        """Die Belege kommen fertig aus ``sm_gen.generation_erkennen``, an ``_t`` vorbei."""
        schleifen = QUELLE.count('in befund["belege"]:')
        self.assertGreaterEqual(schleifen, 2)
        self.assertEqual(schleifen, QUELLE.count('melde("   - " + self._sm_namen(beleg))'))

    def test_geschriebene_werte_gehen_durch_die_anzeige(self) -> None:
        """Frage und Meldung des Mitschnitt-Assistenten und die Frage von Aufgabe 7 setzen den Wert ein, den das Programm
        schreibt. In der Form mit Doppelpunkt (die Fragen, ``schluessel: ist -> soll``) schreibt ``_t`` nur den Namen um, aus
        ``0`` wird dort kein ``off``; nach ``=`` (``sm_switched``) taete es ``sm_cfg.uebersetzen`` seit dem 04.12.2026 auch
        selbst."""
        for stelle in ('self._sm_wert_anzeige(g["schluessel"], g["vorlaeufig"])',   # amprmitschnitt.q_sm_why
                       '"%s=%s" % (k, self._sm_wert_anzeige(k, v))',                 # amprmitschnitt.sm_switched
                       "self._sm_wert_anzeige(k, soll)",                              # amprgen.q_config_why, neuer Wert
                       "self._ampr_gen_ist_anzeige(k, ist)",                          # amprgen.q_config_why, Ist-Wert
                       "zustand=self._sm_wert_anzeige(schluessel, vorgabe)"):         # ... dessen Vorgabe
            with self.subTest(stelle=stelle):
                self.assertEqual(1, QUELLE.count(stelle))
        self.assertEqual(4, QUELLE.count("self._sm_wert_anzeige("))
        self.assertNotIn('"%s=%s" % paar for paar in aenderungen.items()', QUELLE)


if __name__ == "__main__":
    unittest.main()
