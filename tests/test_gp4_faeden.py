# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Befunde "faeden": Rueckfragen im Lauf und OSFMount beim Abbrechen/Beenden.

* FAEDEN-1  Nur ``Meldung.zeigen`` zaehlte als offene Rueckfrage. Eine Auswahl-Rueckfrage mitten im Lauf ("AMPR EMU einbauen?", Firmware,
  Original/Sicherung, Passwort, Platz) stand zwei Minuten - die Ueberwachung schrieb einen ERROR mit dem Stapel aller Faeden, den Abzug eines
  Aufhaengers, ins Protokoll und in den Diagnosebericht (gemessen am unsichtbaren Desktop).
* FAEDEN-2  ``_force_dismount_all`` hing am Feld ``_active_mount_drive``, das nirgends belegt wurde: Der Zweig, der beim Abbrechen und
  Beenden ein OSFMount-Laufwerk aushaengen sollte, lief nie.
"""
from __future__ import annotations

import ast
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp4_faeden")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import meldungen                      # noqa: E402

#: Die Dialoge, die mitten in einem Lauf aus einem Arbeitsfaden heraus (``_im_hauptfaden``) aufgehen koennen und dann auf den Anwender warten.
DIALOGE = ("_auswahl_dialog", "_ordner_einbau_dialog", "_platz_dialog", "_passwort_dialog", "_archiv_ordner_dialog",
           "_nach_erfolg_auswahl_fenster")

_BAUM: list = []


def _baum() -> ast.Module:
    if not _BAUM:
        _BAUM.append(ast.parse(Path(APP.__file__).read_text(encoding="utf-8")))
    return _BAUM[0]


def _methode(name: str) -> ast.FunctionDef:
    return next(k for k in ast.walk(_baum()) if isinstance(k, ast.FunctionDef) and k.name == name)


def _gui():
    gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
    gui._current_language = "de"
    gui.protokoll = []
    gui._append_to_log = gui.protokoll.append
    gui.is_running = False
    return gui


class OffeneRueckfrageTests(unittest.TestCase):
    def test_zaehler_steigt_und_faellt(self) -> None:
        vorher = meldungen.offene_meldungen()
        with meldungen.offen():
            self.assertEqual(vorher + 1, meldungen.offene_meldungen())
            with meldungen.offen():
                self.assertEqual(vorher + 2, meldungen.offene_meldungen())
            self.assertEqual(vorher + 1, meldungen.offene_meldungen())
        self.assertEqual(vorher, meldungen.offene_meldungen())

    def test_zaehler_faellt_auch_bei_einer_ausnahme(self) -> None:
        vorher = meldungen.offene_meldungen()
        with self.assertRaises(RuntimeError):
            with meldungen.offen():
                raise RuntimeError("Fenster kaputt")
        self.assertEqual(vorher, meldungen.offene_meldungen())

    def test_jeder_dialog_zaehlt_sein_wait_window(self) -> None:
        """Jedes ``wait_window`` dieser Dialoge steht innerhalb von ``with meldungen.offen():`` - sonst waere es wieder ein "Stillstand"."""
        for name in DIALOGE:
            with self.subTest(dialog=name):
                methode = _methode(name)
                eltern: dict = {}
                for knoten in ast.walk(methode):
                    for kind in ast.iter_child_nodes(knoten):
                        eltern[kind] = knoten
                aufrufe = [k for k in ast.walk(methode) if isinstance(k, ast.Call) and getattr(k.func, "attr", "") == "wait_window"]
                self.assertTrue(aufrufe, "%s ruft kein wait_window mehr auf - Liste DIALOGE pruefen" % name)
                for aufruf in aufrufe:
                    knoten, drin = aufruf, False
                    while knoten in eltern:
                        knoten = eltern[knoten]
                        if isinstance(knoten, ast.With) and any(
                                isinstance(i.context_expr, ast.Call) and getattr(i.context_expr.func, "attr", "") == "offen"
                                for i in knoten.items):
                            drin = True
                            break
                    self.assertTrue(drin, "%s: wait_window in Zeile %d steht nicht in meldungen.offen()" % (name, aufruf.lineno))

    def test_stillstandsuhr_schweigt_bei_offener_rueckfrage(self) -> None:
        """Die Ueberwachung der Anzeige (``_stillstand_uhr``) meldet keinen Stillstand, solange eine Rueckfrage offen ist - und ohne sie schon.

        Wirklich ausgefuehrt, mit einer Attrappe als ``self``: Der Stapelabzug (``_stapelabzug_bei_stillstand``) ist der sichtbare Beleg,
        dass die Uhr einen Stillstand meldet (im Bericht eines Anwenders sah er wie ein Absturz aus, 07.10.2026).
        """
        class _Beschriftung:
            def cget(self, _name):
                return "Abschlusspruefung laeuft..."

            def config(self, **_kw):
                pass

        def _uhr(offen: bool) -> list:
            abzuege: list = []
            gui = types.SimpleNamespace(
                status_label=_Beschriftung(), _STILLSTAND_UHR_AB_S=10.0, _uhr_letzter_wert=50.0,
                _uhr_basis="Abschlusspruefung laeuft...", _uhr_seit=0.0,                      # seit Ewigkeiten unveraendert
                _stapelabzug_bei_stillstand=abzuege.append)
            with mock.patch.object(APP.time, "monotonic", return_value=1000.0):
                if offen:
                    with meldungen.offen():
                        APP.PS5ConverterGUI._stillstand_uhr(gui, 50.0)
                else:
                    APP.PS5ConverterGUI._stillstand_uhr(gui, 50.0)
            return abzuege

        self.assertEqual([1000.0], _uhr(offen=False), "Gegenprobe: ohne offene Rueckfrage meldet die Uhr den Stillstand")
        self.assertEqual([], _uhr(offen=True), "mit offener Rueckfrage wartet das Programm auf den Anwender - kein Stillstand")


class OsfmountBeimBeendenTests(unittest.TestCase):
    """FAEDEN-2: Das Register traegt jedes eingehaengte Laufwerk; ``_force_dismount_all`` haengt aus, was dieser Prozess dort noch hat."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_faeden_")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, True))
        self.gui = _gui()
        self.gui._osf_mount_registry_path = lambda: os.path.join(self.tmp, "osf.json")
        self.gui._task_thread = None
        self.aus: list = []

        def aushaengen(buchstabe, osf, **kw):
            self.aus.append((buchstabe, osf, kw))
            return True

        self.gui._safe_dismount_drive = aushaengen
        self._win = mock.patch.object(APP.sys, "platform", "win32")
        self._win.start()
        self.addCleanup(self._win.stop)

    def test_ein_eigenes_laufwerk_wird_beim_beenden_ausgehaengt_und_abgemeldet(self) -> None:
        self.gui._register_osf_mount("X", "C:\\OSF\\osfmount.com", "D:\\Spiel.ffpfsc")
        self.gui._force_dismount_all()
        self.assertEqual(1, len(self.aus))
        buchstabe, osf, kw = self.aus[0]
        self.assertEqual(("X", "C:\\OSF\\osfmount.com"), (buchstabe, osf))
        self.assertTrue(kw.get("nur_osfmount"), "nur OSFMounts eigener Befehl: unter dem Buchstaben kann heute ein USB-Stick liegen")
        self.assertEqual({}, self.gui._load_osf_mount_registry())

    def test_ein_fehlgeschlagenes_aushaengen_laesst_den_eintrag_stehen(self) -> None:
        self.gui._register_osf_mount("X", "osfmount.com", "")
        self.gui._safe_dismount_drive = lambda *_a, **_k: False
        self.gui._force_dismount_all()
        self.assertIn("X", self.gui._load_osf_mount_registry(), "das Aufraeumen beim naechsten Start soll es noch finden")

    def test_laufwerke_anderer_prozesse_bleiben(self) -> None:
        self.gui._register_osf_mount("X", "osfmount.com", "")
        register = self.gui._load_osf_mount_registry()
        register["Y"] = dict(register["X"], drive="Y", pid="1")                      # ein anderer Prozess
        self.gui._save_osf_mount_registry(register)
        self.gui._force_dismount_all()
        self.assertEqual(["X"], [a[0] for a in self.aus])
        self.assertIn("Y", self.gui._load_osf_mount_registry())

    def test_vom_aufgabenfaden_selbst_ausgehaengtes_laufwerk_wird_nicht_nochmal_angefasst(self) -> None:
        self.gui._register_osf_mount("X", "osfmount.com", "")
        arbeiter_fertig = threading.Event()

        def aufgabe() -> None:
            arbeiter_fertig.wait(5)
            self.gui._unregister_osf_mount("X")                                       # sein eigenes ``finally``

        faden = threading.Thread(target=aufgabe)
        self.gui._task_thread = faden
        faden.start()
        timer = threading.Timer(0.2, arbeiter_fertig.set)
        timer.start()
        self.addCleanup(timer.cancel)
        self.gui._force_dismount_all()
        faden.join(5)
        self.assertEqual([], self.aus)

    def test_ein_neuer_lauf_mit_demselben_buchstaben_wird_nicht_angefasst(self) -> None:
        """Waehrend des Wartens auf den alten Aufgabenfaden startet ein neuer Lauf und haengt wieder ``X`` ein."""
        self.gui._register_osf_mount("X", "osfmount.com", "alt.ffpfsc")
        fertig = threading.Event()

        def aufgabe() -> None:
            fertig.wait(5)
            self.gui._unregister_osf_mount("X")
            self.gui._register_osf_mount("X", "osfmount.com", "neu.ffpfsc")           # der neue Lauf, anderer Stempel/Quelle

        faden = threading.Thread(target=aufgabe)
        self.gui._task_thread = faden
        faden.start()
        timer = threading.Timer(0.2, fertig.set)
        timer.start()
        self.addCleanup(timer.cancel)
        self.gui._force_dismount_all()
        faden.join(5)
        self.assertEqual([], self.aus, "der neue Lauf darf nicht unter den Fuessen ausgehaengt werden")
        self.assertEqual("neu.ffpfsc", self.gui._load_osf_mount_registry()["X"]["source"])

    def test_ohne_register_oder_ohne_windows_passiert_nichts(self) -> None:
        self.gui._force_dismount_all()
        self.assertEqual([], self.aus)
        self.gui._register_osf_mount("X", "osfmount.com", "")
        self._win.stop()
        try:
            with mock.patch.object(APP.sys, "platform", "linux"):
                self.gui._force_dismount_all()
        finally:
            self._win.start()
        self.assertEqual([], self.aus)

    def test_das_tote_feld_ist_weg(self) -> None:
        """Kein Code mehr greift auf die beiden Felder zu, die nie belegt wurden (im Docstring darf der Name noch vorkommen)."""
        zugriffe = {k.attr for k in ast.walk(_baum()) if isinstance(k, ast.Attribute)}
        self.assertFalse({"_active_mount_drive", "_active_osf_exe"} & zugriffe)


if __name__ == "__main__":
    unittest.main()
