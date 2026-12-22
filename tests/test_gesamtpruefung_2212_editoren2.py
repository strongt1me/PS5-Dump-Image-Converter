# -*- coding: utf-8 -*-
"""Gesamtpruefung vom 22.12.2026, Runde 2 (Gegenlese) - "Abbild bearbeiten", direkt aendern (``ufs2_bearbeiten``, ``pfs_bearbeiten``).

Ergaenzt ``test_gesamtpruefung_2212_editoren.py``. Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an.
Die Abbilder sind klein und liegen in einem Zwischenordner.

Belegung, die sich widerspricht
* R1  Ein Inode, den die Karte als frei fuehrt, der aber noch einen Typ traegt, wird nicht neu vergeben (vorher: alte Datei oder
      alter Ordner ohne Meldung ueberschrieben); ``speichern`` lehnt mit dem Pfad des Betroffenen ab
* R2  Der Verwaltungsbereich (Bootbereich, Superblock-Kopie, Gruppenkopf, Inode-Tabelle, Summenfeld) gilt als benutzt: ein als frei
      gefuehrter Block daraus wird nicht vergeben, eine Datei, die hineinzeigt, wird nicht geloescht; der Block 0 wird nie vergeben
* R2  Kein falscher Alarm bei einer letzten Zylindergruppe, die kleiner ist als ihr Verwaltungsteil

Journal
* R3  UFS2: Scheitert nach vollstaendigem Schreiben nur das Entfernen des Journals, rechnet der Editor mit dem geschriebenen Stand
      weiter; noch einmal "Anwenden" raeumt das Journal weg (oder meldet den Fehler erneut), Schliessen nimmt den Lauf zurueck
* R3  PFS: dasselbe - vorher kuerzte ein zweiter Fehler in derselben Sitzung (noch einmal gesperrt, oder ein Fehler mitten im
      Schreiben) das gewachsene Abbild auf die Laenge von vor dem ersten Speichern: "Abbild abgeschnitten"

Speicher
* R4  Die Pruefung vor dem Schreiben behaelt nicht jeden Gruppenkopf im Speicher
"""
from __future__ import annotations

import os
import random
import shutil
import struct
import sys
import tempfile
import unittest
import weakref
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))
sys.path.insert(1, str(PROJEKT / "MkPFS-1.1.0"))

from ps5_validator.utils import abbild_strom as ast              # noqa: E402
from ps5_validator.utils import pfs_bearbeiten as pb             # noqa: E402
from ps5_validator.utils import spielbaum as sb                  # noqa: E402
from ps5_validator.utils import ufs2_bearbeiten as ub            # noqa: E402
from ps5_validator.utils import ufs2_schreiber as us             # noqa: E402

#: Die beiden Profile des Programms und das kleine aus ``tests/test_ufs2_bearbeiten.py``.
PROFILE = {
    "Programm 64K/64K": us.Ufs2Profil(65536, 65536, 4096, 0, 262144),
    "Programm 32K/4K": us.Ufs2Profil(32768, 4096, 4096, 8, 0),
    "Test 4K/512": us.Ufs2Profil(4096, 512, 512, 8, 4096),
}
ABLEHNUNG_BELEGUNG = ("direkt.ufs2.fragment_doppelt", "direkt.ufs2.fragment_frei_benutzt")


def _inh(n: int, saat: int) -> bytes:
    return random.Random(saat).randbytes(n)


def _ufs2_schreiben(ziel: str, dateien: "dict[str, bytes]", profil: str) -> None:
    eintraege = [(rel, len(d), (lambda d=d: iter([d]))) for rel, d in dateien.items()]
    us.planen(eintraege, [], profil=PROFILE[profil], zeit=1700000000, fs_id=(1, 2)).schreiben(ziel)


def _lesen_ufs2(pfad: str) -> "dict[str, bytes]":
    with sb.Ufs2Baum(pfad) as baum:
        return {d.rel: b"".join(d.lesen()) for d in baum.dateien()}


class _Ufs2(unittest.TestCase):
    MODELL = {"eboot.bin": _inh(20000, 1), "sce_sys/param.json": b"{}", "opfer.bin": _inh(300000, 2), "d1/x.bin": _inh(70000, 3),
              "d1/d2/y.bin": _inh(100, 4)}
    _UR: "dict[str, bytes]" = {}

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp2212_editoren2_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def reste(self, bild: str) -> "list[str]":
        return [p for p in os.listdir(self.tmp) if p.startswith(os.path.basename(bild) + ".")]

    def bild(self, profil: str = "Test 4K/512", modell: "dict[str, bytes] | None" = None) -> str:
        if modell is not None:
            pfad = os.path.join(self.tmp, "t.ffpkg")
            _ufs2_schreiben(pfad, modell, profil)
            return pfad
        if profil not in self._UR:
            pfad = os.path.join(self.tmp, "ur.ffpkg")
            _ufs2_schreiben(pfad, self.MODELL, profil)
            type(self)._UR[profil] = Path(pfad).read_bytes()
            os.remove(pfad)
        return self.datei("t.ffpkg", self._UR[profil])

    def lage(self, bild: str) -> "dict[str, int]":
        """Offsets in der Abbilddatei (Gruppenkopf 0 und seine Karten) und Groessen aus dem Superblock."""
        with ub.Ufs2Abbild(bild) as a:
            kopf = a._cg_kopf(0)
            return {"cg": a.cblkno * a.fs, "fs": a.fs, "bs": a.bs, "fpb": a.fpb, "fpg": a.fpg, "ipg": a.ipg, "ncg": a.ncg,
                    "sblkno": a.sblkno, "cblkno": a.cblkno, "iblkno": a.iblkno, "dblkno": a.dblkno, "csaddr": a.csaddr,
                    "frags": a.groesse_frags, "iusedoff": a._cg_feld(kopf, 0x5C), "freeoff": a._cg_feld(kopf, 0x60)}

    def inode_lage(self, bild: str, rel: str) -> "tuple[int, int]":
        """``(Inode, Offset des Inodes in der Abbilddatei)``."""
        with ub.Ufs2Abbild(bild) as a:
            _v, e = a._holen(rel)
            return e.ino, a._inode_offset(e.ino)

    @staticmethod
    def feld(bild: str, offset: int, wert: int, fmt: str = "<i") -> None:
        with open(bild, "r+b") as fh:
            fh.seek(offset)
            fh.write(struct.pack(fmt, wert))

    @staticmethod
    def bit(bild: str, offset: int, nummer: int, anzahl: int, setzen: bool) -> None:
        """Setzt oder loescht ``anzahl`` Bits ab ``nummer`` in der Karte, die bei ``offset`` beginnt."""
        with open(bild, "r+b") as fh:
            for n in range(nummer, nummer + anzahl):
                fh.seek(offset + (n >> 3))
                wert = fh.read(1)[0]
                fh.seek(offset + (n >> 3))
                fh.write(bytes([(wert | (1 << (n & 7))) if setzen else (wert & ~(1 << (n & 7)) & 0xFF)]))

    def abgelehnt(self, bild: str, aendern, kennungen: "tuple[str, ...]") -> "ub.Ufs2BearbeitenFehler":
        """``aendern(a)``, dann ``speichern``: abgelehnt mit einer der ``kennungen``, nichts geschrieben, kein Journal."""
        vorher = Path(bild).read_bytes()
        a = ub.Ufs2Abbild(bild)
        try:
            aendern(a)
            with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                a.speichern()
        finally:
            a.schliessen()
        self.assertIn(ctx.exception.schluessel, kennungen)
        self.assertEqual(vorher, Path(bild).read_bytes(), "nichts geschrieben")
        self.assertEqual([], self.reste(bild), "kein Journal bleibt liegen")
        return ctx.exception

    def heil(self, bild: str) -> None:
        with ub.Ufs2Abbild(bild) as a:
            self.assertEqual([], a.pruefen())


# ======================================================================================================================
# R1: Inode frei in der Karte, aber noch in Gebrauch
# ======================================================================================================================
class Ufs2InodeNichtZweimalTests(_Ufs2):
    """R1: ``_inode_zuteilen`` vergibt keinen Inode, der noch einen Typ traegt."""

    def test_inode_einer_datei_wird_nicht_an_eine_neue_datei_vergeben(self) -> None:
        for profil in PROFILE:
            with self.subTest(profil=profil):
                bild = self.bild(profil)
                lage = self.lage(bild)
                ino, _offset = self.inode_lage(bild, "opfer.bin")
                self.bit(bild, lage["cg"] + lage["iusedoff"], ino, 1, False)
                quelle = self.datei("neu.bin", _inh(9000, 7))
                vergeben: "list[int]" = []

                def aendern(a: "ub.Ufs2Abbild") -> None:
                    a.hinzufuegen("neu.bin", quelle)
                    vergeben.append(a._holen("neu.bin")[1].ino)

                exc = self.abgelehnt(bild, aendern, ("direkt.ufs2.inode_frei_benutzt",))
                self.assertNotEqual(ino, vergeben[0], "die neue Datei bekommt nicht den Inode von opfer.bin")
                self.assertEqual({"nummer": ino, "pfad": "opfer.bin"}, exc.werte)
                self.assertEqual(self.MODELL, _lesen_ufs2(bild), "opfer.bin ist unversehrt")

    def test_inode_eines_ordners_wird_nicht_an_einen_neuen_ordner_vergeben(self) -> None:
        for profil in PROFILE:
            with self.subTest(profil=profil):
                bild = self.bild(profil)
                lage = self.lage(bild)
                ino, _offset = self.inode_lage(bild, "d1")
                self.bit(bild, lage["cg"] + lage["iusedoff"], ino, 1, False)
                exc = self.abgelehnt(bild, lambda a: a.ordner_anlegen("neu"), ("direkt.ufs2.inode_frei_benutzt",))
                self.assertEqual({"nummer": ino, "pfad": "d1"}, exc.werte)
                self.assertEqual(self.MODELL, _lesen_ufs2(bild), "d1 und sein Inhalt sind unversehrt")

    def test_ein_in_der_sitzung_freigegebener_inode_wird_wieder_vergeben_ein_fremder_rest_nicht(self) -> None:
        bild = self.bild()
        ino, offset = self.inode_lage(bild, "opfer.bin")
        quelle = self.datei("neu.bin", _inh(9000, 7))
        soll = dict(self.MODELL)
        with ub.Ufs2Abbild(bild) as a:                                   # heil: der eben freigegebene Inode ist leer und wird genommen
            a.loeschen("opfer.bin")
            a.hinzufuegen("neu.bin", quelle)
            self.assertEqual(ino, a._holen("neu.bin")[1].ino)
            a.speichern()
        del soll["opfer.bin"]
        soll["neu.bin"] = _inh(9000, 7)
        self.assertEqual(soll, _lesen_ufs2(bild))
        self.heil(bild)
        # Ein Rest ohne Namen: frei in der Karte, kein Eintrag im Baum, traegt aber noch einen Typ. Er wird uebergangen - das Abbild
        # bleibt bearbeitbar (kein Besitzer, den das Ueberschreiben traefe, aber auch kein Grund, ihn anzufassen).
        with ub.Ufs2Abbild(bild) as a:
            a.loeschen("neu.bin")
            a.speichern()
        self.feld(bild, offset, 0x81A4, "<H")                            # di_mode: gewoehnliche Datei
        with ub.Ufs2Abbild(bild) as a:
            a.hinzufuegen("zwei.bin", quelle)
            self.assertNotEqual(ino, a._holen("zwei.bin")[1].ino, "der Rest wird nicht vergeben")
            a.speichern()
        del soll["neu.bin"]
        soll["zwei.bin"] = _inh(9000, 7)
        self.assertEqual(soll, _lesen_ufs2(bild))
        with open(bild, "rb") as fh:
            fh.seek(offset)
            self.assertEqual(0x81A4, struct.unpack("<H", fh.read(2))[0], "der Rest ist unberuehrt")


# ======================================================================================================================
# R2: Verwaltungsbereich
# ======================================================================================================================
class Ufs2VerwaltungTests(_Ufs2):
    """R2: Die Pruefung vor dem Schreiben kennt den Verwaltungsbereich."""

    STELLEN = ("null", "sblkno", "cblkno", "iblkno", "csaddr")

    def test_als_frei_gefuehrter_verwaltungsblock_wird_nicht_vergeben(self) -> None:
        for profil in PROFILE:
            for stelle in self.STELLEN:
                with self.subTest(profil=profil, stelle=stelle):
                    bild = self.bild(profil)
                    lage = self.lage(bild)
                    frag = 0 if stelle == "null" else lage[stelle]
                    self.bit(bild, lage["cg"] + lage["freeoff"], frag, lage["fpb"], True)
                    self.assertEqual(self.MODELL, _lesen_ufs2(bild), "Vorbedingung: Leser brauchen die Karte nicht")
                    quelle = self.datei("neu.bin", _inh(200000, 8))
                    exc = self.abgelehnt(bild, lambda a: a.hinzufuegen("neu.bin", quelle), ABLEHNUNG_BELEGUNG)
                    self.assertTrue(frag <= exc.werte["fragment"] < frag + lage["fpb"], exc.werte)
                    self.assertEqual(self.MODELL, _lesen_ufs2(bild))

    def test_der_block_null_wird_nie_vergeben(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        self.bit(bild, lage["cg"] + lage["freeoff"], 0, lage["fpb"], True)
        quelle = self.datei("neu.bin", _inh(200000, 8))
        with ub.Ufs2Abbild(bild) as a:
            a.hinzufuegen("neu.bin", quelle)
            bloecke = a._bloecke(a._inode(a._holen("neu.bin")[1].ino))[0]
        self.assertNotIn(0, bloecke, "ein Zeiger 0 ist ein Loch - die Datei laese sich als Nullen")

    def test_datei_die_in_die_verwaltung_zeigt(self) -> None:
        for profil in PROFILE:
            for stelle in self.STELLEN:
                with self.subTest(profil=profil, stelle=stelle):
                    bild = self.bild(profil)
                    lage = self.lage(bild)
                    frag = lage["fpb"] if stelle == "null" else lage[stelle]   # "null": der Block gleich hinter dem Bootblock
                    _ino, offset = self.inode_lage(bild, "eboot.bin")
                    self.feld(bild, offset + 0x70, frag, "<q")                 # der erste Block von eboot.bin
                    # weder eine andere Aenderung ...
                    exc = self.abgelehnt(bild, lambda a: a.umbenennen("d1/x.bin", "z.bin"), ("direkt.ufs2.fragment_doppelt",))
                    self.assertEqual({"fragment": frag, "pfad": "eboot.bin"}, exc.werte)
                    # ... noch das Loeschen der Datei (ihr "Block" wuerde frei und spaeter neu vergeben)
                    self.abgelehnt(bild, lambda a: a.loeschen("eboot.bin"), ABLEHNUNG_BELEGUNG)

    def test_auch_die_verwaltung_der_zweiten_gruppe(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        self.assertGreater(lage["ncg"], 1, "Vorbedingung: mehrere Gruppen")
        _ino, offset = self.inode_lage(bild, "eboot.bin")
        for name in ("sblkno", "cblkno", "iblkno"):
            with self.subTest(stelle=name):
                frag = lage["fpg"] + lage[name]
                self.feld(bild, offset + 0x70, frag, "<q")
                exc = self.abgelehnt(bild, lambda a: a.umbenennen("d1/x.bin", "z.bin"), ("direkt.ufs2.fragment_doppelt",))
                self.assertEqual({"fragment": frag, "pfad": "eboot.bin"}, exc.werte)

    def test_winzige_letzte_gruppe_heil_ohne_ablehnung_beschaedigt_mit(self) -> None:
        # Groessen, bei denen die letzte Gruppe kleiner ist als ihr Verwaltungsteil (1 und 5 Fragmente bei 5 Fragmenten Verwaltung);
        # Superblock-Kopie, Gruppenkopf und Inode-Tabelle liegen dann zum Teil oder ganz hinter dem Dateisystem, aber in der Datei.
        for groesse in (5_380_000, 5_580_000):
            with self.subTest(groesse=groesse):
                modell = {"eboot.bin": b"E" * 5000, "sce_sys/param.json": b"{}", "gross.bin": _inh(1000, groesse) * (groesse // 1000)}
                bild = self.bild("Programm 64K/64K", modell)
                lage = self.lage(bild)
                rest = lage["frags"] - (lage["ncg"] - 1) * lage["fpg"]
                self.assertTrue(lage["ncg"] > 1 and rest <= lage["dblkno"], "Vorbedingung: winzige letzte Gruppe (%d)" % rest)
                quelle = self.datei("neu.bin", _inh(200000, 8))
                with ub.Ufs2Abbild(bild) as a:                           # heil: keine Ablehnung
                    a.hinzufuegen("neu.bin", quelle)
                    a.umbenennen("eboot.bin", "e2.bin")
                    a.speichern()
                    a.loeschen("gross.bin")
                    a.hinzufuegen("o.bin", quelle)
                    a.speichern()
                    self.assertEqual([], a.pruefen())
                self.assertEqual({"e2.bin": modell["eboot.bin"], "sce_sys/param.json": b"{}", "neu.bin": _inh(200000, 8),
                                  "o.bin": _inh(200000, 8)}, _lesen_ufs2(bild))
                # beschaedigt: Eine Datei zeigt in die Inode-Tabelle der ersten Gruppe.
                _ino, offset = self.inode_lage(bild, "e2.bin")
                self.feld(bild, offset + 0x70, lage["iblkno"], "<q")
                self.abgelehnt(bild, lambda a: a.loeschen("o.bin"), ("direkt.ufs2.fragment_doppelt",))


# ======================================================================================================================
# R3: Das Entfernen des Journals scheitert
# ======================================================================================================================
class Ufs2JournalBleibtLiegenTests(_Ufs2):
    """R3: Nach vollstaendigem Schreiben gilt der geschriebene Stand - auch wenn das Journal nicht weggeht."""

    def _speichern_journal_bleibt(self, a: "ub.Ufs2Abbild") -> None:
        with mock.patch.object(ub, "journal_entfernen", side_effect=PermissionError(13, "gesperrt")):
            with self.assertRaises(PermissionError):
                a.speichern()

    def test_zurueckgenommene_aenderung_wird_vollstaendig_geschrieben(self) -> None:
        for fall in ("datei", "ordner"):
            with self.subTest(fall=fall):
                bild = self.bild()
                quelle = self.datei("neu.bin", _inh(50000, 9))
                a = ub.Ufs2Abbild(bild)
                try:
                    if fall == "datei":
                        a.hinzufuegen("neu.bin", quelle)
                    else:
                        a.ordner_anlegen("neu")
                    self._speichern_journal_bleibt(a)
                    self.assertNotEqual([], self.reste(bild), "Vorbedingung: das Journal liegt noch")
                    a.loeschen("neu.bin" if fall == "datei" else "neu")
                    a.speichern()
                finally:
                    a.schliessen()
                self.assertEqual([], self.reste(bild))
                self.assertEqual(self.MODELL, _lesen_ufs2(bild))
                self.heil(bild)                                          # vorher: Fragmente und Inode belegt ohne Besitzer, Zaehler falsch

    def test_neue_datei_nach_dem_loeschen_einer_grossen(self) -> None:
        # Der Fehler zeigte sich, wenn ein Gruppenkopf nach "geloescht, neu gefuellt" wieder aussah wie vor dem Loeschen - der Editor
        # hielt ihn fuer ungeaendert, im Abbild stand aber "alles frei". Dazu eine Datei, die die erste Gruppe ganz fuellt.
        soll = {"eboot.bin": b"E" * 5000, "sce_sys/param.json": b"{}", "opfer.bin": _inh(1000, 6) * 9000}
        bild = self.bild("Test 4K/512", soll)
        zwei = self.datei("zwei.bin", _inh(40000, 10))
        a = ub.Ufs2Abbild(bild)
        try:
            self.assertGreater(a.ncg, 1, "Vorbedingung: mehrere Gruppen")
            self.assertEqual(0, struct.unpack_from("<i", a.cs, 4)[0], "Vorbedingung: die erste Gruppe ist voll")
            a.loeschen("opfer.bin")
            self._speichern_journal_bleibt(a)
            groesse = a.freie_bytes() - 40 * a.bs                         # fuellt die erste Gruppe wieder ganz
            a.hinzufuegen("neu.bin", self.datei("neu.bin", _inh(1000, 9) * (groesse // 1000)))
            a.speichern()
        finally:
            a.schliessen()
        del soll["opfer.bin"]
        soll["neu.bin"] = _inh(1000, 9) * (groesse // 1000)
        self.assertEqual(soll, _lesen_ufs2(bild))
        self.heil(bild)                                                  # vorher: Fragmente von neu.bin standen als frei in der Karte
        with ub.Ufs2Abbild(bild) as b:                                   # ... und die naechste Sitzung vergab sie noch einmal
            b.hinzufuegen("zwei.bin", zwei)
            b.speichern()
        soll["zwei.bin"] = _inh(40000, 10)
        self.assertEqual(soll, _lesen_ufs2(bild))
        self.heil(bild)

    def test_nach_dem_fehler_noch_einmal_anwenden_oder_schliessen(self) -> None:
        for fall in ("noch einmal anwenden", "die Sperre bleibt", "nur schliessen"):
            with self.subTest(fall=fall):
                bild = self.bild()
                quelle = self.datei("neu.bin", _inh(50000, 9))
                a = ub.Ufs2Abbild(bild)
                try:
                    a.hinzufuegen("neu.bin", quelle)
                    self._speichern_journal_bleibt(a)
                    geschrieben = Path(bild).read_bytes()
                    # Der Stand im Speicher ist der geschriebene: Die Gruppen sind neu von der Platte, nichts ist mehr vorgemerkt.
                    self.assertEqual({}, a._cg)
                    self.assertEqual([], a._stellen())
                    self.assertIn("neu.bin", [name for name, _ordner, _groesse in a.auflisten("")])
                    if fall == "noch einmal anwenden":
                        a.speichern()                                    # nichts mehr zu schreiben - aber das Journal geht weg
                        self.assertEqual([], self.reste(bild))
                    elif fall == "die Sperre bleibt":
                        self._speichern_journal_bleibt(a)                # meldet den Fehler erneut, statt Erfolg zu melden
                        self.assertNotEqual([], self.reste(bild))
                finally:
                    a.schliessen()
                self.assertEqual(geschrieben, Path(bild).read_bytes())
                # Liegt das Journal beim naechsten Oeffnen noch, wird der als gescheitert gemeldete Lauf zurueckgenommen (wie bisher).
                with ub.Ufs2Abbild(bild) as b:
                    self.assertEqual([], b.pruefen())
                self.assertEqual([], self.reste(bild))
                soll = dict(self.MODELL)
                if fall == "noch einmal anwenden":
                    soll["neu.bin"] = _inh(50000, 9)
                self.assertEqual(soll, _lesen_ufs2(bild))


class PfsJournalBleibtLiegenTests(unittest.TestCase):
    """R3 am PFS-Editor: Nach vollstaendigem Schreiben gilt der geschriebene Stand - auch wenn das Journal nicht weggeht."""

    MODELL = {"eboot.bin": b"\x7fELF" + bytes(2000), "sce_sys/param.json": b'{"titleId":"PPSA04263"}',
              "data/a.bin": _inh(300000, 2), "data/b.bin": _inh(300000, 3)}

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp2212_editoren2_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def bild(self) -> str:
        ziel = os.path.join(self.tmp, "t.ffpfs")
        ast.ffpfs_schreiben([(rel, len(d), (lambda d=d: iter([d]))) for rel, d in self.MODELL.items()], ziel, block_size=65536)
        return ziel

    def reste(self, bild: str) -> "list[str]":
        return [p for p in os.listdir(self.tmp) if p.startswith(os.path.basename(bild) + ".")]

    @staticmethod
    def lesen(pfad: str) -> "dict[str, bytes]":
        with sb.PfsBaum(pfad) as baum:
            return {d.rel: b"".join(d.lesen()) for d in baum.dateien()}

    def _speichern_journal_bleibt(self, a: "pb.PfsAbbild") -> None:
        with mock.patch.object(pb, "journal_entfernen", side_effect=PermissionError(13, "gesperrt")):
            with self.assertRaises(PermissionError):
                a.speichern()

    def test_zweiter_fehler_in_derselben_sitzung_kuerzt_das_abbild_nicht(self) -> None:
        bild = self.bild()
        soll = dict(self.MODELL, **{"data/neu.bin": _inh(200000, 9)})
        echt = pb.PfsAbbild._daten_schreiben

        def schreiben_und_scheitern(selbst: "pb.PfsAbbild", knoten: object) -> None:
            echt(selbst, knoten)
            raise OSError(28, "kein Platz mehr")

        a = pb.PfsAbbild(bild)
        try:
            a.hinzufuegen("data/neu.bin", self.datei("neu.bin", soll["data/neu.bin"]))
            vorher = os.path.getsize(bild)
            self._speichern_journal_bleibt(a)                            # alles geschrieben, das Abbild ist gewachsen
            laenge = os.path.getsize(bild)
            self.assertGreater(laenge, vorher, "Vorbedingung: neue Inhalte kommen hinten an")
            a.hinzufuegen("data/zwei.bin", self.datei("zwei.bin", _inh(900000, 10)))
            with mock.patch.object(pb.PfsAbbild, "_daten_schreiben", schreiben_und_scheitern):
                with self.assertRaises(OSError):
                    a.speichern()                                        # scheitert mitten im Schreiben: Journal zurueck
        finally:
            a.schliessen()
        self.assertEqual(laenge, os.path.getsize(bild), "zurueck auf den Stand nach dem ersten Speichern - nicht auf die Laenge davor")
        self.assertEqual([], self.reste(bild))
        with pb.PfsAbbild(bild) as b:
            self.assertEqual([], b.pruefen())
        self.assertEqual(soll, self.lesen(bild))

    def test_zweimal_gesperrt_und_geschlossen_bleibt_das_abbild_ganz(self) -> None:
        # Gemessen: Hielt die Sperre an und drueckte der Anwender noch einmal "Anwenden", schrieb der zweite Lauf ein Journal mit der
        # Laenge von vor dem ERSTEN Lauf. Das naechste Oeffnen kuerzte das gewachsene Abbild darauf: "Abbild abgeschnitten".
        bild = self.bild()
        a = pb.PfsAbbild(bild)
        try:
            a.hinzufuegen("data/neu.bin", self.datei("neu.bin", _inh(200000, 9)))
            vorher = os.path.getsize(bild)
            self._speichern_journal_bleibt(a)
            self.assertGreater(os.path.getsize(bild), vorher, "Vorbedingung: das Abbild ist gewachsen")
            self._speichern_journal_bleibt(a)                            # die Sperre haelt an
        finally:
            a.schliessen()
        with pb.PfsAbbild(bild) as b:                                    # nimmt den als gescheitert gemeldeten Lauf zurueck
            self.assertEqual([], b.pruefen())
        self.assertEqual([], self.reste(bild))
        self.assertEqual(vorher, os.path.getsize(bild))
        self.assertEqual(self.MODELL, self.lesen(bild))

    def test_nach_dem_fehler_noch_einmal_anwenden_oder_schliessen(self) -> None:
        for fall in ("noch einmal anwenden", "die Sperre bleibt", "nur schliessen"):
            with self.subTest(fall=fall):
                bild = self.bild()
                a = pb.PfsAbbild(bild)
                try:
                    a.hinzufuegen("data/neu.bin", self.datei("neu.bin", _inh(200000, 9)))
                    self._speichern_journal_bleibt(a)
                    geschrieben = Path(bild).read_bytes()
                    # Der Stand im Speicher ist der geschriebene: nichts ist mehr vorgemerkt, die Laenge ist die der Datei.
                    self.assertFalse(a._geaendert)
                    self.assertEqual(len(geschrieben), a._laenge_platte)
                    if fall == "noch einmal anwenden":
                        a.speichern()                                    # nichts mehr zu schreiben - aber das Journal geht weg
                        self.assertEqual([], self.reste(bild))
                    elif fall == "die Sperre bleibt":
                        self._speichern_journal_bleibt(a)                # meldet den Fehler erneut, statt Erfolg zu melden
                        self.assertNotEqual([], self.reste(bild))
                finally:
                    a.schliessen()
                self.assertEqual(geschrieben, Path(bild).read_bytes())
                # Liegt das Journal beim naechsten Oeffnen noch, wird der als gescheitert gemeldete Lauf zurueckgenommen (wie bisher).
                with pb.PfsAbbild(bild) as b:
                    self.assertEqual([], b.pruefen())
                self.assertEqual([], self.reste(bild))
                soll = dict(self.MODELL)
                if fall == "noch einmal anwenden":
                    soll["data/neu.bin"] = _inh(200000, 9)
                self.assertEqual(soll, self.lesen(bild))


# ======================================================================================================================
# R4: Speicher der Pruefung vor dem Schreiben
# ======================================================================================================================
class _Kopf(bytearray):
    """Ein gelesener Gruppenkopf, auf den sich schwach verweisen laesst (``bytes`` kann das nicht)."""


class Ufs2PruefungSpeicherTests(_Ufs2):
    """R4: ``_belegung_pruefen`` behaelt je Gruppe nur die beiden Karten, nicht den ganzen Kopf."""

    def test_gruppenkoepfe_bleiben_nicht_im_speicher(self) -> None:
        bild = self.bild("Test 4K/512", {"eboot.bin": b"E" * 5000, "sce_sys/param.json": b"{}", "gross.bin": _inh(1000, 5) * 16000})
        with ub.Ufs2Abbild(bild) as a:
            self.assertGreaterEqual(a.ncg, 3, "Vorbedingung: mehrere Gruppen")
            koepfe = {(cg * a.fpg + a.cblkno) * a.fs for cg in range(a.ncg)}
            echt = a._lesen
            verweise: "list[weakref.ref]" = []
            zugleich: "list[int]" = []

            def lesen(offset: int, laenge: int) -> "bytes | bytearray":
                daten = echt(offset, laenge)
                if offset in koepfe and laenge == a.cgsize:
                    daten = _Kopf(daten)
                    verweise.append(weakref.ref(daten))
                    zugleich.append(sum(1 for v in verweise if v() is not None))
                return daten

            with mock.patch.object(a, "_lesen", lesen):
                a._belegung_pruefen()
            self.assertGreaterEqual(len(verweise), 3, "Vorbedingung: mehrere Koepfe kamen von der Platte")
            self.assertEqual(1, max(zugleich), "nie mehr als ein ganzer Gruppenkopf zugleich")
