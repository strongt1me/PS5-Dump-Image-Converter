# -*- coding: utf-8 -*-
"""Nachtrag zur Gesamtpruefung vom 28.12.2026 - vier Punkte, die zuerst belassen waren.

* N1  Die Kopie des fertigen Pakets neben das Ziel laeuft in Bloecken: "Abbrechen" wirkt, die Anzeige laeuft mit
* N2  Der eigene UFS2-Leser gibt die Aenderungszeit aus dem Abbild weiter (Entpacken einer ``.ffpkg``)
* N3  Ein Teil eines geteilten Archivs (``spiel.7z.001``) wird mit dem Grund abgewiesen
* N4  Die Texte der Autoloader-Fragen nennen die Konsole (das Fenster prueft ``test_gp7_autoloader.py``)
"""
from __future__ import annotations

import os
import struct
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import abbild_pruefen               # noqa: E402
from ps5_validator.utils import archiv_quelle                # noqa: E402
from ps5_validator.utils import file_io                      # noqa: E402
from ps5_validator.utils import i18n                         # noqa: E402
from ps5_validator.utils import spielbaum as sb              # noqa: E402
from ps5_validator.utils import ufs2_schreiber as us         # noqa: E402

GUI = APP.PS5ConverterGUI
SPRACHEN = ("de", "en", "es", "it", "fr")
ZEIT = 1_600_000_000                                         # 13.09.2020


class _Ablage(unittest.TestCase):

    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory(prefix="gp7n_")
        self.addCleanup(ablage.cleanup)
        self.t = Path(ablage.name)


# ------------------------------------------------------------------------------------------------------------- N1
class AbbrechbareKopieTests(_Ablage):

    def _quelle(self, groesse: int = 100_000) -> Path:
        quelle = self.t / "quelle.pkg"
        quelle.write_bytes(os.urandom(groesse))
        os.utime(quelle, (ZEIT, ZEIT))
        return quelle

    def test_inhalt_zeit_und_meldungen(self) -> None:
        quelle, ziel, meldungen = self._quelle(), self.t / "ziel.pkg", []
        with mock.patch.object(file_io, "KOPIE_BLOCK", 30_000):
            file_io.datei_kopieren_abbrechbar(quelle, ziel, abbruch=lambda: False, fortschritt=lambda a, b: meldungen.append((a, b)))
        self.assertEqual(quelle.read_bytes(), ziel.read_bytes())
        self.assertEqual(ZEIT, int(ziel.stat().st_mtime), "die Zeit der Quelle, wie bei copy2")
        self.assertEqual([(30_000, 100_000), (60_000, 100_000), (90_000, 100_000), (100_000, 100_000)], meldungen)

    def test_ein_abbruch_mitten_drin_laesst_keine_halbe_datei(self) -> None:
        quelle, ziel, bloecke = self._quelle(), self.t / "ziel.pkg", []
        with mock.patch.object(file_io, "KOPIE_BLOCK", 30_000), self.assertRaises(file_io.KopieAbgebrochen):
            file_io.datei_kopieren_abbrechbar(quelle, ziel, abbruch=lambda: len(bloecke) >= 2,
                                              fortschritt=lambda a, _b: bloecke.append(a))
        self.assertEqual([30_000, 60_000], bloecke, "nach dem Block, in dem der Abbruch kam, war Schluss")
        self.assertFalse(ziel.exists())
        self.assertEqual(100_000, quelle.stat().st_size, "die Quelle bleibt")

    def test_ein_abbruch_vor_dem_ersten_block(self) -> None:
        ziel = self.t / "ziel.pkg"
        with self.assertRaises(file_io.KopieAbgebrochen):
            file_io.datei_kopieren_abbrechbar(self._quelle(), ziel, abbruch=lambda: True)
        self.assertFalse(ziel.exists())

    def test_eine_leere_datei(self) -> None:
        ziel = self.t / "ziel.pkg"
        file_io.datei_kopieren_abbrechbar(self._quelle(0), ziel, abbruch=lambda: False)
        self.assertEqual(b"", ziel.read_bytes())

    def test_ein_fehler_mitten_drin_laesst_keine_halbe_datei(self) -> None:
        ziel = self.t / "ziel.pkg"

        def voll(_kopiert, _gesamt):
            raise OSError(28, "Platte voll")

        with mock.patch.object(file_io, "KOPIE_BLOCK", 30_000), self.assertRaises(OSError):
            file_io.datei_kopieren_abbrechbar(self._quelle(), ziel, abbruch=lambda: False, fortschritt=voll)
        self.assertFalse(ziel.exists())

    def test_eine_vorhandene_datei_die_sich_nicht_oeffnen_laesst_bleibt(self) -> None:
        """Entfernt wird nur die eigene halbe Datei: Laesst sich eine vorhandene nicht zum Schreiben oeffnen, bleibt sie samt Inhalt.

        Unter Linux und macOS ist das eine Datei ohne Schreibrecht in einem beschreibbaren Ordner - ``os.remove`` naehme sie dort weg.
        Hier fuer jedes System gleich nachgestellt: Das Oeffnen des Ziels scheitert, das Loeschen ginge (Urteil des Pruefers
        28.12.2026: Mit einem Ordner als Ziel bestand der Test auch ohne die Unterscheidung).
        """
        quelle, ziel = self._quelle(), self.t / "ziel.pkg"
        ziel.write_bytes(b"alt")
        echt = open

        def oeffnen(pfad, modus="r", *a, **k):
            if os.fspath(pfad) == str(ziel) and "w" in modus:
                raise PermissionError(13, "gesperrt")
            return echt(pfad, modus, *a, **k)

        with mock.patch.object(file_io, "open", side_effect=oeffnen, create=True), self.assertRaises(PermissionError):
            file_io.datei_kopieren_abbrechbar(quelle, ziel, abbruch=lambda: False)
        self.assertEqual(b"alt", ziel.read_bytes())

    def test_ein_ordner_unter_dem_zielnamen_bleibt(self) -> None:
        ziel = self.t / "ziel.pkg"
        ziel.mkdir()
        with self.assertRaises(OSError):
            file_io.datei_kopieren_abbrechbar(self._quelle(), ziel, abbruch=lambda: False)
        self.assertTrue(ziel.is_dir())

    def test_ohne_quelle_entsteht_nichts(self) -> None:
        ziel = self.t / "ziel.pkg"
        with self.assertRaises(FileNotFoundError):
            file_io.datei_kopieren_abbrechbar(self.t / "fehlt.pkg", ziel, abbruch=lambda: False)
        self.assertFalse(ziel.exists())

    def test_beide_paketwege_kopieren_nicht_mehr_am_stueck(self) -> None:
        """Waechter: ``shutil.copy2`` neben das Ziel kehrt in keinem der beiden Wege zurueck."""
        import ast
        for datei, name in ((Path(APP.__file__), "_forge_umwandeln"),
                            (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py", "_lauf_bauen_forge")):
            methode = next(k for k in ast.walk(ast.parse(datei.read_text(encoding="utf-8")))
                           if isinstance(k, ast.FunctionDef) and k.name == name)
            text = ast.unparse(methode)
            self.assertNotIn("shutil.copy", text, name)
            self.assertIn("file_io.datei_kopieren_abbrechbar(", text, name)
            self.assertIn("file_io.KopieAbgebrochen", text, name)


# ------------------------------------------------------------------------------------------------------------- N2
class AenderungszeitTests(_Ablage):

    def _abbild(self, zeit: "int | None") -> str:
        ziel = str(self.t / "a.ffpkg")
        us.planen([("eboot.bin", 3, lambda: iter([b"abc"])), ("data/b.bin", 5000, lambda: iter([b"b" * 5000]))], ("leer",),
                  profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0), zeit=zeit).schreiben(ziel)
        return ziel

    def test_der_leser_nennt_die_zeit_aus_dem_abbild(self) -> None:
        with sb.Ufs2Baum(self._abbild(ZEIT)) as baum:
            self.assertEqual({"eboot.bin": ZEIT, "data/b.bin": ZEIT}, {d.rel: d.mtime for d in baum.dateien()})

    def test_zeit_des_dateisystems_und_der_inodes_sind_zweierlei(self) -> None:
        ziel = str(self.t / "b.ffpkg")
        us.planen([("eboot.bin", 3, lambda: iter([b"abc"]))], (), profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0),
                  zeit=ZEIT, zeit_inodes=ZEIT + 77).schreiben(ziel)
        with sb.Ufs2Baum(ziel) as baum:
            self.assertEqual([ZEIT + 77], [d.mtime for d in baum.dateien()])

    def test_gelesen_wird_die_aenderungszeit_und_keine_der_drei_anderen(self) -> None:
        """Der Schreiber setzt Zugriff, Aenderung, Statuswechsel und Anlage gleich - erst vier verschiedene Werte zeigen, welche
        Zeit der Leser nimmt: ``di_mtime`` bei Byte 40 des Inodes (Urteil des Pruefers 28.12.2026)."""
        ziel = self._abbild(ZEIT)
        daten = bytearray(Path(ziel).read_bytes())
        gleich = struct.pack("<qqqq", ZEIT, ZEIT, ZEIT, ZEIT)
        stellen, ab = [], daten.find(gleich)
        while ab >= 0:
            stellen.append(ab)
            ab = daten.find(gleich, ab + len(gleich))
        self.assertGreaterEqual(len(stellen), 4, "Wurzel, data und die zwei Dateien")
        for stelle in stellen:
            daten[stelle:stelle + len(gleich)] = struct.pack("<qqqq", ZEIT + 100, ZEIT + 200, ZEIT + 300, ZEIT + 400)
        Path(ziel).write_bytes(daten)
        with sb.Ufs2Baum(ziel) as baum:
            self.assertEqual({"eboot.bin": ZEIT + 200, "data/b.bin": ZEIT + 200}, {d.rel: d.mtime for d in baum.dateien()})

    def test_andere_quellen_nennen_keine(self) -> None:
        self.assertEqual(0, sb.BaumDatei("x", 1, lambda _s: iter([b"x"])).mtime)
        ordner = self.t / "spiel"
        ordner.mkdir()
        (ordner / "eboot.bin").write_bytes(b"x")
        with sb.OrdnerBaum(str(ordner)) as baum:
            self.assertEqual([0], [d.mtime for d in baum.dateien()])


# ------------------------------------------------------------------------------------------------------------- N3
class TeilarchivTests(_Ablage):

    def _datei(self, name: str) -> str:
        pfad = self.t / name
        pfad.write_bytes(b"7z\xbc\xaf\x27\x1c")
        return str(pfad)

    def test_erkannt_wird_der_name(self) -> None:
        for name, soll in (("spiel.7z.001", True), ("Spiel.ZIP.002", True), ("mein spiel.7Z.010", True), ("spiel.7z", False),
                           ("spiel.part1.rar", False), ("spiel.001", False), ("spiel.7z.0001", False),
                           ("spiel.7z.001.txt", False), ("spiel.rar.001", False)):
            with self.subTest(name=name):
                self.assertIs(soll, archiv_quelle.ist_teilarchiv(self._datei(name)))
                self.assertFalse(archiv_quelle.ist_archiv(self._datei(name)) and soll, "ein Teil gilt nicht als Archiv")
        self.assertFalse(archiv_quelle.ist_teilarchiv(str(self.t / "fehlt.7z.001")))
        (self.t / "ordner.7z.001").mkdir()
        self.assertFalse(archiv_quelle.ist_teilarchiv(str(self.t / "ordner.7z.001")), "ein Ordner dieses Namens ist ein Ordner")

    def test_aufgabe_1_und_5_nennen_den_grund(self) -> None:
        stand = abbild_pruefen.Pruefstand(text=lambda s, **w: s + "|" + ",".join(sorted(str(v) for v in w.values())))
        teil = self._datei("spiel.7z.001")
        for aufgabe in ("pack_folder", "batch_convert"):
            with self.subTest(aufgabe=aufgabe):
                self.assertEqual("srccheck.teilarchiv|spiel.7z.001", stand._validate_source_path(teil, aufgabe))
        # Seit dem Nachtrag am 28.12.2026 nennt jede Aufgabe den Grund (``test_forge_unterbrochen_start.TeilarchivTests``).
        self.assertEqual("srccheck.teilarchiv_abbild|spiel.7z.001", stand._validate_source_path(teil, "pack_file"))
        self.assertTrue(stand._validate_source_path(self._datei("spiel.001"), "pack_folder").startswith("srccheck.not_a_folder"))
        ordner = self.t / "spiel"
        ordner.mkdir()
        self.assertEqual("", stand._validate_source_path(str(ordner), "pack_folder"))

    def test_der_knopf_archiv_meldet_es_statt_zu_entpacken(self) -> None:
        g = types.SimpleNamespace(root=None, _t=lambda s, **w: s + "|" + ",".join(sorted(str(v) for v in w.values())),
                                  _archiv_ordner_klaeren=mock.Mock(return_value=True), _archiv_als_quelle=mock.Mock())
        with mock.patch.object(APP.messagebox, "showerror") as meldung:
            GUI._archiv_waehlen(g, self._datei("spiel.zip.001"))
        g._archiv_ordner_klaeren.assert_not_called()
        g._archiv_als_quelle.assert_not_called()
        self.assertEqual("srccheck.teilarchiv|spiel.zip.001", meldung.call_args.args[1])
        with mock.patch.object(APP.messagebox, "showerror") as meldung:
            GUI._archiv_waehlen(g, self._datei("spiel.zip"))
        meldung.assert_not_called()
        g._archiv_als_quelle.assert_called_once()

    def test_der_text_steht_in_allen_sprachen(self) -> None:
        texte = i18n.STRINGS["srccheck.teilarchiv"]
        self.assertEqual(set(SPRACHEN), set(texte))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = texte[sprache].format(name="spiel.7z.001")
                self.assertIn("spiel.7z.001", text)
                self.assertIn("7-Zip", text)
        self.assertEqual(len(SPRACHEN), len({texte[s] for s in SPRACHEN}), "keine Sprache gleicht einer anderen")


# ------------------------------------------------------------------------------------------------------------- N4
class AutoloaderFragenTests(unittest.TestCase):

    def test_beide_fragen_nennen_die_konsole_in_allen_sprachen(self) -> None:
        for schluessel, werte in (("autoloader.restore_message", {"count": 3}),
                                  ("autoloader.delete_message", {"count": 2, "namen": "a.elf"})):
            for sprache in SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = i18n.STRINGS[schluessel][sprache].format(adresse="konsole-b.test", **werte)
                    self.assertIn("konsole-b.test", text)
                    self.assertIn("PS5", text)


if __name__ == "__main__":
    unittest.main()
