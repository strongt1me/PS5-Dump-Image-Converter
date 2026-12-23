# -*- coding: utf-8 -*-
"""``ffpfsc-pkg-tool extract-inner --members`` entpackt mit mehreren Faeden - Byte fuer Byte wie mit einem.

Forenmeldung 22.12.2026: Das Entpacken eines grossen Pakets auf der Seite "PKG / FPKG" dauerte "ewig". Der Weg je Datei las, entpackte und
schrieb nacheinander auf einem Kern (LEGO Batman, 118 GB: 80 bis 130 MB/s). Seither liest ``InnerImage.CopyExtent`` voraus, entpackt die Bloecke
eines Stuecks (32 MiB) auf mehreren Faeden und schreibt der Reihe nach. Hier laeuft das echte Werkzeug an Paketen, die Dump Forge baut.
"""
from __future__ import annotations

import hashlib
import os
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
import test_pkg_eboot as vorlage                            # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402

_WERKZEUG = wz.werkzeug_suchen([str(PROJEKT)])
_SPUR = re.compile(r"\[trace\] members: (\d+) range decodes .*; (\d+) on (\d+) threads")
_BLOCK = 256 * 1024


def _grosse_datei() -> bytes:
    """Rund 70 MB in drei Stuecken: stark und schwach verdichtet, Nullen, roh - und gleiche Bloecke an mehreren Stellen (Forge legt sie
    dann nicht der Reihe nach ab, die Bloecke eines Stuecks liegen verstreut im Paket)."""
    zufall = random.Random(22122026)
    roh = zufall.randbytes(8 * _BLOCK)
    text = b" ".join(b"wort%d" % zufall.randrange(5000) for _ in range(200_000))
    teile = []
    for i in range(270):
        art = i % 5
        if art == 0:
            teile.append(bytes(_BLOCK))
        elif art == 1:
            teile.append(roh[(i % 8) * _BLOCK:(i % 8 + 1) * _BLOCK])
        elif art == 2:
            ab = zufall.randrange(len(text) - _BLOCK)
            teile.append(text[ab:ab + _BLOCK])
        elif art == 3:
            teile.append(zufall.randbytes(_BLOCK))
        else:
            teile.append((b"%08d" % i) * (_BLOCK // 8))
    return b"".join(teile) + b"ende"


@unittest.skipUnless(vorlage._EXE and _WERKZEUG and wz.dotnet_ordner(), "braucht Dump Forge, das Entpackwerkzeug und .NET")
class MehrereFaedenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls._temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._temp.cleanup)
        cls.ordner = Path(cls._temp.name)
        spiel = cls.ordner / "spiel"
        inhalte = vorlage._spiel(spiel, vorlage.als_self(vorlage.baue_elf(0x10000038, davor=0x180000)))
        inhalte["daten/gross.bin"] = _grosse_datei()
        (spiel / "daten" / "gross.bin").write_bytes(inhalte["daten/gross.bin"])
        # Diese zwei aendert Forge beim Bau (siehe test_pkg_eboot); sie muessen nur in allen Laeufen gleich sein.
        cls.soll = {rel: hashlib.sha256(d).hexdigest() for rel, d in inhalte.items() if rel not in ("sce_sys/param.json", "eboot.bin")}
        cls.paket = cls.ordner / "klar.pkg"
        vorlage._paket_bauen(spiel, cls.paket)

    def _entpacken(self, faeden: "int | None") -> "tuple[dict[str, str], tuple[int, int, int]]":
        zeilen: "list[str]" = []
        with tempfile.TemporaryDirectory(dir=self.ordner) as ziel, mock.patch.dict(os.environ, {"PKG_TOOL_TRACE": "1"}):
            os.environ.pop("PKG_TOOL_THREADS", None)
            if faeden is not None:
                os.environ["PKG_TOOL_THREADS"] = str(faeden)
            wz.extrahieren(_WERKZEUG, str(self.paket), ziel, zeile=zeilen.append, arbeitsordner=str(self.ordner))
            summen = {p.relative_to(ziel).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(ziel).rglob("*") if p.is_file()}
        spur = next((m for m in map(_SPUR.search, zeilen) if m), None)
        self.assertIsNotNone(spur, "der Weg je Datei ist gelaufen, nicht der volle Entpack danach: %s" % zeilen[-5:])
        return summen, tuple(int(x) for x in spur.groups())

    def test_mehrere_faeden_schreiben_dieselben_dateien_wie_einer(self) -> None:
        einer, (_alle, parallel, faeden) = self._entpacken(1)
        self.assertEqual((0, 1), (parallel, faeden))
        for rel, summe in self.soll.items():
            self.assertEqual(summe, einer.get(rel), rel)
        for anzahl in (2, 8):
            with self.subTest(faeden=anzahl):
                viele, (_alle, parallel, faeden) = self._entpacken(anzahl)
                self.assertEqual(einer, viele)
                self.assertEqual(anzahl, faeden)
                self.assertGreaterEqual(parallel, 3, "die drei Stuecke der grossen Datei")

    def test_ohne_vorgabe_hoechstens_die_halben_kerne(self) -> None:
        _summen, (_alle, parallel, faeden) = self._entpacken(None)
        self.assertLessEqual(faeden, max(1, (os.cpu_count() or 1) // 2))
        self.assertLessEqual(faeden, 8)
        self.assertEqual(faeden > 1, parallel > 0)

    def test_ein_beschaedigtes_paket_scheitert_mit_einem_wie_mit_vielen_faeden(self) -> None:
        roh = self.paket.read_bytes()
        meldungen = []
        kaputt = self.ordner / "kurz.pkg"
        # In der Mitte 2 MB Kraken-Daten durch 0xFF ersetzt: Das Lesen gelingt, das Entpacken nicht.
        kaputt.write_bytes(roh[:len(roh) // 2] + b"\xff" * (2 << 20) + roh[len(roh) // 2 + (2 << 20):])
        for faeden in ("1", "8"):
            with self.subTest(faeden=faeden), tempfile.TemporaryDirectory(dir=self.ordner) as ziel, \
                    mock.patch.dict(os.environ, {"PKG_TOOL_THREADS": faeden}):
                with self.assertRaises(wz.Fehler) as r:
                    wz.extrahieren(_WERKZEUG, str(kaputt), ziel, arbeitsordner=str(self.ordner))
                meldungen.append(str(r.exception))
        self.assertEqual(meldungen[0].split(":")[0], meldungen[1].split(":")[0])


class WerkzeugstandTests(unittest.TestCase):

    def test_die_vier_fassungen_tragen_den_parallelen_weg(self) -> None:
        """Quelltext und fertige Dateien gehoeren zusammen: Eine vergessene Plattform entpackte weiter auf einem Kern."""
        self.assertIn("PKG_TOOL_THREADS", (PROJEKT / wz.ORDNER / "src" / "ffpfsc-pkg-tool" / "InnerImage.cs").read_text(encoding="utf-8"))
        marke = "PKG_TOOL_THREADS".encode("utf-16-le")
        for rid in ("win-x64", "linux-x64", "osx-arm64", "osx-x64"):
            with self.subTest(rid=rid):
                self.assertIn(marke, (PROJEKT / wz.ORDNER / rid / "ffpfsc-pkg-tool.dll").read_bytes())


if __name__ == "__main__":
    unittest.main()
