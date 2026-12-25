"""Sonys PlayGo-Tabelle holen, wenn ein Spiel ohne eigene in ein Paket gebaut wird (Forum 14.12.2026, Nutzerwunsch "Weg 1 einbauen").

Pakete von Resident Evil Village und Alan Wake warteten an der Konsole auf einen "Download", als Ordner liefen beide. Dem Dump fehlte die
PlayGo-Tabelle, und Dump Forge gibt einem Paket dann genau einen Chunk (gemessen mit 0.6.4). ``convert --restore-metadata`` holt die
``sce_sys``-Dateien derselben Fassung von Sonys Update-Server, darunter ``playgo-chunk.dat``, und Forge nimmt deren Chunk-Zahl. Das ist ein
Download - darum fragt das Programm vorher (Fenster "7. PKG / FPKG" und Aufgaben 5/6, dort einmal je Lauf), mit Nein vorbelegt, ohne
Fenster (``--cli``) gar nicht, und sagt nach dem Bau, was daraus wurde. Die echte Befehlszeile ohne Sony-Adresse prueft
``test_forge_cli.EchteBefehlszeileTests``; den Erfolgsweg mit Sonys Server hat die Pruefung 15.12.2026 einmal von Hand gemessen.

Pruefung 15.12.2026: Verhalten statt Quelltextvergleich - die frueheren Tests hingen an Kommentarzeilen.
"""
from __future__ import annotations

import inspect
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("sony_metadaten")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as pf          # noqa: E402
from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

#: Forges Zeilen, wie ``metadata.rs`` (0.6.4) sie schreibt; die zweite so an der echten Befehlszeile gemessen (14.12.2026).
GEHOLT = ("metadata: the output gets Sony's 3 files (2 added, 1 replaced): sce_sys/param.json, sce_sys/playgo-chunk.dat, "
          "sce_sys/playgo-scenario.json")
GEHOLT_OHNE = "metadata: the output gets Sony's 2 files (0 added, 2 replaced): sce_sys/param.json, sce_sys/icon0.png"
GEHOLT_EINE = "metadata: the output gets Sony's 1 file (1 added, 0 replaced): sce_sys/playgo-chunk.dat"
NICHT = ("warning: metadata not restored, building the game as it is: param.json names no versionFileUri: give the URL or file of "
         "the game's version XML, manifest or _sc.pkg")
GLEICH = "metadata: nothing to restore: the game's files match Sony's"
SPRACHEN = ("de", "en", "es", "it", "fr")


def _t(sprache: str = "de"):
    def t(schluessel: str, **werte) -> str:
        return STRINGS[schluessel][sprache].format(**werte)
    return t


def _strom(*zeilen: str) -> "fc._Strom":
    strom = fc._Strom(None, None)
    for zeile in zeilen:
        strom.jede(json.dumps({"kind": "log", "line": zeile}))
    return strom


class ForgeAufrufTests(unittest.TestCase):

    def test_nur_auf_wunsch_holt_forge_die_metadaten(self) -> None:
        self.assertNotIn("--restore-metadata", fc.convert_argumente("q", "z.pkg"))
        self.assertIn("--restore-metadata", fc.convert_argumente("q", "z.pkg", sony_metadaten=True))

    def test_bauen_reicht_den_wunsch_an_forge_durch(self) -> None:
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(fc, "_ausfuehren", return_value=fc.ForgeBau(pfad="z.pkg", metadaten="geholt")) as aus:
            fc.bauen("forge", "q", os.path.join(ordner, "z.pkg"), sony_metadaten=True)
        self.assertIn("--restore-metadata", aus.call_args.args[1])

    def test_kommt_keine_zeile_dazu_heisst_es_unklar(self) -> None:
        """Pruefung 15.12.2026: Verlangt, aber Forge schrieb keine der bekannten Zeilen (anderer Wortlaut) - das Protokoll sagt es."""
        with tempfile.TemporaryDirectory() as ordner:
            for wunsch, erwartet in ((True, "unklar"), (False, "")):
                with self.subTest(wunsch=wunsch), \
                        mock.patch.object(fc, "_ausfuehren", return_value=fc.ForgeBau(pfad="z.pkg")):
                    self.assertEqual(erwartet, fc.bauen("forge", "q", os.path.join(ordner, "z.pkg"),
                                                        sony_metadaten=wunsch).metadaten)
        self.assertEqual(_t()("ps5pkg.sony_metadaten_unklar"), fc.metadaten_satz(fc.ForgeBau(pfad="x", metadaten="unklar"), _t()))

    def test_forges_zeilen_werden_erkannt(self) -> None:
        faelle = [((GEHOLT,), "geholt", True, ""), ((GEHOLT_OHNE,), "geholt", False, ""), ((GEHOLT_EINE,), "geholt", True, ""),
                  ((NICHT,), "nicht", False, "param.json names no versionFileUri"), ((GLEICH,), "gleich", False, ""),
                  (("fpkg: writing the install metadata",), "", False, "")]
        for zeilen, art, tabelle, grund in faelle:
            for vorsilbe in ("", "fpkg: "):
                with self.subTest(zeilen=zeilen, vorsilbe=vorsilbe):
                    strom = _strom(*(vorsilbe + z for z in zeilen))
                    self.assertEqual(art, strom.metadaten)
                    self.assertEqual(tabelle, strom.metadaten_playgo)
                    self.assertIn(grund, strom.metadaten_grund)

    def test_der_satz_nach_dem_bau_sagt_was_aus_der_tabelle_wurde(self) -> None:
        t = _t("de")
        faelle = [(dict(metadaten="geholt", metadaten_playgo=True), "ps5pkg.sony_metadaten_playgo"),
                  (dict(metadaten="geholt"), "ps5pkg.sony_metadaten_ohne_playgo"),
                  (dict(metadaten="gleich"), "ps5pkg.sony_metadaten_ohne_playgo"),
                  (dict(metadaten="nicht", metadaten_grund="kein Netz"), "ps5pkg.sony_metadaten_nicht")]
        for felder, schluessel in faelle:
            with self.subTest(felder=felder):
                bau = fc.ForgeBau(pfad="x.pkg", **felder)
                self.assertEqual(t(schluessel, grund=felder.get("metadaten_grund", "")), fc.metadaten_satz(bau, t))
        self.assertEqual("", fc.metadaten_satz(fc.ForgeBau(pfad="x.pkg"), t), "ohne Wunsch kein Satz")
        self.assertIn("kein Netz", fc.metadaten_satz(fc.ForgeBau(pfad="x.pkg", metadaten="nicht", metadaten_grund="kein Netz"), t))

    def test_forges_grund_steht_in_der_sprache_der_oberflaeche(self) -> None:
        """Gemessen 15.12.2026 an 25 echten Dumps: Meist scheitert das Holen, weil der Dump nicht Sonys neueste Fassung ist - der
        englische Satz von Forge stand bis dahin mitten im deutschen. Ein unbekannter Grund bleibt, wie Forge ihn schreibt."""
        fassung = ("Sony's version XML offers 01.000.005 but not this game's version 01.000.003: give the manifest's or the _sc.pkg's "
                   "URL or file for 01.000.003")
        for sprache in ("de", "en", "es", "it", "fr"):
            t = _t(sprache)
            with self.subTest(sprache=sprache):
                satz = fc.metadaten_satz(fc.ForgeBau(pfad="x.pkg", metadaten="nicht", metadaten_grund=fassung), t)
                self.assertIn(t("ps5pkg.sony_grund_fassung", sony="01.000.005", eigen="01.000.003"), satz)
                self.assertNotIn("version XML", satz)
                satz = fc.metadaten_satz(fc.ForgeBau(pfad="x.pkg", metadaten="nicht",
                                                     metadaten_grund="param.json names no versionFileUri: nothing to fetch"), t)
                self.assertIn(t("ps5pkg.sony_grund_ohne_adresse"), satz)
                self.assertNotIn("nothing to fetch", satz)
        self.assertIn("Sonys Update-Liste führt für dieses Spiel nur 01.000.005, der Dump ist 01.000.003",
                      fc.metadaten_grund_text(fassung, _t("de")))
        # Forge haelt den Dump gegen jede Fassung der Liste und nennt sie alle - oder "no version" (metadata.rs, 0.6.4).
        self.assertIn("nur 01.000.004, 01.000.005, der Dump ist 01.000.003", fc.metadaten_grund_text(
            fassung.replace("01.000.005", "01.000.004, 01.000.005"), _t("de")))
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertEqual(STRINGS["ps5pkg.sony_grund_keine_fassung"][sprache],
                             fc.metadaten_grund_text(fassung.replace("01.000.005", "no version"), _t(sprache)))
        self.assertEqual("kein Netz", fc.metadaten_grund_text("kein Netz", _t("de")))

    def test_die_frage_nennt_die_bedingung_der_neuesten_fassung(self) -> None:
        """Gemessen 15.12.2026: Sony fuehrt meist nur die neueste Fassung - die Frage versprach vorher "so viele Chunks wie das Spiel"
        ohne Bedingung. Seit 16.12.2026 nennt sie die Update-Liste: Forge nimmt jede Fassung, die dort steht, nicht nur die neueste."""
        merkmal = {"de": ("Update-Liste", "neueste"), "en": ("update list", "latest"),
                   "es": ("lista de actualizaciones", "más reciente"), "it": ("elenco aggiornamenti", "più recente"),
                   "fr": ("liste de mises à jour", "plus récente")}
        for sprache, worte in merkmal.items():
            for wort in worte:
                with self.subTest(sprache=sprache, wort=wort):
                    self.assertIn(wort, STRINGS["ps5pkg.sony_metadaten_frage"][sprache])

    def test_kein_ok_neben_der_warnung_zu_weniger_chunks(self) -> None:
        """Pruefung 15.12.2026: Warnte Forge, das Paket bekomme weniger Chunks als das Spiel nutzt, steht kein "[OK]" daneben."""
        bau = fc.ForgeBau(pfad="x.pkg", metadaten="geholt", metadaten_playgo=True, playgo_zu_wenig=(6, 2))
        self.assertEqual("", fc.metadaten_satz(bau, _t()))
        self.assertTrue(fc.playgo_warnung(bau, _t()), "die Warnung selbst bleibt")

    def test_alle_texte_in_allen_sprachen(self) -> None:
        for schluessel in ("ps5pkg.sony_metadaten_titel", "ps5pkg.sony_metadaten_frage", "ps5pkg.sony_metadaten_log_ja",
                           "ps5pkg.sony_metadaten_log_nein", "ps5pkg.sony_metadaten_playgo", "ps5pkg.sony_metadaten_ohne_playgo",
                           "ps5pkg.sony_metadaten_nicht", "ps5pkg.sony_metadaten_unklar", "ps5pkg.sony_metadaten_cli"):
            for sprache in SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = STRINGS[schluessel][sprache].format(name="Spiel", grund="Grund")
                    self.assertTrue(text.strip())
        for sprache in SPRACHEN:
            with self.subTest(frage=sprache):
                frage = STRINGS["ps5pkg.sony_metadaten_frage"][sprache].format(name="Spiel")
                self.assertIn("Spiel", frage)
                self.assertIn("30–200", frage, "die Frage nennt die Groesse des Downloads")


class _Fakten:
    def __init__(self, ein_chunk: bool, stub: bool = False) -> None:
        self.paket_ein_chunk = ein_chunk
        self.gepackt = ""
        self.laufzeit_entfaellt = False
        self.emulatoren = ("playgo",) if stub else ()


class AufgabenRueckfrageTests(unittest.TestCase):
    """Aufgaben 5/6 (``_mode_zu_paket``): einmal je Lauf fragen, nur wenn das Paket nur einen Chunk bekaeme."""

    def _gui(self, antwort: bool, cli: bool = False, sammel: bool = False):
        gui = mock.Mock()
        gui._t = _t("de")
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        gui._ask_yesno_threadsafe = mock.Mock(return_value=antwort)
        gui._sony_metadaten_antwort = None
        gui._cli_mode = cli
        gui._param_batch_aktiv = sammel
        return gui

    def test_mit_eigener_tabelle_keine_frage(self) -> None:
        gui = self._gui(True)
        for fakten in (None, _Fakten(False)):
            self.assertFalse(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", fakten))
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual([], gui.protokoll)

    def test_ja_holt_und_fragt_im_selben_lauf_nicht_noch_einmal(self) -> None:
        gui = self._gui(True)
        self.assertTrue(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", _Fakten(True)))
        self.assertTrue(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA00001", _Fakten(True)))
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count, "eine Sammelkonvertierung fragt nicht je Spiel")
        titel, frage = gui._ask_yesno_threadsafe.call_args.args[:2]
        self.assertEqual(STRINGS["ps5pkg.sony_metadaten_titel"]["de"], titel)
        self.assertIn("PPSA01557", frage)
        self.assertIs(False, gui._ask_yesno_threadsafe.call_args.kwargs.get("default_yes"),
                      "vorbelegt ist Nein: Daten gehen an einen fremden Dienst (Pruefung 15.12.2026)")
        self.assertEqual([_t()("ps5pkg.sony_metadaten_log_ja") + "\n"] * 2, gui.protokoll)

    def test_die_sammelkonvertierung_sagt_dass_die_antwort_fuer_den_lauf_gilt(self) -> None:
        """Schlusspruefung 15.12.2026: Die Frage nannte nur das erste Spiel, die Antwort galt aber fuer alle des Laufs."""
        satz = _t()("ps5pkg.sony_metadaten_sammel")
        for sammel in (False, True):
            with self.subTest(sammel=sammel):
                gui = self._gui(True, sammel=sammel)
                APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", _Fakten(True))
                frage = gui._ask_yesno_threadsafe.call_args.args[1]
                self.assertIn("PPSA01557", frage)
                self.assertEqual(sammel, frage.endswith("\n\n" + satz))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertIn("PlayGo", STRINGS["ps5pkg.sony_metadaten_sammel"][sprache])

    def test_nein_baut_wie_bisher_und_sagt_es(self) -> None:
        gui = self._gui(False)
        self.assertFalse(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", _Fakten(True)))
        self.assertEqual([_t()("ps5pkg.sony_metadaten_log_nein") + "\n"], gui.protokoll)

    def test_ohne_fenster_wird_nichts_geholt(self) -> None:
        """Pruefung 15.12.2026: ``--cli --yes`` bestaetigte jede Rueckfrage - auch den Download. Jetzt holt die Befehlszeile nichts."""
        gui = self._gui(True, cli=True)
        self.assertFalse(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", _Fakten(True)))
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual([_t()("ps5pkg.sony_metadaten_cli") + "\n"], gui.protokoll)

    def test_der_lauf_beginnt_ohne_alte_antwort(self) -> None:
        start = inspect.getsource(APP.PS5ConverterGUI._launch_task)
        self.assertIn("self._sony_metadaten_antwort = None", start)
        # Gesamtpruefung 15.12.2026: Endete eine Sammelkonvertierung mit einer Ausnahme, blieb der Merker stehen - die Frage des
        # naechsten Einzellaufs sagte dann "gilt fuer alle Spiele dieses Laufs".
        self.assertIn("self._param_batch_aktiv = False", start)
        # Pruefung 16.12.2026: Beim Ziel .pkg blieben die Angaben des vorigen Laufs stehen - wer "playgo-chunk.dat" nachlegte, wurde
        # trotzdem nach Sonys Tabelle gefragt. Geleert wird vor dem Start des Fadens.
        self.assertIn("self._quellfakten_zwischen = {}", start)
        self.assertLess(start.index("self._quellfakten_zwischen = {}"), start.index("self._task_thread = threading.Thread("))

    def test_mit_dem_playgo_stub_im_spiel_keine_frage(self) -> None:
        """Gesamtpruefung 15.12.2026: Der Bericht sagt dann "[OK] PlayGo: Stub liegt im Spiel" - die Frage kam trotzdem."""
        gui = self._gui(True)
        self.assertFalse(APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, "C:/Spiele/PPSA01557", _Fakten(True, stub=True)))
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual([], gui.protokoll)

    def _sammel_gui(self, fakten: dict):
        gui = self._gui(True, sammel=True)
        gui.root = object()
        gui.is_running = True
        gui._batch_ueberschreiben = True            # Frage 1 ist schon beantwortet
        gui._batch_arbeitskopie_vorab = False       # Frage 2 ebenso
        gui._quellfakten_der_quelle = mock.Mock(side_effect=lambda src: fakten.get(src))
        gui._sony_metadaten_klaeren = (lambda src, f, protokoll=True:
                                       APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, src, f, protokoll=protokoll))
        gui._batch_zielname = lambda src, ziel: os.path.basename(src)
        gui.status = []
        gui._set_status = gui.status.append
        return gui

    def test_die_sammelkonvertierung_fragt_vor_dem_ersten_spiel(self) -> None:
        """Gesamtpruefung 15.12.2026: Die Frage kam erst, wenn das Spiel ohne Tabelle drankam - ein Lauf ueber Nacht stand nach den
        ersten Paketen still. Jetzt fragt die Vorpruefung, einmal, und liest danach kein Spiel mehr."""
        fakten = {"C:/PPSA00001": _Fakten(False), "C:/PPSA00002": _Fakten(True), "C:/PPSA00003": _Fakten(True)}
        gui = self._sammel_gui(fakten)
        quellen = ["C:/PPSA00001", "C:/x.pkg", "C:/PPSA00002", "C:/PPSA00003"]
        self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, quellen, "C:/Ziel", "pkg"))
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count)
        # Schlusspruefung 15.12.2026: vorher stand hier assertIn("b", frage) - das traf jede Frage.
        self.assertIn("PPSA00002", gui._ask_yesno_threadsafe.call_args.args[1])
        self.assertNotIn("PPSA00001", gui._ask_yesno_threadsafe.call_args.args[1])
        # Jedes Lesen steht in der Statuszeile; die Protokollzeile schreibt erst der Bau des Spiels.
        self.assertEqual([_t("de")("status.batch_playgo_pruefen", nummer=1, gesamt=4),
                          _t("de")("status.batch_playgo_pruefen", nummer=3, gesamt=4)], gui.status)
        self.assertEqual([], gui.protokoll)
        self.assertIs(True, gui._sony_metadaten_antwort)
        self.assertEqual(["C:/PPSA00001", "C:/PPSA00002"], [k.args[0] for k in gui._quellfakten_der_quelle.call_args_list],
                         "ein Paket wird nicht gelesen, nach der Antwort keine Quelle mehr")
        # Nein gilt ebenso fuer den Lauf
        gui = self._sammel_gui(fakten)
        gui._ask_yesno_threadsafe.return_value = False
        APP.PS5ConverterGUI._batch_vorpruefung(gui, quellen, "C:/Ziel", "pkg")
        self.assertIs(False, gui._sony_metadaten_antwort)
        self.assertEqual(2, gui._quellfakten_der_quelle.call_count)
        # Andere Zielformate lesen dafuer nichts
        for ziel in ("ffpkg", "folder"):
            with self.subTest(ziel=ziel):
                gui = self._sammel_gui(fakten)
                APP.PS5ConverterGUI._batch_vorpruefung(gui, quellen, "C:/Ziel", ziel)
                gui._quellfakten_der_quelle.assert_not_called()
                gui._ask_yesno_threadsafe.assert_not_called()

    def test_die_befehlszeile_liest_in_der_vorpruefung_nichts(self) -> None:
        """Schlusspruefung 15.12.2026: ``--cli`` hat ein root - die Vorpruefung las jedes Spiel und schrieb den CLI-Hinweis doppelt."""
        gui = self._sammel_gui({"C:/PPSA00002": _Fakten(True)})
        gui._cli_mode = True
        self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, ["C:/PPSA00002"], "C:/Ziel", "pkg"))
        gui._quellfakten_der_quelle.assert_not_called()
        self.assertEqual([], gui.protokoll)

    def test_ein_uebersprungenes_ziel_loest_keine_frage_aus(self) -> None:
        """Schlusspruefung 15.12.2026: Nach "Nein" zum Ueberschreiben wird das Spiel uebersprungen - die Frage dazu war umsonst."""
        with tempfile.TemporaryDirectory() as ziel:
            open(os.path.join(ziel, "PPSA00002.pkg"), "wb").close()
            gui = self._sammel_gui({"C:/PPSA00002": _Fakten(True), "C:/PPSA00003": _Fakten(True)})
            gui._batch_ueberschreiben = False
            APP.PS5ConverterGUI._batch_vorpruefung(gui, ["C:/PPSA00002", "C:/PPSA00003"], ziel, "pkg")
            self.assertEqual(["C:/PPSA00003"], [k.args[0] for k in gui._quellfakten_der_quelle.call_args_list])
            self.assertIn("PPSA00003", gui._ask_yesno_threadsafe.call_args.args[1])
            # Gegenprobe: liegt nur das uebersprungene Spiel an, fragt niemand
            gui = self._sammel_gui({"C:/PPSA00002": _Fakten(True)})
            gui._batch_ueberschreiben = False
            APP.PS5ConverterGUI._batch_vorpruefung(gui, ["C:/PPSA00002"], ziel, "pkg")
            gui._ask_yesno_threadsafe.assert_not_called()

    def test_aufgabe_5_6_reicht_die_antwort_an_forge(self) -> None:
        for antwort in (True, False):
            with self.subTest(antwort=antwort):
                gui = self._gui(antwort)
                gui.is_running = True
                gui._integration_gewaehlt = lambda: False
                gui._quellfakten_der_quelle = lambda src: _Fakten(True)
                gui._quellgroesse_ermitteln = lambda src: 0
                gui._paket_ziel_stamm = lambda src: "Spiel"
                gui._ps4_kennung_grund = lambda quelle: ""
                gui._sony_metadaten_klaeren = lambda src, fakten: APP.PS5ConverterGUI._sony_metadaten_klaeren(gui, src, fakten)
                gui._forge_umwandeln = mock.Mock(return_value=True)
                self.assertTrue(APP.PS5ConverterGUI._mode_zu_paket(gui, "C:/Spiele/PPSA01557", "C:/Ziel"))
                self.assertIs(antwort, gui._forge_umwandeln.call_args.kwargs["sony_metadaten"])

    def test_forge_umwandeln_baut_mit_dem_wunsch_und_meldet_das_ergebnis(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            gui = self._gui(True)
            gui.is_running = True
            gui.task_progress = 0.0
            gui._werkzeug_popen_extra = lambda: {}
            gui._fmt_bytes = lambda n: "%d B" % n
            gui._forge_befehlszeile = lambda: "forge.exe"
            gui._temp_ordner_anlegen = lambda praefix, dst: tempfile.mkdtemp(prefix=praefix, dir=dst)
            gui._forge_stufe_text = lambda x: x
            gui._load_setting = lambda schluessel, vorgabe=None: vorgabe
            gui._ps4_paket_nachsignieren = lambda *a, **kw: ""
            gui._ps4_kennung_grund = lambda quelle: ""

            def bauen(exe, quelle, ziel, **kw):
                open(ziel, "wb").close()
                return fc.ForgeBau(pfad=ziel, metadaten="geholt", metadaten_playgo=True)

            with mock.patch.object(fc, "bauen", side_effect=bauen) as gebaut:
                self.assertTrue(APP.PS5ConverterGUI._forge_umwandeln(gui, os.path.join(ordner, "Spiel"), ordner, "Spiel", "pkg",
                                                                    sony_metadaten=True))
            self.assertTrue(gebaut.call_args.kwargs["sony_metadaten"])
            self.assertIn(_t()("ps5pkg.sony_metadaten_playgo") + "\n", gui.protokoll)
            self.assertTrue(os.path.isfile(os.path.join(ordner, "Spiel.pkg")))


class PaketFensterRueckfrageTests(unittest.TestCase):
    """Fenster "7. PKG / FPKG": vor dem Bau fragen, den Wunsch in den Bau legen, das Ergebnis ins Protokoll."""

    INFO = types.SimpleNamespace(titel="Resident Evil Village", title_id="PPSA01557", pfad="C:/Spiele/PPSA01557", groesse=1000,
                                 ist_ordner=True)

    def _fenster(self, fakten):
        fenster = types.SimpleNamespace(t=_t("de"), win=None, protokoll=[], _beim_start=[])
        fenster._quellfakten = lambda info: fakten
        fenster._protokoll = fenster.protokoll.append
        fenster._protokoll_beim_start = lambda zeile: pf.Ps5PkgFenster._protokoll_beim_start(fenster, zeile)
        return fenster

    def test_ein_geaenderter_spielordner_wird_neu_gelesen(self) -> None:
        """Pruefung 16.12.2026: Die Angaben blieben an der gewaehlten Quelle haengen, auch wenn der Ordner sich geaendert hatte."""
        with tempfile.TemporaryDirectory() as ordner:
            sce = Path(ordner, "sce_sys")
            sce.mkdir()
            Path(ordner, "eboot.bin").write_bytes(b"x")
            info = types.SimpleNamespace(pfad=ordner, ist_ordner=True, fakten=None, fakten_stempel=())
            fenster = types.SimpleNamespace(_bericht_faden=None, _werkzeug_forge=lambda: "forge.exe", _status_emu_pruefen=lambda: None,
                                            _popen_extra=dict)
            fenster._fakten_lesen = lambda *a: pf.Ps5PkgFenster._fakten_lesen(fenster, *a)
            with mock.patch.object(pf.forge, "quellfakten_lesen",
                                   side_effect=lambda exe, pfad, popen_extra=None: _Fakten(not (sce / "playgo-chunk.dat").exists())) as m:
                lesen = lambda: pf.Ps5PkgFenster._quellfakten(fenster, info)            # noqa: E731
                self.assertTrue(lesen().paket_ein_chunk)
                self.assertTrue(lesen().paket_ein_chunk)
                self.assertEqual(1, m.call_count, "unveraendert: nicht noch einmal (grosse Spiele brauchen Minuten)")
                (sce / "playgo-chunk.dat").write_bytes(b"tabelle")
                self.assertFalse(lesen().paket_ein_chunk)
                self.assertEqual(2, m.call_count)
                info.fakten, info.fakten_stempel = _Fakten(True), ()                    # ohne Stempel (Abbild, alter Stand) gilt, was da ist
                self.assertTrue(lesen().paket_ein_chunk)
                self.assertEqual(2, m.call_count)

    def test_der_stempel_sieht_was_die_rueckfragen_betrifft(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            for unter in ("sce_sys", "fakelib", "daten/tief"):
                Path(ordner, unter).mkdir(parents=True)
            Path(ordner, "eboot.bin").write_bytes(b"x")
            stand = fc.ordner_stempel(ordner)
            self.assertEqual(stand, fc.ordner_stempel(ordner))
            for rel in ("sce_sys/playgo-chunk.dat", "fakelib/libSceAmpr.sprx", "ampr_assets.index"):
                Path(ordner, rel).write_bytes(b"neu")
                self.assertNotEqual(stand, neu := fc.ordner_stempel(ordner), rel)
                stand = neu
            Path(ordner, "daten/tief/a.bin").write_bytes(b"y")
            self.assertEqual(stand, fc.ordner_stempel(ordner), "Spieldaten zaehlen nicht")
            self.assertTrue(fc.ordner_stempel(os.path.join(ordner, "fehlt")), "nie leer - leer heisst: nicht festgehalten")

    def test_nur_ohne_tabelle_wird_gefragt(self) -> None:
        for fakten in (None, _Fakten(False), _Fakten(True, stub=True)):
            with mock.patch.object(pf.messagebox, "askyesno") as frage:
                self.assertFalse(pf.Ps5PkgFenster._sony_metadaten_fragen(self._fenster(fakten), self.INFO))
            frage.assert_not_called()
        for antwort, log in ((True, "ps5pkg.sony_metadaten_log_ja"), (False, "ps5pkg.sony_metadaten_log_nein")):
            fenster = self._fenster(_Fakten(True))
            with mock.patch.object(pf.messagebox, "askyesno", return_value=antwort) as frage:
                self.assertEqual(antwort, pf.Ps5PkgFenster._sony_metadaten_fragen(fenster, self.INFO))
            self.assertIn("Resident Evil Village", frage.call_args.args[1])
            self.assertEqual(pf.messagebox.NO, frage.call_args.kwargs.get("default"), "vorbelegt ist Nein")
            self.assertEqual([], fenster.protokoll, "die Zeile wartet, bis der Lauf feststeht")
            self.assertEqual([_t()(log)], fenster._beim_start)

    def _bau_fenster(self, ordner: str, laufzeit: bool = True):
        reihe = mock.Mock()
        fenster = types.SimpleNamespace(t=_t("de"), win=None, _staging=[], _bau=None, _beim_start=["alt"],
                                        ueberschreiben_var=types.SimpleNamespace(get=lambda: False))
        fenster._werkzeug_forge = lambda: "forge.exe"
        fenster._gepackt_verfahren = lambda info: ""
        fenster._forge_dateiname = lambda info: "Spiel.pkg"
        fenster._forge_abbild_name = lambda info, abbild: "Spiel." + abbild
        fenster._platz_reicht = lambda *a, **k: True
        fenster._emulatoren_fragen = lambda info: True
        fenster._laufzeit_fragen = reihe.laufzeit
        reihe.laufzeit.return_value = laufzeit
        fenster._sony_metadaten_fragen = reihe.sony
        reihe.sony.return_value = True
        fenster._job_starten = reihe.job
        fenster._lauf_bauen = object()
        fenster._protokoll_beim_start = lambda zeile: pf.Ps5PkgFenster._protokoll_beim_start(fenster, zeile)
        return fenster, reihe

    def test_der_wunsch_geht_in_den_bau(self) -> None:
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(pf.plattform, "temp_ordner_anlegen", side_effect=lambda p, z: tempfile.mkdtemp(prefix=p, dir=z)):
            fenster, reihe = self._bau_fenster(ordner)
            pf.Ps5PkgFenster._forge_bauen_starten(fenster, self.INFO, ordner)
            self.assertIs(True, fenster._bau["sony_metadaten"])
            self.assertEqual(["laufzeit", "sony", "job"], [name for name, _a, _k in reihe.mock_calls],
                             "erst die Rueckfragen, die abbrechen koennen")
            self.assertEqual([], fenster._beim_start, "Zeilen eines frueher abgebrochenen Starts gelten nicht mehr")

            fenster, reihe = self._bau_fenster(ordner, laufzeit=False)
            pf.Ps5PkgFenster._forge_bauen_starten(fenster, self.INFO, ordner)
            reihe.sony.assert_not_called()
            reihe.job.assert_not_called()

            fenster, reihe = self._bau_fenster(ordner)
            pf.Ps5PkgFenster._forge_bauen_starten(fenster, self.INFO, ordner, abbild="ffpkg")
            reihe.sony.assert_not_called()
            self.assertIs(False, fenster._bau["sony_metadaten"], "ein Abbild aus einem Paket holt nichts")

    def _job_fenster(self, weiter: bool):
        fenster = mock.Mock()
        fenster.t = lambda schluessel, **werte: schluessel
        fenster.protokoll = []
        fenster._protokoll = fenster.protokoll.append
        fenster._beim_start = ["ps5pkg.sony_metadaten_log_ja"]
        fenster._loeschen_vorbereiten = lambda art, info: (weiter, None)
        fenster._sperre = threading.Lock()
        fenster._z = {}
        fenster._werkzeug_name = lambda art, info: "Dump Forge"
        return fenster

    def test_die_zeilen_der_rueckfragen_erst_wenn_der_lauf_feststeht(self) -> None:
        """Pruefung 15.12.2026: Nach "Abbrechen" einer spaeteren Rueckfrage (Quelle loeschen?) stand schon "Sonys Metadaten werden
        geholt" im Protokoll, obwohl nichts gebaut wurde."""
        info = self.INFO
        fenster = self._job_fenster(weiter=False)
        pf.Ps5PkgFenster._job_starten(fenster, "bauen", lambda *a: None, info, "C:/Ziel")
        self.assertEqual([], fenster.protokoll)
        self.assertEqual([], fenster._beim_start)
        fenster._staging_raeumen.assert_called_once()

        for art, erwartet in (("bauen", True), ("pruefen", False)):
            with self.subTest(art=art):
                fenster = self._job_fenster(weiter=True)
                pf.Ps5PkgFenster._job_starten(fenster, art, lambda *a: None, info, "C:/Ziel")
                self.assertEqual(erwartet, "ps5pkg.sony_metadaten_log_ja" in fenster.protokoll, fenster.protokoll)
                self.assertEqual([], fenster._beim_start)

    def test_das_ergebnis_kommt_aus_dem_bau_ins_ende(self) -> None:
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory() as ziel:
            fenster = mock.Mock()
            fenster.t = _t("de")
            fenster._sperre = threading.Lock()
            fenster._z = {}
            fenster._abbruch = False
            fenster._einstellung = lambda schluessel, vorgabe=None: vorgabe
            fenster._fmt = lambda n: "%d B" % n
            fenster.g._ps4_paket_nachsignieren.return_value = ""
            fenster.g._ps4_kennung_grund.return_value = ""

            def bauen(exe, quelle, ziel_datei, **kw):
                Path(ziel_datei).write_bytes(b"\x7fFIH")
                return fc.ForgeBau(pfad=ziel_datei, metadaten="geholt", metadaten_playgo=True)

            with mock.patch.object(pf.forge, "bauen", side_effect=bauen) as gebaut:
                ende = pf.Ps5PkgFenster._lauf_bauen_forge(fenster, self.INFO, ziel, {"temp": temp, "format": "pkg", "name": "Spiel.pkg",
                                                                                      "sony_metadaten": True})
            self.assertTrue(ende["ok"], ende)
            self.assertIs(True, gebaut.call_args.kwargs["sony_metadaten"])
            self.assertEqual(_t()("ps5pkg.sony_metadaten_playgo"), ende["metadaten"])


if __name__ == "__main__":
    unittest.main()
