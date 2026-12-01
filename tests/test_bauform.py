# -*- coding: utf-8 -*-
"""Die Bauform: was zwischen Huelle und Spieldateien liegt.

Angelegt am 03.09.2026.

Ein Container kann auf zwei Arten entstehen, und beide sind gueltig:

* **exFAT im Container** - ein einziger ``pack folder``-Aufruf. Die Engine
  wickelt den Ordner in ein exFAT-Abbild und komprimiert es im selben
  Durchgang. Die Anleitung der Engine nennt das die stabilste Form fuer
  Spielsicherungen. Seit dem 03.09.2026 die Vorgabe.
* **PFS im Container** - erst ein rohes inneres PFS
  (``pack folder --raw --no-compress``), dann der aeussere Container darum
  (``pack file``). So hat dieses Programm bis dahin immer gebaut.

An 200 MB gemessen: 1,3 s gegen 6,3 s bei gleicher Ergebnisgroesse. Der
Unterschied ist das doppelte Schreiben - der zweistufige Weg legt das
innere PFS erst auf die Platte.

**Wie hier geprueft wird.** Nicht am Wortlaut des Quelltextes: Eine
Attrappe faengt die Argumente ab, mit denen das Programm die Engine
aufruft. Faellt eine dieser Pruefungen, hat sich die Sache geaendert, nicht
die Schreibweise.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile
import importlib.util
import ast
import unittest
from pathlib import Path

PROJEKT = pathlib.Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.utils.i18n import BAUFORM_KEYS, STRINGS


def _gui(bauform: str) -> APP.PS5ConverterGUI:
    """Eine Programminstanz, deren Engine-Aufrufe mitgeschrieben werden.

    Die Attrappe legt die Zieldatei jedes Aufrufs an. Ohne das bricht der
    zweistufige Weg nach dem ersten Aufruf ab, weil er auf das innere PFS
    wartet - und die Messung zaehlte einen Aufruf statt zwei.
    """
    gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
    gui.bauform = bauform
    gui.is_running = True
    gui.task_total_source_bytes = 1000
    gui._current_language = "de"
    gui._append_to_log = lambda *_a, **_k: None
    gui._save_runtime_checkpoint = lambda **_k: None
    gui._ensure_param_json = lambda _s: True
    gui._mkpfs_pruef_argumente = lambda: []
    # True = nichts abgebrochen (seit Runde 19 der Rueckgabewert, H6-4).
    gui._wait_for_pending_mkpfs_background = lambda _p, **_k: True
    gui._cleanup_stale_mkpfs_output = lambda _p: True
    gui._decide_pack_output_staging = lambda p, **_k: p
    gui._finalize_staged_pack_output = lambda p, _f: p
    gui._seed_preview_cache_from_source = lambda *_a: None
    gui._get_path_size = lambda _p: 1000
    gui._resolve_pack_profile = lambda *_a: {
        "profile": "Test", "size_gb": 1, "level": 9,
        "cpu": 4, "cores": 8, "block_size": 65536}
    gui._mkdtemp = lambda **_k: tempfile.mkdtemp()
    gui.aufrufe: list[list[str]] = []

    def ausfuehren(argumente, **_kwargs):
        gui.aufrufe.append(list(argumente))
        pathlib.Path(argumente[-1]).write_bytes(b"x")
        return True

    gui._execute_mkpfs = ausfuehren
    return gui


def _dump(ordner: pathlib.Path) -> pathlib.Path:
    """Legt das Mindeste an, das der Packweg vor sich sehen will."""
    quelle = ordner / "dump"
    (quelle / "sce_sys").mkdir(parents=True)
    (quelle / "eboot.bin").write_bytes(b"\x7fELF")
    return quelle


class Aufgabe1Tests(unittest.TestCase):
    """``_mode_pack_folder_mkpfs`` - der Weg von Aufgabe 1 und 6."""

    def _packen(self, bauform: str) -> APP.PS5ConverterGUI:
        with tempfile.TemporaryDirectory() as t:
            ordner = pathlib.Path(t)
            gui = _gui(bauform)
            ergebnis = gui._mode_pack_folder_mkpfs(
                str(_dump(ordner)), t, str(ordner / "ziel.ffpfsc"),
                10.0, 50.0, 90.0, lambda _p: None, lambda _s: None)
            self.assertTrue(ergebnis, "Der Packweg hat aufgegeben.")
            return gui

    def test_exfat_braucht_einen_einzigen_aufruf(self) -> None:
        gui = self._packen(APP.BAUFORM_EXFAT)
        self.assertEqual(1, len(gui.aufrufe),
                         "Erwartet ist ein Durchgang ohne Zwischendatei.")
        self.assertEqual(["pack", "folder"], gui.aufrufe[0][:2])

    def test_exfat_packt_nicht_roh(self) -> None:
        """Ohne ``--raw`` wickelt die Engine das exFAT selbst - genau darum geht es."""
        gui = self._packen(APP.BAUFORM_EXFAT)
        self.assertNotIn("--raw", gui.aufrufe[0])
        self.assertIn("--compress", gui.aufrufe[0])

    def test_exfat_meldet_einen_schritt(self) -> None:
        """Die Anzeige darf keine zweite Phase erwarten, die es nicht gibt."""
        gui = self._packen(APP.BAUFORM_EXFAT)
        self.assertEqual(1, gui.task_num_steps)

    def test_pfs_braucht_zwei_aufrufe(self) -> None:
        gui = self._packen(APP.BAUFORM_PFS)
        self.assertEqual(2, len(gui.aufrufe))
        self.assertEqual(["pack", "folder"], gui.aufrufe[0][:2])
        self.assertEqual(["pack", "file"], gui.aufrufe[1][:2])

    def test_pfs_packt_das_innere_roh_und_unkomprimiert(self) -> None:
        """Ohne --raw entstuende eine Ebene mehr, mit Kompression doppelt gepackt."""
        gui = self._packen(APP.BAUFORM_PFS)
        self.assertIn("--raw", gui.aufrufe[0])
        self.assertIn("--no-compress", gui.aufrufe[0])

    def test_pfs_komprimiert_erst_aussen(self) -> None:
        gui = self._packen(APP.BAUFORM_PFS)
        self.assertIn("--compress", gui.aufrufe[1])

    def test_pfs_meldet_zwei_schritte(self) -> None:
        gui = self._packen(APP.BAUFORM_PFS)
        self.assertEqual(2, gui.task_num_steps)

    def test_beide_wege_nennen_dieselbe_kompressionsstufe(self) -> None:
        """Die Bauform darf an der Stufe nichts aendern."""
        exfat = self._packen(APP.BAUFORM_EXFAT).aufrufe[0]
        pfs = self._packen(APP.BAUFORM_PFS).aufrufe[1]
        for argumente in (exfat, pfs):
            with self.subTest(aufruf=argumente[:2]):
                self.assertIn("--compression-level", argumente)
                self.assertEqual("9", argumente[argumente.index("--compression-level") + 1])


class QuellformTests(unittest.TestCase):
    """``_bauform_der_quelle`` - Aufgabe 7 packt zurueck, wie es hereinkam.

    Bis zum 03.09.2026 entstand dort immer PFS-in-PFS. Wer ein
    exFAT-in-PFS bearbeitete, bekam stillschweigend die andere Form.
    """

    def _gui_mit_befund(self, befund: dict) -> APP.PS5ConverterGUI:
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.bauform = APP.BAUFORM_EXFAT
        modul = sys.modules["ps5_validator.modules.ffpfs_validator"]
        self._echt = modul.ermittle_bauform
        modul.ermittle_bauform = lambda _p: befund
        self.addCleanup(setattr, modul, "ermittle_bauform", self._echt)
        return gui

    @classmethod
    def setUpClass(cls) -> None:
        import ps5_validator.modules.ffpfs_validator  # noqa: F401

    def test_eine_exfat_quelle_kommt_als_exfat_zurueck(self) -> None:
        gui = self._gui_mit_befund({"bauform": "exfat"})
        self.assertEqual(APP.BAUFORM_EXFAT, gui._bauform_der_quelle("egal.ffpfsc"))

    def test_eine_pfs_quelle_kommt_als_pfs_zurueck(self) -> None:
        gui = self._gui_mit_befund({"bauform": "pfs"})
        self.assertEqual(APP.BAUFORM_PFS, gui._bauform_der_quelle("egal.ffpfsc"))

    def test_eine_fremde_bauform_faellt_auf_die_einstellung(self) -> None:
        """"flach", "ufs2" und "dreifach" sind keine der beiden Formen."""
        for fremd in ("flach", "ufs2", "dreifach", ""):
            with self.subTest(bauform=fremd):
                gui = self._gui_mit_befund({"bauform": fremd})
                self.assertEqual(gui.bauform, gui._bauform_der_quelle("egal.ffpfsc"))

    def test_ein_fehler_beim_ermitteln_faellt_auf_die_einstellung(self) -> None:
        """Die Datei kann weg sein - dann raten wir nicht."""
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.bauform = APP.BAUFORM_PFS
        modul = sys.modules["ps5_validator.modules.ffpfs_validator"]
        echt = modul.ermittle_bauform

        def wirft(_pfad):
            raise OSError("Datei ist weg")

        modul.ermittle_bauform = wirft
        self.addCleanup(setattr, modul, "ermittle_bauform", echt)
        self.assertEqual(APP.BAUFORM_PFS, gui._bauform_der_quelle("weg.ffpfsc"))


class VorgabeTests(unittest.TestCase):
    """Was gilt, solange niemand etwas eingestellt hat."""

    def test_die_vorgabe_ist_exfat(self) -> None:
        self.assertEqual(APP.BAUFORM_EXFAT, APP.BAUFORM_VORGABE)

    def test_es_gibt_genau_zwei_formen(self) -> None:
        self.assertEqual([APP.BAUFORM_EXFAT, APP.BAUFORM_PFS],
                         [wert for _schluessel, wert in BAUFORM_KEYS])

    def test_beide_formen_haben_beschriftung_und_hinweis(self) -> None:
        """Der Hinweis steht neben der Auswahl - er soll die Wahl erklaeren."""
        for schluessel, wert in BAUFORM_KEYS:
            with self.subTest(bauform=wert):
                for name in (schluessel, f"bauform.{wert}.hint"):
                    eintrag = STRINGS.get(name)
                    self.assertIsNotNone(eintrag, f"{name} fehlt in der Textquelle.")
                    self.assertTrue(eintrag.get("de") and eintrag.get("en"))

    def test_die_beschriftung_der_gruppe_und_ihr_tooltip_gibt_es(self) -> None:
        for name in ("bauform.label", "bauform.tooltip"):
            with self.subTest(schluessel=name):
                eintrag = STRINGS.get(name)
                self.assertIsNotNone(eintrag)
                self.assertTrue(eintrag.get("de") and eintrag.get("en"))


class BeideOberflaechenTests(unittest.TestCase):
    """Die Wahl muss in beiden Fassungen ankommen."""

    def test_der_bedienzustand_fuehrt_sie(self) -> None:
        from ps5_validator.ui.bedienzustand import Bedienzustand

        self.assertTrue(hasattr(Bedienzustand(), "bauform_var"))

    @unittest.skipUnless(
        importlib.util.find_spec("ps5_validator.ui.wpf") is not None,
        "Diese Auslieferung bringt nur die Tk-Oberflaeche mit.")
    def test_das_wpf_fenster_nimmt_sie_entgegen(self) -> None:
        """Sonst zeigte die WPF-Fassung die Wahl nicht an."""
        import inspect

        from ps5_validator.ui.wpf.hauptfenster import Programmfenster
        from ps5_validator.ui.wpf.pfadkarte import Pfadkarte

        for klasse in (Programmfenster, Pfadkarte):
            with self.subTest(klasse=klasse.__name__):
                self.assertIn("bauformen",
                              inspect.signature(klasse.__init__).parameters)

    def test_die_tk_fassung_kennt_den_handler(self) -> None:
        for name in ("_on_bauform_changed", "_bauform_hinweis_setzen"):
            with self.subTest(name=name):
                self.assertTrue(callable(getattr(APP.PS5ConverterGUI, name, None)))

class RohModusTests(unittest.TestCase):
    """``--raw`` darf nie ohne ``--no-compress`` aufgerufen werden.

    Hinweis des Engine-Entwicklers (04.09.2026)::

        "pack folder --raw packs the folder directly into a PFS image
         without the exFAT wrapper. When file compression is enabled, the
         image is created and verification passes, but the console reads
         the files incorrectly due to technical limitations."

    Das Tueckische daran ist nicht der Fehler, sondern dass **die Pruefung
    durchlaeuft**: Weder die Engine noch der Validator melden etwas, und
    auffallen wuerde es erst auf der Konsole.

    Dieses Programm umgeht die Bedingung, indem es das innere PFS immer
    unkomprimiert baut und erst den aeusseren Container komprimiert. Genau
    das sichert diese Pruefung ab - und zwar an **jeder** Fundstelle im
    Quelltext, nicht nur an dem einen Weg, den Aufgabe1Tests abfaehrt. Beim
    Schreiben gab es zwei ``--raw``-Aufrufe; der zweite (der verschachtelte
    Weg) war von keiner Pruefung gedeckt.
    """

    QUELLE = Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py"

    @classmethod
    def setUpClass(cls) -> None:
        cls.baum = ast.parse(cls.QUELLE.read_text(encoding="utf-8", errors="replace"))

    def _argumentlisten_mit_raw(self, baum=None):
        """Jede Listen-Literal, in der '--raw' steht, samt ihrer Zeile."""
        raus = []
        for knoten in ast.walk(self.baum if baum is None else baum):
            if not isinstance(knoten, (ast.List, ast.Tuple)):
                continue
            werte = [k.value for k in knoten.elts
                     if isinstance(k, ast.Constant) and isinstance(k.value, str)]
            if "--raw" in werte:
                raus.append((knoten.lineno, werte))
        return raus

    def test_es_gibt_ueberhaupt_raw_aufrufe(self) -> None:
        """Ohne das saehe die Pruefung unten leer aus und meldete Erfolg."""
        listen = self._argumentlisten_mit_raw()
        self.assertGreaterEqual(
            len(listen), 2,
            "Nur %d Argumentliste(n) mit --raw gefunden - die Auswertung "
            "greift nicht mehr." % len(listen))

    @staticmethod
    def _ohne_no_compress(listen):
        """Die Regel selbst - dieselbe fuer das Programm und die Gegenprobe."""
        return [zeile for zeile, werte in listen if "--no-compress" not in werte]

    def test_jeder_raw_aufruf_schaltet_die_kompression_ab(self) -> None:
        ohne = self._ohne_no_compress(self._argumentlisten_mit_raw())
        self.assertEqual(
            [], ohne,
            "In Zeile(n) %s steht --raw ohne --no-compress. Damit liest die "
            "Konsole die Dateien falsch, obwohl die Pruefung durchlaeuft." % ohne)

    def test_die_pruefung_wuerde_einen_verstoss_melden(self) -> None:
        """Gegenprobe an einer erfundenen Liste - durch dieselbe Auswertung.

        Bis zum 17.09.2026 las die Gegenprobe die Werte selbst aus und
        pruefte nur ihr eigenes Literal; ``_argumentlisten_mit_raw`` und die
        Regel liefen nie ueber sie (Befund T9).
        """
        erfunden = ast.parse('x = ["pack", "folder", "--raw", "--version"]\n'
                             'y = ["pack", "folder", "--raw", "--no-compress"]\n')
        listen = self._argumentlisten_mit_raw(erfunden)
        self.assertEqual(len(listen), 2)
        self.assertEqual(self._ohne_no_compress(listen), [1],
                         "Die Regel meldet den Verstoss in Zeile 1 nicht.")


class PlatzInneresPfsTests(unittest.TestCase):
    """Gesamtpruefung 28.11.2026 (E3): Die Bauform PFS legt das innere PFS unkomprimiert im Arbeitsordner an - die Platzpruefung
    rechnete dafuer nur 0,15x der Quelle. Ein 50-GB-Dump mit 30 GB frei auf C: durfte starten und lief spaet voll."""

    GIB = 1024 ** 3

    def _gui(self, bauform: str):
        g = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        g.bauform = bauform
        g._quellgroesse_ermitteln = lambda src: 50 * self.GIB
        g._estimate_unpack_space_requirement = lambda src: None
        g._integration_gewuenscht = lambda: False
        g._umhuellt_neu_packen = False
        g._strom_nach_container_gewaehlt = lambda **_k: False
        g._lz4_strom_im_voraus_ausgeschlossen = lambda src, ordner: False
        g._dlc_nachbarn_bytes = lambda src: 0
        return g

    def test_bauform_pfs_rechnet_das_innere_pfs_zum_arbeitsordner(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            exfat_temp, _z, _d = self._gui(APP.BAUFORM_EXFAT)._platzbedarf_je_quelle(ordner, "ffpfsc")
            pfs_temp, _z, _d = self._gui(APP.BAUFORM_PFS)._platzbedarf_je_quelle(ordner, "ffpfsc")
        self.assertGreaterEqual(pfs_temp - exfat_temp, 50 * self.GIB, "das innere PFS fehlt in der Rechnung")
        self.assertLess(exfat_temp, 10 * self.GIB, "die Bauform exFAT braucht kein inneres PFS")

    def test_die_genauere_schaetzung_zaehlt_das_innere_pfs_einmal(self) -> None:
        """Gesamtpruefung 01.12.2026 (R4): ``_estimate_unpack_space_requirement`` liefert den Spitzenbedarf beim Entpacken
        (2x die logische Innengroesse). Das innere PFS ist nur so gross wie das entpackte Spiel - die Rechnung verdoppelte es."""
        with tempfile.TemporaryDirectory() as ordner:
            abbild = pathlib.Path(ordner) / "Spiel.ffpfsc"
            abbild.write_bytes(b"x")
            temps = {}
            for bauform in (APP.BAUFORM_EXFAT, APP.BAUFORM_PFS):
                g = self._gui(bauform)
                g._estimate_unpack_space_requirement = lambda src: 2 * 40 * self.GIB   # logisch 40 GiB
                temps[bauform] = g._platzbedarf_je_quelle(str(abbild), "ffpfsc")[0]
        inneres = temps[APP.BAUFORM_PFS] - temps[APP.BAUFORM_EXFAT]
        self.assertEqual(int(40 * self.GIB * APP.PS5ConverterGUI._PLATZFAKTOR_INNERES_PFS), inneres)

    def test_ein_eingehuelltes_abbild_hat_kein_inneres_pfs(self) -> None:
        """Runde 2: .exfat -> .ffpfsc ohne Einbau huellt nur ein (``pack file``) - kein inneres PFS, auch mit Bauform PFS."""
        with tempfile.TemporaryDirectory() as ordner:
            abbild = pathlib.Path(ordner) / "Spiel.exfat"
            abbild.write_bytes(b"x")
            temp, _z, _d = self._gui(APP.BAUFORM_PFS)._platzbedarf_je_quelle(str(abbild), "ffpfsc")
        self.assertLess(temp, 10 * self.GIB)

    def test_ein_ps5_paket_in_bauform_pfs_zaehlt_das_innere_pfs(self) -> None:
        """Runde 2: Beim PS5-Paket blieb das innere PFS im Arbeitsordner ungezaehlt (temp 0)."""
        import types
        from ps5_validator.utils import pkg_quelle
        g = self._gui(APP.BAUFORM_PFS)
        g._pkg_quelle_lesen = lambda p: types.SimpleNamespace(brauchbar=True, grund="", plattform=pkg_quelle.PS5)
        g._integration_gewaehlt = lambda: False
        temp, _ziel, dump = g._platzbedarf_paket("x.pkg", 20 * self.GIB, "ffpfsc")
        self.assertGreater(dump, 0)
        self.assertGreaterEqual(temp, dump, "das innere PFS (so gross wie das entpackte Spiel) fehlt im Arbeitsordner")
        g.bauform = APP.BAUFORM_EXFAT
        self.assertEqual(0, g._platzbedarf_paket("x.pkg", 20 * self.GIB, "ffpfsc")[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
