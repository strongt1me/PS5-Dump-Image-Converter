# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026 - "Abbild bearbeiten", direkt aendern (``exfat_bearbeiten``, ``ufs2_bearbeiten``).

Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an. Die Abbilder sind klein (exFAT mit 4-KiB-Clustern,
UFS2 4 KiB/512 Bytes und die beiden Profile des Programms) und liegen in einem Zwischenordner.

exFAT nach einem gescheiterten Speichern
* E1  FAT- und Bitmap-Stellen eines gescheiterten Speicherns bleiben nicht im Plan (Datei gekuerzt, Cluster verloren)

Pruefung vor dem ersten Schreiben
* E2  exFAT: benutzter Cluster frei in der Bitmap, Cluster in zwei Ketten - ``speichern`` lehnt ab, nichts ist geschrieben
* U2  UFS2: benutztes Fragment/benutzter Inode frei in der Karte, Block in zwei Dateien - ``speichern`` lehnt ab
* S2  Kein falscher Alarm: heile Abbilder aller Bauformen, harter Verweis, symbolischer Verweis, verlorener Platz, schiefe Zaehler

UFS2: Grenzen beim Oeffnen
* G1  Gruppenkopf mit unbrauchbaren Offsets/Zaehlern endet beim Oeffnen (vorher Haenger, IndexError oder ein zerstoertes Abbild)
* G2  ``cg_initediblk`` = 0 lehnt nicht ab und loescht keinen benutzten Inode
* G3  Superblock: Summenfeld zu gross oder am Dateianfang, Gruppenkopf ohne Laenge
* G4  Ein in den Dateidaten abgeschnittenes Abbild wird nicht bearbeitet (fehlt nur freier Platz, bleibt es bearbeitbar)
* G5  Ein Gruppenkopf, der durch die Aenderung unbrauchbar wuerde, faellt vor dem Schreiben auf

Journal
* J1  Das Journal geht erst weg, wenn sich das Geschriebene wieder lesen laesst (exFAT und UFS2)

UFS2, Kleinigkeiten
* L1  Eine beim Vormerken leere Quelle wird beim Speichern nachgeprueft
* L2  ``freie_bytes`` zaehlt nur ganze Bloecke (lose Fragmente kann ``hinzufuegen`` nicht vergeben)

Texte
* T1  Die sechs neuen Ablehnungen stehen in fuenf Sprachen in ``i18n`` und kommen im Fenster uebersetzt an
"""
from __future__ import annotations

import os
import random
import shutil
import string
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))
sys.path.insert(1, str(PROJEKT / "MkPFS-1.1.0"))

from mkpfs.exfat_writer import iter_exfat_image_liste            # noqa: E402

from ps5_validator.ui import abbild_bearbeiten_fenster as fz     # noqa: E402
from ps5_validator.utils import abbild_journal as aj             # noqa: E402
from ps5_validator.utils import exfat_bearbeiten as eb           # noqa: E402
from ps5_validator.utils import spielbaum as sb                  # noqa: E402
from ps5_validator.utils import ufs2_bearbeiten as ub            # noqa: E402
from ps5_validator.utils import ufs2_schreiber as us             # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES, translate  # noqa: E402

CL = 4096
SB = ub.SUPERBLOCK_OFFSET
NEUE_KENNUNGEN = ("direkt.exfat.cluster_doppelt", "direkt.exfat.cluster_frei_benutzt", "direkt.ufs2.fragment_doppelt",
                  "direkt.ufs2.fragment_frei_benutzt", "direkt.ufs2.inode_frei_benutzt", "direkt.ufs2.cg_unplausibel")


def _inh(n: int, saat: int) -> bytes:
    return random.Random(saat).randbytes(n)


def _exfat_bytes(dateien: "dict[str, bytes]", cluster: int = CL) -> bytes:
    return b"".join(iter_exfat_image_liste([(rel, len(d), lambda d=d: iter([d])) for rel, d in dateien.items()],
                                           cluster_size=cluster))


#: Die Bauformen: die beiden Profile des Programms und das kleine aus ``tests/test_ufs2_bearbeiten.py`` (dort Byte fuer Byte gegen
#: ``UFS2Tool newfs -D`` geprueft), dazu dieselben Groessen mit den Vorgaben des Schreibers (andere Inode-Dichte und Reserve).
PROFILE = {
    "Programm 64K/64K": us.Ufs2Profil(65536, 65536, 4096, 0, 262144),
    "Programm 32K/4K": us.Ufs2Profil(32768, 4096, 4096, 8, 0),
    "Test 4K/512": us.Ufs2Profil(4096, 512, 512, 8, 4096),
    "64K/64K": us.Ufs2Profil(block_size=65536, fragment_size=65536, sector_size=512),
    "32K/4K": us.Ufs2Profil(block_size=32768, fragment_size=4096, sector_size=512),
    "4K/512": us.Ufs2Profil(block_size=4096, fragment_size=512, sector_size=512),
}


def _ufs2_schreiben(ziel: str, dateien: "dict[str, bytes]", profil: str = "4K/512") -> None:
    eintraege = [(rel, len(d), (lambda d=d: iter([d]))) for rel, d in dateien.items()]
    us.planen(eintraege, [], profil=PROFILE[profil], zeit=1700000000, fs_id=(1, 2)).schreiben(ziel)


def _lesen_exfat(pfad: str) -> "dict[str, bytes]":
    with sb.ExfatBaum(pfad) as baum:
        return {d.rel: b"".join(d.lesen()) for d in baum.dateien()}


def _lesen_ufs2(pfad: str) -> "dict[str, bytes]":
    with sb.Ufs2Baum(pfad) as baum:
        return {d.rel: b"".join(d.lesen()) for d in baum.dateien()}


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp2212_editoren_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def reste(self, bild: str) -> "list[str]":
        return [p for p in os.listdir(self.tmp) if p.startswith(os.path.basename(bild) + ".")]


# ======================================================================================================================
# exFAT
# ======================================================================================================================
class _Exfat(_Ordner):
    MODELL = {"eboot.bin": _inh(30000, 1), "sce_sys/param.json": b"{}", "a.bin": _inh(10 * CL, 2), "b.bin": _inh(3 * CL, 3),
              "opfer.bin": _inh(12 * CL, 4), "d/tief.bin": _inh(9000, 5)}
    _UR: "dict[int, bytes]" = {}

    def bild(self, cluster: int = CL, frei: bool = True) -> str:
        """Ein frisches Abbild; mit ``frei`` sind die Cluster von ``weg.bin`` frei (MkPFS baut ohne freien Cluster)."""
        schluessel = cluster * 2 + int(frei)
        if schluessel not in self._UR:
            pfad = self.datei("ur.exfat", _exfat_bytes(dict(self.MODELL, **{"weg.bin": _inh(20 * cluster, 9)}) if frei else self.MODELL,
                                                       cluster))
            if frei:
                with eb.ExfatAbbild(pfad) as a:
                    a.loeschen("weg.bin")
                    a.speichern()
            type(self)._UR[schluessel] = Path(pfad).read_bytes()
            os.remove(pfad)
        return self.datei("t.exfat", self._UR[schluessel])

    def kette(self, bild: str, name: str) -> "tuple[list[int], int, int]":
        """``(Cluster der Datei in der Wurzel, Offset der Bitmap, Offset der FAT)`` in der Abbilddatei."""
        with eb.ExfatAbbild(bild) as a:
            satz = a._finde(a._wurzel, name)
            return a._inhalt_kette(satz), a._cluster_offset(a.bitmap_kette[0]), a.fat_sektor * a.sektor

    def bitmap_frei_nennen(self, bild: str, name: str) -> None:
        kette, bitmap, _fat = self.kette(bild, name)
        with open(bild, "r+b") as fh:
            for c in kette:
                fh.seek(bitmap + ((c - 2) >> 3))
                wert = fh.read(1)[0]
                fh.seek(bitmap + ((c - 2) >> 3))
                fh.write(bytes([wert & ~(1 << ((c - 2) & 7)) & 0xFF]))


class ExfatNachFehlschlagTests(_Exfat):
    """E1: Nach einem gescheiterten Speichern darf nichts Veraltetes aus dem ersten Versuch ins Abbild kommen."""

    def _scheitern(self, a: "eb.ExfatAbbild", quelle: str) -> None:
        with open(quelle, "ab") as fh:
            fh.write(b"mehr")                                               # die Quelle waechst noch
        with self.assertRaises(eb.ExfatBearbeitenFehler) as ctx:
            a.speichern()
        self.assertEqual("direkt.quelle_geaendert", ctx.exception.schluessel)

    def test_datei_bleibt_ganz_wenn_nach_dem_fehlschlag_anders_ersetzt_wird(self) -> None:
        bild = self.bild(frei=False)
        neu = _inh(10 * CL, 7)                                              # so viele Cluster wie a.bin vorher
        a = eb.ExfatAbbild(bild)
        try:
            a.ersetzen("a.bin", self.datei("s1.bin", _inh(5 * CL, 6)))
            self._scheitern(a, os.path.join(self.tmp, "s1.bin"))
            a.ersetzen("a.bin", self.datei("s2.bin", neu))
            a.speichern()
        finally:
            a.schliessen()
        self.assertEqual(dict(self.MODELL, **{"a.bin": neu}), _lesen_exfat(bild))
        with eb.ExfatAbbild(bild) as a:
            self.assertEqual([], a.pruefen())

    def test_kein_cluster_geht_verloren_wenn_die_neue_datei_wieder_entfernt_wird(self) -> None:
        bild = self.bild()
        with eb.ExfatAbbild(bild) as a:
            frei = a.freie_cluster()
        a = eb.ExfatAbbild(bild)
        try:
            a.hinzufuegen("neu.bin", self.datei("s1.bin", _inh(4 * CL, 6)))
            self._scheitern(a, os.path.join(self.tmp, "s1.bin"))
            a.loeschen("neu.bin")
            a.umbenennen("b.bin", "c.bin")
            a.speichern()
        finally:
            a.schliessen()
        erwartet = dict(self.MODELL)
        erwartet["c.bin"] = erwartet.pop("b.bin")
        self.assertEqual(erwartet, _lesen_exfat(bild))
        with eb.ExfatAbbild(bild) as a:
            self.assertEqual([], a.pruefen())
            self.assertEqual(frei, a.freie_cluster())

    def test_fat_und_bitmap_stehen_nach_dem_fehlschlag_nicht_im_plan(self) -> None:
        bild = self.bild()
        a = eb.ExfatAbbild(bild)
        try:
            a.hinzufuegen("neu.bin", self.datei("s1.bin", _inh(4 * CL, 6)))
            self._scheitern(a, os.path.join(self.tmp, "s1.bin"))
            def fremd() -> "list[int]":
                return [o for o, _d in a._plan.stellen if a._cluster_von_offset(o) < 2 or a._cluster_von_offset(o) in a.bitmap_kette]
            self.assertEqual([], fremd(), "nur Verzeichnisstellen bleiben geplant - FAT und Bitmap kommen bei jedem Speichern frisch")
            # Auch wenn schon das Anhaengen scheitert: Die FAT ist verglichen und angehaengt, die Bitmap laesst sich nicht lesen.
            with mock.patch.object(a, "_roh_lesen", side_effect=OSError("gestellt: Lesefehler")):
                with self.assertRaises(OSError):
                    a.speichern()
            self.assertEqual([], fremd())
        finally:
            a.schliessen()
        self.assertEqual(self.MODELL, _lesen_exfat(bild))


class ExfatBelegungTests(_Exfat):
    """E2: Widerspricht die Belegung den Eintraegen, schreibt ``speichern`` nichts."""

    def _abgelehnt(self, bild: str, aendern, kennung: str) -> "aj.DirektFehler":
        vorher = Path(bild).read_bytes()
        a = eb.ExfatAbbild(bild)
        try:
            aendern(a)
            with self.assertRaises(eb.ExfatBearbeitenFehler) as ctx:
                a.speichern()
        finally:
            a.schliessen()
        self.assertEqual(kennung, ctx.exception.schluessel)
        self.assertEqual(vorher, Path(bild).read_bytes(), "nichts geschrieben")
        self.assertEqual([], self.reste(bild), "kein Journal bleibt liegen")
        return ctx.exception

    def test_bitmap_nennt_benutzte_cluster_frei(self) -> None:
        bild = self.bild()
        self.bitmap_frei_nennen(bild, "opfer.bin")
        self.assertEqual(self.MODELL, _lesen_exfat(bild), "Vorbedingung: Leser brauchen die Bitmap nicht - das Abbild liest sich richtig")
        kette, _b, _f = self.kette(bild, "opfer.bin")
        exc = self._abgelehnt(bild, lambda a: a.umbenennen("b.bin", "c.bin"), "direkt.exfat.cluster_frei_benutzt")
        self.assertEqual({"cluster": kette[0]}, exc.werte)

    def test_neue_datei_kommt_nicht_in_die_cluster_einer_vorhandenen(self) -> None:
        bild = self.bild()
        self.bitmap_frei_nennen(bild, "opfer.bin")
        quelle = self.datei("neu.bin", _inh(10 * CL, 8))
        a = eb.ExfatAbbild(bild)
        try:
            a.hinzufuegen("neu.bin", quelle)                                # bekommt die "freien" Cluster von opfer.bin
            with self.assertRaises(eb.ExfatBearbeitenFehler) as ctx:
                a.speichern()
        finally:
            a.schliessen()
        self.assertIn(ctx.exception.schluessel, ("direkt.exfat.cluster_doppelt", "direkt.exfat.cluster_frei_benutzt"))
        self.assertEqual(self.MODELL, _lesen_exfat(bild), "opfer.bin ist unversehrt")
        self.assertEqual([], self.reste(bild))

    def test_cluster_in_zwei_ketten(self) -> None:
        bild = self.bild()
        kette_b, _bitmap, fat = self.kette(bild, "b.bin")
        kette_o, _bitmap, _fat = self.kette(bild, "opfer.bin")
        with open(bild, "r+b") as fh:                                       # die Kette von b.bin laeuft in opfer.bin weiter
            fh.seek(fat + kette_b[-1] * 4)
            fh.write(struct.pack("<I", kette_o[0]))
        self.assertEqual(self.MODELL, _lesen_exfat(bild), "Vorbedingung: gelesen wird nach der Laenge - das Abbild liest sich richtig")
        exc = self._abgelehnt(bild, lambda a: a.umbenennen("d/tief.bin", "anders.bin"), "direkt.exfat.cluster_doppelt")
        self.assertEqual(kette_o[0], exc.werte["cluster"])

    def test_verlorener_platz_lehnt_nicht_ab(self) -> None:
        """Belegt in der Bitmap, aber ohne Eintrag: schadet beim Aendern nicht - kein Grund, das Speichern zu verweigern."""
        bild = self.bild()
        with eb.ExfatAbbild(bild) as a:
            frei = next(iter(a._freie()))
            bitmap = a._cluster_offset(a.bitmap_kette[0])
        with open(bild, "r+b") as fh:
            fh.seek(bitmap + ((frei - 2) >> 3))
            wert = fh.read(1)[0]
            fh.seek(bitmap + ((frei - 2) >> 3))
            fh.write(bytes([wert | (1 << ((frei - 2) & 7))]))
        neu = _inh(3 * CL + 5, 8)
        with eb.ExfatAbbild(bild) as a:
            a._belegung_pruefen()
            a.hinzufuegen("d/neu.bin", self.datei("neu.bin", neu))
            a.speichern()
        self.assertEqual(dict(self.MODELL, **{"d/neu.bin": neu}), _lesen_exfat(bild))

    def test_heile_abbilder_und_geplante_aenderungen_schweigen(self) -> None:
        for cluster in (512, 4096, 65536):
            with self.subTest(cluster=cluster):
                bild = self.bild(cluster)
                neu = _inh(2 * cluster + 7, 8)
                with eb.ExfatAbbild(bild) as a:
                    a._belegung_pruefen()                                   # geladener Stand
                    a.ordner_anlegen("d/neuer Ordner")
                    a.hinzufuegen("d/neuer Ordner/neu.bin", self.datei("neu.bin", neu))
                    a.ersetzen("a.bin", self.datei("leer.bin", b""))
                    a.loeschen("opfer.bin")
                    a.umbenennen("d", "D2")
                    a._belegung_pruefen()                                   # geplanter Stand
                    a.speichern()
                    a._belegung_pruefen()                                   # nach dem Speichern
                    self.assertEqual([], a.pruefen())
                erwartet = {"eboot.bin": self.MODELL["eboot.bin"], "sce_sys/param.json": b"{}", "a.bin": b"", "b.bin": self.MODELL["b.bin"],
                            "D2/tief.bin": self.MODELL["d/tief.bin"], "D2/neuer Ordner/neu.bin": neu}
                self.assertEqual(erwartet, _lesen_exfat(bild))


class ExfatJournalTests(_Exfat):
    """J1: Laesst sich die Wurzel nach dem Schreiben nicht lesen, nimmt ``speichern`` alles zurueck."""

    def test_unlesbare_wurzel_nach_dem_schreiben_wird_zurueckgenommen(self) -> None:
        bild = self.bild()
        a = eb.ExfatAbbild(bild)
        try:
            a.hinzufuegen("neu.bin", self.datei("neu.bin", _inh(2 * CL, 8)))
            erster = a._wurzel.saetze[0].anfang                              # gestellt: der erste Eintrag bekommt 0 Folgeeintraege
            a._plan.schreiben(a._cluster_offset(a._wurzel.cluster[erster // CL]) + erster % CL + 1, b"\x00")
            with self.assertRaises(eb.ExfatBearbeitenFehler):
                a.speichern()
        finally:
            a.schliessen()
        self.assertEqual(self.MODELL, _lesen_exfat(bild), "das Abbild ist wieder wie vorher")
        self.assertEqual([], self.reste(bild))
        with eb.ExfatAbbild(bild) as a:
            self.assertEqual([], a.pruefen())


# ======================================================================================================================
# UFS2
# ======================================================================================================================
class _Ufs2(_Ordner):
    MODELL = {"eboot.bin": _inh(20000, 1), "sce_sys/param.json": b"{}", "opfer.bin": _inh(5 * 4096, 2), "d1/x.bin": _inh(70000, 3),
              "d1/d2/y.bin": _inh(100, 4)}
    _UR: "dict[str, bytes]" = {}

    def bild(self, profil: str = "4K/512") -> str:
        if profil not in self._UR:
            pfad = os.path.join(self.tmp, "ur.ffpkg")
            _ufs2_schreiben(pfad, self.MODELL, profil)
            type(self)._UR[profil] = Path(pfad).read_bytes()
            os.remove(pfad)
        return self.datei("t.ffpkg", self._UR[profil])

    def lage(self, bild: str) -> "dict[str, int]":
        """Offsets in der Abbilddatei: Gruppenkopf 0 (``cg``) und seine Felder, dazu Groessen aus dem Superblock."""
        with ub.Ufs2Abbild(bild) as a:
            cg = a.cblkno * a.fs
            kopf = a._cg_kopf(0)
            return {"cg": cg, "fs": a.fs, "bs": a.bs, "fpg": a.fpg, "ipg": a.ipg, "ncg": a.ncg,
                    "iusedoff": a._cg_feld(kopf, 0x5C), "freeoff": a._cg_feld(kopf, 0x60), "clustersumoff": a._cg_feld(kopf, 0x68),
                    "clusteroff": a._cg_feld(kopf, 0x6C), "nclusterblks": a._cg_feld(kopf, 0x70), "ndblk": a._cg_feld(kopf, 0x14),
                    "ndir": a._cg_feld(kopf, 0x18)}

    def datei_lage(self, bild: str, rel: str) -> "tuple[int, list[int]]":
        """``(Inode, Datenbloecke)`` einer Datei."""
        with ub.Ufs2Abbild(bild) as a:
            _v, e = a._holen(rel)
            return e.ino, a._bloecke(a._inode(e.ino))[0]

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

    def abgelehnt(self, bild: str, aendern, kennung: str) -> "aj.DirektFehler":
        vorher = Path(bild).read_bytes()
        a = ub.Ufs2Abbild(bild)
        try:
            aendern(a)
            with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                a.speichern()
        finally:
            a.schliessen()
        self.assertEqual(kennung, ctx.exception.schluessel)
        self.assertEqual(vorher, Path(bild).read_bytes(), "nichts geschrieben")
        self.assertEqual([], self.reste(bild), "kein Journal bleibt liegen")
        return ctx.exception


class Ufs2BelegungTests(_Ufs2):
    """U2: Widerspricht die Belegung den Dateien, schreibt ``speichern`` nichts."""

    def test_karte_nennt_einen_benutzten_block_frei(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        _ino, bloecke = self.datei_lage(bild, "opfer.bin")
        self.bit(bild, lage["cg"] + lage["freeoff"], bloecke[1], 8, True)
        self.assertEqual(self.MODELL, _lesen_ufs2(bild), "Vorbedingung: Leser brauchen die Karte nicht - das Abbild liest sich richtig")
        exc = self.abgelehnt(bild, lambda a: a.umbenennen("d1/x.bin", "z.bin"), "direkt.ufs2.fragment_frei_benutzt")
        self.assertEqual({"fragment": bloecke[1], "cg": 0}, exc.werte)

    def test_neue_datei_kommt_nicht_in_den_block_einer_vorhandenen(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        _ino, bloecke = self.datei_lage(bild, "opfer.bin")
        self.bit(bild, lage["cg"] + lage["freeoff"], bloecke[1], 8, True)
        quelle = self.datei("neu.bin", _inh(3 * 4096, 8))
        a = ub.Ufs2Abbild(bild)
        try:
            a.hinzufuegen("neu.bin", quelle)                                # bekommt den "freien" Block von opfer.bin
            with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                a.speichern()
        finally:
            a.schliessen()
        self.assertIn(ctx.exception.schluessel, ("direkt.ufs2.fragment_doppelt", "direkt.ufs2.fragment_frei_benutzt"))
        self.assertEqual(self.MODELL, _lesen_ufs2(bild), "opfer.bin ist unversehrt")
        self.assertEqual([], self.reste(bild))

    def test_block_in_zwei_dateien(self) -> None:
        bild = self.bild()
        ino_e, _bloecke = self.datei_lage(bild, "eboot.bin")
        _ino_o, bloecke_o = self.datei_lage(bild, "opfer.bin")
        with ub.Ufs2Abbild(bild) as a:
            inode = a._inode_offset(ino_e)
        self.feld(bild, inode + 0x70 + 8, bloecke_o[0], "<q")               # der zweite Block von eboot.bin zeigt in opfer.bin
        exc = self.abgelehnt(bild, lambda a: a.umbenennen("d1/x.bin", "z.bin"), "direkt.ufs2.fragment_doppelt")
        self.assertEqual(bloecke_o[0], exc.werte["fragment"])

    def test_karte_nennt_einen_benutzten_inode_frei(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        ino, _bloecke = self.datei_lage(bild, "opfer.bin")
        self.bit(bild, lage["cg"] + lage["iusedoff"], ino, 1, False)
        exc = self.abgelehnt(bild, lambda a: a.umbenennen("d1/x.bin", "z.bin"), "direkt.ufs2.inode_frei_benutzt")
        self.assertEqual({"nummer": ino, "pfad": "opfer.bin"}, exc.werte)

    def test_heile_abbilder_und_geplante_aenderungen_schweigen(self) -> None:
        for profil in PROFILE:
            with self.subTest(profil=profil):
                bild = self.bild(profil)
                neu = _inh(14 * PROFILE[profil].block_size + 5, 8)          # mit einem Zeigerblock
                with ub.Ufs2Abbild(bild) as a:
                    a._belegung_pruefen()                                   # geladener Stand
                    a.ordner_anlegen("d1/neuer Ordner")
                    a.hinzufuegen("d1/neuer Ordner/neu.bin", self.datei("neu.bin", neu))
                    a.hinzufuegen("klein.bin", self.datei("klein.bin", b"k" * 700))
                    a.ersetzen("eboot.bin", self.datei("leer.bin", b""))
                    a.loeschen("opfer.bin")
                    a.umbenennen("d1", "D2")
                    geladen = (len(a._inodes), len(a._verz), len(a._cg))
                    a._belegung_pruefen()                                   # geplanter Stand
                    self.assertEqual(geladen, (len(a._inodes), len(a._verz), len(a._cg)), "die Pruefung behaelt nichts im Speicher")
                    a.speichern()
                    a._belegung_pruefen()                                   # nach dem Speichern
                    self.assertEqual([], a.pruefen())
                erwartet = {"eboot.bin": b"", "sce_sys/param.json": b"{}", "klein.bin": b"k" * 700,
                            "D2/x.bin": self.MODELL["d1/x.bin"], "D2/d2/y.bin": self.MODELL["d1/d2/y.bin"], "D2/neuer Ordner/neu.bin": neu}
                self.assertEqual(erwartet, _lesen_ufs2(bild))

    def test_verweise_verlorener_platz_und_schiefe_zaehler_lehnen_nicht_ab(self) -> None:
        """Was es in einem gueltigen UFS2 gibt (zwei Namen fuer einen Inode, symbolischer Verweis) oder beim Aendern nicht schadet
        (belegt ohne Besitzer, ein Zaehler daneben), darf das Speichern nicht verweigern."""
        bild = self.bild()
        with ub.Ufs2Abbild(bild) as a:                                      # mit den Mitteln des Editors gebaut
            with a._transaktion():
                wurzel = a._verzeichnis("")
                _v, e = a._holen("d1/x.bin")
                a._eintrag_einfuegen(wurzel, "zweiter_name.bin", e.ino, ub.DT_REG)
                a._nlink_aendern(e.ino, +1)
                ziel = b"d1/x.bin"
                ino = a._inode_zuteilen(0, False)
                roh = a._neuer_inode(ino, ordner=False, nlink=1)
                struct.pack_into("<H", roh, 0, 0o120000 | 0o777)            # S_IFLNK, das Ziel steht im Zeigerbereich
                struct.pack_into("<Q", roh, 0x10, len(ziel))
                roh[0x70:0x70 + len(ziel)] = ziel
                a._eintrag_einfuegen(wurzel, "verweis", ino, 10)            # DT_LNK
                a._verzeichnis_planen(wurzel)
            a.speichern()
        lage = self.lage(bild)
        with ub.Ufs2Abbild(bild) as a:
            frei = next(f for f in range(lage["ndblk"] - 8, 0, -8) if all(a._frag_frei(f + i) for i in range(8)))
        self.bit(bild, lage["cg"] + lage["freeoff"], frei, 8, False)        # ein freier Block gilt als belegt: verlorener Platz
        with open(bild, "r+b") as fh:                                       # freie Bloecke laut Kopf: einer zu viel
            fh.seek(lage["cg"] + 0x1C)
            wert = struct.unpack("<i", fh.read(4))[0]
            fh.seek(lage["cg"] + 0x1C)
            fh.write(struct.pack("<i", wert + 1))
        neu = _inh(9000, 8)
        with ub.Ufs2Abbild(bild) as a:
            a._belegung_pruefen()
            a.hinzufuegen("d1/neu.bin", self.datei("neu.bin", neu))
            a.umbenennen("zweiter_name.bin", "dritter_name.bin")
            a.speichern()
        ist = _lesen_ufs2(bild)
        for rel, daten in dict(self.MODELL, **{"d1/neu.bin": neu, "dritter_name.bin": self.MODELL["d1/x.bin"]}).items():
            self.assertEqual(daten, ist.get(rel), rel)


class Ufs2GrenzenTests(_Ufs2):
    """G1-G5: Unbrauchbare Werte in Superblock und Gruppenkopf enden als Ablehnung - beim Oeffnen, spaetestens vor dem Schreiben."""

    def test_gruppenkopf_mit_unbrauchbaren_feldern_endet_beim_oeffnen(self) -> None:
        lage = self.lage(self.bild())
        ur = self._UR["4K/512"]
        cg = lage["cg"]
        faelle = [("cg_freeoff", 0x60, lage["iusedoff"]),                   # die Karten uebereinander
                  ("cg_clustersumoff", 0x60, lage["freeoff"] + 64),         # cg_freeoff verschoben: reicht in die Cluster-Summen
                  ("cg_freeoff", 0x60, 0x7FFFFFFF),
                  ("cg_freeoff", 0x60, lage["iusedoff"] - 200),             # vor den festen Feldern
                  ("cg_iusedoff", 0x5C, 0),
                  ("cg_iusedoff", 0x5C, 0x00100000),
                  ("cg_clusteroff", 0x6C, lage["freeoff"]),
                  ("cg_clusteroff", 0x6C, lage["iusedoff"]),
                  ("cg_clustersumoff", 0x68, lage["freeoff"]),
                  ("cg_clustersumoff", 0x68, 0x7FFFFFFF),
                  ("cg_nclusterblks", 0x70, lage["nclusterblks"] * 64),
                  ("cg_nclusterblks", 0x70, 0x7FFFFFFF),
                  ("cg_nclusterblks", 0x70, -1),
                  ("cg_ndblk", 0x14, lage["ndblk"] * 2),
                  ("cg_ndblk", 0x14, -1),
                  ("cg_cs", 0x18, -1),
                  ("cg_cs", 0x1C, lage["fpg"]),
                  ("cg_cs", 0x20, lage["ipg"] + 1),
                  ("cg_cs", 0x24, lage["fpg"] + 1)]
        for feld, offset, wert in faelle:
            with self.subTest(feld=feld, wert=wert):
                bild = self.datei("t.ffpkg", ur)
                self.feld(bild, cg + offset, wert)
                with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                    ub.Ufs2Abbild(bild).schliessen()
                self.assertEqual("direkt.ufs2.cg_unplausibel", ctx.exception.schluessel)
                self.assertEqual({"cg": 0, "feld": feld}, ctx.exception.werte)

    def test_auch_die_letzte_gruppe_wird_beim_oeffnen_geprueft(self) -> None:
        bild = self.bild()
        lage = self.lage(bild)
        self.assertGreater(lage["ncg"], 1, "Vorbedingung: mehrere Gruppen")
        letzte = lage["ncg"] - 1
        self.feld(bild, (letzte * lage["fpg"]) * lage["fs"] + lage["cg"] + 0x60, lage["iusedoff"])
        with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
            ub.Ufs2Abbild(bild).schliessen()
        self.assertEqual({"cg": letzte, "feld": "cg_freeoff"}, ctx.exception.werte)

    def test_cg_initediblk_lehnt_nicht_ab_und_loescht_keinen_benutzten_inode(self) -> None:
        for wert in (0, 1, -1, 0x00100000):
            with self.subTest(initediblk=wert):
                bild = self.bild()
                self.feld(bild, self.lage(bild)["cg"] + 0x78, wert)
                neu = _inh(9000, 8)
                with ub.Ufs2Abbild(bild) as a:
                    a.hinzufuegen("neu.bin", self.datei("neu.bin", neu))
                    a.ordner_anlegen("neuer Ordner")
                    a.speichern()
                self.assertEqual(dict(self.MODELL, **{"neu.bin": neu}), _lesen_ufs2(bild))

    def test_superblock_summenfeld_und_gruppenkopf(self) -> None:
        self.bild()
        ur = self._UR["4K/512"]
        for name, offset, fmt, wert in (("fs_cssize zu gross", 0x9C, "<i", 1 << 20), ("fs_cssize zu klein", 0x9C, "<i", 1),
                                        ("fs_csaddr am Dateianfang", 0x448, "<q", 0), ("fs_cgsize ohne Laenge", 0xA0, "<i", 0),
                                        ("fs_cgsize groesser als ein Block", 0xA0, "<i", 1 << 20),
                                        ("fs_size passt nicht zu ncg", 0x438, "<q", 1)):
            with self.subTest(fall=name):
                bild = self.datei("t.ffpkg", ur)
                self.feld(bild, SB + offset, wert, fmt)
                with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                    ub.Ufs2Abbild(bild).schliessen()
                self.assertEqual("direkt.ufs2.superblock_unplausibel", ctx.exception.schluessel)

    def test_abgeschnittenes_abbild_wird_nicht_bearbeitet(self) -> None:
        # Eine Gruppe, die letzte Datei liegt hinten: so trifft der Schnitt Dateidaten, kein Gruppenkopf fehlt.
        modell = {"eboot.bin": _inh(20000, 1), "sce_sys/param.json": b"{}", "zz_letzte.bin": _inh(40 * 65536 + 77, 9)}
        ur = os.path.join(self.tmp, "ur.ffpkg")
        _ufs2_schreiben(ur, modell, "64K/64K")
        with ub.Ufs2Abbild(ur) as a:
            self.assertEqual(1, a.ncg, "Vorbedingung: eine Gruppe")
            _v, e = a._holen("zz_letzte.bin")
            bloecke = a._bloecke(a._inode(e.ino))[0]
            ende_daten = (max(bloecke) + 1) * a.fs
        # (a) Fehlt nur freier Platz am Ende, bleibt das Abbild bearbeitbar.
        bild = self.datei("frei_fehlt.ffpkg", Path(ur).read_bytes()[:ende_daten + 3 * 65536])
        with ub.Ufs2Abbild(bild) as a:
            a.umbenennen("eboot.bin", "boot.bin")
            a.speichern()
        self.assertEqual(modell["zz_letzte.bin"], _lesen_ufs2(bild)["zz_letzte.bin"])
        # (b) Fehlen Dateidaten, wird es abgelehnt - vorher schrieb speichern hinter das Ende, und die Datei las sich mit Nullen "ganz".
        bild = self.datei("daten_fehlen.ffpkg", Path(ur).read_bytes()[:bloecke[20] * 65536])
        groesse = os.path.getsize(bild)
        with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
            ub.Ufs2Abbild(bild).schliessen()
        self.assertEqual("direkt.ufs2.abgeschnitten", ctx.exception.schluessel)
        self.assertEqual({"offset": groesse}, ctx.exception.werte)
        self.assertEqual(groesse, os.path.getsize(bild))

    def test_ein_zaehler_der_unter_null_fiele_faellt_vor_dem_schreiben_auf(self) -> None:
        bild = self.bild()
        self.feld(bild, self.lage(bild)["cg"] + 0x18, 0)                    # cs_ndir = 0, obwohl es Ordner gibt
        exc = self.abgelehnt(bild, lambda a: a.loeschen("d1"), "direkt.ufs2.cg_unplausibel")
        self.assertEqual({"cg": 0, "feld": "cg_cs"}, exc.werte)


class Ufs2JournalTests(_Ufs2):
    """J1: Laesst sich das Abbild nach dem Schreiben nicht oeffnen, nimmt ``speichern`` alles zurueck."""

    def test_unlesbares_abbild_nach_dem_schreiben_wird_zurueckgenommen(self) -> None:
        bild = self.bild()
        a = ub.Ufs2Abbild(bild)
        try:
            a.hinzufuegen("neu.bin", self.datei("neu.bin", _inh(9000, 8)))
            echt = a._stellen

            def kaputt() -> "list[tuple[int, bytes]]":                      # gestellt: der Superblock verliert seine Kennung
                superblock = bytearray(a.sb)
                superblock[ub.MAGIC_OFFSET:ub.MAGIC_OFFSET + 4] = bytes(4)
                return [(o, n) for o, n in echt() if o != SB] + [(SB, bytes(superblock))]
            with mock.patch.object(a, "_stellen", kaputt):
                with self.assertRaises(ub.Ufs2BearbeitenFehler):
                    a.speichern()
        finally:
            a.schliessen()
        self.assertEqual(self.MODELL, _lesen_ufs2(bild), "das Abbild ist wieder wie vorher")
        self.assertEqual([], self.reste(bild))
        with ub.Ufs2Abbild(bild) as a:
            self.assertEqual([], a.pruefen())


class Ufs2KleinigkeitenTests(_Ufs2):
    def test_leere_quelle_wird_beim_speichern_nachgeprueft(self) -> None:
        """L1: Die Quelle ist beim Vormerken leer und beim Speichern gefuellt - bis dahin entstand ohne Meldung eine Datei mit 0 Bytes."""
        for fall in ("hinzufuegen", "ersetzen"):
            with self.subTest(fall=fall):
                bild = self.bild()
                quelle = self.datei("wird_noch_geschrieben.bin", b"")
                exc = self.abgelehnt(bild, lambda a: (a.hinzufuegen("neu.bin", quelle) if fall == "hinzufuegen"
                                                      else a.ersetzen("eboot.bin", quelle),
                                                      Path(quelle).write_bytes(_inh(50000, 9))), "direkt.quelle_geaendert")
                self.assertEqual({"pfad": quelle}, exc.werte)
                self.assertEqual(self.MODELL, _lesen_ufs2(bild))

    def test_leere_quelle_wird_auch_nachgeprueft_wenn_sich_im_abbild_kein_byte_aendert(self) -> None:
        """L1: Eine schon leere Datei, in derselben Sekunde noch einmal durch eine leere Quelle ersetzt - es gibt nichts zu schreiben,
        ``speichern`` kehrte vor jeder Pruefung zurueck (in den Zufallslaeufen einmal in 1200 Sitzungen)."""
        bild = self.bild()
        quelle = self.datei("wird_noch_geschrieben.bin", b"")
        with mock.patch.object(ub.time, "time", return_value=1800000000.0):
            with ub.Ufs2Abbild(bild) as a:
                a.ersetzen("eboot.bin", self.datei("leer.bin", b""))
                a.speichern()
            with ub.Ufs2Abbild(bild) as a:
                a.ersetzen("eboot.bin", quelle)
                self.assertEqual([], a._stellen(), "Vorbedingung: kein Byte des Abbilds aendert sich")
                Path(quelle).write_bytes(_inh(50000, 9))
                with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
                    a.speichern()
                self.assertEqual("direkt.quelle_geaendert", ctx.exception.schluessel)
                # Gegenprobe: Ist die Quelle beim Speichern noch leer, gibt es nichts zu tun - und danach nichts mehr nachzupruefen.
                Path(quelle).write_bytes(b"")
                a.speichern()
                self.assertEqual({}, a._plan.leer)
                Path(quelle).write_bytes(_inh(50000, 9))
                a.umbenennen("d1/x.bin", "z.bin")
                a.speichern()
        erwartet = dict(self.MODELL, **{"eboot.bin": b""})
        erwartet["d1/z.bin"] = erwartet.pop("d1/x.bin")
        self.assertEqual(erwartet, _lesen_ufs2(bild))

    def test_eine_zurueckgenommene_leere_datei_haelt_das_speichern_nicht_auf(self) -> None:
        bild = self.bild()
        leer = self.datei("leer.bin", b"")
        zweite = self.datei("zweite.bin", b"")
        neu = _inh(3000, 8)
        with ub.Ufs2Abbild(bild) as a:
            a.hinzufuegen("leer.bin", leer)
            a.loeschen("leer.bin")                                          # wieder herausgenommen
            a.ersetzen("eboot.bin", zweite)
            a.ersetzen("eboot.bin", self.datei("neu.bin", neu))             # doch mit Inhalt
            self.assertEqual({}, a._plan.leer)
            Path(leer).write_bytes(b"jetzt mit Inhalt")
            os.remove(zweite)
            with self.assertRaises(ub.Ufs2BearbeitenFehler):                # eine gescheiterte Aenderung laesst nichts vorgemerkt
                a.hinzufuegen("eboot.bin", leer)
            self.assertEqual({}, a._plan.leer)
            a.speichern()
        self.assertEqual(dict(self.MODELL, **{"eboot.bin": neu}), _lesen_ufs2(bild))

    def test_freie_bytes_zaehlt_nur_ganze_bloecke(self) -> None:
        """L2: Lose Fragmente vergibt ``hinzufuegen`` nicht - sie duerfen nicht als freier Platz gelten."""
        bild = self.bild()
        with ub.Ufs2Abbild(bild) as a:
            a.hinzufuegen("klein.bin", self.datei("klein.bin", b"k" * 100))  # belegt ein Fragment, sieben bleiben lose frei
            a.speichern()
            lose = sum(struct.unpack_from("<i", a.cs, cg * 16 + 12)[0] for cg in range(a.ncg))
            ganze = sum(struct.unpack_from("<i", a.cs, cg * 16 + 4)[0] for cg in range(a.ncg))
            self.assertGreaterEqual(lose, 7, "Vorbedingung: es gibt lose freie Fragmente")
            self.assertEqual(ganze * a.bs, a.freie_bytes())
            self.assertEqual(512, a.loeschen("klein.bin"), "loeschen meldet weiter alles Freigegebene, auch ein einzelnes Fragment")
            a.speichern()
            self.assertEqual([], a.pruefen())


# ======================================================================================================================
# Texte
# ======================================================================================================================
class TexteTests(_Exfat):
    """T1: Die neuen Ablehnungen in fuenf Sprachen."""

    @staticmethod
    def _platzhalter(text: str) -> "set[str]":
        return {feld for _t, feld, _s, _k in string.Formatter().parse(text) if feld}

    def test_neue_ablehnungen_in_fuenf_sprachen(self) -> None:
        for schluessel in NEUE_KENNUNGEN:
            with self.subTest(schluessel=schluessel):
                self.assertIn(schluessel, STRINGS)
                modul, kennung = (eb, schluessel[len(eb.PRAEFIX):]) if schluessel.startswith(eb.PRAEFIX) else (ub, schluessel[len(ub.PRAEFIX):])
                deutsch = modul.MELDUNGEN[kennung]
                self.assertEqual(deutsch, STRINGS[schluessel]["de"])
                for sprache in SUPPORTED_LANGUAGES:
                    text = STRINGS[schluessel].get(sprache, "")
                    self.assertTrue(text.strip(), sprache)
                    self.assertEqual(self._platzhalter(deutsch), self._platzhalter(text), sprache)
                    if sprache != "de":
                        self.assertNotEqual(deutsch, text, sprache)

    def test_ablehnung_kommt_im_fenster_uebersetzt_an(self) -> None:
        bild = self.bild()
        self.bitmap_frei_nennen(bild, "opfer.bin")
        with eb.ExfatAbbild(bild) as a:
            a.umbenennen("b.bin", "c.bin")
            with self.assertRaises(eb.ExfatBearbeitenFehler) as ctx:
                a.speichern()
        exc = ctx.exception
        self.assertEqual("direkt.exfat.cluster_frei_benutzt", exc.schluessel)
        self.assertEqual(STRINGS[exc.schluessel]["de"].format(**exc.werte), str(exc))
        for sprache in SUPPORTED_LANGUAGES:
            with self.subTest(sprache=sprache):
                self.assertEqual(STRINGS[exc.schluessel][sprache].format(**exc.werte),
                                 fz.fehlertext(exc, lambda s, **w: translate(sprache, s, **w)))
        self.assertIn("contradicts itself", fz.fehlertext(exc, lambda s, **w: translate("en", s, **w)))


if __name__ == "__main__":
    unittest.main()
