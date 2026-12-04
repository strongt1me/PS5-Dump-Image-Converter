# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), stille-2 und stille-3: schreibgeschuetzte Zieldateien.

Dumps aus Abbildern tragen das Schreibschutz-Attribut oft (robocopy ``/COPY:DAT``, UFS2Tool/Dokan uebernehmen es). Unter
Windows scheitert ``os.replace`` auf so eine Datei mit ``[WinError 5]``. Der BACKPORT der ELF-Dateien war seit 24.09.2026
(H7-5) dagegen geschuetzt, das Fake-Signieren und die ``param.json`` nicht: Der Bau meldete Erfolg, das Spiel startete nie.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import fake_signieren as fs        # noqa: E402
from ps5_validator.utils import file_io                     # noqa: E402
from ps5_validator.utils import ps5_backport as bp          # noqa: E402
from test_backport import baue_elf                          # noqa: E402

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
BASIS = str(PROJEKT / "Backport_Fakelibs")
PARAM = {"titleId": "PPSA01234", "contentId": "UP0000-PPSA01234_00-TESTSPIEL0000000",
         "requiredSystemSoftwareVersion": "0x1001000000000000", "sdkVersion": "0x0900000000000000"}


def _schreibschutz(pfad: str) -> None:
    os.chmod(pfad, stat.S_IREAD)


class _Temp(unittest.TestCase):
    def setUp(self) -> None:
        self.wurzel = tempfile.mkdtemp(prefix="gp4_schreibschutz_")
        self.addCleanup(self._weg)

    def _weg(self) -> None:
        for ordner, _o, dateien in os.walk(self.wurzel):
            for name in dateien:
                try:
                    os.chmod(os.path.join(ordner, name), stat.S_IWRITE | stat.S_IREAD)
                except OSError:
                    pass
        shutil.rmtree(self.wurzel, ignore_errors=True)


class DateiErsetzenTests(_Temp):
    def _datei(self, name: str, inhalt: bytes) -> str:
        pfad = os.path.join(self.wurzel, name)
        with open(pfad, "wb") as fh:
            fh.write(inhalt)
        return pfad

    def test_ersetzt_auch_eine_schreibgeschuetzte_datei(self) -> None:
        ziel = self._datei("ziel.bin", b"alt")
        zwischen = self._datei("ziel.bin.neu", b"neu")
        _schreibschutz(ziel)
        file_io.datei_ersetzen(zwischen, ziel)
        with open(ziel, "rb") as fh:
            self.assertEqual(b"neu", fh.read())
        self.assertFalse(os.path.exists(zwischen))

    def test_scheitert_auch_der_zweite_versuch_bleibt_der_schreibschutz_bestehen(self) -> None:
        """Pruefrunde 03.12.2026: Der Inhalt des Ziels blieb schon immer; jetzt bleibt auch sein Schreibschutz-Attribut."""
        ziel = self._datei("ziel.bin", b"alt")
        zwischen = self._datei("ziel.bin.neu", b"neu")
        _schreibschutz(ziel)
        with mock.patch.object(file_io.os, "replace", side_effect=PermissionError("gesperrt")):
            with self.assertRaises(PermissionError):
                file_io.datei_ersetzen(zwischen, ziel)
        self.assertEqual(0, os.stat(ziel).st_mode & stat.S_IWRITE, "Das Ziel ist wieder schreibgeschuetzt.")
        with open(ziel, "rb") as fh:
            self.assertEqual(b"alt", fh.read())

    def test_ein_fehlendes_ziel_wird_einfach_angelegt(self) -> None:
        zwischen = self._datei("a.neu", b"x")
        ziel = os.path.join(self.wurzel, "a.bin")
        file_io.datei_ersetzen(zwischen, ziel)
        self.assertTrue(os.path.isfile(ziel))

    def test_eine_fehlende_zwischendatei_bleibt_ein_fehler(self) -> None:
        ziel = self._datei("z.bin", b"alt")
        with self.assertRaises(OSError):
            file_io.datei_ersetzen(os.path.join(self.wurzel, "gibt_es_nicht.neu"), ziel)
        with open(ziel, "rb") as fh:
            self.assertEqual(b"alt", fh.read(), "Das Ziel bleibt, wie es war.")


class FakeSignierenSchreibschutzTests(_Temp):
    def _elf(self) -> bytes:
        daten = bytearray(baue_elf())
        struct.pack_into("<H", daten, 0x10, fs.ET_SCE_EXEC_ASLR)
        return bytes(daten)

    def test_eine_schreibgeschuetzte_eboot_wird_signiert(self) -> None:
        pfad = os.path.join(self.wurzel, "eboot.bin")
        with open(pfad, "wb") as fh:
            fh.write(self._elf())
        _schreibschutz(pfad)
        self.assertEqual(["eboot.bin"], fs.unsignierte_finden(self.wurzel))
        ergebnis = fs.signieren(self.wurzel, ["eboot.bin"])
        self.assertEqual([], ergebnis.fehler)
        self.assertEqual(["eboot.bin"], ergebnis.signiert)
        with open(pfad, "rb") as fh:
            self.assertIn(fh.read(4), fs.SELF_KENNUNGEN, "Die Datei ist ein SELF, kein einfaches ELF mehr.")
        self.assertEqual([], fs.unsignierte_finden(self.wurzel))

    def test_ein_echter_fehler_bleibt_ein_fehler_und_laesst_das_original(self) -> None:
        pfad = os.path.join(self.wurzel, "eboot.bin")
        roh = self._elf()
        with open(pfad, "wb") as fh:
            fh.write(roh)
        with mock.patch.object(file_io, "datei_ersetzen", side_effect=PermissionError("gesperrt")):
            ergebnis = fs.signieren(self.wurzel, ["eboot.bin"])
        self.assertEqual(1, len(ergebnis.fehler))
        self.assertEqual([], ergebnis.signiert)
        with open(pfad, "rb") as fh:
            self.assertEqual(roh, fh.read())
        self.assertFalse(os.path.exists(pfad + fs._ZWISCHEN), "Die Zwischendatei wird weggeraeumt.")


class ParamJsonSchreibschutzTests(_Temp):
    def _spiel(self) -> str:
        spiel = os.path.join(self.wurzel, "spiel")
        os.makedirs(os.path.join(spiel, "sce_sys"))
        pfad = os.path.join(spiel, "sce_sys", "param.json")
        with open(pfad, "w", encoding="utf-8") as fh:
            json.dump(PARAM, fh)
        return spiel

    def test_eine_schreibgeschuetzte_param_json_wird_herabgesetzt(self) -> None:
        spiel = self._spiel()
        pfad = os.path.join(spiel, "sce_sys", "param.json")
        _schreibschutz(pfad)
        aenderungen = bp.param_json_anpassen(spiel, 4)
        self.assertEqual(["requiredSystemSoftwareVersion", "sdkVersion"], [a[0] for a in aenderungen])
        with open(pfad, encoding="utf-8") as fh:
            werte = json.load(fh)
        self.assertEqual("0x0400000000000000", werte["requiredSystemSoftwareVersion"])
        self.assertEqual("0x0400000000000000", werte["sdkVersion"])
        self.assertFalse(os.path.exists(pfad + ".bp_neu"))

    def test_der_backport_ordner_setzt_auch_eine_schreibgeschuetzte_param_json_herab(self) -> None:
        spiel = self._spiel()
        with open(os.path.join(spiel, "eboot.bin"), "wb") as fh:
            fh.write(baue_elf(ps5_sdk=0x09000040))
        _schreibschutz(os.path.join(spiel, "sce_sys", "param.json"))
        ausgabe = os.path.join(self.wurzel, "ausgabe")
        os.makedirs(ausgabe)
        ergebnis = bp.backport_ordner_bauen(spiel, ausgabe, "PPSA01234", 4, BASIS)
        self.assertEqual(0, ergebnis["fehler"], ergebnis["fehlermeldungen"])
        with open(os.path.join(ergebnis["ziel"], "sce_sys", "param.json"), encoding="utf-8") as fh:
            self.assertEqual("0x0400000000000000", json.load(fh)["requiredSystemSoftwareVersion"])

    def test_ein_fehler_bei_der_param_json_steht_in_der_fehlerzahl(self) -> None:
        """Bis 03.12.2026 kam er nur in ``fehlermeldungen``; die Fertigmeldung sagte "0 Fehler"."""
        spiel = self._spiel()
        with open(os.path.join(spiel, "eboot.bin"), "wb") as fh:
            fh.write(baue_elf(ps5_sdk=0x09000040))
        ausgabe = os.path.join(self.wurzel, "ausgabe")
        os.makedirs(ausgabe)
        with mock.patch.object(bp, "param_json_anpassen", side_effect=PermissionError("gesperrt")):
            ergebnis = bp.backport_ordner_bauen(spiel, ausgabe, "PPSA01234", 4, BASIS)
        self.assertEqual(1, ergebnis["fehler"])
        self.assertIn("sce_sys/param.json", [m[0] for m in ergebnis["fehlermeldungen"]])


class HauptmodulTests(unittest.TestCase):
    """Die Aufrufer im Hauptmodul zaehlen den param.json-Fehler mit."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.quelle = HAUPTDATEI.read_text(encoding="utf-8")

    def test_backport_param_json_meldet_den_fehler_zurueck(self) -> None:
        """Die echte Methode, mit einer Attrappe als ``self``: Ein Fehler steht im Protokoll UND in der gereichten Fehlerliste."""
        import types
        import PS5ImageConverter_Pro_FINAL_revised as APP
        protokoll: list = []
        gui = types.SimpleNamespace(
            _backport_eigene=lambda: None, _append_to_log=protokoll.append,
            _t=lambda schluessel, **w: schluessel + repr(sorted((k, str(v)) for k, v in w.items())))
        fehlerliste: list = []
        with mock.patch.object(bp, "param_json_anpassen", side_effect=PermissionError("gesperrt")):
            self.assertEqual(0, APP.PS5ConverterGUI._backport_param_json(gui, "ordner", 4, fehlerliste))
            self.assertEqual([("sce_sys/param.json", "gesperrt")], fehlerliste)
            self.assertTrue(any("backport.log_failed" in z for z in protokoll), protokoll)
            # ohne Liste (alter Aufruf) bleibt es bei der Protokollzeile - kein Absturz
            self.assertEqual(0, APP.PS5ConverterGUI._backport_param_json(gui, "ordner", 4))
        # Gegenprobe: ohne Fehler bleibt die Liste leer und die Zahl der Aenderungen kommt zurueck
        with mock.patch.object(bp, "param_json_anpassen", return_value=[("sdkVersion", "0x09", "0x04")]):
            leer: list = []
            self.assertEqual(1, APP.PS5ConverterGUI._backport_param_json(gui, "ordner", 4, leer))
            self.assertEqual([], leer)

    def test_datei_ersetzen_im_hauptmodul_ist_die_aus_file_io(self) -> None:
        """Pruefrunde 03.12.2026, F-A: Die Kopie des Rumpfes im Hauptmodul stellte den Schreibschutz nach einem zweiten Fehlschlag nicht wieder her."""
        import PS5ImageConverter_Pro_FINAL_revised as APP
        wurzel = tempfile.mkdtemp(prefix="gp4_f_a_")
        self.addCleanup(shutil.rmtree, wurzel, True)
        ziel, zwischen = os.path.join(wurzel, "ziel.bin"), os.path.join(wurzel, "ziel.bin.neu")
        Path(ziel).write_bytes(b"alt")
        Path(zwischen).write_bytes(b"neu")
        os.chmod(ziel, stat.S_IREAD)
        self.addCleanup(os.chmod, ziel, stat.S_IWRITE | stat.S_IREAD)
        with mock.patch.object(file_io.os, "replace", side_effect=PermissionError("gesperrt")):
            with self.assertRaises(PermissionError):
                APP._datei_ersetzen(zwischen, ziel)
        self.assertEqual(0, os.stat(ziel).st_mode & stat.S_IWRITE, "Das Ziel ist wieder schreibgeschuetzt.")
        self.assertEqual(b"alt", Path(ziel).read_bytes())
        APP._datei_ersetzen(zwischen, ziel)                           # Gegenprobe: ohne gesperrtes Ziel wird ersetzt
        self.assertEqual(b"neu", Path(ziel).read_bytes())

    def test_der_einbau_und_das_fenster_zaehlen_ihn_in_der_fehlerzahl(self) -> None:
        self.assertIn("errors=fehler + len(korr_fehler) + len(param_fehler)", self.quelle)
        self.assertIn("fehler += len(param_fehler)", self.quelle)


if __name__ == "__main__":
    unittest.main()
