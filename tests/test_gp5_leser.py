# -*- coding: utf-8 -*-
"""Gesamtpruefung gp5, Robustheit der Leser (08.12.2026).

* F1-1 ``Ufs2Leser.lesen_bereich`` zaehlte die Blockzeiger ab Block 0 bis zur Stelle ab: ein praepariertes ``.ffpkg`` mit grosser
  ``di_size`` hielt ``programm_sdk.eboot_sdk`` an Stelle 2**44 51 s fest (PKG-Fenster, Bibliothek).
* F1-2 Wiederholte Blockzeiger: ein 10,9-MB-Abbild meldete eine ``eboot.bin`` von 64 GiB; ``schatten_fuellen`` kopierte bis die Platte
  voll war und fragte den Abbruch nur zwischen Dateien.
* F1-3 MkPFS-exFAT-Entpacken: Namen, die Windows gleichsetzt (``a``/``a.``/``a ``/``A``), ueberschrieben sich still.
* F1-4 ``programm_sdk._gespeicherte_stelle`` quadratisch (``e_phentsize`` 0, viele Segmente): 6,8 s je praepariertem Modul.
"""
from __future__ import annotations

import dis
import io
import os
import shutil
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "MkPFS-1.1.0"))
sys.path.insert(0, str(ROOT / "tests"))

import pruefumgebung                                            # noqa: E402
pruefumgebung.umlenken("gp5_leser")

from mkpfs import exfat_writer                                   # noqa: E402

import PS5ImageConverter_Pro_FINAL_revised as APP               # noqa: E402
from ps5_validator.utils import abbild_strom                     # noqa: E402
from ps5_validator.utils import programm_sdk                     # noqa: E402
from ps5_validator.utils import ps5_backport as bp               # noqa: E402
from ps5_validator.utils import spielbaum as sb                  # noqa: E402
from ps5_validator.utils import ufs2_dateisystem                 # noqa: E402
from ps5_validator.utils import ufs2_schreiber as w              # noqa: E402
from ps5_validator.utils.ampr_zstdpack import ZstdPackFehler     # noqa: E402
from test_ufs2_dateisystem import BSIZE, NINDIR, Abbildbauer     # noqa: E402

#: Stelle fuer die Haenger-Faelle: Die alte Zaehlung brauchte dafuer einige Sekunden (2**44: 51 s), die neue Millisekunden.
STELLE = 1 << 41


class _Temp(unittest.TestCase):
    def setUp(self) -> None:
        self.basis = tempfile.mkdtemp(prefix="gp5_leser_")
        self.addCleanup(shutil.rmtree, self.basis, True)


def _inode_offset(leser: "ufs2_dateisystem.Ufs2Leser", ino: int) -> int:
    gruppe, index = divmod(ino, leser.ipg)
    return gruppe * leser.fpg * leser.fsize + leser.iblkno * leser.fsize + index * ufs2_dateisystem.INODE_GROESSE


def _eboot_ino(leser: "ufs2_dateisystem.Ufs2Leser") -> int:
    return [i for n, i, _t in leser.verzeichnis(leser.inode(2)) if n == "eboot.bin"][0]


def haenger_abbild(ziel: str, stelle: int = STELLE) -> None:
    """``.ffpkg`` mit einer ``eboot.bin``, deren ``PT_SCE_PROCPARAM`` auf ``stelle`` zeigt und deren Inode ``stelle + 64 KiB`` nennt
    (dahinter nur Loecher) - wie ``F1/ufs2_sdk_haenger.py`` des Pruefers."""
    elf = bytearray(0x200)
    elf[:4] = b"\x7fELF"
    elf[4], elf[5] = 2, 1
    struct.pack_into("<Q", elf, 0x20, 0x40)
    struct.pack_into("<H", elf, 0x36, 0x38)
    struct.pack_into("<H", elf, 0x38, 1)
    struct.pack_into("<IIQQQQQQ", elf, 0x40, bp.PT_SCE_PROCPARAM, 4, stelle, stelle, stelle, 0x40, 0x40, 8)
    inhalt = bytes(elf)
    w.planen([("eboot.bin", len(inhalt), lambda: iter([inhalt]))], (), zeit=0, fs_id=(1, 2)).schreiben(ziel)
    with open(ziel, "r+b") as fh:
        leser = ufs2_dateisystem.Ufs2Leser(fh)
        off = _inode_offset(leser, _eboot_ino(leser))
        fh.seek(off + 16)
        fh.write(struct.pack("<Q", stelle + 0x10000))


def bomben_abbild(ziel: str) -> int:
    """``.ffpkg`` mit einer ``eboot.bin`` von 64 GiB, deren Blockzeiger alle auf DENSELBEN belegten Block zeigen (``F1/ufs2_bombe.py``).
    Rueckgabe: die Inode-Nummer."""
    inhalt = b"A" * 70000
    w.planen([("eboot.bin", len(inhalt), lambda: iter([inhalt]))], (), zeit=0, fs_id=(1, 2)).schreiben(ziel)
    with open(ziel, "r+b") as fh:
        leser = ufs2_dateisystem.Ufs2Leser(fh)
        ino = _eboot_ino(leser)
        blk = leser.inode(ino).direkt[0]
        off = _inode_offset(leser, ino)
        fh.seek(0, 2)
        ind_off = (fh.tell() + leser.bsize - 1) // leser.bsize * leser.bsize
        fh.seek(ind_off)
        fh.write(struct.pack("<%dq" % leser.nindir, *([blk] * leser.nindir)))
        ind_blk = ind_off // leser.fsize
        fh.seek(off + 16)
        fh.write(struct.pack("<Q", 64 << 30))
        fh.seek(off + 112)
        fh.write(struct.pack("<12q", *([blk] * 12)))
        ind2_off = ind_off + leser.bsize
        fh.seek(ind2_off)
        fh.write(struct.pack("<%dq" % leser.nindir, *([ind_blk] * leser.nindir)))
        fh.seek(off + 208)
        fh.write(struct.pack("<3q", ind_blk, ind2_off // leser.fsize, 0))
    return ino


# ---------------------------------------------------------------------------------------------------------------------------- F1-1
class LeseBereichTests(_Temp):
    """F1-1: ``lesen_bereich`` rechnet den Zeiger eines Blocks direkt aus und lehnt eine unplausible Groesse ab."""

    def test_tiefe_stelle_bei_unplausibler_groesse_ist_sofort_ein_fehler(self) -> None:
        pfad = os.path.join(self.basis, "haenger.ffpkg")
        haenger_abbild(pfad)
        with open(pfad, "rb") as fh:
            leser = ufs2_dateisystem.Ufs2Leser(fh)
            inode = leser.inode(_eboot_ino(leser))
            start = time.monotonic()
            with self.assertRaisesRegex(ufs2_dateisystem.Ufs2Fehler, "unplausibel"):
                leser.lesen_bereich(inode, STELLE, 8)
            self.assertLess(time.monotonic() - start, 1.0)

    def test_tiefe_stelle_wird_direkt_berechnet(self) -> None:
        """Ohne den Groessendeckel (das Abbild wird als gross ausgegeben): die Stelle liegt im Loch, Ergebnis Nullen - ohne Abzaehlen."""
        pfad = os.path.join(self.basis, "haenger.ffpkg")
        haenger_abbild(pfad)
        with open(pfad, "rb") as fh:
            leser = ufs2_dateisystem.Ufs2Leser(fh)
            leser._ende = 1 << 50
            inode = leser.inode(_eboot_ino(leser))
            start = time.monotonic()
            self.assertEqual(bytes(8), leser.lesen_bereich(inode, STELLE, 8))
            self.assertLess(time.monotonic() - start, 1.0, "die Blockzeiger bis zur Stelle wurden abgezaehlt")

    def test_eboot_sdk_bleibt_nicht_haengen(self) -> None:
        """Der gemessene Weg (PKG-Fenster ``ps5pkg-lesen``, Bibliothek ``_fw_nachlesen_starten``): ``programm_sdk.eboot_sdk``."""
        pfad = os.path.join(self.basis, "haenger.ffpkg")
        haenger_abbild(pfad)
        start = time.monotonic()
        self.assertEqual("", programm_sdk.eboot_sdk(pfad))
        self.assertLess(time.monotonic() - start, 1.0)

    def test_lesen_bereich_liefert_dasselbe_wie_lesen(self) -> None:
        """Gegenfall: direkte, einfach und doppelt indirekte Bloecke mit Loechern - jeder Bereich gleich dem Ausschnitt aus ``lesen``."""
        b = Abbildbauer(bloecke=128)
        direkt = [b.block(bytes([i + 1]) * BSIZE) for i in range(12)]
        einfach_daten = [b.block(bytes([100 + i]) * BSIZE) for i in range(3)]
        einfach = b.block(struct.pack("<%dq" % NINDIR, *einfach_daten, 0, b.block(b"E" * BSIZE), *([0] * (NINDIR - 5))))
        unter = b.block(struct.pack("<%dq" % NINDIR, 0, b.block(b"D" * BSIZE), *([0] * (NINDIR - 2))))
        doppelt = b.block(struct.pack("<%dq" % NINDIR, unter, *([0] * (NINDIR - 1))))
        groesse = (12 + NINDIR + 2) * BSIZE - 123
        b.inode(3, ufs2_dateisystem.S_IFREG | 0o644, groesse, direkt=direkt, indirekt=[einfach, doppelt])
        e = Abbildbauer.eintrag
        b.verzeichnis(2, [e(2, 4, "."), e(2, 4, ".."), e(3, 8, "x.bin")])
        leser = ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes()))
        leser._ende = 4 * groesse                               # Loecher ueber die Abbildgroesse: hier geht es nur um die Zeiger
        inode = leser.inode(3)
        ganz = b"".join(leser.lesen(inode))
        self.assertEqual(groesse, len(ganz))
        stellen = [0, 1, BSIZE - 1, BSIZE, 11 * BSIZE + 5, 12 * BSIZE - 3, 12 * BSIZE, 15 * BSIZE - 2, 16 * BSIZE + 7,
                   (12 + NINDIR) * BSIZE - 1, (12 + NINDIR) * BSIZE, (12 + NINDIR + 1) * BSIZE + 9, groesse - 5, groesse, groesse + 10]
        for ab in stellen:
            for laenge in (1, 8, BSIZE, 3 * BSIZE + 17):
                with self.subTest(ab=ab, laenge=laenge):
                    self.assertEqual(ganz[ab:ab + laenge], leser.lesen_bereich(inode, ab, laenge))

    def test_bereich_hinter_den_zeigern_ist_ein_fehler(self) -> None:
        b = Abbildbauer(bloecke=128)
        e = Abbildbauer.eintrag
        groesse = (12 + NINDIR + NINDIR ** 2 + NINDIR ** 3 + 1) * BSIZE
        b.inode(3, ufs2_dateisystem.S_IFREG | 0o644, groesse)
        b.verzeichnis(2, [e(2, 4, "."), e(2, 4, ".."), e(3, 8, "x.bin")])
        leser = ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes()))
        leser._ende = 4 * groesse
        with self.assertRaisesRegex(ufs2_dateisystem.Ufs2Fehler, "laenger als ihre Zeiger"):
            leser.lesen_bereich(leser.inode(3), groesse - BSIZE, 8)


# ---------------------------------------------------------------------------------------------------------------------------- F1-2
class WiederholteZeigerTests(_Temp):
    """F1-2: Ein Inode, dessen Groesse das Abbild weit uebersteigt, ist ein Fehler - schon im Baum, nicht erst beim Kopieren."""

    def test_baum_meldet_die_bombe(self) -> None:
        pfad = os.path.join(self.basis, "bombe.ffpkg")
        bomben_abbild(pfad)
        with open(pfad, "rb") as fh:
            leser = ufs2_dateisystem.Ufs2Leser(fh)
            with self.assertRaisesRegex(ufs2_dateisystem.Ufs2Fehler, "unplausibel"):
                leser.baum()

    def test_lesen_liefert_keine_gigabytes(self) -> None:
        pfad = os.path.join(self.basis, "bombe.ffpkg")
        ino = bomben_abbild(pfad)
        geliefert = 0
        with open(pfad, "rb") as fh:
            leser = ufs2_dateisystem.Ufs2Leser(fh)
            with self.assertRaisesRegex(ufs2_dateisystem.Ufs2Fehler, "unplausibel"):
                for stueck in leser.lesen(leser.inode(ino)):
                    geliefert += len(stueck)
                    if geliefert > 64 << 20:
                        break
        self.assertEqual(0, geliefert)

    def test_lesebaum_der_umwandlung_meldet_baumfehler(self) -> None:
        """Der Weg ``_mode_exfat_umpacken_strom(ufs2=True)`` -> ``spielbaum.Ufs2Baum``: klare Meldung statt "Errno 28"."""
        pfad = os.path.join(self.basis, "bombe.ffpkg")
        bomben_abbild(pfad)
        baum = sb.Ufs2Baum(pfad)
        self.addCleanup(baum.schliessen)
        with self.assertRaisesRegex(sb.BaumFehler, "unplausibel"):
            baum.dateien()

    def test_hartlinks_bleiben_gueltig(self) -> None:
        """Gegenfall: zwei Namen fuer denselben Inode zaehlen getrennt; zusammen duerfen sie groesser sein als das Abbild."""
        b = Abbildbauer(bloecke=128)
        e = Abbildbauer.eintrag
        bloecke = [b.block(bytes([i + 1]) * BSIZE) for i in range(12)]
        groesse = 12 * BSIZE
        b.inode(3, ufs2_dateisystem.S_IFREG | 0o644, groesse, direkt=bloecke)
        b.verzeichnis(2, [e(2, 4, "."), e(2, 4, ".."), *[e(3, 8, "link%d" % i) for i in range(20)]])
        leser = ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes()))
        baum = leser.baum()
        self.assertEqual(20, len(baum.dateien))
        self.assertGreater(sum(d.groesse for d in baum.dateien), leser._ende)
        self.assertEqual(groesse, len(b"".join(leser.lesen(leser.inode(3)))))

    @staticmethod
    def _viele_inodes(anzahl: int, anteil: float) -> "tuple[Abbildbauer, int]":
        """``anzahl`` VERSCHIEDENE Inodes, jeder ``anteil`` x Abbildgroesse (je Datei unter der Grenze) - wie ``R2U/ufs2_viele_inodes.py``."""
        b = Abbildbauer(bloecke=128)
        e = Abbildbauer.eintrag
        groesse = int(len(b.bytes()) * anteil)
        for k in range(anzahl):
            b.inode(3 + k, ufs2_dateisystem.S_IFREG | 0o644, groesse)
        b.verzeichnis(2, [e(2, 4, "."), e(2, 4, ".."), *[e(3 + k, 8, "d%02d.bin" % k) for k in range(anzahl)]])
        return b, groesse

    def test_viele_verschiedene_inodes_zusammen_unplausibel(self) -> None:
        """R2U-1: drei Inodes zu je der Abbildgroesse (jeder fuer sich gueltig) sind zusammen dreimal das Abbild - Fehler im Baum."""
        b, _g = self._viele_inodes(3, 1.0)
        leser = ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes()))
        with self.assertRaisesRegex(ufs2_dateisystem.Ufs2Fehler, "unplausibel"):
            leser.baum()
        pfad = os.path.join(self.basis, "viele.ffpkg")
        with open(pfad, "wb") as fh:
            fh.write(b.bytes())
        baum = sb.Ufs2Baum(pfad)
        self.addCleanup(baum.schliessen)
        with self.assertRaisesRegex(sb.BaumFehler, "unplausibel"):
            baum.dateien()

    def test_verschiedene_inodes_unter_der_summengrenze_bleiben_gueltig(self) -> None:
        """Gegenfall zu R2U-1: zwei Inodes zu je 0,9 x Abbild (zusammen 1,8 x) werden angenommen."""
        b, groesse = self._viele_inodes(2, 0.9)
        baum = ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes())).baum()
        self.assertEqual([groesse, groesse], [d.groesse for d in baum.dateien])

    def test_meldung_nennt_den_pfad(self) -> None:
        """R2U-2: die Meldung nennt die Datei (Pfad im Abbild), nicht nur die Inode-Nummer."""
        pfad = os.path.join(self.basis, "bombe.ffpkg")
        ino = bomben_abbild(pfad)
        with open(pfad, "rb") as fh:
            with self.assertRaises(ufs2_dateisystem.Ufs2Fehler) as ctx:
                ufs2_dateisystem.Ufs2Leser(fh).baum()
        self.assertIn("eboot.bin (Inode %d)" % ino, str(ctx.exception))
        b, _g = self._viele_inodes(3, 1.0)
        with self.assertRaises(ufs2_dateisystem.Ufs2Fehler) as ctx:
            ufs2_dateisystem.Ufs2Leser(io.BytesIO(b.bytes())).baum()
        self.assertIn(".bin (Inode ", str(ctx.exception))


class SchattenAbbruchTests(_Temp):
    """F1-2 (Zusatz): ``schatten_fuellen`` fragt den Abbruch auch waehrend einer grossen Datei."""

    def test_abbruch_mitten_in_der_datei(self) -> None:
        gelesen: list[int] = []

        def stuecke(_stueck: int):
            for _i in range(1000):
                gelesen.append(1)
                yield b"x" * 1024

        baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 1000 * 1024, stuecke)])
        ziel = os.path.join(self.basis, "schatten")
        with self.assertRaisesRegex(ZstdPackFehler, "abgebrochen"):
            abbild_strom.schatten_fuellen(baum, ziel, abbruch=lambda: len(gelesen) >= 3)
        self.assertLess(len(gelesen), 10, "die Datei wurde nach dem Abbruch weiter gelesen")

    def test_ohne_abbruch_wird_die_datei_ganz_abgelegt(self) -> None:
        baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 3000, lambda _s: iter([b"a" * 1000, b"b" * 2000]))])
        ziel = os.path.join(self.basis, "schatten")
        abgelegt, menge = abbild_strom.schatten_fuellen(baum, ziel)
        self.assertEqual((["eboot.bin"], 3000), (abgelegt, menge))
        with open(os.path.join(ziel, "eboot.bin"), "rb") as fh:
            self.assertEqual(b"a" * 1000 + b"b" * 2000, fh.read())

    def test_schreibfehler_bleibt_oserror(self) -> None:
        """R2U-3: ein Schreibfehler im Ueberlagerungsordner ist ein ``OSError`` (Rahmen ``log.exfat_strom_lesefehler``), keine
        ``ZstdPackFehler`` mit "nicht schreibbar" (die als "[AMPR-ZSTD] Failed: ..." auf Deutsch ins Protokoll kam)."""
        ziel = os.path.join(self.basis, "schatten")
        os.makedirs(os.path.join(ziel, "eboot.bin"))                  # an der Stelle der Datei liegt ein Ordner
        baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 3, lambda _s: iter([b"abc"]))])
        with self.assertRaises(OSError) as ctx:
            abbild_strom.schatten_fuellen(baum, ziel)
        self.assertNotIsInstance(ctx.exception, ZstdPackFehler)
        self.assertNotIn("nicht schreibbar", str(ctx.exception))
        from ps5_validator.utils import i18n
        zeile = i18n.translate("en", "log.exfat_strom_lesefehler", error=ctx.exception)
        self.assertTrue(zeile.startswith("[ERROR] The run failed"), zeile)

    def test_schreibfehler_ohne_dateiname_nennt_das_ziel(self) -> None:
        """R2U-3: ein ``OSError`` ohne Dateinamen (``write`` bei voller Platte) bekommt den Zielpfad dazu."""
        ziel = os.path.join(self.basis, "schatten")

        def stuecke(_s: int):
            yield b"abc"

        class _Voll:                                    # ``write`` scheitert wie bei voller Platte, ohne Dateinamen
            def __init__(self, pfad, modus="r", *a, **k):
                self._fh = open(pfad, modus, *a, **k)

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self._fh.close()

            def write(self, _daten):
                raise OSError(28, "No space left on device")

        baum = SimpleNamespace(dateien=lambda: [sb.BaumDatei("eboot.bin", 3, stuecke)])
        with mock.patch.object(abbild_strom, "open", _Voll, create=True), self.assertRaises(OSError) as ctx:
            abbild_strom.schatten_fuellen(baum, ziel)
        self.assertNotIsInstance(ctx.exception, ZstdPackFehler)
        self.assertEqual(os.path.join(ziel, "eboot.bin"), os.path.normpath(ctx.exception.filename))
        self.assertIn("eboot.bin", str(ctx.exception))


# ---------------------------------------------------------------------------------------------------------------------------- F1-3
def exfat_mit_doppelnamen(basis: str, neu: str) -> str:
    """exFAT-Abbild mit ``aaaaa`` und einem zweiten Namen ``neu`` (gleiche Laenge, nachtraeglich eingesetzt, Pruefsummen neu) - wie
    ``F1/exfat_doppel.py`` des Pruefers. Rueckgabe: der Pfad des Abbilds."""
    q = Path(basis) / ("quelle_%d" % len(os.listdir(basis)))
    q.mkdir(parents=True)
    platzhalter = "bbbbbbbbbb"[:len(neu)]
    (q / "aaaaa").write_bytes(b"EINS")
    (q / platzhalter).write_bytes(b"ZWEI")
    bild = Path(basis) / (q.name + ".exfat")
    exfat_writer.write_exfat_image(q, bild)
    if neu == platzhalter:
        return str(bild)
    roh = bytearray(bild.read_bytes())
    alt = platzhalter.encode("utf-16-le")
    i = roh.find(alt)
    assert i > 0 and roh.find(alt, i + 1) < 0
    roh[i:i + len(alt)] = neu.encode("utf-16-le")
    satz = (i - 2) // 32 * 32 - 64
    assert roh[satz] == 0x85, hex(roh[satz])
    n = roh[satz + 1]
    struct.pack_into("<H", roh, satz + 0x20 + 4, exfat_writer._name_hash(neu))
    struct.pack_into("<H", roh, satz + 2, exfat_writer._entry_set_checksum(bytes(roh[satz:satz + 32 * (n + 1)])))
    bild.write_bytes(bytes(roh))
    return str(bild)


class _Fenster:
    """Was ``_extract_exfat_to_folder_mkpfs`` vom Fenster braucht - ohne Tk."""

    is_running = True
    task_current_step = 0
    task_progress = 0.0
    task_displayed = 0.0
    progress_engine = None
    _pfad_liegt_in = staticmethod(APP.PS5ConverterGUI._pfad_liegt_in)

    def __init__(self) -> None:
        self.protokoll: list[str] = []
        self.root = SimpleNamespace(after=lambda *a, **k: None)
        self.status_label = SimpleNamespace(config=lambda **k: None)
        namen = getattr(APP.PS5ConverterGUI, "_exfat_namenskollisionen", None)
        if namen is not None:
            self._exfat_namenskollisionen = namen
        vorab = getattr(APP.PS5ConverterGUI, "_exfat_namen_vorab_ablehnen", None)     # seit R2H-1 (08.12.2026)
        if vorab is not None:
            self._exfat_namen_vorab_ablehnen = vorab.__get__(self)

    def _extract_embedded_mkpfs(self) -> str:
        return str(ROOT / "MkPFS-1.1.0")

    def _t(self, schluessel: str, **_werte) -> str:
        return schluessel

    def _append_to_log(self, text: str) -> None:
        self.protokoll.append(str(text))

    def _hauptfaden_planen(self, _rueckruf) -> None:
        pass


class ExfatNamenskollisionTests(_Temp):
    """F1-3: Namen, die Windows gleichsetzt, brechen das exFAT-Entpacken vor dem ersten Schreiben ab."""

    def _entpacken(self, bild: str, ziel: str) -> "tuple[bool, _Fenster]":
        fenster = _Fenster()
        with mock.patch.object(ufs2_dateisystem, "unter_windows", return_value=True):
            ok = APP.PS5ConverterGUI._extract_exfat_to_folder_mkpfs(
                fenster, bild, ziel, status_prefix="Test", log_prefix="Test", progress_start=0.0, progress_end=100.0)
        return ok, fenster

    def test_doppelnamen_brechen_ab(self) -> None:
        for nummer, neu in enumerate(("aaaaa.", "AAAAA", "aaaaa ")):
            with self.subTest(name=neu):
                bild = exfat_mit_doppelnamen(self.basis, neu)
                ziel = os.path.join(self.basis, "ziel_%d" % nummer)
                ok, fenster = self._entpacken(bild, ziel)
                self.assertFalse(ok, "die zweite Datei hat die erste still ueberschrieben")
                self.assertIn("ufs2_extract.names_collide", fenster.protokoll)
                self.assertTrue(getattr(fenster, "_exfat_namen_abgelehnt", False))
                self.assertFalse(os.path.exists(ziel), "vor der Pruefung wurde schon etwas angelegt")

    def test_eindeutige_namen_werden_entpackt(self) -> None:
        bild = exfat_mit_doppelnamen(self.basis, "bbbbb")
        ziel = os.path.join(self.basis, "ziel")
        ok, fenster = self._entpacken(bild, ziel)
        self.assertTrue(ok, fenster.protokoll)
        self.assertFalse(fenster._exfat_namen_abgelehnt)
        self.assertEqual({"aaaaa": b"EINS", "bbbbb": b"ZWEI"}, {p.name: p.read_bytes() for p in Path(ziel).iterdir()})

    def test_schluessel_nach_der_ntfs_tabelle(self) -> None:
        kn = ufs2_dateisystem.namenskollisionen_pfade
        self.assertEqual(["a / a. / A / a "], kn(["a", "a.", "A", "a "], windows=True))
        self.assertEqual(["d/x / D./x"], kn(["d", "d/x", "e", "D./x"], windows=True))
        self.assertEqual([], kn(["a", "a.", "A"], windows=False), "ausserhalb von Windows wie namenskollisionen: keine")
        self.assertEqual([], kn(["a.b", "ab", "a b"], windows=True), "nur am Ende faellt ein Punkt oder Leerzeichen weg")

    @unittest.skipUnless(os.name == "nt", "die NTFS-Tabelle gibt es nur unter Windows")
    def test_kelvin_und_k_sind_unter_windows_verschieden(self) -> None:
        """Die Falle aus Pruefrunde 03.12.2026 (B8): ``casefold``/``lower`` setzen das Kelvin-Zeichen mit ``k`` gleich, NTFS nicht."""
        self.assertEqual([], ufs2_dateisystem.namenskollisionen_pfade(["k", "K", "straße", "strasse"], windows=True))
        self.assertEqual(1, len(ufs2_dateisystem.namenskollisionen_pfade(["k", "K"], windows=True)))

    def test_kein_osfmount_ausweichweg_nach_der_ablehnung(self) -> None:
        """Ein Ausweichweg ueber OSFMount + robocopy ueberschriebe genauso: Alle drei Aufrufer mit Ausweichweg fragen die Ablehnung.

        Gemessen am Bytecode der geladenen Klasse (nicht an der Datei): die Abfrage steht kurz vor dem Text des Ausweichwegs."""
        gefunden = 0
        for name, methode in vars(APP.PS5ConverterGUI).items():
            code = getattr(methode, "__code__", None)
            if code is None:
                continue
            befehle = [b.argval for b in dis.get_instructions(code)]
            for ausweich in ("log.auto.0162", "log.auto.0223", "log.auto.0255"):
                if ausweich not in befehle:
                    continue
                gefunden += 1
                i = befehle.index(ausweich)
                with self.subTest(methode=name, ausweich=ausweich):
                    self.assertIn("_exfat_namen_abgelehnt", befehle[max(0, i - 40):i])
        self.assertGreaterEqual(gefunden, 3)


# ---------------------------------------------------------------------------------------------------------------------------- F1-4
def fself_kopf(segmente: int, phentsize: int, phnum: int, *, alle_koepfe: bool = True) -> bytes:
    """fSELF-Kopf (64 KiB) wie ``F1/sdk_quadratisch.py``/``W3/sdk_module.py``: ``segmente`` Eintraege, von denen keiner passt."""
    kopf = bytearray(0x10000)
    kopf[:4] = b"\x54\x14\xF5\xEE"
    struct.pack_into("<H", kopf, 0x18, segmente)
    for k in range(segmente):
        struct.pack_into("<QQQQ", kopf, 0x20 + k * 0x20, 0xFFFF << 20, 0, 0, 0)
    elf = 0x20 + segmente * 0x20
    kopf[elf:elf + 4] = b"\x7fELF"
    struct.pack_into("<Q", kopf, elf + 0x20, 0x40)
    struct.pack_into("<H", kopf, elf + 0x36, phentsize)
    struct.pack_into("<H", kopf, elf + 0x38, phnum)
    for i in range(phnum if (phentsize and alle_koepfe) else 1):
        struct.pack_into("<IIQQQQQ", kopf, elf + 0x40 + i * phentsize, bp.PT_SCE_PROCPARAM, 4, 0x1000, 0x1000, 0x1000, 0x100, 0x100)
    return bytes(kopf)


class SdkSucheTests(_Temp):
    """F1-4: keine quadratische Suche in der Segmenttabelle; ``e_phentsize`` ungleich 0x38 = nicht zu lesen."""

    def _lesen(self, daten: bytes) -> "int | None":
        return programm_sdk.sdk_wort_lesen(lambda ab, n: daten[ab:ab + n])

    def test_phentsize_null_ist_schnell_nicht_zu_lesen(self) -> None:
        daten = fself_kopf(2000, 0, 4096)
        start = time.monotonic()
        self.assertIsNone(self._lesen(daten))
        self.assertLess(time.monotonic() - start, 0.5)

    def test_gueltige_phentsize_viele_koepfe_und_segmente_ist_schnell(self) -> None:
        """Groesstes Segmente x Koepfe, das in 64 KiB passt (``W3/sdk_module.py`` b) - alle Koepfe tragen den Modulkopf."""
        best = (0, 0)
        for seg in range(64, 2000, 16):
            phnum = (0x10000 - (0x20 + seg * 0x20) - 0x40) // 0x38
            if phnum > 0 and seg * phnum > best[0] * best[1]:
                best = (seg, phnum)
        daten = fself_kopf(best[0], 0x38, best[1])
        aufrufe = [0]
        echt = programm_sdk._zahl

        def zaehlen(*args):
            aufrufe[0] += 1
            return echt(*args)

        start = time.monotonic()
        with mock.patch.object(programm_sdk, "_zahl", zaehlen):
            self.assertIsNone(self._lesen(daten))
        self.assertLess(time.monotonic() - start, 1.0)
        # Gezaehlt statt nur gestoppt: linear in Segmenten + Koepfen, nicht ihr Produkt (das waeren hier ueber eine Million Lesungen).
        self.assertLess(aufrufe[0], 10 * (best[0] + best[1]), "Segmenttabelle je Programmkopf neu durchsucht (%d x %d)" % best)

    def test_module_im_ordner_sind_schnell(self) -> None:
        module = os.path.join(self.basis, "spiel", "sce_module")
        os.makedirs(module)
        with open(os.path.join(module, "m.prx"), "wb") as fh:
            fh.write(fself_kopf(2000, 0, 4096))
        start = time.monotonic()
        self.assertEqual("", programm_sdk.module_sdk_im_ordner(os.path.dirname(module)))
        self.assertLess(time.monotonic() - start, 0.5)

    def test_erster_lesbarer_eintrag_gewinnt(self) -> None:
        """Gegenfall (gleiches Ergebnis wie vorher): verschluesselte und komprimierte Eintraege zaehlen nicht, von zwei passenden der erste."""
        sdk = 0x10500040
        kopf = bytearray(0x10000)
        kopf[:4] = b"\x54\x14\xF5\xEE"
        eintraege = [
            (0 << 20 | 2, 0x8000, 0x100),             # verschluesselt
            (0 << 20 | 8, 0x9000, 0x100),             # komprimiert
            (0 << 20, 0x7000, 0x200),                 # andere Groesse
            (1 << 20, 0x6000, 0x100),                 # anderes Segment
            (0 << 20, 0x4000, 0x100),                 # der erste passende
            (0 << 20, 0x5000, 0x100),                 # spaeter, passt auch
        ]
        struct.pack_into("<H", kopf, 0x18, len(eintraege))
        for k, (eig, off, gr) in enumerate(eintraege):
            struct.pack_into("<QQQQ", kopf, 0x20 + k * 0x20, eig, off, gr, gr)
        elf = 0x20 + len(eintraege) * 0x20
        kopf[elf:elf + 4] = b"\x7fELF"
        struct.pack_into("<Q", kopf, elf + 0x20, 0x40)
        struct.pack_into("<H", kopf, elf + 0x36, 0x38)
        struct.pack_into("<H", kopf, elf + 0x38, 1)
        struct.pack_into("<IIQQQQQ", kopf, elf + 0x40, bp.PT_SCE_PROCPARAM, 4, 0x1000, 0x1000, 0x1000, 0x100, 0x100)
        daten = bytearray(0x10000)
        daten[:len(kopf)] = kopf
        daten += bytes(0x10000)
        for stelle, wert in ((0x4000, sdk), (0x5000, 0x09000040), (0x8000, 0x08000040)):
            struct.pack_into("<I", daten, stelle, bp.SCE_PROCESS_PARAM_MAGIC)
            struct.pack_into("<I", daten, stelle + 0xC, wert)
        self.assertEqual(sdk, self._lesen(bytes(daten)))

    @staticmethod
    def _passender_kopf(phentsize: int) -> bytes:
        """Ein Segment (Nummer 0), das den Modulkopf traegt, und ein Programmkopf, der darauf zeigt - mit 0x38 lesbar.

        Runde 2 (R2T-1): ``fself_kopf`` hat kein passendes Segment, das Ergebnis war dort auch OHNE die 0x38-Regel ``None``.
        """
        k = bytearray(0x20000)
        k[:4] = b"\x54\x14\xF5\xEE"
        struct.pack_into("<H", k, 0x18, 1)
        struct.pack_into("<QQQQ", k, 0x20, 0, 0x4000, 0x100, 0x100)
        elf = 0x40
        k[elf:elf + 4] = b"\x7fELF"
        struct.pack_into("<Q", k, elf + 0x20, 0x40)
        struct.pack_into("<H", k, elf + 0x36, phentsize)
        struct.pack_into("<H", k, elf + 0x38, 1)
        struct.pack_into("<IIQQQQQ", k, elf + 0x40, bp.PT_SCE_PROCPARAM, 4, 0x1000, 0x1000, 0x1000, 0x100, 0x100)
        struct.pack_into("<I", k, 0x4000, bp.SCE_PROCESS_PARAM_MAGIC)
        struct.pack_into("<I", k, 0x400C, 0x10500040)
        return bytes(k)

    def test_phentsize_ungleich_0x38_ist_nicht_zu_lesen(self) -> None:
        self.assertEqual(0x10500040, self._lesen(self._passender_kopf(0x38)), "Gegenfall: mit 0x38 lesbar")
        for groesse in (0x37, 0x39, 0x40):
            with self.subTest(phentsize=groesse):
                self.assertIsNone(self._lesen(self._passender_kopf(groesse)))
        for groesse in (0, 4, 0x37, 0x39, 0x40):
            with self.subTest(phentsize=groesse, segment="unpassend"):
                self.assertIsNone(self._lesen(fself_kopf(4, groesse, 2)))


if __name__ == "__main__":
    unittest.main()
