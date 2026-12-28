"""Die Sperre gegen ein Aendern, das in Dump Forge noch laeuft (``forge_cli.in_gebrauch``, Nachtrag 28.12.2026).

Forge sperrt ein Abbild beim Aendern nicht, und sein Protokoll (``<Abbild>.forge-undo``) liegt waehrenddessen genauso daneben wie
nach einem harten Ende. Bis zum 28.12.2026 stand davor nur ein Satz in der Rueckfrage "wiederherstellen?"; ein Ja mitten in ein
laufendes Aendern haette das Abbild zerstoert. Jetzt sieht das Programm selbst nach, wer die Datei offen hat - unter Windows ueber
den Restart Manager, unter Linux ueber ``/proc``, sonst ueber ``lsof`` -, und wo das nicht geht, ob sie sich gerade aendert.

Gemessen am echten Dump Forge 0.7.3 (``edit`` angehalten, waehrend es schreibt): Die Abfrage nennt ``ps5-dump-forge``, und
``wiederherstellen`` lehnt ab, ohne Forge zu starten. Hier dasselbe mit einem fremden Prozess, der die Datei offen haelt.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forge_sperre")

from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")
#: Ein fremder Prozess, der die Datei oeffnet, das meldet und offen haelt, bis er beendet wird.
HALTER = "import sys, time\nf = open(sys.argv[1], 'rb')\nprint('offen', flush=True)\ntime.sleep(120)\n"
#: Der Interpreter selbst, nicht der Starter einer virtuellen Umgebung: Unter Windows reicht ``.venv\\Scripts\\python.exe`` nur an
#: ihn weiter - beendet man den Starter, haelt der eigentliche Prozess die Datei noch einen Augenblick offen.
PYTHON = getattr(sys, "_base_executable", None) or sys.executable


def _t(sprache: str = "de"):
    def t(schluessel: str, **werte) -> str:
        return STRINGS[schluessel][sprache].format(**werte)
    return t


class _Ablage(unittest.TestCase):

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._temp.cleanup)
        self.bild = os.path.join(self._temp.name, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild" * 100)
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")

    def _halter(self, pfad: str) -> "subprocess.Popen":
        extra = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
        kind = subprocess.Popen([PYTHON, "-I", "-c", HALTER, pfad], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, text=True, **extra)

        def beenden() -> None:
            kind.kill()
            kind.wait(timeout=30)
            kind.stdout.close()

        self.addCleanup(beenden)
        self.assertEqual("offen", kind.stdout.readline().strip(), "der fremde Prozess hat die Datei geoeffnet")
        return kind


class GebrauchTests(_Ablage):
    """Wer hat das Abbild oder sein Protokoll offen?"""

    def test_niemand_und_der_eigene_prozess_zaehlen_nicht(self) -> None:
        self.assertEqual("", fc.in_gebrauch(self.bild))
        with open(self.bild, "rb"), open(self.bild + fc.JOURNAL_ENDUNG, "rb"):
            self.assertEqual("", fc.in_gebrauch(self.bild), "was das Programm selbst offen hat, sperrt es nicht aus")
        self.assertEqual("", fc.gebrauch_fehler(self.bild))

    def test_eine_datei_die_es_nicht_gibt_ist_frei(self) -> None:
        self.assertEqual("", fc.in_gebrauch(os.path.join(self._temp.name, "fehlt.exfat")))

    def test_ein_fremder_prozess_am_abbild_wird_beim_namen_genannt(self) -> None:
        kind = self._halter(self.bild)
        wer = fc.in_gebrauch(self.bild)
        self.assertTrue(wer and wer != fc.GEBRAUCH_UNBEKANNT, wer)
        self.assertIn("python", wer.lower())
        satz = fc.gebrauch_fehler(self.bild)
        self.assertEqual(fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.bild, wer=wer), satz)
        self.assertTrue(fc.ist_gebrauch_fehler(satz))
        kind.kill()
        kind.wait(timeout=30)
        self.assertEqual("", fc.in_gebrauch(self.bild), "nach seinem Ende ist die Datei wieder frei")

    def test_auch_wer_nur_das_protokoll_offen_hat_haelt_das_abbild_in_gebrauch(self) -> None:
        self._halter(self.bild + fc.JOURNAL_ENDUNG)
        self.assertIn("python", fc.in_gebrauch(self.bild).lower())

    def test_wiederherstellen_lehnt_ab_ohne_forge_zu_starten(self) -> None:
        self._halter(self.bild)
        vorher = Path(self.bild).read_bytes()
        with mock.patch.object(wz, "laufen") as lauf, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen(os.path.join(self._temp.name, "kein-forge.exe"), self.bild)
        lauf.assert_not_called()
        self.assertTrue(fc.ist_gebrauch_fehler(str(ctx.exception)), str(ctx.exception))
        self.assertEqual(vorher, Path(self.bild).read_bytes())
        self.assertTrue(os.path.isfile(self.bild + fc.JOURNAL_ENDUNG), "das Protokoll bleibt, wie es ist")

    def test_wer_die_datei_nur_kurz_offen_hat_zaehlt_nicht(self) -> None:
        antworten = iter([["Virenscanner"], []])
        with mock.patch.object(fc, "_benutzer", side_effect=lambda pfade: next(antworten)) as wer, \
                mock.patch.object(fc.time, "sleep") as pause:
            self.assertEqual("", fc.in_gebrauch(self.bild))
        self.assertEqual(2, wer.call_count, "ein zweiter Blick nach der ersten Pause")
        self.assertEqual([mock.call(fc._GEBRAUCH_PAUSEN[0])], pause.call_args_list)

    def test_wer_nach_den_pausen_noch_daran_haengt_haelt_sie_in_gebrauch(self) -> None:
        with mock.patch.object(fc, "_benutzer", return_value=["ps5-dump-forge", "ps5-dump-forge", "Editor"]) as wer, \
                mock.patch.object(fc.time, "sleep"):
            self.assertEqual("Editor, ps5-dump-forge", fc.in_gebrauch(self.bild))
        self.assertEqual(1 + len(fc._GEBRAUCH_PAUSEN), wer.call_count)
        self.assertEqual([os.path.abspath(self.bild), os.path.abspath(self.bild) + fc.JOURNAL_ENDUNG], wer.call_args.args[0],
                         "gefragt wird nach dem Abbild und nach seinem Protokoll")

    def test_scheitert_die_abfrage_haelt_sie_den_lauf_nicht_auf(self) -> None:
        with mock.patch.object(fc, "_benutzer", side_effect=RuntimeError("kein Restart Manager")), \
                mock.patch.object(fc, "_aendert_sich", return_value=False) as ersatz:
            self.assertEqual("", fc.in_gebrauch(self.bild))
        ersatz.assert_called_once()


class ErsatzTests(_Ablage):
    """Wo sich die Programme nicht auflisten lassen: Aendert sich die Datei, waehrend man zusieht?"""

    def test_eine_ruhende_datei_ist_frei(self) -> None:
        with mock.patch.object(fc, "_benutzer", return_value=None):
            self.assertEqual("", fc.in_gebrauch(self.bild))
            self.assertEqual("", fc.gebrauch_fehler(self.bild))

    def test_eine_wachsende_datei_ist_in_gebrauch(self) -> None:
        ende = threading.Event()

        def schreiben() -> None:
            while not ende.is_set():
                with open(self.bild + fc.JOURNAL_ENDUNG, "ab") as datei:
                    datei.write(b"y")
                time.sleep(0.05)

        faden = threading.Thread(target=schreiben, daemon=True)
        faden.start()
        try:
            with mock.patch.object(fc, "_benutzer", return_value=None):
                self.assertEqual(fc.GEBRAUCH_UNBEKANNT, fc.in_gebrauch(self.bild))
                satz = fc.gebrauch_fehler(self.bild)
        finally:
            ende.set()
            faden.join(10)
        self.assertEqual(fc.EIGENE_SAETZE["wird_geaendert"].format(pfad=self.bild), satz)
        self.assertTrue(fc.ist_gebrauch_fehler(satz))


class AuflistenTests(unittest.TestCase):
    """Die Wege je System: ``lsof`` (macOS) und ``/proc`` (Linux); Windows prueft der echte Prozess oben."""

    def _lsof(self, rc: int, ausgabe: str):
        lauf = subprocess.CompletedProcess(["lsof"], rc, stdout=ausgabe, stderr="")
        with mock.patch.object(fc.subprocess, "run", return_value=lauf) as aufruf:
            ergebnis = fc._benutzer_lsof(["/a/Spiel.exfat", "/a/Spiel.exfat.forge-undo"])
        return ergebnis, aufruf

    def test_lsof_nennt_die_fremden_programme(self) -> None:
        eigen = os.getpid()
        ergebnis, aufruf = self._lsof(0, "p4711\ncps5-dump-forge\nf5\np%d\ncpython3\np4712\nc\n" % eigen)
        self.assertEqual(["ps5-dump-forge", "PID 4712"], ergebnis, "der eigene Prozess zaehlt nicht; ohne Namen steht die Nummer da")
        befehl = aufruf.call_args.args[0]
        self.assertEqual(["lsof", "-F", "pc", "--"], befehl[:4])
        self.assertEqual(["/a/Spiel.exfat", "/a/Spiel.exfat.forge-undo"], befehl[4:])

    def test_lsof_meldet_mit_eins_dass_niemand_sie_offen_hat(self) -> None:
        self.assertEqual([], self._lsof(1, "")[0])

    def test_ein_anderer_rueckgabewert_und_ein_fehlendes_lsof_heissen_unbekannt(self) -> None:
        self.assertIsNone(self._lsof(2, "")[0])
        with mock.patch.object(fc.subprocess, "run", side_effect=FileNotFoundError("lsof")):
            self.assertIsNone(fc._benutzer_lsof(["/a/Spiel.exfat"]))

    @unittest.skipIf(os.name == "nt", "Verknuepfungen wie in /proc lassen sich unter Windows nicht ohne Sonderrecht anlegen")
    def test_proc_nennt_wer_die_datei_offen_hat(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            bild = os.path.join(ordner, "Spiel.exfat")
            Path(bild).write_bytes(b"x")
            proc = os.path.join(ordner, "proc")
            for pid, name, ziel in (("4711", "ps5-dump-forge\n", bild), ("4712", "", bild), ("4713", "cat\n", os.path.join(ordner, "x")),
                                    (str(os.getpid()), "python3\n", bild)):
                os.makedirs(os.path.join(proc, pid, "fd"))
                os.symlink(ziel, os.path.join(proc, pid, "fd", "3"))
                Path(proc, pid, "comm").write_text(name, encoding="utf-8")
            os.makedirs(os.path.join(proc, "self"))
            self.assertEqual(["PID 4712", "ps5-dump-forge"], sorted(fc._benutzer_proc([bild], proc)))
            self.assertIsNone(fc._benutzer_proc([bild], os.path.join(ordner, "fehlt")))

    @unittest.skipUnless(sys.platform.startswith("linux"), "nur unter Linux")
    def test_unter_linux_sieht_die_abfrage_einen_echten_fremden_prozess(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            bild = os.path.join(ordner, "Spiel.exfat")
            Path(bild).write_bytes(b"x")
            kind = subprocess.Popen([PYTHON, "-I", "-c", HALTER, bild], stdout=subprocess.PIPE, text=True)
            try:
                self.assertEqual("offen", kind.stdout.readline().strip())
                self.assertTrue(fc._benutzer_proc([bild]))
            finally:
                kind.kill()
                kind.wait(timeout=30)
                kind.stdout.close()


class SatzTests(unittest.TestCase):
    """Die beiden Saetze der Sperre: erkannt, und in der Sprache des Programms."""

    PFAD = "D:\\Spiele\\Spiel.exfat"

    def test_nur_die_beiden_saetze_gelten_als_sperre(self) -> None:
        belegt = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.PFAD, wer="ps5-dump-forge")
        aendert = fc.EIGENE_SAETZE["wird_geaendert"].format(pfad=self.PFAD)
        for text in (belegt, aendert, "Fehler: " + belegt, "  " + aendert + "\n"):
            with self.subTest(text=text):
                self.assertTrue(fc.ist_gebrauch_fehler(text))
        for text in ("", fc.EIGENE_SAETZE["ohne_text"], fc.EIGENE_SAETZE["protokoll_bleibt"].format(pfad=self.PFAD),
                     self.PFAD + ": an earlier edit's undo journal could not be settled"):
            with self.subTest(text=text):
                self.assertFalse(fc.ist_gebrauch_fehler(text))

    def test_aus_dem_befund_wird_der_passende_satz(self) -> None:
        for wer, kennung in (("ps5-dump-forge", "in_gebrauch"), (fc.GEBRAUCH_UNBEKANNT, "wird_geaendert")):
            with self.subTest(wer=wer), mock.patch.object(fc, "in_gebrauch", return_value=wer):
                self.assertEqual(fc.EIGENE_SAETZE[kennung].format(pfad=self.PFAD, wer=wer), fc.gebrauch_fehler(self.PFAD))
        with mock.patch.object(fc, "in_gebrauch", return_value=""):
            self.assertEqual("", fc.gebrauch_fehler(self.PFAD))

    def test_beide_saetze_stehen_in_allen_sprachen(self) -> None:
        belegt = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.PFAD, wer="ps5-dump-forge")
        aendert = fc.EIGENE_SAETZE["wird_geaendert"].format(pfad=self.PFAD)
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = fc.fehler_verstaendlich(belegt, _t(sprache))
                self.assertEqual(STRINGS["ps5pkg.forge_in_gebrauch"][sprache].format(pfad=self.PFAD, wer="ps5-dump-forge"), text)
                self.assertIn(self.PFAD, text)
                self.assertIn("ps5-dump-forge", text)
                text = fc.fehler_verstaendlich(aendert, _t(sprache))
                self.assertEqual(STRINGS["ps5pkg.forge_wird_geaendert"][sprache].format(pfad=self.PFAD), text)
                if sprache != "de":
                    self.assertNotIn("wird gerade", text)


if __name__ == "__main__":
    unittest.main()
