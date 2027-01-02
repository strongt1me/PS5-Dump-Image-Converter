# -*- coding: utf-8 -*-
"""Ein beschaedigtes PS5-Paket wird verstaendlich gemeldet, nicht mit der Ausnahme des Werkzeugs (02.01.2027)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import konsole_ftp, ps5_pkg_werkzeug as wz   # noqa: E402
from ps5_validator.utils.i18n import STRINGS   # noqa: E402

#: Wortgleich gemessen am 02.01.2027: ein fertig vorgefundenes Paket und ein mit Absicht beschaedigtes.
SCHADEN = (
    "[error] InvalidDataException: No NAPS CblockInfo starts at logical offset 0x59a0.",
    "[error] InvalidDataException: Embedded CNT header lies outside the package.",
    "[error] InvalidDataException: CNT lies outside the package.",
    "[error] InvalidDataException: outer PFS lies outside the package.",
    "[error] InvalidDataException: Embedded container has invalid CNT magic.",
    "[error] OverflowException: Arithmetic operation resulted in an overflow.",
)
KEIN_PAKET = "[error] InvalidDataException: Not a recognisable PS5 PKG (unknown magic)."
#: Aus dem Quelltext des Werkzeugs (``InnerImage.cs``, ``Program.cs``): kein Schaden.
ANDERES = (
    "[error] InvalidDataException: package is not a finalized image (no FIH header) — it has no inner PFS to read.",
    "[error] InvalidDataException: unsupported outer PFS mode 0x0005; expected 0x000D.",
    "[error] InvalidDataException: unsafe package path: ../x",
    "[error] IOException: There is not enough space on the disk.",
)
SPRACHEN = ("de", "en", "es", "it", "fr")


def _satz(fehler: wz.Fehler, sprache: str) -> str:
    return konsole_ftp.fehler_text(fehler, lambda schluessel, **w: STRINGS[schluessel][sprache].format(**w))


class PaketBeschaedigtTests(unittest.TestCase):
    def test_ein_schaden_wird_erklaert_und_nennt_den_grund(self) -> None:
        for zeile in SCHADEN:
            fehler = wz._lauf_fehler("[info] etwas davor\n" + zeile + "\n")
            self.assertEqual("pkgwz_beschaedigt", fehler.art, zeile)
            for sprache in SPRACHEN:
                satz = _satz(fehler, sprache)
                self.assertNotIn("Exception", satz)
                self.assertIn(zeile.split(": ", 1)[1].rstrip("."), satz)

    def test_eine_fremde_datei_ist_kein_paket(self) -> None:
        fehler = wz._lauf_fehler(KEIN_PAKET)
        self.assertEqual("pkgwz_kein_paket", fehler.art)
        self.assertEqual(len(SPRACHEN), len({_satz(fehler, s) for s in SPRACHEN}))

    def test_was_kein_schaden_ist_bleibt_woertlich(self) -> None:
        for zeile in ANDERES:
            fehler = wz._lauf_fehler(zeile)
            self.assertEqual(("", zeile), (fehler.art, str(fehler)))

    def test_ein_falscher_passcode_gilt_weiter_als_solcher(self) -> None:
        text = "[error] InvalidDataException: outer PFS did not parse (Inode 0 is corrupt. ) — wrong --passcode?"
        self.assertEqual("pkgwz_passcode", wz._lauf_fehler(text).art)

    def test_jeder_lesende_weg_meldet_es_so(self) -> None:
        wege = (lambda: wz.inspect("w", "p.pkg"), lambda: wz.pruefen("w", "p.pkg"), lambda: wz.baum("w", "p.pkg"),
                lambda: wz.extrahieren("w", "p.pkg", "gibtsnicht"))
        with mock.patch.object(wz, "laufen", return_value=(1, SCHADEN[0])):
            for weg in wege:
                with self.assertRaises(wz.Fehler) as gefangen:
                    weg()
                self.assertEqual("pkgwz_beschaedigt", gefangen.exception.art)


if __name__ == "__main__":
    unittest.main()
