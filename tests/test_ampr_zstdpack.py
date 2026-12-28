"""Tests fuer ``ps5_validator.utils.ampr_zstdpack``: zstd-Packs (AMPRZPK1 / AMPRZDT1) fuer ampr-emu-ng.

Das Format ist nach ``docs/zstd.md`` von ps5-dump-forge und dem Indexleser von ampr-emu-ng nachgebaut. Eine Pruefung
gegen die echte Laufzeit auf der Konsole gibt es nicht; die Tests halten deshalb den eigenen Leser an dieselben
Regeln wie der Leser von ampr-emu-ng (``Index::open`` / ``validate``) und lesen jeden Chunk Byte fuer Byte zurueck.
"""

from __future__ import annotations

import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from array import array
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import ampr_zstdpack as z   # noqa: E402


def _zufall(n: int, startwert: int = 1) -> bytes:
    """Nicht verdichtbare, reproduzierbare Bytes."""
    import hashlib
    aus = bytearray()
    zaehler = startwert
    while len(aus) < n:
        aus += hashlib.sha256(str(zaehler).encode()).digest()
        zaehler += 1
    return bytes(aus[:n])


def _spiel(wurzel: str) -> dict[str, bytes]:
    """Ein kleines Spiel; Rueckgabe: relativer Pfad -> Inhalt (alles, auch die losen Dateien)."""
    inhalt = {
        "eboot.bin": b"ELF" + bytes(1000),
        "sce_sys/param.json": b'{"titleId":"PPSA99999"}',
        "fakelib/libSceAmpr.sprx": b"x" * 100,
        "ampr_emu.index": b"AMPRIDX3" + bytes(50),
        "Media/text.txt": b"Hallo Welt\n" * 100_000,                   # verdichtbar, mehrere Chunks
        "Media/zufall.bin": _zufall(300_000),                          # unverdichtbar, zwei Chunks
        "data/genau.bin": b"A" * z.CHUNK_SIZE,                         # genau ein Chunk
        "data/plus_eins.bin": b"B" * (z.CHUNK_SIZE + 1),               # zwei Chunks, der zweite mit einem Byte
        "data/klein.cfg": b"a=1\n",
        "data/leer.bin": b"",
        "Daten/überraschung.txt": "Grüße ".encode("utf-8") * 5000,
    }
    for rel, daten in inhalt.items():
        voll = os.path.join(wurzel, *rel.split("/"))
        os.makedirs(os.path.dirname(voll), exist_ok=True)
        with open(voll, "wb") as fh:
            fh.write(daten)
    return inhalt


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="zstdpack_test_")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.spiel = os.path.join(self._tmp, "spiel")
        self.packs = os.path.join(self._tmp, "packs")
        self.inhalt = _spiel(self.spiel)

    def packen(self, **kw):
        auswahl = z.dateien_auswaehlen(self.spiel)
        return auswahl, z.packen(self.spiel, self.packs, auswahl, **kw)


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class FormatTests(unittest.TestCase):
    def test_pfadhash_bekannte_werte(self) -> None:
        self.assertEqual(14695981039346656037, z.pfadhash(b""))
        self.assertEqual(0xAF63DC4C8601EC8C, z.pfadhash(b"a"))       # FNV-1a 64
        self.assertNotEqual(z.pfadhash(b"Data/a"), z.pfadhash(b"data/a"), "die Schreibung zaehlt")

    def test_pfadregeln(self) -> None:
        for gut in ("a", "data/level1.bin", "Ordner/ü.txt"):
            self.assertTrue(z.pfad_gueltig(gut), gut)
        for schlecht in ("", "/a", "a\\b", "a//b", "./a", "a/../b", "a/.", "a\0b", "a/"):
            self.assertFalse(z.pfad_gueltig(schlecht), repr(schlecht))

    def test_namen(self) -> None:
        self.assertEqual("ampr_zstd-000.pak", z.bandname(0))
        self.assertEqual("ampr_zstd-1000.pak", z.bandname(1000))
        self.assertTrue(z.ist_packname("ampr_zstd.index"))
        self.assertTrue(z.ist_packname("ampr_zstd-007.pak"))
        self.assertFalse(z.ist_packname("ampr_zstd-7.pak"))
        self.assertFalse(z.ist_packname("ampr_assets-000.pak"))

    def test_was_lose_bleibt(self) -> None:
        lose = ["eboot.bin", "Sub/EBOOT.BIN", "a.elf", "x/y.PRX", "m.sprx", "SCE_SYS/x", "sce_module/y.prx",
                "fakelib2/a.bin", "ampr_emu.index", "fakelib/libSceAmpr.sprx", "ampr_zstd.index",
                "ampr_zstd-000.pak", "ampr_assets.index", "ampr_emu.log",
                # ps5-dump-forge v0.5.5: jede .ini bleibt lose und damit von Hand aenderbar
                "dlc_emu.ini", "data/prein/DLC_EMU.INI", "Engine/Config/Game.Ini"]
        for rel in lose:
            self.assertTrue(z.bleibt_lose(rel), rel)
        gepackt = ["data/a.bin", "Media/v.mp4", "root.txt", "sce_sys_not/x", "Data/sce_sys/x", "readme.json",
                   "data/inifile.bin", "data/x.ini.bak", "data/ini"]
        for rel in gepackt:
            self.assertFalse(z.bleibt_lose(rel), rel)

    def test_ng_erreichbar_grenzen_der_konsole(self) -> None:
        """NG prueft jeden Indexpfad an SCE_KERNEL_PATH_MAX/NAME_MAX; gezaehlt werden UTF-8-Bytes von ``/app0/<rel>``."""
        rest = 1023 - len("/app0/")
        tief = "/".join(["d" * 200] * (rest // 201)) + "/"
        tief += "x" * (rest - len(tief))
        self.assertEqual(1023, len(("/app0/" + tief).encode()))
        self.assertTrue(z.ng_erreichbar(tief))
        self.assertFalse(z.ng_erreichbar(tief + "y"), "1024 Bytes mit /app0/ sind eins zu viel")
        self.assertTrue(z.ng_erreichbar("a/" + "n" * 255))
        self.assertFalse(z.ng_erreichbar("a/" + "n" * 256))
        self.assertTrue(z.ng_erreichbar("ä" * 127))                                        # 254 Bytes
        self.assertFalse(z.ng_erreichbar("ä" * 128), "Bytes zaehlen, nicht Zeichen")
        for zeichen in "\t\n\r":
            self.assertFalse(z.ng_erreichbar("a%sb.bin" % zeichen), repr(zeichen))
        self.assertTrue(z.pfad_gueltig("a\tb.bin"), "das Format selbst erlaubt den Tabulator - NG faende ihn nicht")

    def test_schreibung_doppelt(self) -> None:
        doppelt = z.schreibung_doppelt(["a/B.bin", "c.bin", "a/b.bin", "A/b.bin", "ä.bin", "Ä.bin", "Data/x"])
        self.assertEqual({"a/B.bin", "a/b.bin", "A/b.bin"}, doppelt)
        self.assertEqual(set(), z.schreibung_doppelt(["a", "b", "a"]), "derselbe Pfad zweimal ist kein Fall")

    def test_auswahl_laesst_unerreichbare_pfade_lose(self) -> None:
        dateien = [("data/a.bin", 10), ("data/B.bin", 10), ("data/b.bin", 10), ("data/tab\t.bin", 10),
                   ("lang/" + "n" * 256, 10), ("eboot.bin", 10)]
        auswahl = z.auswahl_aus_liste(dateien, starter=frozenset())
        self.assertEqual([("data/a.bin", 10)], auswahl.gepackt, "Gegenprobe: die gewoehnliche Datei wird gepackt")
        self.assertEqual({"data/B.bin", "data/b.bin", "data/tab\t.bin", "lang/" + "n" * 256}, set(auswahl.ungueltig))
        self.assertEqual({rel for rel, _g in dateien} - {"data/a.bin"}, {rel for rel, _g in auswahl.lose})

    @unittest.skipUnless(sys.platform == "win32", "Linux und macOS koennen die Datei gar nicht anlegen (255 Bytes je Name)")
    def test_ordnerauswahl_laesst_zu_lange_namen_lose(self) -> None:
        with tempfile.TemporaryDirectory() as wurzel:
            for rel in ("a.bin", "ä" * 128):                                               # 128 Zeichen, 256 Bytes
                Path(wurzel, rel).write_bytes(b"x" * 10)
            auswahl = z.dateien_auswaehlen(wurzel)
            self.assertEqual([("a.bin", 10)], auswahl.gepackt)
            self.assertEqual(["ä" * 128], auswahl.ungueltig)

    def test_stufe(self) -> None:
        self.assertEqual(7, z.stufe_lesen("7"))
        self.assertEqual(z.STUFE_VORGABE, z.stufe_lesen(0))
        self.assertEqual(z.STUFE_VORGABE, z.stufe_lesen(23))
        self.assertEqual(z.STUFE_VORGABE, z.stufe_lesen("abc"))
        self.assertEqual(22, z.stufe_lesen(22))


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class PackenTests(_Ordner):
    def test_auswahl(self) -> None:
        auswahl = z.dateien_auswaehlen(self.spiel)
        gepackt = {p for p, _g in auswahl.gepackt}
        self.assertEqual({"Media/text.txt", "Media/zufall.bin", "data/genau.bin", "data/plus_eins.bin",
                          "data/klein.cfg", "Daten/überraschung.txt"}, gepackt)
        self.assertIn("data/leer.bin", auswahl.leer)
        lose = {p for p, _g in auswahl.lose}
        for rel in ("eboot.bin", "sce_sys/param.json", "fakelib/libSceAmpr.sprx", "ampr_emu.index", "data/leer.bin"):
            self.assertIn(rel, lose)

    def test_rundreise_byte_fuer_byte(self) -> None:
        auswahl, erg = self.packen(stufe=3, arbeiter=2)
        self.assertEqual(len(auswahl.gepackt), erg.dateien)
        index = z.pruefen(self.packs, self.spiel)           # Chunk fuer Chunk gegen die Quelle
        self.assertEqual(len(auswahl.gepackt), len(index.dateien))
        ziel = os.path.join(self._tmp, "entpackt")
        z.entpacken(self.packs, ziel)
        for rel, _g in auswahl.gepackt:
            self.assertEqual(self.inhalt[rel], Path(ziel, *rel.split("/")).read_bytes(), rel)

    def test_dateien_sind_nach_hash_und_pfad_sortiert(self) -> None:
        self.packen()
        index = z.index_laden(self.packs)
        schluessel = [(d.hash, d.pfad.encode()) for d in index.dateien]
        self.assertEqual(sorted(schluessel), schluessel)
        self.assertEqual(len({s for s in schluessel}), len(schluessel))

    def test_chunkregeln(self) -> None:
        _auswahl, erg = self.packen(stufe=5)
        index = z.index_laden(self.packs)
        self.assertGreater(erg.zstd_chunks, 0)
        self.assertGreater(erg.roh_chunks, 0, "Zufallsdaten muessen roh bleiben")
        with open(os.path.join(self.packs, z.bandname(0)), "rb") as fh:
            for datei in index.dateien:
                for n in range(datei.chunk_zahl):
                    offset, band, gespeichert, codec = index.chunks[datei.erster_chunk + n]
                    entpackt = min(z.CHUNK_SIZE, datei.groesse - n * z.CHUNK_SIZE)
                    if codec == z.CODEC_ROH:
                        self.assertEqual(entpackt, gespeichert, datei.pfad)
                    else:
                        self.assertLess(gespeichert, entpackt, datei.pfad)
                        fh.seek(offset)
                        z.rahmen_pruefen(fh.read(gespeichert), entpackt)   # Inhaltsgroesse, Pruefsumme, Fenster

    def test_der_letzte_chunk_ist_kuerzer(self) -> None:
        self.packen()
        index = z.index_laden(self.packs)
        datei = next(d for d in index.dateien if d.pfad == "data/plus_eins.bin")
        self.assertEqual(2, datei.chunk_zahl)
        _o, _b, gespeichert, codec = index.chunks[datei.erster_chunk + 1]
        self.assertEqual(z.CODEC_ROH, codec, "ein Byte laesst sich nicht verkleinern")
        self.assertEqual(1, gespeichert)

    def test_ergebnis_unabhaengig_von_der_fadenzahl(self) -> None:
        self.packen(arbeiter=1)
        eins = Path(self.packs, z.bandname(0)).read_bytes()[z.VOLUME_HEADER_SIZE:]
        shutil.rmtree(self.packs)
        self.packen(arbeiter=5)
        fuenf = Path(self.packs, z.bandname(0)).read_bytes()[z.VOLUME_HEADER_SIZE:]
        self.assertEqual(eins, fuenf)

    def test_mehrere_baender(self) -> None:
        with mock.patch.object(z, "VOLUME_LIMIT", 270_000):
            _auswahl, erg = self.packen(stufe=1)
            self.assertGreaterEqual(len(erg.baender), 2)
            index = z.pruefen(self.packs, self.spiel)
            self.assertEqual(len(erg.baender), len(index.baender))
            for g in index.baender:
                self.assertLessEqual(g, 270_000)
            for nummer in range(len(index.baender)):
                kopf = Path(self.packs, z.bandname(nummer)).read_bytes()[:z.VOLUME_HEADER_SIZE]
                z.bandkopf_pruefen(kopf, nummer, index)
            ziel = os.path.join(self._tmp, "entpackt")
            z.entpacken(self.packs, ziel)
            self.assertEqual(self.inhalt["Media/zufall.bin"], Path(ziel, "Media", "zufall.bin").read_bytes())

    def test_abbruch(self) -> None:
        auswahl = z.dateien_auswaehlen(self.spiel)
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.packen(self.spiel, self.packs, auswahl, abbruch=lambda: True)
        self.assertEqual("ampr_pack.abgebrochen", str(ctx.exception))

    def test_nichts_zu_packen(self) -> None:
        with self.assertRaises(z.ZstdPackFehler):
            z.packen(self.spiel, self.packs, z.Auswahl())

    def test_belegte_ausgabe_wird_abgelehnt(self) -> None:
        self.packen()
        with self.assertRaises(z.ZstdPackFehler):
            self.packen()


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class BeschaedigungTests(_Ordner):
    def setUp(self) -> None:
        super().setUp()
        self.packen(stufe=3)
        self.band = os.path.join(self.packs, z.bandname(0))
        self.index = os.path.join(self.packs, z.INDEX_NAME)

    def _aendern(self, pfad: str, stelle: int) -> None:
        daten = bytearray(Path(pfad).read_bytes())
        daten[stelle] ^= 0xFF
        Path(pfad).write_bytes(bytes(daten))

    def test_gegenprobe_unbeschaedigt_besteht(self) -> None:
        z.pruefen(self.packs, self.spiel)

    def test_ein_verdorbenes_byte_im_band(self) -> None:
        self._aendern(self.band, z.VOLUME_HEADER_SIZE + 100)
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel)

    def test_ein_verdorbenes_byte_im_index(self) -> None:
        self._aendern(self.index, z.INDEX_HEADER_SIZE + 5)
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)
        self.assertIn("index_pruefsumme", str(ctx.exception))

    def test_ein_verdorbenes_byte_im_indexkopf(self) -> None:
        self._aendern(self.index, 30)
        with self.assertRaises(z.ZstdPackFehler):
            z.index_laden(self.packs)

    def test_abgeschnittenes_band(self) -> None:
        daten = Path(self.band).read_bytes()
        Path(self.band).write_bytes(daten[:-10])
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel)

    def test_fehlendes_band(self) -> None:
        os.remove(self.band)
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel)

    def test_bandkopf_eines_anderen_archivs(self) -> None:
        self._aendern(self.band, 24)                    # archive_id
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel)

    def test_geaenderte_quelle_wird_bemerkt(self) -> None:
        Path(self.spiel, "data", "klein.cfg").write_bytes(b"b=2\n")        # gleiche Laenge, anderer Inhalt
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_unsortierter_index_wird_abgelehnt(self) -> None:
        """Zwei Dateisaetze vertauscht (CRCs neu gerechnet): Der Leser von ampr-emu-ng wuerde ablehnen."""
        daten = bytearray(Path(self.index).read_bytes())
        a = z.INDEX_HEADER_SIZE
        b = a + z.FILE_RECORD_SIZE
        daten[a:a + 32], daten[b:b + 32] = daten[b:b + 32], daten[a:a + 32]
        struct.pack_into("<I", daten, 112, z._crc(bytes(daten[128:])))
        struct.pack_into("<I", daten, 116, z._crc(bytes(daten[:112]) + b"\0" * 8 + bytes(daten[120:128])))
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.index_lesen(bytes(daten))
        self.assertIn("index_ungueltig", str(ctx.exception))

    def test_zu_kurze_chunk_tabelle_ist_ein_ungueltiger_index(self) -> None:
        """Gesamtpruefung 27.11.2026: Nennt der letzte Dateisatz mehr Bytes, als die Chunk-Tabelle traegt (CRCs neu gerechnet),
        kam ein IndexError ("list index out of range") beim Anwender an statt "Index ungueltig"."""
        daten = bytearray(Path(self.index).read_bytes())
        letzte = len(z.index_lesen(bytes(daten)).dateien) - 1
        stelle = z.INDEX_HEADER_SIZE + letzte * z.FILE_RECORD_SIZE + 8
        groesse = struct.unpack_from("<Q", daten, stelle)[0]
        struct.pack_into("<Q", daten, stelle, groesse + 10 * z.CHUNK_SIZE)
        struct.pack_into("<I", daten, 112, z._crc(bytes(daten[128:])))
        struct.pack_into("<I", daten, 116, z._crc(bytes(daten[:112]) + b"\0" * 8 + bytes(daten[120:128])))
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.index_lesen(bytes(daten))
        self.assertIn("index_ungueltig", str(ctx.exception))


def _lesefaeden() -> list[str]:
    """Die noch laufenden Lesevorlauf-Faeden (nach jedem Packen/Pruefen muessen es null sein)."""
    return [t.name for t in threading.enumerate() if t.name == "ampr-zstd-lesen" and t.is_alive()]


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class LesevorlaufTests(_Ordner):
    """Packen und Pruefen lesen in grossen Bloecken und in einem eigenen Faden (Platte: 25 statt 95 MB/s je Chunk-Wechsel).

    Das Ergebnis darf davon nicht abhaengen, die Fehler muessen dieselben bleiben, und es darf kein Faden zurueckbleiben.
    Ein kleiner ``LESE_BLOCK`` (zwei Chunks) legt die Blockgrenzen mitten in die Dateien des Testspiels.
    """

    def _klein(self):
        return mock.patch.object(z, "LESE_BLOCK", 2 * z.CHUNK_SIZE)

    def tearDown(self) -> None:
        self.assertEqual([], _lesefaeden(), "ein Lesefaden ist zurueckgeblieben")

    @staticmethod
    def _nutzlast(ordner: str) -> dict[str, bytes]:
        """Band- und Indexdateien ohne Kopf (die Archivkennung im Kopf ist je Lauf zufaellig)."""
        aus = {}
        for name in sorted(os.listdir(ordner)):
            kopf = z.INDEX_HEADER_SIZE if name == z.INDEX_NAME else z.VOLUME_HEADER_SIZE
            aus[name] = Path(ordner, name).read_bytes()[kopf:]
        return aus

    def test_band_und_index_haengen_nicht_vom_lese_block_ab(self) -> None:
        self.packen(stufe=3, arbeiter=3)
        gross = self._nutzlast(self.packs)
        shutil.rmtree(self.packs)
        with self._klein():
            self.packen(stufe=3, arbeiter=3)
        self.assertEqual(gross, self._nutzlast(self.packs))

    def test_viele_kleine_dateien_laufen_dateiuebergreifend(self) -> None:
        for i in range(120):
            voll = os.path.join(self.spiel, "viele", "d%03d.bin" % i)
            os.makedirs(os.path.dirname(voll), exist_ok=True)
            Path(voll).write_bytes((b"%d;" % i) * (50 + 37 * i + (150_000 if i % 17 == 0 else 0)))
        _auswahl, erg1 = self.packen(stufe=3, arbeiter=1)
        eins = self._nutzlast(self.packs)
        shutil.rmtree(self.packs)
        _auswahl, erg8 = self.packen(stufe=3, arbeiter=8)
        self.assertEqual(eins, self._nutzlast(self.packs), "die Fadenzahl darf das Band nicht aendern")
        self.assertEqual((erg1.chunks, erg1.dateien, erg1.gespeicherte_bytes),
                         (erg8.chunks, erg8.dateien, erg8.gespeicherte_bytes))
        z.pruefen(self.packs, self.spiel)

    def test_pruefen_ueber_blockgrenzen(self) -> None:
        with self._klein():
            self.packen(stufe=3)
            z.pruefen(self.packs, self.spiel)
            z.pruefen(self.packs)                                    # ohne Quelle: nur Entpacken

    def test_geaenderte_quelle_in_jedem_stueck_wird_bemerkt(self) -> None:
        """``Media/text.txt`` hat fuenf Chunks, mit zwei Chunks je Stueck also drei Stuecke."""
        pfad = Path(self.spiel, "Media", "text.txt")
        original = pfad.read_bytes()
        with self._klein():
            self.packen(stufe=3)
            for stelle in (0, z.CHUNK_SIZE * 2, z.CHUNK_SIZE * 4 + 5, len(original) - 1):
                daten = bytearray(original)
                daten[stelle] ^= 0xFF
                pfad.write_bytes(bytes(daten))
                with self.assertRaises(z.ZstdPackFehler, msg=str(stelle)) as ctx:
                    z.pruefen(self.packs, self.spiel)
                self.assertIn("inhalt_anders", str(ctx.exception), stelle)
            pfad.write_bytes(original)
            z.pruefen(self.packs, self.spiel)

    def test_verdorbenes_byte_im_band_hinter_dem_ersten_block(self) -> None:
        with self._klein():
            self.packen(stufe=3)
            band = Path(self.packs, z.bandname(0))
            daten = bytearray(band.read_bytes())
            daten[len(daten) - 20] ^= 0xFF
            band.write_bytes(bytes(daten))
            with self.assertRaises(z.ZstdPackFehler):
                z.pruefen(self.packs, self.spiel)

    def test_quelle_fehlt_und_quelle_anders(self) -> None:
        self.packen(stufe=3)
        pfad = Path(self.spiel, "data", "klein.cfg")
        pfad.write_bytes(b"laenger als vorher\n")
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)
        self.assertIn("quelle_anders", str(ctx.exception))
        os.remove(pfad)
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)
        self.assertIn("quelle_fehlt", str(ctx.exception))

    def test_abbruch_beim_pruefen_und_packen(self) -> None:
        with self._klein():
            auswahl = z.dateien_auswaehlen(self.spiel)
            for arbeit in ("packen", "pruefen"):
                zaehler = [0]

                def abbruch() -> bool:
                    zaehler[0] += 1
                    return zaehler[0] > 3

                with self.assertRaises(z.ZstdPackFehler, msg=arbeit) as ctx:
                    if arbeit == "packen":
                        z.packen(self.spiel, self.packs, auswahl, abbruch=abbruch)
                    else:
                        z.pruefen(self.packs, self.spiel, abbruch=abbruch)
                self.assertEqual("ampr_pack.abgebrochen", str(ctx.exception), arbeit)
                if arbeit == "packen":
                    shutil.rmtree(self.packs)
                    z.packen(self.spiel, self.packs, auswahl)        # fuer die Pruefung ein vollstaendiger Satz

    def test_fehler_im_lesefaden_kommen_beim_aufrufer_an(self) -> None:
        auswahl = z.dateien_auswaehlen(self.spiel)
        Path(self.spiel, "Media", "zufall.bin").write_bytes(b"anders lang")
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.packen(self.spiel, self.packs, auswahl)
        self.assertIn("ampr_pack.veraendert: ", str(ctx.exception))       # Kennung seit 08.12.2026
        shutil.rmtree(self.packs)
        os.remove(Path(self.spiel, "Media", "zufall.bin"))
        with self.assertRaises(OSError):
            z.packen(self.spiel, self.packs, auswahl)

    def test_fortschritt_steigt_bis_eins(self) -> None:
        with self._klein():
            gepackt: list[float] = []
            geprueft: list[float] = []
            self.packen(stufe=3, fortschritt=gepackt.append)
            z.pruefen(self.packs, self.spiel, fortschritt=geprueft.append)
        for werte in (gepackt, geprueft):
            self.assertTrue(werte)
            self.assertEqual(sorted(werte), werte)
            self.assertAlmostEqual(1.0, werte[-1])

    def test_datei_bloecke(self) -> None:
        pfad = os.path.join(self._tmp, "x.bin")
        Path(pfad).write_bytes(b"x" * 10)
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            list(z._datei_bloecke(pfad, 20))
        self.assertIn("kuerzer", str(ctx.exception))
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            list(z._datei_bloecke(pfad, 5))
        self.assertIn("gewachsen", str(ctx.exception))
        with self._klein():
            gesamt = 5 * z.CHUNK_SIZE + 7
            Path(pfad).write_bytes(b"y" * gesamt)
            stuecke = list(z._datei_bloecke(pfad, gesamt))
            self.assertEqual([2, 2, 2], [len(s) for s in stuecke])
            self.assertEqual(7, len(stuecke[-1][-1]))
            self.assertEqual(gesamt, sum(len(c) for s in stuecke for c in s))

    def test_bandpuffer(self) -> None:
        daten = bytes(range(256)) * 4096
        pfad = Path(self._tmp, "b.bin")
        pfad.write_bytes(daten)
        with mock.patch.object(z, "LESE_BLOCK", 4096), open(pfad, "rb") as fh:
            puffer = z._BandPuffer(fh)
            self.assertEqual(daten[10:50], puffer.lesen(10, 40))
            self.assertEqual(daten[50:5000], puffer.lesen(50, 4950), "laenger als ein Block")
            self.assertEqual(daten[100:200], puffer.lesen(100, 100), "rueckwaerts")
            self.assertEqual(daten[-10:], puffer.lesen(len(daten) - 10, 10))
            self.assertEqual(daten[-10:], puffer.lesen(len(daten) - 10, 50), "am Dateiende kuerzer")

    def test_vorlauf_gibt_fehler_weiter_und_schliesst(self) -> None:
        def mit_fehler():
            yield 1
            yield 2
            raise z.ZstdPackFehler("kaputt")

        vorlauf = z._Vorlauf(mit_fehler())
        try:
            es = iter(vorlauf)
            self.assertEqual([1, 2], [next(es), next(es)])
            with self.assertRaises(z.ZstdPackFehler):
                next(es)
        finally:
            vorlauf.schliessen()

        def endlos():
            while True:
                yield b"x"

        vorlauf = z._Vorlauf(endlos(), tiefe=2)
        next(iter(vorlauf))
        vorlauf.schliessen()                                         # der Erzeuger haengt an der vollen Schlange


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class StichprobenTests(_Ordner):
    """Fast-Pruefung wie bei Dump Forge: Aufbau immer ganz, vom Inhalt nur eine Stichprobe (Nutzerwunsch 12.11.2026).

    Mit ``LESE_BLOCK`` = zwei Chunks hat die grosse Datei (20 Chunks) zehn Stuecke; erstes, letztes und ein zufaelliges
    mittleres kommen dran, die uebrigen sieben nicht.
    """

    def setUp(self) -> None:
        super().setUp()
        self.gross = Path(self.spiel, "data", "gross.bin")
        self.original = (bytes(range(256)) * 20480)[:20 * z.CHUNK_SIZE]
        self.gross.write_bytes(self.original)
        patcher = mock.patch.object(z, "LESE_BLOCK", 2 * z.CHUNK_SIZE)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.packen(stufe=3)
        self.index = z.index_laden(self.packs)
        self.nummer = next(n for n, d in enumerate(self.index.dateien) if d.pfad == "data/gross.bin")

    def _aendern(self, stueck: int) -> None:
        daten = bytearray(self.original)
        daten[stueck * z.LESE_BLOCK + 3] ^= 0xFF
        self.gross.write_bytes(bytes(daten))

    def _ungewaehltes_stueck(self, startwert: int) -> int:
        plan, _bytes = z.stichprobe_planen(self.index, startwert)
        gewaehlt = plan[self.nummer]
        return next(s for s in range(10) if s not in gewaehlt)

    def test_der_plan_nimmt_erstes_letztes_und_ein_mittleres_stueck(self) -> None:
        plan, geplant = z.stichprobe_planen(self.index, 1)
        self.assertEqual(3, len(plan[self.nummer]))
        self.assertIn(0, plan[self.nummer])
        self.assertIn(9, plan[self.nummer])
        self.assertLess(geplant, self.index.logische_bytes, "weniger als alles")

    def test_kleine_dateien_kommen_ganz_dran_leere_gar_nicht(self) -> None:
        plan, geplant = z.stichprobe_planen(self.index, 1)
        klein = [n for n, d in enumerate(self.index.dateien) if d.pfad == "data/klein.cfg"]
        self.assertEqual([None], [plan[n] for n in klein], "eine kleine Datei wird ganz geprueft")
        # Der Packer legt leere Dateien nicht in den Index; ein fremder kann es. Eine davor aendert die Nummern um eins.
        leer = mock.Mock(pfad="data/leer.bin", groesse=0, chunk_zahl=0)
        mit_leerer = mock.Mock(dateien=[leer] + list(self.index.dateien))
        plan_leer, geplant_leer = z.stichprobe_planen(mit_leerer, 1)
        self.assertNotIn(0, plan_leer)
        self.assertEqual((len(plan), geplant), (len(plan_leer), geplant_leer))

    def test_gleicher_startwert_gleiche_auswahl_anderer_startwert_andere(self) -> None:
        a = z.stichprobe_planen(self.index, 5)
        self.assertEqual(a, z.stichprobe_planen(self.index, 5))
        wahlen = {tuple(sorted(z.stichprobe_planen(self.index, s)[0][self.nummer])) for s in range(12)}
        self.assertGreater(len(wahlen), 1, "der Startwert aendert die zufaelligen Stuecke")

    def test_voll_findet_jede_aenderung_die_stichprobe_nur_gewaehlte_stuecke(self) -> None:
        startwert = 7
        frei = self._ungewaehltes_stueck(startwert)
        self._aendern(frei)
        z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=startwert)         # unbemerkt - so ist die Stichprobe
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)                                          # voll
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_die_stichprobe_findet_aenderungen_im_ersten_und_letzten_stueck(self) -> None:
        for stueck in (0, 9):
            self._aendern(stueck)
            with self.assertRaises(z.ZstdPackFehler, msg=str(stueck)) as ctx:
                z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1)
            self.assertIn("inhalt_anders", str(ctx.exception))

    def test_die_stichprobe_findet_aenderungen_an_einer_kleinen_datei(self) -> None:
        Path(self.spiel, "data", "klein.cfg").write_bytes(b"a=2\n")
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1)
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_aufbau_und_groessen_werden_auch_in_der_stichprobe_ganz_geprueft(self) -> None:
        # Eine andere Groesse der Quelle faellt auf, auch wenn die Datei kaum Stuecke in der Stichprobe hat.
        self.gross.write_bytes(self.original + b"x")
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1)
        self.assertIn("quelle_anders", str(ctx.exception))
        self.gross.write_bytes(self.original)
        band = Path(self.packs, z.bandname(0))
        daten = bytearray(band.read_bytes())
        daten[10] ^= 0xFF                                                         # Kopf des Bandes
        band.write_bytes(bytes(daten))
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1)

    def test_bericht_nennt_modus_und_gepruefte_bytes(self) -> None:
        voll, stich = {}, {}
        z.pruefen(self.packs, self.spiel, bericht=voll)
        z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=3, bericht=stich)
        self.assertEqual("voll", voll["modus"])
        self.assertEqual(voll["gesamt"], voll["geprueft"], "voll liest jedes Byte")
        self.assertEqual("stichprobe", stich["modus"])
        self.assertEqual(3, stich["startwert"])
        self.assertEqual(stich["geprueft"], z.stichprobe_planen(self.index, 3)[1])
        self.assertLess(stich["geprueft"], stich["gesamt"])

    def test_ohne_startwert_wird_einer_gewuerfelt_und_im_bericht_genannt(self) -> None:
        bericht = {}
        z.pruefen(self.packs, self.spiel, stichprobe=True, bericht=bericht)
        self.assertIsInstance(bericht["startwert"], int)

    def test_die_stichprobe_liest_weniger_vom_band_als_die_volle_pruefung(self) -> None:
        zaehler = {"voll": 0, "stich": 0}
        original = z._BandPuffer.lesen

        def zaehlen(art):
            def lesen(selbst, offset, laenge):
                zaehler[art] += laenge
                return original(selbst, offset, laenge)
            return lesen

        with mock.patch.object(z._BandPuffer, "lesen", zaehlen("voll")):
            z.pruefen(self.packs, self.spiel)
        with mock.patch.object(z._BandPuffer, "lesen", zaehlen("stich")):
            z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=2)
        self.assertLess(zaehler["stich"], zaehler["voll"])

    def test_ohne_quelle_prueft_die_stichprobe_nur_das_entpacken(self) -> None:
        z.pruefen(self.packs, stichprobe=True, startwert=1)

    def test_ohne_lesefaeden_danach(self) -> None:
        z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1)
        self.assertEqual([], _lesefaeden(), "ein Lesefaden ist zurueckgeblieben")


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class PruefsummenTests(_Ordner):
    """Pruefen ohne die Quelle noch einmal zu lesen (Nutzerwunsch 12.11.2026, Vergleichslauf mit Dump Forge).

    Beim Packen wird je Chunk der CRC-32 der Quellbytes gemerkt; ``pruefen(summen=...)`` entpackt nur noch die Packs und
    vergleicht damit. Im Lauf mit 153,76 GB kostete das zweite Lesen der Quelle (zusammen mit den Packs von derselben Platte)
    33 Minuten, Forge brauchte fuer das Zuruecklesen des Ergebnisses 8.
    """

    def setUp(self) -> None:
        super().setUp()
        self.auswahl, self.erg = self.packen(stufe=3, arbeiter=2)
        self.index = z.index_laden(self.packs)

    def _quellsummen(self) -> list[int]:
        aus: list[int] = []
        for datei in self.index.dateien:
            with open(os.path.join(self.spiel, *datei.pfad.split("/")), "rb") as fh:
                while True:
                    stueck = fh.read(z.CHUNK_SIZE)
                    if not stueck:
                        break
                    aus.append(zlib.crc32(stueck) & 0xFFFFFFFF)
        return aus

    def test_packen_merkt_je_chunk_eine_summe_in_der_reihenfolge_des_index(self) -> None:
        self.assertEqual(self.erg.chunks, len(self.erg.pruefsummen))
        self.assertEqual(self._quellsummen(), list(self.erg.pruefsummen))

    def test_pruefen_mit_summen_oeffnet_keine_quelldatei(self) -> None:
        import builtins
        echt = builtins.open
        geoeffnet: list[str] = []

        def spaeh(datei, *a, **k):
            if isinstance(datei, (str, os.PathLike)) and str(datei).startswith(self.spiel):
                geoeffnet.append(str(datei))
            return echt(datei, *a, **k)

        with mock.patch.object(builtins, "open", spaeh):
            z.pruefen(self.packs, self.spiel, summen=self.erg.pruefsummen)
        self.assertEqual([], geoeffnet, "die Quelle wird nicht gelesen")

    def test_ohne_summen_wird_die_quelle_gelesen_wie_bisher(self) -> None:
        import builtins
        echt = builtins.open
        geoeffnet: list[str] = []

        def spaeh(datei, *a, **k):
            if isinstance(datei, (str, os.PathLike)) and str(datei).startswith(self.spiel):
                geoeffnet.append(str(datei))
            return echt(datei, *a, **k)

        with mock.patch.object(builtins, "open", spaeh):
            z.pruefen(self.packs, self.spiel)
        self.assertTrue(geoeffnet)

    def test_eine_falsche_summe_ist_ein_inhalt_anders(self) -> None:
        summen = array("I", self.erg.pruefsummen)
        summen[3] ^= 1
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel, summen=summen)
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_ein_verdorbenes_band_wird_weiter_bemerkt(self) -> None:
        band = Path(self.packs, z.bandname(0))
        daten = bytearray(band.read_bytes())
        daten[z.VOLUME_HEADER_SIZE + 40] ^= 0xFF                      # mitten im ersten Chunk
        band.write_bytes(bytes(daten))
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel, summen=self.erg.pruefsummen)

    def test_die_groesse_der_quelle_wird_weiter_geprueft(self) -> None:
        with open(os.path.join(self.spiel, "Media", "text.txt"), "ab") as fh:
            fh.write(b"x")
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel, summen=self.erg.pruefsummen)
        self.assertIn("quelle_anders", str(ctx.exception))

    def test_eine_geaenderte_quelle_gleicher_groesse_faellt_nur_mit_dem_quellvergleich_auf(self) -> None:
        """Bewusst so: Die Summen stammen aus den Quellbytes beim Packen; was danach in der Quelle passiert, sagen sie nicht."""
        pfad = Path(self.spiel, "Media", "text.txt")
        daten = bytearray(pfad.read_bytes())
        daten[5] ^= 0xFF
        pfad.write_bytes(bytes(daten))
        z.pruefen(self.packs, self.spiel, summen=self.erg.pruefsummen)           # unbemerkt
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel)                                    # mit dem Quellvergleich bemerkt
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_summen_die_nicht_zum_index_passen_werden_ignoriert_und_die_quelle_gelesen(self) -> None:
        pfad = Path(self.spiel, "Media", "text.txt")
        daten = bytearray(pfad.read_bytes())
        daten[5] ^= 0xFF
        pfad.write_bytes(bytes(daten))
        zu_kurz = array("I", self.erg.pruefsummen[:-1])
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            z.pruefen(self.packs, self.spiel, summen=zu_kurz)
        self.assertIn("inhalt_anders", str(ctx.exception))

    def test_bericht_nennt_den_vergleich(self) -> None:
        a, b, c = {}, {}, {}
        z.pruefen(self.packs, self.spiel, summen=self.erg.pruefsummen, bericht=a)
        z.pruefen(self.packs, self.spiel, bericht=b)
        z.pruefen(self.packs, bericht=c)
        self.assertEqual("pruefsummen", a["vergleich"])
        self.assertEqual("quelle", b["vergleich"])
        self.assertEqual("keiner", c["vergleich"])

    def test_auch_die_stichprobe_nutzt_die_summen(self) -> None:
        bericht: dict = {}
        z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1, summen=self.erg.pruefsummen, bericht=bericht)
        self.assertEqual(("stichprobe", "pruefsummen"), (bericht["modus"], bericht["vergleich"]))
        summen = array("I", self.erg.pruefsummen)
        summen[0] ^= 1                                    # ein Chunk der kleinen Datei "ampr"... im Plan: ganz geprueft
        with self.assertRaises(z.ZstdPackFehler):
            z.pruefen(self.packs, self.spiel, stichprobe=True, startwert=1, summen=summen)

    def test_die_summen_haengen_nicht_von_der_fadenzahl_ab(self) -> None:
        shutil.rmtree(self.packs)
        _a, erg1 = self.packen(stufe=3, arbeiter=1)
        shutil.rmtree(self.packs)
        _a, erg8 = self.packen(stufe=3, arbeiter=8)
        self.assertEqual(list(erg1.pruefsummen), list(erg8.pruefsummen))


class SpielordnerTests(_Ordner):
    def test_uebernehmen_und_erkennen(self) -> None:
        self.assertFalse(z.ist_gepackt(self.spiel))
        auswahl, _erg = self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        self.assertTrue(z.ist_gepackt(self.spiel))
        self.assertEqual([], [n for n in os.listdir(self.packs)])
        z.pruefen(self.spiel, self.spiel)                       # der Satz im Spielordner stimmt mit den Originalen

    def test_originale_entfernen_und_zurueckholen(self) -> None:
        auswahl, _erg = self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        ergebnis = z.originale_entfernen(self.spiel, index)
        self.assertEqual(len(auswahl.gepackt), ergebnis["files"])
        self.assertFalse(os.path.exists(os.path.join(self.spiel, "Media")), "leere Ordner verschwinden")
        for rel in ("eboot.bin", "sce_sys/param.json", "fakelib/libSceAmpr.sprx", "ampr_emu.index", "data/leer.bin"):
            self.assertTrue(os.path.isfile(os.path.join(self.spiel, *rel.split("/"))), rel)
        z.entpacken(self.spiel, self.spiel)
        z.packdateien_entfernen(self.spiel)
        self.assertFalse(z.ist_gepackt(self.spiel))
        for rel, daten in self.inhalt.items():
            self.assertEqual(daten, Path(self.spiel, *rel.split("/")).read_bytes(), rel)

    def test_systemdatei_im_index_wird_nie_entfernt(self) -> None:
        """Gegenprobe zu ``originale_entfernen``: Taucht eine Systemdatei im Index auf, bricht es ab."""
        auswahl = z.Auswahl(gepackt=[("eboot.bin", 1003)])
        z.packen(self.spiel, self.packs, auswahl)
        index = z.index_laden(self.packs)
        with self.assertRaises(z.ZstdPackFehler):
            z.originale_entfernen(self.spiel, index)
        self.assertTrue(os.path.isfile(os.path.join(self.spiel, "eboot.bin")))


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class PackBestandTests(_Ordner):
    """``pack_bestand_pruefen`` (Gesamtpruefung 14.11.2026, P1): kein neues Pack, das ein altes ohne Originale ersetzt."""

    def _index(self) -> bytes:
        return Path(self.spiel, z.INDEX_NAME).read_bytes()

    def _gepackt(self, originale_weg: bool) -> None:
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        if originale_weg:
            z.originale_entfernen(self.spiel, index)

    def test_ungepackter_ordner(self) -> None:
        self.assertEqual("", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_ohne_originale_wird_abgelehnt(self) -> None:
        self._gepackt(originale_weg=True)
        self.assertEqual("ampr_zstd.schon_gepackt", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_gegenprobe_mit_originalen(self) -> None:
        self._gepackt(originale_weg=False)
        self.assertEqual("", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_ein_geaendertes_original_ist_ein_update(self) -> None:
        """R2-P2: Eine lose Datei mit anderer Groesse ist eine neuere Fassung - sie kommt ins neue Pack. "Erst entpacken" haette sie
        mit der alten gepackten ueberschrieben."""
        self._gepackt(originale_weg=False)
        Path(self.spiel, "data", "klein.cfg").write_bytes(b"a=12\n")
        self.assertEqual("", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))
        os.remove(os.path.join(self.spiel, "data", "klein.cfg"))                # Gegenprobe: fehlt sie, bleibt es gesperrt
        self.assertEqual("ampr_zstd.schon_gepackt", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_unlesbarer_index_schuetzt_trotzdem(self) -> None:
        self._gepackt(originale_weg=True)
        daten = bytearray(self._index())
        daten[200] ^= 0xFF
        Path(self.spiel, z.INDEX_NAME).write_bytes(bytes(daten))
        self.assertEqual("ampr_zstd.schon_gepackt", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_ein_unlesbarer_index_schuetzt_im_zweifel(self) -> None:
        """R2-P3: fremde Kennung (etwa ein kuenftiges Format), leer oder beschaedigt - nichts ersetzen, was sich nicht lesen laesst."""
        for inhalt in (b"kein Index", b"", b"AMPRZPK2" + bytes(200)):
            with self.subTest(inhalt=inhalt[:10]):
                Path(self.spiel, z.INDEX_NAME).write_bytes(inhalt)
                self.assertEqual("ampr_zstd.schon_gepackt", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))

    def test_ueberzaehlige_alte_baender_verschwinden(self) -> None:
        """Gesamtpruefung 14.11.2026, P2: Ein frueherer Satz mit mehr Baendern liess die hinteren liegen."""
        self._gepackt(originale_weg=False)
        for nummer in (1, 2, 7):
            Path(self.spiel, z.bandname(nummer)).write_bytes(b"alter Satz")
        auswahl = z.dateien_auswaehlen(self.spiel)
        z.packen(self.spiel, self.packs, auswahl)
        z.uebernehmen(self.packs, self.spiel, z.pruefen(self.packs, self.spiel))
        index = z.index_laden(self.spiel)
        erwartet = {z.bandname(i) for i in range(len(index.baender))} | {z.INDEX_NAME}
        self.assertEqual(erwartet, {n for n in os.listdir(self.spiel) if z.ist_packname(n)})
        z.pruefen(self.spiel, self.spiel)

    def test_entpacken_nicht_in_den_quellordner_auch_in_anderer_schreibung(self) -> None:
        """P3: Ziel im Quellordner, die Quelle anders geschrieben (von Hand getippt) - bisher wurde hineinentpackt."""
        self._gepackt(originale_weg=False)
        ziel = os.path.join(self.spiel, "Entpackt")
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel.upper() if os.name == "nt" else self.spiel, ziel)
        self.assertFalse(os.path.exists(ziel))

    def test_lz4_pack_muss_erst_entpackt_werden(self) -> None:
        for name in ("ampr_assets.index", "AMPR_ASSETS-main-lane00-vol00-000.pak"):
            with self.subTest(name=name):
                Path(self.spiel, name).write_bytes(b"x")
                self.assertEqual("ampr_zstd.lz4_pack_vorhanden",
                                 z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))
                # R5-2: Wird gar nicht mit zstd gepackt, sind LZ4-Reste kein Hindernis.
                self.assertEqual("", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index, lz4_zaehlt=False))
                os.remove(os.path.join(self.spiel, name))
        os.makedirs(os.path.join(self.spiel, "Media", "sub"), exist_ok=True)
        Path(self.spiel, "Media", "sub", "ampr_assets-x.pak").write_bytes(b"x")     # nur in der Wurzel ist es ein Band
        self.assertEqual("", z.pack_bestand_pruefen(z.dateien_auswaehlen(self.spiel), self._index))


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class AbsicherungTests(_Ordner):
    """Gesamtpruefung 11.11.2026: Index-Pfade duerfen nie aus dem Zielordner ausbrechen; Abbrueche hinterlassen nichts Halbes."""

    def test_ziel_pfad_bleibt_im_ordner(self) -> None:
        wurzel = os.path.join(self._tmp, "ziel")
        self.assertEqual(os.path.normpath(os.path.join(wurzel, "data", "a.bin")), z.ziel_pfad(wurzel, "data/a.bin"))
        for schlecht in ("", ".", "..", "../x", "a/../../x", "a/../.."):
            with self.assertRaises(z.ZstdPackFehler, msg=repr(schlecht)):
                z.ziel_pfad(wurzel, schlecht)

    @unittest.skipUnless(os.name == "nt", "Laufwerksbuchstaben gibt es nur unter Windows")
    def test_ziel_pfad_weist_laufwerk_und_datenstrom_ab(self) -> None:
        wurzel = os.path.join(self._tmp, "ziel")
        for schlecht in ("C:x.dll", "C:/x.dll", "Q:boese.bin", "a/b:strom", "a:/b"):
            with self.assertRaises(z.ZstdPackFehler, msg=schlecht):
                z.ziel_pfad(wurzel, schlecht)

    @unittest.skipIf(os.name == "nt", "unter Windows ist der Doppelpunkt verboten")
    def test_ziel_pfad_doppelpunkt_ist_unter_posix_ein_gueltiger_name(self) -> None:
        wurzel = os.path.join(self._tmp, "ziel")
        self.assertTrue(z.ziel_pfad(wurzel, "a:b").startswith(os.path.normpath(wurzel) + os.sep))

    @unittest.skipUnless(os.name == "nt", "Laufwerksbuchstaben gibt es nur unter Windows")
    def test_entpacken_und_entfernen_folgen_keinem_fremden_pfad(self) -> None:
        """Ein selbst gebauter Index mit ``C:/...`` darf weder schreiben noch loeschen, was ausserhalb des Ordners liegt."""
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        fremd = os.path.join(self._tmp, "fremd")
        os.makedirs(fremd)
        boese = os.path.join(fremd, "boese.bin")
        Path(boese).write_bytes(b"gehoert nicht ins Spiel")
        index.dateien[0].pfad = boese.replace("\\", "/")            # absolut, mit Laufwerksbuchstaben
        ziel = os.path.join(self._tmp, "ziel")
        with mock.patch.object(z, "index_laden", return_value=index):
            with self.assertRaises(z.ZstdPackFehler):
                z.entpacken(self.packs, ziel)
        with self.assertRaises(z.ZstdPackFehler):
            z.originale_entfernen(self.spiel, index)
        self.assertEqual(b"gehoert nicht ins Spiel", Path(boese).read_bytes())
        self.assertEqual([], [n for n in os.listdir(fremd) if n != "boese.bin"])

    def test_abgebrochenes_entpacken_laesst_keine_halbe_datei(self) -> None:
        self.packen()
        ziel = os.path.join(self._tmp, "ziel")
        echt = z.chunk_entpacken
        aufrufe: list[int] = []

        def verdorben(*args, **kwargs):
            aufrufe.append(1)
            if len(aufrufe) == 3:
                raise z.ZstdPackFehler("ampr_zstd.chunk_pruefsumme")
            return echt(*args, **kwargs)

        with mock.patch.object(z, "chunk_entpacken", side_effect=verdorben):
            with self.assertRaises(z.ZstdPackFehler):
                z.entpacken(self.packs, ziel)
        halbe = [os.path.join(p, n) for p, _u, ns in os.walk(ziel) for n in ns if n.endswith(".zstd-teil")]
        self.assertEqual([], halbe)

    def test_abbrechen_wirkt_mitten_in_einer_grossen_datei(self) -> None:
        """Gesamtpruefung 27.11.2026: ABBRECHEN galt nur zwischen zwei Dateien - eine einzelne UE-.pak mit 20 bis 60 GB lief bis zu
        ihrem Ende weiter. Gedrueckt nach dem ersten Stueck der ersten mehrteiligen Datei, endet das Entpacken nach genau diesem."""
        self.packen()
        index = z.index_laden(self.packs)
        davor = 0
        for datei in index.dateien:
            stuecke = -(-datei.groesse // z.CHUNK_SIZE)
            if stuecke >= 2:
                break
            davor += stuecke
        else:
            self.fail("Das Testspiel hat keine Datei aus mehreren Stuecken")
        ziel = os.path.join(self._tmp, "ziel")
        echt = z.chunk_entpacken
        aufrufe: list[int] = []

        def zaehlend(*args, **kwargs):
            aufrufe.append(1)
            return echt(*args, **kwargs)

        with mock.patch.object(z, "chunk_entpacken", side_effect=zaehlend):
            with self.assertRaises(z.ZstdPackFehler) as ctx:
                z.entpacken(self.packs, ziel, abbruch=lambda: len(aufrufe) > davor)
        self.assertIn("abgebrochen", str(ctx.exception))
        self.assertEqual(davor + 1, len(aufrufe))
        halbe = [os.path.join(p, n) for p, _u, ns in os.walk(ziel) for n in ns if n.endswith(".zstd-teil")]
        self.assertEqual([], halbe)

    def test_entpacken_im_spielordner_bricht_sauber_ab(self) -> None:
        """Bricht das Entpacken im Spielordner ab, sind die Originale ganz und keine ``.zstd-teil`` bleibt liegen."""
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        echt = z.chunk_entpacken
        aufrufe: list[int] = []

        def verdorben(*args, **kwargs):
            aufrufe.append(1)
            if len(aufrufe) == 4:
                raise z.ZstdPackFehler("ampr_zstd.chunk_pruefsumme")
            return echt(*args, **kwargs)

        with mock.patch.object(z, "chunk_entpacken", side_effect=verdorben):
            with self.assertRaises(z.ZstdPackFehler):
                z.entpacken(self.spiel, self.spiel)
        for rel, daten in self.inhalt.items():
            self.assertEqual(daten, Path(self.spiel, *rel.split("/")).read_bytes(), rel)
        self.assertFalse([n for _p, _u, ns in os.walk(self.spiel) for n in ns if n.endswith(".zstd-teil")])

    def test_uebernehmen_abbruch_hinterlaesst_keinen_mischsatz(self) -> None:
        """Ein frueherer Satz verliert zuerst den Index: bricht die Uebernahme ab, gilt der Ordner als nicht gepackt."""
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        self.assertTrue(z.ist_gepackt(self.spiel))
        zweite = os.path.join(self._tmp, "packs2")
        z.packen(self.spiel, zweite, z.dateien_auswaehlen(self.spiel), stufe=5)
        index2 = z.pruefen(zweite, self.spiel)
        aufrufe: list[int] = []

        def abbruch() -> bool:
            aufrufe.append(1)
            return len(aufrufe) >= 2                              # nach dem ersten Band

        with self.assertRaises(z.ZstdPackFehler):
            z.uebernehmen(zweite, self.spiel, index2, abbruch=abbruch)
        self.assertFalse(z.ist_gepackt(self.spiel), "kein alter Index neben neuen Baendern")

    def test_uebernehmen_ohne_vorgaenger_und_mit_vorgaenger(self) -> None:
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)              # ohne Vorgaenger
        zweite = os.path.join(self._tmp, "packs2")
        z.packen(self.spiel, zweite, z.dateien_auswaehlen(self.spiel), stufe=5)
        index2 = z.pruefen(zweite, self.spiel)
        z.uebernehmen(zweite, self.spiel, index2)                 # mit Vorgaenger
        self.assertTrue(z.ist_gepackt(self.spiel))
        self.assertEqual(index2.stufe, z.index_laden(self.spiel).stufe)
        z.pruefen(self.spiel, self.spiel)

    def test_neuer_ordner_meldet_nicht_lesbaren_unterordner(self) -> None:
        """``os.walk`` ohne ``onerror`` liess einen nicht lesbaren Unterordner still fehlen: die Kopie galt als vollstaendig."""
        self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        ziel = os.path.join(self._tmp, "kopie")
        echt = os.walk

        def walk_mit_fehler(wurzel, topdown=True, onerror=None, followlinks=False):
            if onerror is not None:
                onerror(PermissionError(13, "Zugriff verweigert", os.path.join(wurzel, "data")))
            return echt(wurzel, topdown, onerror, followlinks)

        with mock.patch.object(z.os, "walk", side_effect=walk_mit_fehler):
            with self.assertRaises(z.ZstdPackFehler):
                z.entpacken_in_neuen_ordner(self.spiel, ziel)


class RegelTests(_Ordner):
    """Eigene Packregeln (TOML) wie bei Forge: letzte treffende Regel gewinnt, Systemdateien bleiben immer lose."""

    def _regeln(self, text: str) -> "z.Regeln":
        pfad = os.path.join(self._tmp, "regeln.toml")
        Path(pfad).write_text(text, encoding="utf-8")
        return z.regeln_laden(pfad)

    def test_vorgabe_ist_lose_und_die_letzte_regel_gewinnt(self) -> None:
        r = self._regeln('[[rule]]\naction="compress"\ninclude="Media/*"\n[[rule]]\naction="loose"\ninclude="Media/*"\nexclude="*.txt"\n')
        self.assertEqual("loose", r.standard)
        self.assertEqual("compress", r.aktion("Media/text.txt"))
        self.assertEqual("loose", r.aktion("Media/zufall.bin"))
        self.assertEqual("loose", r.aktion("sonstwo.bin"), "keine Regel trifft: Vorgabe")

    def test_gross_klein_zaehlt_und_stern_kreuzt_den_schraegstrich(self) -> None:
        r = self._regeln('[pack]\ndefault_action="loose"\n[[rule]]\ninclude="Daten/*"\n')
        self.assertEqual("compress", r.aktion("Daten/a/b/c.bin"))
        self.assertEqual("loose", r.aktion("daten/a.bin"))

    def test_store_packt_wie_compress_und_unbekannte_schluessel_werden_gemeldet(self) -> None:
        r = self._regeln('[pack]\nworkers=4\ndefault_action="store"\n[groups]\nx=1\n[[rule]]\ninclude=["a","b"]\nhot=true\n')
        self.assertEqual("store", r.standard)
        self.assertEqual({"pack.workers", "rule.hot", "groups"}, set(r.ignoriert))

    def test_fehler_werden_abgelehnt(self) -> None:
        for text in ("kein [toml", '[pack]\ndefault_action="packen"\n', '[[rule]]\naction="zip"\n',
                     '[[rule]]\ninclude=[]\n', '[[rule]]\ninclude_from="x.txt"\n', '[[rule]]\ninclude=3\n'):
            with self.assertRaises(z.ZstdPackFehler, msg=text):
                self._regeln(text)
        with self.assertRaises(z.ZstdPackFehler):
            z.regeln_laden(os.path.join(self._tmp, "gibt_es_nicht.toml"))

    # --- include_from / exclude_from (Forge v0.5.4) -------------------------------------------------------------
    def _muster(self, name: str, text: str) -> None:
        pfad = os.path.join(self._tmp, *name.split("/"))
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        Path(pfad).write_text(text, encoding="utf-8")

    def test_musterdatei_wird_an_include_und_exclude_gehaengt(self) -> None:
        self._muster("liste.txt", "# Kommentar\n\n  Media/a.bin  \nMedia/*.ogg\n")
        self._muster("weg.txt", "Media/laut.ogg\n")
        r = self._regeln('[pack]\ndefault_action="loose"\n[[rule]]\ninclude_from="liste.txt"\nexclude_from=["weg.txt"]\n')
        self.assertEqual("compress", r.aktion("Media/a.bin"), "genauer Pfad aus der Datei, Leerraum getrimmt")
        self.assertEqual("compress", r.aktion("Media/x.ogg"), "Glob aus der Datei")
        self.assertEqual("loose", r.aktion("Media/laut.ogg"), "exclude_from nimmt die Datei wieder heraus")
        self.assertEqual("loose", r.aktion("Anderes/b.bin"), "ohne include gibt es keine Vorgabe **, wenn die Datei Muster hat")
        self.assertEqual([], r.ignoriert, "include_from und exclude_from sind bekannte Schluessel")

    def test_include_und_include_from_ergaenzen_sich(self) -> None:
        self._muster("mehr.txt", "Daten/b.bin\n")
        r = self._regeln('[[rule]]\ninclude=["Daten/a.bin"]\ninclude_from="mehr.txt"\n')
        self.assertEqual("compress", r.aktion("Daten/a.bin"))
        self.assertEqual("compress", r.aktion("Daten/b.bin"))
        self.assertEqual("loose", r.aktion("Daten/c.bin"))

    def test_leere_musterdatei_laesst_die_vorgabe_stern_stehen(self) -> None:
        self._muster("leer.txt", "# nur ein Kommentar\n\n")
        r = self._regeln('[[rule]]\ninclude_from="leer.txt"\n')
        self.assertEqual("compress", r.aktion("irgendwas/datei.bin"))

    def test_include_leer_mit_leerer_musterdatei_ist_ein_fehler(self) -> None:
        self._muster("leer.txt", "\n")
        with self.assertRaises(z.ZstdPackFehler):
            self._regeln('[[rule]]\ninclude=[]\ninclude_from="leer.txt"\n')

    def test_unterordner_ist_erlaubt(self) -> None:
        self._muster("listen/eins.txt", "Media/a.bin\n")
        r = self._regeln('[[rule]]\ninclude_from="listen/eins.txt"\n')
        self.assertEqual("compress", r.aktion("Media/a.bin"))

    def test_unzulaessige_namen_werden_abgelehnt(self) -> None:
        self._muster("ok.txt", "a\n")
        for name in ("../ok.txt", "./ok.txt", "/ok.txt", "C:/ok.txt", "a\\\\ok.txt", "x//ok.txt", "", "fehlt.txt", "listen"):
            with self.subTest(name=name):
                os.makedirs(os.path.join(self._tmp, "listen"), exist_ok=True)
                with self.assertRaises(z.ZstdPackFehler):
                    self._regeln('[[rule]]\ninclude_from=%r\n' % name)

    def test_musterdatei_ueber_der_groessengrenze_und_kein_utf8(self) -> None:
        self._muster("gross.txt", "a\n" * (z.MUSTERDATEI_MAX_BYTES // 2 + 1))
        with self.assertRaises(z.ZstdPackFehler):
            self._regeln('[[rule]]\ninclude_from="gross.txt"\n')
        Path(self._tmp, "kaputt.txt").write_bytes(b"\xff\xfe\x00\x80")
        with self.assertRaises(z.ZstdPackFehler):
            self._regeln('[[rule]]\ninclude_from="kaputt.txt"\n')

    def test_zu_viele_globs_werden_abgelehnt_und_genaue_pfade_gehen_schnell(self) -> None:
        self._muster("globs.txt", "".join("d%d/*.bin\n" % i for i in range(z.MUSTER_MAX_GLOBS + 1)))
        with self.assertRaises(z.ZstdPackFehler):
            self._regeln('[[rule]]\ninclude_from="globs.txt"\n')
        self._muster("viele.txt", "".join("m/%d\n" % i for i in range(50_000)))
        r = self._regeln('[[rule]]\ninclude_from="viele.txt"\n')
        import time
        t0 = time.time()
        for i in range(2000):
            r.aktion("m/%d" % (i * 7))
        self.assertLess(time.time() - t0, 2.0, "genaue Pfade werden in einer Menge gesucht, nicht je Muster")
        self.assertEqual("compress", r.aktion("m/49999"))
        self.assertEqual("loose", r.aktion("m/50000"))

    @unittest.skipUnless(hasattr(os, "symlink"), "keine Verknuepfungen")
    def test_verknuepfung_als_musterdatei_wird_abgelehnt(self) -> None:
        ziel = os.path.join(self._tmp, "echt.txt")
        Path(ziel).write_text("a\n", encoding="utf-8")
        try:
            os.symlink(ziel, os.path.join(self._tmp, "link.txt"))
        except (OSError, NotImplementedError):
            self.skipTest("Verknuepfung nicht anlegbar (Rechte)")
        with self.assertRaises(z.ZstdPackFehler):
            self._regeln('[[rule]]\ninclude_from="link.txt"\n')

    def test_zu_grosse_datei(self) -> None:
        pfad = os.path.join(self._tmp, "gross.toml")
        Path(pfad).write_text("#" * (z.PROFIL_MAX_BYTES + 1), encoding="utf-8")
        with self.assertRaises(z.ZstdPackFehler):
            z.regeln_laden(pfad)

    def test_die_auswahl_meldet_den_durchgang_vorher(self) -> None:
        gemeldet: list[str] = []
        z.dateien_auswaehlen(self.spiel, melden=gemeldet.append)
        self.assertEqual([os.path.abspath(self.spiel)], gemeldet)

    def test_auswahl_mit_regeln_laesst_systemdateien_trotzdem_lose(self) -> None:
        r = self._regeln('[pack]\ndefault_action="compress"\n[[rule]]\naction="loose"\ninclude="Media/*"\n')
        a = z.dateien_auswaehlen(self.spiel, regeln=r)
        gepackt = {p for p, _g in a.gepackt}
        self.assertNotIn("Media/text.txt", gepackt)
        self.assertIn("data/genau.bin", gepackt)
        self.assertNotIn("eboot.bin", gepackt)
        self.assertEqual(2, a.nach_regeln_lose)
        # Eine Regel, die alles packen will, packt trotzdem keine Systemdatei.
        alles = self._regeln('[[rule]]\ninclude="**"\n')
        gepackt2 = {p for p, _g in z.dateien_auswaehlen(self.spiel, regeln=alles).gepackt}
        self.assertNotIn("eboot.bin", gepackt2)
        self.assertNotIn("fakelib/libSceAmpr.sprx", gepackt2)
        self.assertNotIn("data/leer.bin", gepackt2)

    def test_eine_zweite_startdatei_bleibt_lose_auch_gegen_die_regeln(self) -> None:
        """Uncharted: Legacy of Thieves startet seine zweite Haelfte ueber ``tllr-boot.bin`` (21.12.2026; ps5-dump-forge, Issue #103).

        Die Konsole liest eine solche Datei selbst. Ihr Name verraet sie nicht, es zaehlt die Kennung - deshalb wird die gewoehnliche
        ``daten.bin`` daneben weiter gepackt, ebenso ein Programm in einem Unterordner (dorthin springt kein Start).
        """
        programme = {"tllr-boot.bin": b"\x54\x14\xf5\xee", "alt.BIN": b"\x4f\x15\x3d\x1d", "roh.bin": b"\x7fELF"}
        for name, kennung in programme.items():
            with open(os.path.join(self.spiel, name), "wb") as fh:
                fh.write(kennung + bytes(500))
        for name, daten in (("daten.bin", b"ABCD" * 500), ("kurz.bin", b"\x7fE"), ("data/tief.bin", b"\x7fELF" + bytes(500)),
                            ("anders.dat", b"\x7fELF" + bytes(500))):
            with open(os.path.join(self.spiel, *name.split("/")), "wb") as fh:
                fh.write(daten)
        self.assertEqual(frozenset(programme), z.startdateien_im_ordner(self.spiel))
        for regeln in (None, self._regeln('[[rule]]\ninclude="**"\n')):
            with self.subTest(regeln=regeln is not None):
                a = z.dateien_auswaehlen(self.spiel, regeln=regeln)
                gepackt = {p for p, _g in a.gepackt}
                self.assertEqual(sorted(programme), sorted(a.startdateien))
                self.assertFalse(set(programme) & gepackt)
                self.assertLessEqual(set(programme), {p for p, _g in a.lose})
                self.assertLessEqual({"daten.bin", "kurz.bin", "data/tief.bin", "anders.dat"}, gepackt)
        self.assertEqual(frozenset(), z.startdateien_im_ordner(os.path.join(self.spiel, "gibt_es_nicht")))

    def test_ordner_und_baum_finden_dieselben_startdateien(self) -> None:
        from ps5_validator.utils import spielbaum as sb

        self.assertEqual([], z.dateien_auswaehlen(self.spiel).startdateien, "Gegenprobe: ein Spiel ohne zweite Startdatei")
        for name in ("tllr-boot.bin", "zweite.bin"):
            with open(os.path.join(self.spiel, name), "wb") as fh:
                fh.write(b"\x54\x14\xf5\xee" + bytes(500))
        baum = sb.OrdnerBaum(self.spiel)
        self.assertEqual({"tllr-boot.bin", "zweite.bin"}, set(z.startdateien_im_baum(baum)))
        aus_baum = z.auswahl_aus_liste(sb.einordnen(baum), starter=z.startdateien_im_baum(baum))
        aus_ordner = z.dateien_auswaehlen(self.spiel)
        self.assertEqual((aus_ordner.gepackt, aus_ordner.lose, aus_ordner.startdateien),
                         (aus_baum.gepackt, aus_baum.lose, aus_baum.startdateien))

    def test_ohne_regeln_bleibt_alles_wie_bisher(self) -> None:
        self.assertEqual(z.dateien_auswaehlen(self.spiel).gepackt, z.dateien_auswaehlen(self.spiel, regeln=None).gepackt)


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class WerkzeugTests(_Ordner):
    """Die Funktionen hinter dem Asset-Pack-Werkzeug (Pruefen, Entpacken in den Ordner oder eine Kopie)."""

    def setUp(self) -> None:
        super().setUp()
        self.auswahl, _erg = self.packen()
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        z.originale_entfernen(self.spiel, index)

    def test_befund(self) -> None:
        b = z.befund(self.spiel)
        self.assertEqual(len(self.auswahl.gepackt), b["dateien"])
        self.assertEqual(self.auswahl.gepackte_bytes, b["logisch"])
        self.assertEqual(0, b["fehlende_baender"])
        os.remove(os.path.join(self.spiel, z.bandname(0)))
        b = z.befund(self.spiel)
        self.assertEqual(1, b["fehlende_baender"])
        self.assertEqual(z.bandname(0), b["erste_fehlende"])

    def test_platzbedarf(self) -> None:
        im_ordner = z.platzbedarf(self.spiel, True)
        self.assertEqual(self.auswahl.gepackte_bytes, im_ordner)
        self.assertGreater(z.platzbedarf(self.spiel, False), im_ordner)

    def test_in_neuen_ordner(self) -> None:
        ziel = os.path.join(self._tmp, "kopie")
        erg = z.entpacken_in_neuen_ordner(self.spiel, ziel)
        self.assertEqual(len(self.auswahl.gepackt), erg["files"])
        for rel, daten in self.inhalt.items():
            self.assertEqual(daten, Path(ziel, *rel.split("/")).read_bytes(), rel)
        self.assertFalse(any(z.ist_packname(n) for n in os.listdir(ziel)), "keine Packdateien in der Kopie")
        self.assertTrue(z.ist_gepackt(self.spiel), "das Original bleibt gepackt")

    def test_ziel_muss_neu_oder_leer_sein(self) -> None:
        voll = os.path.join(self._tmp, "voll")
        os.makedirs(voll)
        Path(voll, "x").write_bytes(b"1")
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel, voll)
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel, os.path.join(self.spiel, "innen"))

    def test_im_ordner(self) -> None:
        erg = z.entpacken_in_ordner(self.spiel)
        self.assertEqual(len(self.auswahl.gepackt), erg["files"])
        self.assertFalse(z.ist_gepackt(self.spiel))
        for rel, daten in self.inhalt.items():
            self.assertEqual(daten, Path(self.spiel, *rel.split("/")).read_bytes(), rel)


if __name__ == "__main__":
    unittest.main()
