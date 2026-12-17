# -*- coding: utf-8 -*-
"""Die Ueberschreib-Frage nennt beide Title-IDs (Vor-Release-Pruefung 14.12.2026, P3).

Seit 13.12.2026 heisst ein Paket mit der Vorlage ``{name}`` nach seinem Titel ohne Title-ID. Die EU- und die US-Fassung
eines Spiels ergeben so in zwei getrennten Laeufen denselben Namen. Die Frage "Datei bereits vorhanden - ueberschreiben?"
zeigte nur den Pfad, und ein "Ja" loeschte die andere Regionsfassung. Der Nutzer entschied: beide Title-IDs nennen.

Geprueft wird an echten Lesern (Paketkopf, ``param.json`` eines Ordners) und an allen drei Fragen: Einzellauf, Vorpruefung
der Sammelkonvertierung (zeigt ein Ziel mit anderer Title-ID zuerst) und Frage je Datei.
"""
from __future__ import annotations

import ast
import io
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ueberschreiben_kennungen")

from ps5_validator.utils import i18n                        # noqa: E402
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402

SCHLUESSEL = {
    "ueberschreiben.kennung_anders": {"alt", "neu"},
    "ueberschreiben.kennung_anders_abbild": {"alt", "neu"},
    "ueberschreiben.kennung_gleich": {"kennung"},
    "ueberschreiben.kennung_unbekannt": {"neu"},
}


def _ps5_paket(pfad: Path, title_id: str, titel: str = "Crazy Chicken") -> Path:
    """Ein PS5-Paket wie in ``test_pkg_quelle.ps5_paket``: FIH-Kopf, bei 0x10000 ein CNT mit ``param.json``."""
    content_id = "UP0000-%s_00-0000000000000000" % title_id
    param = json.dumps({"titleId": title_id, "contentVersion": "01.000.000", "contentId": content_id,
                        "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": titel}},
                        "requiredSystemSoftwareVersion": "0x0700000000000000",
                        "applicationCategoryType": 0, "applicationDrmType": "standard"}).encode("utf-8")
    tabelle, ablage = 0x2000, 0x3000
    kopf = bytearray(0x5A0)
    kopf[0:4] = b"\x7fCNT"
    struct.pack_into(">I", kopf, 0x04, 0x40000001)
    struct.pack_into(">I", kopf, 0x10, 1)
    struct.pack_into(">I", kopf, 0x18, tabelle)
    kopf[0x40:0x40 + len(content_id)] = content_id.encode("ascii")
    struct.pack_into(">I", kopf, 0x74, 0x1A)
    struct.pack_into(">I", kopf, 0x78, 0x0A000000)
    cnt = bytearray(0x3000)
    cnt[:0x5A0] = kopf
    zeile = struct.pack(">IIIIII8x", 0x2000, 0, 0, 0, ablage, len(param))
    cnt[tabelle:tabelle + len(zeile)] = zeile
    fih = bytearray(0x100)
    fih[0:4] = b"\x7fFIH"
    struct.pack_into("<Q", fih, 0x58, 0x10000)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(bytes(fih) + b"\x00" * (0x10000 - len(fih)) + bytes(cnt) + param.ljust(0x1000, b"\x00"))
    return pfad


def _spielordner(pfad: Path, title_id: str) -> Path:
    (pfad / "sce_sys").mkdir(parents=True, exist_ok=True)
    (pfad / "sce_sys" / "param.json").write_text(json.dumps({
        "titleId": title_id, "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Crazy Chicken"}}}),
        encoding="utf-8")
    return pfad


def _t(schluessel: str, **werte: object) -> str:
    return schluessel + "|" + ",".join("%s=%s" % paar for paar in sorted(werte.items()))


def _gui():
    gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
    gui._t = _t
    gui._append_to_log = lambda *_a, **_k: None
    return gui


class _Tmp(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="kennungen_")
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)


class TitleIdLesenTests(_Tmp):
    """``_title_id_der_datei`` liest nur und wirft nie."""

    def test_paket_und_ordner(self) -> None:
        gui = _gui()
        self.assertEqual("PPSA01234", gui._title_id_der_datei(str(_ps5_paket(self.t / "eu.pkg", "PPSA01234"))))
        self.assertEqual("PPSA05678", gui._title_id_der_datei(str(_spielordner(self.t / "Crazy Chicken", "PPSA05678"))))

    def test_unlesbares_bleibt_leer(self) -> None:
        """Gegenprobe: kaputte Abbilder, ein leerer Ordner und eine fremde Endung liefern nichts - und keine Ausnahme."""
        gui = _gui()
        leer = self.t / "leer"
        leer.mkdir()
        for name in ("kaputt.ffpfsc", "kaputt.ffpfs", "kaputt.exfat", "kaputt.ffpkg", "kaputt.pkg", "spiel.zip"):
            (self.t / name).write_bytes(b"x" * 4096)
        for pfad in [leer, *(self.t / n for n in ("kaputt.ffpfsc", "kaputt.ffpfs", "kaputt.exfat", "kaputt.ffpkg",
                                                   "kaputt.pkg", "spiel.zip", "fehlt.exfat"))]:
            with self.subTest(pfad=pfad.name):
                self.assertEqual("", gui._title_id_der_datei(str(pfad)))


class EchteAbbilderTests(_Tmp):
    """Pruefung 15.12.2026: die Leser an echten Abbildern - gebaut mit dem mitgelieferten MkPFS 1.1.0 und, falls da, Dump Forge.

    Der Zweig ``.exfat`` nimmt ``mkpfs_dir`` selbst in den Suchpfad auf; bisher sahen die Tests nur kaputte Abbilder.
    """

    MKPFS = PROJEKT / "MkPFS-1.1.0"

    def setUp(self) -> None:
        super().setUp()
        self.spiel = _spielordner(self.t / "Spiel", "PPSA01234")
        (self.spiel / "eboot.bin").write_bytes(b"\x7fELF" + b"\x00" * 60)
        param = self.spiel / "sce_sys" / "param.json"
        werte = json.loads(param.read_text(encoding="utf-8"))
        werte.update({"contentId": "UP0000-PPSA01234_00-0000000000000000", "contentVersion": "01.000.000",
                      "masterVersion": "01.00", "applicationCategoryType": 0, "applicationDrmType": "standard",
                      "requiredSystemSoftwareVersion": "0x0700000000000000", "sdkVersion": "0x0700000000000000"})
        param.write_text(json.dumps(werte), encoding="utf-8")

    def _gui(self):
        gui = _gui()
        gui.mkpfs_dir = str(self.MKPFS)
        gui._current_language = "de"
        return gui

    def _mkpfs(self, *befehle: "list[str]") -> None:
        import contextlib
        if str(self.MKPFS) not in sys.path:
            sys.path.insert(0, str(self.MKPFS))
        import mkpfs.cli as mkpfs_cli  # noqa: PLC0415
        for befehl in befehle:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(0, mkpfs_cli.main(befehl), befehl)

    def test_exfat_ffpfs_und_ffpfsc(self) -> None:
        pfs = ["--no-verify-structure", "--no-adjust-output-file-extension", "--version", "PS5", "--inode-bits", "32",
               "--block-size", "65536"]
        self._mkpfs(["pack", "exfat", str(self.spiel), str(self.t / "a.exfat"), "--no-progress"],
                    ["pack", "folder", "--no-compress", *pfs, str(self.spiel), str(self.t / "a.ffpfs")],
                    ["pack", "folder", "--raw", "--no-compress", *pfs, str(self.spiel), str(self.t / "innen.dat")],
                    ["pack", "file", "--no-compress", "--cpu-count", "1", "--compression-level", "1", *pfs,
                     str(self.t / "innen.dat"), str(self.t / "a.ffpfsc")])
        gui = self._gui()
        for name in ("a.exfat", "a.ffpfs", "a.ffpfsc"):
            with self.subTest(abbild=name):
                self.assertEqual("PPSA01234", gui._title_id_der_datei(str(self.t / name)))

    def test_ffpkg_von_dump_forge(self) -> None:
        from ps5_validator.utils import forge_cli
        exe = forge_cli.werkzeug_suchen([str(PROJEKT)])
        if not exe:
            self.skipTest("fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
        import subprocess
        ziel = self.t / "a.ffpkg"
        lauf = subprocess.run([exe, "convert", str(self.spiel), "--to", "ffpkg", "-o", str(ziel)], capture_output=True, timeout=300)
        self.assertEqual(0, lauf.returncode, lauf.stderr[-2000:])
        self.assertEqual("PPSA01234", self._gui()._title_id_der_datei(str(ziel)))


class FrageTextTests(_Tmp):
    """``_ueberschreib_kennungen``: Pfad, darunter beide Title-IDs."""

    def setUp(self) -> None:
        super().setUp()
        self.eu = str(_ps5_paket(self.t / "eu.pkg", "PPSA01234"))

    def test_anderes_spiel(self) -> None:
        ziel = str(_spielordner(self.t / "ziel" / "Crazy Chicken", "PPSA05678"))
        text, anders = _gui()._ueberschreib_kennungen(self.eu, ziel)
        self.assertTrue(anders)
        self.assertTrue(text.startswith(ziel + "\n\n"), "der Pfad bleibt vorn")
        self.assertIn("ueberschreiben.kennung_anders|alt=PPSA05678,neu=PPSA01234", text)

    def test_dasselbe_spiel(self) -> None:
        ziel = str(_spielordner(self.t / "ziel" / "Crazy Chicken", "PPSA01234"))
        text, anders = _gui()._ueberschreib_kennungen(self.eu, ziel)
        self.assertFalse(anders)
        self.assertIn("ueberschreiben.kennung_gleich|kennung=PPSA01234", text)

    def test_vorhandene_datei_unlesbar(self) -> None:
        ziel = self.t / "Crazy Chicken.exfat"
        ziel.write_bytes(b"kein Abbild")
        text, anders = _gui()._ueberschreib_kennungen(self.eu, str(ziel))
        self.assertFalse(anders)
        self.assertIn("ueberschreiben.kennung_unbekannt|neu=PPSA01234", text)

    def test_ohne_kennung_der_quelle_bleibt_der_pfad(self) -> None:
        """Gegenprobe: Ohne lesbare Quelle wird das Ziel gar nicht erst gelesen."""
        gui = _gui()
        quelle = self.t / "ordner ohne param"
        quelle.mkdir()
        ziel = str(_spielordner(self.t / "ziel", "PPSA05678"))
        with mock.patch.object(gui, "_title_id_der_datei", wraps=gui._title_id_der_datei) as lesen:
            self.assertEqual((ziel, False), gui._ueberschreib_kennungen(str(quelle), ziel))
        self.assertEqual(1, lesen.call_count)

    def test_kommandozeile_liest_nichts(self) -> None:
        gui = _gui()
        gui._cli_mode = True
        ziel = str(_spielordner(self.t / "ziel", "PPSA05678"))
        with mock.patch.object(gui, "_title_id_der_datei") as lesen:
            self.assertEqual((ziel, False), gui._ueberschreib_kennungen(self.eu, ziel))
        lesen.assert_not_called()


class FragenTests(_Tmp):
    """Die drei Fragen zeigen den Text aus ``_ueberschreib_kennungen``."""

    KENNUNGEN = {"a.pkg": "PPSA01234", "b.pkg": "PPSA05678", "A.exfat": "PPSA01234", "B.exfat": "PPSA09999",
                 "c.ffpfsc": "PPSA07777", "C.exfat": "PPSA01111"}

    def _gui(self):
        gui = _gui()
        gui.root = object()
        gui._batch_ueberschreiben = None
        gui._batch_arbeitskopie_vorab = False
        gui._arbeitskopie_vorher_aktiv = lambda: True
        gui._batch_zielname = lambda quelle, _format: Path(quelle).stem.upper()
        gui._title_id_der_datei = lambda pfad: self.KENNUNGEN.get(os.path.basename(pfad), "")
        self.fragen: list[str] = []
        self.vorbelegt: list[bool] = []

        def _fragen(_titel, text, *_a, **_k):
            self.fragen.append(text)
            self.vorbelegt.append(_k.get("default_yes", _a[0] if _a else True))
            return False
        gui._ask_yesno_threadsafe = _fragen
        return gui

    def setUp(self) -> None:
        super().setUp()
        self.quellen = [str(self.t / "a.pkg"), str(self.t / "b.pkg")]
        self.ziel = self.t / "ziel"
        self.ziel.mkdir()
        for name in ("A.exfat", "B.exfat"):
            (self.ziel / name).write_bytes(b"alt")

    def test_vorpruefung_zeigt_das_andere_spiel(self) -> None:
        """a.pkg -> A.exfat ist dasselbe Spiel, b.pkg -> B.exfat ein anderes: Das zweite ist das Beispiel."""
        gui = self._gui()
        self.assertTrue(gui._batch_vorpruefung(self.quellen, str(self.ziel), "exfat"))
        self.assertEqual(1, len(self.fragen))
        self.assertIn(str(self.ziel / "B.exfat"), self.fragen[0])
        self.assertIn("kennung_anders|alt=PPSA09999,neu=PPSA05678", self.fragen[0])
        self.assertIs(False, gui._batch_ueberschreiben)
        self.assertEqual([False], self.vorbelegt, "ein anderes Spiel: \"Nein\" vorbelegt")

    def test_vorpruefung_ohne_abweichung_zeigt_das_erste(self) -> None:
        """Gegenprobe: Gehoeren alle Ziele zu ihrem Spiel, bleibt das erste das Beispiel."""
        self.KENNUNGEN = dict(self.KENNUNGEN, **{"B.exfat": "PPSA05678"})
        gui = self._gui()
        gui._batch_vorpruefung(self.quellen, str(self.ziel), "exfat")
        self.assertIn(str(self.ziel / "A.exfat"), self.fragen[0])
        self.assertIn("kennung_gleich|kennung=PPSA01234", self.fragen[0])
        self.assertEqual([True], self.vorbelegt, "dasselbe Spiel: \"Ja\" bleibt vorbelegt")

    def test_frage_je_datei(self) -> None:
        gui = self._gui()
        self.assertFalse(gui._batch_ueberschreiben_klaeren(self.quellen[1], str(self.ziel), "exfat"))
        self.assertIn("kennung_anders|alt=PPSA09999,neu=PPSA05678", self.fragen[0])
        self.assertEqual([False], self.vorbelegt)

    def test_frage_je_datei_beim_selben_spiel_mit_ja_vorbelegt(self) -> None:
        gui = self._gui()
        gui._batch_ueberschreiben_klaeren(self.quellen[0], str(self.ziel), "exfat")
        self.assertEqual([True], self.vorbelegt)

    def test_ein_abbild_als_quelle_bekommt_keinen_rat_zur_vorlage(self) -> None:
        """Die Vorlage fuer den Ausgabenamen liest ein Abbild nicht (``_ausgabe_stamm``): dort nur "anderer Zielordner"."""
        gui = self._gui()
        abbild_text, anders = gui._ueberschreib_kennungen(str(self.t / "c.ffpfsc"), str(self.ziel / "C.exfat"))
        self.assertTrue(anders)
        self.assertIn("kennung_anders_abbild|alt=PPSA01111,neu=PPSA07777", abbild_text)
        for quelle in (self.quellen[1], str(self.t)):
            with self.subTest(quelle=quelle):
                with mock.patch.object(gui, "_title_id_der_datei", side_effect=["PPSA07777", "PPSA01111"]):
                    text, _ = gui._ueberschreib_kennungen(quelle, str(self.ziel / "C.exfat"))
                self.assertIn("kennung_anders|alt=PPSA01111,neu=PPSA07777", text, "Paket und Ordner behalten den Rat")

    def test_einzellauf_nennt_die_kennungen(self) -> None:
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == "_run_engine_thread")
        quelltext = ast.unparse(knoten)
        self.assertIn("_kennung_text, _kennung_anders = self._ueberschreib_kennungen(src, output_exists_path)", quelltext)
        self.assertIn("path=_kennung_text", quelltext)
        self.assertIn("default_yes=not _kennung_anders", quelltext)


class TexteTests(unittest.TestCase):
    def test_alle_sprachen_mit_denselben_platzhaltern(self) -> None:
        import string
        for schluessel, platzhalter in SCHLUESSEL.items():
            for sprache in i18n.SUPPORTED_LANGUAGES:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = i18n.STRINGS[schluessel][sprache]
                    namen = {f for _l, f, _s, _k in string.Formatter().parse(text) if f}
                    self.assertEqual(platzhalter, namen)
                    self.assertNotIn("{{", text, "woertliche Klammern haelt der Platzhalter-Waechter fuer Platzhalter")


if __name__ == "__main__":
    unittest.main()
