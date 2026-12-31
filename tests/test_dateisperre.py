# -*- coding: utf-8 -*-
"""Zwei Programmfenster speichern gleichzeitig: keine Einstellung geht verloren (``dateisperre``, 30.12.2026)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("dateisperre")

from ps5_validator.utils import dateisperre as ds           # noqa: E402
from ps5_validator.utils import einstellungen               # noqa: E402

#: Ein zweites "Fenster": schreibt ``anzahl`` eigene Schluessel in dieselbe Datei, jeder ein eigenes Lesen-Aendern-Schreiben.
_SCHREIBER = """
import sys
sys.path.insert(0, sys.argv[1])
from ps5_validator.utils import einstellungen
print("bereit", flush=True)
sys.stdin.readline()
for n in range(int(sys.argv[4])):
    einstellungen.schreiben("%s_%d" % (sys.argv[3], n), n, datei=sys.argv[2])
"""

#: Haelt die Sperre, bis eine Zeile kommt.
_HALTER = """
import sys
sys.path.insert(0, sys.argv[1])
from ps5_validator.utils import dateisperre
with dateisperre.gesperrt(sys.argv[2]) as hat:
    print("haelt" if hat else "nicht", flush=True)
    sys.stdin.readline()
"""


def _prozess(quelltext: str, *argumente: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", quelltext, str(PROJEKT), *argumente], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class DateisperreTests(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory(prefix="dateisperre_")
        self.addCleanup(td.cleanup)
        self.datei = os.path.join(td.name, "paths.json")

    def _zeile(self, prozess: subprocess.Popen) -> None:
        prozess.stdin.write("\n")
        prozess.stdin.flush()

    def _ende(self, prozess: subprocess.Popen) -> None:
        if prozess.poll() is None:
            prozess.kill()
        prozess.wait(10)
        prozess.stdin.close()
        prozess.stdout.close()

    def test_zwei_prozesse_verlieren_keine_einstellung(self) -> None:
        anzahl = 40
        laeufe = [_prozess(_SCHREIBER, self.datei, name, str(anzahl)) for name in ("a", "b", "c")]
        for lauf in laeufe:
            self.addCleanup(self._ende, lauf)
            self.assertEqual("bereit", lauf.stdout.readline().strip())
        for lauf in laeufe:
            self._zeile(lauf)
        for lauf in laeufe:
            self.assertEqual(0, lauf.wait(60))
        daten = json.loads(Path(self.datei).read_text(encoding="utf-8"))
        self.assertEqual({"%s_%d" % (name, n) for name in "abc" for n in range(anzahl)}, set(daten))

    def test_haelt_ein_anderer_die_sperre_geht_es_nach_der_frist_ohne_sie_weiter(self) -> None:
        halter = _prozess(_HALTER, self.datei)
        self.addCleanup(self._ende, halter)
        self.assertEqual("haelt", halter.stdout.readline().strip())
        beginn = time.monotonic()
        with ds.gesperrt(self.datei, frist=0.3) as hat:
            self.assertFalse(hat)
        self.assertGreaterEqual(time.monotonic() - beginn, 0.25)
        # In der folgenden Minute wird nicht noch einmal gewartet - der Fortschrittstakt schreibt alle 5 s aus dem Hauptfaden.
        beginn = time.monotonic()
        with ds.gesperrt(self.datei, frist=5) as hat:
            self.assertFalse(hat)
        self.assertLess(time.monotonic() - beginn, 1.0)
        self._zeile(halter)
        self.assertEqual(0, halter.wait(20))
        with ds.gesperrt(self.datei) as hat:
            self.assertTrue(hat, "nach dem Ende des anderen gibt es die Sperre wieder")

    def test_ein_abgestuerztes_fenster_sperrt_nicht(self) -> None:
        halter = _prozess(_HALTER, self.datei)
        self.addCleanup(self._ende, halter)
        self.assertEqual("haelt", halter.stdout.readline().strip())
        halter.kill()
        halter.wait(20)
        with ds.gesperrt(self.datei) as hat:
            self.assertTrue(hat)

    def test_verschachtelt_im_selben_faden(self) -> None:
        with ds.gesperrt(self.datei) as aussen, ds.gesperrt(self.datei) as innen:
            self.assertEqual((True, True), (aussen, innen))
        with ds.gesperrt(self.datei) as hat:
            self.assertTrue(hat)

    def test_ein_zweiter_faden_wartet_auf_den_ersten(self) -> None:
        reihenfolge: list[str] = []
        drin, weiter = threading.Event(), threading.Event()

        def erster() -> None:
            with ds.gesperrt(self.datei):
                drin.set()
                weiter.wait(10)
                reihenfolge.append("erster")

        faden = threading.Thread(target=erster, daemon=True)
        faden.start()
        self.assertTrue(drin.wait(10))
        threading.Timer(0.2, weiter.set).start()
        with ds.gesperrt(self.datei) as hat:
            reihenfolge.append("zweiter")
            self.assertTrue(hat)
        faden.join(10)
        self.assertEqual(["erster", "zweiter"], reihenfolge)

    def test_ein_fehler_im_block_gibt_die_sperre_frei(self) -> None:
        with self.assertRaises(ZeroDivisionError), ds.gesperrt(self.datei):
            raise ZeroDivisionError
        with ds.gesperrt(self.datei) as hat:
            self.assertTrue(hat)

    def test_ohne_schreibrecht_laeuft_der_block_trotzdem(self) -> None:
        with mock.patch.object(ds.os, "open", side_effect=PermissionError(13, "kein Recht")):
            with ds.gesperrt(self.datei) as hat:
                self.assertFalse(hat)
        einstellungen.schreiben("x", 1, datei=self.datei)
        self.assertEqual(1, einstellungen.lesen("x", datei=self.datei))


if __name__ == "__main__":
    unittest.main()
