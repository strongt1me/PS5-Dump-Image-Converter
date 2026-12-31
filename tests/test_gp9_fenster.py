# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 30.12.2026 - Programmfenster und Ablaeufe.

* F1  Strg+B startet und Esc bricht nur ab, wo STARTEN und ABBRECHEN zu sehen sind
* F2  Ein zweiter Start waehrend der Rueckfragen des ersten beginnt nicht
* F3  Die Sammelkonvertierung bearbeitet die Spiele, die beim Start in der Liste standen
* F4  Aufgabe und Werkzeuge arbeiten nicht zugleich an demselben Spielordner
* F5  Waehrend ein Archiv entpackt wird, bleibt eine neu gewaehlte Quelle stehen
* F6  Platte voll und Laufwerk weg stehen in der Fehlermeldung, auch wenn der Platz danach wieder frei ist
* F7  "Gespeichert" steht nur da, wenn es stimmt
* F8  AMPR EMU entfernen und wiederherstellen: ``fakelib`` und ``fakelib2``, und ein Fehlschlag gilt als einer
* F9  Eine ``.pak`` des Spiels ist kein Asset-Pack
* F10 Namen, die Windows kuerzt, werden vor dem Entpacken abgelehnt; das Paket mit falschen Namen im Ergebnis wird nicht geloescht
* F11 Eine Quelle wird je Wechsel nur einmal angesehen, die Mindestbreite eines Fensters nur einmal gemessen
* F12 "Nach Erfolg herunterfahren" wartet auf ein zweites Programmfenster
* F13 param.json wird ohne Sicherung nicht ueberschrieben, ein nicht lesbarer Ordner fehlt nicht still im Index
* F14 Die Firmware-Analyse gilt auch beim Erstellen
* F15 Die Seite "PKG / FPKG" meldet, woran exFAT entpacken und packen arbeiten
* F16 Waehrend des Aufraeumens vor dem Herunterfahren beginnt kein neuer Lauf
* F17 Die Schlusszeile des Entpackers steht in der Sprache des Programms
* F18 "Ergebnis senden" nach vielen Spielen: die Liste laesst sich bis zum letzten Kaestchen rollen
* F19 Esc schliesst die Rueckfragen des Programms wie "Abbrechen"
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp9_fenster")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import abbild_bearbeiten_fenster as bearbeiten  # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as fz           # noqa: E402
from ps5_validator.utils import ps5_backport                 # noqa: E402
from ps5_validator.utils import temp_instanzen               # noqa: E402
from ps5_validator.utils import ufs2_dateisystem             # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

GUI = APP.PS5ConverterGUI


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


class _OhneFenster(unittest.TestCase):
    """Methoden an einem Objekt ohne ``__init__`` - kein Tk."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp9_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.g = GUI.__new__(GUI)
        self.g._t = _t
        self.log: list[str] = []
        self.g._append_to_log = lambda text, *_a, **_k: self.log.append(str(text).strip())
        self.g._load_setting = lambda _name, vorgabe=None: vorgabe
        self.g.root = None
        self.g.is_running = False

    def _datei(self, rel: str, inhalt: bytes = b"x") -> Path:
        pfad = self.t / rel
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(inhalt)
        return pfad

    def _dialoge(self) -> list:
        gezeigt: list = []
        for name in ("showinfo", "showerror", "showwarning"):
            flicken = mock.patch.object(APP.messagebox, name, lambda _titel, text="", _n=name, **_k: gezeigt.append((_n, str(text))))
            flicken.start()
            self.addCleanup(flicken.stop)
        return gezeigt


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class _MitProgramm(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        self.meldungen: list[str] = []
        self.protokoll: list[str] = []
        for ziel, name, ersatz in (
                (self.app, "_append_to_log", lambda text, *_a, **_k: self.protokoll.append(str(text).strip())),
                (APP.messagebox, "showinfo", lambda _titel, text="", **_k: self.meldungen.append(str(text))),
                (APP.messagebox, "showerror", lambda _titel, text="", **_k: self.meldungen.append(str(text))),
                (APP.messagebox, "showwarning", lambda _titel, text="", **_k: self.meldungen.append(str(text)))):
            self._flicken(ziel, name, ersatz)

    def _flicken(self, ziel, name: str, ersatz) -> None:
        flicken = mock.patch.object(ziel, name, ersatz)
        flicken.start()
        self.addCleanup(flicken.stop)


# ------------------------------------------------------------------------------------------------------------- F1
class TastenTests(_MitProgramm):

    def setUp(self) -> None:
        super().setUp()
        self.gestartet: list = []
        self.abgebrochen: list = []
        self._flicken(self.app, "_launch_task", lambda: self.gestartet.append(1))
        self._flicken(self.app, "_kill_task", lambda: self.abgebrochen.append(1))
        self._flicken(self.app, "_ansicht_ist_konsole", lambda: self.konsole)
        self.konsole = False
        self.app.current_mode.set("pack_folder")
        self.addCleanup(self.app.run_btn.configure, state=str(self.app.run_btn["state"]))
        self.addCleanup(self.app.abort_btn.configure, state=str(self.app.abort_btn["state"]))
        self.app.run_btn.configure(state=tk.NORMAL)
        self.app.abort_btn.configure(state=tk.NORMAL)

    @staticmethod
    def _ereignis(widget):
        return types.SimpleNamespace(widget=widget)

    def test_im_hauptfenster_wirken_beide(self) -> None:
        self.app._on_shortcut_start(self._ereignis(self.app.run_btn))
        self.app._on_shortcut_escape(self._ereignis(self.app.run_btn))
        self.app._on_shortcut_start()
        self.assertEqual(([1, 1], [1]), (self.gestartet, self.abgebrochen))

    def test_aus_einem_anderen_fenster_startet_nichts(self) -> None:
        fenster = tk.Toplevel(_WURZEL)
        self.addCleanup(fenster.destroy)
        fenster.withdraw()
        knopf = tk.Button(fenster)
        for widget in (fenster, knopf, "schon zerstoert"):
            self.app._on_shortcut_start(self._ereignis(widget))
        self.assertEqual([], self.gestartet)

    def test_in_der_ansicht_konsole_und_auf_der_seite_pkg_startet_nichts(self) -> None:
        self.konsole = True
        self.app._on_shortcut_start(self._ereignis(self.app.run_btn))
        self.app._on_shortcut_escape(self._ereignis(self.app.run_btn))
        self.konsole = False
        self.app.current_mode.set("pkg_fpkg")
        self.app._on_shortcut_start(self._ereignis(self.app.run_btn))
        self.app.current_mode.set("pack_folder")
        self.assertEqual(([], []), (self.gestartet, self.abgebrochen))


# ------------------------------------------------------------------------------------------------------------- F2, F3
class StartTests(_OhneFenster):

    def test_ein_zweiter_start_waehrend_der_rueckfragen_beginnt_nicht(self) -> None:
        g, starts = self.g, []
        g._wartefenster_vorholen = lambda: False

        def _aufgabe(selbst, tief=False) -> None:
            starts.append(tief)
            if not tief:
                gebaut(selbst, True)                    # Strg+B im Fenster der Rueckfrage

        gebaut = APP._nur_ein_start(_aufgabe)
        gebaut(g)
        self.assertEqual([False], starts)
        gebaut(g, True)
        self.assertEqual([False, True], starts, "Danach laesst sich nichts mehr starten.")

    def test_auch_nach_einem_fehler_laesst_sich_wieder_starten(self) -> None:
        self.g._wartefenster_vorholen = lambda: False

        def _kaputt(_selbst) -> None:
            raise ValueError("x")

        for _ in range(2):
            with self.assertRaises(ValueError):
                APP._nur_ein_start(_kaputt)(self.g)

    def test_solange_nur_ein_hinweis_offen_steht_kommt_die_uebergabe_von_seite_7_durch(self) -> None:
        """Seite 7 wurde fertig, waehrend STARTEN "Seite 7 entpackt gerade ..." zeigte: abgewiesen, das entpackte Paket war weg."""
        for lage in ("seite7", "laeuft"):
            with self.subTest(lage=lage):
                stand: dict = {"laeuft": lage == "laeuft"}
                self.g._wartefenster_vorholen = lambda: False
                self.g._vorgang_laeuft_noch = lambda _s=stand: _s["laeuft"]
                self.g._seite7_braucht_aufgabe_1 = lambda: True
                self.g._seite7_uebergibt = False
                self.g._lauf_sammelliste = None
                erreicht: list = []
                gefragt = mock.Mock(return_value=True)      # die Uebergabe selbst wird nicht nach Seite 7 gefragt

                def _hinweis(*_a, _s=stand, _e=erreicht, _g=gefragt, **_k) -> None:
                    if _s.get("offen"):
                        return
                    _s.update(offen=True, laeuft=False)
                    self.g._seite7_uebergibt = True
                    self.g._seite7_braucht_aufgabe_1 = _g
                    self.g.__class__ = type("G", (GUI,), {"_interner_faden": property(lambda _g: None, lambda _g, _w: _e.append(1) or 1 / 0)})
                    try:
                        self.g._launch_task()
                    except ZeroDivisionError:
                        pass                           # so weit genuegt es: Der Start ist an den Sperren vorbei
                    finally:
                        self.g.__class__ = GUI
                        self.g._seite7_uebergibt = False

                with mock.patch.object(APP.messagebox, "showinfo", _hinweis):
                    self.g._launch_task()
                self.assertEqual([1], erreicht)
                gefragt.assert_not_called()
                self.assertFalse(self.g._start_laeuft)

    def test_starten_ist_so_geschuetzt(self) -> None:
        self.assertTrue(hasattr(GUI._launch_task, "__wrapped__"))
        self.g._start_laeuft = True
        geholt: list = []
        self.g._wartefenster_vorholen = lambda: geholt.append(1)
        self.assertIsNone(self.g._launch_task())        # sonst flog hier ein AttributeError
        self.assertEqual([1], geholt)

    def test_der_lauf_behaelt_seine_liste(self) -> None:
        self.g._batch_sources = ["A", "B"]
        self.assertEqual(["A", "B"], self.g._sammelliste_des_laufs())
        self.g._lauf_sammelliste = ["A", "B"]
        self.g._batch_sources = ["C"]                   # der Anwender waehlt schon die naechsten
        self.assertEqual(["A", "B"], self.g._sammelliste_des_laufs())
        self.g._lauf_sammelliste = None
        self.assertEqual(["C"], self.g._sammelliste_des_laufs())

    def test_die_frage_nach_dem_loeschen_nennt_die_spiele_dieses_laufs(self) -> None:
        self.g._lauf_sammelliste, self.g._batch_sources = ["C:/A.exfat"], ["C:/C.exfat"]
        gefragt: list = []
        with mock.patch.object(APP.messagebox, "askyesnocancel", lambda _titel, text, **_k: gefragt.append(text)):
            self.g._quelle_loeschen_bestaetigen("batch_convert", "C:/C.exfat")
        self.assertIn("C:/A.exfat", gefragt[0])
        self.assertNotIn("C:/C.exfat", gefragt[0])

    def test_der_faden_liest_die_liste_nicht_mehr_aus_dem_fenster(self) -> None:
        """Die Aufgabe selbst: Was erst nach dem Start in die Auswahl kam, wird nicht umgewandelt."""
        haupt = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        stelle = haupt.index('"""Dispatch f\u00fcr die neuen flexiblen Aufgaben')
        self.assertIn('if mode == "batch_convert":\n            sources = self._sammelliste_des_laufs()\n', haupt[stelle:stelle + 400])


# ------------------------------------------------------------------------------------------------------------- F4
class OrdnersperreTests(_OhneFenster):

    def setUp(self) -> None:
        super().setUp()
        self.g._aufgabe7_bereiche = lambda: []
        self.halt = threading.Event()
        self.faden = threading.Thread(target=self.halt.wait, args=(20,), daemon=True)
        self.addCleanup(self.halt.set)
        self.spiel = str(self.t / "Spiel")

    def test_ein_werkzeug_sperrt_seinen_ordner_bis_es_fertig_ist(self) -> None:
        g, gezeigt = self.g, self._dialoge()
        g._werkzeug_orte_merken(self.faden, schreibt=[self.spiel], liest=[""])
        self.faden.start()
        for pfad, erwartet in ((self.spiel, True), (os.path.join(self.spiel, "sce_sys"), True), (str(self.t), True),
                               (str(self.t / "Spiel 2"), False)):
            with self.subTest(pfad=pfad):
                self.assertEqual(erwartet, g._werkzeug_arbeitet_an(pfad))
        self.assertTrue(g._ordner_in_arbeit_melden(self.spiel))
        self.assertEqual([("showinfo", _t("dialog.msg.ordner_in_arbeit", pfad=self.spiel))], gezeigt)
        self.halt.set()
        self.faden.join(5)
        self.assertFalse(g._ordner_in_arbeit_melden(self.spiel))
        self.assertEqual(1, len(gezeigt))

    def test_wer_nur_liest_haelt_die_aufgabe_nicht_auf(self) -> None:
        self.g._werkzeug_orte_merken(self.faden, liest=[self.spiel])
        self.faden.start()
        self.assertTrue(self.g._werkzeug_arbeitet_an(self.spiel))
        self.assertFalse(self.g._werkzeug_arbeitet_an(self.spiel, nur_schreibend=True))

    def test_die_laufende_aufgabe_sperrt_ihre_quellen(self) -> None:
        g, gezeigt = self.g, self._dialoge()
        g.is_running, g._lauf_quelle = True, ""
        g._lauf_sammelliste, g._batch_sources = [self.spiel], []
        self.assertTrue(g._ordner_in_arbeit_melden(self.spiel), "BACKPORT liefe neben der Aufgabe, die den Ordner liest.")
        g.is_running = False
        self.assertFalse(g._ordner_in_arbeit_melden(self.spiel))
        self.assertEqual(1, len(gezeigt))

    def test_jedes_werkzeug_das_in_einen_spielordner_schreibt_fragt_und_meldet_sich(self) -> None:
        """Ein neues Werkzeug mit einem dieser Faeden ohne Eintrag faellt hier auf."""
        haupt = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        for name in ("backport-einbau", "backport-ordner", "ampr-index-bauen", "asset-pack-werkzeug"):
            with self.subTest(faden=name):
                stellen = [i for i in range(len(haupt)) if haupt.startswith('name="%s")' % name, i)]
                self.assertTrue(stellen)
                for stelle in stellen:
                    self.assertIn("_werkzeug_orte_merken(faden", haupt[stelle:stelle + 700])


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class AssetPackFensterTests(_MitProgramm):
    """Gesperrt ist der Ordner, in den das Werkzeug schreibt - nicht der, den es nur liest."""

    def setUp(self) -> None:
        super().setUp()
        import test_asset_pack_werkzeug as vorlage
        self.f = vorlage.FertigerOrdnerTests("test_ohne_manifest_keiner")
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.spiel, self.neu = str(self.f.app0), os.path.join(str(self.f.wurzel), "neu")
        self.halt = threading.Event()
        self.addCleanup(self._schluss)

    def _schluss(self) -> None:
        self.halt.set()
        for faden in getattr(self.app, "_asset_pack_faeden", []):
            faden.join(10)
        fenster = getattr(self.app, "_asset_pack_win", None)
        if fenster is not None and fenster.winfo_exists():
            fenster.destroy()
        self.app._asset_pack_win = None
        self.app.is_running, self.app._lauf_quelle = False, ""

    def _knopf(self, schluessel: str):
        def _alle(widget):
            for kind in widget.winfo_children():
                yield kind
                yield from _alle(kind)
        for widget in _alle(self.app._asset_pack_win):
            try:
                if str(widget.cget("text")) == self.app._t(schluessel) and hasattr(widget, "invoke"):
                    return widget
            except tk.TclError:
                pass
        raise AssertionError(schluessel)

    def _bis(self, bedingung) -> bool:
        """In der Ereignisschleife: Der Faden des Werkzeugs meldet sich mit ``after`` und braucht sie."""
        ende = time.monotonic() + 10

        def _takt() -> None:
            if bedingung() or time.monotonic() > ende:
                _WURZEL.quit()
            else:
                _WURZEL.after(20, _takt)
        _WURZEL.after(20, _takt)
        _WURZEL.mainloop()
        return bool(bedingung())

    def _warten(self) -> None:
        self.assertTrue(self._bis(lambda: str(self._knopf("assetpack_tool.check_button").cget("state")) != "disabled"))

    def test_in_einen_neuen_ordner_ist_der_neue_gesperrt(self) -> None:
        begonnen = threading.Event()

        def _langsam(_ordner, ziel, **_k):
            os.makedirs(ziel, exist_ok=True)
            begonnen.set()
            self.halt.wait(10)
            return {"files": 1, "bytes": 1, "kopiert": 0}

        self._flicken(APP.ampr_assetpakete, "entpacken_in_neuen_ordner", _langsam)
        self._flicken(APP.messagebox, "askyesnocancel", lambda *_a, **_k: True)
        self._flicken(APP.filedialog, "askdirectory", lambda **_k: self.neu)
        self.app._show_asset_pack_werkzeug(self.spiel)
        self._warten()
        self._knopf("assetpack_tool.unpack_button").invoke()
        self.assertTrue(self._bis(begonnen.is_set), self.meldungen)
        self.assertTrue(self.app._werkzeug_arbeitet_an(self.neu, nur_schreibend=True), "STARTEN liefe auf dem halben Ordner.")
        self.assertFalse(self.app._werkzeug_arbeitet_an(self.spiel, nur_schreibend=True), "Der Spielordner wird nur gelesen.")
        self._flicken(self.app, "task_final_output_path", self.spiel)
        self.assertFalse(self.app._ordner_in_arbeit_melden(self.spiel, nur_lesen=True))
        self.app.is_running = True
        self.assertTrue(self.app._ordner_in_arbeit_melden(self.spiel, nur_lesen=True), "Die Aufgabe legt dort gerade ihr Ergebnis ab.")
        self.app.is_running = False
        self.assertTrue(self.app._werkzeug_arbeitet_an(self.spiel), "BACKPORT darf ihn trotzdem nicht aendern.")

    def test_das_waehlen_eines_ordners_den_die_aufgabe_nur_liest_geht(self) -> None:
        self.app.is_running, self.app._lauf_quelle = True, self.spiel
        gelesen: list = []
        echt = APP.ampr_assetpakete.ordner_befund
        self._flicken(APP.ampr_assetpakete, "ordner_befund", lambda *a, **k: gelesen.append(a[0]) or echt(*a, **k))
        self.app._show_asset_pack_werkzeug(self.spiel)
        self._warten()
        self.assertEqual([], self.meldungen)
        self.assertEqual([os.path.normpath(self.spiel)], gelesen)
        self._flicken(self.app, "_werkzeug_arbeitet_an", lambda _pfad, nur_schreibend=False: nur_schreibend)
        self._knopf("assetpack_tool.check_button").invoke()
        self.assertEqual(1, len(self.meldungen), "Waehrend ein anderes Werkzeug hineinschreibt, wird auch nicht gelesen.")


# ------------------------------------------------------------------------------------------------------------- F5
class ArchivTests(_MitProgramm):

    def setUp(self) -> None:
        super().setUp()
        self.vorher = (self.app.source_path.get(), list(getattr(self.app, "_batch_sources", None) or []))
        self.addCleanup(self.app.source_path.set, self.vorher[0])
        self._flicken(self.app, "_validate_source_path", lambda _pfad, _modus: "")
        self._flicken(APP.archiv_quelle, "hat_spiel", lambda _pfad: True)
        self._flicken(self.app, "_remember_source_dialog_path", lambda _pfad: None)
        self.app._archiv_quelle_vorher = "D:/davor"
        self.app._batch_sources = []
        self.app.source_path.set("D:/spiel.zip")
        self.app._archiv_stand = ("D:/spiel.zip", [])

    def test_ohne_neue_wahl_steht_danach_der_spielordner_da(self) -> None:
        self.app._archiv_fertig("D:/spiel.zip", "D:/entpackt/Spiel", "")
        self.assertEqual("D:/entpackt/Spiel", self.app.source_path.get())

    def test_eine_neue_wahl_bleibt_und_der_ordner_wird_genannt(self) -> None:
        self.app.source_path.set("D:/anderes")
        self.app._batch_sources = ["D:/anderes", "D:/noch eins"]
        self.app._archiv_fertig("D:/spiel.zip", "D:/entpackt/Spiel", "")
        self.assertEqual("D:/anderes", self.app.source_path.get())
        self.assertEqual(["D:/anderes", "D:/noch eins"], self.app._batch_sources)
        self.assertTrue(any("D:/entpackt/Spiel" in zeile for zeile in self.protokoll))

    def test_ein_blick_auf_eine_andere_aufgabe_ist_keine_neue_wahl(self) -> None:
        self.app.source_path.set("")                     # der Wechsel hat das Archiv aus dem Feld genommen
        self.app._archiv_fertig("D:/spiel.zip", "D:/entpackt/Spiel", "")
        self.assertEqual("D:/entpackt/Spiel", self.app.source_path.get())
        self.app._archiv_quelle_vorher = "D:/davor"
        self.app.source_path.set("")
        self.app._archiv_fertig("D:/spiel.zip", "", "kaputt")
        self.assertEqual("D:/davor", self.app.source_path.get())

    def test_eine_alte_sammelliste_macht_das_leere_feld_nicht_zur_wahl(self) -> None:
        alt = ["D:/a", "D:/b"]                           # aus Aufgabe 5; der Wechsel von dort weg laesst sie liegen
        self.app._batch_sources = list(alt)
        self.app._archiv_stand = ("D:/spiel.zip", list(alt))
        self.app.source_path.set("")
        self.app._archiv_fertig("D:/spiel.zip", "D:/entpackt/Spiel", "")
        self.assertEqual("D:/entpackt/Spiel", self.app.source_path.get())

    def test_auch_ein_fehlschlag_nimmt_sie_nicht_weg(self) -> None:
        self.app.source_path.set("D:/anderes")
        self.app._archiv_fertig("D:/spiel.zip", "", "kaputt")
        self.assertEqual("D:/anderes", self.app.source_path.get())
        self.app._archiv_quelle_vorher = "D:/davor"
        self.app.source_path.set("D:/spiel.zip")
        self.app._archiv_fertig("D:/spiel.zip", "", "kaputt")
        self.assertEqual("D:/davor", self.app.source_path.get())


class BearbeitenFormatTests(_MitProgramm):
    """Nach dem internen Lauf von "Abbild bearbeiten", am echten Fenster: Der Aufgabenwechsel fuellt die Formatliste neu."""

    def setUp(self) -> None:
        super().setUp()
        self.ordner = tempfile.mkdtemp(prefix="gp9_bearb_")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.spiel = os.path.join(self.ordner, "Spiel")
        os.makedirs(self.spiel)
        self.bild = os.path.join(self.ordner, "bild.ffpfsc")
        Path(self.bild).write_bytes(bytes(4096))
        self.frei = threading.Event()
        self.addCleanup(self.frei.set)

        def _start() -> None:
            self.app._task_thread = threading.Thread(target=self.frei.wait, args=(10,), daemon=True)
            self.app._task_thread.start()

        self._flicken(self.app, "_launch_task", _start)
        self._flicken(self.app, "_vorgang_laeuft_noch", lambda: False)
        self._flicken(self.app, "_on_source_path_changed", lambda *_a, **_k: None)
        self._flicken(bearbeiten, "TAKT_MS", 20)
        for var in (self.app.source_path, self.app.dest_path, self.app.current_mode, self.app.target_format):
            self.addCleanup(var.set, var.get())
        self.addCleanup(setattr, self.app, "_task_thread", getattr(self.app, "_task_thread", None))

    def _lauf(self, waehrend) -> str:
        self.app._batch_sources = []
        self.app._set_mode_from_sidebar("pack_folder")
        self.app.source_path.set(self.spiel)
        self.app.dest_path.set(self.ordner)
        self._waehlen("ffpkg")
        self.frei.clear()
        fertig: list = []
        self.assertTrue(bearbeiten.aufgabe_starten(self.app, self.bild, self.ordner, "folder", lambda *_a: fertig.append(1)))
        waehrend()
        self.frei.set()
        ende = time.monotonic() + 10
        while not fertig and time.monotonic() < ende:
            _WURZEL.update()
            time.sleep(0.01)
        self.assertEqual([1], fertig)
        return self.app._get_selected_target_type()

    def _waehlen(self, schluessel: str) -> None:
        """Wie ein Klick in der Liste."""
        self.app.target_format.set(self.app._zielformat_label(schluessel, self.app.current_mode.get(), self.app.source_path.get()))
        self.app._format_vom_anwender()

    def test_ohne_eingriff_und_nach_einem_klick_auf_die_alte_aufgabe_steht_das_alte_format_da(self) -> None:
        for waehrend in (lambda: None, lambda: self.app._set_mode_from_sidebar("pack_folder")):
            self.assertEqual("ffpkg", self._lauf(waehrend))
            self.assertEqual(("pack_folder", self.spiel), (self.app.current_mode.get(), self.app.source_path.get()))

    def test_ein_waehrend_des_laufs_gewaehltes_format_bleibt(self) -> None:
        def _andere(aufgabe: str, fmt: str) -> None:
            self.app._set_mode_from_sidebar(aufgabe)
            self._waehlen(fmt)

        for aufgabe, fmt in (("ffpkg_to_ffpfsc", "ffpkg"), ("pack_file", "exfat"), ("pack_folder", "exfat")):
            with self.subTest(aufgabe=aufgabe):
                self.assertEqual(fmt, self._lauf(lambda a=aufgabe, f=fmt: _andere(a, f)))
                self.assertEqual(aufgabe, self.app.current_mode.get())


# ------------------------------------------------------------------------------------------------------------- F6
class FehlergrundTests(_OhneFenster):

    def test_erkannt_wird_die_nummer_nicht_der_wortlaut(self) -> None:
        for text, art in (("[Errno 28] No space left on device: 'x'", "platte_voll"),
                          ("[WinError 112] Es steht nicht genug Speicherplatz auf dem Datentraeger zur Verfuegung", "platte_voll"),
                          ("OSError: [WinError 59] Unerwarteter Netzwerkfehler", "laufwerk_weg"),
                          ("[Errno 5] Input/output error", "laufwerk_weg"),
                          ("[Errno 2] No such file or directory", ""), ("[WinError 1120] x", ""), ("Error 28", ""), ("", "")):
            with self.subTest(text=text):
                self.assertEqual(art, APP._datentraegerfehler(text))

    def test_er_steht_in_der_meldung_auch_wenn_der_platz_wieder_frei_ist(self) -> None:
        self.g._letzter_mkpfs_exitcode = None
        self.g._lauf_datentraegerfehler = "platte_voll"
        self.assertIn("fehlergrund.platte_voll", self.g._fehlergrund_ermitteln(None))
        self.g._lauf_datentraegerfehler = ""
        self.assertNotIn("fehlergrund.platte_voll", self.g._fehlergrund_ermitteln(None))
        self.g._mkpfs_letzte_zeilen = ["compressing 12 %", "[Errno 28] No space left on device"]
        self.assertIn("fehlergrund.platte_voll", self.g._fehlergrund_ermitteln(None))


# ------------------------------------------------------------------------------------------------------------- F7
class EinstellungenTests(_OhneFenster):

    def setUp(self) -> None:
        super().setUp()
        self.datei = self.t / "paths.json"
        self.g._get_config_path = lambda: str(self.datei)

    def test_die_rueckgabe_sagt_ob_es_in_der_datei_steht(self) -> None:
        self.assertIs(True, self.g._save_setting("a", 1))
        self.assertEqual("", self.g._einstellungen_grund)
        vorher = self.datei.read_bytes()
        with mock.patch.object(APP.einstellungen, "vorhandenes_lesen", return_value=None):          # da, aber gesperrt
            self.assertIs(False, self.g._save_setting("a", 2))
        self.assertIn("einstellungen.nicht_lesbar", self.g._einstellungen_grund)
        self.assertEqual(vorher, self.datei.read_bytes(), "Eine nicht lesbare Datei wird nicht ueberschrieben.")

    def test_ein_schreibfehler_ebenso(self) -> None:
        with mock.patch.object(APP.os, "replace", side_effect=PermissionError(13, "gesperrt")):
            self.assertIs(False, self.g._save_setting("a", 1))
        self.assertIn("gesperrt", self.g._einstellungen_grund)


# ------------------------------------------------------------------------------------------------------------- F8
class AmprBibliothekTests(_OhneFenster):

    LIB = "libSceAmpr.sprx"

    def _sperren(self, *namen: str):
        """``unlink`` und ``copy2`` scheitern fuer diese Dateien (``ordner/name``)."""
        weg, kopieren = Path.unlink, APP.shutil.copy2

        def unlink(pfad, *a, **k):
            if "%s/%s" % (pfad.parent.name, pfad.name) in namen:
                raise PermissionError(13, "gesperrt", str(pfad))
            return weg(pfad, *a, **k)

        def copy2(von, nach, *a, **k):
            if "%s/%s" % (Path(nach).parent.name, Path(nach).name) in namen:
                raise PermissionError(13, "gesperrt", str(nach))
            return kopieren(von, nach, *a, **k)
        for ziel, name, ersatz in ((Path, "unlink", unlink), (APP.shutil, "copy2", copy2)):
            flicken = mock.patch.object(ziel, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)

    def test_entfernt_wird_aus_beiden_ordnern(self) -> None:
        dateien = [self._datei("%s/%s" % (o, n)) for o in ("fakelib", "fakelib2") for n in (self.LIB, self.LIB + ".orig")]
        self.assertEqual("removed", self.g._ampr_remove_library(str(self.t), self.LIB))
        self.assertEqual([], [d for d in dateien if d.exists()])
        self.assertEqual("nothing", self.g._ampr_remove_library(str(self.t), self.LIB))

    def test_was_liegen_bleibt_ist_ein_fehlschlag(self) -> None:
        self._datei("fakelib/" + self.LIB)
        self._datei("fakelib2/" + self.LIB)
        self._sperren("fakelib2/" + self.LIB)
        self.assertEqual("failed", self.g._ampr_remove_library(str(self.t), self.LIB))
        self.assertTrue(any("ampr_remove_failed" in z and "fakelib2/" in z for z in self.log), self.log)
        self.assertFalse(any("ampr_removed" in z for z in self.log), "Es hiess trotzdem 'entfernt'.")

    def test_scheitert_eine_von_zwei_sicherungen_ist_es_ein_fehlschlag(self) -> None:
        for ordner in ("fakelib", "fakelib2"):
            self._datei("%s/%s" % (ordner, self.LIB), b"EMU")
            self._datei("%s/%s.orig" % (ordner, self.LIB), b"ORIGINAL")
        self._sperren("fakelib2/" + self.LIB)
        self.assertEqual("failed", self.g._ampr_restore_library(str(self.t), self.LIB))
        self.assertEqual(b"ORIGINAL", (self.t / "fakelib" / self.LIB).read_bytes())
        self.assertTrue((self.t / "fakelib2" / (self.LIB + ".orig")).is_file(), "Die einzige Kopie des Originals ist weg.")
        self.assertTrue(any("ampr_restore_failed" in z and "fakelib2/" in z for z in self.log), self.log)

    def test_eingebaut_ist_auch_was_in_fakelib2_liegt(self) -> None:
        self._datei("fakelib2/" + self.LIB, b"EMU")
        self.g._ampr_file_sha256 = lambda _p: "abc"
        self.assertIn(self.LIB, self.g._ampr_identify_installed(str(self.t), []))


# ------------------------------------------------------------------------------------------------------------- F9
class PakDesSpielsTests(_OhneFenster):

    def test_ein_spiel_mit_eigener_pak_gilt_nicht_als_gepackt(self) -> None:
        self._datei("eboot.bin")
        self._datei("re_chunk_000.pak", b"KPKA")
        self.g._tk_wert = lambda _name, vorgabe=None: vorgabe
        self.g._assetpack_gewaehlt = lambda: False
        self.assertIs(False, self.g._ampr_asset_pack_vorhanden(str(self.t)))
        self.assertEqual([], self.g._fruehere_einbauten(str(self.t)))
        self.assertTrue(self.g._ampr_index_neubau_erlaubt(str(self.t)), "AMPR EMU kaeme ohne ampr_emu.index ins Abbild.")

    def test_ein_echtes_asset_pack_wird_weiter_erkannt(self) -> None:
        for name in ("ampr_assets.index", "ampr_assets-000.pak", "ampr_zstd-000.pak"):
            with self.subTest(name=name):
                pfad = self._datei(name)
                self.assertIs(True, self.g._ampr_asset_pack_vorhanden(str(self.t)))
                pfad.unlink()


# ------------------------------------------------------------------------------------------------------------- F10
class NamenTests(_OhneFenster):

    def _ablehnen(self, pfade: list) -> bool:
        self.g._extract_embedded_mkpfs = lambda: ""
        with mock.patch.object(GUI, "_exfat_pfade", staticmethod(lambda _p: pfade)), \
                mock.patch.object(ufs2_dateisystem, "unter_windows", return_value=True):
            return self.g._exfat_namen_vorab_ablehnen(self.t / "a.exfat")

    def test_abgelehnt_mit_dem_richtigen_grund(self) -> None:
        self.assertTrue(self._ablehnen(["eboot.bin", "data./x.bin"]))
        self.assertIn("ufs2_extract.names_unsafe", self.log[-1])
        self.assertIn("data./x.bin", self.log[-1])
        self.assertTrue(self.g._exfat_namen_abgelehnt)
        self.assertTrue(self._ablehnen(["a.bin", "A.BIN"]))
        self.assertIn("ufs2_extract.names_collide", self.log[-1])

    def test_gewoehnliche_namen_gehen_durch(self) -> None:
        self.assertFalse(self._ablehnen(["eboot.bin", "data/.x", "a b/c.bin"]))
        self.assertEqual([], self.log)

    def test_mit_falschen_namen_im_ergebnis_bleibt_das_paket_liegen(self) -> None:
        paket = str(self._datei("spiel.pkg"))
        self.assertEqual("", self.g._quelle_loeschen_sperre(paket, str(self.t / "Spiel")))
        self.g._ergebnis_warnung_merken(paket, True)
        self.assertEqual("ergebnis_warnung", self.g._quelle_loeschen_sperre(paket, str(self.t / "Spiel")))
        self.g._ergebnis_warnung_merken(paket, False)
        self.assertEqual("", self.g._quelle_loeschen_sperre(paket, str(self.t / "Spiel")))

    def test_leere_ordner_die_fehlen_werden_stehen_im_protokoll(self) -> None:
        self.g._leere_ordner_melden(["eboot.bin", "data/a.bin"], ["data", "leer1", "leer2", "leer3", "leer4"])
        self.assertEqual([_t("log.leere_ordner_fehlen", n=4, beispiele="leer1, leer2, leer3")], self.log)
        self.log.clear()
        self.g._leere_ordner_melden(["data/a.bin"], ["data"])
        self.assertEqual([], self.log)


# ------------------------------------------------------------------------------------------------------------- F11
class NurEinmalTests(_MitProgramm):

    def test_eine_quelle_wird_je_wechsel_nur_einmal_angesehen(self) -> None:
        gesehen: list = []
        echt = GUI._detect_source_type_lesen
        self._flicken(GUI, "_detect_source_type_lesen", staticmethod(lambda pfad: gesehen.append(pfad) or echt(pfad)))
        with tempfile.TemporaryDirectory(prefix="gp9_quelle_", ignore_cleanup_errors=True) as ordner:
            bild = str(Path(ordner, "Spiel.ffpfsc"))
            Path(bild).write_bytes(b"x" * 5000)
            self.addCleanup(self.app._set_mode_from_sidebar, str(self.app.current_mode.get()))
            self.addCleanup(self.app.source_path.set, self.app.source_path.get())
            self.app._set_mode_from_sidebar("universal_convert")
            gesehen.clear()
            self.app.source_path.set(bild)
            self.app._on_source_path_changed()
            self.assertIn(gesehen.count(bild), (1, 2), "je Durchlauf einmal - vorher viermal")
            gesehen.clear()
            self.app._set_mode_from_sidebar("unpack_to_exfat")
            self.assertEqual(1, gesehen.count(bild), "ebenso bei einem Wechsel der Aufgabe")
            gesehen.clear()
            self.assertEqual(self.app._detect_source_type(bild), self.app._detect_source_type(bild))
            self.assertEqual(2, gesehen.count(bild), "Ausserhalb eines Wechsels wird jedes Mal frisch nachgesehen.")

    def test_die_mindestbreite_wird_je_fenster_nur_einmal_gemessen(self) -> None:
        self.app.__dict__.pop("_mindestbreiten", None)
        breiten, aufwand = [], []
        for _ in range(2):
            fenster = tk.Toplevel(_WURZEL)
            fenster.withdraw()
            fenster.title("gp9 Mindestbreite")
            fenster.minsize(50, 40)
            inhalt = tk.Frame(fenster)
            inhalt.pack()
            etikett = tk.Label(inhalt, text="x" * 30, wraplength=300)
            etikett.pack()
            umbrueche: list = []
            echt = etikett.configure
            etikett.configure = lambda *a, _e=echt, _u=umbrueche, **k: (_u.append(k), _e(*a, **k))[1]
            self.app._mindestbreite_nach_inhalt(fenster, inhalt)
            breiten.append(fenster.minsize())
            aufwand.append(len(umbrueche))
            fenster.destroy()
        self.assertEqual(breiten[0], breiten[1])
        self.assertGreater(breiten[0][0], 50)
        self.assertEqual([2, 0], aufwand)


# ------------------------------------------------------------------------------------------------------------- F12
class ZweitesFensterTests(_MitProgramm):

    def setUp(self) -> None:
        super().setUp()
        self.fremd = True
        self._flicken(temp_instanzen, "fremde_arbeit", lambda _ordner: self.fremd)
        self.countdowns: list = []
        self._flicken(self.app, "_start_shutdown_countdown", lambda: self.countdowns.append(1))
        self._flicken(self.app, "_shutdown_after_success_enabled", lambda: True)
        self._flicken(GUI, "_SHUTDOWN_NACHSEHEN_MS", 30)
        for name, wert in (("_last_task_ok", True), ("is_running", False), ("_shutdown_pending", False), ("_shutdown_wartet", False)):
            alt = getattr(self.app, name, False)
            setattr(self.app, name, wert)
            self.addCleanup(setattr, self.app, name, alt)

    def _bis(self, bedingung, grenze: float) -> bool:
        ende = time.monotonic() + grenze
        while not bedingung() and time.monotonic() < ende:
            _WURZEL.update()
            time.sleep(0.01)
        return bool(bedingung())

    def test_solange_das_andere_arbeitet_bleibt_der_rechner_an_und_es_steht_da(self) -> None:
        self.app._maybe_shutdown_after_task()
        self._bis(lambda: False, 0.2)
        self.assertEqual([], self.countdowns)
        self.assertEqual([self.app._t("shutdown.log_wartet_fenster").strip()], self.protokoll)
        self.fremd = False
        self.assertTrue(self._bis(lambda: self.countdowns, 3.0))
        self.assertEqual([1], self.countdowns)

    def test_beginnt_es_waehrend_des_countdowns_wird_gewartet_statt_abgesagt(self) -> None:
        self.fremd = False
        abgelaufen: list = []
        self._flicken(self.app, "_run_shutdown_sequence", lambda *_a: abgelaufen.append(1))
        GUI._start_shutdown_countdown(self.app)
        self.assertTrue(self.app._shutdown_pending)
        self.fremd = True
        wartet = self.app._t("shutdown.log_wartet_fenster").strip()
        self.assertTrue(self._bis(lambda: wartet in self.protokoll, 4.0), self.protokoll)
        self.assertNotIn(self.app._t("shutdown.log_neue_arbeit").strip(), self.protokoll)
        self.assertFalse(self.app._shutdown_pending)
        self.assertEqual([], self.countdowns)
        self.fremd = False
        self.assertTrue(self._bis(lambda: self.countdowns, 3.0), "Ist es fertig, beginnt der Countdown neu.")
        self.assertEqual([], abgelaufen)

    def test_ein_fertiger_lauf_der_kommandozeile_gilt_nicht_mehr_als_beschaeftigt(self) -> None:
        """Zwei Laeufe mit ``--shutdown-on-success`` warteten endlos aufeinander: Nach der Ereignisschleife loescht kein Takt die Marke."""
        gesehen: dict = {}

        def _start(app) -> None:
            app._task_thread = threading.Thread(target=lambda: None)
            app._task_thread.start()
            app._last_task_ok = True
            gesehen["waehrend"] = os.path.exists(marke(app))

        def marke(app) -> str:
            return temp_instanzen.eintragsdatei(app._updates_basis(), os.getpid(), temp_instanzen.ARBEIT_ANFANG)

        def _fragt(app) -> bool:
            gesehen.setdefault("danach", os.path.exists(marke(app)))
            return False

        # Eigene Wurzel wie in einem eigenen Prozess: Bilder ohne ``master`` haengen sich sonst an die der anderen Tests.
        with tempfile.TemporaryDirectory(prefix="gp9_cli_") as ordner, mock.patch.object(tk, "_default_root", None), \
                mock.patch.multiple(GUI, _launch_task=_start, _anderes_fenster_arbeitet=_fragt, _neustart_risse_ab=lambda _a: True,
                                    _shutdown_cleanup_and_execute=lambda _a, *_x, **_k: gesehen.setdefault("aus", True)):
            quelle = os.path.join(ordner, "Spiel")
            os.makedirs(quelle)
            APP._run_cli(APP._build_cli_parser().parse_args(["--cli", "--task", "1", "--format", "ffpfsc", "--source", quelle,
                                                             "--dest", ordner, "--yes", "--shutdown-on-success"]))
        self.assertEqual({"waehrend": True, "danach": False, "aus": True}, gesehen)

    def test_dieses_fenster_meldet_seine_arbeit_nur_bei_einem_wechsel(self) -> None:
        gemeldet: list = []
        self._flicken(temp_instanzen, "arbeit_melden", lambda _ordner, an: gemeldet.append(an) or True)
        self._flicken(self.app, "_neustart_risse_ab", lambda: self.arbeitet)
        self._flicken(_WURZEL, "after", lambda *_a, **_k: "")
        self.app._arbeit_gemeldet = False
        for self.arbeitet in (False, True, True, False, False):
            self.app._arbeit_melden_takt()
        self.assertEqual([True, False], gemeldet)


# ------------------------------------------------------------------------------------------------------------- F13
class DateienTests(_OhneFenster):

    def test_ein_nicht_lesbarer_ordner_fehlt_nicht_still_im_index(self) -> None:
        self._datei("Spiel/eboot.bin")
        self._datei("Spiel/zu/daten.bin")
        echt = os.scandir

        def scandir(pfad="."):
            if os.path.basename(str(pfad)) == "zu":
                raise PermissionError(13, "Zugriff verweigert", str(pfad))
            return echt(pfad)
        ziel = self.t / "Spiel" / "ampr_emu.index"
        with mock.patch.object(os, "scandir", scandir), self.assertRaises(PermissionError):
            self.g._build_ampr_index_local(self.t / "Spiel", ziel)
        self.assertFalse(ziel.exists(), "Ein Index ohne diese Dateien liegt als fertig da.")

    def test_der_systemordner_in_einer_laufwerkswurzel_bricht_den_index_nicht_ab(self) -> None:
        """NTFS sperrt ``System Volume Information`` fuer jeden Anwender - ein Spiel in der Wurzel liess sich nicht mehr packen."""
        self._datei("Spiel/eboot.bin")
        self._datei("Spiel/System Volume Information/x")
        echt = os.scandir

        def scandir(pfad="."):
            if os.path.basename(str(pfad)) == "System Volume Information":
                raise PermissionError(13, "Zugriff verweigert", str(pfad))
            return echt(pfad)
        ziel = self.t / "Spiel" / "ampr_emu.index"
        with mock.patch.object(os, "scandir", scandir):
            self.g._build_ampr_index_local(self.t / "Spiel", ziel)
        self.assertTrue(ziel.exists())


# ------------------------------------------------------------------------------------------------------------- F14
class FirmwareAnalyseTests(_OhneFenster):

    def setUp(self) -> None:
        super().setUp()
        self.basis = self.t / "fw"
        self.basis.mkdir()
        self.g._load_setting = lambda name, vorgabe=None: str(self.basis) if name == "backport_fw_analyse_ordner" else vorgabe
        self.g._fakelib_ordnername = lambda: "fakelib"
        self.g._backport_fakelib_basis = lambda: ""

    def _lauf(self, ergebnis: dict, stand: str = "7.61"):
        with mock.patch.object(ps5_backport, "firmware_ordner_fuer", return_value=stand), \
                mock.patch.object(ps5_backport, "fakelib_dateien", return_value=[]), \
                mock.patch.object(ps5_backport, "fakelibs_aus_firmware_kopieren", return_value=ergebnis):
            return self.g._backport_fw_analyse(str(self.t / "Spiel"), 7)

    def test_dazugelegte_bibliotheken_und_fehler_kommen_an(self) -> None:
        pfade, fehler = self._lauf({"kopiert": 1, "uebersprungen": 0, "dateien": ["a.sprx"], "fehler": [("b.sprx", "Platte voll")]})
        self.assertEqual((["a.sprx"], 1), ([os.path.basename(p) for p in pfade], fehler))
        self.assertTrue(any("backport.log_failed" in z and "b.sprx" in z for z in self.log))

    def test_ohne_ordner_geschieht_nichts(self) -> None:
        self.g._load_setting = lambda _name, vorgabe=None: vorgabe
        self.assertEqual(([], 0), self.g._backport_fw_analyse(str(self.t), 7))
        self.assertEqual([], self.log)

    def test_beide_wege_benutzen_sie(self) -> None:
        haupt = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertEqual(2, haupt.count("aus_firmware, fw_fehler = self._backport_fw_analyse(ordner, firmware)"))


# ------------------------------------------------------------------------------------------------------------- F15
class ExfatLaufTests(unittest.TestCase):

    def _fenster(self, in_arbeit: bool):
        gemerkt: list = []
        g = types.SimpleNamespace(_ordner_in_arbeit_melden=lambda pfad, _win: gemerkt.append(("frage", pfad)) or in_arbeit,
                                  _werkzeug_orte_merken=lambda _faden, schreibt=(), liest=(): gemerkt.append(("orte", list(schreibt), list(liest))),
                                  _spaeter_im_fenster=lambda *_a, **_k: None)
        f = fz.Ps5PkgFenster.__new__(fz.Ps5PkgFenster)
        f.g, f.t, f.win, f.c = g, _t, mock.Mock(), {"fg_secondary": "x", "fg_error": "y"}
        return f, gemerkt

    def test_was_woanders_in_arbeit_ist_wird_nicht_ueberschrieben(self) -> None:
        f, gemerkt = self._fenster(True)
        f._exfat_lauf(mock.Mock(), lambda *_a: self.fail("hier darf nichts laufen"), "gut", schreibt="D:/ziel", liest="D:/quelle")
        self.assertEqual([("frage", "D:/ziel")], gemerkt)
        self.assertFalse(getattr(f, "_exfat_lauf_aktiv", False))

    def test_der_lauf_nennt_seine_orte(self) -> None:
        f, gemerkt = self._fenster(False)
        fertig = threading.Event()

        def arbeit(_abbruch, _zeile):
            fertig.set()
            return True, ""
        f._exfat_lauf(mock.Mock(), arbeit, "gut", schreibt="D:/ziel", liest="D:/quelle")
        self.assertTrue(fertig.wait(10))
        self.assertEqual([("frage", "D:/ziel"), ("orte", ["D:/ziel"], ["D:/quelle"])], gemerkt)


# ------------------------------------------------------------------------------------------------------- F16 und F17
class RestpunkteTests(_OhneFenster):

    def test_waehrend_des_aufraeumens_vor_dem_herunterfahren_beginnt_kein_lauf(self) -> None:
        """Wer es abbricht und gleich neu startet, verloere sonst die Arbeitsordner des neuen Laufs."""
        weiter = threading.Event()
        self.addCleanup(weiter.set)
        self.g._shutdown_aborted = True
        self.g._shutdown_cleanup_and_execute = lambda abgebrochen: (weiter.wait(10), False)[1]
        self.assertFalse(self.g._vorgang_laeuft_noch())
        self.g._run_shutdown_sequence(None)
        self.assertTrue(self.g._vorgang_laeuft_noch())
        weiter.set()
        self.g._shutdown_faden.join(10)
        self.assertFalse(self.g._vorgang_laeuft_noch())

    def test_die_schlusszeile_des_entpackers_ist_uebersetzt(self) -> None:
        self.g.progress_engine = mock.Mock()
        self.g._werkzeug_popen_extra = lambda: {}
        self.g._looks_like_dump_folder = lambda _o: True
        self.g._ergebnis_warnung_merken = lambda *_a: None
        self.g.is_running, self.g.task_progress = True, 0.0
        paket = types.SimpleNamespace(anzeigename="x", pfad="x.pkg")
        for zeile, soll in (("OK - extracted 12 file(s) to z", "ps5pkg.log_extracted|anzahl=12"), ("Etwas anderes", "Etwas anderes")):
            with self.subTest(zeile=zeile), mock.patch.object(APP.ps5_pkg_werkzeug, "extrahieren", lambda *_a, _z=zeile, **_k: _z):
                self.assertTrue(self.g._paket_entpacken("w", paket, str(self.t / "z")))
                self.assertEqual(soll, self.log[-1])


class RueckfragenTests(_MitProgramm):

    def _beim_warten(self, tun) -> list:
        """Ersetzt das Warten auf das Fenster: ``tun(fenster)`` laeuft an dem fertigen Fenster; bleibt es offen, schliesst es der Test."""
        gesehen: list = []

        def _warten(selbst, fenster=None) -> None:
            fenster = selbst if fenster is None else fenster
            # X11 zeigt kein Fenster, dessen Elternfenster verborgen ist (hier die Wurzel), und jedes andere erst einen Augenblick
            # spaeter; vorher hat es weder Groesse noch Fokus.
            if sys.platform.startswith("linux"):
                fenster.wm_transient("")
                fenster.deiconify()
            ende = time.monotonic() + 5
            fenster.update()
            while not fenster.winfo_viewable() and time.monotonic() < ende:
                time.sleep(0.02)
                fenster.update()
            gesehen.append(tun(fenster))
            if fenster.winfo_exists():
                gesehen.append("noch offen")
                fenster.destroy()

        self._flicken(tk.Misc, "wait_window", _warten)
        return gesehen

    def test_ergebnis_senden_laesst_sich_bis_zum_letzten_kaestchen_rollen(self) -> None:
        def _alle(widget):
            for kind in widget.winfo_children():
                yield kind
                yield from _alle(kind)

        def _sichtbar(fenster, widget) -> bool:
            flaeche = next(w for w in _alle(fenster) if isinstance(w, tk.Canvas) and w.cget("yscrollcommand"))
            oben = widget.winfo_rooty() - flaeche.winfo_rooty()
            return 0 <= oben and oben + widget.winfo_height() <= flaeche.winfo_height()

        def _messen(fenster):
            letzter = [w for w in _alle(fenster) if "Spiel 59" in str(self._text(w))][-1]
            knopf = [w for w in _alle(fenster) if self._text(w) == self.app._t("library.upload_titel")][-1]
            vorher = _sichtbar(fenster, letzter)
            next(w for w in _alle(fenster) if isinstance(w, tk.Canvas) and w.cget("yscrollcommand")).yview_moveto(1.0)
            fenster.update()
            unten = knopf.winfo_rooty() + knopf.winfo_height() <= fenster.winfo_rooty() + fenster.winfo_height()
            return vorher, _sichtbar(fenster, letzter), unten

        gesehen = self._beim_warten(_messen)
        self.assertEqual([], self.app._nach_erfolg_auswahl_fenster(["C:/z/Spiel %02d.ffpfsc" % i for i in range(60)]))
        self.assertEqual([(False, True, True), "noch offen"], gesehen)

    @staticmethod
    def _text(widget) -> str:
        try:
            return str(widget.cget("text"))
        except tk.TclError:
            return ""

    @staticmethod
    def _esc(fenster) -> None:
        ende = time.monotonic() + 5
        while True:                          # ohne Fokus verwirft Tk Tastenereignisse, und unter X11 kommt er verzoegert an
            fenster.focus_force()
            fenster.update()
            if fenster.focus_displayof() is not None or time.monotonic() > ende:
                break
            time.sleep(0.02)
        fenster.event_generate("<Escape>", when="now")

    def test_esc_schliesst_wie_abbrechen(self) -> None:
        a = self.app
        for name, aufruf, soll in (
                ("Ergebnis senden", lambda: a._nach_erfolg_auswahl_fenster(["C:/z/a.ffpfsc", "C:/z/b.ffpfsc"]), []),
                ("Platz", lambda: a._platz_dialog([("Ziel", tempfile.gettempdir(), 5 << 30, 1 << 30)]), "abbrechen"),
                ("Archiv", lambda: a._archiv_ordner_dialog("a.zip", tempfile.gettempdir(), 100, 1 << 40, 200), "abbrechen"),
                ("Entscheidung", lambda: a._ampr_gen_dialog(_WURZEL, "Frage?", "Darum.", [("x", "X", "Satz"), ("y", "Y", "Satz")]), "")):
            with self.subTest(fenster=name):
                gesehen = self._beim_warten(self._esc)
                self.assertEqual(soll, aufruf())
                self.assertEqual([None], gesehen)


if __name__ == "__main__":
    unittest.main()
