# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Pruefrunde 4 (Agent "formate"): die Befunde F1 bis F6 an den Parsern und Formaten.

* F1  ``_meta_tags``: ``<meta `` mal 166, dann 1001 Anfuehrungszeichen und ``>``, auf 1 MiB wiederholt, rechnete 18 s (jeder Anfang las dieselben
      bis zu 500 Paare neu) - jetzt hoechstens 32 Werte je Tag und 2000 Tags je Dokument.
* F2  ein doppeltes oder fehlendes Anfuehrungszeichen in einem ``<meta>`` nahm die Tags dahinter mit: der Titel wurde ``width=device-width, ...``.
* F3  exFAT: eine Schleife in der FAT-Kette ab 4096 Clustern blieb bei endlicher Dateilaenge unerkannt (12768 doppelte Cluster ohne Fehler).
* F4  ``ExfatBaum``: ``RecursionError`` bei Ordnern ab etwa 520 Ebenen entkam (``PfsBaum`` uebersetzt ihn).
* F5  ``ZipBaum``: ein beschaedigter BZip2-Eintrag warf ``OSError("Invalid data stream")`` ohne Dateinamen.
* F6  ``publisher_aus_text``: ``Publisher`` und 100000 Leerzeichen rechneten quadratisch (25 s).
"""
from __future__ import annotations

import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
import warnings
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "MkPFS-1.1.0"))
sys.path.insert(0, str(ROOT / "tests"))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("gp4_runde4")

from mkpfs import exfat as mkexfat                               # noqa: E402
from mkpfs.exfat_writer import iter_exfat_image_liste            # noqa: E402

from ps5_validator.utils import archiv_baum as ab                 # noqa: E402
from ps5_validator.utils import spielbaum as sb                   # noqa: E402
from ps5_validator.utils import titel_online as to                # noqa: E402

#: Soviel darf eine Auswertung auf 1 MiB hoechstens brauchen; gemessen sind es 0,04 s (vorher 18 s).
GRENZE_S = 2.0


def _dauer(funktion, *args) -> float:
    t = time.perf_counter()
    funktion(*args)
    return time.perf_counter() - t


class MetaTagTests(unittest.TestCase):
    """F1 und F2."""

    @staticmethod
    def _block(anfaenge: int, anfuehrungszeichen: int) -> str:
        """``<meta `` mehrfach, dann viele Anfuehrungszeichen, ``>`` und ein Anfuehrungszeichen - das Paar ueberspannt das ``>``."""
        return "<meta " * anfaenge + '"' * anfuehrungszeichen + ">" + '"'

    def test_dichte_anfuehrungszeichen_ueber_viele_meta_anfaenge_rechnen_linear(self) -> None:
        for anfaenge, zeichen in ((166, 1001), (300, 201), (100, 1000), (50, 1500)):
            block = self._block(anfaenge, zeichen)
            doc = (block * (to.HTML_HOECHSTENS // len(block) + 1))[:to.HTML_HOECHSTENS]
            with self.subTest(anfaenge=anfaenge, zeichen=zeichen):
                self.assertLess(_dauer(to._meta_tags, doc), GRENZE_S)
                self.assertLess(_dauer(to.titel_aus_html, doc, "PPSA19015"), GRENZE_S)
                self.assertLess(_dauer(to.cover_url_aus_html, doc), GRENZE_S)

    def test_ein_tag_hat_hoechstens_32_werte_in_anfuehrungszeichen(self) -> None:
        for werte, erwartet_gefunden in ((30, True), (32, True), (40, False)):
            doc = "<meta " + 'a="x" ' * werte + ">"
            with self.subTest(werte=werte):
                ende = to._tag_ende(doc, 5)
                self.assertEqual(len(doc) - 1 if erwartet_gefunden else -1, ende)

    def test_hoechstens_2000_meta_anfaenge_je_dokument(self) -> None:
        self.assertEqual(2000, len(to._meta_tags('<meta a="1">' * 3000)))
        self.assertEqual(1500, len(to._meta_tags('<meta a="1">' * 1500)))

    SEITE_DOPPELT = ('<meta name="viewport" content="width=device-width, initial-scale=1"">\n'
                     '<meta property="og:title" content="PPSA19015: Arcade Game Zone - Prospero Patches">\n'
                     '<meta property="og:image" content="https://cdn.prosperopatches.com/titles/PPSA19015/icon0.png">')
    SEITE_FEHLT = ('<meta name="description" content="Patches fuer Arcade Game Zone>\n'
                   '<meta property="og:title" content="PPSA19015: Arcade Game Zone - Prospero Patches">')

    def test_doppeltes_schlusszeichen_nimmt_die_folgetags_nicht_mit(self) -> None:
        self.assertEqual("Arcade Game Zone", to.titel_aus_html(self.SEITE_DOPPELT, "PPSA19015"))
        self.assertEqual("https://cdn.prosperopatches.com/titles/PPSA19015/icon0.png", to.cover_url_aus_html(self.SEITE_DOPPELT))

    def test_fehlendes_schlusszeichen_nimmt_die_folgetags_nicht_mit(self) -> None:
        self.assertEqual("Arcade Game Zone", to.titel_aus_html(self.SEITE_FEHLT, "PPSA19015"))

    def test_gerade_ein_fremdwert_wird_nie_zum_titel(self) -> None:
        self.assertNotIn("width=device-width", to.titel_aus_html(self.SEITE_DOPPELT, "PPSA19015"))

    def test_wert_mit_groesser_und_kleiner_als_bleibt_ganz(self) -> None:
        """Runde 5: ``<`` samt Buchstabe in einem Wert in Anfuehrungszeichen ist gueltiges HTML5 und bleibt Teil des Titels (das alte Muster las ihn auch)."""
        for wert in ("A < B > C", "Rainbow Six <Siege>", "A <b>x</b> B", "Tom & Jerry <3", "x>y"):
            with self.subTest(wert=wert):
                doc = '<meta property="og:title" content="%s"><meta name="x" content="y">' % wert
                self.assertEqual(wert, to.titel_aus_html(doc))
        self.assertEqual("A <B> C", to.titel_aus_html("<meta property='og:title' content='A <B> C'>"))
        self.assertEqual("Wert > mit Pfeil", to.titel_aus_html('<meta content="Wert > mit Pfeil" property="og:title">'))

    def test_meta_im_wert_ohne_attribute_ist_text_und_kein_vergessenes_schlusszeichen(self) -> None:
        """Runde 6, B1: ``<metadata>`` oder ``<meta>`` in einem Wert ist Text; nur ein neues ``<meta `` MIT Attributen zeigt ein vergessenes
        Schlusszeichen an."""
        for wert in ("Edit <metadata> here", "Use the <meta> tag", "A <meta/> B", "x <META>y"):
            with self.subTest(wert=wert):
                doc = '<meta property="og:title" content="%s"><meta name="x" content="y">' % wert
                self.assertEqual(wert, to.titel_aus_html(doc))
        # das vergessene Schlusszeichen vor einem echten Tag nimmt die Tags dahinter weiter nicht mit
        self.assertEqual("T", to.titel_aus_html('<meta name="a" content="b>\n<meta property="og:title" content="T">'))
        self.assertEqual("T", to.titel_aus_html('<meta name="a" content="b>\n<META\tproperty="og:title" content="T">'))

    def test_ein_wert_der_von_einem_meta_tag_erzaehlt_bleibt_ganz(self) -> None:
        """Runde 8, R8-4: ``<meta `` mit Attribut in einem Wert galt als vergessenes Schlusszeichen, auch wenn der Wert auf Text endet - der Titel
        ging verloren. Vergessen ist das Zeichen nur, wenn im "Wert" ein ``<meta`` mit Attributzuweisung (``name=``) steht (Runde 9, B1)."""
        for wert in ("How to use <meta charset> tags", "A <meta name> B", "x <META http-equiv> y"):
            with self.subTest(wert=wert):
                doc = '<meta property="og:title" content="%s"><meta name="x" content="y">' % wert
                self.assertEqual(wert, to.titel_aus_html(doc))
        self.assertEqual("T", to.titel_aus_html('<meta name="a" content="b>\n<meta property="og:title" content="T">'))
        self.assertEqual("T", to.titel_aus_html('<meta name="a" content="b>\n<meta property = "og:title" content="T">'))

    def test_vergessenes_schlusszeichen_vor_einem_apostroph_oder_json_ld_nimmt_og_title_nicht_mit(self) -> None:
        """Runde 9, B1: Seit Runde 8 galt das Zeichen nur als vergessen, wenn das naechste gleiche Anfuehrungszeichen hinter ``=`` stand. Ein
        Apostroph im Titel, ein ``"`` in JSON-LD oder im Titel schloss den "Wert" dann - og:title ging verloren oder Markup wurde zum Titel."""
        marvel = "PPSA01234: Marvel's Spider-Man 2 - Prospero Patches"
        for doc, tid, erwartet in (
                ("<meta name='description' content='Patches fuer Marvel>\n"
                 '<meta property="og:title" content="%s">\n'
                 '<meta name="twitter:image" content="https://cdn.prosperopatches.com/titles/PPSA01234/icon0.png">' % marvel,
                 "PPSA01234", "Marvel's Spider-Man 2"),
                ('<meta name="description" content="Patches fuer Arcade Game Zone>\n'
                 "<meta property='og:title' content='PPSA19015: Arcade Game Zone - Prospero Patches'>\n"
                 '<script type=application/ld+json>{"@context":"https://schema.org"}</script>', "PPSA19015", "Arcade Game Zone"),
                ('<meta name="description" content="Bla>\n' "<meta property='og:title' content='Say \"Hi\"'>", "", 'Say "Hi"'),
                ("<meta name='twitter:title' content='Spider-Man>\n" '<meta property="og:title" content="%s">' % marvel,
                 "PPSA01234", "Marvel's Spider-Man 2")):
            with self.subTest(doc=doc[:50]):
                titel = to.titel_aus_html(doc, tid)
                self.assertEqual(erwartet, titel)
                self.assertNotIn("<", titel, "nie Markup im Titel")

    def test_vergessenes_schlusszeichen_vor_einem_tag_mit_wertlosem_ersten_attribut(self) -> None:
        """Runde 10, A: Die Regel aus Runde 9 sah nur das erste Attribut an - ``<meta itemprop property="og:title" ...>`` oder ``<meta data-rh
        property=...>`` hinter einem vergessenen Schlusszeichen wurde mitverschluckt, der Titel war leer."""
        for doc, tid, erwartet in (
                ('<meta name="d" content="Bla>\n<meta itemprop property="og:title" content="T">', "", "T"),
                ('<meta name="description" content="Patches fuer Arcade Game Zone>\n'
                 '<meta data-rh property="og:title" content="PPSA19015: Arcade Game Zone - Prospero Patches">', "PPSA19015", "Arcade Game Zone"),
                ("<meta name='d' content='Bla>\n<META\tdata-rh\nproperty='og:title' content='T'>", "", "T")):
            with self.subTest(doc=doc[:50]):
                self.assertEqual(erwartet, to.titel_aus_html(doc, tid))
        for wert in ("How to use <meta charset> tags", "A <meta name> B", "x <META http-equiv> y", "A <meta itemprop> B"):
            with self.subTest(wert=wert):
                self.assertEqual(wert, to.titel_aus_html('<meta property="og:title" content="%s"><meta name="x" content="y">' % wert))

    def test_ein_anfuehrungszeichen_ohne_gleichheitszeichen_macht_keinen_wert_auf(self) -> None:
        """HTML5: ein Wert beginnt hinter ``=``; ein verirrtes Zeichen davor oder dahinter ist Teil des Namens, nicht der Anfang eines langen Werts."""
        for doc in ('<meta name="a" content="b"" ><meta property="og:title" content="T">',
                    "<meta name='a' content='b'' ><meta property='og:title' content='T'>",
                    '<meta name="a" "content="b" ><meta property="og:title" content="T">'):
            with self.subTest(doc=doc):
                self.assertEqual("T", to.titel_aus_html(doc))

    def test_gewohnte_seite_bleibt_wie_vorher(self) -> None:
        doc = ('<html><head><meta charset="utf-8"><title>x</title>'
               "<meta property='og:title' content='PPSA19015: Arcade Game Zone - Prospero Patches'>"
               '<meta name="twitter:image" content="https://cdn.prosperopatches.com/titles/PPSA19015/icon0.webp"></head></html>')
        self.assertEqual("Arcade Game Zone", to.titel_aus_html(doc, "PPSA19015"))
        self.assertEqual("https://cdn.prosperopatches.com/titles/PPSA19015/icon0.webp", to.cover_url_aus_html(doc))


class PublisherTests(unittest.TestCase):
    """F6."""

    def test_leerraumkette_rechnet_nicht_quadratisch(self) -> None:
        for text in ("Publisher" + " " * 100_000, "Publisher " * 50_000, " Publisher I" * 80_000, "Publisher View " * 60_000):
            with self.subTest(text=text[:20]):
                t = time.perf_counter()
                self.assertEqual("", to.publisher_aus_text(text))
                self.assertLess(time.perf_counter() - t, GRENZE_S)

    def test_leerraum_im_namen_wird_zu_einem_zeichen(self) -> None:
        self.assertEqual("Acme Corp", to.publisher_aus_text("Publisher   Acme \t Corp  \n Publisher ID 123"))

    def test_gewohnter_text_bleibt_wie_vorher(self) -> None:
        self.assertEqual("Acme", to.publisher_aus_text("Game Publisher View Acme Publisher ID: 7"))
        self.assertEqual("Acme", to.publisher_aus_text("Publisher Acme Publisher ID"))
        self.assertEqual("", to.publisher_aus_text("nichts davon"))


def _leser_mit_fat(naechster, cluster_count: int = 100_000, cluster_size: int = 4096) -> "mkexfat.ExfatReader":
    """Ein Leser ohne Abbild, nur mit Geometrie und FAT-Abbildung - ``_iter_clusters`` braucht nichts weiter."""
    leser = mkexfat.ExfatReader.__new__(mkexfat.ExfatReader)
    leser.geometry = SimpleNamespace(cluster_size=cluster_size, cluster_count=cluster_count)
    leser._fat_next = naechster                                                 # type: ignore[method-assign]
    return leser


class ExfatSchleifeHinter4096Tests(unittest.TestCase):
    """F3: ab 4096 Clustern gilt die Bitmap; die ersten 4096 hat weiter die Menge."""

    def _lauf(self, leser, erster: int, laenge: int) -> "tuple[list[int], Exception | None]":
        geliefert: list[int] = []
        try:
            for c in leser._iter_clusters(erster, False, laenge):
                geliefert.append(c)
        except mkexfat.ExfatError as fehler:
            return geliefert, fehler
        return geliefert, None

    def test_schleife_bei_endlicher_laenge_wird_hinter_dem_4096_cluster_erkannt(self) -> None:
        n = 5000                                                          # Cluster 2 .. 5001, der letzte zeigt auf 100 zurueck
        for ziel in (100, 2, 3, 4097, 4098):
            for zusatz in (1, 10, n):
                with self.subTest(ziel=ziel, zusatz=zusatz):
                    leser = _leser_mit_fat(lambda c, z=ziel: c + 1 if c < n + 1 else z, cluster_size=4096)
                    geliefert, fehler = self._lauf(leser, 2, (n + zusatz) * 4096)
                    self.assertIsNotNone(fehler, "die Schleife muss ein Fehler sein, nicht ein stilles Lesen")
                    self.assertRegex(str(fehler), "twice|loops back")      # Brent sieht den Rueckverweis auf seine Marke zuerst
                    self.assertEqual(list(range(2, n + 2)), geliefert, "kein Cluster doppelt geliefert")

    def test_ein_gib_mit_32_kib_clustern_und_rueckverweis_liest_nicht_still(self) -> None:
        """Der gemessene Fall: 1 GiB (32768 Cluster a 32 KiB), FAT von Cluster 20000 zeigt auf Cluster 100 - vorher 12768 doppelte Cluster, kein Fehler."""
        leser = _leser_mit_fat(lambda c: 100 if c == 20000 else c + 1, cluster_count=32768, cluster_size=32768)
        geliefert, fehler = self._lauf(leser, 2, 1 << 30)
        self.assertIsNotNone(fehler)
        self.assertEqual(len(set(geliefert)), len(geliefert), "kein Cluster doppelt")

    def test_gueltige_lange_kette_mit_laenge_liest_vollstaendig(self) -> None:
        import random
        folge = random.Random(20261203).sample(range(2, 60_002), 30_000)       # wild verteilt, jeder Cluster genau einmal
        naechster = {a: b for a, b in zip(folge, folge[1:])}
        naechster[folge[-1]] = 0xFFFFFFFF
        leser = _leser_mit_fat(lambda c: naechster[c], cluster_count=60_000)
        self.assertEqual(folge, list(leser._iter_clusters(folge[0], False, len(folge) * 4096)))
        self.assertEqual(folge, list(leser._iter_clusters(folge[0], False, 0)))

    def test_lueckenlose_kette_bis_zum_letzten_cluster_des_volumes(self) -> None:
        """Die Bitmap umfasst genau ``cluster_count`` Bits: der letzte Cluster (``cluster_count + 1``) hat noch sein Bit."""
        n = 6000
        leser = _leser_mit_fat(lambda c: c + 1 if c < n + 1 else 0xFFFFFFFF, cluster_count=n)
        self.assertEqual(list(range(2, n + 2)), list(leser._iter_clusters(2, False, 0)))

    def test_ausserhalb_des_volumes_bleibt_ein_fehler(self) -> None:
        n = 6000
        leser = _leser_mit_fat(lambda c: c + 1, cluster_count=n)
        geliefert, fehler = self._lauf(leser, 2, 0)
        self.assertIsNotNone(fehler)
        self.assertIn("outside the volume", str(fehler))
        self.assertEqual(n, len(geliefert))

    def test_bei_einem_riesigen_volume_bleibt_es_bei_brent(self) -> None:
        """Mehr Cluster als ``_SCHLEIFEN_BITMAP_MAX`` (ein erfundener Wert im Bootsektor): keine Bitmap von hunderten MiB, Brent erkennt die Schleife."""
        n = 6000
        leser = _leser_mit_fat(lambda c: c + 1 if c < n + 1 else 5000, cluster_count=4_000_000_000)
        with mock.patch.object(mkexfat, "bytearray", create=True, side_effect=AssertionError("keine Bitmap")) as bitmap:
            geliefert, fehler = self._lauf(leser, 2, 0)
        bitmap.assert_not_called()
        self.assertIsNotNone(fehler)
        self.assertIn("loops back", str(fehler))
        self.assertLess(len(geliefert), 3 * n)

    def test_bei_einem_riesigen_volume_erkennt_die_menge_der_ersten_4096_auch_hinter_dem_4096_cluster_einen_rueckverweis(self) -> None:
        """Runde 5: ohne Bitmap blieb die Menge der ersten 4096 hinter dem 4096. Cluster ungefragt - ein Rueckverweis auf einen von ihnen bei
        endlicher Laenge kam als doppelte Cluster ohne Fehler durch (Brent allein sieht ihn erst spaeter)."""
        n = 5000                                                          # Cluster 2 .. 5001, der letzte zeigt auf 100 zurueck
        leser = _leser_mit_fat(lambda c: c + 1 if c < n + 1 else 100, cluster_count=4_000_000_000)
        geliefert, fehler = self._lauf(leser, 2, (n + 10) * 4096)
        self.assertIsNotNone(fehler)
        self.assertIn("twice", str(fehler))
        self.assertEqual(list(range(2, n + 2)), geliefert)

    @staticmethod
    def _abbild_mit_fat(eintraege: dict, cluster_count: int, fat_eintraege: int) -> "mkexfat.ExfatReader":
        """Ein Leser auf einer echten FAT in einem ``BytesIO``: ``fat_eintraege`` Eintraege hinter einem Sektor, dahinter Daten fuer ebenso viele
        Cluster zu 512 Bytes (seit Runde 8 begrenzen auch sie die Bitmap); ``cluster_count`` steht frei."""
        import io
        heap = 1 + (4 * fat_eintraege + 511) // 512
        roh = bytearray(512 * heap + 512 * fat_eintraege)
        for cluster, folge in eintraege.items():
            struct.pack_into("<I", roh, 512 + cluster * 4, folge)
        leser = mkexfat.ExfatReader.__new__(mkexfat.ExfatReader)
        leser._fh = io.BytesIO(bytes(roh))
        leser._fat = None
        leser._fat_versucht = True                                              # die FAT je Eintrag aus dem Abbild lesen, nicht laden
        leser.geometry = SimpleNamespace(cluster_size=512, cluster_count=cluster_count, bytes_per_sector=512, fat_offset_sectors=1,
                                         cluster_heap_offset_sectors=heap)
        return leser

    def test_ein_erfundener_clusterwert_im_bootsektor_schaltet_die_bitmap_nicht_ab(self) -> None:
        """Runde 6, B2: ``cluster_count`` ueber 16 Mio. (nur im Bootsektor, das Abbild ist klein) lieferte bei einem Rueckverweis hinter dem 4096.
        Cluster doppelte Cluster ohne Fehler; die Bitmap reicht jetzt nur so weit wie FAT und Cluster-Daten im Abbild (Runde 8)."""
        n = 20_000                                                        # Cluster 2 .. 20001, der letzte zeigt auf 5000 zurueck
        eintraege = {c: c + 1 for c in range(2, n + 1)}
        eintraege[n + 1] = 5000
        for cluster_count in (16_777_216, 16_777_217, 4_000_000_000):
            for zusatz in (5_000, 20_000):
                with self.subTest(cluster_count=cluster_count, zusatz=zusatz):
                    leser = self._abbild_mit_fat(eintraege, cluster_count, n + 10)
                    geliefert, fehler = self._lauf(leser, 2, (n + zusatz) * 4096)
                    self.assertIsNotNone(fehler, "die Schleife muss ein Fehler sein, nicht ein stilles Lesen")
                    self.assertIn("twice", str(fehler))
                    self.assertEqual(list(range(2, n + 2)), geliefert, "kein Cluster doppelt geliefert")

    def test_bitmap_cluster_ist_durch_die_fat_im_abbild_begrenzt(self) -> None:
        """Seit Runde 8 setzt im gewohnten Abbild die Datengrenze den Wert (30000); die FAT-Grenze greift, wenn die FAT weiter hinten liegt
        und weniger Eintraege im Abbild hat, als es Daten-Cluster gibt (Runde 9, B5: das pruefte kein Test mehr)."""
        leser = self._abbild_mit_fat({}, 4_000_000_000, 30_000)
        self.assertEqual(30_000, leser._bitmap_cluster())
        self.assertEqual(leser._fh.tell(), 0, "die Leseposition bleibt, wie sie war")
        hinten = self._abbild_mit_fat({}, 4_000_000_000, 30_000)
        sektoren = len(hinten._fh.getvalue()) // 512
        hinten.geometry.fat_offset_sectors = sektoren - 25                    # die FAT in den letzten 25 Sektoren: 25 * 512 / 4 Eintraege
        self.assertEqual(25 * 512 // 4, hinten._bitmap_cluster(), "die FAT im Abbild begrenzt, nicht die 30000 Daten-Cluster")
        klein = self._abbild_mit_fat({}, 1_000_000, 30_000)
        self.assertEqual(1_000_000, klein._bitmap_cluster(), "bis zur Grenze gilt cluster_count")
        riesig = self._abbild_mit_fat({}, 4_000_000_000, 10)

        class _GrosseDatei:
            """Nur die Groesse: FAT und Daten fuer 17 Mio. Cluster zu 512 Bytes, ohne sie im Speicher zu halten."""
            pos = 0

            def tell(self) -> int:
                return self.pos

            def seek(self, versatz: int, wie: int = 0) -> int:
                self.pos = 2 * 512 + 512 * 17_000_000 if wie == 2 else versatz
                return self.pos

        riesig._fh = _GrosseDatei()
        self.assertEqual(0, riesig._bitmap_cluster(), "Daten fuer mehr Cluster als die Grenze: keine Bitmap, es bleibt bei Brent")
        self.assertEqual(0, riesig._fh.pos)

    def test_ohne_abbildgroesse_bleibt_es_bei_brent(self) -> None:
        leser = _leser_mit_fat(lambda c: c, cluster_count=4_000_000_000)            # kein ``_fh`` und keine Geometrie der FAT
        self.assertEqual(0, leser._bitmap_cluster())

    def test_gueltige_lange_kette_auf_grossem_bootsektorwert_liest_vollstaendig(self) -> None:
        n = 20_000
        eintraege = {c: c + 1 for c in range(2, n + 1)}
        eintraege[n + 1] = 0xFFFFFFFF
        leser = self._abbild_mit_fat(eintraege, 4_000_000_000, n + 10)
        geliefert, fehler = self._lauf(leser, 2, 0)
        self.assertIsNone(fehler)
        self.assertEqual(list(range(2, n + 2)), geliefert)

    def test_kleine_ketten_legen_keine_bitmap_an(self) -> None:
        leser = _leser_mit_fat(lambda c: c + 1 if c < 1001 else 0xFFFFFFFF)
        with mock.patch.object(mkexfat, "bytearray", create=True, side_effect=AssertionError("keine Bitmap")) as bitmap:
            self.assertEqual(list(range(2, 1002)), list(leser._iter_clusters(2, False, 0)))
        bitmap.assert_not_called()

    def test_bitmap_cluster_ist_auch_durch_die_daten_im_abbild_begrenzt(self) -> None:
        """Runde 8, R8-3: 100 MiB mit 512-Byte-Clustern haben 26 Mio. FAT-Eintraege, aber Daten nur fuer 204798 Cluster - bei einem erfundenen
        ``cluster_count`` galt die FAT, lag ueber der Grenze und schaltete die Bitmap ab."""
        leser = self._abbild_mit_fat({}, 4_000_000_000, 10)
        leser._fh = _DuenneDatei(100 * 1024 * 1024, {})
        self.assertEqual((100 * 1024 * 1024 - 2 * 512 + 511) // 512, leser._bitmap_cluster())
        self.assertEqual(0, leser._fh.pos, "die Leseposition bleibt, wie sie war")

    def test_schleife_in_einem_abbild_mit_grosser_fat_kommt_ohne_doppelte_cluster(self) -> None:
        """Runde 8, R8-3: dasselbe Abbild mit einer Kette 2 .. 20001 und dem Rueckverweis auf 5000 - ohne Bitmap sah Brent die Schleife erst
        nach dem Ende der Datei, die Cluster 5000 .. kamen doppelt und ohne Fehler."""
        n = 20_000
        eintraege = {c: c + 1 for c in range(2, n + 1)}
        eintraege[n + 1] = 5000
        leser = self._abbild_mit_fat({}, 4_000_000_000, 10)
        leser._fh = _DuenneDatei(100 * 1024 * 1024, eintraege)
        geliefert, fehler = self._lauf(leser, 2, (n + 5000) * 512)
        self.assertIsNotNone(fehler, "die Schleife muss ein Fehler sein, nicht ein stilles Lesen")
        self.assertIn("twice", str(fehler))
        self.assertEqual(list(range(2, n + 2)), geliefert, "kein Cluster doppelt geliefert")


class _DuenneDatei:
    """Ein grosses Abbild ohne Speicher: gesetzt sind nur die FAT-Eintraege aus ``eintraege`` (FAT ab Sektor 1), alles andere liest sich als Null."""

    def __init__(self, groesse: int, eintraege: dict) -> None:
        self.groesse, self.eintraege, self.pos = groesse, eintraege, 0

    def tell(self) -> int:
        return self.pos

    def seek(self, versatz: int, wie: int = 0) -> int:
        self.pos = self.groesse + versatz if wie == 2 else versatz
        return self.pos

    def read(self, anzahl: int) -> bytes:
        cluster = (self.pos - 512) // 4
        self.pos += anzahl
        return struct.pack("<I", self.eintraege.get(cluster, 0))[:anzahl]


def _bild(rel: str, inhalt: bytes = b"hello") -> bytes:
    return b"".join(iter_exfat_image_liste([(rel, len(inhalt), lambda: iter([inhalt]))]))


class ExfatBaumFehlerTests(unittest.TestCase):
    """F4."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_r4_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def test_zu_tiefe_ordner_werden_ein_baumfehler(self) -> None:
        pfad = self._datei("tief.exfat", _bild("/".join(["d"] * 520) + "/x.bin"))
        baum = sb.ExfatBaum(pfad)
        try:
            with self.assertRaises(sb.BaumFehler) as ctx:
                baum.dateien()
        finally:
            baum.schliessen()
        self.assertIn("exFAT-Abbild nicht lesbar", str(ctx.exception))

    def test_massige_tiefe_liest_wie_vorher(self) -> None:
        pfad = self._datei("flach.exfat", _bild("/".join(["d"] * 100) + "/x.bin"))
        baum = sb.ExfatBaum(pfad)
        try:
            self.assertEqual(1, len(baum.dateien()))
        finally:
            baum.schliessen()

    def test_lesefehler_aller_arten_werden_ein_baumfehler_mit_dateinamen(self) -> None:
        pfad = self._datei("klein.exfat", _bild("data/x.bin"))
        for fehler in (RecursionError("tief"), MemoryError(), OverflowError("gross"), IndexError("index"), struct.error("kurz")):
            with self.subTest(fehler=type(fehler).__name__):
                baum = sb.ExfatBaum(pfad)
                try:
                    datei = baum.dateien()[0]
                    with mock.patch.object(mkexfat.ExfatReader, "read_file", side_effect=fehler):
                        with self.assertRaises(sb.BaumFehler) as ctx:
                            b"".join(datei.lesen(1 << 16))
                    self.assertIn("x.bin", str(ctx.exception))
                    self.assertNotEqual("", str(ctx.exception).split(":", 1)[1].strip(), "auch ein MemoryError hat einen Text")
                finally:
                    baum.schliessen()

    def test_unversehrtes_abbild_liest_den_inhalt(self) -> None:
        pfad = self._datei("gut.exfat", _bild("data/x.bin", b"inhalt"))
        baum = sb.ExfatBaum(pfad)
        try:
            self.assertEqual(b"inhalt", b"".join(baum.dateien()[0].lesen(1 << 16)))
        finally:
            baum.schliessen()


class ZipBaumBzip2Tests(unittest.TestCase):
    """F5."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_r4z_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _beschaedigtes_zip(self) -> str:
        pfad = os.path.join(self.tmp, "spiel.zip")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(pfad, "w", zipfile.ZIP_BZIP2) as z:
                z.writestr("PPSA99008/eboot.bin", b"\x7fELF" + bytes(300))
                z.writestr("PPSA99008/sce_sys/param.json", b'{"titleId":"PPSA99008"}')
                z.writestr("PPSA99008/data/x.bin", bytes(range(256)) * 40)
        roh = bytearray(Path(pfad).read_bytes())
        name = b"PPSA99008/data/x.bin"
        datenstart = roh.find(name) + len(name)
        for versatz in (8, 12, 20):
            roh[datenstart + versatz] ^= 0xFF
        Path(pfad).write_bytes(bytes(roh))
        return pfad

    def test_ein_beschaedigter_bzip2_eintrag_wird_ein_baumfehler_mit_dateinamen(self) -> None:
        baum = ab.ZipBaum(self._beschaedigtes_zip())
        try:
            ergebnis = {}
            for datei in baum.dateien():
                try:
                    ergebnis[datei.rel] = b"".join(datei.lesen(1 << 16))
                except sb.BaumFehler as fehler:
                    ergebnis[datei.rel] = fehler
        finally:
            baum.schliessen()
        kaputt = [rel for rel, wert in ergebnis.items() if isinstance(wert, sb.BaumFehler)]
        self.assertEqual(["data/x.bin"], kaputt, ergebnis)
        self.assertIn("x.bin", str(ergebnis["data/x.bin"]))
        self.assertIsInstance(ergebnis["eboot.bin"], bytes)


class ExfatKurzesLesenTests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 9, N1: Ein Abbild, das mitten in einem Cluster endet - ein kurzes Lesen zog nur die gelesenen Bytes ab, der
    naechste Lauf las mehr als seinen Anteil, und die Datei kam verschoben und ohne Fehler heraus."""

    HEAP = 2                                                                # Sektor 0 Boot, Sektor 1 FAT, ab Sektor 2 Cluster 2, 3, ...

    def _leser(self, roh: bytearray) -> "mkexfat.ExfatReader":
        import io
        leser = mkexfat.ExfatReader.__new__(mkexfat.ExfatReader)
        leser._fh = io.BytesIO(bytes(roh))
        leser._fat = None
        leser._fat_versucht = True
        leser.geometry = mkexfat.ExfatGeometry(bytes_per_sector=512, sectors_per_cluster=1, fat_offset_sectors=1,
                                               cluster_heap_offset_sectors=self.HEAP, cluster_count=20, root_dir_cluster=2, volume_serial=0)
        return leser

    def _abbild(self, ende_in_cluster_11: int) -> bytearray:
        """Daten fuer Cluster 2 .. 10 ganz, von Cluster 11 nur ``ende_in_cluster_11`` Bytes ("A"); Cluster 5 voller "B"; Kette 11 -> 5."""
        roh = bytearray(512 * self.HEAP + 512 * 9 + ende_in_cluster_11)
        struct.pack_into("<I", roh, 512 + 4 * 11, 5)
        struct.pack_into("<I", roh, 512 + 4 * 5, 0xFFFFFFFF)
        roh[(self.HEAP + 9) * 512:] = b"A" * ende_in_cluster_11
        roh[(self.HEAP + 3) * 512:(self.HEAP + 4) * 512] = b"B" * 512
        return roh

    def test_abbild_endet_mitten_in_einem_cluster_ist_ein_fehler(self) -> None:
        eintrag = mkexfat.ExfatEntry(name="g", rel_path="g", is_dir=False, first_cluster=11, length=600, no_fat_chain=False)
        with self.assertRaises(mkexfat.ExfatError) as fehler:
            b"".join(self._leser(self._abbild(100)).read_file(eintrag))
        self.assertIn("truncated", str(fehler.exception))
        self.assertIn("500 bytes short", str(fehler.exception))

    def test_ganzer_letzter_cluster_und_kurze_datei_bleiben_gueltig(self) -> None:
        """Gegenprobe: liegt der Cluster ganz im Abbild, oder braucht die Datei vom letzten Cluster nur so viel, wie da ist, kein Fehler."""
        eintrag = mkexfat.ExfatEntry(name="g", rel_path="g", is_dir=False, first_cluster=11, length=600, no_fat_chain=False)
        self.assertEqual(b"A" * 512 + b"B" * 88, b"".join(self._leser(self._abbild(512)).read_file(eintrag)))
        kurz = mkexfat.ExfatEntry(name="h", rel_path="h", is_dir=False, first_cluster=11, length=100, no_fat_chain=False)
        self.assertEqual(b"A" * 100, b"".join(self._leser(self._abbild(100)).read_file(kurz)))

    def _mk_mit_wurzel(self, wurzel: list) -> SimpleNamespace:
        """Ein ``mk`` fuer ``programm_sdk``, dessen exFAT-Leser ohne Bootsektor auskommt und ``wurzel`` als Wurzelverzeichnis liefert."""
        test = self

        class _Leser(mkexfat.ExfatReader):
            def __init__(self, fh) -> None:                                       # noqa: ANN001
                self._fh = fh
                self._fat = None
                self._fat_versucht = True
                self.geometry = test._leser(bytearray(0)).geometry

            def root_entries(self) -> list:
                return wurzel

        return SimpleNamespace(exfat=SimpleNamespace(ExfatReader=_Leser, ExfatError=mkexfat.ExfatError))

    def test_programm_sdk_liest_keine_verschobenen_cluster(self) -> None:
        """Runde 10 (Nebenbefund): ``programm_sdk`` liest die Cluster von ``eboot.bin`` und ``sce_sys`` selbst - bei einem Abbild, das mitten
        in Cluster 11 endete, kamen 100 x "A" + 500 x "B" ohne Fehler heraus (ein falsches SDK oder Bild statt "unbekannt")."""
        import io
        from ps5_validator.utils import programm_sdk
        bild = mkexfat.ExfatEntry(name="icon0.png", rel_path="sce_sys/icon0.png", is_dir=False, first_cluster=11, length=600, no_fat_chain=False)
        ordner = mkexfat.ExfatEntry(name="sce_sys", rel_path="sce_sys", is_dir=True, first_cluster=3, length=512, no_fat_chain=False)
        ordner.children = [bild]
        mk = self._mk_mit_wurzel([ordner])
        self.assertEqual({"icon0.png": b"A" * 100}, programm_sdk._sce_sys_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk, {"icon0.png"}),
                         "Runde 11, A: nur der echte Anfang, kein B dahinter")
        ganz = programm_sdk._sce_sys_in_exfat(io.BytesIO(bytes(self._abbild(512))), mk, {"icon0.png"})
        self.assertEqual({"icon0.png": b"A" * 512 + b"B" * 88}, ganz)
        eboot = mkexfat.ExfatEntry(name="eboot.bin", rel_path="eboot.bin", is_dir=False, first_cluster=11, length=600, no_fat_chain=False)
        mk = self._mk_mit_wurzel([eboot])
        gefangen: dict = {}

        def fangen(lesen):                                                        # noqa: ANN001, ANN202
            gefangen["lesen"] = lesen
            return None

        with mock.patch.object(programm_sdk, "sdk_wort_lesen", side_effect=fangen):
            programm_sdk._sdk_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk)
            kurz = gefangen.pop("lesen")
            programm_sdk._sdk_in_exfat(io.BytesIO(bytes(self._abbild(512))), mk)
            ganz = gefangen.pop("lesen")
        with self.assertRaises(mkexfat.ExfatError):
            kurz(0, 600)
        self.assertEqual(b"A" * 512 + b"B" * 88, ganz(0, 600))
        self.assertEqual(b"A" * 412 + b"B" * 38, ganz(100, 450))
        self.assertEqual("", programm_sdk._sdk_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk), "abgeschnitten: SDK unbekannt")
        kurz_am_ende = mkexfat.ExfatEntry(name="eboot.bin", rel_path="eboot.bin", is_dir=False, first_cluster=11, length=100, no_fat_chain=False)
        with mock.patch.object(programm_sdk, "sdk_wort_lesen", side_effect=fangen):
            programm_sdk._sdk_in_exfat(io.BytesIO(bytes(self._abbild(100))), self._mk_mit_wurzel([kurz_am_ende]))
        self.assertEqual(b"A" * 100, gefangen.pop("lesen")(0, 600), "Runde 11, B: endet die Datei genau am Abbildende, ist sie ganz da")

    def test_programm_sdk_liest_sce_sys_je_datei_und_bis_zum_schnitt(self) -> None:
        """Runde 11, A: Seit Runde 10 leerte ein einziges abgeschnittenes Bild das ganze Ergebnis - die PNG-Pruefung vor dem Paketbau schwieg
        dann auch zu einem kaputten Bild, das ganz im Abbild lag. Jetzt je Datei: bis zum Schnitt (der echte Anfang, nichts verschoben); eine
        unlesbare Kette laesst nur diese Datei aus. B: Eine Datei, die genau am Abbildende mitten im Cluster endet, ist ganz da."""
        import io
        from ps5_validator.utils import programm_sdk

        def datei(name: str, erster: int, laenge: int) -> "mkexfat.ExfatEntry":
            return mkexfat.ExfatEntry(name=name, rel_path="sce_sys/" + name, is_dir=False, first_cluster=erster, length=laenge, no_fat_chain=False)

        ordner = mkexfat.ExfatEntry(name="sce_sys", rel_path="sce_sys", is_dir=True, first_cluster=3, length=512, no_fat_chain=False)
        ordner.children = [datei("pic0.png", 11, 600), datei("icon0.png", 5, 512), datei("pic1.png", 30, 512)]
        mk = self._mk_mit_wurzel([ordner])
        gelesen = programm_sdk._sce_sys_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk, {"pic0.png", "icon0.png", "pic1.png"})
        self.assertEqual({"pic0.png": b"A" * 100, "icon0.png": b"B" * 512}, gelesen, "pic1 (Kette ausserhalb des Volumes) fehlt allein")
        # Runde 12, B: die unlesbare Kette vorn - ein ``break``/``return`` statt ``continue`` verloere sonst alle folgenden Bilder.
        ordner.children = [datei("pic1.png", 30, 512), datei("pic0.png", 11, 600), datei("icon0.png", 5, 512)]
        gelesen = programm_sdk._sce_sys_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk, {"pic0.png", "icon0.png", "pic1.png"})
        self.assertEqual({"pic0.png": b"A" * 100, "icon0.png": b"B" * 512}, gelesen, "pic1 vorn: die anderen kommen trotzdem")
        ordner.children = [datei("icon0.png", 11, 100)]
        self.assertEqual({"icon0.png": b"A" * 100}, programm_sdk._sce_sys_in_exfat(io.BytesIO(bytes(self._abbild(100))), mk, {"icon0.png"}))

    def test_verzeichnis_in_einem_abgeschnittenen_cluster_ist_ein_fehler(self) -> None:
        """Runde 11: ``_read_directory_entries`` endete beim kurzen Lesen still - die Eintraege dahinter fehlten ohne Meldung."""
        with self.assertRaises(mkexfat.ExfatError) as fehler:
            list(self._leser(self._abbild(100))._read_directory_entries(11, False, 0))
        self.assertIn("directory cluster 11 truncated", str(fehler.exception))
        roh = self._abbild(100)
        roh[(self.HEAP + 9) * 512 + 32] = 0                                    # der Ende-Eintrag steht vor dem Schnitt: gueltig
        self.assertEqual([b"A" * 32], list(self._leser(roh)._read_directory_entries(11, False, 0)))
        self.assertEqual(2 * 16, len(list(self._leser(self._abbild(512))._read_directory_entries(11, False, 0))), "heil: alle Eintraege")
        # Runde 12, A: der Schnitt im letzten oder einzigen Kettencluster - der haeufigste Fall (Writer-Ordner belegen meist genau einen).
        einzeln = self._abbild(100)
        struct.pack_into("<I", einzeln, 512 + 4 * 11, 0xFFFFFFFF)                 # Kette nur [11]
        umgekehrt = self._abbild(100)
        struct.pack_into("<I", umgekehrt, 512 + 4 * 5, 11)                        # Kette 5 -> 11: der kurze Cluster zuletzt
        struct.pack_into("<I", umgekehrt, 512 + 4 * 11, 0xFFFFFFFF)
        for name, roh, erster, ohne_kette, laenge in (("einziger Cluster", einzeln, 11, False, 0),
                                                       ("einziger Cluster ohne FAT-Kette", self._abbild(100), 11, True, 512),
                                                       ("letzter von zwei", umgekehrt, 5, False, 0)):
            with self.subTest(name):
                with self.assertRaises(mkexfat.ExfatError) as fehler:
                    list(self._leser(roh)._read_directory_entries(erster, ohne_kette, laenge))
                self.assertIn("directory cluster 11 truncated", str(fehler.exception))
        heil = self._abbild(512)
        struct.pack_into("<I", heil, 512 + 4 * 5, 11)
        struct.pack_into("<I", heil, 512 + 4 * 11, 0xFFFFFFFF)
        self.assertEqual(2 * 16, len(list(self._leser(heil)._read_directory_entries(5, False, 0))), "Gegenprobe 5 -> 11 heil")

    def test_exfat_bearbeiten_liest_keinen_abgeschnittenen_cluster(self) -> None:
        """Runde 11: ``ExfatAbbild._roh_lesen`` haengte ein kurzes Stueck an - ``_verzeichnis_schreiben`` plante dann einen Eintrag aus
        Cluster 5 an eine Stelle in Cluster 11."""
        import io
        from ps5_validator.utils import exfat_bearbeiten as eb

        def abbild(ende: int) -> "eb.ExfatAbbild":
            ea = eb.ExfatAbbild.__new__(eb.ExfatAbbild)
            ea._fh = io.BytesIO(bytes(self._abbild(ende)))
            ea.heap_sektor, ea.sektor, ea.cluster_groesse = self.HEAP, 512, 512
            return ea

        with self.assertRaises(eb.ExfatBearbeitenFehler) as fehler:
            abbild(100)._roh_lesen([11, 5])
        self.assertIn("abgeschnitten", str(fehler.exception))
        self.assertEqual(b"A" * 512 + b"B" * 512, bytes(abbild(512)._roh_lesen([11, 5])))
        # Runde 12, A: auch der letzte oder einzige Cluster der Kette muss ganz da sein.
        for kette in ([11], [5, 11]):
            with self.subTest(kette=kette):
                with self.assertRaises(eb.ExfatBearbeitenFehler) as fehler:
                    abbild(100)._roh_lesen(kette)
                self.assertIn("Cluster 11 liegt nur zu 100 von 512 Bytes", str(fehler.exception))
        self.assertEqual(b"B" * 512 + b"A" * 512, bytes(abbild(512)._roh_lesen([5, 11])))


class ExfatWachsenTests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 13: Der exFAT-Editor schreibt hinter das Dateiende (das Abbild waechst).

    E1: War das Abbild mitten in Dateidaten abgeschnitten, fuellte das Wachsen die fehlenden Cluster mit Nullen - ``teil_2`` las sich
    danach vollstaendig, mit 10001 Nullbytes, und kein Leser meldete den Schnitt mehr. E2: Nach einem Schreibfehler blieb das Abbild
    laenger als vorher (das Journal kannte die alte Laenge nicht).
    """

    def setUp(self) -> None:
        import io
        from ps5_validator.utils import exfat_bearbeiten as eb
        self.eb = eb
        self.tmp = Path(tempfile.mkdtemp(prefix="gp4_r13_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.inhalte = {"eboot.bin": b"\x7fELF" + b"e" * 5000}
        for i in range(4):
            self.inhalte["zz_daten/teil_%d.bin" % i] = bytes([0x41 + i]) * (20_000 + i)
        self.roh = b"".join(iter_exfat_image_liste(
            [(rel, len(d), lambda d=d: iter([d])) for rel, d in self.inhalte.items()], cluster_size=4096))
        leser = mkexfat.ExfatReader(io.BytesIO(self.roh))
        self.lage = {e.rel_path: leser._cluster_byte_offset(e.first_cluster) for e in leser.iter_files()}
        ordner = leser._cluster_byte_offset(next(e for e in leser.root_entries() if e.is_dir).first_cluster)
        self.assertLess(ordner, self.lage["zz_daten/teil_0.bin"], "Voraussetzung: der Ordner liegt vor den Dateidaten")
        self.assertLess(self.lage["zz_daten/teil_2.bin"], self.lage["zz_daten/teil_3.bin"])
        self.neu = self.tmp / "neu.bin"
        self.neu.write_bytes(b"N" * 3000)

    def _abbild(self, laenge: int) -> Path:
        pfad = self.tmp / ("abbild_%d.exfat" % laenge)
        pfad.write_bytes(self.roh[:laenge])
        return pfad

    def _lesen(self, pfad: Path, rel: str) -> bytes:
        import io
        leser = mkexfat.ExfatReader(io.BytesIO(pfad.read_bytes()))
        return b"".join(leser.read_file(next(e for e in leser.iter_files() if e.rel_path == rel)))

    def test_abgeschnitten_in_dateidaten_wird_nicht_gespeichert(self) -> None:
        pfad = self._abbild(self.lage["zz_daten/teil_2.bin"] + 10_001)
        vorher = pfad.read_bytes()
        with self.assertRaises(mkexfat.ExfatError):
            self._lesen(pfad, "zz_daten/teil_2.bin")
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            with self.assertRaises(self.eb.ExfatBearbeitenFehler) as fehler:
                ea.speichern()
        self.assertIn("abgeschnitten", str(fehler.exception))
        self.assertEqual(vorher, pfad.read_bytes(), "nichts geschrieben")
        self.assertFalse(os.path.exists(self.eb.journal_pfad(str(pfad))))
        with self.assertRaises(mkexfat.ExfatError, msg="der Schnitt bleibt sichtbar"):
            self._lesen(pfad, "zz_daten/teil_2.bin")

    def test_wachsen_in_freigegebene_cluster_bleibt_erlaubt(self) -> None:
        """Gegenprobe: Liegt hinter dem Ende nur, was dieser Lauf freigibt oder schreibt, waechst das Abbild wie bisher."""
        pfad = self._abbild(self.lage["zz_daten/teil_3.bin"])
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            ea.speichern()
        self.assertGreater(pfad.stat().st_size, self.lage["zz_daten/teil_3.bin"])
        self.assertEqual(b"N" * 3000, self._lesen(pfad, "zz_daten/neu.bin"))
        self.assertEqual(self.inhalte["zz_daten/teil_2.bin"], self._lesen(pfad, "zz_daten/teil_2.bin"))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            self.assertEqual([], ea.pruefen())

    def test_abgeschnitten_im_letzten_cluster_wird_nicht_gespeichert(self) -> None:
        """Runde 13, Nachbefund: Der Schnitt liegt im letzten Cluster von ``teil_2`` (100 Bytes fehlen), dahinter ist nach dem
        Loeschen alles frei. Vorher fuellte das Speichern die 100 Bytes mit Nullen, und ``teil_2`` las sich ohne Fehler."""
        groesse = len(self.inhalte["zz_daten/teil_2.bin"])
        self.assertNotEqual(0, groesse % 4096, "Voraussetzung: der letzte Cluster von teil_2 ist nur teilweise gefuellt")
        pfad = self._abbild(self.lage["zz_daten/teil_2.bin"] + groesse - 100)
        vorher = pfad.read_bytes()
        with self.assertRaises(mkexfat.ExfatError):
            self._lesen(pfad, "zz_daten/teil_2.bin")
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            with self.assertRaises(self.eb.ExfatBearbeitenFehler) as fehler:
                ea.speichern()
        self.assertIn("abgeschnitten", str(fehler.exception))
        self.assertIn("sein Inhalt reicht weiter", str(fehler.exception))
        self.assertEqual(vorher, pfad.read_bytes(), "nichts geschrieben")
        self.assertFalse(os.path.exists(self.eb.journal_pfad(str(pfad))))
        with self.assertRaises(mkexfat.ExfatError, msg="der Schnitt bleibt sichtbar"):
            self._lesen(pfad, "zz_daten/teil_2.bin")

    def test_schnitt_genau_am_datenende_bleibt_erlaubt(self) -> None:
        """Gegenprobe: Endet das Abbild genau am Datenende von ``teil_2`` (mitten in dessen letztem Cluster, wie ein Abbild ohne
        Fuellbytes), fehlt nichts - das Abbild waechst wie bisher."""
        groesse = len(self.inhalte["zz_daten/teil_2.bin"])
        pfad = self._abbild(self.lage["zz_daten/teil_2.bin"] + groesse)
        self.assertEqual(self.inhalte["zz_daten/teil_2.bin"], self._lesen(pfad, "zz_daten/teil_2.bin"))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            ea.speichern()
        self.assertGreater(pfad.stat().st_size, self.lage["zz_daten/teil_2.bin"] + groesse)
        self.assertEqual(b"N" * 3000, self._lesen(pfad, "zz_daten/neu.bin"))
        self.assertEqual(self.inhalte["zz_daten/teil_2.bin"], self._lesen(pfad, "zz_daten/teil_2.bin"))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            self.assertEqual([], ea.pruefen())

    def test_angeschnittener_cluster_ohne_eigentuemer_wird_nicht_gespeichert(self) -> None:
        """Belegt, aber kein Eintrag nennt ihn (Bitmap und Eintraege widersprechen sich): Was dort fehlt, ist nicht zu sagen."""
        pfad = self._abbild(self.lage["zz_daten/teil_2.bin"] + len(self.inhalte["zz_daten/teil_2.bin"]))
        vorher = pfad.read_bytes()
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            with mock.patch.object(ea, "_datenende_im_cluster", return_value=None), \
                    self.assertRaises(self.eb.ExfatBearbeitenFehler) as fehler:
                ea.speichern()
        self.assertIn("kein Eintrag nennt ihn", str(fehler.exception))
        self.assertEqual(vorher, pfad.read_bytes(), "nichts geschrieben")

    def test_datenende_im_cluster_je_eigentuemer(self) -> None:
        pfad = self._abbild(len(self.roh))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            cs = ea.cluster_groesse

            def cluster(offset: int) -> int:
                return 2 + (offset - ea._cluster_offset(2)) // cs
            groesse = len(self.inhalte["zz_daten/teil_2.bin"])
            letzter = cluster(self.lage["zz_daten/teil_2.bin"] + groesse - 1)
            self.assertEqual(self.lage["zz_daten/teil_2.bin"] + groesse, ea._datenende_im_cluster(letzter), "Datei: bis zum Datenende")
            mitte = cluster(self.lage["zz_daten/teil_2.bin"])
            self.assertEqual(ea._cluster_offset(mitte) + cs, ea._datenende_im_cluster(mitte), "Datei: voller Cluster")
            ordner = ea._verzeichnis("zz_daten").cluster[0]
            self.assertEqual(ea._cluster_offset(ordner) + cs, ea._datenende_im_cluster(ordner), "Ordner: ganz")
            self.assertEqual(ea._cluster_offset(ea.bitmap_kette[0]) + cs, ea._datenende_im_cluster(ea.bitmap_kette[0]))
            # MkPFS schreibt FAT-Ketten; andere Werkzeuge legen zusammenhaengende Dateien ohne Kette an (NoFatChain). teil_2 liegt
            # zusammenhaengend - als solche markiert, muss die Rechnung dasselbe ergeben und am Ende der Datei aufhoeren.
            satz = ea._finde(ea._verzeichnis("zz_daten"), "teil_2.bin")
            anzahl = (groesse + cs - 1) // cs
            self.assertEqual(list(range(satz.erster, satz.erster + anzahl)), ea._inhalt_kette(satz), "Voraussetzung: zusammenhaengend")
            satz.flags |= self.eb._FLAG_NO_FAT_CHAIN
            self.assertEqual(self.lage["zz_daten/teil_2.bin"] + groesse, ea._datenende_im_cluster(letzter), "ohne Kette: Datenende")
            self.assertEqual(ea._cluster_offset(mitte) + cs, ea._datenende_im_cluster(mitte), "ohne Kette: voller Cluster")
            frei = cluster(self.lage["zz_daten/teil_3.bin"])
            self.assertEqual(satz.erster + anzahl, frei, "Voraussetzung: teil_3 folgt direkt")
            self.assertIsNotNone(ea._datenende_im_cluster(frei))
            ea.loeschen("zz_daten/teil_3.bin")                              # das Abbild ist dicht gepackt: erst im Speicher freigeben
            self.assertFalse(ea._belegt(frei))
            self.assertIsNone(ea._datenende_im_cluster(frei), "kein Eintrag nennt einen freigegebenen Cluster")

    def test_datenende_im_cluster_endet_bei_einem_ordner_der_auf_die_wurzel_zeigt(self) -> None:
        """Runde 14, Hinweis 3: Zeigt ``zz_daten`` in einem beschaedigten Abbild auf den ersten Cluster der Wurzel, enthaelt der Ordner
        sich selbst - die Suche lief ueber ``zz_daten/zz_daten/...`` endlos weiter (der Cache greift nie, die Pfade wachsen). Jetzt wird
        jeder Ordner nur einmal durchsucht, und ein Cluster, den kein erreichbarer Eintrag nennt, ergibt ``None``."""
        pfad = self._abbild(len(self.roh))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            cs = ea.cluster_groesse
            wurzel = ea._wurzel.cluster[0]
            satz = ea._finde(ea._wurzel, "zz_daten")
            stelle = satz.anfang + 32 + 0x14                                 # FirstCluster im Stream-Eintrag
            platte = ea._cluster_offset(ea._wurzel.cluster[stelle // cs]) + stelle % cs
            teil_3 = 2 + (self.lage["zz_daten/teil_3.bin"] - ea._cluster_offset(2)) // cs
        self.assertNotEqual(wurzel, satz.erster, "Voraussetzung: zz_daten hat einen eigenen Cluster")
        roh = bytearray(pfad.read_bytes())
        self.assertEqual(satz.erster, struct.unpack_from("<I", roh, platte)[0], "Voraussetzung: die Stelle im Abbild stimmt")
        struct.pack_into("<I", roh, platte, wurzel)
        pfad.write_bytes(bytes(roh))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            self.assertEqual([wurzel], ea._verzeichnis("zz_daten").cluster[:1], "Voraussetzung: zz_daten ist jetzt die Wurzel")
            echt = ea._verzeichnis
            aufrufe = [0]

            def gezaehlt(rel: str):                                             # noqa: ANN202
                aufrufe[0] += 1
                if aufrufe[0] > 500:
                    raise AssertionError("die Suche laeuft im Kreis (%d Aufrufe, zuletzt %r)" % (aufrufe[0], rel[:80]))
                return echt(rel)
            with mock.patch.object(ea, "_verzeichnis", side_effect=gezaehlt):
                self.assertIsNone(ea._datenende_im_cluster(teil_3), "teil_3 ist nicht mehr erreichbar")
            self.assertLess(aufrufe[0], 10)

    def test_datenende_im_cluster_laedt_einen_schon_durchsuchten_ordner_nicht_noch_einmal(self) -> None:
        """Runde 15, Hinweis 1: Der Schutz griff erst nach dem Laden - jeder weitere Verweis auf denselben Ordner las und cachte ihn unter
        einem neuen Pfad noch einmal (2000 Verweise auf die Wurzel: 12,7 s, 367 MiB). Jetzt wird er schon am Eintrag erkannt."""
        pfad = self._abbild(len(self.roh))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            cs = ea.cluster_groesse
            wurzel = ea._wurzel.cluster[0]
            satz = ea._finde(ea._wurzel, "zz_daten")
            stelle = satz.anfang + 32 + 0x14
            platte = ea._cluster_offset(ea._wurzel.cluster[stelle // cs]) + stelle % cs
            teil_3 = 2 + (self.lage["zz_daten/teil_3.bin"] - ea._cluster_offset(2)) // cs
        roh = bytearray(pfad.read_bytes())
        self.assertEqual(satz.erster, struct.unpack_from("<I", roh, platte)[0], "Voraussetzung: die Stelle im Abbild stimmt")
        struct.pack_into("<I", roh, platte, wurzel)
        pfad.write_bytes(bytes(roh))
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            echt = ea._verzeichnis_laden
            geladen: "list[str]" = []

            def gezaehlt(erster, rel, *a, **k):                                 # noqa: ANN001, ANN202
                geladen.append(rel)
                return echt(erster, rel, *a, **k)
            with mock.patch.object(ea, "_verzeichnis_laden", side_effect=gezaehlt):
                self.assertIsNone(ea._datenende_im_cluster(teil_3))
        self.assertEqual([], geladen, "zz_daten zeigt auf die schon durchsuchte Wurzel und wird nicht geladen")

    def _ordnerbaum(self) -> "tuple[Path, dict[str, int]]":
        """Ein Abbild mit ``a/b/x.bin`` und ``c/y.bin`` (4-KiB-Cluster) und die Lage der beiden Dateien."""
        import io
        inhalte = {"eboot.bin": b"\x7fELF" + b"e" * 100, "a/b/x.bin": b"X" * 9000, "c/y.bin": b"Y" * 7000}
        roh = b"".join(iter_exfat_image_liste([(rel, len(d), lambda d=d: iter([d])) for rel, d in inhalte.items()],
                                              cluster_size=4096))
        leser = mkexfat.ExfatReader(io.BytesIO(roh))
        lage = {e.rel_path: leser._cluster_byte_offset(e.first_cluster) + e.length for e in leser.iter_files()
                if e.rel_path != "eboot.bin"}
        pfad = self.tmp / "baum.exfat"
        pfad.write_bytes(roh)
        return pfad, lage

    def _umbiegen(self, pfad: Path, aenderungen: "list[tuple[str, str, str]]") -> None:
        """Setzt den ersten Cluster der Ordnereintraege ``(Eltern, Name)`` auf den ersten Cluster des Ordners ``Ziel`` (auf der Platte)."""
        stellen = []
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            cs = ea.cluster_groesse
            for eltern, name, ziel in aenderungen:
                v = ea._verzeichnis(eltern)
                satz = ea._finde(v, name)
                stelle = satz.anfang + 32 + 0x14
                stellen.append((ea._cluster_offset(v.cluster[stelle // cs]) + stelle % cs, satz.erster,
                                ea._verzeichnis(ziel).cluster[0]))
        roh = bytearray(pfad.read_bytes())
        for platte, alt, neu in stellen:
            self.assertEqual(alt, struct.unpack_from("<I", roh, platte)[0], "Voraussetzung: die Stelle im Abbild stimmt")
            struct.pack_into("<I", roh, platte, neu)
        pfad.write_bytes(bytes(roh))

    def test_datenende_im_cluster_endet_bei_ordnerzyklen_und_findet_echte_eigentuemer(self) -> None:
        """Runde 15, Hinweis 4: Ausser dem Zyklus ueber die Wurzel endet die Suche auch, wenn ein Ordner auf seinen Vorfahren zeigt und wenn
        zwei Ordner aufeinander zeigen - und wer ueber einen Umweg noch erreichbar ist, wird gefunden."""
        faelle = {
            # b zeigt auf a: x.bin ist nicht mehr erreichbar, y.bin unberuehrt
            "Vorfahr": ([("a", "b", "a")], {"a/b/x.bin": None, "c/y.bin": "c/y.bin"}),
            # a und c tauschen ihre Cluster: c enthaelt jetzt b (mit x.bin), a enthaelt y.bin
            "Tausch": ([("", "a", "c"), ("", "c", "a")], {"a/b/x.bin": "a/b/x.bin", "c/y.bin": "c/y.bin"}),
        }
        for name, (aenderungen, erwartet) in faelle.items():
            with self.subTest(name):
                pfad, lage = self._ordnerbaum()
                with self.eb.ExfatAbbild(str(pfad)) as ea:
                    cs = ea.cluster_groesse
                    cluster = {rel: 2 + (ende - 1 - ea._cluster_offset(2)) // cs for rel, ende in lage.items()}
                self._umbiegen(pfad, aenderungen)
                with self.eb.ExfatAbbild(str(pfad)) as ea:
                    echt = ea._verzeichnis
                    aufrufe = [0]

                    def gezaehlt(rel: str):                                     # noqa: ANN202
                        aufrufe[0] += 1
                        if aufrufe[0] > 500:
                            raise AssertionError("die Suche laeuft im Kreis (%r)" % rel[:80])
                        return echt(rel)
                    with mock.patch.object(ea, "_verzeichnis", side_effect=gezaehlt):
                        for rel, eigentuemer in erwartet.items():
                            soll = None if eigentuemer is None else lage[eigentuemer]
                            self.assertEqual(soll, ea._datenende_im_cluster(cluster[rel]), rel)
                    self.assertLess(aufrufe[0], 20)

    def test_zurueckspielen_kuerzt_auf_die_alte_laenge(self) -> None:
        pfad = self._abbild(self.lage["zz_daten/teil_3.bin"])
        vorher = pfad.read_bytes()
        with self.eb.ExfatAbbild(str(pfad)) as ea:
            ea.loeschen("zz_daten/teil_3.bin")
            ea.hinzufuegen("zz_daten/neu.bin", str(self.neu))
            echte = list(ea._plan.daten)

            def daten_dann_fehler(fh) -> None:                                  # noqa: ANN001
                for schreiben in echte:
                    schreiben(fh)
                raise OSError("Platte voll (nachgestellt)")
            ea._plan.daten = [daten_dann_fehler]
            with self.assertRaises(OSError):
                ea.speichern()
        self.assertEqual(len(vorher), pfad.stat().st_size, "die alte Laenge")
        self.assertEqual(vorher, pfad.read_bytes())


if __name__ == "__main__":
    unittest.main()
