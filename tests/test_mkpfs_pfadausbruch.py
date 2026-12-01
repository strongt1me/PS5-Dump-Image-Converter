# -*- coding: utf-8 -*-
"""Ein praepariertes Abbild darf beim Entpacken nicht ausserhalb des Ausgabeordners schreiben.

Gesamtpruefung 28.11.2026 (Sicherheit, Befund S1): Der exFAT-Leser von MkPFS uebernahm die Namen ungeprueft aus dem
Abbild, und die Entpacker bauten das Ziel mit ``output_path / rel_path``. Unter Windows ergibt
``Path(r"D:\\out") / r"C:\\Windows\\x.dll"`` aber ``C:\\Windows\\x.dll``, und ``..\\..\\x`` loest Windows beim Oeffnen nach
oben auf. Das Programm laeuft unter Windows erhoeht - ein als Spiel verteiltes ``.exfat``/``.ffpfs`` haette so als
Administrator eine beliebige Datei schreiben koennen. Dazu lief ein Ordner, der auf sich selbst zeigt, in einen
``RecursionError``, den kein Aufrufer faengt.

Wächter der zwölften Abweichung in ``MkPFS-1.1.0/UPSTREAM.md``.
"""
from __future__ import annotations

import gzip
import io
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "MkPFS-1.1.0"))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("mkpfs_pfadausbruch")

from mkpfs import consts                                     # noqa: E402
from mkpfs import exfat                                      # noqa: E402
from mkpfs import pfs                                        # noqa: E402
from mkpfs.pbar import Progress                              # noqa: E402

# Kleines echtes exFAT-Abbild der Vorlage: hello.txt, sub/inner.bin, big.bin
_FIXTURE = PROJEKT / "MkPFS-1.1.0" / "tests" / "fixtures" / "tiny.exfat.gz"


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-le")


def _abbild_mit_name(alt: str, neu: str) -> bytes:
    """Das Abbild der Vorlage, in dem der Name ``alt`` durch ``neu`` (gleich lang) ersetzt ist - die Namens-Pruefsumme
    prueft der Leser nicht, genau wie ein Angreifer sie nicht anpassen muesste."""
    assert len(alt) == len(neu)
    daten = gzip.decompress(_FIXTURE.read_bytes())
    assert daten.count(_utf16(alt)) >= 1, alt
    return daten.replace(_utf16(alt), _utf16(neu))


def _abbild_mit_zyklus() -> bytes:
    """``sub`` zeigt mit seinem ersten Cluster auf das Wurzelverzeichnis."""
    daten = bytearray(gzip.decompress(_FIXTURE.read_bytes()))
    wurzel = exfat.ExfatReader(io.BytesIO(bytes(daten))).geometry.root_dir_cluster
    name_pos = bytes(daten).find(_utf16("sub"))
    assert name_pos > 0
    eintrag = name_pos - 2                      # Namenseintrag: Typ 0xC1, Flags, dann die Zeichen
    assert daten[eintrag] == 0xC1
    strom = eintrag - 32                        # davor der Stream-Extension-Eintrag
    assert daten[strom] == 0xC0
    struct.pack_into("<I", daten, strom + 0x14, wurzel)
    return bytes(daten)


def _wie_windows():  # noqa: ANN202
    """``\\`` und ``:`` weist ``unsafe_entry_name`` nur unter Windows ab (R7, 01.12.2026) - die Windows-Faelle laufen so
    auf jedem System."""
    return mock.patch.object(exfat.os, "name", "nt")


def _strom_eintrag(daten: bytearray, name: str) -> int:
    """Lage des Stream-Extension-Eintrags zur Datei ``name`` (der Eintrag vor ihrem ersten Namenseintrag)."""
    name_pos = bytes(daten).find(_utf16(name))
    assert name_pos > 0, name
    assert daten[name_pos - 2] == 0xC1 and daten[name_pos - 2 - 32] == 0xC0
    return name_pos - 2 - 32


class _ZaehlendeDatei(io.BytesIO):
    def __init__(self, daten: bytes) -> None:
        super().__init__(daten)
        self.lesungen = 0

    def read(self, *args, **kwargs):  # noqa: ANN002, ANN003, ANN201
        self.lesungen += 1
        return super().read(*args, **kwargs)


def _dateien_unter(ordner: str) -> list[str]:
    gefunden = []
    for wurzel, _ordner, dateien in os.walk(ordner):
        gefunden.extend(os.path.relpath(os.path.join(wurzel, d), ordner) for d in dateien)
    return sorted(gefunden)


class _Grundlage(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="pfadausbruch_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        # Ausgabe zwei Ebenen tief, damit ``..\\..\\x`` noch im Testordner landen wuerde (und dort sichtbar waere)
        self.aus = os.path.join(self.tmp, "a", "b", "aus")

    def abbild(self, daten: bytes, name: str = "x.exfat") -> Path:
        pfad = Path(self.tmp) / name
        pfad.write_bytes(daten)
        return pfad

    def nichts_ausserhalb(self) -> None:
        ausserhalb = [d for d in _dateien_unter(self.tmp) if not d.startswith(os.path.join("a", "b", "aus"))
                      and not d.endswith((".exfat", ".ffpfs"))]
        self.assertEqual(ausserhalb, [], "ausserhalb der Ausgabe geschrieben")


class NamenTests(unittest.TestCase):
    def test_unsichere_namen(self) -> None:
        with _wie_windows():
            for name in ("", ".", "..", "a/b", "a\\b", "C:x", "x:strom", "a\x00b", "zeile\numbruch", "\x1f"):
                with self.subTest(name=name):
                    self.assertTrue(exfat.unsafe_entry_name(name))

    def test_rueckstrich_und_doppelpunkt_nur_unter_windows(self) -> None:
        """R7 (Gesamtpruefung 01.12.2026): Unter Linux/macOS sind ``\\`` und ``:`` gueltige Zeichen eines Dateinamens."""
        aus = Path(tempfile.gettempdir()) / "aus"                     # vor dem Umstellen: Path folgt sonst os.name
        with mock.patch.object(exfat.os, "name", "posix"):
            for name in ("a\\b", "x:strom", "C:x"):
                with self.subTest(name=name):
                    self.assertFalse(exfat.unsafe_entry_name(name))
            for name in ("", ".", "..", "a/b", "a\x00b", "\x1f"):
                with self.subTest(name=name):
                    self.assertTrue(exfat.unsafe_entry_name(name))
            for rel in ("../x", "a/../../x", "/abs", "a//b", ""):
                with self.subTest(rel=rel):
                    with self.assertRaises(ValueError):
                        pfs._extract_target(aus, rel)

    def test_gewoehnliche_namen(self) -> None:
        for name in ("eboot.bin", "param.json", "...x", "a b", "Ünïcödé.txt", "x.", "[EU] Spiel (v1.02)"):
            with self.subTest(name=name):
                self.assertFalse(exfat.unsafe_entry_name(name))

    def test_ziel_bleibt_im_ordner(self) -> None:
        aus = Path(tempfile.gettempdir()) / "aus"
        self.assertEqual(pfs._extract_target(aus, "sce_sys/param.json"), aus / "sce_sys" / "param.json")
        with _wie_windows():
            for rel in ("../x", "a/../../x", "a\\..\\..\\x", "C:\\Windows\\x.dll", "C:x", "/abs", "a//b", ""):
                with self.subTest(rel=rel):
                    with self.assertRaises(ValueError):
                        pfs._extract_target(aus, rel)


class ExfatLeserTests(_Grundlage):
    def test_name_mit_rueckstrich_wird_abgewiesen(self) -> None:
        daten = _abbild_mit_name("hello.txt", "..\\..\\x.t")
        with _wie_windows(), self.assertRaises(exfat.ExfatError):
            exfat.ExfatReader(io.BytesIO(daten)).root_entries()

    def test_name_mit_laufwerk_wird_abgewiesen(self) -> None:
        daten = _abbild_mit_name("hello.txt", "C:hel.txt")
        with _wie_windows(), self.assertRaises(exfat.ExfatError):
            exfat.ExfatReader(io.BytesIO(daten)).root_entries()

    def test_name_mit_zeichen_ausserhalb_der_bmp(self) -> None:
        """L3 (Gesamtpruefung 01.12.2026): ``name_length`` zaehlt UTF-16-Einheiten, ein Emoji belegt zwei."""
        neu = "hel\U0001F600o.tx".encode("utf-16-le")                # neun UTF-16-Einheiten wie "hello.txt"
        daten = gzip.decompress(_FIXTURE.read_bytes()).replace(_utf16("hello.txt"), neu)
        namen = sorted(e.rel_path for e in exfat.ExfatReader(io.BytesIO(daten)).iter_files())
        self.assertIn("hel\U0001F600o.tx", namen)

    def test_ordner_im_kreis_ist_ein_fehler_kein_recursionerror(self) -> None:
        with self.assertRaises(exfat.ExfatError) as ctx:
            exfat.ExfatReader(io.BytesIO(_abbild_mit_zyklus())).root_entries()
        self.assertIn("cycle", str(ctx.exception))

    def test_gewoehnliches_abbild_unveraendert(self) -> None:
        namen = sorted(e.rel_path for e in exfat.ExfatReader(
            io.BytesIO(gzip.decompress(_FIXTURE.read_bytes()))).iter_files())
        self.assertEqual(namen, ["big.bin", "hello.txt", "sub/inner.bin"])

    def test_unterklasse_mit_vier_argumenten_geht_weiter(self) -> None:
        # programm_sdk ueberschreibt _walk_directory mit genau vier Argumenten
        class _NurWurzel(exfat.ExfatReader):
            def _walk_directory(self, first_cluster, no_fat_chain, length, rel_dir):  # noqa: ANN001, ANN202
                return [] if rel_dir else super()._walk_directory(first_cluster, no_fat_chain, length, rel_dir)

        leser = _NurWurzel(io.BytesIO(gzip.decompress(_FIXTURE.read_bytes())))
        self.assertEqual(sorted(e.name for e in leser.root_entries()), ["big.bin", "hello.txt", "sub"])


class BeschaedigtesExfatTests(unittest.TestCase):
    """L6 (Gesamtpruefung 01.12.2026): Laengen und Kettenwerte hinter dem Volumen sind ``ExfatError`` - kein endloses Lesen
    leerer Bytes, kein ``struct.error`` (``spielbaum`` faengt nur ``ExfatError``)."""

    def test_riesige_laenge_ohne_fat_kette_bricht_sofort_ab(self) -> None:
        daten = bytearray(gzip.decompress(_FIXTURE.read_bytes()))
        strom = _strom_eintrag(daten, "big.bin")
        self.assertTrue(daten[strom + 1] & 0x02, "big.bin liegt am Stueck (NoFatChain)")
        struct.pack_into("<Q", daten, strom + 0x18, 64 * 1024 * 1024)
        fh = _ZaehlendeDatei(bytes(daten))
        leser = exfat.ExfatReader(fh)
        eintrag = next(e for e in leser.iter_files() if e.name == "big.bin")
        vorher = fh.lesungen
        with self.assertRaises(exfat.ExfatError):
            b"".join(leser.read_file(eintrag))
        self.assertLessEqual(fh.lesungen - vorher, 1, "hinter dem Dateiende weitergelesen")

    def test_kettenwert_hinter_dem_volumen_ist_exfaterror(self) -> None:
        daten = bytearray(gzip.decompress(_FIXTURE.read_bytes()))
        leser = exfat.ExfatReader(io.BytesIO(bytes(daten)))
        geo = leser.geometry
        eintrag = next(e for e in leser.iter_files() if e.name == "big.bin")
        strom = _strom_eintrag(daten, "big.bin")
        daten[strom + 1] &= ~0x02 & 0xFF                              # ab jetzt ueber die FAT-Kette
        fat = geo.fat_offset_sectors * geo.bytes_per_sector
        struct.pack_into("<I", daten, fat + eintrag.first_cluster * 4, 0x10000000)
        leser = exfat.ExfatReader(io.BytesIO(bytes(daten)))
        eintrag = next(e for e in leser.iter_files() if e.name == "big.bin")
        self.assertFalse(eintrag.no_fat_chain)
        with self.assertRaises(exfat.ExfatError):
            b"".join(leser.read_file(eintrag))

    def test_riesiger_cluster_shift_ist_exfaterror(self) -> None:
        """D2-1 (Runde 2): Byte 0x6D = 40 ergab ``cluster_size = 2**49`` und beim ersten Lesen einen MemoryError."""
        daten = bytearray(gzip.decompress(_FIXTURE.read_bytes()))
        geo = exfat.ExfatReader(io.BytesIO(bytes(daten))).geometry
        self.assertLessEqual(daten[0x6C] + daten[0x6D], 25, "das eigene Testabbild liegt unter der Grenze")
        self.assertGreater(geo.bytes_per_sector, 0)
        for wert in (40, 60, 25 - daten[0x6C] + 1):
            daten[0x6D] = wert
            with self.subTest(wert=wert), self.assertRaises(exfat.ExfatError):
                exfat.ExfatReader(io.BytesIO(bytes(daten)))
        daten[0x6D] = 25 - daten[0x6C]                                # 32 MiB je Cluster: noch erlaubt
        exfat.ExfatReader(io.BytesIO(bytes(daten)))


class ExfatEntpackenTests(_Grundlage):
    def test_ausbruch_ueber_rueckstriche(self) -> None:
        bild = self.abbild(_abbild_mit_name("hello.txt", "..\\..\\x.t"))
        with _wie_windows():
            ergebnis = pfs.extract_exfat_image(bild, Path(self.aus))
        self.assertTrue(ergebnis.errors)
        self.nichts_ausserhalb()
        self.assertEqual(ergebnis.files_written, 0)

    def test_ausbruch_ueber_laufwerk(self) -> None:
        bild = self.abbild(_abbild_mit_name("hello.txt", "C:hel.txt"))
        with _wie_windows():
            ergebnis = pfs.extract_exfat_image(bild, Path(self.aus))
        self.assertTrue(ergebnis.errors)
        self.nichts_ausserhalb()

    def test_zyklus_bricht_sauber_ab(self) -> None:
        bild = self.abbild(_abbild_mit_zyklus())
        ergebnis = pfs.extract_exfat_image(bild, Path(self.aus))
        self.assertTrue(ergebnis.errors)
        self.assertIn("cycle", " ".join(ergebnis.errors))

    def test_gewoehnliches_abbild_entpackt(self) -> None:
        bild = self.abbild(gzip.decompress(_FIXTURE.read_bytes()))
        ergebnis = pfs.extract_exfat_image(bild, Path(self.aus))
        self.assertEqual(ergebnis.errors, [])
        self.assertEqual(_dateien_unter(self.aus), sorted(["big.bin", "hello.txt", os.path.join("sub", "inner.bin")]))
        self.assertEqual(Path(self.aus, "hello.txt").read_bytes(), b"hello exfat")


class PfsEntpackenTests(_Grundlage):
    """Der PFS-Weg wies bisher nur ``/`` im Namen ab; ``\\`` und ``:`` gingen bis zum Schreiben durch."""

    def _pfs(self, inhalte: dict[str, bytes]) -> Path:
        ziel = Path(self.tmp) / "x.ffpfs"
        eintraege = [(rel, len(d), (lambda d=d: iter([d]))) for rel, d in inhalte.items()]
        pfs.build_pfs(source_root=Path("x"), output_path=ziel, block_size=65536, pfs_version=consts.PFS_VERSION_PS5,
                      inode_bits=32, case_insensitive=True, signed=False, compress=False, threshold_gain=0, cpu_count=1,
                      zlib_level=6, dry_run=False, verbose=False, progress=Progress(enabled=False), eintraege=eintraege)
        return ziel

    def test_ausbruch_ueber_rueckstriche(self) -> None:
        # MkPFS baut keinen Namen mit ``\``, und ein nachtraeglich geaenderter Name faellt an der Pruefsumme der
        # flat_path_table auf. Ein Angreifer rechnet sie aber einfach neu; hier liefert die Strukturpruefung den Namen so,
        # wie sie ihn aus einem solchen Abbild lesen wuerde.
        bild = self._pfs({"eboot.bin": b"\x7fELF" + bytes(60), "aaaaaaaaaa.bin": b"boese"})
        echt = pfs.inspect_pfs_image

        def mit_fremdem_namen(**kw):  # noqa: ANN003, ANN202
            ergebnis = echt(**kw)
            ergebnis.file_inodes["..\\..\\ausbruch.bin"] = ergebnis.file_inodes.pop("aaaaaaaaaa.bin")
            return ergebnis

        with mock.patch.object(pfs, "inspect_pfs_image", mit_fremdem_namen), _wie_windows():
            ergebnis = pfs.extract_pfs_image(bild, Path(self.aus))
        self.assertTrue(ergebnis.errors)
        self.assertIn("unsafe path", " ".join(ergebnis.errors))
        self.nichts_ausserhalb()
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "a", "ausbruch.bin")))
        self.assertFalse(os.path.exists(self.aus), "vor dem Schreiben pruefen, nicht mittendrin")

    def test_doppelpunkt_im_namen(self) -> None:
        # ``:`` baut MkPFS; unter Windows ist ``C:x`` ein Pfad auf dem Laufwerk C: (anderes Laufwerk = ausserhalb)
        bild = self._pfs({"eboot.bin": b"\x7fELF" + bytes(60), "C:ausbruch.bin": b"boese"})
        with _wie_windows():
            ergebnis = pfs.extract_pfs_image(bild, Path(self.aus))
        self.assertIn("unsafe path", " ".join(ergebnis.errors))

    def test_gewoehnliches_pfs_entpackt(self) -> None:
        bild = self._pfs({"eboot.bin": b"\x7fELF" + bytes(60), "sce_sys/param.json": b"{}"})
        ergebnis = pfs.extract_pfs_image(bild, Path(self.aus))
        self.assertEqual(ergebnis.errors, [])
        self.assertEqual(_dateien_unter(self.aus), sorted(["eboot.bin", os.path.join("sce_sys", "param.json")]))


class AbweichungNotiertTests(unittest.TestCase):
    def test_steht_in_upstream(self) -> None:
        notiz = (PROJEKT / "MkPFS-1.1.0" / "UPSTREAM.md").read_text(encoding="utf-8")
        self.assertIn("test_mkpfs_pfadausbruch.py", notiz)
        self.assertIn("unsafe_entry_name", notiz)


if __name__ == "__main__":
    unittest.main()
