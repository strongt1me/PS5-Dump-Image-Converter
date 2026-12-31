# -*- coding: utf-8 -*-
"""Zwei eigene Zutaten an beiden mitgelieferten MkPFS-Fassungen (Gesamtpruefung 30.12.2026).

* Ein unlesbarer Ordner in der Quelle: Die Vorlage liess ihn still aus - ein Abbild ohne diese Dateien, Rueckgabewert 0.
* Ein praeparierter PFSC-Block: 0,4 MB gespeichert, 400 MB entpackt - schon beim Anzeigen der Metadaten.

Jede Fassung laeuft in einem eigenen Prozess: Beide heissen ``mkpfs``, und das Programm hat die 1.1.0 schon geladen.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
FASSUNGEN = {"1.1.0": PROJEKT / "MkPFS-1.1.0", "1.0.0": PROJEKT / "PS4FFPFSC-0.2.9" / "mkpfs_1_0_0"}

GESPERRT = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from mkpfs import gather, pfs
wurzel = Path(sys.argv[2])
echt = os.scandir
art = sys.argv[3]

class Eintrag:
    def __init__(self, e): self._e, self.name = e, e.name
    def is_dir(self, follow_symlinks=True): return self._e.is_dir(follow_symlinks=follow_symlinks)
    def is_file(self):
        if art == "eintrag" and self.name == "b.bin":
            raise OSError(1392, "Datei beschaedigt", self.name)
        return self._e.is_file()

class Sucher:
    def __init__(self, pfad): self._it = echt(pfad)
    def __enter__(self): return self
    def __exit__(self, *a): self._it.close()
    def __iter__(self): return (Eintrag(e) for e in self._it)

def scandir(pfad):
    if art == "ordner" and Path(pfad).name == "daten":
        raise PermissionError(13, "Zugriff verweigert", str(pfad))
    if Path(pfad).name.lower() == "system volume information":
        raise PermissionError(13, "Zugriff verweigert", str(pfad))
    return Sucher(pfad)

gather.os.scandir = scandir

class Still:
    def status(self, *a, **k): pass
    def __getattr__(self, _n): return lambda *a, **k: None

try:
    _d, dateien, zahl = pfs.scan_source_tree(wurzel, Still())
    print("DATEIEN", zahl, sorted(dateien))
except pfs.BuildError as exc:
    print("BAUFEHLER", exc)
"""

BLOCK = """
import sys, zlib
sys.path.insert(0, sys.argv[1])
from mkpfs import pfs
lbs = 65536
gut = zlib.compress(b"A" * lbs, 9)
bombe = zlib.compress(bytes(40 * lbs), 9)
assert len(bombe) < lbs
daten = gut + bombe + bytes(3 * lbs)
gelesen = []

def ansicht(tabelle):
    v = pfs._LogicalFileView.__new__(pfs._LogicalFileView)
    v._base, v._lbs, v._offsets, v._cache, v._order = 0, lbs, tabelle, {}, []
    v._raw = lambda offset, size: (gelesen.append(size), daten[offset:offset + size])[1]
    return v

def lauf(tabelle, nummer):
    try:
        return "BLOCK %d" % len(ansicht(tabelle)._decode_block(nummer))
    except ValueError as exc:
        return "ABGELEHNT"

a, b = len(gut), len(gut) + len(bombe)
print(lauf([0, a, b], 0), lauf([0, a, b], 1), lauf([0, 3 * lbs], 0), lauf([5, 0], 0))
print("GROESSTES LESEN", max(gelesen) <= lbs)
"""


def _lauf(skript: str, *argumente: str) -> str:
    umgebung = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    umgebung.pop("PYTHONPATH", None)
    lauf = subprocess.run([sys.executable, "-c", textwrap.dedent(skript), *argumente], capture_output=True, text=True,
                          encoding="utf-8", env=umgebung, timeout=120,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if lauf.returncode != 0:
        raise AssertionError(lauf.stderr[-2000:])
    return lauf.stdout


class QuelleUnlesbarTests(unittest.TestCase):

    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory()
        self.addCleanup(ablage.cleanup)
        self.quelle = Path(ablage.name) / "Spiel"
        (self.quelle / "daten").mkdir(parents=True)
        (self.quelle / "System Volume Information").mkdir()
        (self.quelle / "a.bin").write_bytes(b"a")
        (self.quelle / "b.bin").write_bytes(b"b")
        (self.quelle / "daten" / "c.bin").write_bytes(b"c")

    def test_ein_gesperrter_ordner_bricht_den_bau_ab(self) -> None:
        for name, ordner in FASSUNGEN.items():
            with self.subTest(fassung=name):
                aus = _lauf(GESPERRT, str(ordner), str(self.quelle), "ordner")
                self.assertIn("BAUFEHLER Source tree cannot be read completely", aus)
                self.assertIn("daten", aus)

    def test_ein_unlesbarer_eintrag_bricht_den_bau_ab(self) -> None:
        for name, ordner in FASSUNGEN.items():
            with self.subTest(fassung=name):
                self.assertIn("BAUFEHLER", _lauf(GESPERRT, str(ordner), str(self.quelle), "eintrag"))

    def test_lesbare_quelle_und_systemordner_wie_bisher(self) -> None:
        for name, ordner in FASSUNGEN.items():
            with self.subTest(fassung=name):
                aus = _lauf(GESPERRT, str(ordner), str(self.quelle), "nichts")
                self.assertIn("DATEIEN 3 ['a.bin', 'b.bin', 'daten/c.bin']", aus)


class BlockgroesseTests(unittest.TestCase):

    def test_uebergrosse_bloecke_werden_abgelehnt(self) -> None:
        for name, ordner in FASSUNGEN.items():
            with self.subTest(fassung=name):
                zeilen = _lauf(BLOCK, str(ordner)).split("\n")
                self.assertEqual(zeilen[0].strip(), "BLOCK 65536 ABGELEHNT ABGELEHNT ABGELEHNT")
                self.assertEqual(zeilen[1].strip(), "GROESSTES LESEN True")


if __name__ == "__main__":
    unittest.main()
