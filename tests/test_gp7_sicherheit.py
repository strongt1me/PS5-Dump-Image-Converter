# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 28.12.2026 - Sicherheit.

Das Programm laeuft unter Windows mit Adminrechten und liegt oft im Download-Ordner. Was es von dort startet, erbt diese Rechte.

* E1  Windows-Befehle (tasklist, taskkill, robocopy, mountvol, pnputil, explorer, shutdown) kommen aus dem Windows-Ordner,
      nicht aus dem Arbeitsordner - dazu ein Waechter ueber den Quelltext, .NET wird zuerst am ueblichen Ort gesucht
* E2  Die Orbit-Play-App startet ohne die Adminrechte des Programms
* E4  Das Python fuer den WebKit-Host kommt nicht aus dem Arbeitsordner und nicht aus dem Ordner des Programms

Kein Test beendet einen Prozess, haengt ein Laufwerk aus, oeffnet den Explorer oder faehrt den Rechner herunter: Die Aufrufe werden nur
aufgezeichnet. Wirklich gestartet wird allein ``tasklist`` (nur lesend).
"""
from __future__ import annotations

import ast
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_sicherheit")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import archiv_quelle, authenticode  # noqa: E402
from ps5_validator.utils import dokan_laufwerk               # noqa: E402
from ps5_validator.utils import orbit_play as op             # noqa: E402
from ps5_validator.utils import osfmount_treiber             # noqa: E402
from ps5_validator.utils import plattform                    # noqa: E402
from ps5_validator.utils import prozess_beenden              # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug             # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI
WINDOWS = sys.platform == "win32"
#: Steht sie in der Umgebung, sucht Windows nicht im Arbeitsordner - beim Anwender fehlt sie.
SPERRE = "NoDefaultCurrentDirectoryInExePath"


@contextlib.contextmanager
def _im_ordner(ordner, **umgebung):
    """Arbeitsordner ``ordner`` und eine Umgebung wie beim Anwender (ohne :data:`SPERRE`); Wert None = Variable fehlt."""
    vorher = os.getcwd()
    with mock.patch.dict(os.environ):
        os.environ.pop(SPERRE, None)
        for name, wert in umgebung.items():
            os.environ.pop(name, None)
            if wert is not None:
                os.environ[name] = str(wert)
        os.chdir(ordner)
        try:
            yield
        finally:
            os.chdir(vorher)


class _Prozess:
    """Ein Prozess, den es nicht gibt."""

    pid = 999999
    returncode = 0
    stdout = b""
    stderr = b""

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0

    def kill(self) -> None:
        pass

    terminate = kill

    def communicate(self, *_a, **_k):
        return b"", b""


@unittest.skipUnless(WINDOWS, "Den Arbeitsordner durchsucht nur Windows")
class SystembefehlTests(unittest.TestCase):
    """E1: Eine gleichnamige EXE im Arbeitsordner laeuft nicht anstelle des Windows-Befehls."""

    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory(prefix="gp7_sich_", ignore_cleanup_errors=True)
        self.addCleanup(ablage.cleanup)
        self.ordner = Path(ablage.name)

    def test_ein_untergeschobenes_tasklist_laeuft_nicht(self) -> None:
        """Der echte Aufruf: Neben dem Programm liegt eine fremde ``tasklist.exe`` (hier: Windows' eigenes ``where``)."""
        shutil.copyfile(os.path.join(authenticode.windows_ordner(), "System32", "where.exe"), self.ordner / "tasklist.exe")
        antworten: list = []

        def _ausfuehren(*args, **kwargs):
            antworten.append(subprocess.run(*args, **kwargs))
            return antworten[-1]

        with _im_ordner(self.ordner):
            op.app_laeuft(ausfuehren=_ausfuehren, system="win32")
        self.assertEqual(1, len(antworten))
        self.assertEqual(0, antworten[0].returncode, "Gelaufen ist die fremde Datei aus dem Arbeitsordner.")

    def _starts(self, aufruf) -> "list[str]":
        """Die Programme, die ``aufruf`` startet - gestartet wird nichts."""
        starts: list[str] = []

        def _start(befehl, *_a, **_k):
            starts.append(befehl if isinstance(befehl, str) else str(befehl[0]))
            return _Prozess()

        with mock.patch.object(subprocess, "run", side_effect=_start), mock.patch.object(subprocess, "Popen", side_effect=_start), \
                mock.patch.object(dokan_laufwerk, "dokanctl_pfad", return_value=""), \
                mock.patch.object(dokan_laufwerk, "laufwerk_belegt", return_value=True), \
                mock.patch.object(dokan_laufwerk.time, "sleep"):
            aufruf()
        return starts

    def test_jeder_windows_befehl_kommt_aus_dem_windows_ordner(self) -> None:
        wurzel = os.path.normcase(authenticode.windows_ordner())
        zeigen = self.ordner / "spiel.pkg"
        zeigen.write_bytes(b"x")
        wege = {
            "explorer": lambda: plattform.im_dateimanager_zeigen(str(zeigen)),
            "shutdown": plattform.herunterfahren,
            "pnputil": osfmount_treiber._im_treiberspeicher_lesen,
            "taskkill (Prozess beenden)": lambda: prozess_beenden._ohne_psutil(_Prozess(), _Prozess.pid, 1.0),
            "taskkill (PKG-Werkzeug)": lambda: ps5_pkg_werkzeug._beenden(_Prozess()),
            "mountvol": lambda: dokan_laufwerk.aushaengen("Q:", None, warte_s=0.0),
            "mountvol (alle Laufwerke)": lambda: dokan_laufwerk._gemeinsam_aushaengen([("Q", _Prozess()), ("R", _Prozess())], 1.0),
        }
        for name, aufruf in wege.items():
            with self.subTest(weg=name):
                starts = self._starts(aufruf)
                self.assertTrue(starts, "Der Weg startet nichts - die Pruefung misst nichts.")
                for programm in starts:
                    self.assertTrue(os.path.isabs(programm), "%r sucht Windows zuerst im Arbeitsordner." % programm)
                    self.assertTrue(os.path.normcase(programm).startswith(wurzel + os.sep), programm)
                    self.assertTrue(os.path.isfile(programm), "%s gibt es nicht." % programm)

    def test_dotnet_kommt_vom_ueblichen_ort(self) -> None:
        """Ein ``dotnet.exe`` im Arbeitsordner bestimmt nicht, welche Laufzeit die Werkzeuge laden."""
        fremd, programme = self.ordner / "Downloads", self.ordner / "Programme"
        for ordner in (fremd, programme / "dotnet"):
            ordner.mkdir(parents=True)
            (ordner / "dotnet.exe").write_bytes(b"MZ")
        with _im_ordner(fremd, DOTNET_ROOT=None, ProgramFiles=programme):
            gefunden = ps5_pkg_werkzeug.dotnet_ordner()
        self.assertEqual(os.path.normcase(programme / "dotnet"), os.path.normcase(os.path.abspath(gefunden)))


class SystembefehlOhneWindowsTests(unittest.TestCase):

    def test_ohne_windows_bleibt_der_blosse_name(self) -> None:
        with mock.patch.object(authenticode, "windows_ordner", return_value=""):
            self.assertEqual("shutdown", authenticode.systembefehl("shutdown"))


def _alle(widget):
    for kind in widget.winfo_children():
        yield kind
        yield from _alle(kind)


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class OrbitPlayTests(unittest.TestCase):
    """E2: Knopf "Starten" auf der Seite Orbit Play."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = KLASSE(_WURZEL)
        cls.app._current_language = "de"
        cls.app._ansicht_beschriften()

    def setUp(self) -> None:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("orbitplay")
        _WURZEL.update()
        self.addCleanup(lambda: self.app._konsole_seite_setzen("uebersicht"))
        self.app._konsole_ip_var().set("192.0.2.7")

    def _starten(self, admin: bool, fehler: "Exception | None" = None):
        """Drueckt "Starten". Rueckgabe: (Pfad der App, Starts ohne Adminrechte, Starts mit den Rechten des Programms)."""
        with tempfile.TemporaryDirectory(prefix="gp7_sich_") as ordner:
            exe = os.path.join(ordner, "OrbitPlay.exe")
            Path(exe).write_bytes(b"MZ")
            with mock.patch.object(self.app, "_load_setting", side_effect=lambda k, d=None: exe if k == op.EINSTELLUNG_APP else d), \
                    mock.patch.object(op, "startbefehl", return_value=("datei", [exe])), \
                    mock.patch.object(op, "app_laeuft", return_value=False), \
                    mock.patch.object(APP, "IST_WINDOWS", True), \
                    mock.patch.object(APP, "_is_admin", return_value=admin), \
                    mock.patch.object(APP.ohne_erhoehung, "starten", side_effect=fehler) as ohne, \
                    mock.patch.object(APP.os, "startfile", create=True) as mit:
                text = self.app._t("orbitplay.btn_starten")
                next(k for k in _alle(self.app._konsole_orbit) if isinstance(k, APP.RoundedButton)
                     and str(k.cget("text")) == text)._command()
        return exe, [a.args[0] for a in ohne.call_args_list], [a.args[0] for a in mit.call_args_list]

    def _gemeldet(self) -> bool:
        return any(str(k.cget("text")).startswith("Orbit Play ist gestartet")
                   for k in _alle(self.app._konsole_orbit) if isinstance(k, tk.Label))

    def test_mit_adminrechten_startet_die_app_ohne_sie(self) -> None:
        exe, ohne, mit = self._starten(admin=True)
        self.assertEqual([[exe]], ohne)
        self.assertEqual([], mit, "Die App erbt die Adminrechte des Programms.")
        self.assertTrue(self._gemeldet())

    def test_geht_es_so_nicht_startet_sie_wie_bisher(self) -> None:
        exe, ohne, mit = self._starten(admin=True, fehler=OSError("kein Explorer"))
        self.assertEqual(1, len(ohne))
        self.assertEqual([exe], mit)
        self.assertTrue(self._gemeldet())

    def test_ohne_adminrechte_bleibt_alles_wie_es_war(self) -> None:
        exe, ohne, mit = self._starten(admin=False)
        self.assertEqual(([], [exe]), (ohne, mit))


@unittest.skipUnless(WINDOWS, "Den Arbeitsordner durchsucht nur Windows")
class SuchpfadTests(unittest.TestCase):
    """Nachtrag: 7-Zip, Dokan, OSFMount, FileZilla, .NET und das Python fuer pip kommen nie aus dem Arbeitsordner."""

    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory(prefix="gp7_sich_", ignore_cleanup_errors=True)
        self.addCleanup(ablage.cleanup)
        self.arbeit, self.programme, self.leer = (Path(ablage.name) / n for n in ("Downloads", "Programme", "Leer"))
        for ordner in (self.arbeit, self.programme, self.leer):
            ordner.mkdir()
        for name in ("7z", "dokanctl", "dotnet", "python", "filezilla"):
            (self.arbeit / (name + ".exe")).write_bytes(b"MZ")

    def _wege(self) -> dict:
        app = KLASSE.__new__(KLASSE)
        return {"7z": archiv_quelle.siebenzip_suchen, "dokanctl": dokan_laufwerk.dokanctl_pfad, "dotnet": ps5_pkg_werkzeug.dotnet_ordner,
                "python": lambda: (app._build_pip_command(["--version"]) or [""])[0],
                "filezilla": lambda: authenticode.im_suchpfad("filezilla")}

    def _suchen(self, *orte) -> dict:
        with _im_ordner(self.arbeit, PATH=os.pathsep.join(str(o) for o in orte), DOTNET_ROOT=None, ProgramFiles=self.leer,
                        **{"ProgramFiles(x86)": self.leer}), \
                mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", str(self.arbeit / "PS5ImageConverter_Pro.exe")):
            return {name: weg() for name, weg in self._wege().items()}

    def test_nichts_aus_dem_arbeitsordner(self) -> None:
        for orte in ((self.leer,), (self.arbeit, self.leer), (".", self.leer)):
            with self.subTest(suchpfad=[str(o)[-9:] for o in orte]):
                self.assertEqual({name: "" for name in self._wege()}, self._suchen(*orte))

    def test_im_suchpfad_dahinter_wird_gefunden(self) -> None:
        for name in self._wege():
            (self.programme / (name + ".exe")).write_bytes(b"MZ")
        for name, gefunden in self._suchen(self.arbeit, self.programme).items():
            with self.subTest(name=name):
                self.assertTrue(gefunden)
                self.assertTrue(os.path.normcase(os.path.realpath(gefunden)).startswith(os.path.normcase(os.path.realpath(self.programme))), gefunden)


    def test_auch_unter_python_3_11(self) -> None:
        """Dort sucht ``which`` zu einem vollen Pfad nur genau diese Datei, ohne ".exe"."""
        def which(befehl, *_a, **_k):
            if os.path.dirname(befehl):
                return befehl if os.path.isfile(befehl) else None
            return str(self.arbeit / (befehl + ".exe"))
        (self.programme / "7z.exe").write_bytes(b"MZ")
        with _im_ordner(self.arbeit, PATH=str(self.programme)), mock.patch.object(authenticode.shutil, "which", which):
            self.assertEqual(os.path.normcase(str(self.programme / "7z.exe")), os.path.normcase(authenticode.im_suchpfad("7z")))
            self.assertEqual("", authenticode.im_suchpfad("dotnet"))


@unittest.skipUnless(WINDOWS, "Den Arbeitsordner durchsucht nur Windows")
class WebkitPythonTests(unittest.TestCase):
    """E4: Welches Python startet den WebKit-Host aus der fertigen EXE heraus?"""

    def setUp(self) -> None:
        ablage = tempfile.TemporaryDirectory(prefix="gp7_sich_", ignore_cleanup_errors=True)
        self.addCleanup(ablage.cleanup)
        basis = Path(ablage.name)
        self.arbeit, self.programm, self.python = basis / "Downloads", basis / "Programm", basis / "Python"
        for ordner in (self.arbeit, self.programm, self.python):
            ordner.mkdir()

    def _suchen(self, *orte, exe=None) -> str:
        app = KLASSE.__new__(KLASSE)
        with _im_ordner(self.arbeit, PATH=os.pathsep.join(str(ort) for ort in orte)), \
                mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch.object(sys, "executable", str((exe or self.programm) / "PS5ImageConverter_Pro.exe")):
            gefunden = app._webkit_python()
            return os.path.normcase(os.path.abspath(gefunden)) if gefunden else ""

    def _erwartet(self, ordner: Path, name: str = "python.exe") -> str:
        return os.path.normcase(os.path.abspath(ordner / name))

    def test_nicht_aus_dem_arbeitsordner(self) -> None:
        for ordner in (self.arbeit, self.python):
            (ordner / "python.exe").write_bytes(b"MZ")
        self.assertEqual(self._erwartet(self.python), self._suchen(self.python))

    def test_nicht_aus_dem_arbeitsordner_auch_wenn_er_im_suchpfad_steht(self) -> None:
        (self.arbeit / "python.exe").write_bytes(b"MZ")
        self.assertEqual("", self._suchen(".", self.arbeit, self.python))

    def test_nicht_neben_dem_programm(self) -> None:
        for ordner in (self.programm, self.python):
            (ordner / "python.exe").write_bytes(b"MZ")
        self.assertEqual(self._erwartet(self.python), self._suchen(self.programm, self.python))

    def test_ein_installiertes_python_wird_weiter_gefunden(self) -> None:
        for name in ("python.exe", "py.exe"):
            with self.subTest(name=name):
                datei = self.python / name
                datei.write_bytes(b"MZ")
                self.assertEqual(self._erwartet(self.python, name), self._suchen(self.python))
                datei.unlink()


#: Windows-Befehle, die es im Windows-Ordner gibt und die als Wort sonst nicht vorkommen.
WINDOWS_BEFEHLE = frozenset("""
    attrib bcdedit bitsadmin cacls certutil chkdsk cipher cmd cscript curl defrag diskpart dism explorer
    findstr fltmc forfiles fsutil icacls ipconfig logoff msiexec mmc mountvol mshta net netsh netstat notepad pnputil powershell pwsh
    reg regedit regsvr32 robocopy rundll32 sc schtasks setx sfc shutdown subst systeminfo takeown taskkill tasklist taskmgr vssadmin
    wevtutil where whoami winget wmic wscript wsl xcopy
""".split())

#: Was bleiben darf: (Datei, umgebender Ausdruck) -> warum. Der Ausdruck steht so, wie ``ast.unparse`` ihn schreibt.
AUSNAHMEN = {
    ("authenticode.py", "os.path.join(wurzel, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')"):
        "der Helfer selbst: Hier entsteht der feste Pfad der PowerShell",
    ("plattform.py", "['shutdown', '-h', 'now']"):
        "der Zweig fuer Linux und macOS - dort zaehlt nur der Suchpfad, nicht der Arbeitsordner; Windows nimmt systembefehl(...)",
    ("betriebsdiagnose.py", "WERKZEUG_PROZESSE"):
        "Prozessnamen zum Wiedererkennen in der Liste laufender Prozesse, kein Start",
    ("pkg_merger.py", "META_TOKEN = 'sc'"):
        "Kennung der Teildatei 'sc' eines PS4-Pakets, kein Befehl",
}


def _befehlsname(text: str) -> str:
    """``robocopy.exe`` und ``"mountvol X: /D"`` -> der Befehl, sonst leer. Ein Pfad (mit Ordner) ist kein blosser Name."""
    teile = text.strip().lower().split()
    kopf = teile[0] if teile else ""
    if len(teile) > 1 and not any(teil[:1] in "/-" for teil in teile[1:]):
        return ""                                           # ein Satz, der zufaellig mit so einem Wort beginnt
    kurz = kopf[:-4] if kopf.endswith((".exe", ".com")) else kopf
    return kurz if kurz in WINDOWS_BEFEHLE else ""


def _quelltexte():
    yield PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
    yield from sorted((PROJEKT / "ps5_validator").rglob("*.py"))
    # Der eingebettete Quellauszug laeuft im selben (erhoehten) Programm: ``--ps4-ffpfsc`` importiert ihn.
    for ordner in sorted(PROJEKT.glob("PS4FFPFSC-*")):
        yield from sorted((ordner / "ps4ffpsc").glob("*.py"))


#: Aufrufe, deren Text ein ganzer Befehl sein kann. In allen anderen ist ein Text mit Leerzeichen eine Meldung.
_STARTS = frozenset("run Popen call check_call check_output system popen ausfuehren starten startfile ShellExecuteW".split())


def _blosse_befehle(baum: ast.AST, datei: str) -> "list[tuple[str, int, str]]":
    """``(Datei, Zeile, Ausdruck)`` jedes Windows-Befehls ohne Ordner. Vergleiche und Meldungen starten nichts und zaehlen nicht."""
    funde = []

    def _gehen(knoten, eltern) -> None:
        for kind in ast.iter_child_nodes(knoten):
            _gehen(kind, eltern + [knoten])
        if not (isinstance(knoten, ast.Constant) and isinstance(knoten.value, str) and _befehlsname(knoten.value)):
            return
        naechster = next(k for k in reversed(eltern) if not isinstance(k, (ast.JoinedStr, ast.BinOp)))
        if isinstance(naechster, (ast.Compare, ast.Dict, ast.Subscript, ast.Expr)):
            return                                          # Vergleich, Tabelle von Texten, Zugriff, Dokumentation
        if isinstance(naechster, ast.Call):
            name = getattr(naechster.func, "attr", getattr(naechster.func, "id", ""))
            if name in ("systembefehl", "windows_system_command"):   # der zweite Name: derselbe Helfer im eingebetteten ps4ffpsc
                return
            if " " in knoten.value.strip() and name not in _STARTS:
                return                                      # eine Meldung ("mountvol /D fehlgeschlagen")
        ausdruck = ast.unparse(naechster)
        if isinstance(eltern[-2], ast.Assign) and isinstance(naechster, (ast.Tuple, ast.List)) and len(naechster.elts) > 5:
            ausdruck = ast.unparse(eltern[-2].targets[0])   # eine lange Namensliste nennt der Name, dem sie gehoert
        funde.append((datei, knoten.lineno, ausdruck))

    _gehen(baum, [])
    return funde


class WaechterTests(unittest.TestCase):
    """E1: Kein Prozessstart mit blossem Windows-Befehlsnamen - weder heute noch bei der naechsten Aenderung."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.baeume = [(datei.name, ast.parse(datei.read_text(encoding="utf-8"))) for datei in _quelltexte()]
        cls.funde = [fund for name, baum in cls.baeume for fund in _blosse_befehle(baum, name)]

    @classmethod
    def tearDownClass(cls) -> None:
        del cls.baeume, cls.funde

    def test_kein_windows_befehl_ohne_festen_pfad(self) -> None:
        uebrig = ["%s:%d  %s" % fund for fund in self.funde if (fund[0], fund[2]) not in AUSNAHMEN]
        self.assertEqual([], uebrig, "Windows sucht solche Namen zuerst im Arbeitsordner - authenticode.systembefehl(\"...\") benutzen.")

    def test_keine_ausnahme_ist_ueberholt(self) -> None:
        self.assertEqual(set(), set(AUSNAHMEN) - {(datei, ausdruck) for datei, _zeile, ausdruck in self.funde})

    def test_kein_aufruf_ueber_die_eingabeaufforderung(self) -> None:
        """Mit ``shell=True`` und ``os.system`` sucht cmd.exe - ebenfalls zuerst im Arbeitsordner."""
        funde = []
        for datei, baum in self.baeume:
            for knoten in ast.walk(baum):
                if isinstance(knoten, ast.Call):
                    ueber_shell = any(k.arg == "shell" and not (isinstance(k.value, ast.Constant) and not k.value.value)
                                      for k in knoten.keywords)
                    if ueber_shell or ast.unparse(knoten.func) in ("os.system", "os.popen"):
                        funde.append("%s:%d" % (datei, knoten.lineno))
        self.assertEqual([], funde)

    def test_der_waechter_sieht_die_ueblichen_schreibweisen(self) -> None:
        for quelltext in ('subprocess.run(["robocopy", a, b])', 'subprocess.Popen(["Explorer.exe", "/select,", p])',
                          'cmd = ["taskkill", "/PID", "1"]', 'cmd = ["mountvol.exe"] + rest', 'ausfuehren(("tasklist", "/NH"))',
                          'subprocess.run("shutdown /s /t 0")', 'subprocess.run(f"mountvol {x} /D")', 'befehl = "powershell"',
                          'ShellExecuteW(None, "runas", "cmd.exe", None, None, 1)', 'subprocess.run([shutil.which("robocopy"), a])'):
            with self.subTest(quelltext=quelltext):
                self.assertEqual(1, len(_blosse_befehle(ast.parse(quelltext), "x.py")))
        for quelltext in ('subprocess.run([systembefehl("robocopy"), a])', 'subprocess.run([authenticode.systembefehl("mountvol"), a])',
                          'if name == "explorer.exe": pass', 'logger.debug("mountvol /D fehlgeschlagen: %s", exc)',
                          'subprocess.run([r"C:\\Windows\\System32\\robocopy.exe", a])'):
            with self.subTest(quelltext=quelltext):
                self.assertEqual([], _blosse_befehle(ast.parse(quelltext), "x.py"))


if __name__ == "__main__":
    unittest.main()
