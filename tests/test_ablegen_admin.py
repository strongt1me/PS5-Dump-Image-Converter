# -*- coding: utf-8 -*-
"""Ablage als Administrator (``ablegen_admin``): Zielwahl, Tcl-Liste und das Verhalten ausserhalb von Windows."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import ablegen_admin as ab  # noqa: E402


class _Feld:
    def __init__(self, x, y, b, h):
        self._g = (x, y, b, h)

    def winfo_rootx(self): return self._g[0]
    def winfo_rooty(self): return self._g[1]
    def winfo_width(self): return self._g[2]
    def winfo_height(self): return self._g[3]


class ZielwahlTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = _Feld(0, 0, 100, 20), _Feld(0, 30, 100, 20)
        self.ziele = [(self.a, "quelle"), (self.b, "ziel")]

    def test_der_punkt_im_feld_waehlt_dessen_behandler(self):
        self.assertEqual("ziel", ab.ziel_waehlen((10, 40), self.ziele))
        self.assertEqual("quelle", ab.ziel_waehlen((10, 5), self.ziele))

    def test_ausserhalb_aller_felder_gilt_das_erste(self):
        self.assertEqual("quelle", ab.ziel_waehlen((500, 500), self.ziele))

    def test_ohne_ziele_gibt_es_keinen_behandler(self):
        self.assertIsNone(ab.ziel_waehlen((1, 1), []))

    def test_pfade_mit_leerzeichen_bleiben_beim_zerlegen_heil(self):
        import tkinter as tk
        # Die gemeinsame Wurzel der Testreihe: eine eigene zu zerstoeren nimmt den anderen Tests die Standardwurzel.
        wurzel = tk._default_root or tk.Tk()
        wurzel.withdraw()
        daten = ab.pfade_in_liste(["C:/Mein Spiel", "C:/a"], wurzel.tk)
        self.assertEqual(("C:/Mein Spiel", "C:/a"), tuple(wurzel.tk.splitlist(daten)))

    def test_ausserhalb_von_windows_wird_nichts_eingerichtet(self):
        with mock.patch.object(ab.sys, "platform", "linux"):
            self.assertFalse(ab.installieren(object(), []))


class _Programm:
    """Steht fuer das Programmfenster: Die Behandler sind gebundene Methoden wie im Hauptmodul."""

    def __init__(self, wurzel):
        import tkinter as tk
        self.feld = tk.Entry(wurzel)
        self.feld.pack()
        self.abgelegt: list = []

    def abgelegt_bei(self, ereignis):
        self.abgelegt.append(ereignis.data)


@unittest.skipUnless(sys.platform == "win32", "nur Windows")
class MehrfachEinrichtenTests(unittest.TestCase):
    """Volllauf 01.11.2026 als Administrator: Jeder Programmaufbau auf derselben Wurzel hing eine weitere
    Fensterprozedur vor das Hauptfenster (Absturz in update()) und hielt das vorige Programmfenster fest."""

    def setUp(self):
        import ctypes
        import tkinter as tk
        self.wurzel = tk._default_root or tk.Tk()
        self.wurzel.withdraw()
        self.user32 = ctypes.windll.user32
        self.user32.GetWindowLongPtrW.restype = ctypes.c_void_p
        self.user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        self.user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        self.user32.GetAncestor.restype = ctypes.c_void_p
        self.user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self.assertIsNone(getattr(self.wurzel, "_ablegen_admin_zustand", None), "Anker: noch nichts eingehaengt.")
        self.addCleanup(self._aushaengen)

    def _aushaengen(self):
        # Erst die alten Prozeduren zurueck, dann den Zustand (und damit den Rueckruf) freigeben.
        zustand = getattr(self.wurzel, "_ablegen_admin_zustand", None)
        if zustand is None:
            return
        for hwnd, vorher in zustand["alte"].items():
            self.user32.SetWindowLongPtrW(hwnd, ab.GWL_WNDPROC, vorher)
        del self.wurzel._ablegen_admin_zustand

    def _prozedur_des_hauptfensters(self):
        self.wurzel.update_idletasks()
        innen = self.wurzel.winfo_id()
        return self.user32.GetWindowLongPtrW(self.user32.GetAncestor(innen, ab.GA_ROOT) or innen, ab.GWL_WNDPROC)

    def test_zweimal_einrichten_haengt_eine_prozedur_und_laesst_das_alte_programm_frei(self):
        import gc
        import weakref
        erstes = _Programm(self.wurzel)
        self.assertTrue(ab.installieren(self.wurzel, [(erstes.feld, erstes.abgelegt_bei)]))
        prozedur = self._prozedur_des_hauptfensters()
        spur = weakref.ref(erstes)
        erstes.feld.destroy()
        del erstes
        zweites = _Programm(self.wurzel)
        self.addCleanup(zweites.feld.destroy)
        self.assertTrue(ab.installieren(self.wurzel, [(zweites.feld, zweites.abgelegt_bei)]))
        self.assertEqual(prozedur, self._prozedur_des_hauptfensters(),
                         "Das Hauptfenster bekam eine zweite Prozedur vorgehaengt.")
        gc.collect()
        self.assertIsNone(spur(), "Die Ablage haelt das vorige Programmfenster fest.")
        ziele = ab.lebende_ziele(self.wurzel._ablegen_admin_zustand)
        self.assertEqual([(zweites.feld, zweites.abgelegt_bei)], ziele)
        self.wurzel.update()      # Nachrichten laufen durch die eingehaengte Prozedur, ohne Absturz

    def _hdrop(self, pfad: str):
        """Ein HDROP wie vom Explorer: DROPFILES-Kopf und die Namen als breite Zeichen."""
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        daten = b"".join(zahl.to_bytes(4, "little") for zahl in (20, 3, 3, 0, 1)) + (pfad + "\0\0").encode("utf-16-le")
        griff = kernel32.GlobalAlloc(0x0042, len(daten))
        ctypes.memmove(kernel32.GlobalLock(griff), daten, len(daten))
        kernel32.GlobalUnlock(griff)
        return griff

    def test_eine_abgelegte_datei_kommt_beim_behandler_des_feldes_an(self):
        # Ende zu Ende: WM_DROPFILES ans Feld -> Fensterprozedur reiht ein -> der Abholtakt waehlt das Ziel und ruft es.
        import time
        from ctypes import wintypes
        programm = _Programm(self.wurzel)
        self.addCleanup(programm.feld.destroy)
        self.assertTrue(ab.installieren(self.wurzel, [(programm.feld, programm.abgelegt_bei)]))
        self.addCleanup(ab.aufschub_beenden, self.wurzel)
        self.wurzel.update()
        self.user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.user32.PostMessageW(programm.feld.winfo_id(), ab.WM_DROPFILES, self._hdrop(r"C:\Mein Spiel\Spiel 1.ffpkg"), 0)
        ende = time.monotonic() + 5
        while not programm.abgelegt and time.monotonic() < ende:
            self.wurzel.update()
            time.sleep(0.02)
        self.assertEqual([(r"C:\Mein Spiel\Spiel 1.ffpkg",)], programm.abgelegt)


class ProzedurOhneTkTests(unittest.TestCase):
    """Gemessen am 19.12.2026: Ein Tk-Aufruf in der Fensterprozedur beendet den Prozess (PyEval_RestoreThread, Zustand NULL)."""

    def test_die_fensterprozedur_ruft_nichts_von_tk(self):
        import ast
        baum = ast.parse(Path(ab.__file__).read_text(encoding="utf-8"))
        bauer = next(k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == "_prozedur_bauen")
        prozedur = next(k for k in ast.walk(bauer) if isinstance(k, ast.FunctionDef) and k.name == "_prozedur")
        namen = {k.id for k in ast.walk(prozedur) if isinstance(k, ast.Name)}
        attribute = {k.attr for k in ast.walk(prozedur) if isinstance(k, ast.Attribute)}
        # Zielwahl (Feldgeometrie), Protokoll und die Wurzel gehoeren in den Abholtakt.
        self.assertEqual(set(), namen & {"ziel_waehlen", "lebende_ziele", "logger", "root", "pfade_in_liste", "_aufrufen"})
        self.assertEqual([], sorted(a for a in attribute if a.startswith(("winfo", "after", "tk"))))
        self.assertIn("warteschlange", namen, "Die Prozedur reiht nur ein")
        abholen = next(k for k in ast.walk(bauer) if isinstance(k, ast.FunctionDef) and k.name == "_abholen")
        im_takt = {k.id for k in ast.walk(abholen) if isinstance(k, ast.Name)}
        self.assertLessEqual({"ziel_waehlen", "lebende_ziele", "aufgeschobenes_abholen"}, im_takt)

    def test_installieren_meldet_die_wurzel_zum_aufschub_an(self):
        import ast
        baum = ast.parse(Path(ab.__file__).read_text(encoding="utf-8"))
        einrichten = next(k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == "installieren")
        self.assertIn("aufraeumen_verschieben", {k.id for k in ast.walk(einrichten) if isinstance(k, ast.Name)})


class AufschubTests(unittest.TestCase):
    """Die Finalizer der Tk-Objekte rufen Tcl nicht mehr dort, wo die Speicherbereinigung sie trifft - erst im Abholtakt."""

    def setUp(self):
        import tkinter as tk
        self.tk = tk
        self.wurzel = tk._default_root or tk.Tk()
        self.wurzel.withdraw()
        ab.aufgeschobenes_abholen()
        ab.aufraeumen_verschieben(self.wurzel)
        self.addCleanup(ab.aufschub_beenden, self.wurzel)

    def _gibt_es(self, name: str) -> bool:
        return bool(self.wurzel.tk.getboolean(self.wurzel.tk.call("info", "exists", name)))

    def test_eine_variable_wird_erst_im_takt_aufgeraeumt(self):
        import gc
        variable = self.tk.StringVar(self.wurzel, value="x")
        name = str(variable)
        ring = [variable]
        ring.append(ring)                  # zyklischer Muell, wie ein geschlossenes Fenster ihn hinterlaesst
        del variable, ring
        gc.collect()
        self.assertTrue(self._gibt_es(name), "Der Finalizer hat Tcl schon gerufen")
        self.assertGreaterEqual(ab.aufgeschobenes_abholen(), 1)
        self.assertFalse(self._gibt_es(name))

    def test_ein_bild_wird_erst_im_takt_geloescht(self):
        bild = self.tk.PhotoImage(master=self.wurzel, width=2, height=2)
        name = str(bild)
        del bild
        self.assertIn(name, self.wurzel.tk.splitlist(self.wurzel.tk.call("image", "names")))
        ab.aufgeschobenes_abholen()
        self.assertNotIn(name, self.wurzel.tk.splitlist(self.wurzel.tk.call("image", "names")))

    def test_ein_bild_von_pillow_wird_erst_im_takt_geloescht(self):
        from PIL import Image, ImageTk
        bild = ImageTk.PhotoImage(Image.new("RGB", (2, 2)), master=self.wurzel)
        name = str(bild)
        del bild
        self.assertIn(name, self.wurzel.tk.splitlist(self.wurzel.tk.call("image", "names")))
        ab.aufgeschobenes_abholen()
        self.assertNotIn(name, self.wurzel.tk.splitlist(self.wurzel.tk.call("image", "names")))

    def test_ein_finalizer_im_fremden_faden_ruft_kein_tcl(self):
        import threading
        halter = [self.tk.StringVar(self.wurzel, value="x")]
        name = str(halter[0])
        faden = threading.Thread(target=halter.clear)      # der letzte Verweis faellt im fremden Faden
        faden.start()
        faden.join(5)
        self.assertFalse(faden.is_alive(), "Der Finalizer wartet auf den Hauptfaden")
        self.assertTrue(self._gibt_es(name))
        ab.aufgeschobenes_abholen()
        self.assertFalse(self._gibt_es(name))

    def test_jeder_finalizer_laeuft_genau_einmal(self):
        gerufen = []
        original = ab._Aufschub.originale[self.tk.Variable]
        ersatz = ab._ersatz_bauen(lambda objekt: (gerufen.append(str(objekt)), original(objekt)))
        with mock.patch.object(self.tk.Variable, "__del__", ersatz):
            variable = self.tk.IntVar(self.wurzel, value=1)
            del variable
            self.assertEqual([], gerufen)
            ab.aufgeschobenes_abholen()
            self.assertEqual(1, len(gerufen))
            ab.aufgeschobenes_abholen()
            __import__("gc").collect()
            self.assertEqual(1, len(gerufen), "Nach dem Abholen stirbt das Objekt, ohne noch einmal eingereiht zu werden")

    def test_ohne_angemeldete_wurzel_gilt_der_alte_weg(self):
        ab.aufschub_beenden(self.wurzel)
        variable = self.tk.StringVar(self.wurzel, value="x")
        name = str(variable)
        del variable
        self.assertFalse(self._gibt_es(name), "Ohne Abholtakt muss der Finalizer sofort laufen - sonst bliebe alles liegen")

    def test_zweimal_anmelden_bindet_nur_einmal(self):
        vorher = self.wurzel.bind("<Destroy>")
        ab.aufraeumen_verschieben(self.wurzel)
        ab.aufraeumen_verschieben(self.wurzel)
        self.assertEqual(vorher, self.wurzel.bind("<Destroy>"))
        self.assertIn(id(self.wurzel), ab._Aufschub.wurzeln)

    def test_mit_der_wurzel_endet_der_aufschub(self):
        zweite = self.tk.Tk()
        zweite.withdraw()
        ab.aufraeumen_verschieben(zweite)
        variable = self.tk.StringVar(zweite, value="x")
        del variable                       # wartet in der Schlange
        kennung = id(zweite)
        self.assertIn(kennung, ab._Aufschub.wurzeln)
        zweite.destroy()
        self.assertNotIn(kennung, ab._Aufschub.wurzeln)
        self.assertNotIn(kennung, ab._Aufschub.gebunden)
        self.assertEqual(0, ab.aufgeschobenes_abholen(), "Beim Ende der Wurzel wurde das Wartende ausgefuehrt")


if __name__ == "__main__":
    unittest.main()
