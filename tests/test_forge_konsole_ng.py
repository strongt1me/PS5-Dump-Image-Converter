"""Die Konsolenfassung von Dump Forge in ``helloworld/`` bringt die neueste ampr-emu-ng mit (Nutzerwunsch 13.12.2026).

Forge setzt beim Umwandeln auf der PS5 die ampr-emu-ng ein, die in sein ELF einkompiliert ist (``runtime.rs``, als
zstd-Rahmen eingebettet); einen Schalter fuer eine andere gibt es nicht. Bis 0.7.0 lieferte das Programm deshalb ein selbst
gebautes ELF; seit 0.7.1 bringt die Freigabe des Autors die NG 0.5.4 mit und liegt unveraendert bei. Traegt eine spaetere
Freigabe wieder eine aeltere NG als der Versionsspeicher, wird dieser Waechter rot (Bauweg: Skill ``ps5-forge-ng-update``).
Dieser Waechter entpackt die eingebetteten Rahmen und prueft die Fassung - auch in der Selbstkopie (Stufe 1), die Forge
nach ``/data/dumpforge`` schreibt und die die Kachel startet.
"""
from __future__ import annotations

import glob
import hashlib
import os
import re
import unittest

import zstandard

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORDNER = os.path.join(PROJEKT, "helloworld")
#: Die NG, die im Forge-ELF stecken soll - dieselbe wie die neueste "ng" im Versionsspeicher des Programms.
SOLL = "0.5.4"
#: Die unveraenderte Freigabe v0.7.3 (``ps5-dump-forge-0.7.3-ps5.elf``, gleich ``SHA256SUMS`` und GitHub-Digest); sie traegt
#: wie die v0.7.1 (c9147264...) und die v0.7.2 (43a309b0...) die NG 0.5.4.
FREIGABE = {"ps5-dump-forge_v0.7.3.elf": "a68ceb3d5f9774c907e95bea5aff601c6c438669f9ebcdf4a7f7ddb1c1e914c8"}
ZSTD_MAGIE = b"\x28\xb5\x2f\xfd"
NG_MARKE = re.compile(rb"ampr-emu-ng (\d+\.\d+\.\d+)")


def _rahmen(daten: bytes):
    """Jeder zstd-Rahmen in ``daten``, der sich entpacken laesst: (Versatz, entpackter Inhalt).

    Gemessen am ELF der Freigabe 0.6.4 (13.12.2026): 9 Treffer der Magie, zwei echte Rahmen - die NG (706.976 Byte, ein SELF,
    beginnt also nicht mit ``\\x7fELF``) und die Selbstkopie (ein ELF, 15.617.216 Byte), die ihre NG wieder als Rahmen traegt.
    """
    pos = daten.find(ZSTD_MAGIE)
    while pos != -1:
        try:
            # Ein Rahmen pro Aufruf: decompressobj endet am Rahmenende (der Rest steht in unused_data).
            yield pos, zstandard.ZstdDecompressor().decompressobj().decompress(daten[pos:pos + 64 * 1024 * 1024])
        except zstandard.ZstdError:
            pass
        pos = daten.find(ZSTD_MAGIE, pos + 1)


def ng_rahmen(daten: bytes) -> "list[tuple[str, bytes]]":
    """Alle eingebetteten ampr-emu-ng: (Fassung, entpackte Datei) je Rahmen bis 2 MiB mit ``ampr-emu-ng x.y.z``."""
    funde = []
    for _pos, inhalt in _rahmen(daten):
        if len(inhalt) < 2 * 1024 * 1024:
            treffer = NG_MARKE.search(inhalt)
            if treffer:
                funde.append((treffer.group(1).decode(), inhalt))
    return funde


def ng_fassungen(daten: bytes) -> "list[str]":
    """Die Fassungen aller eingebetteten ampr-emu-ng."""
    return [fassung for fassung, _inhalt in ng_rahmen(daten)]


def selbstkopie(daten: bytes) -> bytes:
    """Die eingebettete Stufe 1 (ein ELF ueber 4 MiB), entpackt; ``b""`` ohne eine."""
    for _pos, inhalt in _rahmen(daten):
        if inhalt.startswith(b"\x7fELF") and len(inhalt) > 4 * 1024 * 1024:
            return inhalt
    return b""


class ForgeKonsolenNgTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        dateien = glob.glob(os.path.join(ORDNER, "ps5-dump-forge_v*.elf"))
        if len(dateien) != 1:
            raise AssertionError("genau eine Konsolenfassung von Dump Forge erwartet: %r" % dateien)
        cls.name = os.path.basename(dateien[0])
        with open(dateien[0], "rb") as f:
            cls.daten = f.read()

    def test_eingebettete_ng_ist_die_neueste(self) -> None:
        self.assertEqual([SOLL], ng_fassungen(self.daten))

    def test_selbstkopie_bringt_dieselbe_ng(self) -> None:
        stufe1 = selbstkopie(self.daten)
        self.assertTrue(stufe1, "keine eingebettete Selbstkopie gefunden")
        self.assertEqual([SOLL], ng_fassungen(stufe1))

    def test_ng_wie_im_versionsspeicher(self) -> None:
        # Byte fuer Byte dieselbe Datei, die das Programm am PC nach jedem Forge-Abbild einsetzt (_ampr_neueste_ng) - die
        # unveraenderte Freigabe v0.5.4 (SHA-256 61ad78cf..., gleich dem GitHub-Digest).
        with open(os.path.join(PROJEKT, "PlayGo & AMPR_EMU", "AMPR_EMU", SOLL + " ng", "libSceAmpr.sprx"), "rb") as f:
            speicher = f.read()
        funde = ng_rahmen(self.daten) + ng_rahmen(selbstkopie(self.daten))
        self.assertEqual(2, len(funde))
        for fassung, inhalt in funde:
            with self.subTest(fassung=fassung):
                self.assertEqual(speicher, inhalt)

    def test_unveraenderte_freigabe_oder_quelltext(self) -> None:
        # GPL-3.0: Zu einem selbst gebauten ELF gehoert der entsprechende Quelltext (Ordner ``ps5-dump-forge-<F>-ng<N>`` mit README
        # und Patch). Die unveraenderte Freigabe braucht ihn nicht - dann darf auch kein Ordner eines alten Eigenbaus liegen bleiben.
        ordner = glob.glob(os.path.join(ORDNER, "ps5-dump-forge-*-ng*"))
        if hashlib.sha256(self.daten).hexdigest() == FREIGABE.get(self.name):
            self.assertEqual([], ordner)
        else:
            self.assertEqual(1, len(ordner), "eigener Bau ohne Quelltext")
            self.assertTrue(os.path.isfile(os.path.join(ordner[0], "README.md")))
            self.assertTrue(glob.glob(os.path.join(ordner[0], "*.patch")))

    def test_waechter_misst(self) -> None:
        # Gegenprobe: ein Rahmen mit einer anderen NG wird erkannt (sonst bestuende der Waechter auch ohne Fund).
        ng = b"O\x15=\x1d" + b"\0" * 64 + b"ampr-emu-ng 0.5.1\0"
        self.assertEqual(["0.5.1"], ng_fassungen(b"xx" + zstandard.ZstdCompressor().compress(ng) + b"yy"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
