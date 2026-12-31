# -*- coding: utf-8 -*-
"""Punkte, die nach der Gesamtpruefung vom 30.12.2026 zunaechst so geblieben waren - Ablaeufe.

* A1  Ein Abbild, das MkPFS nach dem Schreiben selbst verwirft, bleibt nicht unter dem Namen eines Ergebnisses liegen
* A2  Aufgabe 5 auf der Kommandozeile: Rueckgabe 5, wenn eine Quelle ausgelassen wurde
* A3  Was waehrend eines Laufs umgestellt wird, gilt erst ab dem naechsten Start - und das steht im Protokoll
* A4  Zwei Programmfenster, die gleichzeitig speichern, verlieren keine Einstellung
* A6  Die Kommandozeile misst einen Spielordner, bevor sie den Platz prueft
* A7  Balken und Groesse laufen auch waehrend einer einzelnen grossen Datei mit
* A8  Eine Zieldatei, die noch waechst, nennt nicht ihren jetzigen Stand als Endgroesse
* A5  Ein haengendes OSFMount haelt den Lauf nicht fuer immer fest
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp10_ablaeufe")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import reste_karte                  # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _TK_DA = False

GUI = APP.PS5ConverterGUI


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp10_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.log: list[str] = []
        self.g = GUI.__new__(GUI)
        self.g._t = _t
        self.g._append_to_log = self.log.append
        self.g.is_running = True


# ------------------------------------------------------------------------------------------------------------- A1
class VerworfenesAbbildTests(_Ordner):
    def setUp(self) -> None:
        super().setUp()
        self.ziel = self.t / "Spiel.ffpfs"
        self.g._mkpfs_pruefung_merken = lambda _a: None

    def _packen(self, schreibt=True, ok=False, speicher=False, *, endziel=None, art="pack", laeuft=True, kerne="1") -> bool:
        ausgabe = str(self.ziel)

        def einmal(aufruf, **_k) -> bool:
            if schreibt:
                Path(aufruf[-1]).write_bytes(b"geschrieben")
            self.g._letzter_mkpfs_speicher = speicher
            self.g.is_running = laeuft
            return ok

        self.g._execute_mkpfs_einmal = einmal
        return self.g._execute_mkpfs([art, "folder", "--cpu-count", kerne, "QUELLE", ausgabe],
                                     endziel=ausgabe if endziel is None else endziel)

    def _namen(self) -> list[str]:
        return sorted(os.listdir(self.t))

    def test_ein_verworfenes_abbild_heisst_unfertig(self) -> None:
        self.assertFalse(self._packen())
        self.assertEqual(["Spiel.ffpfs.unfertig"], self._namen())
        self.assertEqual(["mkpfs.verworfen|pfad=%s.unfertig" % self.ziel], self.log)

    def test_auch_wenn_der_speicher_erst_bei_der_pruefung_ausging(self) -> None:
        self.assertFalse(self._packen(speicher=True))
        self.assertEqual(["Spiel.ffpfs.unfertig"], self._namen())

    def test_ein_gelungenes_bleibt(self) -> None:
        self.assertTrue(self._packen(ok=True))
        self.assertEqual(["Spiel.ffpfs"], self._namen())
        self.assertEqual([], self.log)

    def test_ein_altes_ergebnis_das_der_lauf_nicht_geschrieben_hat_bleibt(self) -> None:
        self.ziel.write_bytes(b"von gestern")
        self.assertFalse(self._packen(schreibt=False))
        self.assertEqual(["Spiel.ffpfs"], self._namen())
        self.assertEqual([], self.log)

    def test_zwischenabbilder_entpacken_und_abbruch_fassen_nichts_an(self) -> None:
        for name, werte in (("Zwischenabbild", {"endziel": str(self.t / "anders.ffpfsc")}), ("ohne Ergebnis", {"endziel": ""}),
                            ("entpacken", {"art": "unpack"}), ("abgebrochen", {"laeuft": False})):
            with self.subTest(name):
                self.g.is_running = True
                self.assertFalse(self._packen(**werte))
                self.assertEqual(["Spiel.ffpfs"], self._namen())
                self.ziel.unlink()
        self.assertEqual([], self.log)

    def test_laesst_es_sich_nicht_umbenennen_steht_das_im_protokoll(self) -> None:
        with mock.patch.object(reste_karte.os, "replace", side_effect=PermissionError(13, "in Gebrauch")):
            self.assertFalse(self._packen())
        self.assertEqual(["Spiel.ffpfs"], self._namen())
        self.assertEqual(1, len(self.log))
        self.assertTrue(self.log[0].startswith("mkpfs.verworfen_bleibt|"))

    def test_die_reste_karte_bietet_es_an(self) -> None:
        self._packen()
        reste = reste_karte.finden(str(self.ziel), "", zielordner=str(self.t))
        self.assertEqual([str(self.ziel) + ".unfertig"], [r.pfad for r in reste])

    def test_jeder_bau_unter_dem_namen_des_ergebnisses_nennt_es(self) -> None:
        """Ohne ``endziel`` weiss ``_execute_mkpfs`` nicht, dass der Aufruf das Ergebnis schreibt. Hier: jeder Packaufruf in einen
        Pfad, der ``final_output``, ``pack_out`` oder ``output_path`` heisst."""
        import ast
        baum = ast.parse(Path(APP.__file__).read_text(encoding="utf-8"))
        gesehen = 0
        for knoten in ast.walk(baum):
            if not (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute) and knoten.func.attr == "_execute_mkpfs"
                    and knoten.args and isinstance(knoten.args[0], ast.List) and knoten.args[0].elts):
                continue
            liste = knoten.args[0].elts
            if not (isinstance(liste[0], ast.Constant) and liste[0].value == "pack" and isinstance(liste[-1], ast.Name)
                    and liste[-1].id in ("final_output", "pack_out", "output_path")):
                continue
            gesehen += 1
            self.assertIn("endziel", {k.arg for k in knoten.keywords}, "Zeile %d" % knoten.lineno)
        self.assertGreaterEqual(gesehen, 4)


# ------------------------------------------------------------------------------------------------------------- A2
@unittest.skipUnless(_TK_DA, "keine Anzeige")
class RueckgabewertTests(unittest.TestCase):
    def _lauf(self, aufgabe: str, ergebnisse: list, ok: bool = True) -> "tuple[int, str]":
        def _start(app) -> None:
            app._task_thread = threading.Thread(target=lambda: None)
            app._task_thread.start()
            app._last_task_ok = ok
            app.task_batch_results = ergebnisse

        aus = io.StringIO()
        with tempfile.TemporaryDirectory(prefix="gp10_cli_") as ordner, mock.patch.object(tk, "_default_root", None), \
                mock.patch.multiple(GUI, _launch_task=_start, _neustart_risse_ab=lambda _a: True), \
                mock.patch.object(APP, "_prepare_cli_streams", lambda: None), contextlib.redirect_stdout(aus):
            quelle = os.path.join(ordner, "Spiel")
            os.makedirs(os.path.join(quelle, "sce_sys"))
            for name in ("eboot.bin", "sce_sys/param.json"):
                Path(quelle, name).write_bytes(b"{}")
            rc = APP._run_cli(APP._build_cli_parser().parse_args(
                ["--cli", "--task", aufgabe, "--format", "ffpfsc", "--source", quelle, "--dest", ordner, "--yes"]))
        return rc, aus.getvalue()

    def test_ausgelassene_quellen_ergeben_5(self) -> None:
        gut = {"source": "a", "ok": True}
        for kennung in ("skipped_namensgleich", "skipped_unterbrochen"):
            with self.subTest(kennung):
                rc, text = self._lauf("5", [gut, {"source": "D:/b/Spiel.exfat", "ok": False, "skipped": True, kennung: True,
                                                  "detail": "der Grund"}])
                self.assertEqual(5, rc)
                self.assertIn("ausgelassen: 1", text)
                self.assertIn("D:/b/Spiel.exfat: der Grund", text)

    def test_alles_andere_bleibt_wie_es_war(self) -> None:
        gut = {"source": "a", "ok": True}
        aus = {"source": "b", "ok": False, "skipped": True, "skipped_namensgleich": True, "detail": "x"}
        for name, aufgabe, ergebnisse, ok, erwartet in (
                ("alle umgewandelt", "5", [gut], True, 0),
                ("schon im Zielformat", "5", [gut, {"source": "b", "ok": False, "skipped": True}], True, 0),
                ("Ergebnis lag schon da", "5", [gut, {"source": "b", "ok": False, "skipped": True, "skipped_vorhanden": True}], True, 0),
                ("ein Fehlschlag geht vor", "5", [gut, aus], False, 1),
                ("andere Aufgabe", "1", [aus], True, 0)):
            with self.subTest(name):
                self.assertEqual(erwartet, self._lauf(aufgabe, ergebnisse, ok)[0])

    def test_der_rueckgabewert_5_ist_dokumentiert(self) -> None:
        for datei, anfang in (("README_DE.md", "Rückgabewerte: `0` Erfolg"), ("README.md", "Exit codes: `0` success")):
            text = (PROJEKT / datei).read_text(encoding="utf-8")
            self.assertIn("`5`", text[text.index(anfang):][:500], datei)


# ------------------------------------------------------------------------------------------------------------- A3
class WaehrendDesLaufsTests(_Ordner):
    def setUp(self) -> None:
        super().setUp()
        self.wert = {"source_path": "Q", "dest_path": "Z", "ampr_integrate_var": False, "ampr_playgo_var": False,
                     "dlc_integrate_var": False, "backport_integrate_var": False, "fake_signieren_var": True, "format": "ffpfsc"}
        for name in self.wert:
            if name != "format":
                setattr(self.g, name, types.SimpleNamespace(get=lambda n=name: self.wert[n]))
        self.g._batch_sources = ["a"]
        self.g._get_selected_target_type = lambda: self.wert["format"]
        self.g._lauf_abgleich = self.g._lauf_abgleich_stand()

    def test_ohne_aenderung_steht_nichts_da(self) -> None:
        for _ in range(3):
            self.g._lauf_abgleich_takt()
        self.assertEqual([], self.log)

    def test_jede_aenderung_wird_einmal_gemeldet(self) -> None:
        for name, neu in (("format", "exfat"), ("source_path", "Q2"), ("dest_path", "Z2"), ("ampr_integrate_var", True),
                          ("backport_integrate_var", True), ("fake_signieren_var", False)):
            with self.subTest(name):
                self.log.clear()
                self.g._lauf_abgleich = self.g._lauf_abgleich_stand()
                self.wert[name] = neu
                for _ in range(3):
                    self.g._lauf_abgleich_takt()
                self.assertEqual(["log.gilt_erst_naechster_start"], self.log)
        self.log.clear()
        self.g._lauf_abgleich = self.g._lauf_abgleich_stand()
        self.g._batch_sources = ["a", "b"]
        self.g._lauf_abgleich_takt()
        self.assertEqual(1, len(self.log))

    def test_ausserhalb_eines_laufs_und_im_internen_lauf_nichts(self) -> None:
        self.wert["format"] = "exfat"
        self.g.is_running = False
        self.g._lauf_abgleich_takt()
        self.g.is_running, self.g._lauf_abgleich = True, None
        self.g._lauf_abgleich_takt()
        self.assertEqual([], self.log)

    def test_der_start_haelt_den_stand_fest_und_der_takt_fragt_ihn(self) -> None:
        import inspect
        start = inspect.getsource(GUI._launch_task)
        self.assertIn("self._lauf_abgleich = None if self._interner_lauf() else self._lauf_abgleich_stand()", start)
        self.assertLess(start.index("self._lauf_abgleich = "), start.index("self._task_thread.start()"))
        self.assertIn("self._lauf_abgleich_takt()", inspect.getsource(GUI._update_progress_gui))


# ------------------------------------------------------------------------------------------------------------- A4
#: Ein zweites Fenster: liest die Datei, laesst sich Zeit und schreibt seinen Stand zurueck - alles unter der Sperre.
_ANDERES_FENSTER = """
import json, sys, time
sys.path.insert(0, sys.argv[1])
from ps5_validator.utils import dateisperre
with dateisperre.gesperrt(sys.argv[2]):
    with open(sys.argv[2], encoding="utf-8") as f:
        stand = json.load(f)
    print("gelesen", flush=True)
    time.sleep(0.5)
    ziel = stand.setdefault("jobs", {}) if sys.argv[3] == "jobs" else stand
    ziel["fremd"] = {"src": "x"}
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(stand, f)
"""


class ZweiFensterTests(_Ordner):
    def _gleichzeitig(self, datei: Path, art: str, schreiben) -> dict:
        fremd = subprocess.Popen([sys.executable, "-c", _ANDERES_FENSTER, str(PROJEKT), str(datei), art], stdout=subprocess.PIPE,
                                 text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            self.assertEqual("gelesen", fremd.stdout.readline().strip())
            schreiben()
            self.assertEqual(0, fremd.wait(30))
        finally:
            if fremd.poll() is None:
                fremd.kill()
                fremd.wait(10)
            fremd.stdout.close()
        return json.loads(datei.read_text(encoding="utf-8"))

    def setUp(self) -> None:
        super().setUp()
        self.g._get_config_path = lambda: str(self.t / "paths.json")

    def test_einstellungen(self) -> None:
        datei = self.t / "paths.json"
        datei.write_text('{"alt": 1}', encoding="utf-8")
        stand = self._gleichzeitig(datei, "", lambda: self.assertTrue(self.g._konfiguration_schreiben({"eigen": 2})))
        self.assertEqual({"alt": 1, "fremd": {"src": "x"}, "eigen": 2}, stand)

    def test_fortsetzungsdatei(self) -> None:
        datei = self.t / "runtime_checkpoint.json"
        datei.write_text('{"jobs": {"alt": {"src": "a"}, "weg": {"src": "w"}}}', encoding="utf-8")
        stand = self._gleichzeitig(datei, "jobs", lambda: self.g._save_runtime_checkpoint("pack_folder", "Q", "Z", "in_progress"))
        self.assertEqual({"alt", "weg", "fremd", self.g._checkpoint_key("pack_folder", "Q", "Z")}, set(stand["jobs"]))
        stand = self._gleichzeitig(datei, "jobs", lambda: self.g._remove_runtime_checkpoint_jobs({"weg"}))
        self.assertNotIn("weg", stand["jobs"])

    def test_laufwerksliste(self) -> None:
        datei = self.t / "osfmount_active_drives.json"
        datei.write_text('{}', encoding="utf-8")
        self._gleichzeitig(datei, "", lambda: self.g._register_osf_mount("X", "osf.exe", "a.exfat"))
        self.assertIn('"X"', datei.read_text(encoding="utf-8"))
        self.assertIn("X", self.g._load_osf_mount_registry())


@unittest.skipUnless(APP.IST_WINDOWS, "OSFMount gibt es nur unter Windows")
class OsfmountFristTests(unittest.TestCase):
    """Ein haengendes OSFMount hielt den Lauf bis zum 30.12.2026 fuer immer fest."""

    def setUp(self) -> None:
        g = self.g = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        g._t = lambda schluessel, **w: schluessel
        g._safe_dismount_drive = mock.Mock(return_value=True)

    def test_antwortet_osfmount_nicht_endet_der_lauf_mit_grund(self) -> None:
        for laufwerk_da in (False, True):
            with self.subTest(laufwerk_da=laufwerk_da), \
                    mock.patch.object(APP.subprocess, "run", side_effect=subprocess.TimeoutExpired("OSFMount.com", 60)) as lauf, \
                    mock.patch.object(APP.os.path, "exists", return_value=laufwerk_da):
                self.g._safe_dismount_drive.reset_mock()
                self.assertEqual((-1, "ffpkg.osfmount_antwortet_nicht"), self.g._osfmount_einhaengen("OSFMount.com", "a.exfat", "Z:"))
                self.assertEqual(APP.PS5ConverterGUI._OSFMOUNT_FRIST, lauf.call_args.kwargs["timeout"])
                if laufwerk_da:             # nicht liegen lassen - und nur mit OSFMounts eigenem Befehl anfassen
                    self.g._safe_dismount_drive.assert_called_once_with("Z", "OSFMount.com", log=False, nur_osfmount=True)
                else:
                    self.g._safe_dismount_drive.assert_not_called()

    def test_sonst_kommt_seine_antwort_an(self) -> None:
        fertig = subprocess.CompletedProcess([], 3, stdout="aus", stderr="")
        with mock.patch.object(APP.subprocess, "run", return_value=fertig):
            self.assertEqual((3, "aus"), self.g._osfmount_einhaengen("OSFMount.com", "a.exfat", "Z:"))

    def test_jedes_einhaengen_hat_eine_frist(self) -> None:
        """Auch der Weg von Aufgabe 2 und 4 und die Vorschau: kein ``-a`` ohne ``timeout``."""
        baum = ast.parse(Path(APP.__file__).read_text(encoding="utf-8"))
        stellen = [k for k in ast.walk(baum) if isinstance(k, ast.Call) and k.args and isinstance(k.args[0], ast.List)
                   and any(isinstance(e, ast.Constant) and e.value == "-a" for e in k.args[0].elts)
                   and any(isinstance(e, ast.Constant) and e.value == "file" for e in k.args[0].elts)]
        self.assertGreaterEqual(len(stellen), 2)
        for k in stellen:
            self.assertIn("timeout", [w.arg for w in k.keywords], "Zeile %d" % k.lineno)


class PlatzpruefungKommandozeileTests(_Ordner):
    """Bis zum 30.12.2026 fiel sie bei einem Spielordner still aus: Die Groesse war beim Start noch nicht gemessen."""

    def test_ordner_als_quelle_wird_vor_dem_start_gemessen(self) -> None:
        quelltext = Path(APP.__file__).read_text(encoding="utf-8")
        start = quelltext.index("    app._launch_task()\n\n    def _poll()")
        davor = quelltext[start - 700:start]
        self.assertIn("app._quellgroesse_merken(sources[0], app._get_path_size(sources[0]))", davor)

    def test_gemessener_ordner_ohne_platz_wird_abgelehnt(self) -> None:
        quelle = self.t / "PPSA00001"
        quelle.mkdir()
        (quelle / "riesig.dat").write_bytes(b"x" * 4096)
        g = GUI.__new__(GUI)
        g._archiv_schatten_info = lambda pfad: None
        self.assertEqual(0, g._quellgroesse_ermitteln(str(quelle)), "ungemessen: keine Aussage")
        g._quellgroesse_merken(str(quelle), g._get_path_size(str(quelle)))
        self.assertEqual(4096, g._quellgroesse_ermitteln(str(quelle)))


class GrosseEinzeldateiTests(unittest.TestCase):
    """Beide Schreiber melden sich erst nach jeder Datei: Bei einer 4-GB-Datei standen Balken und Groesse 25 s still."""

    def _schreiben(self, ufs2: bool) -> "tuple[list[int], list[str]]":
        stueck, viele = b"a" * 1000, 50
        eintraege = [("klein.bin", 1000, lambda: iter([stueck])), ("riesig.pak", 1000 * viele, lambda: iter([stueck] * viele))]
        g = GUI.__new__(GUI)
        g._t, g._append_to_log, g._fmt_bytes = _t, lambda text: None, str
        g.is_running, g._copy_done_bytes = True, 0
        staende: list[int] = []
        gelesen: list[str] = []

        def _schreiber(liste, *a, melden, **k) -> None:
            fertig = 0
            for rel, groesse, oeffner in liste:
                gelesen.append("%s:%d" % (rel, sum(len(s) for s in oeffner())))
                fertig += groesse
                melden("write", 1, 51000, fertig)
            melden("scan", 1, 1, 99)                       # andere Phasen zaehlen nicht

        strom = {"flach_liste": lambda fortschritt: (eintraege, [], lambda: None), "ufs2_ordner": lambda: []}
        plan = types.SimpleNamespace(groesse=1, dateien=eintraege, verzeichnisse=0)
        geplant: list = []

        def _planen(liste, *a, **k):
            geplant.extend(liste)
            return plan, "gross"

        uhr = iter(range(10 ** 6))
        with mock.patch.object(APP.abbild_strom, "ffpfs_schreiben", side_effect=_schreiber), \
                mock.patch.object(APP.abbild_strom, "ufs2_planen", side_effect=_planen), \
                mock.patch.object(APP.abbild_strom, "ufs2_schreiben", side_effect=lambda p, z, **k: _schreiber(geplant, melden=k["melden"])), \
                mock.patch.object(APP.time, "monotonic", side_effect=lambda: float(next(uhr))):
            g._ffpfs_aus_liste_schreiben(strom, "ziel", "quelle", 65536, lambda p, f, n, b: staende.append(b), lambda n: None, ufs2=ufs2)
        return staende, gelesen

    def test_zwischenstaende_waehrend_der_datei(self) -> None:
        for ufs2 in (False, True):
            with self.subTest(ufs2=ufs2):
                staende, gelesen = self._schreiben(ufs2)
                self.assertEqual(["klein.bin:1000", "riesig.pak:50000"], gelesen, "der Inhalt bleibt vollstaendig")
                self.assertGreater(len([s for s in staende if 1000 < s < 51000]), 10, "Zwischenstaende mitten in der Datei")
                self.assertEqual(sorted(staende), staende, "nie zurueck")
                self.assertEqual(51000, max(staende), "nie ueber die Gesamtgroesse")


class EndgroesseTests(unittest.TestCase):
    def test_wachsende_datei_nennt_keine_endgroesse(self) -> None:
        e = APP.file_io.Endgroesse(4000)
        self.assertEqual([0, 0, 0, 0], [e.melden(g, t) for g, t in ((0, 0.0), (300, 1.0), (1200, 2.0), (1200, 9.0))])
        self.assertEqual(4010, e.melden(4010, 10.0), "so gross wie die Quelle: das ist die Endgroesse")

    def test_vorab_angelegte_datei_gilt_nach_kurzer_ruhe(self) -> None:
        e = APP.file_io.Endgroesse(4000)
        self.assertEqual([0, 0, 1500], [e.melden(1500, t) for t in (0.0, 1.0, 2.0)])
        self.assertEqual(0, e.melden(1600, 3.0), "waechst doch")
        self.assertEqual(0, e.melden(1600, 99.0))


if __name__ == "__main__":
    unittest.main()
