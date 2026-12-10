# -*- coding: utf-8 -*-
"""Gesamtpruefung gp5, Sprachlecks (08.12.2026) - jeder Befund in den fuenf Sprachen gemessen.

* S1-1 Groessenfeld neben dem Balken ("Copy: … | Rest: …", "Kompr.", "Obergrenze", Trend "steigend") stand in jeder Sprache
  deutsch-englisch gemischt da.
* S1-2 PKG-Fenster: die drei Zeilen von ``ordner_groesse`` (Dateizahl, Verknuepfungen, unlesbar) kamen deutsch ins Protokoll.
* S1-3 PS4-Aufgaben: falsche Teilgroesse eines Updates hiess "beschaedigt" mit deutschem Klartext dahinter.
* S1-4 Dump Forge: die eigenen Saetze von ``forge_cli`` ("meldet kein Ergebnis", "… weitere Zeilen") blieben deutsch.
* S1-5 PKG-Optionen importieren: Probleme und Unterschiede ("Unbekannt:", "gesetzt", "Einträge") deutsch.
* S1-6 zstd-/LZ4-Packs: "ampr_zstd.band_kurz: x.bin" stand roh im Protokoll.
* S1-7 7-Zip fehlt: der Ordnername stand fest im Text (de 26.06, sonst 26.05) statt aus ``archiv_quelle.ORDNER``.
* S1-8 BACKPORT-Tonwarnung: es/it/fr ohne den Workaround-Satz, fr ohne Leerzeichen vor dem Doppelpunkt.
* S1-9 Bibliothek: falsche Groesse nach dem Senden ("… hat auf der Konsole %d statt %d Byte") roh in jeder Sprache.
* T1-4 Reste-Karte: Gruende "geschuetzt", "geaendert seit dem Finden", "Ordner nicht ganz entfernt" deutsch.
* H1-4 Bibliothek "Starten": der Rat "klogsrv auf Port 3232" stand fest da - auch bei anderem Port und wenn klogsrv mitlief.
"""
from __future__ import annotations

import ast
import os
import queue
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("gp5_sprachen")

from ps5_validator.utils import i18n                            # noqa: E402
from ps5_validator.utils import archiv_quelle                   # noqa: E402
from ps5_validator.utils import forge_cli                       # noqa: E402
from ps5_validator.utils import konsole_ftp                     # noqa: E402
from ps5_validator.utils import ps4pkg_aufgaben                 # noqa: E402
from ps5_validator.utils import ps4pkg_updates                  # noqa: E402
from ps5_validator.utils import ps5_pkg_optionen                # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug                # noqa: E402
from ps5_validator.utils import reste_karte                     # noqa: E402
from ps5_validator.utils import titelstart                      # noqa: E402

HAUPT = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
SPRACHEN = ("de", "en", "es", "it", "fr")
FREMD = ("en", "es", "it", "fr")

#: Deutsche Woerter aus den alten Texten - in en/es/it/fr darf keins stehen.
DEUTSCH = re.compile(r"\b(Kopie|Kompr|Rest|geschrieben|Geschrieben|Obergrenze|Schreiben|stabil|steigend|fallend|Entpacken|"
                     r"Verarb|von|Dateien|Eintraege|Einträge|nicht|lesbar|WARNUNG|mindestens|Teil|statt|meldet|Ergebnis|"
                     r"Ausgabedatei|Unbekannt|gesetzt|leer|Größe|Groesse|Konsole|geschuetzt|geaendert|Ordner)\b")


def setUpModule() -> None:
    pruefumgebung.umlenken("gp5_sprachen")


def _t(sprache: str):
    # Parameter "key" wie PS5ConverterGUI._t - "schluessel" ist ein Platzhaltername (ps5pkg.opt_imp_unbekannt).
    return lambda key, **werte: i18n.translate(sprache, key, **werte)


def _ohne_deutsch(test: unittest.TestCase, sprache: str, text: str) -> None:
    treffer = DEUTSCH.search(text)
    test.assertIsNone(treffer, "%s: deutsches Wort %r in %r" % (sprache, treffer and treffer.group(0), text))


def _app_modul():
    import PS5ImageConverter_Pro_FINAL_revised as APP       # noqa: PLC0415 - schwer, nur wo gebraucht
    return sys.modules.get("PS5ImageConverter_Pro_FINAL_revised", APP)


# ---------------------------------------------------------------------------------------------------------------------
# S1-1 Groessenfeld
# ---------------------------------------------------------------------------------------------------------------------
#: Aufrufe, deren Texte uebersetzt werden (Schluessel und Werte) - ihr Teilbaum zaehlt nicht als fester Satz.
_UEBERSETZER = {"_t", "t", "translate"}


def _feste_saetze(knoten: ast.AST) -> list[str]:
    """Jede Zeichenkette im Ausdruck mit mindestens drei Buchstaben am Stueck (ohne MB/s, ETA, FFPKG) - ausser in Aufrufen von
    ``_t``/``t``/``translate``. Vollstaendig, nicht ``ast.walk`` bis zum ersten Aufruf (gp5 R3T-1)."""
    erlaubt = re.compile(r"MB/s|ETA|FFPKG")
    funde: list[str] = []
    stapel = [knoten]
    while stapel:
        k = stapel.pop()
        if isinstance(k, ast.Call):
            name = getattr(k.func, "attr", None) or getattr(k.func, "id", None)
            if name in _UEBERSETZER:
                continue
        if isinstance(k, ast.Constant) and isinstance(k.value, str):
            if re.search(r"[A-Za-zÄÖÜäöü]{3,}", erlaubt.sub("", k.value)):
                funde.append(k.value)
        stapel.extend(reversed(list(ast.iter_child_nodes(k))))
    return funde


class FortschrittsfeldTests(unittest.TestCase):
    """S1-1: Das Feld neben dem Balken am echten Hauptfenster, alle Zweige, alle Sprachen."""

    ZUSTAND = ("is_running", "monitor_active", "task_stored_str", "task_uncompressed_str", "_pack_infotext",
               "_mess_infotext", "_ffpkg_progress_active", "_ffpkg_progress_percent", "_copy_total_bytes",
               "_copy_done_bytes", "_copy_total_exact", "_copy_rate_bps", "_copy_rate_trend", "_monitor_total_bytes",
               "_monitor_done_bytes", "_monitor_total_exact", "_monitor_rate_bps", "_monitor_source_bytes",
               "task_total_source_bytes", "progress_engine", "_mkpfs_last_engine_phase", "_mkpfs_last_engine_pct",
               "_mkpfs_last_engine_rate_bps", "_mkpfs_last_engine_eta_seconds", "_last_engine_output_ts",
               "task_progress", "task_displayed", "task_current_step", "task_num_steps", "_current_language")

    @classmethod
    def setUpClass(cls) -> None:
        import tkinter as tk                                    # noqa: PLC0415
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = _app_modul().PS5ConverterGUI(cls.root)
        cls.root.withdraw()
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._current_language = "de"
        cls.app.is_running = False

    def _feld(self, sprache: str, **zustand) -> str:
        app = self.app
        fehlt = object()
        alt = {k: getattr(app, k, fehlt) for k in self.ZUSTAND}

        def _zurueck() -> None:
            for k, v in alt.items():
                if v is fehlt:
                    try:
                        delattr(app, k)
                    except AttributeError:
                        pass
                else:
                    setattr(app, k, v)
        self.addCleanup(_zurueck)
        grund = dict(is_running=True, monitor_active=False, task_stored_str="", task_uncompressed_str="",
                     _pack_infotext="", _mess_infotext="", _ffpkg_progress_active=False, _ffpkg_progress_percent=None,
                     _copy_total_bytes=0, _copy_done_bytes=0, _copy_total_exact=False, _copy_rate_bps=0.0,
                     _copy_rate_trend="", _monitor_total_bytes=0, _monitor_done_bytes=0, _monitor_total_exact=False,
                     _monitor_rate_bps=0.0, _monitor_source_bytes=0, task_total_source_bytes=0, progress_engine=None,
                     _mkpfs_last_engine_phase="", _mkpfs_last_engine_pct=None, _mkpfs_last_engine_rate_bps=0.0,
                     _mkpfs_last_engine_eta_seconds=None, _last_engine_output_ts=0.0, task_progress=0.0,
                     task_displayed=0.0, task_current_step=1, task_num_steps=3, _current_language=sprache)
        grund.update(zustand)
        for k, v in grund.items():
            setattr(app, k, v)
        try:
            while True:
                app.engine_output_queue.get_nowait()
        except (queue.Empty, AttributeError):
            pass
        felder: list = []
        with mock.patch.object(app, "_set_progress", side_effect=lambda *a, **k: felder.append(k.get("size_text"))), \
                mock.patch.object(app, "_stillstand_uhr"), mock.patch.object(app, "_lauf_checkpoint_takt"), \
                mock.patch.object(app, "_teil_ereignisse_protokollieren"), \
                mock.patch.object(app, "_log_engine_zeilen"), \
                mock.patch.object(app, "_balken_anzeigewert", return_value=10.0), \
                mock.patch.object(app, "_step_start", return_value=0.0), \
                mock.patch.object(app, "_step_end", return_value=100.0):
            app._update_progress_gui()
        self.assertEqual(1, len(felder))
        return str(felder[0] or "")

    def _vorne(self, sprache: str, schluessel: str) -> str:
        return i18n.STRINGS[schluessel][sprache].split("{")[0]

    def test_kopie_genau_mit_trend(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = self._feld(sprache, _copy_total_bytes=4 * 1024 ** 3, _copy_done_bytes=1024 ** 3,
                                  _copy_total_exact=True, _copy_rate_bps=50 * 1024 ** 2, _copy_rate_trend="steigend")
                self.assertTrue(text.startswith(self._vorne(sprache, "progress.size_copy")), text)
                self.assertIn("(%s)" % i18n.translate(sprache, "progress.trend_steigend"), text)
                if sprache != "de":
                    _ohne_deutsch(self, sprache, text)

    def test_kopie_ungenau(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = self._feld(sprache, _copy_total_bytes=4 * 1024 ** 3, _copy_done_bytes=1024 ** 3,
                                  _copy_rate_bps=50 * 1024 ** 2, _copy_rate_trend="fallend")
                self.assertTrue(text.startswith(self._vorne(sprache, "progress.size_copy_written")), text)
                self.assertIn(self._vorne(sprache, "progress.size_upper_bound"), text)
                if sprache != "de":
                    _ohne_deutsch(self, sprache, text)

    def test_schreiben_genau_und_ungenau(self) -> None:
        for sprache in SPRACHEN:
            for genau, schluessel in ((True, "progress.size_write"), (False, "progress.size_write_written")):
                with self.subTest(sprache=sprache, genau=genau):
                    text = self._feld(sprache, _monitor_total_bytes=4 * 1024 ** 3, _monitor_done_bytes=1024 ** 3,
                                      _monitor_total_exact=genau, _monitor_rate_bps=20 * 1024 ** 2)
                    self.assertTrue(text.startswith(self._vorne(sprache, schluessel)), text)
                    if sprache != "de":
                        _ohne_deutsch(self, sprache, text)

    def test_komprimieren_und_entpacken(self) -> None:
        for sprache in SPRACHEN:
            for phase in ("compress", "extract", "verify"):
                with self.subTest(sprache=sprache, phase=phase):
                    text = self._feld(sprache, _mkpfs_last_engine_phase=phase, _mkpfs_last_engine_pct=40.0,
                                      _mkpfs_last_engine_rate_bps=30 * 1024 ** 2, _last_engine_output_ts=time.monotonic(),
                                      _monitor_source_bytes=8 * 1024 ** 3)
                    if phase == "compress":
                        self.assertTrue(text.startswith(self._vorne(sprache, "progress.size_compress")), text)
                    else:
                        self.assertTrue(text.startswith(i18n.translate(sprache, "progress.size_phase_" + phase)), text)
                    if sprache != "de":
                        _ohne_deutsch(self, sprache, text)

    def test_im_quelltext_kein_fester_satz_mehr(self) -> None:
        """Jede Zuweisung an ``new_size`` in ``_update_progress_gui`` traegt nur Zahlen, Einheiten und Trenner."""
        baum = ast.parse(HAUPT.read_text(encoding="utf-8"))
        funktion = next(k for k in ast.walk(baum)
                        if isinstance(k, ast.FunctionDef) and k.name == "_update_progress_gui")
        funde = []
        zuweisungen = 0
        for k in ast.walk(funktion):
            ziele = []
            if isinstance(k, ast.Assign):
                ziele = [z for z in k.targets if isinstance(z, ast.Name) and z.id == "new_size"]
            elif isinstance(k, ast.AugAssign) and isinstance(k.target, ast.Name) and k.target.id == "new_size":
                ziele = [k.target]
            if not ziele:
                continue
            zuweisungen += 1
            funde.extend((k.lineno, text) for text in _feste_saetze(k.value))
        self.assertGreaterEqual(zuweisungen, 20, "die Pruefung findet die Zuweisungen nicht mehr")
        self.assertEqual([], funde)

    def test_pruefung_sieht_saetze_hinter_einem_aufruf(self) -> None:
        """R3T-1: Die Wache brach vorher beim ersten Aufruf ab (``ast.walk`` geht in die Breite) - ``" Rest: "`` hinter
        ``self._fmt(a)`` sah sie nie. Ein uebersetzter Text (``self._t(...)``) bleibt ausgenommen."""
        ausdruck = ast.parse('self._fmt(a) + " Rest: " + b', mode="eval").body
        self.assertEqual([" Rest: "], _feste_saetze(ausdruck))
        ausdruck = ast.parse('self._fmt(a) + self._t("progress.size_copy", x="Kopieren")', mode="eval").body
        self.assertEqual([], _feste_saetze(ausdruck))

    def test_breite_fuer_alle_sprachen(self) -> None:
        muster = _app_modul().PS5ConverterGUI._fortschrittstext_muster()
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertTrue(any(z.startswith(self._vorne(sprache, "progress.size_copy")) for z in muster))


# ---------------------------------------------------------------------------------------------------------------------
# S1-2 PKG-Fenster: Zeilen von ordner_groesse
# ---------------------------------------------------------------------------------------------------------------------
class OrdnerGroesseZeilenTests(unittest.TestCase):

    def _lesbar(self, sprache: str, zeile: str) -> str:
        from ps5_validator.ui import ps5_pkg_fenster              # noqa: PLC0415
        fenster = SimpleNamespace(t=_t(sprache), _LESBAR=ps5_pkg_fenster.Ps5PkgFenster._LESBAR)
        return ps5_pkg_fenster.Ps5PkgFenster._lesbar(fenster, zeile)

    def _zeilen(self, **ergebnis) -> list[str]:
        zeilen: list[str] = []
        wert = SimpleNamespace(**{**dict(abgebrochen=False, verknuepfungen=0, beispiele=[], fehler=0,
                                         summe=3 * 1024 ** 3, dateien=12), **ergebnis})
        with mock.patch.object(ps5_pkg_werkzeug.file_io, "groesse_summieren", return_value=wert):
            try:
                ps5_pkg_werkzeug.ordner_groesse(os.path.join("C:\\x", "Mein Spiel: Teil 2"), melden=zeilen.append)
            except OSError:
                pass
        return zeilen

    def test_alle_drei_zeilen_in_jeder_sprache(self) -> None:
        zeilen = (self._zeilen() + self._zeilen(verknuepfungen=2, beispiele=["a", "b"], fehler=3)
                  + self._zeilen(fehler=2, dateien=0, summe=0))
        self.assertEqual(4, len(zeilen), zeilen)
        for sprache in FREMD:
            for zeile in zeilen:
                with self.subTest(sprache=sprache, zeile=zeile):
                    text = self._lesbar(sprache, zeile)
                    self.assertIn("Mein Spiel: Teil 2", text)
                    _ohne_deutsch(self, sprache, text.replace("Mein Spiel: Teil 2", ""))


# ---------------------------------------------------------------------------------------------------------------------
# S1-3 PS4-Aufgaben
# ---------------------------------------------------------------------------------------------------------------------
class Ps4AufgabenFehlerTests(unittest.TestCase):

    def test_falsche_teilgroesse_eines_updates(self) -> None:
        import test_ps4pkg_updates as tpu                         # noqa: PLC0415 - dessen Testdaten
        basis = tpu.HerunterladenTests("test_falsche_groesse_eines_teils")
        basis.setUp()
        self.addCleanup(basis.tearDown)
        basis.info.verzeichnis.teile[2].hash = ""
        basis.info.verzeichnis.teile[2].groesse = 999
        echt = ps4pkg_updates.herunterladen

        def laden(info, ordner, **kw):
            return echt(info, ordner, oeffnen=basis._oeffnen(), **kw)

        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                aufgabe = ps4pkg_aufgaben.Aufgabe(kennung=1, art="update", titel="x")
                with mock.patch.object(ps4pkg_aufgaben.ps4pkg_updates, "herunterladen", side_effect=laden):
                    with self.assertRaises(ps4pkg_aufgaben.AufgabeFehler) as ctx:
                        ps4pkg_aufgaben.arbeit_update_laden(aufgabe, basis.info, str(basis.wo), _t(sprache))
                text = ps4pkg_aufgaben.Warteschlange(uebersetzer=_t(sprache))._fehlertext(ctx.exception)
                self.assertIn("999", text)
                self.assertIn("3", text)
                _ohne_deutsch(self, sprache, text)

    def test_ota_grund_ohne_deutschen_klartext(self) -> None:
        from ps5_validator.utils import ps4pkg_ota                # noqa: PLC0415
        for fehler in (ps4pkg_ota.OtaFehler("http", "HTTP 500 von /api/x", grund="HTTP 500 /api/x"),
                       ps4pkg_ota.OtaFehler("datei_kurz", "Die Datei endet vor ihrer Groesse: C:\\a.pkg", grund="C:\\a.pkg")):
            for sprache in FREMD:
                with self.subTest(sprache=sprache, schluessel=fehler.schluessel):
                    text = ps4pkg_aufgaben.Warteschlange(uebersetzer=_t(sprache))._fehlertext(
                        ps4pkg_aufgaben._ota_fehler(fehler))
                    self.assertNotEqual(fehler.text, text)
                    _ohne_deutsch(self, sprache, text)


# ---------------------------------------------------------------------------------------------------------------------
# S1-4 Dump Forge: eigene Saetze
# ---------------------------------------------------------------------------------------------------------------------
class ForgeSaetzeTests(unittest.TestCase):

    def test_fehler_und_zeilen_in_jeder_sprache(self) -> None:
        saetze = forge_cli.EIGENE_SAETZE
        faelle = [
            "Fehler: " + saetze["kein_ergebnis"].format(grund=forge_cli._fehlertext("")),
            saetze["ausgabe_fehlt"].format(pfad="C:\\a\\b.pkg"),
            saetze["ng_nicht_drin"].format(fassung="0.4.1"),
        ]
        for sprache in FREMD:
            for text in faelle:
                with self.subTest(sprache=sprache, text=text):
                    erg = forge_cli.fehler_verstaendlich(text, _t(sprache))
                    self.assertNotEqual(text, erg)
                    _ohne_deutsch(self, sprache, erg)
            with self.subTest(sprache=sprache, zeile="weitere"):
                zeile = forge_cli.zeile_verstaendlich(saetze["weitere_zeilen"].format(n=7), _t(sprache))
                self.assertIn("7", zeile)
                self.assertNotIn("weitere", zeile)

    def test_forges_eigene_zeilen_bleiben(self) -> None:
        self.assertEqual("[stage] compress 12%", forge_cli.zeile_verstaendlich("[stage] compress 12%", _t("en")))

    def test_zusammengesetzt_wie_ng_einsetzen(self) -> None:
        """gp5 R2U-6: ``ng_einsetzen`` baut "<edit-Fehler> (<inspect-Fehler>)" - jeder eigene Satz darin wird uebersetzt, der Rest
        bleibt (auch "Dump Forge edit" als Platzhalter, wenn ``edit`` selbst gelang)."""
        saetze = forge_cli.EIGENE_SAETZE
        ohne = saetze["ohne_text"]
        faelle = [
            (ohne + " (inspect: rc 1)", "inspect: rc 1"),
            ("Fehler: " + ohne + " (" + ohne + ")", None),
            ("Dump Forge edit (" + ohne + ")", "Dump Forge edit"),
            ("edit failed (" + saetze["kein_ergebnis"].format(grund=ohne) + ")", "edit failed"),
            (saetze["ausgabe_fehlt"].format(pfad="C:\\a (1)\\b.pkg") + " (inspect: rc 2)", "C:\\a (1)\\b.pkg"),
        ]
        for sprache in FREMD:
            for text, bleibt in faelle:
                with self.subTest(sprache=sprache, text=text):
                    erg = forge_cli.fehler_verstaendlich(text, _t(sprache))
                    self.assertNotEqual(text, erg)
                    _ohne_deutsch(self, sprache, erg)
                    if bleibt:
                        self.assertIn(bleibt, erg)
        # Ein Text ohne eigenen Satz bleibt, wie er ist - auch mit Klammern.
        for text in ("edit failed (inspect: rc 1)", "a (b) (c)", "(x)", "x ()"):
            self.assertEqual(text, forge_cli.fehler_verstaendlich(text, _t("en")))


# ---------------------------------------------------------------------------------------------------------------------
# S1-5 PKG-Optionen importieren
# ---------------------------------------------------------------------------------------------------------------------
class OptionenImportTests(unittest.TestCase):

    def test_probleme_und_unterschiede_in_jeder_sprache(self) -> None:
        opt = ps5_pkg_optionen
        for sprache in FREMD:
            t = _t(sprache)
            with self.subTest(sprache=sprache):
                texte = []
                texte += opt.importieren_pruefen([], t)[1]
                texte += opt.importieren_pruefen({}, t)[1]
                texte += opt.importieren_pruefen({"gibt_es_nicht": 1}, t)[1]
                texte += opt.unterschiede({opt.PASSCODE: ""}, {opt.PASSCODE: "1234", opt.ORDNER: ["a", "b"]}, t)
                texte += opt.unterschiede({opt.PASSCODE: "1234"}, {opt.PASSCODE: ""}, t)
                self.assertEqual(6, len(texte), texte)
                for text in texte:
                    _ohne_deutsch(self, sprache, text.replace(opt.PASSCODE, "").replace(opt.ORDNER, ""))

    def test_das_fenster_reicht_seine_sprache_durch(self) -> None:
        quelle = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_optionen.py").read_text(encoding="utf-8")
        self.assertIn("opt.importieren_pruefen(daten, self.t)", quelle)
        self.assertIn("opt.unterschiede(self.werte_aus_feldern(), gueltig, self.t)", quelle)


# ---------------------------------------------------------------------------------------------------------------------
# S1-6 Pack-Kennungen
# ---------------------------------------------------------------------------------------------------------------------
PACK_DATEIEN = ("ps5_validator/utils/ampr_zstdpack.py", "ps5_validator/utils/ampr_lz4pack.py",
                "ps5_validator/utils/abbild_strom.py", "ps5_validator/utils/ampr_assetpakete.py",
                "PS5ImageConverter_Pro_FINAL_revised.py")
PACK_KENNUNG = re.compile(r"""(?:PackFehler|Lz4PackFehler|ZstdPackFehler|NichtImStrom|Fehler)\(\s*["'](ampr_(?:pack|zstd)\.\w+)(:?)""")


def _pack_kennungen() -> list[tuple[str, bool]]:
    gefunden = set()
    for datei in PACK_DATEIEN:
        for m in PACK_KENNUNG.finditer((PROJEKT / datei).read_text(encoding="utf-8")):
            gefunden.add((m.group(1), bool(m.group(2))))
    return sorted(gefunden)


class PackKennungenTests(unittest.TestCase):

    def test_jede_geworfene_kennung_hat_einen_text(self) -> None:
        kennungen = _pack_kennungen()
        self.assertGreater(len(kennungen), 15)
        for kennung, mit_einzelheit in kennungen:
            soll = kennung + "_detail" if mit_einzelheit else kennung
            with self.subTest(soll=soll):
                self.assertIn(soll, i18n.STRINGS)
                for sprache in SPRACHEN:
                    self.assertTrue(i18n.STRINGS[soll].get(sprache), sprache)
                if mit_einzelheit:
                    self.assertTrue(all("{detail}" in i18n.STRINGS[soll][s] for s in SPRACHEN))

    def test_der_text_im_protokoll_ist_uebersetzt(self) -> None:
        app = _app_modul()
        for sprache in FREMD:
            fenster = SimpleNamespace(_t=_t(sprache))
            for kennung, mit_einzelheit in _pack_kennungen():
                roh = kennung + (": data/x.bin" if mit_einzelheit else "")
                with self.subTest(sprache=sprache, roh=roh):
                    text = app.PS5ConverterGUI._zstd_fehler_text(fenster, Exception(roh))
                    self.assertFalse(text.startswith("ampr_"), text)
                    if mit_einzelheit:
                        self.assertIn("data/x.bin", text)


# ---------------------------------------------------------------------------------------------------------------------
# S1-7 / S1-8 Texte
# ---------------------------------------------------------------------------------------------------------------------
class FesteTexteTests(unittest.TestCase):

    def test_siebenzip_nennt_den_echten_ordner(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "quelle.siebenzip_fehlt", ordner=archiv_quelle.ORDNER)
                self.assertIn(archiv_quelle.ORDNER, text)
                self.assertNotRegex(text.replace(archiv_quelle.ORDNER, ""), r"7-Zip-\d")
        quelle = HAUPT.read_text(encoding="utf-8")
        aufrufe = re.findall(r'_t\("quelle\.siebenzip_fehlt"([^)]*)\)', quelle)
        self.assertTrue(aufrufe)
        self.assertTrue(all("ordner=archiv_quelle.ORDNER" in a for a in aufrufe), aufrufe)

    def test_tonwarnung_mit_workaround_in_jeder_sprache(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "backport.audio_warnung", namen="libSceAudioOut")
                self.assertIn("BACKPORT", text)
        self.assertIn("couvertes : ", i18n.translate("fr", "backport.audio_warnung", namen="x"))
        self.assertIn("läuft möglicherweise", i18n.translate("de", "backport.audio_warnung", namen="x"))


# ---------------------------------------------------------------------------------------------------------------------
# S1-9 Bibliothek: falsche Groesse
# ---------------------------------------------------------------------------------------------------------------------
class GroesseFalschTests(unittest.TestCase):

    def test_datei_senden_gibt_erwartet_und_ist_mit(self) -> None:
        ftp = mock.Mock()
        with mock.patch.object(konsole_ftp, "groesse_fern", return_value=5):
            with self.assertRaises(konsole_ftp.GroesseFalsch) as ctx:
                konsole_ftp.datei_senden(ftp, mock.Mock(), 10, "/data/x.bin")
        self.assertEqual((10, 5, "/data/x.bin"), (ctx.exception.erwartet, ctx.exception.ist, ctx.exception.pfad))

    def test_meldung_der_bibliothek_in_jeder_sprache(self) -> None:
        app = _app_modul()
        groesse = konsole_ftp.GroesseFalsch("/data/x.tmp hat auf der Konsole 5 statt 10 Byte",
                                            erwartet=10, ist=5, pfad="/data/x.tmp")
        try:
            try:
                raise groesse
            except konsole_ftp.GroesseFalsch as innen:
                raise konsole_ftp.FtpFehler("x.tmp nicht schreibbar: %s (nach 3 Versuchen)" % innen) from innen
        except konsole_ftp.FtpFehler as aussen:
            gehuellt = aussen
        for sprache in FREMD:
            fenster = SimpleNamespace(_t=_t(sprache), _fmt_bytes=lambda n: "%d B" % n)
            for fehler in (groesse, gehuellt):
                with self.subTest(sprache=sprache, art=type(fehler).__name__):
                    text = app.PS5ConverterGUI._ftp_fehler_text(fenster, fehler)
                    self.assertIn("/data/x.tmp", text)
                    self.assertIn("10 B", text)
                    self.assertIn("5 B", text)
                    _ohne_deutsch(self, sprache, text)
        fenster = SimpleNamespace(_t=_t("en"), _fmt_bytes=str)
        self.assertEqual("weg", app.PS5ConverterGUI._ftp_fehler_text(fenster, OSError("weg")))

    def test_beide_uebertragungswege_nutzen_den_text(self) -> None:
        quelle = HAUPT.read_text(encoding="utf-8")
        self.assertNotIn('lauf["fehler"] = str(exc)', quelle)
        self.assertEqual(2, quelle.count('lauf["fehler"] = self._ftp_fehler_text(exc)'))


# ---------------------------------------------------------------------------------------------------------------------
# R2S-1 / R2T-3 konsole_ftp: alle Fehlersaetze in der Sprache des Anwenders
# ---------------------------------------------------------------------------------------------------------------------
def _ohne_deutsch_ftp(test: unittest.TestCase, sprache: str, text: str) -> None:
    """Wie :func:`_ohne_deutsch`; das spanische Verb "leer" (lesen) ist kein deutsches "leer"."""
    _ohne_deutsch(test, sprache, re.sub(r"\bleer\b", "", text) if sprache == "es" else text)


def _ftp_fehler_echt() -> "list[tuple[str, BaseException, str]]":
    """Fehler, wie konsole_ftp sie auf den echten Wegen wirft: (Name, Ausnahme, Pfad/Adresse, die der Text nennen muss)."""
    import ftplib
    import io
    faelle: "list[tuple[str, BaseException, str]]" = []

    def fangen(name: str, pfad: str, aufruf) -> None:
        try:
            aufruf()
        except konsole_ftp.FtpFehler as exc:
            faelle.append((name, exc, pfad))
        else:                                                      # pragma: no cover - der Fall hat sich geaendert
            raise AssertionError("%s warf keinen FtpFehler" % name)

    v = mock.Mock()
    v.storbinary.side_effect = ftplib.error_perm("550 Permission denied")
    fangen("datei_ablegen 550", "/data/x/config.ini",
           lambda: konsole_ftp.datei_ablegen(v, io.BytesIO(b"x" * 10), "/data/x/config.ini"))
    fangen("versuche aufgebraucht", "PPSA01234/eboot.bin",
           lambda: konsole_ftp._nach_abriss(ConnectionResetError(10054, "reset"), "PPSA01234/eboot.bin", "127.0.0.1",
                                            2121, 3, 3, 0.0, None, mock.Mock(), konsole_ftp.Fortschritt()))
    with mock.patch.object(konsole_ftp.ftplib.FTP, "connect", side_effect=OSError("timed out")):
        fangen("verbinden", "127.0.0.1:2121", lambda: konsole_ftp.verbinden("127.0.0.1", 2121, zeit=0.1))
    fangen("keine Adresse", "", lambda: konsole_ftp.verbinden("  "))
    v2 = mock.Mock()
    v2.cwd.side_effect = EOFError("weg")
    fangen("auflisten", "/data/spiel", lambda: konsole_ftp.auflisten(v2, "/data/spiel"))
    v3 = mock.Mock()
    v3.rename.side_effect = ftplib.error_perm("550 nope")
    v3.size.return_value = None
    fangen("umbenennen", "/data/a.tmp", lambda: konsole_ftp.umbenennen(v3, "/data/a.tmp", "/data/a"))

    def kurze_quelle() -> None:
        try:
            konsole_ftp._Begrenzt(io.BytesIO(b"abc"), 10).read(10)
            konsole_ftp._Begrenzt(io.BytesIO(b""), 7).read(10)
        except konsole_ftp.LeseFehler as innen:
            raise konsole_ftp.FtpFehler.aus("nicht_lesbar", pfad="data/x.bin", grund=innen) from innen
    fangen("Quelle zu kurz (gehuellt)", "data/x.bin", kurze_quelle)
    with tempfile.TemporaryDirectory() as tmp:
        datei = os.path.join(tmp, "keinordner.txt")
        with open(datei, "wb") as fh:
            fh.write(b"x")
        fangen("kein Ordner", "keinordner.txt", lambda: konsole_ftp.ordner_senden("127.0.0.1", datei, "/data/x"))
    return faelle


class FtpFehlerSprachenTests(unittest.TestCase):
    """R2S-1: FtpFehler tragen eine Kennung (``art``) und Werte; ``_ftp_fehler_text`` / ``konsole_ftp.fehler_text`` uebersetzen
    jede Art. Bis dahin kam "x nicht schreibbar: ... (nach 3 Versuchen)" in en/es/it/fr deutsch an."""

    def test_jede_kennung_hat_ihren_text_mit_denselben_platzhaltern(self) -> None:
        platzhalter = re.compile(r"\{(\w+)\}")
        self.assertGreater(len(konsole_ftp.SAETZE), 15)
        for art, deutsch in konsole_ftp.SAETZE.items():
            soll = set(platzhalter.findall(deutsch))
            schluessel = "ftp.fehler." + art
            with self.subTest(art=art):
                self.assertIn(schluessel, i18n.STRINGS)
                for sprache in SPRACHEN:
                    text = i18n.STRINGS[schluessel].get(sprache, "")
                    self.assertTrue(text, sprache)
                    self.assertEqual(soll, set(platzhalter.findall(text)), sprache)
                for sprache in FREMD:
                    _ohne_deutsch_ftp(self, sprache, platzhalter.sub("", i18n.STRINGS[schluessel][sprache]))

    def test_die_echten_fehler_kommen_uebersetzt_an(self) -> None:
        app = _app_modul()
        faelle = _ftp_fehler_echt()
        self.assertGreaterEqual(len(faelle), 8)
        for name, fehler, pfad in faelle:
            self.assertTrue(getattr(fehler, "art", ""), "%s: ohne Kennung" % name)
            for sprache in FREMD:
                fenster = SimpleNamespace(_t=_t(sprache), _fmt_bytes=lambda n: "%d B" % n)
                with self.subTest(fall=name, sprache=sprache):
                    text = app.PS5ConverterGUI._ftp_fehler_text(fenster, fehler)
                    self.assertNotEqual(str(fehler), text)
                    _ohne_deutsch_ftp(self, sprache, text)
                    self.assertNotRegex(text, r"(?i)nicht|laeuft|Versuchen|schreibbar|lesbar|Kein Ordner|Quelle|frueh")
                    if pfad:
                        self.assertIn(pfad, text)
        # str(exc) bleibt der deutsche Satz fuer Protokolldatei und Altaufrufer
        self.assertIn("nicht schreibbar", str(faelle[0][1]))

    def test_y2jb_hochladen_auf_englisch(self) -> None:
        """R2T-3: der Y2JB-Updater zeigt den FTP-Fehler ueber ``_ftp_fehler_text`` - seit gp5 R3D-6 ungekuerzt."""
        app = _app_modul()
        quelle = HAUPT.read_text(encoding="utf-8")
        y2jb = quelle[quelle.index("def _upload_fertig(fehler: str)"):quelle.index("def _fassungen_abfragen(fertig)")]
        self.assertEqual(2, y2jb.count("konsole_ftp.datei_ablegen("))
        self.assertEqual(2, y2jb.count("fehler = self._ftp_fehler_text(exc)\n"))
        self.assertNotIn("[:200]", y2jb)
        fehler = _ftp_fehler_echt()[0][1]
        fenster = SimpleNamespace(_t=_t("en"), _fmt_bytes=lambda n: "%d B" % n)
        zeile = i18n.translate("en", "y2jbupdater.status_upload_failed",
                               fehler=app.PS5ConverterGUI._ftp_fehler_text(fenster, fehler))
        _ohne_deutsch(self, "en", zeile)
        self.assertIn("could not be written", zeile)

    def test_anzeigestellen_nutzen_den_uebersetzten_text(self) -> None:
        quelle = HAUPT.read_text(encoding="utf-8")
        for schluessel, platz in (("library.uebertragung_fehler", "error"), ("ampr.ftp_upload_failed", "error"),
                                  ("remote_ini.status_write_failed", "error"), ("klog.usb.failed", "fehler"),
                                  ("webkit.usb_failed", "fehler"), ("ampr.ftp_error", "error"),
                                  ("amprmitschnitt.sm_switch_failed", "error"), ("autoloader.error_generic", "error")):
            with self.subTest(schluessel=schluessel):
                self.assertNotRegex(quelle, r'"%s",[^)]*\b%s=exc\b' % (re.escape(schluessel), platz))
        self.assertNotIn('"log.fehler_zeile", text=str(exc)', quelle)
        fenster = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        self.assertIn('"text": ftp.fehler_text(exc, self.t)', fenster)

    def test_ursache_und_groessen_werden_mit_uebersetzt(self) -> None:
        """Eine GroesseFalsch als Ursache und Bytezahlen: ``konsole_ftp.fehler_text`` allein (wie das PKG-Fenster)."""
        groesse = konsole_ftp.GroesseFalsch("x", erwartet=10, ist=5, pfad="/data/x.tmp")
        try:
            raise konsole_ftp.FtpFehler.aus("nicht_schreibbar", pfad="/data/x", grund=groesse) from groesse
        except konsole_ftp.FtpFehler as exc:
            gehuellt = exc
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                text = konsole_ftp.fehler_text(gehuellt, _t(sprache))
                _ohne_deutsch_ftp(self, sprache, text)
                self.assertIn("/data/x.tmp", text)
                self.assertIn("10 B", text)
                self.assertIn("5 B", text)
        self.assertEqual("roh", konsole_ftp.fehler_text(OSError("roh"), _t("en")))
        self.assertEqual("schon uebersetzt", konsole_ftp.fehler_text(konsole_ftp.FtpFehler("schon uebersetzt"), _t("en")))


# ---------------------------------------------------------------------------------------------------------------------
# R2S-1 Nachtrag: die Fehler von pkg_direkt (PKG-Fenster, Direkt-Entpacken auf die Konsole)
# ---------------------------------------------------------------------------------------------------------------------
class _KaputterStrom:
    """Liefert ``daten`` und wirft danach OSError - ein Rohr, das mittendrin bricht."""

    def __init__(self, daten: bytes) -> None:
        import io
        self._d = io.BytesIO(daten)

    def read(self, n: int = -1) -> bytes:
        stueck = self._d.read(n)
        if not stueck:
            raise OSError("pipe broken")
        return stueck


class _FalscherProzess:
    """Statt des Werkzeugs: stdout/stderr aus Bytes, ``wait`` haengt auf Wunsch einmal (TimeoutExpired)."""

    def __init__(self, aus: bytes, err: bytes = b"", rueckgabe: int = 0, haengt: bool = False) -> None:
        import io
        self.stdout, self.stderr = io.BytesIO(aus), io.BytesIO(err)
        self._rueckgabe, self._haengt = rueckgabe, haengt

    def wait(self, timeout: "float | None" = None) -> int:
        import subprocess
        if self._haengt:
            self._haengt = False
            raise subprocess.TimeoutExpired("ffpfsc-pkg-tool", timeout or 0)
        return self._rueckgabe

    def poll(self) -> int:
        return self._rueckgabe


def _pkg_fehler_echt() -> "list[tuple[str, BaseException, str, str]]":
    """Fehler, wie pkg_direkt sie auf den echten Wegen wirft: (Name, Ausnahme, Text, der darin stehen muss, rohe Einzelheit
    des Betriebssystems, die bleiben darf)."""
    import struct
    from ps5_validator.utils import pkg_direkt as pd
    faelle: "list[tuple[str, BaseException, str, str]]" = []

    def fangen(name: str, muss: str, aufruf) -> None:
        try:
            aufruf()
        except konsole_ftp.FtpFehler as exc:
            ursache = exc.__cause__
            roh = str(ursache) if ursache is not None and not isinstance(ursache, konsole_ftp.FtpFehler) else ""
            faelle.append((name, exc, muss, roh))
        else:                                                      # pragma: no cover - der Fall hat sich geaendert
            raise AssertionError("%s warf keinen FtpFehler" % name)

    def rahmen(pfad: str, groesse: int, start: int = 0) -> bytes:
        roh = pfad.encode("utf-8")
        return pd.MAGIE_DATEI + struct.pack("<I", len(roh)) + roh + struct.pack("<qq", groesse, start)

    def ende(n: int) -> bytes:
        return pd.MAGIE_ENDE + struct.pack("<I", n)

    def lesen(daten) -> "object":
        import io
        return lambda: pd.rahmen_lesen(io.BytesIO(daten) if isinstance(daten, bytes) else daten)

    fangen("unsicherer Pfad", "../aussen.dat",
           lambda: pd.dateien_und_ordner([{"path": "../aussen.dat", "type": "file", "size": 1}]))
    fangen("Strom leer", "", lesen(b""))
    fangen("Strom endet im Endrahmen", "", lesen(pd.MAGIE_ENDE + b"\x01"))
    fangen("Strom endet im Pfad", "", lesen(pd.MAGIE_DATEI + struct.pack("<I", 5) + b"ab"))
    fangen("Strom bricht im Kopf", "", lesen(_KaputterStrom(b"")))
    fangen("Strom bricht im Endrahmen", "", lesen(_KaputterStrom(pd.MAGIE_ENDE)))
    fangen("Strom bricht im Pfad", "", lesen(_KaputterStrom(pd.MAGIE_DATEI + struct.pack("<I", 5))))
    fangen("kein Rahmen", "XXXX", lesen(b"XXXX"))
    fangen("Pfadlaenge 0", "0", lesen(pd.MAGIE_DATEI + struct.pack("<I", 0)))
    fangen("Pfad kein UTF-8", "", lesen(pd.MAGIE_DATEI + struct.pack("<I", 2) + b"\xff\xfe"))
    fangen("Groesse negativ", "a.dat", lesen(rahmen("a.dat", -1)))

    with tempfile.TemporaryDirectory() as tmp:
        def uebertrag(baum: "list | None" = None) -> "pd._Uebertrag":
            return pd._Uebertrag(os.path.join(tmp, "fehlt_xyz.exe"), os.path.join(tmp, "spiel.pkg"), "127.0.0.1",
                                 "/data/spiel", port=2121, fortsetzen=False, baum=baum or [], passcode="",
                                 auf_fortschritt=None, abbruch=None, zeile=None, popen_extra=None, arbeitsordner=tmp,
                                 versuche=1, pause=0.0)

        fangen("keine Dateien", "", lambda: uebertrag().ausfuehren())
        with mock.patch.object(pd._Uebertrag, "_verbinden", return_value=mock.Mock()), \
                mock.patch.object(pd.ftp, "ordner_sichern", side_effect=RuntimeError("boom")):
            fangen("nicht vorbereitbar", "/data/spiel",
                   lambda: uebertrag([{"path": "a.dat", "type": "file", "size": 3}]).ausfuehren())
        fangen("Werkzeug startet nicht", "", lambda: uebertrag()._starten(os.path.join(tmp, "plan.txt")))

        def lauf(name: str, muss: str, prozess: _FalscherProzess, offen: "list | None" = None) -> None:
            with mock.patch.object(pd._Uebertrag, "_starten", return_value=prozess):
                fangen(name, muss, lambda: uebertrag()._lauf(offen if offen is not None else []))

        lauf("falsche Datei (mit Meldung)", "[error] boom", _FalscherProzess(rahmen("b.dat", 3) + b"xyz", b"[error] boom\n"),
             [[pd.Datei("a.dat", 3), 0]])
        lauf("Ende statt Datei", "a.dat", _FalscherProzess(ende(0)), [[pd.Datei("a.dat", 3), 0]])
        lauf("Endrahmen falsch", "5", _FalscherProzess(ende(5)))
        lauf("endet nicht", "", _FalscherProzess(ende(0), haengt=True))
        lauf("Rueckgabewert", "3", _FalscherProzess(ende(0), rueckgabe=3))
    return faelle


class PkgDirektSprachenTests(unittest.TestCase):
    """R2S-1 Nachtrag: die eigenen Saetze von pkg_direkt ("Der Pfad %r im Paket...", "Im Paket liegen keine Dateien.",
    "%s nicht vorbereitbar", "Das Werkzeug laesst sich nicht starten", Strom und Rahmen) kamen im PKG-Fenster
    (``ftp.fehler_text``) in jeder Sprache deutsch an. Jetzt tragen sie eine Kennung aus ``pkg_direkt.SAETZE``."""

    DEUTSCH = (r"(?i)Werkzeug|Rahmen|Strom\b|Paket|Pfad|Datei|liefert|nicht|Rueckgabe|Groesse|Unmoeglich|vorbereitbar"
               r"|\bstatt\b|endete|mitten|gesendet|Ausgabe")

    def test_jede_kennung_hat_ihren_text_mit_denselben_platzhaltern(self) -> None:
        from ps5_validator.utils import pkg_direkt as pd
        platzhalter = re.compile(r"\{(\w+)\}")
        self.assertGreaterEqual(len(pd.SAETZE), 20)
        self.assertFalse(set(pd.SAETZE) & set(konsole_ftp.SAETZE), "Kennungen beider Module ueberschneiden sich")
        for art, deutsch in pd.SAETZE.items():
            soll = set(platzhalter.findall(deutsch))
            schluessel = "ftp.fehler." + art
            with self.subTest(art=art):
                self.assertIn(schluessel, i18n.STRINGS)
                for sprache in SPRACHEN:
                    text = i18n.STRINGS[schluessel].get(sprache, "")
                    self.assertTrue(text, sprache)
                    self.assertEqual(soll, set(platzhalter.findall(text)), sprache)
                for sprache in FREMD:
                    _ohne_deutsch_ftp(self, sprache, platzhalter.sub("", i18n.STRINGS[schluessel][sprache]))
                    self.assertNotRegex(platzhalter.sub("", i18n.STRINGS[schluessel][sprache]), self.DEUTSCH)

    def test_die_echten_fehler_kommen_uebersetzt_an(self) -> None:
        from ps5_validator.utils import pkg_direkt as pd
        faelle = _pkg_fehler_echt()
        gesehen: set[str] = set()
        for name, fehler, muss, roh in faelle:
            kette: "BaseException | None" = fehler
            while isinstance(kette, konsole_ftp.FtpFehler) and getattr(kette, "art", ""):
                gesehen.add(kette.art)
                kette = kette.__cause__
            self.assertTrue(getattr(fehler, "art", ""), "%s: ohne Kennung" % name)
            for sprache in FREMD:
                with self.subTest(fall=name, sprache=sprache):
                    text = konsole_ftp.fehler_text(fehler, _t(sprache))
                    self.assertNotEqual(str(fehler), text)
                    pruef = text.replace(roh, "") if roh else text      # die rohe Meldung des Betriebssystems bleibt
                    _ohne_deutsch_ftp(self, sprache, pruef)
                    self.assertNotRegex(pruef, self.DEUTSCH)
                    if muss:
                        self.assertIn(muss, text)
        self.assertEqual(set(pd.SAETZE), gesehen, "jede Kennung von pkg_direkt kommt auf einem echten Weg vor")
        # str(exc) bleibt der deutsche Satz fuer Protokolldatei, Altaufrufer und tests/test_pkg_direkt.py
        texte = {name: str(fehler) for name, fehler, _muss, _roh in faelle}
        self.assertIn("Im Paket liegen keine Dateien.", texte["keine Dateien"])
        self.assertIn("Der Pfad '../aussen.dat' im Paket", texte["unsicherer Pfad"])
        self.assertIn("/data/spiel nicht vorbereitbar: boom", texte["nicht vorbereitbar"])
        self.assertTrue(texte["Werkzeug startet nicht"].startswith("Das Werkzeug laesst sich nicht starten: "))
        self.assertIn("Rueckgabewert 3", texte["Rueckgabewert"])


# ---------------------------------------------------------------------------------------------------------------------
# T1-4 Reste-Karte
# ---------------------------------------------------------------------------------------------------------------------
class ResteGruendeTests(unittest.TestCase):

    def test_entfernen_liefert_kennungen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            quelle = os.path.join(tmp, "quelle", "spiel.exfat")
            os.makedirs(os.path.dirname(quelle))
            with open(quelle, "wb") as fh:
                fh.write(b"q")
            ziel = os.path.join(tmp, "ziel")
            os.makedirs(ziel)
            ergebnis = os.path.join(ziel, "Spiel.exfat")
            with open(ergebnis, "wb") as fh:
                fh.write(b"x" * 100)
            reste = [reste_karte.Rest(quelle, reste_karte.ART_ERGEBNIS, 1, False)]
            reste += reste_karte.finden(ergebnis, quelle, zielordner=ziel)
            with open(ergebnis, "wb") as fh:                         # seit dem Finden geaendert
                fh.write(b"y" * 5000)
            weg, fehler = reste_karte.entfernen(reste, quelle, ordner_loeschen=lambda p: False,
                                                datei_loeschen=os.remove)
        self.assertEqual([], weg)
        self.assertEqual([reste_karte.GRUND_GESCHUETZT, reste_karte.GRUND_GEAENDERT], [g for _p, g in fehler])
        self.assertTrue(all(g in reste_karte.GRUENDE for _p, g in fehler))

    def test_jeder_grund_hat_einen_text(self) -> None:
        for grund in reste_karte.GRUENDE:
            for sprache in FREMD:
                with self.subTest(grund=grund, sprache=sprache):
                    text = i18n.translate(sprache, "reste.grund." + grund)
                    self.assertNotEqual("reste.grund." + grund, text)
                    _ohne_deutsch(self, sprache, text)
        quelle = HAUPT.read_text(encoding="utf-8")
        self.assertIn('if grund in reste_karte.GRUENDE:', quelle)
        self.assertIn('grund = self._t("reste.grund." + grund)', quelle)


# ---------------------------------------------------------------------------------------------------------------------
# H1-4 Bibliothek "Starten": klogsrv
# ---------------------------------------------------------------------------------------------------------------------
class StartUnklarTests(unittest.TestCase):

    def test_klogsrv_lief_mit_und_schwieg(self) -> None:
        import test_titelstart as tts                             # noqa: PLC0415 - dessen nachgebaute Dienste
        websrv = tts._Websrv(self)
        websrv.handler.antwort = 503
        klog = tts._Klogsrv(self, websrv, "", "")
        ergebnis, einzelheit = titelstart.titel_starten("127.0.0.1", "PPSA01325", port=websrv.port, zeit=5,
                                                        klog_port=klog.port, klog_wartezeit=0.5)
        self.assertTrue(klog.verbunden.is_set())
        self.assertEqual(titelstart.UNKLAR_KLOG, ergebnis, einzelheit)

    def test_texte(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                ohne = i18n.translate(sprache, "library.start_unklar", name="Spiel", port=4711)
                self.assertIn("4711", ohne)
                self.assertNotIn("3232", ohne)
                mit = i18n.translate(sprache, "library.start_unklar_klog", name="Spiel")
                self.assertNotIn("klogsrv", mit)
                self.assertNotEqual("library.start_unklar_klog", mit)
        quelle = HAUPT.read_text(encoding="utf-8")
        self.assertIn('_status("library.start_unklar", name=name, port=self._ps5_klog_port())', quelle)
        self.assertIn("ergebnis == titelstart.UNKLAR_KLOG", quelle)


if __name__ == "__main__":
    unittest.main()
