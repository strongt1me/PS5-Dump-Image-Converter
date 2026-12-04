# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Plattform/Zeichensatz: PF-5, PF-6, PF-7.

* **PF-5** - "Dump umbenennen": Ein Name mit Punkt am Ende wurde umbenannt (Windows streicht den Punkt still), aber als "nicht
  uebernommen" gemeldet, und das Quellfeld zog nicht mit. Unter macOS (HFS+) kommt der Name in NFD zurueck.
* **PF-6** - ``python -m ps5_validator.main`` brach bei umgeleiteter Ausgabe mit ``UnicodeEncodeError`` ab (schon die Balken der
  Fortschrittsanzeige liegen ausserhalb von cp1252).
* **PF-7** - 25 Kommentar-/Docstring-Zeilen im Hauptmodul waren doppelt kodiert (cp850-Mojibake).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import dump_rename as dr           # noqa: E402


class UmbenennenNameTests(unittest.TestCase):
    def test_punkte_und_leerzeichen_am_ende_verschwinden(self) -> None:
        self.assertEqual("PPSA99999 Spiel Vol. 2", dr.sanitize_name("PPSA99999 Spiel Vol. 2..."))
        self.assertEqual("Spiel", dr.sanitize_name("Spiel . . "))
        self.assertEqual("Spiel", dr.sanitize_name("  Spiel.  "))

    def test_gegenprobe_punkte_im_namen_bleiben(self) -> None:
        self.assertEqual("Spiel Vol. 2", dr.sanitize_name("Spiel Vol. 2"))
        self.assertEqual("a.b.c", dr.sanitize_name("a.b.c"))
        self.assertEqual("MyGameTitle Extra Spaces", dr.sanitize_name('My:Game<Title>?  Extra   Spaces'))

    def test_nur_punkte_ergeben_keinen_namen(self) -> None:
        self.assertEqual("", dr.sanitize_name("..."))

    def test_der_vorschlag_mit_titel_auf_punkt_endet_ohne_punkt(self) -> None:
        vorschlaege = dr.build_presets("PPSA99999", "Spiel Vol. 2...", "1.00", True, True)
        for name in vorschlaege.values():
            self.assertFalse(name.endswith("."), name)

    def test_nfd_namen_gelten_als_vorhanden(self) -> None:
        self.assertTrue(dr.steht_im_ordner("Café", ["Café", "Anderes"]))
        self.assertTrue(dr.steht_im_ordner("ゲーム", ["ゲーム"]))
        self.assertTrue(dr.steht_im_ordner("Spiel", ["Spiel"]))

    def test_gegenprobe_schreibweise_und_fehlende_namen_bleiben_unterschieden(self) -> None:
        """Die Nachkontrolle soll weiter ein Umbenennen entlarven, das nur die Schreibweise nicht uebernommen hat (H10-3)."""
        self.assertFalse(dr.steht_im_ordner("Spiel", ["spiel"]))
        self.assertFalse(dr.steht_im_ordner("Spiel", ["Anderes"]))
        self.assertFalse(dr.steht_im_ordner("Spiel", []))

    def test_das_hauptmodul_benutzt_die_normalisierte_nachkontrolle(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertIn("steht_da = dump_rename_steht_im_ordner(neuer, os.listdir(", quelle)
        self.assertNotIn("steht_da = neuer in os.listdir(", quelle)


class ValidatorKommandozeileTests(unittest.TestCase):
    """PF-6: Die Ausgabe in eine Roehre/Datei darf nicht an cp1252 scheitern."""

    def test_unicode_ordner_mit_umgeleiteter_ausgabe(self) -> None:
        tmp = tempfile.mkdtemp(prefix="gp4_pf6_")
        self.addCleanup(shutil.rmtree, tmp, True)
        ordner = Path(tmp) / "鬼滅の刃 ★ Ünïcödé \U0001F3AE"
        (ordner / "sce_sys").mkdir(parents=True)
        (ordner / "eboot.bin").write_bytes(b"\x7fELF" + bytes(60))
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "PYTHONPATH")}
        lauf = subprocess.run([sys.executable, "-m", "ps5_validator.main", "--mode", "dump", "--path", str(ordner), "--threads", "1"],
                              cwd=str(PROJEKT), env=env, capture_output=True, timeout=120)
        fehler = lauf.stderr.decode("utf-8", errors="replace")
        self.assertNotIn("UnicodeEncodeError", fehler, fehler[-800:])
        self.assertNotIn("Traceback", fehler, fehler[-800:])
        ausgabe = lauf.stdout.decode("utf-8")            # muss gueltiges UTF-8 sein
        self.assertIn("{", ausgabe, "Kein Bericht in der Ausgabe")
        self.assertIn("鬼", ausgabe, "Der Pfad mit den Zeichen ausserhalb cp1252 fehlt im Bericht")


class MojibakeTests(unittest.TestCase):
    """PF-7: Kein doppelt kodierter Text (cp850 gelesen, als UTF-8 gedacht) im Hauptmodul."""

    MARKER = ("├ñ", "├╝", "├ö", "├Ç", "ÔÇô", "ÔÇö", "Ã¤",
              "Ã¼", "Ã¶", "â€")

    def test_hauptmodul_ohne_mojibake(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        for nummer, zeile in enumerate(quelle.splitlines(), 1):
            for marke in self.MARKER:
                self.assertNotIn(marke, zeile, "Zeile %d ist doppelt kodiert: %s" % (nummer, ascii(zeile.strip()[:80])))


if __name__ == "__main__":
    unittest.main()
