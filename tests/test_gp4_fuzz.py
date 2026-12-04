# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Fuzz-Befunde F-1 bis F-6: beschaedigte Eingabedateien.

Etwa 9 000 Mutanten kleiner Saaten (Kuerzungen, Sonderwerte, Schleifen, Riesengroessen) gegen die Leser. Kein Haenger, keine
Speicherexplosion - aber sechs Stellen, an denen ein beschaedigtes Abbild still durchging oder mit dem falschen Fehler endete:

* F-1  PFS-Editor: ein abgeschnittenes ``.ffpfs`` liess sich oeffnen und speichern; das Speichern fuellte die fehlenden Bloecke mit
  Nullen auf, Aufgabe 8 sah danach ein gesundes Abbild mit genullten Spieldateien.
* F-2  PFSC: ein beschaedigter Blockversatz endete in ``PfsBaum`` als ``MemoryError`` statt ``BaumFehler``.
* F-3  UFS2: eine ``di_size`` von 64 GiB lieferte bei einem 256-KB-Abbild Gigabytes an Nullen ohne Fehler.
* F-4  Titel-Nachschlag: ``<meta property='og:title' `` oft hintereinander rechnete kubisch (1000 Wiederholungen: 20,6 s).
* F-5  ZIP mit "version needed" ueber 6.3 (z. B. LZMA/PPMd von 7-Zip): ``zipfile`` wirft ``NotImplementedError``, das niemand fing.
* F-6  exFAT: ``FAT[erster] = erster`` bei geloeschtem NoFatChain-Flag - der Leser lieferte denselben Cluster, bis die Laenge erreicht war.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "MkPFS-1.1.0"))
sys.path.insert(0, str(ROOT / "tests"))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("gp4_fuzz")

from mkpfs import exfat as mkexfat                               # noqa: E402
from mkpfs.exfat_writer import iter_exfat_image                  # noqa: E402

from ps5_validator.utils import abbild_strom as ast               # noqa: E402
from ps5_validator.utils import app_paket                         # noqa: E402
from ps5_validator.utils import archiv_baum as ab                 # noqa: E402
from ps5_validator.utils import archiv_quelle as aq               # noqa: E402
from ps5_validator.utils import pfs_bearbeiten as pb              # noqa: E402
from ps5_validator.utils import spielbaum as sb                   # noqa: E402
from ps5_validator.utils import titel_online as to                # noqa: E402
from ps5_validator.utils import ufs2_dateisystem as ufs           # noqa: E402
from test_ufs2_dateisystem import BSIZE, Abbildbauer             # noqa: E402


def _zufall(n: int, startwert: int = 1) -> bytes:
    import hashlib
    aus = bytearray()
    zaehler = startwert
    while len(aus) < n:
        aus += hashlib.sha256(str(zaehler).encode()).digest()
        zaehler += 1
    return bytes(aus[:n])


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_fuzz_")
        self.addCleanup(shutil.rmtree, self.tmp, True)


class PfsKuerzungTests(_Ordner):
    """F-1: ein abgeschnittenes ``.ffpfs`` wird nicht bearbeitet."""

    def _bauen(self) -> str:
        ziel = os.path.join(self.tmp, "spiel.ffpfs")
        inhalte = {"eboot.bin": b"\x7fELF" + bytes(2000), "data/gross.bin": _zufall(300_000, 3), "sce_sys/param.json": b'{"a":1}'}
        ast.ffpfs_schreiben([(r, len(d), (lambda d=d: iter([d]))) for r, d in inhalte.items()], ziel, block_size=65536)
        return ziel

    def _gekuerzt(self, ziel: str, laenge: int) -> str:
        kurz = os.path.join(self.tmp, "kurz_%d.ffpfs" % laenge)
        Path(kurz).write_bytes(Path(ziel).read_bytes()[:laenge])
        return kurz

    def test_abgeschnittenes_abbild_wird_abgelehnt(self) -> None:
        ziel = self._bauen()
        voll = os.path.getsize(ziel)
        for laenge in (voll // 2, voll - 65536, voll - 1):
            kurz = self._gekuerzt(ziel, laenge)
            with self.subTest(laenge=laenge):
                with self.assertRaises(pb.PfsBearbeitenFehler) as ctx:
                    pb.PfsAbbild(kurz)
                self.assertIn("abgeschnitten", str(ctx.exception))

    def test_abgelehntes_abbild_bleibt_unveraendert(self) -> None:
        """Nichts wird beim Ablehnen geschrieben - weder gewachsen noch aufgefuellt."""
        ziel = self._bauen()
        kurz = self._gekuerzt(ziel, os.path.getsize(ziel) // 2)
        vorher = Path(kurz).read_bytes()
        with self.assertRaises(pb.PfsBearbeitenFehler):
            pb.PfsAbbild(kurz)
        self.assertEqual(vorher, Path(kurz).read_bytes())

    def test_vollstaendiges_abbild_oeffnet_wie_vorher(self) -> None:
        """Gegenprobe: das unversehrte Abbild laesst sich oeffnen und ist ohne Befund."""
        ziel = self._bauen()
        with pb.PfsAbbild(ziel) as a:
            self.assertEqual([], a.pruefen())


class FehlerTextTests(_Ordner):
    """F-2: ``MemoryError`` aus dem MkPFS-Leser wird ein ``BaumFehler`` mit Text."""

    def test_fehlertext_fuer_memoryerror_ist_nicht_leer(self) -> None:
        text = sb._fehlertext(MemoryError())
        self.assertTrue(text)
        self.assertIn("Arbeitsspeicher", text)

    def test_fehlertext_gibt_andere_fehler_unveraendert_wieder(self) -> None:
        self.assertEqual("kaputt", sb._fehlertext(ValueError("kaputt")))

    def test_memoryerror_beim_lesen_wird_baumfehler(self) -> None:
        ziel = os.path.join(self.tmp, "spiel.ffpfs")
        inhalte = {"eboot.bin": b"\x7fELF" + bytes(2000), "data/x.bin": _zufall(100_000, 9)}
        ast.ffpfs_schreiben([(r, len(d), (lambda d=d: iter([d]))) for r, d in inhalte.items()], ziel, block_size=65536)
        with sb.PfsBaum(ziel) as baum:
            datei = next(d for d in baum.dateien() if d.rel == "data/x.bin")
            with mock.patch.object(baum._pfs, "iter_inode_logical_blocks", side_effect=MemoryError):
                with self.assertRaises(sb.BaumFehler) as ctx:
                    b"".join(datei.lesen(1 << 16))
            self.assertIn("data/x.bin", str(ctx.exception))
            self.assertIn("Arbeitsspeicher", str(ctx.exception))
            # Gegenprobe: ohne den Fehler liest dieselbe Datei den echten Inhalt
            self.assertEqual(inhalte["data/x.bin"], b"".join(datei.lesen(1 << 16)))

    def test_weitere_lesefehler_eines_feindlichen_abbilds_werden_baumfehler(self) -> None:
        """Pruefrunde 03.12.2026: ``IndexError`` (logische Groesse jenseits der PFSC-Bloecke), ``struct.error`` (abgeschnittene Tabelle) und
        ``OverflowError`` (Offset ab 2**63) kamen aus dem MkPFS-Leser am Fangblock vorbei."""
        ziel = os.path.join(self.tmp, "spiel.ffpfs")
        ast.ffpfs_schreiben([("data/x.bin", 100_000, lambda: iter([_zufall(100_000, 3)]))], ziel, block_size=65536)
        with sb.PfsBaum(ziel) as baum:
            datei = next(d for d in baum.dateien() if d.rel == "data/x.bin")
            for fehler in (IndexError("list index out of range"), struct.error("unpack_from requires a buffer of at least 8 bytes"),
                           OverflowError("Python int too large to convert to C long")):
                with self.subTest(fehler=type(fehler).__name__):
                    with mock.patch.object(baum._pfs, "iter_inode_logical_blocks", side_effect=fehler):
                        with self.assertRaises(sb.BaumFehler) as ctx:
                            b"".join(datei.lesen(1 << 16))
                    self.assertIn("data/x.bin", str(ctx.exception))

    def _exfat_abbild(self) -> str:
        quelle = os.path.join(self.tmp, "quelle")
        os.makedirs(os.path.join(quelle, "data"))
        Path(quelle, "data", "x.bin").write_bytes(_zufall(70_000, 5))
        Path(quelle, "eboot.bin").write_bytes(b"\x7fELF" + bytes(100))
        ziel = os.path.join(self.tmp, "spiel.exfat")
        with open(ziel, "wb") as fh:
            for stueck in iter_exfat_image(Path(quelle), cluster_size=32768):
                fh.write(stueck)
        return ziel

    def test_oserror_beim_lesen_nennt_die_datei(self) -> None:
        """Pruefrunde 03.12.2026, B5: ein Offset im Abbild, der ``seek`` unmoeglich macht (``[Errno 22]``), kam ohne Dateinamen beim Aufrufer an."""
        pfs = os.path.join(self.tmp, "spiel.ffpfs")
        ast.ffpfs_schreiben([("data/x.bin", 100_000, lambda: iter([_zufall(100_000, 3)]))], pfs, block_size=65536)
        with sb.PfsBaum(pfs) as baum:
            datei = next(d for d in baum.dateien() if d.rel == "data/x.bin")
            with mock.patch.object(baum._pfs, "iter_inode_logical_blocks", side_effect=OSError(22, "Invalid argument")):
                with self.assertRaises(sb.BaumFehler) as ctx:
                    b"".join(datei.lesen(1 << 16))
            self.assertIn("data/x.bin", str(ctx.exception))
            self.assertEqual(_zufall(100_000, 3), b"".join(datei.lesen(1 << 16)), "Gegenprobe: ohne den Fehler liest dieselbe Datei")
        with sb.PfsBaum(self._exfat_abbild()) as baum:
            datei = next(d for d in baum.dateien() if d.rel == "data/x.bin")
            self.assertEqual("exfat", baum.art)
            leser = baum._stapel()[1]
            with mock.patch.object(leser, "read_file", side_effect=OSError(22, "Invalid argument")):
                with self.assertRaises(sb.BaumFehler) as ctx:
                    b"".join(datei.lesen(1 << 16))
            self.assertIn("data/x.bin", str(ctx.exception))
            self.assertEqual(_zufall(70_000, 5), b"".join(datei.lesen(1 << 16)), "Gegenprobe: ohne den Fehler liest dieselbe Datei")

    def test_rekursionsfehler_bei_tiefen_ordnern_wird_baumfehler(self) -> None:
        """B6: das vendorte ``_walk_directory`` ist rekursiv; Ordner ab etwa 520 Ebenen Tiefe warfen ``RecursionError`` am Fangblock vorbei."""
        ziel = self._exfat_abbild()
        baum = sb.PfsBaum(ziel)
        self.addCleanup(baum.schliessen)
        self.assertIn(RecursionError, baum._fehler_arten)
        baum._aufloesen()
        leser = baum._stapel()[1]
        with mock.patch.object(leser, "root_entries", side_effect=RecursionError("maximum recursion depth exceeded")):
            with self.assertRaises(sb.BaumFehler) as ctx:
                baum.dateien()
        self.assertIn("Abbild nicht lesbar", str(ctx.exception))
        self.assertEqual(["data/x.bin", "eboot.bin"], [d.rel for d in baum.dateien()], "Gegenprobe: ohne den Fehler laesst sich dasselbe Abbild auflisten")

    def test_memoryerror_beim_aufbau_wird_baumfehler(self) -> None:
        ziel = os.path.join(self.tmp, "spiel.ffpfs")
        ast.ffpfs_schreiben([("eboot.bin", 10, lambda: iter([bytes(10)]))], ziel, block_size=65536)
        baum = sb.PfsBaum(ziel)
        self.addCleanup(baum.schliessen)
        with mock.patch.object(baum._pfs, "parse_image_inodes", side_effect=MemoryError):
            with self.assertRaises(sb.BaumFehler) as ctx:
                baum.dateien()
        self.assertIn("Arbeitsspeicher", str(ctx.exception))
        # Gegenprobe: ohne den Fehler laesst sich dasselbe Abbild auflisten
        self.assertEqual(["eboot.bin"], [d.rel for d in baum.dateien()])


class Ufs2LochTests(unittest.TestCase):
    """F-3: eine Groessenangabe, die weit ueber das Abbild hinausgeht, ist ein Fehler und liefert keine Gigabytes an Nullen."""

    def _wurzel(self, b: Abbildbauer, *dateien: "tuple[int, str]") -> None:
        e = Abbildbauer.eintrag
        b.verzeichnis(2, [e(2, 4, "."), e(2, 4, ".."), *[e(n, 8, name) for n, name in dateien]])

    def _leser(self, b: Abbildbauer) -> ufs.Ufs2Leser:
        return ufs.Ufs2Leser(io.BytesIO(b.bytes()))

    def test_groesse_von_64_gib_ist_ein_fehler(self) -> None:
        b = Abbildbauer()
        a0 = b.block(b"A" * BSIZE)
        b.inode(3, ufs.S_IFREG | 0o644, 64 << 30, direkt=[a0])                    # ein echter Block, der Rest sind Loecher
        self._wurzel(b, (3, "gross.bin"))
        leser = self._leser(b)
        gelesen = 0
        start = time.monotonic()
        with self.assertRaises(ufs.Ufs2Fehler) as ctx:
            for stueck in leser.lesen(leser.inode(3), 1 << 20):
                gelesen += len(stueck)
        self.assertIn("unplausibel", str(ctx.exception))
        self.assertLess(gelesen, 64 << 20, "es wurden Gigabytes an Nullen geliefert")
        self.assertLess(time.monotonic() - start, 20)

    def test_loecher_unter_der_abbildgroesse_bleiben_erlaubt(self) -> None:
        """Gegenprobe: eine duenn besetzte Datei, deren Loecher ins Abbild passen, liest wie vorher."""
        b = Abbildbauer()
        a0, a2 = b.block(b"A" * BSIZE), b.block(b"C" * 100)
        b.inode(3, ufs.S_IFREG | 0o644, 2 * BSIZE + 100, direkt=[a0, 0, a2])
        self._wurzel(b, (3, "loch.bin"))
        leser = self._leser(b)
        self.assertEqual(b"A" * BSIZE + bytes(BSIZE) + b"C" * 100, b"".join(leser.lesen(leser.inode(3))))

    def test_viele_loecher_knapp_unter_dem_abbild(self) -> None:
        b = Abbildbauer(bloecke=64)
        groesse = 60 * BSIZE                                                       # alles Loch, aber kleiner als das Abbild (64 Bloecke)
        b.inode(3, ufs.S_IFREG | 0o644, groesse)
        self._wurzel(b, (3, "leer.bin"))
        leser = self._leser(b)
        self.assertEqual(groesse, len(b"".join(leser.lesen(leser.inode(3)))))


class TitelNachschlagTests(unittest.TestCase):
    """F-4: kein quadratisches oder kubisches Rechnen an feindlichem HTML; gleiche Treffer wie zuvor."""

    def test_unterbrochene_meta_tags_rechnen_nicht_kubisch(self) -> None:
        doc = "<meta property='og:title' " * 1000
        start = time.monotonic()
        self.assertEqual("", to.titel_aus_html(doc, "PPSA00001"))
        self.assertLess(time.monotonic() - start, 2.0)

    def test_unterbrochenes_h1_rechnet_nicht_quadratisch(self) -> None:
        doc = "<h1 " * 20000
        start = time.monotonic()
        self.assertEqual("", to.titel_aus_html(doc, ""))
        self.assertLess(time.monotonic() - start, 2.0)

    def test_h1_mit_viel_leerraum_ohne_ende_rechnet_nicht_quadratisch(self) -> None:
        """Pruefrunde 03.12.2026: ``<h1>`` + Leerzeichen ohne ``</h1>`` kostete mit 4000 Leerzeichen 4 s (quadratisch, GIL gehalten)."""
        for doc in ("<h1>" + " " * 200_000, "<h1>" + " " * 200_000 + "x", "<h1>" * 200_000):
            start = time.monotonic()
            self.assertEqual("", to.titel_aus_html(doc, ""))
            self.assertLess(time.monotonic() - start, 2.0, doc[:12])

    def test_langes_wort_ohne_gleichheitszeichen_in_vielen_meta_tags(self) -> None:
        """Die Attribut-Erkennung probierte in einem langen Wort jeden Anfang einzeln (500 Tags a 1900 Zeichen = 9,5 s)."""
        doc = ("<meta " + "a" * 1900 + ">") * 500
        start = time.monotonic()
        self.assertEqual("", to.titel_aus_html(doc, ""))
        self.assertLess(time.monotonic() - start, 2.0)

    def test_attribute_neben_langem_wort_werden_weiter_gefunden(self) -> None:
        doc = '<meta ' + "a" * 1500 + ' property="og:title" content="Gefunden">'
        self.assertEqual("Gefunden", to.titel_aus_html(doc, ""))

    def test_h1_mit_tags_darin_zaehlt_nicht_aber_ein_spaeteres_h1(self) -> None:
        """Wie das alte Muster ``[^<]``: ``<h1><span>X</span></h1>`` hat keinen reinen Text; das naechste ``<h1>`` schon."""
        self.assertEqual("Zweite", to.titel_aus_html("<h1><span>Erste</span></h1><h1>Zweite</h1>", ""))
        self.assertEqual("", to.titel_aus_html("<h1><span>Erste</span></h1>", ""))

    def test_h1_grenzen(self) -> None:
        self.assertEqual("", to.titel_aus_html("<h1>   </h1>", ""))
        self.assertEqual("", to.titel_aus_html("<h1>" + "y" * 301 + "</h1>", ""))
        self.assertEqual("y" * 300, to.titel_aus_html("<h1>" + "y" * 300 + "</h1>", ""))
        self.assertEqual("Titel", to.titel_aus_html("<H1 data-x='1'>\n\t Titel \n</H1>", ""))
        self.assertEqual("Titel", to.titel_aus_html("<h1>" + " " * 1500 + "Titel" + " " * 400 + "</h1>", ""))

    def test_nur_der_anfang_des_dokuments_zaehlt(self) -> None:
        spaet = "x" * (to.HTML_HOECHSTENS + 10) + '<meta property="og:title" content="Spaet">'
        self.assertEqual("", to.titel_aus_html(spaet, ""))
        self.assertEqual("", to.content_id_aus_html("y" * (to.HTML_HOECHSTENS + 10) + "UP8016-PPSA19015_00-0489895718491618", ""))

    def test_og_title_mit_praefix_und_seitenname(self) -> None:
        doc = '<head><meta property="og:title" content="PPSA19015: Arcade Game Zone - Prospero Patches"></head>'
        self.assertEqual("Arcade Game Zone", to.titel_aus_html(doc, "PPSA19015"))

    def test_content_vor_property(self) -> None:
        doc = '<meta content="Spielname" property="og:title">'
        self.assertEqual("Spielname", to.titel_aus_html(doc, ""))

    def test_apostroph_im_doppelt_gesetzten_wert(self) -> None:
        doc = """<meta property="og:title" content="Don't Starve">"""
        self.assertEqual("Don't Starve", to.titel_aus_html(doc, ""))

    def test_einfache_anfuehrungszeichen_und_grossschreibung(self) -> None:
        doc = "<META PROPERTY='og:title' CONTENT='Gross'>"
        self.assertEqual("Gross", to.titel_aus_html(doc, ""))

    def test_metadata_ist_kein_meta(self) -> None:
        doc = '<metadata property="og:title" content="Falsch"></metadata><h1>Richtig</h1>'
        self.assertEqual("Richtig", to.titel_aus_html(doc, ""))

    def test_rueckfaelle_twitter_und_h1(self) -> None:
        self.assertEqual("T", to.titel_aus_html('<meta name="twitter:title" content="T">', ""))
        self.assertEqual("H", to.titel_aus_html('<h1 class="x">  H  </h1>', ""))
        self.assertEqual("", to.titel_aus_html("<p>nichts</p>", ""))

    def test_og_title_geht_vor_twitter_und_h1(self) -> None:
        doc = '<meta name="twitter:title" content="T"><h1>H</h1><meta property="og:title" content="O">'
        self.assertEqual("O", to.titel_aus_html(doc, ""))

    def test_haupt_modul_hat_keine_unbegrenzte_tag_erkennung(self) -> None:
        """Wie Aufgabe 8 den Titel einer Seite aus dem HTML holt: das alte ``<[^>]+>`` ohne Obergrenze ist weg."""
        quelle = (ROOT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertNotIn('re.sub(r"<[^>]+>", " ", html)', quelle)

    # -- Pruefrunde 03.12.2026, B1: Cover-Adresse und Herausgeber (frueher eigene Muster im Hauptmodul) ---------------------------------

    def _in_zwei_sekunden(self, funktion, doc: str, erwartet: str) -> None:
        start = time.monotonic()
        self.assertEqual(erwartet, funktion(doc))
        self.assertLess(time.monotonic() - start, 2.0, doc[:40])

    def test_cover_unterbrochene_meta_tags_rechnen_nicht_kubisch(self) -> None:
        """Das alte ``<meta[^>]+name=...twitter:image[^>]+content=...`` rechnete bei 32 KiB solcher Anfaenge ohne ``>`` 32 s (gemessen)."""
        for doc in ("<meta name='twitter:image' " * 1200, "<meta name=image " * 2000, "<meta property='og:image' " * 1200):
            with self.subTest(doc=doc[:30]):
                self._in_zwei_sekunden(to.cover_url_aus_html, doc, "")

    def test_cover_langes_cdn_praefix_rechnet_nicht_quadratisch(self) -> None:
        """Die Adresse auf dem CDN hatte keine Obergrenze je Teil: ein MiB ``https://cdn.prosperopatches.com/titles/`` kostete 63 s."""
        doc = "https://cdn.prosperopatches.com/titles/" * 27_000                    # rund 1 MiB
        start = time.monotonic()
        treffer = to.cover_url_aus_html(doc)
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertTrue(treffer.startswith("https://cdn.prosperopatches.com/titles/"))
        self.assertLessEqual(len(treffer), len("https://cdn.prosperopatches.com/titles/") + 300)

    def test_herausgeber_ohne_ende_rechnet_nicht_quadratisch(self) -> None:
        """``Publisher\\s+(?:View\\s+)?(.+?)\\s+Publisher ID`` suchte von jedem ``Publisher `` bis zum Ende (128 KiB = 13,5 s)."""
        for text in ("Publisher " * 100_000, "Publisher View " * 70_000, "Publisher x " * 90_000):
            with self.subTest(text=text[:20]):
                self._in_zwei_sekunden(to.publisher_aus_text, text, "")

    def test_cover_wie_zuvor_bei_normalen_seiten(self) -> None:
        meta = to.cover_url_aus_html
        self.assertEqual("https://x/t.png", meta('<meta name="twitter:image" content="https://x/t.png"><meta property="og:image" content="https://x/o.png">'))
        self.assertEqual("O", meta('<meta property="og:image" content="O"><meta name="image" content="I">'))
        self.assertEqual("I", meta('<meta name="image" content=" I ">'))
        self.assertEqual("O", meta('<meta name="twitter:image" content=""><meta property="og:image" content="O">'), "ein leerer Wert zaehlt nicht")
        self.assertEqual("https://cdn.prosperopatches.com/titles/PPSA01/icon0.png",
                         meta('<img src="https://cdn.prosperopatches.com/titles/PPSA01/icon0.png" alt="x">'))
        self.assertEqual("https://cdn.prosperopatches.com/titles/PPSA01/icon0.webp",
                         meta('<a href="https://cdn.prosperopatches.com/titles/PPSA01/shot.jpg">a</a>'
                              '<img src="https://cdn.prosperopatches.com/titles/PPSA01/icon0.webp">'), "das Symbol geht vor einem anderen Bild")
        self.assertEqual("https://cdn.prosperopatches.com/titles/PPSA01/shot.jpg",
                         meta('<a href="https://cdn.prosperopatches.com/titles/PPSA01/shot.jpg">a</a>'))
        self.assertEqual("", meta("<p>nichts</p>"))
        self.assertEqual("", meta(""))

    def test_herausgeber_wie_zuvor_bei_normalen_seiten(self) -> None:
        publisher = to.publisher_aus_text
        self.assertEqual("Bandai Namco", publisher("Game X Publisher Bandai Namco Publisher ID 123"))
        self.assertEqual("Ubisoft", publisher("Publisher View Ubisoft Publisher ID 5"))
        self.assertEqual("Foo", publisher("Publisher - Foo Publisher ID 5"))
        self.assertEqual("", publisher("Publisher Foo"))
        self.assertEqual("", publisher(""))

    def test_haupt_modul_hat_keine_eigenen_cover_und_herausgeber_muster_mehr(self) -> None:
        quelle = (ROOT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertNotIn("cover_patterns", quelle)
        self.assertNotIn(r"(.+?)\s+Publisher ID", quelle)
        self.assertIn("titel_online.cover_url_aus_html(", quelle)
        self.assertIn("titel_online.publisher_aus_text(", quelle)

    # -- B2: ein ``>`` in einem Wert beendet den Tag nicht ----------------------------------------------------------------------------

    def test_groesserzeichen_im_wert_beendet_den_tag_nicht(self) -> None:
        """``<meta property="og:title" content="A > B">`` endete am ersten ``>``: der Wert blieb ohne Schlussanfuehrungszeichen, der Titel ging verloren."""
        self.assertEqual("A > B", to.titel_aus_html('<meta property="og:title" content="A > B">', ""))
        self.assertEqual("A > B", to.titel_aus_html("<meta property='og:title' content='A > B'>", ""))
        self.assertEqual("A > B", to.titel_aus_html('<meta content="A > B" property="og:title">', ""))
        self.assertEqual("Don't > Stop", to.titel_aus_html('<meta property="og:title" content="Don\'t > Stop">', ""))
        self.assertEqual("http://x/a>b.png", to.cover_url_aus_html('<meta property="og:image" content="http://x/a>b.png">'))

    def test_tag_ende(self) -> None:
        self.assertEqual(7, to._tag_ende('a="x>y">', 0))                  # das ``>`` im Wert zaehlt nicht
        self.assertEqual(9, to._tag_ende("a='x>y' b>", 0))
        self.assertEqual(4, to._tag_ende('a="x>', 0), "ein Anfuehrungszeichen ohne Gegenstueck gilt nicht als Wertanfang")
        self.assertEqual(-1, to._tag_ende("abc", 0))
        self.assertEqual(3, to._tag_ende("abc>def", 0))

    def test_anfuehrungszeichen_ohne_ende_rechnen_nicht_quadratisch(self) -> None:
        for doc in ('<meta a="' * 5000, "<meta a='" * 5000, "<meta " + '"' * 100_000, '<meta x=">' * 3000):
            with self.subTest(doc=doc[:20]):
                self._in_zwei_sekunden(lambda d: to.titel_aus_html(d, ""), doc, "")


class ZipVersionTests(_Ordner):
    """F-5: ein ZIP, dessen Version ``zipfile`` nicht kennt, ist ein Fall fuer 7-Zip bzw. ein Lesefehler - kein ``NotImplementedError``."""

    def _zip(self, version: "int | None") -> str:
        pfad = os.path.join(self.tmp, "spiel.zip")
        with zipfile.ZipFile(pfad, "w", zipfile.ZIP_STORED) as z:
            z.writestr("PPSA99008/eboot.bin", b"\x7fELF" + bytes(100))
            z.writestr("PPSA99008/sce_sys/param.json", b'{"titleId":"PPSA99008","titleName":"X"}')
        if version is not None:
            daten = bytearray(Path(pfad).read_bytes())
            kopf = daten.find(b"PK\x01\x02")
            self.assertGreaterEqual(kopf, 0)
            daten[kopf + 6] = version                      # "version needed to extract" im Zentralverzeichnis
            Path(pfad).write_bytes(daten)
        return pfad

    def test_unbekannte_version_wird_zum_7zip_fall(self) -> None:
        pfad = self._zip(158)
        with self.assertRaises(NotImplementedError):
            zipfile.ZipFile(pfad)                          # der Ausgangsfall: die Standardbibliothek weigert sich
        self.assertFalse(aq.zip_ist_aes(pfad))
        self.assertTrue(aq.zip_braucht_7zip(pfad))

    def test_lesebaum_meldet_baumfehler(self) -> None:
        pfad = self._zip(158)
        baum = ab.ZipBaum(pfad)
        try:
            with self.assertRaises(sb.BaumFehler):
                baum.dateien()
        finally:
            baum.schliessen()

    def test_app_paket_meldet_paketfehler(self) -> None:
        pfad = self._zip(158)
        with self.assertRaises(app_paket.PaketFehler) as ctx:
            app_paket.paket_lesen(pfad)
        self.assertEqual("apppaket.grund_kein_zip", ctx.exception.schluessel)

    def _zip_mit_param(self, param: bytes, aendern=None) -> str:
        pfad = os.path.join(self.tmp, "param.zip")
        with zipfile.ZipFile(pfad, "w", zipfile.ZIP_STORED) as z:
            z.writestr("PPSA99008/eboot.bin", b"\x7fELF" + bytes(100))
            z.writestr("PPSA99008/sce_sys/param.json", param)
        if aendern is not None:
            daten = bytearray(Path(pfad).read_bytes())
            kopf = daten.rfind(b"PK\x01\x02")              # das Zentralverzeichnis-Element der param.json (als zweites geschrieben)
            aendern(daten, kopf)
            Path(pfad).write_bytes(daten)
        return pfad

    def _paketfehler(self, pfad: str) -> str:
        with self.assertRaises(app_paket.PaketFehler) as ctx:
            app_paket.paket_lesen(pfad)
        return ctx.exception.schluessel

    def test_verschluesselte_param_json_ist_ein_paketfehler(self) -> None:
        """Pruefrunde 03.12.2026: ``archiv.read`` wirft bei einem verschluesselten Eintrag ``RuntimeError``; der Aufrufer faengt nur ``PaketFehler``."""
        def verschluesseln(daten, kopf):
            daten[kopf + 8] |= 0x01                        # allgemeines Bit 0: verschluesselt
        pfad = self._zip_mit_param(b'{"titleId":"PPSA99008"}', verschluesseln)
        with zipfile.ZipFile(pfad) as z, self.assertRaises(RuntimeError):
            z.read("PPSA99008/sce_sys/param.json")        # der Ausgangsfall
        self.assertEqual("apppaket.grund_param", self._paketfehler(pfad))

    def test_unbekanntes_komprimierverfahren_der_param_json_ist_ein_paketfehler(self) -> None:
        def verfahren(daten, kopf):
            daten[kopf + 10] = 99                          # Verfahren 99 kennt ``zipfile`` nicht
        pfad = self._zip_mit_param(b'{"titleId":"PPSA99008"}', verfahren)
        with zipfile.ZipFile(pfad) as z, self.assertRaises(NotImplementedError):
            z.read("PPSA99008/sce_sys/param.json")
        self.assertEqual("apppaket.grund_param", self._paketfehler(pfad))

    def test_zu_tief_verschachteltes_json_ist_ein_paketfehler(self) -> None:
        pfad = self._zip_mit_param(b"[" * 300_000)
        self.assertEqual("apppaket.grund_param", self._paketfehler(pfad))

    def test_riesige_param_json_wird_nicht_gelesen(self) -> None:
        pfad = self._zip_mit_param(b" " * (app_paket._PARAM_HOECHSTENS + 10))
        self.assertEqual("apppaket.grund_param", self._paketfehler(pfad))

    def test_gueltige_param_json_ueber_der_grenze_wird_wegen_der_groesse_abgelehnt(self) -> None:
        """B4: mit blossen Leerzeichen scheiterte schon das JSON-Parsen - hier ist die Datei gueltig, nur zu gross; nur die Grenze lehnt sie ab."""
        gueltig = b'{"titleId":"PPSA99008"}'
        klein = self._zip_mit_param(gueltig + b" " * 1000)
        self.assertEqual("PPSA99008", app_paket.paket_lesen(klein).kennung, "Gegenprobe: knapp unter der Grenze wird sie gelesen")
        gross = self._zip_mit_param(gueltig + b" " * app_paket._PARAM_HOECHSTENS)
        with zipfile.ZipFile(gross) as z:
            self.assertEqual("PPSA99008", json.loads(z.read("PPSA99008/sce_sys/param.json"))["titleId"])
        self.assertEqual("apppaket.grund_param", self._paketfehler(gross))

    @unittest.skipUnless(hasattr(zipfile, "ZIP_ZSTANDARD"), "dieses Python kennt Zstandard in ZIP nicht")
    def test_zstd_fehler_der_param_json_ist_ein_paketfehler(self) -> None:
        """B3: ein Eintrag mit Verfahren 93 (Zstandard) und unbrauchbaren Daten wirft den Fehler des zstd-Moduls, kein ``BadZipFile``."""
        def verfahren(daten, kopf):
            daten[kopf + 10] = 93
        pfad = self._zip_mit_param(b'{"titleId":"PPSA99008"}', verfahren)
        with zipfile.ZipFile(pfad) as z, self.assertRaises(Exception) as ausnahme:
            z.read("PPSA99008/sce_sys/param.json")
        self.assertIs(app_paket._ZstdFehler, type(ausnahme.exception), "der Ausgangsfall ist genau der Fehler, den app_paket kennen muss")
        self.assertEqual("apppaket.grund_param", self._paketfehler(pfad))

    def _zip_mit_ungueltigem_utf8_namen(self) -> str:
        """Ein ZIP, dessen erster Eintrag das UTF-8-Flag (Bit 11) hat, aber einen Namen, der kein UTF-8 ist (``\\xff``)."""
        pfad = self._zip(None)
        daten = bytearray(Path(pfad).read_bytes())
        kopf = daten.find(b"PK\x01\x02")
        self.assertGreaterEqual(kopf, 0)
        daten[kopf + 9] |= 0x08                              # allgemeines Bit 11: Name ist UTF-8
        daten[kopf + 46 + 3] = 0xFF                          # das vierte Zeichen des Namens (der Name folgt dem 46 Byte langen Kopf)
        Path(pfad).write_bytes(daten)
        return pfad

    def test_ungueltiger_utf8_name_ist_ein_fall_fuer_7zip_und_kein_absturz(self) -> None:
        """Pruefrunde 03.12.2026, B3: ``zipfile`` wirft beim Oeffnen ``UnicodeDecodeError`` (ein ``ValueError``); kein Aufrufer fing ihn."""
        pfad = self._zip_mit_ungueltigem_utf8_namen()
        with self.assertRaises(UnicodeDecodeError):
            zipfile.ZipFile(pfad)                            # der Ausgangsfall
        self.assertFalse(aq.zip_ist_aes(pfad))
        self.assertTrue(aq.zip_braucht_7zip(pfad), "7-Zip liest den Namen")
        self.assertIsNone(aq.entpackte_groesse(pfad))
        with self.assertRaises(aq.ArchivFehler):
            aq._zip_entpacken(pfad, os.path.join(self.tmp, "ziel"), None, None)
        baum = ab.ZipBaum(pfad)
        try:
            with self.assertRaises(sb.BaumFehler):
                baum.dateien()
        finally:
            baum.schliessen()
        self.assertEqual("apppaket.grund_kein_zip", self._paketfehler(pfad))

    def test_gegenprobe_normales_zip(self) -> None:
        pfad = self._zip(None)
        self.assertFalse(aq.zip_ist_aes(pfad))
        self.assertFalse(aq.zip_braucht_7zip(pfad))
        baum = ab.ZipBaum(pfad)
        try:
            # der Lesebaum nimmt den einen obersten Ordner des Archivs heraus
            self.assertEqual(["eboot.bin", "sce_sys/param.json"], sorted(d.rel for d in baum.dateien()))
        finally:
            baum.schliessen()
        self.assertEqual("PPSA99008", app_paket.paket_lesen(pfad).kennung)


def _leser_mit_fat(naechster, cluster_count: int = 100_000, cluster_size: int = 4096) -> "mkexfat.ExfatReader":
    """Ein Leser ohne Abbild, nur mit Geometrie und FAT-Abbildung - ``_iter_clusters`` braucht nichts weiter."""
    leser = mkexfat.ExfatReader.__new__(mkexfat.ExfatReader)
    leser.geometry = SimpleNamespace(cluster_size=cluster_size, cluster_count=cluster_count)
    leser._fat_next = naechster                                                 # type: ignore[method-assign]
    return leser


class ExfatFatSchleifeTests(_Ordner):
    """F-6: eine Schleife in der FAT-Kette ist ein ``ExfatError``; jede gueltige Kette, auch eine lange und zerstueckelte, liest wie vorher."""

    def test_selbstverweis_wird_erkannt(self) -> None:
        leser = _leser_mit_fat(lambda c: c)
        with self.assertRaises(mkexfat.ExfatError) as ctx:
            list(leser._iter_clusters(5, False, 70_000))
        self.assertIn("loops", str(ctx.exception))

    def test_schleife_mitten_in_der_kette_wird_erkannt(self) -> None:
        kette = {2: 3, 3: 4, 4: 5, 5: 3}                                           # 2 -> 3 -> 4 -> 5 -> 3 ... (kein Weg zurueck zum Anfang)
        leser = _leser_mit_fat(lambda c: kette[c])
        with self.assertRaises(mkexfat.ExfatError):
            list(leser._iter_clusters(2, False, 0))

    def test_lange_schleife_wird_nach_hoechstens_dem_doppelten_erkannt(self) -> None:
        """Eine Kette von 1000 Clustern, deren Ende auf Cluster 500 zeigt, liefert nicht ewig Cluster."""
        n = 1000
        leser = _leser_mit_fat(lambda c: c + 1 if c < n + 1 else 500)
        geliefert = []
        with self.assertRaises(mkexfat.ExfatError):
            for c in leser._iter_clusters(2, False, 0):
                geliefert.append(c)
        self.assertLess(len(geliefert), 4 * n)

    def test_schleife_vor_dem_ende_der_laenge_wird_erkannt(self) -> None:
        """Der Ausgangsfall: Laenge 70 000 Byte bei 32-KiB-Clustern (3 Cluster), FAT[erster] = erster."""
        leser = _leser_mit_fat(lambda c: c, cluster_size=32768)
        with self.assertRaises(mkexfat.ExfatError):
            list(leser._iter_clusters(7, False, 70_000))

    def test_gueltige_kette_bleibt_unveraendert(self) -> None:
        folge = list(range(2, 1002))
        naechster = {a: b for a, b in zip(folge, folge[1:])}
        naechster[folge[-1]] = 0xFFFFFFFF
        leser = _leser_mit_fat(lambda c: naechster[c])
        self.assertEqual(folge, list(leser._iter_clusters(2, False, 0)))

    def test_lange_zerstueckelte_kette_bleibt_unveraendert(self) -> None:
        import random
        folge = random.Random(20261203).sample(range(2, 50_002), 20_000)         # wild verteilt, jeder Cluster genau einmal
        naechster = {a: b for a, b in zip(folge, folge[1:])}
        naechster[folge[-1]] = 0xFFFFFFFF
        leser = _leser_mit_fat(lambda c: naechster[c], cluster_count=50_000)
        self.assertEqual(folge, list(leser._iter_clusters(folge[0], False, 0)))

    def test_kette_mit_laenge_endet_an_der_laenge(self) -> None:
        folge = [10, 40, 20]
        naechster = {10: 40, 40: 20, 20: 10}                                       # ein Ring, aber die Laenge (2 Cluster) endet davor
        leser = _leser_mit_fat(lambda c: naechster[c], cluster_size=4096)
        self.assertEqual(folge[:2], list(leser._iter_clusters(10, False, 2 * 4096)))

    def test_kurze_datei_auf_kette_a_b_a_wird_nicht_still_gelesen(self) -> None:
        """Pruefrunde 03.12.2026: Brent sieht die Schleife erst spaeter; eine Datei von 3 Clustern auf ``A -> B -> A`` kam als A, B, A durch."""
        naechster = {10: 40, 40: 10}
        leser = _leser_mit_fat(lambda c: naechster[c], cluster_size=4096)
        geliefert: list = []
        with self.assertRaises(mkexfat.ExfatError) as ctx:
            for c in leser._iter_clusters(10, False, 3 * 4096):
                geliefert.append(c)
        self.assertIn("twice", str(ctx.exception))
        self.assertEqual([10, 40], geliefert, "der doppelte Cluster darf nicht mehr geliefert werden")

    def test_wiederholung_hinter_dem_4096_cluster_erkennt_brent(self) -> None:
        """Ohne die Bitmap (Runde 4: ``_SCHLEIFEN_BITMAP_MAX = 0``, wie bei einem sehr grossen Volume) ist allein Brent zustaendig - und der Text
        sagt es (``loops back``); die alte Obergrenze ``seen > cluster_count + 2`` haette erst nach 100003 Clustern mit anderem Text geworfen."""
        n = 6000
        leser = _leser_mit_fat(lambda c: c + 1 if c < n + 1 else 5000, cluster_count=100_000)
        leser._SCHLEIFEN_BITMAP_MAX = 0
        geliefert = 0
        with self.assertRaises(mkexfat.ExfatError) as ctx:
            for _c in leser._iter_clusters(2, False, 0):
                geliefert += 1
        self.assertIn("loops back", str(ctx.exception))
        self.assertLess(geliefert, 3 * n, "Brent sieht die Schleife nach wenigen Runden, nicht erst nach 100003 Clustern")

    def test_ring_an_der_grenze_der_genau_gemerkten_cluster(self) -> None:
        """B4: die ersten 4096 Cluster (2 .. 4097) merkt sich ``_iter_clusters`` genau (``visits ... twice``) - auch ohne Bitmap und auch dann, wenn
        die Kette erst weit dahinter auf einen von ihnen zurueckzeigt (Runde 5); zeigt sie auf einen Cluster dahinter (ab 4098), erkennt Brent die
        Schleife (``loops back``); mit der Bitmap (Normalfall, Runde 4) ist es auch dort genau."""
        faelle = ((100, 2, "twice"), (4095, 2, "twice"), (4096, 2, "twice"), (4097, 2, "twice"), (6000, 2, "twice"), (6000, 4096, "twice"),
                  (6000, 4097, "twice|loops back"),    # 4097 ist zugleich Brents Marke nach 4095 Schritten: je nachdem, was zuerst greift
                  (6000, 4098, "loops back"), (6000, 5000, "loops back"))
        for laenge, ziel, wortlaut in faelle:
            with self.subTest(laenge=laenge, ziel=ziel):
                # eine Kette aus ``laenge`` Clustern 2 .. laenge+1, deren letzter auf ``ziel`` zurueckzeigt
                leser = _leser_mit_fat(lambda c, n=laenge, z=ziel: c + 1 if c < n + 1 else z, cluster_count=100_000)
                leser._SCHLEIFEN_BITMAP_MAX = 0
                geliefert = 0
                with self.assertRaises(mkexfat.ExfatError) as ctx:
                    for _c in leser._iter_clusters(2, False, 0):
                        geliefert += 1
                self.assertRegex(str(ctx.exception), wortlaut)
                self.assertLess(geliefert, 3 * laenge + 10, "die Schleife wird nach hoechstens wenigen Runden erkannt")

    def test_ohne_fat_kette_wird_nichts_geprueft(self) -> None:
        """NoFatChain: zusammenhaengend, die FAT wird gar nicht gelesen."""
        def verboten(_c: int) -> int:
            raise AssertionError("die FAT darf nicht gelesen werden")
        leser = _leser_mit_fat(verboten, cluster_size=4096)
        self.assertEqual([5, 6, 7], list(leser._iter_clusters(5, True, 3 * 4096)))

    def test_ganzes_abbild_mit_schleife_liest_nicht_still_falsch(self) -> None:
        """Vom Programm gebautes exFAT: NoFatChain loeschen und ``FAT[erster] = erster`` setzen (wie die Mutante)."""
        quelle = os.path.join(self.tmp, "quelle")
        os.makedirs(os.path.join(quelle, "data"))
        inhalt = _zufall(70_000, 11)
        Path(quelle, "data", "a.bin").write_bytes(inhalt)
        abbild = bytearray(b"".join(iter_exfat_image(Path(quelle), cluster_size=32768)))
        leser = mkexfat.ExfatReader(io.BytesIO(bytes(abbild)))
        eintrag = next(e for e in self._alle(leser.root_entries()) if e.rel_path == "data/a.bin")
        # Gegenprobe zuerst: unversehrt liest dieselbe Datei den Inhalt
        self.assertEqual(inhalt, b"".join(leser.read_file(eintrag)))
        fat_ab = leser.geometry.fat_offset_sectors * leser.geometry.bytes_per_sector
        struct.pack_into("<I", abbild, fat_ab + eintrag.first_cluster * 4, eintrag.first_cluster)      # FAT[erster] = erster
        kaputt = mkexfat.ExfatReader(io.BytesIO(bytes(abbild)))
        e2 = next(e for e in self._alle(kaputt.root_entries()) if e.rel_path == "data/a.bin")
        e2.no_fat_chain = False                                                      # das Flag steht im Verzeichnis; hier am Eintrag
        with self.assertRaises(mkexfat.ExfatError):
            b"".join(kaputt.read_file(e2))

    @staticmethod
    def _alle(eintraege) -> list:
        aus: list = []

        def gehen(liste) -> None:
            for e in liste:
                aus.append(e)
                kinder = getattr(e, "children", None)
                if kinder:
                    gehen(kinder)
        gehen(eintraege)
        return aus


if __name__ == "__main__":
    unittest.main()
