# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026: Aufgabe 8 (Validatoren) und die Boot-Reparatur fuer exFAT.

Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an. Die Tests bauen kleine, echte Abbilder
(MkPFS und der exFAT-Schreiber des Programms) in einem Temp-Ordner und beschaedigen sie gezielt. Jeder Test prueft zuerst
das heile Abbild - ein falscher Alarm an einem heilen Abbild waere schlimmer als der Befund.

PFS-Abbilder (``FfpfsValidator._check_nesting``)
* V1  Ein Verzeichnis, das sich nicht lesen laesst, ist ein Schaden - kein Hinweis bei bestandener Pruefung
* V2  Jeder Befund von MkPFS, an dem das Lesen des Baums scheitert (die Wortlaute sind hier festgehalten)
* V3  Ein Inode hinter dem Dateiende ist ein Schaden; ein zu kleiner Zaehler im Kopf allein nicht
* V4  Vergleiche und Zaehler bleiben Hinweise, solange der Baum lesbar ist
* V5  Bauweisen, die MkPFS nicht beurteilen kann (verstreute Bloecke, Namen ausserhalb von ASCII), bleiben wie bisher
* V6  Dasselbe fuer die innere Ebene eines Containers - auch wenn deren Baum hinter das Ende zeigt

exFAT-Abbilder (``ExtfatValidator``)
* X1  Eine ungueltige Sektorgroesse im Boot-Sektor ist ein Schaden
* X2  Ein Abbild ohne eine einzige Datei besteht nicht (Wurzelverzeichnis genullt, alle Eintraege geloescht)
* X3  Ein Ordner, der aus dem Abbild oder im Kreis zeigt, ist ein Schaden
* X4  Ein Name, den der Leser ablehnt, ist ein Hinweis, kein Schaden
* X5  Der Durchgang liest nur Verzeichnisse, keine Nutzdaten
* X6  Die neuen Saetze gibt es in allen fuenf Sprachen

Boot-Reparatur (``exfat_werkzeuge.exfat_boot_sektor_reparieren``)
* B1  Ein Schaden im Boot-Sektor, den nur die Pruefsumme zeigt, wird aus der Sicherung behoben
* B2  Eine beschaedigte Sicherung wird nicht eingespielt
* B3  Sektorgroessen 1024, 2048 und 4096: Die Sicherung liegt 12 Sektoren hinter dem Anfang, nicht 6144 Bytes
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.core.dispatcher import validate                               # noqa: E402
from ps5_validator.modules import extfat_validator as xv                         # noqa: E402
from ps5_validator.modules.ffpfs_validator import _ensure_mkpfs_importable       # noqa: E402
from ps5_validator.utils import exfat_werkzeuge as ew                            # noqa: E402
from ps5_validator.utils import i18n                                             # noqa: E402
from ps5_validator.utils import spielbaum                                        # noqa: E402

MKPFS_DIR = next((p for p in sorted(PROJEKT.glob("MkPFS-*"), reverse=True) if (p / "mkpfs" / "__init__.py").is_file()), None)
MKPFS_DA = MKPFS_DIR is not None and _ensure_mkpfs_importable()
BLOCK = 65536
PFS_OPTIONEN = ["--no-adjust-output-file-extension", "--version", "PS5", "--inode-bits", "32", "--block-size", str(BLOCK)]
PARAM = json.dumps({"titleId": "PPSA00000", "contentId": "IV0000-PPSA00000_00-0000000000000000", "contentVersion": "01.000.000",
                    "masterVersion": "01.00", "applicationCategoryType": 0,
                    "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Pruefspiel"}}}).encode()


def _daten(laenge: int, saat: int) -> bytes:
    return random.Random(saat).randbytes(laenge)


def _spiel(wurzel: Path) -> None:
    """Ein kleiner, vollstaendiger Spielordner: Pflichtdateien, Unterordner in drei Ebenen, ein Ordner mit vielen Dateien."""
    inhalt = {"eboot.bin": _daten(100_000, 1), "sce_sys/param.json": PARAM, "sce_sys/pfs-version.dat": b"1",
              "a/b/c/tief.bin": _daten(3 * BLOCK, 5), "gross.bin": _daten(5 * BLOCK + 7, 6), "zwei.bin": _daten(2 * BLOCK + 9, 7)}
    inhalt.update({"viele/datei_%03d.dat" % i: _daten(10 + i, 100 + i) for i in range(30)})
    for rel, daten in inhalt.items():
        ziel = wurzel.joinpath(*rel.split("/"))
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(daten)


def _mkpfs(*args: str) -> None:
    """Ruft die mitgelieferte mkpfs-Engine auf (wie tests/test_validator_nesting.py)."""
    umgebung = dict(os.environ)
    umgebung["PYTHONPATH"] = str(MKPFS_DIR)
    ergebnis = subprocess.run([sys.executable, "-m", "mkpfs", *args], cwd=str(PROJEKT), env=umgebung, capture_output=True, text=True,
                              errors="replace", timeout=300, stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if ergebnis.returncode != 0:
        raise RuntimeError(f"mkpfs {' '.join(args)} scheiterte:\n{ergebnis.stdout}\n{ergebnis.stderr}")


def _urteil(pfad: Path, modus: str = "ffpfs"):
    return validate(path=str(pfad), mode=modus, threads=1, resume=False, verbose=False)


def _schreiben(pfad: Path, stelle: int, daten: bytes) -> None:
    with open(pfad, "r+b") as fh:
        fh.seek(stelle)
        fh.write(daten)


def _kippen(pfad: Path, stelle: int) -> None:
    with open(pfad, "r+b") as fh:
        fh.seek(stelle)
        byte = fh.read(1)[0]
        fh.seek(stelle)
        fh.write(bytes([byte ^ 0xFF]))


# ───────────────────────────────────────────────────────────────── PFS: Lage der Verwaltungsbloecke und gezielte Schaeden

class _Sicht:
    """Ein Abbild, das ab ``basis`` in einer groesseren Datei liegt (das innere Abbild eines unkomprimierten Containers)."""

    def __init__(self, fh, basis: int) -> None:
        self.fh, self.basis = fh, basis

    def seek(self, pos: int, woher: int = 0) -> int:
        return self.fh.seek(self.basis + pos if woher == 0 else pos, woher) - self.basis

    def read(self, n: int = -1) -> bytes:
        return self.fh.read(n)

    def tell(self) -> int:
        return self.fh.tell() - self.basis


class _PfsBild:
    """Wo Kopf, Inodes und Verzeichnisse eines PFS liegen, das MkPFS gebaut hat (jeder Inode am Stueck ab ``db[0]``)."""

    def __init__(self, pfad: Path, basis: int = 0) -> None:
        from mkpfs import pfs as mk
        self.pfad, self.basis = pfad, basis
        with open(pfad, "rb") as roh:
            fh = _Sicht(roh, basis)
            self.kopf = mk.parse_image_header(fh)
            self.inodes = mk.parse_image_inodes(fh, self.kopf)
            self.bs = self.kopf.block_size
            superroot = mk.parse_image_dirents(mk.read_image_inode_payload(fh, self.kopf, self.inodes[0]))[0]
            self.sr = {eintrag.name: eintrag.inode_number for eintrag in superroot}
            self.wurzel = self.sr["uroot"]
            fehler: list[str] = []
            self.dateien, self.ordner, _ = mk.build_tree_from_uroot(fh, self.kopf, self.inodes, self.wurzel, fehler)
            assert not fehler, fehler

    def inode(self, nummer: int) -> int:
        """Dateiposition des Inodes ``nummer`` (0xA8 Bytes je Inode, die Tabelle beginnt im zweiten Block)."""
        je_block = self.bs // 0xA8
        return self.basis + self.bs + (nummer // je_block) * self.bs + (nummer % je_block) * 0xA8

    def block(self, nummer: int) -> int:
        """Dateiposition der Daten des Inodes ``nummer``."""
        return self.basis + self.inodes[nummer].db[0] * self.bs

    def eintrag(self, ordner: int, name: str) -> int:
        """Dateiposition des Verzeichniseintrags ``name`` im Ordner-Inode ``ordner``."""
        with open(self.pfad, "rb") as fh:
            fh.seek(self.block(ordner))
            roh = fh.read(self.inodes[ordner].size)
        versatz = 0
        while versatz + 16 <= len(roh):
            _, _, namenslaenge, groesse = struct.unpack_from("<Iiii", roh, versatz)
            if groesse < 17:
                break
            if roh[versatz + 16:versatz + 16 + namenslaenge].decode("ascii") == name:
                return self.block(ordner) + versatz
            versatz += groesse
        raise KeyError(name)


def _pfs_schaden(pfad: Path, name: str, basis: int = 0) -> None:
    """Beschaedigt das PFS in ``pfad`` (ab ``basis``) an genau einer Stelle."""
    b = _PfsBild(pfad, basis)
    bs, wurzel, fpt = b.bs, b.wurzel, b.sr["flat_path_table"]
    ordner_a, ordner_viele, gross = b.ordner["a"], b.ordner["viele"], b.dateien["gross.bin"]
    ende = os.path.getsize(pfad)
    FELD = {"inode": 0, "typ": 4, "namenslaenge": 8, "groesse": 12}

    def s(stelle: int, daten: bytes) -> None:
        _schreiben(pfad, stelle, daten)

    def feld(ordner: int, eintrag: str, welches: str, wert: int) -> None:
        s(b.eintrag(ordner, eintrag) + FELD[welches], struct.pack("<i", wert))

    def namensbyte(ordner: int, eintrag: str, index: int, byte: int) -> None:
        s(b.eintrag(ordner, eintrag) + 16 + index, bytes([byte]))

    def verstreut() -> None:
        # Ein zweiter direkter Blockzeiger: die Bauweise mit verstreuten Bloecken (Game Compressor). Der Inhalt bleibt lesbar.
        s(b.inode(gross) + 0x68, struct.pack("<i", b.inodes[gross].db[0] + 1))

    schaeden = {
        # --- der Baum ist nicht mehr (ganz) lesbar
        "inodetabelle_genullt": lambda: s(basis + bs, bytes(bs)),
        "superroot_genullt": lambda: s(b.block(0), bytes(bs)),
        "wurzelordner_genullt": lambda: s(b.block(wurzel), bytes(b.inodes[wurzel].size)),
        "unterordner_genullt": lambda: s(b.block(ordner_a), bytes(b.inodes[ordner_a].size)),
        "eintrag_inode_ausserhalb": lambda: feld(wurzel, "gross.bin", "inode", 99999),
        "eintrag_groesse_0": lambda: feld(wurzel, "gross.bin", "groesse", 0),
        "eintrag_namenslaenge_riesig": lambda: feld(ordner_viele, "datei_010.dat", "namenslaenge", 5000),
        "eintrag_datei_als_ordner": lambda: feld(wurzel, "gross.bin", "typ", 3),
        "eintrag_ordner_als_datei": lambda: feld(wurzel, "a", "typ", 2),
        "eintrag_name_mit_schraegstrich": lambda: namensbyte(wurzel, "gross.bin", 2, 0x2F),
        "eintrag_doppelt": lambda: namensbyte(ordner_viele, "datei_011.dat", 8, ord("0")),       # datei_011 -> datei_010
        "eintrag_zeigt_auf_wurzel": lambda: feld(wurzel, "a", "inode", wurzel),
        "punkt_zeigt_falsch": lambda: feld(ordner_a, ".", "inode", wurzel),
        "ordnerinode_ist_datei": lambda: s(b.inode(ordner_a), struct.pack("<H", b.inodes[gross].mode)),
        "dateiinode_ist_ordner": lambda: s(b.inode(gross), struct.pack("<H", b.inodes[wurzel].mode)),
        "ordnerinode_hinter_dem_ende": lambda: s(b.inode(ordner_a) + 0x64, struct.pack("<i", ende // bs + 50)),
        "pfadtabelle_genullt": lambda: s(b.block(fpt), bytes(b.inodes[fpt].size)),
        "pfadtabelle_groesse_plus_4": lambda: s(b.inode(fpt) + 8, struct.pack("<qq", b.inodes[fpt].size + 4, b.inodes[fpt].size + 4)),
        "blockgroesse_0": lambda: s(basis + 0x20, struct.pack("<I", 0)),
        "inodebloecke_riesig": lambda: s(basis + 0x40, struct.pack("<q", 1 << 40)),
        # --- der Inhalt einer Datei liegt nicht im Abbild
        "dateiinode_hinter_dem_ende": lambda: s(b.inode(gross) + 0x64, struct.pack("<i", ende // bs + 50)),
        "dateiinode_negativ": lambda: s(b.inode(gross) + 0x64, struct.pack("<i", -5)),
        # --- Zaehler und Vergleiche: der Baum bleibt ganz lesbar
        "ndblock_1": lambda: s(basis + 0x38, struct.pack("<q", 1)),
        "inodezahl_plus_1000": lambda: s(basis + 0x30, struct.pack("<q", b.kopf.dinode_count + 1000)),
        "pfadtabelle_ein_hash_anders": lambda: s(b.block(fpt), struct.pack("<I", 0x12345678)),
        "dateiinode_auf_fremdem_block": lambda: s(b.inode(b.dateien["zwei.bin"]) + 0x64,
                                                  struct.pack("<i", b.inodes[b.dateien["eboot.bin"]].db[0])),
        # --- Bauweisen, die MkPFS nicht beurteilen kann
        "verstreut": verstreut,
        "eintrag_name_nicht_ascii": lambda: namensbyte(ordner_viele, "datei_013.dat", 1, 0xE4),
        "eintrag_typ_unbekannt": lambda: feld(ordner_viele, "datei_012.dat", "typ", 9),
    }
    schaeden[name]()


# Was MkPFS 1.1.0 zu jedem Schaden meldet (Anfang der ersten Meldung, an der das Urteil haengt). Aendert eine spaetere
# Fassung von MkPFS einen Wortlaut, faellt es hier auf - der Validator kennt ihn dann nicht mehr und bliebe beim Hinweis.
BAUMSCHAEDEN = {
    "inodetabelle_genullt": " referenced as directory but mode ",
    "superroot_genullt": "superroot missing '",
    "wurzelordner_genullt": "directory '/' must contain exactly one '.' entry",
    "unterordner_genullt": "directory 'a' must contain exactly one '.' entry",
    "eintrag_inode_ausserhalb": "entry 'gross.bin' references out-of-range inode ",
    "eintrag_groesse_0": ": invalid dirent size 0 ",
    "eintrag_namenslaenge_riesig": ": invalid dirent name length 5000 ",
    "eintrag_datei_als_ordner": "entry 'gross.bin' typed directory but inode mode ",
    "eintrag_ordner_als_datei": "entry 'a' typed file but inode mode ",
    "eintrag_name_mit_schraegstrich": "directory '/' has invalid entry name ",
    "eintrag_doppelt": "directory 'viele' has duplicate entry ",
    "eintrag_zeigt_auf_wurzel": "directory cycle detected ",
    "punkt_zeigt_falsch": "directory 'a' has '.' ",
    "ordnerinode_ist_datei": "entry 'a' typed directory but inode mode ",
    "dateiinode_ist_ordner": "entry 'gross.bin' typed file but inode mode ",
    "ordnerinode_hinter_dem_ende": "failed to build filesystem tree",
    "pfadtabelle_genullt": "flat_path_table has duplicate hash ",
    "pfadtabelle_groesse_plus_4": "flat_path_table size is not divisible by 8",
    "blockgroesse_0": "failed to parse inode table",
    "inodebloecke_riesig": "failed to parse superroot and indexes",
}


@unittest.skipUnless(MKPFS_DA, "mkpfs nicht verfügbar")
class _Abbilder(unittest.TestCase):
    """Baut die heilen Abbilder einmal fuer alle Tests der Datei; jeder Test arbeitet an einer eigenen Kopie."""

    _tmp: "tempfile.TemporaryDirectory | None" = None
    _zaehler = 0

    @classmethod
    def setUpClass(cls) -> None:
        if _Abbilder._tmp is not None:
            return
        _Abbilder._tmp = tempfile.TemporaryDirectory(prefix="gp2212_validatoren_")
        basis = Path(_Abbilder._tmp.name)
        _spiel(basis / "spiel")
        _Abbilder.flach = basis / "heil.ffpfs"
        _mkpfs("pack", "folder", "--raw", "--no-compress", *PFS_OPTIONEN, str(basis / "spiel"), str(_Abbilder.flach))
        (basis / "innen").mkdir()
        shutil.copyfile(_Abbilder.flach, basis / "innen" / "pfs_image.dat")
        _Abbilder.container = basis / "heil.ffpfsc"
        _mkpfs("pack", "file", "--no-compress", *PFS_OPTIONEN, str(basis / "innen" / "pfs_image.dat"), str(_Abbilder.container))
        from mkpfs.exfat_writer import write_exfat_image
        _Abbilder.exfat = basis / "heil.exfat"
        write_exfat_image(basis / "spiel", _Abbilder.exfat, cluster_size=4096)

    def kopie(self, quelle: Path) -> Path:
        _Abbilder._zaehler += 1
        ziel = Path(_Abbilder._tmp.name) / ("k%03d%s" % (_Abbilder._zaehler, quelle.suffix))
        shutil.copyfile(quelle, ziel)
        self.addCleanup(lambda: ziel.unlink(missing_ok=True))
        return ziel


def tearDownModule() -> None:
    if _Abbilder._tmp is not None:
        _Abbilder._tmp.cleanup()
        _Abbilder._tmp = None


class PfsBaumbefundTests(_Abbilder):
    """A4-3: Befunde am Inhaltsverzeichnis eines PFS waren Hinweise - "BESTANDEN: WARNING" an einem unlesbaren Abbild."""

    def beschaedigt(self, schaden: str, quelle: "Path | None" = None, basis: int = 0) -> Path:
        ziel = self.kopie(quelle or self.flach)
        _pfs_schaden(ziel, schaden, basis)
        return ziel

    def test_v1_unlesbares_verzeichnis_ist_ein_schaden(self) -> None:
        heil = _urteil(self.flach)
        self.assertEqual("OK", heil.status, heil.errors)
        self.assertEqual([], heil.errors)

        defekt = self.beschaedigt("unterordner_genullt")
        with self.assertRaises(spielbaum.BaumFehler):          # der Lesebaum des Programms gibt dieses Abbild auf
            with spielbaum.PfsBaum(str(defekt)) as baum:
                list(baum.dateien())
        ergebnis = _urteil(defekt)
        self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
        self.assertTrue(any("directory 'a' must contain exactly one '.' entry" in zeile for zeile in ergebnis.errors), ergebnis.errors)
        self.assertIn("nicht prüfbar", ergebnis.summary["nesting"])
        # Das Urteil nennt den Schaden - nicht "Pflichtdateien fehlen", und jeder Befund steht nur einmal da.
        self.assertFalse(any("Pflichtdatei" in zeile for zeile in ergebnis.errors), ergebnis.errors)
        self.assertEqual(len(ergebnis.errors), len(set(ergebnis.errors)), ergebnis.errors)

    def test_v2_jeder_baumbefund_von_mkpfs(self) -> None:
        for schaden, wortlaut in BAUMSCHAEDEN.items():
            with self.subTest(schaden=schaden):
                ergebnis = _urteil(self.beschaedigt(schaden))
                self.assertTrue(any(wortlaut in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)

    def test_v3_inode_hinter_dem_dateiende(self) -> None:
        self.assertEqual("OK", _urteil(self.flach).status)
        for schaden in ("dateiinode_hinter_dem_ende", "dateiinode_negativ"):
            with self.subTest(schaden=schaden):
                ergebnis = _urteil(self.beschaedigt(schaden))
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
        # Derselbe Wortlaut von MkPFS ("range ... exceeds ndblock"), aber alle Daten liegen im Abbild: nur der Zaehler im Kopf
        # ist zu klein. Der Baum und jede Datei sind lesbar - es bleibt beim Hinweis.
        zaehler = self.beschaedigt("ndblock_1")
        ergebnis = _urteil(zaehler)
        self.assertTrue(any("exceeds ndblock 1" in zeile for zeile in ergebnis.errors), ergebnis.errors)
        self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        with spielbaum.PfsBaum(str(zaehler)) as baum:
            self.assertEqual(36, len(list(baum.dateien())))

    def test_v4_vergleiche_bleiben_hinweise(self) -> None:
        for schaden, wortlaut in (("inodezahl_plus_1000", "inode count mismatch"),
                                  ("pfadtabelle_ein_hash_anders", "flat_path_table missing hash"),
                                  ("dateiinode_auf_fremdem_block", "block overlap between inode")):
            with self.subTest(schaden=schaden):
                bild = self.beschaedigt(schaden)
                ergebnis = _urteil(bild)
                self.assertTrue(any(wortlaut in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
                # ... bis im selben Abbild ein Verzeichnis unlesbar wird.
                _pfs_schaden(bild, "unterordner_genullt")
                self.assertEqual("CORRUPTED", _urteil(bild).status)

    def test_v5_fremde_bauweise_bleibt_wie_bisher(self) -> None:
        # Verstreute Bloecke: MkPFS liest solche Abbilder anders, als sie gemeint sind - was es dort beanstandet, ist kein Schaden.
        verstreut = self.beschaedigt("verstreut")
        self.assertEqual("OK", _urteil(verstreut).status)
        _pfs_schaden(verstreut, "unterordner_genullt")
        ergebnis = _urteil(verstreut)
        self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        # Namen ausserhalb von ASCII und unbekannte Eintragsarten: MkPFS lehnt sie ab, eine Konsole nicht zwingend.
        for schaden, wortlaut in (("eintrag_name_nicht_ascii", "non-ascii dirent name"),
                                  ("eintrag_typ_unbekannt", "unsupported dirent type 9")):
            with self.subTest(schaden=schaden):
                ergebnis = _urteil(self.beschaedigt(schaden))
                self.assertTrue(any(wortlaut in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        # Gegenstueck: derselbe Schaden am Verzeichnis in der Bauweise von MkPFS.
        self.assertEqual("CORRUPTED", _urteil(self.beschaedigt("unterordner_genullt")).status)

    def test_v6_innere_ebene_eines_containers(self) -> None:
        heil = _urteil(self.container)
        self.assertEqual("OK", heil.status, heil.errors)
        aussen = _PfsBild(self.container)
        (nummer,) = aussen.dateien.values()
        innen = aussen.block(nummer)                 # ohne Kompression liegt das innere Abbild am Stueck im Container

        for schaden, wortlaut in (("unterordner_genullt", "Innere Ebene: directory 'a' must contain exactly one '.' entry"),
                                  ("pfadtabelle_genullt", "Innere Ebene: flat_path_table has duplicate hash "),
                                  # Hier wirft MkPFS, statt zu melden - bis zur Korrektur war das Urteil "OK".
                                  ("ordnerinode_hinter_dem_ende", "Innere Ebene: truncated read at offset "),
                                  ("blockgroesse_0", "Innere Ebene: block size too small for inode table")):
            with self.subTest(schaden=schaden):
                ergebnis = _urteil(self.beschaedigt(schaden, self.container, innen))
                self.assertTrue(any(wortlaut in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
        # Zaehler der inneren Ebene und verstreute Bloecke: wie bisher.
        self.assertEqual("OK", _urteil(self.beschaedigt("inodezahl_plus_1000", self.container, innen)).status)
        verstreut = self.beschaedigt("verstreut", self.container, innen)
        _pfs_schaden(verstreut, "unterordner_genullt", innen)
        self.assertEqual("WARNING", _urteil(verstreut).status)

        # Derselbe Schaden in einem komprimierten Container (das innere Abbild nahm vor dem Packen Schaden).
        ordner = Path(tempfile.mkdtemp(prefix="innen_", dir=_Abbilder._tmp.name))
        defekt = ordner / "pfs_image.dat"
        shutil.copyfile(self.flach, defekt)
        _pfs_schaden(defekt, "unterordner_genullt")
        komprimiert = ordner / "komprimiert.ffpfsc"
        _mkpfs("pack", "file", "--compress", *PFS_OPTIONEN, str(defekt), str(komprimiert))
        self.assertEqual("CORRUPTED", _urteil(komprimiert).status)


# ───────────────────────────────────────────────────────────────── exFAT: Lage der Verzeichnisse und gezielte Schaeden

def _exfat_lage(pfad: Path) -> dict:
    with open(pfad, "rb") as fh:
        boot = fh.read(512)
    sektor = 1 << boot[0x6C]
    return {"sektor": sektor, "cluster": sektor << boot[0x6D], "fat": struct.unpack_from("<I", boot, 0x50)[0] * sektor,
            "heap": struct.unpack_from("<I", boot, 0x58)[0] * sektor, "anzahl": struct.unpack_from("<I", boot, 0x5C)[0],
            "wurzel": struct.unpack_from("<I", boot, 0x60)[0]}


def _exfat_wurzel(pfad: Path) -> "list[tuple[int, bytes]]":
    """Die 32-Byte-Eintraege im ersten Cluster des Wurzelverzeichnisses: (Dateiposition, Bytes)."""
    lage = _exfat_lage(pfad)
    anfang = lage["heap"] + (lage["wurzel"] - 2) * lage["cluster"]
    with open(pfad, "rb") as fh:
        fh.seek(anfang)
        roh = fh.read(lage["cluster"])
    eintraege = []
    for versatz in range(0, len(roh) - 31, 32):
        if roh[versatz] == 0:
            break
        eintraege.append((anfang + versatz, roh[versatz:versatz + 32]))
    return eintraege


def _exfat_erster(pfad: Path, ordner: bool) -> "tuple[int, int, int]":
    """Erster Ordner bzw. erste Datei der Wurzel: Position von Dateieintrag, Stream-Erweiterung und erstem Namenseintrag."""
    eintraege = _exfat_wurzel(pfad)
    for index, (stelle, eintrag) in enumerate(eintraege):
        if eintrag[0] == 0x85 and bool(struct.unpack_from("<H", eintrag, 4)[0] & 0x10) == ordner:
            return stelle, eintraege[index + 1][0], eintraege[index + 2][0]
    raise KeyError("kein passender Eintrag in der Wurzel")


def _exfat_satzsumme(pfad: Path, dateieintrag: int) -> None:
    """Zieht die Pruefsumme des Satzes nach, dessen Dateieintrag an ``dateieintrag`` steht - wie ein Schreiber, der ihn so anlegt.

    (Gesamtpruefung 22.12.2026, Runde 2: Aufgabe 8 prueft die Pruefsumme jedes Dateieintrags; ein geaenderter Eintrag ohne
    passende Pruefsumme gilt als Schaden am Inhaltsverzeichnis.)
    """
    with open(pfad, "r+b") as fh:
        fh.seek(dateieintrag)
        satz = fh.read(32)
        satz += fh.read(32 * satz[1])
        summe = 0
        for index, byte in enumerate(satz):
            if index not in (2, 3):
                summe = ((((summe << 15) | (summe >> 1)) & 0xFFFF) + byte) & 0xFFFF
        fh.seek(dateieintrag + 2)
        fh.write(struct.pack("<H", summe))


class ExfatInhaltTests(_Abbilder):
    """A4-4: Aufgabe 8 sah von einem ``.exfat`` nur die Boot-Region - das Inhaltsverzeichnis las sie nie."""

    def test_x1_ungueltige_sektorgroesse_ist_ein_schaden(self) -> None:
        heil = _urteil(self.exfat, "extfat")
        self.assertEqual("OK", heil.status, heil.errors)
        self.assertEqual(36, heil.summary["image_files"])
        for wert in (0, 8, 13, 255):
            with self.subTest(BytesPerSectorShift=wert):
                bild = self.kopie(self.exfat)
                _schreiben(bild, 0x6C, bytes([wert]))
                ergebnis = _urteil(bild, "extfat")
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
                self.assertTrue(any("BytesPerSectorShift=%d" % wert in zeile for zeile in ergebnis.errors), ergebnis.errors)

    def test_x2_abbild_ohne_dateien_besteht_nicht(self) -> None:
        self.assertEqual("OK", _urteil(self.exfat, "extfat").status)
        genullt = self.kopie(self.exfat)
        for stelle, _ in _exfat_wurzel(genullt):
            _schreiben(genullt, stelle, b"\0")
        geloescht = self.kopie(self.exfat)               # wie nach dem Loeschen aller Dateien: Bit "in Gebrauch" aus
        for stelle, eintrag in _exfat_wurzel(geloescht):
            if eintrag[0] in (0x85, 0xC0, 0xC1):
                _schreiben(geloescht, stelle, bytes([eintrag[0] & 0x7F]))
        for name, bild in (("genullt", genullt), ("geloescht", geloescht)):
            with self.subTest(wurzel=name):
                ergebnis = _urteil(bild, "extfat")
                self.assertEqual("FAILED", ergebnis.status, ergebnis.errors)
                self.assertEqual(["Das Abbild enthält keine Dateien."], ergebnis.errors)
                self.assertEqual(0, ergebnis.summary["image_files"])

    def test_x3_ordner_zeigt_aus_dem_abbild_oder_im_kreis(self) -> None:
        self.assertEqual("OK", _urteil(self.exfat, "extfat").status)
        lage = _exfat_lage(self.exfat)
        for name, cluster, wortlaut in (("hinter dem Ende", lage["anzahl"] + 100, "outside the volume"),
                                        ("auf die Wurzel", lage["wurzel"], "directory cycle at ")):
            with self.subTest(ordner=name):
                bild = self.kopie(self.exfat)
                datei, stream, _ = _exfat_erster(bild, ordner=True)
                _schreiben(bild, stream + 0x14, struct.pack("<I", cluster))
                _schreiben(bild, stream + 1, b"\x01")                     # mit FAT-Kette (wie die Wurzel)
                _exfat_satzsumme(bild, datei)
                ergebnis = _urteil(bild, "extfat")
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
                self.assertTrue(any(wortlaut in zeile and "Inhaltsverzeichnis" in zeile for zeile in ergebnis.errors), ergebnis.errors)
                with self.assertRaises(spielbaum.BaumFehler):
                    with spielbaum.ExfatBaum(str(bild)) as baum:
                        list(baum.dateien())

    def test_x4_abgelehnter_name_ist_ein_hinweis(self) -> None:
        self.assertEqual("OK", _urteil(self.exfat, "extfat").status)
        bild = self.kopie(self.exfat)
        datei, _, namenseintrag = _exfat_erster(bild, ordner=False)
        _schreiben(bild, namenseintrag + 2 + 2, "\x01".encode("utf-16-le"))      # zweites Zeichen des Namens: ein Steuerzeichen
        _exfat_satzsumme(bild, datei)                                             # vom Schreiber so angelegt, nicht beschaedigt
        ergebnis = _urteil(bild, "extfat")
        self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        self.assertEqual(1, len(ergebnis.errors), ergebnis.errors)
        self.assertIn("invalid entry name", ergebnis.errors[0])
        self.assertTrue(ergebnis.hashes, "die Datei wird trotzdem ganz gelesen")

    def test_x5_durchgang_liest_nur_verzeichnisse(self) -> None:
        gelesen = [0]

        class _Zaehlend:
            def __init__(self, fh) -> None:
                self._fh = fh

            def read(self, n: int = -1) -> bytes:
                daten = self._fh.read(n)
                gelesen[0] += len(daten)
                return daten

            def __getattr__(self, name: str):
                return getattr(self._fh, name)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self._fh.close()

        ergebnis = xv.ValidationResult(mode="extfat")
        with mock.patch.object(xv, "open", lambda *a, **k: _Zaehlend(open(*a, **k)), create=True):
            self.assertFalse(xv.ExtfatValidator()._inhalt_beanstandet(self.exfat, ergebnis))
        self.assertEqual("OK", ergebnis.status)
        self.assertEqual(36, ergebnis.summary["image_files"])
        # 36 Dateien mit zusammen 0,7 MiB Nutzdaten; gelesen werden nur Boot-Sektor, FAT und die Cluster der sechs Verzeichnisse.
        groesse = os.path.getsize(self.exfat)
        self.assertGreater(groesse, 700_000)
        self.assertLess(gelesen[0], 64 * 1024, "der Durchgang las %d von %d Bytes" % (gelesen[0], groesse))

    def test_x6_saetze_in_fuenf_sprachen(self) -> None:
        platzhalter = re.compile(r"\{[a-z_]+\}")
        for kennung in ("exfat_inhalt_defekt", "exfat_inhalt_name", "exfat_inhalt_leer"):
            with self.subTest(kennung=kennung):
                vorgabe = xv.ExtfatValidator.MELDUNGEN[kennung]
                eintrag = i18n.STRINGS["validator." + kennung]
                self.assertEqual(set(i18n.SUPPORTED_LANGUAGES), set(eintrag))
                self.assertEqual(vorgabe, eintrag["de"])
                for sprache, text in eintrag.items():
                    self.assertEqual(sorted(platzhalter.findall(vorgabe)), sorted(platzhalter.findall(text)), sprache)
                    self.assertTrue(sprache == "de" or text != vorgabe, sprache)


# ───────────────────────────────────────────────────────────────── Boot-Reparatur

def _boot_summe(region: bytes, sektor: int) -> int:
    """Die Pruefsumme der exFAT-Boot-Region nach der Spezifikation (Sektoren 0 bis 10, ohne VolumeFlags und PercentInUse)."""
    summe = 0
    for index in range(11 * sektor):
        if index in (106, 107, 112):
            continue
        summe = ((0x80000000 if summe & 1 else 0) + (summe >> 1) + region[index]) & 0xFFFFFFFF
    return summe


def _boot_region(sektor: int) -> bytes:
    """Eine gueltige Boot-Region mit ``sektor`` Bytes je Sektor - wie sie ein Abbild einer 4-KiB-Platte traegt."""
    region = bytearray(_daten(12 * sektor, sektor))
    region[0:11] = b"\xEB\x76\x90EXFAT   "
    region[11:64] = bytes(53)
    struct.pack_into("<IIIII", region, 0x50, 24, 8, 32, 1000, 4)          # FAT-Lage, FAT-Laenge, Heap, Clusterzahl, Wurzel
    region[0x6C], region[0x6D] = sektor.bit_length() - 1, 3
    region[510:512] = b"\x55\xAA"
    region[11 * sektor:] = struct.pack("<I", _boot_summe(region, sektor)) * (sektor // 4)
    return bytes(region)


class BootReparaturTests(_Abbilder):
    """A4-5: Die Reparatur mass beide Boot-Regionen nur an OEM-Name und 0x55AA."""

    def test_b1_schaden_den_nur_die_pruefsumme_zeigt(self) -> None:
        heil = self.exfat.read_bytes()
        self.assertEqual(_boot_summe(heil, 512), struct.unpack_from("<I", heil, 11 * 512)[0])
        self.assertTrue(ew.exfat_boot_region_gueltig(heil[:12 * 512]))
        # Heile Abbilder bleiben unberuehrt - auch mit Flags aus dem Betrieb (zaehlen in der Summe nicht mit) und ohne Sicherung.
        for name, aenderung in (("frisch", lambda p: None), ("VolumeFlags und PercentInUse", lambda p: (_kippen(p, 106), _kippen(p, 112))),
                                ("Sicherung genullt", lambda p: _schreiben(p, 12 * 512, bytes(12 * 512)))):
            with self.subTest(heil=name):
                bild = self.kopie(self.exfat)
                aenderung(bild)
                vorher = bild.read_bytes()
                self.assertEqual((True, ew.MARKER_PRIMAER_OK), ew.exfat_boot_sektor_reparieren(str(bild)))
                self.assertEqual(vorher, bild.read_bytes())
        for name, schaden in (("FatOffset", lambda p: _kippen(p, 0x50)), ("ClusterHeapOffset", lambda p: _kippen(p, 0x58)),
                              ("Wurzelcluster", lambda p: _kippen(p, 0x60)), ("BytesPerSectorShift", lambda p: _schreiben(p, 0x6C, b"\0")),
                              ("SectorsPerClusterShift", lambda p: _kippen(p, 0x6D)), ("Sektor 5", lambda p: _kippen(p, 5 * 512 + 7)),
                              ("Pruefsummen-Sektor", lambda p: _schreiben(p, 11 * 512, bytes(512)))):
            with self.subTest(schaden=name):
                bild = self.kopie(self.exfat)
                schaden(bild)
                self.assertEqual((True, ew.MARKER_REPARIERT), ew.exfat_boot_sektor_reparieren(str(bild)))
                self.assertEqual(heil, bild.read_bytes())
                self.assertEqual("OK", _urteil(bild, "extfat").status)

    def test_b2_beschaedigte_sicherung_wird_nicht_eingespielt(self) -> None:
        for name, schaden in (("OEM-Name", lambda p: _schreiben(p, 3, b"KAPUTT  ")), ("FatOffset", lambda p: _kippen(p, 0x50))):
            with self.subTest(primaer=name):
                bild = self.kopie(self.exfat)
                schaden(bild)
                _kippen(bild, 12 * 512 + 0x50)                  # FatOffset der Sicherung: OEM-Name und 0x55AA stimmen weiter
                vorher = bild.read_bytes()
                ok, meldung = ew.exfat_boot_sektor_reparieren(str(bild))
                self.assertFalse(ok)
                self.assertEqual(ew.SAETZE["vbr_ungueltig"], meldung)
                self.assertEqual(vorher, bild.read_bytes())

    def test_b3_andere_sektorgroessen(self) -> None:
        for sektor in (1024, 2048, 4096):
            region = _boot_region(sektor)
            heil = region + region + _daten(4096, 9)
            for name, stelle in (("OEM-Name", 3), ("FatOffset", 0x50), ("Sektor 5", 5 * sektor + 7), ("Pruefsummen-Sektor", 11 * sektor)):
                with self.subTest(sektor=sektor, schaden=name):
                    self.assertTrue(ew.exfat_boot_region_gueltig(region))
                    bild = Path(_Abbilder._tmp.name) / ("region_%d.exfat" % sektor)
                    bild.write_bytes(heil)
                    self.assertEqual((True, ew.MARKER_PRIMAER_OK), ew.exfat_boot_sektor_reparieren(str(bild)))
                    _kippen(bild, stelle)
                    self.assertFalse(ew.exfat_boot_region_gueltig(bild.read_bytes()[:12 * sektor]))
                    self.assertEqual((True, ew.MARKER_REPARIERT), ew.exfat_boot_sektor_reparieren(str(bild)))
                    self.assertEqual(heil, bild.read_bytes())
            # Eine Sicherung, die an der Stelle einer ANDEREN Sektorgroesse liegt, ist keine: Sie bestaetigt ihre Lage nicht.
            with self.subTest(sektor=sektor, schaden="Sicherung an falscher Stelle"):
                bild = Path(_Abbilder._tmp.name) / ("region_%d.exfat" % sektor)
                falsch = bytearray(region) + _boot_region(512) + bytes(12 * sektor)
                falsch[3:11] = b"KAPUTT  "
                bild.write_bytes(bytes(falsch))
                self.assertFalse(ew.exfat_boot_sektor_reparieren(str(bild))[0])
                self.assertEqual(bytes(falsch), bild.read_bytes())


if __name__ == "__main__":
    unittest.main()
