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
import subprocess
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
            _backport_eigene=lambda: None, _append_to_log=protokoll.append, _kennung_fehler_text=str,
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
        self.assertIn("errors=fehler + fw_fehler + len(korr_fehler) + len(param_fehler)", self.quelle)
        self.assertIn("fehler += len(param_fehler)", self.quelle)


class OrdnerAusEinemFfpkg(unittest.TestCase):
    """17.12.2026, Lauf mit Administratorrechten: ``.ffpkg`` -> Ordner liess jede Datei schreibgeschuetzt zurueck (robocopy uebernahm es vom
    nur lesbar eingehaengten Abbild). Danach scheiterten der Bau von ``ampr_emu.index`` und der Einbau der Asset-Packs an WinError 5."""

    def setUp(self) -> None:
        self.wurzel = tempfile.mkdtemp(prefix="ro_ffpkg_")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.addCleanup(file_io.schreibschutz_aufheben, self.wurzel)

    def _spiel(self, *namen: str) -> Path:
        spiel = Path(self.wurzel) / "spiel"
        for name in ("eboot.bin", "Media/a.bin", "Media/b.bin", *namen):
            (spiel / name).parent.mkdir(parents=True, exist_ok=True)
            (spiel / name).write_bytes(b"alt")
            os.chmod(spiel / name, stat.S_IREAD)
        return spiel

    @unittest.skipUnless(os.name == "nt", "nur unter Windows haengt das Loeschen am Attribut der Datei")
    def test_eine_widerspenstige_datei_haelt_die_uebrigen_nicht_auf(self) -> None:
        spiel = self._spiel("Media/unter/c.bin", "a_zuerst.bin")
        echt = os.chmod

        def chmod(pfad, modus, **kw):
            if os.path.basename(pfad) in ("a_zuerst.bin", "a.bin"):
                raise PermissionError(13, "gesperrt", pfad)
            return echt(pfad, modus, **kw)

        with mock.patch.object(file_io.os, "chmod", side_effect=chmod):
            self.assertEqual(3, file_io.schreibschutz_aufheben(str(spiel)))
        fest = sorted(p.name for p in spiel.rglob("*") if p.is_file() and not p.stat().st_mode & stat.S_IWRITE)
        self.assertEqual(["a.bin", "a_zuerst.bin"], fest)

    @unittest.skipUnless(os.name == "nt", "Junctions gibt es nur unter Windows")
    def test_hinter_einer_junction_bleibt_alles_wie_es_ist(self) -> None:
        spiel = self._spiel()
        fremd = Path(self.wurzel) / "fremd"
        fremd.mkdir()
        (fremd / "x.bin").write_bytes(b"x")
        os.chmod(fremd / "x.bin", stat.S_IREAD)
        subprocess.run(["cmd", "/c", "mklink", "/J", str(spiel / "verweis"), str(fremd)], check=True, capture_output=True,
                       creationflags=0x08000000)
        self.addCleanup(os.rmdir, spiel / "verweis")
        self.assertEqual(3, file_io.schreibschutz_aufheben(str(spiel)))
        self.assertFalse((fremd / "x.bin").stat().st_mode & stat.S_IWRITE)

    def test_jeder_kopierlauf_aus_einem_abbild_laesst_den_schreibschutz_weg(self) -> None:
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        aufrufe = [z for z in quelle.splitlines() if '"/COPY:DAT"' in z]
        self.assertEqual(3, len(aufrufe))
        self.assertEqual([], [z for z in aufrufe if '"/A-:R"' not in z])

    @unittest.skipUnless(os.name == "nt", "robocopy gibt es nur unter Windows")
    def test_robocopy_kopiert_mit_diesen_schaltern_ohne_schreibschutz(self) -> None:
        import subprocess
        spiel, ziel = self._spiel(), Path(self.wurzel) / "ziel"
        rc = subprocess.run(["robocopy.exe", str(spiel), str(ziel), "/E", "/COPY:DAT", "/DCOPY:DAT", "/A-:R", "/NP", "/MT:4"],
                            capture_output=True, timeout=60, creationflags=0x08000000).returncode
        self.assertLess(rc, 8)
        dateien = [p for p in ziel.rglob("*") if p.is_file()]
        self.assertEqual(3, len(dateien))
        self.assertEqual([], [p.name for p in dateien if not p.stat().st_mode & stat.S_IWRITE])

    def test_der_index_wird_auch_schreibgeschuetzt_neu_gebaut(self) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as APP
        spiel = self._spiel("ampr_emu.index", "fakelib/libSceAmpr.sprx")
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        self.assertEqual((4, 0), gui._build_ampr_index_local(spiel, spiel / "ampr_emu.index"))
        self.assertNotEqual(b"alt", (spiel / "ampr_emu.index").read_bytes())
        self.assertFalse((spiel / "ampr_emu.index.tmp").exists())

    def test_der_zstd_satz_wird_uebernommen_und_die_originale_fallen_weg(self) -> None:
        from types import SimpleNamespace as N
        from ps5_validator.utils import ampr_zstdpack as zp
        namen = (zp.bandname(0), zp.INDEX_NAME)
        spiel, aus = self._spiel(*namen, zp.bandname(1)), Path(self.wurzel) / "aus"
        aus.mkdir()
        for name in namen:
            (aus / name).write_bytes(b"neu!")
        index = N(baender=[1], dateien=[N(pfad="Media/a.bin", groesse=3), N(pfad="Media/b.bin", groesse=3)])
        zp.uebernehmen(str(aus), str(spiel), index)
        self.assertEqual([b"neu!"] * 2, [(spiel / n).read_bytes() for n in namen])
        self.assertFalse((spiel / zp.bandname(1)).exists(), "Ein altes Band bleibt sonst als Ballast liegen.")
        self.assertEqual(2, zp.originale_entfernen(str(spiel), index)["files"])
        self.assertFalse((spiel / "Media").exists())
        os.chmod(spiel / zp.INDEX_NAME, stat.S_IREAD)
        self.assertEqual(2, zp.packdateien_entfernen(str(spiel)))

    def test_vor_dem_entfernen_der_lz4_originale_faellt_der_schreibschutz(self) -> None:
        from ps5_validator.utils import ampr_assetpakete as ap
        spiel, gesehen = self._spiel(), []

        def werkzeug(argumente, *_a, **_k):
            gesehen.append([p.name for p in spiel.rglob("*") if p.is_file() and not p.stat().st_mode & stat.S_IWRITE])
            return "{}"

        with mock.patch.object(ap, "_lauf", side_effect=werkzeug):
            ap.quellen_entfernen("manifest", str(spiel))
        self.assertEqual([[]] if os.name == "nt" else [gesehen[0]], gesehen)

    def test_datei_entfernen_stellt_den_schreibschutz_nach_einem_fehlschlag_wieder_her(self) -> None:
        datei = self._spiel() / "eboot.bin"
        with mock.patch.object(file_io.os, "remove", side_effect=PermissionError("gesperrt")):
            with self.assertRaises(PermissionError):
                file_io.datei_entfernen(str(datei))
        self.assertEqual(0, datei.stat().st_mode & stat.S_IWRITE)
        file_io.datei_entfernen(str(datei))                           # Gegenprobe
        self.assertFalse(datei.exists())
        with self.assertRaises(FileNotFoundError):
            file_io.datei_entfernen(str(datei))


if __name__ == "__main__":
    unittest.main()
