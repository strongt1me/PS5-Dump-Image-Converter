# -*- coding: utf-8 -*-
"""Nebenbefunde aus dem Gegenlesen der Gesamtpruefung vom 28.12.2026 - gemessen an Dump Forge 0.7.3.

* **Fehlertext beim Lesen einer Quelle:** ``forge_cli._fehlertext`` behielt von Forges Fehler nur eine Zeile. Beim Lesen eines
  Spielordners mit Junction (``inspect``) stand "enthaelt Eintraege, die sich nicht umwandeln lassen:" im Fenster - ohne die Liste.
* **Unterbrochenes Aendern:** Wird Forges ``edit`` an einem Abbild hart beendet, bleibt ``<Abbild>.forge-undo`` daneben liegen, und
  Forge wandelt das Abbild nicht mehr um. Das Programm verwies nur auf Dump Forge selbst. Jetzt fragen das Fenster "7. PKG / FPKG"
  und die Aufgaben 5/6 und lassen Forge wiederherstellen (``edit --check`` schliesst das Protokoll ab: 14 hart beendete Aenderungen
  an ``.exfat`` und ``.ffpkg`` gemessen, danach Inhalt Datei fuer Datei wie im unberuehrten Abbild).
* **Teilreste (``.part``) nach einem abgebrochenen Neuschreiben** stoeren weder das Umwandeln noch ein zweites Aendern (gemessen);
  die Betriebspruefung kennt sie als Rest - hier nur festgehalten.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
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
pruefumgebung.umlenken("forge_wiederherstellen")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as pf          # noqa: E402
from ps5_validator.utils import betriebsdiagnose            # noqa: E402
from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")
ORDNER = "D:\\Spiele\\Spiel"
LISTE = "ps5-dump-forge: " + ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): Verbindung\n"
#: Forges Meldungen, wenn es das Protokoll nicht abschliessen kann - gemessen am 28.12.2026 (Pfade gekuerzt).
BILD = "D:\\Spiele\\n5\\basis.exfat"
NICHT = BILD + ": an earlier edit's undo journal could not be settled: "
KEINS = NICHT + BILD + ".forge-undo: not an undo journal; it is kept"
ANDERE = NICHT + BILD + ".forge-undo: it was written for an image of another length; it is kept"
KAPUTT = NICHT + "the undo journal " + BILD + ".forge-undo is damaged; the image may be part-edited: keep both files"
NEUE_TEXTE = ("ps5pkg.forge_edit_nicht_abschliessbar", "ps5pkg.forge_journal_grund_keins", "ps5pkg.forge_journal_grund_andere_laenge",
              "ps5pkg.forge_journal_grund_beschaedigt", "ps5pkg.forge_journal_grund_unstimmig", "ps5pkg.forge_protokoll_bleibt",
              "ps5pkg.forge_unterbrochen_titel", "ps5pkg.forge_unterbrochen_frage", "ps5pkg.forge_unterbrochen_log_nein",
              "ps5pkg.forge_unterbrochen_cli", "ps5pkg.forge_wiederherstellen_log", "ps5pkg.forge_wiederhergestellt_log")


def _t(sprache: str = "de"):
    def t(schluessel: str, **werte) -> str:
        return STRINGS[schluessel][sprache].format(**werte)
    return t


class FehlertextTests(unittest.TestCase):
    """Forges Fehler ueber mehrere Zeilen kommt ganz an - auch beim Lesen einer Quelle (``inspect``)."""

    def test_die_eingerueckten_folgezeilen_gehoeren_zum_fehler(self) -> None:
        self.assertEqual(ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): Verbindung",
                         fc._fehlertext(LISTE))
        vorab = 'ps5-dump-forge: quelle\n{"kind":"log","line":"x"}\nps5-dump-forge: failed: preflight failed:\n  sce_sys/param.json is missing\n'
        self.assertEqual("preflight failed:\n  sce_sys/param.json is missing", fc._fehlertext(vorab))

    def test_was_nicht_eingerueckt_folgt_gehoert_nicht_dazu(self) -> None:
        self.assertEqual("boom", fc._fehlertext("ps5-dump-forge: failed: boom\nsonst etwas\n  eingerueckt danach\n"))
        self.assertEqual("kaputte Quelle", fc._fehlertext("ps5-dump-forge: kaputte Quelle\n{\n  \"in_place\": []\n}\n"),
                         "ein Bericht auf stdout ist kein Teil des Fehlers")

    def test_ohne_forges_zeile_bleiben_die_letzten_drei(self) -> None:
        self.assertEqual("b | c | d", fc._fehlertext("a\nb\n  c\nd\n"))
        self.assertEqual(fc.EIGENE_SAETZE["ohne_text"], fc._fehlertext('{"kind":"log","line":"x"}\n'))

    def test_beim_lesen_einer_quelle_kommt_die_liste_mit_an(self) -> None:
        with mock.patch.object(wz, "laufen", return_value=(1, LISTE)) as lauf, self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten("forge", ORDNER)
        self.assertIs(True, lauf.call_args.kwargs["einzug"], "ohne den Einzug sind die Folgezeilen nicht zu erkennen")
        self.assertIn("symlink (not followed): Verbindung", str(ctx.exception))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                zeilen = fc.fehler_verstaendlich(str(ctx.exception), _t(sprache)).splitlines()
                self.assertEqual(2, len(zeilen), zeilen)
                self.assertIn(ORDNER, zeilen[0])
                self.assertTrue(zeilen[1].endswith("Verbindung"), zeilen[1])
                self.assertNotIn("symlink (not followed)", zeilen[1])


class EinzugTests(unittest.TestCase):
    """Der Werkzeuglauf selbst: Mit ``einzug`` behaelt die gesammelte Ausgabe die Einrueckung - sonst schneidet er sie ab."""

    SKRIPT = ("import sys\n"
              "sys.stderr.write('ps5-dump-forge: D:/Spiele/Spiel holds entries that cannot be converted:\\n"
              "  symlink (not followed): Verbindung\\n')\n"
              "sys.exit(1)\n")
    SCHALTER = ("import sys\n"
                "sys.stderr.write('ps5-dump-forge: unknown option --nix\\nusage: ps5-dump-forge inspect <path> [--json]\\n"
                "       ps5-dump-forge convert <source>\\n')\n"
                "sys.exit(2)\n")

    def _skript(self, inhalt: str) -> str:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        pfad = os.path.join(temp.name, "forge_attrappe.py")
        Path(pfad).write_text(inhalt, encoding="utf-8")
        return pfad

    def test_der_lauf_behaelt_den_einzug_nur_auf_wunsch(self) -> None:
        skript = self._skript(self.SKRIPT)
        zeilen: list = []
        rc, aus = wz.laufen(sys.executable, [skript], zeile=zeilen.append, einzug=True)
        self.assertEqual(1, rc)
        self.assertEqual(["ps5-dump-forge: D:/Spiele/Spiel holds entries that cannot be converted:",
                          "  symlink (not followed): Verbindung"], aus.splitlines())
        self.assertEqual("symlink (not followed): Verbindung", zeilen[1], "der Rueckruf bekommt die Zeile weiter ohne Einzug")
        _rc, ohne = wz.laufen(sys.executable, [skript])
        self.assertEqual("symlink (not followed): Verbindung", ohne.splitlines()[1], "die Vorgabe bleibt, wie sie war")

    def test_beim_lesen_kommt_die_liste_durch_den_echten_lauf(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(sys.executable, "D:/Spiele/Spiel", vorspann=(self._skript(self.SKRIPT),))
        self.assertEqual("D:/Spiele/Spiel holds entries that cannot be converted:\n  symlink (not followed): Verbindung",
                         str(ctx.exception))
        self.assertTrue(fc.fehler_verstaendlich(str(ctx.exception), _t("de")).endswith("(wird nicht verfolgt): Verbindung"))

    def test_forges_hilfetext_nach_einem_falschen_schalter_gehoert_nicht_zum_fehler(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(sys.executable, "D:/Spiele/Spiel", vorspann=(self._skript(self.SCHALTER),))
        self.assertEqual("unknown option --nix", str(ctx.exception))

    def test_auch_der_bau_liest_mit_einzug(self) -> None:
        ausgabe = "ps5-dump-forge: failed: preflight failed:\n  sce_sys/param.json is missing\n"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wz, "laufen", return_value=(1, ausgabe)) as lauf, \
                self.assertRaises(wz.Fehler) as ctx:
            fc.bauen("forge", os.path.join(tmp, "Spiel"), os.path.join(tmp, "aus", "Spiel.pkg"))
        self.assertIs(True, lauf.call_args.kwargs["einzug"])
        self.assertEqual("preflight failed:\n  sce_sys/param.json is missing", str(ctx.exception))


class UnterbrochenTests(unittest.TestCase):
    """``forge_cli``: das Merkmal neben dem Abbild und der Aufruf, mit dem Forge wiederherstellt."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.bild = os.path.join(self._temp.name, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild")
        self.journal = self.bild + fc.JOURNAL_ENDUNG

    def test_das_merkmal_ist_forges_datei_neben_dem_abbild(self) -> None:
        self.assertEqual(".forge-undo", fc.JOURNAL_ENDUNG)
        self.assertFalse(fc.aendern_unterbrochen(self.bild))
        Path(self.journal).write_bytes(b"")
        self.assertTrue(fc.aendern_unterbrochen(self.bild))
        ordner = os.path.join(self._temp.name, "Spielordner")
        os.mkdir(ordner)
        Path(ordner + fc.JOURNAL_ENDUNG).write_bytes(b"")
        self.assertFalse(fc.aendern_unterbrochen(ordner), "ein Spielordner wird nicht an Ort und Stelle geaendert")
        for name, erwartet in (("Spiel.zip", False), ("Spiel.rar", False), ("Spiel.bin", False), ("Spiel.PKG", True),
                               ("Spiel.ffpkg", True), ("Spiel.ufs2", True), ("Spiel.ffpfs", True), ("Spiel.ffpfsc", True)):
            datei = os.path.join(self._temp.name, name)
            Path(datei).write_bytes(b"x")
            Path(datei + fc.JOURNAL_ENDUNG).write_bytes(b"")
            self.assertIs(erwartet, fc.aendern_unterbrochen(datei), name + ": Forge sperrt nur Abbilder und Pakete")
        self.assertFalse(fc.aendern_unterbrochen(os.path.join(self._temp.name, "gibt_es_nicht.exfat")))
        self.assertFalse(fc.aendern_unterbrochen("a\0b"))

    def _lauf(self, rc: int, ausgabe: str, weg: bool):
        aufrufe: list = []

        def laufen(werkzeug, argumente, **kw):
            aufrufe.append((werkzeug, list(argumente), kw))
            if weg:
                os.remove(self.journal)
            return rc, ausgabe
        return aufrufe, mock.patch.object(wz, "laufen", side_effect=laufen)

    def test_forge_schliesst_das_protokoll_mit_einem_pruefaufruf_ab(self) -> None:
        Path(self.journal).write_bytes(b"x")
        aufrufe, ersatz = self._lauf(0, '{\n  "in_place": []\n}\n', weg=True)
        with ersatz:
            self.assertIsNone(fc.wiederherstellen("forge", self.bild, popen_extra={"a": 1}))
        werkzeug, argumente, kw = aufrufe[0]
        self.assertEqual("forge", werkzeug)
        self.assertEqual(["edit", self.bild, "--mkdir"], argumente[:3])
        self.assertEqual("--check", argumente[-1], "ohne --check wuerde Forge das Abbild aendern")
        self.assertEqual(5, len(argumente))
        self.assertNotIn("--rebuild", argumente)
        self.assertEqual({"a": 1}, kw["popen_extra"])

    def test_der_rueckgabewert_zaehlt_nicht_nur_das_protokoll(self) -> None:
        """``--check`` meldet eigene Befunde mit 1 (etwa an einer ``.ffpfsc``) - abgeschlossen ist das Protokoll trotzdem."""
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(1, "ps5-dump-forge: needs a rebuild\n", weg=True)
        with ersatz:
            fc.wiederherstellen("forge", self.bild)

    def test_bleibt_das_protokoll_liegen_kommt_forges_grund_und_nur_der(self) -> None:
        Path(self.journal).write_bytes(b"x")
        ausgabe = '{\n  "in_place": [\n    "' + KEINS.replace("\\", "\\\\") + '"\n  ]\n}\nps5-dump-forge: ' + KEINS + "\n"
        _aufrufe, ersatz = self._lauf(1, ausgabe, weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual(KEINS, str(ctx.exception), "der Bericht von --check auf stdout gehoert nicht in die Meldung")

    def test_bleibt_es_ohne_meldung_liegen_sagt_es_das_programm(self) -> None:
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(0, "{}\n", weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual(fc.EIGENE_SAETZE["protokoll_bleibt"].format(pfad=self.journal), str(ctx.exception))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                satz = fc.fehler_verstaendlich(str(ctx.exception), _t(sprache))
                self.assertIn(self.journal, satz)
                if sprache != "de":
                    self.assertNotIn("liegt noch neben", satz)

    def test_abbrechen_ist_ein_abbruch(self) -> None:
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(-1, "", weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual("abgebrochen", str(ctx.exception))

    def test_forges_gruende_stehen_in_der_sprache_des_programms(self) -> None:
        erwartet = {KEINS: "kein Protokoll zum Rückgängigmachen", ANDERE: "Abbild anderer Länge", KAPUTT: "ist beschädigt"}
        for roh, wort in erwartet.items():
            with self.subTest(roh=roh[-60:]):
                deutsch = fc.fehler_verstaendlich(roh, _t("de"))
                self.assertIn(wort, deutsch)
                self.assertTrue(deutsch.startswith(BILD + ": Das unterbrochene Ändern lässt sich nicht rückgängig machen: "), deutsch)
                for englisch in ("could not be settled", "it is kept", "keep both", "undo journal"):
                    self.assertNotIn(englisch, deutsch)
                for sprache in SPRACHEN:
                    satz = fc.fehler_verstaendlich(roh, _t(sprache))
                    self.assertNotEqual(roh, satz, sprache)
                    self.assertNotIn("{", satz, sprache)
        unbekannt = NICHT + "something new; it is kept"
        self.assertEqual(BILD + ": Das unterbrochene Ändern lässt sich nicht rückgängig machen: something new; it is kept",
                         fc.fehler_verstaendlich(unbekannt, _t("de")), "ein unbekannter Grund bleibt, wie Forge ihn schreibt")

    def test_die_absage_sagt_wie_es_im_programm_weitergeht(self) -> None:
        roh = BILD + ": an earlier edit of this image was interrupted: open it in Edit to restore it first"
        deutsch = fc.fehler_verstaendlich(roh, _t("de"))
        self.assertIn("als Quelle wählen und starten", deutsch)
        self.assertIn("das Programm fragt dann danach", deutsch)
        for sprache in SPRACHEN:
            self.assertIn(BILD, fc.fehler_verstaendlich(roh, _t(sprache)))

    def test_alle_neuen_texte_in_allen_sprachen(self) -> None:
        for schluessel in NEUE_TEXTE:
            with self.subTest(schluessel=schluessel):
                texte = STRINGS[schluessel]
                self.assertEqual(set(SPRACHEN), set(texte))
                felder = {s: sorted(set(__import__("re").findall(r"\{(\w+)\}", texte[s]))) for s in SPRACHEN}
                self.assertEqual(1, len({tuple(f) for f in felder.values()}), felder)
                self.assertEqual(len(SPRACHEN), len(set(texte.values())), "keine Sprache gleicht einer anderen")


class RestTests(unittest.TestCase):
    """Was nach einem hart beendeten Lauf neben einem Abbild liegen kann (gemessen 28.12.2026)."""

    def test_forges_teildatei_ist_ein_rest_das_protokoll_ist_keiner(self) -> None:
        self.assertEqual(betriebsdiagnose.ART_TEIL, betriebsdiagnose.rest_art("Spiel.ffpfsc.1-23196.part"))
        self.assertEqual(betriebsdiagnose.ART_TEIL, betriebsdiagnose.rest_art("Spiel [PPSA01557].pkg.1-8084.part"))
        self.assertEqual("", betriebsdiagnose.rest_art("Spiel.exfat" + fc.JOURNAL_ENDUNG),
                         "das Protokoll braucht Forge zum Wiederherstellen - es darf nie als Rest zum Loeschen angeboten werden")


class PaketFensterTests(unittest.TestCase):
    """Fenster "7. PKG / FPKG": vor dem Bau fragen, bei Ja stellt der Bau zuerst wieder her."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.ordner = self._temp.name
        self.bild = os.path.join(self.ordner, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild")
        self.info = types.SimpleNamespace(titel="Spiel", title_id="PPSA01557", pfad=self.bild, groesse=1000, ist_ordner=False)

    def _fenster(self):
        reihe = mock.Mock()
        fenster = types.SimpleNamespace(t=_t("de"), win=None, _staging=[], _bau=None, _beim_start=[], protokoll=[],
                                        ueberschreiben_var=types.SimpleNamespace(get=lambda: False))
        fenster._protokoll = fenster.protokoll.append
        fenster._werkzeug_forge = lambda: "forge.exe"
        fenster._gepackt_verfahren = lambda info: ""
        fenster._forge_dateiname = lambda info: "Spiel.pkg"
        fenster._forge_abbild_name = lambda info, abbild: "Spiel." + abbild
        fenster._platz_reicht = lambda *a, **k: True
        fenster._emulatoren_fragen = reihe.emulatoren
        reihe.emulatoren.return_value = True
        fenster._laufzeit_fragen = lambda info, gepackt=False: True
        fenster._sony_metadaten_fragen = lambda info: False
        fenster._job_starten = reihe.job
        fenster._lauf_bauen = object()
        fenster._protokoll_beim_start = lambda zeile: pf.Ps5PkgFenster._protokoll_beim_start(fenster, zeile)
        fenster._wiederherstellen_fragen = lambda info: pf.Ps5PkgFenster._wiederherstellen_fragen(fenster, info)
        return fenster, reihe

    def _starten(self, antwort):
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel, exist_ok=True)
        fenster, reihe = self._fenster()
        with mock.patch.object(pf.messagebox, "askyesno", return_value=antwort) as frage, \
                mock.patch.object(pf.plattform, "temp_ordner_anlegen", side_effect=lambda p, z: tempfile.mkdtemp(prefix=p, dir=z)):
            pf.Ps5PkgFenster._forge_bauen_starten(fenster, self.info, ziel)
        return fenster, reihe, frage, ziel

    def test_ohne_protokoll_keine_frage(self) -> None:
        fenster, reihe, frage, _ziel = self._starten(True)
        frage.assert_not_called()
        reihe.job.assert_called_once()
        self.assertIs(False, fenster._bau["wiederherstellen"])

    def test_ja_legt_das_wiederherstellen_in_den_bau(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        fenster, reihe, frage, _ziel = self._starten(True)
        titel, text = frage.call_args.args[:2]
        self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
        self.assertIn("„Spiel.exfat“", text)
        self.assertIn("„Spiel.exfat.forge-undo“", text)
        self.assertIn("Bei Nein bleibt alles, wie es ist", text)
        self.assertIn("Ändert Dump Forge die Datei gerade noch in einem anderen Fenster", text)
        self.assertIs(True, fenster._bau["wiederherstellen"])
        reihe.job.assert_called_once()
        self.assertEqual(["emulatoren", "job"], [name for name, _a, _k in reihe.mock_calls], "die Frage steht vor den uebrigen")
        self.assertEqual([], fenster.protokoll)

    def test_nein_startet_nichts_und_sagt_warum(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        fenster, reihe, _frage, ziel = self._starten(False)
        reihe.job.assert_not_called()
        reihe.emulatoren.assert_not_called()
        self.assertIsNone(fenster._bau)
        self.assertEqual([], os.listdir(ziel), "bei Nein entsteht kein Arbeitsordner")
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.exfat")], fenster.protokoll)
        self.assertTrue(os.path.exists(self.bild + fc.JOURNAL_ENDUNG), "die Quelle und das Protokoll bleiben, wie sie sind")

    def _bau_fenster(self):
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._sperre = threading.Lock()
        fenster._z = {}
        fenster._abbruch = False
        fenster._einstellung = lambda schluessel, vorgabe=None: vorgabe
        fenster._fmt = lambda n: "%d B" % n
        fenster._werkzeug_forge = lambda: "forge.exe"
        fenster._popen_extra = lambda: {}
        fenster.g._ps4_paket_nachsignieren.return_value = ""
        fenster.g._ps4_kennung_grund.return_value = ""
        fenster.zeilen = []
        fenster._melden = fenster.zeilen.append
        fenster._ende_bei_fehler = lambda exc: {"ok": False, "text": str(exc)}
        fenster._paket_behalten = lambda ende, paket, temp: ende
        return fenster

    def test_der_bau_stellt_zuerst_wieder_her_und_zeigt_es(self) -> None:
        reihenfolge: list = []
        fenster = self._bau_fenster()
        temp, ziel = tempfile.mkdtemp(dir=self.ordner), tempfile.mkdtemp(dir=self.ordner)

        def bauen(exe, quelle, ziel_datei, **kw):
            reihenfolge.append("bauen")
            Path(ziel_datei).write_bytes(b"\x7fFIH")
            return fc.ForgeBau(pfad=ziel_datei)

        def wiederherstellen(exe, abbild, **kw):
            reihenfolge.append(("wiederherstellen", exe, abbild, sorted(kw)))
            self.assertEqual([_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat")], fenster.zeilen,
                             "die Zeile steht im Protokoll, bevor Forge die Quelle anfasst")

        with mock.patch.object(pf.forge, "bauen", side_effect=bauen), \
                mock.patch.object(pf.forge, "wiederherstellen", side_effect=wiederherstellen):
            ende = pf.Ps5PkgFenster._lauf_bauen_forge(fenster, self.info, ziel, {"temp": temp, "format": "pkg", "name": "Spiel.pkg",
                                                                               "wiederherstellen": True})
        self.assertTrue(ende["ok"], ende)
        self.assertEqual([("wiederherstellen", "forge.exe", self.bild, ["abbruch", "popen_extra"]), "bauen"], reihenfolge)
        self.assertEqual([_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat"),
                          _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat")], fenster.zeilen[:2])

    def test_ohne_ja_fasst_der_bau_die_quelle_nicht_an(self) -> None:
        fenster = self._bau_fenster()
        temp, ziel = tempfile.mkdtemp(dir=self.ordner), tempfile.mkdtemp(dir=self.ordner)

        def bauen(exe, quelle, ziel_datei, **kw):
            Path(ziel_datei).write_bytes(b"\x7fFIH")
            return fc.ForgeBau(pfad=ziel_datei)

        with mock.patch.object(pf.forge, "bauen", side_effect=bauen), mock.patch.object(pf.forge, "wiederherstellen") as wieder:
            pf.Ps5PkgFenster._lauf_bauen_forge(fenster, self.info, ziel, {"temp": temp, "format": "pkg", "name": "Spiel.pkg"})
        wieder.assert_not_called()

    def test_scheitert_das_wiederherstellen_wird_nicht_gebaut(self) -> None:
        fenster = self._bau_fenster()
        temp, ziel = tempfile.mkdtemp(dir=self.ordner), tempfile.mkdtemp(dir=self.ordner)
        with mock.patch.object(pf.forge, "bauen") as gebaut, \
                mock.patch.object(pf.forge, "wiederherstellen", side_effect=wz.Fehler(KEINS)):
            ende = pf.Ps5PkgFenster._lauf_bauen_forge(fenster, self.info, ziel, {"temp": temp, "format": "pkg", "name": "Spiel.pkg",
                                                                               "wiederherstellen": True})
        gebaut.assert_not_called()
        self.assertFalse(ende["ok"])
        self.assertIn("kein Protokoll zum Rückgängigmachen", fc.fehler_verstaendlich(ende["text"], _t("de")))
        self.assertEqual([_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat")], fenster.zeilen,
                         "ohne Erfolg steht nicht da, das Abbild sei wiederhergestellt")


class AufgabenTests(unittest.TestCase):
    """Aufgaben 5/6 (``_forge_umwandeln``): fragen, bei Ja wiederherstellen, ohne Fenster nichts aendern."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.bild = os.path.join(self._temp.name, "Spiel.ffpkg")
        Path(self.bild).write_bytes(b"abbild")
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")

    def _gui(self, antwort: bool, cli: bool = False):
        gui = mock.Mock()
        gui._t = _t("de")
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        # Die echte Statuszeile: Waehrend eines Laufs schreibt sie eine neue Taetigkeit selbst ins Protokoll ("[…] ...").
        gui.root = mock.Mock()
        gui._taetigkeit_zuletzt = ""
        gui._taetigkeit_kern = APP.PS5ConverterGUI._taetigkeit_kern
        gui._taetigkeit_protokollieren = lambda text: APP.PS5ConverterGUI._taetigkeit_protokollieren(gui, text)
        gui._set_status = lambda text: APP.PS5ConverterGUI._set_status(gui, text)
        gui._ask_yesno_threadsafe = mock.Mock(return_value=antwort)
        gui._cli_mode = cli
        gui.is_running = True
        gui._werkzeug_popen_extra = lambda: {"p": 1}
        return gui

    def _klaeren(self, gui):
        return APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", self.bild)

    def test_ja_stellt_wieder_her_und_zeigt_beide_schritte(self) -> None:
        gui = self._gui(True)
        start = _t()("progress.log_taetigkeit", text=_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.ffpkg"))

        def vorher(*_a, **_k) -> None:
            self.assertEqual([start], gui.protokoll, "die Zeile steht im Protokoll, bevor Forge die Quelle anfasst")

        with mock.patch.object(fc, "wiederherstellen", side_effect=vorher) as wieder:
            self.assertIs(True, self._klaeren(gui))
        titel, frage = gui._ask_yesno_threadsafe.call_args.args[:2]
        self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
        self.assertIn("„Spiel.ffpkg“", frage)
        self.assertIn("„Spiel.ffpkg.forge-undo“", frage)
        self.assertEqual(("forge.exe", self.bild), wieder.call_args.args)
        self.assertEqual({"p": 1}, wieder.call_args.kwargs["popen_extra"])
        self.assertEqual([start, _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.ffpkg") + "\n"], gui.protokoll,
                         "beide Schritte stehen im Protokoll, jeder einmal")
        self.assertEqual(_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.ffpkg"), gui._status_text_zuletzt,
                         "auch die Statuszeile sagt es")

    def test_nein_aendert_nichts_und_sagt_warum(self) -> None:
        gui = self._gui(False)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()
        self.assertEqual([_t()("log.auto.0088", v0=_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.ffpkg"))], gui.protokoll)

    def test_ohne_fenster_wird_die_quelle_nicht_geaendert(self) -> None:
        gui = self._gui(True, cli=True)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual(1, len(gui.protokoll))
        self.assertIn("Ohne Fenster ändert das Programm die Quelle nicht", gui.protokoll[0])
        self.assertIn("Spiel.ffpkg.forge-undo", gui.protokoll[0])

    def test_forges_grund_steht_uebersetzt_im_protokoll(self) -> None:
        gui = self._gui(True)
        with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(KEINS)):
            self.assertIs(False, self._klaeren(gui))
        self.assertEqual(2, len(gui.protokoll), gui.protokoll)
        self.assertIn("kein Protokoll zum Rückgängigmachen", gui.protokoll[1])
        self.assertNotIn("could not be settled", gui.protokoll[1])
        self.assertNotIn(_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.ffpkg") + "\n", gui.protokoll)

    def test_abbrechen_waehrend_der_frage_aendert_nichts(self) -> None:
        gui = self._gui(True)
        gui._ask_yesno_threadsafe.side_effect = lambda *a, **k: setattr(gui, "is_running", False) or True
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()

    def test_der_forge_weg_fragt_vor_dem_arbeitsordner(self) -> None:
        for antwort in (False, True):
            with self.subTest(antwort=antwort):
                gui = self._gui(antwort)
                gui._forge_befehlszeile = lambda: "forge.exe"
                gui._forge_wiederherstellen_klaeren = mock.Mock(return_value=antwort)
                gui._temp_ordner_anlegen = mock.Mock(side_effect=OSError("kein Arbeitsordner im Test"))
                with mock.patch.object(fc, "bauen") as gebaut:
                    self.assertIs(False, APP.PS5ConverterGUI._forge_umwandeln(gui, self.bild, self._temp.name, "Spiel", "pkg"))
                gui._forge_wiederherstellen_klaeren.assert_called_once_with("forge.exe", self.bild)
                gebaut.assert_not_called()
                self.assertEqual(1 if antwort else 0, gui._temp_ordner_anlegen.call_count, "bei Nein entsteht kein Arbeitsordner")

    def test_eine_quelle_ohne_protokoll_loest_keine_frage_aus(self) -> None:
        os.remove(self.bild + fc.JOURNAL_ENDUNG)
        gui = self._gui(True)
        gui._forge_befehlszeile = lambda: "forge.exe"
        gui._temp_ordner_anlegen = mock.Mock(side_effect=OSError("kein Arbeitsordner im Test"))
        APP.PS5ConverterGUI._forge_umwandeln(gui, self.bild, self._temp.name, "Spiel", "pkg")
        gui._forge_wiederherstellen_klaeren.assert_not_called()
        gui._temp_ordner_anlegen.assert_called_once()


_EXE = fc.werkzeug_suchen([str(PROJEKT)])
_PARAM = {"contentId": "EP9999-PPSA99999_00-TESTSPIEL0000001", "titleId": "PPSA99999", "contentVersion": "01.000.000",
          "masterVersion": "01.00", "applicationCategoryType": 0, "applicationDrmType": "standard",
          "conceptId": "100000", "requiredSystemSoftwareVersion": "0x0200000000000000",
          "sdkVersion": "0x0200000000000000",
          "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}}}
_OHNE_FENSTER = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def _feste_bytes(anzahl: int, saat: str) -> bytes:
    return hashlib.shake_256(saat.encode("ascii")).digest(anzahl)


def _summe(pfad: str) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


@unittest.skipUnless(_EXE, "fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
class EchteBefehlszeileTests(unittest.TestCase):
    """Das mitgelieferte ``ps5-dump-forge`` selbst: ein hart beendetes Aendern, die Absage, das Wiederherstellen."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._temp.cleanup)
        cls.ordner = Path(cls._temp.name)
        spiel = cls.ordner / "Spiel"
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        (spiel / "eboot.bin").write_bytes(_feste_bytes(4096, "eboot"))
        (spiel / "daten.bin").write_bytes(_feste_bytes(12_000_000, "daten"))
        cls.spiel = str(spiel)
        cls.gross = str(cls.ordner / "gross.bin")
        Path(cls.gross).write_bytes(_feste_bytes(48_000_000, "gross"))
        cls.basis = str(cls.ordner / "basis.exfat")
        lauf = subprocess.run([_EXE, "convert", cls.spiel, "--to", "exfat", "-o", cls.basis], capture_output=True,
                              stdin=subprocess.DEVNULL, **_OHNE_FENSTER)
        if lauf.returncode != 0:
            raise unittest.SkipTest("Forge baut hier kein .exfat: %s" % lauf.stderr.decode("utf-8", "replace")[-200:])

    def _kopie(self, name: str) -> str:
        ordner = self.ordner / name
        ordner.mkdir()
        ziel = str(ordner / "Spiel.exfat")
        with open(self.basis, "rb") as quelle, open(ziel, "wb") as aus:
            for block in iter(lambda: quelle.read(1 << 20), b""):
                aus.write(block)
        return ziel

    def test_ein_hart_beendetes_aendern_sperrt_das_abbild_und_forge_stellt_es_wieder_her(self) -> None:
        bild = self._kopie("unterbrochen")
        journal = bild + fc.JOURNAL_ENDUNG
        lauf = subprocess.Popen([_EXE, *fc.edit_argumente(bild, [(self.gross, "neu/gross.bin")])], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, **_OHNE_FENSTER)
        frist = time.monotonic() + 60
        while lauf.poll() is None and not os.path.lexists(journal) and time.monotonic() < frist:
            pass
        lauf.kill()
        lauf.wait()
        if not os.path.lexists(journal):
            self.skipTest("Forge war fertig, bevor es sich beenden liess - kein Protokoll zum Pruefen")
        self.assertTrue(fc.aendern_unterbrochen(bild))
        with self.assertRaises(wz.Fehler) as ctx:
            fc.bauen(_EXE, bild, str(self.ordner / "unterbrochen" / "vorher.pkg"))
        self.assertIn("an earlier edit of this image was interrupted", str(ctx.exception))
        self.assertIn("als Quelle wählen und starten", fc.fehler_verstaendlich(str(ctx.exception), _t("de")))

        fc.wiederherstellen(_EXE, bild)
        self.assertFalse(os.path.lexists(journal), "Forge hat sein Protokoll abgeschlossen")
        self.assertFalse(fc.aendern_unterbrochen(bild))
        self.assertEqual(["Spiel.exfat"], sorted(n for n in os.listdir(os.path.dirname(bild)) if not n.endswith(".pkg")),
                         "--check legt nichts an")
        erg = fc.bauen(_EXE, bild, str(self.ordner / "unterbrochen" / "nachher.pkg"))
        self.assertEqual(4, erg.dateien, "param.json, eboot.bin, Daten und die erzeugten Metadaten - die halbe Aenderung ist weg")

    def test_ein_abbild_ohne_protokoll_bleibt_byte_fuer_byte_gleich(self) -> None:
        bild = self._kopie("sauber")
        vorher = _summe(bild)
        fc.wiederherstellen(_EXE, bild)
        self.assertEqual(vorher, _summe(bild))
        self.assertEqual(["Spiel.exfat"], os.listdir(os.path.dirname(bild)))

    def test_eine_fremde_datei_dieses_namens_bleibt_liegen_und_forge_sagt_warum(self) -> None:
        bild = self._kopie("fremd")
        journal = bild + fc.JOURNAL_ENDUNG
        Path(journal).write_bytes(_feste_bytes(5000, "fremd"))
        vorher = _summe(bild)
        with self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen(_EXE, bild)
        self.assertIn("not an undo journal; it is kept", str(ctx.exception))
        self.assertEqual(1, len(str(ctx.exception).splitlines()), "nur Forges Meldung, nicht der Bericht von --check")
        self.assertTrue(os.path.exists(journal))
        self.assertEqual(vorher, _summe(bild), "das Abbild bleibt unberuehrt")
        deutsch = fc.fehler_verstaendlich(str(ctx.exception), _t("de"))
        self.assertIn("ist kein Protokoll zum Rückgängigmachen; die Datei bleibt liegen", deutsch)
        self.assertNotIn("could not be settled", deutsch)

    def test_beim_lesen_eines_ordners_mit_junction_nennt_der_fehler_den_eintrag(self) -> None:
        if sys.platform != "win32":
            self.skipTest("NTFS-Verbindungen gibt es nur unter Windows")
        import _winapi
        import shutil
        spiel = self.ordner / "SpielMitVerbindung"
        shutil.copytree(self.spiel, spiel)
        ziel = self.ordner / "verbindungsziel"
        ziel.mkdir()
        _winapi.CreateJunction(str(ziel), str(spiel / "Verbindung"))
        self.addCleanup(os.rmdir, str(spiel / "Verbindung"))                    # die Verbindung zuerst loesen
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(_EXE, str(spiel))
        self.assertIn("symlink (not followed): Verbindung", str(ctx.exception))
        self.assertIn("(wird nicht verfolgt): Verbindung", fc.fehler_verstaendlich(str(ctx.exception), _t("de")))


if __name__ == "__main__":
    unittest.main()
