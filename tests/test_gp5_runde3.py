# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026 (gp5), Runde 3 - Befunde nach den Behebungen der Runden 1 und 2.

* R3U-1 ``exfat_werkzeuge.namenskollisionen`` legte den Elternordner statt ``MkPFS-*`` auf ``sys.path``: In einem frischen
  Prozess (Start aus dem Quelltext) liess sich der exFAT-Leser nicht laden, die Pruefung lieferte still ``[]``, und
  ``mkpfs unpack --overwrite`` ueberschrieb eine Datei mit der anderen.
* R3U-2 ``abbild_strom.schatten_fuellen`` nannte bei einem Lesefehler der Quelle die Zieldatei im Ueberlagerungsordner.
* R3U-3 Ein Spielordner in der Laufwerkswurzel (``E:\\``) ergab einen leeren Namen in den Zeilen von ``ordner_groesse``; die
  Muster des PKG-Fensters griffen nicht, die Zeilen blieben deutsch.
* R3S-1 Die eigenen Saetze von ``exfat_werkzeuge`` (VBR-Reparatur, exFAT aufbauen, Zeitgrenze, kein Abbild) kamen im
  PKG-Fenster in jeder Sprache deutsch an.
* R3S-2 Die Kollisionsmeldung beim exFAT-Entpacken im PKG-Fenster wurde vorne abgeschnitten (``[-400:]``) und trug
  ``[ERROR]`` doppelt und ein ``\\n`` am Ende.
* R3S-3 Die Saetze von ``ps5_pkg_werkzeug`` (param.json, Antwort und Start des Werkzeugs) kamen deutsch an.
* R3H-1 ".exFAT neu bauen" empfahl nach einer Namenskollision den Umweg ueber Aufgabe 3, die dasselbe Abbild ablehnt.
* R3H-2 Asset-Pack-Fenster: "Originale nicht entfernt: ampr_pack.abgebrochen" - die rohe Kennung stand im Text.
* R3T-2 Mit Hintergrundbild ersetzte die Bindung des Bildes an ``content_area`` die Bindungen davor (``add="+"`` fehlte).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("gp5_runde3")

import PS5ImageConverter_Pro_FINAL_revised as APP               # noqa: E402
from ps5_validator.utils import abbild_strom                     # noqa: E402
from ps5_validator.utils import exfat_werkzeuge as ew            # noqa: E402
from ps5_validator.utils import i18n                             # noqa: E402
from ps5_validator.utils import konsole_ftp as ftp               # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz           # noqa: E402
from ps5_validator.utils import spielbaum as sb                  # noqa: E402
from ps5_validator.utils import ufs2_dateisystem                 # noqa: E402

FREMD = ("en", "es", "it", "fr")
SPRACHEN = ("de",) + FREMD
#: Woerter der deutschen Saetze dieser Module - keines darf in einer fremden Sprache stehen.
DEUTSCH = re.compile(r"(?i)\b(nicht|Datei|Ordner|Ziel|Werkzeug|Werkzeugs|Antwort|kein|keine|weder|noch|gueltig|primaer\w*|"
                     r"Zeitueberschreitung|Zeitüberschreitung|Abbild|erwartete|Form|lesbar|laesst|starten|Dateien|"
                     r"Eintraege|Reparatur|moeglich|vorhanden|geschrieben|Namen|kollidieren|entpackt|Groesse|"
                     r"symbolische|unvollstaendig)\b")


def _t(sprache: str):
    return lambda schluessel, **werte: i18n.translate(sprache, schluessel, **werte)


def _code_namen(funktion) -> set[str]:
    """Alle Namen (Attribute, Globale), die eine Funktion samt ihrer inneren Funktionen benutzt - aus dem Code-Objekt,
    also auch aus einer im Speicher zurueckgebauten Fassung (Gegenprobe)."""
    namen: set[str] = set()
    stapel = [getattr(funktion, "__code__", funktion)]
    while stapel:
        code = stapel.pop()
        namen.update(code.co_names)
        stapel.extend(k for k in code.co_consts if isinstance(k, types.CodeType))
    return namen


def _pkg_fenster():
    from ps5_validator.ui import ps5_pkg_fenster  # noqa: PLC0415
    return ps5_pkg_fenster.Ps5PkgFenster


# ---------------------------------------------------------------------------------------------------------------------- R3U-1
class ExfatKollisionFrischerProzessTests(unittest.TestCase):
    """R3U-1: die Pruefung greift auch, wenn MkPFS noch nicht auf ``sys.path`` liegt (frischer Prozess)."""

    SKRIPT = r"""
import importlib.util, json, os, sys
sys.path[:] = [p for p in sys.path if "MkPFS" not in p]
sys.path.insert(0, sys.argv[1])
vorher = importlib.util.find_spec("mkpfs") is not None
from ps5_validator.utils import exfat_werkzeuge as ew, ufs2_dateisystem
ufs2_dateisystem.unter_windows = lambda: True
namen = ew.namenskollisionen(ew.mkpfs_eltern_suchen([sys.argv[1]]), sys.argv[2])
ok, text = ew.exfat_entpacken([sys.argv[1]], sys.argv[2], sys.argv[3])
print(json.dumps({"vorher": vorher, "namen": namen, "ok": ok, "ziel": os.path.exists(sys.argv[3]),
                  "pfad_sauber": not any("MkPFS" in p for p in sys.path)}))
"""

    def test_ohne_mkpfs_auf_dem_pfad(self) -> None:
        """Wie ein frischer Prozess, aber im selben (fuer die Gegenprobe im Speicher): MkPFS weder auf ``sys.path`` noch geladen."""
        import test_gp5_leser as leser  # noqa: PLC0415
        alt_pfad = list(sys.path)
        alt_module = {n: m for n, m in sys.modules.items() if n == "mkpfs" or n.startswith("mkpfs.")}
        with tempfile.TemporaryDirectory() as basis:
            bild = leser.exfat_mit_doppelnamen(basis, "AAAAA")
            try:
                sys.path[:] = [p for p in sys.path if "MkPFS" not in p]
                for n in alt_module:
                    del sys.modules[n]
                with mock.patch.object(ufs2_dateisystem, "unter_windows", return_value=True):
                    namen = ew.namenskollisionen(ew.mkpfs_eltern_suchen([str(PROJEKT)]), bild)
                sauber = not any("MkPFS" in p for p in sys.path)
            finally:
                sys.path[:] = alt_pfad
                for n in [n for n in sys.modules if n == "mkpfs" or n.startswith("mkpfs.")]:
                    del sys.modules[n]
                sys.modules.update(alt_module)
        self.assertTrue(namen)
        self.assertTrue(sauber, "der MkPFS-Ordner bleibt nicht auf sys.path")

    def test_frischer_prozess_entpackt_nicht(self) -> None:
        import json  # noqa: PLC0415
        import test_gp5_leser as leser  # noqa: PLC0415 - baut das Abbild mit doppelten Namen
        with tempfile.TemporaryDirectory() as basis:
            bild = leser.exfat_mit_doppelnamen(basis, "AAAAA")
            raus = os.path.join(basis, "raus")
            skript = os.path.join(basis, "frisch.py")
            Path(skript).write_text(self.SKRIPT, encoding="utf-8")
            umgebung = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            lauf = subprocess.run([sys.executable, "-I", skript, str(PROJEKT), bild, raus], capture_output=True,
                                  text=True, timeout=120, cwd=basis, env=umgebung,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(0, lauf.returncode, lauf.stderr[-2000:])
            ergebnis = json.loads(lauf.stdout.strip().splitlines()[-1])
        self.assertFalse(ergebnis["vorher"], "Gegenprobe: MkPFS war vorher nicht importierbar")
        self.assertTrue(ergebnis["namen"], "die Kollision aaaaa/AAAAA wird erkannt")
        self.assertFalse(ergebnis["ok"])
        self.assertFalse(ergebnis["ziel"], "nichts entpackt")
        self.assertTrue(ergebnis["pfad_sauber"], "der MkPFS-Ordner bleibt nicht auf sys.path")


# ---------------------------------------------------------------------------------------------------------------------- R3U-2
class SchattenLesefehlerTests(unittest.TestCase):
    """R3U-2: Ein Lesefehler der Quelle nennt die Datei der Quelle, nicht die Zieldatei im Ueberlagerungsordner."""

    def test_lesefehler_nennt_nicht_das_ziel(self) -> None:
        def kaputt(_s: int):
            yield from ()                          # macht daraus einen Erzeuger
            raise OSError(5, "Input/output error")

        with tempfile.TemporaryDirectory() as basis:
            ziel = os.path.join(basis, "schatten")
            baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 3, kaputt)])
            with self.assertRaises(OSError) as ctx:
                abbild_strom.schatten_fuellen(baum, ziel)
        self.assertNotEqual(os.path.join(ziel, "eboot.bin"), os.path.normpath(ctx.exception.filename or ""))
        self.assertEqual("eboot.bin", ctx.exception.filename)

    def test_schreibfehler_nennt_weiter_das_ziel(self) -> None:
        def stuecke(_s: int):
            yield b"abc"

        with tempfile.TemporaryDirectory() as basis:
            ziel = os.path.join(basis, "schatten")
            baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 3, stuecke)])
            with mock.patch.object(abbild_strom, "open", _VolleDatei, create=True), \
                    self.assertRaises(OSError) as ctx:
                abbild_strom.schatten_fuellen(baum, ziel)
        self.assertEqual(os.path.join(ziel, "eboot.bin"), os.path.normpath(ctx.exception.filename))


class _VolleDatei:
    """Eine Zieldatei, deren ``write`` wie bei voller Platte ohne Dateinamen scheitert."""

    def __init__(self, pfad, modus="r", *a, **k):
        self._fh = open(pfad, modus, *a, **k)        # das eingebaute open (die Attrappe sitzt nur im Modul abbild_strom)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._fh.close()

    def write(self, _daten):
        raise OSError(28, "No space left on device")


# ---------------------------------------------------------------------------------------------------------------------- R3U-3
@unittest.skipUnless(os.name == "nt", "Laufwerksbuchstaben gibt es nur unter Windows")
class LaufwerkswurzelTests(unittest.TestCase):
    """R3U-3: Auch ein Spiel in der Laufwerkswurzel bekommt einen Namen in den Zeilen von ``ordner_groesse``."""

    def test_anzeigename(self) -> None:
        self.assertEqual("E:\\", wz._anzeigename("E:\\"))
        self.assertEqual("PPSA01234", wz._anzeigename("E:\\PPSA01234"))
        self.assertEqual("PPSA01234", wz._anzeigename("E:\\PPSA01234\\"))

    def test_zeilen_werden_uebersetzt(self) -> None:
        fenster = _pkg_fenster()
        zeilen: list[str] = []
        faelle = (dict(fehler=0, verknuepfungen=0), dict(fehler=1, verknuepfungen=0), dict(fehler=0, verknuepfungen=1))
        for fall in faelle:
            ergebnis = SimpleNamespace(abgebrochen=False, beispiele=["link"], summe=5 << 30, dateien=3, **fall)
            with mock.patch.object(wz.file_io, "groesse_summieren", return_value=ergebnis):
                try:
                    wz.ordner_groesse("E:\\", zeilen.append)
                except OSError:
                    pass                                    # GroesseUnvollstaendig nach der Warnung
        self.assertEqual(4, len(zeilen), zeilen)            # [info], [WARNUNG] unlesbar, [WARNUNG] Verknuepfung + [info]
        for zeile in zeilen:
            self.assertNotRegex(zeile, r"^\[(info|WARNUNG)\] : ")
            for sprache in FREMD:
                with self.subTest(zeile=zeile[:30], sprache=sprache):
                    attrappe = SimpleNamespace(t=_t(sprache), _LESBAR=fenster._LESBAR)
                    text = fenster._lesbar(attrappe, zeile)
                    self.assertNotRegex(text, DEUTSCH)
                    self.assertIn("E:\\", text)


# ---------------------------------------------------------------------------------------------------------------------- R3S-1
class ExfatSaetzeTests(unittest.TestCase):
    """R3S-1: Die eigenen Saetze von ``exfat_werkzeuge`` kommen in der Sprache des Fensters an."""

    def test_jede_kennung_hat_ihren_text(self) -> None:
        platzhalter = re.compile(r"\{(\w+)\}")
        self.assertGreaterEqual(len(ew.SAETZE), 10)
        for art, deutsch in ew.SAETZE.items():
            schluessel = "exfat.fehler." + art
            with self.subTest(art=art):
                self.assertIn(schluessel, i18n.STRINGS)
                for sprache in SPRACHEN:
                    self.assertEqual(set(platzhalter.findall(deutsch)),
                                     set(platzhalter.findall(i18n.STRINGS[schluessel][sprache])), sprache)
                for sprache in FREMD:
                    self.assertNotRegex(platzhalter.sub("", i18n.STRINGS[schluessel][sprache]), DEUTSCH)

    def test_reparatur(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            faelle = {"100 B": b"\x00" * 100, "7000 B": b"\x00" * 7000, "24 Sektoren": b"\x00" * (24 * 512)}
            for name, inhalt in faelle.items():
                pfad = os.path.join(basis, name.replace(" ", "_") + ".exfat")
                Path(pfad).write_bytes(inhalt)
                ok, deutsch = ew.exfat_boot_sektor_reparieren(pfad)
                self.assertFalse(ok)
                self.assertRegex(deutsch, DEUTSCH, "ohne t bleibt der deutsche Satz (Protokoll, aeltere Aufrufer)")
                for sprache in FREMD:
                    with self.subTest(fall=name, sprache=sprache):
                        ok, marker = ew.exfat_boot_sektor_reparieren(pfad, t=_t(sprache))
                        self.assertFalse(ok)
                        text = _t(sprache)("ps5pkg.exfat_repair_err", fehler=marker)
                        self.assertNotRegex(text, DEUTSCH)

    def test_aufbauen(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            fehlt = os.path.join(basis, "gibtsnicht")
            ordner = os.path.join(basis, "spiel")
            os.makedirs(ordner)
            ziel_ordner = os.path.join(basis, "zielordner")
            os.makedirs(ziel_ordner)
            for sprache in FREMD:
                with self.subTest(sprache=sprache):
                    for quelle, ziel in ((fehlt, os.path.join(basis, "a.exfat")), (ordner, ziel_ordner)):
                        ok, text = ew.exfat_aufbauen([str(PROJEKT)], quelle, ziel, t=_t(sprache))
                        self.assertFalse(ok)
                        self.assertNotRegex(text.replace(basis, ""), DEUTSCH)

    def test_zeitgrenze_und_abbruch(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            Path(basis, "MkPFS-9.9.9", "mkpfs").mkdir(parents=True)
            Path(basis, "MkPFS-9.9.9", "mkpfs", "__init__.py").write_text("", encoding="utf-8")
            Path(basis, "MkPFS-9.9.9", "mkpfs", "__main__.py").write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
            for sprache in ("en", "fr"):
                with self.subTest(sprache=sprache):
                    ok, text = ew._mkpfs_ausfuehren(basis, ["x"], 1, t=_t(sprache))
                    self.assertFalse(ok)
                    self.assertNotRegex(text, DEUTSCH)
                    self.assertIn("1", text)
                    ok, text = ew._mkpfs_ausfuehren(basis, ["x"], 60, abbruch=lambda: True, t=_t(sprache))
                    self.assertFalse(ok)
                    self.assertEqual(_t(sprache)("exfat.fehler.abgebrochen"), text)


# ---------------------------------------------------------------------------------------------------------------------- R3S-2
class ExfatStatuszeileTests(unittest.TestCase):
    """R3S-2: Die Kollisionsmeldung beginnt mit der Kernaussage, ohne ``[ERROR]`` und ohne Zeilenumbruch am Ende."""

    def test_lange_kollisionen(self) -> None:
        fenster = _pkg_fenster()
        lang = ["Image0/Content/Paks/pakchunk%d-WindowsNoEditor.pak / Image0/Content/PAKS/pakchunk%d-WindowsNoEditor.pak"
                % (i, i) for i in range(6)]
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                t = _t(sprache)
                with mock.patch.object(ew, "namenskollisionen", return_value=lang):
                    ok, text = ew.exfat_entpacken([str(PROJEKT)], "egal.exfat", "raus", t=t)
                self.assertFalse(ok)
                fehler = fenster._exfat_fehlertext(text)
                kern = i18n.STRINGS["exfat.fehler.namen_kollidieren"][sprache].split("{")[0].rstrip()
                self.assertTrue(kern, sprache)
                self.assertTrue(fehler.startswith(kern), fehler[:120])
                self.assertIn("6", fehler[:len(kern) + 10])
                self.assertNotIn("[", fehler[:40])
                self.assertFalse(fehler.endswith("\n"))
                self.assertLessEqual(len(fehler), 410)

    def test_lange_mkpfs_ausgabe_behaelt_das_ende(self) -> None:
        fenster = _pkg_fenster()
        ausgabe = "\n".join("Zeile %d " % i + "x" * 60 for i in range(20)) + "\nGrund am Ende"
        text = fenster._exfat_fehlertext(ausgabe)
        self.assertTrue(text.endswith("Grund am Ende"))
        self.assertLessEqual(len(text), 410)

    def test_eigener_satz_behaelt_den_anfang(self) -> None:
        """Ein langer einzeiliger Satz verliert nicht seine Kernaussage am Anfang; ein Zeilenumbruch am Ende faellt weg."""
        fenster = _pkg_fenster()
        text = fenster._exfat_fehlertext("Kern der Aussage: " + "x" * 500 + "\n")
        self.assertTrue(text.startswith("Kern der Aussage:"), text[:40])
        self.assertTrue(text.endswith(" …"))
        self.assertLessEqual(len(text), 410)
        self.assertEqual("abc", fenster._exfat_fehlertext("abc\n"))


# ---------------------------------------------------------------------------------------------------------------------- R3S-3
class PkgWerkzeugSaetzeTests(unittest.TestCase):
    """R3S-3: Die Saetze von ``ps5_pkg_werkzeug`` kommen ueber ``konsole_ftp.fehler_text`` uebersetzt an."""

    def _faelle(self, basis: str) -> dict[str, BaseException]:
        faelle: dict[str, BaseException] = {}
        spiel = os.path.join(basis, "Spiel")
        os.makedirs(os.path.join(spiel, "sce_sys"))
        for name, inhalt in (("Liste", "[1, 2]"), ("kaputt", "{kaputt")):
            Path(spiel, "sce_sys", "param.json").write_text(inhalt, encoding="utf-8")
            try:
                wz.ordner_lesen(spiel, basis, groesse=False)
            except wz.Fehler as exc:
                faelle["param " + name] = exc
        for name, ausgabe in (("keine Antwort", "nichts"), ("Antwort kaputt", "{kaputt}")):
            try:
                wz._json_aus(ausgabe)
            except wz.Fehler as exc:
                faelle[name] = exc
        try:
            wz.laufen(os.path.join(basis, "gibtsnicht.exe"), ["inspect"])
        except wz.Fehler as exc:
            faelle["Start"] = exc
        return faelle

    def test_fehler_kommen_uebersetzt_an(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            faelle = self._faelle(basis)
        self.assertEqual({"param Liste", "param kaputt", "keine Antwort", "Antwort kaputt", "Start"}, set(faelle))
        for name, exc in faelle.items():
            self.assertTrue(getattr(exc, "art", ""), name)
            self.assertRegex(str(exc), DEUTSCH, "str(exc) bleibt der deutsche Satz")
            for sprache in FREMD:
                with self.subTest(fall=name, sprache=sprache):
                    text = ftp.fehler_text(exc, _t(sprache))
                    self.assertNotEqual(str(exc), text)
                    roh = str(exc.werte.get("grund", "") or exc.werte.get("ausgabe", ""))
                    self.assertNotRegex(text.replace(roh, "") if roh else text, DEUTSCH)

    def test_kennungen_haben_texte(self) -> None:
        platzhalter = re.compile(r"\{(\w+)\}")
        self.assertFalse(set(wz.SAETZE) & set(ftp.SAETZE))
        for art, deutsch in wz.SAETZE.items():
            with self.subTest(art=art):
                schluessel = "ftp.fehler." + art
                self.assertIn(schluessel, i18n.STRINGS)
                for sprache in SPRACHEN:
                    self.assertEqual(set(platzhalter.findall(deutsch)),
                                     set(platzhalter.findall(i18n.STRINGS[schluessel][sprache])), sprache)

    def test_anzeigestellen_uebersetzen(self) -> None:
        from ps5_validator.ui import pkg_datei_browser  # noqa: PLC0415
        fenster = _pkg_fenster()
        self.assertIn("fehler_text", _code_namen(fenster._lesen_starten), "ps5pkg.log_read_failed")
        self.assertIn("fehler_text", _code_namen(pkg_datei_browser.PkgDateiBrowser._laden_arbeit))
        self.assertIn("fehler_text", _code_namen(pkg_datei_browser.PkgDateiBrowser._extrahieren_arbeit))


# ---------------------------------------------------------------------------------------------------------------------- R3H-1
class ExfatUmpackenRatTests(unittest.TestCase):
    """R3H-1: Nach einer Namenskollision steht kein Rat zum Umweg ueber Aufgabe 3 im Protokoll."""

    def test_kein_umweg_rat(self) -> None:
        import test_gp5_leser as leser  # noqa: PLC0415
        with tempfile.TemporaryDirectory() as basis:
            bild = leser.exfat_mit_doppelnamen(basis, "AAAAA")
            f = leser._Fenster()
            f._strom_weg_gewaehlt = lambda: False
            f._ausgabe_stamm = lambda src, stamm, art: stamm
            f._mkdtemp = lambda prefix, dir_path=None: tempfile.mkdtemp(prefix=prefix, dir=basis)
            f._dump_ordner_basis = lambda d: d
            f.progress_engine = SimpleNamespace(start_task=lambda *a, **k: None, begin_prepare=lambda *a, **k: None)
            f._stufen_neu = lambda *a: None
            f._stufe_start = lambda *a: 0
            f._extract_exfat_to_folder_mkpfs = APP.PS5ConverterGUI._extract_exfat_to_folder_mkpfs.__get__(f)
            with mock.patch.object(ufs2_dateisystem, "unter_windows", return_value=True):
                ok = APP.PS5ConverterGUI._mode_exfat_umpacken(f, bild, os.path.join(basis, "out"))
        self.assertFalse(ok)
        protokoll = "".join(f.protokoll)
        self.assertIn("ufs2_extract.names_collide", protokoll)
        self.assertNotIn("log.exfat_umpacken_leser_scheitert", protokoll)


# ---------------------------------------------------------------------------------------------------------------------- R3H-2
class OriginaleEntfernenTextTests(unittest.TestCase):
    """R3H-2: Die Ausnahme beim Entfernen der Originale geht durch ``_zstd_fehler_text`` (keine rohe Kennung im Text)."""

    def test_asset_pack_uebersetzt_die_kennung(self) -> None:
        self.assertIn("_zstd_fehler_text", _code_namen(APP.PS5ConverterGUI._asset_pack_zstd_in_ordner))

    def test_satz_ohne_kennung(self) -> None:
        from ps5_validator.utils import ampr_zstdpack  # noqa: PLC0415
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                f = SimpleNamespace(_t=_t(sprache))
                exc = ampr_zstdpack.ZstdPackFehler("ampr_pack.abgebrochen")
                text = f._t("ampr_pack.originale_fehlgeschlagen", error=APP.PS5ConverterGUI._zstd_fehler_text(f, exc))
                self.assertNotIn("ampr_pack.", text)


# ---------------------------------------------------------------------------------------------------------------------- R3T-2
class InhaltBindungenTests(unittest.TestCase):
    """R3T-2: Das Hintergrundbild bindet sich an ``content_area`` dazu, statt die Bindungen davor zu ersetzen."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        cls.root.withdraw()
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def _bindungen(self) -> str:
        return self.app.content_area.bind("<Configure>")

    def _pruefen(self) -> None:
        skript = self._bindungen()
        for name in ("_on_inhalt_configure", "_on_content_area_configure", "_statuszeile_umbrechen"):
            self.assertIn(name, skript)

    def test_beim_start(self) -> None:
        if self.app._bg_image_cache is None:
            self.skipTest("ohne Hintergrundbild")
        self._pruefen()

    def test_bild_spaeter_gewaehlt(self) -> None:
        if self.app._bg_image_cache is None:
            self.skipTest("ohne Hintergrundbild")
        alt = self.app.content_bg_label
        self.app.content_bg_label = None
        try:
            self.root.geometry("1400x900+-4000+50")
            self.root.update_idletasks()
            self.app._refresh_bg_label()
            self.assertIsNotNone(self.app.content_bg_label)
            self._pruefen()
        finally:
            neu = self.app.content_bg_label
            if neu is not None and neu is not alt:
                neu.destroy()
            self.app.content_bg_label = alt


if __name__ == "__main__":
    unittest.main()
