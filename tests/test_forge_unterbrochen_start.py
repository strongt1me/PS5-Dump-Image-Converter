# -*- coding: utf-8 -*-
"""Nachtrag zur Gesamtpruefung vom 28.12.2026: was bei einem unterbrochenen Aendern mit Dump Forge noch "belassen" war.

* **Der Start fragt zuerst.** Die Frage "wiederherstellen?" kam im Arbeitsfaden - nach den Pruefungen und Rueckfragen des Starts,
  die alle noch das halb geaenderte Abbild lasen. Jetzt klaert ``_launch_task`` es als Erstes, im Hauptfaden: fragen, hinter einem
  kleinen Fenster mit ABBRECHEN wiederherstellen, die Quelle neu pruefen (``StartTests``, ``WartefensterTests``).
* **Beim Waehlen der Quelle** wird ein halb geaendertes Abbild nicht mehr gelesen: eine Zeile sagt, warum, und der Haken, den das
  Programm fuer das vorige Spiel gesetzt hat, geht zurueck (``QuellwahlTests``).
* **Seite "7. PKG / FPKG":** Auch "Extrahieren", "Konsole" und das Umwandeln ueber den Arbeitsordner fragen (``PaketSeiteTests``).
* **Kommandozeile:** ``--wiederherstellen`` ist dort die Bestaetigung (``SchalterTests``).
* **Teil eines geteilten Archivs** (``spiel.7z.001``): Jede Aufgabe nennt den Grund, mit dem Rat, der zu ihr passt (``TeilarchivTests``).

Die Sperre gegen ein noch laufendes Aendern steht in ``test_forge_sperre.py``, Sammelkonvertierung und die Klaerung im Arbeitsfaden in
``test_forge_wiederherstellen.py``.
"""
from __future__ import annotations

import inspect
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forge_unterbrochen_start")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as pf          # noqa: E402
from ps5_validator.utils import abbild_pruefen              # noqa: E402
from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")
KLASSE = APP.PS5ConverterGUI
#: Forges Meldung, wenn neben dem Abbild kein Protokoll liegt, das es auswerten kann (gemessen 28.12.2026, Pfade gekuerzt).
KEINS = ("D:\\Spiele\\Spiel.exfat: an earlier edit's undo journal could not be settled: "
         "D:\\Spiele\\Spiel.exfat.forge-undo: not an undo journal; it is kept")


def _t(sprache: str = "de"):
    def t(schluessel: str, **werte) -> str:
        return STRINGS[schluessel][sprache].format(**werte)
    return t


class _Ablage(unittest.TestCase):

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.ordner = self._temp.name
        self.bild = os.path.join(self.ordner, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild")
        self.journal = self.bild + fc.JOURNAL_ENDUNG
        Path(self.journal).write_bytes(b"x")


# ------------------------------------------------------------------------------------------------ der Start klaert zuerst
class StartTests(_Ablage):
    """``_unterbrochenes_beim_start_klaeren``: im Hauptfaden, vor allen Pruefungen und Rueckfragen des Starts."""

    def _gui(self, antwort: bool = True, forge: "str | None" = "forge.exe", ergebnis: "dict | None" = None):
        gui = mock.Mock()
        gui._t = _t("de")
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        gui.status = []
        gui._set_status = gui.status.append
        gui._UNTERBROCHEN_NUR_LESEND = KLASSE._UNTERBROCHEN_NUR_LESEND
        gui._cli_mode = False
        gui._cli_wiederherstellen = False
        gui._EINBAU_PRUEFEN_MODI = KLASSE._EINBAU_PRUEFEN_MODI
        gui._wiederherstellen_ohne_fenster = lambda exe, quelle: KLASSE._wiederherstellen_ohne_fenster(gui, exe, quelle)
        gui._calc_generation = 7
        gui._forge_befehlszeile = lambda: forge
        gui._ask_yesno_threadsafe.return_value = antwort
        gui._wiederherstellen_im_wartefenster.return_value = ergebnis or {
            "wiederhergestellt": True, "abgebrochen": False, "fehler": "", "zeilen": ["[Prüfung] Spiel.exfat: nichts eingebaut\n"],
            "merkmale": ("sce_sys/playgo-chunk.dat", None)}
        gui._haken_nach_quelle_setzen.return_value = ["[Prüfung] PlayGo angehakt\n"]
        return gui

    def _start(self, gui, aufgabe: str = "exfat_to_folder", quelle: "str | None" = None):
        with mock.patch.object(APP.messagebox, "showerror") as meldung:
            ergebnis = KLASSE._unterbrochenes_beim_start_klaeren(gui, aufgabe, quelle or self.bild)
        return ergebnis, meldung

    def test_der_start_klaert_vor_seinen_pruefungen_und_rueckfragen(self) -> None:
        """Bis zum Nachtrag am 28.12.2026 kam die Frage im Arbeitsfaden - nach Quellpruefung, Einbau-Fragen, Vorabpruefung und Platz."""
        quelltext = inspect.getsource(KLASSE._launch_task)
        klaeren = quelltext.index("if not self._unterbrochenes_beim_start_klaeren(mode, src):")
        for danach in ("self._validate_source_path(src, mode)", 'self.console_view.delete("1.0", tk.END)',
                       "self._vorab_log_ausgeben()", "self.is_running = True"):
            with self.subTest(danach=danach):
                self.assertLess(klaeren, quelltext.index(danach))

    def test_startet_nichts_gilt_der_erfolg_des_vorigen_laufs_nicht_weiter(self) -> None:
        """Fenstermessung 28.12.2026: Nach "Nein" stand ``_last_task_ok`` noch vom Lauf davor - "Herunterfahren nach Erfolg" liest es.

        Als die Frage noch im Arbeitsfaden kam, endete der Lauf an dieser Stelle als Abbruch und setzte die Marke selbst zurueck."""
        gui = mock.Mock()
        gui._archiv_laeuft = False
        gui._vorgang_laeuft_noch.return_value = False
        gui._werkzeug_arbeitet_an.return_value = False
        gui._seite7_uebergibt = True
        gui._interner_start = True
        gui.source_path.get.return_value = self.bild
        gui.current_mode.get.return_value = "exfat_to_folder"
        gui.dest_path.get.return_value = self.ordner
        gui._last_task_ok = True
        gui._unterbrochenes_beim_start_klaeren.return_value = False
        with mock.patch.object(APP.messagebox, "showerror") as meldung:
            KLASSE._launch_task(gui)
        gui._unterbrochenes_beim_start_klaeren.assert_called_once_with("exfat_to_folder", self.bild)
        self.assertIs(False, gui._last_task_ok)
        gui._validate_source_path.assert_not_called()
        meldung.assert_not_called()

    def test_ohne_protokoll_und_wo_nur_angesehen_wird_fragt_niemand(self) -> None:
        heil = os.path.join(self.ordner, "Heil.exfat")
        Path(heil).write_bytes(b"abbild")
        faelle = {"kein Protokoll daneben": ("exfat_to_folder", heil, False),
                  "ein Ordner": ("pack_folder", self.ordner, False),
                  "die Sammelkonvertierung klaert je Quelle selbst": ("batch_convert", self.bild, False),
                  "nur ansehen": ("inspect", self.bild, False), "nur pruefen": ("dump_validator", self.bild, False),
                  "ohne Fenster und ohne Protokoll daneben": ("exfat_to_folder", heil, True)}
        for name, (aufgabe, quelle, cli) in faelle.items():
            with self.subTest(name):
                gui = self._gui()
                gui._cli_mode = cli
                gui._start_log = ["Rest von einem frueheren Start\n"]
                ergebnis, meldung = self._start(gui, aufgabe, quelle)
                self.assertIs(True, ergebnis)
                gui._ask_yesno_threadsafe.assert_not_called()
                gui._wiederherstellen_im_wartefenster.assert_not_called()
                meldung.assert_not_called()
                self.assertEqual([], gui.protokoll)
                self.assertEqual([], gui._start_log, "Zeilen eines frueheren Starts gelten nicht mehr")

    def test_ja_stellt_wieder_her_prueft_die_quelle_neu_und_zieht_die_haken_nach(self) -> None:
        gui = self._gui(True)
        ergebnis, meldung = self._start(gui)
        self.assertIs(True, ergebnis)
        meldung.assert_not_called()
        titel, frage = gui._ask_yesno_threadsafe.call_args.args[:2]
        self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
        self.assertIn("„Spiel.exfat“", frage)
        self.assertIn("Spiel.exfat.forge-undo", frage)
        gui._wiederherstellen_im_wartefenster.assert_called_once_with("forge.exe", self.bild, pruefen=True)
        namen = [aufruf[0] for aufruf in gui.mock_calls if aufruf[0] in (
            "_ask_yesno_threadsafe", "_wiederherstellen_im_wartefenster", "_haken_nach_quelle_setzen")]
        self.assertEqual(["_ask_yesno_threadsafe", "_wiederherstellen_im_wartefenster", "_haken_nach_quelle_setzen"], namen)
        gui._haken_nach_quelle_setzen.assert_called_once_with(
            {"ampr_playgo_var": "sce_sys/playgo-chunk.dat", "dlc_integrate_var": None})
        zeilen = [_t()("progress.log_taetigkeit", text=_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat")),
                  _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat") + "\n",
                  "[Prüfung] Spiel.exfat: nichts eingebaut\n"]
        self.assertEqual(zeilen, gui.protokoll, "sofort im Protokoll: beide Schritte, dann die neue Pruefung der Quelle")
        self.assertEqual(zeilen + ["[Prüfung] PlayGo angehakt\n"], gui._start_log,
                         "dieselben Zeilen fuer den Anfang des Laufs - der Start leert das Protokoll")
        self.assertEqual((os.path.normcase(os.path.abspath(self.bild)), int(os.path.getmtime(self.bild))),
                         gui._einbauten_geprueft_fuer, "die Pruefung beim Waehlen gilt fuer diesen Stand als erledigt")
        gui._quelle_einbauten_anstossen.assert_not_called()
        self.assertEqual([], gui.status)

    def test_ohne_neue_pruefung_bleiben_die_haken_wie_sie_sind(self) -> None:
        gui = self._gui(True, ergebnis={"wiederhergestellt": True, "abgebrochen": False, "fehler": "", "zeilen": None,
                                        "merkmale": None})
        ergebnis, _meldung = self._start(gui)
        self.assertIs(True, ergebnis)
        gui._haken_nach_quelle_setzen.assert_not_called()
        self.assertEqual(2, len(gui._start_log))

    def test_aufgaben_ohne_pruefung_beim_waehlen_bekommen_keine_zeilen_und_haken(self) -> None:
        """Gegenlesen 28.12.2026: Der AMPR EMU Manager bekam nach dem Wiederherstellen ``[Pruefung]``-Zeilen und die Haken PlayGo und
        DLC EMU, obwohl das Waehlen der Quelle sie dort nie setzt (``_EINBAU_PRUEFEN_MODI``)."""
        self.assertNotIn("ampr_manager", KLASSE._EINBAU_PRUEFEN_MODI)
        gui = self._gui(True, ergebnis={"wiederhergestellt": True, "abgebrochen": False, "fehler": "", "zeilen": None,
                                        "merkmale": None})
        gui._einbauten_geprueft_fuer = ("alt", 1)
        ergebnis, _meldung = self._start(gui, "ampr_manager")
        self.assertIs(True, ergebnis)
        gui._wiederherstellen_im_wartefenster.assert_called_once_with("forge.exe", self.bild, pruefen=False)
        gui._haken_nach_quelle_setzen.assert_not_called()
        self.assertEqual(2, len(gui._start_log), "nur die beiden Schritte")
        self.assertIsNone(gui._einbauten_geprueft_fuer, "eine fruehere Pruefung sah das halb geaenderte Abbild")

    def test_beginnt_der_start_nur_von_vorn_bleiben_seine_zeilen(self) -> None:
        """Gegenlesen 28.12.2026: Nach "anderes Format" in der Rueckfrage zu Rucklern beginnt ``_launch_task`` von vorn. Der zweite
        Durchgang fand neben der Quelle nichts mehr und leerte ``_start_log`` - die Schritte des Starts fehlten im Protokoll des Laufs."""
        os.remove(self.journal)                     # der erste Durchgang hat wiederhergestellt
        gui = self._gui()
        gui._start_log = []
        gui._start_log_uebernahme = ["stellt wieder her\n", "wiederhergestellt\n"]
        ergebnis, _meldung = self._start(gui)
        self.assertIs(True, ergebnis)
        self.assertEqual(["stellt wieder her\n", "wiederhergestellt\n"], gui._start_log)
        self.assertIsNone(gui._start_log_uebernahme, "einmal - der naechste Start beginnt leer")
        self._start(gui)
        self.assertEqual([], gui._start_log)

    def test_die_ruckler_frage_reicht_die_zeilen_an_den_neuen_durchgang(self) -> None:
        gui = mock.Mock()
        gui._archiv_laeuft = False
        gui._vorgang_laeuft_noch.return_value = False
        gui._werkzeug_arbeitet_an.return_value = False
        gui._seite7_uebergibt = True
        gui._interner_start = True
        gui.source_path.get.return_value = self.bild
        gui.current_mode.get.return_value = "exfat_to_folder"
        gui.dest_path.get.return_value = self.ordner
        gui._unterbrochenes_beim_start_klaeren.side_effect = (
            lambda _aufgabe, _quelle: setattr(gui, "_start_log", ["wiederhergestellt\n"]) or True)
        gui._validate_source_path.return_value = ""
        gui._validate_requested_conversion.return_value = ""
        gui._umhuellenden_weg_klaeren.return_value = True
        gui._ruckler_rueckfrage.return_value = ("anderes", "exfat")
        gesehen: list = []
        gui._launch_task.side_effect = lambda: gesehen.append(list(gui._start_log_uebernahme))
        with mock.patch.object(APP.messagebox, "showerror") as meldung:
            KLASSE._launch_task(gui)
        meldung.assert_not_called()
        self.assertEqual([["wiederhergestellt\n"]], gesehen, "der Durchgang, der jetzt von vorn beginnt, bekommt die Zeilen mit")

    def test_ohne_fenster_und_ohne_den_schalter_beginnt_nichts(self) -> None:
        """Gegenlesen 28.12.2026: Auf der Kommandozeile klaerte das erst der Arbeitsfaden - nach den Pruefungen des Starts, die noch
        das halb geaenderte Abbild lasen."""
        gui = self._gui()
        gui._cli_mode = True
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            ergebnis, meldung = self._start(gui)
        self.assertIs(False, ergebnis)
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        gui._wiederherstellen_im_wartefenster.assert_not_called()
        grund = _t()("ps5pkg.forge_unterbrochen_cli", name="Spiel.exfat", journal="Spiel.exfat.forge-undo")
        meldung.assert_called_once_with(_t()("ps5pkg.forge_unterbrochen_titel"), grund)
        self.assertEqual([_t()("log.auto.0088", v0=grund)], gui.protokoll)
        self.assertIn("--wiederherstellen", grund)
        self.assertTrue(os.path.exists(self.journal), "nichts wird angefasst")

    def test_ohne_fenster_stellt_der_schalter_gleich_beim_start_wieder_her(self) -> None:
        gui = self._gui()
        gui._cli_mode = gui._cli_wiederherstellen = True
        with mock.patch.object(fc, "wiederherstellen",
                               side_effect=lambda _exe, bild, **_k: os.remove(bild + fc.JOURNAL_ENDUNG)) as wieder:
            ergebnis, meldung = self._start(gui)
        self.assertIs(True, ergebnis)
        meldung.assert_not_called()
        self.assertEqual(("forge.exe", self.bild), wieder.call_args.args)
        gui._ask_yesno_threadsafe.assert_not_called()
        gui._wiederherstellen_im_wartefenster.assert_not_called()
        gui._wiederhergestellte_quelle_vergessen.assert_called_once_with(self.bild)
        self.assertEqual([_t()("progress.log_taetigkeit", text=_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat")),
                          _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat") + "\n"], gui.protokoll)
        self.assertEqual([], gui._start_log, "ohne Fenster steht jede Zeile sofort in der Ausgabe - nichts zum Wiederholen")

    def test_ohne_fenster_beginnt_nichts_wenn_forge_scheitert_oder_die_datei_belegt_ist(self) -> None:
        belegt = fc.EIGENE_SAETZE["wird_geaendert"].format(pfad=self.bild)
        for name, satz, erwartet in (("Forge scheitert", KEINS, None),
                                     ("inzwischen in Gebrauch", belegt, _t()("ps5pkg.forge_wird_geaendert", pfad=self.bild))):
            with self.subTest(name):
                gui = self._gui()
                gui._cli_mode = gui._cli_wiederherstellen = True
                with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(satz)):
                    ergebnis, meldung = self._start(gui)
                self.assertIs(False, ergebnis)
                grund = meldung.call_args.args[1]
                self.assertEqual(_t()("log.auto.0088", v0=grund), gui.protokoll[-1])
                if erwartet is None:
                    self.assertIn("kein Protokoll zum Rückgängigmachen", grund)
                    self.assertNotIn("could not be settled", grund)
                else:
                    self.assertEqual(erwartet, grund)
                gui._wiederhergestellte_quelle_vergessen.assert_not_called()

    def test_nein_ist_ein_abbruch_ohne_fehlerfenster(self) -> None:
        gui = self._gui(False)
        ergebnis, meldung = self._start(gui)
        self.assertIs(False, ergebnis)
        meldung.assert_not_called()
        gui._wiederherstellen_im_wartefenster.assert_not_called()
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.exfat") + "\n"], gui.protokoll)
        self.assertEqual([_t()("status.cancelled")], gui.status)
        self.assertEqual([], gui._start_log)
        self.assertTrue(os.path.exists(self.journal), "nach Nein bleibt alles, wie es ist")

    def test_scheitert_forge_steht_der_grund_im_protokoll_und_in_einer_meldung(self) -> None:
        gui = self._gui(True, ergebnis={"wiederhergestellt": False, "abgebrochen": False, "fehler": "Der Grund.", "zeilen": None,
                                        "merkmale": None})
        ergebnis, meldung = self._start(gui)
        self.assertIs(False, ergebnis)
        meldung.assert_called_once_with(_t()("ps5pkg.forge_unterbrochen_titel"), "Der Grund.")
        self.assertEqual(_t()("log.auto.0088", v0="Der Grund."), gui.protokoll[-1])
        self.assertNotIn(_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat") + "\n", gui.protokoll)
        gui._haken_nach_quelle_setzen.assert_not_called()
        self.assertEqual([], gui._start_log)

    def test_abbrechen_im_wartefenster_startet_nichts(self) -> None:
        gui = self._gui(True, ergebnis={"wiederhergestellt": False, "abgebrochen": True, "fehler": "", "zeilen": None,
                                        "merkmale": None})
        ergebnis, meldung = self._start(gui)
        self.assertIs(False, ergebnis)
        meldung.assert_not_called()
        self.assertEqual([_t()("status.cancelled")], gui.status)
        gui._quelle_einbauten_anstossen.assert_not_called()
        gui._haken_nach_quelle_setzen.assert_not_called()
        self.assertEqual(1, len(gui.protokoll), "nur die Zeile, dass wiederhergestellt wird")

    def test_war_forge_beim_abbrechen_schon_fertig_wird_die_quelle_neu_geprueft(self) -> None:
        """Die Quelle ist dann wiederhergestellt: Was das Programm ueber sie weiss, galt dem halb geaenderten Abbild."""
        gui = self._gui(True, ergebnis={"wiederhergestellt": True, "abgebrochen": True, "fehler": "", "zeilen": None,
                                        "merkmale": None})
        gui._einbauten_geprueft_fuer = ("alt", 1)
        ergebnis, _meldung = self._start(gui, "universal_convert")
        self.assertIs(False, ergebnis)
        self.assertEqual(_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat") + "\n", gui.protokoll[-1])
        self.assertIsNone(gui._einbauten_geprueft_fuer)
        gui._quelle_einbauten_anstossen.assert_called_once_with(self.bild, "universal_convert", 7)
        self.assertEqual([_t()("status.cancelled")], gui.status)
        self.assertEqual([], gui._start_log)

    def test_ist_die_datei_in_gebrauch_wird_nicht_gefragt(self) -> None:
        """Dump Forge aendert sie vielleicht gerade noch in einem anderen Fenster - ein Wiederherstellen zerstoerte das Abbild."""
        gui = self._gui(True)
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.bild, wer="ps5-dump-forge")
        with mock.patch.object(fc, "gebrauch_fehler", return_value=satz) as sperre:
            ergebnis, meldung = self._start(gui)
        sperre.assert_called_once_with(self.bild)
        self.assertIs(False, ergebnis)
        text = _t()("ps5pkg.forge_in_gebrauch", pfad=self.bild, wer="ps5-dump-forge")
        meldung.assert_called_once_with(_t()("ps5pkg.forge_unterbrochen_titel"), text)
        self.assertEqual([_t()("log.auto.0088", v0=text)], gui.protokoll)
        gui._ask_yesno_threadsafe.assert_not_called()
        gui._wiederherstellen_im_wartefenster.assert_not_called()

    def test_ohne_dump_forge_startet_nichts_und_der_grund_steht_da(self) -> None:
        """Bis zum Nachtrag liefen die eigenen Wege des Programms dann wie bisher - am halb geaenderten Abbild, ohne ein Wort."""
        gui = self._gui(True, forge=None)
        ergebnis, meldung = self._start(gui)
        self.assertIs(False, ergebnis)
        grund = _t()("ps5pkg.forge_unterbrochen_ohne_forge", name="Spiel.exfat", journal="Spiel.exfat.forge-undo")
        meldung.assert_called_once_with(_t()("ps5pkg.forge_unterbrochen_titel"), grund)
        self.assertEqual([_t()("log.auto.0088", v0=grund)], gui.protokoll)
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertIn("Dump-Forge-CLI", grund)

    def test_der_lauf_wiederholt_am_anfang_was_der_start_getan_hat(self) -> None:
        gui = mock.Mock()
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        gui._start_log = ["[…] stellt wieder her\n", "wiederhergestellt\n"]
        gui._vorab_log = ["[Vorab] Pfad\n"]
        KLASSE._vorab_log_ausgeben(gui)
        self.assertEqual(["[…] stellt wieder her\n", "wiederhergestellt\n", "[Vorab] Pfad\n"], gui.protokoll)
        self.assertEqual(([], []), (gui._start_log, gui._vorab_log), "einmal, nicht bei jedem Lauf wieder")
        KLASSE._vorab_log_ausgeben(gui)
        self.assertEqual(3, len(gui.protokoll))


# ------------------------------------------------------------------------------------------------ das kleine Fenster
class WartefensterTests(_Ablage):
    """``_wiederherstellen_im_wartefenster`` am echten (versteckten) Programmfenster; ersetzt ist nur Dump Forge."""

    @classmethod
    def setUpClass(cls) -> None:
        import tkinter as tk
        try:
            wurzel = tk._default_root or tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("Keine Anzeige verfuegbar")
        wurzel.withdraw()
        cls.app = APP.PS5ConverterGUI(wurzel)
        cls.app._current_language = "de"

    def _lauf(self, wieder, pruefen=None, im_fenster=None, mit: "dict | None" = None):
        """Laesst das Fenster laufen. ``im_fenster(fenster)`` wird 150 ms nach dem Oeffnen im Hauptfaden gerufen."""
        app = self.app
        fenster: list = []
        echt = app._build_modern_toplevel

        def bauen(*a, **k):
            neu = echt(*a, **k)
            fenster.append(neu)
            if im_fenster is not None:
                neu.after(150, lambda: im_fenster(neu))

            def notbremse() -> None:                # haengt der Takt, soll der Testlauf nicht stehen bleiben
                try:
                    if neu.winfo_exists():
                        neu.destroy()
                except Exception:  # noqa: BLE001
                    pass
            neu.after(30000, notbremse)
            return neu

        with mock.patch.object(app, "_build_modern_toplevel", side_effect=bauen), \
                mock.patch.object(fc, "wiederherstellen", side_effect=wieder) as aufruf, \
                mock.patch.object(app, "_quelle_einbauten_zeilen", side_effect=pruefen or (lambda *a, **k: None)) as pruefung:
            beginn = time.monotonic()
            ergebnis = app._wiederherstellen_im_wartefenster("forge.exe", self.bild, **(mit or {}))
            dauer = time.monotonic() - beginn
        self.assertEqual(1, len(fenster))
        self.assertFalse(fenster[0].winfo_exists(), "das Fenster schliesst sich selbst")
        self.assertLess(dauer, 25, "nicht ueber die Notbremse beendet")
        return ergebnis, aufruf, pruefung

    @staticmethod
    def _kreuz(fenster) -> None:
        """Das Kreuz des Fensters (``WM_DELETE_WINDOW``) - dasselbe wie ABBRECHEN und Esc."""
        fenster.tk.call(fenster.tk.call("wm", "protocol", fenster._w, "WM_DELETE_WINDOW"))

    def test_forge_laeuft_im_faden_und_danach_wird_die_quelle_neu_geprueft(self) -> None:
        app = self.app
        schluessel = os.path.normcase(os.path.abspath(self.bild))
        app._quellfakten_zwischen = {schluessel: "halb", "andere": "bleibt"}
        app._ausgabe_cache = {(schluessel, "{name}"): "Halb [PPSA00001]", ("andere", "{name}"): "Bleibt"}
        app._sidebar_fw_merker = {("irgendwas",): ("", (), "")}
        faeden: list = []

        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            faeden.append(threading.current_thread())
            self.assertFalse(abbruch())
            time.sleep(0.3)
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        def pruefen(quelle, aktuell, haken_setzen):
            self.assertFalse(os.path.exists(self.journal), "geprueft wird das wiederhergestellte Abbild")
            self.assertEqual({"andere": "bleibt"}, app._quellfakten_zwischen)
            self.assertTrue(aktuell())
            haken_setzen("sce_sys/playgo-chunk.dat", "")
            return ["[Prüfung] neu\n"]

        ergebnis, aufruf, pruefung = self._lauf(wieder, pruefen)
        self.assertEqual({"wiederhergestellt": True, "abgebrochen": False, "fehler": "", "zeilen": ["[Prüfung] neu\n"],
                          "merkmale": ("sce_sys/playgo-chunk.dat", "")}, ergebnis)
        self.assertEqual(("forge.exe", self.bild), aufruf.call_args.args)
        self.assertEqual(1, pruefung.call_count)
        self.assertEqual("forge-wiederherstellen", faeden[0].name)
        self.assertIsNot(threading.main_thread(), faeden[0], "nicht im Hauptfaden: das Fenster bleibt bedienbar")
        self.assertEqual({("andere", "{name}"): "Bleibt"}, app._ausgabe_cache, "der Ergebnisname galt dem halb geaenderten Abbild")
        self.assertEqual({}, app._sidebar_fw_merker)

    def test_forges_grund_kommt_uebersetzt_zurueck(self) -> None:
        ergebnis, _aufruf, pruefung = self._lauf(mock.Mock(side_effect=wz.Fehler(KEINS)))
        self.assertEqual((False, False), (ergebnis["wiederhergestellt"], ergebnis["abgebrochen"]))
        self.assertIn("kein Protokoll zum Rückgängigmachen", ergebnis["fehler"])
        self.assertNotIn("could not be settled", ergebnis["fehler"])
        pruefung.assert_not_called()

    def test_oeffnet_ein_anderes_programm_die_datei_nach_der_frage_ist_es_kein_fehler_von_forge(self) -> None:
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.bild, wer="ps5-dump-forge")
        ergebnis, _aufruf, _pruefung = self._lauf(mock.Mock(side_effect=wz.Fehler(satz)))
        self.assertEqual(_t()("ps5pkg.forge_in_gebrauch", pfad=self.bild, wer="ps5-dump-forge"), ergebnis["fehler"])

    def test_ein_unerwarteter_fehler_laesst_das_fenster_nicht_stehen(self) -> None:
        ergebnis, _aufruf, pruefung = self._lauf(mock.Mock(side_effect=RuntimeError("unerwartet")))
        self.assertFalse(ergebnis["wiederhergestellt"])
        self.assertIn("unerwartet", ergebnis["fehler"])
        pruefung.assert_not_called()

    def test_abbrechen_beendet_forge_und_das_protokoll_bleibt(self) -> None:
        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            ende = time.monotonic() + 20
            while not abbruch() and time.monotonic() < ende:
                time.sleep(0.02)
            raise wz.Fehler("abgebrochen")

        ergebnis, _aufruf, pruefung = self._lauf(wieder, im_fenster=self._kreuz)
        self.assertEqual({"wiederhergestellt": False, "abgebrochen": True, "fehler": "", "zeilen": None, "merkmale": None}, ergebnis)
        pruefung.assert_not_called()
        self.assertTrue(os.path.exists(self.journal))

    def test_abbrechen_nach_forges_ende_meldet_die_quelle_trotzdem_als_wiederhergestellt(self) -> None:
        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        def pruefen(quelle, aktuell, haken_setzen):
            ende = time.monotonic() + 20
            while aktuell() and time.monotonic() < ende:
                time.sleep(0.02)
            return None                              # die Pruefung wird nicht mehr gebraucht

        ergebnis, _aufruf, _pruefung = self._lauf(wieder, pruefen, im_fenster=self._kreuz)
        self.assertEqual({"wiederhergestellt": True, "abgebrochen": True, "fehler": "", "zeilen": None, "merkmale": None}, ergebnis)

    def test_abbrechen_waehrend_der_pruefung_schliesst_das_fenster_sofort(self) -> None:
        """Gegenlesen 28.12.2026: Das Fenster blieb mit gesperrtem Knopf stehen, bis die Pruefung der Quelle zurueckkam - bei
        ``.ffpkg`` und ``.pkg`` ein ``inspect`` von Dump Forge, das sich nicht abbrechen laesst."""
        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        ende = threading.Event()
        self.addCleanup(ende.set)

        def pruefen(quelle, aktuell, haken_setzen):
            ende.wait(8)                             # laesst sich nicht abbrechen
            return ["zu spaet\n"]

        beginn = time.monotonic()
        ergebnis, _aufruf, _pruefung = self._lauf(wieder, pruefen, im_fenster=self._kreuz)
        dauer = time.monotonic() - beginn
        ende.set()
        self.assertEqual({"wiederhergestellt": True, "abgebrochen": True, "fehler": "", "zeilen": None, "merkmale": None}, ergebnis)
        self.assertLess(dauer, 4, "nicht auf die Pruefung gewartet")

    def test_ohne_pruefung_wird_die_quelle_danach_nicht_gelesen(self) -> None:
        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        ergebnis, _aufruf, pruefung = self._lauf(wieder, mit={"pruefen": False})
        self.assertEqual({"wiederhergestellt": True, "abgebrochen": False, "fehler": "", "zeilen": None, "merkmale": None}, ergebnis)
        pruefung.assert_not_called()

    def test_solange_das_fenster_steht_beginnt_kein_zweiter_start_und_endet_das_programm_nicht(self) -> None:
        """Gegenlesen 28.12.2026: Strg+Q beendete das Programm ohne Rueckfrage (es lief ja noch keine Aufgabe) und riss Forge mitten
        im Wiederherstellen ab; Strg+B begann einen zweiten Start, der mit "in Gebrauch" abgewiesen wurde."""
        app = self.app
        gesehen: dict = {}

        def wieder(exe, abbild, *, abbruch, popen_extra) -> None:
            ende = time.monotonic() + 20
            while not abbruch() and time.monotonic() < ende:
                time.sleep(0.02)
            raise wz.Fehler("abgebrochen")

        def im_fenster(fenster) -> None:
            try:
                gesehen["steht"] = app._wartefenster_vorholen()
                with mock.patch.object(app, "_vorgang_laeuft_noch") as start_geht_weiter, \
                        mock.patch.object(app, "_arbeit_laeuft") as beenden_geht_weiter:
                    app._on_shortcut_quit()
                    app.on_closing()
                    app._launch_task()
                gesehen["beenden"] = beenden_geht_weiter.call_count
                gesehen["start"] = start_geht_weiter.call_count
                gesehen["beides_lebt"] = bool(fenster.winfo_exists()) and bool(app.root.winfo_exists())
            finally:
                self._kreuz(fenster)

        self.assertIn("forge-wiederherstellen", KLASSE._SCHREIBENDE_FAEDEN, "Neustart und Herunterfahren fragen dann nach")
        self.assertIs(False, app._wartefenster_vorholen(), "vorher steht keins")
        with mock.patch.object(APP.tk.Misc, "bell") as ton:              # kein Ton im Testlauf
            ergebnis, _aufruf, _pruefung = self._lauf(wieder, im_fenster=im_fenster)
        self.assertEqual({"steht": True, "beenden": 0, "start": 0, "beides_lebt": True}, gesehen)
        self.assertEqual(4, ton.call_count, "jedes Mal ein Zeichen, dass es jetzt nicht geht")
        self.assertTrue(ergebnis["abgebrochen"])
        self.assertIsNone(app._wartefenster)
        self.assertIs(False, app._wartefenster_vorholen(), "danach auch nicht mehr")


# ------------------------------------------------------------------------------------------------ beim Waehlen der Quelle
class QuellwahlTests(_Ablage):
    """Die Pruefung beim Waehlen liest ein halb geaendertes Abbild nicht mehr."""

    def test_die_pruefung_sagt_es_in_einer_zeile_und_liest_nichts(self) -> None:
        gui = mock.Mock()
        gui._t = _t("de")
        zeilen = KLASSE._quelle_einbauten_zeilen(gui, self.bild, lambda: True, lambda: True)
        self.assertEqual([_t()("einbau_pruefung.unterbrochen", name="Spiel.exfat", journal="Spiel.exfat.forge-undo")], zeilen)
        self.assertTrue(zeilen[0].startswith("[Prüfung] Spiel.exfat:"))
        gui._einbauten_der_quelle.assert_not_called()
        playgo, dlc, gilt = gui._haken_nach_quelle.call_args.args
        self.assertEqual((None, None), (playgo, dlc), "nicht einsehbar: der Haken fuer das vorige Spiel geht zurueck")
        self.assertTrue(gilt())

    def test_ohne_fenster_sagt_es_der_start_und_nicht_diese_pruefung(self) -> None:
        """Gemessen am 28.12.2026 an der Kommandozeile: Die Zeile kam erst nach dem Start an - hinter der Absage oder hinter
        "ist wiederhergestellt" - und sagte "beim Start fragt das Programm danach"."""
        gui = mock.Mock()
        gui._t = _t("de")
        gui._cli_mode = True
        self.assertEqual([], KLASSE._quelle_einbauten_zeilen(gui, self.bild, lambda: True))
        gui._einbauten_der_quelle.assert_not_called()
        self.assertEqual((None, None), gui._haken_nach_quelle.call_args.args[:2])

    def test_ohne_protokoll_liest_die_pruefung_wie_bisher(self) -> None:
        os.remove(self.journal)
        gui = mock.Mock()
        gui._t = _t("de")
        gui._einbauten_der_quelle.return_value = {"zustand": "unbekannt"}
        zeilen = KLASSE._quelle_einbauten_zeilen(gui, self.bild)
        gui._einbauten_der_quelle.assert_called_once_with(self.bild)
        self.assertEqual([_t()("einbau_pruefung.unbekannt", name="Spiel.exfat")], zeilen[:1])

    def test_die_zeilen_ueber_dem_cover_zeigen_nichts_vom_halb_geaenderten_abbild(self) -> None:
        gui = mock.Mock()
        self.assertEqual({"zustand": "unbekannt", "grund": "unterbrochen"}, KLASSE._einbauten_der_quelle(gui, self.bild))
        gui._bibliothek_einbauten.assert_not_called()
        gui._quellfakten_der_quelle.assert_not_called()
        os.remove(self.journal)
        gui._bibliothek_einbauten.return_value = {"zustand": "ok"}
        self.assertEqual({"zustand": "ok"}, KLASSE._einbauten_der_quelle(gui, self.bild))

    def test_die_merkmale_gehen_an_den_der_sie_haben_will(self) -> None:
        """Der Start setzt die Haken nach dem Wiederherstellen selbst, im Hauptfaden - die Pruefung reicht ihm die Merkmale."""
        os.remove(self.journal)
        gui = mock.Mock()
        gui._t = _t("de")
        gui._einbauten_der_quelle.return_value = {"zustand": "unbekannt"}
        bekommen: list = []
        KLASSE._quelle_einbauten_zeilen(gui, self.bild, haken_setzen=lambda playgo, dlc: bekommen.append((playgo, dlc)))
        self.assertEqual(1, len(bekommen))
        gui._haken_nach_quelle.assert_not_called()

    def test_das_setzen_der_haken_nennt_die_zeilen_die_es_geschrieben_hat(self) -> None:
        class Var:
            def __init__(self, wert: bool) -> None:
                self.wert = wert

            def get(self) -> bool:
                return self.wert

            def set(self, wert: bool) -> None:
                self.wert = wert

        gui = mock.Mock()
        gui._t = _t("de")
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        gui.is_running = False
        gui._HAKEN_NACH_QUELLE = KLASSE._HAKEN_NACH_QUELLE
        gui._haken_auto = {"dlc_integrate_var": True}
        gui._ampr_versionsauswahl = ["0.5.4 ng"]
        gui.ampr_playgo_var, gui.dlc_integrate_var = Var(False), Var(True)
        zeilen = KLASSE._haken_nach_quelle_setzen(gui, {"ampr_playgo_var": "sce_sys/playgo-chunk.dat", "dlc_integrate_var": ""})
        self.assertEqual(2, len(zeilen))
        self.assertEqual(gui.protokoll, zeilen)
        self.assertEqual((True, False), (gui.ampr_playgo_var.get(), gui.dlc_integrate_var.get()))
        gui.is_running = True
        self.assertEqual([], KLASSE._haken_nach_quelle_setzen(gui, {"ampr_playgo_var": "", "dlc_integrate_var": "x"}),
                         "waehrend eines Laufs wird nichts angefasst")


# ------------------------------------------------------------------------------------------------ Seite 7 PKG / FPKG
class PaketSeiteTests(_Ablage):
    """Fenster "7. PKG / FPKG": Auch die Wege ohne Dump Forge fragen - Forge legt sein Protokoll auch neben ein Paket."""

    def setUp(self) -> None:
        super().setUp()
        self.paket = os.path.join(self.ordner, "Spiel.pkg")
        Path(self.paket).write_bytes(b"paket")
        Path(self.paket + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        self.ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(self.ziel)
        self.info = types.SimpleNamespace(titel="Spiel", title_id="PPSA01557", pfad=self.paket, groesse=1000, ist_ordner=False,
                                          ist_quelle=False, groesse_offen=False)

    def _fenster(self, aktion: str, forge: str = "forge.exe", direkt: bool = False):
        reihe = mock.Mock()
        fenster = types.SimpleNamespace(
            t=_t("de"), win=None, _job=None, _uebergabe=None, vor_start=None, _wahl_offen="", _z={"lesen_laeuft": 0},
            aktuell=self.info, _beim_start=["Rest\n"], _staging=[], protokoll=[], fehler=[], format_schluessel="ffpkg",
            aktion_var=types.SimpleNamespace(get=lambda: aktion), ziel_var=types.SimpleNamespace(get=lambda: self.ziel),
            ueberschreiben_var=types.SimpleNamespace(get=lambda: False), g=types.SimpleNamespace(is_running=False))
        fenster._protokoll = fenster.protokoll.append
        fenster._fehler = fenster.fehler.append
        fenster._pruefung_laeuft = lambda info: False
        fenster._abbild_direkt_moeglich = lambda info: direkt
        fenster._werkzeug = lambda: "ffpfsc-pkg-tool.exe"
        fenster._werkzeug_forge = lambda: forge
        fenster._arbeitsordner = lambda: self.ordner
        fenster._merken = lambda *a: None
        fenster._platz_reicht = lambda *a, **k: True
        for name in ("_job_starten", "_konsole_starten", "_forge_bauen_starten", "_lauf_wiederherstellen", "_lauf_extrahieren",
                     "_lauf_pruefen"):
            setattr(fenster, name, getattr(reihe, name))
        fenster._wiederherstellen_fragen = lambda info: pf.Ps5PkgFenster._wiederherstellen_fragen(fenster, info)
        fenster._wiederherstellen_dann_starten = lambda info: pf.Ps5PkgFenster._wiederherstellen_dann_starten(fenster, info)
        fenster._start_wahl = lambda: pf.Ps5PkgFenster._start_wahl(fenster)
        return fenster, reihe

    def _starten(self, fenster, antwort: bool = True):
        with mock.patch.object(pf.messagebox, "askyesno", return_value=antwort) as frage, \
                mock.patch.object(pf.wz, "dotnet_ordner", return_value="C:\\dotnet"), \
                mock.patch.object(pf.temp_instanzen, "anmelden"), \
                mock.patch.object(pf.plattform, "temp_ordner_anlegen", side_effect=lambda p, z: tempfile.mkdtemp(prefix=p, dir=z)):
            pf.Ps5PkgFenster._starten(fenster)
        return frage

    def test_extrahieren_konsole_und_der_weg_ueber_den_arbeitsordner_fragen_zuerst(self) -> None:
        """Bis zum Nachtrag am 28.12.2026 fragten nur die Wege ueber Dump Forge - die anderen entpackten das Paket, wie es dalag."""
        for aktion in (pf.AKTION_EXTRAHIEREN, pf.AKTION_KONSOLE, pf.AKTION_UMWANDELN):
            with self.subTest(aktion=aktion):
                fenster, reihe = self._fenster(aktion)
                frage = self._starten(fenster, True)
                titel, text = frage.call_args.args[:2]
                self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
                self.assertIn("„Spiel.pkg“", text)
                self.assertEqual(["_job_starten"], [aufruf[0] for aufruf in reihe.mock_calls], "nur der Auftrag wiederherstellen")
                art, lauf, info, ziel = reihe._job_starten.call_args.args
                self.assertEqual(("wiederherstellen", self.info, ""), (art, info, ziel))
                lauf(self.info, "", art)
                reihe._lauf_wiederherstellen.assert_called_once_with(self.info, "", self.ordner, danach="starten",
                                                                     wahl=(aktion, self.ziel, "ffpkg"))
                self.assertEqual([], fenster._beim_start, "Zeilen eines frueher abgebrochenen Starts gelten nicht mehr")
                self.assertEqual(([], []), (fenster.fehler, fenster.protokoll))

    def test_nein_startet_nichts(self) -> None:
        for aktion in (pf.AKTION_EXTRAHIEREN, pf.AKTION_KONSOLE, pf.AKTION_UMWANDELN):
            with self.subTest(aktion=aktion):
                fenster, reihe = self._fenster(aktion)
                self._starten(fenster, False)
                self.assertEqual([], reihe.mock_calls)
                self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.pkg")], fenster.protokoll)
                self.assertTrue(os.path.exists(self.paket + fc.JOURNAL_ENDUNG))

    def test_ohne_protokoll_gehen_die_wege_wie_bisher(self) -> None:
        os.remove(self.paket + fc.JOURNAL_ENDUNG)
        erwartet = {pf.AKTION_EXTRAHIEREN: ("_job_starten", "extrahieren"), pf.AKTION_KONSOLE: ("_konsole_starten", None),
                    pf.AKTION_UMWANDELN: ("_job_starten", "umwandeln")}
        for aktion, (name, art) in erwartet.items():
            with self.subTest(aktion=aktion):
                fenster, reihe = self._fenster(aktion)
                frage = self._starten(fenster, True)
                frage.assert_not_called()
                self.assertEqual([name], [aufruf[0] for aufruf in reihe.mock_calls])
                if art:
                    self.assertEqual(art, reihe._job_starten.call_args.args[0])

    def test_pruefen_sieht_nur_an_und_der_weg_ueber_dump_forge_fragt_selbst(self) -> None:
        fenster, reihe = self._fenster(pf.AKTION_PRUEFEN)
        frage = self._starten(fenster, True)
        frage.assert_not_called()
        self.assertEqual("pruefen", reihe._job_starten.call_args.args[0])
        # Paket -> Abbild im Strom geht ueber Dump Forge: Dort fragt ``_forge_bauen_starten`` (``PaketFensterTests``).
        fenster, reihe = self._fenster(pf.AKTION_UMWANDELN, direkt=True)
        frage = self._starten(fenster, True)
        frage.assert_not_called()
        self.assertEqual(["_forge_bauen_starten"], [aufruf[0] for aufruf in reihe.mock_calls])

    def test_ohne_dump_forge_steht_der_grund_da_und_nichts_startet(self) -> None:
        fenster, reihe = self._fenster(pf.AKTION_EXTRAHIEREN, forge="")
        frage = self._starten(fenster, True)
        frage.assert_not_called()
        self.assertEqual([], reihe.mock_calls)
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_ohne_forge", name="Spiel.pkg", journal="Spiel.pkg.forge-undo")],
                         fenster.fehler)

    def test_ist_die_datei_in_gebrauch_wird_auf_keinem_weg_gefragt(self) -> None:
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.paket, wer="ps5-dump-forge")
        text = _t()("ps5pkg.forge_in_gebrauch", pfad=self.paket, wer="ps5-dump-forge")
        fenster, reihe = self._fenster(pf.AKTION_KONSOLE)
        with mock.patch.object(pf.forge, "gebrauch_fehler", return_value=satz):
            frage = self._starten(fenster, True)
        frage.assert_not_called()
        self.assertEqual([], reihe.mock_calls)
        self.assertEqual([text], fenster.fehler)
        # dieselbe Frage vor dem Bau mit Dump Forge
        fenster, _reihe = self._fenster(pf.AKTION_UMWANDELN)
        with mock.patch.object(pf.forge, "gebrauch_fehler", return_value=satz), \
                mock.patch.object(pf.messagebox, "askyesno") as frage:
            self.assertIs(False, pf.Ps5PkgFenster._wiederherstellen_fragen(fenster, self.info))
        frage.assert_not_called()
        self.assertEqual([text], fenster.fehler)
        self.assertEqual([], fenster.protokoll, "kein 'Nein' im Protokoll - gefragt hat niemand")

    def _ende_fenster(self):
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._job = {"art": "wiederherstellen", "info": self.info, "ziel": ""}
        fenster._staging = []
        fenster._abbruch = False
        fenster._wahl_offen = ""
        fenster.aktuell = self.info
        fenster.pakete = [self.info]
        fenster._ergebnis_namen = {}
        fenster._sperre = threading.Lock()
        fenster._z = {"verworfen": set(), "lesen_laeuft": 0}
        fenster._wiederhergestelltes_uebernehmen = (
            lambda alt, ende: pf.Ps5PkgFenster._wiederhergestelltes_uebernehmen(fenster, alt, ende))
        return fenster

    def test_nach_dem_auftrag_beginnt_starten_von_vorn(self) -> None:
        fenster = self._ende_fenster()
        neu = types.SimpleNamespace(pfad=self.paket)
        fenster._gelesen_uebernehmen.side_effect = lambda fertig, waehlen: setattr(fenster, "aktuell", fertig[0])
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": "", "danach": "starten"})
        fenster._starten.assert_called_once_with()
        fenster._forge_bauen_starten.assert_not_called()
        self.assertIsNone(fenster._job)

    def test_ist_inzwischen_eine_andere_quelle_gewaehlt_startet_der_auftrag_nichts(self) -> None:
        fenster = self._ende_fenster()
        neu = types.SimpleNamespace(pfad=self.paket)
        fenster._gelesen_uebernehmen.side_effect = lambda fertig, waehlen: None      # ``aktuell`` bleibt die alte Quelle
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": "", "danach": "starten"})
        fenster._starten.assert_not_called()
        fenster._forge_bauen_starten.assert_not_called()

    def test_wurde_waehrenddessen_umgestellt_startet_der_auftrag_nichts(self) -> None:
        """Gegenlesen 28.12.2026: Wer waehrend des Wiederherstellens die Aktion umstellte, bekam danach die neue ohne eigenen Klick
        gestartet. Das Ja galt dem, was beim Fragen gewaehlt war (``_start_wahl``: Aktion, Ziel, Zielformat)."""
        neu = types.SimpleNamespace(pfad=self.paket)
        gefragt = (pf.AKTION_EXTRAHIEREN, self.ziel, "ffpkg")
        for name, jetzt, startet in (("unveraendert", gefragt, True),
                                     ("andere Aktion", (pf.AKTION_KONSOLE, self.ziel, "ffpkg"), False),
                                     ("anderes Ziel", (pf.AKTION_EXTRAHIEREN, self.ordner, "ffpkg"), False),
                                     ("anderes Zielformat", (pf.AKTION_EXTRAHIEREN, self.ziel, "exfat"), False)):
            with self.subTest(name):
                fenster = self._ende_fenster()
                fenster._gelesen_uebernehmen.side_effect = lambda fertig, waehlen, f=fenster: setattr(f, "aktuell", fertig[0])
                fenster._start_wahl.return_value = jetzt
                pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": "", "danach": "starten", "wahl": gefragt})
                self.assertEqual(1 if startet else 0, fenster._starten.call_count)
                fenster._forge_bauen_starten.assert_not_called()
                fenster._knoepfe_pruefen.assert_called()

    def test_die_wahl_ist_aktion_ziel_und_zielformat(self) -> None:
        fenster, _reihe = self._fenster(pf.AKTION_KONSOLE)
        self.assertEqual((pf.AKTION_KONSOLE, self.ziel, "ffpkg"), pf.Ps5PkgFenster._start_wahl(fenster))

    def test_der_auftrag_traegt_weiter_was_danach_kommt(self) -> None:
        neu = types.SimpleNamespace(pfad=self.paket, arbeit="")
        wahl = (pf.AKTION_EXTRAHIEREN, self.ziel, "ffpkg")
        for danach, mit, ende in (
                ("starten", {"danach": "starten"}, {"ok": True, "neu": neu, "abbild": "", "danach": "starten"}),
                ("starten mit Wahl", {"danach": "starten", "wahl": wahl},
                 {"ok": True, "neu": neu, "abbild": "", "danach": "starten", "wahl": wahl}),
                ("", {}, {"ok": True, "neu": neu, "abbild": ""})):
            with self.subTest(danach=danach):
                fenster = mock.Mock()
                fenster.t = _t("de")
                fenster._sperre = threading.Lock()
                fenster._z = {}
                fenster._abbruch = False
                fenster._schliesst = False
                fenster._werkzeug_forge = lambda: "forge.exe"
                fenster._popen_extra = lambda: {}
                with mock.patch.object(pf.forge, "wiederherstellen"), mock.patch.object(pf.forge, "abbild_art", return_value=""), \
                        mock.patch.object(pf.wz, "lesen", return_value=neu):
                    pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "", self.ordner, **mit)
                self.assertEqual(ende, fenster._z["fertig"])


# ------------------------------------------------------------------------------------------------ Kommandozeile
class SchalterTests(unittest.TestCase):
    """``--wiederherstellen``: ohne Fenster ist der Schalter die Bestaetigung, wie ``--quelle-loeschen``."""

    def test_der_schalter_ist_bekannt_und_ohne_ihn_aus(self) -> None:
        parser = APP._build_cli_parser()
        self.assertIs(True, parser.parse_args(["--cli", "--wiederherstellen"]).wiederherstellen)
        self.assertIs(False, parser.parse_args(["--cli"]).wiederherstellen)
        hilfe = parser.format_help()
        self.assertIn("--wiederherstellen", hilfe)
        self.assertIn("forge-undo", hilfe)

    def test_der_lauf_ohne_fenster_bekommt_ihn(self) -> None:
        quelltext = inspect.getsource(APP._run_cli)
        self.assertIn('app._cli_wiederherstellen = bool(getattr(args, "wiederherstellen", False))', quelltext)

    def test_die_absage_ohne_fenster_nennt_den_schalter_in_jeder_sprache(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertIn("--wiederherstellen", STRINGS["ps5pkg.forge_unterbrochen_cli"][sprache])

    def test_die_dokumente_nennen_den_schalter(self) -> None:
        for name in ("README.md", "README_DE.md"):
            with self.subTest(name=name):
                self.assertIn("`--wiederherstellen`", (PROJEKT / name).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ Teil eines geteilten Archivs
class KennungTests(unittest.TestCase):
    """Die Pruefung nach Anfang und Groesse beurteilt kein Abbild, dessen Aendern Dump Forge nicht abgeschlossen hat."""

    def test_ein_halb_geaendertes_abbild_wird_erst_nach_dem_wiederherstellen_beurteilt(self) -> None:
        """Gegenlesen 28.12.2026: Die Kommandozeile (``_run_cli``) und die Sammelkonvertierung prueften die Quelle, bevor das
        Wiederherstellen geklaert war. Mitten im Aendern kann ein Abbild dabei "abgeschnitten" heissen - der Lauf endete dann, ohne
        dass ``--wiederherstellen`` zum Zug kam."""
        self.assertEqual(fc.JOURNAL_ENDUNG, abbild_pruefen._FORGE_PROTOKOLL)
        stand = abbild_pruefen.Pruefstand(text=lambda s, **w: s)
        with tempfile.TemporaryDirectory() as ordner:
            for name in ("Spiel.exfat", "Spiel.ffpkg", "Spiel.ffpfsc"):
                with self.subTest(name):
                    bild = os.path.join(ordner, name)
                    Path(bild).write_bytes(b"kein Abbild")
                    self.assertTrue(stand._abbild_kennung_problem(bild), "ohne Protokoll wie bisher")
                    Path(bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
                    self.assertEqual("", stand._abbild_kennung_problem(bild))
                    for aufgabe in ("universal_convert", "batch_convert", "pack_file", "ffpkg_to_ffpfsc"):
                        if aufgabe in ("universal_convert", "batch_convert") or name.endswith(stand._ENDUNGEN.get(aufgabe, ())):
                            self.assertEqual("", stand._validate_source_path(bild, aufgabe), aufgabe)
                    os.remove(bild + fc.JOURNAL_ENDUNG)
                    self.assertTrue(stand._validate_source_path(bild, "universal_convert"), "nach dem Wiederherstellen wieder")

    def test_die_kommandozeile_prueft_die_quelle_mit_derselben_pruefung(self) -> None:
        """``_run_cli`` prueft vor ``_launch_task`` - ueber ``_validate_source_path``, also mit der Ausnahme oben."""
        quelltext = Path(APP.__file__).read_text(encoding="utf-8")
        start = quelltext.index("def _run_cli(")
        ende = quelltext.index("\ndef ", start + 10)
        self.assertIn("error_msg = app._validate_source_path(candidate, mode)", quelltext[start:ende])
        self.assertLess(quelltext.index("error_msg = app._validate_source_path(candidate, mode)", start),
                        quelltext.index("app._launch_task()", start))


class TeilarchivTests(unittest.TestCase):
    """Bis zum Nachtrag am 28.12.2026 nannten nur die Aufgaben 1 und 5 den Grund - Aufgabe 6 schrieb bloss "ungueltige Datei"."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.teil = os.path.join(self._temp.name, "spiel.7z.001")
        Path(self.teil).write_bytes(b"7z\xbc\xaf\x27\x1c")
        self.stand = abbild_pruefen.Pruefstand(text=lambda s, **w: s + "|" + ",".join(sorted(str(v) for v in w.values())))

    def test_jede_aufgabe_nennt_den_grund_mit_dem_rat_der_zu_ihr_passt(self) -> None:
        erwartet = {"pack_folder": "srccheck.teilarchiv", "batch_convert": "srccheck.teilarchiv",
                    "universal_convert": "srccheck.teilarchiv_beides", "ampr_manager": "srccheck.teilarchiv_beides",
                    "dump_validator": "srccheck.teilarchiv_beides"}
        erwartet.update(dict.fromkeys(self.stand._ENDUNGEN, "srccheck.teilarchiv_abbild"))
        self.assertEqual(11, len(erwartet), "alle Aufgaben, die eine Quelle pruefen")
        for aufgabe, schluessel in erwartet.items():
            with self.subTest(aufgabe=aufgabe):
                self.assertEqual(schluessel + "|spiel.7z.001", self.stand._validate_source_path(self.teil, aufgabe))

    def test_was_kein_teil_ist_wird_wie_bisher_geprueft(self) -> None:
        andere = os.path.join(self._temp.name, "spiel.001")
        Path(andere).write_bytes(b"x")
        self.assertTrue(self.stand._validate_source_path(andere, "universal_convert").startswith("srccheck.invalid_file"))
        self.assertTrue(self.stand._validate_source_path(andere, "pack_file").startswith("srccheck.wrong_extension"))
        self.assertEqual("", self.stand._validate_source_path(self.teil, "eine_unbekannte_aufgabe"))

    def test_die_drei_texte_stehen_in_allen_sprachen_und_raten_verschiedenes(self) -> None:
        for schluessel in ("srccheck.teilarchiv", "srccheck.teilarchiv_abbild", "srccheck.teilarchiv_beides"):
            texte = STRINGS[schluessel]
            self.assertEqual(set(SPRACHEN), set(texte))
            for sprache in SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = texte[sprache].format(name="spiel.7z.001")
                    self.assertIn("spiel.7z.001", text)
                    self.assertIn("7-Zip", text)
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertEqual(3, len({STRINGS[s][sprache] for s in (
                    "srccheck.teilarchiv", "srccheck.teilarchiv_abbild", "srccheck.teilarchiv_beides")}))
        self.assertIn("den Spielordner oder die Abbilddatei", STRINGS["srccheck.teilarchiv_beides"]["de"])


if __name__ == "__main__":
    unittest.main()
