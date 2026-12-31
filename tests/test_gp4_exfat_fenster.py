# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), PF-4: "exFAT-Inhalt bearbeiten" laeuft in einem Faden.

Vorher rief der Handler MkPFS im Bedienfaden auf: Bei einem grossen Abbild stand das Fenster minutenlang still, und nichts liess
sich beenden. Jetzt bleibt das Fenster bedienbar, die letzte MkPFS-Zeile steht im Status, ein zweiter Lauf wird abgewiesen, und das
Schliessen des Fensters beendet den Lauf. Getestet ohne Tk-Fenster: Der Handler braucht nur ``win.after``, ``win.bind`` und ein Label.
"""
from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.ui import ps5_pkg_fenster as fz          # noqa: E402
from ps5_validator.utils import exfat_werkzeuge as ew       # noqa: E402


class _Label:
    def __init__(self) -> None:
        self.text = ""
        self.fg = ""

    def configure(self, **kw) -> None:
        self.text = kw.get("text", self.text)
        self.fg = kw.get("fg", self.fg)


class _Fenster:
    """Genug Tk fuer den Handler: ``after`` sammelt die Rueckrufe, ``bind`` merkt sich ``<Destroy>``."""

    def __init__(self) -> None:
        self.wartend: list = []
        self.destroy = []

    def after(self, _ms, funktion):
        self.wartend.append(funktion)

    def bind(self, ereignis, funktion, add=None):
        if ereignis == "<Destroy>":
            self.destroy.append(funktion)

    def pumpen(self, bis, sekunden: float = 10.0) -> None:
        """Ruft die gemerkten Rueckrufe, bis ``bis()`` wahr ist."""
        ende = time.monotonic() + sekunden
        while not bis():
            if time.monotonic() > ende:
                raise AssertionError("Zeitgrenze im Test")
            if self.wartend:
                self.wartend.pop(0)()
            time.sleep(0.01)


def _fenster() -> fz.Ps5PkgFenster:
    f = fz.Ps5PkgFenster.__new__(fz.Ps5PkgFenster)
    f.t = lambda schluessel, **w: schluessel + (repr(sorted(w.items())) if w else "")
    f.c = {"fg_secondary": "grau", "fg_error": "rot"}
    f.win = _Fenster()
    f.g = SimpleNamespace(_vorab_text=lambda b: "text:" + b.art, _ordner_in_arbeit_melden=lambda _pfad, _win: False,
                          _werkzeug_orte_merken=lambda _faden, schreibt=(), liest=(): None)
    return f


class LaufTests(unittest.TestCase):
    def test_die_arbeit_laeuft_nicht_im_bedienfaden(self) -> None:
        f, status = _fenster(), _Label()
        fadennamen: list[str] = []

        def arbeit(abbruch, zeile):
            fadennamen.append(threading.current_thread().name)
            zeile("Schreibe Datei 3 von 9")
            return True, ""

        f._exfat_lauf(status, arbeit, "FERTIG")
        f.win.pumpen(lambda: status.text == "FERTIG")
        self.assertEqual(["exfat-bearbeiten"], fadennamen)
        self.assertNotEqual(threading.current_thread().name, fadennamen[0])
        self.assertEqual("grau", status.fg)

    def test_die_letzte_ausgabezeile_steht_waehrend_des_laufs_im_status(self) -> None:
        f, status = _fenster(), _Label()
        weiter = threading.Event()
        gesehen = threading.Event()

        def arbeit(abbruch, zeile):
            zeile("Datei 7 von 9")
            gesehen.set()
            weiter.wait(10)
            return True, ""

        f._exfat_lauf(status, arbeit, "FERTIG")
        self.assertTrue(gesehen.wait(10))
        f.win.pumpen(lambda: "Datei 7 von 9" in status.text)
        weiter.set()
        f.win.pumpen(lambda: status.text == "FERTIG")

    def test_ein_fehler_zeigt_das_ende_der_ausgabe(self) -> None:
        f, status = _fenster(), _Label()
        lang = "x" * 600 + "\nPlatte voll"
        f._exfat_lauf(status, lambda a, z: (False, lang), "FERTIG")
        f.win.pumpen(lambda: status.text.startswith("ps5pkg.exfat_edit_err"))
        self.assertIn("Platte voll", status.text)
        self.assertEqual("rot", status.fg)

    def test_eine_ausnahme_im_faden_wird_zur_fehlerzeile(self) -> None:
        f, status = _fenster(), _Label()

        def arbeit(abbruch, zeile):
            raise MemoryError("kein Speicher")

        f._exfat_lauf(status, arbeit, "FERTIG")
        f.win.pumpen(lambda: "kein Speicher" in status.text)
        self.assertEqual("rot", status.fg)
        self.assertFalse(f._exfat_lauf_aktiv, "Danach ist wieder ein Lauf moeglich.")

    def test_ein_zweiter_lauf_wird_abgewiesen_solange_einer_geht(self) -> None:
        f, status, status2 = _fenster(), _Label(), _Label()
        weiter = threading.Event()
        aufrufe: list[int] = []

        def arbeit(abbruch, zeile):
            aufrufe.append(1)
            weiter.wait(10)
            return True, ""

        f._exfat_lauf(status, arbeit, "FERTIG")
        f._exfat_lauf(status2, arbeit, "FERTIG")
        self.assertEqual("ps5pkg.exfat_edit_err_busy", status2.text)
        weiter.set()
        f.win.pumpen(lambda: status.text == "FERTIG")
        self.assertEqual([1], aufrufe, "Die Arbeit lief nur einmal.")
        f._exfat_lauf(status2, lambda a, z: (True, ""), "NOCH EINMAL")
        f.win.pumpen(lambda: status2.text == "NOCH EINMAL")

    def test_das_schliessen_des_fensters_beendet_den_lauf(self) -> None:
        f, status = _fenster(), _Label()
        abbruch_gesehen = threading.Event()
        los = threading.Event()

        def arbeit(abbruch, zeile):
            los.set()
            for _ in range(500):
                if abbruch():
                    abbruch_gesehen.set()
                    return False, "Abgebrochen."
                time.sleep(0.01)
            return True, ""

        f._exfat_lauf(status, arbeit, "FERTIG")
        self.assertTrue(los.wait(10))
        self.assertEqual(1, len(f.win.destroy))
        with mock.patch.object(ew, "alle_beenden") as beenden:
            f.win.destroy[0](SimpleNamespace(widget=object()))          # ein Kind des Fensters: nichts passiert
            self.assertFalse(abbruch_gesehen.is_set())
            f.win.destroy[0](SimpleNamespace(widget=f.win))
            # Nicht ``alle_beenden()``: Der Lauf beendet seinen eigenen Prozess; ein zweites Fenster mit laufendem MkPFS bleibt unberuehrt.
            beenden.assert_not_called()
        self.assertTrue(abbruch_gesehen.wait(10), "Der Lauf hat den Abbruch bemerkt.")

    def test_das_destroy_binding_steht_einmal_je_fenster_und_gilt_dem_laufenden_lauf(self) -> None:
        f, status = _fenster(), _Label()
        gesehen: list = []

        def arbeit_a(abbruch, zeile):
            return True, ""

        def arbeit_b(abbruch, zeile):
            gesehen.append(abbruch)
            los.set()
            for _ in range(500):
                if abbruch():
                    return False, "Abgebrochen."
                time.sleep(0.01)
            return True, ""

        los = threading.Event()
        f._exfat_lauf(status, arbeit_a, "A")
        f.win.pumpen(lambda: status.text == "A")
        f._exfat_lauf(status, arbeit_b, "B")
        self.assertTrue(los.wait(10))
        self.assertEqual(1, len(f.win.destroy), "kein weiteres Binding je Lauf")
        f.win.destroy[0](SimpleNamespace(widget=f.win))
        self.assertTrue(gesehen[0](), "das Schliessen setzt den Abbruch des zweiten (laufenden) Laufs")


class AufbauenImFensterTests(unittest.TestCase):
    def _gui(self, ordner: str, ziel: str):
        f = _fenster()
        f._exfat_edit_ordner2_var = SimpleNamespace(get=lambda: ordner)
        f._exfat_edit_ziel_var = SimpleNamespace(get=lambda: ziel)
        f._exfat_edit_pack_status = _Label()
        f._wurzeln = lambda: [str(PROJEKT)]
        return f

    def test_ein_ziel_im_quellordner_wird_vor_dem_start_abgewiesen(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f = self._gui(tmp, tmp + "/neu.exfat")
            with mock.patch.object(ew, "exfat_aufbauen") as aufbauen:
                f._exfat_aufbauen()
            aufbauen.assert_not_called()
            self.assertEqual("ps5pkg.exfat_edit_err_target_in_folder", f._exfat_edit_pack_status.text)
            self.assertFalse(getattr(f, "_exfat_lauf_aktiv", False))

    def test_der_befundtext_kommt_aus_den_uebersetzten_vorabtexten(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as ziel_ordner:
            f = self._gui(tmp, ziel_ordner + "/neu.exfat")
            gesehen: list = []

            def falsch(wurzeln, ordner, ziel, zeile, abbruch, befund_text, t=None):    # t seit gp5 R3S-1
                gesehen.append(befund_text([SimpleNamespace(art="nicht_ascii")]))
                return False, gesehen[-1]

            with mock.patch.object(ew, "exfat_aufbauen", falsch):
                f._exfat_aufbauen()
                f.win.pumpen(lambda: f._exfat_edit_pack_status.text.startswith("ps5pkg.exfat_edit_err"))
            self.assertEqual(["text:nicht_ascii"], gesehen)
            self.assertIn("text:nicht_ascii", f._exfat_edit_pack_status.text)

    def test_ew_aufbauen_gibt_die_befunde_ueber_den_rueckruf_zurueck(self) -> None:
        """``exfat_aufbauen`` formuliert den Befund mit dem Rueckruf des Fensters - nicht mit seinem deutschen Satz."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as aus:
            (Path(tmp) / "Übersetzung.txt").write_bytes(b"x")
            ok, text = ew.exfat_aufbauen([str(PROJEKT)], tmp, aus + "/a.exfat", befund_text=lambda bs: "UEBERSETZT")
            self.assertFalse(ok)
            self.assertEqual("UEBERSETZT", text)


if __name__ == "__main__":
    unittest.main()
