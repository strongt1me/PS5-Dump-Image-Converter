# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), D-2: PKG/FPKG "Extrahieren" mit "Vorhandenes ueberschreiben" loescht das Quellpaket.

Liegt das ``.pkg`` in ``<Ziel>\\<Titel [ID]>`` (genau der Name, den das Fenster selbst vergibt) und wird mit dem Haken "ueberschreiben"
erneut entpackt, wurde dieser Ordner vor dem Lauf geleert - samt dem Paket (gemessen: Paket da = True -> False). Das Hauptprogramm
weist denselben Fall mit ``dialog.msg.ziel_enthaelt_quelle`` ab; jetzt auch das PKG-Fenster.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP          # noqa: E402  (stellt _haupt()._rmtree_force bereit)
from ps5_validator.ui import ps5_pkg_fenster as F          # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz     # noqa: E402


class _Var:
    def __init__(self, wert) -> None:
        self.wert = wert

    def get(self):
        return self.wert

    def set(self, wert) -> None:
        self.wert = wert


class _Ende(Exception):
    """Haelt den Lauf hinter dem Leeren an, bevor ein Faden startet."""


class ExtrahierenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_pkg_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fehler: list[str] = []
        self.ziel = os.path.join(self.tmp, "PS5")
        self.info = wz.PaketInfo(pfad="", groesse=4096, title_id="PPSA01234", titel="ASTRO BOT")
        self.ordner = os.path.join(self.ziel, F.anzeigename(self.info))
        os.makedirs(self.ordner)

    def _fenster(self, paket: str):
        info = wz.PaketInfo(pfad=paket, groesse=4096, title_id="PPSA01234", titel="ASTRO BOT")
        f = F.Ps5PkgFenster.__new__(F.Ps5PkgFenster)
        f.g = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        f.win = object()
        f.aktuell = info
        f._job = None
        f._uebergabe = None
        f._staging = []
        f._bau = None
        f._beim_start = []      # Puffer fuer Rueckfrage-Zeilen (seit 15.12.2026), sonst aus __init__
        f.aktion_var = _Var(F.AKTION_EXTRAHIEREN)
        f.ziel_var = _Var(self.ziel)
        f.ueberschreiben_var = _Var(True)
        f.format_schluessel = "exfat"
        f.t = lambda k, **w: k + repr(sorted(w.items())) if w else k
        f._pruefung_laeuft = lambda i: False
        f._abbild_direkt_moeglich = lambda i: False
        f._werkzeug = lambda: "werkzeug.exe"
        f._merken = lambda *a, **k: None
        f._fehler = lambda text: self.fehler.append(text)
        f._loeschen_vorbereiten = lambda art, i: (True, None)
        f._anzeige_setzen = lambda *a: (_ for _ in ()).throw(_Ende())
        f._sperre = threading.Lock()
        f._z = {}
        return f, info

    def _starten(self, paket: str) -> list:
        f, info = self._fenster(paket)
        gemeldet: list = []
        with mock.patch.object(wz, "dotnet_ordner", lambda *_a: "dotnet"), \
                mock.patch.object(F.messagebox, "showerror", lambda *a, **k: gemeldet.append(a)), \
                mock.patch.object(F.messagebox, "showinfo", lambda *a, **k: gemeldet.append(a)):
            try:
                f._starten()
            except _Ende:
                pass
        return gemeldet

    def test_ein_paket_im_entpackordner_wird_nicht_mit_geleert(self) -> None:
        paket = os.path.join(self.ordner, "astro.pkg")
        Path(paket).write_bytes(b"\x7fCNT" + b"\0" * 4092)
        gemeldet = self._starten(paket)
        self.assertTrue(os.path.isfile(paket), "Das Quellpaket ist noch da.")
        self.assertEqual(1, len(gemeldet), gemeldet)
        self.assertIn("dialog.msg.ziel_enthaelt_quelle", gemeldet[0][1])
        self.assertIn(repr(self.ordner), gemeldet[0][1])          # repr: so steht der Pfad in der Attrappe von ``t``

    def test_ein_paket_irgendwo_anders_wird_wie_bisher_ueberschrieben(self) -> None:
        """Die Gegenprobe zur Gegenprobe: Liegt das Paket nicht im Ordner, wird er geleert und der Lauf beginnt."""
        paket = os.path.join(self.tmp, "astro.pkg")
        Path(paket).write_bytes(b"\x7fCNT" + b"\0" * 4092)
        alt = os.path.join(self.ordner, "alt.bin")
        Path(alt).write_bytes(b"x")
        gemeldet = self._starten(paket)
        self.assertEqual([], gemeldet)
        self.assertTrue(os.path.isfile(paket))
        self.assertFalse(os.path.exists(alt), "Der alte Inhalt wurde geleert, der Lauf wurde gestartet.")

    def test_ohne_ueberschreiben_bleibt_die_meldung_wie_bisher(self) -> None:
        paket = os.path.join(self.ordner, "astro.pkg")
        Path(paket).write_bytes(b"\x7fCNT" + b"\0" * 4092)
        f, info = self._fenster(paket)
        f.ueberschreiben_var = _Var(False)
        gemeldet: list = []
        with mock.patch.object(wz, "dotnet_ordner", lambda *_a: "dotnet"), \
                mock.patch.object(F.messagebox, "showinfo", lambda *a, **k: gemeldet.append(a)):
            f._starten()
        self.assertTrue(os.path.isfile(paket))
        self.assertIn("ps5pkg.err_exists", gemeldet[0][1])


if __name__ == "__main__":
    unittest.main()
