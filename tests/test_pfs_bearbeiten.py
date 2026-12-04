# -*- coding: utf-8 -*-
"""Direkt aendern in einem PFS-Abbild (``utils/pfs_bearbeiten.py``, 14.11.2026).

Flache ``.ffpfs`` baut der Strom des Programms (``abbild_strom.ffpfs_schreiben`` -> MkPFS ``build_pfs``, wie ``mkpfs pack folder --raw
--no-compress``). Gemessen wird nach jeder Aenderung:

* mit MkPFS als Zeuge: ``verify_pfs_image(source=Ordner)`` gegen einen Ordner mit denselben Aenderungen (Kopf, Ueberlappungen,
  Inode-Zahl, Baum, Pfadtabelle samt Kollisionen, verwaiste Inodes **und** jeder Dateiinhalt);
* gegen einen **frischen** MkPFS-Bau desselben Baums: Superroot, Pfadtabelle, Kollisionsliste, jeder Ordnerinhalt, Inode-Zahl und
  Verweiszahlen muessen Byte fuer Byte gleich sein - der Editor nummeriert und schreibt die Verwaltung wie MkPFS;
* mit dem Leser des Programms (``spielbaum.PfsBaum``).

Dazu das Journal (Abbruch, liegengebliebenes Journal samt Kuerzen des gewachsenen Abbilds), die Grenzen (leere Ordner, Inode-Tabelle)
und die Huelle um ein exFAT (``oeffnen`` -> ``ExfatAbbild`` mit Versatz; komprimiert wird abgelehnt).
"""
from __future__ import annotations

import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "MkPFS-1.1.0"))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("pfs_bearbeiten")

from mkpfs import consts                                         # noqa: E402
from mkpfs import pfs as mp                                      # noqa: E402
from mkpfs.exfat_writer import iter_exfat_image                  # noqa: E402

from ps5_validator.utils import abbild_journal as aj              # noqa: E402
from ps5_validator.utils import abbild_strom as ast               # noqa: E402
from ps5_validator.utils import exfat_bearbeiten as eb            # noqa: E402
from ps5_validator.utils import pfs_bearbeiten as pb              # noqa: E402
from ps5_validator.utils import spielbaum as sb                   # noqa: E402


def _zufall(n: int, startwert: int = 1) -> bytes:
    aus = bytearray()
    zaehler = startwert
    while len(aus) < n:
        aus += hashlib.sha256(str(zaehler).encode()).digest()
        zaehler += 1
    return bytes(aus[:n])


SPIEL = {
    "eboot.bin": b"\x7fELF" + bytes(2000),
    "sce_sys/param.json": b'{"titleId":"PPSA04263"}',
    "sce_sys/icon0.png": _zufall(9000, 2),
    "Media/text.txt": b"Hallo Welt\n" * 30_000,
    "data/klein.cfg": b"a=1\n",
    "data/leer.bin": b"",
    "data/B0": b"gleicher FPT-Hash wie data/AO",
    "data/gross.bin": _zufall(1_500_000, 5),
}
for _d in range(4):
    for _f in range(20):
        SPIEL["viele_%d/datei_mit_einem_recht_langen_namen_%03d.dat" % (_d, _f)] = _zufall(100 + _f * 37, 100 + _d * 50 + _f)


def _struktur(pfad: str) -> dict:
    """Was ein frischer MkPFS-Bau gleich haben muss."""
    with open(pfad, "rb") as fh:
        kopf = pb._kopf_lesen(fh)
        inodes = pb._inodes_lesen(fh, kopf)
        sr = pb._superroot(fh, kopf)
        fh.seek((1 + kopf.inode_bloecke) * kopf.bs)
        superroot = fh.read(kopf.bs)
        fpt = pb._inhalt(fh, kopf, inodes[sr["flat_path_table"]])
        koll = pb._inhalt(fh, kopf, inodes[sr["collision_resolver"]]) if "collision_resolver" in sr else None
        ordner: "dict[str, bytes]" = {}

        def gehen(nr: int, rel: str) -> None:
            blob = pb._inhalt(fh, kopf, inodes[nr])
            eintraege = pb.dirents_lesen(blob)
            ordner[rel] = blob[:sum(((len(n) + 17 + 7) // 8) * 8 for _i, _t, n in eintraege)]
            for ino, typ, name in eintraege:
                if typ == pb.DIRENT_ORDNER:
                    gehen(ino, (rel + "/" + name) if rel else name)
        gehen(sr["uroot"], "")
        nlink = {i: struct.unpack_from("<H", x.roh, 2)[0] for i, x in enumerate(inodes) if x.modus & pb.INODE_ORDNER}
    return {"anzahl": kopf.inode_anzahl, "superroot": superroot, "fpt": fpt, "koll": koll, "ordner": ordner, "nlink": nlink}


class _Grundlage(unittest.TestCase):
    bs = 65536

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="pfsbearbeiten_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.erwartet = dict(SPIEL)
        self.bild = self.bauen(SPIEL)

    def bauen(self, inhalte: "dict[str, bytes]", bs: "int | None" = None) -> str:
        ziel = os.path.join(self.tmp, "spiel_%d.ffpfs" % len(os.listdir(self.tmp)))
        ast.ffpfs_schreiben([(r, len(d), (lambda d=d: iter([d]))) for r, d in inhalte.items()], ziel, block_size=bs or self.bs)
        return ziel

    def datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def zeugen(self, bild: "str | None" = None, bs: "int | None" = None) -> None:
        """MkPFS gegen einen Ordner, der Leser des Programms, die Pruefung des Editors, der Vergleich mit einem frischen Bau."""
        bild = bild or self.bild
        quelle = os.path.join(self.tmp, "quelle_%d" % len(os.listdir(self.tmp)))
        for rel, daten in self.erwartet.items():
            p = os.path.join(quelle, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_bytes(daten)
        bericht = mp.verify_pfs_image(Path(bild), source=Path(quelle))
        self.assertEqual([], bericht.errors)
        with sb.PfsBaum(bild) as baum:
            gelesen = {d.rel: b"".join(d.lesen(1 << 20)) for d in baum.dateien()}
        self.assertEqual(sorted(self.erwartet), sorted(gelesen))
        self.assertEqual([], [k for k in self.erwartet if gelesen[k] != self.erwartet[k]])
        with pb.PfsAbbild(bild) as a:
            self.assertEqual([], a.pruefen())
        frisch = self.bauen(self.erwartet, bs)
        mein, ihr = _struktur(bild), _struktur(frisch)
        for teil in mein:
            self.assertEqual(ihr[teil], mein[teil], "%s weicht vom frischen MkPFS-Bau ab" % teil)

    def mischung(self, a: pb.PfsAbbild) -> None:
        gross = _zufall(2_000_000, 77)
        klein = _zufall(1234, 78)
        a.umbenennen("data/klein.cfg", "klein_neu.cfg")
        self.erwartet["data/klein_neu.cfg"] = self.erwartet.pop("data/klein.cfg")
        a.umbenennen("viele_1", "Viele_Eins_mit_einem_viel_laengeren_Namen")
        for k in [k for k in self.erwartet if k.startswith("viele_1/")]:
            self.erwartet["Viele_Eins_mit_einem_viel_laengeren_Namen/" + k.split("/", 1)[1]] = self.erwartet.pop(k)
        a.loeschen("viele_2")
        for k in [k for k in self.erwartet if k.startswith("viele_2/")]:
            del self.erwartet[k]
        a.loeschen("data/gross.bin")
        del self.erwartet["data/gross.bin"]
        a.ersetzen("Media/text.txt", self.datei("gross.bin", gross))
        self.erwartet["Media/text.txt"] = gross
        a.ordner_anlegen("neuer_ordner")
        a.hinzufuegen("neuer_ordner/drin.bin", self.datei("klein.bin", klein))
        self.erwartet["neuer_ordner/drin.bin"] = klein
        for i in range(60):
            rel = "viele_0/zusatz_mit_langem_namen_damit_der_ordner_waechst_%03d.bin" % i
            a.hinzufuegen(rel, os.path.join(self.tmp, "klein.bin"))
            self.erwartet[rel] = klein


class FrischTests(_Grundlage):
    def test_ein_frisches_abbild_ist_ohne_befund_und_listet_sich(self) -> None:
        with pb.PfsAbbild(self.bild) as a:
            self.assertEqual([], a.pruefen())
            wurzel = {n: (o, g) for n, o, g in a.auflisten("")}
            self.assertEqual((False, len(SPIEL["eboot.bin"])), wurzel["eboot.bin"])
            self.assertTrue(wurzel["data"][0])
            self.assertTrue(a.waechst)

    def test_ohne_aenderung_wird_nichts_geschrieben(self) -> None:
        vorher = Path(self.bild).read_bytes()
        with pb.PfsAbbild(self.bild) as a:
            a.speichern()
        self.assertEqual(vorher, Path(self.bild).read_bytes())

    def test_unplausible_inode_tabelle_ist_ein_fehler(self) -> None:
        """Gesamtpruefung 01.12.2026, L4: ein riesiges ``inode_bloecke`` und eine abgeschnittene Tabelle sind
        ``PfsBearbeitenFehler`` - kein ungebremstes Lesen, kein ``struct.error``."""
        gut = Path(self.bild).read_bytes()
        kaputt = bytearray(gut)
        struct.pack_into("<q", kaputt, 0x40, 1 << 40)                 # inode_bloecke
        struct.pack_into("<q", kaputt, 0x30, 1 << 40)                 # inode_anzahl passend dazu
        Path(self.bild).write_bytes(bytes(kaputt))
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.PfsAbbild(self.bild)
        Path(self.bild).write_bytes(gut[:self.bs + 100])                # die Inode-Tabelle bricht nach 100 Bytes ab
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.PfsAbbild(self.bild)

    def test_kein_pfs(self) -> None:
        anderes = self.datei("x.ffpfs", bytes(100_000))
        self.assertFalse(pb.ist_pfs(anderes))
        self.assertTrue(pb.ist_pfs(self.bild))
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.PfsAbbild(anderes)


class AenderungenTests(_Grundlage):
    def test_gemischte_aenderung_in_zwei_blockgroessen(self) -> None:
        for bs in (65536, 16384):
            with self.subTest(bs=bs):
                self.erwartet = dict(SPIEL)
                bild = self.bauen(SPIEL, bs)
                laenge = os.path.getsize(bild)
                with pb.PfsAbbild(bild) as a:
                    self.mischung(a)
                    a.speichern()
                self.assertGreater(os.path.getsize(bild), laenge, "Neue Inhalte kommen hinten an: Das Abbild waechst")
                self.assertFalse(os.path.exists(aj.journal_pfad(bild)))
                self.zeugen(bild, bs)

    def test_vor_dem_speichern_aendert_sich_an_der_datei_nichts(self) -> None:
        vorher = Path(self.bild).read_bytes()
        with pb.PfsAbbild(self.bild) as a:
            self.mischung(a)
        self.assertEqual(vorher, Path(self.bild).read_bytes())

    def test_eine_kollision_der_pfadtabelle_entsteht_und_verschwindet(self) -> None:
        self.assertEqual(pb.fpt_hash("/data/AO", True), pb.fpt_hash("/data/B0", True))
        with pb.PfsAbbild(self.bild) as a:
            a.hinzufuegen("data/AO", self.datei("ao.bin", b"AO"))
            a.speichern()
        self.erwartet["data/AO"] = b"AO"
        self.assertIsNotNone(_struktur(self.bild)["koll"])
        self.zeugen()
        with pb.PfsAbbild(self.bild) as a:
            a.loeschen("data/B0")
            a.speichern()
        del self.erwartet["data/B0"]
        self.assertIsNone(_struktur(self.bild)["koll"])
        self.zeugen()

    def test_die_inode_tabelle_waechst_in_die_verwaltungszone(self) -> None:
        bild = self.bauen(SPIEL, 16384)
        with open(bild, "rb") as fh:
            vorher = pb._kopf_lesen(fh).inode_bloecke
        klein = self.datei("k.bin", b"k")
        with pb.PfsAbbild(bild) as a:
            for i in range(150):
                a.hinzufuegen("data/f%03d.bin" % i, klein)
                self.erwartet["data/f%03d.bin" % i] = b"k"
            a.speichern()
        with open(bild, "rb") as fh:
            self.assertGreater(pb._kopf_lesen(fh).inode_bloecke, vorher)
        self.zeugen(bild, 16384)

    def test_ist_die_verwaltungszone_voll_bleibt_alles_wie_es_war(self) -> None:
        vorher = Path(self.bild).read_bytes()
        klein = self.datei("k.bin", b"k")
        with pb.PfsAbbild(self.bild) as a:
            platz = (a._zone_ende - 2) * (a.bs // pb.INODE_GROESSE)
            for i in range(platz - a.kopf.inode_anzahl + 1):
                a.hinzufuegen("data/f%05d.bin" % i, klein)
            with self.assertRaises(pb.PfsPlatzFehlt):
                a.speichern()
        self.assertEqual(vorher, Path(self.bild).read_bytes())
        self.assertFalse(os.path.exists(aj.journal_pfad(self.bild)))

    def test_leere_ordner_werden_beim_speichern_abgelehnt(self) -> None:
        vorher = Path(self.bild).read_bytes()
        with pb.PfsAbbild(self.bild) as a:
            a.ordner_anlegen("leer")
            with self.assertRaises(pb.PfsBearbeitenFehler):
                a.speichern()
            a.hinzufuegen("leer/jetzt_nicht_mehr.bin", self.datei("j.bin", b"j"))
            a.speichern()
        self.assertNotEqual(vorher, Path(self.bild).read_bytes())
        self.erwartet["leer/jetzt_nicht_mehr.bin"] = b"j"
        self.zeugen()

    def test_zweimal_dieselbe_datei_ersetzen_und_kleine_ersetzungen(self) -> None:
        with pb.PfsAbbild(self.bild) as a:
            a.ersetzen("data/gross.bin", self.datei("eins.bin", _zufall(900_000, 11)))
            a.ersetzen("data/gross.bin", self.datei("zwei.bin", _zufall(70_000, 12)))
            a.ersetzen("eboot.bin", self.datei("e.bin", b"\x7fELF neu"))
            a.ersetzen("data/leer.bin", self.datei("nicht_leer.bin", b"jetzt mit Inhalt"))
            a.ersetzen("data/klein.cfg", self.datei("leer.bin", b""))
            a.speichern()
        self.erwartet.update({"data/gross.bin": _zufall(70_000, 12), "eboot.bin": b"\x7fELF neu", "data/leer.bin": b"jetzt mit Inhalt",
                              "data/klein.cfg": b""})
        self.zeugen()

    def test_hinzufuegen_und_wieder_loeschen_laesst_das_abbild_nicht_wachsen(self) -> None:
        """L2 (Gesamtpruefung 01.12.2026): Eine vorgemerkte, nie geschriebene Reservierung am Ende wird zurueckgenommen."""
        laenge = os.path.getsize(self.bild)
        with pb.PfsAbbild(self.bild) as a:
            a.hinzufuegen("data/wieder_weg.bin", self.datei("ww.bin", _zufall(3_000_000, 41)))
            a.loeschen("data/wieder_weg.bin")
            a.umbenennen("data/klein.cfg", "klein2.cfg")
            a.speichern()
        self.erwartet["data/klein2.cfg"] = self.erwartet.pop("data/klein.cfg")
        self.assertEqual(laenge, os.path.getsize(self.bild), "Nichts kam hinzu: Das Abbild waechst nicht um Leerraum")
        self.zeugen()

    def test_zweimal_ersetzen_haengt_nur_den_letzten_inhalt_an(self) -> None:
        laenge = os.path.getsize(self.bild)
        zwei = _zufall(2_500_000, 43)
        with pb.PfsAbbild(self.bild) as a:
            a.ersetzen("data/gross.bin", self.datei("e1.bin", _zufall(2_000_000, 42)))
            a.ersetzen("data/gross.bin", self.datei("e2.bin", zwei))
            a.speichern()
        self.erwartet["data/gross.bin"] = zwei
        bloecke = -(-len(zwei) // self.bs)
        self.assertLessEqual(os.path.getsize(self.bild), laenge + bloecke * self.bs, "Der erste Ersatz hinterlaesst keinen Leerraum")
        self.zeugen()

    def test_freier_platz_aus_dem_letzten_lauf_wird_wieder_benutzt(self) -> None:
        with pb.PfsAbbild(self.bild) as a:
            a.loeschen("data/gross.bin")
            a.speichern()
            self.assertGreaterEqual(a.freie_bytes(), 1_500_000, "Nach dem Speichern ist der Platz eine Luecke")
        del self.erwartet["data/gross.bin"]
        laenge = os.path.getsize(self.bild)
        with pb.PfsAbbild(self.bild) as a:
            a.hinzufuegen("data/wieder.bin", self.datei("w.bin", _zufall(1_000_000, 31)))
            a.speichern()
        self.erwartet["data/wieder.bin"] = _zufall(1_000_000, 31)
        self.assertEqual(laenge, os.path.getsize(self.bild), "Die Luecke reichte: Das Abbild waechst nicht")
        self.zeugen()

    def test_unzulaessige_namen_und_pfade(self) -> None:
        with pb.PfsAbbild(self.bild) as a:
            for name in ("", "a/b", "..", "nicht_ascii_ä.bin", "con", "x" * 256, "frage?.bin"):
                with self.subTest(name=name):
                    with self.assertRaises(pb.PfsBearbeitenFehler):
                        a.umbenennen("data/klein.cfg", name)
            with self.assertRaises(pb.PfsBearbeitenFehler):
                a.umbenennen("data/klein.cfg", "LEER.BIN")
            with self.assertRaises(pb.PfsBearbeitenFehler):
                a.hinzufuegen("fehlt/x.bin", self.datei("x.bin", b"x"))
            with self.assertRaises(pb.PfsBearbeitenFehler):
                a.loeschen("gibt_es_nicht")
            with self.assertRaises(pb.PfsBearbeitenFehler):
                a.ersetzen("data", self.datei("y.bin", b"y"))
            with self.assertRaises(OSError):
                a.hinzufuegen("data/z.bin", os.path.join(self.tmp, "gibt_es_nicht.bin"))
            self.assertNotIn("z.bin", {n for n, _o, _g in a.auflisten("data")})


class FremdesLayoutTests(_Grundlage):
    """Nur ein Abbild, in dem jede Datei am Stueck liegt, wird geaendert (Vorbild Dump Forge, Issue #26: Game Compressor)."""

    def _inode_aendern(self, bild: str, nummer: int, offset: int, fmt: str, *werte) -> None:
        with open(bild, "r+b") as fh:
            kopf = pb._kopf_lesen(fh)
            je_block = kopf.bs // pb.INODE_GROESSE
            stelle = kopf.bs + (nummer // je_block) * kopf.bs + (nummer % je_block) * pb.INODE_GROESSE + offset
            fh.seek(stelle)
            fh.write(struct.pack(fmt, *werte))

    def _datei_inode(self, bild: str, rel: str) -> int:
        bericht = mp.inspect_pfs_image(Path(bild), verify_payloads=False)
        return bericht.file_inodes[rel]

    def test_ein_mkpfs_abbild_ist_am_stueck(self) -> None:
        with pb.PfsAbbild(self.bild) as a:
            self.assertEqual([], a.pruefen())

    def test_verstreute_bloecke_werden_abgelehnt_und_nichts_geschrieben(self) -> None:
        nr = self._datei_inode(self.bild, "data/gross.bin")
        for name, offset, fmt, werte in (("direkter Zeiger", 0x64 + 4, "<i", (12345,)),
                                         ("indirekter Zeiger", 0x94, "<i", (777,)),
                                         ("zu wenige Bloecke", 0x60, "<I", (1,)),
                                         ("ausserhalb", 0x64, "<i", (10 ** 7,))):
            with self.subTest(name):
                bild = self.bauen(SPIEL)
                self._inode_aendern(bild, nr, offset, fmt, *werte)
                vorher = Path(bild).read_bytes()
                with self.assertRaises(pb.PfsBearbeitenFehler) as fehler:
                    pb.PfsAbbild(bild)
                self.assertIn("fremdes Layout", str(fehler.exception))
                with self.assertRaises(pb.PfsBearbeitenFehler):
                    pb.oeffnen(bild)
                self.assertEqual(vorher, Path(bild).read_bytes())

    def test_eine_huelle_um_ein_verstreutes_exfat_wird_nicht_als_huelle_geoeffnet(self) -> None:
        quelle = os.path.join(self.tmp, "q")
        for rel, daten in {"eboot.bin": b"\x7fELF" + bytes(3000), "sce_sys/param.json": b"{}", "a.bin": _zufall(400_000, 3)}.items():
            p = os.path.join(quelle, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_bytes(daten)
        exfat = os.path.join(self.tmp, "innen.exfat")
        with open(exfat, "wb") as fh:
            for stueck in iter_exfat_image(Path(quelle)):
                fh.write(stueck)
        huelle = os.path.join(self.tmp, "huelle.ffpfs")
        mp.build_pfs_stream_single_file(source_file=Path(exfat), output_path=Path(huelle), block_size=65536,
                                        pfs_version=consts.PFS_VERSION_PS5, case_insensitive=True, zlib_level=6, threshold_gain=0,
                                        min_file_gain=0, min_compress_size=0, cpu_count=1, compress=False)
        self.assertIsNotNone(pb.huelle_um_exfat(huelle))
        nr = self._datei_inode(huelle, os.path.basename(exfat))
        self._inode_aendern(huelle, nr, 0x64 + 4, "<i", 4242)
        self.assertIsNone(pb.huelle_um_exfat(huelle))
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.oeffnen(huelle)

    def _uroot_riesig(self, bild: str) -> None:
        """``ndblock`` im Kopf und ``uroot`` (Groesse, Bloecke) auf 1 TiB - ``_lage_pruefen`` laesst das durch."""
        with open(bild, "rb") as fh:
            kopf = pb._kopf_lesen(fh)
            uroot = pb._superroot(fh, kopf)["uroot"]
        riesig = 1 << 40
        with open(bild, "r+b") as fh:
            fh.seek(0x38)
            fh.write(struct.pack("<q", riesig))
        self._inode_aendern(bild, uroot, 0x08, "<q", riesig)
        self._inode_aendern(bild, uroot, 0x60, "<I", riesig // kopf.bs)

    def test_riesiger_ordnerinhalt_ist_ein_fehler_kein_memoryerror(self) -> None:
        """Gesamtpruefung 01.12.2026, Runde 2, D2-4: ``fh.read(groesse)`` war nur gegen ``ndblock`` begrenzt."""
        self._uroot_riesig(self.bild)
        self.assertTrue(pb.ist_pfs(self.bild), "der Kopf allein bleibt ein PFS")
        # Der Kopf nennt hier 1 TiB; dass die Datei kuerzer ist, faengt ``_laenge_pruefen`` (gp4 F-1) ab. Gemeint ist die Grenze fuer
        # die Groesse des Ordnerinhalts - darum wird die Laengenpruefung fuer diesen Fall ausgeschaltet.
        with mock.patch.object(pb, "_laenge_pruefen"):
            with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "unplausible Größe"):
                pb.PfsAbbild(self.bild)
        with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "abgeschnitten"):
            pb.PfsAbbild(self.bild)
        gut = self.bauen(SPIEL)
        Path(gut).write_bytes(Path(gut).read_bytes()[:self.bs * 3])  # abgeschnitten: weiter als PFS erkannt
        self.assertTrue(pb.ist_pfs(gut))

    def test_negative_groesse_liest_nicht_die_ganze_datei(self) -> None:
        """Das Groessenfeld ist vorzeichenbehaftet, und ``read(-1)`` liest bis zum Dateiende - ``_lage_pruefen`` laesst eine
        negative Groesse durch (Gesamtpruefung 01.12.2026, Runde 2)."""
        with open(self.bild, "rb") as fh:
            with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "unplausible Größe"):
                pb._bis_dateiende_lesen(fh, 0, -1)
            self.assertEqual(b"", pb._bis_dateiende_lesen(fh, 0, 0))
            # Runde 3: Das Dateiende allein genuegt nicht - in einem Abbild von 40 GB bestaende auch eine Groesse von 20 GB.
            with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "unplausible Größe"):
                pb._bis_dateiende_lesen(fh, 0, pb.ORDNER_GRENZE + 1)
            with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "Ende des Abbilds"):
                pb._bis_dateiende_lesen(fh, 0, os.path.getsize(self.bild) + 1)

    def test_huelle_mit_riesigem_ordnerinhalt_ist_keine_huelle(self) -> None:
        quelle = os.path.join(self.tmp, "q")
        for rel, daten in {"eboot.bin": b"\x7fELF" + bytes(3000), "sce_sys/param.json": b"{}"}.items():
            p = os.path.join(quelle, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_bytes(daten)
        exfat = os.path.join(self.tmp, "innen.exfat")
        with open(exfat, "wb") as fh:
            for stueck in iter_exfat_image(Path(quelle)):
                fh.write(stueck)
        huelle = os.path.join(self.tmp, "huelle.ffpfs")
        mp.build_pfs_stream_single_file(source_file=Path(exfat), output_path=Path(huelle), block_size=65536,
                                        pfs_version=consts.PFS_VERSION_PS5, case_insensitive=True, zlib_level=6, threshold_gain=0,
                                        min_file_gain=0, min_compress_size=0, cpu_count=1, compress=False)
        self.assertIsNotNone(pb.huelle_um_exfat(huelle))
        self._uroot_riesig(huelle)
        self.assertIsNone(pb.huelle_um_exfat(huelle))


class JournalTests(_Grundlage):
    def test_ein_fehler_mitten_im_schreiben_laesst_das_abbild_wie_vorher(self) -> None:
        vorher = _struktur(self.bild)
        laenge = os.path.getsize(self.bild)
        with pb.PfsAbbild(self.bild) as a:
            self.mischung(a)
            echt = a._daten_schreiben
            zaehler = {"n": 0}

            def kaputt(k):
                zaehler["n"] += 1
                if zaehler["n"] == 3:
                    raise OSError("Platte voll (gestellt)")
                return echt(k)
            a._daten_schreiben = kaputt
            with self.assertRaises(OSError):
                a.speichern()
            self.assertIn("data", {n for n, _o, _g in a.auflisten("")}, "Der Baum im Speicher bleibt bedienbar")
        self.assertEqual(laenge, os.path.getsize(self.bild), "Das gewachsene Abbild wird wieder gekuerzt")
        self.assertEqual(vorher, _struktur(self.bild))
        self.assertFalse(os.path.exists(aj.journal_pfad(self.bild)))
        self.erwartet = dict(SPIEL)
        self.zeugen()

    def test_ein_liegengebliebenes_journal_wird_beim_oeffnen_zurueckgespielt(self) -> None:
        vorher = _struktur(self.bild)
        laenge = os.path.getsize(self.bild)
        echt = os.fsync
        aufrufe = {"n": 0}

        def strom_weg(fd: int) -> None:
            aufrufe["n"] += 1
            if aufrufe["n"] == 1:
                return echt(fd)
            raise OSError("Strom weg (gestellt)")
        with pb.PfsAbbild(self.bild) as a:
            self.mischung(a)
            with mock.patch.object(pb, "journal_zurueckspielen", return_value=False), \
                    mock.patch.object(os, "fsync", side_effect=strom_weg):
                with self.assertRaises(OSError):
                    a.speichern()
        self.assertTrue(os.path.exists(aj.journal_pfad(self.bild)))
        self.assertGreater(os.path.getsize(self.bild), laenge)
        with pb.PfsAbbild(self.bild) as a:
            self.assertEqual([], a.pruefen())
        self.assertEqual(laenge, os.path.getsize(self.bild))
        self.assertEqual(vorher, _struktur(self.bild))
        self.erwartet = dict(SPIEL)
        self.zeugen()


class HuelleTests(unittest.TestCase):
    """Ein PFS um genau ein exFAT: Das innere Abbild wird ueber den exFAT-Editor geaendert, das PFS bleibt unberuehrt."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="pfshuelle_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        quelle = os.path.join(self.tmp, "quelle")
        self.inhalt = {"eboot.bin": b"\x7fELF" + bytes(3000), "sce_sys/param.json": b'{"titleId":"PPSA00001"}',
                       "data/a.bin": _zufall(300_000, 3), "data/b.bin": _zufall(5000, 4)}
        for rel, daten in self.inhalt.items():
            p = os.path.join(quelle, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_bytes(daten)
        self.exfat = os.path.join(self.tmp, "innen.exfat")
        with open(self.exfat, "wb") as fh:
            for stueck in iter_exfat_image(Path(quelle)):
                fh.write(stueck)

    def huelle(self, komprimiert: bool) -> str:
        ziel = os.path.join(self.tmp, "huelle.ffpfsc" if komprimiert else "huelle.ffpfs")
        mp.build_pfs_stream_single_file(source_file=Path(self.exfat), output_path=Path(ziel), block_size=65536,
                                        pfs_version=consts.PFS_VERSION_PS5, case_insensitive=True, zlib_level=6, threshold_gain=0,
                                        min_file_gain=0, min_compress_size=0, cpu_count=1, compress=komprimiert)
        return ziel

    def gelesen(self, bild: str) -> "dict[str, bytes]":
        with sb.PfsBaum(bild) as baum:
            return {d.rel: b"".join(d.lesen(1 << 20)) for d in baum.dateien()}

    def test_das_innere_exfat_wird_geaendert_und_das_pfs_bleibt_gueltig(self) -> None:
        bild = self.huelle(False)
        basis, laenge = pb.huelle_um_exfat(bild)
        self.assertEqual(os.path.getsize(self.exfat), laenge)
        kopf_vorher = Path(bild).read_bytes()[:basis]
        editor = pb.oeffnen(bild)
        try:
            self.assertIsInstance(editor, eb.ExfatAbbild)
            self.assertEqual("pfs-exfat", editor.art)
            editor.umbenennen("data/b.bin", "b_neu.bin")
            editor.loeschen("data/a.bin")
            editor.hinzufuegen("data/c.bin", self._quelle(b"neu" * 1000))
            editor.speichern()
            self.assertEqual([], editor.pruefen())
        finally:
            editor.schliessen()
        erwartet = dict(self.inhalt)
        erwartet["data/b_neu.bin"] = erwartet.pop("data/b.bin")
        del erwartet["data/a.bin"]
        erwartet["data/c.bin"] = b"neu" * 1000
        self.assertEqual(erwartet, self.gelesen(bild))
        self.assertEqual(kopf_vorher, Path(bild).read_bytes()[:basis], "Vor dem inneren Abbild aendert sich kein Byte")
        bericht = mp.inspect_pfs_image(Path(bild), verify_payloads=True)
        self.assertEqual([], bericht.errors)

    def _quelle(self, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, "q_%d.bin" % len(os.listdir(self.tmp)))
        Path(pfad).write_bytes(daten)
        return pfad

    def test_ein_liegengebliebenes_journal_der_huelle_nennt_stellen_in_der_aeusseren_datei(self) -> None:
        bild = self.huelle(False)
        vorher = hashlib.sha256(Path(bild).read_bytes()).hexdigest()
        echt = os.fsync
        aufrufe = {"n": 0}

        def strom_weg(fd: int) -> None:
            aufrufe["n"] += 1
            if aufrufe["n"] == 1:
                return echt(fd)
            raise OSError("Strom weg (gestellt)")
        editor = pb.oeffnen(bild)
        try:
            editor.loeschen("data/a.bin")
            editor.ersetzen("data/b.bin", self._quelle(_zufall(200_000, 9)))
            with mock.patch.object(eb, "journal_zurueckspielen", return_value=False), \
                    mock.patch.object(os, "fsync", side_effect=strom_weg):
                with self.assertRaises(OSError):
                    editor.speichern()
        finally:
            editor.schliessen()
        self.assertNotEqual(vorher, hashlib.sha256(Path(bild).read_bytes()).hexdigest())
        self.assertTrue(aj.journal_zurueckspielen(bild))
        self.assertEqual(vorher, hashlib.sha256(Path(bild).read_bytes()).hexdigest())
        self.assertEqual(self.inhalt, self.gelesen(bild))

    # Pruefrunde 03.12.2026, Runde 14, F1: Eine abgeschnittene Huelle wurde als Huelle angenommen (``huelle_um_exfat`` misst keine
    # Dateigroesse, ``_Fenster`` rechnet mit der Laenge aus dem Inode), und das Speichern fuellte das fehlende Stueck des inneren exFAT
    # still mit Nullen - danach meldeten weder PfsBaum noch MkPFS verify den Schnitt. Dieselbe Datei lehnte der Weg als reines PFS ab.
    def _abschneiden(self, bild: str, laenge: int) -> bytes:
        with open(bild, "r+b") as fh:
            fh.truncate(laenge)
        return Path(bild).read_bytes()

    def test_eine_in_den_daten_abgeschnittene_huelle_wird_nicht_geoeffnet(self) -> None:
        bild = self.huelle(False)
        basis, laenge = pb.huelle_um_exfat(bild)
        for schnitt in (basis + laenge - 50_000, os.path.getsize(bild) - 1):
            with self.subTest(schnitt=schnitt):
                # Jedes Mal aus der heilen Huelle geschnitten - sonst verlaengerte der zweite Schnitt die schon gekuerzte Datei mit
                # Nullen (Runde 15, Hinweis 4).
                bild = self.huelle(False)
                vorher = self._abschneiden(bild, schnitt)
                self.assertIsNotNone(pb.huelle_um_exfat(bild), "die Erkennung bleibt - abgelehnt wird beim Oeffnen")
                with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "abgeschnitten"):
                    pb.oeffnen(bild)
                self.assertEqual(vorher, Path(bild).read_bytes())

    def test_der_exfat_editor_selbst_lehnt_ein_fenster_hinter_dem_dateiende_ab(self) -> None:
        bild = self.huelle(False)
        basis, laenge = pb.huelle_um_exfat(bild)
        eb.ExfatAbbild(bild, basis=basis, laenge=laenge).schliessen()        # Gegenprobe: vollstaendig geht es auf
        vorher = self._abschneiden(bild, basis + laenge - 1)
        with self.assertRaisesRegex(eb.ExfatBearbeitenFehler, "abgeschnitten"):
            eb.ExfatAbbild(bild, basis=basis, laenge=laenge)
        self.assertEqual(vorher, Path(bild).read_bytes())

    def test_wird_die_huelle_nach_dem_oeffnen_kuerzer_wird_nicht_gespeichert(self) -> None:
        bild = self.huelle(False)
        basis, laenge = pb.huelle_um_exfat(bild)
        editor = pb.oeffnen(bild)
        try:
            editor.loeschen("data/b.bin")
            editor.hinzufuegen("data/c.bin", self._quelle(b"neu" * 1000))
            editor._fh._fh.truncate(basis + laenge - 50_000)               # dieselbe Datei, ueber den Griff des Editors gekuerzt
            vorher = Path(bild).read_bytes()
            with self.assertRaisesRegex(eb.ExfatBearbeitenFehler, "abgeschnitten"):
                editor.speichern()
        finally:
            editor.schliessen()
        self.assertEqual(vorher, Path(bild).read_bytes(), "keine Nullen nachgefuellt, kein Byte geschrieben")
        self.assertFalse(os.path.exists(aj.journal_pfad(bild)))

    # Pruefrunde 03.12.2026, Runde 15: Gemessen wurde nur die aeussere Huelle (F1), und ein Schnitt im Polster hinter dem inneren exFAT
    # war ungetestet (die Test-Huelle oben hat 64-KiB-Cluster und kein Polster; Hinweis 4).
    def _einhuellen(self, quelle: str, name: str) -> str:
        ziel = os.path.join(self.tmp, name)
        mp.build_pfs_stream_single_file(source_file=Path(quelle), output_path=Path(ziel), block_size=65536,
                                        pfs_version=consts.PFS_VERSION_PS5, case_insensitive=True, zlib_level=6, threshold_gain=0,
                                        min_file_gain=0, min_compress_size=0, cpu_count=1, compress=False)
        return ziel

    def _exfat_4k(self) -> str:
        ziel = os.path.join(self.tmp, "innen_4k.exfat")
        with open(ziel, "wb") as fh:
            for stueck in iter_exfat_image(Path(self.tmp, "quelle"), cluster_size=4096):
                fh.write(stueck)
        return ziel

    def test_eine_verschachtelte_huelle_mit_abgeschnittener_mitte_wird_nicht_geoeffnet(self) -> None:
        # Fehlen der mittleren Huelle 100 Byte ihres exFAT, liegt das Stueck im Polster der aeusseren: Der Editor schrieb dorthin,
        # meldete Erfolg, und danach las PfsBaum "truncated read" - die Datei war fuer jeden Leser abgeschnitten.
        mitte = self._einhuellen(self._exfat_4k(), "mitte.ffpfs")
        basis, laenge = pb.huelle_um_exfat(mitte)
        self._abschneiden(mitte, basis + laenge - 100)
        bild = self._einhuellen(mitte, "aussen.ffpfs")
        innen = pb.huelle_um_exfat(bild)
        self.assertIsNotNone(innen, "die Erkennung bleibt - abgelehnt wird beim Oeffnen")
        self.assertLessEqual(innen[0] + innen[1], os.path.getsize(bild),
                             "Voraussetzung: das Fenster des exFAT-Editors liegt ganz in der Datei (sein eigener Schutz greift nicht)")
        vorher = Path(bild).read_bytes()
        with self.assertRaisesRegex(pb.PfsBearbeitenFehler, r"abgeschnitten.*Ebene 2"):
            pb.oeffnen(bild)
        self.assertEqual(vorher, Path(bild).read_bytes())
        self.assertFalse(os.path.exists(aj.journal_pfad(bild)))

    def test_eine_vollstaendige_verschachtelte_huelle_wird_weiter_geaendert(self) -> None:
        # Gegenprobe zur abgeschnittenen Mitte.
        bild = self._einhuellen(self._einhuellen(self._exfat_4k(), "mitte.ffpfs"), "aussen.ffpfs")
        neu = _zufall(4096, 7)
        editor = pb.oeffnen(bild)
        try:
            self.assertEqual("pfs-exfat", editor.art)
            editor.ersetzen("sce_sys/param.json", self._quelle(neu))
            editor.speichern()
            self.assertEqual([], editor.pruefen())
        finally:
            editor.schliessen()
        erwartet = dict(self.inhalt)
        erwartet["sce_sys/param.json"] = neu
        self.assertEqual(erwartet, self.gelesen(bild))

    def test_ein_schnitt_im_polster_hinter_dem_inneren_abbild_wird_abgelehnt(self) -> None:
        # Gemessen wird gegen ndblock * bs, nicht gegen das Ende des inneren exFAT - wie der Validator (ffpfs_validator) und das reine PFS.
        bild = self._einhuellen(self._exfat_4k(), "polster.ffpfs")
        basis, laenge = pb.huelle_um_exfat(bild)
        self.assertLess(basis + laenge, os.path.getsize(bild), "Voraussetzung: hinter dem inneren Abbild liegt Polster")
        for schnitt in (basis + laenge, os.path.getsize(bild) - 1):
            with self.subTest(schnitt=schnitt):
                bild = self._einhuellen(self._exfat_4k(), "polster.ffpfs")
                vorher = self._abschneiden(bild, schnitt)
                with self.assertRaisesRegex(pb.PfsBearbeitenFehler, "abgeschnitten"):
                    pb.oeffnen(bild)
                self.assertEqual(vorher, Path(bild).read_bytes())

    # Pruefrunde 03.12.2026, Runde 16, H-1/H-2: Endete die mittlere Huelle schon vor dem Anfang ihres exFAT (oder in ihren eigenen
    # Verwaltungsdaten), las die Suche Polster der aeusseren, gab "keine Huelle" zurueck, und ``oeffnen`` oeffnete die aeussere still als
    # flaches PFS mit einer Datei. Ungetestet waren auch "1 Byte zu kurz" und der Schnitt im Polster einer inneren Ebene.
    def test_eine_mitte_die_vor_ihrem_inhalt_endet_wird_abgelehnt(self) -> None:
        mitte = self._einhuellen(self._exfat_4k(), "mitte.ffpfs")
        basis, laenge = pb.huelle_um_exfat(mitte)
        voll = os.path.getsize(mitte)
        self.assertLess(basis + laenge, voll, "Voraussetzung: die mittlere Huelle hat Polster hinter ihrem exFAT")
        faelle = {"am Anfang des exFAT": basis, "davor": basis - 1, "in den Verwaltungsdaten": 70_000, "im Kopfblock": 4096,
                  "im Polster": basis + laenge, "1 Byte zu kurz": voll - 1}
        for name, schnitt in faelle.items():
            with self.subTest(name):
                mitte = self._einhuellen(self._exfat_4k(), "mitte.ffpfs")
                self._abschneiden(mitte, schnitt)
                bild = self._einhuellen(mitte, "aussen.ffpfs")
                vorher = Path(bild).read_bytes()
                with self.assertRaisesRegex(pb.PfsBearbeitenFehler, r"abgeschnitten.*Ebene 2"):
                    pb.oeffnen(bild)
                self.assertEqual(vorher, Path(bild).read_bytes())
                self.assertFalse(os.path.exists(aj.journal_pfad(bild)))

    def test_eine_vollstaendige_doppelte_huelle_um_eine_andere_datei_bleibt_ein_flaches_pfs(self) -> None:
        # Gegenprobe: Nur ein Schnitt macht aus "keine Huelle um ein exFAT" eine Ablehnung.
        datei = os.path.join(self.tmp, "text.bin")
        Path(datei).write_bytes(_zufall(300_000, 3))
        bild = self._einhuellen(self._einhuellen(datei, "mitte.ffpfs"), "aussen.ffpfs")
        self.assertIsNone(pb.huelle_um_exfat(bild))
        editor = pb.oeffnen(bild)
        try:
            self.assertIsInstance(editor, pb.PfsAbbild)
            kinder = list(editor.wurzel.kinder.values())
            self.assertEqual(1, len(kinder), "die mittlere Huelle als eine Datei")
            self.assertFalse(kinder[0].ordner)
        finally:
            editor.schliessen()

    def test_eine_komprimierte_huelle_wird_abgelehnt(self) -> None:
        bild = self.huelle(True)
        self.assertIsNone(pb.huelle_um_exfat(bild))
        vorher = Path(bild).read_bytes()
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.oeffnen(bild)
        self.assertEqual(vorher, Path(bild).read_bytes())


if __name__ == "__main__":
    unittest.main()
