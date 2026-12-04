# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), stille-4/5/6: Dinge, die still ausfielen.

* stille-4: Die Dateizahl-Pruefung einer ``.ffpkg`` (einziger Schutz gegen ein Abbild, das ``newfs`` wegen Inode-Mangels unvollstaendig
  gefuellt hat) entfiel ohne Dokan still - "strukturell gueltig" galt als bestanden. Jetzt zaehlt der eigene UFS2-Leser.
* stille-5: ``Path.rglob`` verschluckt einen nicht lesbaren Unterordner - der Ordner ging unvollstaendig an die PS5 und der Lauf meldete "fertig".
* stille-6: Ein nicht mehr lesbares Ergebnis wurde bei "Ergebnis nach Erfolg senden" ohne Meldung uebersprungen.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import abbild_pruefen as ap        # noqa: E402
from ps5_validator.utils import ufs2_schreiber as w         # noqa: E402

PROFIL = w.Ufs2Profil(32768, 4096, 4096, 8, 0)


def _liste(inhalte: "dict[str, bytes]") -> list:
    def oeffner(d: bytes):
        return lambda: iter([d])
    return [(rel, len(d), oeffner(d)) for rel, d in inhalte.items()]


class FfpkgDateizahlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_zahl_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        inhalte = {"eboot.bin": b"\x7fELF" + bytes(60), "sce_sys/param.json": b"{}", "a/b/c.bin": b"x" * 10, "d.bin": b"y"}
        plan = w.planen(_liste(inhalte), (), profil=PROFIL)
        self.abbild = os.path.join(self.tmp, "spiel.ffpkg")
        plan.schreiben(self.abbild)

    def _stand(self) -> "ap.Pruefstand":
        # Kein Dokan, kein UFS2Tool, keine Administratorrechte: Die Zaehlung darf davon nicht abhaengen.
        return ap.Pruefstand(dokan_vorhanden=lambda: None, ufs2tool_pfad=lambda: "")

    def test_ohne_dokan_zaehlt_der_eigene_leser(self) -> None:
        with mock.patch.object(ap, "ist_administrator", lambda: False):
            ergebnis = self._stand()._verify_ffpkg_file_count_via_mount(self.abbild, 4)
        self.assertTrue(ergebnis["checked"], ergebnis)
        self.assertTrue(ergebnis["ok"], ergebnis)
        self.assertEqual(4, ergebnis["actual_file_count"])

    def test_fehlen_dateien_ist_das_ergebnis_nicht_ok(self) -> None:
        """Gegenprobe: Erwartet waren 5 Dateien, im Abbild stehen 4 - das ist der Fall, den die Pruefung abfangen soll."""
        with mock.patch.object(ap, "ist_administrator", lambda: False):
            ergebnis = self._stand()._verify_ffpkg_file_count_via_mount(self.abbild, 5)
        self.assertTrue(ergebnis["checked"])
        self.assertFalse(ergebnis["ok"], ergebnis)
        self.assertEqual(4, ergebnis["actual_file_count"])

    def test_ein_nicht_lesbares_abbild_faellt_auf_das_einhaengen_zurueck(self) -> None:
        kaputt = os.path.join(self.tmp, "kaputt.ffpkg")
        Path(kaputt).write_bytes(b"\x00" * 4096)
        with mock.patch.object(ap, "ist_administrator", lambda: False):
            ergebnis = self._stand()._verify_ffpkg_file_count_via_mount(kaputt, 3)
        self.assertFalse(ergebnis["checked"])
        self.assertTrue(ergebnis["ok"], "Wie bisher: uebersprungen, nicht blockiert")
        self.assertIn("verify.count_skipped_no_dokan", ergebnis["detail"])


class NachErfolgNichtLesbarTests(unittest.TestCase):
    """stille-6: Ein Ergebnis, das beim Senden nicht mehr lesbar ist, steht im Protokoll - und die uebrigen gehen trotzdem raus."""

    def test_ein_nicht_lesbares_ergebnis_wird_gemeldet_und_das_naechste_gesendet(self) -> None:
        import threading
        import types
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI

        tmp = tempfile.mkdtemp(prefix="gp4_senden_")
        self.addCleanup(shutil.rmtree, tmp, True)
        vorhanden = Path(tmp) / "Spiel.ffpfsc"
        vorhanden.write_bytes(b"abc")
        verschwunden = Path(tmp) / "Weg.ffpfsc"          # gibt es nicht (mehr)

        protokoll: list = []
        gesendet: list = []
        gui = PS5ConverterGUI.__new__(PS5ConverterGUI)
        gui.root = None
        gui._t = lambda schluessel, **kw: "%s|%s" % (schluessel, sorted(kw))
        gui._append_to_log = lambda text, *_a, **_k: protokoll.append(text)
        gui._bibliothek_ps5_adresse = lambda: "127.0.0.1"
        gui._ps5_ftp_port = lambda: 2121
        gui._ampr_ftp_connect = lambda _h, _p: types.SimpleNamespace(quit=lambda: None)
        gui._bibliothek_ziele_auf_ps5 = lambda _ftp: ["/mnt/usb0"]
        gui._hauptfaden_planen = lambda aufruf: aufruf()
        gui._bibliothek_ziel_waehlen = lambda _fenster, ziele: ziele[0]

        def uebertragen(_eltern, **kw) -> None:
            gesendet.append(kw["oertlich"])
            kw["nachher"]()
        gui._bibliothek_uebertragen = uebertragen

        gui._nach_erfolg_senden_starten([str(verschwunden), str(vorhanden)])
        for faden in threading.enumerate():
            if faden.name == "nach-erfolg-senden":
                faden.join(10)

        self.assertEqual(1, len(protokoll), protokoll)
        self.assertIn("log.nach_erfolg_nicht_lesbar", protokoll[0])
        self.assertIn("['error', 'name']", protokoll[0])
        self.assertEqual([str(vorhanden)], gesendet, "Die uebrigen Ergebnisse muessen trotzdem gesendet werden.")

    def test_der_neue_text_gibt_es_in_allen_fuenf_sprachen_mit_beiden_platzhaltern(self) -> None:
        from ps5_validator.utils import i18n
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "log.nach_erfolg_nicht_lesbar", name="N-AME", error="E-RR")
                self.assertIn("N-AME", text)
                self.assertIn("E-RR", text)
                self.assertTrue(text.endswith("\n"))


if __name__ == "__main__":
    unittest.main()
