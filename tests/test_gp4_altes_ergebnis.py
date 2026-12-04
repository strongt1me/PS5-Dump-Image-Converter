# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), D-3: ``_altes_ergebnis_entfernen`` bei einem Verweisordner (Junction/Symlink).

``_rmtree_force`` raeumt einen Verweis nie ab (liefert ``False``, ohne Ausnahme) - die Methode meldete trotzdem "Bestehender Ordner
geloescht", und das alte Ergebnis lag noch da (gemessen mit einer echten Junction). Jetzt wird der Inhalt des Verweisordners geleert,
der Verweis bleibt, und das Protokoll sagt es.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP          # noqa: E402


def _gui():
    gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
    gui.protokoll = []
    gui._t = lambda k, **w: k + repr(sorted(w.items())) if w else k
    gui._append_to_log = gui.protokoll.append
    return gui


class AltesErgebnisTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_altes_")
        self.addCleanup(self._weg)

    def _weg(self) -> None:
        for ordner, _o, dateien in os.walk(self.tmp):
            for name in dateien:
                try:
                    os.chmod(os.path.join(ordner, name), stat.S_IWRITE | stat.S_IREAD)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _verweis(self, ziel: str, name: str = "verweis") -> str:
        pfad = os.path.join(self.tmp, name)
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", pfad, ziel], check=True, capture_output=True)
        else:
            os.symlink(ziel, pfad, target_is_directory=True)
        return pfad

    def test_ein_gewoehnlicher_ordner_wird_wie_bisher_entfernt(self) -> None:
        ordner = os.path.join(self.tmp, "alt")
        os.makedirs(os.path.join(ordner, "u"))
        Path(ordner, "u", "x.bin").write_bytes(b"x")
        gui = _gui()
        self.assertTrue(gui._altes_ergebnis_entfernen(ordner))
        self.assertFalse(os.path.exists(ordner))
        self.assertTrue(any("log.auto.0076" in z for z in gui.protokoll))

    def test_ein_verweisordner_wird_geleert_und_bleibt_bestehen(self) -> None:
        echt = os.path.join(self.tmp, "echt")
        os.makedirs(os.path.join(echt, "unter"))
        Path(echt, "unter", "tief.bin").write_bytes(b"x")
        Path(echt, "alt.bin").write_bytes(b"x")
        os.chmod(os.path.join(echt, "alt.bin"), stat.S_IREAD)            # schreibgeschuetzt, wie aus einem Abbild entpackt
        verweis = self._verweis(echt)
        gui = _gui()
        self.assertTrue(gui._altes_ergebnis_entfernen(verweis))
        self.assertEqual([], os.listdir(echt), "Der Inhalt hinter dem Verweis ist weg.")
        self.assertTrue(os.path.isdir(echt) and os.path.isdir(verweis), "Verweis und Ziel bestehen weiter.")
        self.assertTrue(any("log.altes_ergebnis_geleert" in z for z in gui.protokoll), gui.protokoll)
        self.assertFalse(any("log.auto.0076" in z for z in gui.protokoll), "Keine Behauptung, der Ordner sei geloescht.")

    def test_ein_verweis_im_verweisordner_wird_nur_selbst_abgeraeumt(self) -> None:
        """Hinter einem Verweis im Inhalt liegt etwas, das nicht zum Ergebnis gehoert - es bleibt."""
        fremd = os.path.join(self.tmp, "fremd")
        os.makedirs(fremd)
        Path(fremd, "wichtig.bin").write_bytes(b"x")
        echt = os.path.join(self.tmp, "echt")
        os.makedirs(echt)
        unter = os.path.join(echt, "ziel_verweis")
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", unter, fremd], check=True, capture_output=True)
        else:
            os.symlink(fremd, unter, target_is_directory=True)
        verweis = self._verweis(echt)
        self.assertTrue(_gui()._altes_ergebnis_entfernen(verweis))
        self.assertEqual([], os.listdir(echt))
        self.assertTrue(os.path.isfile(os.path.join(fremd, "wichtig.bin")), "Das Ziel des inneren Verweises ist unberuehrt.")

    def test_ein_ordnerverweis_wird_mit_unlink_entfernt_wo_rmdir_scheitert(self) -> None:
        """Pruefrunde 03.12.2026: Ein Symlink auf einen Ordner ist ``isdir``; ``os.rmdir`` darauf wirft unter Linux/macOS ``NotADirectoryError``."""
        from unittest import mock
        with mock.patch.object(os.path, "isdir", return_value=True), mock.patch.object(os, "unlink") as unlink, \
                mock.patch.object(os, "rmdir", side_effect=NotADirectoryError("kein Ordner")) as rmdir:
            APP._verweis_oder_datei_entfernen("/x/verweis")
        unlink.assert_called_once_with("/x/verweis")
        rmdir.assert_not_called()

    def test_ein_ordnerverweis_faellt_auf_rmdir_zurueck_wo_unlink_scheitert(self) -> None:
        """Windows: die Junction entfernt ``os.rmdir``."""
        from unittest import mock
        with mock.patch.object(os.path, "isdir", return_value=True), mock.patch.object(os, "unlink", side_effect=PermissionError("verweigert")), \
                mock.patch.object(os, "rmdir") as rmdir:
            APP._verweis_oder_datei_entfernen("C:\\x\\verweis")
        rmdir.assert_called_once_with("C:\\x\\verweis")

    def test_ein_nicht_entfernbarer_unterordner_meldet_ohne_festen_deutschen_text(self) -> None:
        """Pruefrunde 03.12.2026: Die Ausnahme landet im Protokoll; ein fester deutscher Satz (``nicht entfernt: ...``) stuende dort auch auf Englisch."""
        import errno
        from unittest import mock
        echt = os.path.join(self.tmp, "echt")
        unter = os.path.join(echt, "unter")
        os.makedirs(unter)
        with mock.patch.object(APP, "_rmtree_force", return_value=False):
            with self.assertRaises(OSError) as ctx:
                APP._ordner_inhalt_entfernen(echt)
        self.assertEqual(errno.ENOTEMPTY, ctx.exception.errno)
        self.assertEqual(unter, ctx.exception.filename)
        self.assertNotIn("nicht entfernt", str(ctx.exception))
        verweis = self._verweis(echt)
        gui = _gui()
        with mock.patch.object(APP, "_rmtree_force", return_value=False):
            self.assertFalse(gui._altes_ergebnis_entfernen(verweis), "der Aufrufer meldet den Fehler im Protokoll und gibt False zurueck")
        self.assertTrue(any("log.auto.0078" in z for z in gui.protokoll), gui.protokoll)

    def test_die_einbau_sicherung_leert_einen_verweisordner_statt_in_ihn_hineinzukopieren(self) -> None:
        """Pruefrunde 03.12.2026, F-B: ``_rmtree_force`` liefert bei einer Junction ``False`` ohne Ausnahme - die Sicherung blieb bestehen, das
        Protokoll sagte "geloescht", und die Kopie fuehrte alten und neuen Inhalt zusammen."""
        echt = os.path.join(self.tmp, "echt")
        os.makedirs(echt)
        Path(echt, "alt.bin").write_bytes(b"x")
        verweis = self._verweis(echt)
        quelle = os.path.join(self.tmp, "quelle")
        os.makedirs(quelle)

        class _Halt(Exception):
            """Stoppt die Methode nach dem Entfernen - was danach kopiert wird, ist hier nicht gefragt."""

        def _halt(_quelle):
            raise _Halt()

        gui = _gui()
        gui.is_running = True
        gui._hauptfaden_planen = lambda *a, **k: None
        gui._ask_yesno_threadsafe = lambda *a, **k: True
        gui._quellgroesse_ermitteln = _halt
        with self.assertRaises(_Halt):
            gui._ordner_einbau_sicherung(quelle, verweis)
        self.assertEqual([], os.listdir(echt), "Der alte Inhalt hinter dem Verweis ist weg.")
        self.assertTrue(os.path.isdir(verweis), "Der Verweis bleibt, wie er angelegt wurde.")
        self.assertTrue(any("log.altes_ergebnis_geleert" in z for z in gui.protokoll), gui.protokoll)
        self.assertFalse(any("log.auto.0076" in z for z in gui.protokoll), "Keine Behauptung, der Ordner sei geloescht.")

    def test_die_einbau_sicherung_bricht_ab_wenn_etwas_stehen_bleibt(self) -> None:
        sicherung = os.path.join(self.tmp, "sicherung")
        os.makedirs(os.path.join(sicherung, "unter"))
        gui = _gui()
        gui.is_running = True
        gui._hauptfaden_planen = lambda *a, **k: None
        gui._ask_yesno_threadsafe = lambda *a, **k: True
        gui._quellgroesse_ermitteln = lambda _q: (_ for _ in ()).throw(AssertionError("darf nach einem Fehler nicht weitergehen"))
        from unittest import mock
        with mock.patch.object(APP, "_rmtree_force", return_value=False):
            self.assertEqual("", gui._ordner_einbau_sicherung(os.path.join(self.tmp, "quelle"), sicherung))
        self.assertTrue(any("log.auto.0078" in z for z in gui.protokoll), gui.protokoll)

    def test_der_start_eines_laufs_entfernt_ein_altes_ergebnis_nur_ueber_die_gemeinsame_methode(self) -> None:
        """``_launch_task`` (Wege wie ``unpack_to_game_folder``): kein eigenes ``_rmtree_force(output_exists_path, ...)`` mehr, das einen Verweisordner uebersieht."""
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertNotIn("_rmtree_force(output_exists_path", quelle)
        self.assertNotIn("_rmtree_force(sicherung, ignore_errors=False)", quelle)
        self.assertIn("self._altes_ergebnis_entfernen(output_exists_path)", quelle)
        self.assertIn("self._altes_ergebnis_entfernen(sicherung)", quelle)

    def test_eine_datei_wird_mit_remove_entfernt(self) -> None:
        from unittest import mock
        with mock.patch.object(os.path, "isdir", return_value=False), mock.patch.object(os, "remove") as remove:
            APP._verweis_oder_datei_entfernen("/x/datei")
        remove.assert_called_once_with("/x/datei")

    def test_eine_datei_wird_wie_bisher_entfernt(self) -> None:
        datei = os.path.join(self.tmp, "alt.ffpkg")
        Path(datei).write_bytes(b"x")
        gui = _gui()
        self.assertTrue(gui._altes_ergebnis_entfernen(datei))
        self.assertFalse(os.path.exists(datei))
        self.assertTrue(any("log.auto.0077" in z for z in gui.protokoll))


if __name__ == "__main__":
    unittest.main()
