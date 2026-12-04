# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), SIC-1 und F-7: Namen in einem .ffpkg.

In einem UFS2-Verzeichnis sind ``\\`` und ``:`` gewoehnliche Zeichen eines Namens. ``UFS2Tool extract`` setzt den Namen ungeprueft
mit dem Zielordner zusammen: ``..\\..\\x`` schrieb zwei Ebenen oberhalb des Zielordners, ein absoluter Name ersetzte ihn ganz,
``eboot:x`` legte einen NTFS-Datenstrom an (gemessen, Probe ``probe_ufs2_traversal.py``). Das Programm laeuft unter Windows
erhoeht. Darum liest es vor jedem Entpacken den Verzeichnisbaum mit dem eigenen Leser und bricht bei einem Namen ab, der sich
unter Windows nicht als einzelner Name speichern laesst.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import i18n                        # noqa: E402
from ps5_validator.utils import spielbaum as sb             # noqa: E402
from ps5_validator.utils import ufs2_dateisystem as ufs     # noqa: E402
from ps5_validator.utils import ufs2_schreiber as w         # noqa: E402
import PS5ImageConverter_Pro_FINAL_revised as APP          # noqa: E402

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
SPRACHEN = ("de", "en", "es", "it", "fr")
PROFIL = w.Ufs2Profil(32768, 4096, 4096, 8, 0)


def _liste(inhalte: "dict[str, bytes]") -> list:
    def oeffner(d: bytes):
        return lambda: iter([d])
    return [(rel, len(d), oeffner(d)) for rel, d in inhalte.items()]


class _Abbild(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_ufs2_namen_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def abbild(self, name_im_abbild: str, platzhalter: str = "AAAAAAAA") -> str:
        """Baut ein Abbild mit der Datei ``platzhalter`` und setzt ihren Namen danach Byte fuer Byte um (gleiche Laenge)."""
        self.assertEqual(len(platzhalter.encode()), len(name_im_abbild.encode()))
        plan = w.planen(_liste({"eboot.bin": b"\x7fELF" + bytes(100), platzhalter: b"x" * 10}), (), profil=PROFIL)
        ziel = os.path.join(self.tmp, "a_%d.ffpkg" % len(os.listdir(self.tmp)))
        plan.schreiben(ziel)
        daten = Path(ziel).read_bytes()
        self.assertEqual(1, daten.count(platzhalter.encode()), "der Name steht genau einmal im Verzeichnis")
        Path(ziel).write_bytes(daten.replace(platzhalter.encode(), name_im_abbild.encode()))
        return ziel


class NamenInDerVerzeichnisdateiTests(_Abbild):
    def test_ein_gewoehnlicher_name_wird_gelesen(self) -> None:
        ziel = self.abbild("BBBBBBBB")
        with sb.Ufs2Baum(ziel) as baum:
            self.assertEqual(["BBBBBBBB", "eboot.bin"], [d.rel for d in baum.dateien()])

    def test_ein_name_mit_schraegstrich_wird_abgelehnt(self) -> None:
        """F-7: ``sce_sys/x`` als EIN Name wurde zum Pfad ``sce_sys/x`` - eine Datei wanderte still in einen anderen Ordner."""
        ziel = self.abbild("sce_sys/")
        with sb.Ufs2Baum(ziel) as baum:
            with self.assertRaises(sb.BaumFehler):
                baum.dateien()

    def test_ein_name_mit_nul_wird_abgelehnt(self) -> None:
        ziel = self.abbild("eb\x00ot.bn")
        with sb.Ufs2Baum(ziel) as baum:
            with self.assertRaises(sb.BaumFehler):
                baum.dateien()

    def test_der_nachsichtige_leser_bleibt_unveraendert(self) -> None:
        """``ufs2_leser`` (ein Blick auf param.json) nimmt den Verzeichnisabschnitt wie bisher."""
        ziel = self.abbild("sce_sys/")
        with open(ziel, "rb") as fh:
            leser = ufs.Ufs2Leser(fh)
            namen = [n for n, _i, _t in leser.verzeichnis(leser.inode(ufs.WURZEL_INODE), nachsichtig=True)]
        self.assertIn("sce_sys/", namen)


class UnsichereNamenTests(unittest.TestCase):
    def test_unter_windows_sind_rueckstrich_doppelpunkt_und_punkte_am_ende_unsicher(self) -> None:
        for name in ("..\\..\\x", "C:\\x", "eboot:x", "a\\b", "nul?", "spiel.", "spiel ", "a\x01b", "..", ".", ""):
            self.assertTrue(ufs.name_unsicher(name, windows=True), repr(name))

    def test_gewoehnliche_namen_sind_ueberall_sicher(self) -> None:
        for name in ("eboot.bin", "param.json", "Ōkami.dat", "鬼滅.bin", "a b.txt", "x-y_z(1).bin", ".hidden"):
            self.assertFalse(ufs.name_unsicher(name, windows=True), repr(name))
            self.assertFalse(ufs.name_unsicher(name, windows=False), repr(name))

    def test_ausserhalb_von_windows_sind_rueckstrich_und_doppelpunkt_gewoehnliche_zeichen(self) -> None:
        self.assertFalse(ufs.name_unsicher("a\\b:c", windows=False))
        for name in ("", ".", "..", "a/b", "a\x00b", "a\x1fb"):
            self.assertTrue(ufs.name_unsicher(name, windows=False), repr(name))

    def test_geraetenamen_sind_unter_windows_unsicher_auch_mit_endung(self) -> None:
        """Pruefrunde 03.12.2026: ``CON``/``NUL``/``COM1`` (auch ``nul.txt``) sind unter Windows Geraete, keine Dateien."""
        for name in ("CON", "nul.txt", "Com1", "LPT9.log", "aux", "PRN.bin", "COM¹", "con .txt"):
            self.assertTrue(ufs.name_unsicher(name, windows=True), repr(name))
            self.assertFalse(ufs.name_unsicher(name, windows=False), repr(name))      # anderswo gewoehnliche Namen

    def test_aehnliche_namen_sind_keine_geraete(self) -> None:
        for name in ("console.txt", "CONFIG", "com10", "nulled.bin", "aux2", "lpt", "c.on"):
            self.assertFalse(ufs.name_unsicher(name, windows=True), repr(name))


class _Baumattrappe:
    def __init__(self, ordner, dateien) -> None:
        self.ordner = list(ordner)
        self.dateien = [type("E", (), {"rel": rel})() for rel in dateien]
        self.uebersprungen: list = []


class NamenskollisionenTests(unittest.TestCase):
    """Pruefrunde 03.12.2026: UFS2 unterscheidet Gross und Klein, Windows nicht - die zweite Datei ueberschriebe die erste."""

    def test_zwei_schreibweisen_derselben_datei_werden_gemeldet(self) -> None:
        baum = _Baumattrappe(["data"], ["data/A.bin", "data/a.bin", "data/b.bin", "eboot.bin"])
        self.assertEqual(["data/A.bin / data/a.bin"], ufs.namenskollisionen(baum, windows=True))

    def test_ordner_in_zwei_schreibweisen_werden_gemeldet(self) -> None:
        baum = _Baumattrappe(["sce_sys", "SCE_SYS"], ["sce_sys/param.json", "SCE_SYS/x.bin"])
        self.assertEqual(["sce_sys / SCE_SYS"], ufs.namenskollisionen(baum, windows=True))

    def test_ausserhalb_von_windows_ist_es_kein_befund(self) -> None:
        baum = _Baumattrappe([], ["A.bin", "a.bin"])
        self.assertEqual([], ufs.namenskollisionen(baum, windows=False))

    def test_verschiedene_namen_und_gleiche_namen_in_verschiedenen_ordnern_sind_kein_befund(self) -> None:
        baum = _Baumattrappe(["a", "b"], ["a/x.bin", "b/x.bin", "y.bin"])
        self.assertEqual([], ufs.namenskollisionen(baum, windows=True))


@unittest.skipUnless(os.name == "nt", "die Gleichsetzung der Namen ist die von NTFS (ntdll)")
class NamenskollisionenWieNtfsTests(unittest.TestCase):
    """Pruefrunde 03.12.2026, B8: ``str.casefold`` ist nicht die NTFS-Gleichsetzung (Messung an echten Dateien, Temp-Ordner).

    Auf NTFS liegen ``strasse``/``straße``, ``k``/Kelvin-Zeichen, ``s``/``ſ`` und ``σ``/``ς`` nebeneinander; ``casefold`` meldete dort
    eine Kollision und das Entpacken brach grundlos ab. ``a``/``A``, ``é``/``É`` und ``ÿ``/``Ÿ`` sind dagegen dieselbe Datei.
    """

    VERSCHIEDEN = [("strasse", "straße"), ("k", "K"), ("s", "ſ"), ("σ", "ς")]
    GLEICH = [("a", "A"), ("é", "É"), ("ÿ", "Ÿ"), ("sce_sys", "SCE_SYS")]

    @staticmethod
    def _befund(a: str, b: str) -> list:
        return ufs.namenskollisionen(_Baumattrappe([], [a + ".bin", b + ".bin"]), windows=True)

    def test_namen_die_ntfs_nebeneinander_ablegt_sind_keine_kollision(self) -> None:
        for a, b in self.VERSCHIEDEN:
            with self.subTest(paar=(a, b)):
                self.assertEqual([], self._befund(a, b))

    def test_namen_die_ntfs_gleichsetzt_sind_eine_kollision(self) -> None:
        for a, b in self.GLEICH:
            with self.subTest(paar=(a, b)):
                self.assertEqual(1, len(self._befund(a, b)))

    def test_das_urteil_deckt_sich_mit_echten_dateien(self) -> None:
        """Gegenprobe am Dateisystem: die zweite Datei laesst sich genau dann nicht anlegen, wenn das Programm eine Kollision meldet."""
        ordner = tempfile.mkdtemp(prefix="gp4_b8_")
        self.addCleanup(shutil.rmtree, ordner, True)
        for a, b in self.VERSCHIEDEN + self.GLEICH:
            with self.subTest(paar=(a, b)):
                erste, zweite = os.path.join(ordner, a + ".bin"), os.path.join(ordner, b + ".bin")
                open(erste, "wb").close()
                try:
                    open(zweite, "xb").close()
                    echt_gleich = False
                except FileExistsError:
                    echt_gleich = True
                finally:
                    for n in os.listdir(ordner):
                        os.remove(os.path.join(ordner, n))
                self.assertEqual(echt_gleich, bool(self._befund(a, b)))

    def test_ohne_ntdll_bleibt_casefold(self) -> None:
        """Wo ``ntdll`` fehlt, faellt der Schluessel auf ``casefold`` zurueck (und bricht nicht)."""
        with mock.patch.object(ufs, "_UPCASE", False):
            self.assertEqual("strasse".casefold(), ufs._namensschluessel("strasse"))
            self.assertEqual([], ufs.namenskollisionen(_Baumattrappe([], ["a.bin", "b.bin"]), windows=True))
            self.assertEqual(1, len(ufs.namenskollisionen(_Baumattrappe([], ["a.bin", "A.bin"]), windows=True)))


class UnsichereNamenImBaumTests(_Abbild):
    def _befunde(self, name: str, windows: bool) -> list[str]:
        ziel = self.abbild(name, "A" * len(name.encode()))          # der Platzhalter hat dieselbe Laenge wie der Name
        with open(ziel, "rb") as fh:
            baum = ufs.Ufs2Leser(fh).baum()
        return ufs.unsichere_namen(baum, windows=windows)

    def test_der_rueckstrichpfad_aus_der_probe_wird_gefunden(self) -> None:
        self.assertEqual(["..\\..\\x"], self._befunde("..\\..\\x", True))

    def test_der_absolute_name_aus_der_probe_wird_gefunden(self) -> None:
        self.assertEqual(["C:\\x.dll"], self._befunde("C:\\x.dll", True))

    def test_der_datenstrom_name_wird_gefunden(self) -> None:
        self.assertEqual(["eboot:x"], self._befunde("eboot:x", True))

    def test_ausserhalb_von_windows_ist_derselbe_name_kein_befund(self) -> None:
        self.assertEqual([], self._befunde("..\\..\\x", False))

    def test_ein_ordnername_zaehlt_ebenso(self) -> None:
        """Auch ein Ordner mit ``..\\x`` im Namen fuehrt UFS2Tool aus dem Ziel heraus."""
        plan = w.planen(_liste({"AAAAAAA/y.bin": b"x"}), (), profil=PROFIL)
        ziel = os.path.join(self.tmp, "ord.ffpkg")
        plan.schreiben(ziel)
        daten = Path(ziel).read_bytes()
        self.assertEqual(1, daten.count(b"AAAAAAA"), "der Ordnername steht genau einmal im Verzeichnis")
        Path(ziel).write_bytes(daten.replace(b"AAAAAAA", b"..\\..\\x"))      # beide sieben Byte lang
        with open(ziel, "rb") as fh:
            baum = ufs.Ufs2Leser(fh).baum()
        self.assertEqual(["..\\..\\x"], ufs.unsichere_namen(baum, windows=True))


class HauptmodulTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.quelle = HAUPTDATEI.read_text(encoding="utf-8")

    def _rumpf(self, name: str) -> str:
        anfang = self.quelle.index("    def %s(" % name)
        ende = self.quelle.index("\n    def ", anfang + 10)
        return self.quelle[anfang:ende]

    def test_das_entpacken_prueft_die_namen_zuerst(self) -> None:
        rumpf = self._rumpf("_extract_ffpkg_to_folder_via_ufs2tool")
        pos_pruefung = rumpf.index("self._ufs2_namen_pruefen(src)")
        self.assertLess(pos_pruefung, rumpf.index("if not IST_WINDOWS:"))
        self.assertLess(pos_pruefung, rumpf.index("mount_udf"))

    def test_die_pruefung_scheitert_geschlossen(self) -> None:
        rumpf = self._rumpf("_ufs2_namen_pruefen")
        self.assertIn("ufs2_extract.names_unreadable", rumpf)
        self.assertIn("ufs2_extract.names_unsafe", rumpf)
        self.assertIn("return False", rumpf)

    def test_texte_in_allen_sprachen(self) -> None:
        for schluessel, felder in (("ufs2_extract.names_unsafe", ("{count}", "{names}")),
                                    ("ufs2_extract.names_collide", ("{count}", "{names}")),
                                    ("ufs2_extract.names_unreadable", ("{detail}",))):
            for sprache in SPRACHEN:
                text = i18n.STRINGS[schluessel][sprache]
                for feld in felder:
                    self.assertIn(feld, text, (schluessel, sprache))


class FunktionstestMitAttrappeTests(_Abbild):
    """Die echte Methode gegen ein echtes Abbild; UFS2Tool wird nie gestartet."""

    def _gui(self):
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.protokoll = []
        gui._t = lambda schluessel, **w_: schluessel + repr(sorted(w_.items()))
        gui._append_to_log = gui.protokoll.append
        gui.is_running = True
        return gui

    def test_ein_sauberes_abbild_besteht(self) -> None:
        gui = self._gui()
        self.assertTrue(gui._ufs2_namen_pruefen(self.abbild("BBBBBBBB")), gui.protokoll)

    def test_ein_name_aus_dem_angriff_stoppt_unter_windows(self) -> None:
        gui = self._gui()
        abbild = self.abbild("..\\..\\x", "AAAAAAA")
        with mock.patch.object(ufs, "unter_windows", lambda: True):
            ok = gui._ufs2_namen_pruefen(abbild)
        self.assertFalse(ok)
        self.assertTrue(any("ufs2_extract.names_unsafe" in z for z in gui.protokoll), gui.protokoll)

    def test_zwei_schreibweisen_derselben_datei_stoppen_unter_windows(self) -> None:
        gui = self._gui()
        abbild = self.abbild("BBBBBBBB")
        baum = _Baumattrappe([], ["x/Spiel.pak", "x/spiel.pak"])
        with mock.patch.object(ufs, "unter_windows", lambda: True), mock.patch.object(ufs.Ufs2Leser, "baum", return_value=baum):
            ok = gui._ufs2_namen_pruefen(abbild)
        self.assertFalse(ok)
        self.assertTrue(any("ufs2_extract.names_collide" in z and "Spiel.pak" in z for z in gui.protokoll), gui.protokoll)
        with mock.patch.object(ufs, "unter_windows", lambda: False), mock.patch.object(ufs.Ufs2Leser, "baum", return_value=baum):
            self.assertTrue(gui._ufs2_namen_pruefen(abbild), "Gegenprobe: anderswo sind es zwei Dateien")

    def test_ein_nicht_lesbares_abbild_gilt_nicht_als_sicher(self) -> None:
        gui = self._gui()
        kaputt = os.path.join(self.tmp, "kaputt.ffpkg")
        Path(kaputt).write_bytes(b"\x00" * 4096)
        self.assertFalse(gui._ufs2_namen_pruefen(kaputt))
        self.assertTrue(any("ufs2_extract.names_unreadable" in z for z in gui.protokoll), gui.protokoll)


if __name__ == "__main__":
    unittest.main()
